"""Linha de comando. A saida do terminal contem apenas contagens, nunca valores."""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys
from pathlib import Path

from . import __version__, relogio
from .audit import AuditLog
from .connectors import open_source
from .privacy import apply_privacy, detect_personal
from .profiler import profile_source
from .vault import Vault


def _vault(workspace: Path) -> Vault:
    password = os.environ.get("SAFE_ANALYTICS_SENHA") or getpass.getpass("Senha do cofre: ")
    return Vault.unlock(workspace, password) if Vault.exists(workspace) else Vault.create(workspace, password)


def _decide_privacy(source, mode: str) -> dict[str, str]:
    found = [item for item in detect_personal(source) if item["categoria"]]
    if mode == "nenhuma":
        return {}
    if mode == "auto":
        return {item["coluna"]: item["sugestao"] for item in found}
    if not found:
        return {}
    if not sys.stdin.isatty():
        raise ValueError("Escolha --mascara auto ou --mascara nenhuma.")
    print(f"Colunas com possíveis dados pessoais: {len(found)}")
    answer = input("Aplicar a proteção sugerida? [S/n] ").strip().lower()
    return {item["coluna"]: item["sugestao"] for item in found} if answer in {"", "s", "sim"} else {}


def cmd_profile(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace)
    vault = _vault(workspace)
    with open_source(args.arquivo, sheet=args.aba) as source:
        decisions = _decide_privacy(source, args.mascara)
        summary = apply_privacy(source, decisions, secrets.token_hex(32))
        result = profile_source(source, momento=relogio.agora())
    name = f"perfis/perfil-{result['arquivo_sha256'][:12]}"
    vault.write_json(name, result)
    AuditLog(workspace / "auditoria.jsonl").append(
        "perfil_gerado",
        arquivo_sha256=result["arquivo_sha256"],
        linhas=result["linhas"],
        colunas=result["colunas"],
        privacidade=summary,
        versao=__version__,
    )
    print(f"Linhas: {result['linhas']}")
    print(f"Colunas: {result['colunas']}")
    duplicates = result["linhas_duplicadas"]
    print(f"Linhas duplicadas: {'não calculado (base grande)' if duplicates is None else duplicates}")
    print(f"Problemas de qualidade: {result['total_problemas']}")
    print(f"Colunas protegidas: {sum(summary.values())}")
    print("Perfil salvo no cofre criptografado.")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    ok, total, bad = AuditLog(Path(args.workspace) / "auditoria.jsonl").verify()
    if ok:
        print(f"Auditoria integra: {total} eventos.")
        return 0
    print(f"Auditoria ALTERADA. Primeiro evento invalido: {bad}.")
    return 2


def cmd_open(args: argparse.Namespace) -> int:
    from .app import run
    return run(args.workspace, not args.sem_janela)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="safe-analytics", description="Analise local de dados sigilosos.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--workspace", default="workspace", help="pasta local de resultados")
    parser.add_argument("--debug", action="store_true", help="mostra o erro completo, que pode conter dados")
    commands = parser.add_subparsers(dest="comando", required=True)
    profile = commands.add_parser("perfil", help="gera o perfil de um arquivo")
    profile.add_argument("arquivo")
    profile.add_argument("--aba", help="aba do Excel")
    profile.add_argument("--mascara", choices=["perguntar", "auto", "nenhuma"], default="perguntar")
    profile.set_defaults(func=cmd_profile)
    verify = commands.add_parser("verificar-auditoria", help="confere a integridade da auditoria")
    verify.set_defaults(func=cmd_verify)
    opener = commands.add_parser("abrir", help="abre a interface local")
    opener.add_argument("--sem-janela", action="store_true")
    opener.set_defaults(func=cmd_open)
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
