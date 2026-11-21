"""Todos os testes usam dados sinteticos criados em pasta temporaria."""

import json

import duckdb
import pytest
from openpyxl import Workbook

from safe_analytics.audit import AuditLog
from safe_analytics.cli import main
from safe_analytics.connectors import open_source
from safe_analytics.profiler import profile_source
from guard_commit import check_content, check_path

SEGREDO = "VALOR_SINTETICO_SIGILOSO"


@pytest.fixture
def csv_file(tmp_path):
    lines = ["id;regiao;valor_texto;quantia;data_evento"]
    for i in range(1, 101):
        region = "Sul" if i % 2 else "Norte"
        lines.append(f"{i};{region};1.234,56;{i * 1.5};2024-01-{(i % 28) + 1:02d}")
    lines.append(f"100;{SEGREDO};1.234,56;;2024-02-01")
    path = tmp_path / "sintetico.csv"
    path.write_text("\n".join(lines), encoding="latin-1")
    return path


def column(result, name):
    return next(c for c in result["detalhe_colunas"] if c["nome"] == name)


def codes(col):
    return {p["codigo"] for p in col["problemas"]}


def test_perfil_csv_classifica_e_detecta_problemas(csv_file):
    with open_source(csv_file) as source:
        result = profile_source(source)
    assert result["linhas"] == 101 and result["colunas"] == 5
    assert column(result, "id")["classe"] == "identificador"
    assert "identificador_com_duplicatas" in codes(column(result, "id"))
    assert column(result, "regiao")["classe"] == "dimensao"
    assert column(result, "quantia")["classe"] == "metrica"
    assert column(result, "quantia")["nulos"] == 1
    assert column(result, "data_evento")["classe"] == "temporal"
    assert "numero_armazenado_como_texto" in codes(column(result, "valor_texto"))


def test_latin1_com_acentos(tmp_path):
    path = tmp_path / "acentos.csv"
    path.write_bytes("região;n\nSão Paulo;1\nGoiás;2\n".encode("latin-1"))
    with open_source(path) as source:
        assert source.con.execute('SELECT count(*) FROM dados WHERE "região" = \'São Paulo\'').fetchone()[0] == 1


def test_excel_com_coluna_mista(tmp_path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["nome", "misto", "nome"])
    sheet.append(["a", 1, "x"])
    sheet.append(["b", "texto", "y"])
    path = tmp_path / "sintetico.xlsx"
    workbook.save(path)
    with open_source(path) as source:
        result = profile_source(source)
    assert result["linhas"] == 2
    assert [c["nome"] for c in result["detalhe_colunas"]] == ["nome", "misto", "nome_2"]


@pytest.mark.parametrize("suffix", ["parquet", "json"])
def test_parquet_e_json(tmp_path, suffix):
    path = tmp_path / f"sintetico.{suffix}"
    if suffix == "parquet":
        duckdb.sql(f"COPY (SELECT range AS id, range * 2 AS v FROM range(10)) TO '{path.as_posix()}' (FORMAT parquet)")
    else:
        path.write_text(json.dumps([{"id": i, "v": i * 2} for i in range(10)]), encoding="utf-8")
    with open_source(path) as source:
        assert profile_source(source)["linhas"] == 10


def test_motor_nao_le_outros_arquivos_nem_muda_configuracao(csv_file, tmp_path):
    other = tmp_path / "outro.csv"
    other.write_text("a\n1\n", encoding="utf-8")
    with open_source(csv_file) as source:
        with pytest.raises(duckdb.Error):
            source.con.execute(f"SELECT * FROM read_csv('{other.as_posix()}')").fetchall()
        with pytest.raises(duckdb.Error):
            source.con.execute("SET enable_external_access=true")
        with pytest.raises(duckdb.Error):
            source.con.execute("SELECT * FROM read_csv('https://example.invalid/a.csv')").fetchall()


def test_terminal_nao_mostra_valores(csv_file, tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "ws"
    monkeypatch.setenv("SAFE_ANALYTICS_SENHA", "senha-de-teste-123")
    assert main(["--workspace", str(workspace), "perfil", str(csv_file), "--mascara", "nenhuma"]) == 0
    captured = capsys.readouterr()
    assert SEGREDO not in captured.out + captured.err
    log = (workspace / "auditoria.jsonl").read_text(encoding="utf-8")
    assert SEGREDO not in log


def test_erro_nao_vaza_mensagem_do_motor(tmp_path, capsys, monkeypatch):
    path = tmp_path / "quebrado.parquet"
    path.write_bytes(SEGREDO.encode())
    monkeypatch.setenv("SAFE_ANALYTICS_SENHA", "senha-de-teste-123")
    assert main(["--workspace", str(tmp_path / "ws"), "perfil", str(path), "--mascara", "nenhuma"]) == 1
    captured = capsys.readouterr()
    assert SEGREDO not in captured.out + captured.err


def test_auditoria_detecta_adulteracao(tmp_path):
    path = tmp_path / "a.jsonl"
    log = AuditLog(path)
    log.append("um", linhas=1)
    log.append("dois", linhas=2)
    assert log.verify() == (True, 2, None)
    path.write_text(path.read_text(encoding="utf-8").replace('"linhas": 1', '"linhas": 9'), encoding="utf-8")
    assert log.verify() == (False, 2, 1)


def test_guarda_de_commit():
    assert check_path("clientes.csv")
    assert check_path("dados/x.txt")
    assert check_path(".env.prod")
    assert check_path("src/safe_analytics/cli.py") is None
    assert check_content(b"postgres://u" + b":abc123@host/db")
    assert check_content(b"def f():\n    return 1\n") is None
