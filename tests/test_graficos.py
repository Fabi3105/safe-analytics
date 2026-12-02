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
    "dispersao": ({"tipo": "dispersao", "sql": "SELECT x, y FROM dados", "visual": {"forma": "dispersao"}},
                  {"colunas": ["Preço", "Nota"], "linhas": [[1.0, 2.0], [2.0, 3.5], [3.0, 3.9], [4.0, 5.1]]}),
    "dispersao_sem_numero": ({"tipo": "dispersao", "sql": "SELECT x, y FROM dados", "visual": {"forma": "dispersao"}},
                             {"colunas": ["regiao", "y"], "linhas": [["Sul", 2.0], ["Norte", 3.5]]}),
    "calor": ({"tipo": "calor", "sql": MEDIA, "visual": {"forma": "calor"}},
              {"colunas": ["regiao", "canal", "valor", "registros"], "linhas": [["Sul", "site", 3.2, 40], ["Sul", "loja", 4.1, 35], ["Norte", "site", 2.0, 50]]}),
    "caixa": ({"tipo": "caixa", "sql": MEDIA, "visual": {"forma": "caixa", "y": "media"}},
              {"colunas": ["categoria", "p5", "q1", "mediana", "q3", "p95", "media", "registros"], "linhas": [["A", 1, 2, 3, 4, 6, 3.1, 50], ["B", 2, 3, 5, 6, 9, 4.8, 40]]}),
    "caixa_sem_quartis": ({"tipo": "caixa", "sql": MEDIA, "visual": {"forma": "caixa"}}, {"colunas": ["categoria", "media"], "linhas": [["A", 3.1], ["B", 4.8]]}),
    "pareto": ({"tipo": "pareto", "sql": SOMA, "visual": {"forma": "pareto", "y": "percentual"}},
               {"colunas": ["categoria", "valor", "percentual", "acumulado_pct"], "linhas": [["A", 50, 50.0, 50.0], ["B", 30, 30.0, 80.0], ["C", 20, 20.0, 100.0]]}),
    "cascata": ({"tipo": "cascata", "sql": SOMA, "visual": {"forma": "cascata"}},
                {"colunas": ["categoria", "valor", "etapa"], "linhas": [["Período anterior", 100, "total"], ["Sul", -20, "variacao"], ["Norte", 5, "variacao"], ["Período atual", 85, "total"]]}),
    "degrau": ({"tipo": "degrau", "sql": "SELECT meses, permanecem_pct FROM t", "visual": {"forma": "degrau"}},
               {"colunas": ["meses", "permanecem_pct", "em_risco"], "linhas": [[0, 100.0, 90], [1, 80.0, 90], [2, 61.5, 70]]}),
    "referencia": ({"tipo": "referencia", "sql": "SELECT digito FROM t", "visual": {"forma": "referencia"}},
                   {"colunas": ["digito", "observado_pct", "esperado_pct"], "linhas": [[d, 11.1, 10.0] for d in range(1, 10)]}),
    "mosaico": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["c", "t"], "linhas": [[f"G{i}", 10 - i] for i in range(9)]}),
    "funil": ({"tipo": "funil", "sql": "SELECT etapa FROM t", "visual": {"forma": "funil", "y": "quantidade"}},
              {"colunas": ["etapa", "quantidade", "pct_inicio", "pct_anterior"], "linhas": [["view", 1000, 100.0, 100.0], ["cart", 80, 8.0, 8.0], ["purchase", 40, 4.0, 50.0]]}),
    "funil_sem_percentuais": ({"tipo": "funil", "sql": "SELECT etapa FROM t", "visual": {"forma": "funil"}}, {"colunas": ["etapa", "quantidade"], "linhas": [["view", 1000], ["cart", 80]]}),
    "uf_siglas": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["uf", "t"], "linhas": [[uf, 10 + i] for i, uf in enumerate(["SP", "RJ", "MG", "BA", "RS", "DF"])]}),
    "uf_nomes": ({"tipo": "barra", "sql": MEDIA}, {"colunas": ["estado", "media"], "linhas": [[uf, 1.5 + i] for i, uf in enumerate(["São Paulo", "Paraná", "Goiás", "Pará", "Ceará"])]}),
    "uf_codigo": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["uf", "t"], "linhas": [[c, i + 1] for i, c in enumerate([35, 33, 31, 29, 43, 53])]}),
    "idades_parecem_uf": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["idade", "t"], "linhas": [[c, i + 1] for i, c in enumerate([35, 33, 31, 29, 43, 53])]}),
    "quatro_ufs": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["uf", "t"], "linhas": [["SP", 1], ["RJ", 2], ["MG", 3], ["BA", 4]]}),
    "municipios_numero": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["municipio", "t"], "linhas": [[c, i + 1] for i, c in enumerate([3550308, 3509502, 3304557, 3106200, 4106902, 5300108])]}),
    "municipios_texto": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["municipio", "t"], "linhas": [[c, i + 1] for i, c in enumerate(["355030", "350950", "330455", "310620", "410690"])]}),
    "codigos_que_nao_sao_municipios": ({"tipo": "barra", "sql": SOMA}, {"colunas": ["c", "t"], "linhas": [[c, 1] for c in [1000001, 1000002, 1000003, 1000004, 1000005]]}),
    "modelo_sem_consulta": ({"tipo": "barra", "sql": None}, {"colunas": ["fator", "explicacao_unica"], "linhas": [["A", 3.0], ["B", 1.0]]}),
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


def test_formas_especiais_exigem_o_formato_certo():
    assert compatible_charts(*CASOS["dispersao"]) == ["dispersao", "tabela"]
    assert compatible_charts(*CASOS["dispersao_sem_numero"])[0] != "dispersao"
    assert compatible_charts(*CASOS["caixa"]) == ["caixa", "barra", "tabela"]
    assert "caixa" not in compatible_charts(*CASOS["caixa_sem_quartis"])
    assert compatible_charts(*CASOS["cascata"]) == ["cascata", "tabela"], "cascata mistura totais e variacoes: barras comuns enganariam"
    assert "mosaico" in compatible_charts(*CASOS["mosaico"]) and "rosca" not in compatible_charts(*CASOS["mosaico"])
    assert "rosca" not in compatible_charts(*CASOS["modelo_sem_consulta"]), "resultado de modelo nao e parte de um todo"


@pytest.mark.parametrize("nome", ["dispersao", "calor", "caixa", "pareto", "cascata", "degrau", "referencia", "mosaico", "funil", "uf_siglas", "municipios_numero"])
def test_relatorio_desenha_as_formas_especiais(nome):
    painel, resultado = CASOS[nome]
    tipo = {"mosaico": "mosaico", "uf_siglas": "mapa", "municipios_numero": "mapa"}.get(nome) or compatible_charts(painel, resultado)[0]
    assert _chart({**painel, "tipo": tipo}, resultado, "#1c5cab")[:4] == b"\x89PNG"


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
