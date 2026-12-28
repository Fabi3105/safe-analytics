"""O MOTOR DO PSEUDO-IDIOMA, extraido do teste do resumo, mais UM GERADOR POR SUPERFICIE.

POR QUE O MOTOR SAIU DO TESTE. Ate esta PR ele morava dentro de
`tests/test_resumo_em_pseudo_idioma.py`, e isso era certo enquanto havia UMA superficie. Com cinco,
seria o mesmo defeito que `tests/recorte_do_resumo.py` ja conserta do outro lado: duas copias do mesmo
instrumento -- ainda que iguais no dia em que sao escritas -- deixariam uma delas envelhecer sem nada
ficar vermelho. O motor e UM, e cada superficie traz so o que e dela: como PRODUZIR o artefato e como
EXTRAIR os nos de texto dele.

O QUE O MOTOR FAZ, em uma frase: monta em memoria um catalogo `xx` a partir do `pt-BR.json` envolvendo
CADA SEGMENTO LITERAL de cada mensagem -- dentro de cada ramo de `plural` e de `select` -- em
`[xx:` ... `]`, registra `xx` em `formato.CONVENCOES` e em `mensagens.CATALOGOS`, e gera o artefato
pedido com `idioma=xx` e relogio congelado. Um literal esquecido no fonte aparece como no EM
PORTUGUES, sem envelope. E exatamente o acidente que o pseudo-idioma existe para pegar.

O CANARIO E A PARTE QUE NAO PODE FALTAR, e ele e obrigacao do motor e nao de cada teste: gerador que
nao acha texto nenhum REPROVA ALTO, com o nome da superficie, em vez de devolver vazio. "Verde a
vazio" e a forma de defeito que esta serie ja pagou mais de uma vez -- uma prova que nao toca o
artefato passa com o artefato errado --, e por isso a contagem de folhas e conferida DENTRO de
`gerar`, antes de qualquer teste ver o resultado. Veja `PISO_DE_FOLHAS` e
`tests/test_superficies_em_pseudo_idioma.py::test_cada_gerador_aborta_quando_o_artefato_nao_tem_texto`.

AS BASES SAO AS DO GOLDEN, derivadas -- nunca uma lista propria. Lista propria se separaria do golden
em silencio no dia em que uma base nova entrasse: ela ficaria no golden (comparada byte a byte em
portugues) e FORA desta particao (sem nada dizendo se o texto dela vem do catalogo), que e o furo que
o pseudo-idioma existe para fechar.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NamedTuple

import golden_documentos as golden
from safe_analytics import formato, mensagens

RAIZ = Path(__file__).resolve().parents[1]

PSEUDO = "xx"
ABRE = "[xx:"
FECHA = "]"
# O envelope pode atravessar QUEBRA DE LINHA, e por isso `DOTALL`. O PDF quebra a linha no meio da
# frase -- uma frase do catalogo vira tres ou quatro nos de texto, e `[xx:` fica num no e `]` em
# outro. Classificar no a no acusaria `da inércia.]` como texto fora do catalogo, que e um defeito do
# INSTRUMENTO e nao do produto. Entao a remocao do envelope roda sobre a sequencia INTEIRA do
# entregavel, juntada por quebra de linha, e o que sobra e que e partido em pedacos.
ENVELOPE = re.compile(re.escape(ABRE) + r".*?" + re.escape(FECHA), re.DOTALL)


# ================================================================================================
# O CATALOGO `xx`, derivado do `pt-BR` em memoria
# ================================================================================================

def serializar(nos: list, envolver: bool) -> str:
    """A mensagem de volta em texto, com cada SEGMENTO LITERAL envolvido em `[xx: ... ]`.

    Envolver a mensagem inteira nao serviria: uma frase montada de catalogo mais literal esquecido
    sairia `[xx:...portugues...]` e passaria por classificada. Envolvendo SEGMENTO a SEGMENTO, e
    dentro de cada ramo de plural e de select, o pedaco que nao vem do catalogo fica nu no artefato.
    """
    partes = []
    for no in nos:
        if isinstance(no, mensagens._Literal):
            partes.append(f"{ABRE}{no.texto}{FECHA}" if envolver and no.texto else no.texto)
        elif isinstance(no, mensagens._Argumento):
            partes.append("{" + no.nome + "}")
        elif isinstance(no, mensagens._Contagem):
            partes.append("#")
        elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
            tipo = "plural" if isinstance(no, mensagens._Plural) else "select"
            ramos = " ".join(f"{chave}{{{serializar(corpo, envolver)}}}"
                             for chave, corpo in no.ramos.items())
            partes.append("{" + f"{no.nome}, {tipo}, {ramos}" + "}")
    return "".join(partes)


def catalogo_pseudo() -> mensagens.Catalogo:
    """O catalogo `xx`: o `pt-BR` com cada segmento literal envolvido."""
    base = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    envolvidas = {chave: serializar(mensagens.analisar(texto), True)
                  for chave, texto in base.mensagens.items()}
    return mensagens.Catalogo(PSEUDO, envolvidas, {mensagens.SUPERFICIE_DO_RESUMO: []})


def nomes_de_argumento(nos: list) -> set[str]:
    """Os nomes de argumento de uma mensagem analisada, ramo a ramo."""
    achados: set[str] = set()
    for no in nos:
        if isinstance(no, (mensagens._Argumento, mensagens._Contagem)):
            achados.add(no.nome)
        elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
            achados.add(no.nome)
            for corpo in no.ramos.values():
                achados |= nomes_de_argumento(corpo)
    return achados


# A CONVENCAO DO PSEUDO-IDIOMA, e ela e DISTINTA da do portugues de proposito.
#
# ATE A PR #13 ELA ERA COPIA do `pt-BR`, com a justificativa de que "o pseudo-idioma existe para medir
# TEXTO". A justificativa estava errada, e o preco esta medido: `negocio._num`/`_pct` formatam o numero
# SEM idioma e gravam a string pronta (`"1.234,5"`) dentro de `mensagens[campo].args`, no cofre. Com a
# convencao copiada, numero gravado em portugues e numero escrito no idioma da renderizacao tem a MESMA
# cara, e a prova nao consegue distinguir os dois.
#
# O `carimbo` fica IGUAL ao do portugues: ele e carimbo tecnico em ISO (decisao do dono de 2026-12-15),
# e muda-lo aqui mediria outra coisa.
CONVENCAO_DO_PSEUDO = formato.Convencao(
    milhar="_", decimal="'", data="%Y.%m.%d", data_hora="%Y.%m.%d %H:%M",
    carimbo="%Y-%m-%d %H:%M:%S", csv_separador=";", csv_decimal="'", csv_bom=True,
    # O pseudo-idioma NAO agrupa sempre, e isso e escolha do instrumento: ele existe para medir TEXTO,
    # e o agrupamento por convencao de idioma tem prova propria. O campo e OBRIGATORIO -- `Convencao`
    # nao tem padrao, de proposito --, e este `False` e a resposta dele, escrita em voz alta.
    agrupa_sempre=False)


def registrar(monkeypatch) -> None:
    """Poe `xx` nas duas tabelas: a convencao de formato e o catalogo de mensagens."""
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO, CONVENCAO_DO_PSEUDO)
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO, catalogo_pseudo())


# ================================================================================================
# AS BASES, derivadas do golden
# ================================================================================================

# VAZIO, e isso e o estado de hoje: toda base do golden entra no pseudo-idioma. A tabela existe para
# que uma base que um dia nao possa entrar tenha de dizer POR QUE, em vez de sumir calada.
FORA_DO_PSEUDO_IDIOMA: dict[str, tuple[str, str]] = {}


def bases_do_pseudo_idioma() -> tuple:
    """As bases do golden que o pseudo-idioma gera: as do golden menos as declaradas fora."""
    return tuple(base for base in golden.BASES if base.nome not in FORA_DO_PSEUDO_IDIOMA)


# ================================================================================================
# OS GERADORES, UM POR SUPERFICIE
# ================================================================================================

class Geracao(NamedTuple):
    """O que uma base rendeu numa superficie: os nos por formato, mais o que o teste precisa."""

    nos: dict[str, list[str]]
    doc: dict
    colunas: list[str]
    valores: set[str]


class Gerador(NamedTuple):
    """Como produzir o artefato de uma superficie em `xx`, e como ler os nos de texto dele."""

    superficie: str
    # O que o gerador produz, em uma linha, para a mensagem do canario dizer o que faltou.
    artefato: str
    # `produzir(service, analise, destino)` devolve {rotulo do formato: lista de nos de texto}.
    produzir: object


# O PISO DE FOLHAS: abaixo disto o gerador REPROVA em vez de devolver vazio.
#
# O numero e UM de proposito, e nao uma estimativa do tamanho do artefato: o que este piso responde e
# "o gerador achou texto?", e qualquer numero maior que um seria um segundo pino, desta vez sem medida
# por tras. O tamanho de verdade de cada superficie e pinado por igualdade em
# `tests/test_superficies_em_pseudo_idioma.py`, que e onde ele tem instrumento.
PISO_DE_FOLHAS = 1


# As superficies cuja presenca por base e governada por `golden_documentos.Base.documentos`. O painel
# nao esta aqui: ele nao e documento do golden e e gerado para toda base.
DOCUMENTOS_GOVERNADOS_PELA_BASE = frozenset({mensagens.SUPERFICIE_DO_RESUMO, "relatorio", "dossie"})


class ArtefatoSemTexto(AssertionError):
    """O canario: o gerador rodou e nao achou folha de texto nenhuma."""


def _nos_de_documento(service, analise: str, destino: Path, nome: str, resumo: bool) -> dict:
    """Os nos de texto de um documento entregue, nos dois formatos, pelo extrator do golden."""
    achados: dict[str, list[str]] = {}
    for extensao in ("docx", "pdf"):
        service.build_report(analise, extensao, str(destino), nome, resumo=resumo)
        achados[extensao] = golden.sequencia(f"x.{extensao}", destino / f"{nome}.{extensao}")
    return achados


def _produzir_resumo(service, analise: str, destino: Path) -> dict:
    return _nos_de_documento(service, analise, destino, "resumo", True)


def _produzir_relatorio(service, analise: str, destino: Path) -> dict:
    return _nos_de_documento(service, analise, destino, "relatorio", False)


def _produzir_dossie(service, analise: str, destino: Path) -> dict:
    achados: dict[str, list[str]] = {}
    for extensao in ("docx", "pdf"):
        service.export_dossier(analise, extensao, str(destino), "dossie")
        achados[extensao] = golden.sequencia(f"x.{extensao}", destino / f"dossie.{extensao}")
    return achados


# O PAYLOAD DO PAINEL, no HTML exportado. O produto o grava num `<script type="application/json">`.
DADOS_DO_PAINEL = re.compile(r'<script id="dados" type="application/json">(.*?)</script>', re.DOTALL)


def _folhas_de_json(valor, achados: list[str]) -> None:
    """Toda folha de texto de uma estrutura de JSON, em profundidade."""
    if isinstance(valor, str):
        if valor.strip():
            achados.append(valor)
    elif isinstance(valor, dict):
        for item in valor.values():
            _folhas_de_json(item, achados)
    elif isinstance(valor, (list, tuple)):
        for item in valor:
            _folhas_de_json(item, achados)


def _produzir_painel(service, analise: str, destino: Path) -> dict:
    """O painel exportado, lido SEM NAVEGADOR -- e a fronteira esta escrita, nao suposta.

    O que esta prova alcanca e o PAYLOAD que o produto grava no HTML: titulo, legenda, unidade e as
    conclusoes, que e justamente o texto que o painel renderiza. O que ela NAO alcanca e o cromo que
    o `painel.jsx` desenha em tempo de execucao -- isso precisaria de navegador, e navegador nao entra
    nesta suite (o CI nao roda e2e de proposito: la ele reprovaria por ambiente e nao por defeito).
    O cromo tem pino proprio, de FONTE, em `tests/pinos_painel.py`.
    """
    from safe_analytics import exportacao, sigilo

    doc = service._load(analise)
    idioma = mensagens.idioma_da_analise(doc)
    view = sigilo.protect_view(service._readable(doc), doc.get("minimo_celula", 0), idioma)
    html = exportacao.dashboard_html(view, idioma)
    bruto = DADOS_DO_PAINEL.search(html)
    if bruto is None:
        raise ArtefatoSemTexto("o painel exportado nao tem o bloco de dados")
    folhas: list[str] = []
    _folhas_de_json(json.loads(bruto.group(1).replace("<\\/", "</").replace("<\\!--", "<!--")),
                    folhas)
    readme = exportacao._readme(view, exportacao.dax_measures(view.get("negocio") or {}), idioma)
    # O PREFIXO `parte<tab>texto` e o mesmo do extrator do golden, de proposito: `sobras` e UMA so.
    return {"payload": [f"payload\t{folha}" for folha in folhas],
            "readme": [f"readme\t{linha}" for linha in readme.splitlines() if linha.strip()]}


GERADORES: dict[str, Gerador] = {
    mensagens.SUPERFICIE_DO_RESUMO: Gerador(
        mensagens.SUPERFICIE_DO_RESUMO, "o resumo executivo em PDF e em .docx", _produzir_resumo),
    "relatorio": Gerador(
        "relatorio", "o relatorio completo em PDF e em .docx", _produzir_relatorio),
    "dossie": Gerador("dossie", "o dossie de auditoria em PDF e em .docx", _produzir_dossie),
    "painel": Gerador(
        "painel", "o payload do painel exportado e o README do pacote do Power BI", _produzir_painel),
}


# AS SUPERFICIES SEM GERADOR, com o motivo MEDIDO e com quem as segura no lugar.
#
# Isto nao e "nao deu tempo": as duas tem impedimento de instrumento, nao de esforco, e o plano do
# pos-passo 7 previa Playwright para a primeira sem ter medido que o CI o exclui de proposito.
SEM_GERADOR: dict[str, tuple[str, str]] = {
    "tela": (
        "a tela so existe RENDERIZADA, e renderiza-la exige um navegador de verdade. O plano previa o "
        "Playwright que o e2e usa; medido, o CI NAO roda o e2e de proposito -- esta escrito no proprio "
        "fluxo de trabalho que ele dirige o Edge numa tela de verdade e que no runner reprovaria por "
        "ambiente e nao por defeito do programa --, e a trava do CI reprova qualquer teste pulado. Um "
        "gerador de tela dentro do pytest seria vermelho no CI ou pulado, e os dois sao proibidos aqui.",
        "o pino de FONTE em `tests/pinos_tela.py`, que conta literal por literal pelo parser que "
        "compila a tela, mais `frontend/prova/oraculo_da_tela.mjs` e `frontend/e2e/jornada.mjs`, "
        "rodados a mao antes de cada versao"),
    "rotulo": (
        "a gramatica de rotulo NAO TEM ARTEFATO PROPRIO, e isso nao e impedimento de ferramenta: o "
        "rotulo humanizado de coluna e o vocabulario que as outras superficies imprimem, e o artefato "
        "dele e o artefato delas. Gerar `xx` para ele seria gerar o resumo, o relatorio, o dossie e o "
        "painel de novo e contar os mesmos nos com outro nome -- e dois instrumentos medindo a mesma "
        "coisa divergem em silencio, que e a licao que esta serie ja pagou tres vezes.",
        "a classe (iii-b) de `tests/test_resumo_em_pseudo_idioma.py`, que mede o rotulo humanizado NO "
        "ARTEFATO do resumo CHAMANDO o produto (`friendly_name` sobre as colunas do perfil) e tem "
        "tamanho pinado por igualdade, mais o pino de fonte em `tests/pinos_rotulo.py`"),
    "graficos": (
        "o texto de eixo, de serie e de rotulo de area e DESENHADO DENTRO DO PNG pelo matplotlib, e "
        "nenhum extrator de texto o alcanca -- esta declarado assim desde o passo 5, e vale para o "
        "extrator do golden e para este. Gerar o grafico e varrer o artefato devolveria zero folha, e "
        "zero folha aqui e o canario, nao o resultado.",
        "o pino de FONTE em `tests/pinos_graficos.py` para o lado da tela, e a decisao 5 do dono "
        "(17/12): graficos por ultimo, CONDICIONADOS ao instrumento de SVG, que e o que torna esse "
        "texto alcancavel"),
}


# ================================================================================================
# A GERACAO
# ================================================================================================

def gerar(monkeypatch, raiz: Path, idioma: str, superficies: tuple[str, ...]) -> dict:
    """Gera as superficies pedidas, para cada base, no idioma pedido.

    UMA PASSADA POR BASE, de proposito: a analise e cara de montar (cofre, cruzamento, perguntas) e
    montar uma por superficie multiplicaria o custo por quatro sem medir nada a mais. O que muda entre
    superficies e so o artefato produzido.

    Devolve `{superficie: {nome da base: Geracao}}`.
    """
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    desconhecidas = sorted(set(superficies) - set(GERADORES))
    if desconhecidas:
        raise ValueError(f"superficie(s) sem gerador: {desconhecidas}")

    golden.congelar(monkeypatch)
    saida: dict[str, dict[str, Geracao]] = {nome: {} for nome in superficies}
    for base in bases_do_pseudo_idioma():
        pasta = raiz / base.nome
        pasta.mkdir(parents=True, exist_ok=True)
        service = Service(pasta / "drive" / "workspace")
        service.vault = Vault.create(service.workspace, golden.FRASE)
        origem = base.construir(pasta / "base.csv")
        # Base de cruzamento devolve o DESCRITOR da fonte; base de arquivo devolve o caminho do CSV.
        fonte = origem if isinstance(origem, dict) else {"tipo": "arquivo", "caminho": str(origem)}
        doc = service.create(base.nome.capitalize(), fonte, base.mascaras)
        if doc.get("focos"):
            service.choose_focus(doc["id"], [doc["focos"][0]["id"]])
        for pergunta in base.perguntas:
            service.ask(doc["id"], pergunta)
        if "dossie" in superficies:
            # SO QUANDO O DOSSIE E PEDIDO, e a condicao e deliberada: `generate_dossier` escreve na
            # TRILHA DE AUDITORIA, que e encadeada por hash, e o hash sai impresso no dossie. Chama-lo
            # sempre mudaria o estado da analise tambem para quem pediu so o resumo, e os pinos de (P1)
            # do resumo foram medidos SEM ele. A alternativa -- chamar sempre e remedir o resumo --
            # misturaria "o motor saiu do teste" com "os numeros do resumo mudaram" numa revisao so.
            service.generate_dossier(doc["id"])
        # O idioma e GRAVADO no cofre por baixo da validacao da API, de proposito: `xx` nao esta em
        # `IDIOMAS_DISPONIVEIS`, e nem deve estar -- ele e instrumento, nao idioma do produto.
        interno = service._load(doc["id"])
        interno[mensagens.CAMPO_DO_IDIOMA] = idioma
        service._save(interno)
        destino = pasta / "saida"
        destino.mkdir(exist_ok=True)
        perfil = interno["resultado"]["perfil"]
        valores = set()
        # OS VALORES DA BASE saem de TODO arquivo da fonte, e nao de um: a base de cruzamento tem
        # quatro CSVs, e ler so o primeiro deixaria o nome do lugar e a UF -- dado do cliente -- fora
        # da classe de dado cru, onde eles reprovariam como texto sem classe.
        caminhos = ([Path(tabela["caminho"]) for tabela in fonte.get("tabelas") or []]
                    if fonte["tipo"] == "cruzamento" else [Path(fonte["caminho"])])
        for caminho in caminhos:
            for linha in (caminho.read_text(encoding="utf-8").splitlines())[1:]:
                valores.update(parte for parte in linha.split(";") if parte)
        for nome in superficies:
            gerador = GERADORES[nome]
            if nome in DOCUMENTOS_GOVERNADOS_PELA_BASE and nome not in base.documentos:
                # A base declara QUAIS entregaveis entram no golden dela, com motivo escrito (veja
                # `golden_documentos.Base.documentos` e `motivo_do_recorte`). Respeitar essa
                # declaracao aqui e o que impede esta prova de reprovar por um entregavel que o
                # proprio golden ja recortou por instabilidade alheia a formatacao. A ausencia fica
                # MEDIDA em `tests/test_superficies_em_pseudo_idioma.py`, nao escondida: la o
                # conjunto (base, superficie) gerado e pinado por igualdade.
                continue
            nos = gerador.produzir(service, doc["id"], destino)
            folhas = sum(len(sequencia) for sequencia in nos.values())
            if folhas < PISO_DE_FOLHAS:
                raise ArtefatoSemTexto(
                    f"o gerador da superficie {nome!r} nao achou folha de texto nenhuma na base "
                    f"{base.nome!r}. O artefato dele e {gerador.artefato}. Gerador que devolve vazio "
                    f"faz toda prova que depende dele passar verde sobre nada -- por isso ele aborta "
                    f"aqui, e nao deixa o teste concluir.")
            saida[nome][base.nome] = Geracao(nos, interno,
                                             [c["nome"] for c in perfil["detalhe_colunas"]], valores)
    return saida


def sobras(nos: list[str]) -> list[str]:
    """O que sobra do ARTEFATO INTEIRO depois de tirar todo `[xx: ... ]`, pedaco por pedaco.

    A sequencia e juntada por quebra de linha, o envelope e removido (ele atravessa a quebra -- veja
    `ENVELOPE`), e o resto e partido de volta. Cada pedaco nao vazio e um candidato a classificacao:
    e TEXTO QUE NAO VEIO DO CATALOGO, e ele tem de cair em alguma classe.

    TODO NO VEM NA FORMA `parte<tab>texto`, em TODAS as superficies, e essa uniformidade e exigencia e
    nao enfeite: ela e o que permite uma funcao so aqui. O extrator do golden ja entrega assim, e o
    gerador que nao passa por documento (o painel) prefixa o proprio rotulo pelo mesmo motivo.
    """
    cru = "\n".join(no.partition("\t")[2] for no in nos)
    return [pedaco.strip() for pedaco in ENVELOPE.sub("\n", cru).split("\n") if pedaco.strip()]
