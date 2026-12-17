"""O RECORTE do passo 6: quais corpos do fonte tem de ter todo literal de texto no catalogo.

POR QUE O UNIVERSO MORA AQUI, e nao dentro do teste que o usa. Duas provas dependem dele -- a
particao de literais (P2) e a grade de frases (F) -- e duas listas, ainda que iguais no dia em que
sao escritas, deixariam uma funcao lida por uma e nao pela outra sem nada ficar vermelho. E a licao
que esta serie ja pagou tres vezes.

E A LICAO QUE GOVERNA ESTE ARQUIVO: contagem certa sobre o conjunto errado e a forma que a lista a
mao assume depois de fechada. A versao anterior do plano provava completude so nas funcoes que a
GERACAO DOS ENTREGAVEIS executa; medido, isso deixava 190 dos literais de `negocio.py` fora das duas
provas ao mesmo tempo -- nove funcoes de conclusao que as quatro bases do golden nunca alcancam. O
universo aqui e ESTATICO e TOTAL: o `ast` le todos os corpos do recorte, tenham eles rodado ou nao.
O que executou vira numero de ALCANCE (veja `tests/test_resumo_em_pseudo_idioma.py`), nunca universo.

AS DUAS METADES DO RECORTE, e cada uma tem o seu mecanismo:

  - `negocio.py`: as funcoes de conclusao sao DERIVADAS -- sao as que chamam `_finding` --, e a lista
    escrita abaixo e comparada com a derivacao por igualdade. Funcao de conclusao nova entra sozinha
    na derivacao e reprova a lista ate alguem a escrever; nome que sumiu reprova tambem.
  - `report.py`: a lista e escrita, e o FECHO DE CHAMADAS de `build_pdf`/`build_docx` a confere --
    toda funcao do fecho tem de estar no recorte ou em `FORA_DO_RECORTE` com motivo e condicao de
    saida. Funcao nova no fecho sem classificacao reprova nomeando a funcao.

Nenhum nome aqui e aceito sem existir: a guarda de premissa confere cada um contra o modulo, igual a
de `tests/rotulos_0_22.py`. Nome que sumiu num rename reprova em vez de virar um corpo vazio que a
particao le como "zero literais, tudo certo".

DOIS NOMES DO PLANO NAO EXISTEM NO REPOSITORIO, e isto esta medido, nao suposto: o plano do passo 6
nomeia `negocio._limits` e `negocio._period_label`. Medido em 5754e46, `negocio.py` nao tem nenhum
dos dois -- os limites da leitura sao montados DENTRO de `build_business` (que ja esta no recorte) e
o rotulo de periodo e `_month`, que usa `MONTHS`. O recorte abaixo usa os nomes que existem, e a
divergencia esta no corpo da PR com o metodo ao lado.
"""

from __future__ import annotations

import ast
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "safe_analytics"

# A funcao cuja chamada DEFINE uma conclusao de negocio. A derivacao do recorte sai dela.
CONSTRUTOR_DA_CONCLUSAO = "_finding"

# ------------------------------------------------------------------------------------------------
# O RECORTE, por modulo. Funcoes e constantes de modulo, pelo nome.
# ------------------------------------------------------------------------------------------------
RECORTE: dict[str, tuple[str, ...]] = {
    "negocio.py": (
        # As doze que chamam `_finding`, CONFERIDAS contra a derivacao por igualdade.
        "_trend", "_delay", "_concentration", "_repeat", "_freight", "_losses", "_categories",
        "_correlation", "_abc", "_rfm", "_projection", "_themes",
        # O que monta os limites da leitura (o plano chamava isto de `_limits`, que nao existe).
        "build_business",
        # O rotulo de periodo (o plano chamava isto de `_period_label`, que nao existe) e a tabela
        # de meses que ele substituiu.
        "_month", "_month_texto", "_janela", "MONTHS",
        # O construtor da conclusao e as auxiliares de texto que ele usa.
        "_finding", "_large", "_money", "_forca",
        # O TEXTO DE PAINEL, que entrou na PR D do passo 7. `build_panels` cobre as duas funcoes
        # ANINHADAS nela (`indicator` e `legenda`), porque a varredura le o corpo inteiro. As
        # constantes entram porque GUARDAM chave de catalogo ou o texto congelado que a chave nomeia --
        # o mesmo motivo de `report.CHAVES_DO_CABECALHO`.
        "build_panels", "_panel", "_com_visual", "_lower", "_seasonal_projection",
        "CHAVE_DA_LEGENDA_DE_CORRELACAO", "CHAVE_DA_LEGENDA_DE_VENDEDOR", "CHAVE_DOS_PERDIDOS",
        "CHAVE_DO_ESPACO", "SELLER_CAPTION", "CORRELATION_CAPTION", "ENTITY_WORDS",
    ),
    "report.py": (
        "_credit_lines", "_summary_items", "_summary_lines", "_brief_lines", "_executive",
        "_janela_do_periodo", "_support", "small_note", "_with_unit", "_change_cell",
        # A PR D DO PASSO 7: o titulo e o rodape do tema resolvem pelo idioma quando o valor gravado e
        # o padrao. `_texto_do_tema` guarda a chave do catalogo, e o corpo dela entra na particao.
        "_texto_do_tema", "CHAVE_DO_TEMA",
        "build_pdf", "build_docx", "_save_docx",
        "indicator_head", "CHAVES_DO_CABECALHO", "DEFAULT_THEME", "EXTRAS_DA_HIGIENIZACAO",
    ),
    "rotulos_auditoria.py": (
        # O texto dos enums mora nos oito dicionarios; `ENUMS` so os agrupa. Varrer so `ENUMS`
        # mediria zero literal -- ele nao tem nenhum, so nomes.
        "ENUMS", "SITUACAO", "DECISAO", "CHECKLIST", "REPRODUCAO", "RELEVANCIA", "AVALIACAO",
        "SEVERIDADE", "FAIXA",
    ),
    "identidade.py": ("rotulo", "para_documento", "rotulo_do_codigo", "_com_aviso"),
    # O SITIO QUE ENTROU NO PASSO 7. `protect_view` escreve a nota de protecao de grupos pequenos, que
    # vai para os limites da leitura e chega ao resumo, ao relatorio e ao painel exportado. Ate
    # `81b789b` ela era f-string em portugues dentro de `sigilo.py`, e o plano do passo 6 a declarava
    # como furo da classe (iv) -- texto que o resumo imprime e que nao estava no catalogo. Agora ela e
    # `sigilo.nota`, e o corpo dela entra no recorte de (P2) junto.
    # A constante entra junto: ela GUARDA a chave de catalogo, e um recorte que leia so o corpo da
    # funcao deixaria o literal dela fora da particao -- o mesmo motivo de `CHAVES_DO_CABECALHO`.
    "sigilo.py": ("protect_view", "CHAVE_DA_NOTA"),
    # O MODULO QUE ENTROU NA PR A2. A ANALISE POR NIVEL entrega conclusao, limites e rotulo de coluna,
    # e os quatro entregaveis dela (relatorio e resumo, Word e PDF) chegam ao cliente pelo mesmo
    # `_readable -> _executive` das outras. Ate `0def2ee` todo esse texto era f-string em portugues
    # dentro de `nivel.py`, com duas constantes de prosa (`SIZE_NOTE` e `LEVEL_CAVEAT`), e o plano do
    # passo 6 o declarava como furo. Agora ele e catalogo, e o corpo entra na particao de (P2).
    #
    # A LISTA E CONFERIDA PELO FECHO, como a de `report.py`: `fecho_do_nivel` deriva de
    # `level_reading` e `level_labels` as funcoes do PROPRIO modulo que elas alcancam, e toda funcao
    # do fecho tem de estar aqui ou em `FORA_DO_RECORTE` com motivo. As quatro que NAO estao no fecho
    # (`size_note`, `within_reading`, `per_thousand_words` e `aviso_de_tamanho`) entram escritas: elas
    # sao chamadas de FORA do modulo (`service._update_level`, `report._summary_items`) e o fecho,
    # por construcao, nao as alcanca.
    #
    # AS CONSTANTES ENTRAM JUNTO porque elas GUARDAM chave de catalogo, e um recorte que leia so o
    # corpo das funcoes deixaria o literal delas fora da particao -- o mesmo motivo de
    # `report.CHAVES_DO_CABECALHO` e de `sigilo.CHAVE_DA_NOTA`.
    "nivel.py": (
        "level_reading", "level_labels", "choose_measures", "_cross_sql", "_within_pair",
        "_comma", "dentro_da_uf", "limite_de_pessoas", "por_mil", "_lit",
        "aviso_de_tamanho", "size_note", "within_reading", "per_thousand_words",
        "CHAVE_DO_AVISO_DE_TAMANHO", "CHAVE_DO_LIMITE_DE_PESSOAS", "CHAVE_DO_ESPACO",
        # A PR D DO PASSO 7: o texto de painel desta superficie virou chave de catalogo. `level_panels`
        # NAO esta no fecho de `level_reading`/`level_labels` -- ela e chamada de fora (`service`) --,
        # entao ela entra escrita, como as outras quatro; `_painel_inline_de_nivel` esta no fecho e
        # entraria por ele, e esta escrita junto para a lista dizer a superficie inteira de uma vez.
        "level_panels", "_painel_de_nivel", "_painel_inline_de_nivel",
    ),
    # O MODULO QUE ENTROU NA PR D. `indicadores.windows` monta a JANELA DA COMPARACAO ("out a dez/2026
    # contra out a dez/2025"), que `report._change_cell` imprime na coluna "Meses recentes" do resumo.
    # Ate `62c7703` ela era f-string em portugues dentro de `_label`, e o pseudo-idioma a contava na
    # classe (v).
    #
    # O QUE A TUPLA TEM, e ela e o que vale -- nao a prosa: as QUATRO funcoes que montam a janela
    # (`windows` e as tres auxiliares `_label`, `_label_mensagens` e `_mes`), a CONSTANTE CONGELADA da
    # legenda da margem (`MARGIN_CAPTION`, que e o texto GRAVADO dessa legenda) e as CINCO constantes
    # que guardam chave de catalogo. As constantes entram porque um recorte que leia so o corpo das
    # funcoes deixaria o literal delas fora da particao -- o mesmo motivo de
    # `report.CHAVES_DO_CABECALHO`.
    #
    # `MONTHS` NAO ESTA AQUI, e a ausencia e deliberada: ela SAIU do produto nesta mesma PR, por ter
    # ficado sem consumidor quando o nome do mes passou a vir de `periodo.mes.NN`. Esta frase existe
    # porque uma versao anterior deste bloco descrevia `MONTHS` como se ela estivesse na tupla E
    # afirmava que `complete_period` a lia -- duas coisas falsas de uma vez, achadas pela auditoria da
    # PR #21. Medido: `complete_period` monta o `rotulo` gravado por `negocio._month`/`_janela`, que sao
    # catalogo, desde a PR A1.
    "indicadores.py": ("windows", "_label", "_label_mensagens", "_mes", "MARGIN_CAPTION",
                       "CHAVE_DA_MARGEM", "CHAVE_DA_JANELA", "CHAVE_DO_INTERVALO", "CHAVE_DO_MES",
                       "CHAVE_DO_MES_COM_ANO"),
}


class ForaDoRecorte(NamedTuple):
    """Uma funcao do fecho que NAO entra no recorte: por que, e quando ela entra."""

    motivo: str
    saida: str


# As funcoes que `build_pdf`/`build_docx` alcancam e que NAO entram no recorte do passo 6. Cada uma
# com motivo medido e condicao de saida. Isto nao e "deixa passar": e divida com endereco.
FORA_DO_RECORTE: dict[tuple[str, str], ForaDoRecorte] = {
    ("report.py", "_chosen_focus"): ForaDoRecorte(
        "le `focos_escolhidos` e nao monta texto nenhum; o texto do foco vem de `insights.py`, que "
        "esta fora do recorte. Medido: o ramo que imprime foco so roda com `resumo=False`.",
        "passo 8, junto com a superficie do relatorio completo"),
    ("report.py", "_investigations"): ForaDoRecorte(
        "monta a lista de aprofundamentos a partir de texto GRAVADO (`perguntas[].resposta`), que o "
        "plano declara fora do recorte por precisar de decisao do dono sobre regenerar ou gravar o "
        "par (chave, args). So roda com `resumo=False`.",
        "passo 8, com a decisao do dono sobre o texto gravado do relatorio completo"),
    ("report.py", "_notes"): ForaDoRecorte(
        "as justificativas do analista sao texto AUTORAL dele, e `NOTE_NAMES` e vocabulario do "
        "relatorio completo. So roda com `resumo=False`.",
        "passo 8; o texto do analista nunca entra no catalogo"),
    ("report.py", "_quality_rows"): ForaDoRecorte(
        "a tabela de qualidade por coluna e secao do relatorio COMPLETO, e o texto dela sai dos "
        "codigos de problema do perfil (`profiler.py`), fora do recorte. So roda com `resumo=False`.",
        "passo 8, junto com a superficie do relatorio completo"),
    ("report.py", "_evidence_line"): ForaDoRecorte(
        "a linha de evidencia de um aprofundamento. So roda com `resumo=False`.",
        "passo 8, junto com a superficie do relatorio completo"),
    ("report.py", "_sheet_lines"): ForaDoRecorte(
        "a ficha tecnica de um aprofundamento, montada de texto gravado em `ficha.py`. So roda com "
        "`resumo=False`.",
        "passo 8, junto com a superficie do relatorio completo"),
    ("report.py", "_indicator_rows"): ForaDoRecorte(
        "monta as linhas da tabela de indicadores e nao escreve texto proprio: o cabecalho e "
        "`indicator_head` (no recorte), o titulo e a legenda sao TEXTO DE PAINEL GRAVADO (declarado "
        "fora, veja `tests/test_resumo_em_pseudo_idioma.py`) e as celulas saem de `_value_cell`, "
        "`_change_cell` e `_target_cell`.",
        "passo 8 ou 9, com a superficie de painel"),
    ("report.py", "_value_cell"): ForaDoRecorte(
        "a celula de valor e numero mais unidade: o numero vem de `formato` e a unidade e o "
        "`prefixo`/`sufixo` GRAVADO do painel. Medido: ela nao tem literal de texto nenhum alem do "
        "separador da margem.",
        "passo 8 ou 9, com a superficie de painel"),
    ("report.py", "_target_cell"): ForaDoRecorte(
        "a celula de meta imprime o texto de `acompanhamento.target_status`/`target_text`, que sao "
        "de outro modulo, fora do recorte. Medido nas quatro bases do golden: nenhuma tem meta, "
        "entao a celula sai `-` e o texto de meta nao chega a entregavel nenhum do golden.",
        "passo 8, junto com o modulo de acompanhamento"),
    ("report.py", "small_groups"): ForaDoRecorte(
        "conta grupos pequenos e devolve numero; quem escreve o texto e `small_note`, no recorte.",
        "nao sai: nao tem texto"),
    ("report.py", "_fmt"): ForaDoRecorte(
        "formata um valor de celula. Os dois literais dele (`Sim`/`Não` de booleano e o `-` de "
        "ausente) sao vocabulario de CELULA DE TABELA do relatorio completo, e o `-` nem letra tem. "
        "Medido: nenhum booleano chega a celula no resumo das quatro bases.",
        "passo 8, junto com a superficie do relatorio completo"),
    ("report.py", "_compact"): ForaDoRecorte(
        "notacao compacta de numero, sem texto: so digitos e separador.", "nao sai: nao tem texto"),
    ("report.py", "_rgb"): ForaDoRecorte(
        "converte uma cor em hexadecimal para o formato do python-docx. Medido: nenhum literal de "
        "texto dentro dela -- so aritmetica sobre a string da cor.",
        "nao sai: cor nao e texto para leitor nenhum"),
    ("report.py", "_chart"): ForaDoRecorte(
        "desenha o grafico. O texto de eixo e de rotulo e DESENHADO DENTRO DO PNG pelo matplotlib e "
        "nao e alcancavel por extrator de texto nenhum -- esta declarado assim no golden desde o "
        "passo 5.",
        "passo de grafico: precisa de outro instrumento que nao extrator de texto"),
    ("report.py", "_special"): ForaDoRecorte(
        "idem `_chart`, para os dez tipos especiais de grafico (dispersao, calor, caixa, pareto, "
        "cascata, degrau, referencia, mosaico, mapa e funil). Todo o texto deles e desenhado dentro "
        "do PNG.",
                                             "passo de grafico"),
    ("report.py", "_lines"): ForaDoRecorte(
        "idem `_chart`, para o grafico de linhas, inclusive o da projecao. O nome de cada serie e "
        "desenhado dentro do PNG pelo matplotlib.",
                                           "passo de grafico"),
    ("report.py", "_map"): ForaDoRecorte(
        "idem `_chart`, para o mapa por municipio ou por estado. O rotulo de cada area e desenhado "
        "dentro do PNG, e a malha vem de `mapas.py`, fora do recorte.",
        "passo de grafico"),
    ("report.py", "_png"): ForaDoRecorte(
        "grava a figura do matplotlib em PNG e fecha a figura. Medido: nenhum literal de texto "
        "dentro dela -- so o nome do formato, que e tecnico por regra.",
        "nao sai: nao tem texto para leitor nenhum"),
    ("report.py", "_clean_axis"): ForaDoRecorte(
        "tira moldura e grade do eixo do grafico. Os literais dela sao nome de lado de eixo e de "
        "estilo de linha, tecnicos por regra, e nada que ela escreva e texto para o leitor.",
        "passo de grafico"),
    ("report.py", "_category_ticks"): ForaDoRecorte(
        "escreve as marcas de categoria no eixo do grafico, e o texto delas e DESENHADO dentro do PNG "
        "pelo matplotlib: nenhum extrator de texto o alcanca, e isso esta declarado assim no golden "
        "desde o passo 5.",
        "passo de grafico: precisa de outro instrumento que nao extrator de texto"),
    ("report.py", "_short"): ForaDoRecorte(
        "corta o rotulo de categoria para caber no eixo. O rotulo e DADO do cliente (nome de "
        "categoria) e o corte acontece dentro do PNG, fora do alcance de extrator de texto.",
        "passo de grafico"),
    ("report.py", "_squarify"): ForaDoRecorte(
        "calcula a posicao dos retangulos do mosaico. E geometria: medido, nenhum literal de texto "
        "dentro dela.",
                                              "nao sai: nao tem texto"),
    ("report.py", "waterfall_floor"): ForaDoRecorte(
        "calcula onde a base do grafico de cascata comeca. E aritmetica: medido, nenhum literal de "
        "texto dentro dela.",
                                                    "nao sai: nao tem texto"),
}


# ------------------------------------------------------------------------------------------------
# A LEITURA. `ast` sobre o fonte, nada de import.
# ------------------------------------------------------------------------------------------------

def _arvore(modulo: str) -> ast.Module:
    return ast.parse((PACOTE / modulo).read_text(encoding="utf-8"), filename=modulo)


def nos_de_topo(modulo: str) -> dict[str, ast.AST]:
    """Os nos de topo do modulo, por nome: funcao, classe ou atribuicao de constante."""
    achados: dict[str, ast.AST] = {}
    for no in _arvore(modulo).body:
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            achados[no.name] = no
        elif isinstance(no, ast.Assign):
            for alvo in no.targets:
                if isinstance(alvo, ast.Name):
                    achados[alvo.id] = no
        elif isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name):
            achados[no.target.id] = no
    return achados


def nomes_que_faltam() -> list[str]:
    """A GUARDA DE PREMISSA: todo nome do recorte tem de existir no modulo dele."""
    faltando: list[str] = []
    for modulo, nomes in RECORTE.items():
        existem = nos_de_topo(modulo)
        faltando += [f"{modulo}:{nome}" for nome in nomes if nome not in existem]
    return sorted(faltando)


@lru_cache(maxsize=1)
def _conclusoes_derivadas() -> tuple[tuple[str, int], ...]:
    """Os pares (funcao, quantas chamadas a `_finding`), em cache. Veja `funcoes_de_conclusao`."""
    achadas: dict[str, int] = {}
    for no in ast.walk(_arvore("negocio.py")):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        quantas = sum(1 for filho in ast.walk(no)
                      if isinstance(filho, ast.Call) and isinstance(filho.func, ast.Name)
                      and filho.func.id == CONSTRUTOR_DA_CONCLUSAO)
        if quantas:
            achadas[no.name] = quantas
    return tuple(sorted(achadas.items()))


def funcoes_de_conclusao() -> dict[str, int]:
    """DERIVADO: as funcoes de `negocio.py` que chamam `_finding`, com quantas chamadas cada uma.

    E esta derivacao, e nao a lista escrita, que define o recorte das conclusoes. A lista existe para
    ser legivel e e conferida CONTRA isto, nos dois sentidos.
    """
    return dict(_conclusoes_derivadas())


@lru_cache(maxsize=1)
def _ids_derivados() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Para cada funcao de conclusao, os `id` que ela grava -- o PRIMEIRO argumento de `_finding`.

    DERIVADO, e nao escrito: e este mapa que liga "a funcao `_delay`" a "as conclusoes `atraso_nota` e
    `regiao_atraso`" que aparecem no documento, e escrever o mapa a mao seria mais uma lista a
    envelhecer. Com ele, o ALCANCE de (P1) pode ser medido pelo que CHEGOU AO ARTEFATO, e nao pelo
    que foi chamado: `build_business` chama as doze regras dentro de `try`, entao as doze SEMPRE
    executam -- nove delas so para devolver `None`. Medir chamada chamaria isso de alcance total.
    """
    achados: dict[str, list[str]] = {}
    for no in ast.walk(_arvore("negocio.py")):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        ids = []
        for filho in ast.walk(no):
            if isinstance(filho, ast.Call) and isinstance(filho.func, ast.Name) \
                    and filho.func.id == CONSTRUTOR_DA_CONCLUSAO and filho.args \
                    and isinstance(filho.args[0], ast.Constant):
                ids.append(filho.args[0].value)
        if ids:
            achados[no.name] = sorted(set(ids))
    return tuple((nome, tuple(ids)) for nome, ids in sorted(achados.items()))


def ids_de_conclusao() -> dict[str, tuple[str, ...]]:
    """O mapa funcao -> ids de conclusao, derivado por `ast`. Veja `_ids_derivados`."""
    return dict(_ids_derivados())


@lru_cache(maxsize=None)
def fecho(modulo: str, raizes: tuple[str, ...]) -> frozenset[str]:
    """DERIVADO: o fecho de chamadas das `raizes` dentro do PROPRIO `modulo`.

    So funcoes do PROPRIO modulo: a prova de que a lista escrita nao envelheceu e sobre aquele
    arquivo, e chamada para outro modulo ja e, por construcao, fora do recorte deste passo (e esta
    declarada em `FORA_DO_RECORTE` quando chega a texto).

    UMA FUNCAO E NAO DUAS, desde a PR A2: `nivel.py` ganhou o mesmo mecanismo de `report.py`, e duas
    copias do mesmo fecho -- ainda que iguais no dia em que sao escritas -- deixariam uma delas
    envelhecer sem nada ficar vermelho. E a licao que esta serie ja pagou tres vezes.
    """
    definidas = {nome: no for nome, no in nos_de_topo(modulo).items()
                 if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))}
    vistos: set[str] = set()
    pilha = list(raizes)
    while pilha:
        atual = pilha.pop()
        if atual in vistos or atual not in definidas:
            continue
        vistos.add(atual)
        for filho in ast.walk(definidas[atual]):
            if isinstance(filho, ast.Call):
                nome = filho.func.id if isinstance(filho.func, ast.Name) else getattr(filho.func, "attr", "")
                if nome in definidas:
                    pilha.append(nome)
    return frozenset(vistos)


def fecho_do_relatorio() -> frozenset[str]:
    """O fecho de `build_pdf`/`build_docx` dentro de `report.py`."""
    return fecho("report.py", ("build_pdf", "build_docx"))


def fecho_do_nivel() -> frozenset[str]:
    """O fecho de `level_reading`/`level_labels` dentro de `nivel.py`.

    As duas raizes sao os pontos de entrada da ANALISE POR NIVEL que escrevem texto para o leitor:
    `level_reading` monta as conclusoes e `level_labels` os rotulos de coluna. `level_panels` NAO e
    raiz de proposito -- o titulo e a legenda de painel sao TEXTO DE PAINEL GRAVADO, classe (v) do
    pseudo-idioma, declarada fora do recorte ate a PR que migrar aquela superficie.
    """
    return fecho("nivel.py", ("level_reading", "level_labels"))


class Literal(NamedTuple):
    """Um literal de texto de dentro do recorte, com o papel que a ESTRUTURA do fonte lhe da.

    `estrutural` nao e classificacao de conteudo: ele diz o que ENVOLVE o literal -- se ele e
    argumento de um construtor de estilo, nome de fonte ou chave de folha de estilo. Essa parte da
    particao nao pode sair de regra sobre o texto ("Helvetica" e uma palavra como outra qualquer);
    ela sai de ONDE o literal esta.
    """

    modulo: str
    dono: str
    linha: int
    texto: str
    estrutural: str


ESTILO = "estilo"

# Os construtores e atributos que fazem de um literal NOME DE ESTILO, DE FONTE OU DE COR. Isto e API
# de terceiro (reportlab e python-docx), e nao lista de sitio do produto: ela so muda quando a
# biblioteca muda, e nunca quando alguem acrescenta uma frase ao relatorio.
#
# O VALOR E O PRIMEIRO ARGUMENTO POSICIONAL QUE CONTA como estilo. `stringWidth("Safe ",
# "Helvetica-Bold", 20)` MEDE um texto numa fonte: o argumento 0 e o TEXTO (nome do produto, que esta
# declarado a parte) e o 1 e a fonte. Marcar os dois faria o nome do produto passar por "nome de
# fonte" -- classificacao certa pelo motivo errado e o mesmo que classificacao errada.
CHAMADAS_DE_ESTILO = {
    "ParagraphStyle": 0, "TableStyle": 0, "HexColor": 0, "getSampleStyleSheet": 0,
    "setFont": 0, "stringWidth": 1,
}
ATRIBUTOS_DE_ESTILO = {"name", "style"}


def _ids_de_estilo(raiz: ast.AST) -> set[int]:
    """Os literais que a ESTRUTURA diz serem nome de estilo, de fonte ou de cor."""
    marcados: set[int] = set()

    def visitar(atual, dentro: bool) -> None:
        agora = dentro
        if isinstance(atual, ast.Call):
            nome = atual.func.id if isinstance(atual.func, ast.Name) else getattr(atual.func, "attr", "")
            if nome in CHAMADAS_DE_ESTILO:
                desde = CHAMADAS_DE_ESTILO[nome]
                for posicao, argumento in enumerate(atual.args):
                    if posicao >= desde:
                        visitar(argumento, True)
                for palavra in atual.keywords:
                    visitar(palavra, True)
                for posicao, argumento in enumerate(atual.args):
                    if posicao < desde:
                        visitar(argumento, agora)
                visitar(atual.func, agora)
                return
        if isinstance(atual, ast.Subscript) and isinstance(atual.value, ast.Attribute) \
                and atual.value.attr == "styles":
            agora = True
        if isinstance(atual, ast.Assign):
            agora = agora or any(isinstance(alvo, ast.Attribute) and alvo.attr in ATRIBUTOS_DE_ESTILO
                                 for alvo in atual.targets)
        if isinstance(atual, ast.keyword) and atual.arg == "style":
            agora = True
        if agora and isinstance(atual, ast.Constant) and isinstance(atual.value, str):
            marcados.add(id(atual))
        for filho in ast.iter_child_nodes(atual):
            visitar(filho, agora)

    visitar(raiz, False)
    return marcados


def _linhas_de_docstring(no: ast.AST) -> set[int]:
    ocupadas: set[int] = set()
    for sub in ast.walk(no):
        corpo = getattr(sub, "body", None)
        if isinstance(sub, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and corpo \
                and isinstance(corpo[0], ast.Expr) and isinstance(corpo[0].value, ast.Constant) \
                and isinstance(corpo[0].value.value, str):
            ocupadas.add(id(corpo[0].value))
    return ocupadas


@lru_cache(maxsize=1)
def literais_do_recorte() -> tuple[Literal, ...]:
    """Todo literal de texto (com ao menos uma letra) de dentro do recorte, f-string incluida.

    UMA PASSADA POR MODULO, de proposito: o papel estrutural e os literais saem da MESMA arvore. A
    primeira versao disto parseava duas vezes e casava os nos por `id()`, e `id()` de duas arvores
    diferentes nunca bate -- o papel estrutural nao chegava a literal nenhum, e a particao reprovava
    trinta nomes de estilo como se fossem prosa. Guarda que grita no legitimo acaba desligada.

    Docstring sai antes: sem isso, escrever a documentacao desta propria PR mudaria as contagens, e
    contagem que muda com comentario e contagem que ninguem mantem.
    """
    achados: list[Literal] = []
    for modulo, nomes in RECORTE.items():
        arvore = _arvore(modulo)
        estilos = _ids_de_estilo(arvore)
        de_topo: dict[str, ast.AST] = {}
        for no in arvore.body:
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                de_topo[no.name] = no
            elif isinstance(no, ast.Assign):
                for alvo in no.targets:
                    if isinstance(alvo, ast.Name):
                        de_topo[alvo.id] = no
            elif isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name):
                de_topo[no.target.id] = no
        for nome in nomes:
            no = de_topo.get(nome)
            if no is None:
                continue
            pular = _linhas_de_docstring(no)
            for sub in ast.walk(no):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and id(sub) not in pular \
                        and any(ch.isalpha() for ch in sub.value):
                    achados.append(Literal(modulo, nome, sub.lineno, sub.value,
                                           ESTILO if id(sub) in estilos else ""))
    return tuple(achados)


@lru_cache(maxsize=1)
def chaves_referenciadas() -> frozenset[str]:
    """Toda chave de catalogo que o PACOTE referencia, lida por `ast`.

    Primeiro argumento de `t(...)`, de `mensagens.t(...)`, de `mensagens.especificacao(...)` e do
    atalho `_m(...)`; mais os argumentos nomeados `separador`/`ultima` de `mensagens.juncao(...)`;
    mais a forma por `f"..."` com prefixo constante (`f"periodo.mes.{nn}"`), que vira um prefixo e e
    expandida pelo chamador.
    """
    chamadas = {"t", "_m", "especificacao", "renderizar"}
    achadas: set[str] = set()
    for caminho in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            if nome == "juncao":
                for palavra in no.keywords:
                    if palavra.arg in ("separador", "ultima") and isinstance(palavra.value, ast.Constant):
                        achadas.add(palavra.value.value)
                continue
            if nome not in chamadas or not no.args:
                continue
            # O ternario conta pelos DOIS ramos: `_m("a" if x else "b")` cita duas chaves, e ler so
            # uma delas deixaria a outra sem prova de existencia -- ela estouraria no documento.
            for primeiro in ([no.args[0].body, no.args[0].orelse]
                             if isinstance(no.args[0], ast.IfExp) else [no.args[0]]):
                if isinstance(primeiro, ast.Constant) and isinstance(primeiro.value, str):
                    achadas.add(primeiro.value)
                elif isinstance(primeiro, ast.JoinedStr):
                    # `f"periodo.mes.{text[5:7]}"`: o prefixo e o PRIMEIRO pedaco constante, ate o
                    # primeiro buraco. Juntar todos os pedacos daria `enum..` para
                    # `f"enum.{enum}.{codigo}"` -- um prefixo que nao casa com chave nenhuma, e que
                    # faria a prova de existencia reprovar por um defeito dela mesma.
                    primeiro_pedaco = primeiro.values[0] if primeiro.values else None
                    if isinstance(primeiro_pedaco, ast.Constant) and isinstance(primeiro_pedaco.value, str):
                        achadas.add(primeiro_pedaco.value + "*")
    return frozenset(achadas)


@lru_cache(maxsize=1)
def chaves_citadas() -> frozenset[str]:
    """TODO literal de texto do pacote, para a prova de que nenhuma chave do catalogo e peso morto.

    `report.CHAVES_DO_CABECALHO` e `report.EXTRAS_DA_HIGIENIZACAO` guardam chaves em TABELA em vez de
    passa-las direto na chamada, e `CHAVE_DA_ATUALIZACAO` as guarda em constante solta. Ler so o
    primeiro argumento das chamadas deixaria essas dezessete chaves parecendo orfas.

    Isto serve so para o sentido "chave sem consumidor": o outro sentido (chave citada que nao existe)
    continua saindo de `chaves_referenciadas`, que le CHAMADA -- um conjunto estreito, onde um literal
    qualquer do pacote nao entra por acidente.
    """
    achadas: set[str] = set()
    for caminho in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Constant) and isinstance(no.value, str):
                achadas.add(no.value)
    return frozenset(achadas)
