"""So os graficos compativeis com os dados podem ser oferecidos ou salvos."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from safe_analytics.analysis import compatible_charts, label_kind, resolve_chart
from safe_analytics.report import _chart
from safe_analytics.service import Service
from safe_analytics.vault import Vault

ROOT = Path(__file__).resolve().parents[1]
SOMA = "SELECT a, sum(v) FROM dados GROUP BY 1"
MEDIA = "SELECT a, avg(v) FROM dados GROUP BY 1"
CASOS = {
    "mensal": ({"tipo": "linha", "sql": SOMA}, {"colunas": ["periodo", "total"], "linhas": [["2025-01", 10], ["2025-02", 20], ["2025-03", 15]]}),
    "datas": ({"tipo": "linha", "sql": SOMA}, {"colunas": ["dia", "total"], "linhas": [["2025-01-01", 1], ["2025-01-02", 2]]}),
    "categorias_soma": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["regiao", "total"], "linhas": [["Sul", 10], ["Norte", 5], ["Leste", 2]]}),
    "categorias_media": ({"tipo": "barra", "sql": MEDIA}, {"colunas": ["regiao", "media"], "linhas": [["Sul", 10.5], ["Norte", 5.1]]}),
    "muitas_categorias": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["c", "t"], "linhas": [[f"G{i}", i + 1] for i in range(7)]}),
    "com_negativo": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["c", "t"], "linhas": [["A", 10], ["B", -2]]}),
    "faixas": ({"tipo": "histograma", "sql": "SELECT faixa, count(*) FROM f"}, {"colunas": ["faixa", "n"], "linhas": [[1.5, 3], [2.5, 8], [3.5, 2]]}),
    "codigo_quatro_digitos": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["codigo", "t"], "linhas": [["1234", 2], ["0042", 3]]}),
    "um_item": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["c", "t"], "linhas": [["A", 10]]}),
    "sem_numero": ({"tipo": "tabela", "sql": "SELECT a, b FROM dados"}, {"colunas": ["a", "b"], "linhas": [["x", "y"]]}),
    "projecao": ({"tipo": "linha", "sql": SOMA, "visual": {"series": ["realizado", "projecao"]}},
                 {"colunas": ["periodo", "realizado", "projecao"], "linhas": [["2025-01", 10, None], ["2025-02", 12, 12], ["2025-03", None, 14]]}),
}


def test_serie_temporal_nunca_oferece_rosca_nem_barra_horizontal():
    painel, resultado = CASOS["mensal"]
    assert compatible_charts(painel, resultado) == ["linha", "area", "coluna", "tabela"]
    assert resolve_chart({**painel, "tipo": "rosca"}, resultado) == "linha"


def test_categorias():
    assert "rosca" in compatible_charts(*CASOS["categorias_soma"])
    assert "linha" not in compatible_charts(*CASOS["categorias_soma"]) and "area" not in compatible_charts(*CASOS["categorias_soma"])
    assert "rosca" not in compatible_charts(*CASOS["categorias_media"])
    assert "rosca" not in compatible_charts(*CASOS["muitas_categorias"])
    assert "rosca" not in compatible_charts(*CASOS["com_negativo"])


def test_faixas_e_casos_limite():
    assert compatible_charts(*CASOS["faixas"])[0] == "histograma" and "rosca" not in compatible_charts(*CASOS["faixas"])
    assert label_kind(["1234", "0042"]) == "categoria"
    assert compatible_charts(*CASOS["um_item"]) == ["tabela"] and compatible_charts(*CASOS["sem_numero"]) == ["tabela"]


def test_filtro_que_invalida_a_escolha_usa_tipo_adequado():
    painel = {"tipo": "rosca", "sql": SOMA}
    assert resolve_chart(painel, {"colunas": ["c", "t"], "linhas": [["A", 5], ["B", 3]]}) == "rosca"
    assert resolve_chart(painel, {"colunas": ["c", "t"], "linhas": [["A", 5]]}) == "tabela"


def test_relatorio_respeita_compatibilidade():
    painel, resultado = CASOS["mensal"]
    assert _chart({**painel, "tipo": "rosca"}, resultado, "#1c5cab")[:4] == b"\x89PNG"
    assert _chart(*CASOS["um_item"], "#1c5cab") is None


def test_servidor_recusa_grafico_incompativel(tmp_path):
    fonte = tmp_path / "m.csv"
    fonte.write_text("regiao;valor;dia\n" + "\n".join(f"{'Sul' if i % 2 else 'Norte'};{i};2025-{i % 12 + 1:02d}-10" for i in range(1, 60)), encoding="utf-8")
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    doc = service.create("G", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    temporal = next(p for p in doc["paineis"] if p["id"] == "p_tempo")
    with pytest.raises(ValueError, match="compatível"):
        service.update_visual(doc["id"], temporal["id"], "rosca", {})
    assert service.update_visual(doc["id"], temporal["id"], "area", {})["tipo"] == "area"


@pytest.mark.skipif(shutil.which("node") is None, reason="node indisponivel")
def test_regras_da_tela_e_do_servidor_sao_iguais(tmp_path):
    rules = (ROOT / "frontend/src/chartRules.js").as_uri()
    script = tmp_path / "r.mjs"
    script.write_text(f'import {{ compatibleCharts }} from "{rules}";\nconst c = JSON.parse(process.argv[2]);\nconsole.log(JSON.stringify(Object.fromEntries(Object.entries(c).map(([k, [p, r]]) => [k, compatibleCharts(p, r)]))));', encoding="utf-8")
    saida = subprocess.run(["node", str(script), json.dumps(CASOS)], capture_output=True, text=True, check=True).stdout
    assert json.loads(saida) == {nome: compatible_charts(p, r) for nome, (p, r) in CASOS.items()}
