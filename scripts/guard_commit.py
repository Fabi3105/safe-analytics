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


def check_content(content: bytes) -> str | None:
    if len(content) > MAX_BYTES:
        return "arquivo maior que 1 MB"
    for label, pattern in SECRET_PATTERNS.items():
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
            reason = check_content(blob)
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
