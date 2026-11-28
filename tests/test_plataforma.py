"""Testes da plataforma com dados sinteticos e banco SQLite real."""

import base64
import io
import json
import sqlite3
from datetime import timedelta

import duckdb
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from safe_analytics.connectors import open_source
from safe_analytics.databases import DatabaseConfig, list_tables, open_database
from safe_analytics.privacy import apply_privacy, detect_personal, valid_cnpj, valid_cpf
from safe_analytics.server import COOKIE, create_app
from safe_analytics.service import Service, _now
from safe_analytics.sqlguard import UnsafeSQL, validate_select
from safe_analytics.vault import Vault, WrongPassword

FRASE_TESTE = "senha-de-teste-123"
CPF = "529.982.247-25"
NOME = "PESSOA_SINTETICA_UNICA"


@pytest.fixture
def base_csv(tmp_path):
    lines = ["id,nome,cpf,email,regiao,valor,data_evento"]
    for i in range(1, 61):
        lines.append(f"{i},{NOME}{i},{CPF},p{i}@exemplo.invalid,{'Sul' if i % 2 else 'Norte'},{i * 10.5},2024-{(i % 12) + 1:02d}-10")
    path = tmp_path / "base.csv"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


@pytest.fixture
def sqlite_db(tmp_path):
    path = tmp_path / "base.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE vendas (id INTEGER, regiao TEXT, valor REAL)")
    con.executemany("INSERT INTO vendas VALUES (?,?,?)", [(i, "Sul" if i % 2 else "Norte", i * 2.5) for i in range(1, 121)])
    con.commit()
    con.close()
    return path


@pytest.mark.parametrize("sql", [
    "DROP TABLE dados", "DELETE FROM dados", "UPDATE dados SET a = 1", "INSERT INTO dados VALUES (1)",
    "SELECT 1; DROP TABLE dados", "COPY dados TO 'x.csv'", "SELECT * FROM read_csv('x.csv')",
    "SELECT * FROM 'x.csv'", "SELECT getenv('PATH')", "SELECT * FROM duckdb_settings()",
    "SELECT * FROM information_schema.tables", "SELECT * FROM outra", "ATTACH 'x.db'",
])
def test_sql_bloqueado(sql):
    with pytest.raises(UnsafeSQL):
        validate_select(sql, "duckdb", {"dados"})


def test_sql_permitido():
    assert validate_select("WITH a AS (SELECT * FROM dados) SELECT count(*) FROM a;", "duckdb", {"dados"})


def test_select_into_bloqueado_no_sql_server():
    with pytest.raises(UnsafeSQL):
        validate_select("SELECT * INTO copia FROM vendas", "tsql")


def test_documentos():
    assert valid_cpf(CPF) and not valid_cpf("111.111.111-11")
    assert valid_cnpj("11.222.333/0001-81") and not valid_cnpj("11.222.333/0001-82")


def test_privacidade_remove_original(base_csv):
    with open_source(base_csv) as source:
        found = {item["coluna"]: item for item in detect_personal(source)}
        assert found["cpf"]["categoria"] == "CPF" and found["email"]["categoria"] == "E-mail"
        assert found["regiao"]["categoria"] is None
        assert all(NOME not in json.dumps(item) and CPF not in json.dumps(item) for item in found.values())
        apply_privacy(source, {"nome": "mascarar", "cpf": "pseudonimizar", "email": "remover"}, "chave")
        columns = [row[0] for row in source.con.execute("DESCRIBE dados").fetchall()]
        assert "email" not in columns
        dump = str(source.con.execute("SELECT * FROM dados").fetchall())
        assert NOME not in dump and CPF not in dump


def test_cofre(tmp_path):
    vault = Vault.create(tmp_path / "c", FRASE_TESTE)
    vault.write_json("analises/a", {"x": NOME})
    raw = (tmp_path / "c" / "cifrado" / "analises" / "a.bin").read_bytes()
    assert NOME.encode() not in raw
    assert Vault.unlock(tmp_path / "c", FRASE_TESTE).read_json("analises/a") == {"x": NOME}
    with pytest.raises(WrongPassword):
        Vault.unlock(tmp_path / "c", "senha-errada-999")


def test_sqlite_somente_leitura(sqlite_db):
    cfg = DatabaseConfig(tipo="sqlite", caminho=str(sqlite_db))
    assert list_tables(cfg) == [{"esquema": None, "tabela": "vendas"}]
    before = sqlite_db.read_bytes()
    with open_database(cfg, table="vendas") as source:
        assert source.con.execute("SELECT count(*), sum(valor) FROM dados").fetchone() == (120, 18150.0)
    assert sqlite_db.read_bytes() == before
    with pytest.raises(UnsafeSQL):
        open_database(cfg, sql="DELETE FROM vendas")


def test_lotes_com_tipos_diferentes(tmp_path, monkeypatch):
    monkeypatch.setattr("safe_analytics.databases.BATCH_SIZE", 2)
    path = tmp_path / "m.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE t (a)")
    con.executemany("INSERT INTO t VALUES (?)", [(1,), (2,), ("texto",), (None,), (3.5,)])
    con.commit()
    con.close()
    with open_database(DatabaseConfig(tipo="sqlite", caminho=str(path)), table="t") as source:
        assert source.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 5


def test_motor_temporario_cifrado(base_csv):
    with open_source(base_csv) as source:
        assert source.con.execute("SELECT current_setting('temp_file_encryption')").fetchone()[0] is True


def fonte_sqlite(path):
    return {"tipo": "banco", "tabela": "vendas", "conexao": {"tipo": "sqlite", "caminho": str(path)}}


def test_atualizacao_automatica_detecta_mudanca(tmp_path, sqlite_db):
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE_TESTE)
    doc = service.create("Vendas", fonte_sqlite(sqlite_db), {})
    assert doc["resultado"]["versao"] == 1
    moment = _now() + timedelta(minutes=16)
    assert service.run_due(moment) == 1
    assert service.get(doc["id"])["resultado"]["versao"] == 1
    con = sqlite3.connect(sqlite_db)
    con.execute("INSERT INTO vendas VALUES (999, 'Sul', 100)")
    con.commit()
    con.close()
    assert service.run_due(_now()) == 0
    assert service.run_due(_now() + timedelta(minutes=16)) == 1
    updated = service.get(doc["id"])
    assert updated["resultado"]["versao"] == 2 and updated["resultado"]["perfil"]["linhas"] == 121
    assert service.audit.verify()[0]


def test_senha_do_banco_nunca_e_gravada(tmp_path):
    service = Service(tmp_path / "ws")
    clean, secret = service.split_secret({"tipo": "banco", "conexao": {"tipo": "postgresql", "senha": "SEGREDO_DB"}})
    assert "senha" not in clean["conexao"] and secret == {"senha": "SEGREDO_DB"}


def _png():
    buffer = io.BytesIO()
    image = Image.new("RGB", (120, 60), "#ffffff")
    image.paste((180, 30, 40), (0, 0, 80, 60))
    image.save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


@pytest.fixture
def client(tmp_path):
    service = Service(tmp_path / "pendrive" / "workspace")
    app = create_app(service, "token-unico", 1)
    test = TestClient(app, headers={"origin": "http://testserver"})
    yield test, service
    service.shutdown()


def test_trocar_cliente_limpa_marca_do_cliente_anterior(tmp_path):
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE_TESTE)
    service.save_identity({"analista": "Analista", "empresa": "Cliente A", "logo": _png()})
    service.save_theme({"referencia": _png(), "modelo_docx": base64.b64encode(b"PK-modelo").decode()})
    assert service.theme()["modelo_docx"]
    service.save_identity({"analista": "Analista", "empresa": "cliente a"})
    assert service.theme()["modelo_docx"]
    service.save_identity({"analista": "Analista", "empresa": "Cliente B", "remover_logo": True})
    theme = service.theme()
    assert theme["cor_primaria"] == "#1c5cab" and theme["modelo_docx"] is None and not service.identity()["logo"]


def test_api_exige_sessao_e_token_unico(client):
    test, _ = client
    assert test.get("/api/estado").status_code == 401
    assert test.get("/entrar?t=errado", follow_redirects=False).status_code == 403
    assert test.get("/entrar?t=token-unico", follow_redirects=False).status_code == 303
    assert test.cookies.get(COOKIE)
    response = test.get("/api/estado")
    assert response.status_code == 200 and "default-src 'none'" in response.headers["content-security-policy"]
    assert test.get("/entrar?t=token-unico", follow_redirects=False).status_code == 403


def test_api_bloqueia_host_e_origem(client):
    test, _ = client
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.get("/api/estado", headers={"host": "malicioso.example"}).status_code == 403
    assert test.post("/api/desbloquear", json={"senha": FRASE_TESTE}, headers={"origin": "http://malicioso.example"}).status_code == 403


def test_janela_de_pastas_exige_sessao_e_devolve_so_o_caminho(client, monkeypatch, tmp_path):
    from safe_analytics import seletor
    test, _ = client
    pedidos = []
    monkeypatch.setattr(seletor, "choose_folder", lambda inicial: pedidos.append(inicial) or str(tmp_path))
    assert test.post("/api/pastas/escolher", json={"inicial": None}).status_code == 401
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.post("/api/pastas/escolher", json={"inicial": "D:\\Relatorios"}).json() == {"pasta": str(tmp_path)}
    monkeypatch.setattr(seletor, "choose_folder", lambda inicial: None)
    assert test.post("/api/pastas/escolher", json={}).json() == {"pasta": None}, "cancelar nao muda a pasta"

    def aberta(inicial):
        raise RuntimeError("A janela de escolha de pasta já está aberta.")
    monkeypatch.setattr(seletor, "choose_folder", aberta)
    resposta = test.post("/api/pastas/escolher", json={})
    assert resposta.status_code == 400 and "já está aberta" in resposta.json()["detail"]
    assert pedidos == ["D:\\Relatorios"]


def test_fluxo_completo_com_relatorios(client, base_csv):
    test, service = client
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.post("/api/desbloquear", json={"senha": FRASE_TESTE}).status_code == 200
    fonte = {"tipo": "arquivo", "caminho": str(base_csv)}
    suggestions = test.post("/api/privacidade", json={"fonte": fonte}).json()
    decisions = {s["coluna"]: s["sugestao"] for s in suggestions if s["categoria"]}
    assert decisions["cpf"] == "pseudonimizar"
    # Mascarado, o CPF sai dos papeis e o painel padrao continua sendo o testado aqui.
    decisions["cpf"] = "mascarar"
    assert test.post("/api/analises", json={"nome": "Teste", "fonte": fonte, "decisoes": decisions}).status_code == 400
    assert test.put("/api/identificacao", json={"dados": {"analista": "", "empresa": "X"}}).status_code == 400
    assert test.put("/api/identificacao", json={"dados": {"analista": "Analista Exemplo", "cargo": "Cientista de dados", "empresa": "Cliente A", "logo": _png()}}).status_code == 200
    assert test.get("/api/estado").json()["identificado"] is True
    created = test.post("/api/analises", json={"nome": "Teste", "fonte": fonte, "decisoes": decisions})
    assert created.status_code == 200
    assert created.json()["identificacao"]["empresa"] == "Cliente A" and created.json()["identificacao"]["logo"]
    test.put("/api/identificacao", json={"dados": {"analista": "Analista Exemplo", "empresa": "Cliente B", "remover_logo": True}})
    assert test.get(f"/api/analises/{created.json()['id']}").json()["identificacao"]["empresa"] == "Cliente A"
    doc = created.json()
    assert "chave_pseudonimo" not in doc and NOME not in created.text and CPF not in created.text
    assert all(not r["erro"] for r in doc["resultado"]["paineis"].values())
    theme = test.put("/api/tema", json={"alteracoes": {"empresa": "Empresa Exemplo", "referencia": _png()}}).json()
    assert theme["cor_primaria"] != "#1c5cab" and not theme["logo"]
    classes = {c["nome"]: c for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
    assert all(classes[n]["classe"] == "protegida" and not classes[n]["problemas"] and not classes[n]["mais_frequentes"] for n in ("nome", "cpf", "email"))
    assert not {"nome", "cpf", "email"} & {o["coluna"] for o in doc["resultado"]["filtros"]}
    invalid = base64.b64encode(b"isto nao e uma imagem").decode()
    assert test.put("/api/tema", json={"alteracoes": {"referencia": invalid}}).status_code == 400
    for formato in ("pdf", "docx"):
        report = test.post(f"/api/analises/{doc['id']}/relatorio", json={"formato": formato})
        assert report.status_code == 200
        with open(report.json()["caminho"], "rb") as handle:
            assert handle.read(4) in (b"%PDF", b"PK\x03\x04")
    panels = doc["paineis"] + [{"titulo": "Por região", "tipo": "tabela", "sql": "SELECT regiao, count(*) n FROM dados GROUP BY 1"}]
    assert test.put(f"/api/analises/{doc['id']}/paineis", json={"paineis": panels}).status_code == 200
    bad = panels + [{"titulo": "x", "tipo": "tabela", "sql": "SELECT * FROM read_csv('x.csv')"}]
    assert test.put(f"/api/analises/{doc['id']}/paineis", json={"paineis": bad}).status_code == 400
    current = test.get(f"/api/analises/{doc['id']}").json()
    filter_column = next(o for o in current["resultado"]["filtros"] if o["coluna"] == "regiao")
    assert filter_column["valores"] == ["Norte", "Sul"]
    sliced = test.post(f"/api/analises/{doc['id']}/filtrar", json={"filtros": {"regiao": "Sul"}}).json()
    assert sliced["p_total"]["linhas"] == [[30]]
    assert test.post(f"/api/analises/{doc['id']}/filtrar", json={"filtros": {"cpf": "x"}}).status_code == 400
    assert test.get("/api/auditoria").json()["integra"] is True
    stored = b"".join(p.read_bytes() for p in (service.workspace / "cifrado").rglob("*.bin"))
    assert NOME.encode() not in stored
    log = (service.workspace / "auditoria.jsonl").read_text(encoding="utf-8")
    assert NOME not in log and CPF not in log
