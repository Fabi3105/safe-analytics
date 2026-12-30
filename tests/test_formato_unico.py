"""Nenhuma convencao de locale escrita fora do modulo de formato, e o que escapa esta inventariado.

POR QUE ESTA VARREDURA EXISTE, e por que ela nao e uma lista. O plano do passo 5 nomeou sete funcoes
auxiliares e tres linhas de `nivel.py` como "os sitios de formatacao". Medido em `27d43df`, o
repositorio tinha mais quatro modulos formatando numero no mesmo estilo, em linha em vez de em
auxiliar -- `capacidade.py`, `evidence.py`, `ficha.py` e `audit_checks.py` --, mais `acompanhamento.py`,
`joins.py` e mais OITO linhas de `report.py` alem do auxiliar `_fmt` (medidas: 144, 180, 181, 539, 598,
614, 698 e 700 em 27d43df), que nem o plano nem a revisao do plano nomearam. Esta e a
quinta rodada desta serie em que lista escrita a mao aparece apresentada como enumeracao completa, e
a terceira em que ela estava errada.

Entao o aceite nao e uma lista: e um INVENTARIO DERIVADO E MEDIDO. A varredura le o codigo do
PRODUTO -- `src/safe_analytics`, `frontend/src` e `frontend/e2e` --, procura as onze formas de
escrever convencao de locale, e exige que toda ocorrencia esteja declarada com ARQUIVO, CONTAGEM
EXATA e MOTIVO. Zero nao declaradas. Ocorrencia a mais do que a contagem reprova nomeando o arquivo,
e quem escreveu tem de vir aqui classificar o uso novo.

E a PARTICAO cobre o repositorio inteiro, nao so as raizes: todo arquivo que o `git ls-files` enumera
esta varrido, declarado em `FORA_DA_VARREDURA` com contagem e motivo, ou e binario. Sem isso, o
alcance da varredura seria outra lista a mao um nivel acima -- que e o defeito desta serie.

GUARDA DE CEGUEIRA PRIMEIRO, porque varredura vazia passa vazia. Antes de perguntar se alguma
ocorrencia esta fora do inventario, a guarda confere que ela ACHOU o que tinha de achar: piso de
arquivos lidos, piso de ocorrencias por forma que existe hoje, e canarios em arquivos de verdade. Se
a leitura colapsar -- um comentario mal fechado, um sufixo novo que ninguem le --, ela reprova por
cegueira, e nao por "nada encontrado".

OS QUATRO PAPEIS, e nenhum e "deixa passar":

  1. SAIDA: texto que o cliente le. Tem de passar pelo modulo de formato. As unicas excecoes sao as
     que estao declaradas aqui, uma a uma, com motivo.
  2. LEITURA: contrato de dados. `cleaning.py` detecta data no arquivo do cliente, `preparo.py` nomeia
     o formato que o usuario escolhe, e tres sitios leem numero digitado. Trocar qualquer um deles muda
     o que o programa ENTENDE de um CSV ou de um campo de meta. Nao se localizam.
  3. CHAVE: identificador de maquina. O `strftime(..., '%Y-%m')` dentro do SQL produz a CHAVE do
     periodo, que vira criterio de agrupamento e rotulo de eixo; o `%Y%m%d_%H%M%S` de `service.py` e o
     `%Y-%m-%d_%H%M` de `backup.py` compoem NOME DE ARQUIVO. Localizar qualquer um mudaria agrupamento
     ou nome de arquivo, nao a aparencia de uma data.
  4. COLACAO: ordenacao. `chartRules.js` usa `localeCompare` com `numeric: true` para ORDENAR rotulo de
     categoria, nao para formatar. Unificar isso dentro do modulo mudaria a ORDEM das categorias no
     grafico, que e comportamento visivel. Colacao e eixo do passo 6 ou 7, nao deste.

A SEPARACAO E DECLARADA POR SITIO, COM MOTIVO -- e nao por heuristica de nome de variavel. Nenhuma
regra automatica distingue "formato de data que o programa escreve" de "formato de data que o programa
le": as duas sao `%d/%m/%Y`. Quem decide e quem leu o codigo, e por isso cada entrada carrega o porque.

O QUE ESTA VARREDURA NAO E. Ela e rede contra ACIDENTE: alguem volta a escrever `.replace(".", ",")`
no meio de uma frase sem perceber. Ela NAO e barreira contra quem queira passar por ela de proposito,
e as formas que escapam estao em `FORA_DO_ALCANCE`, cada uma com caso executavel que AFIRMA que ela
nao e detectada hoje. Varredura de Python e de JavaScript por expressao regular nao tokeniza nenhuma
das duas linguagens; o que fecharia de verdade sao dois tokenizadores, que nao se justificam aqui.
"""

from __future__ import annotations

import io
import re
import subprocess
import tokenize
from pathlib import Path
from typing import NamedTuple

import pytest

from formato_sitios import API
from safe_analytics import formato

RAIZ = Path(__file__).resolve().parents[1]

# ------------------------------------------------------------------------------------------------
# AS ONZE FORMAS. Cada uma foi MEDIDA no repositorio em `27d43df`, nao imaginada, e cada uma tem caso
# proprio na bateria de falsificacao. Forma sem caso e forma que ninguem sabe se funciona.
# ------------------------------------------------------------------------------------------------
TROCA_TRIPLA = "troca tripla"
TROCA_DECIMAL = "troca de decimal"
TROCA_MILHAR = "troca de milhar"
AGRUPAMENTO = "agrupamento em f-string"
ARREDONDA_E_TROCA = "arredonda e troca"
STRFTIME = "strftime"
DATA_EM_FSTRING = "data em f-string"
TO_LOCALE_STRING = "toLocaleString"
INTL_NUMERO = "Intl.NumberFormat"
INTL_DATA = "Intl.DateTimeFormat"
LOCALE_COMPARE = "localeCompare"

FORMAS = {
    # O malabarismo de tres trocas com o `X` de passagem no meio, que era a forma das sete auxiliares.
    TROCA_TRIPLA: re.compile(r'\.replace\(\s*","\s*,\s*"X"\s*\)\s*\.replace\(\s*"\."\s*,\s*","\s*\)'
                             r'\s*\.replace\(\s*"X"\s*,\s*"\."\s*\)'),
    # Ponto por virgula, com ou sem contagem. A forma dos sitios em linha.
    TROCA_DECIMAL: re.compile(r'\.replace\(\s*"\."\s*,\s*","\s*(?:,\s*\d+\s*)?\)'),
    # Virgula por ponto: a forma do separador de milhar sozinho, e tambem a da LEITURA de numero.
    TROCA_MILHAR: re.compile(r'\.replace\(\s*","\s*,\s*"\."\s*(?:,\s*\d+\s*)?\)'),
    # `f"{x:,}"` e `f"{x:,.Nf}"`: o agrupamento que o Python escreve em en-US.
    AGRUPAMENTO: re.compile(r'\{[^{}]*:[^{}"\']*,(?:\.\d+)?[dfn]?\}'),
    # `str(round(...))`, a terceira politica de arredondamento.
    ARREDONDA_E_TROCA: re.compile(r"str\(\s*round\("),
    STRFTIME: re.compile(r"strftime\s*\("),
    # `f"{momento:%d/%m/%Y}"`: data escrita direto no formato.
    DATA_EM_FSTRING: re.compile(r"\{[^{}]*:%[-\w/:.%]+\}"),
    TO_LOCALE_STRING: re.compile(r"toLocale(?:String|DateString|TimeString)\s*\("),
    INTL_NUMERO: re.compile(r"Intl\.NumberFormat"),
    INTL_DATA: re.compile(r"Intl\.DateTimeFormat"),
    LOCALE_COMPARE: re.compile(r"localeCompare\s*\("),
}

# ------------------------------------------------------------------------------------------------
# O universo: a particao total do `git ls-files`, igual a de `tests/test_sem_rotulo_literal.py`.
# ------------------------------------------------------------------------------------------------
SUFIXOS_LIDOS = {".py": "python", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
                 ".ts": "js", ".tsx": "js"}
# Sufixos que esta varredura NAO le, com o motivo de cada familia. Diferente da varredura de rotulo,
# aqui `.json`, `.html`, `.md` e companhia nao sao lidos: convencao de locale mora em CODIGO, e os
# `.json` do repositorio sao dado gravado e travamento de dependencia.
SUFIXOS_NAO_LIDOS = {".css", ".svg", ".png", ".jpg", ".ico", ".gz", ".woff", ".woff2", ".ttf", ".map",
                     ".md", ".yml", ".toml", ".ps1", ".cs", ".html", ".json", ".txt", ".gitignore", ""}
# Binarios: nao tem codigo dentro, e sao eles que definem o universo da particao.
SUFIXOS_BINARIOS = {".png": 14, ".gz": 1}
PASTAS_FORA = ("src/safe_analytics/web/", "src/safe_analytics/web_painel/", "/node_modules/", "__pycache__/")

# As tres raizes do que e ENTREGUE ao cliente e que esta varredura le. `launcher/` tambem e entregue e
# fica fora porque e C#, declarado com a medicao em `FORA_DA_VARREDURA`.
RAIZES = ("src/safe_analytics", "frontend/src", "frontend/e2e")

# O modulo de formato de cada lado: e o unico lugar onde a convencao PODE morar, entao varre-lo
# procurando convencao reprovaria por definicao.
MODULOS_DE_FORMATO = ("src/safe_analytics/formato.py", "frontend/src/formato.js")


class Ocorrencia(NamedTuple):
    arquivo: str
    linha: int
    forma: str


class Varredura(NamedTuple):
    ocorrencias: list[Ocorrencia]
    cega: bool
    arquivos: int
    motivo_da_cegueira: str


# ------------------------------------------------------------------------------------------------
# A LEITURA. Comentario e docstring saem antes de a forma ser procurada: sem isso, escrever a
# documentacao desta propria PR mudaria as contagens, e contagem que muda com comentario e contagem
# que ninguem mantem.
# ------------------------------------------------------------------------------------------------

def codigo_de_python(texto: str) -> tuple[list[tuple[int, str]], bool]:
    """As linhas de codigo, sem comentario e sem docstring. O segundo valor diz se a leitura cegou.

    Usa o `tokenize` da biblioteca padrao, que E o tokenizador do Python -- diferente da varredura de
    rotulo, que le literal a mao. Aqui da para usar o de verdade porque o que interessa e separar
    codigo de comentario, e nao extrair o conteudo de cada literal.

    Arquivo que o `tokenize` nao consegue ler devolve `cega=True`: nunca "nenhuma ocorrencia".

    OS TOKENS DE UMA LINHA SAO COLADOS SEM SEPARADOR, de proposito. Em Python 3.12 a f-string e
    tokenizada em pedacos (PEP 701): `f"{x:,.2f}"` vira `f"`, `{`, `x`, `:`, `,.2f`, `}` e `"`. So
    colando de volta e que a forma de agrupamento volta a existir para a expressao regular achar. O
    efeito colateral e que dois comandos na mesma linha viram um texto so, o que pode CRIAR um
    casamento que nao existe no fonte -- e isso e seguro: ocorrencia a mais tem de ser declarada, e
    ocorrencia a menos e que passaria calada. Se a tokenizacao mudar numa versao futura do Python, os
    canarios somem e a guarda reprova por cegueira, que e o que se quer.
    """
    linhas = {numero: "" for numero in range(1, texto.count("\n") + 2)}
    try:
        marcas = list(tokenize.generate_tokens(io.StringIO(texto).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return [], True
    docstrings = _linhas_de_docstring(texto)
    for marca in marcas:
        if marca.type in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            continue
        if marca.type == tokenize.STRING and marca.start[0] in docstrings:
            continue
        inicio = marca.start[0]
        for deslocamento, pedaco in enumerate(marca.string.split("\n")):
            numero = inicio + deslocamento
            if numero in linhas:
                linhas[numero] += pedaco
    return [(numero, conteudo) for numero, conteudo in sorted(linhas.items()) if conteudo], False


def _linhas_de_docstring(texto: str) -> set[int]:
    """As linhas ocupadas por docstring de modulo, classe e funcao."""
    import ast
    import warnings

    try:
        with warnings.catch_warnings():
            # Arquivo com fuga invalida numa string (`"\\S"`) emite SyntaxWarning ao ser compilado. Isso
            # e ruido no log do CI e nao diz nada sobre convencao de locale.
            warnings.simplefilter("ignore", SyntaxWarning)
            arvore = ast.parse(texto)
    except SyntaxError:
        return set()
    ocupadas: set[int] = set()
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        corpo = getattr(no, "body", [])
        if corpo and isinstance(corpo[0], ast.Expr) and isinstance(corpo[0].value, ast.Constant) \
                and isinstance(corpo[0].value.value, str):
            primeiro = corpo[0].value
            ocupadas.update(range(primeiro.lineno, (primeiro.end_lineno or primeiro.lineno) + 1))
    return ocupadas


COMENTARIO_DE_LINHA = re.compile(r"//.*")
COMENTARIO_DE_BLOCO = re.compile(r"/\*.*?\*/", re.DOTALL)


def codigo_de_js(texto: str) -> tuple[list[tuple[int, str]], bool]:
    """As linhas de codigo do JavaScript, sem comentario. O segundo valor diz se a leitura cegou.

    LEITURA A MAO, e declarada como tal: nao ha tokenizador de JavaScript na biblioteca padrao, e
    acrescentar um ao projeto por causa de teste contraria a regra de nao ganhar dependencia. O que
    existe no lugar sao os canarios e o piso por sufixo abaixo.

    Bloco de comentario aberto e nao fechado devolve `cega=True`: dali em diante a leitura perderia o
    arquivo inteiro, e perder o arquivo inteiro em silencio e o defeito desta serie.
    """
    if texto.count("/*") != texto.count("*/"):
        return [], True
    sem_bloco = COMENTARIO_DE_BLOCO.sub(lambda achado: "\n" * achado.group(0).count("\n"), texto)
    saida = []
    for numero, linha in enumerate(sem_bloco.split("\n"), 1):
        # `//` dentro de string (uma URL, por exemplo) nao e comentario. A heuristica aqui e grosseira
        # de proposito: ela corta demais, nao de menos -- e cortar demais so pode ESCONDER ocorrencia,
        # que e o que os canarios pegam.
        limpa = COMENTARIO_DE_LINHA.sub("", linha) if "://" not in linha else linha
        if limpa.strip():
            saida.append((numero, limpa))
    return saida, False


LEITORES = {"python": codigo_de_python, "js": codigo_de_js}


def varrer(arquivos: dict[str, str]) -> Varredura:
    """As ocorrencias de cada forma, por arquivo e linha."""
    ocorrencias: list[Ocorrencia] = []
    for nome, texto in sorted(arquivos.items()):
        lingua = SUFIXOS_LIDOS.get(Path(nome).suffix)
        if lingua is None:
            continue
        linhas, cega = LEITORES[lingua](texto)
        if cega:
            return Varredura([], True, len(arquivos), f"{nome}: a leitura do arquivo nao terminou")
        for numero, conteudo in linhas:
            for forma, padrao in FORMAS.items():
                for _ in padrao.finditer(conteudo):
                    ocorrencias.append(Ocorrencia(nome, numero, forma))
    return Varredura(ocorrencias, False, len(arquivos), "")


# ------------------------------------------------------------------------------------------------
# A GUARDA DE CEGUEIRA, PRIMEIRO. Piso de arquivos, piso por forma que existe, e canarios.
# ------------------------------------------------------------------------------------------------

# Canarios: ocorrencias que a varredura TEM DE achar nos arquivos de verdade. Escolhidos em arquivos
# diferentes, em linguagens diferentes e em regioes diferentes -- o colapso pode comecar em qualquer
# ponto, e so o que vem depois dele some.
CANARIOS = (
    ("src/safe_analytics/analysis.py", STRFTIME),
    ("src/safe_analytics/projecao.py", STRFTIME),
    ("src/safe_analytics/service.py", DATA_EM_FSTRING),
    ("src/safe_analytics/acompanhamento.py", TROCA_MILHAR),
    ("src/safe_analytics/perguntas.py", TROCA_MILHAR),
    ("frontend/src/api.js", INTL_NUMERO),
    ("frontend/src/api.js", TO_LOCALE_STRING),
    ("frontend/src/chartRules.js", LOCALE_COMPARE),
    ("frontend/src/App.jsx", TROCA_DECIMAL),
)

# Pisos folgados de proposito (o medido e 65 arquivos e 32 ocorrencias): eles medem COLAPSO da
# leitura, e nao variacao normal do repositorio.
MINIMO_DE_ARQUIVOS = 50
MINIMO_DE_OCORRENCIAS = 25
# Piso POR SUFIXO, com arquivo nas raizes hoje. Sem ele, declarar `.js` como nao lido apagaria cinco
# arquivos de producao da varredura e uma convencao escrita neles passaria calada -- que foi
# exatamente o defeito que a varredura de rotulo pagou na rodada 7.
PISO_POR_SUFIXO = {".py": 45, ".js": 4, ".jsx": 6, ".mjs": 1}

# Sufixo LIDO que existe nas raizes e NAO rende nenhuma ocorrencia hoje. Declarado e MEDIDO: sem esta
# lista, exigir canario de todo sufixo reprovaria o `.mjs`, que nao tem o que ancorar -- e afrouxar a
# exigencia para "algum canario basta" reabriria a porta que o piso por sufixo fecha.
SUFIXO_SEM_OCORRENCIA = {
    ".mjs": "frontend/e2e/jornada.mjs dirige o navegador e confere texto que vem da TELA; medido, ele "
            "nao monta numero nem data em lugar nenhum",
}

CEGA = "cega"
NAO_DECLARADA = "nao declarada"
CONTAGEM_ESTOURADA = "contagem estourada"
PASSA = ""


class Veredito(NamedTuple):
    motivo: str
    detalhe: str


# ------------------------------------------------------------------------------------------------
# O INVENTARIO. Uma entrada por (arquivo, forma), com CONTAGEM EXATA, PAPEL e MOTIVO.
# ------------------------------------------------------------------------------------------------
SAIDA = "saida"
LEITURA = "leitura"
CHAVE = "chave"
COLACAO = "colacao"
FERRAMENTA = "ferramenta"
TESTE = "teste"
PAPEIS = (SAIDA, LEITURA, CHAVE, COLACAO, FERRAMENTA, TESTE)
# Os quatro que o inventario do PRODUTO usa. `FERRAMENTA` e `TESTE` existem para a bateria sintetica e
# para o que esta declarado fora; se um deles aparecer no inventario do produto, e porque alguem
# classificou codigo entregue como ferramenta, e isso tem de reprovar.
PAPEIS_DO_PRODUTO = (SAIDA, LEITURA, CHAVE, COLACAO)


class Declarada(NamedTuple):
    arquivo: str
    forma: str
    contagem: int
    papel: str
    motivo: str


INVENTARIO = (
    # ---- LEITURA: contrato de dados. Nenhuma destas se localiza, e trocar qualquer uma muda o que o
    #      programa ENTENDE de um arquivo do cliente ou de um campo que o usuario preencheu.
    Declarada("src/safe_analytics/acompanhamento.py", TROCA_MILHAR, 2, LEITURA,
              "le a meta e a tolerancia que o USUARIO DIGITOU: '1.234,5' vira float. Trocar isto muda o "
              "que o programa entende de um campo de meta, nao a aparencia de um numero"),
    Declarada("src/safe_analytics/perguntas.py", TROCA_MILHAR, 1, LEITURA,
              "le numero digitado na pergunta: mesmo contrato de leitura de acompanhamento.py"),
    Declarada("frontend/src/App.jsx", TROCA_MILHAR, 1, LEITURA,
              "`parseNumber`: le o numero que o usuario digitou no campo de meta. E o gemeo na tela do que "
              "acompanhamento.py faz no servidor, e os dois tem de entender a mesma coisa"),
    Declarada("frontend/src/App.jsx", TROCA_DECIMAL, 2, LEITURA,
              "o VALOR INICIAL do campo editavel de meta e de tolerancia, que volta para `parseNumber` "
              "quando o usuario salva. E ida e volta do mesmo contrato, nao texto de documento"),

    # ---- CHAVE: identificador de maquina. Localizar mudaria agrupamento ou nome de arquivo, nao a
    #      aparencia de uma data.
    Declarada("src/safe_analytics/analysis.py", STRFTIME, 2, CHAVE,
              "chave de periodo no SQL ('2026-01'): e criterio de GROUP BY e vira rotulo do eixo do grafico"),
    Declarada("src/safe_analytics/audit_checks.py", STRFTIME, 3, CHAVE,
              "chave de periodo no SQL, mais uma comparacao de mes a mes feita em Python sobre a mesma chave"),
    Declarada("src/safe_analytics/ciencia.py", STRFTIME, 1, CHAVE,
              "chave de periodo no SQL da serie temporal analisada"),
    Declarada("src/safe_analytics/insights.py", STRFTIME, 1, CHAVE,
              "chave de periodo no SQL do painel mensal sugerido"),
    Declarada("src/safe_analytics/negocio.py", STRFTIME, 4, CHAVE,
              "chave de periodo no SQL dos indicadores de negocio e do painel mensal"),
    Declarada("src/safe_analytics/perguntas.py", STRFTIME, 6, CHAVE,
              "chave de periodo e de safra no SQL das perguntas; a safra usa ano mais trimestre"),
    Declarada("src/safe_analytics/projecao.py", STRFTIME, 4, CHAVE,
              "chave de periodo no SQL da projecao, inclusive a dos meses projetados para a frente"),
    Declarada("src/safe_analytics/backup.py", STRFTIME, 1, CHAVE,
              "compoe NOME DE ARQUIVO do backup ('2026-12-31_2345'). Localizar poria barra em nome de arquivo"),
    Declarada("src/safe_analytics/service.py", DATA_EM_FSTRING, 1, CHAVE,
              "compoe NOME DE ARQUIVO da exportacao, pelo mesmo motivo do backup"),

    # ---- COLACAO: ordenacao, nao formatacao.
    Declarada("frontend/src/chartRules.js", LOCALE_COMPARE, 1, COLACAO,
              "ordena ROTULO de categoria com `numeric: true`. Unificar isso dentro do modulo mudaria a ORDEM "
              "das categorias no grafico, que e comportamento visivel. Colacao e eixo do passo 6 ou 7"),

    # ---- SAIDA que fica fora do modulo, as duas unicas, cada uma com motivo medido.
    Declarada("frontend/src/api.js", TO_LOCALE_STRING, 1, SAIDA,
              "`fmtDate`: medido que em pt-BR o `dateStyle`/`timeStyle` escreve virgula entre data e hora e "
              "o documento escreve espaco. Unificar MUDARIA texto em portugues na tela, e esta PR nao muda "
              "texto em portugues. Furo com caso executavel em tests/test_formato.py"),
    Declarada("frontend/src/api.js", INTL_NUMERO, 1, SAIDA,
              "notacao compacta: a palavra da unidade ('mil', 'mi', 'bi') e TEXTO DE INTERFACE, e texto e o "
              "catalogo de mensagens do passo 6. O idioma dela ja vem do modulo de formato"),
)

# ------------------------------------------------------------------------------------------------
# O QUE A VARREDURA NAO VE. Furo declarado, cada um com caso executavel que AFIRMA a cegueira.
# ------------------------------------------------------------------------------------------------
FORA_DO_ALCANCE = (
    ("separador montado em variavel",
     "`sep = ','` e depois `texto.replace('.', sep)`: a forma procura o literal, e aqui ele nao esta na "
     "mesma expressao. Fechar isso exigiria seguir o valor da variavel, que e analise de fluxo.",
     "passo 6 ou 7: com o catalogo, a convencao passa a ser pedida por chave e a varredura muda de forma"),
    ("formatacao por `%` em vez de f-string",
     "`'%.2f' % valor` nao casa com nenhuma das onze formas: a de agrupamento procura a chave de formato "
     "dentro de CHAVES, e a de data procura `%d/%m/%Y` com separador. Medido que `'{:,.2f}'.format(v)` "
     "NAO escapa -- a forma de agrupamento o pega, porque a chave esta entre chaves do mesmo jeito.",
     "sem previsao: a forma por `%` nao aparece no repositorio hoje, e acrescenta-la as formas sem "
     "nenhuma ocorrencia para ancorar daria piso de cegueira vazio"),
    ("aspa simples no lugar de aspa dupla",
     "as formas escritas procuram `\".\"` e `\",\"` com aspa DUPLA, porque e assim que o repositorio "
     "inteiro escreve. Com aspa simples a ocorrencia escapa.",
     "sem previsao: o repositorio e consistente em aspa dupla, e a cena esta medida no caso abaixo"),
    ("`toLocaleString` por indireta",
     "`const f = Number.prototype.toLocaleString` e depois `f.call(x, 'pt-BR')` escapa, como escaparia "
     "qualquer chamada por referencia.",
     "sem previsao: fechar isso exige tokenizar JavaScript, e o projeto nao ganha dependencia por teste"),
)


# ------------------------------------------------------------------------------------------------
# As funcoes que montam os conjuntos de arquivos.
# ------------------------------------------------------------------------------------------------

def _universo() -> list[str]:
    """Todo arquivo VERSIONADO, enumerado pelo proprio git.

    O universo nao pode ser outra lista a mao um nivel acima: ele sai de `git ls-files`, que se
    enumera sozinho e cresce com o repositorio.
    """
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True)
    return sorted(nome for nome in saida.stdout.decode("utf-8").split("\0") if nome)


def fontes() -> dict[str, str]:
    """Os arquivos de codigo DO PRODUTO que a varredura abre e le, por caminho relativo.

    As tres raizes sao o que e ENTREGUE: o pacote Python, a interface e o roteiro do e2e (que dirige a
    interface de verdade e poderia montar numero). `scripts/` e `tests/` ficam fora, declarados por
    familia em `FORA_DA_VARREDURA`, pelo mesmo motivo que em `tests/test_sem_rotulo_literal.py`: nao sao
    entregues, e convencao escrita neles e material de ferramenta e de teste.

    Isso tambem tira a varredura de cima de si mesma. Com `tests/` dentro, este arquivo era a maior
    fonte de ocorrencias do repositorio -- as cenas da propria bateria --, e cada ajuste na bateria
    mudava a contagem de um sitio que nao e produto. Inventario que briga com a propria manutencao e
    inventario que alguem acaba afrouxando.
    """
    arquivos: dict[str, str] = {}
    for nome in _universo():
        if not any(nome.startswith(f"{raiz}/") for raiz in RAIZES):
            continue
        if Path(nome).suffix not in SUFIXOS_LIDOS or nome in MODULOS_DE_FORMATO:
            continue
        if any(fora.strip("/") in nome for fora in PASTAS_FORA):
            continue
        arquivos[nome] = (RAIZ / nome).read_text(encoding="utf-8")
    return arquivos


def guarda_reprova(arquivos: dict[str, str], *, canarios=CANARIOS,
                   piso_arquivos: int = MINIMO_DE_ARQUIVOS,
                   piso_ocorrencias: int = MINIMO_DE_OCORRENCIAS,
                   inventario=INVENTARIO) -> Veredito:
    """O veredito da guarda, e o MECANISMO pelo qual ela reprova.

    A ORDEM IMPORTA, e e ela que a bateria mede: cegueira PRIMEIRO. Se a varredura parou de enxergar,
    a resposta tem de ser "cega", e nunca "nada encontrado fora do inventario" -- porque varredura
    vazia concorda com qualquer repositorio.
    """
    varredura = varrer(arquivos)
    if varredura.cega:
        return Veredito(CEGA, varredura.motivo_da_cegueira)
    if varredura.arquivos < piso_arquivos:
        return Veredito(CEGA, f"so {varredura.arquivos} arquivo(s) lido(s), piso {piso_arquivos}")
    if len(varredura.ocorrencias) < piso_ocorrencias:
        return Veredito(CEGA, f"so {len(varredura.ocorrencias)} ocorrencia(s), piso {piso_ocorrencias}")
    faltando = [f"{arquivo}:{forma}" for arquivo, forma in canarios
                if not any(o.arquivo == arquivo and o.forma == forma for o in varredura.ocorrencias)]
    if faltando:
        return Veredito(CEGA, "canario(s) que a varredura devia achar e nao achou: " + ", ".join(faltando))

    declaradas = {(item.arquivo, item.forma): item for item in inventario}
    estouradas, nao_declaradas = [], []
    contadas: dict[tuple[str, str], int] = {}
    for o in varredura.ocorrencias:
        contadas[(o.arquivo, o.forma)] = contadas.get((o.arquivo, o.forma), 0) + 1
    for chave, quantas in sorted(contadas.items()):
        item = declaradas.get(chave)
        if item is None:
            nao_declaradas.append(f"{chave[0]}: {quantas} ocorrencia(s) de {chave[1]!r}")
        elif quantas != item.contagem:
            estouradas.append(f"{chave[0]} {chave[1]!r}: {quantas} achada(s) e {item.contagem} declarada(s) "
                              f"({item.papel}: {item.motivo})")
    if nao_declaradas:
        return Veredito(NAO_DECLARADA, "convencao de locale fora do modulo e fora do inventario: "
                        + "; ".join(nao_declaradas))
    if estouradas:
        return Veredito(CONTAGEM_ESTOURADA, "contagem do inventario que nao fecha: " + "; ".join(estouradas))
    return Veredito(PASSA, "")


# ------------------------------------------------------------------------------------------------
# BATERIA DE FALSIFICACAO: entrada sintetica e o MOTIVO que a guarda tem de dar.
#
# A terceira coluna e o mecanismo esperado, e nao um booleano, porque teste que reprova pelo motivo
# errado conta como teste que NAO reprova. Se um caso passar a reprovar por cegueira em vez de por
# ocorrencia nao declarada, a bateria fica vermelha, porque deixou de medir o que dizia medir.
# ------------------------------------------------------------------------------------------------

def _fundo(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Arquivos sinteticos que PASSAM, para cada caso medir so a cena que ele acrescenta."""
    arquivos = {f"enchimento_{i:03d}.py": "\n".join(f'x{n} = "texto {i}-{n}"' for n in range(5))
                for i in range(60)}
    # Ocorrencias suficientes para o piso, em arquivo proprio, todas declaradas no inventario sintetico.
    arquivos["enchimento_formas.py"] = "\n".join(
        [f'a{n} = f"{{v:,.2f}}".replace(",", "X").replace(".", ",").replace("X", ".")' for n in range(45)])
    arquivos.update(extra or {})
    return arquivos


FUNDO_CANARIOS = (("enchimento_formas.py", TROCA_TRIPLA),)
FUNDO_INVENTARIO = (
    Declarada("enchimento_formas.py", TROCA_TRIPLA, 45, TESTE, "enchimento da bateria, com contagem exata"),
    Declarada("enchimento_formas.py", TROCA_DECIMAL, 45, TESTE, "a mesma linha, pela forma mais curta"),
    Declarada("enchimento_formas.py", AGRUPAMENTO, 45, TESTE, "a mesma linha, pelo agrupamento"),
)

BATERIA = (
    ("fundo limpo, tudo declarado", {}, PASSA),
    ("troca de decimal nova, nao declarada",
     {"novo.py": 'texto = f"{x:.1f}".replace(".", ",")\n'}, NAO_DECLARADA),
    ("troca tripla nova, nao declarada",
     {"novo.py": 'texto = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")\n'}, NAO_DECLARADA),
    ("troca de milhar nova, nao declarada",
     {"novo.py": 'texto = f"{x:,}".replace(",", ".")\n'}, NAO_DECLARADA),
    ("agrupamento novo, nao declarado", {"novo.py": 'texto = f"{x:,}"\n'}, NAO_DECLARADA),
    ("str(round(...)) novo, nao declarado",
     {"novo.py": 'texto = str(round(x, 2))\n'}, NAO_DECLARADA),
    ("strftime novo, nao declarado",
     {"novo.py": 'texto = momento.strftime("%d/%m/%Y")\n'}, NAO_DECLARADA),
    ("data em f-string nova, nao declarada",
     {"novo.py": 'texto = f"{momento:%d/%m/%Y}"\n'}, NAO_DECLARADA),
    ("toLocaleString novo, nao declarado",
     {"novo.js": 'const t = x.toLocaleString("pt-BR");\n'}, NAO_DECLARADA),
    ("Intl.NumberFormat novo, nao declarado",
     {"novo.js": 'const f = new Intl.NumberFormat("pt-BR");\n'}, NAO_DECLARADA),
    ("Intl.DateTimeFormat novo, nao declarado",
     {"novo.js": 'const f = new Intl.DateTimeFormat("pt-BR");\n'}, NAO_DECLARADA),
    ("localeCompare novo, nao declarado",
     {"novo.js": 'a.localeCompare(b, "pt-BR");\n'}, NAO_DECLARADA),
    # A ORDEM: cegueira antes de tudo. Com poucos arquivos, a resposta tem de ser cega, mesmo havendo
    # ocorrencia nao declarada junto.
    ("poucos arquivos, com ocorrencia nova junto", None, CEGA),
    ("canario sumiu do arquivo de verdade", None, CEGA),
    ("comentario de bloco aberto no JavaScript", None, CEGA),
    ("arquivo de Python que nao tokeniza", None, CEGA),
    # Contagem: uma ocorrencia a mais numa familia JA declarada reprova por contagem, nao por nao
    # declarada -- e a diferenca importa, porque a mensagem manda a pessoa a lugares diferentes.
    ("uma ocorrencia alem da contagem declarada", None, CONTAGEM_ESTOURADA),
    ("uma ocorrencia a menos que a contagem declarada", None, CONTAGEM_ESTOURADA),
    # O comentario nao conta: documentacao nao muda contagem.
    ("a forma escrita dentro de comentario de Python",
     {"novo.py": '# aqui tem f"{x:,.2f}".replace(".", ",") escrito de proposito\nz = 1\n'}, PASSA),
    ("a forma escrita dentro de docstring",
     {"novo.py": '"""Exemplo: f"{x:,}" e .replace(".", ",") na prosa."""\nz = 1\n'}, PASSA),
    ("a forma escrita dentro de comentario de JavaScript",
     {"novo.js": '// veja x.toLocaleString("pt-BR") e Intl.NumberFormat\nconst z = 1;\n'}, PASSA),
)


def _caso(nome: str, extra: dict[str, str] | None):
    """Monta o conjunto de arquivos e os ajustes de guarda para um caso da bateria."""
    inventario = (*FUNDO_INVENTARIO,)
    if nome == "poucos arquivos, com ocorrencia nova junto":
        return ({"a.py": 'x = f"{v:.1f}".replace(".", ",")\n'}, FUNDO_CANARIOS, inventario, 50, 40)
    if nome == "canario sumiu do arquivo de verdade":
        return (_fundo(), (("arquivo_que_nao_existe.py", TROCA_TRIPLA),), inventario, 50, 40)
    if nome == "comentario de bloco aberto no JavaScript":
        return (_fundo({"novo.js": "/* aberto e nunca fechado\nconst z = 1;\n"}), FUNDO_CANARIOS, inventario, 50, 40)
    if nome == "arquivo de Python que nao tokeniza":
        return (_fundo({"novo.py": 'def quebrado(:\n    return "' + "\n"}), FUNDO_CANARIOS, inventario, 50, 40)
    if nome == "uma ocorrencia alem da contagem declarada":
        arquivos = _fundo()
        arquivos["enchimento_formas.py"] += '\nb = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")\n'
        return (arquivos, FUNDO_CANARIOS, inventario, 50, 40)
    if nome == "uma ocorrencia a menos que a contagem declarada":
        arquivos = _fundo()
        linhas = arquivos["enchimento_formas.py"].split("\n")
        arquivos["enchimento_formas.py"] = "\n".join(linhas[:-1])
        return (arquivos, FUNDO_CANARIOS, inventario, 50, 40)
    return (_fundo(extra), FUNDO_CANARIOS, inventario, 50, 40)


@pytest.mark.parametrize("nome,extra,esperado", BATERIA, ids=[caso[0] for caso in BATERIA])
def test_bateria_de_falsificacao_da_varredura(nome, extra, esperado):
    """A bateria mede o MECANISMO, nao so o vermelho: reprovar pelo motivo errado conta como passar."""
    arquivos, canarios, inventario, piso_arquivos, piso_ocorrencias = _caso(nome, extra)
    veredito = guarda_reprova(arquivos, canarios=canarios, piso_arquivos=piso_arquivos,
                              piso_ocorrencias=piso_ocorrencias, inventario=inventario)
    assert veredito.motivo == esperado, (
        f"{nome}: esperado {esperado!r}, veio {veredito.motivo!r} ({veredito.detalhe})"
    )


# ------------------------------------------------------------------------------------------------
# Os arquivos de verdade.
# ------------------------------------------------------------------------------------------------

def test_nenhuma_convencao_de_locale_fora_do_modulo_e_fora_do_inventario():
    """O aceite (b) do passo 5: inventario derivado, contagem exata por arquivo, ZERO nao declaradas.

    Motivo esperado, se falhar: alguem escreveu convencao de locale em codigo novo sem passar pelo
    modulo de formato, ou mexeu num sitio ja inventariado sem atualizar a contagem. Nos dois casos a
    mensagem diz o arquivo, a forma e quantas sao.
    """
    veredito = guarda_reprova(fontes())
    assert veredito.motivo == PASSA, (
        f"a varredura reprovou por {veredito.motivo!r}: {veredito.detalhe}\n\n"
        "Se o uso novo e saida para o cliente, chame `formato`. Se e leitura de dado, chave de maquina "
        "ou colacao, declare em INVENTARIO com arquivo, forma, CONTAGEM e motivo, no mesmo commit."
    )


def test_o_inventario_e_exato_nos_dois_sentidos():
    """Entrada que descreve ocorrencia que nao existe mais tambem reprova.

    Inventario so conferido num sentido vira lista de desculpas: entradas antigas ficam descrevendo
    codigo que ninguem escreve mais, e a contagem total deixa de significar coisa alguma.
    """
    varredura = varrer(fontes())
    assert not varredura.cega, varredura.motivo_da_cegueira
    achadas: dict[tuple[str, str], int] = {}
    for o in varredura.ocorrencias:
        achadas[(o.arquivo, o.forma)] = achadas.get((o.arquivo, o.forma), 0) + 1

    problemas = []
    for item in INVENTARIO:
        quantas = achadas.get((item.arquivo, item.forma), 0)
        if quantas != item.contagem:
            problemas.append(f"{item.arquivo} {item.forma!r}: declarei {item.contagem} e achei {quantas}")
        assert item.papel in PAPEIS_DO_PRODUTO, (
            f"{item.arquivo}: papel {item.papel!r}. Codigo entregue nao se classifica como ferramenta "
            "nem como teste; os quatro papeis do produto sao " + ", ".join(PAPEIS_DO_PRODUTO)
        )
        assert len(item.motivo) > 25, f"{item.arquivo} {item.forma!r}: motivo curto demais"
        assert (RAIZ / item.arquivo).exists(), f"{item.arquivo}: entrada do inventario para arquivo que sumiu"
    assert not problemas, (
        "entrada(s) do inventario que nao descrevem mais o repositorio:\n" + "\n".join(f"  {p}" for p in problemas)
    )
    # E nao pode haver duas entradas para o mesmo par.
    chaves = [(item.arquivo, item.forma) for item in INVENTARIO]
    assert len(chaves) == len(set(chaves)), "par (arquivo, forma) repetido no inventario"


def test_a_separacao_entre_saida_e_leitura_esta_declarada_por_sitio():
    """A distincao que, errada, quebra o produto -- e ela NAO sai de heuristica de nome.

    `%d/%m/%Y` e o mesmo texto quando o programa ESCREVE a data e quando ele a LE. Nenhuma regra
    automatica separa as duas; quem separa e quem leu o codigo. Entao cada papel tem de ter sitio, e
    cada sitio tem de ter motivo -- e este teste confere que os quatro papeis que importam estao
    POVOADOS, porque papel declarado e vazio e papel que ninguem conferiu.
    """
    por_papel: dict[str, list[Declarada]] = {}
    for item in INVENTARIO:
        por_papel.setdefault(item.papel, []).append(item)
    for papel in (LEITURA, CHAVE, COLACAO, SAIDA):
        assert por_papel.get(papel), f"o papel {papel!r} nao tem nenhum sitio declarado"

    # Os tres sitios de LEITURA DE NUMERO DIGITADO, que a varredura ENXERGA, estao declarados. Os dois
    # de LEITURA DE DATA (`cleaning.py` e `preparo.py`) NAO aparecem aqui, e isso e medido, nao
    # esquecido: a deteccao de data deles mora em tupla e em dicionario, e nenhuma das onze formas a
    # alcanca. Eles sao conferidos logo abaixo, direto no fonte.
    de_leitura = {item.arquivo for item in por_papel[LEITURA]}
    assert de_leitura == {"src/safe_analytics/acompanhamento.py", "src/safe_analytics/perguntas.py",
                          "frontend/src/App.jsx"}, (
        f"os sitios de leitura de numero digitado mudaram: {sorted(de_leitura)}"
    )
    # Os formatos de leitura de verdade continuam no lugar, lidos do fonte e nao do inventario.
    limpeza = (RAIZ / "src/safe_analytics/cleaning.py").read_text(encoding="utf-8")
    preparo = (RAIZ / "src/safe_analytics/preparo.py").read_text(encoding="utf-8")
    assert '("%d/%m/%Y", "DATE")' in limpeza, "cleaning.py perdeu a deteccao de data do arquivo do cliente"
    assert '"dd/mm/aaaa": "%d/%m/%Y"' in preparo, "preparo.py perdeu o nome de formato que o usuario escolhe"
    # E nenhum deles passou a chamar o modulo de formato: leitura que se localiza muda o que o
    # programa entende de um CSV.
    # As DUAS unicas referencias permitidas, nomeadas uma a uma. `IDIOMA_PADRAO` entrou no passo 6
    # como PADRAO do parametro `idioma` que `export_clean` passou a receber -- ele escolhe o DIALETO
    # do CSV entregue, que ja era a unica coisa que `cleaning.py` pega do modulo de formato. Nenhuma
    # das duas toca a LEITURA: a deteccao de data continua na tupla `("%d/%m/%Y", "DATE")`, conferida
    # acima. Trocar a lista por "qualquer `formato.`" reabriria a porta que esta guarda fecha.
    USO_PERMITIDO = ("formato.dialeto_csv", "formato.IDIOMA_PADRAO")
    sem_permitidos = limpeza
    for uso in USO_PERMITIDO:
        sem_permitidos = sem_permitidos.replace(uso, "")
    assert "formato." not in sem_permitidos, (
        "cleaning.py passou a usar o modulo de formato fora do dialeto de CSV e do idioma padrao dele. "
        "Formato de LEITURA nao se localiza: trocar a deteccao de data muda o que o programa entende "
        "de um arquivo do cliente."
    )
    assert "from . import formato" not in preparo and "formato." not in preparo


def test_as_duas_implementacoes_do_modulo_existem_e_so_elas_ficam_fora():
    """O modulo de cada lado fica fora da varredura, e so ele.

    Sem este pino, acrescentar um caminho a `MODULOS_DE_FORMATO` apagaria um arquivo inteiro do alcance
    em silencio -- a forma mais barata de passar pela guarda sem mexer em nada.
    """
    assert len(MODULOS_DE_FORMATO) == 2, "so os dois modulos de formato ficam fora"
    for caminho in MODULOS_DE_FORMATO:
        assert (RAIZ / caminho).exists(), f"{caminho}: declarado fora da varredura e nao existe"
        texto = (RAIZ / caminho).read_text(encoding="utf-8")
        # E cada um TEM de carregar convencao: modulo de formato sem convencao dentro nao e o modulo.
        assert "pt-BR" in texto and "en-US" in texto, f"{caminho}: nao carrega as duas convencoes"
        for nome in sorted(API):
            assert nome in texto, f"{caminho}: nao expoe {nome}"
    assert set(MODULOS_DE_FORMATO) <= set(_universo()), "modulo de formato nao versionado"


# ------------------------------------------------------------------------------------------------
# A PARTICAO TOTAL. Os numeros sao exatos, nao piso, e a soma fecha.
# ------------------------------------------------------------------------------------------------
PARTICAO_MEDIDA = {
    # 196 antes da rodada 1 da auditoria da PR #13; os treze a mais eram os doze arquivos novos de
    # golden (os dez resumos executivos e os dois entregaveis da quinta base) e o roteiro do oraculo
    # de saida da tela. 211 na PR #18 (`tests/test_regeneracao_do_resumo.py`). Os CINCO da PR da analise
    # por nivel sao os quatro goldens da sexta base (a analise por campo comum) mais
    # `tests/test_frases_do_nivel.py`, a grade verbatim dela. O 217o entrou na PR do rotulo de coluna
    # por idioma: `tests/test_rotulos_por_idioma.py`. Os numeros abaixo NAO sao a soma de 216 com um --
    # eles saem da enumeracao derivada que o caso compara, refeita sobre esta arvore.
    # O 218o entrou na PR D: `tests/test_texto_de_painel_por_idioma.py`, a grade congelada do texto de
    # painel. O 219o entrou na PR do ANO: `tests/test_ano_nao_agrupa.py`, a testemunha de documento do
    # ano num pseudo-idioma que agrupa sempre. Os DOIS da PR C sao
    # `tests/test_vazamento_de_portugues.py` (o anti-vazamento de portugues no ingles, commit 1) e
    # `scripts/revisao_do_catalogo.py` (a pagina que o dono abre para revisar o catalogo ingles frase
    # a frase), `tests/test_revisao_do_catalogo.py` (a guarda de que a pagina mostra a frase que o
    # produto imprime) e `src/safe_analytics/catalogo/en-US.json` (o catalogo aprovado pelo dono). Os numeros abaixo NAO sao a soma de 219 com tres -- eles saem da enumeracao derivada
    # que o caso compara, refeita sobre esta arvore.
    # O 236o entrou na PR da POSTURA DE CANAL: `tests/test_canal_do_banco.py`, a prova do canal ate o
    # banco. Os numeros abaixo NAO sao a soma de 235 com um -- eles saem da enumeracao derivada que o
    # caso compara, refeita sobre esta arvore.
    # Os TRES da PR do INSTANTE CARIMBADO: `src/safe_analytics/relogio.py`, que e fonte do produto e
    # por isso entra em `varridos`, e os dois arquivos de teste, que entram em `fora`.
    # Os 14 da PR DO INSTRUMENTO DE UNIVERSO (E1 do pos-passo 7) sao doze arquivos de teste
    # (`tests/inventario_de_texto.py`, os seis `tests/pinos_*.py`, `tests/pseudo_idioma.py` e os quatro
    # casos novos), um extrator de JavaScript (`tests/inventario_da_tela.cjs`, que estreia a extensao
    # `.cjs` nesta particao e por isso ganhou entrada propria) e um script
    # (`scripts/secao_de_idiomas.py`). Nenhum deles e codigo de produto -- aquela PR nao toca o produto
    # --, e por isso `varridos` fica no que o instante carimbado deixou. Os numeros abaixo NAO sao a
    # soma de 239 com catorze: eles saem da enumeracao derivada que o caso compara, refeita sobre esta
    # arvore DEPOIS do rebase, e o rebase e justamente onde somar daria errado.
    # O 254o entrou na PR do PERFIL REUSADO: `tests/test_instante_do_perfil_reusado.py`, a testemunha
    # de que o perfil vindo do cache recalcula o que depende do instante carimbado. E teste, entao so
    # `fora` sobe -- `varridos` nao, porque esta varredura so abre codigo do produto. E pelo mesmo
    # motivo da nota acima o numero NAO e a soma de 253 com um: esta PR tambem nasceu sobre uma `main`
    # que andou debaixo dela e foi rebaseada, entao a enumeracao derivada foi REFEITA sobre esta
    # arvore depois do `git add` -- sem ele, `git ls-files` nao enxerga o arquivo novo.
    # Os 257 da E3a: tres arquivos de teste novos (`tests/ancora_do_dossie.py`,
    # `tests/cenas_do_dossie.py`, `tests/test_frases_do_dossie.py`), nenhum deles fonte do
    # produto -- entao `furo` sobe tres e `varridos` fica parado, porque a varredura so abre
    # fonte do produto. E, pelo mesmo motivo das notas acima, o numero NAO e a soma de 254 com
    # tres: esta PR nasceu sobre uma `main` que andou debaixo dela, foi rebaseada, e a enumeracao
    # derivada foi REFEITA sobre esta arvore depois do `git add` -- sem ele, `git ls-files` nao
    # enxerga arquivo novo.
    # Os OITO da E2a (painel HTML em ingles): o roteiro do oraculo do painel, os seis goldens de
    # painel e o modulo de testemunha. Nenhum e fonte do produto, entao `fora` sobe oito e `varridos`
    # fica parado. E ELE NAO E A SOMA DE 257 COM OITO: a E2a nasceu sobre `84b2dd1`, a E3a entrou na
    # `main` debaixo dela e as duas acrescentam arquivo, entao a enumeracao foi REFEITA sobre a
    # arvore rebaseada -- somar os dois lados so acertaria se nenhum arquivo entrasse pelos dois.
    # Os DOIS do ITEM 70 (a conferencia que reprovava por sorteio e o irmao dela, o carimbo de
    # tempo): `tests/recorte_sem_campo_variavel.py` e
    # `tests/test_substring_sobre_campo_variavel.py`, nenhum deles fonte do produto -- aquele item
    # nao toca o produto de proposito, porque campo previsivel no produto para fazer teste passar
    # era exatamente o que nao se podia fazer --, entao `fora` sobe dois e `varridos` fica parado,
    # porque esta varredura so abre fonte do produto. E, pelo mesmo motivo das notas acima, o numero
    # NAO e a soma de 265 com dois: esta PR nasceu em `3cac9cb`, a `main` andou duas vezes debaixo
    # dela, e a enumeracao derivada foi REFEITA sobre esta arvore rebaseada depois do `git add`.
    # Os DOIS do ITEM 69 (a gaveta CATALOGO e a absolvicao por homonimia):
    # `tests/testemunhas_do_gemeo.py` e `tests/test_homonimia_da_gaveta_catalogo.py`. Nenhum e fonte do
    # produto e nenhum formata numero -- eles medem TEXTO --, entao `fora` sobe mais dois e `varridos`
    # fica parado. E ELE NAO E A SOMA DE 267 COM DOIS: este item nasceu em `c7f8352` e foi rebaseado em `26cc72a`, a `main` andou
    # debaixo dele com o item 70, e a enumeracao derivada foi REFEITA sobre a arvore rebaseada.
    # Os SETE da E2b (o pacote do Power BI por chave): `tests/test_pacote_do_power_bi_por_idioma.py`,
    # a testemunha de SAIDA lida do zip entregue, mais os seis goldens do LEIA-ME -- um por base,
    # gravados do pacote que `b7b0df1` entrega. Nenhum e fonte do produto e nenhum formata numero: o
    # golden CARREGA numero formatado em portugues (a data de emissao e a contagem de medidas), que e
    # a mesma razao pela qual a familia do golden ja esta fora. Entao `fora` sobe sete e `varridos`
    # fica parado. E ELE NAO E A SOMA DE 269 COM SETE: a enumeracao derivada foi REFEITA sobre esta
    # arvore depois do `git add` -- sem ele, `git ls-files` nao enxerga arquivo novo.
    "universo": 276,   # git ls-files, tudo que esta versionado
    "varridos": 68,    # o codigo do produto que esta varredura abre e le, agora com relogio.py
    # 171 -> 174 na E3a: os tres arquivos de teste novos, que entram pela familia `tests/*.py`.
    # 174 -> 182 na E2a: o oraculo (`frontend/prova/*.mjs`), os seis goldens e o modulo de testemunha.
    # 182 -> 184 no item 70: os dois arquivos de teste novos, pela familia `tests/*.py`.
    # 184 -> 186 no item 69: os dois arquivos de teste novos, pela mesma familia.
    # 186 -> 193 na E2b: um arquivo de teste e os seis goldens do LEIA-ME do pacote.
    "fora": 193,       # declarado em FORA_DA_VARREDURA, arquivo por arquivo
    "binarios": 15,    # .png 14 + .gz 1, o que define o universo
}

# O que a varredura NAO abre, arquivo por arquivo, com CONTAGEM e motivo. Diferente do furo da
# varredura de rotulo, aqui a regra e simples: convencao de locale mora em CODIGO. O que nao e codigo
# nao e varrido, e isso esta declarado por familia em vez de por arquivo.
FORA_DA_VARREDURA = (
    ("src/safe_analytics/formato.py", 1, "sim",
     "o MODULO de formato: e o unico lugar onde a convencao PODE morar, entao ele CARREGA convencao por "
     "definicao -- e varre-lo procurando convencao reprovaria pelo mesmo motivo. Tem guarda propria em "
     "test_as_duas_implementacoes_do_modulo_existem_e_so_elas_ficam_fora, que exige as duas convencoes e "
     "os seis nomes da API dentro dele.",
     "nao sai: o modulo tem de continuar sendo o lugar da convencao"),
    ("frontend/src/formato.js", 1, "sim",
     "o mesmo modulo do lado da interface, pelo mesmo motivo e com a mesma guarda. Ele carrega o "
     "`Intl.NumberFormat` que formata o numero da tela.",
     "nao sai: mesmo motivo"),
    ("scripts/*.py", 13, "sim",
     "ferramenta de desenvolvimento e de verificacao, nao entregue ao cliente. CARREGA convencao de "
     "proposito: `gerar_exemplo.py` escreve o CSV de demonstracao na convencao de LEITURA do produto e "
     "`teste_desempenho.py` imprime medicao no terminal do desenvolvedor. O 12o entrou na PR C: "
     "`revisao_do_catalogo.py`, que carrega as DUAS convencoes lado a lado de proposito -- a pagina de "
     "revisao mostra o mesmo valor escrito em portugues e em ingles, e e essa diferenca que o dono "
     "precisa ver para conferir a frase. O 13o entrou na PR do instrumento de universo: "
     "`secao_de_idiomas.py`, que gera a secao do README sobre o que sai em ingles.",
     "sem previsao: script nao vai para o cliente, e o caminho que cobre isto e a revisao de codigo"),
    ("scripts/teste_sandbox.ps1", 1, "nao",
     "roteiro de PowerShell do teste em Windows Sandbox: PowerShell esta fora das duas linguagens que a "
     "varredura le, e o arquivo nao e entregue.",
     "sem previsao: mesmo motivo dos outros scripts"),
    ("tests/*.py", 91, "sim",
     "a propria suite. CARREGA convencao de proposito: `tests/test_formato.py` reproduz as quatro formas "
     "ANTIGAS para comparar com as novas, e `tests/test_formato_unico.py` tem as cenas da propria bateria "
     "de falsificacao escritas dentro. Nao vai para o cliente. O 61o entrou na PR da analise por nivel: "
     "`tests/test_frases_do_nivel.py`, a grade verbatim dela -- ela carrega o numero formatado em "
     "portugues DENTRO das frases congeladas, que e exatamente o que ela existe para prender. O 62o "
     "entrou na PR do rotulo de coluna por idioma: `tests/test_rotulos_por_idioma.py`, que nao carrega "
     "convencao de numero nenhuma e fica aqui pela mesma regra de familia dos outros sessenta e um. O "
     "63o entrou na PR D: `tests/test_texto_de_painel_por_idioma.py`, a grade congelada do texto de "
     "painel -- ela carrega o numero formatado em portugues DENTRO das folhas congeladas, pelo mesmo "
     "motivo da grade do nivel. O 64o entrou na PR do ANO: `tests/test_ano_nao_agrupa.py`, e ele "
     "carrega convencao de proposito e em dobro -- a do pseudo-idioma que agrupa sempre (o proprio "
     "instrumento) e as duas formas do ano derivadas dela. O 65o entrou no commit 1 da PR C: "
     "`tests/test_vazamento_de_portugues.py`, que carrega numero formatado em portugues dentro das "
     "cenas plantadas do proprio instrumento (`Registros analisados: 1.234` de um lado e "
     "`Records analyzed: 1,234` do outro) -- as duas convencoes escritas lado a lado sao o material "
     "de que a cena e feita. O 66o entrou na mesma PR: `tests/test_revisao_do_catalogo.py`, que "
     "carrega o ano nas DUAS convencoes (`nov/2.025` e `Nov/2,025`) porque e a forma agrupada que ele "
     "existe para proibir na pagina de revisao. O 67o entrou na PR da postura de canal: "
     "`tests/test_canal_do_banco.py`, que nao carrega convencao de numero nenhuma e fica aqui pela mesma "
     "regra de familia dos outros sessenta e seis. Dois entraram na PR do INSTANTE CARIMBADO e nenhum "
     "dos dois carrega convencao de numero: `tests/test_relogio_do_produto.py` escreve data em ISO "
     "(`date(2030, 6, 15)` e deslocamento em dias), que nao e convencao de idioma nenhuma, e "
     "`tests/test_dependencia_do_entregavel.py` carrega numero de VERSAO (`2.5.5`), que nao passa por "
     "formatacao de numero. Os DOZE da PR do instrumento de universo entram pela mesma regra de "
     "familia: `inventario_de_texto.py` (o universo e as gavetas), os seis `pinos_*.py` (um por "
     "superficie), `pseudo_idioma.py` (o motor extraido do teste do resumo) e os quatro casos novos. "
     "Nenhum deles carrega convencao de numero -- eles medem TEXTO --, e ficam aqui pela regra de "
     "familia, nao por carregarem convencao. O 82o entrou na PR do PERFIL REUSADO: "
     "`tests/test_instante_do_perfil_reusado.py`, que tambem nao carrega convencao de numero nenhuma "
     "-- ele escreve data em ISO (`date(2030, 6, 15)` e deslocamento em dias) e compara CONTAGEM "
     "inteira, nunca numero formatado --, e fica aqui pela mesma regra de familia dos outros oitenta "
     "e um. O 83o entrou na E2a do pos-passo 7: `tests/test_painel_html_por_idioma.py`, a "
     "testemunha de saida do painel exportado. Ela carrega numero formatado em portugues DENTRO "
     "dos nos congelados do DOM (`1.200 registros`, `240.551,34`), que e exatamente o que ela "
     "existe para prender -- e, como as outras grades congeladas desta familia, ela nao vai para o "
     "cliente. Os DOIS do ITEM 70 (a conferencia que reprovava por sorteio e o irmao dela, o "
     "carimbo de tempo) entram pela mesma regra de familia e nenhum dos dois carrega convencao de "
     "numero: `tests/recorte_sem_campo_variavel.py` so percorre estrutura e compara texto, e "
     "`tests/test_substring_sobre_campo_variavel.py` escreve digito HEXADECIMAL (`1001`, `dec0de`) e "
     "data em ISO (`2026-12-29T18:21:16.250004+00:00`) nas cenas sinteticas da propria bateria de "
     "falsificacao, e nenhuma das duas formas passa por formatacao de numero -- hexadecimal nao tem "
     "separador de milhar nem de decimal para escolher, e o ISO e justamente a forma que NAO e "
     "convencao de idioma nenhuma. Os DOIS do ITEM 69 (a gaveta CATALOGO) "
     "entram pela mesma regra de familia e tambem nao carregam convencao de numero nenhuma: "
     "`tests/testemunhas_do_gemeo.py` le a propria suite com `ast` e so compara TEXTO com TEXTO, e "
     "`tests/test_homonimia_da_gaveta_catalogo.py` compara CONTAGEM inteira -- quantos literais de "
     "cada lado --, nunca numero formatado. O 86o entrou na E2b do pos-passo 7: "
     "`tests/test_pacote_do_power_bi_por_idioma.py`, a testemunha de SAIDA do pacote do Power BI. Ela "
     "le o zip ENTREGUE, nos dois idiomas, e por isso carrega as ancoras de bloco do LEIA-ME em "
     "portugues (`Periodo das medidas: `, `Conteudo`) e o padrao da linha de contagem de medidas -- "
     "material de prova, que esta varredura acusaria --, e nao vai para o cliente.",
     "nao sai: a bateria e feita das cenas que ela mede, e o caso de equivalencia e feito da forma antiga"),
    ("tests/*.cjs", 1, "nao",
     "o EXTRATOR DE LITERAIS DA TELA, que a PR do instrumento de universo trouxe: ele chama o "
     "`@babel/parser` de `frontend/node_modules` -- o mesmo parser que COMPILA a tela -- e devolve "
     "cada literal com a linha e o papel estrutural. E instrumento de prova, nao vai para o cliente, "
     "e nao formata numero nenhum: ele so le a arvore e imprime JSON.",
     "nao sai: instrumento de prova nao e entregue, e o caminho que cobre isto e a revisao de codigo"),
    ("tests/fixtures/*.json", 3, "sim",
     "o dossie e a revisao congelados da 0.22 (DADO gravado, que tests/test_cofre_dossie.py prende byte "
     "a byte; eles contem `strftime` dentro do SQL gravado, e e assim que tem de ser) mais os vetores "
     "da gramatica do catalogo de mensagens, que sao cena sintetica e nao formatam numero nem data.",
     "nao sai: a fixture vale por ser byte a byte o que a 0.22 gravou, e o vetor por ser a cena"),
    # O CATALOGO DE MENSAGENS: dado, e por isso nao varrido. Ele nao formata nada -- o parser REJEITA
    # `{x, number}` e `{x, date}`, com canario nos dois runtimes em tests/test_catalogo_do_resumo.py --,
    # e o unico numero que o catalogo escreve por conta propria e a contagem de um plural, que sai por
    # `formato.inteiro` em `mensagens._render` e esta no INVENTARIO acima, com contagem.
    ("src/safe_analytics/catalogo/*.json", 2, "sim",
     "o catalogo de mensagens: DADO, e o `.json` nao e sufixo lido por esta varredura. Medido: ele nao "
     "carrega convencao de locale nenhuma, e nao poderia -- o parser rejeita formatacao embutida, e e "
     "esse o aceite (i) do passo 6.",
     "nao sai: catalogo e dado, e a convencao continua morando no modulo de formato. SAO DOIS desde a "
     "PR C (`pt-BR` e `en-US`), e a medida vale para os dois: nenhum carrega convencao de locale, e o "
     "parser continua rejeitando formatacao embutida nos dois."),
    ("tests/golden/*.txt", 54, "sim",
     "o golden dos TRINTA entregaveis. E TEXTO DE DOCUMENTO, e ele CONTEM numero formatado em "
     "portugues -- que e exatamente o ponto dele. Eram catorze ate a rodada 1 da auditoria da PR #13, "
     "quando os dez resumos executivos e os dois entregaveis da quinta base entraram; os quatro "
     "ultimos sao os da sexta base, a analise por campo comum. SAO QUARENTA E DOIS desde a PR C: os doze "
     "novos sao os resumos em `en-US`, um por base e por formato, e eles carregam numero formatado na "
     "convencao INGLESA (`1,400.00`, `+14,774.7%`) -- a outra metade do que esta varredura existe para "
     "ver, e que ate aqui nenhum arquivo comparado continha. Os SEIS novos sao o golden do PAINEL "
     "HTML da E2a, um por base: eles nao sao texto de documento e sim o TEXTO DO DOM do painel "
     "renderizado, gravado do sha de nascimento, e entram nesta mesma familia porque sao copia do "
     "que o entregavel imprime -- nao codigo, e nao vao para o cliente. Os SEIS ultimos sao o golden "
     "do LEIA-ME do pacote do Power BI da E2b, um por base: eles carregam numero formatado em "
     "portugues (a data de emissao e a contagem de medidas) pelo mesmo motivo dos outros, e entram "
     "nesta familia porque sao copia byte a byte do arquivo que o cliente abre dentro do zip.",
     "nao sai: o golden e feito do texto que se quer prender"),
    ("frontend/prova/*.mjs", 2, "nao",
     "o roteiro do ORACULO DE SAIDA da tela de auditoria: ele compila o JSX com esbuild e o renderiza "
     "com react-dom/server para medir o que a tela IMPRIME sob divergencia. Nao e entregue ao cliente "
     "(o pacote da interface sai de `frontend/src`) e, medido, ele nao monta numero nem data em lugar "
     "nenhum -- ele compara texto que o produto ja montou. O SEGUNDO entrou na E2a do pos-passo 7: "
     "`oraculo_do_painel.mjs`, que faz pelo painel exportado o que o da tela faz pela tela de "
     "auditoria -- compila o `painel.jsx` com esbuild e o renderiza com react-dom/server para ler "
     "o texto que o painel IMPRIME, sem navegador (o CI exclui o e2e de proposito). Pelo mesmo "
     "motivo do primeiro, ele nao e entregue e nao monta numero nem data.",
     "sai se o oraculo passar a formatar numero por conta propria, o que seria defeito dele"),
    ("launcher/*.cs", 2, "nao",
     "VAI PARA O CLIENTE (vira o SafeAnalytics.exe) e esta fora porque e C#, e a varredura le Python e "
     "JavaScript. Medido: os dois nao formatam numero nem data -- o launcher abre o navegador e confere "
     "integridade, e nada mais.",
     "passo 6 ou 7: se o launcher ganhar texto com numero, ele entra varrido junto com o catalogo"),
    ("frontend/vite.config.js", 1, "nao",
     "configuracao de compilacao da interface: decide entrada, saida e plugins, e esta fora de "
     "`frontend/src` de proposito. Medido: nenhuma convencao dentro.",
     "nao sai: configuracao de compilacao nao formata nada"),
    ("frontend/vite.painel.config.js", 1, "nao",
     "a mesma configuracao, para o painel exportado. Medido: nenhuma convencao dentro.",
     "nao sai: mesmo motivo"),
    ("frontend/index.html", 1, "nao",
     "HTML de montagem da interface: nao carrega codigo que formate.",
     "nao sai: HTML de montagem nao formata"),
    ("frontend/painel.html", 1, "nao",
     "o mesmo HTML de montagem, para o painel exportado: tambem nao carrega codigo que formate.",
     "nao sai: HTML de montagem nao formata"),
    ("frontend/public/tutorial.html", 1, "nao",
     "tutorial aberto no navegador: texto e imagem, sem codigo que formate.",
     "passo 7: entra junto com a traducao da interface"),
    ("frontend/src/styles.css", 1, "nao",
     "folha de estilo: `content:` de CSS mostra texto, e esta nao usa nenhum, e CSS nao formata numero.",
     "nao sai: CSS nao formata numero"),
    ("frontend/package.json", 1, "nao",
     "manifesto de dependencias do npm: nome de pacote, versao e script de compilacao, nunca formato.",
     "nao sai: manifesto nao carrega codigo"),
    ("frontend/package-lock.json", 1, "nao",
     "travamento de versoes gerado pelo npm, nao escrito a mao.",
     "nao sai: arquivo gerado"),
    ("*.md", 5, "nao",
     "documentacao do repositorio (README, CLAUDE, SECURITY, VALIDACAO e HASHES): prosa, nao codigo. A "
     "prosa CITA formato para explicar, e e isso que se quer dela.",
     "nao sai: documentacao cita formato para explicar"),
    ("brand/GUIA_DE_MARCA.md", 1, "nao",
     "guia de marca: documentacao de design, nao codigo, e nao vai para o cliente.",
     "nao sai: mesmo motivo da documentacao do repositorio"),
    ("brand/*.svg", 2, "nao",
     "os dois logotipos: caminhos vetoriais, sem texto dentro e sem codigo que formate.",
     "nao sai: nao carrega codigo"),
    (".github/workflows/testes.yml", 1, "nao",
     "configuracao do CI: nome de passo e comando a rodar, nunca convencao de locale.",
     "nao sai: configuracao de CI nao formata nada"),
    (".githooks/pre-commit", 1, "nao",
     "gancho de commit: duas linhas de shell que chamam o guarda de commit.",
     "nao sai: nao e codigo do produto"),
    (".gitattributes", 1, "nao",
     "fim de linha fixo para o golden, para um CR solto do documento nao virar quebra de linha.",
     "nao sai: nao e codigo"),
    (".gitignore", 1, "nao",
     "padroes de arquivo que o git ignora: nao e codigo e nao formata nada.",
     "nao sai: nao e codigo"),
    ("pyproject.toml", 1, "nao",
     "metadados do pacote: nome, versao, dependencias e a configuracao do pytest.",
     "nao sai: metadados nao formatam nada"),
    ("LICENSE", 1, "nao",
     "a licenca MIT, em ingles: texto juridico, que nao formata numero nem data.",
     "nao sai: licenca nao formata numero"),
)
ENTRADAS_FORA = 28


def _arquivos_fora() -> dict[str, str]:
    cobertos: dict[str, str] = {}
    for padrao, _, _, _, _ in FORA_DA_VARREDURA:
        for caminho in RAIZ.glob(padrao):
            if caminho.is_file():
                cobertos[caminho.relative_to(RAIZ).as_posix()] = padrao
    return cobertos


def test_os_numeros_da_particao_sao_exatos_e_nao_piso():
    """Numero narrado que divergiu do medido reprova nomeando os dois.

    Igualdade exata, nao piso: numero apresentado como exato sem nada que o sustente e a mesma classe
    de defeito do marcador do README, e esta serie ja o pagou tres vezes.
    """
    universo = _universo()
    medido = {
        "universo": len(universo),
        "varridos": len(set(fontes())),
        "fora": len(set(_arquivos_fora())),
        "binarios": len([n for n in universo if Path(n).suffix in SUFIXOS_BINARIOS]),
    }
    erradas = {chave: (medido[chave], PARTICAO_MEDIDA[chave]) for chave in PARTICAO_MEDIDA
               if medido[chave] != PARTICAO_MEDIDA[chave]}
    assert not erradas, (
        "numero da particao que nao fecha: "
        + ", ".join(f"{c}: medido {m}, escrito {e}" for c, (m, e) in sorted(erradas.items()))
    )
    assert len(FORA_DA_VARREDURA) == ENTRADAS_FORA, (
        f"a lista do que fica fora tem {len(FORA_DA_VARREDURA)} entrada(s) e esta escrito {ENTRADAS_FORA}"
    )


def test_cada_entrada_do_que_fica_fora_tem_contagem_exata_e_condicao_de_saida():
    """Entrada cuja contagem nao fecha reprova NOMEANDO o padrao.

    Sem isto, so o TOTAL era conferido -- e total fecha por acidente: `_arquivos_fora` devolve um
    dicionario por caminho, entao uma entrada que declarava seis arquivos e cobria cinco somava igual,
    porque outra entrada cobria o que faltava. Foi exatamente o que aconteceu com `*.md`, declarado 6 e
    medido 5, com o total fechando em 102 do mesmo jeito. Contagem que fecha por acidente e contagem
    que nao mede nada.
    """
    vistos = set()
    for padrao, quantos, carrega, motivo, saida in FORA_DA_VARREDURA:
        achados = sorted(c for c in RAIZ.glob(padrao) if c.is_file())
        assert len(achados) == quantos, (
            f"{padrao}: declarei {quantos} arquivo(s) e achei {len(achados)} ({[c.name for c in achados][:6]}). "
            "Contagem que nao fecha e afirmacao mais larga que o medido."
        )
        assert carrega in ("sim", "nao"), f"{padrao}: a coluna de 'carrega convencao' tem de ser sim ou nao"
        assert len(motivo) > 40, f"{padrao}: motivo curto demais"
        assert len(saida) > 20, f"{padrao}: sem condicao de saida escrita"
        assert padrao not in vistos, f"{padrao}: padrao repetido"
        vistos.add(padrao)

        # A declaracao de "carrega convencao" e conferida NOS DOIS SENTIDOS, e so para os arquivos que a
        # varredura SABE ler. Marca que nao descreve nada serve para calar surpresa.
        legiveis = [c for c in achados if c.suffix in SUFIXOS_LIDOS]
        if not legiveis:
            continue
        texto = {c.relative_to(RAIZ).as_posix(): c.read_text(encoding="utf-8", errors="replace") for c in legiveis}
        encontrou = varrer(texto)
        assert not encontrou.cega, f"{padrao}: {encontrou.motivo_da_cegueira}"
        com_convencao = sorted({o.arquivo for o in encontrou.ocorrencias})
        if carrega == "sim":
            assert com_convencao, (
                f"{padrao} esta declarado como carregando convencao de proposito e nao carrega nenhuma. A "
                "declaracao deixou de descrever o repositorio."
            )
        else:
            assert not com_convencao, (
                f"{padrao} esta declarado como NAO carregando convencao e passou a carregar: {com_convencao}. "
                "Decida agora: ou o arquivo entra varrido, ou a entrada passa a declarar que carrega."
            )


def test_a_particao_do_repositorio_e_total():
    """Todo arquivo versionado esta varrido ou declarado fora, e nada esta nos dois.

    Motivo esperado, se falhar: arquivo versionado que pode carregar convencao de locale e que ninguem
    varre nem declarou -- exatamente a posicao em que `capacidade.py` e `ficha.py` estavam no plano.
    """
    universo = _universo()
    assert len(universo) >= 150, f"so {len(universo)} arquivo(s) versionado(s); a enumeracao pode estar cega"
    varridos = set(fontes())
    fora = set(_arquivos_fora())
    binarios = {nome for nome in universo if Path(nome).suffix in SUFIXOS_BINARIOS}

    nos_dois = sorted((varridos & fora) - set(MODULOS_DE_FORMATO))
    assert not nos_dois, (
        f"arquivo(s) ao mesmo tempo varrido(s) e declarado(s) fora: {nos_dois}. A particao e exclusiva."
    )
    sobrando = sorted(set(universo) - varridos - fora - binarios)
    assert not sobrando, (
        "arquivo(s) versionado(s) que ninguem varre e ninguem declarou:\n"
        + "\n".join(f"  {nome}" for nome in sobrando)
        + "\n\nOu ele entra varrido (se e codigo), ou entra em FORA_DA_VARREDURA com contagem, motivo e "
          "condicao de saida."
    )
    assert len(varridos | fora | binarios) == len(universo), (
        f"a particao cobre {len(varridos | fora | binarios)} de {len(universo)} arquivos"
    )


def test_todo_sufixo_do_repositorio_esta_classificado():
    """Sufixo novo no repositorio reprova nomeando o sufixo.

    Sem este pino, o filtro de "pode carregar convencao" seria so a lista a mao mudada de lugar:
    bastaria um `.ts` novo para o universo encolher calado.
    """
    universo = _universo()
    sufixos = {Path(nome).suffix for nome in universo}
    conhecidos = set(SUFIXOS_LIDOS) | SUFIXOS_NAO_LIDOS | set(SUFIXOS_BINARIOS)
    desconhecidos = sorted(sufixos - conhecidos)
    assert not desconhecidos, (
        f"sufixo(s) que ninguem classificou: {desconhecidos}. Ou o sufixo e lido (SUFIXOS_LIDOS), ou nao "
        "e codigo (SUFIXOS_NAO_LIDOS), ou e binario (SUFIXOS_BINARIOS)."
    )
    for sufixo, quantos in SUFIXOS_BINARIOS.items():
        achados = [nome for nome in universo if Path(nome).suffix == sufixo]
        assert len(achados) == quantos, f"{sufixo}: declarei {quantos} e achei {len(achados)}"


def test_todo_sufixo_lido_com_arquivo_no_repositorio_tem_canario_e_piso():
    """Sufixo lido sem canario e sufixo que pode sair da varredura em silencio.

    Este e o pino que a varredura de rotulo so ganhou na rodada 7, depois de a busca adversarial medir
    que declarar `.js` como "sem literal" apagava cinco arquivos de producao sem nada ficar vermelho.
    """
    universo = set(fontes())
    por_sufixo: dict[str, list[str]] = {}
    for nome in universo:
        por_sufixo.setdefault(Path(nome).suffix, []).append(nome)
    com_canario = {Path(arquivo).suffix for arquivo, _ in CANARIOS}
    varredura = varrer(fontes())
    assert not varredura.cega, varredura.motivo_da_cegueira
    rende = {Path(o.arquivo).suffix for o in varredura.ocorrencias}
    for sufixo, arquivos in sorted(por_sufixo.items()):
        if sufixo not in rende:
            # Sufixo que nao rende ocorrencia nenhuma nao tem o que ancorar, e a ausencia e MEDIDA aqui,
            # nao escrita por arquivo: no dia em que ele render, a exigencia de canario aparece sozinha.
            assert sufixo in SUFIXO_SEM_OCORRENCIA, (
                f"{sufixo}: {len(arquivos)} arquivo(s) lido(s), nenhuma ocorrencia e nenhuma declaracao. "
                f"Ou ele ganha canario, ou entra em SUFIXO_SEM_OCORRENCIA com o motivo medido."
            )
            assert len(SUFIXO_SEM_OCORRENCIA[sufixo]) > 40, f"{sufixo}: motivo curto demais"
            assert sufixo in PISO_POR_SUFIXO, f"{sufixo}: sem piso proprio"
            assert len(arquivos) >= PISO_POR_SUFIXO[sufixo]
            continue
        assert sufixo not in SUFIXO_SEM_OCORRENCIA, (
            f"{sufixo}: declarado sem ocorrencia e rendendo ocorrencia. A declaracao deixou de descrever o "
            "repositorio, e marca que nao descreve nada serve para calar surpresa."
        )
        assert sufixo in com_canario, (
            f"{sufixo}: {len(arquivos)} arquivo(s) lido(s) e nenhum canario. Declarar este sufixo como nao "
            f"lido apagaria {arquivos[:3]} da varredura sem nada ficar vermelho."
        )
        assert sufixo in PISO_POR_SUFIXO, f"{sufixo}: sem piso proprio"
        assert len(arquivos) >= PISO_POR_SUFIXO[sufixo], (
            f"{sufixo}: {len(arquivos)} arquivo(s), piso {PISO_POR_SUFIXO[sufixo]}"
        )
    assert not (set(SUFIXOS_LIDOS) & SUFIXOS_NAO_LIDOS), "sufixo lido e nao lido ao mesmo tempo"


def test_todo_canario_aponta_para_arquivo_e_forma_que_existem():
    """Canario para arquivo que sumiu nao protege nada e ainda parece protecao."""
    varredura = varrer(fontes())
    assert not varredura.cega, varredura.motivo_da_cegueira
    for arquivo, forma in CANARIOS:
        assert (RAIZ / arquivo).exists(), f"canario em {arquivo}, que nao existe"
        assert forma in FORMAS, f"canario com forma {forma!r}, que nao esta em FORMAS"
        assert any(o.arquivo == arquivo and o.forma == forma for o in varredura.ocorrencias), (
            f"canario {arquivo}:{forma} nao foi achado"
        )
    # E cada FORMA que existe no repositorio tem de ter pelo menos um canario OU estar declarada como
    # ausente: forma sem nenhuma ancora e forma que pode parar de funcionar em silencio.
    achadas = {o.forma for o in varredura.ocorrencias}
    ancoradas = {forma for _, forma in CANARIOS}
    sem_ancora = sorted(achadas - ancoradas)
    assert not sem_ancora, (
        f"forma(s) que existem no repositorio e nao tem canario: {sem_ancora}. Se a expressao regular "
        "delas quebrar, as ocorrencias somem e a guarda fica verde."
    )


# Que caso da bateria prova cada forma. Escrito, e conferido NOS DOIS SENTIDOS: forma sem caso reprova,
# e caso que aponta para forma que nao existe tambem. A versao anterior disto casava o nome da forma
# com o nome do caso por prefixo, e "arredonda e troca" nao casava com "str(round(...)) novo" -- o
# teste reprovava por ter escolhido mal a comparacao, nao por faltar caso.
CASO_POR_FORMA = {
    TROCA_TRIPLA: "troca tripla nova, nao declarada",
    TROCA_DECIMAL: "troca de decimal nova, nao declarada",
    TROCA_MILHAR: "troca de milhar nova, nao declarada",
    AGRUPAMENTO: "agrupamento novo, nao declarado",
    ARREDONDA_E_TROCA: "str(round(...)) novo, nao declarado",
    STRFTIME: "strftime novo, nao declarado",
    DATA_EM_FSTRING: "data em f-string nova, nao declarada",
    TO_LOCALE_STRING: "toLocaleString novo, nao declarado",
    INTL_NUMERO: "Intl.NumberFormat novo, nao declarado",
    INTL_DATA: "Intl.DateTimeFormat novo, nao declarado",
    LOCALE_COMPARE: "localeCompare novo, nao declarado",
}


def test_toda_forma_declarada_tem_caso_na_bateria():
    """Forma sem caso de falsificacao e forma que ninguem sabe se funciona."""
    nomes = {nome for nome, _, _ in BATERIA}
    sem_caso = sorted(set(FORMAS) - set(CASO_POR_FORMA))
    assert not sem_caso, f"forma(s) sem caso declarado: {sem_caso}"
    orfaos = sorted(forma for forma, caso in CASO_POR_FORMA.items() if caso not in nomes)
    assert not orfaos, f"forma(s) apontando para caso que nao existe na bateria: {orfaos}"
    assert set(CASO_POR_FORMA) == set(FORMAS), "a tabela de casos e as formas divergiram"
    assert len(FORMAS) == 11, f"{len(FORMAS)} formas; o relatorio e o corpo da PR citam este numero"


def test_o_que_a_varredura_nao_ve_esta_declarado_com_caso_executavel():
    """FURO DECLARADO: cada cena que escapa, AFIRMADA como nao detectada hoje.

    Afirmar a cegueira e melhor do que escrever que ela existe, por dois motivos: prova que a medicao
    foi feita, e fica vermelho no dia em que a varredura passar a ver a cena -- e ai o furo sai da lista
    em vez de ficar mentindo.
    """
    assert len(FORA_DO_ALCANCE) == 4, f"{len(FORA_DO_ALCANCE)} furos; o relatorio cita este numero"
    for titulo, motivo, saida in FORA_DO_ALCANCE:
        assert len(motivo) > 60, f"{titulo}: motivo curto demais"
        assert len(saida) > 20, f"{titulo}: sem condicao de saida escrita"

    fundo = _fundo()
    base = guarda_reprova(fundo, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO)
    assert base.motivo == PASSA, f"o fundo da bateria deixou de passar: {base}"

    # 1. Separador montado em variavel.
    cena = _fundo({"fuga.py": 'sep = ","\ntexto = f"{x:.2f}".replace(".", sep)\n'})
    assert guarda_reprova(cena, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO).motivo == PASSA, (
        "a varredura passou a ver separador em variavel; tire este furo da lista"
    )
    # 2. Formatacao por `%`. E, no mesmo caso, a medicao do que NAO escapa: `.format` com chave de
    #    agrupamento E detectado, e por isso ele nao esta no furo.
    cena = _fundo({"fuga.py": 'texto = "%.2f" % x\n'})
    assert guarda_reprova(cena, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO).motivo == PASSA, (
        "a varredura passou a ver a formatacao por `%`; tire este furo da lista"
    )
    cena = _fundo({"pego.py": 'texto = "{:,.2f}".format(x)\n'})
    assert guarda_reprova(cena, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO).motivo == NAO_DECLARADA, (
        "a varredura deixou de ver `.format` com chave de agrupamento; se isso foi de proposito, ele "
        "precisa entrar no furo declarado"
    )
    # 3. Aspa simples no lugar de aspa dupla.
    cena = _fundo({"fuga.py": "texto = f'{x:.2f}'.replace('.', ',')\n"})
    assert guarda_reprova(cena, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO).motivo == PASSA, (
        "a varredura passou a ver aspa simples; tire este furo da lista"
    )
    # 4. `toLocaleString` por indireta.
    cena = _fundo({"fuga.js": "const f = Number.prototype.toLocaleString;\nconst t = f.call(x, 'pt-BR');\n"})
    assert guarda_reprova(cena, canarios=FUNDO_CANARIOS, inventario=FUNDO_INVENTARIO).motivo == PASSA, (
        "a varredura passou a ver chamada por referencia; tire este furo da lista"
    )


# ================================================================================================
# OS SITIOS QUE DESLIGAM O AGRUPAMENTO DE MILHAR, inventariados por `ast` e pinados POR MODULO
#
# POR QUE ISTO ENTRA AQUI. A decisao do dono de 2026-12-15 poe o agrupamento de milhar na CONVENCAO DO
# IDIOMA: `en-US` agrupa sempre, inclusive onde o `pt-BR` nao agrupa. O mecanismo e uma porta so
# (`Convencao.agrupa_sempre`, honrada dentro de `formato.agrupamento`) e NENHUM dos sitios que passam
# `milhar=False` muda. Esse "nenhum" e a parte que precisa de prova: a tentacao seguinte e "aproveitar
# a viagem" e tirar um `milhar=False` que parece descuido -- e cada um deles e uma forma antiga
# reproduzida caractere por caractere, com caso de equivalencia proprio em `tests/test_formato.py`.
#
# E SAO TRES ESTADOS DESDE ESTA PR, NAO DOIS -- e e por isso que este bloco ganhou uma terceira tabela.
# `milhar=False` colapsava DUAS INTENCOES, e a porta acima tratava as duas como a primeira:
#
#   (1) "a forma antiga DESTE SITIO nao agrupava" -- grandeza, que a convencao do idioma sobrepoe DE
#       PROPOSITO em `en-US`. Continua `False`, e nenhum desses sitios muda;
#   (2) "agrupar isto estaria errado em QUALQUER idioma" -- o ano, que nao e grandeza. Passa a ser
#       `formato.NUNCA`, que nenhuma convencao sobrepoe.
#
# AS DUAS FICAM PINADAS SEPARADAS, pelo mesmo motivo que `formato` e `mensagens` ja ficavam: somar as
# duas num pino so e exatamente o colapso que o produto cometeu. Com as tabelas separadas, um sitio que
# TROCA de sentido aparece como duas linhas se movendo em direcoes opostas, e nao como total parado.
#
# A MEDIDA DIVERGE DO PLANO, e a divergencia e o achado desta rodada:
#
#   - O plano do passo 7 diz "21 sitios" e lista "report 7, evidence 4, audit_checks 3, nivel 2,
#     acompanhamento 1, capacidade 1, ficha 1, joins 1", que SOMA 20. As duas coisas estao certas por
#     criterios diferentes: `audit_checks.py:316` tem DUAS chamadas na mesma linha. Por LINHA sao 3;
#     por CHAMADA sao 4, e 21 e a conta por chamada.
#   - `grep -c milhar=False` sobre `src/safe_analytics` devolve 23, e nao 21: dois COMENTARIOS
#     (`report.py:163`, `acompanhamento.py:121`) e uma DOCSTRING (`formato.py:156`) citam a forma. Um
#     pino sobre `grep` seria um pino sobre prosa -- escrever um comentario novo o reprovaria.
#
# Por isso o inventario e derivado por `ast` e a unidade e a CHAMADA. Comentario e docstring nao sao
# sitio, e linha nao e unidade: as duas chamadas de `audit_checks.py:316` sao dois sitios.
FUNCOES_COM_MILHAR = ("numero", "percentual", "inteiro")

# AS DUAS FAMILIAS, e elas sao coisas diferentes -- misturar as duas foi o primeiro estado deste
# inventario, e a medida o reprovou nomeando dois arquivos:
#
#   `formato.<f>(..., milhar=False)`   -- o SITIO QUE ESCREVE o numero. Sao os 21 que nao podem mudar,
#                                         porque a forma antiga de cada um nunca agrupava. O
#                                         `agrupa_sempre` do idioma os alcanca por construcao: ele mora
#                                         DENTRO de `formato.numero`.
#   `mensagens.<f>(..., milhar=False)` -- a ESPECIFICACAO gravada no cofre, que nasceu no passo 7. Ela
#                                         nao escreve numero nenhum: `mensagens._render_numero` repassa
#                                         o `milhar` dela a `formato.numero`, e e la que a convencao do
#                                         idioma entra. Sao seis, e o portugues delas e o de 5754e46.
#
# As duas sao pinadas, separadas pelo MODULO da chamada. Sem a separacao, uma especificacao nova somaria
# aos 21 e a pergunta "algum sitio de formatacao mudou?" deixaria de ter resposta.
SITIOS_SEM_MILHAR = {
    "acompanhamento.py": 1,
    "audit_checks.py": 4,
    "capacidade.py": 1,
    # A E2b: a contagem de medidas do LEIA-ME do pacote do Power BI. Ate `b7b0df1` ela era
    # `f"Medidas incluidas: {len(measures)}."` -- `str()` do Python, que nao tem convencao de idioma
    # nenhuma e por isso nem aparecia nesta particao. Em portugues as duas formas escrevem o MESMO
    # texto (o conjunto de medidas e fechado: nove no maximo), e e por isso que o LEIA-ME sai byte a
    # byte igual ao da ancora; `milhar=False` deixa a convencao do idioma com a ultima palavra.
    "exportacao.py": 1,
    # `evidence.py` SAIU desta tabela na E3a, e a ausencia e o fato: os quatro
    # `formato.numero(..., milhar=False)` dele (a nota de aptidao em dois sitios, o percentual de
    # completude e o de cobertura) viraram `mensagens.numero(..., milhar=False)` -- eles deixaram de
    # ESCREVER o numero e passaram a GRAVAR a especificacao dele. Eles nao sumiram: mudaram de
    # familia, e aparecem em `ESPECIFICACOES_SEM_MILHAR` logo abaixo. As duas tabelas se movem juntas,
    # em direcoes opostas, e e essa a razao de elas serem duas.
    "ficha.py": 1,
    "joins.py": 1,
    # 2 -> 1 na PR A2: `nivel._comma` deixou de chamar `formato.numero` (ele devolve ESPECIFICACAO, e
    # a escolha de agrupamento foi junto, para a linha de `ESPECIFICACOES_SEM_MILHAR` logo abaixo). O
    # que sobra em `nivel.py` e o `preview_level`, que formata o percentual da previa da tela.
    "nivel.py": 1,
    "report.py": 7,
}
# 20 -> 16: os quatro de `evidence.py`, que mudaram de familia e nao de existencia.
# 16 -> 17 na E2b: a contagem de medidas do LEIA-ME, que ANTES nao estava em particao nenhuma --
# ela saia por `str()`. Numero que entra nesta tabela e numero que passou a ter escolha de
# agrupamento declarada, e nao numero novo no produto.
TOTAL_SEM_MILHAR = 17

# As ESPECIFICACOES que gravam "este numero nao agrupa", medidas. Cada uma reproduz uma forma de
# 5754e46 que escrevia o numero com `str()` ou com f-string sem agrupamento:
#   negocio.py: a contagem de categorias (`{len(rows)}`), os registros e os meses do limite de meses
#               incompletos (`{period['linhas_excluidas']}`, `{len(...)}`) e o ANO do rotulo de mes;
#   report.py:  o ANO das duas pontas da janela do periodo;
#   sigilo.py:  o minimo de grupo e o total de linhas ocultadas da nota de protecao (`{minimum}` e
#               `{total}` na forma antiga);
#   nivel.py:   as QUATRO da analise por nivel, que entraram na PR A2 -- `_comma` (o coeficiente, que
#               reproduz `str(round(v, 2))`, sem agrupamento e com uma casa no minimo) e as tres
#               contagens de lugares do `o_que` (`{count}`, `{places}` e `{MIN_RANK_RECORDS}`, que
#               eram `str(int)` na forma antiga). As DUAS linhas se movem juntas: a de cima perdeu um
#               sitio de FORMATACAO e esta ganhou quatro de ESPECIFICACAO, e a unidade de cada uma
#               esta escrita no nome.
#   A PR D ACRESCENTOU QUATRO, e cada um pelo mesmo motivo de sempre -- numero que nao e grandeza e
#               nao agrupa: `indicadores.py` ganhou UM (o ANO da janela da comparacao, pela mesma forma
#               de `negocio._month`); `negocio.py` subiu de 4 para 6 (a ESCALA da nota, que era
#               `f"de {_num_texto(top)}"` gravado, e o HORIZONTE da projecao, que era
#               `{projecao.HORIZON}` dentro da f-string do titulo); `nivel.py` subiu de 4 para 5 (o
#               MINIMO de registros do ranking, que era `{MIN_RANK_RECORDS}` dentro do titulo).
#   E A PR DO ANO TIROU QUATRO: os quatro sitios que gravavam o ANO sairam desta tabela e entraram na
#               de `NUNCA`, logo abaixo -- `indicadores.py` zerou (o ano da janela da comparacao era o
#               unico), `negocio.py` desceu de 6 para 5 (o ano de `_month`) e `report.py` zerou (as duas
#               pontas da janela do periodo). AS DUAS TABELAS SE MOVEM JUNTAS, em direcoes opostas, e
#               o total por nome de funcao nao muda: nenhum sitio nasceu nem morreu nesta PR, quatro
#               MUDARAM DE SENTIDO.
#   E A E3a ACRESCENTOU SEIS, todos do texto que o dossie GRAVA, e todos pelo mesmo motivo de sempre
#               -- numero que a f-string interpolava CRU nao agrupa: `evidence.py` ganhou CINCO (a nota
#               de aptidao do criterio, o percentual de completude e o de cobertura da aptidao, a
#               contagem de meses do criterio temporal e as contagens de `_contagem`, que e a auxiliar
#               por onde passam a sustentacao, a reproducao, as dimensoes e a leitura de `_caution`) e
#               `audit.py` ganhou UM (as contagens do detalhe da trilha, que `_numero_do_detalhe`
#               monta para linhas, colunas, versao, pontos e paineis).
#               A UNIDADE AQUI E A CHAMADA A AUXILIAR, e nao o campo: `evidence._contagem` e
#               `audit._numero_do_detalhe` sao chamadas UMA VEZ cada no fonte e servem a varios
#               campos, e e por isso que seis chamadas cobrem dezenas de numeros gravados.
ESPECIFICACOES_SEM_MILHAR = {"negocio.py": 5, "nivel.py": 5, "sigilo.py": 2,
                             "evidence.py": 5, "audit.py": 1}
# 12 -> 18: os quatro de `evidence.py` que mudaram de familia, mais um de `evidence.py` e um de
# `audit.py` que nasceram na E3a. O total das DUAS familias nao se move por causa da mudanca de
# familia (16 + 18 = 34 contra 20 + 12 = 32): os DOIS que entram sao os que nasceram.
TOTAL_DE_ESPECIFICACOES_SEM_MILHAR = 18

# O TERCEIRO ESTADO: as especificacoes que NAO AGRUPAM EM IDIOMA NENHUM. Sentido (2).
#
# Sao os quatro sitios do ANO, e so eles -- `negocio._month`, as duas pontas de
# `report._janela_do_periodo` e `indicadores._mes`. Os tres primeiros carregam a regra escrita no
# proprio sitio desde antes desta PR ("`2.024` nao e ano em lingua nenhuma"), e o caminho ingles nao a
# honrava: medido pela PR C, o ano saia `Jan/2,025` no documento entregue.
#
# A CONTAGEM E POR CHAMADA, como nas outras duas: `report._janela_do_periodo` escreve o ano do inicio e
# o do fim em chamadas separadas, entao ele conta DOIS. Por funcao seriam tres sitios, e e por isso que
# a unidade esta escrita aqui -- "tres sitios do ano" e "quatro chamadas do ano" sao as duas verdadeiras,
# por criterios diferentes, e esta tabela e a de chamadas.
ESPECIFICACOES_QUE_NUNCA_AGRUPAM = {"indicadores.py": 1, "negocio.py": 1, "report.py": 2}
TOTAL_DE_ESPECIFICACOES_QUE_NUNCA_AGRUPAM = 4

# E A FAMILIA DE `formato` NAO TEM NENHUM, e o vazio e DECLARADO em vez de omitido.
#
# Nenhuma chamada `formato.<f>(..., milhar=formato.NUNCA)` existe no produto: todo numero que nao e
# grandeza passa pela ESPECIFICACAO (o ano e gravado, nao escrito em linha). Declarar o vazio e o que
# torna uma entrada futura visivel -- sem esta linha, o primeiro sitio direto com `NUNCA` entraria sem
# ninguem decidir nada, e a pergunta "por que este numero nao e grandeza?" nunca seria feita.
#
# A varredura que o mede e a MESMA das outras tres, e a bateria sintetica prova que ela ENXERGA o
# estado novo -- vazio medido por instrumento cego e indistinguivel de vazio de verdade, e essa classe
# de defeito ja custou rodada nesta serie.
SITIOS_QUE_NUNCA_AGRUPAM: dict[str, int] = {}


def _casa_estado(no, estado) -> bool:
    """O no do argumento `milhar` e exatamente `estado`? Uma regra so para os tres estados.

    `True` e `False` sao CONSTANTE literal. `formato.NUNCA` e reconhecido pelo NOME do atributo, e nao
    pelo texto `"nunca"`: a constante e a porta, e um sitio que escrevesse o literal passaria por fora
    dela. Esse caminho nao fica sem prova -- `formato.agrupamento` aceita o texto, e e por isso que o
    inventario NAO o conta: a tabela mede quem passou pela porta, e um sitio com o literal cru
    apareceria como sitio que sumiu, que e exatamente o alarme certo.
    """
    import ast

    if estado == formato.NUNCA:
        return isinstance(no, ast.Attribute) and no.attr == "NUNCA"
    return isinstance(no, ast.Constant) and no.value is estado


def _sitios_por_milhar(modulo: str, estado, raiz: Path | None = None) -> dict[str, int]:
    """Toda CHAMADA a `<modulo>.numero`/`percentual`/`inteiro` que passa `milhar=<estado>`, por arquivo.

    `estado` e um dos tres de `formato.MILHAR`. Veja `_casa_estado` para como cada um e reconhecido.

    O MODULO DA CHAMADA E PARTE DA CHAVE, e isso foi MEDIDO: a primeira versao desta funcao casava
    pelo NOME da funcao e mais nada, entao `mensagens.numero(n, 0, milhar=False)` -- que e
    ESPECIFICACAO, e nao formatacao -- somava aos sitios de `formato`, e a varredura reprovou
    nomeando `negocio.py` e `report.py`. Contagem certa sobre o conjunto errado, de novo.

    `raiz` existe para a bateria: a mesma funcao classifica a cena sintetica, e nao uma regra parecida
    escrita ao lado dela. Bateria com regra propria prova o comportamento de uma guarda que nao existe
    em producao.
    """
    import ast

    pasta = raiz if raiz is not None else RAIZ / "src" / "safe_analytics"
    achados: dict[str, int] = {}
    for caminho in sorted(pasta.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call) or not isinstance(no.func, ast.Attribute):
                continue
            if no.func.attr not in FUNCOES_COM_MILHAR:
                continue
            if not (isinstance(no.func.value, ast.Name) and no.func.value.id == modulo):
                continue
            for palavra in no.keywords:
                if palavra.arg == "milhar" and _casa_estado(palavra.value, estado):
                    achados[caminho.name] = achados.get(caminho.name, 0) + 1
    return achados


def _sitios_sem_milhar(modulo: str = "formato", raiz: Path | None = None) -> dict[str, int]:
    """As chamadas com `milhar=False`: o sentido (1), que e o estado de longe mais citado."""
    return _sitios_por_milhar(modulo, False, raiz)


def test_os_sitios_que_desligam_o_agrupamento_sao_exatos_por_modulo():
    """Sitio que entra ou sai reprova NOMEANDO o modulo. Nao e piso: igualdade por modulo e no total.

    Motivo esperado, se falhar: alguem acrescentou ou tirou um `milhar=False`. Tirou, e um numero do
    relatorio em portugues acabou de ganhar separador de milhar -- `1234,5` virou `1.234,5`, e a forma
    antiga daquele sitio deixou de ser reproduzida. Acrescentou, e um numero perdeu o agrupamento.

    Nos dois casos a decisao e escrita: atualize o pino no mesmo commit e diga no corpo da PR qual
    numero do relatorio muda.
    """
    medido = _sitios_sem_milhar("formato")
    assert medido == SITIOS_SEM_MILHAR, (
        f"os sitios que desligam o agrupamento mudaram: medido {medido}, declarado "
        f"{SITIOS_SEM_MILHAR}"
    )
    assert sum(medido.values()) == TOTAL_SEM_MILHAR == sum(SITIOS_SEM_MILHAR.values()), (
        f"{sum(medido.values())} sitios e esta declarado {TOTAL_SEM_MILHAR}"
    )
    # E o universo nao colapsou: o inventario tem de ter achado modulo de verdade.
    # 8 -> 7: `evidence.py` saiu desta familia na E3a (veja a nota de SITIOS_SEM_MILHAR).
    # 7 -> 8 na E2b: `exportacao.py` entrou, pelo motivo escrito la.
    assert len(medido) == 8, f"{len(medido)} modulo(s) com sitio; a derivacao pode ter parado de achar"


def test_as_especificacoes_que_nao_agrupam_sao_exatas_por_modulo():
    """A OUTRA FAMILIA, pinada pela mesma regra: a ESPECIFICACAO que grava "este numero nao agrupa".

    Ela nao e sitio de formatacao -- `mensagens._render_numero` e quem chama `formato`, e e la que a
    convencao do idioma entra --, mas ela escolhe o agrupamento do portugues, entao uma a mais ou a
    menos muda numero entregue do mesmo jeito.

    Motivo esperado, se falhar: um `args` gravado passou a ligar (ou desligar) o agrupamento. Desligar
    reproduz uma forma antiga que nao agrupava; ligar muda `1000` para `1.000` num texto entregue.
    """
    medido = _sitios_sem_milhar("mensagens")
    assert medido == ESPECIFICACOES_SEM_MILHAR, (
        f"as especificacoes sem agrupamento mudaram: medido {medido}, declarado "
        f"{ESPECIFICACOES_SEM_MILHAR}"
    )
    assert sum(medido.values()) == TOTAL_DE_ESPECIFICACOES_SEM_MILHAR, (
        f"{sum(medido.values())} especificacoes e esta declarado {TOTAL_DE_ESPECIFICACOES_SEM_MILHAR}"
    )
    # E AS DUAS FAMILIAS NAO SE MISTURAM: nenhum arquivo e contado nas duas pela mesma chamada. O
    # controle e direto -- a soma delas tem de ser a contagem por NOME de funcao, que e o que a
    # versao anterior desta varredura media e que lhe custou o reprovado.
    assert _chamadas_que_nao_agrupam_por_nome() == TOTAL_SEM_MILHAR + TOTAL_DE_ESPECIFICACOES_SEM_MILHAR, (
        f"a contagem por NOME de funcao deu {_chamadas_que_nao_agrupam_por_nome()} e as duas familias "
        f"somam {TOTAL_SEM_MILHAR + TOTAL_DE_ESPECIFICACOES_SEM_MILHAR}. Se elas nao fecham, ha uma "
        "terceira familia (outro modulo com uma funcao de mesmo nome) que ninguem declarou."
    )


def _chamadas_que_nao_agrupam_por_nome(estado=False) -> int:
    """Quantas chamadas passam `milhar=<estado>`, contadas SO pelo nome da funcao, sem olhar o modulo.

    E o controle das tabelas por modulo: se elas nao somam isto, ha uma familia que ninguem declarou.
    """
    import ast

    total = 0
    for caminho in sorted((RAIZ / "src" / "safe_analytics").glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
                    and no.func.attr in FUNCOES_COM_MILHAR):
                continue
            if any(palavra.arg == "milhar" and _casa_estado(palavra.value, estado)
                   for palavra in no.keywords):
                total += 1
    return total


# A SOMA DOS DOIS SENTIDOS, medida em `d7c797c` -- o head em que `milhar=False` era o unico estado e
# os quatro sitios do ano estavam dentro dele. ELA NAO MUDA NESTA PR, e e isso que o caso abaixo
# afirma: nenhuma chamada nasceu nem morreu, quatro trocaram de sentido.
#
# O NUMERO VEM DE UMA MEDIDA E NAO DE UMA SOMA DECLARADA: ele e a contagem por nome que a versao
# anterior deste bloco pinava em 36, e os quatro pinos por modulo abaixo dele tem de fecha-la.
CHAMADAS_QUE_NAO_AGRUPAM_EM_D7C797C = 36

# E AS QUE NASCERAM DEPOIS DELE, em tabela SEPARADA e com motivo por entrada.
#
# O numero historico FICA onde esta, correto sobre `d7c797c`: trocar o 36 em silencio apagaria o
# registro de que a soma daquela PR nao se moveu, que e a afirmacao que ele existe para fazer. Chamada
# que nasce depois entra aqui, nomeada, e o caso soma as duas -- e o mesmo contrato do pino de era do
# golden, em que digesto historico fica e digesto novo vai para tabela propria.
CHAMADAS_QUE_NAO_AGRUPAM_DEPOIS_DE_D7C797C = {
    "evidence.py": (1, "a E3a: a contagem de meses do criterio de abrangencia temporal passou a ser "
                       "especificacao. A f-string de `d5180c8` interpolava o valor CRU (`1032 meses`, "
                       "nao `1.032 meses`), entao a especificacao dela nasce sem agrupamento -- e o "
                       "ramo de plural do catalogo usa `{num_meses}` e nao `#` pelo mesmo motivo"),
    "audit.py": (1, "a E3a: `_numero_do_detalhe` monta a especificacao das contagens do detalhe da "
                    "trilha (linhas, colunas, versao, pontos, paineis), e `_describe` sempre as "
                    "interpolou cruas -- `formato.inteiro` ali mudaria o portugues da secao 11 de "
                    "todo dossie"),
    "exportacao.py": (1, "a E2b: a contagem de medidas do LEIA-ME do pacote do Power BI. Ela JA era "
                         "escrita antes -- por `str()` dentro de uma f-string, que nao passa por "
                         "`formato` e por isso nao estava em particao nenhuma --, e nesta PR ela "
                         "entrou no inventario com a escolha declarada. Em portugues o texto sai "
                         "igual (o conjunto de medidas e fechado: nove no maximo, e nenhuma convencao "
                         "agrupa um digito), entao o golden do LEIA-ME nao se move"),
}


def test_os_tres_estados_de_milhar_sao_uma_particao_total():
    """A PARTICAO TOTAL sobre os tres estados, e o controle de que esta PR nao criou nem matou sitio.

    O QUE ELA PEGA, e e o conserto do pino anterior: ele somava DUAS familias (`formato` e `mensagens`)
    de UM estado so, entao um sitio que trocasse `False` por `NUNCA` fazia o total DESCER e o pino
    reprovava por um numero que nao descrevia nada -- "sumiu um sitio" quando o que houve foi "um sitio
    mudou de sentido". Com os tres estados somados, a troca de sentido mantem o total e move duas
    linhas, que e a forma certa de ver o que esta PR fez.

    Motivo esperado, se falhar: ou uma chamada nova entrou (e ai o total sobe e a decisao e "de que
    sentido ela e"), ou uma sumiu (e ai um numero do relatorio em portugues mudou), ou um sitio passou
    a escrever o literal `"nunca"` em vez de `formato.NUNCA` e saiu das tabelas por fora da porta.
    """
    medido = {
        "False": _chamadas_que_nao_agrupam_por_nome(False),
        "NUNCA": _chamadas_que_nao_agrupam_por_nome(formato.NUNCA),
    }
    declarado = {
        "False": TOTAL_SEM_MILHAR + TOTAL_DE_ESPECIFICACOES_SEM_MILHAR,
        "NUNCA": sum(SITIOS_QUE_NUNCA_AGRUPAM.values()) + TOTAL_DE_ESPECIFICACOES_QUE_NUNCA_AGRUPAM,
    }
    assert medido == declarado, (
        f"a particao dos estados de `milhar` mudou: medido {medido}, declarado {declarado}"
    )
    esperado = (CHAMADAS_QUE_NAO_AGRUPAM_EM_D7C797C
                + sum(quanto for quanto, _motivo in CHAMADAS_QUE_NAO_AGRUPAM_DEPOIS_DE_D7C797C.values()))
    for arquivo, (quanto, motivo) in sorted(CHAMADAS_QUE_NAO_AGRUPAM_DEPOIS_DE_D7C797C.items()):
        assert quanto > 0 and len(motivo) > 80, f"{arquivo}: entrada sem numero ou sem motivo"
    assert sum(medido.values()) == esperado, (
        f"a soma dos dois sentidos deu {sum(medido.values())} e em `d7c797c` eram "
        f"{CHAMADAS_QUE_NAO_AGRUPAM_EM_D7C797C}. Esta PR nao cria nem mata chamada -- ela so move "
        "quatro de um sentido para o outro. Se o total mudou, a mudanca e OUTRA e precisa ser dita."
    )
    # E O TERCEIRO ESTADO NAO E VAZIO: um pino de particao em que um dos lados e zero nao discrimina
    # nada, e foi um lado vazio nao afirmado que deixou esta serie com guarda cega mais de uma vez.
    assert medido["NUNCA"] > 0, (
        "nenhuma chamada passa `formato.NUNCA`; o conserto do ano saiu do produto e a regra escrita "
        "nos tres sitios ('`2.024` nao e ano em lingua nenhuma') voltou a nao ser cumprida em `en-US`"
    )
    # E A PROPRIA VARREDURA ENXERGA OS DOIS ESTADOS NO MESMO FONTE: sem isto, "NUNCA = 4" poderia ser
    # a contagem de uma varredura que confunde os dois e conta `False` duas vezes.
    assert set(_sitios_por_milhar("mensagens", formato.NUNCA)) \
        & set(_sitios_por_milhar("mensagens", False)) == {"negocio.py"}, (
        "`negocio.py` deixou de ter chamadas dos DOIS sentidos; era o unico modulo que tinha as duas, "
        "e e ele que prova que a varredura as distingue dentro do mesmo arquivo"
    )


def test_a_contagem_por_chamada_nao_e_a_contagem_por_linha(tmp_path):
    """A BATERIA, nos dois sentidos, e a cena que explica a divergencia com o plano.

    Cena sintetica em pasta descartavel, fora do repositorio: duas chamadas na MESMA linha contam DOIS,
    e comentario ou docstring que cite a forma conta ZERO. Sem isto, o pino poderia estar certo por
    acidente -- e foi exatamente por contar linha que o plano somou 20 onde a medida da 21.
    """
    cena = tmp_path / "cena"
    cena.mkdir()
    (cena / "duas_na_linha.py").write_text(
        'from safe_analytics import formato\n'
        'texto = f"{formato.numero(1.0, 2, milhar=False)} e {formato.numero(2.0, 2, milhar=False)}"\n',
        encoding="utf-8")
    (cena / "so_prosa.py").write_text(
        '"""Esta docstring cita `milhar=False` e nao e sitio nenhum."""\n'
        '# E este comentario tambem cita milhar=False.\n'
        'from safe_analytics import formato\n'
        'texto = formato.numero(1.0, 2)\n',
        encoding="utf-8")
    medido = _sitios_sem_milhar("formato", cena)
    assert medido == {"duas_na_linha.py": 2}, (
        f"a derivacao por chamada mediu {medido}; ela tem de contar DUAS chamadas na mesma linha e "
        "NENHUMA em comentario ou docstring"
    )
    # E a direcao oposta: `milhar=True` (ou ausente) nao e sitio deste inventario.
    (cena / "com_milhar.py").write_text(
        'from safe_analytics import formato\n'
        'a = formato.numero(1.0, 2, milhar=True)\n'
        'b = formato.percentual(1.0, 1)\n',
        encoding="utf-8")
    assert _sitios_sem_milhar("formato", cena) == {"duas_na_linha.py": 2}, (
        "a derivacao passou a contar sitio que AGRUPA; ela mede so quem desliga o agrupamento"
    )
    # E O MODULO DISCRIMINA: a MESMA chamada escrita sobre `mensagens` nao entra na familia de
    # `formato`, e vice-versa. Sem esta direcao, a separacao por modulo seria so uma promessa.
    (cena / "especifica.py").write_text(
        'from safe_analytics import mensagens\n'
        'spec = mensagens.numero(1400, 0, milhar=False)\n',
        encoding="utf-8")
    assert _sitios_sem_milhar("formato", cena) == {"duas_na_linha.py": 2}, (
        "a familia de `formato` passou a contar especificacao de `mensagens`"
    )
    assert _sitios_sem_milhar("mensagens", cena) == {"especifica.py": 1}, (
        "a familia de `mensagens` nao achou a especificacao, ou achou sitio de `formato` junto"
    )


def test_a_varredura_enxerga_o_terceiro_estado_e_nao_o_confunde_com_o_segundo(tmp_path):
    """O CANARIO DA TABELA VAZIA: `SITIOS_QUE_NUNCA_AGRUPAM` e `{}`, e o zero precisa ser legivel.

    Vazio medido por instrumento cego e indistinguivel de vazio de verdade. Aqui a cena sintetica tem
    um sitio de CADA estado, no mesmo arquivo, e a varredura tem de separa-los: um para `False`, um
    para `NUNCA`, e nenhum dos dois contado duas vezes. Sem isto, a tabela vazia de `formato` seria uma
    promessa, e a de `mensagens` poderia estar contando `False` com outro nome.

    E ELA RECUSA O LITERAL CRU, de proposito: `milhar="nunca"` escrito a mao nao e contado por estado
    nenhum. O produto tem de passar pela constante, e um sitio que a contorne aparece como sitio que
    SUMIU das tabelas -- que e o alarme certo, e nao um sitio classificado em silencio.

    Motivo esperado, se falhar: `_casa_estado` parou de reconhecer um dos tres, ou passou a casar o
    literal e a esconder sitios que contornam a porta.
    """
    cena = tmp_path / "cena_estados"
    cena.mkdir()
    (cena / "tres_estados.py").write_text(
        "from safe_analytics import formato\n"
        "a = formato.numero(1234.5, 1, milhar=False)\n"
        "b = formato.numero(2024, 0, milhar=formato.NUNCA)\n"
        "c = formato.numero(1234.5, 1, milhar=True)\n",
        encoding="utf-8")
    (cena / "literal_cru.py").write_text(
        "from safe_analytics import formato\n"
        'd = formato.numero(2024, 0, milhar="nunca")\n',
        encoding="utf-8")
    assert _sitios_por_milhar("formato", False, cena) == {"tres_estados.py": 1}, (
        "a varredura do sentido (1) passou a contar o sentido (2) junto, ou o literal cru"
    )
    assert _sitios_por_milhar("formato", formato.NUNCA, cena) == {"tres_estados.py": 1}, (
        "a varredura do sentido (2) nao achou `formato.NUNCA`, ou achou o literal cru junto"
    )
    assert _sitios_por_milhar("formato", True, cena) == {"tres_estados.py": 1}, (
        "a varredura nao distingue `milhar=True`; os tres estados nao estao separados"
    )
    # E O PRODUTO DE HOJE: nenhuma chamada direta a `formato` passa `NUNCA`, e e esta linha que torna a
    # tabela vazia uma MEDIDA. Ela usa a mesma varredura que acabou de provar que enxerga o estado.
    assert _sitios_por_milhar("formato", formato.NUNCA) == SITIOS_QUE_NUNCA_AGRUPAM == {}, (
        "um sitio de FORMATACAO passou a nao agrupar em idioma nenhum. Decida o sentido dele e "
        "declare na tabela: numero que nao e grandeza escrito em linha e caso novo nesta serie."
    )
    assert _sitios_por_milhar("mensagens", formato.NUNCA) == ESPECIFICACOES_QUE_NUNCA_AGRUPAM, (
        f"as especificacoes que nunca agrupam mudaram: medido "
        f"{_sitios_por_milhar('mensagens', formato.NUNCA)}, declarado "
        f"{ESPECIFICACOES_QUE_NUNCA_AGRUPAM}"
    )
    assert sum(ESPECIFICACOES_QUE_NUNCA_AGRUPAM.values()) == TOTAL_DE_ESPECIFICACOES_QUE_NUNCA_AGRUPAM
