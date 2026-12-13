"""Bloqueia commits com arquivos de dados, arquivos grandes ou credenciais."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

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
        rb"orca[\\/]+workspaces|[\\/]petrel[\\/]|petrel/",
        re.I),
}


# Os arquivos que podem carregar o padrao de caminho de maquina, e por que. Sem isto o padrao nao
# poderia ser escrito em lugar nenhum -- o portao reprovaria o proprio portao, que foi o que
# aconteceu ao tentar comitar esta regra.
#
# A mesma lista, com a CONTAGEM EXATA de linhas de cada arquivo, vive em
# `tests/test_identidade_auditoria.py::CAMINHO_DE_MAQUINA_DECLARADO`, e as duas sao conferidas uma
# contra a outra: aqui o portao diz QUAIS arquivos, la a suite diz QUANTAS linhas em cada um. Lista
# so aqui deixaria a contagem sem quem a prendesse; lista so la deixaria o commit impossivel.
CAMINHO_DE_MAQUINA_PERMITIDO = {
    # os dois definidores do padrao: varrer o definidor procurando o que ele define reprova por
    # definicao, e o arquivo de teste tambem MEDE as duas pontas (o que reprova e o que passa).
    "scripts/guard_commit.py",
    "tests/test_identidade_auditoria.py",
    # caminhos sinteticos do classificador de destino: o usuario "A" nao existe em maquina nenhuma,
    # e a tabela existe para medir que OneDrive, Dropbox e Box contam como nuvem e Toolbox nao.
    "tests/test_entregas.py",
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


def check_content(content: bytes, path: str = "") -> str | None:
    if len(content) > MAX_BYTES:
        return "arquivo maior que 1 MB"
    for label, pattern in SECRET_PATTERNS.items():
        if label == "caminho de maquina" and path in CAMINHO_DE_MAQUINA_PERMITIDO:
            continue  # declarado acima, com motivo, e com a contagem presa pela suite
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
