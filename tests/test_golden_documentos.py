"""Golden dos catorze entregaveis, com piso de cegueira, e o ALCANCE do golden medido.

O mecanismo esta descrito em `tests/golden_documentos.py`. Aqui ficam as asercoes:

  - a sequencia de texto de cada entregavel bate com a gravada, INCLUSIVE o `sha256` do dossie: a
    mascara que escondia o hash saiu quando ele passou a reproduzir, e desde entao o selo e
    comparado como qualquer outro item;
  - a MUDANCA DE ERA medida: entre `8a9a209` e hoje, o conjunto de itens que muda no texto entregue
    e exatamente as linhas de hash -- afirmado por digesto da sequencia com o hash neutralizado, e
    nao conferido a olho;
  - os CINCO PISOS DE CEGUEIRA, porque comparacao cega concorda com tudo: contagem de nos, celula de
    tabela, cabecalho, rodape e a presenca do selo inteiro na comparacao;
  - o ALCANCE do golden, MEDIDO por rastreio das chamadas reais, e nao suposto. O plano do passo 5
    nomeou o risco certo (`perguntas._num` com padrao 2 e `negocio._num` com 0, e unificar errado muda
    numero no relatorio), mas o golden so pega isso nos sitios que as tres bases exercitam. Entao
    aqui o alcance e medido: para cada forma da tabela de casas decimais, se o golden a exercita ou
    nao. Forma que ele NAO alcanca tem de estar coberta por caso unitario direto em
    `tests/test_formato.py` -- e isso tambem e conferido, nao prometido.
"""

from __future__ import annotations

import ast
import hashlib
import subprocess
import sys
import warnings
import zipfile
from pathlib import Path

import pytest

import golden_documentos as golden
from formato_sitios import formas_medidas
from safe_analytics import formato

RAIZ = Path(__file__).resolve().parents[1]

# Os entregaveis do golden, DERIVADOS das bases: cada base diz quais documentos entram, e por que,
# em `golden.BASES`. Sao TRINTA -- as tres primeiras bases dao relatorio, dossie e resumo, e a quarta,
# a quinta e a sexta dao relatorio e resumo (o dossie da quarta tem empate de ordenacao, o da quinta
# nao acrescenta alcance e o da sexta repetiria texto de nivel ja comparado pelos outros dois; os tres
# declarados la com o motivo medido).
#
# O RESUMO EXECUTIVO entrou aqui nesta rodada, e e a correcao do furo que a auditoria da PR #13 mediu:
# `montar_documentos` gerava so `"relatorio"`, entao os catorze entregaveis do golden nao incluiam um
# unico resumo -- justamente a superficie que o passo 6 migrou. O que so o resumo imprime
# (`resumo.nota`, `resumo.hash_da_fonte`, o cabecalho do ramo `resumo=True`) estava preso por nada ou
# por substring: medido, trocar `resumo.nota` por outro paragrafo com outro sentido, MANTENDO a
# substring "relatório completo", passava em 157 casos.
# A ENUMERACAO MORA EM `golden_documentos`, e nao aqui, desde a PR C: ela passou a depender tambem do
# IDIOMA, e o gerador e o comparador tem de montar o nome do arquivo pela MESMA regra. Dois lugares
# montando `"{base}-{documento}.{formato}"` por f-string divergiriam no dia do sufixo, e a comparacao
# passaria a ler o arquivo portugues achando que le o ingles.
ENTREGAVEIS = golden.entregaveis_do_golden()

# Quantos resumos o golden prende, pinado por IGUALDADE e nao por piso. Entregavel de resumo some do
# golden sem nada ficar vermelho se este numero nao existir: `documentos` e dado da base, e tirar
# `"resumo"` de uma delas encolheria `ENTREGAVEIS` em silencio -- que foi exatamente como o resumo
# ficou de fora por dois passos.
#
# VINTE E QUATRO NA PR C, e o numero nao e "12 + 12": ele e `len(BASES) x len(IDIOMAS_DO_GOLDEN) x 2
# formatos` = 6 x 2 x 2, remedido pelo caso sobre esta arvore. Idioma novo o move sozinho, e e por
# isso que o caso compara contra a enumeracao derivada e nao contra uma soma escrita aqui.
RESUMOS_NO_GOLDEN = 24

# ------------------------------------------------------------------------------------------------
# PISO 1: contagem minima de nos, por entregavel.
#
# Folgado de proposito (os documentos tem bem mais): o piso mede COLAPSO da leitura, nao variacao.
# Extrator que pare de achar texto devolve lista vazia, e lista vazia e igual a lista vazia -- o
# golden ficaria verde com o documento inteiro trocado.
# ------------------------------------------------------------------------------------------------
PISOS = {
    "vendas-relatorio.docx": 100, "vendas-relatorio.pdf": 140,
    "vendas-dossie.docx": 450, "vendas-dossie.pdf": 550,
    "qualidade-relatorio.docx": 100, "qualidade-relatorio.pdf": 140,
    "qualidade-dossie.docx": 450, "qualidade-dossie.pdf": 550,
    "pequena-relatorio.docx": 60, "pequena-relatorio.pdf": 80,
    "pequena-dossie.docx": 400, "pequena-dossie.pdf": 450,
    "negocio-relatorio.docx": 100, "negocio-relatorio.pdf": 140,
    "categorias-relatorio.docx": 100, "categorias-relatorio.pdf": 180,
    # O resumo e curto de proposito (e uma pagina para o gestor), entao os pisos dele sao menores --
    # medidos nesta rodada: 40/59 (vendas), 41/63 (qualidade), 23/32 (pequena), 61/98 (negocio) e
    # 72/110 (categorias) itens.
    "vendas-resumo.docx": 25, "vendas-resumo.pdf": 35,
    "qualidade-resumo.docx": 25, "qualidade-resumo.pdf": 38,
    "pequena-resumo.docx": 14, "pequena-resumo.pdf": 20,
    "negocio-resumo.docx": 38, "negocio-resumo.pdf": 60,
    "categorias-resumo.docx": 45, "categorias-resumo.pdf": 66,
    # A SEXTA BASE (analise por campo comum). Medido nesta rodada: 120/167 itens no relatorio e 40/72
    # no resumo. Os pisos seguem a mesma folga das outras (~60% do medido): eles medem COLAPSO da
    # leitura, nao variacao.
    "nivel-relatorio.docx": 100, "nivel-relatorio.pdf": 140,
    "nivel-resumo.docx": 25, "nivel-resumo.pdf": 45,
}

# OS PISOS DOS TRADUZIDOS SAO OS DO IRMAO NO IDIOMA PADRAO, e isso e DERIVACAO e nao preguica: medido
# nesta arvore, o resumo ingles tem EXATAMENTE a mesma contagem de itens que o portugues em cada base
# e cada formato -- a traducao nao acrescentou nem perdeu um no de texto. Escrever doze numeros a mao
# seria escrever doze vezes o mesmo numero com doze chances de errar, e o que importa (que as duas
# contagens sao iguais) nao ficaria afirmado em lugar nenhum.
#
# QUEM AFIRMA A IGUALDADE E UM CASO PROPRIO (`test_a_contagem_de_itens_e_a_mesma_nos_dois_idiomas`),
# e nao este comentario: o piso mede COLAPSO da leitura, a igualdade mede a traducao. Sem o caso, o
# piso derivado passaria igual com o ingles tendo metade dos itens.
PISOS.update({
    nome_traduzido: PISOS[f"{base.nome}-{documento}.{formato_}"]
    for base in golden.BASES
    for documento in base.documentos if documento in golden.DOCUMENTOS_TRADUZIDOS
    for formato_ in ("docx", "pdf")
    for idioma in golden.IDIOMAS_DO_GOLDEN if idioma != golden.mensagens.IDIOMA_PADRAO
    for nome_traduzido in [golden.nome_do_entregavel(base.nome, documento, formato_, idioma)]
})

# ------------------------------------------------------------------------------------------------
# PISOS 2, 3 e 4: celula de tabela, cabecalho e rodape, por entregavel.
#
# Cada ancora e uma string que SO existe naquela regiao do documento. Se a regiao sumir do alcance do
# extrator, a ancora some junto, e e isso que denuncia.
#
#   - CELULA DE TABELA: o relatorio e o dossie sao quase todos tabela. Extrator que pare de descer em
#     `w:tbl` (ou que deixe de ler as `Paragraph` de dentro das `Table` do PDF) perde o documento
#     quase inteiro e continua achando o texto solto -- a pior forma de cegueira, porque o piso de nos
#     continuaria passando.
#   - CABECALHO: o bloco de abertura. No PDF ele e desenhado por `on_cover`, FORA do fluxo normal da
#     historia; no Word e o comeco do corpo.
#   - RODAPE: no Word o rodape vive em `word/footer1.xml`, uma PARTE SEPARADA do pacote. Extrator que
#     leia so `word/document.xml` passaria verde com a assinatura e o tema do rodape
#     (`report._save_docx`) inteiramente trocados. No PDF ele e desenhado por `on_page`.
# ------------------------------------------------------------------------------------------------
# POR DOCUMENTO **E IDIOMA** DESDE A PR C. As ancoras sao texto entregue, e texto entregue muda de
# idioma: uma ancora so, em portugues, cobrada no entregavel ingles, ficaria vermelha por traducao e
# nao por cegueira do extrator -- e quem viesse depois afrouxaria a ancora em vez de consertar nada.
#
# A CHAVE E `(documento, idioma)` e o acesso e por funcao, para que documento ou idioma novo reprove
# com "ancora nao declarada" em vez de cair num `.get` silencioso.
CELULA_DE_TABELA = {
    ("relatorio", "pt-BR"): "Meses recentes", ("dossie", "pt-BR"): "Aptidão dos dados",
    ("resumo", "pt-BR"): "Meses recentes", ("resumo", "en-US"): "Recent months",
}
# O cabecalho do resumo e o MESMO bloco de capa do relatorio ("Relatório de Análise de Dados",
# desenhado por `on_cover` fora do fluxo da historia) -- e nao a secao "Resumo executivo", que e titulo
# dentro do fluxo e nao mediria a regiao que esta ancora existe para medir.
CABECALHO = {
    ("relatorio", "pt-BR"): "Relatório de Análise de Dados",
    ("dossie", "pt-BR"): "Dossiê de Auditoria",
    ("resumo", "pt-BR"): "Relatório de Análise de Dados",
    # O TEMA PADRAO RESOLVE POR IDIOMA desde a PR D (`report._texto_do_tema`): o titulo da capa do
    # resumo ingles e `resumo.tema.titulo` do catalogo aprovado pelo dono. Sem a PR D, este golden
    # teria nascido com capa em portugues dentro de um documento em ingles.
    ("resumo", "en-US"): "Data Analysis Report",
}
RODAPE = {
    "pt-BR": "Gerado com Safe Analytics",
    # `marca.assinatura` em ingles, com `brand.NAME` interpolado -- tambem da PR D.
    "en-US": "Generated with Safe Analytics",
}


def ancora(tabela: dict, documento: str, idioma: str) -> str:
    """A ancora deste documento neste idioma. Par nao declarado REPROVA, em vez de cair no padrao."""
    assert (documento, idioma) in tabela, (
        f"nao ha ancora declarada para ({documento!r}, {idioma!r}). Documento ou idioma novo entra "
        f"com ancora propria: sem ela, a comparacao perderia a regiao que a ancora existe para medir."
    )
    return tabela[(documento, idioma)]


def partes_do_nome(nome: str) -> tuple[str, str, str]:
    """`(base, documento, idioma)` lidos do nome do entregavel, pela regra de `golden`.

    Lida pela MESMA regra que monta, e nao por um `split` escrito aqui: o sufixo de idioma e dado de
    `golden.sufixo_do_idioma`, e dois lugares interpretando o nome divergiriam no dia do idioma novo.
    """
    miolo = nome.rsplit(".", 1)[0]
    for idioma in golden.IDIOMAS_DO_GOLDEN:
        sufixo = golden.sufixo_do_idioma(idioma)
        if sufixo and miolo.endswith(sufixo):
            base, documento = miolo[: -len(sufixo)].split("-", 1)
            return base, documento, idioma
    base, documento = miolo.split("-", 1)
    return base, documento, golden.mensagens.IDIOMA_PADRAO

# O RESUMO NAO TEM ANCORA DE TABELA UNIFORME, e isso e medida e nao concessao: so o resumo de uma
# analise COM indicador imprime a tabela de indicadores. Medido nos cinco resumos `.docx` desta
# rodada: `negocio` tem 31 nos de tabela e `categorias` 32; `vendas`, `qualidade` e `pequena` tem 1 --
# o bloco do logo --, e nenhum deles tem a celula "Meses recentes". Nos PDFs desses tres nao ha tabela
# nenhuma a ancorar.
#
# Entao a ancora de tabela do resumo e cobrada SO onde a tabela existe, e o conjunto onde ela existe e
# pinado por IGUALDADE: se ele encolher -- a tabela de indicadores sumindo do resumo de `negocio`, por
# exemplo --, reprova. Piso ("ao menos um resumo tem tabela") deixaria passar o caso de um sumir.
RESUMOS_COM_TABELA = ("categorias", "negocio")


@pytest.fixture(scope="module")
def entregues(tmp_path_factory, request):
    """Os doze entregaveis, gerados uma vez, com relogio congelado e com as chamadas RASTREADAS.

    Caro de montar (tres analises completas, com estatistica e grafico), entao e de modulo. O rastreio
    anda junto porque ele tem de observar a MESMA geracao que o golden compara: medir o alcance numa
    geracao e comparar o texto noutra seria medir duas coisas diferentes.
    """
    monkeypatch = pytest.MonkeyPatch()
    request.addfinalizer(monkeypatch.undo)
    golden.congelar(monkeypatch)
    alcancados = _rastrear(monkeypatch)
    arquivos = golden.montar_documentos(tmp_path_factory.mktemp("golden"))
    return arquivos, alcancados


def _rastrear(monkeypatch) -> set[tuple[str, str, object, object, object]]:
    """Envolve as seis funcoes do formato e anota de ONDE cada chamada veio, com os argumentos.

    A anotacao e por ARQUIVO e pelos argumentos EFETIVOS, nao pela linha. Linha do quadro de chamada e
    a linha da instrucao, que nem sempre e a linha em que o `ast` ve a chamada quando a expressao
    ocupa varias linhas -- casar as duas daria falso negativo exatamente nas linhas longas, que sao as
    mais comuns neste repositorio.
    """
    alcancados: set[tuple[str, str, object, object, object]] = set()
    nosso = Path(formato.__file__).resolve()

    def envolver(nome, original):
        def chamada(*args, **kwargs):
            quadro = sys._getframe(1)
            origem = Path(quadro.f_code.co_filename).resolve()
            if origem != nosso:  # chamada interna do proprio modulo nao conta como sitio
                try:
                    relativo = origem.relative_to(RAIZ).as_posix()
                except ValueError:
                    relativo = origem.name
                casas = args[1] if len(args) >= 2 else kwargs.get("casas")
                if casas is None and nome in ("numero", "percentual"):
                    casas = 2 if nome == "numero" else 1
                alcancados.add((relativo, nome, casas, kwargs.get("milhar", True), kwargs.get("minimo")))
            return original(*args, **kwargs)
        return chamada

    for nome in ("numero", "inteiro", "percentual", "data", "data_hora", "dialeto_csv"):
        monkeypatch.setattr(formato, nome, envolver(nome, getattr(formato, nome)))
    return alcancados


# ------------------------------------------------------------------------------------------------
# O golden propriamente dito.
# ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_o_texto_do_entregavel_e_o_mesmo_do_golden_gravado(entregues, nome):
    """O texto do documento, item por item, contra o arquivo gravado.

    Motivo esperado, se falhar: alguma coisa mudou em portugues -- e a promessa desta serie e que nao
    muda nada. A mensagem mostra o primeiro item que diverge, com os vizinhos, porque a diferenca
    costuma ser de um caractere (virgula no lugar de ponto).

    O NOME DIZ "do golden gravado" e nao mais "de 27d43df", porque as duas coisas deixaram de ser a
    mesma: o golden do relatorio e do dossie descreve o comportamento de `27d43df` (antes de mexer em
    formatacao), e o do RESUMO foi gravado nesta rodada -- o resumo nunca esteve no golden. Afirmar
    `27d43df` para os dois seria afirmar mais do que foi medido. A origem de cada um esta em
    `golden.COMMIT_DE_ORIGEM` e `golden.COMMIT_DE_ORIGEM_DO_RESUMO`, e a mensagem de falha diz qual.
    """
    arquivos, _ = entregues
    # A UNICA coisa que sai da comparacao byte a byte aqui sao os cinco numeros de versao da linha de
    # ambiente, e o motivo esta escrito em `golden.VERSOES_DO_AMBIENTE`: eles TEM de variar com o
    # ambiente. Que eles continuam conferidos -- contra o ambiente instalado, e nao contra o golden --
    # esta em `test_a_linha_de_ambiente_e_uma_por_dossie_e_confere_com_o_ambiente_instalado`, e que a
    # particao nao tem sobra esta em `test_a_particao_do_golden_fecha_sobre_todas_as_linhas`.
    atual = golden.sem_as_versoes_do_ambiente(golden.sequencia(nome, arquivos[nome]))
    gravado = golden.sem_as_versoes_do_ambiente(golden.ler(nome))
    if atual == gravado:
        return
    primeira = next((i for i, (a, g) in enumerate(zip(atual, gravado)) if a != g), min(len(atual), len(gravado)))
    janela = slice(max(0, primeira - 2), primeira + 3)
    pytest.fail(
        f"{nome}: o texto entregue mudou (golden gravado a partir de "
        f"{golden.COMMIT_DE_ORIGEM_DO_RESUMO if '-resumo.' in nome else golden.COMMIT_DE_ORIGEM}).\n"
        f"  itens: {len(gravado)} gravado(s), {len(atual)} agora; primeira diferenca no item {primeira}\n"
        f"  gravado: {gravado[janela]}\n"
        f"  agora:   {atual[janela]}\n"
        "Se a mudanca for intencional, grave o golden de novo NO MESMO COMMIT e diga no corpo da PR "
        "o que mudou e por que."
    )


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_piso_de_nos(entregues, nome):
    """PISO 1: extrator que colapse devolve lista curta ou vazia, e lista vazia concorda com tudo."""
    arquivos, _ = entregues
    itens = golden.sequencia(nome, arquivos[nome])
    assert len(itens) >= PISOS[nome], (
        f"{nome}: {len(itens)} item(ns) de texto, piso {PISOS[nome]}. O extrator parou de enxergar; "
        "a comparacao abaixo dele passaria verde com o documento trocado."
    )


# A DIFERENCA DE CONTAGEM ENTRE OS DOIS IDIOMAS, POR ENTREGAVEL, pinada por IGUALDADE. Medida, e nao
# tolerada: no Word ela e ZERO nas seis bases, e no PDF ela e zero em quatro e UM em duas.
#
# O MOTIVO DA DIFERENCA E O QUEBRA-LINHA DO PDF, e e por isso que ela so aparece la. O `.docx` guarda
# o paragrafo inteiro num no de texto, entao traduzir nao muda a contagem; o PDF e paginado por
# `reportlab`, que quebra a linha pela largura -- e uma frase inglesa mais longa que a portuguesa
# ocupa uma linha a mais. Medido: a frase que transborda e `resumo.nota`, cujo ingles ("This is the
# executive summary. The full report, with every result, the data quality, the analyst's decisions and
# the queries for checking, is with the analyst in charge.") e mais longo que o portugues.
#
# POR QUE PINAR EM VEZ DE SO AFIRMAR ZERO NO WORD: a diferenca de um no PDF e informacao -- ela diz
# QUAIS bases tem frase inglesa que transborda. Se ela virar dois, ou aparecer numa terceira base, o
# texto ingles cresceu, e isso e noticia para quem revisa, nao ruido para tolerar.
DELTA_DE_ITENS_POR_IDIOMA = {
    "categorias-resumo-en.docx": 0, "categorias-resumo-en.pdf": 0,
    "negocio-resumo-en.docx": 0, "negocio-resumo-en.pdf": 0,
    "nivel-resumo-en.docx": 0, "nivel-resumo-en.pdf": 0,
    "pequena-resumo-en.docx": 0, "pequena-resumo-en.pdf": 0,
    "qualidade-resumo-en.docx": 0, "qualidade-resumo-en.pdf": 1,
    "vendas-resumo-en.docx": 0, "vendas-resumo-en.pdf": 1,
}


def test_a_contagem_de_itens_por_idioma_e_pinada_por_igualdade(entregues):
    """QUANTO O DOCUMENTO TRADUZIDO CRESCE EM ITENS, por entregavel -- e no Word isso e ZERO.

    E a prova que o piso NAO da. Piso mede colapso da leitura; esta medida mede a TRADUCAO: um resumo
    ingles com metade dos itens passaria em todo piso e seria um documento pela metade. Como as duas
    analises usam a MESMA base sintetica e o MESMO nome de analise, qualquer diferenca de contagem so
    pode vir do texto ou da quebra de linha do PDF -- e as duas estao declaradas em
    `DELTA_DE_ITENS_POR_IDIOMA`, com o `.docx` em zero nas seis bases.

    Motivo esperado, se falhar: uma frase inglesa cresceu e passou a transbordar mais uma linha no
    PDF (delta sobe), ou uma secao deixou de renderizar em ingles (delta desce, e ai e defeito).
    Chave do catalogo que caia para o portugues NAO aparece aqui: a contagem pode ate bater, e e por
    isso que o anti-vazamento de portugues e instrumento separado.
    """
    arquivos, _ = entregues
    padrao = golden.mensagens.IDIOMA_PADRAO
    medido = {}
    for nome in ENTREGAVEIS:
        base, documento, idioma = partes_do_nome(nome)
        if idioma == padrao:
            continue
        irmao = golden.nome_do_entregavel(base, documento, nome.rsplit(".", 1)[1], padrao)
        medido[nome] = (len(golden.sequencia(nome, arquivos[nome]))
                        - len(golden.sequencia(irmao, arquivos[irmao])))
    assert medido == DELTA_DE_ITENS_POR_IDIOMA, (
        "a diferenca de contagem entre os idiomas mudou (medido x declarado): "
        + ", ".join(f"{n}: medido {m}, declarado {DELTA_DE_ITENS_POR_IDIOMA.get(n)}"
                    for n, m in sorted(medido.items()) if m != DELTA_DE_ITENS_POR_IDIOMA.get(n))
    )
    # E A NAO-VACUIDADE: o caso tem de ter comparado os doze traduzidos, e nao zero.
    assert len(medido) == RESUMOS_NO_GOLDEN - len(golden.BASES) * 2, (
        f"o caso comparou {len(medido)} entregavel(is) traduzido(s); com zero, a igualdade acima "
        "seria verdade trivial"
    )
    # E NO WORD A DIFERENCA E ZERO NAS SEIS, afirmado a parte: e la que a contagem nao depende de
    # largura de linha, entao qualquer diferenca seria texto faltando ou sobrando.
    no_word = {n: d for n, d in medido.items() if n.endswith(".docx")}
    assert no_word and set(no_word.values()) == {0}, f"diferenca no Word: {no_word}"


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_pisos_da_celula_de_tabela_do_cabecalho_e_do_rodape(entregues, nome):
    """PISOS 2, 3 e 4: as tres regioes que somem inteiras quando o extrator perde uma delas."""
    arquivos, _ = entregues
    base, documento, idioma = partes_do_nome(nome)
    itens = golden.sequencia(nome, arquivos[nome])
    inteiro = "\n".join(itens)
    celula = ancora(CELULA_DE_TABELA, documento, idioma)
    cabecalho = ancora(CABECALHO, documento, idioma)
    rodape = RODAPE[idioma]

    # O resumo de uma analise sem indicador nao tem tabela nenhuma: a ancora e cobrada so onde a
    # tabela existe, e o conjunto onde ela existe e conferido por igualdade logo abaixo.
    tem_tabela = documento != "resumo" or base in RESUMOS_COM_TABELA
    assert not tem_tabela or celula in inteiro, (
        f"{nome}: a ancora de celula de tabela {celula!r} sumiu. O extrator "
        "parou de ler tabela, e o documento e quase todo tabela."
    )
    assert cabecalho in inteiro, (
        f"{nome}: a ancora de cabecalho {cabecalho!r} sumiu. No PDF o cabecalho e "
        "desenhado fora do fluxo da historia, e some sem levar o resto junto."
    )
    assert rodape in inteiro, (
        f"{nome}: a ancora de rodape {rodape!r} sumiu. No Word o rodape vive numa PARTE separada do "
        "pacote (word/footer1.xml); extrator que leia so o corpo passa verde com o rodape trocado."
    )
    if nome.endswith(".docx") and tem_tabela:
        # E no Word a ancora de tabela tem de estar DENTRO de uma tabela, nao so no documento.
        assert celula in golden.nos_de_tabela_do_docx(arquivos[nome])
        # E a de rodape tem de vir da PARTE do rodape, nao do corpo.
        do_rodape = [item for item in itens if item.startswith("word/footer")]
        assert do_rodape and any(rodape in item for item in do_rodape), (
            f"{nome}: o rodape nao veio de word/footer*.xml. Se o extrator parou de abrir essa parte, "
            "trocar a assinatura do rodape nao reprovaria nada."
        )


@pytest.mark.parametrize("nome", [n for n in ENTREGAVEIS if n.endswith(".docx")])
def test_toda_parte_que_rende_texto_tem_ancora_declarada(entregues, nome):
    """A exigencia de ancora e MEDIDA por parte, e nao escrita a mao.

    Medido em `27d43df`: os `.docx` tem `word/document.xml` e `word/footer1.xml`, e NAO tem nenhuma
    `word/header*.xml` -- o Word do produto nao usa cabecalho de pagina. Isso nao esta escrito como
    dado em lugar nenhum: a funcao le o pacote e cobra ancora de toda parte que renda texto. No dia em
    que o Word ganhar cabecalho de pagina, a exigencia aparece sozinha e este teste fica vermelho ate
    alguem escrever a ancora. Dado escrito por arquivo ("este nao tem cabecalho") voltaria a ser lista
    a mao, e continuaria dizendo que nao tem.
    """
    arquivos, _ = entregues
    with zipfile.ZipFile(arquivos[nome]) as pacote:
        partes = golden.partes_comparadas(pacote.namelist())
    nos = golden.nos_do_docx(arquivos[nome])
    com_texto = {parte for parte, _ in nos}
    assert set(partes) >= com_texto, "ha parte rendendo texto que nem esta na lista das comparadas"

    ancoras = (*CABECALHO.values(), *CELULA_DE_TABELA.values(), *RODAPE.values())
    ancoradas = {parte for parte, texto in nos if any(ancora in texto for ancora in ancoras)}
    sem_ancora = sorted(com_texto - ancoradas)
    assert not sem_ancora, (
        f"{nome}: parte(s) que rendem texto e nao tem ancora declarada: {sem_ancora}. Parte sem ancora "
        "e parte que pode sumir do extrator com o golden verde. Escreva uma ancora para ela aqui."
    )


def test_o_golden_prende_o_resumo_executivo_e_o_numero_e_exato(entregues):
    """O RESUMO ESTA NO GOLDEN, e quantos sao e pinado por igualdade.

    Motivo esperado, se falhar: alguem tirou `"resumo"` de `documentos` numa base, ou `montar_documentos`
    deixou de gerar o entregavel. Nos dois casos `ENTREGAVEIS` encolhe em SILENCIO -- e foi exatamente
    assim que o resumo executivo ficou de fora do golden por dois passos, enquanto era a superficie que
    o passo 6 migrava.

    Vem junto a afirmacao de que o texto que SO o resumo imprime chegou ao arquivo comparado: sem isso,
    o golden poderia prender dez resumos que nao contivessem nenhuma das duas frases descobertas.
    """
    arquivos, _ = entregues
    # O FILTRO E PELA REGRA QUE MONTA O NOME, e nao por `"-resumo." in nome`: com o sufixo de
    # idioma, `vendas-resumo-en.pdf` nao contem `-resumo.` e os doze traduzidos saiam da conta em
    # silencio -- exatamente o jeito como o resumo ja ficou fora do golden por dois passos.
    resumos = [nome for nome in ENTREGAVEIS if partes_do_nome(nome)[1] == "resumo"]
    assert len(resumos) == RESUMOS_NO_GOLDEN, (
        f"o golden prende {len(resumos)} resumo(s) e o numero declarado e {RESUMOS_NO_GOLDEN}. "
        "Atualize o numero no mesmo commit, e diga no corpo da PR o que entrou ou saiu."
    )
    # AS DUAS FRASES SAO COBRADAS NO IDIOMA DO ENTREGAVEL, e saem do CATALOGO em vez de serem
    # literais: cobrar "Hash da fonte: " no resumo ingles ficaria vermelho por TRADUCAO, e escrever
    # "Source hash: " ao lado seria o golden conferindo um literal contra outro literal. O que se
    # compara e o pedaco de cada frase que NAO depende do dado.
    for nome in resumos:
        _, _, idioma = partes_do_nome(nome)
        inteiro = "\n".join(golden.sequencia(nome, arquivos[nome]))
        do_idioma = golden.mensagens.CATALOGOS[idioma].mensagens
        do_hash = do_idioma["resumo.hash_da_fonte"].split("{")[0]
        assert do_hash and do_hash in inteiro, (
            f"{nome}: o paragrafo `resumo.hash_da_fonte` ({do_hash!r}) nao esta no entregavel "
            "comparado. Ele era o unico texto do produto preso por NADA, e e por ele que este caso "
            "existe."
        )
        # De `resumo.nota` compara-se a SEGUNDA sentenca, e nao a primeira: o comeco dela ("Este e o
        # resumo executivo.") repete o titulo da secao, entao prende-lo nao distinguiria a nota do
        # titulo. A segunda sentenca e a que `test_jornada` prendia por substring, e e dela que a
        # frase inteira podia fugir mantendo a substring.
        nota = do_idioma["resumo.nota"]
        pedaco = nota.split(". ", 1)[1].split(",", 1)[0] if ". " in nota else nota
        assert pedaco and pedaco in inteiro, (
            f"{nome}: o paragrafo `resumo.nota` ({pedaco!r}) nao esta no entregavel comparado. Era o "
            "texto preso so por substring em test_jornada -- reescreve-lo mantendo a substring passava "
            "em 157 casos."
        )


def test_o_conjunto_de_resumos_com_tabela_e_exato(entregues):
    """Qual resumo imprime a tabela de indicadores, por igualdade.

    Motivo esperado, se falhar: a tabela de indicadores sumiu do resumo de uma analise que tem
    indicador (e ai o conjunto encolhe), ou passou a aparecer onde nao aparecia (e ai cresce). O
    primeiro caso e o perigoso: a ancora de tabela do resumo so e cobrada onde esta tabela existe,
    entao sem esta igualdade ela poderia sumir de todos com as outras guardas verdes.
    """
    arquivos, _ = entregues
    # OS DOIS IDIOMAS ENTRAM NA MESMA CONTA, de proposito: o conjunto de bases cujo resumo tem tabela
    # de indicador NAO PODE depender do idioma -- se dependesse, a tabela teria sumido de um dos lados,
    # que e exatamente o que esta igualdade existe para pegar. Por isso a base entra no conjunto uma
    # vez so, e um resumo ingles sem a tabela que o portugues tem faria o conjunto encolher.
    com_tabela_por_idioma: dict[str, set[str]] = {}
    for nome in ENTREGAVEIS:
        base, documento, idioma = partes_do_nome(nome)
        if documento != "resumo":
            continue
        texto = "\n".join(golden.sequencia(nome, arquivos[nome]))
        if ancora(CELULA_DE_TABELA, documento, idioma) in texto:
            com_tabela_por_idioma.setdefault(idioma, set()).add(base)
    assert len(set(map(frozenset, com_tabela_por_idioma.values()))) == 1, (
        f"as bases cujo resumo tem tabela de indicador mudam por idioma: "
        f"{ {i: sorted(b) for i, b in com_tabela_por_idioma.items()} }. A tabela sumiu de um dos lados."
    )
    assert set(com_tabela_por_idioma) == set(golden.IDIOMAS_DO_GOLDEN), (
        f"a conta cobriu {sorted(com_tabela_por_idioma)} e os idiomas do golden sao "
        f"{sorted(golden.IDIOMAS_DO_GOLDEN)}")
    com_tabela = tuple(sorted(next(iter(com_tabela_por_idioma.values()))))
    assert com_tabela == tuple(sorted(RESUMOS_COM_TABELA)), (
        f"os resumos com tabela de indicador sao {com_tabela} e o declarado e "
        f"{tuple(sorted(RESUMOS_COM_TABELA))}."
    )


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_o_hash_do_dossie_e_comparado_e_e_exatamente_um_item(entregues, nome):
    """O quinto piso: o selo do dossie ESTA na comparacao, inteiro, e e exatamente um por dossie.

    Ate `8a9a209` este piso media a ESTREITEZA da mascara que escondia o hash. A mascara saiu junto
    com a causa dela (o hash passou a sair da forma canonica do dossie, `evidence.hash_do_dossie`), e
    o piso sobreviveu com o sentido invertido: em vez de "a mascara nao cresceu", agora ele cobra
    "o selo esta ali e e comparado". Hash que sumisse do documento, ou que virasse um prefixo
    abreviado, faria o golden concordar sem comparar a afirmacao mais carregada do dossie.
    """
    arquivos, _ = entregues
    itens = golden.sequencia(nome, arquivos[nome])
    achados = golden.linhas_de_hash(itens)
    esperado = 1 if "dossie" in nome else 0
    assert len(achados) == esperado, (
        f"{nome}: {len(achados)} linha(s) de hash e {esperado} esperada(s). Se o dossie deixou de "
        "imprimir o proprio hash, o selo saiu do documento entregue; se o relatorio passou a "
        "imprimi-lo, o item novo nao esta declarado em lugar nenhum."
    )
    if esperado:
        # E o item comparado traz os 64 digitos, e nao um marcador nem um prefixo abreviado.
        (item,) = achados
        assert golden.NO_LUGAR_DO_HASH not in item, f"{nome}: o hash voltou a ser mascarado: {item}"
        gravada = next(linha for linha in golden.ler(nome) if golden.LINHA_DO_HASH.fullmatch(linha))
        assert item == gravada, (
            f"{nome}: o hash gerado agora nao e o gravado no golden. O selo do dossie deixou de "
            "reproduzir -- veja tests/test_hash_do_dossie.py, que nomeia o campo."
        )


# ------------------------------------------------------------------------------------------------
# O QUE PROTEGE OS CATORZE GOLDENS ANTIGOS: nao haver chamador do gravador.
#
# A PR #13 afirmou, na mensagem do commit `f1282f2`, que "o gravador recusa sobrescrever golden
# existente". MEDIDO pela auditoria: nao recusa -- `golden.gravar` escreve incondicionalmente. A recusa
# estava num roteiro de scratchpad, que e quem gravou os doze arquivos novos. O FATO era verdadeiro (os
# catorze nao foram regravados) e o MOTIVO era falso, que e a pior combinacao: quem le confia na
# protecao errada.
#
# O motivo de verdade e que a arvore nao tem nenhum chamador de `gravar`. Isso e um ACIDENTE enquanto
# nao for pino: basta alguem escrever a primeira chamada, dentro de um teste, para a suite passar a
# regravar o golden que ela deveria comparar -- e golden regravado pela propria suite concorda com
# qualquer documento. Entao a varredura abaixo deriva os chamadores por `ast`, em todo arquivo
# versionado, e reprova nomeando arquivo e linha.
# ------------------------------------------------------------------------------------------------

# Onde a funcao e DEFINIDA; a definicao nao e chamada.
MODULO_DO_GRAVADOR = "tests/golden_documentos.py"
NOME_DO_GRAVADOR = "gravar"


def _chamadores_do_gravador(fontes: dict[str, str]) -> list[str]:
    """Os `arquivo:linha` que CHAMAM o gravador de golden. Vazio quando nenhum chama.

    A chamada e resolvida pelo IMPORT, e nao pelo nome solto. Pega as duas formas de alcancar a funcao
    -- `golden.gravar(...)` com o modulo importado sob qualquer apelido, e `gravar(...)` depois de um
    `from golden_documentos import gravar` -- porque casar so a primeira deixaria a segunda entrar
    calada, que e a classe de furo que esta rodada esta fechando no pino de era.

    E NAO casa `gravar` por nome: MEDIDO, `tests/test_correcoes.py`, `tests/test_rigor.py` e
    `tests/test_uso_real.py` definem um `gravar` PROPRIO (escreve CSV sintetico) e o chamam dezesseis
    vezes. Uma varredura por nome os acusaria, e guarda que grita em dezesseis usos legitimos acaba
    desligada -- que e como esta protecao deixaria de existir pelo caminho oposto.

    `fontes` existe para a bateria: a mesma funcao classifica a cena sintetica, e nao uma regra
    parecida escrita ao lado dela.
    """
    modulo = Path(MODULO_DO_GRAVADOR).stem
    achados: list[str] = []
    for nome, texto in sorted(fontes.items()):
        try:
            # O silenciador nao e preguica: `scripts/build_portable.py` guarda um trecho de PowerShell
            # com `\S` dentro de uma string, e analisa-lo emite SyntaxWarning. O aviso e do arquivo
            # lido, nao desta varredura, e deixa-lo passar sujaria a contagem de avisos da suite, que o
            # CI narra.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                arvore = ast.parse(texto, filename=nome)
        except SyntaxError:  # pragma: no cover - a arvore nao tem arquivo assim
            continue
        apelidos_do_modulo, nomes_da_funcao = set(), set()
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                for item in no.names:
                    if item.name == modulo:
                        apelidos_do_modulo.add(item.asname or item.name)
            elif isinstance(no, ast.ImportFrom) and no.module == modulo:
                for item in no.names:
                    if item.name == NOME_DO_GRAVADOR:
                        nomes_da_funcao.add(item.asname or item.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            alvo = no.func
            pega = (isinstance(alvo, ast.Attribute) and alvo.attr == NOME_DO_GRAVADOR
                    and isinstance(alvo.value, ast.Name) and alvo.value.id in apelidos_do_modulo)
            pega = pega or (isinstance(alvo, ast.Name) and alvo.id in nomes_da_funcao)
            if pega:
                achados.append(f"{nome}:{no.lineno}")
    return achados


def _fontes_versionadas() -> dict[str, str]:
    """Todo `.py` versionado, lido do disco. O universo vem do git, nao de um glob escrito aqui."""
    saida = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=RAIZ, check=True,
                           capture_output=True)
    nomes = [n for n in saida.stdout.decode("utf-8").split("\0") if n]
    return {nome: (RAIZ / nome).read_text(encoding="utf-8") for nome in nomes
            if (RAIZ / nome).is_file()}


# Piso de cegueira do universo: varredura que leia zero arquivo concorda com qualquer arvore. Folgado
# de proposito -- medido 124 arquivos `.py` versionados nesta arvore, e o piso mede COLAPSO da leitura
# (git indisponivel, padrao errado), nao variacao normal do repositorio.
PISO_DE_FONTES = 100


def test_o_gravador_de_golden_nao_tem_chamador_na_arvore():
    """O QUE PROTEGE OS CATORZE GOLDENS, agora como pino e nao como acidente.

    Motivo esperado, se falhar: alguem escreveu uma chamada a `golden.gravar` dentro da arvore. A
    partir dai, rodar a suite passa a REGRAVAR o golden que ela deveria comparar, e a comparacao
    concorda com qualquer documento -- em silencio, porque golden regravado nunca diverge.

    Regravar golden continua possivel e continua certo quando e decisao: o roteiro vive FORA da arvore.
    """
    fontes = _fontes_versionadas()
    assert len(fontes) >= PISO_DE_FONTES, (
        f"a varredura leu so {len(fontes)} arquivo(s) `.py` versionado(s); ela parou de enxergar, e "
        "varredura cega concorda com qualquer arvore."
    )
    assert MODULO_DO_GRAVADOR in fontes, f"{MODULO_DO_GRAVADOR} nao esta entre os arquivos lidos"
    assert f"def {NOME_DO_GRAVADOR}(" in fontes[MODULO_DO_GRAVADOR], (
        f"`{NOME_DO_GRAVADOR}` nao esta mais definido em {MODULO_DO_GRAVADOR}: a varredura perdeu o "
        "alvo e ficaria verde por nao achar o que nem existe."
    )
    chamadores = _chamadores_do_gravador(fontes)
    assert not chamadores, (
        f"chamador(es) de `{NOME_DO_GRAVADOR}` dentro da arvore: {chamadores}. O golden existe para "
        "COMPARAR; suite que o regrava passa verde com o documento trocado. Se a regravacao for "
        "intencional, o roteiro fica fora da arvore e a decisao vai dita no corpo da PR."
    )


def test_a_varredura_do_gravador_pega_chamador_sintetico():
    """A PROPRIEDADE DO INSTRUMENTO, pela MESMA funcao: as duas formas de chamar sao pegas.

    Sem esta bateria, o caso acima poderia estar verde por a varredura nao achar nada -- e varredura
    que nao acha nada e identica a nenhuma varredura. As cenas sao sinteticas.
    """
    por_atributo = "import golden_documentos as golden\n\n\ndef f(nos):\n    golden.gravar('x', nos)\n"
    por_nome = "from golden_documentos import gravar\n\n\ndef f(nos):\n    gravar('x', nos)\n"
    assert _chamadores_do_gravador({"cena_a.py": por_atributo}) == ["cena_a.py:5"], (
        "a varredura nao pegou a chamada por atributo (`golden.gravar(...)`)"
    )
    assert _chamadores_do_gravador({"cena_b.py": por_nome}) == ["cena_b.py:5"], (
        "a varredura nao pegou a chamada por nome importado (`gravar(...)`)"
    )
    # E o que NAO e chamada continua passando: a definicao e a referencia sem chamar.
    legitimo = "def gravar(nome, linhas):\n    return nome\n\n\nALVO = gravar\n"
    assert _chamadores_do_gravador({"cena_c.py": legitimo}) == [], (
        "a varredura acusou a definicao ou a referencia sem chamada; guarda que grita no legitimo "
        "acaba desligada"
    )
    # E o `gravar` PROPRIO de outro modulo tambem passa -- este e o caso de verdade da arvore, nao
    # hipotese: tres arquivos de teste definem e chamam um `gravar` que escreve CSV sintetico.
    homonimo = ("def gravar(caminho, linhas):\n    caminho.write_text('x')\n    return caminho\n\n\n"
                "def base(caminho):\n    return gravar(caminho, [])\n")
    assert _chamadores_do_gravador({"cena_d.py": homonimo}) == [], (
        "a varredura acusou um `gravar` homonimo de outro modulo. Ela resolve pelo IMPORT; se voltar a "
        "casar por nome, ela reprova dezesseis usos legitimos e acaba desligada."
    )
    # E o apelido do modulo e seguido: importar sob outro nome nao esconde a chamada.
    apelidado = "import golden_documentos as zzz\n\n\ndef f(nos):\n    zzz.gravar('x', nos)\n"
    assert _chamadores_do_gravador({"cena_e.py": apelidado}) == ["cena_e.py:5"], (
        "a varredura perdeu a chamada feita pelo modulo importado sob outro apelido"
    )


# ------------------------------------------------------------------------------------------------
# A MUDANCA DE ERA, MEDIDA: o que mudou no texto entregue entre `8a9a209` e hoje.
#
# O aceite desta PR e que o conjunto de itens que muda no texto entregue seja EXATAMENTE as linhas de
# hash. Isso nao se confere a olho: aqui esta AFIRMADO, por entregavel.
#
# O digesto abaixo e o `sha256` da sequencia de texto do entregavel COM A LINHA DE HASH NEUTRALIZADA
# (`golden.sem_as_linhas_de_hash`), medido em `8a9a209` rodando o MESMO codigo de neutralizacao. Se
# qualquer OUTRO item do documento tivesse mudado -- uma virgula, um numero, uma ordem --, o digesto
# daquele entregavel nao fecharia. Que a linha de hash em si mudou esta afirmado logo abaixo, e o
# valor novo esta gravado no proprio golden, que agora compara o hash de verdade.
#
# O numero de itens entra junto, por entregavel, para a comparacao nao poder ficar verde sobre uma
# sequencia que encolheu: digesto de lista vazia tambem e um digesto.
TEXTO_SEM_HASH_EM_8A9A209 = {
    "negocio-relatorio.docx": (169, "4753ca0f4e2bea1b63884f5a1537e492d372958ec699b3b1d7f7f0c4386ce3e6"),
    "negocio-relatorio.pdf": (325, "8905e00520680026d02f337c5df28f16fe8101384b4ca294ab3804d02243634e"),
    "pequena-dossie.docx": (447, "058293659aa66d58b2b4b3457d4fb229c52e8601a8368b213689e93449cc0eb6"),
    "pequena-dossie.pdf": (544, "1ee90034e9e66b83a5e721b8ea0e7bd65d890067f4f3fc43aa9e125f24b2fe6a"),
    "pequena-relatorio.docx": (101, "1544a300d2a553b619b9a78755769db9d9597b24568aaf297e42f309422b2c24"),
    "pequena-relatorio.pdf": (132, "617f307509af4418aad4e3aabfcb1323b5f39b0ff6dae555af4596ac2cfd8ad5"),
    "qualidade-dossie.docx": (626, "12d3c5dc62187d9fda987354fd4f062613bb3b0b3cb4887479cfac041bab33fc"),
    "qualidade-dossie.pdf": (743, "67141c980a1a67dbe0eaa86cc23794578bbd52fdd6f6e70088e02b7957fba3ee"),
    "qualidade-relatorio.docx": (128, "dc7d491e7de18d9cb3f9b31698e39e0de358a4fba01b54e97d5d1467fc68a424"),
    "qualidade-relatorio.pdf": (182, "55e995b5b3a4d60fa662224c571ea6e55551c3a3e6263fbc764def62aa2f7238"),
    "vendas-dossie.docx": (615, "45806b2aae091bb390c90cee0162d4f517c7e00c50a5ada84b66e459433974ea"),
    "vendas-dossie.pdf": (723, "698f2b22d70faf789f57f370fa7be57e3685fdad8e492d3aa9c991359cfb7198"),
    "vendas-relatorio.docx": (129, "79810cc160fa30a7fb88434c35069276531a45e02e3185a8acb19893ecff3926"),
    "vendas-relatorio.pdf": (177, "306f14a58cb063bb3403273569dbdca91836b96682cf37c127cc5e8b720dd9e6"),
}

# E o hash que `8a9a209` IMPRIMIA, por dossie -- pela regra de precisao total. Guardado para a
# mudanca de era ser um fato AFIRMADO, e nao so uma frase no corpo da PR.
HASH_IMPRESSO_EM_8A9A209 = {
    "pequena-dossie": "34fb7eb2ba6ecb873fae28166546ea7deeb9ca98b142f16c17b349c8d9febc89",
    "qualidade-dossie": "506d3d126b3c246e4eba7031231c0faab8b008887d35a6c432b8dc60c9b78a72",
    "vendas-dossie": "0112d50eed65f4bddf90a3a86142824e29f540d240f3390a4009dab2ac880db9",
}


# Os entregaveis que NAO tem contraparte em `8a9a209`, com o motivo. O pino de era compara com um
# commit especifico, entao entregavel que nao existia la nao tem digesto para comparar -- e isso tem de
# estar DITO, e nao resolvido por um `.get()` que deixaria qualquer entregavel novo fora do pino sem
# ninguem perceber.
#
# A CHAVE E O NOME INTEIRO DO ENTREGAVEL, e nao uma marca dentro dele. A primeira versao desta tabela
# tinha as chaves `"resumo"` e `"categorias"` e casava por `marca in nome` -- e a auditoria mediu o
# tamanho disso: `vendas-resumo-anexo.docx` e `categorias-ficha.docx` passavam CALADOS, herdando uma
# declaracao que nao fala deles, enquanto `vendas-ficha.docx` reprovava. Particao que casa por
# substring nao e particao: ela cobre, sem dizer, tudo o que contiver uma palavra ja declarada. Nada
# caia nisso no repositorio, e esse e justamente o motivo de consertar agora, antes de cair.
FORA_DO_PINO_DE_ERA = {
    **{f"{base}-resumo.{formato_}": (
        "o resumo executivo nunca esteve no golden ate a PR #13: `montar_documentos` gerava so "
        "`\"relatorio\"`. Nao ha digesto de 8a9a209 para comparar, e inventar um a partir deste head "
        "mediria este head contra ele mesmo. Que a PR #13 nao mudou o texto do resumo esta provado "
        "por geracao antes/depois dos vinte entregaveis (zero divergencias), e o golden gravado "
        "agora prende o resumo daqui para a frente.")
       for base in ("vendas", "qualidade", "pequena", "negocio", "categorias")
       for formato_ in ("docx", "pdf")},
    **{f"nivel-{documento}.{formato_}": (
        "a sexta base entrou no passo 7, e ela e a unica `tipo: cruzamento` do golden: ate aqui nenhum "
        "entregavel comparado passava por `nivel.level_reading`, `nivel.size_note`, "
        "`nivel.within_reading` nem `nivel.level_labels`. Ela nao existia em 8a9a209, entao nao ha "
        "digesto para comparar, e inventar um a partir deste head mediria este head contra ele mesmo. "
        "O que prende o portugues de nivel contra a forma ANTERIOR a migracao do passo 7 e a grade "
        "verbatim de tests/test_frases_do_nivel.py, mais este golden, gravado ANTES de nivel.py "
        "passar a construir especificacao.")
       for documento in ("relatorio", "resumo")
       for formato_ in ("docx", "pdf")},
    # OS DOZE ENTREGAVEIS TRADUZIDOS, DERIVADOS de bases x formatos x idiomas nao-padrao. O motivo e o
    # mesmo para todos e cabe numa frase: eles NAO EXISTIAM antes da PR C. Nao ha digesto de `8a9a209`
    # para comparar, e inventar um a partir deste head mediria este head contra ele mesmo -- o defeito
    # que esta particao existe para nao cometer. O que prende o texto ingles daqui para a frente e o
    # proprio golden, gravado do texto que o dono leu e aprovou (o digesto do carimbo prova que e o
    # mesmo texto), mais o anti-vazamento, que afirma que nao ha portugues dentro dele.
    **{golden.nome_do_entregavel(base.nome, documento, formato_, idioma): (
        "entregavel TRADUZIDO, e ele nao existia antes da PR C: o idioma `" + idioma + "` so entrou em "
        "`IDIOMAS_DISPONIVEIS` quando o catalogo dele ficou completo e o dono o aprovou frase a frase. "
        "Nao ha digesto de 8a9a209 para comparar, e inventar um a partir deste head mediria este head "
        "contra ele mesmo. O que prende este texto daqui para a frente e o golden gravado do texto "
        "aprovado -- o digesto do carimbo prova que e o mesmo -- mais o anti-vazamento de portugues.")
       for base in golden.BASES
       for documento in base.documentos if documento in golden.DOCUMENTOS_TRADUZIDOS
       for formato_ in ("docx", "pdf")
       for idioma in golden.IDIOMAS_DO_GOLDEN if idioma != golden.mensagens.IDIOMA_PADRAO},
    **{f"categorias-relatorio.{formato_}": (
        "a quinta base entrou na PR #13, para alcancar os dois sitios de juncao que nenhuma das "
        "quatro imprime. Ela nao existia em 8a9a209, entao nao ha o que comparar; o antes/depois "
        "dela foi medido fora do golden, com o mesmo extrator e as mesmas bases nos dois heads.")
       for formato_ in ("docx", "pdf")},
}


def _sem_pino_de_era(nomes) -> list[str]:
    """Os entregaveis que nao tem digesto de 8a9a209 nem declaracao PROPRIA. Vazio quando fecha.

    E a MESMA funcao que o teste dos entregaveis de verdade e a bateria de falsificacao chamam: se a
    bateria conferisse com regra propria, ela estaria provando o comportamento de uma particao que nao
    existe aqui -- e foi exatamente assim que o casamento por substring sobreviveu a um teste verde.
    """
    return sorted(nome for nome in nomes
                  if nome not in TEXTO_SEM_HASH_EM_8A9A209 and nome not in FORA_DO_PINO_DE_ERA)


# Quantos entregaveis cada metade da particao cobre, por IGUALDADE. Sem os numeros, a particao fecharia
# igual com uma das metades vazia.
# OS DECLARADOS FORA SOBEM DE 16 PARA 28 NA PR C, e so esse lado sobe: os doze entregaveis
# traduzidos sao material NOVO, e o lado "com digesto de 8a9a209" nao se mexe -- se mexesse, seria
# sinal de que um entregavel antigo trocou de lado, que e outra noticia inteiramente.
PARTICAO_DO_PINO_DE_ERA = {"com_digesto": 14, "declarados_fora": 28}


def test_todo_entregavel_esta_no_pino_de_era_ou_declarado_fora():
    """A particao do pino de era e TOTAL e por IDENTIDADE: digesto de 8a9a209, ou motivo escrito.

    Sem este caso, acrescentar entregavel ao golden o deixaria fora do pino de era em silencio -- e o
    pino de era e o que responde "o que mudou no texto entregue desde a PR passada", que o golden de
    hoje nao pode responder porque ele ja foi gravado depois da mudanca.
    """
    faltando = _sem_pino_de_era(ENTREGAVEIS)
    assert not faltando, (
        f"entregavel(eis) sem digesto de 8a9a209 e sem declaracao propria: {faltando}. Ou meca o "
        "digesto naquele commit, ou escreva a declaracao PELO NOME INTEIRO do entregavel."
    )
    medido = {
        "com_digesto": len([n for n in ENTREGAVEIS if n in TEXTO_SEM_HASH_EM_8A9A209]),
        "declarados_fora": len([n for n in ENTREGAVEIS if n in FORA_DO_PINO_DE_ERA]),
    }
    assert medido == PARTICAO_DO_PINO_DE_ERA, (
        f"a particao do pino de era mudou: medido {medido}, declarado {PARTICAO_DO_PINO_DE_ERA}"
    )
    assert sum(medido.values()) == len(ENTREGAVEIS), (
        f"as duas metades somam {sum(medido.values())} e os entregaveis sao {len(ENTREGAVEIS)}"
    )
    for nome in sorted(FORA_DO_PINO_DE_ERA):
        assert len(FORA_DO_PINO_DE_ERA[nome]) > 120, f"{nome}: motivo de ficar fora curto demais"
    nos_dois = sorted(set(TEXTO_SEM_HASH_EM_8A9A209) & set(FORA_DO_PINO_DE_ERA))
    assert not nos_dois, f"entregavel com digesto E declarado fora ao mesmo tempo: {nos_dois}"
    # E nenhuma declaracao e MORTA: nome declarado que nao e entregavel de ninguem e permissao
    # guardada para o dia em que alguem criar um entregavel com aquele nome.
    orfas = sorted(set(FORA_DO_PINO_DE_ERA) - set(ENTREGAVEIS))
    assert not orfas, f"declaracao(oes) para entregavel que nao existe: {orfas}"


# As tres cenas que a auditoria mediu sobre a versao por substring: as duas primeiras passavam CALADAS
# (cada uma contem um nome declarado) e a terceira reprovava. Pela regra por identidade, as tres tem de
# reprovar -- e a diferenca entre "passa" e "reprova" aqui e a diferenca entre particao e aparencia.
CENAS_DO_PINO_DE_ERA = (
    "vendas-resumo-anexo.docx",   # contem "vendas-resumo" -- passava por substring
    "categorias-ficha.docx",      # contem "categorias" -- passava por substring
    "vendas-ficha.docx",          # nao contem nome declarado nenhum -- ja reprovava
)


def test_a_particao_do_pino_de_era_casa_por_identidade_e_nao_por_conter():
    """A PROPRIEDADE DA PARTICAO, pela MESMA funcao: nome que CONTEM um declarado nao herda a declaracao.

    Motivo esperado, se falhar: alguem voltou a casar por `in`. A cena ruim nao e teorica -- um
    entregavel novo cujo nome contenha "resumo" ou "categorias" entraria no golden sem pino de era e
    sem ninguem escrever uma linha sobre ele, com este teste VERDE.
    """
    achados = _sem_pino_de_era(CENAS_DO_PINO_DE_ERA)
    assert achados == sorted(CENAS_DO_PINO_DE_ERA), (
        f"a particao aceitou cena(s) que nao estao declaradas: as tres deviam reprovar e reprovaram "
        f"{achados}. Casamento por substring faz um nome novo herdar declaracao que nao fala dele."
    )
    # E o controle do outro lado, para a regra nao ser "reprova tudo": os declarados de verdade passam.
    assert _sem_pino_de_era(ENTREGAVEIS) == []


# O QUE MUDOU ALEM DO HASH, E EM QUAL COMMIT. Esta PR e a primeira que mexe no texto entregue fora
# da linha de hash, entao o pino de era deixou de poder dizer "so o hash mudou" para TODO entregavel.
# A saida nao foi trocar os digestos de `8a9a209` calados -- isso apagaria o registro de que a mudanca
# existiu. Os digestos historicos ficam onde estao, corretos sobre `8a9a209`, e os dois entregaveis que
# mudaram ganham digesto NOVO aqui, com o motivo escrito.
#
# O MOTIVO, por arquivo (os quatro sao a mesma causa, e as duas linhas sao as mesmas em todos):
# `Apontamentos de qualidade: 1` virou `0` e `datas futuras` virou `Nenhum`, porque o apontamento
# `datas_futuras` que o golden gravava SO EXISTIA PORQUE O RELOGIO VAZAVA. A base sintetica gera data
# ate dia 28 do mes do relogio congelado; o produto comparava contra `now()` do SQL, o relogio da
# parede, que ate 28/12 ainda estava ATRAS dessa data -- entao havia "linha futura" para apontar. O
# instante que o mesmo documento declara ter sido produzido (31/12) sempre esteve DEPOIS de toda data
# da base: medido contra ele, a contagem sempre foi zero. O zero de agora e o valor certo, e o 1 que
# estava gravado era artefato do vazamento.
#   - negocio-relatorio.docx e .pdf: cobertos pelo pino de era, digesto novo logo abaixo.
#   - categorias-relatorio.docx e .pdf: a quinta base nao existia em `8a9a209` e ja estava declarada
#     FORA do pino de era, entao so o golden deles foi regravado.
TEXTO_SEM_HASH_APOS_O_INSTANTE_CARIMBADO = {
    "negocio-relatorio.docx": (169, "093ec1c44fef31127f65e31b07befc7bae80f81f7d4bc0d82a6b2d5bae2ecb20"),
    "negocio-relatorio.pdf": (325, "9411047ef5ff5343015413d2f4c24bc89775cfbd0e98b909caf8ba85d10d1579"),
}


def test_a_excecao_do_pino_de_era_e_verdadeira_e_nao_sobra_depois(entregues):
    """A excecao se MEDE: ela so vale enquanto o texto de fato divergir de `8a9a209`.

    Sem isto a excecao viraria permissao permanente -- alguem reverte o conserto do relogio, o texto
    volta a ser o de `8a9a209`, e a entrada continuaria aqui absolvendo um entregavel que nao precisa
    mais de absolvicao. Entao a declaracao e cobrada nos DOIS sentidos: quem esta nela tem de divergir
    do digesto historico, e quem nao esta tem de bater com ele (isso e o caso ao lado).
    """
    arquivos, _ = entregues
    for nome, (_itens, _novo) in sorted(TEXTO_SEM_HASH_APOS_O_INSTANTE_CARIMBADO.items()):
        neutras = golden.sem_as_linhas_de_hash(golden.sequencia(nome, arquivos[nome]))
        atual = hashlib.sha256("\n".join(neutras).encode("utf-8")).hexdigest()
        _itens_antigos, historico = TEXTO_SEM_HASH_EM_8A9A209[nome]
        assert atual != historico, (
            f"{nome} esta declarado como tendo mudado alem do hash, mas o texto dele voltou a ser "
            f"exatamente o de 8a9a209. Tire a entrada de TEXTO_SEM_HASH_APOS_O_INSTANTE_CARIMBADO: "
            "excecao que nao e mais verdade passa a absolver mudanca futura sem ninguem reler o motivo."
        )


@pytest.mark.parametrize("nome", [n for n in ENTREGAVEIS if n in TEXTO_SEM_HASH_EM_8A9A209])
def test_so_as_linhas_de_hash_mudaram_em_relacao_a_8a9a209(entregues, nome):
    """O ACEITE desta PR, afirmado: nada alem da linha do hash mudou no texto entregue.

    Motivo esperado, se falhar: a canonicalizacao do hash vazou para o CONTEUDO do dossie e mudou
    algum numero impresso -- que e justamente o que ela nao pode fazer (o dossie gravado continua em
    precisao total, e so o que entra no hash fica canonico). Ou um campo novo do dossie chegou ao
    texto entregue. A mensagem diz qual entregavel.

    Este caso e um PINO DE ERA: ele compara com `8a9a209`, e nao com o golden de hoje. Ele nao
    substitui o golden -- responde uma pergunta que o golden nao pode responder, porque o golden
    gravado hoje ja tem o hash novo dentro.
    """
    arquivos, _ = entregues
    neutras = golden.sem_as_linhas_de_hash(golden.sequencia(nome, arquivos[nome]))
    # Entregavel com mudanca DECLARADA e comparado com o digesto novo; todo o resto continua medido
    # contra `8a9a209`. A declaracao em si e conferida por
    # `test_a_excecao_do_pino_de_era_e_verdadeira_e_nao_sobra_depois`.
    itens, digesto = TEXTO_SEM_HASH_APOS_O_INSTANTE_CARIMBADO.get(nome) or TEXTO_SEM_HASH_EM_8A9A209[nome]
    assert len(neutras) == itens, (
        f"{nome}: {len(neutras)} item(ns) de texto e {itens} em 8a9a209. A sequencia mudou de "
        "tamanho, entao mudou mais coisa que a linha do hash."
    )
    atual = hashlib.sha256("\n".join(neutras).encode("utf-8")).hexdigest()
    assert atual == digesto, (
        f"{nome}: com a linha do hash neutralizada, o texto NAO e o de 8a9a209 ({atual} contra "
        f"{digesto}). Algum item alem do hash mudou no documento entregue, e o aceite desta PR e "
        "que nada alem dele mude. Compare com o golden gravado para ver qual item."
    )


@pytest.mark.parametrize("nome", [n for n in ENTREGAVEIS if "dossie" in n])
def test_o_selo_do_dossie_mudou_de_era_e_e_o_mesmo_nos_dois_formatos(entregues, nome):
    """A linha do hash mudou -- e, pelo caso acima, e a unica que mudou. Aqui se afirma que mudou.

    Se tivesse ficado igual, a regra do selo nao teria mudado e esta PR nao teria feito nada: o caso
    de cima ficaria verde sobre um documento identico, e verde sobre nao-mudanca nao e prova. E o
    Word e o PDF do mesmo dossie tem de imprimir o MESMO selo -- sao duas renderizacoes de um dossie
    so, e selo diferente entre eles seria dois dossies com o mesmo nome.
    """
    arquivos, _ = entregues
    (item,) = golden.linhas_de_hash(golden.sequencia(nome, arquivos[nome]))
    agora = golden.LINHA_DO_HASH.fullmatch(item).group(2)
    base = nome.rsplit(".", 1)[0]
    assert agora != HASH_IMPRESSO_EM_8A9A209[base], (
        f"{nome}: o selo e o mesmo de 8a9a209. A regra do hash nao mudou, e o dossie continua "
        "selando em precisao total o float que vem de soma paralela."
    )
    irmao = f"{base}.{'pdf' if nome.endswith('docx') else 'docx'}"
    (outro,) = golden.linhas_de_hash(golden.sequencia(irmao, arquivos[irmao]))
    assert golden.LINHA_DO_HASH.fullmatch(outro).group(2) == agora, (
        f"{nome} e {irmao} imprimem selos diferentes para o mesmo dossie."
    )


def test_toda_base_que_recorta_documento_diz_o_motivo():
    """Base que deixa um entregavel de fora tem de dizer por que, e o motivo nao pode ser vago.

    Recorte sem motivo e a forma mais barata de um golden encolher em silencio: bastaria tirar o
    documento que incomoda. Com motivo escrito e conferido, quem tirar tem de explicar; e o teste de
    alcance, logo abaixo, mostra o que o recorte custou em cobertura.
    """
    todos = ("relatorio", "dossie", "resumo")
    for base in golden.BASES:
        if set(base.documentos) == set(todos):
            assert not base.motivo_do_recorte, (
                f"{base.nome}: nao recorta documento nenhum e mesmo assim declara motivo de recorte"
            )
            continue
        assert base.motivo_do_recorte, (
            f"{base.nome}: entra no golden so com {base.documentos} e nao diz por que. Ou o documento "
            "que falta entra, ou o motivo do recorte fica escrito aqui."
        )
        assert len(base.motivo_do_recorte) > 60, f"{base.nome}: motivo do recorte curto demais"
        assert set(base.documentos) <= set(todos), f"{base.nome}: documento desconhecido"


def test_a_quarta_base_fecha_o_a1_e_o_a2_no_documento_entregue(entregues):
    """O que a quarta base existe para provar, afirmado NO TEXTO do relatorio.

    O A1 e o A2 da auditoria mudavam o portugues entregue e passavam por doze entregaveis porque as
    tres primeiras bases nao os alcancavam: a coluna "Meses recentes" era `-` nas tres (medido), e
    nenhuma tinha investigacao salva. Esta base alcanca os dois.

    Este caso NAO substitui a comparacao com o golden -- ele garante que a base continua exercitando o
    caminho. Base que deixasse de produzir estes textos viraria peso morto, e o golden dela passaria a
    concordar com tudo sem ninguem notar.
    """
    arquivos, _ = entregues
    for formato_ in ("docx", "pdf"):
        texto = "\n".join(golden.sequencia(f"negocio-relatorio.{formato_}",
                                           arquivos[f"negocio-relatorio.{formato_}"]))
        # A1: variacao de quatro digitos na coluna "Meses recentes", SEM agrupamento de milhar.
        assert "+14774,7%" in texto, (
            f"negocio-relatorio.{formato_}: a variacao de quatro digitos sumiu do relatorio. Se o "
            "numero mudou, a base deixou de exercitar o sitio do A1 (`report._change_cell`)."
        )
        assert "+14.774,7%" not in texto, (
            f"negocio-relatorio.{formato_}: o agrupamento de milhar VOLTOU a coluna 'Meses recentes'. "
            "E a regressao do A1: `report._change_cell` tem de chamar `formato.numero(..., milhar=False)`."
        )
        # A2: tamanho de efeito de quatro digitos na linha de evidencia, tambem sem agrupamento.
        assert "3670,764" in texto, (
            f"negocio-relatorio.{formato_}: o tamanho de efeito de quatro digitos sumiu. A pergunta "
            "salva da base deixou de chegar ao relatorio, e o sitio do A2 ficou sem exercicio."
        )
        assert "3.670,764" not in texto, (
            f"negocio-relatorio.{formato_}: o agrupamento VOLTOU ao tamanho de efeito. E a regressao do "
            "A2: `report._evidence_line` tem de chamar `formato.numero(..., milhar=False)`."
        )


def test_docprops_fica_fora_da_comparacao(entregues):
    """`docProps/` carrega a data de criacao, que muda sozinha a cada execucao.

    Comparar o que muda sozinho treina quem le a reprovar por ruido, e teste que reprova por ruido
    acaba desligado. Este caso prende a exclusao: se alguem alargar as partes comparadas e incluir
    `docProps/`, o golden passa a falhar em toda execucao -- e e melhor descobrir isso aqui.
    """
    arquivos, _ = entregues
    nome = next(n for n in ENTREGAVEIS if n.endswith(".docx"))
    with zipfile.ZipFile(arquivos[nome]) as pacote:
        todas = pacote.namelist()
        comparadas = golden.partes_comparadas(todas)
    assert any(parte.startswith("docProps/") for parte in todas), "o pacote perdeu docProps/"
    assert not [parte for parte in comparadas if parte.startswith("docProps/")]
    assert not [parte for parte in comparadas if parte.startswith("word/media/")], (
        "imagem entrou na comparacao: texto de grafico e PIXEL, nao no de texto, e esta declarado fora"
    )


def test_o_relogio_esta_congelado_e_todo_modulo_de_entrega_entra(entregues):
    """Sem o relogio congelado, "Emitido em" muda a cada execucao e o golden nunca bate.

    E a lista de modulos congelados e CONFERIDA contra o fonte: modulo de entrega que passe a chamar
    `datetime.now()` e nao esteja na lista deixaria o golden instavel -- e teste instavel acaba
    desligado, nao consertado.
    """
    arquivos, _ = entregues
    # A LINHA DE CREDITO E TEXTO ENTREGUE, entao ela muda de idioma: a frase vem do catalogo
    # (`resumo.credito.emitido`) e a DATA vem da convencao do idioma (`%d/%m/%Y` em portugues,
    # `%m/%d/%Y` em ingles). Cobrar a forma portuguesa no entregavel ingles ficaria vermelho por
    # TRADUCAO e nao por relogio solto -- e quem viesse depois afrouxaria a ancora em vez de consertar.
    #
    # As duas pontas saem do PRODUTO: o texto de `mensagens.t` e o padrao de `formato.CONVENCOES`.
    # Escrever "Issued on: 12/31/2026 23:45" aqui seria o golden conferindo um literal contra outro
    # literal; derivando, uma troca de convencao ou de frase reprova.
    for nome in ENTREGAVEIS:
        _, _, idioma = partes_do_nome(nome)
        momento = golden.MOMENTO.strftime(formato.CONVENCOES[idioma].data_hora)
        esperado = golden.mensagens.t("resumo.credito.emitido", idioma, num_momento=momento)
        texto = "\n".join(golden.sequencia(nome, arquivos[nome]))
        assert esperado in texto, (
            f"{nome}: nao achei {esperado!r}. Ou o relogio nao ficou congelado, ou a linha de credito "
            f"mudou de forma neste idioma."
        )

    congelados = {Path(modulo.__file__).name for modulo in golden.MODULOS_COM_RELOGIO}
    # `datetime.now(` com parenteses ABERTO, e nao `datetime.now()`: foi o parenteses vazio que deixou
    # `evidence.py` de fora da primeira versao desta lista. Ele chama `datetime.now(timezone.utc)`, e a
    # busca pela forma sem argumento nao o via -- enquanto o `gerado_em` que ele grava entrava no
    # `sha256` impresso no dossie. Guarda que mede a forma errada e guarda verde.
    chamam = {caminho.name for caminho in sorted((RAIZ / "src" / "safe_analytics").glob("*.py"))
              if "datetime.now(" in caminho.read_text(encoding="utf-8")}
    # `service.py` tem o proprio `_now`, congelado a parte; `backup.py` so compoe nome de arquivo e de
    # pasta de trabalho, que nao entram em documento nenhum.
    fora = chamam - congelados - {"service.py", "backup.py"}
    assert not fora, (
        f"modulo(s) que chamam datetime.now() e nao estao em MODULOS_COM_RELOGIO: {sorted(fora)}. "
        "Se o que eles estampam entra em documento, o golden fica instavel; se nao entra, declare aqui."
    )


# ------------------------------------------------------------------------------------------------
# O ALCANCE do golden, medido.
# ------------------------------------------------------------------------------------------------

def _efetiva(forma: tuple[str, str, str, str, str, str]) -> tuple[str, str, object, object, object] | None:
    """A forma declarada traduzida para os argumentos EFETIVOS, como o rastreio os ve.

    Devolve `None` quando a contagem de casas nao da para resolver no fonte -- e o caso de
    `acompanhamento.number_text`, que CALCULA as casas (`0 if ... else 2`) em vez de recebe-las com
    padrao. Forma assim nao se casa por valor; ela e tratada a parte, por arquivo e funcao, porque
    casar por valor daria falso negativo: o rastreio veria 0 ou 2 conforme o dado da vez.
    """
    arquivo, _dono, funcao, casas, milhar, minimo = forma
    if funcao not in ("numero", "percentual"):
        return (arquivo, funcao, None, True, None)
    bruto = casas.split("=")[-1]  # "digits=2" -> "2"
    if not bruto.lstrip("-").isdigit():
        return None
    return (arquivo, funcao, int(bruto), milhar == "sim", None if minimo == "-" else int(minimo))


# ------------------------------------------------------------------------------------------------
# O ALCANCE DO GOLDEN, COMO NUMERO EXATO -- e nao como piso.
#
# A versao anterior exigia `>= 10` formas alcancadas e chamava isso de alcance. Piso nao e medida: a
# auditoria mediu 20 de 40 formas e observou, com razao, que NAO HAVIA no repositorio nenhum numero
# dizendo quanto do inventario o golden alcanca. Agora ha, pinado, e a proxima pessoa ve de cara que
# parte do inventario esta fora.
#
# O numero e conferido por IGUALDADE. Base nova no golden aumenta o alcance e muda esta linha de
# proposito -- e ai quem mexeu diz quanto aumentou, em vez de o numero derivar calado.
ALCANCE_MEDIDO = {
    "formas_no_inventario": 35,   # tests/formato_sitios.py, derivado por `ast`
    "formas_alcancadas": 17,      # medido pelo rastreio desta fixture, com as seis bases
}

# 34 -> 35 FORMAS NA E2b, E AS ALCANCADAS FICAM EM 17 -- e e a diferenca entre os dois numeros que diz
# a verdade aqui. A forma nova e a contagem de medidas do LEIA-ME do pacote do Power BI, que passou a
# sair por `formato.numero(..., 0, milhar=False, idioma=idioma)` em vez de `str()` dentro de f-string.
# ELA NAO E ALCANCADA POR ESTE RASTREIO, e isso esta certo: o LEIA-ME nao e um dos entregaveis de
# DOCUMENTO que esta fixture gera -- ele mora dentro do zip do Power BI, e o golden dele e outro, em
# `tests/test_pacote_do_power_bi_por_idioma.py`, com seis arquivos proprios comparados linha a linha.
# Entao o alcance deste golden sobre o inventario CAI em proporcao, e cair e a leitura honesta: forma
# nova que outro golden cobre nao se conta como coberta por este.

# E CAIU DE NOVO NA E3a, DE 41/24 PARA 34/17, PELA MESMA CAUSA E COM A MESMA LEITURA. As SETE formas
# que sairam do inventario sao as de `evidence.py`: elas formatavam o numero DENTRO da frase gravada no
# dossie, e a E3a as trocou por ESPECIFICACAO. As sete eram TODAS alcancadas pelo golden (os seis
# dossies imprimem criterio, aptidao e resultado de teste), e por isso os dois numeros caem sete.
#
# O DOCUMENTO NAO PERDEU COBERTURA -- ele imprime os mesmos numeros, com as mesmas casas, e o golden
# continua comparando byte a byte (medido: 36 dos 42 entregaveis IDENTICOS e os 6 dossies com UM item
# diferente, a linha do hash). O que mudou foi ONDE a casa decimal mora: ela saiu do fonte de
# `evidence.py` e foi para a especificacao gravada, que `mensagens._render_numero` le na hora de
# imprimir -- e essa forma ja esta em `FORMAS_SEM_CASAS_LITERAIS`, declarada como alcancada, porque
# `_efetiva` nao consegue casa-la por valor. E a terceira vez que esta migracao de camada move esta
# tabela, depois de `negocio._num`/`_pct` (passo 7) e de `nivel._comma` (A2).

# O ALCANCE CAIU DE 26 PARA 24 NO PASSO 7, E A QUEDA E DO INSTRUMENTO E NAO DO DOCUMENTO. As duas
# formas que sumiram sao `negocio._num` e `negocio._pct`, que formatavam o numero NA GRAVACAO; a
# formatacao mudou de camada e agora acontece em `mensagens._render_numero`, NA LEITURA, com o idioma
# da analise. O documento exercita as duas formas novas -- medido, e nao suposto, pela assercao de
# `FORMAS_SEM_CASAS_LITERAIS` logo abaixo --, mas `_efetiva` nao consegue casa-las POR VALOR: o
# numero de casas delas vem da ESPECIFICACAO gravada, e nao do fonte.
#
# ISSO E LIMITE DA CONFIGURACAO DO INSTRUMENTO, com o numero junto: `_efetiva` so resolve forma cujo
# `casas` e literal (ou parametro com padrao literal) no fonte, e sao TRES as formas do inventario em
# que ele nao e. A classe nao e nova -- `acompanhamento.number_text` CALCULA as casas desde o passo 5
# e ja caia aqui --, e a declaracao abaixo e por forma, com o alcance de cada uma medido por arquivo e
# funcao, que e a chave mais grossa que o rastreio sustenta.
FORMAS_SEM_CASAS_LITERAIS = {
    ('src/safe_analytics/acompanhamento.py', 'number_text', 'numero', 'digits', 'sim', '-'):
        (False, "as casas sao CALCULADAS dentro da funcao (`0 if ... else 2`), conforme o valor da "
                "vez; e nenhuma base do golden tem meta definida, entao o documento nao a exercita. A "
                "rede dela e o caso direto de tests/test_formato.py"),
    ('src/safe_analytics/mensagens.py', '_render_numero', 'numero', 'casas', 'nao', 'minimo'):
        (True, "as casas vem da ESPECIFICACAO gravada no cofre, nao do fonte. O documento exercita "
               "esta forma em toda conclusao com numero, e o alcance dela esta medido por arquivo e "
               "funcao nesta mesma declaracao"),
    ('src/safe_analytics/mensagens.py', '_render_numero', 'percentual', 'casas', 'nao', 'minimo'):
        (True, "o mesmo, para percentual: as casas vem da especificacao gravada, e o documento "
               "exercita a forma em toda conclusao com taxa ou participacao"),
}
# Historico do numero, para a proxima pessoa ver que ele se move com as bases e nao sozinho:
#   com as tres bases originais:  21 de 40  (a auditoria mediu 20 pela chave dela, mais fina)
#   com a quarta base (negocio):  25 de 40
#   com o passo 6 (catalogo):     25 de 41
#   com a quinta base e o resumo: 26 de 41
#   com o passo 7 (numero por especificacao): 24 de 42 -- veja FORMAS_SEM_CASAS_LITERAIS
#   com a sexta base (analise por nivel):      25 de 42
#   com nivel.py no catalogo (esta PR):        24 de 41 -- a MESMA migracao de camada da PR #18:
#     `nivel._comma` devolve especificacao e quem escreve o numero e `mensagens._render_numero`, que
#     ja esta no inventario e ja esta declarado em FORMAS_SEM_CASAS_LITERAIS como alcancado. O
#     documento exercita a forma; o que saiu do inventario foi o SITIO, nao a escrita.
# A forma que a SEXTA base acrescentou esta MEDIDA, e nao suposta: o rastreio foi rodado com as cinco
# bases e com as seis, e a diferenca entre os dois conjuntos de formas alcancadas e exatamente uma --
#   ('src/safe_analytics/nivel.py', '_comma', 'numero', '2', 'nao', '1')
# o coeficiente de correlacao da analise por nivel (duas casas, sem agrupamento, com minimo de uma
# casa), que nenhuma das cinco bases `tipo: arquivo` chegava a exercitar.
# A forma que ENTROU com esta rodada esta medida, e nao suposta -- a diferenca entre os dois conjuntos
# de formas alcancadas, rodado nos dois heads, e exatamente uma:
#   ('src/safe_analytics/negocio.py', '_pct', 'percentual', 'digits=1', 'sim', '-')
# O inventario subiu de 40 para 41 com UM sitio novo, medido: `mensagens._render` chama
# `formato.inteiro` para escrever o `#` de um ramo de plural. O ALCANCE nao subiu, e isso tambem e
# medido: nenhuma mensagem do `pt-BR.json` usa `#` hoje, porque o plural de
# `resumo.grupos_pequenos.aviso` passa a contagem como `{num_quantidade}` para preservar o
# `str(count)` da forma de 5754e46. O sitio tem caso proprio em
# `tests/test_equivalencia_por_sitio.py`, declarado como `PARA_ANTES` por esse motivo.
#
# Dezoito formas ficam fora do alcance medido do documento -- duas delas por limite do tradutor,
# declaradas acima --, e a rede delas e o caso POR SITIO de
# `tests/test_equivalencia_por_sitio.py`, cuja particao sobre o inventario derivado e total.

# O PISO DE CEGUEIRA do rastreio continua existindo, separado da medida: se ele parar de observar
# (por exemplo, se um modulo passar a importar a funcao em vez do modulo), o alcance cai para perto de
# zero e isto reprova antes de a igualdade acima virar "mediu zero, declarou zero".
PISO_DO_RASTREIO = 10


def test_o_alcance_do_golden_e_numero_exato_e_nao_piso(entregues):
    """Quanto do inventario derivado o golden realmente exercita, medido e pinado.

    Motivo esperado, se falhar: o golden ganhou ou perdeu alcance. Ganhou -- base nova -- e bom, e a
    linha sobe junto. Perdeu, e alguem tirou base ou um sitio deixou de ser exercitado, e ai a rede
    dele passa a ser o caso por sitio de `tests/test_equivalencia_por_sitio.py`.
    """
    _arquivos, alcancados = entregues
    assert len(alcancados) >= PISO_DO_RASTREIO, (
        f"o rastreio viu so {len(alcancados)} forma(s) de chamada; ele pode ter parado de observar, e "
        "alcance medido com rastreio cego seria pior que piso nenhum."
    )
    formas = formas_medidas()
    alcancadas = {forma for forma in formas if _efetiva(forma) in alcancados}
    medido = {"formas_no_inventario": len(formas), "formas_alcancadas": len(alcancadas)}
    assert medido == ALCANCE_MEDIDO, (
        f"o alcance do golden mudou: medido {medido}, declarado {ALCANCE_MEDIDO}.\n"
        "Se uma base entrou ou saiu do golden, atualize ALCANCE_MEDIDO no mesmo commit e diga no corpo "
        "da PR quanto do inventario passou a ser coberto pelo documento."
    )
    # AS FORMAS QUE `_efetiva` NAO RESOLVE POR VALOR, declaradas uma a uma com o alcance medido por
    # arquivo e funcao. Sem isto, "24 de 43" leria como "dezenove formas fora do documento", e duas
    # delas estao DENTRO -- o que esta fora e a capacidade do tradutor de casa-las.
    dinamicas = {forma for forma in formas if _efetiva(forma) is None}
    assert dinamicas == set(FORMAS_SEM_CASAS_LITERAIS), (
        "as formas sem `casas` literal mudaram.\n"
        f"  so no fonte: {sorted(dinamicas - set(FORMAS_SEM_CASAS_LITERAIS))}\n"
        f"  so na declaracao: {sorted(set(FORMAS_SEM_CASAS_LITERAIS) - dinamicas)}"
    )
    pares = {(arquivo, funcao) for arquivo, funcao, *_resto in alcancados}
    for forma, (esperado, motivo) in sorted(FORMAS_SEM_CASAS_LITERAIS.items()):
        arquivo, _dono, funcao = forma[0], forma[1], forma[2]
        assert ((arquivo, funcao) in pares) is esperado, (
            f"{arquivo}:{forma[1]}:{funcao} esta declarada como "
            f"{'alcancada' if esperado else 'fora do alcance'} e o rastreio diz o contrario. {motivo}"
        )
        assert len(motivo) > 60, f"{forma}: motivo curto demais"
    # E a metade de fora nao fica sem nada: ela e coberta pelo caso POR SITIO, cuja particao sobre o
    # inventario derivado e total. O apontamento e conferido importando o modulo, nao escrito em prosa.
    import test_equivalencia_por_sitio as por_sitio

    derivados = {(arquivo, dono) for arquivo, dono, *_r in formas}
    assert derivados == set(por_sitio.SITIOS) | set(por_sitio.SEM_CASO), (
        "a particao por sitio deixou de cobrir o inventario derivado; veja "
        "tests/test_equivalencia_por_sitio.py::test_a_particao_do_inventario_derivado_e_total"
    )


def test_o_golden_alcanca_os_dois_padroes_de_casas_que_o_plano_apontou(entregues):
    """O risco nomeado pelo plano, medido no documento: 0 casas e 2 casas, as duas exercitadas.

    `negocio._num` e `insights._num` tem padrao 0 e `perguntas._num`, `evidence._br` e
    `audit_report.num` tem padrao 2. Se o golden deixar de exercitar um dos dois, unificar os padroes
    por engano passaria verde -- e e exatamente esse o defeito que o plano apontou.
    """
    _arquivos, alcancados = entregues
    padroes = {(arquivo, casas) for arquivo, funcao, casas, _m, _z in alcancados if funcao == "numero"}
    assert any(casas == 0 for _a, casas in padroes), (
        f"o golden nao exercitou nenhum sitio de 0 casa(s). Alcancados: {sorted(padroes)}"
    )
    assert any(casas == 2 for _a, casas in padroes), (
        f"o golden nao exercitou nenhum sitio de 2 casa(s). Alcancados: {sorted(padroes)}"
    )


# ---------------------------------------------------------------------------------------------
# A PARTICAO DA COMPARACAO DO GOLDEN, fechada e com contagem por gaveta.
#
# O pedido era: dizer o que e comparado byte a byte, o que e comparado por FORMA, e por que, cobrindo
# todas as linhas e sem sobra. Sao duas gavetas, e so duas:
#
#   BYTE A BYTE -- todo o resto, inclusive o `Hash deste dossiê:`. O hash fica aqui de proposito:
#     desde `8a9a209` ele REPRODUZ (sai da forma canonica de `evidence.hash_do_dossie`), entao
#     compara-lo por forma seria abrir mao da afirmacao mais carregada do dossie sem precisar.
#
#   POR FORMA -- os cinco numeros de versao da linha de ambiente, e so eles. Motivo em
#     `golden.VERSOES_DO_AMBIENTE`: a linha existe para dizer o que produziu o documento, entao ela
#     tem de variar quando o ambiente varia; congelada byte a byte ela vira falso vermelho, e foi o
#     que ela virou em 28/12. Os tres pacotes estao presos em versao exata, mas a versao do PYTHON
#     vem do runner e nenhum pino alcanca -- por isso a gaveta continua necessaria depois dos pinos.
#
# Nao ha gaveta "variavel por enquanto": a sobra e onde esta familia de defeito mora.

# Quantas linhas caem na gaveta POR FORMA, por entregavel, pinado por IGUALDADE e nao por piso. O
# dossie imprime a linha de ambiente uma vez; relatorio e resumo nao a imprimem. Piso ("ao menos
# uma") deixaria passar a linha sumindo de um dos seis dossies.
LINHAS_POR_FORMA = {nome: (1 if "dossie" in nome else 0) for nome in ENTREGAVEIS}


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_a_linha_de_ambiente_e_uma_por_dossie_e_confere_com_o_ambiente_instalado(entregues, nome):
    """A gaveta POR FORMA nao e cegueira: a linha continua conferida, contra o ambiente INSTALADO.

    Esta e a diferenca entre tirar um numero da comparacao e parar de olhar para ele. O golden nao
    manda mais no numero -- o ambiente manda --, mas o numero tem de ser o do ambiente que gerou o
    documento. Sem este caso, a gaveta por forma aceitaria a linha com a versao errada, com a versao
    em branco, ou com o campo inteiro sumido, que e o oposto do que ela existe para permitir.
    """
    import platform

    import duckdb
    import numpy
    import scipy

    from safe_analytics import __version__

    arquivos, _ = entregues
    achados = golden.linhas_de_ambiente(golden.sequencia(nome, arquivos[nome]))
    esperado = LINHAS_POR_FORMA[nome]
    assert len(achados) == esperado, (
        f"{nome}: {len(achados)} linha(s) de ambiente e {esperado} esperada(s). Se o dossie deixou de "
        "imprimir o ambiente, saiu do documento a informacao que diz o que o produziu; se o relatorio "
        "passou a imprimi-lo, o item novo nao esta declarado em lugar nenhum."
    )
    if not esperado:
        return
    (item,) = achados
    assert golden.NO_LUGAR_DA_VERSAO not in item, f"{nome}: a versao chegou ao documento como marcador: {item}"
    medido = golden.versoes_declaradas_na_linha(item)
    instalado = {"Analytics": __version__, "Python": platform.python_version(),
                 "DuckDB": duckdb.__version__, "SciPy": scipy.__version__, "NumPy": numpy.__version__}
    assert medido == instalado, (
        f"{nome}: a linha de ambiente nao descreve o ambiente que a gerou.\n"
        f"  no documento: {medido}\n  instalado:    {instalado}\n"
        "A linha e livre para VARIAR, e nao para mentir."
    )


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_a_particao_do_golden_fecha_sobre_todas_as_linhas(entregues, nome):
    """SEM SOBRA: cada linha do entregavel esta numa das duas gavetas, e as duas somam o total.

    A conta e feita nos dois sentidos de proposito. Que as contagens SOMAM o total fecha a particao;
    que a gaveta por forma tem o tamanho exato declarado impede que ela cresca sem alguem dizer. Uma
    gaveta por forma que engordasse sozinha seria a maneira barata de fazer um numero instavel sumir
    da comparacao com cara de arrumacao.
    """
    arquivos, _ = entregues
    itens = golden.sequencia(nome, arquivos[nome])
    por_forma = golden.linhas_de_ambiente(itens)
    byte_a_byte = [linha for linha in itens if not golden.VERSOES_DO_AMBIENTE.search(linha)]
    assert len(por_forma) + len(byte_a_byte) == len(itens), (
        f"{nome}: a particao nao fecha -- {len(por_forma)} por forma mais {len(byte_a_byte)} byte a "
        f"byte nao somam os {len(itens)} itens do entregavel. Ha linha em duas gavetas ou em nenhuma."
    )
    assert len(por_forma) == LINHAS_POR_FORMA[nome], (
        f"{nome}: a gaveta POR FORMA tem {len(por_forma)} linha(s) e {LINHAS_POR_FORMA[nome]} "
        "declarada(s). Se cresceu, alguem tirou uma linha da comparacao byte a byte -- diga qual e "
        "por que, aqui, antes de gravar."
    )
    # E a gaveta byte a byte continua sendo o GROSSO do documento. O piso nao e um numero inventado
    # aqui: ele e o piso de nos que o entregavel ja declara em `PISOS`, menos o que saiu para a gaveta
    # por forma. Numero novo escrito a mao seria mais uma coisa para envelhecer.
    minimo = PISOS[nome] - LINHAS_POR_FORMA[nome]
    assert len(byte_a_byte) >= minimo, (
        f"{nome}: so {len(byte_a_byte)} linha(s) comparada(s) byte a byte, contra o piso de {minimo} "
        "que o entregavel declara. A comparacao esvaziou."
    )


def test_a_gaveta_por_forma_pega_a_linha_que_ela_promete_pegar():
    """CONTROLE POSITIVO da gaveta: a regra casa a forma real e NAO casa o que ela nao deve casar.

    Regra por forma que nao pega nada fecha a particao e nao mede coisa alguma -- e a gaveta tecnica
    virando deposito. Aqui a forma de verdade dos dois formatos entra, e tres vizinhas que NAO sao
    linha de ambiente ficam de fora: a metade de cima da frase no PDF (que nao tem numero nenhum e
    por isso continua byte a byte), a linha do hash do dossie, e uma linha de prosa que fala de
    versao sem ser a linha de ambiente.
    """
    de_verdade = [
        "word/document.xml\tHash da fonte: " + "a" * 64
        + ". Ambiente: Safe Analytics 0.22.0, Python 3.12.10, DuckDB 1.5.6, SciPy 1.18.1, NumPy 2.5.5.",
        "pdf\tAnalytics 0.22.0, Python 3.12.10, DuckDB 1.5.6, SciPy 1.18.1, NumPy 2.5.5.",
    ]
    de_fora = [
        "pdf\tHash da fonte: " + "a" * 64 + ". Ambiente: Safe",
        "word/document.xml\tHash deste dossiê: " + "b" * 64,
        "word/document.xml\tO programa usa a versao 0.22.0 do catalogo de mensagens.",
    ]
    assert golden.linhas_de_ambiente(de_verdade) == de_verdade, (
        "a regra por forma deixou de casar a linha de ambiente real de algum dos dois formatos"
    )
    assert golden.linhas_de_ambiente(de_fora) == [], (
        f"a regra por forma casou linha que nao e de ambiente: {golden.linhas_de_ambiente(de_fora)}"
    )
    # E o que ela troca e SO o numero: a prosa em volta sobrevive inteira.
    (trocada,) = golden.sem_as_versoes_do_ambiente(de_verdade[1:])
    assert trocada == "pdf\tAnalytics <versao>, Python <versao>, DuckDB <versao>, SciPy <versao>, NumPy <versao>.", (
        f"a troca mexeu em mais que os cinco numeros: {trocada!r}"
    )
