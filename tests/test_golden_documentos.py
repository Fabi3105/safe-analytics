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

# Os doze entregaveis: tres bases sinteticas x (relatorio, dossie) x (docx, pdf).
ENTREGAVEIS = tuple(f"{base}-{documento}.{formato_}"
                    for base, _, _ in golden.BASES
                    for documento in ("relatorio", "dossie")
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

    O motivo da mascara esta em `golden_documentos.HASH_DO_DOSSIE`: o `sha256` do dossie cobre um float
    de soma paralela em precisao total e muda sozinho a cada dezesseis geracoes, medido.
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

    Nao da para afirmar a instabilidade direto -- ela aparece uma vez a cada dezesseis geracoes, e
    teste que precisa de dezesseis geracoes de dossie para falhar e teste que ninguem roda. Entao o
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


# As formas que `tests/test_formato.py` prova com CASO UNITARIO DIRETO, com o valor de antes e o de
# depois. Derivada das tabelas de la: casas de 0 a 3 com e sem milhar, mais as duas politicas de zero
# a direita. Forma que o golden nao alcanca TEM de cair aqui.
COBERTURA_DIRETA = (
    {(casas, True, None) for casas in range(4)}       # test_a_forma_de_tres_trocas_da_o_mesmo_texto
    | {(casas, False, None) for casas in range(4)}    # test_a_forma_em_linha_sem_milhar_da_o_mesmo_texto
    | {(2, False, 1)}                                 # test_a_forma_de_str_round_da_o_mesmo_texto_para_float
    | {(1, False, 0), (2, False, 0)}                   # test_a_forma_do_compacto_da_o_mesmo_texto
)


# Sitios de casas CALCULADAS que o golden nao alcanca, com o caso direto que os cobre. O apontamento
# e CONFERIDO (o teste importa o modulo e procura a funcao): apontamento para teste que nao existe e
# pior que apontamento nenhum, porque parece cobertura.
#
# `acompanhamento.number_text` esta aqui porque as tres bases sinteticas nao definem meta, e meta e o
# unico caminho que chega nele. Sai daqui no dia em que o golden ganhar uma base com meta.
CASO_DIRETO_POR_SITIO = {
    ("src/safe_analytics/acompanhamento.py", "number_text"): "test_o_texto_da_meta_da_o_mesmo_texto_da_forma_antiga",
}


def test_o_caso_direto_apontado_existe_de_verdade():
    """Apontamento para teste inexistente parece cobertura e nao e nenhuma."""
    import test_formato

    for sitio, nome in CASO_DIRETO_POR_SITIO.items():
        assert hasattr(test_formato, nome), (
            f"{sitio} aponta para tests/test_formato.py::{nome}, que nao existe. Ou o caso foi "
            "renomeado, ou ele nunca existiu."
        )


def test_toda_forma_ou_e_alcancada_pelo_golden_ou_tem_caso_unitario_direto(entregues):
    """A pergunta do plano, respondida por MEDICAO: o golden exercita este sitio?

    O plano nomeou o risco certo -- `perguntas._num` com padrao 2 contra `negocio._num` com 0 -- e
    deixou de notar que o golden so o pega nos sitios que as tres bases exercitam. Aqui o alcance e
    medido por rastreio da geracao de verdade, e o que ele nao alcanca precisa de prova direta.

    Motivo esperado, se falhar: alguem acrescentou uma forma nova de arredondamento que nem as bases
    sinteticas exercitam nem a tabela de `test_formato.py` cobre -- isto e, uma forma sem nenhuma rede.
    """
    _arquivos, alcancados = entregues
    assert len(alcancados) >= 10, (
        f"o rastreio viu so {len(alcancados)} forma(s) de chamada; ele pode ter parado de observar "
        "(por exemplo, se um modulo passou a importar a funcao em vez do modulo)."
    )
    por_arquivo_e_funcao = {(arquivo, funcao) for arquivo, funcao, *_resto in alcancados}
    descobertas = []
    for forma in sorted(formas_medidas()):
        if forma[2] in ("data", "data_hora", "dialeto_csv", "inteiro"):
            continue  # provados por caso proprio em test_formato.py, sem forma de arredondamento
        efetiva = _efetiva(forma)
        if efetiva is None:
            # Casas CALCULADAS: nao ha forma fixa para casar com a tabela de `test_formato.py`, entao
            # o sitio precisa ou de passagem do golden, ou de caso direto nomeado abaixo.
            if (forma[0], forma[1]) in CASO_DIRETO_POR_SITIO:
                continue
            assert (forma[0], forma[2]) in por_arquivo_e_funcao, (
                f"{forma}: a contagem de casas e calculada, o golden nao passa por este sitio e nao ha "
                "caso direto nomeado em CASO_DIRETO_POR_SITIO. Sem um dos dois, o sitio nao tem rede."
            )
            continue
        if efetiva in alcancados or efetiva[2:] in COBERTURA_DIRETA:
            continue
        descobertas.append(forma)
    assert not descobertas, (
        "forma(s) de formatacao sem rede nenhuma -- nem o golden as exercita, nem ha caso unitario "
        "direto para elas:\n" + "\n".join(f"  {f}" for f in descobertas)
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
