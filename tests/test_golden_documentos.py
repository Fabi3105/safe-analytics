"""Golden dos doze entregaveis, com piso de cegueira, e o ALCANCE do golden medido.

O mecanismo esta descrito em `tests/golden_documentos.py`. Aqui ficam as asercoes:

  - a sequencia de texto de cada entregavel bate com a gravada a partir de `27d43df`;
  - os CINCO PISOS DE CEGUEIRA, porque comparacao cega concorda com tudo: contagem de nos, celula de
    tabela, cabecalho, rodape e a estreiteza da unica mascara;
  - o ALCANCE do golden, MEDIDO por rastreio das chamadas reais, e nao suposto. O plano do passo 5
    nomeou o risco certo (`perguntas._num` com padrao 2 e `negocio._num` com 0, e unificar errado muda
    numero no relatorio), mas o golden so pega isso nos sitios que as tres bases exercitam. Entao
    aqui o alcance e medido: para cada forma da tabela de casas decimais, se o golden a exercita ou
    nao. Forma que ele NAO alcanca tem de estar coberta por caso unitario direto em
    `tests/test_formato.py` -- e isso tambem e conferido, nao prometido.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import pytest

import golden_documentos as golden
from formato_sitios import formas_medidas
from safe_analytics import formato

RAIZ = Path(__file__).resolve().parents[1]

# Os entregaveis do golden, DERIVADOS das bases: cada base diz quais documentos entram, e por que,
# em `golden.BASES`. Sao catorze -- as tres primeiras bases dao relatorio e dossie, e a quarta da so o
# relatorio (o dossie dela tem empate de ordenacao, declarado la com o motivo).
ENTREGAVEIS = tuple(f"{base.nome}-{documento}.{formato_}"
                    for base in golden.BASES
                    for documento in base.documentos
                    for formato_ in ("docx", "pdf"))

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
}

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
CELULA_DE_TABELA = {"relatorio": "Meses recentes", "dossie": "Aptidão dos dados"}
CABECALHO = {"relatorio": "Relatório de Análise de Dados", "dossie": "Dossiê de Auditoria"}
RODAPE = "Gerado com Safe Analytics"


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
def test_o_texto_do_entregavel_e_o_mesmo_de_27d43df(entregues, nome):
    """O texto do documento, item por item, contra o gravado antes de mexer em formatacao.

    Motivo esperado, se falhar: a unificacao do formato mudou alguma coisa em portugues -- e a
    promessa desta PR e que nao muda nada. A mensagem mostra o primeiro item que diverge, com os
    vizinhos, porque a diferenca costuma ser de um caractere (virgula no lugar de ponto).
    """
    arquivos, _ = entregues
    atual = golden.sequencia(nome, arquivos[nome])
    gravado = golden.ler(nome)
    if atual == gravado:
        return
    primeira = next((i for i, (a, g) in enumerate(zip(atual, gravado)) if a != g), min(len(atual), len(gravado)))
    janela = slice(max(0, primeira - 2), primeira + 3)
    pytest.fail(
        f"{nome}: o texto entregue mudou (gravado a partir de {golden.COMMIT_DE_ORIGEM}).\n"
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


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_pisos_da_celula_de_tabela_do_cabecalho_e_do_rodape(entregues, nome):
    """PISOS 2, 3 e 4: as tres regioes que somem inteiras quando o extrator perde uma delas."""
    arquivos, _ = entregues
    documento = "dossie" if "dossie" in nome else "relatorio"
    itens = golden.sequencia(nome, arquivos[nome])
    inteiro = "\n".join(itens)

    assert CELULA_DE_TABELA[documento] in inteiro, (
        f"{nome}: a ancora de celula de tabela {CELULA_DE_TABELA[documento]!r} sumiu. O extrator "
        "parou de ler tabela, e o documento e quase todo tabela."
    )
    assert CABECALHO[documento] in inteiro, (
        f"{nome}: a ancora de cabecalho {CABECALHO[documento]!r} sumiu. No PDF o cabecalho e "
        "desenhado fora do fluxo da historia, e some sem levar o resto junto."
    )
    assert RODAPE in inteiro, (
        f"{nome}: a ancora de rodape {RODAPE!r} sumiu. No Word o rodape vive numa PARTE separada do "
        "pacote (word/footer1.xml); extrator que leia so o corpo passa verde com o rodape trocado."
    )
    if nome.endswith(".docx"):
        # E no Word a ancora de tabela tem de estar DENTRO de uma tabela, nao so no documento.
        assert CELULA_DE_TABELA[documento] in golden.nos_de_tabela_do_docx(arquivos[nome])
        # E a de rodape tem de vir da PARTE do rodape, nao do corpo.
        do_rodape = [item for item in itens if item.startswith("word/footer")]
        assert do_rodape and any(RODAPE in item for item in do_rodape), (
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

    ancoras = (*CABECALHO.values(), *CELULA_DE_TABELA.values(), RODAPE)
    ancoradas = {parte for parte, texto in nos if any(ancora in texto for ancora in ancoras)}
    sem_ancora = sorted(com_texto - ancoradas)
    assert not sem_ancora, (
        f"{nome}: parte(s) que rendem texto e nao tem ancora declarada: {sem_ancora}. Parte sem ancora "
        "e parte que pode sumir do extrator com o golden verde. Escreva uma ancora para ela aqui."
    )


@pytest.mark.parametrize("nome", ENTREGAVEIS)
def test_a_mascara_do_hash_cobre_exatamente_um_item(entregues, nome):
    """O quinto piso: a mascara e a unica coisa que a comparacao deixa passar, e ela e ESTREITA.

    Um item por dossie, zero no relatorio. Mascara que crescesse engoliria texto de verdade com o
    golden verde -- seria cegueira declarada, que e pior que cegueira por acidente, porque tem alibi.

    O motivo da mascara, com o metodo, esta em `golden_documentos.HASH_DO_DOSSIE`: o `sha256` do
    dossie cobre um float de soma paralela em precisao total e varia em 3 de 39 comparacoes.
    """
    arquivos, _ = entregues
    itens = golden.sequencia(nome, arquivos[nome])
    quantos = len(golden.mascarados(itens))
    esperado = 1 if "dossie" in nome else 0
    assert quantos == esperado, (
        f"{nome}: {quantos} item(ns) mascarado(s) e {esperado} esperado(s). Se a mascara cresceu, ela "
        "passou a esconder texto de verdade; se encolheu, o dossie deixou de imprimir o proprio hash."
    )
    if esperado:
        # E o item mascarado e mesmo o hash do dossie, com o rotulo intacto antes dele.
        (item,) = golden.mascarados(itens)
        assert item.endswith(f"Hash deste dossiê: {golden.MASCARA}"), item


def test_o_hash_do_dossie_depende_do_ultimo_bit_de_um_float_de_soma_paralela():
    """FURO DECLARADO, com caso executavel: por que o hash do dossie fica fora da comparacao.

    Nao da para afirmar a instabilidade direto -- medida, ela aparece em 3 de 39 geracoes, e teste
    que precisa de dezenas de geracoes de dossie para falhar e teste que ninguem roda. Entao o
    caso afirma o MECANISMO, que e deterministico: o dossie guarda `qui2` em precisao total, o hash
    cobre o JSON inteiro, e um unico bit a menos no float muda o hash.

    Se alguem passar a arredondar esse campo (com `evidence._canonical` ou equivalente), este caso
    fica vermelho -- e ai a mascara do golden pode sair, com o hash voltando para a comparacao.
    """
    import hashlib
    import json
    import math

    valor = 0.2914507772020726
    vizinho = math.nextafter(valor, math.inf)
    assert repr(valor) != repr(vizinho), "o vizinho de um ULP tem de ter outra representacao"
    # Dois dossies que so diferem em um ULP desse campo ja tem hashes diferentes.
    molde = {"integridade": {"vazios": [{"coluna": "desconto", "qui2": valor}]}}
    outro = {"integridade": {"vazios": [{"coluna": "desconto", "qui2": vizinho}]}}
    assalto = lambda d: hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    assert assalto(molde) != assalto(outro), (
        "um ULP deixou de mudar o hash; o campo passou a ser arredondado em algum lugar e a mascara do "
        "golden pode sair"
    )
    # E o produto guarda o campo SEM arredondar: `float(chi)` direto, em `audit_checks.py`.
    fonte = (RAIZ / "src" / "safe_analytics" / "audit_checks.py").read_text(encoding="utf-8")
    assert '"qui2": float(chi)' in fonte, (
        "`qui2` deixou de ser gravado em precisao total. Se ele passou a ser arredondado, este furo "
        "pode sair e o hash do dossie volta para a comparacao do golden."
    )


def test_toda_base_que_recorta_documento_diz_o_motivo():
    """Base que deixa um entregavel de fora tem de dizer por que, e o motivo nao pode ser vago.

    Recorte sem motivo e a forma mais barata de um golden encolher em silencio: bastaria tirar o
    documento que incomoda. Com motivo escrito e conferido, quem tirar tem de explicar; e o teste de
    alcance, logo abaixo, mostra o que o recorte custou em cobertura.
    """
    todos = ("relatorio", "dossie")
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
    esperado = golden.MOMENTO.strftime("%d/%m/%Y %H:%M")
    for nome in ENTREGAVEIS:
        texto = "\n".join(golden.sequencia(nome, arquivos[nome]))
        assert f"Emitido em: {esperado}" in texto, f"{nome}: o relogio nao ficou congelado"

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
    "formas_no_inventario": 40,   # tests/formato_sitios.py, derivado por `ast`
    "formas_alcancadas": 25,      # medido pelo rastreio desta fixture, com as quatro bases
}
# Historico do numero, para a proxima pessoa ver que ele se move com as bases e nao sozinho:
#   com as tres bases originais:  21 de 40  (a auditoria mediu 20 pela chave dela, mais fina)
#   com a quarta base (negocio):  25 de 40
# Quinze formas continuam fora do alcance do documento, e a rede delas e o caso POR SITIO de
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
