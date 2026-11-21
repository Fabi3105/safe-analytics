"""Pontos relevantes da analise, com padroes sinteticos conhecidos."""

import random
from datetime import date

import duckdb
import pytest

from safe_analytics.analysis import default_panels, run_panel
from safe_analytics.connectors import open_source
from safe_analytics.insights import suggest_focus
from safe_analytics.profiler import profile_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"


@pytest.fixture
def patterned(tmp_path):
    rng = random.Random(7)
    lines = ["id;loja;canal;receita;custo;ruido;dia"]
    row = 0
    for year, month in [(2023 + m // 12, m % 12 + 1) for m in range(24)]:
        volume = 120 + (month + (year - 2023) * 12) * 12
        if (year, month) == (2024, 3):
            volume *= 5
        for _ in range(volume):
            row += 1
            store = "Matriz" if rng.random() < 0.72 else rng.choice(["L2", "L3", "L4", "L5", "L6", "L7", "L8", "L9"])
            channel = rng.choice(["Web", "Loja"])
            revenue = rng.gauss(300 if channel == "Web" else 100, 15)
            if rng.random() < 0.004:
                revenue = 60000
            cost = revenue * 0.6 + rng.gauss(0, 4)
            lines.append(f"{row};{store};{channel};{revenue:.2f};{cost:.2f};{rng.random():.4f};{date(year, month, rng.randint(1, 28))}")
    path = tmp_path / "padroes.csv"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_detecta_padroes_conhecidos_e_consultas_executam(patterned):
    with open_source(patterned) as source:
        profile = profile_source(source)
        items = suggest_focus(source, profile)
        kinds = {item["tipo"] for item in items}
        assert {"concentracao", "diferenca", "tendencia", "atipico", "correlacao", "extremos"} <= kinds
        assert [i["relevancia"] for i in items] == sorted((i["relevancia"] for i in items), reverse=True)
        assert len(items) <= 12 and len({i["id"] for i in items}) == len(items)
        assert any("Matriz" in i["por_que"] for i in items if i["tipo"] == "concentracao")
        assert any("2024-03" in i["por_que"] for i in items if i["tipo"] == "atipico")
        for item in items:
            for panel in item["paineis"]:
                result = run_panel(source, panel)
                assert not result["erro"] and result["linhas"], panel["titulo"]


def test_prazo_nao_e_somado_e_coluna_vazia_nao_gera_achado(tmp_path):
    path = tmp_path / "prazos.parquet"
    duckdb.sql(f"""COPY (SELECT range AS id, DATE '2023-01-01' + (range % 720)::INT AS dia_evento,
        (5 + range % 4)::INT AS prazo_em_dias,
        CASE WHEN range % 50 = 0 THEN (range / 100)::DOUBLE END AS custo_raro
        FROM range(30000)) TO '{path.as_posix()}' (FORMAT parquet)""")
    with open_source(path) as source:
        profile = profile_source(source)
        items = suggest_focus(source, profile)
        panels = default_panels(profile)
    assert not any("custo_raro" in item["colunas"] and item["tipo"] != "cuidado" for item in items)
    assert any(item["tipo"] == "cuidado" and "custo_raro" in item["colunas"] for item in items)
    assert not any("sum(\"prazo_em_dias\")" in panel["sql"] for panel in panels)
    assert any("avg(\"prazo_em_dias\")" in panel["sql"] for panel in panels)


def test_fevereiro_curto_nao_e_mes_atipico(tmp_path):
    path = tmp_path / "diario.parquet"
    duckdb.sql(f"""COPY (SELECT d::DATE AS dia_evento, 100.0 + (i % 3) AS valor
        FROM (SELECT unnest(generate_series(DATE '2023-01-01', DATE '2024-12-31', INTERVAL 1 DAY)) AS d), range(20) t(i))
        TO '{path.as_posix()}' (FORMAT parquet)""")
    with open_source(path) as source:
        items = suggest_focus(source, profile_source(source))
    assert not [item for item in items if item["tipo"] == "atipico"]


def test_base_sem_padrao_nao_inventa_achado(tmp_path):
    path = tmp_path / "plana.parquet"
    duckdb.sql(f"COPY (SELECT range AS id, ['A','B','C','D'][(range % 4) + 1] AS grupo, 10.0 + (range % 7) AS valor FROM range(4000)) TO '{path.as_posix()}' (FORMAT parquet)")
    with open_source(path) as source:
        items = suggest_focus(source, profile_source(source))
    assert not [i for i in items if i["tipo"] in {"concentracao", "diferenca", "extremos", "tendencia"}]


def test_escolha_monta_painel_e_coluna_protegida_fica_fora(tmp_path, patterned):
    text = patterned.read_text(encoding="utf-8").replace("loja;canal", "cliente;canal", 1)
    patterned.write_text(text, encoding="utf-8")
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("Foco", {"tipo": "arquivo", "caminho": str(patterned)}, {"cliente": "mascarar"})
    assert doc["focos"] and not any("cliente" in item["colunas"] for item in doc["focos"])
    assert all("Matriz" not in item["por_que"] for item in doc["focos"])
    chosen = [doc["focos"][0]["id"], doc["focos"][1]["id"]]
    updated = service.choose_focus(doc["id"], chosen)
    ids = {panel["id"] for panel in updated["paineis"]}
    assert updated["focos_escolhidos"] == chosen and any(i.startswith(f"f_{chosen[0]}") for i in ids)
    assert all(not updated["resultado"]["paineis"][i]["erro"] for i in ids)
    report = service.build_report(doc["id"], "pdf")
    assert report["sha256"]
    assert service.refresh(doc["id"])["focos_escolhidos"] == chosen
    restored = service.choose_focus(doc["id"], [])
    assert restored["focos_escolhidos"] == [] and not any(p["id"].startswith("f_") for p in restored["paineis"])
    with pytest.raises(ValueError):
        service.choose_focus(doc["id"], ["inexistente"])
    assert service.audit.verify()[0]
