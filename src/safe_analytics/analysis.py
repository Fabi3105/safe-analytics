"""Monta e executa os paineis. Cada painel e uma consulta SQL visivel e verificavel."""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date, datetime, time
from decimal import Decimal

from .connectors import VIEW_NAME, Source
from .sqlguard import UnsafeSQL, validate_select

MAX_ROWS = 2000
TYPES = {"indicador", "linha", "barra", "histograma", "tabela"}
NON_ADDITIVE = re.compile(
    r"(^|_)(prazo|tempo|dias?|horas?|minutos?|segundos?|duracao|idade|nota|taxa|percentual|porcentagem|pct|perc|media|mediana"
    r"|indice|score|unitario|unitaria|unit|ano|mes|latitude|longitude|lat|lon|temperatura|rate|ratio|age|avg|mean)($|_)",
    re.IGNORECASE,
)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def is_additive(name: str) -> bool:
    """Valores e quantidades somam. Prazos, idades, notas e taxas pedem media."""
    return not NON_ADDITIVE.search(name)


def _aggregate(name: str) -> tuple[str, str]:
    return ("sum", "Soma") if is_additive(name) else ("avg", "Média")


def _pick(profile: dict, kind: str) -> list[dict]:
    return [c for c in profile["detalhe_colunas"] if c["classe"] == kind and c["distintos"] > 0]


def default_panels(profile: dict) -> list[dict]:
    """Cria um painel inicial por regras fixas, a partir da classificacao das colunas."""
    metrics = sorted(_pick(profile, "metrica"), key=lambda c: c["taxa_nulos"])[:3]
    dims = [c for c in _pick(profile, "dimensao") if 2 <= c["distintos"] <= 200]
    dims = sorted(dims, key=lambda c: (c["taxa_nulos"], c["distintos"]))[:3]
    times = [c for c in _pick(profile, "temporal") if c["tipo"].startswith(("DATE", "TIMESTAMP"))][:1]
    panels = [{"id": "p_total", "titulo": "Total de registros", "tipo": "indicador", "sql": f"SELECT count(*) AS valor FROM {VIEW_NAME}"}]
    for index, metric in enumerate(metrics):
        col = _q(metric["nome"])
        function, word = _aggregate(metric["nome"])
        panels.append({"id": f"p_soma_{index}", "titulo": f"{word} de {metric['nome']}", "tipo": "indicador", "sql": f"SELECT {function}({col}) AS valor FROM {VIEW_NAME}"})
    if times:
        col = _q(times[0]["nome"])
        panels.append({"id": "p_tempo", "titulo": f"Registros por mês ({times[0]['nome']})", "tipo": "linha",
                       "sql": f"SELECT strftime(date_trunc('month', {col}), '%Y-%m') AS periodo, count(*) AS registros FROM {VIEW_NAME} WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 1"})
        if metrics:
            value = _q(metrics[0]["nome"])
            function, word = _aggregate(metrics[0]["nome"])
            panels.append({"id": "p_tempo_metrica", "titulo": f"{word} de {metrics[0]['nome']} por mês", "tipo": "linha",
                           "sql": f"SELECT strftime(date_trunc('month', {col}), '%Y-%m') AS periodo, {function}({value}) AS total FROM {VIEW_NAME} WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 1"})
    for index, dim in enumerate(dims):
        col = _q(dim["nome"])
        if metrics:
            value = _q(metrics[0]["nome"])
            function, word = _aggregate(metrics[0]["nome"])
            title, measure = f"{word} de {metrics[0]['nome']} por {dim['nome']}", f"{function}({value})"
        else:
            title, measure = f"Registros por {dim['nome']}", "count(*)"
        panels.append({"id": f"p_dim_{index}", "titulo": title, "tipo": "barra",
                       "sql": f"SELECT {col}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC NULLS LAST LIMIT 12"})
    for index, metric in enumerate(metrics[:2]):
        col = _q(metric["nome"])
        panels.append({"id": f"p_hist_{index}", "titulo": f"Distribuição de {metric['nome']}", "tipo": "histograma",
                       "sql": (f"WITH b AS (SELECT quantile_cont({col}::DOUBLE, 0.01) lo, quantile_cont({col}::DOUBLE, 0.99) hi FROM {VIEW_NAME}), "
                               f"f AS (SELECT {col}::DOUBLE v, lo, hi FROM {VIEW_NAME}, b WHERE {col} BETWEEN lo AND hi AND hi > lo) "
                               "SELECT round(lo + least(floor((v - lo) / (hi - lo) * 20), 19) * (hi - lo) / 20, 2) AS faixa, count(*) AS registros FROM f GROUP BY 1 ORDER BY 1")})
    return panels


def _json_value(value):
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, (bool, int, float, str)) or value is None:
        if isinstance(value, int) and abs(value) > 2**53:
            return str(value)
        return value
    return str(value)


def run_panel(source: Source, panel: dict) -> dict:
    """Executa um painel. Falhas retornam so a categoria, pois o erro pode citar valores."""
    try:
        sql = validate_select(panel["sql"], "duckdb", {VIEW_NAME})
        cursor = source.con.execute(sql)
        columns = [item[0] for item in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    except UnsafeSQL as error:
        return {"erro": str(error), "colunas": [], "linhas": [], "sha256": None}
    except Exception as error:
        return {"erro": f"Falha ao executar ({type(error).__name__}).", "colunas": [], "linhas": [], "sha256": None}
    truncated = len(rows) > MAX_ROWS
    clean = [[_json_value(v) for v in row] for row in rows[:MAX_ROWS]]
    digest = hashlib.sha256(json.dumps([columns, clean], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return {"erro": None, "colunas": columns, "linhas": clean, "truncado": truncated, "sha256": digest}
