"""Fontes com varias partes, usando dados sinteticos."""

import duckdb
import pytest

from safe_analytics.connectors import open_source
from safe_analytics.profiler import profile_source


def write_parts(folder, count=3):
    folder.mkdir()
    for index in range(count):
        (folder / f"vendas_{index}.csv").write_text(f"Atualizado em: 2026-01-0{index + 1}\nid;valor\n{index};1,50\n{index + 10};2,50\n", encoding="utf-8")
    (folder / "outro.csv").write_text("x\n1\n", encoding="utf-8")


def test_pasta_com_padrao_e_linha_de_metadados(tmp_path):
    folder = tmp_path / "partes"
    write_parts(folder)
    with open_source(folder, all_text=True, pattern="vendas_*.csv", skip_lines=1) as source:
        assert source.con.execute("SELECT count(*), count(DISTINCT id) FROM dados").fetchone() == (6, 6)


def test_pasta_parquet_com_colunas_diferentes(tmp_path):
    folder = tmp_path / "p"
    folder.mkdir()
    duckdb.sql(f"COPY (SELECT 1 AS a, 2 AS b) TO '{(folder / 'a.parquet').as_posix()}' (FORMAT parquet)")
    duckdb.sql(f"COPY (SELECT 3 AS a, 4 AS c) TO '{(folder / 'b.parquet').as_posix()}' (FORMAT parquet)")
    with open_source(folder) as source:
        assert sorted(row[0] for row in source.con.execute("DESCRIBE dados").fetchall()) == ["a", "b", "c"]
        assert profile_source(source)["linhas"] == 2


def test_pasta_nao_le_arquivo_fora_do_padrao(tmp_path):
    folder = tmp_path / "partes"
    write_parts(folder)
    with open_source(folder, all_text=True, pattern="vendas_*.csv", skip_lines=1) as source:
        with pytest.raises(duckdb.Error):
            source.con.execute(f"SELECT * FROM read_csv('{(folder / 'outro.csv').as_posix()}')").fetchall()


def test_pasta_com_formatos_misturados_e_padrao_invalido(tmp_path):
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "a.csv").write_text("a\n1\n", encoding="utf-8")
    (folder / "b.json").write_text('[{"a": 1}]', encoding="utf-8")
    with pytest.raises(ValueError):
        open_source(folder)
    with pytest.raises(ValueError):
        open_source(folder, pattern="../*.csv")


def test_impressao_da_pasta_muda_com_novo_arquivo(tmp_path):
    folder = tmp_path / "partes"
    write_parts(folder)
    with open_source(folder, all_text=True, pattern="vendas_*.csv", skip_lines=1) as source:
        before = source.sha256
    (folder / "vendas_9.csv").write_text("Atualizado em: 2026-02-01\nid;valor\n99;1,00\n", encoding="utf-8")
    with open_source(folder, all_text=True, pattern="vendas_*.csv", skip_lines=1) as source:
        assert source.sha256 != before
