"""Conectores somente leitura. Todos os drivers rodam sem instalacao na maquina."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

import pyarrow as pa

from .connectors import VIEW_NAME, Source, new_engine
from .sqlguard import validate_select

# tipo -> (dialeto SQL, porta padrao, protecao de leitura aplicada pelo proprio banco)
DATABASES: dict[str, dict[str, Any]] = {
    "postgresql": {"nome": "PostgreSQL", "dialeto": "postgres", "porta": 5432, "leitura_no_banco": True},
    "mysql": {"nome": "MySQL / MariaDB", "dialeto": "mysql", "porta": 3306, "leitura_no_banco": True},
    "sqlserver": {"nome": "SQL Server", "dialeto": "tsql", "porta": 1433, "leitura_no_banco": False},
    "oracle": {"nome": "Oracle", "dialeto": "oracle", "porta": 1521, "leitura_no_banco": True},
    "firebird": {"nome": "Firebird", "dialeto": None, "porta": 3050, "leitura_no_banco": False},
    "sqlite": {"nome": "SQLite", "dialeto": "sqlite", "porta": None, "leitura_no_banco": True},
    "duckdb": {"nome": "DuckDB", "dialeto": "duckdb", "porta": None, "leitura_no_banco": True},
    # `readonly=True` do pyodbc e SUGESTAO AO DRIVER, nao imposicao do banco: o driver pode
    # ignora-la em silencio. Por isso a marca e falsa, e e ela que acende o aviso de tela
    # ("use um usuario com permissao apenas de leitura"). Conferida contra o SECURITY.md em
    # tests/test_plataforma.py::test_a_marca_de_leitura_no_banco_concorda_com_o_security_md.
    "odbc": {"nome": "ODBC (driver já existente)", "dialeto": None, "porta": None, "leitura_no_banco": False},
}
BATCH_SIZE = 50_000


@dataclass
class DatabaseConfig:
    tipo: str
    host: str = "localhost"
    porta: int | None = None
    banco: str = ""
    usuario: str = ""
    senha: str = field(default="", repr=False)
    caminho: str = ""
    odbc: str = field(default="", repr=False)
    tls: bool = False

    def __post_init__(self) -> None:
        if self.tipo not in DATABASES:
            raise ValueError("Tipo de banco nao suportado.")
        self.porta = int(self.porta or DATABASES[self.tipo]["porta"] or 0) or None


def connect(cfg: DatabaseConfig):
    if cfg.tipo == "sqlite":
        return sqlite3.connect(f"{Path(cfg.caminho).resolve(strict=True).as_uri()}?mode=ro", uri=True)
    if cfg.tipo == "duckdb":
        import duckdb
        return duckdb.connect(str(Path(cfg.caminho).resolve(strict=True)), read_only=True)
    if cfg.tipo == "postgresql":
        import ssl
        import pg8000.dbapi
        context = ssl.create_default_context() if cfg.tls else None
        con = pg8000.dbapi.connect(user=cfg.usuario, password=cfg.senha, host=cfg.host, port=cfg.porta, database=cfg.banco, ssl_context=context, timeout=30)
        cursor = con.cursor()
        cursor.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        con.commit()
        return con
    if cfg.tipo == "mysql":
        import pymysql
        con = pymysql.connect(host=cfg.host, port=cfg.porta, user=cfg.usuario, password=cfg.senha, database=cfg.banco, charset="utf8mb4", cursorclass=pymysql.cursors.SSCursor, ssl={"ssl": True} if cfg.tls else None, connect_timeout=30)
        with con.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
        return con
    if cfg.tipo == "sqlserver":
        import pymssql
        return pymssql.connect(server=cfg.host, port=str(cfg.porta), user=cfg.usuario, password=cfg.senha, database=cfg.banco, login_timeout=30, charset="UTF-8")
    if cfg.tipo == "oracle":
        import oracledb
        con = oracledb.connect(user=cfg.usuario, password=cfg.senha, dsn=oracledb.makedsn(cfg.host, cfg.porta, service_name=cfg.banco))
        con.cursor().execute("SET TRANSACTION READ ONLY")
        return con
    if cfg.tipo == "firebird":
        import firebirdsql
        return firebirdsql.connect(host=cfg.host, port=cfg.porta, database=cfg.banco, user=cfg.usuario, password=cfg.senha, timeout=30)
    import pyodbc
    return pyodbc.connect(cfg.odbc, readonly=True, timeout=30)


_LIST_SQL = {
    "postgresql": "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1,2",
    "mysql": "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY 1,2",
    "sqlserver": "SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1,2",
    "oracle": "SELECT owner, table_name FROM all_tables WHERE owner = USER ORDER BY 1,2",
    "firebird": "SELECT CAST(NULL AS VARCHAR(1)), TRIM(rdb$relation_name) FROM rdb$relations WHERE COALESCE(rdb$system_flag,0)=0 ORDER BY 2",
    "sqlite": "SELECT NULL, name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY 2",
    "duckdb": "SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1,2",
}


def list_tables(cfg: DatabaseConfig) -> list[dict]:
    con = connect(cfg)
    try:
        cursor = con.cursor()
        if cfg.tipo == "odbc":
            rows = [(r.table_schem, r.table_name) for r in cursor.tables(tableType="TABLE,VIEW")]
        else:
            cursor.execute(_LIST_SQL[cfg.tipo])
            rows = cursor.fetchall()
        return [{"esquema": schema, "tabela": name} for schema, name in rows]
    finally:
        con.close()


def quote_table(tipo: str, schema: str | None, table: str) -> str:
    if tipo == "mysql":
        quote = lambda v: "`" + v.replace("`", "``") + "`"
    elif tipo == "sqlserver":
        quote = lambda v: "[" + v.replace("]", "]]") + "]"
    else:
        quote = lambda v: '"' + v.replace('"', '""') + '"'
    return f"{quote(schema)}.{quote(table)}" if schema else quote(table)


def _normalize(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return None
    if isinstance(value, timedelta):
        return value.total_seconds()
    return value


def _column(values: list) -> pa.Array:
    clean = [_normalize(v) for v in values]
    sample = next((v for v in clean if v is not None), None)
    try:
        if isinstance(sample, Decimal):
            return pa.array(clean, pa.decimal128(38, 10))
        if sample is None:
            return pa.array(clean, pa.string())
        if isinstance(sample, (bool, int, float, str, date, datetime, time)):
            return pa.array(clean)
    except (pa.ArrowInvalid, pa.ArrowTypeError, OverflowError):
        pass
    return pa.array([None if v is None else str(v) for v in clean], pa.string())


def _unique(names: Iterable[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for name in names:
        key = str(name).strip()
        seen[key.lower()] = seen.get(key.lower(), 0) + 1
        result.append(key if seen[key.lower()] == 1 else f"{key}_{seen[key.lower()]}")
    return result


def _insert_batch(engine, names: list[str], rows: list, created: bool) -> None:
    columns = list(zip(*rows))
    batch = pa.table([_column(list(values)) for values in columns], names=names)
    engine.register("_lote", batch)
    try:
        if not created:
            engine.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT * FROM _lote")
            return
        quoted = [ '"' + n.replace('"', '""') + '"' for n in names]
        current = {row[0]: row[1] for row in engine.execute(f"DESCRIBE {VIEW_NAME}").fetchall()}
        incoming = {row[0]: row[1] for row in engine.execute("DESCRIBE _lote").fetchall()}
        for name, column in zip(names, quoted):
            if current[name] != incoming[name] and incoming[name] != "VARCHAR" and current[name] == "VARCHAR":
                continue
            if current[name] != incoming[name]:
                try:
                    engine.execute(f"SELECT TRY_CAST({column} AS {current[name]}) FROM _lote LIMIT 0")
                    bad = engine.execute(f"SELECT count(*) FROM _lote WHERE {column} IS NOT NULL AND TRY_CAST({column} AS {current[name]}) IS NULL").fetchone()[0]
                except Exception:
                    bad = 1
                if bad:
                    engine.execute(f"ALTER TABLE {VIEW_NAME} ALTER COLUMN {column} TYPE VARCHAR")
        engine.execute(f"INSERT INTO {VIEW_NAME} BY NAME SELECT * FROM _lote")
    finally:
        engine.unregister("_lote")


def open_database(cfg: DatabaseConfig, table: str | None = None, schema: str | None = None, sql: str | None = None, memory_limit: str | None = None) -> Source:
    """Copia a consulta para o motor isolado, sem escrever nada no banco de origem."""
    if bool(table) == bool(sql):
        raise ValueError("Informe uma tabela ou uma consulta.")
    dialect = DATABASES[cfg.tipo]["dialeto"]
    query = validate_select(sql, dialect) if sql else f"SELECT * FROM {quote_table(cfg.tipo, schema, table)}"

    engine, temp_dir = new_engine(None, memory_limit)
    remote = None
    try:
        remote = connect(cfg)
        cursor = remote.cursor()
        cursor.execute(query)
        names = _unique(d[0] for d in cursor.description)
        created = False
        while rows := cursor.fetchmany(BATCH_SIZE):
            _insert_batch(engine, names, [tuple(r) for r in rows], created)
            created = True
        if not created:
            typed = ", ".join('"' + n.replace('"', '""') + '" VARCHAR' for n in names)
            engine.execute(f"CREATE TABLE {VIEW_NAME} ({typed})")
        engine.execute("SET lock_configuration=true")
        return Source(None, data_fingerprint(engine), engine, temp_dir)
    except Exception:
        engine.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    finally:
        if remote is not None:
            try:
                remote.rollback()
            except Exception:
                pass
            remote.close()


def data_fingerprint(engine) -> str:
    """Resume o conteudo em um hash que muda quando os dados mudam."""
    columns = [row[0] for row in engine.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    parts = [str(engine.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0])]
    for name in columns:
        quoted = '"' + name.replace('"', '""') + '"'
        parts.append(name)
        parts.append(str(engine.execute(f"SELECT sum(hash({quoted})::HUGEINT) FROM {VIEW_NAME}").fetchone()[0]))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
