"""Testa os conectores contra bancos reais em conteineres descartaveis e dados sinteticos."""

from __future__ import annotations

import secrets
import socket
import subprocess
import sys
import time
from datetime import date
from decimal import Decimal

from safe_analytics.databases import CANAL_CLARO, DatabaseConfig, connect, list_tables, open_database
from safe_analytics.privacy import apply_privacy, detect_personal
from safe_analytics.profiler import profile_source
from safe_analytics.sqlguard import UnsafeSQL

ROWS = 1000
CREDENTIAL = "Aa1" + secrets.token_hex(12)  # atende as regras de SQL Server e Oracle
USER = "analista"
FIREBIRD_FILE = "/var/lib/firebird/data/teste.fdb"

TARGETS = {
    "postgresql": {
        "imagem": "postgres:17-alpine", "porta": 5432, "tipo": "postgresql", "banco": "teste", "usuario": USER,
        "env": {"POSTGRES_USER": USER, "POSTGRES_PASSWORD": CREDENTIAL, "POSTGRES_DB": "teste"}, "bloqueia": True,
    },
    "mysql": {
        "imagem": "mysql:8.4", "porta": 3306, "tipo": "mysql", "banco": "teste", "usuario": USER,
        "env": {"MYSQL_RANDOM_ROOT_PASSWORD": "yes", "MYSQL_USER": USER, "MYSQL_PASSWORD": CREDENTIAL, "MYSQL_DATABASE": "teste"}, "bloqueia": True,
    },
    "mariadb": {
        "imagem": "mariadb:11", "porta": 3306, "tipo": "mysql", "banco": "teste", "usuario": USER,
        "env": {"MARIADB_RANDOM_ROOT_PASSWORD": "yes", "MARIADB_USER": USER, "MARIADB_PASSWORD": CREDENTIAL, "MARIADB_DATABASE": "teste"}, "bloqueia": True,
    },
    "firebird": {
        "imagem": "firebirdsql/firebird:5", "porta": 3050, "tipo": "firebird", "banco": FIREBIRD_FILE, "usuario": USER,
        "env": {"FIREBIRD_ROOT_PASSWORD": CREDENTIAL, "FIREBIRD_USER": USER, "FIREBIRD_PASSWORD": CREDENTIAL, "FIREBIRD_DATABASE": "teste.fdb"}, "bloqueia": False,
    },
    # As imagens abaixo exigem aceitar a licenca de desenvolvedor de cada fabricante.
    "sqlserver": {
        "imagem": "mcr.microsoft.com/mssql/server:2022-latest", "porta": 1433, "tipo": "sqlserver", "banco": "master", "usuario": "sa",
        "env": {"ACCEPT_EULA": "Y", "MSSQL_PID": "Developer", "MSSQL_SA_PASSWORD": CREDENTIAL, "MSSQL_MEMORY_LIMIT_MB": "2048"}, "bloqueia": False,
    },
    "oracle": {
        "imagem": "gvenzl/oracle-free:23-slim", "porta": 1521, "tipo": "oracle", "banco": "FREEPDB1", "usuario": USER,
        "env": {"ORACLE_PASSWORD": CREDENTIAL, "APP_USER": USER, "APP_USER_PASSWORD": CREDENTIAL}, "bloqueia": True,
    },
}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def raw_connection(cfg: DatabaseConfig):
    """Conexao de carga, separada da conexao somente leitura do produto."""
    if cfg.tipo == "postgresql":
        import pg8000.dbapi
        return pg8000.dbapi.connect(user=cfg.usuario, password=cfg.senha, host=cfg.host, port=cfg.porta, database=cfg.banco, timeout=5)
    if cfg.tipo == "mysql":
        import pymysql
        return pymysql.connect(host=cfg.host, port=cfg.porta, user=cfg.usuario, password=cfg.senha, database=cfg.banco, connect_timeout=5)
    if cfg.tipo == "sqlserver":
        import pymssql
        return pymssql.connect(server=cfg.host, port=str(cfg.porta), user=cfg.usuario, password=cfg.senha, database=cfg.banco, login_timeout=5)
    if cfg.tipo == "oracle":
        import oracledb
        return oracledb.connect(user=cfg.usuario, password=cfg.senha, dsn=oracledb.makedsn(cfg.host, cfg.porta, service_name=cfg.banco), tcp_connect_timeout=5)
    import firebirdsql
    return firebirdsql.connect(host=cfg.host, port=cfg.porta, database=cfg.banco, user=cfg.usuario, password=cfg.senha, timeout=5)


def wait_ready(cfg: DatabaseConfig, seconds: int = 600):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            return raw_connection(cfg)
        except Exception:
            time.sleep(2)
    raise TimeoutError("banco nao ficou pronto")


def seed(cfg: DatabaseConfig) -> None:
    con = wait_ready(cfg)
    cursor = con.cursor()
    text = "VARCHAR(40)"
    cursor.execute(f"CREATE TABLE vendas (id INTEGER PRIMARY KEY, email {text}, regiao {text}, valor DECIMAL(12,2), dia DATE)")
    con.commit()
    marks = {"postgresql": ["%s"] * 5, "mysql": ["%s"] * 5, "sqlserver": ["%s"] * 5, "oracle": [f":{n}" for n in range(1, 6)]}.get(cfg.tipo, ["?"] * 5)
    insert = f"INSERT INTO vendas (id, email, regiao, valor, dia) VALUES ({','.join(marks)})"
    for i in range(1, ROWS + 1):
        cursor.execute(insert, (i, f"p{i}@exemplo.invalid", "Sul" if i % 2 else "Norte", Decimal(i) / 4, date(2024, (i % 12) + 1, 10)))
    con.commit()
    con.close()


def check(name: str, target: dict) -> None:
    port = free_port()
    container = f"safe-analytics-teste-{name}-{secrets.token_hex(3)}"
    env = [item for key, value in target["env"].items() for item in ("-e", f"{key}={value}")]
    subprocess.run(["docker", "run", "-d", "--rm", "--name", container, "-p", f"127.0.0.1:{port}:{target['porta']}", *env, target["imagem"]],
                   check=True, capture_output=True, timeout=1800)
    try:
        # Conteiner descartavel em 127.0.0.1, sem TLS: a postura e EM CLARO, e escrita aqui.
        # Sem ela valeria o padrao do produto (exigir e verificar), que nao fecha contra estas
        # imagens -- e cair sozinho para uma postura mais fraca e o que o produto nao faz.
        cfg = DatabaseConfig(tipo=target["tipo"], host="127.0.0.1", porta=port, banco=target["banco"], usuario=target["usuario"], senha=CREDENTIAL, canal=CANAL_CLARO)
        seed(cfg)
        tables = [t["tabela"].lower() for t in list_tables(cfg)]
        assert "vendas" in tables, "tabela nao listada"
        with open_database(cfg, sql="SELECT id, email, regiao, valor, dia FROM vendas") as source:
            assert source.con.execute("SELECT count(*), sum(valor) FROM dados").fetchone() == (ROWS, Decimal(ROWS * (ROWS + 1)) / 8), "totais divergentes"
            found = {c["coluna"].lower(): c for c in detect_personal(source)}
            assert found["email"]["categoria"] == "E-mail", "e-mail nao detectado"
            email = next(c["coluna"] for c in found.values() if c["coluna"].lower() == "email")
            apply_privacy(source, {email: "mascarar"}, "chave")
            assert "@" not in str(source.con.execute(f'SELECT "{email}" FROM dados').fetchall()), "mascara falhou"
            assert profile_source(source)["linhas"] == ROWS
        try:
            open_database(cfg, sql="DELETE FROM vendas")
            raise AssertionError("validador aceitou escrita")
        except UnsafeSQL:
            pass
        protected = "nao se aplica"
        if target["bloqueia"]:
            con = connect(cfg)
            try:
                try:
                    cursor = con.cursor()
                    cursor.execute("UPDATE vendas SET regiao = 'X' WHERE id = 1")
                    raise AssertionError("banco aceitou escrita na sessao somente leitura")
                except AssertionError:
                    raise
                except Exception:
                    protected = "sim"
            finally:
                con.close()
        check_con = raw_connection(cfg)
        cursor = check_con.cursor()
        cursor.execute("SELECT COUNT(*) FROM vendas WHERE regiao = 'X'")
        assert cursor.fetchone()[0] == 0, "dados alterados"
        check_con.close()
        print(f"OK {name}: leitura, totais, mascara e bloqueio de escrita (sessao somente leitura: {protected})", flush=True)
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=60)


def main() -> int:
    failures = 0
    for name in sys.argv[1:] or TARGETS:
        try:
            check(name, TARGETS[name])
        except Exception as error:
            failures += 1
            print(f"FALHA {name}: {type(error).__name__}: {str(error)[:160]}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
