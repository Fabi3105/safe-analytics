"""O ANO NAO AGRUPA, MEDIDO NO DOCUMENTO ENTREGUE -- e o zero e um zero medido.

O DEFEITO, achado pela PR C e decidido pelo Mestre em 2026-12-17: com um catalogo que agrupa o milhar
por convencao de idioma, o ano saia `Jan/2,025` dentro do documento. A regra que isso viola ja estava
escrita em TRES sitios do produto antes desta PR -- "`2.024` nao e ano em lingua nenhuma" --, entao nao
havia escolha de produto a fazer: havia regra escrita que o caminho ingles nao cumpria.

O MECANISMO: `milhar=False` colapsou DUAS INTENCOES, e `milhar or modo.agrupa_sempre` tratava as duas
como a primeira -- (1) "a forma antiga DESTE SITIO nao agrupava", que a convencao do idioma sobrepoe
DE PROPOSITO, e (2) "agrupar isto estaria errado em QUALQUER idioma", que e o ano. O conserto e o
terceiro estado de `milhar` (`formato.NUNCA`), e o desenho dele esta contado em `formato.py`.

================================================================================================
POR QUE ESTE MODULO EXISTE, SE JA HA PROVA UNITARIA
================================================================================================

Porque prova unitaria nao e testemunha de documento, e a guarda que este modulo substitui dizia isso
em voz alta: ate `d7c797c`, `tests/test_catalogo_do_resumo.py` afirmava que NENHUMA testemunha de
documento podia ver o defeito. Dois motivos medidos: nao existe `catalogo/en-US.json` (ele e a PR C), e
o pseudo-idioma de (P1) declara `agrupa_sempre=False` de proposito, para nao medir duas mudancas de uma
vez. Entao o ramo verdadeiro de `agrupa_sempre` nao tinha cena em documento nenhum.

AQUI ELE TEM. O instrumento e um SEGUNDO pseudo-idioma, `xg`, igual ao de (P1) em tudo menos no
agrupamento: `agrupa_sempre=True`. Ele nao e idioma do produto e nao entra em `IDIOMAS_DISPONIVEIS` --
e instrumento, como o `xx` de (P1), e pela mesma razao: o `en-US` de verdade e a PR C, e esta PR nao
pode depender dela para provar o proprio conserto.

A GERACAO E A MESMA FUNCAO DE (P1), importada e nao copiada (`_gerar`): duas funcoes de geracao
parecidas divergiriam no dia em que uma base nova entrasse, e a prova passaria a ser sobre outra coisa.
As bases tambem sao as de (P1), DERIVADAS de `golden.BASES`.

================================================================================================
O QUE ESTE MODULO MEDE, E O QUE ELE NAO MEDE
================================================================================================

MEDE: o RESUMO de cada base de (P1), em PDF e em DOCX, renderizado em `xg` -- a mesma superficie de
(P1), pelo mesmo extrator. Conta, por entregavel, as ocorrencias do ano na forma AGRUPADA e na forma
NUA, com os anos DERIVADOS do periodo da propria analise.

NAO MEDE: o relatorio completo nem o dossie (a geracao de (P1) monta o resumo, e este modulo nao
duplica a geracao para nao duplicar tambem o custo); nao mede `en-US` de verdade, que nao existe neste
head; e nao mede a tela, que nao tem consumidor de `milhar` nenhum -- medido, e declarado no gemeo em
JavaScript. A contagem publicada aqui e portanto SOBRE O RESUMO, e nao sobre os trinta entregaveis do
golden: numero com unidade, e a unidade e esta.

Base sintetica, gerada pelo proprio teste, relogio congelado, em pasta descartavel. Nenhum dado real.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import golden_documentos as golden
from safe_analytics import formato, mensagens, negocio
from test_resumo_em_pseudo_idioma import CONVENCAO_DO_PSEUDO, _gerar, catalogo_pseudo

# O SEGUNDO PSEUDO-IDIOMA: igual ao de (P1), e AGRUPANDO SEMPRE.
#
# Os separadores sao os MESMOS de (P1) de proposito -- `_` para milhar e `'` para decimal --, e nao
# novos: eles ja sao distintos dos do portugues (conferido por caso proprio la), entao um ano agrupado
# aparece aqui como `2_026`, que nao e forma de idioma nenhum do produto e nao pode vir gravado de
# lugar nenhum. Separador novo so acrescentaria uma variavel a prova.
#
# O UNICO CAMPO QUE MUDA E `agrupa_sempre`, e e isso que faz deste modulo uma testemunha do ramo que
# (P1) nao alcanca. A derivacao abaixo garante que ele e o unico: campo novo na `Convencao` entra aqui
# com o valor de (P1) sozinho, e nao fica esquecido.
RAIZ = Path(__file__).resolve().parents[1]

PSEUDO_QUE_AGRUPA = "xg"
CONVENCAO_QUE_AGRUPA = CONVENCAO_DO_PSEUDO._replace(agrupa_sempre=True)


def test_o_pseudo_idioma_que_agrupa_difere_do_de_p1_em_um_campo_so():
    """PISO DE CEGUEIRA DO INSTRUMENTO: se ele diferir em mais de um campo, mede mais de uma coisa.

    Motivo esperado, se falhar: alguem mexeu na convencao de (P1) ou nesta, e as duas deixaram de ser
    a mesma convencao com um unico campo trocado -- a partir dai, uma diferenca de texto entre os dois
    artefatos pode vir do agrupamento OU do outro campo, e a prova para de discriminar. OU a porta do
    produto parou de separar os tres estados, que e a ultima assercao deste caso: ela e do PRODUTO e
    nao do instrumento, e esta aqui por rodar antes de qualquer documento ser gerado. A mensagem de
    cada assercao diz de qual dos dois ela e.
    """
    diferentes = [campo for campo in formato.Convencao._fields
                  if getattr(CONVENCAO_QUE_AGRUPA, campo) != getattr(CONVENCAO_DO_PSEUDO, campo)]
    assert diferentes == ["agrupa_sempre"], (
        f"as duas convencoes de instrumento diferem em {diferentes}; elas tem de diferir SO no "
        "agrupamento"
    )
    assert CONVENCAO_QUE_AGRUPA.agrupa_sempre is True
    assert CONVENCAO_DO_PSEUDO.agrupa_sempre is False
    # E ELE AGRUPA DE VERDADE, afirmado por valor antes de qualquer documento ser gerado: instrumento
    # que nao agrupa mediria zero ano agrupado por nao agrupar nada, e o zero pareceria conserto.
    nos_dois = {"pt-BR": formato.CONVENCOES["pt-BR"], PSEUDO_QUE_AGRUPA: CONVENCAO_QUE_AGRUPA}
    assert formato.agrupamento(False, nos_dois[PSEUDO_QUE_AGRUPA]) is True
    assert formato.agrupamento(False, nos_dois["pt-BR"]) is False
    assert formato.agrupamento(formato.NUNCA, nos_dois[PSEUDO_QUE_AGRUPA]) is False


def _registrar(monkeypatch) -> None:
    """Poe `xg` nas duas tabelas: a convencao de formato e o catalogo de mensagens.

    O CATALOGO E O DE (P1), com os envelopes `[xx: ... ]`: ele ja existe, ja e derivado do `pt-BR` e ja
    tem piso de cegueira proprio. O que importa aqui e a CONVENCAO, e o catalogo so precisa existir
    para o documento sair.
    """
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO_QUE_AGRUPA, CONVENCAO_QUE_AGRUPA)
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO_QUE_AGRUPA, catalogo_pseudo())


# ------------------------------------------------------------------------------------------------
# AS DUAS FORMAS DO ANO, DERIVADAS DA CONVENCAO -- nunca escritas a mao
# ------------------------------------------------------------------------------------------------

def _agrupado(ano: int, modo: formato.Convencao) -> str:
    """O ano como ele sairia se a convencao do idioma o alcancasse: `2_026`."""
    return f"{ano:,}".replace(",", modo.milhar)


def _nu(ano: int) -> str:
    """O ano como ele tem de sair: `2026`, em idioma nenhum diferente."""
    return str(ano)


def test_as_duas_formas_do_ano_sao_distintas_e_derivadas():
    """PISO DE CEGUEIRA da contagem: se as duas formas coincidissem, contar uma seria contar a outra."""
    for ano in (2024, 2025, 2026):
        assert _agrupado(ano, CONVENCAO_QUE_AGRUPA) != _nu(ano)
        assert _agrupado(ano, CONVENCAO_QUE_AGRUPA) == f"{str(ano)[0]}{CONVENCAO_QUE_AGRUPA.milhar}{str(ano)[1:]}"
    # E a forma agrupada NAO aparece em portugues: ela e do instrumento, e nao pode vir gravada.
    assert CONVENCAO_QUE_AGRUPA.milhar not in formato.CONVENCOES["pt-BR"].milhar


def _anos_da_analise(doc: dict) -> set[int]:
    """Os anos que o resumo desta analise pode escrever, DERIVADOS do periodo gravado.

    Nunca uma lista a mao: base nova com outro periodo mudaria os anos, e uma lista escrita ficaria
    certa por acidente ate o dia em que ficasse errada em silencio. Base sem periodo devolve conjunto
    VAZIO, e e assim que "cinco das seis bases" sai por derivacao em vez de por contagem narrada.
    """
    periodo = (doc.get("negocio") or {}).get("periodo") or {}
    if not periodo.get("rotulo"):
        return set()
    anos = {int(str(periodo[chave])[:4]) for chave in ("inicio", "fim") if periodo.get(chave)}
    if not anos:
        return set()
    # A janela da comparacao pode recuar ate doze meses alem do inicio, e o ano dela tambem e escrito.
    return set(range(min(anos) - 1, max(anos) + 1))


def _contar(nos: list[str], alvos: set[str]) -> int:
    """Quantas vezes qualquer um dos alvos aparece na sequencia de nos do entregavel.

    A SEQUENCIA E JUNTADA ANTES DE CONTAR, pelo mesmo motivo de (P1): o PDF quebra a linha no meio da
    frase, e um ano partido em dois nos nao seria achado em no nenhum. O separador e a quebra de linha,
    que nao aparece dentro de numero.
    """
    texto = "\n".join(nos)
    return sum(len(re.findall(re.escape(alvo), texto)) for alvo in sorted(alvos))


# ------------------------------------------------------------------------------------------------
# A GERACAO, duas vezes: com a porta certa e com a porta COLAPSADA
# ------------------------------------------------------------------------------------------------
#
# A SEGUNDA GERACAO E O QUE TORNA O ZERO DA PRIMEIRA LEGIVEL. Ela roda com `formato.agrupamento`
# trocada pela forma COLAPSADA -- a de `d7c797c`, `milhar or modo.agrupa_sempre`, que nao conhece o
# terceiro estado -- e conta os mesmos anos nos mesmos entregaveis. Sem ela, "zero ano agrupado" nao se
# distingue de "o instrumento nao ve ano nenhum", e foi exatamente essa classe de verde que custou
# rodadas nesta serie.

def _colapsada(contador: dict):
    """`formato.numero` com os dois sentidos COLAPSADOS, e com contador no caminho do produto.

    O COLAPSO E FIEL A `d7c797c`, e isso e conta e nao impressao. Naquele head o terceiro estado nao
    existia e a porta era `agrupa = milhar or modo.agrupa_sempre`. Reescrever `NUNCA` para `False` na
    entrada de `numero` da o MESMO resultado nos tres estados: `True` agrupa; `False` cai em
    `agrupa_sempre`, que era o que fazia; e `NUNCA`, que naquele head seria escrito `False` pelo sitio,
    cai em `agrupa_sempre` tambem -- que e exatamente o defeito medido pela PR C.

    A CENA E UM PATCH SO, e no ponto em que o VALOR passa. Patchar a porta (`agrupamento`) colapsaria do
    mesmo jeito, mas la o valor do numero nao chega -- e e o valor que diz QUAIS anos a cena alcancou.
    Cena curta e com o dado que o canario precisa vale mais do que duas cenas.

    O CONTADOR SEPARA ENTREGA DE ACERTO, em tres niveis: `pedidas` conta toda chamada a `numero`,
    `do_ano` conta as que vieram pelo terceiro estado, e `anos` guarda QUAIS valores vieram. Contar so a
    entrega mediria o patch carregar e nunca casar com nada, que e o canario que esta serie ja viu
    passar verde.
    """
    real = formato.numero

    def porta(valor, casas=2, *, milhar=True, minimo=None, idioma=formato.IDIOMA_PADRAO):
        contador["pedidas"] = contador.get("pedidas", 0) + 1
        if milhar == formato.NUNCA:
            contador["do_ano"] = contador.get("do_ano", 0) + 1
            contador.setdefault("anos", set()).add(valor)
            milhar = False  # O COLAPSO: o que `d7c797c` escrevia no sitio do ano.
        return real(valor, casas, milhar=milhar, minimo=minimo, idioma=idioma)

    return porta


# O CANARIO PINA CONTEUDO E CONTAGEM, e o conteudo vem primeiro -- porque foi a contagem que se mostrou
# fragil, e a medida fica aqui em vez de na memoria de quem mediu.
#
# A PRIMEIRA VERSAO DESTE MODULO PUBLICAVA OUTRO NUMERO, medido com as fixtures que desfaziam o patch
# DEPOIS do `yield` e com a cena sobre `agrupamento` em vez de sobre `numero`. Arranjo diferente, medida
# diferente: por isso aquele numero nao aparece como pino em lugar nenhum, e este foi remedido do zero.
#
# A CONTAGEM CONTINUA PINADA POR IGUALDADE, porque "maior que zero" nao distingue "casou o que tinha de
# casar" de "casou alguma coisa". Mas quem sustenta o canario e o CONJUNTO DE ANOS: ele nao depende de
# quantas vezes o produto reconstroi a mesma frase, so de o produto ter perguntado pelo ano de cada
# periodo. Se a contagem divergir num ambiente e o conjunto continuar inteiro, o que mudou foi o numero
# de reconstrucoes e nao o alcance da cena -- e a mensagem de falha diz isso.
ANOS_QUE_A_CENA_ALCANCA = {2023, 2024, 2025, 2026, 2027}


# O PATCH SAI ANTES DO `yield`, E ISSO FOI MEDIDO E NAO E ESTILO.
#
# A primeira versao destas duas fixtures desfazia o patch no `finally`, depois do `yield` -- a forma
# usual. Com escopo de MODULO, o `finally` so roda no FIM DO MODULO, entao `formato.agrupamento`
# continuava trocada pela forma COLAPSADA durante todos os casos seguintes: medido, o caso do gravado
# velho reprovava quando o modulo inteiro rodava e passava sozinho. Prova que depende da ORDEM dos
# casos e prova que mede outra coisa.
#
# Entao a geracao e a UNICA parte dentro do patch, e o que a fixture entrega e DADO JA EXTRAIDO: os nos
# de texto dos entregaveis, que nao dependem mais de nada trocado. A cena fica curta de proposito.


def _render_com(patch, pasta, contador=None):
    """Gera os resumos em `xg`, opcionalmente com a porta COLAPSADA, e desfaz tudo antes de devolver."""
    _registrar(patch)
    if contador is not None:
        patch.setattr(formato, "numero", _colapsada(contador))
    try:
        return _gerar(patch, pasta, PSEUDO_QUE_AGRUPA)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def com_a_porta_certa(tmp_path_factory):
    """Os resumos em `xg` com o produto como ele esta. Caro: uma vez por modulo."""
    from _pytest.monkeypatch import MonkeyPatch

    return _render_com(MonkeyPatch(), tmp_path_factory.mktemp("agrupa"))


@pytest.fixture(scope="module")
def com_a_porta_colapsada(tmp_path_factory):
    """Os mesmos resumos com a porta de `d7c797c`, e o contador do caminho do produto."""
    from _pytest.monkeypatch import MonkeyPatch

    contador: dict[str, int] = {}
    geracao = _render_com(MonkeyPatch(), tmp_path_factory.mktemp("colapsada"), contador)
    return geracao, contador


def test_a_porta_do_produto_fica_de_pe_depois_das_cenas(com_a_porta_certa, com_a_porta_colapsada):
    """A GUARDA DA PROPRIA CENA: a porta colapsada nao pode sobreviver a fixture que a instalou.

    Ela existe porque o defeito ja aconteceu neste modulo: com `patch.undo()` depois do `yield` e
    escopo de modulo, a porta trocada atravessava os casos seguintes. Este caso pede as DUAS fixtures
    de proposito, para rodar depois das duas, e afirma a porta por VALOR.

    Motivo esperado, se falhar: alguem voltou a desfazer o patch no `finally` de uma fixture de modulo.
    """
    assert formato.numero(2024, 0, milhar=formato.NUNCA, idioma="en-US") == "2024", (
        "a cena COLAPSADA sobreviveu a fixture que a instalou; os casos seguintes medem o produto errado"
    )
    assert formato.numero(2024, 0, milhar=False, idioma="en-US") == "2,024"
    assert formato.agrupamento(formato.NUNCA, formato.CONVENCOES["en-US"]) is False
    assert PSEUDO_QUE_AGRUPA not in formato.CONVENCOES, (
        "o pseudo-idioma do instrumento ficou registrado depois da cena"
    )
    assert PSEUDO_QUE_AGRUPA not in mensagens.CATALOGOS


# ------------------------------------------------------------------------------------------------
# AS CONTAGENS, pinadas por IGUALDADE
# ------------------------------------------------------------------------------------------------
#
# CADA NUMERO AQUI DIZ DE QUE CONJUNTO ELE E E QUAL CASO O RE-MEDE. A unidade e a OCORRENCIA do ano
# dentro da sequencia de texto de UM entregavel, somada sobre os entregaveis de (P1) -- o resumo de
# cada base, em PDF e em DOCX. Nao e "o numero de sitios" nem "o numero de documentos".
#
# `ANOS_NUS_NO_RESUMO` e a contagem do ano na forma CERTA, com a porta certa. Ela e o piso de cegueira
# da contagem de zero: se o ano sumisse do resumo, a forma agrupada tambem seria zero e o conserto
# pareceria funcionar num documento que nao escreve ano nenhum.
#
# `ANOS_AGRUPADOS_COM_A_PORTA_COLAPSADA` e a RECONTAGEM do achado da PR C, medida aqui e nao herdada.
# A PR C relatou 48 ocorrencias em cinco das seis bases, medidas com o instrumento DELA (o catalogo
# `en-US`, que neste head nao existe). O numero abaixo e o desta testemunha, sobre a superficie dita no
# cabecalho deste modulo, e os dois numeros podem nao coincidir porque as superficies nao sao as
# mesmas -- o que importa, e o que esta prova sustenta, e que ele e MAIOR QUE ZERO com a porta
# colapsada e EXATAMENTE ZERO com a porta certa.
ANOS_NUS_NO_RESUMO = {
    "categorias.docx": 18, "categorias.pdf": 18,
    "negocio.docx": 18, "negocio.pdf": 18,
    "nivel.docx": 0, "nivel.pdf": 0,
    "pequena.docx": 6, "pequena.pdf": 6,
    "qualidade.docx": 6, "qualidade.pdf": 6,
    "vendas.docx": 6, "vendas.pdf": 6,
}
ANOS_AGRUPADOS_COM_A_PORTA_COLAPSADA = {
    "categorias.docx": 16, "categorias.pdf": 16,
    "negocio.docx": 16, "negocio.pdf": 16,
    "pequena.docx": 4, "pequena.pdf": 4,
    "qualidade.docx": 6, "qualidade.pdf": 6,
    "vendas.docx": 6, "vendas.pdf": 6,
}
# 96 OCORRENCIAS, E ELAS SAO 48 POR FORMATO -- a conta fecha com o achado da PR C BASE A BASE, por um
# instrumento diferente. A PR C mediu 48 sobre os seis resumos gerados em `en-US` (catalogo que neste
# head nao existe) e publicou a tabela por base: `categorias` 16, `negocio` 16, `qualidade` 6, `vendas`
# 6, `pequena` 4, `nivel` 0. Esta tabela da EXATAMENTE esses valores em CADA um dos dois formatos, e por
# isso o total e o dobro: a unidade da PR C e uma renderizacao por base, e a desta sao duas.
#
# A COINCIDENCIA BASE A BASE E O QUE SUSTENTA A RECONTAGEM. Dois numeros iguais com instrumentos
# diferentes nao provam nada sozinhos; cinco pares iguais, mais o zero da sexta base, provam que as
# duas medidas enxergam o mesmo defeito nos mesmos lugares.
#
# E AS CINCO BASES SAO AS MESMAS: `nivel` nao escreve ano (periodo nenhum gravado), e isso sai por
# DERIVACAO em `_anos_da_analise`, nao por lista.
TOTAL_AGRUPADO_COM_A_PORTA_COLAPSADA = 96
POR_FORMATO_COM_A_PORTA_COLAPSADA = 48
BASES_QUE_ESCREVEM_ANO = {"categorias": 36, "negocio": 36, "pequena": 12, "qualidade": 12,
                          "vendas": 12}

# O CANARIO DA CENA COLAPSADA: quantas vezes o produto perguntou a porta trocada SOBRE O TERCEIRO
# ESTADO durante a geracao inteira. E acerto, e nao entrega -- veja `_colapsada`.
ACERTOS_DO_ANO_NA_CENA_COLAPSADA = 278


def _contagens(geracao, forma) -> dict[str, int]:
    """As ocorrencias de uma forma do ano, por entregavel (`<base>.<formato>`)."""
    medido: dict[str, int] = {}
    for nome, rendido in sorted(geracao.items()):
        alvos = {forma(ano) for ano in _anos_da_analise(rendido.doc)}
        for formato_, nos in sorted(rendido.nos.items()):
            medido[f"{nome}.{formato_}"] = _contar(nos, alvos) if alvos else 0
    return medido


def test_o_ano_nao_sai_agrupado_em_entregavel_nenhum(com_a_porta_certa):
    """(1) DA BATERIA: a forma AGRUPADA do ano nao aparece em nenhum resumo, em nenhum dos dois formatos.

    Este e o zero do conserto, e ele so vale junto com os outros dois casos deste modulo: o de baixo
    afirma que o ano APARECE (senao o zero seria o de um documento sem ano), e o da porta colapsada
    afirma que esta testemunha CONSEGUE ver o defeito (senao o zero seria o de um instrumento cego).

    Motivo esperado, se falhar: um sitio do ano voltou a `milhar=False`, ou a porta de
    `formato.agrupamento` parou de separar `NUNCA` de `False`.
    """
    medido = _contagens(com_a_porta_certa, lambda ano: _agrupado(ano, CONVENCAO_QUE_AGRUPA))
    sujos = {nome: quantas for nome, quantas in medido.items() if quantas}
    assert not sujos, (
        f"o ano saiu AGRUPADO em {sujos} -- o separador de milhar do instrumento dentro de um ano. A "
        "regra esta escrita nos tres sitios que escrevem ano: `2.024` nao e ano em lingua nenhuma."
    )


def test_o_ano_aparece_nu_em_cada_entregavel_que_tem_periodo(com_a_porta_certa):
    """O PISO DE CEGUEIRA DO ZERO: o ano tem de APARECER, e a contagem e pinada por IGUALDADE.

    Sem este caso, "zero ano agrupado" nao se distingue de "zero ano". A contagem por entregavel e
    exata, e nao um piso: resumo que deixasse de escrever o ano faria a contagem DESCER e o caso
    reprovaria nomeando o entregavel.

    E A PARTICAO DAS BASES SAI DAQUI, por derivacao: as que escrevem ano sao as que tem periodo
    gravado, e as que nao escrevem contam zero nos dois formatos. "Cinco das seis bases" e uma medida
    desta tabela, e nao uma frase.
    """
    medido = _contagens(com_a_porta_certa, _nu)
    assert medido == ANOS_NUS_NO_RESUMO, (
        f"as ocorrencias do ano nu mudaram: medido {medido}, declarado {ANOS_NUS_NO_RESUMO}"
    )
    por_base = {nome.rsplit(".", 1)[0]: 0 for nome in medido}
    for nome, quantas in medido.items():
        por_base[nome.rsplit(".", 1)[0]] += quantas
    assert {base: total for base, total in por_base.items() if total} == BASES_QUE_ESCREVEM_ANO, (
        f"as bases que escrevem ano mudaram: medido "
        f"{ {b: t for b, t in por_base.items() if t} }, declarado {BASES_QUE_ESCREVEM_ANO}"
    )
    assert len(BASES_QUE_ESCREVEM_ANO) < len(por_base), (
        "todas as bases passaram a escrever ano; a particao perdeu o lado que a torna legivel"
    )


def test_a_porta_colapsada_faz_o_ano_agrupar_e_e_isso_que_torna_o_zero_legivel(com_a_porta_colapsada):
    """(6) DA BATERIA: o caso que ACENDE se alguem voltar a colapsar os dois sentidos num so.

    A cena troca `formato.agrupamento` pela forma de `d7c797c` -- `milhar or modo.agrupa_sempre`, que
    nao conhece o terceiro estado -- e mede os MESMOS anos nos MESMOS entregaveis. A contagem tem de
    ser maior que zero: e ela que prova que esta testemunha enxerga o defeito, e portanto que o zero do
    primeiro caso e um zero MEDIDO.

    O CANARIO VEM ANTES DA CONTAGEM, e ele separa entrega de acerto: `pedidas` conta o produto ter
    perguntado a porta trocada, e `do_ano` conta as vezes em que ele perguntou sobre o TERCEIRO ESTADO.
    Patch que carrega e nunca casa com nada e verde que parece cobertura.

    Motivo esperado, se falhar: ou a cena deixou de alcancar o produto (e ai o canario fica vermelho
    antes da contagem), ou o ano deixou de passar pela porta, ou alguem reintroduziu o colapso -- e
    nesse caso o caso de cima e que fica vermelho, e este continua verde.
    """
    geracao, contador = com_a_porta_colapsada
    assert contador.get("pedidas", 0) > 0, (
        "A CENA: a porta trocada nunca foi chamada; o patch nao alcancou o caminho do produto"
    )
    assert contador.get("anos") == ANOS_QUE_A_CENA_ALCANCA, (
        f"A CENA, e nao o produto: ela perguntou pelos anos {sorted(contador.get('anos') or [])} e "
        f"estao declarados {sorted(ANOS_QUE_A_CENA_ALCANCA)}. E o CONJUNTO que sustenta o canario -- "
        "veja o bloco de `ANOS_QUE_A_CENA_ALCANCA`."
    )
    assert contador.get("do_ano", 0) == ACERTOS_DO_ANO_NA_CENA_COLAPSADA, (
        f"A CENA, e nao o produto: ela casou o terceiro estado {contador.get('do_ano', 0)} vez(es) e "
        f"esta declarada {ACERTOS_DO_ANO_NA_CENA_COLAPSADA}. A porta foi pedida "
        f"{contador.get('pedidas', 0)} vez(es) -- pedido NAO e acerto, e contar pedido mediria o "
        "patch carregar e nunca encontrar um ano."
    )
    assert contador["pedidas"] > contador["do_ano"], (
        "A CENA: a porta foi pedida menos vezes do que casou o terceiro estado, o que e impossivel"
    )
    medido = _contagens(geracao, lambda ano: _agrupado(ano, CONVENCAO_QUE_AGRUPA))
    sujos = {nome: quantas for nome, quantas in medido.items() if quantas}
    assert sujos == ANOS_AGRUPADOS_COM_A_PORTA_COLAPSADA, (
        f"a recontagem do achado da PR C mudou: medido {sujos}, declarado "
        f"{ANOS_AGRUPADOS_COM_A_PORTA_COLAPSADA}"
    )
    assert sum(sujos.values()) == TOTAL_AGRUPADO_COM_A_PORTA_COLAPSADA > 0, (
        f"a recontagem total deu {sum(sujos.values())} e esta declarada "
        f"{TOTAL_AGRUPADO_COM_A_PORTA_COLAPSADA}. Zero aqui significaria que esta testemunha nao "
        "enxerga o defeito, e entao o zero do primeiro caso nao provaria nada."
    )
    # E AS DUAS UNIDADES, afirmadas e nao narradas: o total soma os dois formatos, e cada formato
    # sozinho da a metade -- que e o numero que a PR C relatou com o instrumento dela.
    por_formato = {"docx": 0, "pdf": 0}
    for nome, quantas in sujos.items():
        por_formato[nome.rsplit(".", 1)[1]] += quantas
    assert por_formato == {"docx": POR_FORMATO_COM_A_PORTA_COLAPSADA,
                           "pdf": POR_FORMATO_COM_A_PORTA_COLAPSADA}, (
        f"a contagem por formato deu {por_formato} e esta declarada "
        f"{POR_FORMATO_COM_A_PORTA_COLAPSADA} em cada um. Se os dois formatos divergirem, o defeito "
        "deixou de ser do texto e passou a ser de um dos dois escritores de documento."
    )


# ------------------------------------------------------------------------------------------------
# (3) DA BATERIA: O CONTROLE QUE IMPEDE O CONSERTO DE IR LONGE DEMAIS
#
# Sem ele, "nunca agrupe" viraria regra geral: bastaria alguem ler o conserto do ano como "ano e
# numero, logo numero nao agrupa" e os sitios do sentido (1) iriam junto, calados. Este caso afirma, NO
# MESMO ARTEFATO em que o ano nao agrupa, que a GRANDEZA agrupa -- e que ela NAO aparece na forma sem
# agrupamento.
#
# A GRANDEZA ESCOLHIDA E A DO ACEITE (h): a variacao `+14774,7%` que o golden prende em portugues, e
# que em `en-US` vira `+14,774.7%`. Ela sai de `report._change_cell`, que e o sitio nomeado pela
# auditoria da A1, e e o unico numero do resumo que passa de mil com uma casa decimal.
#
# AS DUAS FORMAS SAO ESCRITAS PELO PRODUTO, e nao digitadas aqui: `formato.percentual` no idioma do
# instrumento da a forma agrupada, e a mesma chamada numa convencao que nao agrupa da a nua. Texto
# digitado a mao ficaria certo por acidente ate o dia em que a convencao do instrumento mudasse.
VARIACAO_DO_ACEITE = 14774.7
BASE_DA_VARIACAO = "negocio"


def test_a_grandeza_continua_sendo_agrupada_no_mesmo_artefato(com_a_porta_certa, monkeypatch):
    """O CONTROLE: o ano nao agrupa E a grandeza agrupa, no MESMO resumo e nos dois formatos.

    Motivo esperado, se falhar: o conserto do ano virou regra geral e alcancou o sentido (1) -- e ai o
    `+14,774.7%` do aceite (h) parou de sair e o ingles voltou a entregar `14774.7` dentro de frase
    inglesa, que e o defeito que a decisao do dono de 2026-12-15 existiu para fechar.
    """
    # O INSTRUMENTO E REGISTRADO AQUI OUTRA VEZ, porque a fixture o desfaz antes de devolver os nos --
    # veja o bloco das fixtures. Registra-lo no caso mantem a cena curta e o escopo visivel.
    monkeypatch.setitem(formato.CONVENCOES, PSEUDO_QUE_AGRUPA, CONVENCAO_QUE_AGRUPA)
    # SEM O SINAL DE PORCENTO, e isso e limite do EXTRATOR e nao do produto: o `%` do `.docx` cai num
    # no de texto separado do numero, entao procura-lo junto reprovaria no legitimo. O que esta prova
    # mede e o AGRUPAMENTO, e ele esta inteiro na parte numerica.
    agrupada = formato.numero(VARIACAO_DO_ACEITE, 1, milhar=False, idioma=PSEUDO_QUE_AGRUPA)
    nua = formato.numero(VARIACAO_DO_ACEITE, 1, milhar=False, idioma="pt-BR")
    # As duas formas tem de ser distintas, senao o controle nao discrimina. Elas diferem no separador de
    # milhar E no decimal, porque as duas convencoes de instrumento diferem do portugues nos dois.
    assert agrupada != nua and CONVENCAO_QUE_AGRUPA.milhar in agrupada
    nua_no_instrumento = agrupada.replace(CONVENCAO_QUE_AGRUPA.milhar, "")
    rendido = com_a_porta_certa[BASE_DA_VARIACAO]
    for formato_, nos in sorted(rendido.nos.items()):
        texto = "\n".join(nos)
        assert agrupada in texto, (
            f"{BASE_DA_VARIACAO}.{formato_}: a variacao do aceite (h) nao saiu agrupada "
            f"({agrupada!r}). O sentido (1) deixou de ser sobreposto pela convencao do idioma."
        )
        assert nua_no_instrumento not in texto, (
            f"{BASE_DA_VARIACAO}.{formato_}: a variacao saiu SEM agrupamento "
            f"({nua_no_instrumento!r}) num idioma que agrupa sempre"
        )


# ================================================================================================
# O GRAVADO VELHO: a analise criada ate `d7c797c` carrega a forma ANTIGA do ano dentro do cofre
# ================================================================================================
#
# O LIMITE QUE O MECANISMO DITADO TEM, e ele nao se esconde: a decisao de sentido e tomada NO SITIO, e
# o sitio e quem CONSTROI a especificacao. Uma analise ja gravada nao passa pelo sitio outra vez --
# ela guarda o dicionario que o sitio de `d7c797c` construiu, com `"milhar": false` dentro --, entao
# nenhuma mudanca no sitio a alcanca sozinha.
#
# MEDIDO, E NAO SUPOSTO: o ano gravado aparece em QUATORZE folhas do cofre de uma analise da base
# `negocio` -- nos irmaos `mensagens` dos paineis (a janela da comparacao) e nos `args` das conclusoes.
# Elas sao DERIVADAS do documento inteiro por `_folhas_de_ano`, e nao de uma lista.
#
# A SAIDA E A QUE O REPOSITORIO JA USA: `negocio.BUSINESS_VERSION` sobe, e `service._execute` manda
# `_update_business` reescrever `negocio` na proxima atualizacao de toda analise existente. O que este
# caso prova e que a reescrita ALCANCA o ano -- e nao so que a versao subiu.
#
# O LADO ANTIGO VEM DE FORA DO CODIGO SOB TESTE, pelo mecanismo da serie: ele e o LITERAL CONGELADO
# com `milhar` falso, e o caso o ancora em `d7c797c` lendo o blob do git daquele commit. Sintetizar o
# lado antigo chamando o produto de hoje compararia dois caminhos do mesmo head, e essa classe de
# testemunha a vazio ja custou rodada nesta serie.
COMMIT_ANTES_DO_CONSERTO = "d7c797c"
FOLHAS_DE_ANO_NO_COFRE = 14
BASE_DO_GRAVADO_VELHO = "negocio"


def _folhas_de_ano(no, caminho: str = "") -> list[tuple[str, dict]]:
    """Toda especificacao de numero gravada sob um argumento `num_ano`, com o caminho ate ela.

    Derivada do documento INTEIRO: painel, conclusao, limite ou qualquer campo que venha a gravar o
    ano entra sozinho. Lista a mao ficaria certa ate a primeira superficie nova.
    """
    achadas: list[tuple[str, dict]] = []
    if isinstance(no, dict):
        for chave, valor in no.items():
            if chave == "num_ano" and mensagens.e_numero(valor):
                achadas.append((f"{caminho}.{chave}", valor))
            else:
                achadas += _folhas_de_ano(valor, f"{caminho}.{chave}")
    elif isinstance(no, list):
        for posicao, valor in enumerate(no):
            achadas += _folhas_de_ano(valor, f"{caminho}[{posicao}]")
    return achadas


def test_a_forma_antiga_do_ano_e_a_de_d7c797c_lida_do_git():
    """O LADO ANTIGO ANCORADO: o literal congelado deste modulo e mesmo o que `d7c797c` construia.

    Sem esta ancora, a forma antiga seria uma afirmacao sobre o passado escrita por quem mudou o
    presente. Aqui ela e conferida contra o BLOB do commit: o sitio do ano de `negocio.py` em
    `d7c797c` passava `milhar=False`, e nenhum sitio dele passava `formato.NUNCA`.

    Motivo esperado, se falhar: o commit deixou de existir na arvore (clone raso), ou alguem reescreveu
    o historico. Nos dois casos a ancora some e a prova volta a ser sobre o head.
    """
    import subprocess

    fonte = subprocess.run(
        ["git", "show", f"{COMMIT_ANTES_DO_CONSERTO}:src/safe_analytics/negocio.py"],
        capture_output=True, text=True, check=True, cwd=RAIZ, encoding="utf-8").stdout
    do_ano = [linha.strip() for linha in fonte.splitlines() if "num_ano=" in linha]
    assert do_ano == ["num_ano=mensagens.numero(int(text[:4]), 0, milhar=False))"], (
        f"o sitio do ano em {COMMIT_ANTES_DO_CONSERTO} nao e o que este modulo congelou: {do_ano}"
    )
    assert "formato.NUNCA" not in fonte, (
        f"{COMMIT_ANTES_DO_CONSERTO} ja tinha o terceiro estado; a ancora esta no commit errado"
    )


def _versao_gravada_em(commit: str) -> int:
    """A `BUSINESS_VERSION` que um commit nomeado gravou, lida do BLOB -- nunca derivada da de hoje.

    UMA FONTE PARA OS DOIS CONSUMIDORES: o pino do aumento e a CENA do gravado velho. A primeira versao
    deste modulo tinha o pino lendo o blob e a cena fazendo `BUSINESS_VERSION - 1`, e foi assim que a
    auditoria da PR do ano achou o defeito que esta funcao fecha: aritmetica sobre a constante VIVA e
    relativa, entao ela acompanha qualquer valor que a constante assuma e a cena nunca para de valer.
    Com a leitura da origem, a cena reproduz o que `d7c797c` REALMENTE gravava.

    Levanta se a linha nao for unica: leitura ambigua de ancora e pior que ancora ausente.
    """
    import subprocess

    fonte = subprocess.run(
        ["git", "show", f"{commit}:src/safe_analytics/negocio.py"],
        capture_output=True, text=True, check=True, cwd=RAIZ, encoding="utf-8").stdout
    achadas = [linha for linha in fonte.splitlines() if linha.startswith("BUSINESS_VERSION = ")]
    if len(achadas) != 1:
        raise AssertionError(
            f"{commit} tem {len(achadas)} linha(s) `BUSINESS_VERSION = `; a leitura da ancora ficou "
            "ambigua e o pino perderia a referencia"
        )
    return int(achadas[0].split("=")[1].strip())


# A FORMA RELATIVA, PROIBIDA NOS ARQUIVOS QUE JA CARREGARAM A CLASSE E VARRIDA POR DERIVACAO.
#
# ACHADO DA AUDITORIA, rodada 1: a PR que consertou um pino relativo ESCREVEU OUTRO DA MESMA FORMA, no
# arquivo que ela acrescentou. E a sub-classe de sempre -- o conserto arruma a copia que o achado citou
# e deixa as irmas --, e por isso a proibicao nao e um comentario: ela e uma varredura sobre o fonte dos
# modulos listados abaixo, que reprova nomeando o arquivo e a linha.
#
# O SEGUNDO ARQUIVO ENTROU POR MEDIDA, e ela e a quarta ocorrencia da classe. Ate `ffc3a87`,
# `tests/test_texto_de_painel_por_idioma.py` tinha TRES cenas escrevendo `negocio.BUSINESS_VERSION - 1`
# -- que naquele commit vale 11, a versao de `d7c797c`, e nao os 10 que a ancora daquele modulo
# (`62c7703`) gravava. MEDIDO: com `BUSINESS_VERSION` revertida de 12 para 10, os 37 casos daquele
# modulo continuavam VERDES. As tres viraram leitura de blob, e o arquivo entrou nesta varredura junto,
# porque fechar a classe num arquivo e deixa-la aberta no vizinho e exatamente a sub-classe acima.
#
# A VARREDURA CONTINUA SENDO SO DESTES DOIS ARQUIVOS, e isso e medida e nao timidez. O inventario foi
# RE-DERIVADO sobre a arvore de `ffc3a87` por `ast` -- toda escrita em dado de cena cujo valor
# referencia constante de modulo do produto, nos 52 modulos que tem constante --, e fora destes dois
# arquivos a unica familia achada sao os TETOS DERIVADOS de `tests/test_identidade_total.py`
# (`TETO_DA_FRASE - 40`, `TETO_DE_ITENS + 4`, `TETO_DE_ITENS + 2`). Eles sao OUTRA FORMA: nao ha commit
# de ancora de onde ler, porque a cena deles nao reproduz o que um commit gravou. Proibir forma neles
# aqui seria decidir por eles sem medida, e eles tem item proprio.
#
# E ESSE ITEM FOI MEDIDO DEPOIS, UM A UM -- eles seguem fora desta varredura, mas o motivo que ficava
# escrito aqui valia para UM so. Esta linha dizia que a cena deles "e relativa ao teto DE PROPOSITO,
# para continuar estourando o teto que valer"; conferido sitio por sitio com o teto trocado no fonte do
# produto, isso descreve os relativos de ENTRADA -- `TETO_DE_ITENS + 4` e, desde a medida dos quatro
# tetos, `TETO_DE_ITENS + 2`, a sonda que estoura o teto da frase para perguntar ao produto qual e o
# corte efetivo. Em `TETO_DA_FRASE - 40` o relativo e um LIMIAR e a cena e fixa: ele e canario de
# saturacao, que reprova -- corretamente -- quando a cena para de saturar.
#
# A LISTA ENCOLHEU PORQUE UM DELES DEIXOU DE EXISTIR, e isso e medida. O terceiro era
# `(TETO_DO_VALOR * 2 + 4) * TETO_DE_ITENS + 40`, um LIMITE SUPERIOR de 784 caracteres sobre um
# segmento de 92 a 98 -- folga de quase oito vezes, que sobrevivia aos dois tetos que ele nomeia serem
# desligados E tambem ao teto que de fato o governa. Desligar os quatro tetos no fonte, um de cada vez
# e com a suite inteira em cada rodada, mediu que ele nao tinha testemunha nenhuma. Ele saiu: o limite
# daquele sitio agora e PEDIDO AO PRODUTO em vez de montado por aritmetica sobre constante viva.
# A ausencia de ancora valeu para todos; o "de proposito" nao. O motivo e a condicao de saida de
# cada um ficam agora ao lado do proprio sitio, em `tests/test_identidade_total.py`.
#
# E ELA NAO E A ARVORE INTEIRA pelo mesmo motivo: arquivo que nao tem a classe nao ganha guarda.
FORMA_RELATIVA_PROIBIDA = "BUSINESS_VERSION - 1"

# OS ARQUIVOS QUE A VARREDURA COBRE: os que JA CARREGARAM a classe, cada um com a rodada que pagou por
# ele. Caminho relativo a raiz do repositorio -- nenhum caminho de maquina entra aqui.
ARQUIVOS_COM_A_CLASSE = (
    "tests/test_ano_nao_agrupa.py",              # a PR do ano: o pino nasceu relativo neste arquivo
    "tests/test_texto_de_painel_por_idioma.py",  # tres cenas, consertadas na varredura de pinos
)


def test_nenhum_pino_dos_modulos_da_classe_e_relativo_a_constante_viva():
    """A VARREDURA: nenhuma cena dos modulos da classe faz aritmetica sobre a constante viva.

    Motivo esperado, se falhar: alguem escreveu `BUSINESS_VERSION - 1` numa cena nova de um dos
    arquivos de `ARQUIVOS_COM_A_CLASSE`. O conserto e ler a ORIGEM -- `_versao_gravada_em(<commit de
    ancora>)` aqui, `versao_gravada_na_ancora()` no outro modulo --, e a cena passa a reproduzir o que
    aquele commit gravava em vez de acompanhar a constante de hoje.

    O CASO MEDE A SI MESMO: a forma proibida APARECE nos dois arquivos, em prosa, contando o achado --
    e a varredura tem de distinguir prosa de codigo. Ela conta ocorrencias em LINHA DE CODIGO (fora de
    comentario e fora de literal de texto), e o controle positivo abaixo afirma que ela acha a forma
    quando ela esta mesmo no codigo.

    A LISTA DE ARQUIVOS E CONFERIDA, nao suposta: arquivo que sumir ou mudar de nome reprova aqui em
    vez de sair calado da varredura, que e como uma guarda deixa de medir sem ninguem notar.
    """
    import io
    import tokenize

    alvo = FORMA_RELATIVA_PROIBIDA.split()  # ["BUSINESS_VERSION", "-", "1"]

    def _em_codigo(texto: str) -> list[int]:
        """As linhas em que a SEQUENCIA de fichas da forma proibida aparece em codigo de verdade.

        Por FICHA e nao por texto: comentario e literal de texto ficam de fora, entao a prosa deste
        proprio arquivo -- que cita a forma para contar o achado -- nao acusa. E por SEQUENCIA e nao
        por nome: `BUSINESS_VERSION` sozinho e uso legitimo.
        """
        crus = [(f.start[0], f.string) for f in tokenize.generate_tokens(io.StringIO(texto).readline)
                if f.type not in (tokenize.COMMENT, tokenize.STRING, tokenize.NL, tokenize.NEWLINE,
                                  tokenize.INDENT, tokenize.DEDENT)]
        return [crus[i][0] for i in range(len(crus) - len(alvo) + 1)
                if [t for _l, t in crus[i:i + len(alvo)]] == alvo]

    acusados: dict[str, list[int]] = {}
    for relativo in ARQUIVOS_COM_A_CLASSE:
        arquivo = RAIZ / relativo
        assert arquivo.is_file(), (
            f"{relativo} nao existe mais; a varredura perderia um arquivo da classe em silencio. "
            "Atualize `ARQUIVOS_COM_A_CLASSE` ou devolva o arquivo."
        )
        linhas = _em_codigo(arquivo.read_text(encoding="utf-8"))
        if linhas:
            acusados[relativo] = linhas

    assert acusados == {}, (
        f"a forma relativa `{FORMA_RELATIVA_PROIBIDA}` voltou ao codigo de "
        + ", ".join(f"{arquivo} (linha(s) {linhas})" for arquivo, linhas in sorted(acusados.items()))
        + ". Leia a ORIGEM: valor de cena vem do blob do commit de ancora, nunca da constante de hoje."
    )
    # CONTROLE POSITIVO: a varredura ACHA a forma quando ela esta no codigo. Sem ele, o zero acima
    # poderia ser o de uma varredura que nao acha nada -- e e justamente uma varredura cega que deixou
    # o pino relativo passar.
    cena = (
        "import negocio" + chr(10)
        + f"velho['negocio']['versao'] = negocio.{FORMA_RELATIVA_PROIBIDA}" + chr(10)
    )
    assert _em_codigo(cena) == [2], (
        "a varredura nao acha a forma proibida nem numa cena sintetica que a contem; ela esta cega"
    )
    # E ELA NAO ACUSA PROSA: a mesma forma dentro de comentario e de docstring nao e sitio.
    prosa = (
        f'"""Esta docstring cita negocio.{FORMA_RELATIVA_PROIBIDA} e nao e sitio nenhum."""\n'
        f"# E este comentario tambem cita negocio.{FORMA_RELATIVA_PROIBIDA}.\n"
        "x = 1\n"
    )
    assert _em_codigo(prosa) == [], (
        "a varredura passou a acusar prosa; escrever um comentario novo reprovaria o arquivo"
    )


def test_a_versao_de_negocio_subiu_em_relacao_a_d7c797c():
    """O PINO DO AUMENTO DE VERSAO, e ele existe porque a MUTACAO MOSTROU QUE ELE FALTAVA.

    Medido: com `BUSINESS_VERSION` revertida para o valor de `d7c797c`, a suite inteira do recorte de
    formatacao ficava VERDE -- 447 casos passando. O caso da regeneracao nao segurava o aumento porque
    ele rebaixa a versao gravada para `BUSINESS_VERSION - 1`, que e RELATIVO: com 11 ele grava 10, que
    continua desatualizado, e `_update_business` roda do mesmo jeito. A cena provava que a regeneracao
    ALCANCA o ano, e nao que a versao subiu -- e sem o aumento, analise criada ate `d7c797c` nunca
    chega a regenerar: ela fica com `"milhar": false` no ano para sempre.

    E a classe de defeito que esta serie existe para fechar: tabela derivada que nunca e comparada com
    a referencia. Aqui a referencia vem de FORA do codigo sob teste -- o blob de `d7c797c` lido do git
    --, e nao de `BUSINESS_VERSION - 1`, que e derivado do proprio valor que se quer medir.

    Motivo esperado, se falhar: alguem reverteu o aumento, ou o commit sumiu da arvore (clone raso).
    """
    antes = _versao_gravada_em(COMMIT_ANTES_DO_CONSERTO)
    assert negocio.BUSINESS_VERSION > antes, (
        f"`BUSINESS_VERSION` e {negocio.BUSINESS_VERSION} e em {COMMIT_ANTES_DO_CONSERTO} era {antes}. "
        "A FORMA do que se grava mudou nesta PR (o ano passou de `milhar` falso para o terceiro "
        "estado), entao sem o aumento `service._execute` nao considera a analise antiga desatualizada "
        "e ela nunca regenera o ano."
    )


def _rebaixar_para_a_forma_antiga(no):
    """Devolve o mesmo dado com TODA folha de ano na forma de `d7c797c`, com `milhar` falso.

    A troca e so no `milhar`, e so na folha de ano: mexer em mais nada deixaria a cena medindo duas
    coisas. O valor e as casas ficam como estao.
    """
    if isinstance(no, dict):
        return {chave: ({**valor, "milhar": False}
                        if chave == "num_ano" and mensagens.e_numero(valor)
                        else _rebaixar_para_a_forma_antiga(valor))
                for chave, valor in no.items()}
    if isinstance(no, list):
        return [_rebaixar_para_a_forma_antiga(valor) for valor in no]
    return no


def test_a_analise_gravada_antes_do_conserto_ganha_o_ano_certo_ao_regenerar(tmp_path, monkeypatch):
    """O GRAVADO VELHO REGENERADO: a analise de `d7c797c` sai do conserto com o ano certo.

    A cena poe a analise na forma de `d7c797c` -- toda folha de ano com `milhar` falso -- e rebaixa
    `negocio["versao"]`, que e o que faz `service._execute` considerar a leitura velha e chamar
    `_update_business`. Sem o rebaixamento, a atualizacao nao reconstroi nada e a cena ficaria verde
    sem ter medido reescrita nenhuma -- medido na PR D, com outra cena, e documentado la.

    O CANARIO VEM ANTES: a contagem de folhas de ano e pinada por IGUALDADE, e o caso afirma que a cena
    de fato as rebaixou TODAS, e que rebaixada ela AGRUPA. Cena que nao casa folha nenhuma passaria
    verde contando zero, e cena que nao reproduz o defeito faria "depois esta certo" significar nada.

    Motivo esperado, se falhar: `BUSINESS_VERSION` nao subiu nesta PR (e ai analise antiga guarda a
    forma antiga para sempre), ou `_update_business` parou de reconstruir a superficie que grava o ano.
    """
    golden.congelar(monkeypatch)
    base = next(b for b in golden.BASES if b.nome == BASE_DO_GRAVADO_VELHO)
    service, analise, _pasta = golden.construir_analise(tmp_path / BASE_DO_GRAVADO_VELHO, base)
    try:
        doc = service._load(analise)
        antes = _folhas_de_ano(doc)
        assert len(antes) == FOLHAS_DE_ANO_NO_COFRE, (
            f"o cofre guarda {len(antes)} folha(s) de ano e estao declaradas "
            f"{FOLHAS_DE_ANO_NO_COFRE}. Se a superficie mudou, diga qual no corpo da PR."
        )
        assert all(folha.get("milhar") == formato.NUNCA for _c, folha in antes), (
            "o produto de hoje gravou alguma folha de ano FORA do terceiro estado"
        )

        # A CENA: a analise volta a forma de `d7c797c`, e a versao e rebaixada.
        velho = _rebaixar_para_a_forma_antiga(doc)
        # A VERSAO DA CENA VEM DA ORIGEM, e nao de aritmetica sobre a constante viva -- achado da
        # auditoria, e e o mesmo mecanismo do pino acima. `BUSINESS_VERSION - 1` acompanha qualquer
        # valor que a constante assuma, entao a cena continuaria "desatualizada" mesmo com o aumento
        # revertido: ela mediria a regeneracao e nunca o aumento. Com a leitura do blob, a cena
        # reproduz o que `d7c797c` gravava de verdade.
        velho["negocio"]["versao"] = _versao_gravada_em(COMMIT_ANTES_DO_CONSERTO)
        service._save(velho)
        rebaixadas = _folhas_de_ano(service._load(analise))
        assert len(rebaixadas) == FOLHAS_DE_ANO_NO_COFRE and \
            all(folha.get("milhar") is False for _c, folha in rebaixadas), (
            "A CENA: ela nao rebaixou todas as folhas de ano, entao o que vem depois nao mede o "
            "gravado velho"
        )
        # E A CENA REALMENTE QUEBRA O ANO, afirmado por valor antes da reescrita.
        monkeypatch.setitem(formato.CONVENCOES, PSEUDO_QUE_AGRUPA, CONVENCAO_QUE_AGRUPA)
        assert mensagens.render(rebaixadas[0][1], PSEUDO_QUE_AGRUPA) == \
            _agrupado(rebaixadas[0][1]["numero"], CONVENCAO_QUE_AGRUPA), (
            "A CENA: a folha rebaixada nao agrupa nem num idioma que agrupa sempre; ela nao reproduz "
            f"o defeito de {COMMIT_ANTES_DO_CONSERTO}"
        )

        service.refresh(analise)
        depois = _folhas_de_ano(service._load(analise))
    finally:
        service.shutdown()

    assert len(depois) == FOLHAS_DE_ANO_NO_COFRE, (
        f"depois de regenerar o cofre guarda {len(depois)} folha(s) de ano e estao declaradas "
        f"{FOLHAS_DE_ANO_NO_COFRE}"
    )
    fora = [caminho for caminho, folha in depois if folha.get("milhar") != formato.NUNCA]
    assert not fora, (
        "folha(s) de ano que a regeneracao NAO consertou:\n"
        + "".join(f"  {caminho}\n" for caminho in fora)
        + f"A analise criada ate {COMMIT_ANTES_DO_CONSERTO} continuaria escrevendo o ano agrupado em "
          "idioma que agrupa. Ou `BUSINESS_VERSION` nao subiu, ou `_update_business` nao alcanca esta "
          "superficie -- e nesse caso o limite tem de ser DECLARADO, com a contagem."
    )
    # E O ANO SAI NU OUTRA VEZ, por valor e no idioma que agrupa sempre.
    for caminho, folha in depois:
        assert mensagens.render(folha, PSEUDO_QUE_AGRUPA) == _nu(folha["numero"]), caminho
