"""Nenhuma conferencia da suite decide por sorteio: agulha hexadecimal sobre texto com id sorteado.

O DEFEITO QUE ESTE ARQUIVO PRENDE. `tests/test_correcoes.py` afirmava
`assert "1001" not in str(log)` sobre o registro de correcoes inteiro, e esse texto carrega o `id`
de cada regra -- sorteado por `correcoes.clean` com `uuid.uuid4().hex[:10]`. `1001` e hexadecimal,
entao de tempos em tempos o sorteio entrega um id que CONTEM a agulha e o caso reprova sem que nada
do produto tenha mudado. Medido no gerador de verdade: 117422593/1099511627776 por id (1 em 9364;
conferido por Monte Carlo de 20 milhoes de sorteios, 2134 acertos, 1.067e-4) e, com as quatro regras
daquele caso, 1 em 2341 execucoes. Isso ja custou um vermelho nesta serie.

POR QUE ISTO NAO E UMA LISTA DE TRES. A classe de defeito mais repetida desta serie e lista escrita
a mao apresentada como enumeracao completa, e corrigir so os casos de que alguem se lembra seria a
sexta aparicao dela. Entao o aceite aqui e um INVENTARIO DERIVADO, montado por `ast` nas duas
pontas:

  PONTA DO PRODUTO: toda chamada que SORTEIA, achada no fonte e classificada por ESPECIE -- qual
  alfabeto o sorteio produz. O que decide o alcance da varredura e essa classificacao, nao uma
  intuicao sobre quais ids "aparecem em teste". Veja
  `test_todo_sitio_de_sorteio_do_produto_esta_classificado_por_especie`.

  PONTA DA SUITE: toda conferencia de presenca ou ausencia de substring (`in` e `not in` com agulha
  literal) de todo arquivo `.py` da suite. Dela sai o conjunto dos CANDIDATOS: as conferencias cuja
  agulha cabe inteira no alfabeto de uma especie no escopo, isto e, as que o sorteio PODE produzir.
  Cada candidato ou passa pelo recorte de `tests/recorte_sem_identificador.py`, ou esta declarado
  aqui com contagem, motivo e condicao de saida. Candidato novo reprova NOMEANDO ARQUIVO E LINHA.

AS DUAS CEGUEIRAS QUE ESTA VARREDURA PODE TER, e o que as mede. Varredura vazia passa vazia: se o
`ast` colapsar, se a lista de arquivos vier curta ou se o alfabeto sair errado, o aceite viraria
conjunto vazio contra conjunto vazio, que passa sobre nada. Contra isso ha piso de arquivos lidos,
piso de conferencias vistas, canario de inventario vazio e controle positivo em fonte sintetico, nos
dois lados -- produto e suite.

O QUE ESTA VARREDURA NAO VE, declarado e nao esquecido:

  - AGULHA QUE NAO E LITERAL. `f"...{x}..." in texto` nao entra: a agulha nao e fixa e nao da para
    decidir, lendo o fonte, se ela cabe no alfabeto do sorteio. Medido em `3cac9cb`: 27 conferencias
    da suite tem agulha em f-string. Caso executavel em
    `test_agulha_que_nao_e_literal_fica_declarada_e_nao_silenciosa`.
  - OPERANDO QUE NAO E TEXTO. `"d" not in achados` sobre um DICIONARIO e pertinencia de chave, nao
    substring, e nenhum sorteio entra nisso. A varredura nao sabe o tipo do operando, entao esses
    casos entram como candidatos e saem por `FORA_DA_CONFERENCIA`, com o motivo escrito.
  - A SUITE DE JAVASCRIPT. `frontend/e2e/jornada.mjs`, `frontend/prova/oraculo_da_tela.mjs` e
    `tests/inventario_da_tela.cjs` nao sao lidos por `ast`. Medido em `3cac9cb`, por varredura das
    formas `includes`, `indexOf`, `startsWith` e `endsWith` com agulha literal: 9 conferencias nos
    tres arquivos, NENHUMA com agulha que caiba inteira no alfabeto hexadecimal (as agulhas sao
    prosa, `100%` e `(1)`). Condicao de saida: o dia em que uma delas for hexadecimal, e ai o lado
    JavaScript precisa da sua propria varredura, porque esta aqui nao sabe le-lo.
  - RELOGIO NAO E SORTEIO. Agulha DECIMAL sobre texto que carrega carimbo de tempo (`exportado_em`,
    `gerado_em`) tambem pode casar por acaso, e essa e uma familia VIZINHA desta, com outra causa e
    outro conserto. Ela esta fora do recorte deste arquivo de proposito, e esta reportada como
    achado em vez de consertada aqui.
"""

from __future__ import annotations

import ast
import secrets
import string
import subprocess
from pathlib import Path

import recorte_sem_identificador as recorte
from safe_analytics import correcoes

RAIZ = Path(__file__).resolve().parents[1]
FONTE_DO_PRODUTO = RAIZ / "src" / "safe_analytics"
SUITE = RAIZ / "tests"


# ---------------------------------------------------------------- ponta do produto

# As formas de SORTEAR que o Python oferece, por (objeto, atributo), com a ESPECIE do que elas
# produzem. Chave por forma, nunca por numero de linha: linha anda com a edicao.
#
# Esta tabela ACUSA, nao absolve: entrada que nao casar com nada no fonte nao esconde defeito
# nenhum, so previne a forma para o dia em que ela aparecer. Por isso -- e so por isso -- ela nao
# tem a regra de "entrada morta sai" que `FORA_DA_CONFERENCIA` tem logo abaixo.
FORMAS_DE_SORTEIO = {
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
}

# O alfabeto de cada especie. `None` quer dizer "nao vira texto conferivel".
ALFABETOS = {
    "hex": "0123456789abcdef",
    "base64url": string.ascii_letters + string.digits + "-_",
    "decimal": string.digits,
    "bytes": None,
    "semente": None,
}

# A especie NO ESCOPO desta varredura, e por que so ela.
ESPECIES_NO_ESCOPO = ("hex",)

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
        "passe calado, e nao para absolver nada que exista hoje.",
        "sai do fora e entra no escopo no mesmo commit em que a primeira chamada aparecer.",
    ),
    "semente": (
        "`np.random.default_rng(seed)` com SEMENTE FIXA nao e sorteio: `evidence.py` usa `SEED = 42` "
        "e `ciencia.py` recebe `seed` de `range(4)`. A mesma base da sempre o mesmo resultado, que e "
        "justamente o que o golden do dossie exige -- e o oposto de dado sorteado.",
        "sai no dia em que alguma dessas chamadas receber semente que venha do relogio, do sistema "
        "ou de outro sorteio.",
    ),
}

# Quantos sitios de cada especie o produto tem HOJE, medido em `3cac9cb`. Igualdade exata e nao
# piso: sitio novo de sorteio e exatamente o evento que tem de trazer alguem ate aqui reler as
# gavetas, e piso concorda com qualquer numero maior.
SITIOS_POR_ESPECIE = {"hex": 12, "base64url": 2, "bytes": 5, "decimal": 0, "semente": 3}

# Piso de modulos do produto lidos. Medido em `3cac9cb`: 55. Piso e nao exato porque o produto ganha
# e perde modulo em PR que nada tem a ver com esta varredura; o numero exato de arquivo versionado
# mora nas particoes de `tests/test_sem_rotulo_literal.py` e `tests/test_formato_unico.py`.
PISO_DE_MODULOS_DO_PRODUTO = 40

# O comprimento do id de regra, medido no produto. Ele e o que sustenta a conta de probabilidade
# escrita no topo deste arquivo e na caracterizacao de `tests/test_correcoes.py`: com outro
# comprimento, outra conta.
COMPRIMENTO_DO_ID_DE_REGRA = 10


def _modulos_do_produto(raiz: Path | None = None) -> list[Path]:
    return sorted(p for p in (raiz or FONTE_DO_PRODUTO).rglob("*.py") if "__pycache__" not in p.parts)


def _forma(no: ast.Attribute) -> tuple[str, str] | None:
    """A forma da chamada como (objeto, atributo), resolvida sem executar nada."""
    if isinstance(no.value, ast.Name):
        return (no.value.id, no.attr)
    if isinstance(no.value, ast.Attribute):
        return (no.value.attr, no.attr)
    return None


def sitios_de_sorteio(raiz: Path | None = None) -> list[tuple[str, int, str, str]]:
    """Todo sorteio do produto: (modulo, linha, forma, especie). Derivado do fonte."""
    achados = []
    for caminho in _modulos_do_produto(raiz):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if isinstance(no, ast.Attribute):
                forma = _forma(no)
                if forma in FORMAS_DE_SORTEIO:
                    achados.append((caminho.name, no.lineno, f"{forma[0]}.{forma[1]}", FORMAS_DE_SORTEIO[forma]))
    return achados


def alfabeto_no_escopo() -> set[str]:
    """O alfabeto que a varredura considera sorteavel: a uniao das especies no escopo."""
    letras: set[str] = set()
    for especie in ESPECIES_NO_ESCOPO:
        letras |= set(ALFABETOS[especie] or "")
    return letras


# ---------------------------------------------------------------- ponta da suite

# Conferencia de substring que NAO depende do sorteio, com contagem, motivo e condicao de saida.
# Chave por (arquivo, agulha) e nunca por linha. Esta tabela ABSOLVE, entao ela tem a regra que a de
# cima nao tem: entrada que nao casa com nada no fonte SAI no mesmo commit -- declaracao morta
# continuaria absolvendo uma conferencia futura com a mesma agulha no mesmo arquivo, sem ninguem
# reler o motivo.
FORA_DA_CONFERENCIA = {
    ("test_apresentacao.py", "d"): (
        1,
        "o operando NAO E TEXTO: `achados` e o dicionario que `find_repeats` devolve, e `in` sobre "
        "dicionario e pertinencia de CHAVE, nao busca de substring. A chave `d` e o id de um painel "
        "sintetico escrito a mao dentro do proprio caso, e nenhum sorteio do produto entra ali. A "
        "varredura nao sabe o tipo do operando -- por isso o caso chega aqui em vez de ser filtrado.",
        "sai no dia em que aquele operando virar texto; ai a conferencia passa pelo recorte.",
    ),
    ("test_apresentacao.py", "a"): (
        1,
        "o mesmo dicionario e o mesmo motivo da entrada de cima, na mesma linha: `a` tambem e id de "
        "painel sintetico escrito a mao, e tambem e consultado como chave. Entrada propria porque a "
        "chave desta tabela e (arquivo, agulha) e cada agulha tem de ser classificada uma vez.",
        "sai junto com a de cima, pelo mesmo motivo.",
    ),
}

# Piso de arquivos `.py` da suite lidos. Medido em `3cac9cb`: 85 versionados. Piso e nao exato
# porque a suite ganha arquivo em quase toda PR -- o numero EXATO de arquivo versionado mora nas
# particoes de `tests/test_sem_rotulo_literal.py` e `tests/test_formato_unico.py`, e e la que ele e
# cobrado.
PISO_DE_ARQUIVOS_DA_SUITE = 60

# Piso de conferencias de substring com agulha literal vistas na suite. Medido em `3cac9cb`: 596.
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
    """As conferencias cuja agulha CABE no alfabeto do sorteio: as que o sorteio pode produzir."""
    letras = alfabeto_no_escopo()
    return [item for item in conferencias_de_substring(arquivos)
            if item[2] and all(caractere in letras for caractere in item[2])]


# ---------------------------------------------------------------- ponta do produto: os casos


def test_todo_sitio_de_sorteio_do_produto_esta_classificado_por_especie():
    """A PARTICAO DO PRODUTO: todo sorteio tem especie, e cada especie esta no escopo ou declarada.

    Motivo esperado, se falhar: o produto ganhou (ou perdeu) uma forma de sortear e ninguem passou
    por aqui para dizer que alfabeto ela produz e se ela alcanca texto que a suite confere. Foi uma
    forma sem classificacao -- o id de regra -- que fez a conferencia do registro decidir no dado.
    """
    sitios = sitios_de_sorteio()
    especies = {especie for _m, _l, _f, especie in sitios}
    sem_gaveta = sorted(especies - set(ESPECIES_NO_ESCOPO) - set(ESPECIES_FORA))
    assert not sem_gaveta, (
        f"especie(s) de sorteio sem gaveta: {sem_gaveta}. Ou ela entra em ESPECIES_NO_ESCOPO -- e "
        "entao toda conferencia cuja agulha caiba no alfabeto dela tem de achar gaveta --, ou entra "
        "em ESPECIES_FORA com motivo e condicao de saida. Nao ha terceira gaveta."
    )
    medido = {especie: 0 for especie in SITIOS_POR_ESPECIE}
    for _m, _l, _f, especie in sitios:
        medido[especie] = medido.get(especie, 0) + 1
    erradas = {especie: (quanto, SITIOS_POR_ESPECIE.get(especie))
               for especie, quanto in medido.items() if quanto != SITIOS_POR_ESPECIE.get(especie)}
    assert not erradas, (
        "contagem de sitio de sorteio que nao fecha (medido, escrito): "
        + ", ".join(f"{especie}: medido {m}, escrito {e}" for especie, (m, e) in sorted(erradas.items()))
        + ". Igualdade exata e nao piso: sitio novo de sorteio e o evento que tem de trazer alguem "
          "aqui reler as gavetas."
    )
    assert sum(medido.values()) == len(sitios) == sum(SITIOS_POR_ESPECIE.values())
    assert len(_modulos_do_produto()) >= PISO_DE_MODULOS_DO_PRODUTO, (
        f"so {len(_modulos_do_produto())} modulo(s) do produto lido(s): a enumeracao pode estar cega"
    )


def test_o_alfabeto_do_sorteio_e_medido_no_gerador_do_produto_e_nao_suposto():
    """O ALFABETO sai do gerador de verdade, e o comprimento do id tambem.

    Motivo esperado, se falhar: o produto trocou o gerador do id de regra (ou o comprimento dele) e
    a conta de probabilidade escrita neste arquivo e na caracterizacao de `tests/test_correcoes.py`
    passou a descrever outro produto. Nao ha como o alfabeto ser "obvio": e dele que sai o filtro
    que decide quais conferencias entram no inventario, e filtro errado deixa candidato de fora.
    """
    # O tamanho da amostra sai do produto (`MAX_RULES`), que e quantas regras `clean` aceita por vez.
    # Com 200 ids de dez caracteres sao 2000 sorteios: a chance de um dos dezesseis caracteres nao
    # aparecer e (15/16)**2000, que e zero para qualquer efeito pratico.
    amostra = correcoes.MAX_RULES
    regras = [{"tipo": "excluir", "condicoes": [{"coluna": "situacao", "op": "vazio"}]} for _ in range(amostra)]
    ids = [regra["id"] for regra in correcoes.clean(regras)]
    assert len(ids) == amostra and len(set(ids)) == amostra, "o gerador repetiu id: a amostra nao serve"
    comprimentos = {len(item) for item in ids}
    assert comprimentos == {COMPRIMENTO_DO_ID_DE_REGRA}, (
        f"o id de regra mede {sorted(comprimentos)} e esta escrito {COMPRIMENTO_DO_ID_DE_REGRA}: "
        "a conta de probabilidade da caracterizacao precisa ser refeita"
    )
    observado = set("".join(ids)) | set(secrets.token_hex(400))
    assert observado == set(ALFABETOS["hex"]), (
        f"o alfabeto observado no gerador do produto e {sorted(observado)} e o declarado e "
        f"{sorted(ALFABETOS['hex'])}. Se ele ENCOLHEU, a amostra ficou pequena demais para medir; se "
        "ele CRESCEU, o filtro de agulha esta estreito e ha candidato ficando de fora."
    )


def test_a_varredura_de_sorteio_pega_forma_nova_em_fonte_sintetico(tmp_path):
    """CONTROLE POSITIVO da ponta do produto: ela acha sorteio em fonte que ninguem declarou.

    Varredura que nao acha nada passa verde com o produto inteiro sorteando. Aqui um modulo
    sintetico com tres formas de especies diferentes e posto na frente dela, e as tres tem de
    aparecer com a especie certa.
    """
    falso = tmp_path / "fonte"
    falso.mkdir()
    (falso / "sorteando.py").write_text(
        "import os\nimport secrets\nimport uuid\n"
        "def cria():\n"
        "    return uuid.uuid4().hex[:10], secrets.token_urlsafe(16), os.urandom(12)\n",
        encoding="utf-8",
    )
    achados = {(forma, especie) for _m, _l, forma, especie in sitios_de_sorteio(falso)}
    assert ("uuid.uuid4", "hex") in achados, f"a varredura perdeu o sorteio hexadecimal: {achados}"
    assert ("secrets.token_urlsafe", "base64url") in achados, f"a varredura perdeu o token: {achados}"
    assert ("os.urandom", "bytes") in achados, f"a varredura perdeu os bytes crus: {achados}"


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
        "a varredura nao achou NENHUMA conferencia de substring com agulha dentro do alfabeto do "
        "sorteio. Conjunto vazio contra conjunto vazio passa sobre nada: ou o filtro de agulha "
        "quebrou (confira `test_o_alfabeto_do_sorteio_e_medido_no_gerador_do_produto_e_nao_suposto` "
        "e o controle positivo da suite), ou a suite realmente ficou sem nenhuma -- e ai e para "
        "remedir este arquivo de proposito, no mesmo commit, e nao para deixar o aceite verde e cego."
    )


def test_nenhuma_conferencia_de_substring_decide_por_sorteio():
    """O ACEITE: todo candidato passa pelo recorte ou esta declarado, e nada fica sem gaveta.

    Motivo esperado, se falhar: entrou na suite uma conferencia de presenca ou ausencia de substring
    cuja agulha cabe inteira no alfabeto que o produto sorteia -- a forma exata que fez
    `tests/test_correcoes.py` reprovar no dado. A mensagem nomeia ARQUIVO e LINHA.
    """
    sem_gaveta = [
        (arquivo, linha, agulha) for arquivo, linha, agulha, _negada in candidatos()
        if (arquivo, agulha) not in FORA_DA_CONFERENCIA
    ]
    assert not sem_gaveta, (
        "conferencia(s) de substring com agulha sorteavel e sem gaveta: "
        + "; ".join(f"{arquivo}:{linha} (agulha {agulha!r})" for arquivo, linha, agulha in sem_gaveta)
        + ". A agulha cabe inteira no alfabeto que o produto sorteia, entao o texto conferido pode "
          "conter essa agulha por acaso. Ou a conferencia passa a ser feita sobre o RECORTE "
          "(`recorte_sem_identificador.valores_que_sobraram`, que tira as folhas opacas e CONTA "
          "quantas tirou), ou ela entra em FORA_DA_CONFERENCIA com contagem, motivo e condicao de "
          "saida. Nao ha terceira gaveta."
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
    # E a contagem de cada entrada tem de bater com quantas conferencias ela cobre.
    medido: dict[tuple[str, str], int] = {}
    for arquivo, _linha, agulha, _negada in achados:
        medido[(arquivo, agulha)] = medido.get((arquivo, agulha), 0) + 1
    erradas = {chave: (medido.get(chave, 0), dados[0]) for chave, dados in FORA_DA_CONFERENCIA.items()
               if medido.get(chave, 0) != dados[0]}
    assert not erradas, (
        "contagem declarada que nao fecha (medido, escrito): "
        + ", ".join(f"{chave}: medido {m}, escrito {e}" for chave, (m, e) in sorted(erradas.items()))
    )


def test_todo_motivo_declarado_diz_por_que_aquela_conferencia_nao_depende_do_sorteio():
    """Gaveta de excecao so vale com a prosa escrita: motivo curto e motivo que nao existe."""
    curtos = sorted(chave for chave, (_q, motivo, _saida) in FORA_DA_CONFERENCIA.items() if len(motivo) < 120)
    assert not curtos, f"motivo curto demais em {curtos}: escreva por que esta conferencia nao depende do sorteio"
    sem_saida = sorted(chave for chave, (_q, _motivo, saida) in FORA_DA_CONFERENCIA.items() if len(saida) < 40)
    assert not sem_saida, f"condicao de saida ausente ou curta demais em {sem_saida}"
    for especie, (motivo, saida) in ESPECIES_FORA.items():
        assert len(motivo) >= 120, f"motivo curto demais na especie {especie}"
        assert len(saida) >= 40, f"condicao de saida curta demais na especie {especie}"
    assert not (set(ESPECIES_NO_ESCOPO) & set(ESPECIES_FORA)), "especie no escopo e fora ao mesmo tempo"
    assert set(ESPECIES_NO_ESCOPO) | set(ESPECIES_FORA) == set(ALFABETOS) == set(FORMAS_DE_SORTEIO.values()), (
        "a particao de especie nao cobre o vocabulario de formas de sorteio"
    )


def test_a_varredura_da_suite_acusa_a_forma_proibida_em_fonte_sintetico(tmp_path):
    """CONTROLE POSITIVO da ponta da suite: ela acusa a forma proibida NOMEANDO arquivo e linha.

    Este e o caso que prova que o aceite de cima nao e verde por cegueira. O arquivo sintetico
    repete a forma exata do defeito -- agulha hexadecimal sobre o texto de uma estrutura -- e a
    varredura tem de devolve-la com a linha certa. Ele e escrito em `tmp_path`, FORA da suite, e
    por isso nao entra no inventario de verdade.
    """
    falso = tmp_path / "test_sintetico_proibido.py"
    falso.write_text(
        "def test_cena():\n"
        "    log = {'regras': [{'id': 'ab1001cdef'}]}\n"
        '    assert "1001" not in str(log)\n'
        '    assert "cortesia" not in str(log)\n',
        encoding="utf-8",
    )
    achados = candidatos([falso])
    assert [(arquivo, linha, agulha) for arquivo, linha, agulha, _n in achados] == [
        ("test_sintetico_proibido.py", 3, "1001")
    ], f"a varredura deveria acusar exatamente a linha 3 com a agulha hexadecimal e nada mais: {achados}"
    # E a agulha que o sorteio NAO alcanca fica de fora: `cortesia` tem `o`, `r`, `s` e `i`.
    assert all(agulha != "cortesia" for _a, _l, agulha, _n in achados)
    # A gaveta e por (arquivo, agulha), e este arquivo sintetico nao esta declarado em lugar nenhum:
    # se ele estivesse na suite, o aceite de cima reprovaria nomeando-o.
    assert ("test_sintetico_proibido.py", "1001") not in FORA_DA_CONFERENCIA


def test_a_varredura_nao_confunde_agulha_de_fora_do_alfabeto_com_agulha_de_dentro(tmp_path):
    """MUTACAO do filtro de agulha: ele e estreito, e estreito nos dois sentidos.

    Filtro largo demais transformaria quase toda conferencia da suite em candidato e a tabela de
    excecao em lista a mao de centenas de entradas. Filtro estreito demais deixaria o candidato de
    verdade passar. As quatro agulhas abaixo cercam a fronteira: duas de dentro e duas de fora.
    """
    falso = tmp_path / "test_fronteira.py"
    falso.write_text(
        "def test_cena(texto):\n"
        '    assert "dec0de" in texto\n'
        '    assert "1001" not in texto\n'
        '    assert "DEC0DE" in texto\n'
        '    assert "26.000" not in texto\n',
        encoding="utf-8",
    )
    assert len(conferencias_de_substring([falso])) == 4, "a leitura perdeu alguma das quatro conferencias"
    achados = {(linha, agulha) for _a, linha, agulha, _n in candidatos([falso])}
    assert achados == {(2, "dec0de"), (3, "1001")}, (
        f"o filtro de agulha mudou de largura: {sorted(achados)}. `DEC0DE` fica de fora porque o "
        "gerador do produto so produz hexadecimal MINUSCULO (medido em "
        "test_o_alfabeto_do_sorteio_e_medido_no_gerador_do_produto_e_nao_suposto), e `26.000` fica "
        "de fora porque `.` nao esta em alfabeto de sorteio nenhum."
    )


def test_agulha_que_nao_e_literal_fica_declarada_e_nao_silenciosa(tmp_path):
    """O FURO declarado da varredura, com caso executavel: agulha em f-string nao e vista.

    Furo que so existe na prosa volta como defeito. Aqui ele esta medido: a mesma cena escrita com
    agulha literal e com agulha em f-string, e a varredura ve uma e nao a outra. Quem escrever
    conferencia com agulha montada em tempo de execucao sobre texto com id sorteado nao e pego por
    este arquivo, e e por isso que o furo esta escrito no topo.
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


def test_o_recorte_tira_so_o_identificador_e_conta_quantas_ocorrencias_tirou():
    """O instrumento, medido sozinho: ele tira o id, CONTA, e nao tira mais nada.

    Sem a contagem o recorte poderia nao casar com nada -- conjunto de ids errado, campo que mudou
    de nome -- e a conferencia voltaria a passar sobre o texto inteiro, verde e cega.

    As conferencias deste caso passam pelo proprio recorte, e nao por `in` com agulha literal: a
    varredura de cima vale para este arquivo tambem, e a forma que ela proibe nao pode ser a forma
    com que o instrumento dela se mede.
    """
    ids = {"ab1001cdef", "0123456789"}
    estrutura = {"regras": [{"id": "ab1001cdef", "coluna": "loja", "afetados": 60},
                            {"id": "0123456789", "coluna": "valor", "afetados": 14}],
                 "colunas": ["loja", "valor"]}
    sobraram, acertos = recorte.valores_que_sobraram(estrutura, ids, ("1001", "0123456789"))
    assert acertos == 2, "o recorte nao casou com os dois ids"
    assert sobraram == [], f"sobrou id no recorte: {sobraram}"
    # E o que CARREGA a afirmacao continua la: nome de coluna e contagem.
    presentes, _acertos = recorte.valores_que_sobraram(estrutura, ids, ("loja", "valor", "60"))
    assert presentes == ["loja", "valor", "60"], (
        f"o recorte comeu o que carrega a afirmacao; sobrou so {presentes}"
    )
    # Conjunto de id errado: o recorte nao casa com nada, e a CONTAGEM e quem denuncia isso.
    cegos, acertos_cegos = recorte.valores_que_sobraram(estrutura, {"nao-e-um-id"}, ("1001",))
    assert acertos_cegos == 0 and cegos == ["1001"], (
        "com o conjunto de ids errado o recorte nao tira nada, e a contagem zero e o unico sinal "
        f"disso: {acertos_cegos}, {cegos}"
    )


def test_o_recorte_tira_o_identificador_que_esta_dentro_de_um_texto_maior():
    """A SEGUNDA POSICAO do id: dentro de um texto, e nao sozinho numa folha.

    No registro de correcoes o id e uma folha inteira; numa pagina exportada ou numa trilha ele vem
    no meio de outro texto. As duas posicoes tem de sair, e por isso a troca e por OCORRENCIA. Um
    recorte que so casasse folha inteira passaria calado por toda superficie de texto corrido -- que
    e justamente onde esta familia de defeito tem mais onde se esconder.
    """
    pagina = "<span data-analise='7c1001ab99'>Vendas</span> e de novo 7c1001ab99 no rodape"
    sobraram, acertos = recorte.valores_que_sobraram(pagina, {"7c1001ab99"}, ("1001", "Vendas"))
    assert acertos == 2, f"as duas ocorrencias do id deveriam sair do recorte: {acertos}"
    assert sobraram == ["Vendas"], (
        f"o recorte deveria tirar so o id e deixar o resto do texto: {sobraram}"
    )


def test_o_recorte_nao_esconde_valor_da_base_que_vaza():
    """A outra metade: o recorte nao pode ABSOLVER o que a conferencia existe para acusar.

    So sai do recorte o texto EXATO do id. Valor da base que vaze aparece como folha propria ou
    dentro de uma frase, e tirar `ab1001cdef` de um texto nao tira um `1001` que esteja em outro
    lugar dele -- que e exatamente a cena desenhada aqui: o valor vazado E a agulha que o id tambem
    carregava, a posicao em que um recorte largo demais absolveria o vazamento.
    """
    ids = {"ab1001cdef"}
    vazado = {"regras": [{"id": "ab1001cdef", "chave": "1001", "descricao": "Corrigir valor de Loja Ctr"}]}
    sobraram, acertos = recorte.valores_que_sobraram(vazado, ids, ("Ctr", "cortesia", "1001"))
    assert acertos == 1, "o recorte deveria ter trocado o id, e so o id"
    assert sobraram == ["Ctr", "1001"], f"o recorte escondeu vazamento de verdade: {sobraram}"


def test_o_recorte_nao_deixa_agulha_casar_a_cavalo_de_duas_folhas():
    """O separador: `str(dicionario)` deixava a agulha casar no ENCONTRO de dois campos vizinhos.

    Acusar pelo encontro de duas folhas tambem nao e a afirmacao que o caso quer fazer -- nenhum
    valor da base esta ali. O separador do recorte nao aparece em valor nenhum, entao isso nao pode
    acontecer. A cena abaixo e a forma minima disso: `100` ao lado de `1`.
    """
    estrutura = {"a": "100", "b": "1"}
    # A premissa da cena: emendadas, as duas folhas formam a agulha. Escrita como IGUALDADE, porque
    # a forma `agulha in texto` com agulha hexadecimal e justamente a que este arquivo proibe.
    assert "".join(estrutura.values()) == "1001", "a cena nao reproduz o encontro; refaca o exemplo"
    sobraram, acertos = recorte.valores_que_sobraram(estrutura, set(), ("1001",))
    assert acertos == 0, "nao ha id nesta cena para o recorte tirar"
    assert sobraram == [], "a agulha casou a cavalo de duas folhas: o separador do recorte sumiu"
