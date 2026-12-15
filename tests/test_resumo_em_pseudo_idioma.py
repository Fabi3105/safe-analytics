"""(P1): o resumo gerado num PSEUDO-IDIOMA, e todo no de texto do artefato classificado.

POR QUE PELO ARTEFATO, e nao so pelo fonte. (P2), em `tests/test_catalogo_do_resumo.py`, le o FONTE e
afirma que todo literal do recorte esta no catalogo. Isso nao basta: um literal que ESTEJA no catalogo
e mesmo assim nao chegue ao documento -- porque o sitio imprime outra coisa, ou porque o texto vem de
um campo gravado que ninguem migrou -- passa por (P2) inteiro. Esta serie ja pagou essa conta: prova
que nao toca o artefato passa verde com o artefato errado.

ENTAO AQUI O INSTRUMENTO E O PRODUTO. O teste monta, em memoria, um catalogo `xx` a partir do
`pt-BR.json` envolvendo CADA SEGMENTO LITERAL de cada mensagem -- dentro de cada ramo de `plural` e de
`select` -- em `[xx:` ... `]`, registra `xx` em `formato.CONVENCOES` e em `mensagens.CATALOGOS`, e
gera o resumo em PDF e em DOCX das QUATRO bases do golden com `idioma=xx`, relogio congelado, pelo
mesmo extrator de `tests/golden_documentos.py`. Depois classifica cada no de texto.

Um literal esquecido no fonte aparece aqui como no EM PORTUGUES, sem o envelope e sem classe. E
exatamente o acidente que (P1) existe para pegar.

A PARTICAO, classe por classe:

  (i)    veio do CATALOGO: o que sobra do no depois de tirar os envelopes `[xx: ... ]` e os valores
         dos argumentos e vazio;
  (ii)   NUMERO, PERCENTUAL, DATA ou CARIMBO, pelas expressoes derivadas das convencoes de `formato`
         -- regex montada a partir de `CONVENCOES`, nao escrita a mao;
  (iii-a) DADO CRU DO CLIENTE: nome de coluna como esta no arquivo, valor como esta na base, nome da
         analise. Construido a partir de `doc["fonte"]`, do perfil e da base sintetica -- NUNCA a
         partir de `view["rotulos"]`, que e texto do produto e nao dado;
  (iii-b) TEXTO QUE O PRODUTO GEROU A PARTIR DO DADO: `rotulos.friendly_name`, as `PHRASES`, o
         `PORTUGUESE` e o artigo com genero de `rotulos._english`. Isto NAO e dado: e texto do
         produto, e e furo DECLARADO deste passo com tamanho PINADO por igualdade, nao por nome. O
         teste o reconhece CHAMANDO O PRODUTO (`friendly_name` sobre as colunas do perfil), e nao por
         lista;
  (iv)   DECLARADO: texto exato, contagem, motivo e condicao de saida;
  (v)    TEXTO DE PAINEL GRAVADO: titulo, legenda, unidade e janela de comparacao de painel, que
         `negocio.build_panels` e `indicadores.windows` escrevem e o cofre guarda. ESTA CLASSE E O
         ACHADO DESTA PR, e ela nao estava no plano -- veja o bloco que a declara, com a medida.

E O ALCANCE DE (P1) E PUBLICADO COMO NUMERO EXATO, nao como promessa: `sys.setprofile` mede quantas
funcoes do recorte executaram durante a geracao com `xx`, e o numero e pinado por igualdade. Medido:
as quatro bases alcancam TRES das doze funcoes de conclusao. Funcao do recorte que (P1) nao alcanca e
furo declarado com motivo, e a rede dela e a grade de `tests/test_frases_do_resumo.py`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

import golden_documentos as golden
import recorte_do_resumo as rec
from safe_analytics import formato, mensagens, rotulos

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

def _serializar(nos: list, envolver: bool) -> str:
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
            ramos = " ".join(f"{chave}{{{_serializar(corpo, envolver)}}}"
                             for chave, corpo in no.ramos.items())
            partes.append("{" + f"{no.nome}, {tipo}, {ramos}" + "}")
    return "".join(partes)


def catalogo_pseudo() -> mensagens.Catalogo:
    """O catalogo `xx`: o `pt-BR` com cada segmento literal envolvido."""
    base = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    envolvidas = {chave: _serializar(mensagens.analisar(texto), True)
                  for chave, texto in base.mensagens.items()}
    return mensagens.Catalogo(PSEUDO, envolvidas, {mensagens.SUPERFICIE_DO_RESUMO: []})


def test_o_envelope_nao_muda_a_gramatica_nem_perde_argumento():
    """PISO DE CEGUEIRA do proprio instrumento: o catalogo `xx` tem de continuar valido e completo.

    Motivo esperado, se falhar: a serializacao perdeu um argumento ou quebrou um ramo. Com o catalogo
    `xx` quebrado, (P1) reprovaria por defeito DELA, e nao do produto -- e a pessoa seguinte
    afrouxaria a prova em vez de consertar o instrumento.
    """
    base = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    pseudo = catalogo_pseudo()
    assert set(pseudo.mensagens) == set(base.mensagens)
    for chave, texto in sorted(base.mensagens.items()):
        # Sem envolver, a serializacao tem de devolver a mensagem IDENTICA: se ela nao devolve, o
        # envelope esta mudando a mensagem em vez de so marca-la.
        assert _serializar(mensagens.analisar(texto), False) == texto, chave
        # E envolvida, ela tem de continuar valida e ter os MESMOS argumentos.
        envolvida = pseudo.mensagens[chave]
        mensagens.analisar(envolvida)
        assert _nomes(mensagens.analisar(envolvida)) == _nomes(mensagens.analisar(texto)), chave
        # So as mensagens com LETRA NO SEGMENTO LITERAL precisam de envelope: `{num_valor}` tem letra
        # no NOME do argumento e nenhuma no texto, e envolve-lo poria `[xx:` em volta de nada.
        if any(ch.isalpha() for no in mensagens.analisar(texto)
               if isinstance(no, mensagens._Literal) for ch in no.texto):
            assert ABRE in envolvida, f"{chave}: a mensagem tem letra e nao foi envolvida"


def _nomes(nos: list) -> set[str]:
    achados: set[str] = set()
    for no in nos:
        if isinstance(no, (mensagens._Argumento, mensagens._Contagem)):
            achados.add(no.nome)
        elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
            achados.add(no.nome)
            for corpo in no.ramos.values():
                achados |= _nomes(corpo)
    return achados


# ================================================================================================
# A GERACAO DOS OITO RESUMOS EM `xx`
# ================================================================================================

class Geracao(NamedTuple):
    """O que uma base rendeu: os nos por formato, mais o que o teste precisa para classificar."""

    nos: dict[str, list[str]]
    doc: dict
    colunas: list[str]
    valores: set[str]


def _registrar_pseudo(monkeypatch) -> None:
    """Poe `xx` nas duas tabelas: a convencao de formato e o catalogo de mensagens.

    A convencao e COPIA da de `pt-BR`: o pseudo-idioma existe para medir TEXTO, e mudar o separador
    de milhar junto misturaria duas perguntas numa prova so.
    """
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO, formato.CONVENCOES[mensagens.IDIOMA_PADRAO])
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO, catalogo_pseudo())


def _gerar(monkeypatch, raiz: Path, idioma: str) -> dict[str, Geracao]:
    """Gera o resumo em PDF e em DOCX das quatro bases do golden, no idioma pedido."""
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    golden.congelar(monkeypatch)
    saida: dict[str, Geracao] = {}
    for base in golden.BASES:
        pasta = raiz / base.nome
        pasta.mkdir(parents=True, exist_ok=True)
        service = Service(pasta / "drive" / "workspace")
        service.vault = Vault.create(service.workspace, golden.FRASE)
        fonte = base.construir(pasta / "base.csv")
        doc = service.create(base.nome.capitalize(), {"tipo": "arquivo", "caminho": str(fonte)},
                             base.mascaras)
        if doc.get("focos"):
            service.choose_focus(doc["id"], [doc["focos"][0]["id"]])
        for pergunta in base.perguntas:
            service.ask(doc["id"], pergunta)
        # O idioma e GRAVADO no cofre por baixo da validacao da API, de proposito: `xx` nao esta em
        # `IDIOMAS_DISPONIVEIS`, e nem deve estar -- ele e instrumento, nao idioma do produto.
        interno = service._load(doc["id"])
        interno[mensagens.CAMPO_DO_IDIOMA] = idioma
        service._save(interno)
        destino = pasta / "saida"
        destino.mkdir(exist_ok=True)
        nos: dict[str, list[str]] = {}
        for formato_ in ("docx", "pdf"):
            service.build_report(doc["id"], formato_, str(destino), "resumo", resumo=True)
            nos[formato_] = golden.sequencia(f"x.{formato_}", destino / f"resumo.{formato_}")
        perfil = interno["resultado"]["perfil"]
        valores = set()
        for linha in (fonte.read_text(encoding="utf-8").splitlines())[1:]:
            valores.update(parte for parte in linha.split(";") if parte)
        saida[base.nome] = Geracao(nos, interno, [c["nome"] for c in perfil["detalhe_colunas"]],
                                   valores)
    return saida


@pytest.fixture(scope="module")
def em_pseudo(tmp_path_factory):
    """Os oito resumos em `xx`. Caro: uma vez por modulo."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    _registrar_pseudo(patch)
    try:
        yield _gerar(patch, tmp_path_factory.mktemp("pseudo"), PSEUDO)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def em_portugues(tmp_path_factory):
    """Os mesmos oito resumos em `pt-BR`, para o controle positivo da outra direcao."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    try:
        yield _gerar(patch, tmp_path_factory.mktemp("portugues"), mensagens.IDIOMA_PADRAO)
    finally:
        patch.undo()


# ================================================================================================
# AS CLASSES DE (P1)
# ================================================================================================

def _expressao_de_numero() -> re.Pattern:
    """A expressao que reconhece numero, percentual, data e carimbo, DERIVADA das convencoes.

    Escrita a mao, ela descreveria o que quem a escreveu lembrou; derivada, ela acompanha a convencao.
    O separador de milhar e o decimal saem de `formato.CONVENCOES`, e as formas de data saem dos
    PROPRIOS padroes (`%d/%m/%Y`, `%Y-%m-%d %H:%M:%S`), traduzidos para digitos.

    O `%` NAO E CARACTERE ESPECIAL de expressao regular, entao `re.escape` nao o escapa -- a primeira
    versao disto trocava `\\%d` por `\\d{2}` e nunca casava com nada, e TODA data do documento caia
    fora da classe de numero. Guarda que nao casa com nada reprova no legitimo.
    """
    modo = formato.CONVENCOES[mensagens.IDIOMA_PADRAO]
    milhar, decimal = re.escape(modo.milhar), re.escape(modo.decimal)
    # DUAS formas, e as duas existem no documento: com agrupamento (`1.400,00`) e SEM (`+14774,7`,
    # que sai de `report._change_cell`, onde a forma antiga nunca agrupava). Exigir o agrupamento
    # deixaria de fora justamente o sitio do A1 da auditoria.
    numero = (rf"[+-]?\d{{1,3}}(?:{milhar}\d{{3}})+(?:{decimal}\d+)?"
              rf"|[+-]?\d+(?:{decimal}\d+)?")
    datas = []
    for padrao in (modo.data, modo.data_hora, modo.carimbo):
        bruto = re.escape(padrao)
        for marca in ("%d", "%m", "%H", "%M", "%S"):
            bruto = bruto.replace(marca, r"\d{2}")
        datas.append(bruto.replace("%Y", r"\d{4}"))
    return re.compile(rf"^(?:{'|'.join(datas)}|{numero}%?|{numero} p\.p\.)$")


NUMERO = _expressao_de_numero()


def test_a_expressao_de_numero_casa_com_as_formas_do_documento():
    """PISO DE CEGUEIRA da classe (ii): expressao que nao casa com nada reprova no legitimo.

    Motivo esperado, se falhar: a derivacao da expressao a partir das convencoes quebrou. Era o
    estado dela na primeira versao -- `re.escape` nao escapa `%`, e a substituicao nunca acontecia.
    """
    for texto in ("31/12/2026", "31/12/2026 23:45", "2026-12-31 23:45:07", "1.234,56", "-0,0",
                  "19,7%", "+14774,7%", "-10,6 p.p.", "2"):
        assert NUMERO.match(texto), f"a expressao de numero nao casa com {texto!r}"
    for texto in ("As vendas", "jan/2024", "Norte", ""):
        assert not NUMERO.match(texto), f"a expressao de numero casou com {texto!r}, que nao e numero"

# A soma das 64 casas de um `sha256`, mais a versao dos dados: os dois aparecem no resumo dentro de
# `resumo.hash_da_fonte`, que E do catalogo -- entao eles chegam aqui como SOBRA do no, e nao como no.
HASH = re.compile(r"^[0-9a-f]{64}$")


class DeclaradoNoArtefato(NamedTuple):
    contagem: int
    motivo: str
    saida: str


# ------------------------------------------------------------------------------------------------
# CLASSE (iv): o que sobra num no do artefato e esta DECLARADO.
# ------------------------------------------------------------------------------------------------
SOBRAS_DECLARADAS: dict[str, DeclaradoNoArtefato] = {
    "Gerado com Safe Analytics": DeclaradoNoArtefato(
        4, "a assinatura do rodape (`brand.SIGNATURE`), uma por entregavel. O passo 6 nao a toca: ela "
           "e MARCA, e a superficie de marca nao e a do catalogo de mensagens -- assinatura traduzida "
           "deixaria de identificar quem gerou o documento.",
        "passo de UI, se e quando a assinatura virar texto traduzivel"),
    "Safe Analytics": DeclaradoNoArtefato(
        4, "o nome do produto no cabecalho do .docx e na capa do PDF, alem do que ja vem dentro da "
           "assinatura do rodape. Nome proprio nao muda de lingua.",
        "nunca: nome proprio nao se traduz"),
    "Safe": DeclaradoNoArtefato(
        4, "a primeira metade do logotipo da capa do PDF, desenhada em negrito por `drawString` "
           "separada da segunda para o peso da fonte mudar no meio. E NOME DO PRODUTO.",
        "nunca: nome proprio nao se traduz"),
    "Analytics": DeclaradoNoArtefato(
        4, "a segunda metade do logotipo da capa do PDF, em peso regular, pelo mesmo motivo.",
        "nunca: nome proprio nao se traduz"),
    # ---- O TEMA GRAVADO NO COFRE. O padrao dele vem do catalogo (`resumo.tema.titulo` e
    #      `resumo.tema.rodape`), mas o VALOR que o documento imprime e lido de `vault["tema"]`, e e
    #      por isso que ele chega aqui nu: `theme["titulo"]` nao passa por `t()`.
    "Relatório de Análise de Dados": DeclaradoNoArtefato(
        8, "o TITULO DO TEMA, gravado em `vault[\"tema\"]`. O padrao sai de `resumo.tema.titulo`, no "
           "catalogo, mas o documento imprime o valor GRAVADO -- e isso e decisao, nao esquecimento: "
           "tema editado pelo dono e AUTORAL, e resolver o titulo pelo idioma da analise faria o tema "
           "de um cliente mudar de texto quando o idioma mudasse. Tema e identidade dele.",
        "passo de UI: quando o dono puder escolher o tema por idioma, o padrao passa a ser resolvido "
        "na leitura e nao na gravacao"),
    "Documento confidencial": DeclaradoNoArtefato(
        12, "o RODAPE DO TEMA, gravado em `vault[\"tema\"]`, pelo mesmo motivo do titulo. Ele aparece "
            "no rodape de toda pagina do PDF, e por isso a contagem e maior que a de entregaveis.",
        "passo de UI, junto com o titulo do tema"),
}


def sobras(nos: list[str]) -> list[str]:
    """O que sobra do ENTREGAVEL INTEIRO depois de tirar todo `[xx: ... ]`, pedaco por pedaco.

    A sequencia e juntada por quebra de linha, o envelope e removido (ele atravessa a quebra -- veja
    `ENVELOPE`), e o resto e partido de volta. Cada pedaco nao vazio e um candidato a classificacao:
    e TEXTO QUE NAO VEIO DO CATALOGO, e ele tem de cair em alguma classe.
    """
    cru = "\n".join(no.partition("\t")[2] for no in nos)
    return [pedaco.strip() for pedaco in ENVELOPE.sub("\n", cru).split("\n") if pedaco.strip()]


def _rotulos_do_produto(colunas: list[str]) -> set[str]:
    """(iii-b), CHAMANDO O PRODUTO: o nome humanizado de cada coluna do perfil.

    Nao e lista: e `rotulos.friendly_name` sobre as colunas que o perfil tem. Se a humanizacao mudar,
    este conjunto muda junto -- lista a mao aqui envelheceria e passaria a reprovar o legitimo.
    """
    nomes = set()
    for coluna in colunas:
        rotulo = rotulos.friendly_name(coluna)
        nomes.add(rotulo)
        nomes.add(rotulo.lower())
        nomes.add(rotulo[0].lower() + rotulo[1:] if rotulo else rotulo)
    return nomes


# O que a classe (ii) reconhece DENTRO de um pedaco, e nao so como pedaco inteiro: uma celula de
# indicador e `1.400,00 pedidos` -- numero mais unidade GRAVADA do painel, tudo num no so.
#
# O `sha256` VEM PRIMEIRO na alternancia: ele comeca com digitos, e a forma de numero casaria com os
# dois primeiros e deixaria 62 caracteres hexadecimais para tras, que viram "texto sem classe".
NUMERO_INTERNO = re.compile(
    r"[0-9a-f]{64}|[+-]?\d{1,3}(?:\.\d{3})+(?:,\d+)?|[+-]?\d+(?:,\d+)?%?")

# Tamanho minimo de um pedaco para ele poder ser reconhecido como PARTE de um texto mais longo (a
# linha que o PDF quebrou no meio). Abaixo disso, "ser parte de" deixaria de discriminar: a letra `A`
# e parte de quase tudo, e a particao passaria a concordar com o que nao devia.
MINIMO_DO_PEDACO = 4


def classificar(sobra: str, geracao: Geracao, painel: set[str], rotulos_produto: set[str]) -> str:
    """As classes de UM pedaco que sobrou. String vazia quando sobra algo sem classe nenhuma.

    A CLASSIFICACAO E POR REDUCAO, e nao por igualdade, e isso e medida e nao gosto. Um pedaco do
    artefato quase nunca e uma coisa so: a celula de indicador e `1.400,00 pedidos` (numero mais
    unidade GRAVADA do painel), a celula de variacao e `out a dez/2026 contra out a dez/2025`
    quebrada em tres linhas pelo PDF, e o par de correlacao e `Receita × Desconto` (dois rotulos que o
    produto humanizou, com um simbolo no meio). Exigir igualdade acusaria os tres como texto fora do
    catalogo, e a particao reprovaria no legitimo.

    Entao cada classe TIRA do pedaco o que ela reconhece, do mais longo para o mais curto, e no fim o
    que sobra tem de nao ter letra nem digito. A classe devolvida nomeia o que foi tirado -- e e por
    ela que o tamanho do furo de painel e pinado.
    """
    # PRIMEIRO a segunda chance, e a ordem importa: o pedaco pode ser PARTE de um texto mais longo que
    # o PDF quebrou no meio da linha (`dez/2026 contra out a` e um pedaco de `out a dez/2026 contra
    # out a dez/2025`). Se a substituicao de numero rodasse antes, ela tiraria `2026` e `2025` e o
    # pedaco deixaria de ser parte de coisa nenhuma -- a particao reprovaria por defeito dela.
    podado = sobra.strip()
    if len(podado) >= MINIMO_DO_PEDACO:
        for itens, marca in ((painel, "v"), (SOBRAS_DECLARADAS, "iv"), (rotulos_produto, "iii-b")):
            if any(item and podado in item for item in itens):
                return marca

    resto = sobra
    classes: list[str] = []

    def tirar(itens, marca: str) -> None:
        nonlocal resto
        for item in sorted((x for x in itens if x), key=len, reverse=True):
            if item in resto:
                resto = resto.replace(item, " ")
                if marca not in classes:
                    classes.append(marca)

    tirar(painel, "v")
    tirar(SOBRAS_DECLARADAS, "iv")
    tirar([geracao.doc["nome"], *geracao.colunas], "iii-a")
    tirar(rotulos_produto, "iii-b")
    if NUMERO_INTERNO.search(resto):
        resto = NUMERO_INTERNO.sub(" ", resto)
        classes.append("ii")
    tirar(geracao.valores, "iii-a")
    if not any(ch.isalpha() or ch.isdigit() for ch in resto):
        return "+".join(classes) if classes else "i"
    return ""


def _texto_de_painel(doc: dict) -> set[str]:
    """(v): todo texto de painel GRAVADO que pode chegar ao resumo.

    Titulo, legenda, janela de comparacao e unidade saem de `negocio.build_panels` e de
    `indicadores.windows` e vivem em `doc["paineis"]`, dentro do cofre.
    """
    achados: set[str] = set()
    for painel in doc.get("paineis") or []:
        if painel.get("titulo"):
            achados.add(painel["titulo"])
        visual = painel.get("visual") or {}
        for campo in ("legenda", "comparacao", "prefixo", "sufixo"):
            if visual.get(campo):
                achados.add(str(visual[campo]))
    return achados


# ------------------------------------------------------------------------------------------------
# O ACHADO DESTA PR, declarado com a medida.
#
# O PLANO NAO PREVIA A CLASSE (v), e ela e um terco do artefato numa das quatro bases. Medido nos
# quatro resumos em .docx, contando PEDACOS que sobram depois do envelope (a unidade que a particao
# classifica, e nao nos -- um no de tabela pode ter unidade e janela de comparacao juntos):
#
#     vendas     5 pedacos        (titulos de grafico de apoio)
#     qualidade  6 pedacos
#     pequena    1 pedaco
#     negocio   29 pedacos        (cinco titulos de indicador, cinco legendas, cinco janelas de
#                                  comparacao dentro da celula de variacao e as unidades)
#
# Pela contagem por NO do .docx -- a que o relatorio desta PR cita ao lado -- os numeros sao 2, 3, 1 e
# 20 de 40, 41, 23 e 61 nos: 26 de 165 no total, um terco deles na base `negocio`.
#
# O plano poe a superficie de PAINEL fora do recorte do passo 6 -- `painel.jsx` (20 literais) e o
# README/DAX do Power BI (25) estao na tabela de "fica de fora, declarado com motivo", com saida no
# passo 8 ou 9. O que o plano nao disse e que o TITULO e a LEGENDA do painel, que a mesma superficie
# escreve, chegam ao RESUMO: a tabela de indicadores imprime o titulo e a legenda de cada painel, e a
# conclusao leva junto o grafico de apoio com o titulo dele por baixo.
#
# A LEITURA ADOTADA, e ela e conservadora: texto de painel gravado e classe DECLARADA, com contagem
# exata por entregavel e condicao de saida no passo 8 ou 9. Migrar a superficie de painel nesta PR
# dobraria o recorte (titulo de painel e campo GRAVADO lido pela tela, pelo painel HTML e pelo pacote
# do Power BI) e contrariaria a propria tabela de fora-de-escopo do plano.
PAINEL_MEDIDO = {
    "vendas": 5, "qualidade": 6, "pequena": 1, "negocio": 29,
    # A quinta base entrou nesta rodada e ela tem indicador: 31 pedacos de texto de painel gravado
    # chegam ao resumo dela, o maior de todos. O furo nao mudou de natureza -- so passou a ser medido
    # tambem onde ele e maior.
    "categorias": 31,
}
SAIDA_DO_PAINEL = ("passo 8 ou 9, junto com o painel HTML e o pacote do Power BI: o titulo e a legenda "
                   "de painel sao campo GRAVADO lido por tres superficies, e migra-los e a PR daquele "
                   "passo, nao desta")


# ------------------------------------------------------------------------------------------------
# OS PINOS. Por IGUALDADE, nunca piso.
# ------------------------------------------------------------------------------------------------
ENTREGAVEIS = tuple(f"{base.nome}" for base in golden.BASES)

# Contagem de nos por entregavel e por classe, medida. O piso de cegueira vem antes: no total abaixo
# do piso significa que a geracao ou o extrator colapsou, e ai a particao concordaria com tudo.
PISO_DE_NOS = {"vendas": 35, "qualidade": 35, "pequena": 20, "negocio": 55, "categorias": 60}


def test_o_piso_de_nos_do_resumo_em_pseudo_idioma(em_pseudo):
    """COMPARACAO CEGA CONCORDA COM TUDO: primeiro o piso, depois a particao.

    Motivo esperado, se falhar: a geracao do resumo ou o extrator de texto parou de achar. Sem o
    piso, uma lista vazia de nos passaria por "nenhum no sem classe".
    """
    for nome, geracao in sorted(em_pseudo.items()):
        for formato_, nos in sorted(geracao.nos.items()):
            assert len(nos) >= PISO_DE_NOS[nome], (
                f"{nome}-resumo.{formato_}: so {len(nos)} no(s) de texto, piso {PISO_DE_NOS[nome]}"
            )


def test_todo_no_do_resumo_em_pseudo_idioma_tem_classe(em_pseudo):
    """(P1), O ACEITE: no de texto do resumo sem classe reprova NOMEANDO entregavel e texto.

    Motivo esperado, se falhar: um literal em portugues ficou no fonte e chega ao documento. Ele
    aparece aqui NU -- sem o envelope `[xx: ... ]` -- e nao bate com numero, nem com dado do cliente,
    nem com rotulo do produto, nem com texto de painel gravado, nem com nenhuma declaracao.
    """
    sem_classe = []
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao.colunas)
        for formato_, nos in sorted(geracao.nos.items()):
            for sobra in sobras(nos):
                if not classificar(sobra, geracao, painel, rotulos_produto):
                    sem_classe.append(f"  {nome}-resumo.{formato_}: {sobra!r}")
    assert not sem_classe, (
        "no(s) de texto do resumo em pseudo-idioma sem classe:\n" + "\n".join(sem_classe)
        + "\n\nUm no sem envelope `[xx: ... ]` e texto que NAO veio do catalogo. Ou ele vira chave, "
          "ou entra numa classe declarada com contagem, motivo e condicao de saida."
    )


# Quantos PEDACOS de cada entregavel caem na classe (iv), medido. A contagem e por PEDACO e nao por
# texto declarado, de proposito: "Safe" esta dentro de "Safe Analytics", que esta dentro de "Gerado
# com Safe Analytics", e contar por texto somaria o mesmo pedaco tres vezes. O pedaco e a unidade que
# a particao classifica, entao ele e a unidade que ela conta.
DECLARADO_MEDIDO = {
    "vendas": {"docx": 3, "pdf": 9},
    "qualidade": {"docx": 3, "pdf": 11},
    "pequena": {"docx": 3, "pdf": 7},
    "negocio": {"docx": 3, "pdf": 9},
    "categorias": {"docx": 3, "pdf": 11},
}


def test_toda_sobra_declarada_tem_contagem_exata_motivo_e_saida(em_pseudo):
    """A classe (iv) e DIVIDA COM ENDERECO: contagem que nao fecha reprova nomeando o entregavel.

    Motivo esperado, se falhar: um texto declarado passou a aparecer mais (ou menos) vezes nos oito
    entregaveis. Declaracao sem contagem seria "deixa passar" com outro nome.
    """
    medido = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao.colunas)
        medido[nome] = {formato_: sum(1 for sobra in sobras(nos)
                                      if "iv" in classificar(sobra, geracao, painel,
                                                             rotulos_produto).split("+"))
                        for formato_, nos in sorted(geracao.nos.items())}
    assert medido == DECLARADO_MEDIDO, (
        f"a contagem de pedacos declarados mudou: medido {medido}, declarado {DECLARADO_MEDIDO}"
    )
    # E nenhuma declaracao e MORTA: cada texto declarado tem de aparecer em algum entregavel. Texto
    # declarado que nao existe mais e permissao guardada para quem vier depois.
    tudo = "\n".join(no for geracao in em_pseudo.values() for nos in geracao.nos.values()
                     for no in nos)
    mortas = sorted(texto for texto in SOBRAS_DECLARADAS if texto not in tudo)
    assert not mortas, f"declaracao(oes) para texto que nao aparece em entregavel nenhum: {mortas}"
    for texto, item in sorted(SOBRAS_DECLARADAS.items()):
        assert len(item.motivo) > 60, f"{texto!r}: motivo curto demais"
        assert len(item.saida) > 20, f"{texto!r}: sem condicao de saida escrita"


def test_o_tamanho_do_furo_de_texto_de_painel_e_pinado_por_igualdade(em_pseudo):
    """O furo do painel tem TAMANHO MEDIDO, e nao so nome.

    Motivo esperado, se falhar: o texto de painel que chega ao resumo cresceu ou encolheu. Cresceu e
    o furo esta maior do que esta escrito; encolheu e alguem migrou parte dele sem dizer. Furo com
    nome e sem numero e a forma que "declarado" assume quando ninguem mede.
    """
    medido = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao.colunas)
        medido[nome] = sum(1 for sobra in sobras(geracao.nos["docx"])
                           if "v" in classificar(sobra, geracao, painel, rotulos_produto).split("+"))
    assert medido == PAINEL_MEDIDO, (
        f"o texto de painel que chega ao resumo mudou: medido {medido}, declarado {PAINEL_MEDIDO}.\n"
        + SAIDA_DO_PAINEL
    )
    assert len(SAIDA_DO_PAINEL) > 60


def test_o_mesmo_caminho_em_portugues_da_o_texto_do_golden(em_portugues):
    """CONTROLE POSITIVO DA OUTRA DIRECAO: com `pt-BR`, o resumo sai no portugues de sempre.

    Sem este caso, (P1) poderia estar verde por o produto imprimir `[xx: ... ]` em tudo -- inclusive
    no que deveria ser dado do cliente. Aqui se afirma que o MESMO caminho, no idioma de verdade, nao
    tem envelope nenhum e carrega as frases que o golden grava.
    """
    for nome, geracao in sorted(em_portugues.items()):
        for formato_, nos in sorted(geracao.nos.items()):
            texto = "\n".join(nos)
            assert ABRE not in texto, f"{nome}-resumo.{formato_}: envelope vazou para o portugues"
            assert "Resumo executivo" in texto, f"{nome}-resumo.{formato_}: sem o titulo do resumo"
            assert "Base analisada" in texto, f"{nome}-resumo.{formato_}: sem a base analisada"


def test_chave_removida_do_pseudo_idioma_deixa_a_particao_vermelha(tmp_path_factory, monkeypatch):
    """A PROPRIEDADE DO INSTRUMENTO: tire uma chave do `xx` e (P1) tem de reprovar.

    E a bateria que o plano pede. Sem ela, "todo no tem classe" poderia ser verdade por a particao ser
    larga demais -- e particao que concorda com qualquer documento nao mede nada.

    A chave escolhida e `resumo.secao.resumo_executivo`, que as quatro bases imprimem: com ela
    ausente, `mensagens.t` cai no `pt-BR` e o no sai em portugues, NU.
    """
    chave = "resumo.secao.resumo_executivo"
    furado = catalogo_pseudo()
    del furado.mensagens[chave]
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO, formato.CONVENCOES[mensagens.IDIOMA_PADRAO])
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO, furado)
    geracoes = _gerar(monkeypatch, tmp_path_factory.mktemp("furado"), PSEUDO)
    sem_classe = []
    for nome, geracao in sorted(geracoes.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao.colunas)
        for formato_, nos in sorted(geracao.nos.items()):
            for sobra in sobras(nos):
                if not classificar(sobra, geracao, painel, rotulos_produto):
                    sem_classe.append(sobra)
    assert sem_classe, (
        "a particao de (P1) NAO reprovou com uma chave removida do catalogo. Se ela concorda com um "
        "documento que tem texto fora do catalogo, ela nao esta medindo nada."
    )
    assert any("Resumo executivo" in sobra for sobra in sem_classe), (
        f"reprovou, mas por outro motivo: {sem_classe[:5]}"
    )


# ================================================================================================
# (d') O ALCANCE DE (P1), PUBLICADO COMO NUMERO EXATO
# ================================================================================================

ALCANCE_DO_PSEUDO = {
    # `funcoes_alcancadas` conta CHAMADA (por `sys.setprofile`); `conclusoes_alcancadas` conta o que
    # CHEGOU AO ARTEFATO. Os dois numeros sao diferentes de proposito e a diferenca e o achado:
    # `build_business` chama as doze regras dentro de `try`, entao as doze executam -- e so TRES
    # produzem conclusao nas quatro bases do golden.
    "funcoes_do_recorte": 51,
    "funcoes_alcancadas": 31,
    "conclusoes_no_recorte": 12,
    # 3 ate a rodada 1 da auditoria da PR #13. A quinta base do golden (`categorias`) entrou para
    # alcancar os dois sitios de juncao, e ela trouxe `_categories` junto: o alcance de (P1) subiu de
    # TRES para QUATRO conclusoes, medido pelos ids gravados e nao por chamada.
    "conclusoes_alcancadas": 4,
}

# As funcoes de conclusao que as quatro bases do golden NAO executam, cada uma com o motivo MEDIDO.
# A rede delas e a grade de `tests/test_frases_do_resumo.py`, que executa a funcao de verdade contra
# a frase de 5754e46 -- e a particao abaixo cobra o caso nomeado para cada uma.
FORA_DO_ALCANCE: dict[str, str] = {
    "_delay": "as quatro bases nao tem coluna de data de entrega nem de data prometida, entao nao ha "
              "atraso para medir",
    "_concentration": "as quatro bases do golden nao tem coluna de vendedor, e sem vendedor a "
                      "conclusao nem roda",
    "_repeat": "so a base `negocio` tem cliente e pedido juntos, e nela a recompra e de 100%, acima "
               "do corte de 20% que a conclusao exige",
    "_freight": "as quatro bases do golden nao tem coluna de frete, e o frete e condicao da conclusao",
    "_losses": "as quatro bases nao tem coluna de situacao com valor de cancelamento dentro",
    "_abc": "a curva ABC precisa de produto ou categoria com valor; na base `negocio` o total de "
            "itens da classe fica abaixo do minimo de 20",
    "_rfm": "o segmento de alto valor sem retorno nao se forma nas bases do golden: nenhuma delas "
            "tem cliente que gastou muito e sumiu",
    "_themes": "nenhuma das quatro bases do golden tem coluna de comentario ou texto livre",
}


def _funcoes_executadas(monkeypatch, raiz: Path) -> set[str]:
    """As funcoes do recorte que executaram durante a geracao com `xx`, por `sys.setprofile`.

    ISTO SO PUBLICA UM NUMERO. A prova de inventario e (P2), que le o fonte inteiro -- se o rastreio
    colapsar, o piso abaixo reprova, e nenhuma particao depende dele.
    """
    do_recorte = {nome for nomes in rec.RECORTE.values() for nome in nomes}
    vistas: set[str] = set()

    def observar(quadro, evento, _arg):
        if evento == "call":
            codigo = quadro.f_code
            if codigo.co_name in do_recorte and "safe_analytics" in codigo.co_filename:
                vistas.add(codigo.co_name)
        return None

    sys.setprofile(observar)
    try:
        _gerar(monkeypatch, raiz, PSEUDO)
    finally:
        sys.setprofile(None)
    return vistas


def test_o_alcance_de_p1_e_numero_exato_e_cada_furo_tem_motivo(tmp_path_factory, monkeypatch):
    """(d') DO ACEITE: quanto do recorte o artefato em `xx` realmente exercita, medido e pinado.

    Motivo esperado, se falhar: o alcance mudou. Subiu -- base nova, ou uma conclusao que passou a
    rodar -- e e bom, e a linha sobe junto. Caiu, e a rede daquela funcao passa a ser so a grade de
    frases, e isso tem de ser dito.

    O NUMERO E A RESPOSTA AO DEFEITO DO PLANO ANTERIOR: ele provava completude so no que executou, e
    com isso 190 literais de `negocio.py` ficavam fora das duas provas ao mesmo tempo. Agora o que
    executou e ALCANCE, (P2) e o universo, e a diferenca entre os dois esta escrita aqui.
    """
    _registrar_pseudo(monkeypatch)
    geracoes = _gerar(monkeypatch, tmp_path_factory.mktemp("alcance-doc"), PSEUDO)
    executadas = _funcoes_executadas(monkeypatch, tmp_path_factory.mktemp("alcance"))
    assert len(executadas) >= 10, (
        f"o rastreio viu so {len(executadas)} funcao(oes) do recorte; ele pode ter parado de observar, "
        "e alcance medido com rastreio cego e pior que alcance nenhum."
    )
    # O ALCANCE QUE IMPORTA E O QUE CHEGOU AO ARTEFATO, e nao o que foi chamado: `build_business`
    # chama as doze regras dentro de `try`, entao as doze SEMPRE executam -- nove delas so para
    # devolver `None`. Medir chamada chamaria isso de alcance total, que e falso: o documento mostra
    # tres. Entao o alcance sai dos `id` das conclusoes que o cofre guardou, e o mapa funcao -> id e
    # DERIVADO por `ast` (`rec.ids_de_conclusao`).
    por_funcao = rec.ids_de_conclusao()
    presentes = {item["id"] for geracao in geracoes.values()
                 for item in (geracao.doc.get("negocio") or {}).get("conclusoes") or []}
    alcancadas = {nome for nome, ids in por_funcao.items() if set(ids) & presentes}
    conclusoes = set(rec.funcoes_de_conclusao())
    medido = {
        "funcoes_do_recorte": sum(len(nomes) for nomes in rec.RECORTE.values()),
        "funcoes_alcancadas": len(executadas),
        "conclusoes_no_recorte": len(conclusoes),
        "conclusoes_alcancadas": len(alcancadas),
    }
    assert medido == ALCANCE_DO_PSEUDO, (
        f"o alcance de (P1) mudou: medido {medido}, declarado {ALCANCE_DO_PSEUDO}.\n"
        "Atualize no mesmo commit e diga no corpo da PR quanto do recorte o artefato passou a cobrir."
    )
    nao_alcancadas = sorted(conclusoes - alcancadas)
    assert sorted(FORA_DO_ALCANCE) == nao_alcancadas, (
        f"as conclusoes fora do alcance mudaram: medido {nao_alcancadas}, declarado "
        f"{sorted(FORA_DO_ALCANCE)}"
    )
    for nome, motivo in sorted(FORA_DO_ALCANCE.items()):
        assert len(motivo) > 40, f"{nome}: motivo do furo curto demais"


def test_toda_conclusao_fora_do_alcance_tem_caso_nomeado_na_grade():
    """(F) DO ACEITE: funcao que o artefato nao mostra TEM de ter caso na grade de frases.

    Motivo esperado, se falhar: alguem acrescentou uma conclusao que nem o artefato alcanca nem a
    grade executa. Ela ficaria so com a classificacao ESTATICA de (P2) -- "o literal esta no catalogo"
    --, e nenhuma prova diria que a frase montada dele e a mesma de 5754e46.
    """
    import test_frases_do_resumo as frases

    com_caso = {chave[0] for chave in frases.FRASES}
    faltando = sorted(set(FORA_DO_ALCANCE) - com_caso)
    assert not faltando, (
        "conclusao(oes) fora do alcance de (P1) e sem caso nomeado na grade de frases:\n"
        + "".join(f"  {n}\n" for n in faltando)
        + "Ou o artefato a mostra, ou a grade a executa contra a frase antiga. Nao ha terceira porta."
    )
