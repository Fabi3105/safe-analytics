"""Bloqueia commits com arquivos de dados, arquivos grandes ou credenciais."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

MAX_BYTES = 1024 * 1024
BLOCKED_EXT = {
    ".csv", ".tsv", ".parquet", ".feather", ".arrow", ".avro", ".orc", ".jsonl", ".ndjson",
    ".xlsx", ".xlsm", ".xls", ".ods", ".db", ".sqlite", ".sqlite3", ".duckdb", ".bak", ".dump",
    ".pdf", ".docx", ".pptx", ".pem", ".key", ".p12", ".pfx",
}
BLOCKED_DIRS = {"workspace", "data", "dados", "outputs", "reports", "relatorios"}
SECRET_PATTERNS = {
    "chave privada": re.compile(rb"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}"),
    "token GitHub": re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "chave AWS": re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    "URL com senha": re.compile(rb"\b[a-z][a-z0-9+]*://[^\s:/@]+:[^\s@/{}<]+@"),
    "senha fixa": re.compile(rb"(?i)\b(password|passwd|senha|api_key|secret)\b\s*[=:]\s*[\"'][^\"']{6,}[\"']"),
    # Caminho de maquina: nome de pasta de workspace, caminho de usuario e nome de maquina.
    #
    # ACHADO MEDIDO: este portao deixou entrar, num arquivo versionado, uma linha que derivava o
    # caminho relativo do repositorio CORTANDO TEXTO no nome da pasta de worktree da maquina de quem
    # construiu -- e este repositorio vai a publico. Nao era vazamento de dado, era pior de outra
    # forma: em qualquer checkout com outro nome de pasta aquela linha devolvia o caminho ABSOLUTO
    # inteiro, entao era codigo morto que mentia. O portao nao tinha padrao para isso.
    #
    # `.venv` fica FORA de proposito: `.venv\\Scripts\\python.exe` e caminho relativo e e como as
    # linhas de uso dos scripts deste repositorio invocam o interpretador. Padrao que grita no
    # legitimo acaba desligado.
    #
    # O mesmo padrao e cobrado sobre a arvore inteira em
    # `tests/test_identidade_auditoria.py::test_nenhum_caminho_de_maquina_nos_testes_nem_no_produto`,
    # e os dois sao conferidos um contra o outro: padrao em dois lugares que discordam deixa uma das
    # duas portas aberta.
    "caminho de maquina": re.compile(
        rb"[A-Za-z]:[\\/]+Users[\\/]|/home/[a-z]|/Users/[A-Za-z]|"
        rb"orca[\\/]+workspaces",
        re.I),
}

# ------------------------------------------------------------------------------------------------
# A PARTE DERIVADA, que o padrao congelado nao podia ter
# ------------------------------------------------------------------------------------------------
#
# O padrao acima prometia, nas duas portas, "nome de pasta de workspace, caminho de usuario E NOME DE
# MAQUINA". Nome de maquina nao estava nele: o nome desta maquina entrava em qualquer arquivo
# versionado e as duas portas passavam caladas, com a prosa afirmando o contrario. Promessa escrita
# apresentada como cobertura, sem pino -- a quinta repeticao dessa classe nesta serie, e desta vez
# dentro da guarda que existe exatamente para fecha-la.
#
# POR QUE DERIVADO, e nao acrescentado ao padrao congelado: escrever o nome da maquina (ou da pasta)
# num padrao seria COMETER o vazamento dentro da guarda que o proibe, e num repositorio que vai a
# publico. Entao o nome nunca e escrito em lugar nenhum -- ele e derivado de quem roda, a cada
# execucao, e so existe em memoria.
#
# O literal de nome de pasta saiu daqui pelo mesmo motivo: ele era o nome de uma pasta de
# workspace de uma maquina, escrito dentro do padrao que existe para manter esses nomes fora --
# e citar o literal, ainda que para explicar que saiu, e escreve-lo de novo. `orca[\/]+workspaces` fica,
# porque e generico e pega o caminho inteiro. O que o literal cobria sozinho -- nome NU de pasta --
# passa a ser coberto pela derivacao da pasta de trabalho, e o que sobra e furo declarado e medido em
# `tests/test_identidade_auditoria.py`.

# Nome curto ou comum faz a busca acusar o repositorio inteiro: uma maquina chamada `test` acharia
# `test` em toda parte. Entao nome generico demais NAO e procurado, e a verificacao se declara
# INAPLICAVEL naquela maquina nomeando o motivo -- em vez de acusar.
#
# A escolha entre "inaplicavel" e "acusa" e deliberada e esta presa por caso executavel: guarda que
# grita no legitimo acaba desligada, e esse e o principio que este repositorio ja aplicou ao deixar
# `.venv` fora do padrao congelado.
GENERICOS_DEMAIS = frozenset({
    "test", "tests", "dev", "pc", "localhost", "local", "user", "users", "home", "build", "runner",
    "server", "win", "windows", "mac", "macos", "linux", "node", "ci", "app", "data", "src", "main",
    "temp", "tmp", "admin", "desktop", "laptop", "work", "repo", "git", "python", "code", "sandbox",
})
MINIMO_DO_NOME = 6


def _primeiro_rotulo(valor: str | None) -> str:
    """O primeiro rotulo de um nome, sem dominio, em minusculas."""
    return (valor or "").split(".")[0].strip().lower()


def _procuravel(nome: str) -> tuple[str | None, str]:
    """O nome, se ele pode ser procurado na arvore sem acusar o legitimo. Senao (None, motivo)."""
    if not nome:
        return None, "nao foi possivel derivar o nome de quem roda a verificacao"
    if len(nome) < MINIMO_DO_NOME:
        return None, f"o nome derivado tem {len(nome)} caracteres, menos que o minimo de {MINIMO_DO_NOME}"
    if nome in GENERICOS_DEMAIS:
        return None, "o nome derivado esta na lista de nomes genericos demais para serem procurados"
    if not nome.replace("-", "").replace("_", "").isalnum():
        return None, "o nome derivado tem caractere que nao e letra, digito, hifen nem sublinhado"
    return nome, ""


def nome_da_maquina() -> tuple[str | None, str]:
    """O nome da maquina que roda a verificacao, derivado -- nunca listado. (nome, motivo)."""
    import platform
    import socket

    try:
        bruto = platform.node() or socket.gethostname()
    except OSError:
        return None, "o sistema nao devolveu o nome da maquina"
    return _procuravel(_primeiro_rotulo(bruto))


def nome_da_pasta_de_trabalho(raiz: Path) -> tuple[str | None, str]:
    """O nome da pasta onde o repositorio esta, derivado. (nome, motivo).

    INAPLICAVEL quando a pasta tem o nome do proprio repositorio, que e o caso do clone normal e da
    corrida do CI: ali o nome aparece LEGITIMAMENTE no README, no manifesto do npm e na URL do badge,
    e procura-lo acusaria o repositorio inteiro. Esse ramo e medido, nao suposto.
    """
    nome, motivo = _procuravel(_primeiro_rotulo(raiz.name))
    if nome is None:
        return None, motivo
    do_repositorio = _primeiro_rotulo(_nome_do_repositorio(raiz))
    if not do_repositorio:
        # Sem remoto nao ha com que comparar, e procurar o nome da pasta as cegas pode acusar o
        # repositorio inteiro (e o caso do clone cuja pasta tem o nome do projeto). Nao procurar e o
        # lado seguro: guarda que grita no legitimo acaba desligada.
        return None, "nao foi possivel derivar o nome do repositorio para comparar com o da pasta"
    if nome == do_repositorio:
        return None, "a pasta tem o nome do proprio repositorio, que aparece legitimamente em README, manifesto e URL"
    return nome, ""


def _nome_do_repositorio(raiz: Path) -> str:
    """O nome do repositorio, do remoto. Vazio quando nao ha remoto (clone local, worktree solta)."""
    try:
        saida = subprocess.run(["git", "remote", "get-url", "origin"], cwd=raiz,
                               capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return saida.stdout.strip().rstrip("/").removesuffix(".git").rpartition("/")[2] if saida.returncode == 0 else ""


def padroes_derivados(raiz: Path) -> dict[str, "re.Pattern[bytes]"]:
    r"""Os padroes derivados de quem roda, por rotulo. So os aplicaveis entram.

    Fronteira de palavra dos dois lados: sem ela, um nome de seis letras acharia qualquer palavra que
    o contivesse. A pasta de trabalho e procurada como SEGMENTO DE CAMINHO ou palavra isolada, que e
    a forma em que ela vaza (`...\pasta\...`, `pasta/`).
    """
    padroes: dict[str, re.Pattern[bytes]] = {}
    maquina, _ = nome_da_maquina()
    if maquina:
        padroes["nome de maquina"] = re.compile(rb"(?i)\b" + re.escape(maquina.encode("utf-8")) + rb"\b")
    pasta, _ = nome_da_pasta_de_trabalho(raiz)
    if pasta:
        padroes["pasta de workspace"] = re.compile(rb"(?i)\b" + re.escape(pasta.encode("utf-8")) + rb"\b")
    return padroes


def motivos_de_inaplicavel(raiz: Path) -> dict[str, str]:
    """Por rotulo derivado que NAO entrou, o motivo. Vazio quando todos entraram."""
    motivos = {}
    maquina, motivo_maquina = nome_da_maquina()
    if maquina is None:
        motivos["nome de maquina"] = motivo_maquina
    pasta, motivo_pasta = nome_da_pasta_de_trabalho(raiz)
    if pasta is None:
        motivos["pasta de workspace"] = motivo_pasta
    return motivos


# Os arquivos que podem carregar o padrao de caminho de maquina, e por que. Sem isto o padrao nao
# poderia ser escrito em lugar nenhum -- o portao reprovaria o proprio portao, que foi o que
# aconteceu ao tentar comitar esta regra.
#
# A mesma lista, com a CONTAGEM EXATA de linhas de cada arquivo, vive em
# `tests/test_identidade_auditoria.py::CAMINHO_DE_MAQUINA_DECLARADO`, e as duas sao conferidas uma
# contra a outra: aqui o portao diz QUAIS arquivos, la a suite diz QUANTAS linhas em cada um. Lista
# so aqui deixaria a contagem sem quem a prendesse; lista so la deixaria o commit impossivel.
CAMINHO_DE_MAQUINA_PERMITIDO = {
    # o definidor que MEDE as duas pontas do padrao (o que reprova e o que passa): varre-lo
    # procurando o que ele define reprovaria por definicao.
    #
    # Este arquivo saiu da lista nesta rodada: a unica linha dele que casava o padrao era o literal
    # de nome de pasta, que foi embora. O padrao congelado nao casa o proprio fonte -- `[A-Za-z]:`
    # e `orca[\/]+workspaces` escritos como regex nao sao caminhos --, entao o portao passou a se
    # varrer de verdade, sem permissao nenhuma.
    "tests/test_identidade_auditoria.py",
    # caminhos sinteticos do classificador de destino: o usuario "A" nao existe em maquina nenhuma,
    # e a tabela existe para medir que OneDrive, Dropbox e Box contam como nuvem e Toolbox nao.
    "tests/test_entregas.py",
    # o caminho da area de trabalho DENTRO do Windows Sandbox: a conta que o Sandbox cria sozinho em
    # qualquer maquina, nao usuario desta. O roteiro precisa do caminho literal para copiar o pacote.
    "scripts/teste_sandbox.ps1",
}


def check_path(path: str) -> str | None:
    pure = PurePosixPath(path)
    if pure.name == ".env" or pure.name.startswith(".env."):
        return "arquivo de credenciais"
    if pure.suffix.lower() in BLOCKED_EXT:
        return "formato de dados ou credencial"
    if any(part.lower() in BLOCKED_DIRS for part in pure.parts[:-1]):
        return "pasta de dados"
    return None


def check_content(content: bytes, path: str = "", raiz: Path | None = None) -> str | None:
    if len(content) > MAX_BYTES:
        return "arquivo maior que 1 MB"
    for label, pattern in SECRET_PATTERNS.items():
        if label == "caminho de maquina" and path in CAMINHO_DE_MAQUINA_PERMITIDO:
            continue  # declarado acima, com motivo, e com a contagem presa pela suite
        if pattern.search(content):
            return label
    # E a parte DERIVADA, que nao cabe num padrao congelado porque escrever o nome seria cometer o
    # vazamento. Ela roda nas duas portas: aqui, por arquivo preparado, antes de o commit existir; e
    # sobre a arvore inteira na suite. Nenhum arquivo e permitido aqui: o nome da maquina e da pasta
    # de trabalho nao tem uso legitimo em arquivo versionado nenhum, nem nos definidores do padrao.
    for label, pattern in padroes_derivados(raiz or Path.cwd()).items():
        if pattern.search(content):
            return label
    return None


def main() -> int:
    names = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8").split("\0")
    problems = []
    for name in filter(None, names):
        reason = check_path(name)
        if reason is None:
            blob = subprocess.run(["git", "show", f":{name}"], check=True, capture_output=True).stdout
            reason = check_content(blob, name)
        if reason:
            problems.append((name, reason))
    if problems:
        print("Commit bloqueado para proteger dados sigilosos:", file=sys.stderr)
        for name, reason in problems:
            print(f"  {name}: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
