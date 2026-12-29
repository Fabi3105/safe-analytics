"""Nenhuma conferencia da suite decide por execucao: agulha sobre texto que carrega campo que varia.

A FORMA QUE ESTE ARQUIVO PRENDE e uma so: **afirmacao de presenca ou ausencia de substring sobre
texto que carrega campo que muda a cada execucao**. A causa varia, a forma nao -- e e por isso que a
varredura tem dois eixos e nao dois arquivos.

EIXO 1, SORTEIO. `tests/test_correcoes.py` afirmava `assert "1001" not in str(log)` sobre o registro
de correcoes inteiro, e esse texto carrega o `id` de cada regra, sorteado por `correcoes.clean` com
`uuid.uuid4().hex[:10]`. `1001` e hexadecimal, entao de tempos em tempos o sorteio entrega um id que
CONTEM a agulha e o caso reprova sem que nada do produto tenha mudado. Medido no gerador:
117422593/1099511627776 por id (1 em 9364; conferido por Monte Carlo de 20 milhoes de sorteios, 2134
acertos, 1.067e-4) e, com as quatro regras daquele caso, 1 em 2341 execucoes. Isso ja custou um
vermelho nesta serie.

EIXO 2, RELOGIO. `tests/test_grupos_pequenos.py` afirmava `assert "25000" not in html` sobre o
painel exportado, e o painel carrega `atualizado_em` e `exportado_em` em ISO-8601 com microssegundo.
Medido por ENUMERACAO EXATA do campo que varia, com o formatador do produto (veja
`test_a_probabilidade_do_carimbo_de_tempo_e_medida_no_gerador`): 20 microssegundos em 1.000.000 dao
um carimbo que contem `25000`, e o painel carrega dois carimbos -- 1 em 25.000 execucoes. Esse numero
NAO e estimativa: a primeira leitura dele nesta frente foi "da ordem de 1 em 25 mil", e estimativa
nao entra em declaracao aqui. Atencao a uma armadilha medida no caminho: AMOSTRAR `relogio.agora()`
num laco nao mede isto. O laco VARRE o microssegundo em passos de poucos microssegundos em vez de
sortear, e 2 milhoes de leituras deram ZERO acerto -- amostra correlacionada, nao probabilidade.

POR QUE ISTO NAO E UMA LISTA DE CASOS. A classe de defeito mais repetida desta serie e lista escrita
a mao apresentada como enumeracao completa. Entao o aceite aqui e um INVENTARIO DERIVADO, montado
por `ast` nas duas pontas:

  PONTA DO PRODUTO: toda chamada que produz CAMPO QUE VARIA -- sorteio e relogio --, achada no fonte
  e classificada por ESPECIE, isto e, por qual alfabeto ela produz. O que decide o alcance da
  varredura e essa classificacao, e nao uma intuicao sobre o que "aparece em teste". As formas de
  relogio NAO sao reescritas aqui: elas sao IMPORTADAS de `tests/test_relogio_do_produto.py`, que ja
  e o inventario derivado de quem le relogio no produto. Dois conjuntos de padroes para a mesma coisa
  divergem, e divergencia deixa uma das duas portas aberta.

  PONTA DA SUITE: toda conferencia de presenca ou ausencia de substring (`in` e `not in` com agulha
  literal) de todo arquivo `.py` da suite. Dela sai o conjunto dos CANDIDATOS: as conferencias cuja
  agulha cabe inteira no alfabeto de uma especie no escopo, isto e, as que um campo que varia PODE
  produzir. Cada candidato ou passa pelo recorte de `tests/recorte_sem_campo_variavel.py`, ou esta
  declarado aqui com contagem, CLASSE, alvo, motivo e condicao de saida. Candidato novo reprova
  NOMEANDO ARQUIVO E LINHA.

A CLASSE NAO E PROSA SOLTA: cada classe de gaveta tem conferencia executavel. Gaveta de modulo exige
que o modulo nomeado tenha ZERO sitio de campo que varia, e isso e medido no fonte. Gaveta de arquivo
exige que o caminho nomeado esteja no `git ls-files`. Gaveta de forma inalcancavel exige que a agulha
peca mais ocorrencias de algum caractere do que o gerador cabe em uma saida -- `...` pede tres pontos
e o carimbo tem um. Gaveta de constante exige que o valor seja o mesmo num INTERPRETADOR NOVO. Motivo
sem conferencia e a lista a mao de volta, um nivel acima.

AS DUAS CEGUEIRAS QUE ESTA VARREDURA PODE TER, e o que as mede. Varredura vazia passa vazia: se o
`ast` colapsar, se a lista de arquivos vier curta ou se o alfabeto sair errado, o aceite viraria
conjunto vazio contra conjunto vazio, que passa sobre nada. Contra isso ha piso de arquivos lidos,
piso de conferencias vistas, canario de inventario vazio e controle positivo em fonte sintetico, nos
dois lados -- produto e suite -- e nos DOIS EIXOS.

O QUE ESTA VARREDURA NAO VE, declarado e nao esquecido:

  - AGULHA QUE NAO E LITERAL. `f"...{x}..." in texto` nao entra: a agulha nao e fixa e nao da para
    decidir, lendo o fonte, se ela cabe no alfabeto do campo que varia. Medido em `c7f8352`: 27
    conferencias da suite tem agulha em f-string. Caso executavel em
    `test_agulha_que_nao_e_literal_fica_declarada_e_nao_silenciosa`.
  - OPERANDO QUE NAO E TEXTO. `"d" not in achados` sobre um DICIONARIO e pertinencia de chave, nao
    substring, e nenhum campo que varia entra nisso. A varredura nao sabe o tipo do operando, entao
    esses casos entram como candidatos e saem pela gaveta `recipiente`, com o motivo escrito.
  - A SUITE DE JAVASCRIPT. `frontend/e2e/jornada.mjs`, `frontend/prova/*.mjs` e
    `tests/inventario_da_tela.cjs` nao sao lidos por `ast`. Medido em `3cac9cb`, por varredura das
    formas `includes`, `indexOf`, `startsWith` e `endsWith` com agulha literal: 9 conferencias nos
    tres arquivos, NENHUMA com agulha que caiba inteira no alfabeto hexadecimal. Condicao de saida: o
    dia em que uma delas couber, e ai o lado JavaScript precisa da sua propria varredura, porque esta
    aqui nao sabe le-lo.
"""

from __future__ import annotations

import ast
import secrets
import string
import subprocess
import sys
from pathlib import Path

import recorte_sem_campo_variavel as recorte
from safe_analytics import correcoes, relogio

# As formas de leitura de relogio NAO sao reescritas aqui: elas vem do inventario que ja existe.
from test_relogio_do_produto import CHAMADAS_DE_RELOGIO

RAIZ = Path(__file__).resolve().parents[1]
FONTE_DO_PRODUTO = RAIZ / "src" / "safe_analytics"
SUITE = RAIZ / "tests"


# ---------------------------------------------------------------- ponta do produto

# As formas de produzir CAMPO QUE VARIA, por (objeto, atributo), com a ESPECIE do que elas produzem.
# Chave por forma, nunca por numero de linha: linha anda com a edicao.
#
# Esta tabela ACUSA, nao absolve: entrada que nao casar com nada no fonte nao esconde defeito
# nenhum, so previne a forma para o dia em que ela aparecer. Por isso -- e so por isso -- ela nao
# tem a regra de "entrada morta sai" que `FORA_DA_CONFERENCIA` tem logo abaixo.
FORMAS_DE_CAMPO_VARIAVEL = {
    ("uuid", "uuid4"): "hex",
    ("uuid", "uuid1"): "hex",
    ("uuid", "uuid3"): "hex",
    ("uuid", "uuid5"): "hex",
    ("secrets", "token_hex"): "hex",
    ("secrets", "token_urlsafe"): "base64url",
    ("secrets", "token_bytes"): "bytes",
    ("os", "urandom"): "bytes",
    ("random", "random"): "decimal",
    ("random", "randint"): "decimal",
    ("random", "choice"): "semente",
    ("random", "default_rng"): "semente",
    **{forma: "relogio" for forma in CHAMADAS_DE_RELOGIO},
}

# O alfabeto de cada especie. `None` quer dizer "nao vira texto conferivel". Os dois alfabetos no
# escopo sao MEDIDOS nos geradores do produto por
# `test_o_alfabeto_de_cada_especie_e_medido_no_gerador_do_produto_e_nao_suposto`.
ALFABETOS = {
    "hex": "0123456789abcdef",
    "relogio": "+-.0123456789:T",
    "base64url": string.ascii_letters + string.digits + "-_",
    "decimal": string.digits,
    "bytes": None,
    "semente": None,
}

# As especies NO ESCOPO desta varredura, e por que so elas.
ESPECIES_NO_ESCOPO = ("hex", "relogio")

# As especies FORA do escopo, com motivo e condicao de saida. Sem esta tabela o alcance da varredura
# seria outra lista a mao um nivel acima -- que e o defeito desta serie.
ESPECIES_FORA = {
    "base64url": (
        "o sorteio de `secrets.token_urlsafe` vira COOKIE de sessao e token do `/entrar`: ele vive "
        "no cabecalho HTTP e na URL de abertura, e nao e gravado em registro, documento nem trilha. "
        "E o alfabeto dele cobre letra, digito, `-` e `_`, ou seja, quase toda agulha literal da "
        "suite caberia nele -- po-lo no escopo transformaria a varredura em ruido e, pior, faria o "
        "aceite ser uma tabela de excecao de centenas de entradas, que e a lista a mao de volta.",
        "sai no dia em que um token de sessao for escrito em documento, registro ou trilha: ai a "
        "especie entra em ESPECIES_NO_ESCOPO e cada candidato novo tem de achar gaveta.",
    ),
    "bytes": (
        "`os.urandom` e `secrets.token_bytes` produzem BYTES crus -- sal, nonce e chave do cofre em "
        "`vault.py`. Eles nunca viram texto conferivel: o que sai do cofre e cifrado, e cifrado nao "
        "e comparado por substring em lugar nenhum da suite.",
        "sai no dia em que algum desses bytes for codificado em texto e gravado em superficie que a "
        "suite confere por substring.",
    ),
    "decimal": (
        "forma PREVENTIVA: o produto nao usa `random.random` nem `random.randint` em lugar nenhum "
        "(medido abaixo, contagem zero). A entrada existe para que o dia em que alguem usar nao "
        "passe calado, e nao para absolver nada que exista hoje. O alfabeto decimal, de todo modo, "
        "ja esta coberto: ele e subconjunto tanto do hexadecimal quanto do carimbo de tempo.",
        "sai do fora e entra no escopo no mesmo commit em que a primeira chamada aparecer.",
    ),
    "semente": (
        "`np.random.default_rng(seed)` com SEMENTE FIXA nao e sorteio: `evidence.py` usa `SEED = 42` "
        "e `ciencia.py` recebe `seed` de `range(4)`. A mesma base da sempre o mesmo resultado, que e "
        "justamente o que o golden do dossie exige -- e o oposto de campo que varia.",
        "sai no dia em que alguma dessas chamadas receber semente que venha do relogio, do sistema "
        "ou de outro sorteio.",
    ),
}

# Quantos sitios de cada especie o produto tem HOJE, medido em `c7f8352`. Igualdade exata e nao
# piso: sitio novo de campo que varia e exatamente o evento que tem de trazer alguem ate aqui reler
# as gavetas, e piso concorda com qualquer numero maior.
SITIOS_POR_ESPECIE = {"hex": 12, "base64url": 2, "bytes": 5, "decimal": 0, "semente": 3, "relogio": 13}

# Piso de modulos do produto lidos. Medido em `c7f8352`: 55. Piso e nao exato porque o produto ganha
# e perde modulo em PR que nada tem a ver com esta varredura; o numero exato de arquivo versionado
# mora nas particoes de `tests/test_sem_rotulo_literal.py` e `tests/test_formato_unico.py`.
PISO_DE_MODULOS_DO_PRODUTO = 40

# O comprimento do id de regra, medido no produto. Ele e o que sustenta a conta de probabilidade do
# EIXO 1 escrita no topo deste arquivo e na caracterizacao de `tests/test_correcoes.py`.
COMPRIMENTO_DO_ID_DE_REGRA = 10

# A agulha do EIXO 2 e a medida exata dela no gerador: quantos dos 1.000.000 de microssegundos
# produzem um carimbo que a contem. Veja `test_a_probabilidade_do_carimbo_de_tempo_e_medida_no_gerador`.
AGULHA_DO_CARIMBO = "25000"
MICROSSEGUNDOS_QUE_CASAM = 20
MICROSSEGUNDOS_POSSIVEIS = 1_000_000


def _modulos_do_produto(raiz: Path | None = None) -> list[Path]:
    return sorted(p for p in (raiz or FONTE_DO_PRODUTO).rglob("*.py") if "__pycache__" not in p.parts)


def _forma(no: ast.Attribute) -> tuple[str, str] | None:
    """A forma da chamada como (objeto, atributo), resolvida sem executar nada."""
    if isinstance(no.value, ast.Name):
        return (no.value.id, no.attr)
    if isinstance(no.value, ast.Attribute):
        return (no.value.attr, no.attr)
    return None


def sitios_de_campo_variavel(raiz: Path | None = None) -> list[tuple[str, int, str, str]]:
    """Todo campo que varia no produto: (modulo, linha, forma, especie). Derivado do fonte."""
    achados = []
    for caminho in _modulos_do_produto(raiz):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if isinstance(no, ast.Attribute):
                forma = _forma(no)
                if forma in FORMAS_DE_CAMPO_VARIAVEL:
                    achados.append((caminho.name, no.lineno, f"{forma[0]}.{forma[1]}", FORMAS_DE_CAMPO_VARIAVEL[forma]))
    return achados


def alfabeto_no_escopo() -> set[str]:
    """O alfabeto que a varredura considera produzivel: a uniao das especies no escopo."""
    letras: set[str] = set()
    for especie in ESPECIES_NO_ESCOPO:
        letras |= set(ALFABETOS[especie] or "")
    return letras


def especies_que_alcancam(agulha: str) -> list[str]:
    """Quais especies no escopo tem alfabeto que cobre a agulha inteira."""
    return [especie for especie in ESPECIES_NO_ESCOPO
            if agulha and all(c in (ALFABETOS[especie] or "") for c in agulha)]


def _saidas_de_amostra(especie: str) -> list[str]:
    """Algumas saidas do gerador daquela especie, para medir alfabeto e repeticao de caractere."""
    if especie == "hex":
        regras = [{"tipo": "excluir", "condicoes": [{"coluna": "c", "op": "vazio"}]} for _ in range(correcoes.MAX_RULES)]
        return [regra["id"] for regra in correcoes.clean(regras)] + [secrets.token_hex(32)]
    if especie == "relogio":
        molde = relogio.agora()
        return [molde.replace(microsecond=micro).isoformat() for micro in (0, 1, 123456, 999999, 250004)]
    raise AssertionError(f"especie sem amostra de gerador: {especie}")


def inalcancavel_por_repeticao(agulha: str) -> bool:
    """A agulha pede mais ocorrencias de algum caractere do que cabe em UMA saida do gerador?

    Criterio suficiente e barato, nao uma intuicao: `...` pede tres pontos e o carimbo de tempo tem
    exatamente um, entao nenhuma saida do gerador pode conte-la. Vale para toda especie que alcance a
    agulha pelo alfabeto -- se alguma delas couber, a agulha continua alcancavel.
    """
    for especie in especies_que_alcancam(agulha):
        cabe = True
        for caractere in set(agulha):
            teto = max(saida.count(caractere) for saida in _saidas_de_amostra(especie))
            if agulha.count(caractere) > teto:
                cabe = False
                break
        if cabe:
            return False
    return bool(especies_que_alcancam(agulha))


# ---------------------------------------------------------------- ponta da suite

# As CLASSES de gaveta, cada uma com conferencia executavel neste arquivo. Classe nova sem
# conferencia reprova em `test_toda_classe_de_gaveta_tem_conferencia_executavel`.
CLASSES_DE_GAVETA = {
    "recipiente":
        "o operando NAO E TEXTO: `in` sobre dicionario ou lista e pertinencia de item, e nao busca de "
        "substring. Nenhum campo que varia entra nisso. A varredura nao sabe o tipo do operando, e e "
        "por isso que o caso chega aqui em vez de ser filtrado.",
    "arquivo_versionado":
        "o operando e o conteudo de um ARQUIVO VERSIONADO, lido do disco. Os bytes de um arquivo "
        "versionado nao mudam entre execucoes: o que muda entre execucoes e o que o produto GERA. "
        "Conferido: o caminho nomeado esta no `git ls-files`.",
    "modulo_sem_campo_variavel":
        "o operando e texto GERADO por um modulo do produto que nao sorteia nem le relogio. "
        "Conferido: o modulo nomeado tem ZERO sitio de campo que varia na varredura da ponta do "
        "produto, aqui em cima.",
    "constante_de_importacao":
        "o operando e uma CONSTANTE montada na importacao do modulo, e nao texto gerado por chamada. "
        "Conferido: o valor e o mesmo num INTERPRETADOR NOVO -- duas observacoes, como em todo o "
        "resto desta PR.",
    "forma_inalcancavel":
        "nenhuma saida do gerador pode CONTER esta agulha, por repeticao de caractere: ela pede mais "
        "ocorrencias de algum caractere do que cabe em uma saida. Conferido por amostra do gerador.",
}

# Conferencia de substring que NAO depende de campo que varia, com contagem, CLASSE, alvo, motivo e
# condicao de saida. Chave por (arquivo, agulha) e nunca por linha. Esta tabela ABSOLVE, entao ela tem
# a regra que a de cima nao tem: entrada que nao casa com nada no fonte SAI no mesmo commit --
# declaracao morta continuaria absolvendo uma conferencia futura com a mesma agulha no mesmo arquivo,
# sem ninguem reler o motivo.
FORA_DA_CONFERENCIA = {
    ("test_apresentacao.py", "d"): (
        1, "recipiente", None,
        "`achados` e o dicionario que `find_repeats` devolve, e a chave `d` e o id de um painel "
        "sintetico escrito a mao dentro do proprio caso. Nenhum sorteio e nenhum relogio do produto "
        "entra ali.",
        "sai no dia em que aquele operando virar texto; ai a conferencia passa pelo recorte.",
    ),
    ("test_apresentacao.py", "a"): (
        1, "recipiente", None,
        "o mesmo dicionario e o mesmo motivo da entrada de cima, na mesma linha: `a` tambem e id de "
        "painel sintetico escrito a mao, e tambem e consultado como chave. Entrada propria porque a "
        "chave desta tabela e (arquivo, agulha) e cada agulha tem de ser classificada uma vez.",
        "sai junto com a de cima, pelo mesmo motivo.",
    ),
    ("test_dossie.py", "2025-04"): (
        1, "recipiente", None,
        "`periodo['meses_ausentes']` e a LISTA de meses que `audit_checks` monta a partir das datas "
        "da base sintetica, e a conferencia pergunta se aquele mes esta na lista -- pertinencia de "
        "item, nao substring. O mes vem dos dados, nao do relogio.",
        "sai no dia em que a conferencia passar a ser feita sobre o texto da secao em vez de sobre a "
        "lista.",
    ),
    ("test_contrato_auditoria.py", "."): (
        1, "arquivo_versionado", "frontend/src/AuditPage.jsx",
        "o operando e um trecho de `AuditPage.jsx` lido do disco (`TEXTO = JSX.read_text(...)`), e o "
        "ponto e procurado para separar o objeto do campo num rotulo do fonte. Arquivo versionado "
        "nao muda entre execucoes.",
        "sai no dia em que aquele trecho passar a vir de texto que o produto gera em tempo de "
        "execucao, e nao do fonte da tela.",
    ),
    ("test_formato.py", "2026-12-15"): (
        1, "arquivo_versionado", "src/safe_analytics/formato.py",
        "o operando e o FONTE dos dois modulos de formato lidos do disco, e a data e a da decisao do "
        "dono sobre o carimbo, que o comentario dos dois modulos tem de citar. A outra metade do par "
        "e `frontend/src/formato.js`, lida no mesmo laco e versionada do mesmo jeito.",
        "sai no dia em que a citacao da decisao deixar de morar no fonte e passar a ser gerada.",
    ),
    ("test_foco.py", "2024-03"): (
        1, "modulo_sem_campo_variavel", "insights.py",
        "o operando e o `por_que` que `insights.suggest_focus` escreve sobre o mes atipico, e o mes "
        "sai dos DADOS sinteticos do caso. `insights.py` nao sorteia e nao le relogio -- e por isso "
        "que a prosa dele nao pode carregar carimbo de tempo nenhum.",
        "sai no dia em que `insights.py` passar a ler relogio ou a sortear; a varredura da ponta do "
        "produto reprova esta gaveta no mesmo commit.",
    ),
    ("test_rigor.py", "2023-06"): (
        1, "modulo_sem_campo_variavel", "perguntas.py",
        "o operando e a juncao dos `detalhes` que `perguntas.answer_question` escreve sobre os meses "
        "atipicos, e o mes sai dos DADOS sinteticos do caso. `perguntas.py` nao sorteia e nao le "
        "relogio.",
        "sai no dia em que `perguntas.py` passar a ler relogio ou a sortear.",
    ),
    ("test_rigor.py", "-12:"): (
        1, "modulo_sem_campo_variavel", "perguntas.py",
        "a outra agulha da mesma linha, e o mesmo operando: ela existe para afirmar que dezembro NAO "
        "foi marcado como atipico. Pelo mesmo motivo da entrada de cima, o texto nao carrega carimbo "
        "de tempo -- e vale notar que o carimbo do produto e sempre UTC (`+00:00`), entao nem a "
        "forma de deslocamento negativo que esta agulha lembra ele produz.",
        "sai junto com a de cima, pelo mesmo motivo.",
    ),
    ("test_frases_entregues.py", "6.000"): (
        1, "constante_de_importacao", "safe_analytics.evidence:DIVERGENCE_CAUSES",
        "o operando e `DIVERGENCE_CAUSES['corte']['explicacao']`, montada na importacao de "
        "`evidence.py` a partir do catalogo de mensagens. `evidence.py` TEM leitura de relogio (o "
        "`gerado_em` do dossie), entao a gaveta de modulo nao serviria aqui -- o que vale e que esta "
        "constante nasce na importacao e nao passa por aquela leitura.",
        "sai no dia em que aquela explicacao deixar de ser constante e passar a ser montada por "
        "chamada, com o instante dentro.",
    ),
    ("test_cruzamento.py", "529.982.247-25"): (
        1, "forma_inalcancavel", None,
        "a agulha e o CPF sintetico que o caso afirma nao ter sobrado na base exportada, e ela pede "
        "DOIS pontos. O carimbo de tempo do produto tem exatamente um ponto (o que separa o "
        "microssegundo) e o sorteio hexadecimal nao tem nenhum, entao nenhuma saida de gerador pode "
        "conter esta agulha -- ela so pode vir dos dados, que e exatamente o que o caso afirma.",
        "sai no dia em que algum gerador do produto passar a produzir saida com dois pontos ou mais.",
    ),
    ("test_trava_ci.py", "..."): (
        1, "forma_inalcancavel", None,
        "a agulha e a reticencia que a trava do CI poe no lugar do resumo cortado, e ela pede TRES "
        "pontos. Pelo mesmo motivo da entrada de cima, nenhuma saida de gerador cabe tres pontos.",
        "sai junto com a de cima, pelo mesmo motivo.",
    ),
}

# Piso de arquivos `.py` da suite lidos. Medido em `c7f8352`: 86 versionados. Piso e nao exato
# porque a suite ganha arquivo em quase toda PR -- o numero EXATO de arquivo versionado mora nas
# particoes de `tests/test_sem_rotulo_literal.py` e `tests/test_formato_unico.py`, e e la que ele e
# cobrado.
PISO_DE_ARQUIVOS_DA_SUITE = 60

# Piso de conferencias de substring com agulha literal vistas na suite. Medido em `c7f8352`: 594.
# Serve contra colapso de leitura: um `ast.parse` que falhasse calado, ou uma lista de arquivos que
# viesse curta, derrubaria este numero muito antes de derrubar o piso de arquivos.
PISO_DE_CONFERENCIAS = 400


def _arquivos_da_suite() -> list[Path]:
    """Todo `.py` da suite: o que o `git ls-files` enumera MAIS o que esta no disco.

    A uniao e de proposito. So o `git ls-files` deixaria um arquivo novo invisivel ate o `git add`,
    e e justamente o arquivo novo que esta varredura existe para pegar. So o disco deixaria de fora
    arquivo versionado que alguem apagou da copia de trabalho. A uniao nao tem nenhum dos dois furos.
    """
    saida = subprocess.run(["git", "ls-files", "-z", "tests"], cwd=RAIZ, capture_output=True, check=True)
    versionados = {RAIZ / nome for nome in saida.stdout.decode("utf-8").split("\0") if nome.endswith(".py")}
    no_disco = {p for p in SUITE.rglob("*.py") if "__pycache__" not in p.parts}
    return sorted(caminho for caminho in versionados | no_disco if caminho.exists())


def conferencias_de_substring(arquivos: list[Path] | None = None) -> list[tuple[str, int, str, bool]]:
    """Toda conferencia `agulha in texto` / `agulha not in texto` com AGULHA LITERAL.

    Devolve (arquivo, linha, agulha, negada). A comparacao e percorrida par a par, entao `"a" in x`
    dentro de um `and` de cinco termos aparece como cinco conferencias, que e o que ela e.
    """
    achadas = []
    for caminho in arquivos if arquivos is not None else _arquivos_da_suite():
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Compare):
                continue
            operandos = [no.left, *no.comparators]
            for indice, operador in enumerate(no.ops):
                if not isinstance(operador, (ast.In, ast.NotIn)):
                    continue
                agulha = operandos[indice]
                if isinstance(agulha, ast.Constant) and isinstance(agulha.value, str):
                    achadas.append((caminho.name, no.lineno, agulha.value, isinstance(operador, ast.NotIn)))
    return achadas


def candidatos(arquivos: list[Path] | None = None) -> list[tuple[str, int, str, bool]]:
    """As conferencias cuja agulha CABE no alfabeto de alguma especie no escopo."""
    letras = alfabeto_no_escopo()
    return [item for item in conferencias_de_substring(arquivos)
            if item[2] and all(caractere in letras for caractere in item[2])]


# ---------------------------------------------------------------- ponta do produto: os casos


def test_todo_sitio_de_campo_variavel_do_produto_esta_classificado_por_especie():
    """A PARTICAO DO PRODUTO: todo campo que varia tem especie, no escopo ou declarada com motivo.

    Motivo esperado, se falhar: o produto ganhou (ou perdeu) uma forma de produzir campo que varia e
    ninguem passou por aqui para dizer que alfabeto ela produz e se ela alcanca texto que a suite
    confere. Foi uma forma sem classificacao -- o id de regra -- que fez a conferencia do registro
    decidir no dado, e foi outra -- o carimbo de tempo -- que ficou viva depois do primeiro conserto.
    """
    sitios = sitios_de_campo_variavel()
    especies = {especie for _m, _l, _f, especie in sitios}
    sem_gaveta = sorted(especies - set(ESPECIES_NO_ESCOPO) - set(ESPECIES_FORA))
    assert not sem_gaveta, (
        f"especie(s) de campo que varia sem gaveta: {sem_gaveta}. Ou ela entra em ESPECIES_NO_ESCOPO "
        "-- e entao toda conferencia cuja agulha caiba no alfabeto dela tem de achar gaveta --, ou "
        "entra em ESPECIES_FORA com motivo e condicao de saida. Nao ha terceira gaveta."
    )
    medido = {especie: 0 for especie in SITIOS_POR_ESPECIE}
    for _m, _l, _f, especie in sitios:
        medido[especie] = medido.get(especie, 0) + 1
    erradas = {especie: (quanto, SITIOS_POR_ESPECIE.get(especie))
               for especie, quanto in medido.items() if quanto != SITIOS_POR_ESPECIE.get(especie)}
    assert not erradas, (
        "contagem de sitio de campo que varia que nao fecha (medido, escrito): "
        + ", ".join(f"{especie}: medido {m}, escrito {e}" for especie, (m, e) in sorted(erradas.items()))
        + ". Igualdade exata e nao piso: sitio novo e o evento que tem de trazer alguem aqui reler "
          "as gavetas."
    )
    assert sum(medido.values()) == len(sitios) == sum(SITIOS_POR_ESPECIE.values())
    assert len(_modulos_do_produto()) >= PISO_DE_MODULOS_DO_PRODUTO, (
        f"so {len(_modulos_do_produto())} modulo(s) do produto lido(s): a enumeracao pode estar cega"
    )


def test_as_formas_de_relogio_sao_as_mesmas_do_inventario_de_relogio():
    """As duas guardas sobre relogio usam O MESMO conjunto de formas, por importacao.

    Motivo esperado, se falhar: alguem reescreveu as formas aqui em vez de importa-las. Dois
    conjuntos de padroes para a mesma coisa divergem, e divergencia deixa uma das duas portas aberta
    -- e esta serie ja pagou exatamente isso no portao de segredo, que por isso tambem se importa em
    vez de se reescrever.
    """
    daqui = {forma for forma, especie in FORMAS_DE_CAMPO_VARIAVEL.items() if especie == "relogio"}
    assert daqui == set(CHAMADAS_DE_RELOGIO), (
        f"as formas de relogio divergiram: so aqui {sorted(daqui - set(CHAMADAS_DE_RELOGIO))}, so la "
        f"{sorted(set(CHAMADAS_DE_RELOGIO) - daqui)}"
    )
    assert daqui, "o conjunto de formas de relogio veio vazio: o import pode ter quebrado"


def test_o_alfabeto_de_cada_especie_e_medido_no_gerador_do_produto_e_nao_suposto():
    """Os ALFABETOS saem dos geradores de verdade, e o comprimento do id de regra tambem.

    Motivo esperado, se falhar: o produto trocou um gerador (ou o comprimento do id de regra) e as
    contas de probabilidade escritas neste arquivo e na caracterizacao de `tests/test_correcoes.py`
    passaram a descrever outro produto. Nao ha como o alfabeto ser "obvio": e dele que sai o filtro
    que decide quais conferencias entram no inventario, e filtro errado deixa candidato de fora.
    """
    ids = _saidas_de_amostra("hex")
    assert len(ids) == correcoes.MAX_RULES + 1 and len(set(ids)) == len(ids), "o gerador repetiu id"
    comprimentos = {len(item) for item in ids[:-1]}
    assert comprimentos == {COMPRIMENTO_DO_ID_DE_REGRA}, (
        f"o id de regra mede {sorted(comprimentos)} e esta escrito {COMPRIMENTO_DO_ID_DE_REGRA}: "
        "a conta de probabilidade da caracterizacao precisa ser refeita"
    )
    observado_hex = set("".join(ids))
    assert observado_hex == set(ALFABETOS["hex"]), (
        f"o alfabeto hexadecimal observado e {sorted(observado_hex)} e o declarado e "
        f"{sorted(ALFABETOS['hex'])}. Se ele ENCOLHEU, a amostra ficou pequena demais para medir; se "
        "ele CRESCEU, o filtro de agulha esta estreito e ha candidato ficando de fora."
    )
    # E o carimbo de tempo, medido no mesmo lugar: a forma inteira, nao so o alfabeto.
    carimbos = [relogio.agora().replace(microsecond=micro).isoformat() for micro in range(0, 1_000_000, 7919)]
    observado_relogio = set("".join(carimbos))
    assert observado_relogio <= set(ALFABETOS["relogio"]), (
        f"o carimbo de tempo produziu caractere fora do alfabeto declarado: "
        f"{sorted(observado_relogio - set(ALFABETOS['relogio']))}"
    )
    assert set(ALFABETOS["relogio"]) - observado_relogio <= set(), (
        f"o alfabeto do carimbo encolheu: {sorted(set(ALFABETOS['relogio']) - observado_relogio)} nao "
        "apareceu em nenhuma das amostras, e alfabeto largo demais acusa candidato que nao existe"
    )


def test_a_probabilidade_do_carimbo_de_tempo_e_medida_no_gerador():
    """O EIXO 2, MEDIDO e nao estimado: quantos microssegundos dao um carimbo que contem a agulha.

    A medida e uma ENUMERACAO EXATA do campo que varia, com o formatador do produto, e nao uma
    amostragem: amostrar `relogio.agora()` num laco VARRE o microssegundo em passos de poucos
    microssegundos em vez de sortear, e 2 milhoes de leituras assim deram ZERO acerto para esta mesma
    agulha. Amostra correlacionada nao e probabilidade, e foi por isso que a primeira leitura deste
    numero nesta frente saiu como "da ordem de 1 em 25 mil" -- estimativa, que nao entra em declaracao.

    Motivo esperado, se falhar: o produto mudou a precisao ou o formato do carimbo. Ai a conta do
    painel exportado (`tests/test_grupos_pequenos.py`) precisa ser refeita.
    """
    molde = relogio.agora()
    casam = sum(1 for micro in range(MICROSSEGUNDOS_POSSIVEIS)
                if AGULHA_DO_CARIMBO in molde.replace(microsecond=micro).isoformat())
    assert casam == MICROSSEGUNDOS_QUE_CASAM, (
        f"{casam} microssegundo(s) em {MICROSSEGUNDOS_POSSIVEIS} dao um carimbo que contem "
        f"{AGULHA_DO_CARIMBO!r}, e esta escrito {MICROSSEGUNDOS_QUE_CASAM}"
    )
    # E a conta que sai dai, para o painel exportado, que carrega DOIS carimbos:
    por_carimbo = casam / MICROSSEGUNDOS_POSSIVEIS
    por_execucao = 1 - (1 - por_carimbo) ** 2
    assert round(1 / por_execucao) == 25000, (
        f"a conferencia crua do painel reprovaria em 1 de cada {round(1 / por_execucao)} execucoes"
    )


def test_a_varredura_de_campo_variavel_pega_forma_nova_em_fonte_sintetico(tmp_path):
    """CONTROLE POSITIVO da ponta do produto, nos DOIS EIXOS: ela acha o que ninguem declarou.

    Varredura que nao acha nada passa verde com o produto inteiro variando. Aqui um modulo sintetico
    com quatro formas de especies diferentes -- sorteio hexadecimal, token, bytes crus e RELOGIO --
    e posto na frente dela, e as quatro tem de aparecer com a especie certa.
    """
    falso = tmp_path / "fonte"
    falso.mkdir()
    (falso / "variando.py").write_text(
        "import os\nimport secrets\nimport uuid\nfrom datetime import datetime\n"
        "def cria():\n"
        "    return uuid.uuid4().hex[:10], secrets.token_urlsafe(16), os.urandom(12), datetime.now()\n",
        encoding="utf-8",
    )
    achados = {(forma, especie) for _m, _l, forma, especie in sitios_de_campo_variavel(falso)}
    assert ("uuid.uuid4", "hex") in achados, f"a varredura perdeu o sorteio hexadecimal: {achados}"
    assert ("secrets.token_urlsafe", "base64url") in achados, f"a varredura perdeu o token: {achados}"
    assert ("os.urandom", "bytes") in achados, f"a varredura perdeu os bytes crus: {achados}"
    assert ("datetime.now", "relogio") in achados, f"a varredura perdeu a leitura de relogio: {achados}"


# ---------------------------------------------------------------- ponta da suite: os casos


def test_a_varredura_da_suite_nao_esta_cega():
    """GUARDA DE CEGUEIRA, antes de qualquer aceite: a varredura ACHOU o que tinha de achar.

    Motivo esperado, se falhar: a leitura colapsou -- lista de arquivos curta, `ast` que parou de
    casar, sufixo que ninguem le -- e o aceite abaixo viraria conjunto vazio contra conjunto vazio,
    que passa sobre nada e fica verde para sempre.
    """
    arquivos = _arquivos_da_suite()
    assert len(arquivos) >= PISO_DE_ARQUIVOS_DA_SUITE, (
        f"so {len(arquivos)} arquivo(s) `.py` da suite: a enumeracao pode estar cega"
    )
    vistas = conferencias_de_substring(arquivos)
    assert len(vistas) >= PISO_DE_CONFERENCIAS, (
        f"so {len(vistas)} conferencia(s) de substring vista(s), e o piso e {PISO_DE_CONFERENCIAS}: "
        "a leitura da suite colapsou antes de a varredura ter o que inventariar"
    )
    # E o canario de inventario vazio: sem candidato nenhum, o aceite de baixo passa SOBRE NADA.
    assert candidatos(arquivos), (
        "a varredura nao achou NENHUMA conferencia de substring com agulha dentro do alfabeto de "
        "campo que varia. Conjunto vazio contra conjunto vazio passa sobre nada: ou o filtro de "
        "agulha quebrou (confira o caso do alfabeto e os controles positivos), ou a suite realmente "
        "ficou sem nenhuma -- e ai e para remedir este arquivo de proposito, no mesmo commit, e nao "
        "para deixar o aceite verde e cego."
    )


def test_nenhuma_conferencia_de_substring_depende_de_campo_que_varia():
    """O ACEITE: todo candidato passa pelo recorte ou esta declarado, e nada fica sem gaveta.

    Motivo esperado, se falhar: entrou na suite uma conferencia de presenca ou ausencia de substring
    cuja agulha cabe inteira no alfabeto de um campo que o produto muda a cada execucao -- a forma
    exata que fez `tests/test_correcoes.py` reprovar no dado. A mensagem nomeia ARQUIVO e LINHA.
    """
    sem_gaveta = [
        (arquivo, linha, agulha) for arquivo, linha, agulha, _negada in candidatos()
        if (arquivo, agulha) not in FORA_DA_CONFERENCIA
    ]
    assert not sem_gaveta, (
        "conferencia(s) de substring com agulha que um campo variavel alcanca, e sem gaveta: "
        + "; ".join(f"{arquivo}:{linha} (agulha {agulha!r}, especies {especies_que_alcancam(agulha)})"
                    for arquivo, linha, agulha in sem_gaveta)
        + ". Ou a conferencia passa a ser feita sobre o RECORTE "
          "(`recorte_sem_campo_variavel.valores_que_sobraram`, que deriva de DUAS observacoes quais "
          "campos variam, tira as ocorrencias deles e CONTA quantas tirou), ou ela entra em "
          "FORA_DA_CONFERENCIA com contagem, classe, alvo, motivo e condicao de saida. Nao ha "
          "terceira gaveta."
    )


def test_cada_entrada_declarada_ainda_corresponde_a_uma_conferencia_viva():
    """A tabela que ABSOLVE nao acumula entrada morta: declaracao sem conferencia SAI.

    Motivo esperado, se falhar: a conferencia saiu do arquivo e o motivo dela ficou. Entrada morta
    e pior do que inutil -- ela continuaria absolvendo, sem ninguem reler, uma conferencia futura
    que voltasse com a mesma agulha no mesmo arquivo.
    """
    achados = candidatos()
    vivos = {(arquivo, agulha) for arquivo, _linha, agulha, _negada in achados}
    mortas = sorted(set(FORA_DA_CONFERENCIA) - vivos)
    assert not mortas, (
        f"declaracao(oes) sem conferencia correspondente na suite: {mortas}. Tire a entrada no mesmo "
        "commit em que a conferencia saiu."
    )
    medido: dict[tuple[str, str], int] = {}
    for arquivo, _linha, agulha, _negada in achados:
        medido[(arquivo, agulha)] = medido.get((arquivo, agulha), 0) + 1
    erradas = {chave: (medido.get(chave, 0), dados[0]) for chave, dados in FORA_DA_CONFERENCIA.items()
               if medido.get(chave, 0) != dados[0]}
    assert not erradas, (
        "contagem declarada que nao fecha (medido, escrito): "
        + ", ".join(f"{chave}: medido {m}, escrito {e}" for chave, (m, e) in sorted(erradas.items()))
    )


def test_todo_motivo_declarado_diz_por_que_aquela_conferencia_nao_depende_de_campo_que_varia():
    """Gaveta de excecao so vale com a prosa escrita: motivo curto e motivo que nao existe."""
    curtos = sorted(chave for chave, dados in FORA_DA_CONFERENCIA.items() if len(dados[3]) < 120)
    assert not curtos, f"motivo curto demais em {curtos}: escreva por que esta conferencia nao depende"
    sem_saida = sorted(chave for chave, dados in FORA_DA_CONFERENCIA.items() if len(dados[4]) < 40)
    assert not sem_saida, f"condicao de saida ausente ou curta demais em {sem_saida}"
    for especie, (motivo, saida) in ESPECIES_FORA.items():
        assert len(motivo) >= 120, f"motivo curto demais na especie {especie}"
        assert len(saida) >= 40, f"condicao de saida curta demais na especie {especie}"
    assert not (set(ESPECIES_NO_ESCOPO) & set(ESPECIES_FORA)), "especie no escopo e fora ao mesmo tempo"
    assert set(ESPECIES_NO_ESCOPO) | set(ESPECIES_FORA) == set(ALFABETOS) == set(FORMAS_DE_CAMPO_VARIAVEL.values()), (
        "a particao de especie nao cobre o vocabulario de formas de campo que varia"
    )


def test_toda_classe_de_gaveta_tem_conferencia_executavel():
    """CLASSE NAO E PROSA SOLTA: cada uma tem caso que a confere, e nenhuma entrada usa classe nova.

    Motivo esperado, se falhar: alguem inventou uma classe de gaveta para a entrada dele e nao
    escreveu a conferencia dela. Classe sem conferencia e exatamente a lista a mao de volta, um nivel
    acima: o motivo passaria a valer por estar escrito, e nao por ter sido medido.
    """
    usadas = {dados[1] for dados in FORA_DA_CONFERENCIA.values()}
    assert usadas <= set(CLASSES_DE_GAVETA), (
        f"classe(s) de gaveta sem descricao: {sorted(usadas - set(CLASSES_DE_GAVETA))}"
    )
    conferidas = {
        "recipiente": "test_a_gaveta_de_recipiente_nao_tem_o_que_conferir_alem_do_motivo",
        "arquivo_versionado": "test_toda_gaveta_de_arquivo_versionado_aponta_para_arquivo_do_git",
        "modulo_sem_campo_variavel": "test_todo_modulo_declarado_sem_campo_variavel_realmente_nao_tem_nenhum",
        "constante_de_importacao": "test_toda_constante_declarada_e_a_mesma_num_interpretador_novo",
        "forma_inalcancavel": "test_toda_forma_declarada_inalcancavel_pede_caractere_que_nao_cabe",
    }
    assert set(CLASSES_DE_GAVETA) == set(conferidas), (
        f"classe sem caso de conferencia: {sorted(set(CLASSES_DE_GAVETA) - set(conferidas))}"
    )
    deste_arquivo = {nome for nome in globals() if nome.startswith("test_")}
    faltando = sorted(caso for caso in conferidas.values() if caso not in deste_arquivo)
    assert not faltando, f"caso de conferencia declarado e inexistente: {faltando}"


def test_a_gaveta_de_recipiente_nao_tem_o_que_conferir_alem_do_motivo():
    """A unica classe sem conferencia de alvo, e o motivo disso esta aqui e nao so na prosa.

    O que absolve estas entradas e o TIPO do operando, e o tipo nao esta no fonte: a varredura ve
    `"d" not in achados` e nao sabe se `achados` e dicionario, lista ou texto. Saber exigiria
    executar o caso, e executar o caso e o que o proprio caso faz. Entao esta gaveta se cobra pela
    revisao, e o que este caso garante e so que ela nao carrega alvo -- alvo aqui seria promessa de
    conferencia que ninguem faz.
    """
    com_alvo = sorted(chave for chave, dados in FORA_DA_CONFERENCIA.items()
                      if dados[1] == "recipiente" and dados[2] is not None)
    assert not com_alvo, f"gaveta de recipiente com alvo, que nao e conferido: {com_alvo}"
    quantas = sum(1 for dados in FORA_DA_CONFERENCIA.values() if dados[1] == "recipiente")
    assert quantas == 3, (
        f"a gaveta sem conferencia de alvo tem {quantas} entrada(s). Ela e a mais fraca da tabela: "
        "se ela crescer, e porque alguem esta usando-a como deposito."
    )


def test_toda_gaveta_de_arquivo_versionado_aponta_para_arquivo_do_git():
    """Conferencia da classe: o caminho nomeado existe E esta versionado.

    Motivo esperado, se falhar: o arquivo foi renomeado ou saiu do repositorio, e o motivo passou a
    descrever um operando que nao existe. Bytes versionados nao variam entre execucoes; bytes de
    arquivo que ninguem versiona nao tem essa garantia.
    """
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True)
    versionados = {nome for nome in saida.stdout.decode("utf-8").split("\0") if nome}
    assert len(versionados) >= 150, f"so {len(versionados)} arquivo(s) versionado(s): a leitura esta cega"
    alvos = [(chave, dados[2]) for chave, dados in FORA_DA_CONFERENCIA.items()
             if dados[1] == "arquivo_versionado"]
    assert alvos, "a classe de arquivo versionado ficou sem entrada: tire a classe ou a conferencia"
    for chave, alvo in alvos:
        assert alvo in versionados, f"{chave}: o alvo {alvo!r} nao esta no git ls-files"
        assert (RAIZ / alvo).is_file(), f"{chave}: o alvo {alvo!r} nao existe no disco"


def test_todo_modulo_declarado_sem_campo_variavel_realmente_nao_tem_nenhum():
    """Conferencia da classe: o modulo nomeado tem ZERO sitio de campo que varia, medido no fonte.

    Motivo esperado, se falhar: aquele modulo passou a sortear ou a ler relogio, e a prosa que
    absolvia a conferencia ficou para tras. Esta e a gaveta mais forte da tabela porque ela se mede
    sozinha, pela varredura da ponta do produto.
    """
    por_modulo: dict[str, int] = {}
    for modulo, _linha, _forma, especie in sitios_de_campo_variavel():
        if especie in ESPECIES_NO_ESCOPO:
            por_modulo[modulo] = por_modulo.get(modulo, 0) + 1
    alvos = [(chave, dados[2]) for chave, dados in FORA_DA_CONFERENCIA.items()
             if dados[1] == "modulo_sem_campo_variavel"]
    assert alvos, "a classe de modulo ficou sem entrada: tire a classe ou a conferencia"
    for chave, alvo in alvos:
        assert (FONTE_DO_PRODUTO / alvo).is_file(), f"{chave}: o modulo {alvo!r} nao existe no produto"
        assert por_modulo.get(alvo, 0) == 0, (
            f"{chave}: o modulo {alvo!r} passou a ter {por_modulo[alvo]} sitio(s) de campo que varia. "
            "A gaveta nao vale mais: ou a conferencia passa pelo recorte, ou ela precisa de outro motivo."
        )


def test_toda_constante_declarada_e_a_mesma_num_interpretador_novo():
    """Conferencia da classe: duas observacoes da constante, uma delas em OUTRO processo.

    Constante montada na importacao nao pode variar dentro de um processo -- ela e montada uma vez.
    O que este caso mede e o outro lado: que ela tambem nao varia ENTRE processos, que e onde um
    instante ou um sorteio na montagem apareceria. E o mesmo principio de duas observacoes que o
    recorte usa; aqui o par e (este interpretador, um interpretador novo).
    """
    alvos = [(chave, dados[2]) for chave, dados in FORA_DA_CONFERENCIA.items()
             if dados[1] == "constante_de_importacao"]
    assert alvos, "a classe de constante ficou sem entrada: tire a classe ou a conferencia"
    for chave, alvo in alvos:
        modulo, _, atributo = alvo.partition(":")
        programa = (
            "import importlib, json, sys\n"
            f"valor = getattr(importlib.import_module({modulo!r}), {atributo!r})\n"
            "sys.stdout.write(json.dumps(valor, sort_keys=True, default=str))\n"
        )
        outro = subprocess.run([sys.executable, "-c", programa], cwd=RAIZ, capture_output=True, check=True)
        import importlib
        import json as _json
        aqui = _json.dumps(getattr(importlib.import_module(modulo), atributo), sort_keys=True, default=str)
        assert outro.stdout.decode("utf-8") == aqui, (
            f"{chave}: {alvo} nao e a mesma coisa num interpretador novo -- ela carrega campo que "
            "varia na montagem, e a gaveta nao vale"
        )


def test_toda_forma_declarada_inalcancavel_pede_caractere_que_nao_cabe():
    """Conferencia da classe: a agulha pede mais de algum caractere do que cabe numa saida do gerador.

    Criterio suficiente e barato, medido na amostra do gerador. E o caso tambem prende o lado oposto:
    uma agulha que CABE nao pode ser declarada inalcancavel, senao a classe vira deposito.
    """
    alvos = [chave for chave, dados in FORA_DA_CONFERENCIA.items() if dados[1] == "forma_inalcancavel"]
    assert alvos, "a classe de forma inalcancavel ficou sem entrada: tire a classe ou a conferencia"
    for _arquivo, agulha in alvos:
        assert inalcancavel_por_repeticao(agulha), (
            f"a agulha {agulha!r} esta declarada inalcancavel e o gerador CABE ela: a gaveta nao vale"
        )
    # O lado oposto, para a classe nao virar deposito: estas agulhas CABEM e nao podem ser declaradas.
    for agulha in (AGULHA_DO_CARIMBO, "1001", "26.000"):
        assert not inalcancavel_por_repeticao(agulha), (
            f"o criterio de inalcancavel passou a absolver {agulha!r}, que o gerador produz"
        )


def test_a_varredura_da_suite_acusa_as_duas_formas_proibidas_em_fonte_sintetico(tmp_path):
    """CONTROLE POSITIVO da ponta da suite, nos DOIS EIXOS: ela acusa NOMEANDO arquivo e linha.

    Este e o caso que prova que o aceite de cima nao e verde por cegueira. O arquivo sintetico repete
    as duas formas do defeito -- agulha hexadecimal sobre o texto de uma estrutura e agulha de
    carimbo de tempo sobre o texto de um documento -- e a varredura tem de devolver as duas com a
    linha certa. Ele e escrito em `tmp_path`, FORA da suite, e por isso nao entra no inventario.
    """
    falso = tmp_path / "test_sintetico_proibido.py"
    falso.write_text(
        "def test_cena(html):\n"
        "    log = {'regras': [{'id': 'ab1001cdef'}]}\n"
        '    assert "1001" not in str(log)\n'
        '    assert "25000" not in html\n'
        '    assert "cortesia" not in str(log)\n',
        encoding="utf-8",
    )
    achados = [(arquivo, linha, agulha) for arquivo, linha, agulha, _n in candidatos([falso])]
    assert achados == [
        ("test_sintetico_proibido.py", 3, "1001"),
        ("test_sintetico_proibido.py", 4, "25000"),
    ], f"a varredura deveria acusar exatamente as linhas 3 e 4, e nada mais: {achados}"
    # E a agulha que nenhum dos dois eixos alcanca fica de fora: `cortesia` tem `o`, `r`, `s` e `i`.
    assert all(agulha != "cortesia" for _a, _l, agulha in achados)
    # Cada uma pela especie certa, e nao as duas pelo mesmo eixo.
    assert especies_que_alcancam("1001") == ["hex", "relogio"], "o digito cabe nos dois alfabetos"
    assert especies_que_alcancam("dec0de") == ["hex"], "letra hexadecimal nao cabe no carimbo"
    assert especies_que_alcancam("2026-12-15") == ["relogio"], "o hifen nao cabe no hexadecimal"


def test_a_varredura_nao_confunde_agulha_de_fora_do_alfabeto_com_agulha_de_dentro(tmp_path):
    """MUTACAO do filtro de agulha: ele e estreito, e estreito nos dois sentidos.

    Filtro largo demais transformaria quase toda conferencia da suite em candidato e a tabela de
    excecao em lista a mao de centenas de entradas. Filtro estreito demais deixaria o candidato de
    verdade passar. As cinco agulhas abaixo cercam a fronteira: tres de dentro e duas de fora.
    """
    falso = tmp_path / "test_fronteira.py"
    falso.write_text(
        "def test_cena(texto):\n"
        '    assert "dec0de" in texto\n'
        '    assert "1001" not in texto\n'
        '    assert "2026-12-15" in texto\n'
        '    assert "DEC0DE" in texto\n'
        '    assert "26,000" not in texto\n',
        encoding="utf-8",
    )
    assert len(conferencias_de_substring([falso])) == 5, "a leitura perdeu alguma das cinco conferencias"
    achados = {(linha, agulha) for _a, linha, agulha, _n in candidatos([falso])}
    assert achados == {(2, "dec0de"), (3, "1001"), (4, "2026-12-15")}, (
        f"o filtro de agulha mudou de largura: {sorted(achados)}. `DEC0DE` fica de fora porque o "
        "gerador hexadecimal do produto e MINUSCULO e o carimbo nao tem letra alguma (os dois "
        "medidos no caso do alfabeto), e `26,000` fica de fora porque a virgula nao esta em alfabeto "
        "de campo que varia nenhum -- so o ponto esta."
    )


def test_agulha_que_nao_e_literal_fica_declarada_e_nao_silenciosa(tmp_path):
    """O FURO declarado da varredura, com caso executavel: agulha em f-string nao e vista.

    Furo que so existe na prosa volta como defeito. Aqui ele esta medido: a mesma cena escrita com
    agulha literal e com agulha em f-string, e a varredura ve uma e nao a outra. Quem escrever
    conferencia com agulha montada em tempo de execucao sobre texto com campo que varia nao e pego
    por este arquivo, e e por isso que o furo esta escrito no topo.
    """
    falso = tmp_path / "test_furo.py"
    falso.write_text(
        "def test_cena(texto, pedido):\n"
        '    assert "1001" not in texto\n'
        '    assert f"{pedido}" not in texto\n',
        encoding="utf-8",
    )
    vistas = {(linha, agulha) for _a, linha, agulha, _n in conferencias_de_substring([falso])}
    assert vistas == {(2, "1001")}, (
        f"a varredura deveria ver so a agulha literal: {sorted(vistas)}. Se ela passou a ver a "
        "f-string, o furo fechou e o topo deste arquivo precisa ser reescrito."
    )


# ---------------------------------------------------------------- o instrumento do recorte


def test_o_recorte_deriva_de_duas_observacoes_quais_campos_variam():
    """O CORACAO do instrumento: quais campos variam SAI DA ESTRUTURA, nao de uma lista de nomes.

    Duas observacoes da mesma operacao, e o que difere entre elas e campo que varia. Nenhum nome de
    campo aparece em lugar nenhum -- nem aqui, nem no modulo do recorte, nem nos casos que o usam.
    """
    uma = {"regras": [{"id": "ab1001cdef", "coluna": "loja", "afetados": 60}],
           "gerado_em": "2026-12-29T18:21:16.250004+00:00", "linhas": 234}
    outra = {"regras": [{"id": "77f0c21b9e", "coluna": "loja", "afetados": 60}],
             "gerado_em": "2026-12-29T19:02:03.987654+00:00", "linhas": 234}
    variam = recorte.valores_que_variam(uma, outra)
    assert variam == {"ab1001cdef", "77f0c21b9e",
                      "2026-12-29T18:21:16.250004+00:00", "2026-12-29T19:02:03.987654+00:00"}, (
        f"o par devia render os dois ids e os dois carimbos, e nada mais: {sorted(variam)}"
    )
    # O que NAO varia fica de fora: nome de coluna, contagem e numero de linhas sao iguais nos dois.
    sobraram, acertos = recorte.valores_que_sobraram(uma, variam, ("loja", "60", "234"))
    assert (sobraram, acertos) == (["loja", "60", "234"], 2), (
        f"o recorte comeu o que nao varia, ou nao tirou os dois campos que variam: {sobraram}, {acertos}"
    )


def test_duas_observacoes_iguais_nao_rendem_campo_nenhum_e_isso_e_medida():
    """A outra ponta: par identico devolve conjunto VAZIO, e o zero e uma medida e nao uma falha.

    E assim que `tests/test_grupos_pequenos.py` afirma que as tabelas do relatorio nao carregam campo
    que varia: as duas observacoes sao iguais byte a byte. Um recorte que inventasse campo onde nao ha
    cegaria a agulha, e e isto que prende essa ponta.
    """
    uma = {"linhas": [["Analista", 3029.5], ["Diretor", 26000.0]], "tamanhos": [60, 2]}
    variam = recorte.valores_que_variam(uma, {"linhas": [["Analista", 3029.5], ["Diretor", 26000.0]],
                                              "tamanhos": [60, 2]})
    assert variam == set(), f"par identico rendeu campo que varia: {sorted(variam)}"
    sobraram, acertos = recorte.valores_que_sobraram(uma, variam, ("26000.0",))
    assert (sobraram, acertos) == (["26000.0"], 0), (
        "com par identico o recorte nao tira nada, e a conferencia continua acusando o que ela "
        f"existe para acusar: {sobraram}, {acertos}"
    )


def test_o_recorte_tira_so_o_campo_que_varia_e_conta_quantas_ocorrencias_tirou():
    """O instrumento, medido sozinho: ele tira o campo, CONTA, e nao tira mais nada.

    Sem a contagem o recorte poderia nao casar com nada -- par de observacoes errado, campo que mudou
    de nome -- e a conferencia voltaria a passar sobre o texto inteiro, verde e cega.

    As conferencias deste caso passam pelo proprio recorte, e nao por `in` com agulha literal: a
    varredura de cima vale para este arquivo tambem, e a forma que ela proibe nao pode ser a forma
    com que o instrumento dela se mede.
    """
    variaveis = {"ab1001cdef", "0123456789"}
    estrutura = {"regras": [{"id": "ab1001cdef", "coluna": "loja", "afetados": 60},
                            {"id": "0123456789", "coluna": "valor", "afetados": 14}],
                 "colunas": ["loja", "valor"]}
    sobraram, acertos = recorte.valores_que_sobraram(estrutura, variaveis, ("1001", "0123456789"))
    assert acertos == 2, "o recorte nao casou com os dois campos"
    assert sobraram == [], f"sobrou campo que varia no recorte: {sobraram}"
    presentes, _acertos = recorte.valores_que_sobraram(estrutura, variaveis, ("loja", "valor", "60"))
    assert presentes == ["loja", "valor", "60"], (
        f"o recorte comeu o que carrega a afirmacao; sobrou so {presentes}"
    )
    cegos, acertos_cegos = recorte.valores_que_sobraram(estrutura, {"nao-e-um-campo"}, ("1001",))
    assert acertos_cegos == 0 and cegos == ["1001"], (
        "com o conjunto errado o recorte nao tira nada, e a contagem zero e o unico sinal disso: "
        f"{acertos_cegos}, {cegos}"
    )


def test_o_recorte_tira_o_campo_que_esta_dentro_de_um_texto_maior():
    """A SEGUNDA POSICAO do campo: dentro de um texto, e nao sozinho numa folha.

    No registro de correcoes o id e uma folha inteira; numa pagina exportada o carimbo de tempo vem no
    meio de outro texto. As duas posicoes tem de sair, e por isso a troca e por OCORRENCIA. Um recorte
    que so casasse folha inteira passaria calado por toda superficie de texto corrido -- que e
    justamente onde esta familia de defeito tem mais onde se esconder.
    """
    pagina = "<span data-quando='2026-12-29T18:21:16.250004+00:00'>Vendas</span> e de novo 2026-12-29T18:21:16.250004+00:00 no rodape"
    sobraram, acertos = recorte.valores_que_sobraram(
        pagina, {"2026-12-29T18:21:16.250004+00:00"}, (AGULHA_DO_CARIMBO, "Vendas"))
    assert acertos == 2, f"as duas ocorrencias do carimbo deveriam sair do recorte: {acertos}"
    assert sobraram == ["Vendas"], f"o recorte deveria tirar so o carimbo e deixar o resto: {sobraram}"


def test_o_recorte_nao_esconde_valor_da_base_que_vaza():
    """A outra metade: o recorte nao pode ABSOLVER o que a conferencia existe para acusar.

    So sai do recorte o texto EXATO do campo que varia. Valor da base que vaze aparece como folha
    propria ou dentro de uma frase, e tirar `ab1001cdef` de um texto nao tira um `1001` que esteja em
    outro lugar dele -- que e exatamente a cena desenhada aqui: o valor vazado E a agulha que o id
    tambem carregava, a posicao em que um recorte largo demais absolveria o vazamento.
    """
    variaveis = {"ab1001cdef"}
    vazado = {"regras": [{"id": "ab1001cdef", "chave": "1001", "descricao": "Corrigir valor de Loja Ctr"}]}
    sobraram, acertos = recorte.valores_que_sobraram(vazado, variaveis, ("Ctr", "cortesia", "1001"))
    assert acertos == 1, "o recorte deveria ter tirado o id, e so o id"
    assert sobraram == ["Ctr", "1001"], f"o recorte escondeu vazamento de verdade: {sobraram}"


def test_o_recorte_nao_deixa_agulha_casar_a_cavalo_de_duas_folhas():
    """O separador: `str(dicionario)` deixava a agulha casar no ENCONTRO de dois campos vizinhos.

    Acusar pelo encontro de duas folhas tambem nao e a afirmacao que o caso quer fazer -- nenhum
    valor da base esta ali. O separador do recorte nao aparece em valor nenhum, entao isso nao pode
    acontecer. A cena abaixo e a forma minima disso: `100` ao lado de `1`.
    """
    estrutura = {"a": "100", "b": "1"}
    # A premissa da cena, escrita como IGUALDADE: a forma `agulha in texto` com agulha hexadecimal e
    # justamente a que este arquivo proibe.
    assert "".join(estrutura.values()) == "1001", "a cena nao reproduz o encontro; refaca o exemplo"
    sobraram, acertos = recorte.valores_que_sobraram(estrutura, set(), ("1001",))
    assert acertos == 0, "nao ha campo que varia nesta cena para o recorte tirar"
    assert sobraram == [], "a agulha casou a cavalo de duas folhas: o separador do recorte sumiu"
