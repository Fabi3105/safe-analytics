"""Higienizacao e exportacao com dados sinteticos."""

import csv
import sqlite3

import duckdb
import pytest
from openpyxl import load_workbook

from safe_analytics.cleaning import clean_source, export_clean, snake_case
from safe_analytics.connectors import open_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"


@pytest.fixture
def dirty(tmp_path):
    path = tmp_path / "suja.csv"
    path.write_text(
        "Nome Região;Valor Total;CEP;Data Venda;Código;Ambíguo;Fórmula\n"
        "  Sul ;1.234,56;01001000;31/01/2024;10;1.234;=1+1\n"
        "N/A;10,50;29000000;15/02/2024;20;2.500;texto\n"
        "Norte;;30100000;;30;3.750;\n"
        "Norte;;30100000;;30;3.750;\n",
        encoding="utf-8",
    )
    return path


def info(log, name):
    return next(c for c in log["colunas"] if c["final"] == name)


def test_nomes():
    assert snake_case("Nome Região") == "nome_regiao"
    assert snake_case("valorTotal") == "valor_total"
    assert snake_case("2024 Meta") == "c_2024_meta"


def test_higienizacao_conservadora(dirty):
    with open_source(dirty, all_text=True) as source:
        log = clean_source(source, {"remover_duplicatas": True})
        types = {row[0]: row[1] for row in source.con.execute("DESCRIBE dados").fetchall()}
        assert types["valor_total"].startswith("DECIMAL")
        assert types["data_venda"] == "DATE"
        assert types["cep"] == "VARCHAR"
        assert types["ambiguo"] == "VARCHAR"
        assert log["duplicatas_removidas"] == 1 and log["linhas_saida"] == 3
        assert float(source.con.execute("SELECT sum(valor_total) FROM dados").fetchone()[0]) == pytest.approx(1245.06)
        assert source.con.execute("SELECT count(*) FROM dados WHERE cep = '01001000'").fetchone()[0] == 1
        assert source.con.execute("SELECT count(*) FROM dados WHERE nome_regiao IS NULL").fetchone()[0] == 1
        assert source.con.execute("SELECT count(*) FROM dados WHERE nome_regiao = 'Sul'").fetchone()[0] == 1
        assert "ambíguo" in info(log, "ambiguo")["observacao"]
        assert "Sul" not in str(log)


def test_duplicatas_nao_sao_removidas_por_padrao(dirty):
    with open_source(dirty, all_text=True) as source:
        assert clean_source(source)["linhas_saida"] == 4


def test_conversao_nao_perde_valor_invalido(tmp_path):
    path = tmp_path / "misto.csv"
    path.write_text("v\n10\n20\nabc\n", encoding="utf-8")
    with open_source(path, ) as source:
        clean_source(source)
        assert source.con.execute("DESCRIBE dados").fetchone()[1] == "VARCHAR"
        assert source.con.execute("SELECT count(*) FROM dados WHERE v = 'abc'").fetchone()[0] == 1


def test_data_brasileira_com_zero_a_esquerda_e_data(tmp_path):
    path = tmp_path / "datas.csv"
    path.write_text("dia;cep\n01/02/2025;01001000\n09/12/2025;02002000\n", encoding="utf-8")
    with open_source(path, all_text=True) as source:
        clean_source(source)
        types = {row[0]: row[1] for row in source.con.execute("DESCRIBE dados").fetchall()}
        assert types == {"dia": "DATE", "cep": "VARCHAR"}
        assert str(source.con.execute("SELECT min(dia) FROM dados").fetchone()[0]) == "2025-02-01"


def test_horarios_com_e_sem_fracao_de_segundo(tmp_path):
    path = tmp_path / "horarios.csv"
    path.write_text("Partida\n2024-01-01 10:00:00\n2024-01-01 10:00:00.000000001\nnull\n", encoding="utf-8")
    with open_source(path, all_text=True) as source:
        clean_source(source)
        assert source.con.execute("DESCRIBE dados").fetchone()[1] == "TIMESTAMP_NS"
        assert source.con.execute("SELECT count(partida), count(DISTINCT partida) FROM dados").fetchone() == (2, 2)


@pytest.mark.parametrize("fmt", ["parquet", "csv", "xlsx", "sqlite", "duckdb"])
def test_exportacao(dirty, tmp_path, fmt):
    folder = tmp_path / "saida"
    with open_source(dirty, all_text=True) as source:
        log = clean_source(source)
        result = export_clean(source, folder, "base", fmt, log, {"Nome Região": "manter"})
    path = folder / f"base.{fmt}"
    assert path.exists() and len(result["sha256"]) == 64
    if fmt == "parquet":
        assert duckdb.sql(f"SELECT count(*) FROM '{path.as_posix()}'").fetchone()[0] == 4
    elif fmt == "sqlite":
        con = sqlite3.connect(path)
        assert con.execute("SELECT count(*) FROM dados").fetchone()[0] == 4
        con.close()
    elif fmt == "duckdb":
        con = duckdb.connect(str(path), read_only=True)
        assert con.execute("SELECT count(*) FROM dados").fetchone()[0] == 4
        con.close()
    elif fmt == "xlsx":
        sheet = load_workbook(path).active
        assert sheet.max_row == 5
        formula = [c for row in sheet.iter_rows() for c in row if c.value == "=1+1"]
        assert formula and formula[0].data_type == "s"
    with open(result["dicionario"], encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    assert rows[0]["coluna_original"] == "Nome Região" and rows[0]["coluna_final"] == "nome_regiao"


def test_exportacao_respeita_mascara(tmp_path):
    path = tmp_path / "pessoas.csv"
    path.write_text("nome;valor\nPESSOA_UNICA_A;1\nPESSOA_UNICA_B;2\n", encoding="utf-8")
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("Pessoas", {"tipo": "arquivo", "caminho": str(path)}, {"nome": "mascarar"})
    result = service.export_base(doc["id"], "csv")
    with open(result["caminho"], encoding="utf-8") as handle:
        assert "PESSOA_UNICA" not in handle.read()
    assert service.audit.verify()[0]
