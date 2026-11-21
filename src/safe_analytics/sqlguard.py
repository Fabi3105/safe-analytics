"""Valida que uma consulta e somente leitura antes de executa-la."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


class UnsafeSQL(ValueError):
    pass


_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Merge", "Command", "Set", "Into", "Lock",
    "Copy", "Attach", "Detach", "TruncateTable", "Use", "Pragma", "Transaction", "Commit", "Rollback",
    "Grant", "Revoke", "LoadData", "Kill", "Refresh", "Cache", "Uncache", "Describe", "Show",
)
FORBIDDEN = tuple(getattr(exp, name) for name in _FORBIDDEN_NAMES if hasattr(exp, name))
BLOCKED_FUNCTIONS = ("read_", "scan_", "sniff_", "parquet_", "glob", "getenv", "query", "load_", "install_", "pg_read", "pg_ls", "lo_", "dblink", "xp_", "sp_", "openrowset", "opendatasource", "utl_", "dbms_", "sleep", "benchmark", "pg_sleep", "duckdb_", "pragma_", "current_setting", "which_secret")


def validate_select(sql: str, dialect: str, allowed_tables: set[str] | None = None) -> str:
    """Aceita uma unica consulta SELECT. Com allowed_tables, limita as tabelas lidas."""
    try:
        statements = [item for item in sqlglot.parse(sql, dialect=dialect) if item is not None]
    except SqlglotError as error:
        raise UnsafeSQL("Consulta invalida.") from error
    if len(statements) != 1:
        raise UnsafeSQL("Envie exatamente uma consulta.")
    root = statements[0]
    if not isinstance(root, exp.Query):
        raise UnsafeSQL("Somente consultas SELECT sao permitidas.")

    cte_names = {cte.alias.lower() for cte in root.find_all(exp.CTE)}
    for node in root.walk():
        if isinstance(node, FORBIDDEN):
            raise UnsafeSQL("A consulta contem uma operacao de escrita ou controle.")
        if isinstance(node, exp.Func):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name.startswith(BLOCKED_FUNCTIONS):
                raise UnsafeSQL("A consulta usa uma funcao bloqueada.")
        if allowed_tables is not None and isinstance(node, exp.Table):
            if not isinstance(node.this, exp.Identifier) or node.db or node.catalog:
                raise UnsafeSQL("A consulta so pode ler as tabelas da analise.")
            table = node.name.lower()
            if table not in cte_names and table not in allowed_tables:
                raise UnsafeSQL("A consulta so pode ler as tabelas da analise.")
    return sql.strip().rstrip(";")
