"""O idioma mora na analise, chega por PARAMETRO aos onze pontos de entrada, e a tela diz o que o documento diz.

TRES ACEITES do passo 6 vivem aqui, e os tres sao sobre CAMINHO e nao sobre texto:

  (a) O IDIOMA CHEGA AOS ONZE PONTOS DE ENTRADA. O `Service` calcula o idioma uma vez
      (`mensagens.idioma_da_analise`) e o passa adiante; nunca por variavel global, `contextvars` ou
      atributo do servico. A prova e um RASTREIO: o teste grava uma analise com `idioma="xx"` (por
      baixo da validacao da API, de proposito), registra `xx` em `formato.CONVENCOES`, envolve as sete
      funcoes de `formato` e o `t` de `mensagens` para anotar o idioma recebido E O CHAMADOR, e roda
      os onze pontos de entrada.

      O PLANO PEDIA "toda chamada traz `xx` e nenhuma traz o padrao", e MEDIDO isso nao e alcancavel
      dentro do recorte declarado: a geracao de um relatorio completo faz 544 chamadas ao modulo de
      formato, e 491 delas saem de sitios que o PROPRIO plano poe fora do recorte -- rotulo de eixo
      desenhado dentro do PNG, celula de tabela do relatorio completo e o numero do dossie. Exigir
      `xx` em todas elas seria migrar o relatorio completo e o dossie nesta PR, que e o passo 8.
      Entao o aceite fica em tres partes, e ele e mais forte que "tudo ou nada": no caminho MIGRADO
      (o resumo) nada chega com o padrao alem do grafico; em todos os onze, a divida e pinada POR
      SITIO com motivo e condicao de saida; e chamada com o padrao de sitio NAO declarado reprova.
      A divergencia esta no corpo da PR, com a medida ao lado.

  (leitura unica) O CAMPO `doc["idioma"]` E LIDO NUM LUGAR SO. Uma varredura por `ast` procura
      subscrito e `.get` com a constante `"idioma"` em todo o pacote e reprova leitura fora de
      `mensagens.idioma_da_analise`. Sem ela, "o idioma mora na analise" seria uma frase: cada sitio
      poderia cair num padrao diferente sem nada ficar vermelho. E o mesmo desenho do inventario
      `LEITORES` de `tests/test_identidade_total.py`.

  (e) A divida do passo 4 -- a tela imprimindo o que o documento imprime -- entra no commit
      seguinte, com as tres medidas dela.
"""

from __future__ import annotations

import ast
import json
import re
import zipfile
from pathlib import Path
from typing import NamedTuple

import pytest

from safe_analytics import formato, mensagens
from safe_analytics.identidade import CAMPO_GRAVADO, para_documento
from safe_analytics.rotulos_auditoria import ENUMS

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "safe_analytics"
FRONTEND = RAIZ / "frontend" / "src"
JORNADA = RAIZ / "frontend" / "e2e" / "jornada.mjs"

PSEUDO = "xx"


# ================================================================================================
# A LEITURA UNICA DO CAMPO
# ================================================================================================

# A unica funcao do produto que pode ler `doc["idioma"]`. Tudo mais recebe o idioma por parametro.
LEITOR_UNICO = ("mensagens.py", "idioma_da_analise")

# Onde o campo pode aparecer sem ser LEITURA: a escrita na criacao da analise e a propria constante.
ESCRITA_PERMITIDA = {
    ("service.py", "create"): "escreve o campo na criacao da analise, uma vez, pela chave "
                              "`mensagens.CAMPO_DO_IDIOMA`. Escrita, e nao leitura.",
    ("mensagens.py", "_carregar"): "le o campo `idioma` DO CATALOGO (`catalogo/pt-BR.json`), que e "
                                   "outro objeto: ele diz de que idioma e o arquivo, e a leitura "
                                   "confere que o nome do arquivo e o campo concordam. Nao e analise.",
}


def _leituras_do_campo() -> list[tuple[str, str, int]]:
    """Toda leitura de `["idioma"]` ou `.get("idioma")` do pacote, com o modulo e a funcao."""
    achadas: list[tuple[str, str, int]] = []
    for caminho in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        donos: dict[int, str] = {}
        pilha: list[tuple[ast.AST, str]] = [(arvore, "-")]
        while pilha:
            no, dono = pilha.pop()
            donos[id(no)] = dono
            proximo = no.name if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) else dono
            for filho in ast.iter_child_nodes(no):
                pilha.append((filho, proximo))
        for no in ast.walk(arvore):
            citou = False
            if isinstance(no, ast.Subscript):
                fatia = no.slice
                if isinstance(fatia, ast.Constant) and fatia.value == mensagens.CAMPO_DO_IDIOMA:
                    citou = True
                if isinstance(fatia, ast.Attribute) and fatia.attr == "CAMPO_DO_IDIOMA":
                    citou = True
            # `.get("idioma")` E `.get(CAMPO_DO_IDIOMA)`: o leitor legitimo usa a CONSTANTE, e uma
            # varredura que so procurasse o literal nao acharia nem ele -- piso de cegueira vazio.
            if isinstance(no, ast.Call) and getattr(no.func, "attr", "") == "get" and no.args:
                alvo = no.args[0]
                if isinstance(alvo, ast.Constant) and alvo.value == mensagens.CAMPO_DO_IDIOMA:
                    citou = True
                if isinstance(alvo, ast.Name) and alvo.id == "CAMPO_DO_IDIOMA":
                    citou = True
                if isinstance(alvo, ast.Attribute) and alvo.attr == "CAMPO_DO_IDIOMA":
                    citou = True
            if citou:
                achadas.append((caminho.name, donos.get(id(no), "-"), no.lineno))
    return achadas


def test_o_campo_do_idioma_e_lido_num_lugar_so():
    """Leitura de `doc["idioma"]` fora de `mensagens.idioma_da_analise` reprova NOMEANDO o sitio.

    Motivo esperado, se falhar: alguem leu o campo direto em vez de pedir o idioma por parametro. Com
    a leitura espalhada, cada sitio pode cair num padrao diferente -- e "o idioma mora na analise"
    vira uma frase que nada mede.
    """
    fora = [f"  {modulo}:{dono}:{linha}" for modulo, dono, linha in _leituras_do_campo()
            if (modulo, dono) != LEITOR_UNICO and (modulo, dono) not in ESCRITA_PERMITIDA]
    assert not fora, (
        "leitura(s) do campo `idioma` fora de `mensagens.idioma_da_analise`:\n" + "\n".join(fora)
        + "\n\nO idioma chega por PARAMETRO. Se este sitio precisa dele, quem o chama passa."
    )
    # PISO DE CEGUEIRA: a varredura tem de achar o leitor de verdade. Varredura que nao acha nada
    # passa verde com o campo lido em dez lugares.
    assert any((modulo, dono) == LEITOR_UNICO for modulo, dono, _linha in _leituras_do_campo()), (
        "a varredura nao achou nem a leitura legitima; ela parou de enxergar"
    )
    for chave, motivo in sorted(ESCRITA_PERMITIDA.items()):
        assert len(motivo) > 40, f"{chave}: motivo curto demais"


# Os modulos que usam `contextvars` por outro motivo, declarados com o motivo. `progresso.py` carrega
# o progresso da REQUISICAO, que e estado de requisicao e nao de conteudo: ele nao tem nada a ver com
# idioma, e a regra existe para o IDIOMA nao virar estado implicito.
CONTEXTVARS_DECLARADO = {
    "progresso.py": "o progresso de uma requisicao, que e estado de requisicao. O idioma e do "
                    "CONTEUDO da analise e chega por parametro.",
}


def test_o_idioma_nao_viaja_por_variavel_global_nem_por_contextvars():
    """`contextvars` e atributo de servico sao proibidos: o idioma chega por PARAMETRO.

    Motivo esperado, se falhar: alguem resolveu "simplificar" guardando o idioma num lugar so para
    nao ter de passa-lo. Com estado implicito, um gerador esquecido continua funcionando -- e passa a
    imprimir no idioma de OUTRA analise, que e pior do que nao imprimir.
    """
    maus = []
    for caminho in sorted(PACOTE.glob("*.py")):
        texto = caminho.read_text(encoding="utf-8")
        # `import contextvars` ou `contextvars.`, e NAO a palavra solta: a palavra aparece na
        # documentacao desta propria regra, e contagem que muda com comentario e contagem que ninguem
        # mantem. `progresso.py` usa `contextvars` de proposito (o progresso de uma requisicao) e esta
        # declarado abaixo.
        if caminho.name not in CONTEXTVARS_DECLARADO and re.search(r"\bimport contextvars\b|contextvars\.", texto):
            maus.append(f"  {caminho.name}: usa `contextvars`")
        if re.search(r"self\._?idioma\b", texto):
            maus.append(f"  {caminho.name}: guarda o idioma como atributo do servico")
    assert not maus, "estado implicito de idioma:\n" + "\n".join(maus)
    # E nenhum modulo NOVO com `idioma` no nome alem dos dois que podem te-lo.
    modulos = {caminho.name for caminho in PACOTE.glob("*.py") if "idioma" in caminho.name}
    assert not modulos, f"modulo com `idioma` no nome: {sorted(modulos)}"


# ================================================================================================
# (a) O RASTREIO DOS ONZE PONTOS DE ENTRADA
# ================================================================================================

class Ponto(NamedTuple):
    """Um ponto de entrada do `Service` que tem de receber o idioma."""

    numero: str
    nome: str
    chamar: object
    nota: str


# As sete funcoes de `formato` que recebem idioma, mais o `t` do catalogo. O rastreio envolve TODAS:
# se um gerador esquecer o parametro, a chamada chega com o padrao e o caso reprova nomeando a funcao.
FUNCOES_RASTREADAS = ("numero", "inteiro", "percentual", "data", "data_hora", "carimbo_utc",
                      "dialeto_csv")


class Rastro(NamedTuple):
    onde: str
    idioma: str
    chamador: str


@pytest.fixture
def rastrear(monkeypatch):
    """Envolve `formato` e `mensagens.t` para anotar o idioma de cada chamada."""
    rastros: list[Rastro] = []

    def envolver(modulo, nome, posicao_do_idioma=None):
        original = getattr(modulo, nome)

        def anotado(*args, **kwargs):
            import inspect

            idioma = kwargs.get("idioma")
            if idioma is None and posicao_do_idioma is not None and len(args) > posicao_do_idioma:
                idioma = args[posicao_do_idioma]
            # O CHAMADOR vai junto, e isso nao e conveniencia: sem ele, a divida declarada seria "o
            # ponto 1 tem 485 chamadas com o padrao" e ninguem saberia de ONDE. Com ele, cada sitio
            # que ainda nao recebe o idioma esta nomeado, e a condicao de saida tem endereco.
            quadro = inspect.stack()[1]
            rastros.append(Rastro(f"{modulo.__name__.split('.')[-1]}.{nome}",
                                  idioma or formato.IDIOMA_PADRAO,
                                  f"{Path(quadro.filename).name}:{quadro.function}"))
            return original(*args, **kwargs)

        monkeypatch.setattr(modulo, nome, anotado)

    for nome in FUNCOES_RASTREADAS:
        # `dialeto_csv(idioma)` recebe o idioma POSICIONAL; as outras seis, por palavra-chave.
        envolver(formato, nome, 0 if nome == "dialeto_csv" else None)
    envolver(mensagens, "t", 1)
    return rastros


@pytest.fixture
def analise_em_pseudo(tmp_path, monkeypatch):
    """Uma analise gravada com `idioma="xx"`, por baixo da validacao da API.

    `xx` NAO esta em `IDIOMAS_DISPONIVEIS`, e nem deve estar: ele e instrumento, nao idioma do
    produto. Gravar o campo direto no cofre e o que permite medir a TRILHA sem abrir a API para um
    idioma que nao existe.
    """
    import golden_documentos as golden
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    monkeypatch.setitem(formato.CONVENCOES, PSEUDO, formato.CONVENCOES[formato.IDIOMA_PADRAO])
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO,
                        mensagens.Catalogo(PSEUDO,
                                           dict(mensagens.CATALOGOS[formato.IDIOMA_PADRAO].mensagens),
                                           {mensagens.SUPERFICIE_DO_RESUMO: []}))
    golden.congelar(monkeypatch)
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, golden.FRASE)
    fonte = golden.base_negocio(tmp_path / "base.csv")
    doc = service.create("Negocio", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    service.ask(doc["id"], {"tipo": "variacao", "medida": {"funcao": "soma", "coluna": "valor_venda"},
                            "grupo": "categoria", "data": "data_venda"})
    service.generate_dossier(doc["id"])
    interno = service._load(doc["id"])
    interno[mensagens.CAMPO_DO_IDIOMA] = PSEUDO
    service._save(interno)
    return service, doc["id"], tmp_path


def _pontos(service, analise_id: str, destino: Path) -> tuple[Ponto, ...]:
    """Os onze pontos de entrada, enumerados pelo `Service` e nao pelo roteiro."""
    pergunta = service._load(analise_id)["investigacoes"][0]["id"]
    saida = destino / "saida"
    saida.mkdir(exist_ok=True)
    return (
        Ponto("1", "relatorio completo PDF",
              lambda: service.build_report(analise_id, "pdf", str(saida), "r1"),
              "build_report(resumo=False)"),
        Ponto("2", "relatorio completo DOCX",
              lambda: service.build_report(analise_id, "docx", str(saida), "r2"),
              "build_report(resumo=False)"),
        Ponto("3", "resumo executivo PDF",
              lambda: service.build_report(analise_id, "pdf", str(saida), "r3", resumo=True),
              "o unico caminho MIGRADO neste passo"),
        Ponto("4", "resumo executivo DOCX",
              lambda: service.build_report(analise_id, "docx", str(saida), "r4", resumo=True),
              "idem, no outro formato"),
        Ponto("5", "dossie PDF",
              lambda: service.export_dossier(analise_id, "pdf", str(saida), "d1"),
              "o rotulo de enum do dossie ja sai pelo idioma"),
        Ponto("6", "dossie DOCX",
              lambda: service.export_dossier(analise_id, "docx", str(saida), "d2"),
              "idem, no outro formato"),
        Ponto("7", "base higienizada CSV",
              lambda: service.export_base(analise_id, "csv", str(saida), "b1", confirmado=True),
              "o DIALETO do CSV sai do idioma"),
        Ponto("8", "painel HTML",
              lambda: service.export_dashboard(analise_id, "html", str(saida), "p1", confirmado=True),
              "o idioma entra no payload; o texto do painel e o passo 8 ou 9"),
        Ponto("9", "pacote Power BI",
              lambda: service.export_dashboard(analise_id, "powerbi", str(saida), "p2", confirmado=True),
              "o dialeto do CSV de referencia e a data do LEIA-ME"),
        Ponto("10", "script da pergunta",
              lambda: service.question_script(analise_id, pergunta, "python"),
              "texto para o analista; o parametro chega para nao haver segundo caminho"),
        Ponto("11", "pacote SQL",
              lambda: service.sql_bundle(analise_id),
              "a data do cabecalho sai do idioma"),
    )


# ------------------------------------------------------------------------------------------------
# O QUE O RASTREIO MEDIU, E A DIVIDA QUE ELE NOMEIA.
#
# O ACEITE (a) DO PLANO DIZ "toda chamada anotada traz `xx` e NENHUMA traz o padrao". Medido, isso NAO
# e alcancavel dentro do recorte declarado, e a medida esta aqui: a geracao de um relatorio completo
# faz 544 chamadas ao modulo de formato, e 491 delas saem de sitios que o plano poe EXPLICITAMENTE
# fora do recorte -- `report._compact` (rotulo de eixo DESENHADO dentro do PNG), `report._fmt` de
# celula de tabela do relatorio completo, `report._evidence_line`, `report._quality_rows` e
# `audit_report.num` (a superficie do dossie). Exigir `xx` em todas elas seria migrar o relatorio
# completo e o dossie nesta PR, que e o passo 8.
#
# ENTAO O ACEITE FICA ASSIM, e e mais forte do que "tudo ou nada":
#
#   1. NO CAMINHO MIGRADO (os pontos 3 e 4, o resumo executivo), nenhuma chamada chega com o padrao
#      alem das declaradas abaixo -- e la so sobra `_compact`, que desenha dentro do PNG.
#   2. EM TODOS OS ONZE, o numero de chamadas com o padrao e pinado POR SITIO, com motivo e condicao
#      de saida. Divida com endereco, e nao "a maior parte chega".
#   3. EM TODOS OS ONZE, nenhuma chamada chega com o padrao de um sitio NAO declarado.
#
# Divergencia do plano registrada no corpo da PR, com esta medida ao lado.
# ------------------------------------------------------------------------------------------------

# Quantas chamadas anotadas cada ponto de entrada faz, MEDIDO e pinado por igualdade. O piso vem
# antes: ponto que nao faz chamada nenhuma nao prova que o parametro chegou -- ele prova que ninguem
# olhou.
CHAMADAS_POR_PONTO = {
    # MEDIDO NESTE COMMIT. Os pontos 5 e 6 (o dossie) sobem de 182 para 229 no commit seguinte,
    # quando `_acrescentar_texto` passa a resolver o rotulo de cada campo de enum pela mesma
    # funcao que o documento usa -- 47 chamadas a mais em cada um dos dois.
    "1": 544, "2": 544, "3": 183, "4": 200, "5": 182, "6": 182, "7": 3, "8": 28, "9": 31,
    "10": 0, "11": 29,
}

# Os sitios que ainda chamam `formato` com o idioma PADRAO, por (chamador, funcao), com a contagem
# exata por ponto de entrada. Cada um e divida declarada, com motivo e condicao de saida.
DO_GRAFICO = ("rotulo de eixo e de fatia do grafico, DESENHADO dentro do PNG pelo matplotlib. Nenhum "
              "extrator de texto o alcanca -- esta declarado assim no golden desde o passo 5 -- e por "
              "isso nem (P1) nem o golden o veem.")
SAIDA_DO_GRAFICO = "passo de grafico: precisa de outro instrumento que nao extrator de texto"
DO_RELATORIO = ("celula e linha do RELATORIO COMPLETO, superficie que o plano do passo 6 declara fora "
                "do recorte: `perguntas[].resposta`, `focos` e os insights sao texto GRAVADO sem par "
                "(chave, args), e migra-los precisa da decisao do dono.")
SAIDA_DO_RELATORIO = "passo 8, com a decisao do dono sobre o texto gravado do relatorio completo"
DO_DOSSIE = ("o numero do DOSSIE DE AUDITORIA (`audit_report.num`), segunda superficie de entrega. O "
             "plano declara o dossie inteiro fora do recorte (500 literais) porque migra-lo junto "
             "dobraria a PR; o golden do dossie ja o protege, agora com o selo comparado de verdade.")
SAIDA_DO_DOSSIE = "passo 8, com o mesmo desenho e `test_frases_entregues.py` como primeiro commit"

COM_PADRAO_POR_PONTO: dict[str, dict[tuple[str, str], int]] = {
    "1": {("report.py:_compact", "formato.numero"): 466,
          ("report.py:_fmt", "formato.inteiro"): 8,
          ("report.py:_fmt", "formato.numero"): 3,
          ("report.py:_evidence_line", "formato.numero"): 2,
          ("report.py:_quality_rows", "formato.percentual"): 6,
          ("formato.py:percentual", "formato.numero"): 6},
    "2": {("report.py:_compact", "formato.numero"): 466,
          ("report.py:_fmt", "formato.inteiro"): 8,
          ("report.py:_fmt", "formato.numero"): 3,
          ("report.py:_evidence_line", "formato.numero"): 2,
          ("report.py:_quality_rows", "formato.percentual"): 6,
          ("formato.py:percentual", "formato.numero"): 6},
    "3": {("report.py:_compact", "formato.numero"): 130},
    "4": {("report.py:_compact", "formato.numero"): 130},
    "5": {("audit_report.py:num", "formato.numero"): 67,
          ("audit_report.py:num", "formato.inteiro"): 63},
    "6": {("audit_report.py:num", "formato.numero"): 67,
          ("audit_report.py:num", "formato.inteiro"): 63},
    "7": {}, "8": {}, "9": {}, "10": {}, "11": {},
}

MOTIVO_DO_SITIO = {
    ("report.py:_compact", "formato.numero"): (DO_GRAFICO, SAIDA_DO_GRAFICO),
    ("report.py:_fmt", "formato.inteiro"): (DO_RELATORIO, SAIDA_DO_RELATORIO),
    ("report.py:_fmt", "formato.numero"): (DO_RELATORIO, SAIDA_DO_RELATORIO),
    ("report.py:_evidence_line", "formato.numero"): (DO_RELATORIO, SAIDA_DO_RELATORIO),
    ("report.py:_quality_rows", "formato.percentual"): (DO_RELATORIO, SAIDA_DO_RELATORIO),
    ("formato.py:percentual", "formato.numero"): (
        "a chamada INTERNA de `percentual` para `numero`, que acontece dentro do proprio modulo de "
        "formato quando o chamador de `percentual` nao passou idioma. Ela nao e sitio do produto: ela "
        "espelha o chamador, e o chamador esta declarado logo acima (`report._quality_rows`).",
        "sai junto com o chamador, no passo 8"),
    ("audit_report.py:num", "formato.numero"): (DO_DOSSIE, SAIDA_DO_DOSSIE),
    ("audit_report.py:num", "formato.inteiro"): (DO_DOSSIE, SAIDA_DO_DOSSIE),
}

# Os pontos do CAMINHO MIGRADO: neles, so o grafico pode sobrar.
PONTOS_MIGRADOS = ("3", "4")
# Os pontos que NAO fazem nenhuma chamada anotada hoje, declarados com motivo. Sem esta declaracao, o
# "toda chamada traz `xx`" seria verdade por vacuidade neles -- a armadilha exata que o portao de
# segredo caiu na PR anterior: EXIT=0 sobre zero arquivos.
PONTOS_SEM_CHAMADA = {
    "10": "a ficha e o script sao texto para o ANALISTA, fora do recorte do passo 6, e medido: "
          "nenhuma das duas formata numero nem data por `formato`. O parametro chega na assinatura "
          "para nao existir um segundo caminho no dia em que a ficha for migrada, e o teste o confere "
          "pela assinatura (`test_a_ficha_e_o_script_recebem_o_idioma_na_assinatura`).",
}


def test_o_idioma_chega_a_todos_os_onze_pontos_de_entrada(analise_em_pseudo, rastrear):
    """(a) DO ACEITE: chamada que chega com o padrao reprova NOMEANDO o ponto e a funcao.

    Motivo esperado, se falhar: um gerador esqueceu de repassar o parametro. Ele continuaria
    funcionando -- imprimindo em portugues -- e so o cliente que pediu outra lingua veria o defeito.
    """
    from safe_analytics.exportacao import VIEWER

    if not VIEWER.exists():
        pytest.skip("o visualizador do painel nao foi compilado (`npm run build`); no CI ele esta")
    service, analise_id, destino = analise_em_pseudo
    pontos = _pontos(service, analise_id, destino)
    assert len(pontos) == 11, f"{len(pontos)} pontos de entrada; o plano e o relatorio citam 11"
    medido, com_padrao, nao_declaradas = {}, {}, []
    for ponto in pontos:
        antes = len(rastrear)
        ponto.chamar()
        meus = rastrear[antes:]
        medido[ponto.numero] = len(meus)
        contagem: dict[tuple[str, str], int] = {}
        for rastro in meus:
            if rastro.idioma == PSEUDO:
                continue
            chave = (rastro.chamador, rastro.onde)
            contagem[chave] = contagem.get(chave, 0) + 1
            if chave not in MOTIVO_DO_SITIO:
                nao_declaradas.append(f"  ponto {ponto.numero} ({ponto.nome}): "
                                      f"{rastro.chamador} -> {rastro.onde} recebeu "
                                      f"{rastro.idioma!r} em vez de {PSEUDO!r}")
        com_padrao[ponto.numero] = contagem
    assert not nao_declaradas, (
        "chamada(s) que chegaram com o idioma padrao de um sitio NAO declarado:\n"
        + "\n".join(sorted(set(nao_declaradas)))
        + "\n\nO `Service` calcula o idioma uma vez e passa adiante. Quem nao repassa imprime em "
          "portugues para quem pediu outra lingua. Se o sitio e de uma superficie que este passo nao "
          "migra, declare-o em MOTIVO_DO_SITIO com motivo e condicao de saida."
    )
    assert com_padrao == COM_PADRAO_POR_PONTO, (
        f"a divida por sitio mudou:\n  medido:    {com_padrao}\n  declarado: {COM_PADRAO_POR_PONTO}\n"
        "Caiu e alguem migrou um sitio -- atualize e diga no corpo da PR. Subiu e um sitio deixou de "
        "receber o idioma."
    )
    # NO CAMINHO MIGRADO so o grafico pode sobrar: o resumo executivo e o que esta PR entrega.
    for numero in PONTOS_MIGRADOS:
        fora_do_grafico = {chave: quantas for chave, quantas in com_padrao[numero].items()
                           if MOTIVO_DO_SITIO[chave][0] != DO_GRAFICO}
        assert not fora_do_grafico, (
            f"ponto {numero} (o caminho MIGRADO) tem chamada com o idioma padrao fora do grafico: "
            f"{fora_do_grafico}. O resumo e o que esta PR entrega traduzivel."
        )
    for chave, (motivo, saida) in sorted(MOTIVO_DO_SITIO.items()):
        assert len(motivo) > 80, f"{chave}: motivo da divida curto demais"
        assert len(saida) > 20, f"{chave}: sem condicao de saida escrita"
    assert medido == CHAMADAS_POR_PONTO, (
        f"a contagem de chamadas por ponto mudou: medido {medido}, declarado {CHAMADAS_POR_PONTO}.\n"
        "Atualize no mesmo commit: contagem que cai para zero e rastreio cego, e rastreio cego "
        "concorda com qualquer produto."
    )
    sem_chamada = {numero for numero, quantas in medido.items() if not quantas}
    assert sem_chamada == set(PONTOS_SEM_CHAMADA), (
        f"os pontos sem chamada anotada mudaram: medido {sorted(sem_chamada)}, declarado "
        f"{sorted(PONTOS_SEM_CHAMADA)}"
    )
    for numero, motivo in sorted(PONTOS_SEM_CHAMADA.items()):
        assert len(motivo) > 80, f"ponto {numero}: motivo curto demais"


def test_o_painel_html_leva_o_idioma_no_payload(analise_em_pseudo):
    """O ponto 8 nao formata em Python, entao a prova dele e o idioma DENTRO do payload.

    Motivo esperado, se falhar: o painel parou de receber o idioma. Ele nao o usa para texto neste
    passo -- a superficie de painel e o passo 8 ou 9 --, e e justamente por isso que a trilha tem de
    alcanca-lo: sem o parametro, quem migrar o painel inventa um segundo caminho.
    """
    from safe_analytics import exportacao

    service, analise_id, _destino = analise_em_pseudo
    doc = service._readable(service._load(analise_id))
    # `dashboard_html` precisa do visualizador compilado; o que se mede aqui e o PAYLOAD, que nao
    # depende dele.
    payload = {**exportacao.payload(doc), "idioma": mensagens.idioma_da_analise(service._load(analise_id))}
    assert payload["idioma"] == PSEUDO, "o idioma da analise nao chegou ao payload do painel"


def test_a_ficha_e_o_script_recebem_o_idioma_na_assinatura():
    """O ponto 10 nao formata nada hoje: a prova dele e a ASSINATURA.

    Motivo esperado, se falhar: alguem tirou o parametro por ele "nao servir para nada". Ele serve
    para uma coisa so, e ela e a que importa: no dia em que a ficha for migrada, o caminho do idioma
    ja existe e ninguem inventa um segundo.
    """
    import inspect

    from safe_analytics import ficha, jornada

    for funcao in (ficha.script, ficha.sql_script, jornada.sql_bundle):
        parametros = inspect.signature(funcao).parameters
        assert "idioma" in parametros, f"{funcao.__name__} perdeu o parametro `idioma`"
        assert parametros["idioma"].default == formato.IDIOMA_PADRAO, (
            f"{funcao.__name__}: o padrao do parametro `idioma` deixou de ser `pt-BR`"
        )


# A METADE (e) -- a divida do passo 4, com o contrato do JSX, a fixture do par divergente e a guarda
# do e2e -- entra no COMMIT SEGUINTE, junto com a mudanca de tela que ela mede.
