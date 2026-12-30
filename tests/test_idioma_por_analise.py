"""O idioma mora na analise, chega por PARAMETRO aos onze pontos de entrada, e a tela diz o que o documento diz.

TRES ACEITES do passo 6 vivem aqui, e os tres sao sobre CAMINHO e nao sobre texto:

  (a) O IDIOMA CHEGA AOS ONZE PONTOS DE ENTRADA. O `Service` calcula o idioma uma vez
      (`mensagens.idioma_da_analise`) e o passa adiante; nunca por variavel global, `contextvars` ou
      atributo do servico. A prova e um RASTREIO: o teste grava uma analise com `idioma="xx"` (por
      baixo da validacao da API, de proposito), registra `xx` em `formato.CONVENCOES`, envolve as sete
      funcoes de `formato` e o `t` de `mensagens` para anotar o idioma recebido E O CHAMADOR, e roda
      os onze pontos de entrada.

      O PLANO PEDIA "toda chamada traz `xx` e nenhuma traz o padrao", e MEDIDO isso nao e alcancavel
      dentro do recorte declarado: a geracao de um relatorio completo faz 554 chamadas ao modulo de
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

  (e) A TELA IMPRIME O QUE O DOCUMENTO IMPRIME. E a divida do passo 4, e ela tinha dano medido:
      `AuditPage.jsx` imprimia o rotulo GRAVADO e `audit_report` imprimia o rotulo do CODIGO, entao com
      rotulo gravado diferente do codigo os dois afirmavam vereditos DIFERENTES -- tela "Apta", PDF
      "Nao apta" --, e e o auditor que assina a revisao olhando a tela. Quatro medidas: contrato
      derivado sobre o JSX (e1), fixture com o par divergente comparando tela e DOCX (e2), a guarda de
      que o e2e nao ficou preso ao campo cru (e3) e o ORACULO DE SAIDA (e4).

      (e4) ENTROU NA RODADA 1 DA AUDITORIA DA PR #13, e ele e o OPOSTO de (e1). A auditoria mediu o
      tamanho de (e1) em quatro cenas, cada uma reintroduzindo no JSX a leitura do rotulo gravado:
      acesso de MEMBRO (`o.situacao`) fica vermelho; desestruturacao, chave calculada e espalhamento
      com desestruturacao na assinatura ficam VERDES -- e as tres sao regressao completa do defeito do
      passo 4, que nem o e2e pega (em pt-BR sem divergencia os dois textos coincidem). Cobrir mais
      formas de escrita de JSX e perseguir um universo ilimitado. Entao (e4) pergunta por SAIDA: com um
      dossie em que o rotulo GRAVADO difere do codigo, o que a tela IMPRIME tem de ser o texto derivado
      do CODIGO, e o rotulo gravado nao pode aparecer em lugar nenhum. As quatro cenas ficam vermelhas,
      inclusive as tres que (e1) nao via. (e1) FICA ONDE ESTA: ela e rede barata contra acidente, roda
      sem `node` e aponta o arquivo e a linha; (e4) e a barreira.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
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
# faz 554 chamadas ao modulo de formato (544 ate 81b789b: as dez a mais sao o numero das conclusoes,
# que o passo 7 passou a escrever NA LEITURA em vez de na gravacao), e 491 delas saem de sitios que o
# plano poe EXPLICITAMENTE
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
#
# AS CONTAGENS SUBIRAM NO PASSO 7, e a subida e a MUDANCA DE CAMADA, nao ruido: ate `81b789b` o numero
# das conclusoes era formatado UMA vez, na GRAVACAO da analise (`negocio._num`/`_pct`, fora de qualquer
# ponto de entrada), e o que os pontos liam era a string pronta. Agora o cofre guarda a especificacao e
# o numero e escrito NA LEITURA, por `mensagens._render_numero`, a cada entregavel -- entao cada ponto
# que renderiza conclusao passou a chamar `formato` mais vezes, COM o idioma da analise.
# Medido: +10 no relatorio completo (1 e 2), +10 no resumo PDF (3), +12 no resumo DOCX (4), +8 no
# painel HTML (8), +8 no pacote Power BI (9) e +8 no pacote de SQL (11). Os pontos do dossie (5 e 6) e
# do CSV (7) nao mudaram, porque eles nao imprimem conclusao de negocio.
# A PR D DO PASSO 7 remediu a tabela inteira, e NENHUM numero foi somado ao anterior. A causa do salto
# e de INSTRUMENTO e de produto ao mesmo tempo, e as duas estao medidas: `service._readable` passou a
# renderizar o irmao `mensagens` de cada painel, entao o rastreio do idioma alcanca agora toda chamada
# de `mensagens.render` que a leitura de painel faz -- e sao 23 paineis por analise nas bases com
# indicador. Os pontos que nao leem painel (5, 6, 7 e 10) ficaram onde estavam, e e isso que mostra que
# o salto nao e ruido: ele esta exatamente nos pontos que abrem analise.
# Os pontos 5 e 6 cairam de 229 para 227 NESTA PR, e a causa nao e de idioma: e o apontamento de
# qualidade `datas_futuras`, que deixou de ser emitido sobre as bases sinteticas porque o produto
# parou de comparar data futura contra o relogio da parede e passou a compara-la contra o instante
# que o proprio documento carimba. Duas linhas a menos no relatorio sao duas chamadas de formatacao a
# menos, uma em cada um dos dois pontos. O apontamento que se media aqui so existia porque o relogio
# vazava; o zero de agora e o valor certo. Veja `tests/test_relogio_do_produto.py`, que prende a
# propriedade, e o corpo da PR, que registra o motivo.
# OS PONTOS 5 E 6 (o dossie em PDF e em Word) SOBEM NA E3a, de 227 para 372 e 363, e a subida e a
# MESMA mudanca de camada de sempre -- a terceira vez que esta tabela a registra. O dossie passou a
# gravar o par `{chave, args}` ao lado de cada texto, e `audit_report` passou a renderizar DO IRMAO:
# cada criterio, cada item do checklist, cada achado, cada dimensao de aptidao, cada motivo de parecer
# e cada evento da trilha agora chamam `mensagens.render` COM o idioma da analise, e cada numero dentro
# dessas frases chama `formato` na LEITURA em vez de ter sido escrito na gravacao.
#
# OS DOIS NAO SOBEM IGUAL (372 contra 363), e isso e esperado e nao ruido: o PDF imprime a tabela da
# trilha e a de reproducao com quebra de pagina, e o DOCX monta o rodape por uma porta diferente -- os
# dois ja diferiam antes (283 contra 302 nos pontos do resumo) pelo mesmo tipo de razao. O que o caso
# afirma e que o idioma CHEGA a todos, e os dois chegam.
#
# E OS OUTROS NOVE NAO SE MEXEM, que e o que mostra que a subida nao e do instrumento: a E3a nao toca
# conclusao de negocio, nem painel, nem ficha -- ela toca o dossie, e so os pontos do dossie sobem.
#
# O PONTO 9 (o pacote do Power BI) SOBE NA E2b, de 129 para 152, e a subida e a MESMA mudanca de camada
# de sempre -- a quarta vez que esta tabela a registra, e a unica que se move nesta PR. O LEIA-ME do
# pacote passou a sair por CHAVE DE CATALOGO: as 19 linhas que ele imprime (18 mais a nova) chamam
# `mensagens.t` COM o idioma da analise em vez de serem literal no sitio, as duas linhas do comentario
# da consulta chamam o mesmo, e a contagem de medidas passou a chamar `formato.numero` tambem com ele.
# Os OUTROS DEZ ficam exatamente onde estavam, e e isso que mostra que a subida nao e do instrumento:
# a E2b toca o pacote do Power BI e mais nada.
CHAMADAS_POR_PONTO = {
    "1": 644, "2": 644, "3": 283, "4": 302, "5": 372, "6": 363, "7": 3, "8": 126, "9": 152,
    "10": 0, "11": 127,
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

    Motivo esperado, se falhar: o painel parou de receber o idioma.

    ATE `84b2dd1` esta prosa dizia que o painel NAO usava o idioma para texto, "porque a superficie de
    painel e o passo 8 ou 9", e que a trilha o alcancava so para ninguem inventar um segundo caminho
    depois. A E2a tornou a frase falsa: o idioma agora governa o recorte de catalogo embutido, o
    cromo que o `painel.jsx` renderiza e o `lang` do `<html>`. O que este caso mede continua sendo o
    MESMO -- que o idioma da analise chega ao payload --, e ele continua valendo sem o visualizador
    compilado, que e o motivo de ele olhar o payload e nao o HTML. Quem mede o texto e
    `tests/test_painel_html_por_idioma.py`.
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


# ================================================================================================
# (e) A TELA IMPRIME O QUE O DOCUMENTO IMPRIME
# ================================================================================================

# Os sete nomes de campo BRUTO de enum do dossie, derivados de `CAMPO_GRAVADO` -- nunca escritos.
CAMPOS_BRUTOS = tuple(sorted({rotulo for rotulo, _codigo in CAMPO_GRAVADO.values()}))

# Leitura de campo bruto no JSX que continua PERMITIDA, com arquivo, contagem e motivo. Nasce com UMA
# entrada e ela e medida: `conciliacao.colunas[].status` e classificacao LEGADA (`StatusLegado`), que
# o backend ainda entrega como texto solto sem codigo nenhum -- ela nao e enum do dossie e nao tem
# `*_texto` para ler.
PERMITIDOS_NO_JSX = {
    ("AuditPage.jsx", "status"): (
        1,
        "`conciliacao.colunas[].status` e classificacao LEGADA, entregue como TEXTO SOLTO sem codigo: "
        "ela nao esta em `rotulos_auditoria.ENUMS`, nao passa por `_normalizar_dossie` e por isso nao "
        "tem irmao `*_texto` para ler. O componente que a mostra e `StatusLegado`, separado de "
        "`Status` justamente por isso.",
        "passo de UI: quando a conciliacao devolver codigo, ela ganha `*_texto` e esta entrada sai"),
}

# A PARTICAO DO FRONTEND E TOTAL: todo arquivo ou e varrido como tela do DOSSIE, ou esta declarado
# aqui com CONTAGEM EXATA e motivo. Sem isto, restringir a varredura ao `AuditPage.jsx` seria outra
# lista a mao um nivel acima -- o defeito desta serie mudado de lugar.
#
# Os tres arquivos abaixo usam os MESMOS NOMES para coisas diferentes, e isso esta medido: `situacao`
# de meta, `severidade` de aviso, `situacao` de atualizacao de pergunta e `status` de resposta HTTP.
# Nenhum deles e enum do dossie, nenhum vem de `_normalizar_dossie`, e dar `*_texto` a eles seria
# inventar campo que o backend nao manda.
FORA_DO_DOSSIE = {
    ("App.jsx", "situacao"): (
        6, "`status.situacao` de META (verde/amarelo/vermelho, de `acompanhamento.target_status`) e "
           "`item.situacao` do estado de uma pergunta na atualizacao guiada. Nenhum dos dois e enum "
           "do dossie de auditoria."),
    ("App.jsx", "severidade"): (
        16, "a severidade de AVISO da tela (`critico`/`atencao`/`info`), que vem de `delivery`, de "
            "`profiler` e de `negocio.role_warnings`. Homonimo do enum `severidade` do dossie, e "
            "coisa diferente -- e o proprio `rotulos_auditoria` ja registra que homonimo nao se "
            "deduplica."),
    ("App.jsx", "relevancia"): (
        3, "a relevancia de um FOCO sugerido (`insights.py`), que a tela mostra fora da pagina de "
           "auditoria. O enum `relevancia` do dossie e lido so em `AuditPage.jsx`, por `*_texto`."),
    ("painel.jsx", "situacao"): (
        2, "a mesma `status.situacao` de META do `App.jsx`, no painel HTML exportado. O painel nao "
           "mostra dossie nenhum."),
    ("api.js", "status"): (
        3, "o `status` da RESPOSTA HTTP (`response.status`). Nao tem nada a ver com enum."),
}


def _acessos_no_jsx(texto: str) -> list[tuple[str, int]]:
    """Acesso de membro aos campos brutos de enum, por linha. Leitura a mao, declarada como tal.

    ACESSO SOBRE CONSTANTE DO PROPRIO MODULO NAO CONTA, e a regra e derivada do nome: um receptor
    todo em MAIUSCULA e tabela escrita no componente (`PIOR_CASO.situacao`, `TOM.severidade`), e nao
    campo de payload. Sem esta regra, a guarda reprovaria a tabela que ela propria existe para
    sustentar -- e guarda que grita no legitimo acaba desligada.
    """
    achados: list[tuple[str, int]] = []
    for numero, linha in enumerate(texto.split("\n"), 1):
        limpa = re.sub(r"//.*", "", linha) if "://" not in linha else linha
        for campo in CAMPOS_BRUTOS:
            # Acesso de MEMBRO: um identificador, o ponto e o campo. A primeira versao exigia que
            # o caractere ANTES do ponto nao fosse identificador, que e o contrario de acesso de
            # membro -- e a varredura nao achava nada, nem o permitido declarado.
            for achado in re.finditer(r"([A-Za-z0-9_$]*[A-Za-z0-9_$)\]])\.(" + re.escape(campo)
                                      + r")(?![A-Za-z0-9_])", limpa):
                receptor = achado.group(1)
                if receptor.isupper() and receptor.replace("_", "").isalpha():
                    continue
                achados.append((achado.group(2), numero))
    return achados


def test_o_jsx_nao_le_mais_campo_bruto_de_enum():
    """(e1) DO ACEITE: contrato DERIVADO sobre o JSX, com a lista de permitidos medida.

    Motivo esperado, se falhar: um componente voltou a imprimir o rotulo GRAVADO. Era o estado de
    `AuditPage.jsx` antes desta PR, e o dano estava medido: tela e documento afirmando vereditos
    diferentes para o mesmo dossie.

    A lista de campos e DERIVADA de `identidade.CAMPO_GRAVADO`: enum novo entra sozinho na varredura.
    A versao anterior desta classe de guarda era uma lista de dois nomes escrita a mao, e foi
    exatamente isso que deixou seis sitios de fora no passo 4.
    """
    contadas: dict[tuple[str, str], int] = {}
    for caminho in sorted(FRONTEND.glob("*.jsx")) + sorted(FRONTEND.glob("*.js")):
        for campo, _linha in _acessos_no_jsx(caminho.read_text(encoding="utf-8")):
            contadas[(caminho.name, campo)] = contadas.get((caminho.name, campo), 0) + 1
    nao_declarados = sorted(chave for chave in contadas
                            if chave not in PERMITIDOS_NO_JSX and chave not in FORA_DO_DOSSIE)
    assert not nao_declarados, (
        "leitura(s) de campo bruto de enum no JSX fora de toda declaracao:\n"
        + "".join(f"  {arquivo}: .{campo}\n" for arquivo, campo in nao_declarados)
        + "\nA tela do dossie le `*_texto`, que e o MESMO texto que o documento imprime. Campo bruto "
          "na tela faz os dois poderem divergir, e e o auditor que assina olhando a tela. Se o nome e "
          "HOMONIMO (outra coisa com o mesmo nome), declare em FORA_DO_DOSSIE com a contagem."
    )
    erradas = {chave: (contadas.get(chave, 0), item[0])
               for chave, item in {**PERMITIDOS_NO_JSX, **FORA_DO_DOSSIE}.items()
               if contadas.get(chave, 0) != item[0]}
    assert not erradas, f"contagem declarada que nao fecha (achada, declarada): {erradas}"
    for chave, (_quantas, motivo, saida) in sorted(PERMITIDOS_NO_JSX.items()):
        assert len(motivo) > 80, f"{chave}: motivo curto demais"
        assert len(saida) > 20, f"{chave}: sem condicao de saida escrita"
    for chave, (_quantas, motivo) in sorted(FORA_DO_DOSSIE.items()):
        assert len(motivo) > 60, f"{chave}: motivo curto demais"
    # E o `AuditPage.jsx` -- a UNICA tela que mostra dossie -- nao tem leitura bruta alem da legada.
    da_tela = {chave for chave in contadas if chave[0] == "AuditPage.jsx"}
    assert da_tela <= set(PERMITIDOS_NO_JSX), (
        f"leitura bruta nova na tela do dossie: {sorted(da_tela - set(PERMITIDOS_NO_JSX))}"
    )


def test_a_varredura_do_jsx_acha_o_que_tem_de_achar():
    """PISO DE CEGUEIRA de (e1): varredura que nao acha nada passa verde com a tela inteira errada.

    Os canarios sao os irmaos `*_texto` que a tela agora le: se a varredura parou de enxergar acesso
    de membro, ela nao os acha, e e isso que denuncia.
    """
    texto = (FRONTEND / "AuditPage.jsx").read_text(encoding="utf-8")
    for campo in CAMPOS_BRUTOS:
        esperado = f".{campo}_texto"
        if campo == "status":
            continue  # `status_texto` existe, mas `status` tambem e campo legado: canario a parte
        assert esperado in texto, (
            f"a tela nao le `{esperado}`; ou ela voltou ao campo bruto, ou este enum sumiu do JSX"
        )
    assert ".status_texto" in texto, "a tela nao le `status_texto`"
    # E a varredura ACHA o permitido declarado: se ela nao achasse, a contagem do caso acima fecharia
    # por cegueira.
    assert _acessos_no_jsx(texto), "a varredura nao achou nenhum acesso de membro; ela esta cega"


def test_o_e2e_nao_ficou_preso_ao_campo_bruto():
    """(e3) DO ACEITE: o e2e compara `situacao_texto`, e nao `situacao`.

    Motivo esperado, se falhar: alguem voltou a comparar a tela com o rotulo gravado. O e2e passaria
    a afirmar o contrario do aceite -- que a tela mostra o campo cru.
    """
    texto = JORNADA.read_text(encoding="utf-8")
    assert "dossie.parecer.situacao_texto" in texto, (
        "o e2e nao compara mais a tela com `situacao_texto`"
    )
    cru = re.findall(r"parecer\.situacao(?!_texto)(?![A-Za-z0-9_])", texto)
    assert not cru, (
        f"o e2e voltou a comparar com o campo cru `parecer.situacao` ({len(cru)} ocorrencia(s))"
    )


# ------------------------------------------------------------------------------------------------
# (e4) O ORACULO DE SAIDA: o que a tela IMPRIME sob divergencia.
#
# A pergunta de (e1) e "de que FORMA o JSX le o campo". A pergunta daqui e "o que sai na tela", e e
# por isso que as tres formas de leitura que (e1) nao ve ficam vermelhas aqui: todas elas imprimem o
# rotulo gravado, e sob divergencia o rotulo gravado NAO e o texto do codigo.
#
# O renderizador e `react-dom/server` sobre o JSX compilado por `esbuild` -- as duas ja sao
# dependencias do projeto, entao nao ha toolchain nova. O roteiro vive em
# `frontend/prova/oraculo_da_tela.mjs` e DERIVA do proprio JSX quais componentes de aba renderizar.
# ------------------------------------------------------------------------------------------------

ORACULO = RAIZ / "frontend" / "prova" / "oraculo_da_tela.mjs"
MODULOS_DO_NODE = RAIZ / "frontend" / "node_modules"

# O rotulo GRAVADO que nenhuma tabela conhece. Ele e a SENTINELA: sob divergencia, ele nao pode
# aparecer em nenhum componente da tela, porque o que a tela imprime tem de sair do CODIGO.
SENTINELA = "ROTULO_GRAVADO_QUE_NAO_PODE_APARECER"

sem_renderizador = pytest.mark.skipif(
    shutil.which("node") is None or not (MODULOS_DO_NODE / "react-dom").is_dir()
    or not (MODULOS_DO_NODE / "esbuild").is_dir(),
    reason="node ou as dependencias da interface indisponiveis")


def _rodar_oraculo(jsx: Path, dossie: dict, tmp_path: Path) -> dict[str, str]:
    """Os componentes de aba renderizados a partir daquele JSX com aquele dossie."""
    cena = tmp_path / "cena.json"
    cena.write_text(json.dumps({"dossie": dossie}, ensure_ascii=False), encoding="utf-8")
    saida = subprocess.run(["node", str(ORACULO), str(jsx), str(cena)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    assert saida.returncode == 0, f"o oraculo de saida estourou:\n{saida.stderr[-3000:]}"
    return json.loads(saida.stdout)["componentes"]


class Cofre(NamedTuple):
    """Um dossie de verdade ja gerado, com a leitura do servico disponivel para cada cena."""

    service: object
    analise_id: str
    gravado: dict

    def lido(self, mutar=None) -> dict:
        """O dossie COMO A TELA O RECEBE, depois de mutar o que esta gravado no cofre.

        A leitura passa pelo servico de proposito: e `get_dossier` que acrescenta os irmaos `*_texto`,
        pela mesma funcao que o documento usa. Montar o dossie a mao aqui mediria a minha montagem.
        """
        import copy

        gravado = copy.deepcopy(self.gravado)
        if mutar is not None:
            mutar(gravado)
        self.service.require_vault().write_json(f"auditorias/{self.analise_id}", gravado)
        return self.service.get_dossier(self.analise_id)


@pytest.fixture(scope="module")
def cofre() -> Cofre:
    """Gera UMA analise com dossie e a deixa disponivel para as cenas, que mutam o cofre e releem.

    Caro de montar (analise completa, com estatistica e grafico), entao e de modulo; cada cena faz a
    sua mutacao sobre uma copia e le de novo.
    """
    import tempfile

    import golden_documentos as golden
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    monkeypatch = pytest.MonkeyPatch()
    try:
        golden.congelar(monkeypatch)
        raiz = Path(tempfile.mkdtemp(prefix="safe-analytics-oraculo-"))
        service = Service(raiz / "drive" / "workspace")
        service.vault = Vault.create(service.workspace, golden.FRASE)
        fonte = golden.base_negocio(raiz / "base.csv")
        doc = service.create("Negocio", {"tipo": "arquivo", "caminho": str(fonte)}, {})
        service.ask(doc["id"], {"tipo": "variacao", "medida": {"funcao": "soma", "coluna": "valor_venda"},
                                "grupo": "categoria", "data": "data_venda"})
        service.generate_dossier(doc["id"])
        gravado = service.require_vault().read_json(f"auditorias/{doc['id']}")
        return Cofre(service, doc["id"], gravado)
    finally:
        monkeypatch.undo()


def _trocar_todo_rotulo_gravado(gravado: dict) -> int:
    """Poe a SENTINELA no rotulo gravado de todo sitio de enum, deixando o CODIGO intacto.

    E a cena que a bateria do passo 4 planta: rotulo gravado diferente do codigo. O codigo fica, de
    proposito -- e justamente porque ele continua valido que a tela TEM de imprimir o texto dele.
    """
    from safe_analytics.service import _sitios_de_identidade

    sitios = 0
    for _caminho, item, enum in _sitios_de_identidade(gravado):
        if not isinstance(item, dict) or not item:
            continue
        campo_do_rotulo, _campo_do_codigo = CAMPO_GRAVADO[enum]
        item[campo_do_rotulo] = SENTINELA
        sitios += 1
    return sitios


@pytest.fixture(scope="module")
def dossie_divergente(cofre) -> dict:
    """O dossie lido pela tela com o rotulo GRAVADO diferente do codigo em todo sitio de enum."""
    contados = []
    lido = cofre.lido(lambda gravado: contados.append(_trocar_todo_rotulo_gravado(gravado)))
    assert contados and contados[0] >= 8, (
        f"so {contados} sitio(s) de enum no dossie sintetico; a cena ficou fraca"
    )
    return lido


@sem_renderizador
def test_a_cena_do_oraculo_e_mesmo_divergente(cofre, dossie_divergente):
    """PISO DE CEGUEIRA DA CENA, e ele vem antes: sem a sentinela GRAVADA, o oraculo passa vazio.

    Um oraculo que proibe uma string so e prova se a string estiver plantada: se a mutacao do cofre
    deixar de pegar, o dossie volta a ser o normal, nenhum componente imprime a sentinela e o caso
    abaixo fica VERDE sem ter medido nada. Foi o que aconteceu na primeira versao deste instrumento.
    """
    gravado = cofre.service.require_vault().read_json(f"auditorias/{cofre.analise_id}")
    assert SENTINELA in json.dumps(gravado, ensure_ascii=False), (
        "a sentinela nao esta no dossie GRAVADO: a cena nao foi plantada e o oraculo mediria o dossie "
        "normal, onde rotulo e codigo concordam."
    )
    # E o par esta DIVERGENTE: o codigo continua valido, entao o texto do codigo nao e a sentinela.
    assert dossie_divergente["parecer"]["codigo"] in ENUMS["situacao"], (
        "o codigo do parecer deixou de ser valido; a cena viraria 'valor nao reconhecido', em que a "
        "tela imprime o rotulo gravado DE PROPOSITO, e o oraculo acusaria o comportamento correto."
    )


@sem_renderizador
def test_a_tela_imprime_o_texto_do_codigo_e_nunca_o_rotulo_gravado(dossie_divergente, tmp_path):
    """(e4) DO ACEITE, por SAIDA: sob divergencia, nenhum componente imprime o rotulo gravado.

    Motivo esperado, se falhar: algum componente voltou a imprimir o campo bruto do dossie -- por
    acesso de membro, por desestruturacao, por chave calculada ou por espalhamento. (e1) so ve a
    primeira forma; aqui as quatro aparecem, porque a pergunta e o que SAI e nao como foi escrito.

    E o controle do outro lado vem junto: o texto do codigo tem de estar la. Sem ele, a tela poderia
    passar imprimindo nada -- e nada tambem nao contem a sentinela.
    """
    componentes = _rodar_oraculo(FRONTEND / "AuditPage.jsx", dossie_divergente, tmp_path)
    vazaram = sorted(nome for nome, texto in componentes.items() if SENTINELA in texto)
    assert not vazaram, (
        f"componente(s) que imprimem o ROTULO GRAVADO sob divergencia: {vazaram}. Sob rotulo gravado "
        "diferente do codigo, a tela passa a afirmar um veredito diferente do documento -- e e o "
        "auditor que assina a revisao olhando a tela. Leia `*_texto`, que sai da mesma funcao que o "
        "documento usa."
    )
    do_codigo = para_documento({"situacao": SENTINELA,
                                "codigo": dossie_divergente["parecer"]["codigo"]}, "situacao")
    assert do_codigo in componentes["Summary"], (
        f"a sintese nao imprime o texto do codigo ({do_codigo!r}). Oraculo que so proibe a sentinela "
        "fica verde com a tela em branco."
    )


@sem_renderizador
def test_o_bloco_da_divergencia_avisa_que_o_valor_gravado_nao_foi_reconhecido(cofre, tmp_path):
    """O A5 DA AUDITORIA, medido e preso: o aviso volta ao bloco "Como resolver a divergencia".

    O QUE ESTAVA ERRADO, medido antes de consertar: com codigo de reproducao nao reconhecido E
    `diagnostico.causa` presente, o bloco imprimia `{g.causa || p.status_texto}` -- e `causa` ganha o
    `||`, entao `status_texto`, que e quem carrega o aviso desde o passo 6, nao saia. Antes do passo 6
    o bloco dizia (`desconhecido(...) ? ` · ${AVISO_NAO_RECONHECIDO}` : ""`); depois, parou de dizer.
    Medido na cena: AVISO no bloco = False, CAUSA no bloco = True.

    POR QUE ESTE CASO NAO E O QUE JA EXISTIA. `tests/test_contrato_auditoria.py` cobra que a string
    `AVISO_NAO_RECONHECIDO` EXISTA no arquivo -- e ela existia, no `title` de um `<span>`. Tooltip nao
    e aviso: ninguem imprime, e leitor de tela nem sempre anuncia. Aqui a pergunta e o que a tela
    IMPRIME, e o oraculo so devolve TEXTO (atributo fica de fora por construcao), entao a distincao e
    estrutural e nao depende de quem escreve o caso.
    """
    from safe_analytics.identidade import AVISO_NAO_RECONHECIDO

    def plantar(gravado: dict) -> None:
        paineis = gravado["reprodutibilidade"]["paineis"]
        assert paineis, "o dossie sintetico nao tem painel de reproducao"
        # O rotulo gravado que nenhuma tabela conhece E a condicao: o codigo e DERIVADO do rotulo na
        # leitura, entao trocar so o codigo nao produz a cena -- a normalizacao o recalcularia.
        campo_do_rotulo, campo_do_codigo = CAMPO_GRAVADO["reproducao"]
        paineis[0][campo_do_rotulo] = "ROTULO_QUE_NENHUMA_TABELA_CONHECE"
        paineis[0].pop(campo_do_codigo, None)
        paineis[0]["diagnostico"] = {"codigo": "desatualizado",
                                     "causa": "CAUSA_SINTETICA_DO_DIAGNOSTICO"}

    cena = cofre.lido(plantar)
    painel = cena["reprodutibilidade"]["paineis"][0]
    assert AVISO_NAO_RECONHECIDO in (painel.get("status_texto") or ""), (
        "a cena nao ficou com o valor gravado nao reconhecido; o caso abaixo mediria outra coisa"
    )
    componentes = _rodar_oraculo(FRONTEND / "AuditPage.jsx", cena, tmp_path)
    bloco = componentes["Summary"]
    assert "CAUSA_SINTETICA_DO_DIAGNOSTICO" in bloco, (
        "a causa do diagnostico deixou de ser impressa; a cena nao esta medindo o bloco certo"
    )
    assert AVISO_NAO_RECONHECIDO in bloco, (
        "o bloco da divergencia imprime a causa do diagnostico e NAO diz que o valor gravado nao foi "
        "reconhecido. Quem le o bloco conclui que o painel divergiu por um motivo conhecido, quando "
        "na verdade o valor gravado nem foi reconhecido. O aviso tem de vir do irmao `*_texto`, que e "
        "a mesma fonte do documento -- nao escreva a frase de novo aqui."
    )


# As quatro cenas da auditoria, cada uma reintroduzindo a leitura do rotulo GRAVADO numa forma de
# escrita diferente. O trecho trocado e o MESMO nas quatro: o `<strong>` que imprime a situacao.
#
# A primeira e o CONTROLE -- a unica que (e1) pega. As outras tres sao as que passavam verdes, e sao
# as que justificam este oraculo existir.
TRECHO_DA_SITUACAO = """        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          {o.situacao_texto}
        </strong>"""
CENAS_DO_ORACULO = {
    "acesso de membro": """        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          {o.situacao}
        </strong>""",
    "desestruturacao": """        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          {(({ situacao }) => situacao)(o)}
        </strong>""",
    "chave calculada": """        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          {o["situa" + "cao"]}
        </strong>""",
    "espalhamento com desestruturacao na assinatura": """        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          <Veredito {...o} />
        </strong>""",
}


@sem_renderizador
@pytest.mark.parametrize("cena", sorted(CENAS_DO_ORACULO))
def test_bateria_do_oraculo_de_saida(dossie_divergente, tmp_path, cena):
    """CADA UMA DAS QUATRO CENAS DA AUDITORIA FICA VERMELHA, e tres delas (e1) nao ve.

    Guarda nova vem com a bateria que a derruba: um oraculo que nao reprovasse a regressao estaria
    concordando com qualquer tela. As cenas sao sinteticas e ficam em arquivo temporario -- o JSX do
    repositorio nao e tocado.
    """
    fonte = (FRONTEND / "AuditPage.jsx").read_text(encoding="utf-8")
    assert TRECHO_DA_SITUACAO in fonte, (
        "o trecho que imprime a situacao mudou de forma: a bateria perdeu o fio e as cenas abaixo nao "
        "estariam medindo a regressao que elas existem para medir. Conserte as cenas no mesmo commit."
    )
    mutado = fonte.replace(TRECHO_DA_SITUACAO, CENAS_DO_ORACULO[cena], 1)
    if cena.startswith("espalhamento"):
        mutado += "\nfunction Veredito({ situacao }) {\n  return <>{situacao}</>;\n}\n"
    alvo = tmp_path / "AuditPageMutado.jsx"
    alvo.write_text(mutado, encoding="utf-8")
    componentes = _rodar_oraculo(alvo, dossie_divergente, tmp_path)
    assert SENTINELA in componentes.get("Summary", ""), (
        f"a cena {cena!r} reintroduz a leitura do rotulo GRAVADO e o oraculo NAO a pegou. Reprovar "
        "pela forma errada, ou nao reprovar, torna este instrumento uma guarda que concorda com "
        "qualquer tela."
    )


# ------------------------------------------------------------------------------------------------
# (e2) A FIXTURE COM O PAR DIVERGENTE: tela e documento tem de dizer a MESMA coisa.
# ------------------------------------------------------------------------------------------------
TEXTO_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"


def _textos_do_docx(caminho: Path) -> list[str]:
    from xml.etree import ElementTree

    with zipfile.ZipFile(caminho) as pacote:
        arvore = ElementTree.fromstring(pacote.read("word/document.xml"))
        return [no.text or "" for no in arvore.iter(TEXTO_W)]


@pytest.mark.parametrize("enum", sorted(ENUMS))
def test_o_texto_da_tela_e_o_do_documento_para_cada_enum(enum):
    """(e2) DO ACEITE: o irmao `*_texto` e EXATAMENTE o que `para_documento` escreve.

    A cena e a que a bateria do passo 4 planta: rotulo GRAVADO diferente do codigo. Com ela, a versao
    anterior da tela imprimia uma coisa e o documento outra.

    Motivo esperado, se falhar: o irmao deixou de sair pela mesma funcao do documento -- e ai os dois
    voltam a poder divergir.
    """
    from safe_analytics.service import _acrescentar_texto

    campo_do_rotulo, campo_do_codigo = CAMPO_GRAVADO[enum]
    for codigo in list(ENUMS[enum]) + ["codigo_que_ninguem_conhece"]:
        item = {campo_do_rotulo: "Texto Que Nenhuma Tabela Conhece", campo_do_codigo: codigo}
        dossie = _dossie_com(enum, item)
        _acrescentar_texto(dossie, formato.IDIOMA_PADRAO)
        achado = _item_do_sitio(dossie, enum)
        assert achado[campo_do_rotulo + "_texto"] == para_documento(item, enum), (
            f"{enum}/{codigo}: o irmao `*_texto` nao e o texto do documento"
        )


def _dossie_com(enum: str, item: dict) -> dict:
    """Um dossie minimo com UM sitio daquele enum preenchido. Cena sintetica, sem dado real."""
    campo_do_rotulo, _ = CAMPO_GRAVADO[enum]
    por_enum = {
        "situacao": lambda: {"parecer": item},
        "decisao": lambda: {"parecer": {}, "revisao": item},
        "checklist": lambda: {"parecer": {}, "checklist": [item]},
        "reproducao": lambda: {"parecer": {}, "reprodutibilidade": {"paineis": [item]}},
        "relevancia": lambda: {"parecer": {}, "resultados": [item]},
        "avaliacao": lambda: {"parecer": {}, "criterios_analise": [item]},
        "severidade": lambda: {"parecer": {}, "pontos": [item]},
        "faixa": lambda: {"parecer": {}, "aptidao": item},
    }
    return por_enum[enum]()


def _item_do_sitio(dossie: dict, enum: str) -> dict:
    """O item daquele enum de volta, pela MESMA lista que o normalizador percorre."""
    from safe_analytics.service import _sitios_de_identidade

    for _caminho, item, outro in _sitios_de_identidade(dossie):
        if outro == enum and isinstance(item, dict) and item:
            return item
    raise AssertionError(f"o dossie sintetico nao tem sitio de {enum}")


# O criterio do selo: NOME DE CAMPO terminado em `_texto` dentro do JSON gravado. O `":` no fim e o
# que faz dele nome de campo e nao valor.
#
# ERA MAIS LARGO E A AUDITORIA MEDIU O CUSTO (achado A6): o criterio antigo partia o JSON por aspas e
# reprovava QUALQUER pedaco terminado em `_texto`, valor incluido. Numa base com uma coluna chamada
# `comentario_texto` -- nome plausivel de coluna de comentario --, o dossie grava o nome da coluna como
# VALOR, e o criterio acusava quatro vazamentos onde nao houve nenhum. Falso positivo de guarda custa
# confianca: a guarda reprova nomeando um "campo" que nao existe, e quem ve isso uma vez desliga a
# guarda na segunda.
CAMPO_DE_TEXTO = re.compile(r'"([^"]*_texto)"\s*:')


def _campos_de_texto_gravados(gravado: dict) -> list[str]:
    """Os NOMES DE CAMPO terminados em `_texto` dentro do JSON gravado. Vazio quando nada vazou."""
    return sorted(set(CAMPO_DE_TEXTO.findall(json.dumps(gravado, ensure_ascii=False))))


def test_o_selo_pega_vazamento_de_verdade_e_poupa_nome_de_coluna_do_cliente():
    """A PROPRIEDADE DO CRITERIO, pela MESMA funcao que o selo usa.

    Estreitar guarda sem bateria e como afrouxa-la: o que sustenta o criterio novo nao e a prosa acima,
    e o fato de que o vazamento de verdade continua vermelho. As duas cenas sao sinteticas.
    """
    vazou = {"parecer": {"situacao": "Apta", "codigo": "apta", "situacao_texto": "Apta"}}
    assert _campos_de_texto_gravados(vazou) == ["situacao_texto"], (
        "o criterio estreito deixou de pegar o vazamento de verdade: `*_texto` COMO CAMPO dentro do "
        "dossie gravado e exatamente o que o selo existe para proibir."
    )
    # E o nome de coluna do cliente, que viaja como VALOR, nao e vazamento nenhum.
    nao_vazou = {"tratamento": {"colunas": [{"coluna": "comentario_texto", "final": "comentario_texto"}]},
                 "escopo": {"colunas": ["comentario_texto"]}}
    assert _campos_de_texto_gravados(nao_vazou) == [], (
        "o criterio voltou a acusar nome de coluna do cliente como campo vazado"
    )


def test_o_texto_nao_e_gravado_no_cofre(analise_em_pseudo):
    """O irmao `*_texto` existe SO EM MEMORIA, e o selo do dossie vigia isso.

    Motivo esperado, se falhar: alguem pos `*_texto` dentro de `build_dossier`. O campo entraria no
    payload que o `sha256` cobre, o selo mudaria, a revisao do auditor se prenderia a outro hash e o
    golden dos seis dossies ficaria vermelho -- este caso reprova antes, nomeando o campo.
    """
    service, analise_id, _destino = analise_em_pseudo
    gravado = service.require_vault().read_json(f"auditorias/{analise_id}")
    achados = _campos_de_texto_gravados(gravado)
    assert not achados, (
        f"campo(s) `*_texto` DENTRO do dossie gravado: {sorted(set(achados))}. Eles sao de memoria: "
        "gravados, entram no payload do selo e mudam o `sha256` que a revisao do auditor assinou."
    )
    # E o dossie que SAI do servico tem os irmaos, pela mesma leitura que a tela usa.
    lido = service.get_dossier(analise_id)
    assert lido["parecer"].get("situacao_texto"), "o dossie lido nao traz `situacao_texto`"
