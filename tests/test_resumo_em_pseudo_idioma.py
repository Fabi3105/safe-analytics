"""(P1): o resumo gerado num PSEUDO-IDIOMA, e todo no de texto do artefato classificado.

POR QUE PELO ARTEFATO, e nao so pelo fonte. (P2), em `tests/test_catalogo_do_resumo.py`, le o FONTE e
afirma que todo literal do recorte esta no catalogo. Isso nao basta: um literal que ESTEJA no catalogo
e mesmo assim nao chegue ao documento -- porque o sitio imprime outra coisa, ou porque o texto vem de
um campo gravado que ninguem migrou -- passa por (P2) inteiro. Esta serie ja pagou essa conta: prova
que nao toca o artefato passa verde com o artefato errado.

ENTAO AQUI O INSTRUMENTO E O PRODUTO. O teste monta, em memoria, um catalogo `xx` a partir do
`pt-BR.json` envolvendo CADA SEGMENTO LITERAL de cada mensagem -- dentro de cada ramo de `plural` e de
`select` -- em `[xx:` ... `]`, registra `xx` em `formato.CONVENCOES` e em `mensagens.CATALOGOS`, e
gera o resumo em PDF e em DOCX de CADA BASE DE (P1) -- `bases_do_pseudo_idioma()`, derivada de
`golden.BASES` -- com `idioma=xx`, relogio congelado, pelo
mesmo extrator de `tests/golden_documentos.py`. Depois classifica cada no de texto.

Um literal esquecido no fonte aparece aqui como no EM PORTUGUES, sem o envelope e sem classe. E
exatamente o acidente que (P1) existe para pegar.

A PARTICAO, classe por classe:

  (i)    veio do CATALOGO: o que sobra do no depois de tirar os envelopes `[xx: ... ]` e os valores
         dos argumentos e vazio;
  (ii)   NUMERO, PERCENTUAL, DATA ou CARIMBO ESCRITO NA RENDERIZACAO, pela expressao derivada da
         convencao do PSEUDO-IDIOMA -- regex montada a partir da `Convencao`, nao escrita a mao;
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
         ACHADO DA PR #13, e ela nao estava no plano -- veja o bloco que a declara, com a medida.

E UMA RECUSA, que nao e classe e por isso vem depois: PEDACO COM NUMERO NA CONVENCAO DO PORTUGUES sai
de `classificar` SEM CLASSE NENHUMA, e (P1) reprova nomeando o entregavel. Numero com separador de
`pt-BR` dentro de um resumo renderizado em `xx` so pode ter sido formatado na GRAVACAO, e nenhum
idioma de saida o alcanca -- era o defeito que o passo 7 consertou. A recusa fica aqui porque TIRAR a
classe nao bastaria: medido, a expressao de (ii) casa com digito solto e engoliria `2.214,4` em
pedacos, deixando a recaida invisivel. A excecao e dado do cliente com a mesma cara, conferida contra
os valores da base e nao contra a forma.

E O ALCANCE DE (P1) E PUBLICADO COMO NUMERO EXATO, nao como promessa: `sys.setprofile` mede quantas
funcoes do recorte executaram durante a geracao com `xx`, e o numero e pinado por igualdade. Medido:
as bases de (P1) alcancam `ALCANCE_DO_PSEUDO["conclusoes_alcancadas"]` das
`ALCANCE_DO_PSEUDO["conclusoes_no_recorte"]` funcoes de conclusao. Funcao do recorte que (P1) nao
alcanca e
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
from safe_analytics import formato, mensagens, negocio, rotulos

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
# A GERACAO DOS RESUMOS EM `xx` -- um por base de (P1), em dois formatos
# ================================================================================================

class Geracao(NamedTuple):
    """O que uma base rendeu: os nos por formato, mais o que o teste precisa para classificar."""

    nos: dict[str, list[str]]
    doc: dict
    colunas: list[str]
    valores: set[str]


# A CONVENCAO DO PSEUDO-IDIOMA, e ela e DISTINTA da do portugues de proposito.
#
# ATE A PR #13 ELA ERA COPIA do `pt-BR`, com a justificativa de que "o pseudo-idioma existe para medir
# TEXTO, e mudar o separador de milhar junto misturaria duas perguntas numa prova so". A justificativa
# estava errada, e o preco dela esta medido: `negocio._num`/`_pct` formatam o numero SEM idioma e
# gravam a string pronta (`"1.234,5"`, `"42,0%"`) dentro de `mensagens[campo].args.num_*`, no cofre.
# Com a convencao copiada, numero gravado em portugues e numero escrito no idioma da renderizacao tem
# a MESMA cara, e (P1) nao consegue distinguir os dois -- entao um resumo em ingles imprimiria
# "1.234,5" no meio de frase inglesa e esta prova passaria verde.
#
# Com separador distinto, numero gravado em portugues aparece NU no artefato em `xx`, e e a classe
# `ii-pt` abaixo que o conta. O `carimbo` fica IGUAL ao do portugues: ele e carimbo tecnico em ISO
# (decisao do dono de 2026-12-15), e muda-lo aqui mediria outra coisa.
CONVENCAO_DO_PSEUDO = formato.Convencao(
    milhar="_", decimal="'", data="%Y.%m.%d", data_hora="%Y.%m.%d %H:%M",
    carimbo="%Y-%m-%d %H:%M:%S", csv_separador=";", csv_decimal="'", csv_bom=True,
    # O pseudo-idioma NAO agrupa sempre, e isso e escolha do instrumento: ele existe para medir TEXTO,
    # e o agrupamento por convencao de idioma tem prova propria (`tests/test_formato.py`, nos dois
    # runtimes). Com `agrupa_sempre=True` aqui, os sitios com `milhar=False` passariam a agrupar no
    # artefato em `xx` e a comparacao de (ii) mediria duas mudancas de uma vez.
    #
    # O campo e OBRIGATORIO: `Convencao` nao tem padrao, de proposito, para que idioma novo tenha de
    # dizer o que faz. Este `False` e a resposta do pseudo-idioma, escrita em voz alta.
    agrupa_sempre=False)


def test_a_convencao_do_pseudo_idioma_nao_colide_com_a_do_portugues():
    """PISO DE CEGUEIRA da classe `ii-pt`: separador repetido deixaria as duas convencoes iguais.

    Motivo esperado, se falhar: alguem igualou um dos separadores do pseudo-idioma ao do portugues. A
    partir dai numero gravado em portugues passaria por numero escrito no idioma da renderizacao, e a
    prova do numero gravado voltaria a nao medir nada -- calada.
    """
    portugues = formato.CONVENCOES[mensagens.IDIOMA_PADRAO]
    assert CONVENCAO_DO_PSEUDO.milhar != portugues.milhar
    assert CONVENCAO_DO_PSEUDO.decimal != portugues.decimal
    assert {CONVENCAO_DO_PSEUDO.milhar, CONVENCAO_DO_PSEUDO.decimal} & {portugues.milhar, portugues.decimal} == set()
    # E o carimbo tecnico CONTINUA igual, por decisao do dono: veja `tests/test_formato.py`.
    assert CONVENCAO_DO_PSEUDO.carimbo == portugues.carimbo


def _registrar_pseudo(monkeypatch) -> None:
    """Poe `xx` nas duas tabelas: a convencao de formato e o catalogo de mensagens."""
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO, CONVENCAO_DO_PSEUDO)
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO, catalogo_pseudo())


# ------------------------------------------------------------------------------------------------
# AS BASES QUE (P1) MEDE, e a DECLARACAO de cada base do golden que ela NAO mede.
#
# O conjunto e DERIVADO de `golden.BASES` menos o que esta declarado aqui -- nunca uma lista propria.
# Lista propria se separaria do golden em silencio no dia em que uma base nova entrasse: ela ficaria
# no golden (comparada byte a byte em portugues) e FORA desta particao (sem nada dizendo se o texto
# dela vem do catalogo), que e exatamente o furo que (P1) existe para fechar.
# VAZIO, E ISSO E A INVERSAO DESTA PR. O commit anterior declarava a base `nivel` aqui fora, porque
# `nivel.py` ainda montava a conclusao, os limites e o rotulo de coluna por f-string em portugues.
# Agora o texto dela sai do catalogo e ela entra na particao, com TODOS os pinos de classe remedidos
# com ela dentro -- nenhum numero desta PR foi somado ao anterior.
FORA_DO_PSEUDO_IDIOMA: dict[str, tuple[str, str]] = {}


def bases_do_pseudo_idioma() -> tuple:
    """As bases do golden que (P1) gera, DERIVADAS -- as do golden menos as declaradas fora."""
    return tuple(base for base in golden.BASES if base.nome not in FORA_DO_PSEUDO_IDIOMA)


def test_toda_base_do_golden_esta_na_particao_ou_declarada_fora():
    """PARTICAO TOTAL sobre `golden.BASES`: base nova entra em (P1) ou diz por que nao entra.

    Motivo esperado, se falhar: uma base entrou no golden e ninguem disse se (P1) a mede. Sem isto,
    ela ficaria comparada byte a byte em portugues e sem nenhuma prova de que o texto dela vem do
    catalogo -- que e a diferenca entre "o portugues nao mudou" e "o portugues sai do catalogo".
    """
    nomes = {base.nome for base in golden.BASES}
    orfas = sorted(set(FORA_DO_PSEUDO_IDIOMA) - nomes)
    assert not orfas, f"declaracao(oes) para base que nao esta no golden: {orfas}"
    assert {base.nome for base in bases_do_pseudo_idioma()} | set(FORA_DO_PSEUDO_IDIOMA) == nomes
    for nome, (motivo, saida) in sorted(FORA_DO_PSEUDO_IDIOMA.items()):
        assert len(motivo) > 150, f"{nome}: motivo curto demais"
        assert len(saida) > 40, f"{nome}: sem condicao de saida escrita"


def _gerar(monkeypatch, raiz: Path, idioma: str) -> dict[str, Geracao]:
    """Gera o resumo em PDF e em DOCX das bases de (P1), no idioma pedido."""
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    golden.congelar(monkeypatch)
    saida: dict[str, Geracao] = {}
    for base in bases_do_pseudo_idioma():
        pasta = raiz / base.nome
        pasta.mkdir(parents=True, exist_ok=True)
        service = Service(pasta / "drive" / "workspace")
        service.vault = Vault.create(service.workspace, golden.FRASE)
        origem = base.construir(pasta / "base.csv")
        # Base de cruzamento devolve o DESCRITOR da fonte; base de arquivo devolve o caminho do CSV.
        # A traducao e a mesma de `golden.construir_analise`, e por isso ela e feita do mesmo jeito.
        fonte = origem if isinstance(origem, dict) else {"tipo": "arquivo", "caminho": str(origem)}
        doc = service.create(base.nome.capitalize(), fonte, base.mascaras)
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
        # OS VALORES DA BASE saem de TODO arquivo da fonte, e nao de um: a base de cruzamento tem
        # quatro CSVs, e ler so o primeiro deixaria o nome do lugar e a UF -- dado do cliente -- fora
        # da classe (iii-a), onde eles reprovariam como texto sem classe.
        caminhos = ([Path(tabela["caminho"]) for tabela in fonte.get("tabelas") or []]
                    if fonte["tipo"] == "cruzamento" else [Path(fonte["caminho"])])
        for caminho in caminhos:
            for linha in (caminho.read_text(encoding="utf-8").splitlines())[1:]:
                valores.update(parte for parte in linha.split(";") if parte)
        saida[base.nome] = Geracao(nos, interno, [c["nome"] for c in perfil["detalhe_colunas"]],
                                   valores)
    return saida


@pytest.fixture(scope="module")
def em_pseudo(tmp_path_factory):
    """Os resumos em `xx`, um por base de (P1) e em dois formatos. Caro: uma vez por modulo."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    _registrar_pseudo(patch)
    try:
        yield _gerar(patch, tmp_path_factory.mktemp("pseudo"), PSEUDO)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def em_portugues(tmp_path_factory):
    """Os mesmos resumos em `pt-BR`, para o controle positivo da outra direcao."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    try:
        yield _gerar(patch, tmp_path_factory.mktemp("portugues"), mensagens.IDIOMA_PADRAO)
    finally:
        patch.undo()


# ================================================================================================
# AS CLASSES DE (P1)
# ================================================================================================

def _expressao_de_numero(modo: formato.Convencao) -> re.Pattern:
    """A expressao que reconhece numero, percentual, data e carimbo, DERIVADA de UMA convencao.

    Escrita a mao, ela descreveria o que quem a escreveu lembrou; derivada, ela acompanha a convencao.
    O separador de milhar e o decimal saem da `Convencao` recebida, e as formas de data saem dos
    PROPRIOS padroes (`%d/%m/%Y`, `%Y-%m-%d %H:%M:%S`), traduzidos para digitos.

    O PARAMETRO E O CONSERTO DESTA RODADA. Antes ela lia `CONVENCOES[pt-BR]` por dentro, e por isso so
    sabia descrever uma convencao. Com o pseudo-idioma usando separador PROPRIO sao duas perguntas
    diferentes -- "este numero foi escrito no idioma da renderizacao?" e "este numero veio GRAVADO em
    portugues?" --, e cada uma precisa da expressao da SUA convencao.

    O `%` NAO E CARACTERE ESPECIAL de expressao regular, entao `re.escape` nao o escapa -- a primeira
    versao disto trocava `\\%d` por `\\d{2}` e nunca casava com nada, e TODA data do documento caia
    fora da classe de numero. Guarda que nao casa com nada reprova no legitimo.
    """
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


# A expressao do IDIOMA DA RENDERIZACAO (classe (ii)) e a do PORTUGUES GRAVADO (classe `ii-pt`).
NUMERO = _expressao_de_numero(CONVENCAO_DO_PSEUDO)
NUMERO_EM_PORTUGUES = _expressao_de_numero(formato.CONVENCOES[mensagens.IDIOMA_PADRAO])


def test_a_expressao_de_numero_casa_com_as_formas_do_documento():
    """PISO DE CEGUEIRA de (ii) e de `ii-pt`: expressao que nao casa com nada reprova no legitimo.

    Motivo esperado, se falhar: a derivacao da expressao a partir das convencoes quebrou. Era o
    estado dela na primeira versao -- `re.escape` nao escapa `%`, e a substituicao nunca acontecia.

    AS DUAS DIRECOES IMPORTAM. Cada expressao tem de casar com as formas da SUA convencao, e nenhuma
    das duas pode casar com o numero da OUTRA quando ele tem separador -- senao (ii) e `ii-pt` deixam
    de discriminar, e a prova do numero gravado volta a nao medir nada.
    """
    for texto in ("31/12/2026", "31/12/2026 23:45", "2026-12-31 23:45:07", "1.234,56", "-0,0",
                  "19,7%", "+14774,7%", "-10,6 p.p.", "2"):
        assert NUMERO_EM_PORTUGUES.match(texto), f"a expressao do portugues nao casa com {texto!r}"
    for texto in ("2026.12.31", "2026.12.31 23:45", "2026-12-31 23:45:07", "1_234'56", "-0'0",
                  "19'7%", "+14774'7%", "-10'6 p.p.", "2"):
        assert NUMERO.match(texto), f"a expressao do pseudo-idioma nao casa com {texto!r}"
    for texto in ("As vendas", "jan/2024", "Norte", ""):
        assert not NUMERO.match(texto), f"a expressao de numero casou com {texto!r}, que nao e numero"
        assert not NUMERO_EM_PORTUGUES.match(texto), f"a expressao do portugues casou com {texto!r}"
    # Numero SEM separador nenhum (`2`) casa com as duas de proposito: ele E o mesmo texto nas duas
    # convencoes, e nao ha o que discriminar. Com separador, cada uma recusa a forma da outra.
    for texto in ("1.234,56", "19,7%", "-10,6 p.p."):
        assert not NUMERO.match(texto), f"a expressao do pseudo-idioma casou com o portugues {texto!r}"
    for texto in ("1_234'56", "19'7%", "-10'6 p.p."):
        assert not NUMERO_EM_PORTUGUES.match(texto), f"a expressao do portugues casou com {texto!r}"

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
    # A CLASSE (iv) CAIU AO NOME DO PRODUTO NA PR D DO PASSO 7, e as tres entradas que sairam estao
    # nomeadas aqui para ninguem procurar o que sumiu:
    #
    #   "Gerado com Safe Analytics" -- a assinatura virou `marca.assinatura`, com o nome do produto
    #       como DADO. Em `xx` ela sai `[xx:Gerado com ]Safe Analytics`, entao o unico pedaco nu que
    #       sobra dela e o nome do produto, que ja tem entrada propria.
    #   "Relatório de Análise de Dados" e "Documento confidencial" -- o titulo e o rodape do tema
    #       passaram a resolver pelo idioma quando o valor gravado e o padrao. A condicao de saida que
    #       as duas entradas escreviam era "passo de UI: quando o dono puder escolher o tema por
    #       idioma"; o dono decidiu em 15/12, e ela foi CUMPRIDA aqui.
    #
    # As entradas SAEM em vez de ficar com contagem zero: declaracao para texto que nao aparece mais e
    # permissao guardada para o proximo texto com o mesmo valor, e o proprio caso abaixo reprova orfa.
    "Safe Analytics": DeclaradoNoArtefato(
        32, "o nome do produto. Ele aparece no cabecalho do .docx, na capa do PDF e dentro da "
            "assinatura do rodape de toda pagina -- e por isso a contagem acompanha o numero de "
            "paginas de cada PDF, e nao o de entregaveis. Nome proprio nao muda de lingua, e desde a "
            "PR D ele e DADO da assinatura (`dado_produto`) e nao mais texto dentro dela.",
        "nunca: nome proprio nao se traduz"),
    "Safe": DeclaradoNoArtefato(
        38, "a primeira metade do logotipo da capa do PDF, desenhada em negrito por `drawString` "
            "separada da segunda para o peso da fonte mudar no meio -- mais as 32 ocorrencias dentro "
            "de `Safe Analytics`, porque a contagem e de OCORRENCIA do literal e nao de sitio. E NOME "
            "DO PRODUTO.",
        "nunca: nome proprio nao se traduz"),
    "Analytics": DeclaradoNoArtefato(
        38, "a segunda metade do logotipo da capa do PDF, em peso regular, pelo mesmo motivo -- mais "
            "as 32 ocorrencias dentro de `Safe Analytics`, pela mesma unidade de contagem.",
        "nunca: nome proprio nao se traduz"),
}


def sobras(nos: list[str]) -> list[str]:
    """O que sobra do ENTREGAVEL INTEIRO depois de tirar todo `[xx: ... ]`, pedaco por pedaco.

    A sequencia e juntada por quebra de linha, o envelope e removido (ele atravessa a quebra -- veja
    `ENVELOPE`), e o resto e partido de volta. Cada pedaco nao vazio e um candidato a classificacao:
    e TEXTO QUE NAO VEIO DO CATALOGO, e ele tem de cair em alguma classe.
    """
    cru = "\n".join(no.partition("\t")[2] for no in nos)
    return [pedaco.strip() for pedaco in ENVELOPE.sub("\n", cru).split("\n") if pedaco.strip()]


def _rotulos_do_produto(geracao: "Geracao") -> set[str]:
    """(iii-b), CHAMANDO O PRODUTO: o nome humanizado de cada coluna do perfil.

    Nao e lista: e `rotulos.labels_for` sobre as colunas que o perfil tem, com os apelidos das fontes
    da analise. Se a humanizacao mudar, este conjunto muda junto -- lista a mao aqui envelheceria e
    passaria a reprovar o legitimo.

    A CHAMADA PASSOU A SER A DO PRODUTO NA PR A2, e a diferenca esta medida. Ate `0def2ee` isto era
    `rotulos.friendly_name(coluna)`, SEM as fontes, e com as cinco bases `tipo: arquivo` o resultado
    era o mesmo -- `doc["fonte"]` delas nao tem `tabelas`, entao `sources` seria vazio de qualquer
    jeito. Com a base de CRUZAMENTO os dois DIVERGEM: `service._labels` chama
    `labels_for(columns, sources, None)` com os apelidos, e e por isso que o documento imprime "Média
    de nota (escola)"; `friendly_name("escola_nota_media")` sem fontes daria "Média de escola nota",
    que nao aparece em entregavel nenhum. Com a forma errada, o pedaco "média de nota" do titulo da
    conclusao ficaria SEM CLASSE e (P1) reprovaria no legitimo.

    O " (escola)" do rotulo de nivel NAO entra aqui, e isso e medida e nao esquecimento: a moldura
    `nivel.rotulo.com_fonte` e CATALOGO, entao no pseudo-idioma ela sai envolvida em `[xx: ... ]` e o
    pedaco que sobra e so o miolo. Quem reconhece o apelido e a classe (iii-a), por `_dados_da_analise`.
    """
    fontes = [tabela["apelido"] for tabela in geracao.doc["fonte"].get("tabelas") or []]
    nomes = set()
    for rotulo in rotulos.labels_for(geracao.colunas, fontes, None).values():
        nomes.add(rotulo)
        nomes.add(rotulo.lower())
        nomes.add(rotulo[0].lower() + rotulo[1:] if rotulo else rotulo)
    return nomes


def _dados_da_analise(geracao: "Geracao") -> list[str]:
    """(iii-a): o que no artefato e DADO da analise -- nome, colunas e APELIDO DE FONTE.

    O apelido entrou na PR A2, e ele e dado e nao texto do produto pela razao que o PROPRIO produto
    declara: `report._summary_items` o passa como argumento de juncao numa frase cujo nome de
    argumento e `dado_*`, na mesma linha em que passa o nome do campo comum. Ele e escolhido pelo
    analista quando ele configura o cruzamento, exatamente como o nome da analise.
    """
    nivel = (geracao.doc["fonte"].get("nivel") or {})
    apelidos = [str(tabela.get("apelido") or "") for tabela in geracao.doc["fonte"].get("tabelas") or []]
    apelidos += [str(fonte.get("apelido") or "") for fonte in nivel.get("fontes") or []]
    return [geracao.doc["nome"], *geracao.colunas, *(a for a in apelidos if a)]


# O que as classes (ii) e `ii-pt` reconhecem DENTRO de um pedaco, e nao so como pedaco inteiro: uma
# celula de indicador e `1_400'00 pedidos` -- numero mais unidade GRAVADA do painel, tudo num no so.
#
# DERIVADAS DA CONVENCAO, igual as de pedaco inteiro, e pelo mesmo motivo: escritas a mao elas
# descreveriam o separador que quem as escreveu lembrou. A versao anterior tinha `\.\d{3}` e `,\d+`
# literais, e por isso nao sabia enxergar nenhuma convencao alem da do portugues.
#
# O `sha256` VEM PRIMEIRO na alternancia: ele comeca com digitos, e a forma de numero casaria com os
# dois primeiros e deixaria 62 caracteres hexadecimais para tras, que viram "texto sem classe".
def _expressao_interna(modo: formato.Convencao) -> re.Pattern:
    milhar, decimal = re.escape(modo.milhar), re.escape(modo.decimal)
    return re.compile(rf"[0-9a-f]{{64}}|[+-]?\d{{1,3}}(?:{milhar}\d{{3}})+(?:{decimal}\d+)?"
                      rf"|[+-]?\d+(?:{decimal}\d+)?%?")


NUMERO_INTERNO = _expressao_interna(CONVENCAO_DO_PSEUDO)


def _expressao_so_desta_convencao(modo: formato.Convencao) -> re.Pattern:
    """Numero que SO esta convencao escreve: o que carrega um separador DELA.

    Numero sem separador nenhum (`2`, `1400`) e o mesmo texto em qualquer convencao, e por isso ele
    NAO entra aqui -- incluir seria dizer que `2` prova a origem de alguma coisa. O que prova origem e
    o separador: `1.234,5` so sai de `pt-BR`, `1_234'5` so sai do pseudo-idioma.
    """
    milhar, decimal = re.escape(modo.milhar), re.escape(modo.decimal)
    return re.compile(rf"[+-]?\d{{1,3}}(?:{milhar}\d{{3}})+(?:{decimal}\d+)?"
                      rf"|[+-]?\d+{decimal}\d+")


# A ASSINATURA DO NUMERO GRAVADO EM PORTUGUES. E ela que da nome a classe `ii-pt`: um numero com
# separador de `pt-BR` dentro de um resumo renderizado em `xx` nao foi escrito na renderizacao -- ele
# veio PRONTO do cofre, e nenhum idioma de saida o alcanca.
NUMERO_GRAVADO_EM_PORTUGUES = _expressao_so_desta_convencao(formato.CONVENCOES[mensagens.IDIOMA_PADRAO])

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
    tirar(_dados_da_analise(geracao), "iii-a")
    tirar(rotulos_produto, "iii-b")
    # NUMERO GRAVADO EM PORTUGUES NAO TEM CLASSE, e esta RECUSA e o conserto desta PR.
    #
    # O commit anterior tinha aqui a classe `ii-pt`, que ACEITAVA o numero com separador de `pt-BR` e o
    # contava -- era a caracterizacao do defeito. Com o defeito consertado, a tentacao e simplesmente
    # TIRAR a classe e dizer que a recaida "vira no sem classe". MEDIDO, isso e falso: a expressao de
    # (ii) tambem casa com digito solto, entao ela comeria `2`, `214` e `4` de `2.214,4` e deixaria
    # `. ,` para tras -- sem alfanumerico, o pedaco passaria por (ii) e a recaida ficaria INVISIVEL.
    #
    # Entao a classe nao sai: ela inverte de sinal. Pedaco que carrega numero da convencao do portugues
    # sai de `classificar` SEM CLASSE NENHUMA, e e (P1) quem reprova, nomeando entregavel e texto.
    #
    # A excecao e DADO DO CLIENTE: um valor da base pode ter a mesma cara (`12.345` como codigo), e
    # acusa-lo seria reprovar no legitimo. A conferencia e contra os valores da base sintetica, e nao
    # uma regra sobre a forma -- `tirar(geracao.valores, ...)` so roda depois, de proposito.
    for casado in NUMERO_GRAVADO_EM_PORTUGUES.findall(resto):
        if not any(casado in str(valor) for valor in geracao.valores):
            return ""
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
# A CLASSE (v): O QUE ELA E DEPOIS DA PR D, com a medida DESTA ARVORE.
#
# ESTE BLOCO FOI REESCRITO NA AUDITORIA DA PR #21, e o motivo e um achado: ate ali ele era o texto da
# era de QUATRO bases, palavra por palavra -- falava em "uma das quatro bases", dizia que os cinco
# pedacos de `vendas` eram "titulos de grafico de apoio" e citava contagens por NO ("2, 3, 1 e 20 de
# 40, 41, 23 e 61") que nenhum instrumento re-media. A PR D remediu os VALORES logo abaixo e deixou a
# PROSA intacta; o relatorio dela chegou a afirmar que esta reescrita tinha acontecido, e nao tinha.
# As contagens por no SAIRAM em vez de ganhar instrumento: elas nao tem consumidor nenhum, e numero em
# prosa sem quem o re-meca envelhece calado.
#
# O QUE A CLASSE (v) CONTA: pedacos que sobram do entregavel depois de tirar todo `[xx: ... ]`, e que
# casam, por SUBSTRING, com algum texto de painel GRAVADO. A unidade e o PEDACO e nao o no -- um no de
# tabela pode trazer unidade e janela de comparacao juntos.
#
# A COMPOSICAO, medida nos seis resumos em .docx desta arvore, e ela e o que corrige a frase antiga:
#
#     vendas      5   cinco ocorrencias de `R$` -- NAO "titulos de grafico de apoio", que era o que
#                     este bloco dizia desde a PR A1. Nenhum titulo de painel de apoio chega ao resumo
#                     desta base.
#     qualidade   5   as mesmas cinco ocorrencias de `R$`
#     pequena     0   a base nao tem moeda nem painel de negocio
#     negocio    23   oito `2026` e seis `2025` (o ANO dentro da janela de comparacao, que sai
#                     renderizado como numero), cinco `R$`, duas celulas de valor com a moeda dentro,
#                     um rotulo de coluna (`valor venda`) e uma celula de percentual
#     nivel      16   so fragmentos TECNICOS de nome de coluna (`municipio`, `escola`, `saude`,
#                     `nota`, `gasto`), que sobram quando `relabel` troca o nome tecnico pelo rotulo do
#                     catalogo dentro do texto da CONCLUSAO -- nao do painel
#     categorias 24   a mesma composicao de `negocio`, mais uma celula de percentual
#
# NENHUM DESSES PEDACOS E TEXTO DE PAINEL, e e por isso que o pino de baixo
# (`PAINEL_SEM_OUTRA_CLASSE`) existe ao lado deste: eles caem em (v) por COINCIDENCIA DE SUBSTRING com
# um titulo ou uma legenda gravados, e cada um tem classe propria sem (v). O que sobra sem classe
# nenhuma e so a MOEDA.
PAINEL_MEDIDO = {
    "vendas": 5, "qualidade": 5, "pequena": 0, "negocio": 23, "nivel": 16, "categorias": 24,
}

# O QUE SOBRA EM (v) DEPOIS DA PR D, e a medida que diz o que ele E -- nao o que alguem estima.
#
# A contagem caiu de 5/6/1/29/16/31 para 5/5/0/23/16/24, e a leitura FACIL dessa queda seria errada:
# ela nao mede "quanto de texto de painel sobrou". A classe (v) e atribuida por SUBSTRING -- um pedaco
# cai nela se for substring de algum texto de painel GRAVADO --, e o texto gravado NAO mudou nesta PR
# (o golden dos trinta entregaveis prova isso byte a byte, e a grade de
# `tests/test_texto_de_painel_por_idioma.py` prova folha por folha). Entao um numero, um ano ou o
# simbolo da moeda que aparecam dentro de um titulo gravado continuam caindo em (v) depois de o titulo
# passar a sair do catalogo.
#
# O QUE A PR D DE FATO FECHOU esta no pino ABAIXO, que e a pergunta certa: QUANTOS pedacos de (v) NAO
# TEM OUTRA CLASSE. Medido reclassificando cada pedaco de (v) com o conjunto de texto de painel VAZIO:
# o que continua com classe e numero, dado do cliente ou rotulo do produto -- estava em (v) por
# coincidencia de substring --, e o que fica sem classe nenhuma e o residuo de verdade.
#
# A MOEDA, lida do PRODUTO e nao escrita aqui: escrever "R$" neste arquivo seria uma segunda fonte para
# a mesma escolha.
MOEDA_DO_RESIDUO = negocio.DEFAULT_CURRENCY

# A PROPRIEDADE DE QUE O PINO ABAIXO DEPENDE, escrita e AFIRMADA -- achado da auditoria da PR #21.
#
# `classificar` devolve classe para todo pedaco que, depois de tirar numero e dado do cliente, nao tem
# mais nenhum alfanumerico: pedaco de pontuacao pura nunca fica orfao. Entao o residuo so contem a
# moeda porque o SIMBOLO DA MOEDA PADRAO TEM LETRA DENTRO (`R$`). Com uma moeda de simbolo puro --
# `$`, `€` --, os mesmos pedacos passariam a ter classe e o pino cairia a zero SEM o produto ter
# mudado: o numero mudaria de significado sem mudar de nome, que e a classe de defeito que esta serie
# ja pagou varias vezes.
#
# A PROPRIEDADE E DERIVADA, e nao so escrita: `test_o_que_sobra_em_v_sem_outra_classe_e_so_a_moeda`
# afirma que a moeda em uso tem alfanumerico ANTES de concluir qualquer coisa sobre o residuo. No dia
# em que a moeda padrao mudar, e essa afirmacao que reprova -- nomeando a propriedade -- em vez de o
# pino cair calado.

PAINEL_SEM_OUTRA_CLASSE = {
    "vendas": 5, "qualidade": 5, "pequena": 0, "negocio": 7, "nivel": 0, "categorias": 7,
}
SAIDA_DO_PAINEL = ("o residuo e a MOEDA (`visual[\"prefixo\"]`), que e simbolo e nao texto: ela e a "
                   "mesma nos dois idiomas e por isso nao vai ao catalogo, por decisao escrita em "
                   "`negocio._panel`. Ela sai no passo 8 ou 9 so se a moeda passar a ter forma por "
                   "idioma, que nao e decisao deste passo. O RESTANTE de (v) nao e texto de painel: e "
                   "numero, ano ou dado do cliente que cai na classe por coincidencia de substring, e "
                   "cada um tem classe propria -- veja o pino PAINEL_SEM_OUTRA_CLASSE.")


# ------------------------------------------------------------------------------------------------
# OS PINOS. Por IGUALDADE, nunca piso.
# ------------------------------------------------------------------------------------------------
ENTREGAVEIS = tuple(f"{base.nome}" for base in bases_do_pseudo_idioma())

# Contagem de nos por entregavel e por classe, medida. O piso de cegueira vem antes: no total abaixo
# do piso significa que a geracao ou o extrator colapsou, e ai a particao concordaria com tudo.
# A sexta base entrou na PR A2. Medido em `xx`: 40 nos no .docx e 79 no PDF, e o piso segue a mesma
# folga das outras (abaixo do menor dos dois).
PISO_DE_NOS = {"vendas": 35, "qualidade": 35, "pequena": 20, "negocio": 55, "categorias": 60,
               "nivel": 35}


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
        rotulos_produto = _rotulos_do_produto(geracao)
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
# REMEDIDO NA PR D, com a classe (iv) caida ao nome do produto. Nenhum numero foi somado ao anterior:
# a medida inteira foi refeita. O .docx cai de 3 para 2 pedacos (o titulo e o rodape do tema sairam de
# (iv) e entraram em (i)) e o PDF cai na mesma proporcao por pagina.
DECLARADO_MEDIDO = {
    "vendas": {"docx": 2, "pdf": 5},
    "nivel": {"docx": 2, "pdf": 5},
    "qualidade": {"docx": 2, "pdf": 6},
    "pequena": {"docx": 2, "pdf": 4},
    "negocio": {"docx": 2, "pdf": 6},
    "categorias": {"docx": 2, "pdf": 6},
}


def test_toda_sobra_declarada_tem_contagem_exata_motivo_e_saida(em_pseudo):
    """A classe (iv) e DIVIDA COM ENDERECO: contagem que nao fecha reprova nomeando o entregavel.

    Motivo esperado, se falhar: um texto declarado passou a aparecer mais (ou menos) vezes nos
    entregaveis de (P1). Declaracao sem contagem seria "deixa passar" com outro nome.
    """
    medido = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao)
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
    # E A CONTAGEM DE CADA DECLARACAO E RE-MEDIDA, o que ate a PR D ela NAO era: o campo `contagem`
    # existia desde o passo 6 e nenhum caso o lia -- numero em prosa, sem instrumento, exatamente a
    # classe que esta serie ja pagou caro. A unidade e OCORRENCIA DO LITERAL no texto dos doze
    # entregaveis (seis bases x dois formatos), e nao sitio nem pedaco: por isso `Safe` conta tambem as
    # que estao dentro de `Safe Analytics`, e isso esta escrito no motivo de cada entrada.
    ocorrencias = {texto: sum(tudo.count(texto) for tudo in [tudo])
                   for texto in SOBRAS_DECLARADAS}
    declaradas = {texto: item.contagem for texto, item in SOBRAS_DECLARADAS.items()}
    assert ocorrencias == declaradas, (
        f"a contagem declarada de cada sobra nao fecha: medido {ocorrencias}, declarado {declaradas}"
    )


# ------------------------------------------------------------------------------------------------
# A CLASSE (iii-b), PINADA POR IGUALDADE -- o aceite (d) da PR do rotulo por idioma.
#
# ATE AQUELA PR a classe (iii-b) tinha NOME e nao tinha NUMERO: `classificar` a devolvia, e nenhuma
# prova dizia quantos pedacos caiam nela. Furo com nome e sem numero e a forma que "declarado" assume
# quando ninguem mede -- e o mesmo motivo do pino do texto de painel, logo acima.
#
# O QUE ELA E DEPOIS DA MIGRACAO, e isto e MEDIDO e diverge do que o plano previa. O plano dizia que
# (iii-b) "encolhe de proposito: o que vinha de `friendly_name` passa a vir do catalogo e vira (i); o
# residuo e so token desconhecido e rotulo autoral". Medido na PR do rotulo por idioma, quando o
# golden tinha cinco bases, o residuo NAO
# e so isso e NAO encolheu nestes entregaveis: as colunas destas bases quase nao tocam `PHRASES` nem
# `PORTUGUESE` -- os rotulos delas vem da porta FINAL de `_word` (token que nenhuma tabela conhece,
# devolvido como esta) e de `UPPER` (sigla, que e gaveta NEUTRA e por desenho nao vai ao catalogo).
# Essas duas portas nao sao catalogo e continuam, certissimas, em (iii-b).
#
# O NUMERO E PEQUENO, E A CAUSA E A ORDEM DE `classificar` -- nao a raridade do rotulo. A segunda
# chance roda painel, depois declarado, depois rotulo do produto, e so entao vem a reducao por
# subtracao: um pedaco que seja parte de um titulo de painel sai como (v) ANTES de chegar a (iii-b), e
# quase todo rotulo que aparece no resumo aparece dentro de um titulo de painel. Entao (iii-b) conta o
# que e rotulo humanizado E MAIS NADA, que sao dezesseis pedacos nos doze entregaveis.
#
# A COMPOSICAO, MEDIDA, porque o numero sozinho nao diz de que a classe e feita -- e e a composicao que
# explica por que ela e pequena e onde ela era fragil:
#
#   vendas     "Receita × Custo"       UM par de correlacao, dois rotulos humanizados com o simbolo no
#   qualidade  "Receita × Desconto"    meio; o par inteiro nao e titulo de painel nenhum, entao ele
#                                      chega a (iii-b) em vez de sair em (v).
#   nivel      "espera", "transporte", a base de cruzamento, onde a classe cresceu: TRES textos
#              "cadastro"              distintos, seis pedacos por formato. "espera" e nome de coluna;
#                                      os outros dois sao APELIDO DE FONTE, e caem aqui porque o
#                                      rotulo desambiguado ("Espera (transporte)") os contem e a
#                                      segunda chance casa por substring.
#
# ATE A SEXTA BASE A CLASSE ERA DUAS STRINGS, uma por base, e era disso que a guarda de vacuidade
# dependia sem dizer: se os dois pares de correlacao sumissem, tudo iria a zero e a comparacao
# concordaria com instrumento cego. E por isso que a guarda passou a afirmar CONTEUDO, e nao tamanho.
# ------------------------------------------------------------------------------------------------
# O INSTRUMENTO DE (iii-b), E A DIFERENCA ENTRE O QUE A GUARDA PEGA E O QUE O PINO PEGA
# ------------------------------------------------------------------------------------------------
#
# ACHADO A3 DA AUDITORIA, e ele e sobre SUFICIENCIA ATRIBUIDA AO INSTRUMENTO ERRADO. A primeira
# versao desta guarda comparava TAMANHO (`len(rotulos_produto) >= len(geracao.colunas)`), e o texto ao
# lado dizia que ela pegava instrumento cego. MEDIDO, ela nao pegava: ela tolerava perder de 50 a 58
# por cento do conjunto, e nao olhava CONTEUDO nenhum -- um conjunto do mesmo tamanho com nomes que
# nenhum artefato contem passava inteiro. Quem de fato pegava instrumento cego eram as DUAS LINHAS
# NAO-ZERO do pino, e isso deixava a guarda apoiada em duas linhas que podem ir a zero por motivo
# legitimo (uma base perder o par de correlacao, por exemplo). No dia em que fossem, a guarda ficaria
# verde sobre instrumento cego.
#
# ENTAO A DIVISAO DE TRABALHO FICA ESCRITA, porque foi a atribuicao errada que custou o achado:
#
#   - A GUARDA (`_exigir_instrumento_de_iii_b`) pega INSTRUMENTO CEGO, por IGUALDADE DE CONJUNTO
#     contra a derivacao feita AQUI a partir das colunas daquela geracao. Conjunto vazio, conjunto
#     truncado, conjunto de OUTRA geracao e conjunto do mesmo tamanho com nomes inventados acendem os
#     quatro. Ela NAO diz que o texto do rotulo esta certo -- isso e o literal congelado de
#     `tests/test_rotulos_por_idioma.py`, que compara contra texto escrito FORA do produto.
#   - O PINO (`ROTULO_DO_PRODUTO_MEDIDO`) pega TAMANHO DA CLASSE: quantos pedacos do artefato caem em
#     (iii-b), por base e por formato. Ele nao diz nada sobre o instrumento estar cego -- com o
#     conjunto errado ele mediria zero e concordaria com as tres bases que medem zero de verdade.
#
# E A AFIRMACAO DE `len(geracao.colunas)` VEM ANTES DE CONFIAR NA GUARDA, por igualdade e POR BASE.
# Sem ela, uma base de cruzamento cujo perfil viesse com zero coluna faria a igualdade de conjunto ser
# `set() == set()`, e a guarda de vacuidade ficaria ela mesma vazia.
# As colunas do PERFIL de cada base, medidas e pinadas por igualdade. A unidade e coluna do perfil, e
# nao coluna de arquivo: a base de cruzamento tem doze, que sao as das quatro fontes mais as do campo
# comum que o cruzamento cria.
COLUNAS_POR_BASE = {
    "vendas": 6, "qualidade": 6, "pequena": 5, "negocio": 6, "categorias": 5, "nivel": 12,
}


def _rotulos_esperados_de_iii_b(geracao: "Geracao") -> set[str]:
    """O conjunto que (iii-b) TEM de reconhecer, derivado das colunas DAQUELA geracao.

    A derivacao e feita aqui, e nao pedida a `_rotulos_do_produto`: e justamente a divergencia entre
    as duas que denuncia instrumento cego. Ela usa o mesmo caminho do produto
    (`rotulos.labels_for` com os apelidos da analise) porque nao existe outra fonte do rotulo de uma
    coluna -- o que esta prova afirma nao e que o TEXTO esta certo, e sim que o conjunto e o DAQUELA
    geracao, e nao outro.
    """
    fontes = [tabela["apelido"] for tabela in geracao.doc["fonte"].get("tabelas") or []]
    esperados: set[str] = set()
    for rotulo in rotulos.labels_for(geracao.colunas, fontes, None).values():
        esperados.add(rotulo)
        esperados.add(rotulo.lower())
        esperados.add(rotulo[0].lower() + rotulo[1:] if rotulo else rotulo)
    return esperados


def _instrumento_cego_de_iii_b(nome: str, geracao: "Geracao", produto: set[str]) -> str:
    """O motivo quando o conjunto de (iii-b) nao e o daquela geracao. Vazio quando ele esta certo."""
    esperados = _rotulos_esperados_de_iii_b(geracao)
    if produto == esperados:
        return ""
    faltando = sorted(esperados - produto)
    sobrando = sorted(produto - esperados)
    return (
        f"{nome}: o conjunto de rotulos do produto NAO e o das colunas desta geracao. "
        f"{len(faltando)} nome(s) faltando (ex.: {faltando[:4]}), {len(sobrando)} sobrando "
        f"(ex.: {sobrando[:4]}), {len(produto)} no conjunto contra {len(esperados)} esperados. "
        "Com o conjunto errado, a contagem de (iii-b) mede o instrumento e nao a classe -- e tres das "
        "seis bases medem zero de verdade, entao a comparacao do pino concordaria."
    )


def _exigir_instrumento_de_iii_b(nome: str, geracao: "Geracao", produto: set[str]) -> None:
    """A guarda, nas duas metades: o perfil tem as colunas que esta escrito, e o conjunto bate."""
    assert len(geracao.colunas) == COLUNAS_POR_BASE[nome], (
        f"{nome}: o perfil veio com {len(geracao.colunas)} coluna(s) e esta escrito "
        f"{COLUNAS_POR_BASE[nome]}. Esta afirmacao vem ANTES da igualdade de conjunto de proposito: "
        "com zero coluna, a igualdade seria entre dois conjuntos vazios e a guarda de vacuidade "
        "ficaria ela mesma vazia."
    )
    cego = _instrumento_cego_de_iii_b(nome, geracao, produto)
    assert not cego, cego


ROTULO_DO_PRODUTO_MEDIDO = {
    "vendas": {"docx": 1, "pdf": 1},
    "qualidade": {"docx": 1, "pdf": 1},
    "pequena": {"docx": 0, "pdf": 0},
    "negocio": {"docx": 0, "pdf": 0},
    "categorias": {"docx": 0, "pdf": 0},
    # A SEXTA BASE: seis pedacos por formato, de tres textos distintos. Ela e o motivo de a classe
    # deixar de depender de duas linhas nao-zero.
    "nivel": {"docx": 6, "pdf": 6},
}


def test_o_tamanho_da_classe_do_rotulo_humanizado_e_pinado_por_igualdade(em_pseudo):
    """(d) DO ACEITE DA PR B: (iii-b) ganha NUMERO, por entregavel e por igualdade.

    Motivo esperado, se falhar: a humanizacao de nome de coluna passou a produzir mais (ou menos)
    pedacos no artefato. Caiu porque alguem migrou uma porta de `rotulos.py` para o catalogo -- e ai
    o numero cai e a gaveta daquele item muda no inventario. Subiu, e ha rotulo novo chegando ao
    resumo que ninguem previu.
    """
    medido = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao)
        _exigir_instrumento_de_iii_b(nome, geracao, rotulos_produto)
        medido[nome] = {formato_: sum(1 for sobra in sobras(nos)
                                      if "iii-b" in classificar(sobra, geracao, painel,
                                                                rotulos_produto).split("+"))
                        for formato_, nos in sorted(geracao.nos.items())}
    assert medido == ROTULO_DO_PRODUTO_MEDIDO, (
        f"a classe (iii-b) mudou de tamanho: medido {medido}, declarado {ROTULO_DO_PRODUTO_MEDIDO}"
    )


# A FRACAO QUE A GUARDA ANTIGA TOLERAVA, medida pela auditoria: ela passava perdendo de 50 a 58 por
# cento do conjunto, porque `len(rotulos_produto)` conta tres formas de caixa por rotulo e
# `len(geracao.colunas)` conta uma coluna por coluna. A guarda nova nao tolera fracao nenhuma: ela e
# igualdade de conjunto, entao UM nome a menos ja acende.
FRACAO_QUE_A_GUARDA_ANTIGA_TOLERAVA = "de 50 a 58 por cento do conjunto, por base"


def test_a_guarda_do_instrumento_de_iii_b_pega_conjunto_cego_e_nao_so_vazio(em_pseudo):
    """A BATERIA DA GUARDA, nos dois sentidos, sobre as cenas que o achado A3 nomeou.

    A CENA 2 E O ACHADO: um conjunto NAO VAZIO e do MESMO TAMANHO, com nomes que nenhum artefato
    contem, passava pela guarda antiga inteiro -- ela comparava tamanho, e comparacao de tamanho nunca
    distingue conjunto cego de conjunto certo. Depois do conserto ela acende nomeando a diferenca.

    Motivo esperado, se falhar: a guarda voltou a olhar tamanho, ou deixou de nomear o que divergiu.
    As cenas sao sinteticas, deformam o conjunto EM MEMORIA e nao tocam arquivo nenhum.
    """
    nome, geracao = sorted(em_pseudo.items())[0]
    certo = _rotulos_do_produto(geracao)
    assert not _instrumento_cego_de_iii_b(nome, geracao, certo), (
        "o conjunto que o proprio instrumento devolve acendeu a guarda; a derivacao desta prova "
        "divergiu do produto e nenhuma das cenas abaixo mediria o que diz medir"
    )

    # 1. CONJUNTO VAZIO -- ja acendia na guarda antiga, e nao se perde isso.
    vazio = _instrumento_cego_de_iii_b(nome, geracao, set())
    assert vazio and nome in vazio and "faltando" in vazio, (
        f"conjunto vazio nao acendeu nomeando o instrumento e a base: {vazio!r}"
    )

    # 2. NAO VAZIO PORAM CEGO: mesmo tamanho, nomes que nenhum artefato contem. ESTE e o achado.
    cego = {f"ROTULOSINTETICO{indice:03d}" for indice in range(len(certo))}
    assert len(cego) == len(certo), "a cena perdeu o pe: ela tem de ter o MESMO tamanho"
    motivo = _instrumento_cego_de_iii_b(nome, geracao, cego)
    assert motivo and "sobrando" in motivo and "faltando" in motivo, (
        f"conjunto do mesmo tamanho com nomes inventados NAO acendeu: {motivo!r}. E a cena que a "
        "guarda antiga deixava passar, e e por ela que a comparacao de tamanho saiu."
    )

    # 3. CONJUNTO QUE PERDEU METADE: a guarda antiga tolerava; a nova acende.
    metade = set(sorted(certo)[: len(certo) // 2])
    assert _instrumento_cego_de_iii_b(nome, geracao, metade), (
        f"conjunto com metade dos nomes nao acendeu; a guarda antiga tolerava "
        f"{FRACAO_QUE_A_GUARDA_ANTIGA_TOLERAVA}"
    )
    # E a guarda NOVA nao tolera fracao nenhuma: um nome a menos ja acende.
    um_a_menos = certo - {sorted(certo)[0]}
    assert _instrumento_cego_de_iii_b(nome, geracao, um_a_menos), (
        "um nome a menos nao acendeu; a guarda ainda tem folga de tamanho dentro dela"
    )

    # 4. CONJUNTO DE OUTRA GERACAO: mesmo tamanho de ordem e nomes legitimos, so que de outra base.
    outro_nome, outra = sorted(em_pseudo.items())[1]
    assert _instrumento_cego_de_iii_b(nome, geracao, _rotulos_do_produto(outra)), (
        f"o conjunto da base {outro_nome!r} nao acendeu na base {nome!r}; a guarda nao esta presa "
        "aquela geracao"
    )


def test_a_afirmacao_de_colunas_por_base_vem_antes_da_guarda_de_conjunto(em_pseudo):
    """A OUTRA METADE: perfil com zero coluna faz a igualdade de conjunto virar `set() == set()`.

    Sem a afirmacao de `len(geracao.colunas)` por base, uma base de cruzamento cujo perfil viesse
    vazio passaria pela guarda -- os dois lados seriam o conjunto vazio --, e a guarda de vacuidade
    ficaria ela mesma vazia. Por isso a afirmacao de colunas vem ANTES, e por igualdade.

    Motivo esperado, se falhar: o perfil de uma base mudou de tamanho, ou alguem tirou a afirmacao de
    colunas e deixou so a igualdade de conjunto.
    """
    medido = {nome: len(geracao.colunas) for nome, geracao in sorted(em_pseudo.items())}
    assert medido == COLUNAS_POR_BASE, (
        f"as colunas por base mudaram: medido {medido}, declarado {COLUNAS_POR_BASE}"
    )
    # A CENA DE ZERO COLUNA, em memoria: a igualdade de conjunto NAO a pega, e a afirmacao de colunas
    # pega. As duas rodam na ordem certa, e e isso que esta prova afirma.
    nome, geracao = sorted(em_pseudo.items())[0]
    vazia = Geracao(geracao.nos, geracao.doc, [], geracao.valores)
    assert not _instrumento_cego_de_iii_b(nome, vazia, set()), (
        "a cena perdeu o pe: com zero coluna os dois lados sao o conjunto vazio, e e justamente por "
        "isso que a igualdade de conjunto sozinha nao basta"
    )
    with pytest.raises(AssertionError) as erro:
        _exigir_instrumento_de_iii_b(nome, vazia, set())
    assert "coluna(s) e esta escrito" in str(erro.value), (
        f"a guarda reprovou por outro motivo: {erro.value}"
    )


def test_o_tamanho_do_furo_de_texto_de_painel_e_pinado_por_igualdade(em_pseudo):
    """O furo do painel tem TAMANHO MEDIDO, e nao so nome.

    Motivo esperado, se falhar: o texto de painel que chega ao resumo cresceu ou encolheu. Cresceu e
    o furo esta maior do que esta escrito; encolheu e alguem migrou parte dele sem dizer. Furo com
    nome e sem numero e a forma que "declarado" assume quando ninguem mede.
    """
    medido = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao)
        medido[nome] = sum(1 for sobra in sobras(geracao.nos["docx"])
                           if "v" in classificar(sobra, geracao, painel, rotulos_produto).split("+"))
    assert medido == PAINEL_MEDIDO, (
        f"o texto de painel que chega ao resumo mudou: medido {medido}, declarado {PAINEL_MEDIDO}.\n"
        + SAIDA_DO_PAINEL
    )
    assert len(SAIDA_DO_PAINEL) > 60


def test_o_que_sobra_em_v_sem_outra_classe_e_so_a_moeda(em_pseudo):
    """O PINO QUE MEDE O QUE A PR D FECHOU: quantos pedacos de (v) NAO tem outra classe.

    A contagem de (v) sozinha nao responde isso, e e por isso que este caso existe ao lado dela: (v) e
    atribuida por SUBSTRING de texto de painel gravado, e o gravado nao muda nesta PR. Entao numero,
    ano e simbolo que aparecam dentro de um titulo gravado continuam em (v) depois de o titulo passar a
    sair do catalogo. Aqui cada pedaco de (v) e reclassificado com o conjunto de texto de painel VAZIO:
    o que sobra sem classe nenhuma e o residuo de verdade.

    O QUE ESTE CASO PEGA: um pedaco de texto de painel voltando a nascer fora do catalogo -- ele
    apareceria aqui sem classe nenhuma e a contagem subiria, nomeando a base. O QUE ELE NAO PEGA: o
    texto estar ERRADO; quem pega isso e o golden e a grade de `test_texto_de_painel_por_idioma.py`.

    Motivo esperado, se falhar: o residuo mudou de tamanho. Se cresceu, uma superficie de painel saiu
    do catalogo; se encolheu, a moeda passou a ter forma por idioma -- e ai a declaracao e que esta
    velha.
    """
    # A PROPRIEDADE VEM PRIMEIRO: sem alfanumerico no simbolo, `classificar` daria classe aos pedacos
    # da moeda e o residuo cairia a zero sem o produto ter mudado. Veja o comentario de
    # `MOEDA_DO_RESIDUO`.
    assert any(ch.isalnum() for ch in MOEDA_DO_RESIDUO), (
        f"o simbolo da moeda padrao ({MOEDA_DO_RESIDUO!r}) nao tem alfanumerico. O pino abaixo so "
        "mede residuo porque pedaco sem alfanumerico ganha classe em `classificar`: com simbolo puro "
        "ele cairia a zero sem o produto ter mudado, e o numero mudaria de significado sem mudar de "
        "nome. Remeca o residuo e reescreva a propriedade antes de reescrever o pino."
    )
    medido = {}
    moeda_de_fora = {}
    for nome, geracao in sorted(em_pseudo.items()):
        painel = _texto_de_painel(geracao.doc)
        rotulos_produto = _rotulos_do_produto(geracao)
        orfaos = [sobra for sobra in sobras(geracao.nos["docx"])
                  if "v" in classificar(sobra, geracao, painel, rotulos_produto).split("+")
                  and not classificar(sobra, geracao, set(), rotulos_produto)]
        medido[nome] = len(orfaos)
        moeda_de_fora[nome] = [sobra for sobra in orfaos if MOEDA_DO_RESIDUO not in sobra]
    assert medido == PAINEL_SEM_OUTRA_CLASSE, (
        f"o residuo de (v) mudou de tamanho: medido {medido}, declarado {PAINEL_SEM_OUTRA_CLASSE}.\n"
        + SAIDA_DO_PAINEL
    )
    # E TODO ELE CARREGA A MOEDA: a declaracao acima nao diz so QUANTO, diz O QUE. Sem esta metade, o
    # numero poderia fechar com um residuo de natureza completamente diferente.
    sem_moeda = {nome: pedacos for nome, pedacos in sorted(moeda_de_fora.items()) if pedacos}
    assert not sem_moeda, (
        f"pedaco(s) de residuo que NAO carregam a moeda {MOEDA_DO_RESIDUO!r}: {sem_moeda}. A "
        "declaracao diz que o residuo e a moeda, e ela deixou de ser verdade."
    )


# ------------------------------------------------------------------------------------------------
# O NUMERO GRAVADO EM PORTUGUES, DEPOIS DO CONSERTO: nenhum.
#
# ESTA E A INVERSAO. O commit anterior desta PR afirmava o contrario, com a contagem por entregavel
# medida (vendas 8, qualidade 7, pequena 1, negocio 4, categorias 5, nos dois formatos: 50 pedacos), e
# ficava verde na `main` -- `negocio._num`/`_pct` chamavam `formato.numero(value, digits)` SEM idioma e
# gravavam a string pronta (`"2.214,4"`, `"75,7%"`) dentro de `mensagens[campo].args.num_*`, no cofre.
#
# A MEDIDA TINHA DIVERGIDO DO PLANO, e a divergencia vai no corpo da PR: o plano dizia que o defeito
# chegava ao resumo "das bases com conclusao numerica (`negocio`, `categorias`)"; medido na PR A1,
# quando o golden tinha cinco bases, ele chegava a TODAS elas, nos dois formatos.
#
# AGORA O NUMERO SAI DA ESPECIFICACAO, escrito por `formato` no idioma da renderizacao, e a contagem e
# ZERO. A classe `ii-pt` saiu de `classificar` junto: numero com separador de `pt-BR` dentro de um
# resumo em `xx` nao tem mais classe nenhuma, e por isso a recaida reprova duas vezes -- aqui, pela
# contagem, e em (P1), como no sem classe.
NUMERO_GRAVADO_MEDIDO = {
    "vendas": {"docx": 0, "pdf": 0},
    "nivel": {"docx": 0, "pdf": 0},
    "qualidade": {"docx": 0, "pdf": 0},
    "pequena": {"docx": 0, "pdf": 0},
    "negocio": {"docx": 0, "pdf": 0},
    "categorias": {"docx": 0, "pdf": 0},
}


def test_nenhum_numero_do_resumo_em_pseudo_idioma_vem_gravado_em_portugues(em_pseudo):
    """O ACEITE (c1): numero algum do resumo em `xx` carrega separador de `pt-BR`.

    Numero com separador do portugues dentro de um resumo renderizado em outro idioma so pode ter uma
    origem: ele foi formatado na GRAVACAO, e nenhum idioma de saida o alcanca. Aqui ele e procurado no
    artefato inteiro, pedaco por pedaco, e tem de nao existir.

    Motivo esperado, se falhar: um sitio voltou a gravar numero ja formatado dentro de `args`, ou um
    campo gravado novo (fora do catalogo) passou a chegar ao resumo com numero em portugues dentro.
    """
    achados = []
    for nome, geracao in sorted(em_pseudo.items()):
        for formato_, nos in sorted(geracao.nos.items()):
            for sobra in sobras(nos):
                for casado in NUMERO_GRAVADO_EM_PORTUGUES.findall(sobra):
                    achados.append(f"  {nome}-resumo.{formato_}: {casado!r} em {sobra!r}")
    assert not achados, (
        f"{len(achados)} numero(s) com separador de `pt-BR` num resumo renderizado em `xx`:\n"
        + "\n".join(achados[:20])
        + "\n\nEle foi formatado na GRAVACAO, e nenhum idioma de saida o alcanca. O numero de um "
          "`args` gravado tem de ser especificacao (`mensagens.numero`/`percentual`)."
    )
    # E a contagem POR ENTREGAVEL fica pinada por igualdade, para a prova nao virar "nao achei nada"
    # quando a geracao colapsar: o piso de nos e a particao total rodam ao lado, nos outros casos.
    medido = {nome: {formato_: sum(1 for sobra in sobras(nos)
                                   if NUMERO_GRAVADO_EM_PORTUGUES.search(sobra))
                     for formato_, nos in sorted(geracao.nos.items())}
              for nome, geracao in sorted(em_pseudo.items())}
    assert medido == NUMERO_GRAVADO_MEDIDO, (
        f"a contagem por entregavel mudou: medido {medido}, declarado {NUMERO_GRAVADO_MEDIDO}"
    )


def test_a_recaida_do_numero_gravado_fica_sem_classe_e_p1_reprova(em_pseudo):
    """A OUTRA METADE DA INVERSAO, e ela foi MEDIDA e nao suposta.

    A primeira tentativa desta prova dizia que bastava TIRAR a classe `ii-pt` para a recaida virar no
    sem classe. Medido, isso era falso: a expressao de (ii) tambem casa com digito solto, entao ela
    comia `2`, `214` e `4` de `2.214,4` e deixava `. ,` -- sem alfanumerico, o pedaco passava por (ii)
    e a recaida ficava invisivel. A classe nao saiu: ela INVERTEU DE SINAL, e e isso que se mede aqui.

    As cenas sao sinteticas e passam pela MESMA funcao que (P1) usa -- bateria com regra propria prova
    o comportamento de uma guarda que nao existe em producao.
    """
    qualquer = em_pseudo["negocio"]
    painel = _texto_de_painel(qualquer.doc)
    rotulos_produto = _rotulos_do_produto(qualquer)
    for plantado in ("2.214,4", "75,7%", "1.234,56", "inclinação de 2.214,4 ao mês"):
        assert not classificar(plantado, qualquer, painel, rotulos_produto), (
            f"a cena {plantado!r} tem classe. Numero gravado em portugues precisa cair FORA de toda "
            "classe, senao (P1) nao reprova na recaida."
        )
    # E o controle da outra direcao: o MESMO numero na convencao da renderizacao TEM classe (ii), e o
    # numero sem separador nenhum tambem -- senao a recusa reprovaria no legitimo.
    for legitimo in ("2_214'4", "75'7%", "1_234'56", "1400", "2026-12-31 23:45:07"):
        # "esta em (ii)" e nao "e so (ii)": o `%` tambem e sufixo GRAVADO de painel nesta base, entao
        # `75'7%` sai como `v+ii`. Exigir igualdade mediria a base, e nao a classe.
        assert "ii" in classificar(legitimo, qualquer, painel, rotulos_produto).split("+"), (
            f"{legitimo!r} e numero escrito na renderizacao e devia cair em (ii)"
        )
    # E DADO DO CLIENTE com a mesma cara continua passando: a recusa confere contra os valores da base,
    # e nao contra a forma. Sem esta excecao, um codigo como `12.345` na base reprovaria no legitimo.
    valor_do_cliente = next((valor for valor in qualquer.valores
                             if NUMERO_GRAVADO_EM_PORTUGUES.fullmatch(str(valor))), None)
    cena = Geracao(qualquer.nos, qualquer.doc, qualquer.colunas, qualquer.valores | {"12.345"})
    assert classificar("12.345", cena, painel, rotulos_produto), (
        "valor da base com cara de numero em portugues tem de continuar COM classe; a recusa confere "
        "contra os valores da base, e nao contra a forma"
    )
    assert not classificar("12.345", qualquer, painel, rotulos_produto), (
        "o MESMO texto, sem estar na base, tem de ficar sem classe -- senao a recusa nao discrimina "
        "origem nenhuma e a excecao de dado do cliente seria uma porta aberta"
    )
    assert valor_do_cliente is None, (
        f"a base sintetica passou a ter um valor com a forma do portugues ({valor_do_cliente!r}); a "
        "contagem de zero acima deixou de ser so sobre numero gravado"
    )


def test_a_classe_do_numero_gravado_pega_a_cena_sintetica_e_poupa_a_do_pseudo_idioma():
    """A PROPRIEDADE DO INSTRUMENTO, nos dois sentidos, com cena sintetica em memoria.

    Sem isto, `ii-pt` poderia estar verde por casar com qualquer numero -- e ai a contagem acima nao
    distinguiria numero gravado de numero escrito na renderizacao, que e a unica coisa que ela mede.

    As cenas sao sinteticas e nao tocam arquivo nenhum.
    """
    for texto in ("2.214,4", "75,7%", "-0,0", "553,37", "1.200", "-10,6 p.p."):
        assert NUMERO_GRAVADO_EM_PORTUGUES.search(texto), (
            f"{texto!r} e numero escrito na convencao do portugues e a classe nao o viu"
        )
    for texto in ("2_214'4", "75'7%", "-0'0", "1_200", "2026-12-31 23:45:07", "1400", "Norte"):
        assert not NUMERO_GRAVADO_EM_PORTUGUES.search(texto), (
            f"{texto!r} nao e numero da convencao do portugues e a classe o acusou"
        )


def test_o_numero_gravado_nao_aparece_no_caminho_em_portugues(em_portugues):
    """CONTROLE POSITIVO DA OUTRA DIRECAO: em `pt-BR` o numero gravado E o numero certo.

    O defeito nao e o numero: e a ORIGEM dele. O MESMO resumo renderizado em portugues tem de ter
    numero em portugues, e e isso que esta prova afirma -- se nao tivesse, a classe `ii-pt` estaria
    medindo um defeito do INSTRUMENTO (extrator ou geracao que colapsou) e nao do produto.

    Aqui nao se classifica pedaco: em `pt-BR` nao ha envelope `[xx: ... ]`, entao `sobras` devolve o
    documento inteiro e TODA frase do catalogo viria "sem classe". A particao so faz sentido no
    pseudo-idioma, e e por isso que ela mora la.
    """
    for nome, geracao in sorted(em_portugues.items()):
        for formato_, nos in sorted(geracao.nos.items()):
            texto = "\n".join(nos)
            assert NUMERO_GRAVADO_EM_PORTUGUES.search(texto), (
                f"{nome}-resumo.{formato_}: nenhum numero em portugues no resumo em portugues; o "
                "extrator ou a geracao colapsou"
            )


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

    A chave escolhida e `resumo.secao.resumo_executivo`, que TODAS as bases de (P1) imprimem: com ela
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
        rotulos_produto = _rotulos_do_produto(geracao)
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
    # `build_business` chama as doze regras dentro de `try`, entao as doze executam -- e so
    # `conclusoes_alcancadas` delas produzem conclusao nas bases do golden.
    # 51 -> 53 no passo 7: `sigilo.protect_view` e a constante da chave dela entraram no recorte.
    # 53 -> 70 na PR A2: `nivel.py` entrou inteiro (dez corpos do fecho, quatro funcoes chamadas de
    # fora do modulo e tres constantes de chave).
    # 70 -> 97 na PR D: o texto de painel entrou -- `negocio.build_panels`/`_panel`/`_com_visual` e
    # seis constantes, os tres construtores de painel de `nivel.py`, `report._texto_do_tema` com a
    # constante da chave, e `indicadores.py` com dez nomes (a tabela `MONTHS` dele saiu do produto na
    # mesma PR, por ter ficado sem consumidor).
    "funcoes_do_recorte": 97,
    # 31 -> 32 no passo 7: `sigilo.protect_view` entrou no recorte e o rastreio o ve, porque o servico
    # o CHAMA em toda geracao. O alcance aqui e de CHAMADA: nenhuma base do golden liga o minimo de
    # grupo (`minimo_celula`), entao `protect_view` devolve a copia de exibicao na primeira linha e a
    # nota de protecao NAO chega a entregavel nenhum das bases daquela rodada. Quem prende o texto
    # dela e
    # `tests/test_grupos_pequenos.py`, que liga a protecao e le o documento.
    # 32 -> 43 na PR A2: a sexta base EXERCITA ONZE corpos novos do recorte, MEDIDOS pelo rastreio e
    # nao supostos -- `level_reading`, `level_labels`, `choose_measures`, `_cross_sql`,
    # `_within_pair`, `_lit`, `_comma`, `dentro_da_uf`, `limite_de_pessoas`, `aviso_de_tamanho` e
    # `size_note`.
    # 43 -> 54 na PR D, MEDIDO pelo rastreio: os onze corpos novos que a geracao de fato executa sao os
    # que montam painel (`build_panels`, `_panel`, `_com_visual`, `_lower`, `level_panels`,
    # `_painel_de_nivel`, `_painel_inline_de_nivel`, `windows`, `_label`, `_label_mensagens`, `_mes`).
    # O numero e de ALCANCE e nunca de universo -- as outras 44 estao no recorte e nao sao executadas
    # pelas seis bases.
    #
    # TRES FUNCOES DE `nivel.py` FICAM FORA DO ALCANCE, e cada uma por um motivo medido:
    #   `por_mil` e `per_thousand_words` -- a base do golden nao tem denominador, entao nenhuma coluna
    #     `_por_mil` existe nela e o ramo nem roda;
    #   `within_reading` -- ela e a forma em TEXTO da frase de dentro da UF, e `level_reading` usa a
    #     ESPECIFICACAO (`dentro_da_uf`) direto. Ela so e chamada pela grade.
    # A rede das tres e `tests/test_frases_do_nivel.py`, que as chama direto em todos os ramos.
    #
    # AS TRES CONSTANTES (`CHAVE_DO_*`) nao aparecem aqui por construcao: o rastreio conta CHAMADA, e
    # constante nao se chama. Elas estao no recorte pelo literal que guardam, que (P2) classifica.
    "funcoes_alcancadas": 54,
    "conclusoes_no_recorte": 12,
    # 3 ate a rodada 1 da auditoria da PR #13. A quinta base do golden (`categorias`) entrou para
    # alcancar os dois sitios de juncao, e ela trouxe `_categories` junto: o alcance de (P1) subiu de
    # TRES para QUATRO conclusoes, medido pelos ids gravados e nao por chamada.
    "conclusoes_alcancadas": 4,
}

# As funcoes de conclusao que as bases do golden NAO executam, cada uma com o motivo MEDIDO.
#
# A CARDINALIDADE SAIU DAQUI, e a saida e conserto da reconferencia da PR #21: estes motivos diziam
# "as quatro bases" desde a era de quatro, e atravessaram DUAS PRs que acrescentaram base sem que
# ninguem os relesse. O que cada motivo afirma -- que a coluna nao existe -- continua medido e vale
# para as bases `tipo: arquivo`; a SEXTA e `tipo: cruzamento` e nao chega a chamar `build_business`,
# entao nenhuma destas funcoes roda nela por outro motivo ainda.
# Quem guarda o TAMANHO do conjunto e o pino de `ALCANCE_DO_PSEUDO`, nao esta prosa.
# A rede delas e a grade de `tests/test_frases_do_resumo.py`, que executa a funcao de verdade contra
# a frase de 5754e46 -- e a particao abaixo cobra o caso nomeado para cada uma.
FORA_DO_ALCANCE: dict[str, str] = {
    "_delay": "as bases nao tem coluna de data de entrega nem de data prometida, entao nao ha "
              "atraso para medir",
    "_concentration": "as bases do golden nao tem coluna de vendedor, e sem vendedor a "
                      "conclusao nem roda",
    "_repeat": "so a base `negocio` tem cliente e pedido juntos, e nela a recompra e de 100%, acima "
               "do corte de 20% que a conclusao exige",
    "_freight": "as bases do golden nao tem coluna de frete, e o frete e condicao da conclusao",
    "_losses": "as bases nao tem coluna de situacao com valor de cancelamento dentro",
    "_abc": "a curva ABC precisa de produto ou categoria com valor; na base `negocio` o total de "
            "itens da classe fica abaixo do minimo de 20",
    "_rfm": "o segmento de alto valor sem retorno nao se forma nas bases do golden: nenhuma delas "
            "tem cliente que gastou muito e sumiu",
    "_themes": "nenhuma das bases do golden tem coluna de comentario ou texto livre",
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
