"""Protecao de grupos pequenos nas entregas. Dados sinteticos."""

import duckdb
import pytest
from docx import Document

from safe_analytics.service import Service
from safe_analytics.sigilo import protect_view, suppress, with_group_size
from safe_analytics.vault import Vault
from test_negocio import grava


def test_tamanho_do_grupo_so_em_consulta_agrupada():
    assert "count(*)" in with_group_size("SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC").lower()
    assert with_group_size("SELECT count(*) AS valor FROM dados") is None
    assert with_group_size("SELECT a FROM dados UNION ALL SELECT b FROM dados") is None
    con = duckdb.connect()
    con.execute("CREATE TABLE dados AS SELECT * FROM (VALUES ('a', 10), ('a', 20), ('b', 99)) t(cargo, salario)")
    sql = with_group_size("SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC")
    assert con.execute(sql).fetchall() == [("b", 99.0, 1), ("a", 15.0, 2)], "o ORDER BY por posicao continua valendo"


def test_oculta_numeros_so_dos_grupos_pequenos():
    resultado = {"erro": None, "colunas": ["cargo", "media"], "linhas": [["Analista", 3000.0], ["Diretor", 25000.0]], "tamanhos": [40, 2]}
    protegido, ocultas = suppress(resultado, 5)
    assert ocultas == 1 and protegido["linhas"] == [["Analista", 3000.0], ["Diretor", None]]
    assert resultado["linhas"][1][1] == 25000.0, "o resultado guardado nao muda"
    vista = protect_view({"resultado": {"paineis": {"p": resultado}}, "negocio": {"limites": []}}, 5)
    assert "menos de 5 registros" in vista["negocio"]["limites"][-1]


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


def test_relatorio_protege_e_tela_continua_completa(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n] for n in range(60)] + [["f99", "Diretor", 25000], ["f98", "Diretor", 27000]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {})
    painel = {"id": "p_cargo", "titulo": "Salário médio por cargo", "tipo": "tabela", "sql": "SELECT cargo, round(avg(salario), 2) AS media FROM dados GROUP BY 1 ORDER BY 1"}
    doc = servico.update_panels(doc["id"], [*doc["paineis"], painel])
    doc = servico.set_small_groups(doc["id"], 5)
    tela = doc["resultado"]["paineis"]["p_cargo"]
    assert tela["linhas"] == [["Analista", 3029.5], ["Diretor", 26000.0]] and tela["tamanhos"] == [60, 2]
    saida = tmp_path / "saida"
    saida.mkdir()
    servico.build_report(doc["id"], "docx", str(saida), "relatorio", confirmado=True)
    texto = "\n".join(p.text for p in Document(next(saida.glob("*.docx"))).paragraphs)
    tabelas = " ".join(c.text for t in Document(next(saida.glob("*.docx"))).tables for r in t.rows for c in r.cells)
    assert "26.000" not in tabelas and "26000" not in tabelas, "o salario do grupo de 2 diretores nao sai no relatorio"
    assert "menos de 5 registros" in texto
    with pytest.raises(ValueError):
        servico.set_small_groups(doc["id"], 4)


def test_pdf_e_painel_html_com_grupo_oculto_em_grafico(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n] for n in range(60)] + [["f99", "Diretor", 25000]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {})
    painel = {"id": "p_barra", "titulo": "Salário médio por cargo", "tipo": "barra", "sql": "SELECT cargo, round(avg(salario), 2) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC"}
    doc = servico.update_panels(doc["id"], [*doc["paineis"], painel])
    servico.set_small_groups(doc["id"], 3)
    saida = tmp_path / "saida"
    saida.mkdir()
    servico.build_report(doc["id"], "pdf", str(saida), "relatorio", confirmado=True)
    servico.export_dashboard(doc["id"], "html", str(saida), "painel", confirmado=True)
    html = next(saida.glob("*.html")).read_text(encoding="utf-8")
    assert "25000" not in html and "menos de 3 registros" in html


def test_aviso_antes_de_entregar(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n, "ana@exemplo.com"] for n in range(60)] + [["f99", "Diretor", 25000, "dir@exemplo.com"]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario", "contato"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {"contato": "manter"})
    painel = {"id": "p_cargo", "titulo": "Salário por cargo", "tipo": "tabela", "sql": "SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1"}
    servico.update_panels(doc["id"], [*doc["paineis"], painel])
    pasta = tmp_path / "saida"
    pasta.mkdir()
    avisos = [a["texto"] for a in servico.destination_check(doc["id"], str(pasta), "relatorio", "pdf")["avisos"]]
    assert any("menos de 3 registros" in texto for texto in avisos)
    assert any("contato" in texto for texto in avisos), "coluna pessoal mantida sem mascara pelo analista"
    servico.set_small_groups(doc["id"], 3)
    avisos = [a["texto"] for a in servico.destination_check(doc["id"], str(pasta), "relatorio", "pdf")["avisos"]]
    assert not any("menos de 3 registros" in texto for texto in avisos)
