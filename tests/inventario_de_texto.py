"""O INVENTARIO DE TEXTO: a particao TOTAL dos literais do produto e da tela, por gaveta.

POR QUE ESTE ARQUIVO EXISTE, e por que ele vem antes de qualquer traducao. `tests/recorte_do_resumo.py`
prova que todo literal de UM RECORTE (sete modulos, 97 nomes) esta no catalogo. Isso respondeu o passo
6 e nao responde a pergunta do pos-7, que e outra: *o produto inteiro* tem quanto texto, e onde ele
esta. Sem essa medida, cada PR de superficie teria de descobrir o proprio universo, e duas delas
chegariam a numeros diferentes para a mesma coisa.

E A LICAO QUE GOVERNA ESTE ARQUIVO E A MESMA DO RECORTE, agravada pela escala: contagem certa sobre o
conjunto errado e a forma que a lista a mao assume depois de fechada. "Lista a mao apresentada como
enumeracao completa" e a classe de defeito mais repetida desta serie. Entao aqui NAO EXISTE lista de
modulo nem lista de arquivo de tela:

  - o universo do produto e `rglob("*.py")` sobre o pacote -- o que estiver no disco entra;
  - o universo da tela e o conteudo da pasta de fontes da interface -- idem;
  - arquivo sem parser (folha de estilo) entra em `SEM_PARSER` com motivo e com quem o cobre, e a
    particao entre "tem parser" e "declarado sem parser" e TOTAL e conferida por igualdade.

Arquivo novo em qualquer um dos dois lados cai fora das duas metades e REPROVA NOMEANDO O ARQUIVO.
Isso e o que a frase "a varredura alcanca o que diz alcancar" significa aqui, e e por isso que ela e
teste e nao prosa: veja `test_o_universo_do_produto_e_derivado_do_disco` e
`test_todo_arquivo_da_tela_tem_parser_ou_esta_declarado_sem_um`.

AS GAVETAS, e o que cada uma afirma:

  CATALOGO -- o literal E uma chave do `pt-BR.json` (ou e citado como chave por algum sitio), ou
     COINCIDE com um valor dele. O nome diz "ou coincidencia" porque a gaveta tambem aceita
     coincidencia: e a mesma qualificacao que `test_catalogo_do_resumo.VALOR` carrega, pelo mesmo
     motivo medido la.
  AUTORAL -- o literal e o NOME DO CAMPO por onde entra texto do analista (titulo editado, nota,
     justificativa, nome da analise). Texto do analista nunca vai para o catalogo, em idioma nenhum:
     ele e dele. A gaveta e declarada POR NOME DE CAMPO, e cada nome e conferido contra o produto.
  DADO -- o literal e DADO DE REFERENCIA que o programa carrega (nome de unidade federativa, tabela
     de transliteracao). Dado nao se traduz. A gaveta e declarada POR SITIO (arquivo e dono), nunca
     por regra sobre o texto -- "minas gerais" e uma frase como outra qualquer.
  TECNICO -- o literal nao e texto para leitor nenhum, POR FORMA: identificador, fragmento de SQL,
     nome de estilo, marcacao, caixa alta, padrao de data, expressao regular, caminho, nome
     hifenizado, atributo tecnico da tela, especificador de import. Cada forma tem regra PROPRIA e
     CONTAGEM PROPRIA pinada por igualdade -- veja `FORMAS_TECNICAS` e
     `test_cada_forma_tecnica_tem_regra_contagem_e_uso_proprios`. O motivo de a contagem ser por
     forma, e nao do total: a gaveta tecnica e a que tem vocacao para virar o deposito do que
     incomoda, e uma gaveta tecnica sem contagem por forma fecha a particao sem medir nada.
  FORA -- texto de leitor que AINDA esta em portugues no fonte, declarado na superficie que vai
     migra-lo, com contagem exata, motivo e passo de saida. Um arquivo de pinos POR SUPERFICIE
     (`pinos_*.py`), para duas PRs de superficies diferentes nao editarem o mesmo pino.

Literal que nao cai em gaveta nenhuma REPROVA nomeando arquivo, linha e texto.

O QUE ESTE ARQUIVO NAO AFIRMA, dito aqui para ninguem procurar no lugar errado: ele le o FONTE. Que o
texto do catalogo CHEGUE ao artefato e outra prova, e ela e o pseudo-idioma -- veja
`tests/pseudo_idioma.py`. Fonte sem artefato passa verde com o artefato errado; artefato sem fonte nao
ve o literal que nunca foi executado. As duas juntas e que fecham.
"""

from __future__ import annotations

import ast
import importlib
import json
import re
import shutil
import subprocess
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "safe_analytics"
TELA = RAIZ / "frontend" / "src"
PASTA_DOS_PINOS = Path(__file__).resolve().parent
EXTRATOR_DA_TELA = PASTA_DOS_PINOS / "inventario_da_tela.cjs"
PARSER_DA_TELA = RAIZ / "frontend" / "node_modules" / "@babel" / "parser"


# ================================================================================================
# O UNIVERSO, derivado do disco
# ================================================================================================

# As extensoes que TEM parser neste inventario, e qual. Extensao que aparecer na pasta da tela sem
# estar aqui nem em `SEM_PARSER` reprova: a particao e sobre o que esta no disco.
PARSER_POR_EXTENSAO = {".py": "ast", ".js": "babel", ".jsx": "babel"}


class SemParser(NamedTuple):
    """Um arquivo da tela que este inventario NAO parseia: por que, e quem o cobre no lugar."""

    motivo: str
    coberto_por: str


SEM_PARSER: dict[str, SemParser] = {
    "styles.css": SemParser(
        "folha de estilo. Todo literal dela e nome de classe, de propriedade ou de valor de CSS, que "
        "e a mesma gaveta TECNICA que o atributo `className` do JSX ocupa do outro lado -- e nenhum "
        "texto de leitor sai dela: CSS nao escreve frase, escreve aparencia. Parsear CSS para "
        "classificar nome de classe como tecnico seria pagar um parser inteiro para encher uma "
        "gaveta que ja esta medida pelo lado do JSX.",
        "o pino de `pinos_tela.py` sobre os arquivos de JSX que REFERENCIAM essas classes, e "
        "`frontend/prova/oraculo_da_tela.mjs`, que confere a tela renderizada"),
}


@lru_cache(maxsize=1)
def modulos_do_produto() -> tuple[str, ...]:
    """Os modulos do pacote, DERIVADOS do disco. Nenhuma lista: o que estiver la entra."""
    return tuple(sorted(p.relative_to(PACOTE).as_posix() for p in PACOTE.rglob("*.py")))


@lru_cache(maxsize=1)
def arquivos_da_tela() -> tuple[str, ...]:
    """Os arquivos de fonte da interface, DERIVADOS do disco. Idem.

    `rglob` E NAO `iterdir`, e a escolha e conserto de um furo do proprio instrumento: com `iterdir` a
    varredura veria so o primeiro nivel, e uma pasta nova dentro dos fontes da tela levaria todo o
    texto dela para fora do universo EM SILENCIO -- que e precisamente a forma de "contagem certa
    sobre o conjunto errado" que este arquivo existe para nao repetir.
    """
    return tuple(sorted(p.relative_to(TELA).as_posix() for p in TELA.rglob("*") if p.is_file()))


@lru_cache(maxsize=1)
def arquivos_da_tela_com_parser() -> tuple[str, ...]:
    """Os da tela que este inventario parseia: extensao conhecida e nao declarado sem parser."""
    return tuple(nome for nome in arquivos_da_tela()
                 if Path(nome).suffix in PARSER_POR_EXTENSAO and nome not in SEM_PARSER)


def arquivos_do_universo() -> tuple[str, ...]:
    """Os dois lados num conjunto so. Os nomes nao colidem: as extensoes sao disjuntas."""
    return modulos_do_produto() + arquivos_da_tela_com_parser()


# ================================================================================================
# A EXTRACAO
# ================================================================================================

class Literal(NamedTuple):
    """Um literal de texto com letra, e o papel que a ESTRUTURA do fonte lhe da.

    `estrutural` NAO e classificacao de conteudo: ele diz o que ENVOLVE o literal -- construtor de
    estilo, atributo de JSX, especificador de import. Essa parte da particao nao pode sair de regra
    sobre o texto ("Helvetica" e uma palavra como outra qualquer); ela sai de ONDE o literal esta.
    """

    arquivo: str
    dono: str
    linha: int
    texto: str
    estrutural: str


ESTILO_ESTRUTURAL = "estilo"
IMPORT_ESTRUTURAL = "import"


# Os construtores e atributos que fazem de um literal NOME DE ESTILO, DE FONTE OU DE COR, no Python.
# E API de terceiro (reportlab, python-docx, matplotlib), e nao lista de sitio do produto: ela so muda
# quando a biblioteca muda, e nunca quando alguem acrescenta uma frase ao relatorio.
#
# O VALOR E O PRIMEIRO ARGUMENTO POSICIONAL QUE CONTA. `stringWidth("Safe ", "Helvetica-Bold", 20)`
# MEDE um texto numa fonte: o argumento 0 e o TEXTO (nome do produto) e o 1 e a fonte. Marcar os dois
# faria o nome do produto passar por nome de fonte -- classificacao certa pelo motivo errado e o mesmo
# que classificacao errada. Este mapa e uma EXTENSAO do de `recorte_do_resumo.CHAMADAS_DE_ESTILO`
# para o pacote inteiro, e `test_a_regra_de_estilo_estende_a_do_recorte` confere que ele a contem.
CHAMADAS_DE_ESTILO = {
    "ParagraphStyle": 0, "TableStyle": 0, "HexColor": 0, "getSampleStyleSheet": 0,
    "setFont": 0, "stringWidth": 1,
    # O que o recorte do passo 6 nao precisava, e o pacote inteiro precisa.
    "add_style": 0, "use": 0, "RGBColor": 0, "get_cmap": 0,
}
ATRIBUTOS_DE_ESTILO = {"name", "style", "font_name", "fontName", "color", "cmap", "colormap"}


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
                and atual.value.attr in ("styles", "rcParams"):
            agora = True
        if isinstance(atual, ast.Assign):
            agora = agora or any(
                isinstance(alvo, ast.Attribute) and alvo.attr in ATRIBUTOS_DE_ESTILO
                for alvo in atual.targets)
        if isinstance(atual, ast.keyword) and atual.arg in ATRIBUTOS_DE_ESTILO:
            agora = True
        if agora and isinstance(atual, ast.Constant) and isinstance(atual.value, str):
            marcados.add(id(atual))
        for filho in ast.iter_child_nodes(atual):
            visitar(filho, agora)

    visitar(raiz, False)
    return marcados


def _ids_de_import(raiz: ast.AST) -> set[int]:
    """O literal de `import_module("x")` e companhia. Especificador de modulo, nao texto."""
    marcados: set[int] = set()
    for no in ast.walk(raiz):
        if isinstance(no, ast.Call):
            nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            if nome in ("import_module", "find_spec", "__import__") and no.args \
                    and isinstance(no.args[0], ast.Constant):
                marcados.add(id(no.args[0]))
    return marcados


def _ids_de_docstring(raiz: ast.AST) -> set[int]:
    """As docstrings, que saem antes de tudo.

    Sem isso, escrever a documentacao desta propria PR mudaria as contagens, e contagem que muda com
    comentario e contagem que ninguem mantem.
    """
    ocupadas: set[int] = set()
    for sub in ast.walk(raiz):
        corpo = getattr(sub, "body", None)
        if isinstance(sub, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                and corpo and isinstance(corpo[0], ast.Expr) \
                and isinstance(corpo[0].value, ast.Constant) \
                and isinstance(corpo[0].value.value, str):
            ocupadas.add(id(corpo[0].value))
    return ocupadas


def tem_letra(texto: str) -> bool:
    """O criterio de entrada no universo, escrito UMA vez e usado dos dois lados."""
    return any(ch.isalpha() for ch in texto)


@lru_cache(maxsize=1)
def literais_do_produto() -> tuple[Literal, ...]:
    """Todo literal com letra de TODO modulo do pacote, f-string incluida, docstring fora.

    UMA PASSADA POR MODULO, de proposito: o papel estrutural e os literais saem da MESMA arvore.
    `recorte_do_resumo` ja pagou essa licao -- duas arvores casadas por `id()` nunca batem, e o papel
    estrutural nao chega a literal nenhum.

    O ESPECIFICADOR DE `import x` NAO ENTRA, e a ausencia e deliberada: ele e nome na arvore e nao
    `Constant`, entao nao e literal de string e nao precisa de gaveta. Dito aqui para a contagem nao
    parecer incompleta a quem for conferir.
    """
    achados: list[Literal] = []
    for modulo in modulos_do_produto():
        caminho = PACOTE / modulo
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=modulo)
        estilos = _ids_de_estilo(arvore)
        imports = _ids_de_import(arvore)
        pular = _ids_de_docstring(arvore)
        donos: list[tuple[ast.AST, str]] = []
        for no in arvore.body:
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                donos.append((no, no.name))
            elif isinstance(no, ast.Assign):
                nomes = [a.id for a in no.targets if isinstance(a, ast.Name)]
                donos.append((no, nomes[0] if nomes else "<modulo>"))
            elif isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name):
                donos.append((no, no.target.id))
            else:
                donos.append((no, "<modulo>"))
        for no, dono in donos:
            for sub in ast.walk(no):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str) \
                        and id(sub) not in pular and tem_letra(sub.value):
                    papel = (ESTILO_ESTRUTURAL if id(sub) in estilos
                             else IMPORT_ESTRUTURAL if id(sub) in imports else "")
                    achados.append(Literal(modulo, dono, sub.lineno, sub.value, papel))
    return tuple(achados)


def tela_parseavel() -> str:
    """Vazio quando da para parsear a tela; o motivo, quando nao da.

    Os dois pre-requisitos sao de AMBIENTE, nao do produto: `node` no caminho e o `@babel/parser` em
    `frontend/node_modules`. No CI os dois existem (o job instala o Node e roda `npm ci`), e por isso
    o caso nao pula la -- a trava do CI reprova qualquer pulado.
    """
    if shutil.which("node") is None:
        return "node indisponivel"
    if not PARSER_DA_TELA.exists():
        return "o parser de JavaScript nao esta em frontend/node_modules (rode `npm ci`)"
    return ""


@lru_cache(maxsize=1)
def literais_da_tela() -> tuple[Literal, ...]:
    """Todo literal com letra dos fontes da interface, pelo parser que COMPILA a tela.

    String, texto entre tags e pedaco de crase. O contexto estrutural vem do extrator e chega aqui no
    mesmo vocabulario do lado Python.
    """
    impedimento = tela_parseavel()
    if impedimento:
        raise RuntimeError(f"a tela nao pode ser parseada: {impedimento}")
    comando = ["node", str(EXTRATOR_DA_TELA), PARSER_DA_TELA.as_posix()]
    comando += [(TELA / nome).as_posix() for nome in arquivos_da_tela_com_parser()]
    bruto = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", check=True)
    achados: list[Literal] = []
    for nome, linha, texto, contexto, dono in json.loads(bruto.stdout):
        achados.append(Literal(nome, dono or "<modulo>", linha, texto, contexto))
    return tuple(achados)


def literais_do_universo() -> tuple[Literal, ...]:
    """Os dois lados juntos. Precisa de `node`: veja `tela_parseavel`."""
    return literais_do_produto() + literais_da_tela()


# ================================================================================================
# AS GAVETAS
# ================================================================================================

CATALOGO = "catalogo (chave, valor ou coincidencia)"
AUTORAL = "autoral (campo do analista)"
DADO = "dado de referencia"
TECNICO = "tecnico por forma"
FORA = "fora, com saida escrita"

GAVETAS = (CATALOGO, AUTORAL, DADO, TECNICO, FORA)

# ------------------------------------------------------------------------------------------------
# AUTORAL, por NOME DE CAMPO. Texto do analista nunca entra no catalogo, em idioma nenhum.
#
# O que esta aqui sao os nomes dos CAMPOS por onde esse texto entra e sai, e nao o texto -- o texto do
# analista nem fonte tem, ele chega em tempo de execucao. A gaveta existe para que o literal que
# NOMEIA o campo nao seja classificado como identificador generico: assim, quem renomear o campo de
# texto editavel passa por aqui e le por que ele nao e traduzivel.
# ------------------------------------------------------------------------------------------------
CAMPOS_AUTORAIS: dict[str, str] = {
    "textos": "o mapa de textos EDITADOS pelo analista por cima do que o produto escreveu. E a porta "
              "de entrada do texto dele, e o que esta aqui ganha precedencia sobre o catalogo em "
              "qualquer idioma.",
    "justificativas": "as justificativas que o analista escreve para as decisoes dele.",
    "nota": "a nota do analista sobre um achado.",
    "titulo": "o titulo que o analista pode editar num painel ou no tema do documento. Gravado sem "
              "irmao `{chave, args}` ele sai como esta -- a porta de tras do precedente de desenho.",
    "analista": "o nome do analista, como ele o escreveu.",
    "empresa": "o nome da empresa do cliente, como ele o escreveu.",
    "parecer": "o parecer que o revisor escreve no dossie.",
}


# ------------------------------------------------------------------------------------------------
# DADO DE REFERENCIA, por SITIO. Nunca por regra sobre o texto: "minas gerais" e uma frase como outra
# qualquer, e o que a separa de prosa e ONDE ela esta.
# ------------------------------------------------------------------------------------------------
class DadoDeReferencia(NamedTuple):
    """Um sitio cujo literal e DADO que o programa carrega, e nao texto que ele escreve."""

    motivo: str


# ------------------------------------------------------------------------------------------------
# CODIGO GERADO, por SITIO -- e a regra tem DUAS metades, porque uma so seria deposito.
#
# `ficha.py` escreve um PROGRAMA: o script de reproducao que o analista roda para refazer a conta
# fora do produto. O que esse sitio escreve e Python, nao frase, e classifica-lo como prosa a
# traduzir diria que o produto deve entregar `import duckdb` em ingles.
#
# A SEGUNDA METADE E O QUE IMPEDE A GAVETA DE ENGOLIR PROSA: dentro do script gerado tambem ha
# portugues -- o rotulo que cada `print` imprime. Entao a forma nao e "o sitio gera codigo", e sim
# "o sitio gera codigo E o literal nao tem acento". A linha com acento continua PROSA, fica na
# superficie dela e sai com ela. Declarar o sitio inteiro como tecnico seria exatamente o defeito que
# a contagem por forma existe para pegar, e esta frase e o registro de que a escolha foi medida.
# ------------------------------------------------------------------------------------------------
SITIOS_DE_CODIGO_GERADO: dict[tuple[str, str], str] = {
    ("ficha.py", "script"): (
        "monta o cabecalho e o corpo do script de reproducao: `import`, leitura da base e a moldura "
        "do laco de impressao. E programa para o interpretador, nao texto para leitor."),
    ("ficha.py", "_test_lines"): (
        "monta as linhas de teste do script de reproducao, uma por metodo. E programa; o rotulo "
        "portugues que cada `print` imprime tem acento e NAO entra nesta gaveta."),
}


SITIOS_DE_DADO: dict[tuple[str, str], DadoDeReferencia] = {
    ("mapas.py", "UF_NAMES"): DadoDeReferencia(
        "o nome das vinte e sete unidades federativas, em caixa baixa e sem acento, usado para CASAR o "
        "que vem na coluna do cliente com o codigo do IBGE. E chave de casamento de dado, nao rotulo: "
        "o rotulo que o leitor ve sai da malha, e nome de lugar nao se traduz -- `Minas Gerais` e "
        "`Minas Gerais` em qualquer idioma. Traduzi-los quebraria o casamento, que e o oposto de "
        "entregar em ingles."),
    ("cleaning.py", "_ACCENTED"): DadoDeReferencia(
        "a sequencia de letras acentuadas que a deteccao de acento quebrado percorre para montar o "
        "par (grafia estragada, grafia certa). E tabela de CARACTERE, nao frase: ela nao tem o que "
        "traduzir, e mexer nela muda o que o programa conserta no dado do cliente."),
}


# ------------------------------------------------------------------------------------------------
# TECNICO, POR FORMA. Cada forma tem regra propria e CONTAGEM propria, pinada por igualdade.
#
# POR QUE POR FORMA, E NAO UM BOOLEANO SO: esta e a gaveta com vocacao para virar o deposito onde se
# joga tudo que incomoda. Uma gaveta tecnica que so diz "sim, e tecnico" fecha a particao e nao mede
# nada -- e a particao passa a atestar apenas que alguem conseguiu escrever uma regra larga. Com a
# contagem por forma, alargar uma regra MOVE um numero, e o numero reprova nomeando a forma.
#
# E A ORDEM IMPORTA: a primeira forma que aceita e a que conta. Ela vai do mais estrutural (ONDE o
# literal esta) para o mais textual (COMO o literal e escrito), porque a estrutura e evidencia mais
# forte que a forma do texto.
# ------------------------------------------------------------------------------------------------

# Os tokens que fazem de um literal um fragmento de SQL. E GRAMATICA do DuckDB, e nao lista de sitio:
# ela so muda quando o banco muda, e nunca quando alguem acrescenta uma frase ao relatorio. A
# primeira metade e a de `test_catalogo_do_resumo.TOKENS_SQL`, conferida por igualdade em
# `test_a_gramatica_de_sql_contem_a_do_recorte`; a segunda e o que o pacote inteiro tem e o recorte
# nao tinha -- DDL, DML e as funcoes escalares que a higienizacao e o perfil montam.
TOKENS_SQL = (
    "SELECT", "FROM", "WHERE", " AND ", "GROUP BY", "ORDER BY", "HAVING", "FILTER", "DISTINCT",
    "WITH", "::", "DOUBLE", "VARCHAR", "NULL", "strftime", "date_trunc",
    "quantile_cont", "any_value", "count(", "sum(", "avg(", "var_samp(", "%Y-%m", " AS ",
    "CASE WHEN", "date_diff", "UNION ALL", " DESC", "LIMIT ", "median(", "round(", "greatest(",
    "row_number()", "nullif(",
    # ---- O que so o pacote inteiro tem.
    # DDL e DML: a higienizacao, o preparo e a privacidade reescrevem tabela.
    "CREATE ", "ALTER TABLE", "DROP ", "INSERT INTO", "UPDATE ", " SET ", "RENAME ", "ADD COLUMN",
    "DROP COLUMN", "DATA TYPE", "IF EXISTS", "VALUES", "DESCRIBE ", "COPY ", "PRAGMA", "ATTACH",
    "INSTALL ", "SUMMARIZE",
    # Juncao, predicado e ordenacao que o recorte nao alcancava.
    "JOIN", " ON ", " OR ", " NOT ", " IN (", " LIKE ", "BETWEEN", "EXCEPT", " ASC",
    "OFFSET", "USING ", " ELSE ", " END", " THEN ", " WHEN ",
    # Tipo e conversao.
    "CAST(", "TRY_CAST", "DECIMAL(", "INTEGER", "BIGINT", "BOOLEAN", "TIMESTAMP", "DATE '",
    "INTERVAL", "STRUCT",
    # Funcao escalar e agregada que a higienizacao, o perfil e a ciencia montam.
    "strptime(", "regexp_", "trim(", "length(", "lower(", "upper(", "replace(", "substr",
    "coalesce(", "year(", "month(", "epoch(", "abs(", "min(", "max(", "stddev", "corr(",
    "percent_rank", "rank()", "first(", "last(", "list_", "string_agg", "unnest(",
    "union_by_name", "read_csv", "read_parquet", "FORMAT ", "DELIMITER", "HEADER", "COMPRESSION",
    "sqrt(", "chr(", " TO '",
)

MARCACAO_XML = re.compile(r"^\s*</?[A-Za-z][^>]*/?>\s*$")
# Caixa alta: identificador de banco, de variavel de ambiente, codigo de unidade federativa, codigo
# de enum. Nenhuma prosa deste produto e escrita em caixa alta -- a prosa dele e em caixa de frase.
CAIXA_ALTA = re.compile(r"^[A-Z][A-Z0-9_()]*$")
# Cabecalho de protocolo e nome de fonte com peso: palavra capitalizada, hifen, palavra capitalizada.
# Prosa com hifen interno e as duas pontas em maiuscula nao existe neste repositorio.
HIFENIZADO = re.compile(r"^[A-Z][A-Za-z0-9]*(-[A-Z][A-Za-z0-9]*)+$")
# Padrao de data de `strftime`/`strptime`: `%` seguido de letra de formato.
PADRAO_DE_DATA = re.compile(r"%[-#]?[aAbBcdfHIjmMpSUwWxXyYzZ]")
# Expressao regular: metacaractere de ancora, classe ou quantificador.
EXPRESSAO_REGULAR = re.compile(r"\\[dwsbDWSB]|\[\^|\{\d+,|\(\?|^\^|\$$")
# Nome de arquivo, extensao ou fragmento de caminho.
SO_CARACTERE_DE_CAMINHO = re.compile(r"^[A-Za-z0-9_.()*\\/-]+$")
EXTENSOES_DE_ARQUIVO = re.compile(
    r"\.(exe|dll|json|jsonl|py|js|jsx|mjs|cjs|html|css|csv|tsv|gz|png|jpg|svg|ico|docx|pdf|txt|md|"
    r"xml|ps1|sh|zip|parquet|duckdb|sqlite|xlsx|pbix|dax|yml|yaml|cfg|ini|lock|whl|log)$", re.I)

# Os atributos de JSX cujo valor e TECNICO por construcao: nome de classe de estilo, tipo de campo,
# ancora de teste, chave de lista, papel de acessibilidade, geometria de SVG. Nenhum deles chega ao
# leitor como frase.
#
# `aria-label`, `title`, `placeholder` e `alt` NAO estao aqui de proposito: eles SAO texto para
# leitor -- leitor de tela, dica de ferramenta, campo vazio, imagem sem carregar --, e pov-los aqui
# esconderia prosa dentro da gaveta tecnica. Eles caem em FORA, na superficie da tela, onde tem
# contagem e passo de saida. `test_o_atributo_de_texto_de_leitor_nao_e_tecnico` prende essa escolha.
ATRIBUTOS_TECNICOS_DA_TELA = frozenset({
    "className", "class", "type", "data-testid", "key", "id", "htmlFor", "role", "name",
    "xmlns", "viewBox", "d", "fill", "stroke", "transform", "points", "rel", "target",
    "accept", "autoComplete", "inputMode", "encType", "method", "preserveAspectRatio",
    "strokeWidth", "strokeLinecap", "strokeLinejoin", "strokeDasharray", "fillRule", "clipRule",
    "x", "y", "x1", "x2", "y1", "y2", "width", "height", "cx", "cy", "r", "rx", "ry",
    "dominantBaseline", "textAnchor", "fontWeight", "fontSize", "fontFamily", "offset",
    "stopColor", "gradientUnits", "patternUnits", "lang", "charSet", "httpEquiv", "content",
})
# As propriedades de objeto cujo valor e tecnico pelo mesmo motivo, no JavaScript.
PROPRIEDADES_TECNICAS_DA_TELA = frozenset({
    "className", "type", "key", "id", "color", "fill", "stroke", "background", "border",
    "fontFamily", "fontWeight", "display", "position", "method", "mode", "credentials",
    "cursor", "textAlign", "overflow", "whiteSpace", "flexDirection", "alignItems",
    "justifyContent", "borderRadius", "boxShadow", "backgroundColor", "borderColor",
})

ATRIBUTO = "atributo:"
PROPRIEDADE = "propriedade:"
# Os atributos de JSX que sao TEXTO DE LEITOR, e por isso ficam FORA da gaveta tecnica. A lista existe
# para o teste que prende a escolha poder nomea-los; ela nao classifica nada por si.
ATRIBUTOS_DE_TEXTO_DE_LEITOR = frozenset({"title", "aria-label", "placeholder", "alt", "label"})


def _sem_acento(texto: str) -> bool:
    """Sem nenhum caractere fora do ASCII, depois de decompor. Texto com acento nunca e tecnico."""
    return not any(ord(ch) > 127 for ch in unicodedata.normalize("NFD", texto))


def _identificador(texto: str) -> bool:
    """Tecnico POR REGRA: sem espaco, sem acento e sem maiuscula inicial.

    Identificador, chave de dicionario, fragmento de caminho. A regra e a de
    `test_catalogo_do_resumo._tecnico`, palavra por palavra, e e deliberadamente ESTREITA: ela nao
    tenta adivinhar o que e prosa, so afirma o que com certeza nao e.
    """
    if " " in texto or not _sem_acento(texto):
        return False
    letras = [ch for ch in texto if ch.isalpha()]
    return not (letras and letras[0].isupper())


def _sql(texto: str) -> bool:
    """Fragmento de SQL, por token de GRAMATICA. Texto com acento nunca e SQL deste repositorio."""
    if any(ord(ch) > 127 for ch in texto):
        return False
    return any(token in texto for token in TOKENS_SQL)


def _caminho(texto: str) -> bool:
    """Nome de arquivo ou caminho: sem espaco, sem acento, so caractere de caminho, com extensao
    conhecida ou separador de pasta."""
    if " " in texto or not _sem_acento(texto) or not SO_CARACTERE_DE_CAMINHO.match(texto):
        return False
    return bool(EXTENSOES_DE_ARQUIVO.search(texto)) or "\\" in texto or "/" in texto


def _atributo_tecnico(literal: Literal) -> bool:
    papel = literal.estrutural
    if papel.startswith(ATRIBUTO):
        return papel[len(ATRIBUTO):] in ATRIBUTOS_TECNICOS_DA_TELA
    if papel.startswith(PROPRIEDADE):
        return papel[len(PROPRIEDADE):] in PROPRIEDADES_TECNICAS_DA_TELA
    return False


class FormaTecnica(NamedTuple):
    """Uma forma aceita na gaveta tecnica: o nome, a REGRA em prosa, e o predicado que a aplica."""

    nome: str
    regra: str
    aceita: object


FORMAS_TECNICAS: tuple[FormaTecnica, ...] = (
    FormaTecnica(
        "estilo",
        "a ESTRUTURA diz que o literal e nome de estilo, de fonte, de cor ou de mapa de cores: ele e "
        "argumento de um construtor da biblioteca de documento ou de grafico, ou valor de um atributo "
        "de estilo. Nao e regra sobre o texto.",
        lambda lit: lit.estrutural == ESTILO_ESTRUTURAL),
    FormaTecnica(
        "especificador de import",
        "o literal e o nome do modulo num `import_module`/`find_spec`, ou o caminho de um `import` da "
        "tela.",
        lambda lit: lit.estrutural == IMPORT_ESTRUTURAL),
    FormaTecnica(
        "atributo tecnico da tela",
        "o literal e valor de um atributo de JSX cujo nome esta em `ATRIBUTOS_TECNICOS_DA_TELA`, ou "
        "de uma propriedade de objeto cujo nome esta em `PROPRIEDADES_TECNICAS_DA_TELA`. `title`, "
        "`aria-label`, `placeholder`, `alt` e `label` NAO estao la: eles sao texto de leitor.",
        _atributo_tecnico),
    FormaTecnica(
        "codigo gerado",
        "o literal esta num sitio declarado em `SITIOS_DE_CODIGO_GERADO` E nao tem acento. As duas "
        "metades contam: sem a segunda, a gaveta engoliria o portugues que o script gerado imprime.",
        lambda lit: (lit.arquivo, lit.dono) in SITIOS_DE_CODIGO_GERADO and _sem_acento(lit.texto)),
    FormaTecnica(
        "identificador", "sem espaco, sem acento e sem maiuscula inicial.",
        lambda lit: _identificador(lit.texto)),
    FormaTecnica(
        "fragmento de SQL", "contem um token da gramatica do banco e nao tem acento.",
        lambda lit: _sql(lit.texto)),
    FormaTecnica(
        "marcacao", "o literal inteiro e uma tag de XML ou de HTML.",
        lambda lit: bool(MARCACAO_XML.match(lit.texto))),
    FormaTecnica(
        "caixa alta",
        "so maiuscula, digito, sublinhado e parenteses, sem espaco: identificador de banco, de "
        "variavel de ambiente, codigo de unidade federativa ou de enum. A prosa deste produto e em "
        "caixa de frase, nunca em caixa alta.",
        lambda lit: bool(CAIXA_ALTA.match(lit.texto))),
    FormaTecnica(
        "nome hifenizado",
        "palavra capitalizada, hifen, palavra capitalizada, sem espaco e sem acento: cabecalho de "
        "protocolo e nome de fonte com peso.",
        lambda lit: bool(HIFENIZADO.match(lit.texto)) and _sem_acento(lit.texto)),
    FormaTecnica(
        "padrao de data",
        "contem `%` seguido de letra de formato de `strftime`, e nao tem acento.",
        lambda lit: bool(PADRAO_DE_DATA.search(lit.texto)) and _sem_acento(lit.texto)),
    FormaTecnica(
        "expressao regular",
        "contem metacaractere de ancora, classe ou quantificador de expressao regular, e nao tem "
        "acento.",
        lambda lit: bool(EXPRESSAO_REGULAR.search(lit.texto)) and _sem_acento(lit.texto)),
    FormaTecnica(
        "nome de arquivo ou caminho",
        "sem espaco, sem acento, so caractere de caminho, e com extensao conhecida ou separador de "
        "pasta.",
        lambda lit: _caminho(lit.texto)),
)


# ------------------------------------------------------------------------------------------------
# O CATALOGO. Lido do produto, nunca copiado.
# ------------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _do_catalogo() -> tuple[frozenset[str], frozenset[str], tuple[str, ...]]:
    """As chaves, os valores e os prefixos de chave citada por f-string. Lidos do produto."""
    import recorte_do_resumo as rec
    from safe_analytics import mensagens

    catalogo = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    referenciadas = rec.chaves_referenciadas()
    chaves = frozenset(catalogo.mensagens) | frozenset(
        p for p in referenciadas if not p.endswith("*"))
    prefixos = tuple(p[:-1] for p in referenciadas if p.endswith("*"))
    return chaves, frozenset(catalogo.mensagens.values()), prefixos


# AS TRES METADES DA GAVETA CATALOGO, nomeadas. O nome da gaveta sempre disse que ela tem tres
# ("chave, valor ou coincidencia"); ate `26cc72a` ela nao dizia QUAL delas aceitou cada literal, e era
# dessa omissao que a terceira metade se aproveitava para absolver divida de traducao em silencio.
METADE_CHAVE = "chave"
METADE_PREFIXO = "prefixo de chave citada"
METADE_VALOR = "coincidencia com valor"


def _do_catalogo_tem(texto: str) -> str:
    """QUAL metade da gaveta CATALOGO aceita este texto. Vazio -- e falso -- quando nenhuma aceita.

    O CRITERIO DE ENTRADA NAO MUDOU UMA LETRA. Ate `26cc72a` esta funcao devolvia o `or` das tres
    metades; ela devolve agora a metade que aceitou, e `""` quando nenhuma aceita. `gaveta` continua
    byte a byte igual porque `if _do_catalogo_tem(...)` le exatamente a mesma verdade: toda metade tem
    nome nao vazio, entao o que entrava continua entrando e o que ficava de fora continua de fora. Quem
    prova isso por medida, e nao por esta frase, e
    `test_homonimia_da_gaveta_catalogo.py::test_o_criterio_de_entrada_da_gaveta_catalogo_e_o_da_ancora`,
    que EXECUTA a versao da ancora sobre o universo inteiro e compara literal a literal.

    A ORDEM E CHAVE, PREFIXO, VALOR, e ela e escolha com motivo. O `or` nao tinha ordem -- disjuncao
    nao tem --, entao nenhuma ordem e "a de antes"; esta vai do mais forte para o mais fraco. Literal
    que comeca por um prefixo de chave citada e PEDACO DE CHAVE montada por f-string, e chamar isso de
    coincidencia de valor jogaria pedaco de chave na conta de divida de traducao.
    """
    chaves, valores, prefixos = _do_catalogo()
    if texto in chaves:
        return METADE_CHAVE
    if any(texto.startswith(p) for p in prefixos):
        return METADE_PREFIXO
    if texto in valores:
        return METADE_VALOR
    return ""


# ------------------------------------------------------------------------------------------------
# OS PINOS POR SUPERFICIE, descobertos por GLOB -- nunca por lista.
#
# Arquivo de pinos novo entra sozinho; arquivo de pinos que some leva junto as declaracoes dele, e a
# particao reprova pelo arquivo de produto que ficou sem gaveta. Era o que uma lista escrita aqui nao
# faria: ela continuaria citando um modulo de pinos apagado, ou ignorando um acrescentado.
# ------------------------------------------------------------------------------------------------
PREFIXO_DOS_PINOS = "pinos_"


class Pendencia(NamedTuple):
    """Um arquivo cujo texto de leitor ainda esta em portugues: quanto, por que, e quando sai."""

    prosa: int
    motivo: str
    saida: str


# ------------------------------------------------------------------------------------------------
# A DECLARACAO TRANSVERSAL: o nome proprio do produto.
#
# POR QUE ELA NAO MORA NUM PINO DE SUPERFICIE, e isto e escolha com motivo: o nome do produto aparece
# em TODAS as superficies e e o MESMO em todas. Declara-lo na superficie X faria a PR da superficie Y
# ter de editar o pino de X para mexer na capa dela -- que e exatamente o que os arquivos por
# superficie existem para impedir. E ele nunca muda: nome proprio nao se traduz, entao esta
# declaracao nao e divida com prazo, e fronteira permanente.
#
# POR TEXTO EXATO E COM CONTAGEM, como `test_catalogo_do_resumo.LITERAIS_DECLARADOS`: quem escrever uma
# frase nova igual a uma destas tem de vir aqui dizer por que.
# ------------------------------------------------------------------------------------------------
NUNCA = "nunca: nome proprio nao se traduz"

LITERAIS_TRANSVERSAIS: dict[str, Pendencia] = {
    "Safe Analytics": Pendencia(
        4, "o nome do produto inteiro. Medido: `brand.NAME`, o titulo da janela de escolha de pasta, "
           "o rodape da tela e o rodape do painel exportado.", NUNCA),
    "Safe": Pendencia(
        3, "a primeira metade do logotipo, desenhada em negrito: na capa do PDF do resumo, na do "
           "dossie e no cabecalho da tela. A outra metade vem logo depois, em peso regular.", NUNCA),
    "Safe ": Pendencia(
        2, "a mesma palavra com o espaco, usada so para MEDIR a largura antes de desenhar a segunda "
           "metade. Nao chega a ser desenhada.", NUNCA),
    "Analytics": Pendencia(
        2, "a outra metade do logotipo, em peso regular, logo depois de `Safe`, nos dois PDFs.",
        NUNCA),
    " Analytics": Pendencia(
        1, "a mesma metade com o espaco que a separa da primeira, no cabecalho da tela.", NUNCA),
    "  Safe Analytics": Pendencia(
        2, "o logotipo do cabecalho do .docx -- do resumo e do dossie --, com os dois espacos que o "
           "separam do simbolo.", NUNCA),
    "Gerado com Safe Analytics": Pendencia(
        1, "o texto CONGELADO que a chave `marca.assinatura` nomeia. Ele e o lado antigo da chave -- a "
           "assinatura renderizada sai de `marca.assinatura` com o nome do produto interpolado --, e "
           "congelado nao muda de idioma: ele existe para que uma entrega gravada antes da chave "
           "continue saindo igual.",
        "nunca: e o lado antigo congelado de uma chave que ja existe"),
}


# ------------------------------------------------------------------------------------------------
# A INTERSECCAO AUTORIZADA ENTRE INSTRUMENTOS DE DUAS SUPERFICIES.
#
# O plano previa tres itens aqui. MEDIDO nesta PR, sao cinco, e os dois a mais sao consequencia da
# propria E1: o modulo de universo e o motor do pseudo-idioma nasceram compartilhados porque e
# exatamente isso que eles sao -- UMA medida para todas as superficies. Dois universos ou dois motores
# divergiriam em silencio, que e a licao que esta serie ja pagou tres vezes.
#
# O QUE TORNA OS CINCO SEGUROS, e e isto que autoriza o paralelo: uma PR de superficie os LE e nao os
# EDITA. O que ela edita e o pino DELA (`INSTRUMENTOS`), e o teste exige que a interseccao entre dois
# conjuntos de `INSTRUMENTOS` seja VAZIA e que nenhum deles toque nesta lista. Se um dia uma PR
# precisar editar um destes cinco, a interseccao cresce, o teste reprova NOMEANDO, e a decisao de
# serializar aquelas duas PRs volta para a mesa -- que e melhor do que descobrir por conflito de
# merge.
# ------------------------------------------------------------------------------------------------
INSTRUMENTOS_COMPARTILHADOS = (
    "README.md",                                 # so o marcador da suite
    "src/safe_analytics/catalogo/pt-BR.json",    # o catalogo, lido por todas
    "tests/inventario_de_texto.py",              # o universo e as gavetas
    "tests/pseudo_idioma.py",                    # o motor do pseudo-idioma
    # O SEXTO, e ele entra pelo mesmo motivo dos outros cinco: a varredura que acha a testemunha de
    # cada gemeo congelado e UMA medida para todas as superficies. Dois varredores divergiriam em
    # silencio, e a divergencia apareceria como pino de uma superficie absolvendo o que o pino da
    # outra cobra. Nenhuma PR de superficie o edita: todas o LEEM, pelo lado dos literais dela.
    "tests/testemunhas_do_gemeo.py",             # as testemunhas que mantem os dois lados iguais
    "tests/test_catalogo_do_resumo.py",          # o total de chaves e as familias
)


@lru_cache(maxsize=1)
def modulos_de_pinos() -> tuple[str, ...]:
    """Os arquivos de pinos, DERIVADOS do disco pelo prefixo."""
    return tuple(sorted(p.stem for p in PASTA_DOS_PINOS.glob(f"{PREFIXO_DOS_PINOS}*.py")))


@lru_cache(maxsize=1)
def pinos_por_superficie() -> dict[str, object]:
    """Cada modulo de pinos, importado e indexado pela superficie que ele declara."""
    achados: dict[str, object] = {}
    for nome in modulos_de_pinos():
        modulo = importlib.import_module(nome)
        achados[modulo.SUPERFICIE] = modulo
    return achados


@lru_cache(maxsize=1)
def fora_declarado() -> dict[str, tuple[str, Pendencia]]:
    """Arquivo -> (superficie, pendencia). Reunido dos pinos; a unicidade e cobrada em teste."""
    achados: dict[str, tuple[str, Pendencia]] = {}
    for superficie, modulo in sorted(pinos_por_superficie().items()):
        for arquivo, pendencia in modulo.ARQUIVOS.items():
            achados.setdefault(arquivo, (superficie, pendencia))
    return achados


@lru_cache(maxsize=1)
def arquivos_migrados() -> dict[str, tuple[str, str]]:
    """Arquivo -> (superficie, motivo) dos arquivos que TERMINARAM de migrar.

    POR QUE ESTA SEGUNDA TABELA EXISTE, e por que ela nao e um pino de tamanho zero. Um pino diz
    "este arquivo ainda deve N literais"; quando N chega a ZERO, o pino tem de SAIR -- declaracao de
    prosa que nao existe mais e carta branca guardada para o proximo literal com o mesmo endereco, e
    `test_todo_arquivo_com_prosa_esta_em_exatamente_um_pino_e_com_a_contagem_exata` reprova por isso.

    Mas a superficie nao deixa de SER DONA do arquivo quando ele migra -- ao contrario: e so entao
    que ele passa a CITAR chave de catalogo, e e dessa citacao que `pendentes` da superficie e
    derivado. Medido na E2a: tirar o `painel.jsx` do pino do painel (porque a prosa dele foi a zero)
    tirava junto as 31 chaves do cromo da conta do painel, e a pendencia delas caia na lista do
    RESUMO, que e a lista do portao. As duas tabelas respondem perguntas diferentes: uma e divida, a
    outra e propriedade.

    A declaracao e OPCIONAL no modulo de pinos (`getattr` com padrao) de proposito: superficie que
    ainda nao migrou arquivo nenhum nao precisa de uma linha vazia, e assim a E2a nao edita o pino de
    nenhuma outra superficie para nascer.
    """
    achados: dict[str, tuple[str, str]] = {}
    for superficie, modulo in sorted(pinos_por_superficie().items()):
        for arquivo, motivo in getattr(modulo, "ARQUIVOS_MIGRADOS", {}).items():
            achados.setdefault(arquivo, (superficie, motivo))
    return achados


@lru_cache(maxsize=1)
def arquivos_declarados_mais_de_uma_vez() -> tuple[str, ...]:
    """Os arquivos que aparecem em MAIS DE UM pino. Tem de ser nenhum: e isso que autoriza o paralelo.

    As DUAS tabelas entram na conta -- pino e migrado --, porque as duas atribuem o arquivo a uma
    superficie. Um arquivo migrado declarado em dois pinos daria a duas PRs o mesmo dono.
    """
    vistos: dict[str, list[str]] = {}
    for superficie, modulo in sorted(pinos_por_superficie().items()):
        for arquivo in (*modulo.ARQUIVOS, *getattr(modulo, "ARQUIVOS_MIGRADOS", {})):
            vistos.setdefault(arquivo, []).append(superficie)
    return tuple(sorted(arquivo for arquivo, onde in vistos.items() if len(onde) > 1))


# ------------------------------------------------------------------------------------------------
# A GAVETA DE UM LITERAL. Primeira que aceita, na ordem escrita.
# ------------------------------------------------------------------------------------------------
def gaveta(literal: Literal) -> tuple[str, str]:
    """A gaveta e a forma de um literal. `("", "")` quando ele nao cai em nenhuma -- e ai reprova."""
    if _do_catalogo_tem(literal.texto):
        return CATALOGO, "catalogo"
    if literal.texto in CAMPOS_AUTORAIS:
        return AUTORAL, literal.texto
    if (literal.arquivo, literal.dono) in SITIOS_DE_DADO:
        return DADO, f"{literal.arquivo}:{literal.dono}"
    for forma in FORMAS_TECNICAS:
        if forma.aceita(literal):
            return TECNICO, forma.nome
    if literal.texto in LITERAIS_TRANSVERSAIS:
        return FORA, NOME_PROPRIO
    declarado = fora_declarado().get(literal.arquivo)
    if declarado is not None:
        return FORA, declarado[0]
    return "", ""


def particao(literais: tuple[Literal, ...]) -> dict[str, dict[str, int]]:
    """A particao por gaveta e por forma, em contagem. O instrumento de publicacao da PR."""
    achados: dict[str, dict[str, int]] = {}
    for literal in literais:
        nome, forma = gaveta(literal)
        por_forma = achados.setdefault(nome or "SEM GAVETA", {})
        por_forma[forma or "-"] = por_forma.get(forma or "-", 0) + 1
    return achados


def por_arquivo(literais: tuple[Literal, ...]) -> dict[str, dict[str, int]]:
    """A particao POR ARQUIVO: e esta que a PR publica no corpo, com os numeros."""
    achados: dict[str, dict[str, int]] = {}
    for literal in literais:
        nome, _ = gaveta(literal)
        por_gaveta = achados.setdefault(literal.arquivo, {})
        por_gaveta[nome or "SEM GAVETA"] = por_gaveta.get(nome or "SEM GAVETA", 0) + 1
    return achados


NOME_PROPRIO = "nome proprio do produto"


def prosa_por_arquivo(literais: tuple[Literal, ...]) -> dict[str, int]:
    """Quantos literais de cada arquivo sao DIVIDA DE SUPERFICIE. E o numero que os pinos prendem.

    A declaracao transversal (o nome proprio do produto) fica FORA desta conta de proposito: ela
    tambem cai na gaveta FORA, mas nao e divida de superficie nenhuma -- ela nao sai nunca. Soma-la
    aqui faria `brand.py` parecer dever prosa a alguma superficie e exigiria um pino para uma divida
    que nao existe.
    """
    achados: dict[str, int] = {}
    for literal in literais:
        nome, forma = gaveta(literal)
        if nome == FORA and forma != NOME_PROPRIO:
            achados[literal.arquivo] = achados.get(literal.arquivo, 0) + 1
    return achados


def sem_gaveta(literais: tuple[Literal, ...]) -> list[Literal]:
    """Os literais que nao caem em gaveta nenhuma, ordenados por arquivo e linha."""
    return sorted((lit for lit in literais if not gaveta(lit)[0]),
                  key=lambda lit: (lit.arquivo, lit.linha, lit.texto))


# ================================================================================================
# O LADO DE CADA LITERAL DENTRO DA GAVETA CATALOGO
#
# POR QUE ESTA SECAO EXISTE, e e a mesma medicina que a gaveta tecnica ja toma por forma: gaveta com
# um numero so fecha a particao e NAO MEDE NADA. A gaveta CATALOGO tinha um numero so -- 1.043 em
# `26cc72a` --, e 674 deles estavam la pela terceira metade, coincidencia com um VALOR. Sair da gaveta
# FORA ABSOLVE a divida de traducao da superficie onde o literal vive, e na tela isso e pior do que
# informacao: `pseudo_idioma.SEM_GERADOR["tela"]` diz, com a medida, que o pino de FONTE e a UNICA
# testemunha daqueles literais. Numero que cai sozinho e informacao; numero que cai levando embora a
# unica testemunha e defeito.
#
# E OS DOIS LADOS SAO AMBOS REAIS, o que e a razao de a saida nao ser estreitar a regra:
#
#   GEMEO CONGELADO. O produto guarda o texto numa tabela que o catalogo espelha DE PROPOSITO, e um
#   caso da suite mantem os dois lados iguais. `rotulos_auditoria.py` tem 60 literais assim. Estreitar
#   a gaveta transformaria 60 acertos em 60 falsos positivos.
#
#   HOMONIMO. O literal e escrito A MAO, no portugues, e so coincide com um valor. Ele CONTINUA
#   DEVENDO traducao, e por isso ele CONTA COMO DIVIDA da superficie onde vive.
#
# A testemunha que separa os dois se descobre POR VARREDURA da suite -- veja
# `tests/testemunhas_do_gemeo.py` --, nunca por lista escrita aqui: "lista a mao apresentada como
# enumeracao completa" e a classe de defeito mais repetida desta serie, e esta seria a sexta.
# ================================================================================================

LADO_GEMEO = "gemeo congelado"
LADO_HOMONIMO = "homonimo"


@lru_cache(maxsize=1)
def superficie_por_arquivo() -> dict[str, str]:
    """Arquivo -> a superficie DONA dele, por pino de divida ou por declaracao de migrado.

    AS DUAS TABELAS, pelo mesmo motivo de `arquivos_declarados_mais_de_uma_vez`: as duas atribuem o
    arquivo a uma superficie, e a posse nao acaba quando a divida chega a zero.
    """
    return {**{arquivo: onde for arquivo, (onde, _) in fora_declarado().items()},
            **{arquivo: onde for arquivo, (onde, _) in arquivos_migrados().items()}}


def lado_do_catalogo(literal: Literal) -> tuple[str, str]:
    """A METADE da gaveta CATALOGO que aceitou o literal e, na de coincidencia, o LADO dele.

    Devolve `("", "")` para quem nao esta na gaveta; `(METADE_CHAVE, "")` e `(METADE_PREFIXO, "")`
    para as duas primeiras metades, que nao tem lado porque nao ha dois lados: o literal E a chave.

    NA METADE DE COINCIDENCIA, CADA LADO TEM CRITERIO PROPRIO E POSITIVO, e nenhum e "o que sobra":

      `(LADO_GEMEO, <caso>)` -- existe, PARA AQUELE SITIO, um caso da suite que mantem o texto igual
      ao do catalogo. Achado por varredura em `testemunhas_do_gemeo`, e o caso vem NOMEADO.

      `(LADO_HOMONIMO, <superficie>)` -- nenhum caso mantem os dois lados iguais E existe superficie
      DONA do arquivo, que e quem passa a dever o literal. A superficie e parte do criterio e nao
      enfeite: homonimo "conta como divida da superficie onde o literal vive", e sem dona nao ha a
      quem cobrar.

      `(METADE_VALOR, "")` -- nao caiu em nenhum dos dois. ISSO REPROVA, nomeando arquivo e literal,
      em `sem_lado_no_catalogo`. Escolher o lado homonimo por omissao poria divida no colo de ninguem;
      escolher o de gemeo absolveria sem testemunha. As duas saidas caladas sao o defeito.
    """
    import testemunhas_do_gemeo as testemunhas

    metade = _do_catalogo_tem(literal.texto)
    if metade != METADE_VALOR:
        return (metade, "") if metade else ("", "")
    casos = testemunhas.casos_que_mantem(literal.arquivo, literal.texto)
    if casos:
        return LADO_GEMEO, casos[0]
    dona = superficie_por_arquivo().get(literal.arquivo)
    if dona is not None:
        return LADO_HOMONIMO, dona
    return METADE_VALOR, ""


def particao_do_catalogo(literais: tuple[Literal, ...]) -> dict[str, dict[str, int]]:
    """A gaveta CATALOGO quebrada POR LADO, e dentro de cada lado por quem o sustenta.

    E a mesma forma de `particao`: contagem por lado, para que mover um literal de lado MOVA um numero
    e o numero reprove nomeando o lado.
    """
    achados: dict[str, dict[str, int]] = {}
    for literal in literais:
        if gaveta(literal)[0] != CATALOGO:
            continue
        lado, quem = lado_do_catalogo(literal)
        por_quem = achados.setdefault(lado, {})
        por_quem[quem or "-"] = por_quem.get(quem or "-", 0) + 1
    return achados


def sem_lado_no_catalogo(literais: tuple[Literal, ...]) -> list[Literal]:
    """Os literais da metade de coincidencia que nao caem em lado nenhum. Tem de ser nenhum."""
    return sorted((lit for lit in literais
                   if gaveta(lit)[0] == CATALOGO and lado_do_catalogo(lit) == (METADE_VALOR, "")),
                  key=lambda lit: (lit.arquivo, lit.linha, lit.texto))


def homonimos_por_arquivo(literais: tuple[Literal, ...]) -> dict[str, int]:
    """Quantos HOMONIMOS cada arquivo tem. E o numero que os pinos passam a prender ao lado da prosa."""
    achados: dict[str, int] = {}
    for literal in literais:
        if gaveta(literal)[0] == CATALOGO and lado_do_catalogo(literal)[0] == LADO_HOMONIMO:
            achados[literal.arquivo] = achados.get(literal.arquivo, 0) + 1
    return achados


def divida_por_arquivo(literais: tuple[Literal, ...]) -> dict[str, int]:
    """A DIVIDA DE TRADUCAO de cada arquivo: a prosa da gaveta FORA mais os homonimos da CATALOGO.

    POR QUE SAO DUAS PARCELAS E NAO UM NUMERO SO, e isto e requisito e nao arrumacao: `prosa_por_arquivo`
    responde "quanto deste arquivo esta na gaveta FORA" e segue byte a byte igual a `26cc72a` -- ela e
    somada contra a gaveta FORA em `test_a_prosa_por_superficie_e_exata_e_a_soma_fecha_a_gaveta_fora`,
    e um numero que passasse a incluir literal de OUTRA gaveta quebraria aquela soma sem nada ganhar. A
    divida e a SOMA das duas parcelas, cada uma medida na gaveta dela, e e ela que os pinos declaram.
    """
    prosa = prosa_por_arquivo(literais)
    homonimos = homonimos_por_arquivo(literais)
    return {arquivo: prosa.get(arquivo, 0) + homonimos.get(arquivo, 0)
            for arquivo in sorted(set(prosa) | set(homonimos))}


@lru_cache(maxsize=1)
def homonimos_declarados() -> dict[str, tuple[str, int]]:
    """Arquivo -> (superficie, quantos homonimos). Reunido dos pinos, pelo mesmo glob dos outros."""
    achados: dict[str, tuple[str, int]] = {}
    for superficie, modulo in sorted(pinos_por_superficie().items()):
        for arquivo, quantos in getattr(modulo, "HOMONIMOS", {}).items():
            achados.setdefault(arquivo, (superficie, quantos))
    return achados


# ================================================================================================
# `pendentes` POR SUPERFICIE, DERIVADO -- e o portao NAO muda de carona
# ================================================================================================
#
# A REGRA VIGENTE E DECISAO DO DONO DE 17/12 (opcao (a) da decisao 2): `IDIOMAS_DISPONIVEIS` continua
# derivado SO de `pendentes.resumo`. O ingles continua oferecido na API com as outras superficies ainda
# em portugues, e o README diz O QUE SAI EM INGLES numa secao DERIVADA -- nunca escrita a mao.
#
# O QUE ISTO IMPEDE, dito porque e o motivo de existir: que uma PR de superficie mude o portao de
# CARONA. Sem a regra, a primeira PR que declarasse `pendentes.relatorio` nao vazio tiraria `en-US` da
# API inteira -- e o resumo, que o dono ja revisou frase a frase e aprovou, sumiria da oferta por causa
# de uma superficie que ninguem prometeu ainda.
#
# A DERIVACAO, e ela e sobre CHAMADA e nao sobre texto: a chave de uma superficie e a chave que algum
# arquivo DELA cita num sitio de mensagem. Uma chave pode pertencer a mais de uma superficie, e isso e
# correto -- `resumo.nota` e impressa pelo resumo E pelo relatorio completo.

# Os sitios que CITAM uma chave de catalogo. O mesmo conjunto de `recorte_do_resumo.chaves_referenciadas`,
# que e deliberadamente estreito: so CHAMADA, para que um literal qualquer nao entre por acidente.
CHAMADAS_DE_MENSAGEM = ("t", "_m", "especificacao", "renderizar")


@lru_cache(maxsize=1)
def chaves_por_modulo() -> dict[str, frozenset[str]]:
    """Para cada modulo do pacote, as chaves de catalogo que ele CITA. Derivado por `ast`.

    O ternario conta pelos DOIS ramos, e a f-string com prefixo constante vira prefixo com `*`, pelos
    mesmos motivos ja medidos em `recorte_do_resumo.chaves_referenciadas` -- este e o mesmo instrumento
    com o resultado quebrado POR MODULO, que e o que a particao por superficie precisa.
    """
    achados: dict[str, set[str]] = {}
    for modulo in modulos_do_produto():
        arvore = ast.parse((PACOTE / modulo).read_text(encoding="utf-8"), filename=modulo)
        daqui: set[str] = set()
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            if nome not in CHAMADAS_DE_MENSAGEM or not no.args:
                continue
            for primeiro in ([no.args[0].body, no.args[0].orelse]
                             if isinstance(no.args[0], ast.IfExp) else [no.args[0]]):
                if isinstance(primeiro, ast.Constant) and isinstance(primeiro.value, str):
                    daqui.add(primeiro.value)
                elif isinstance(primeiro, ast.JoinedStr) and primeiro.values:
                    pedaco = primeiro.values[0]
                    if isinstance(pedaco, ast.Constant) and isinstance(pedaco.value, str):
                        daqui.add(pedaco.value + "*")
        achados[modulo] = daqui
    return {modulo: frozenset(chaves) for modulo, chaves in achados.items()}


@lru_cache(maxsize=1)
def chaves_por_arquivo_da_tela() -> dict[str, frozenset[str]]:
    """Para cada arquivo da tela, as chaves de catalogo que ele CITA. Precisa de `node`.

    POR QUE ELA EXISTE, e o furo que ela fecha e medido. A derivacao de `pendentes` por superficie
    lia so `chaves_por_modulo()`, que percorre o pacote PYTHON. Enquanto nenhuma superficie tinha
    texto vivendo num arquivo da interface, as duas coisas coincidiam. A E2a e a primeira em que elas
    separam: o cromo do painel exportado mora no `painel.jsx`, e sem esta leitura a familia nova
    `painel_html.*` entraria no `pt-BR.json` sem NENHUMA superficie reivindica-la -- a pendencia dela
    cairia na lista do resumo, que e a lista que o PORTAO le, e `en-US` sairia da oferta por causa de
    uma superficie que ninguem prometeu. Era contradicao latente da E1, e ela so aparece na primeira
    PR que poe chave nova em arquivo de interface.

    A REGRA E MAIS LARGA QUE A DO LADO PYTHON, E A DIFERENCA ESTA ESCRITA. La a regra e CHAMADA: `ast`
    acha `t("chave", ...)` e so conta o primeiro argumento. Aqui a regra e IGUALDADE com uma chave do
    catalogo, porque o extrator da tela devolve literal, linha e papel ESTRUTURAL -- e nao posicao de
    argumento de chamada. A regra larga e segura enquanto nenhum literal de tela for homonimo de chave
    de catalogo por acidente, e isso NAO e suposto: era VAZIO antes da E2a (afirmado por caso em
    `tests/test_painel_html_por_idioma.py`) e passa a ser exatamente as chaves do cromo. O dia em que
    um homonimo aparecer, aquele caso fica vermelho e a regra precisa de estreitamento -- a saida
    natural e o extrator passar a reportar posicao de argumento, que e mudanca no `.cjs`, nao aqui.
    """
    chaves_do_catalogo, _, _ = _do_catalogo()
    achados: dict[str, set[str]] = {nome: set() for nome in arquivos_da_tela_com_parser()}
    for literal in literais_da_tela():
        if literal.texto in chaves_do_catalogo:
            achados.setdefault(literal.arquivo, set()).add(literal.texto)
    return {arquivo: frozenset(chaves) for arquivo, chaves in achados.items()}


def chaves_da_superficie(superficie: str) -> frozenset[str]:
    """As chaves de catalogo citadas pelos arquivos declarados naquela superficie.

    O PREFIXO COM `*` E EXPANDIDO AQUI contra as chaves de verdade: `f"periodo.mes.{nn}"` cita doze
    chaves, e conta-lo como uma so faria a pendencia de uma superficie parecer menor do que e.

    OS DOIS LADOS DO UNIVERSO, e nao so o Python: veja `chaves_por_arquivo_da_tela`. Isto torna esta
    funcao -- e `pendentes_derivados`, que a chama -- dependente de `node`, e por isso quem a chama em
    teste carrega a marca `sem_tela`. No CI os dois existem (o job instala o Node e roda `npm ci`),
    entao nada pula la.
    """
    chaves_do_catalogo, _, _ = _do_catalogo()
    do_arquivo: set[str] = set()
    donos = {**{a: onde for a, (onde, _) in fora_declarado().items()},
             **{a: onde for a, (onde, _) in arquivos_migrados().items()}}
    for arquivo, onde in donos.items():
        if onde == superficie:
            do_arquivo |= chaves_por_modulo().get(arquivo, frozenset())
            do_arquivo |= chaves_por_arquivo_da_tela().get(arquivo, frozenset())
    achadas: set[str] = set()
    for citada in do_arquivo:
        if citada.endswith("*"):
            achadas |= {chave for chave in chaves_do_catalogo if chave.startswith(citada[:-1])}
        elif citada in chaves_do_catalogo:
            achadas.add(citada)
    return frozenset(achadas)


def pendentes_derivados(catalogo_traduzido) -> dict[str, list[str]]:
    """`chaves(pt-BR da superficie) - chaves(do catalogo traduzido)`, por superficie com pino.

    O `resumo` NAO ESTA AQUI, e a ausencia e a regra do dono de 17/12 em forma de codigo: a lista do
    resumo e a que o portao le, e deriva-la junto com as outras daria a qualquer PR de superficie o
    poder de mexer nela por tabela. Ela continua sendo o que o arquivo do catalogo declara, conferida
    por `tests/test_catalogo_do_resumo.py::test_os_idiomas_disponiveis_sao_derivados_dos_arquivos`.
    """
    traduzidas = frozenset(catalogo_traduzido.mensagens)
    return {superficie: sorted(chaves_da_superficie(superficie) - traduzidas)
            for superficie in sorted(pinos_por_superficie())}
