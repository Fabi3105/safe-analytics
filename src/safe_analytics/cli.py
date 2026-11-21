"""Linha de comando. A saida do terminal contem apenas contagens, nunca valores."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .audit import AuditLog
from .connectors import open_source
from .profiler import profile_source


def _write_private(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(content)


def cmd_profile(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace)
    with open_source(args.arquivo, sheet=args.aba) as source:
        result = profile_source(source)
    output = workspace / "perfis" / f"perfil-{result['arquivo_sha256'][:12]}.json"
    _write_private(output, json.dumps(result, ensure_ascii=False, indent=2))
    AuditLog(workspace / "auditoria.jsonl").append(
        "perfil_gerado",
        arquivo_sha256=result["arquivo_sha256"],
        linhas=result["linhas"],
        colunas=result["colunas"],
        versao=__version__,
    )
    print(f"Linhas: {result['linhas']}")
    print(f"Colunas: {result['colunas']}")
    print(f"Linhas duplicadas: {result['linhas_duplicadas']}")
    print(f"Problemas de qualidade: {result['total_problemas']}")
    print(f"Perfil salvo em: {output}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    ok, total, bad = AuditLog(Path(args.workspace) / "auditoria.jsonl").verify()
    if ok:
        print(f"Auditoria integra: {total} eventos.")
        return 0
    print(f"Auditoria ALTERADA. Primeiro evento invalido: {bad}.")
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="safe-analytics", description="Analise local de dados sigilosos.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--workspace", default="workspace", help="pasta local de resultados")
    parser.add_argument("--debug", action="store_true", help="mostra o erro completo, que pode conter dados")
    commands = parser.add_subparsers(dest="comando", required=True)
    profile = commands.add_parser("perfil", help="gera o perfil de um arquivo")
    profile.add_argument("arquivo")
    profile.add_argument("--aba", help="aba do Excel")
    profile.set_defaults(func=cmd_profile)
    verify = commands.add_parser("verificar-auditoria", help="confere a integridade da auditoria")
    verify.set_defaults(func=cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except Exception as error:
        if args.debug:
            raise
        # Mensagens de erro do motor podem citar valores das celulas.
        print(f"Falha: {type(error).__name__}. Use --debug apenas em ambiente seguro.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
