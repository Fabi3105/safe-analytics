"""Monta e executa os paineis. Cada painel e uma consulta SQL visivel e verificavel."""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date, datetime, time
from decimal import Decimal

from .connectors import VIEW_NAME, Source
from .correlacao import matrix_sql
from .mapas import map_level
from .sqlguard import UnsafeSQL, validate_select

MAX_ROWS = 6000  # cabe um resultado por municipio do Brasil (5.570), para o mapa nao sair cortado
CHART_TYPES = {"barra", "coluna", "linha", "area", "rosca", "histograma", "tabela", "mosaico", "mapa",
               "dispersao", "calor", "caixa", "pareto", "cascata", "degrau", "referencia", "funil"}
# Formas especiais: definidas pela analise que gerou o painel, porque dependem do formato do resultado.
SHAPES = {
    "dispersao": {"colunas": 2, "outros": []},
    "calor": {"colunas": 3, "outros": []},
    "caixa": {"exige": ["p5", "q1", "mediana", "q3", "p95"], "outros": ["barra"]},
    "pareto": {"exige": ["acumulado_pct"], "outros": ["barra", "coluna"]},
    "cascata": {"exige": ["etapa"], "outros": []},
    "degrau": {"colunas": 2, "outros": ["linha"]},
    "referencia": {"colunas": 3, "outros": ["coluna"]},
    "funil": {"exige": ["pct_inicio", "pct_anterior"], "outros": ["barra"]},
}
TYPES = CHART_TYPES | {"indicador"}
ORDERS = {"original", "maior", "menor", "rotulo"}
NOT_PART_OF_WHOLE = re.compile(r"\b(avg|mean|median|quantile\w*|approx_quantile|stddev\w*|var_\w+|corr|min|max)\s*\(", re.IGNORECASE)
MAX_SLICES = 6
# Unidade e legenda: so exibicao, como "R$", "dias" ou "% das entregas".
UNIT_KEYS = {"prefixo": 6, "sufixo": 24, "legenda": 200, "comparacao": 80, "melhor": 6}
# Definidos pela regra que gerou o painel, e nao pelo usuario: recalculados a cada execucao.
RULE_KEYS = {*UNIT_KEYS, "series", "forma"}
MAX_SERIES = 6
PERIOD_LABEL = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?([ T].*)?$")
NON_ADDITIVE = re.compile(
    r"(^|_)(prazo|tempo|dias?|horas?|minutos?|segundos?|duracao|idade|nota|taxa|percentual|porcentagem|pct|perc|media|mediana"
    r"|indice|score|unitario|unitaria|unit|ano|mes|latitude|longitude|lat|lng|lon|temperatura|rate|ratio|age|avg|mean"
    r"|parcelas?|installments?|sequencial|sequential|seq|principal"
    r"|time|days?|weeks?|months?|years?|hours?|minutes?|seconds?|duration|semana|trimestre|quarter|coord|coords|coordenadas?|utm|imc|bmi)($|_)",
    re.IGNORECASE,
)
CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")


UNIT_PRICE = re.compile(r"(^|_)(preco|price)($|_)", re.IGNORECASE)
ORDER_ID = re.compile(r"(^|_)(order|pedido|venda|transacao)_(id|codigo|cod)($|_)|(^|_)(id|codigo|cod)_(order|pedido|venda|transacao)($|_)"
                      r"|(^|_)(invoice|invoice_no|invoice_id|fatura|cupom|cupom_fiscal|receipt)($|_)", re.IGNORECASE)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def is_additive(name: str) -> bool:
    """Valores e quantidades somam. Prazos, idades, notas e taxas pedem media."""
    return not NON_ADDITIVE.search(CAMEL.sub("_", name))


def is_flag(name: str, profile: dict) -> bool:
    """Coluna 0 ou 1, como is_canceled: a media e a taxa, e a soma so conta registros."""
    column = next((c for c in profile.get("detalhe_colunas") or [] if c["nome"] == name), None)
    stats = (column or {}).get("estatisticas") or {}
    return bool(column) and column.get("distintos", 0) <= 2 and stats.get("min") == 0 and stats.get("max") == 1


def is_summable(name: str, profile: dict) -> bool:
    """Preco sem pedido ou transacao e uma observacao, como pesquisa ou anuncio, e pede media."""
    if not is_additive(name) or is_flag(name, profile):
        return False
    if not UNIT_PRICE.search(name):
        return True
    return any(c["classe"] == "identificador" and ORDER_ID.search(c["nome"]) for c in profile["detalhe_colunas"])


def _aggregate(name: str, profile: dict | None = None) -> tuple[str, str]:
    summable = is_summable(name, profile) if profile else is_additive(name)
    return ("sum", "Soma") if summable else ("avg", "Média")


def _pick(profile: dict, kind: str) -> list[dict]:
    return [c for c in profile["detalhe_colunas"] if c["classe"] == kind and c["distintos"] > 0]


def default_panels(profile: dict, period: dict | None = None, labels: dict | None = None) -> list[dict]:
    """Cria um painel inicial por regras fixas, a partir da classificacao das colunas."""
    metrics = sorted(_pick(profile, "metrica"), key=lambda c: c["taxa_nulos"])[:3]
    dims = [c for c in _pick(profile, "dimensao") if 2 <= c["distintos"] <= 200]
    dims = sorted(dims, key=lambda c: (c["taxa_nulos"], c["distintos"]))[:3]
    # Uma data igual em todas as linhas (data de geracao do arquivo) nao forma serie.
    times = [c for c in _pick(profile, "temporal") if c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["distintos"] > 1][:1]
    panels = [{"id": "p_total", "titulo": "Total de registros", "tipo": "indicador", "sql": f"SELECT count(*) AS valor FROM {VIEW_NAME}"}]
    for index, metric in enumerate(metrics):
        col = _q(metric["nome"])
        function, word = _aggregate(metric["nome"], profile)
        panels.append({"id": f"p_soma_{index}", "titulo": f"{word} de {metric['nome']}", "tipo": "indicador", "sql": f"SELECT {function}({col}) AS valor FROM {VIEW_NAME}"})
    if times:
        col = _q(times[0]["nome"])
        # Meses de ponta com volume residual criariam quedas falsas no grafico.
        window = f"{col} IS NOT NULL"
        if period and period.get("coluna") == times[0]["nome"] and period.get("meses_excluidos"):
            window = f"{col} >= DATE '{period['inicio']}' AND {col} < DATE '{period['fim']}'"
        panels.append({"id": "p_tempo", "titulo": f"Registros por mês ({times[0]['nome']})", "tipo": "linha",
                       "sql": f"SELECT strftime(date_trunc('month', {col}), '%Y-%m') AS periodo, count(*) AS registros FROM {VIEW_NAME} WHERE {window} GROUP BY 1 ORDER BY 1"})
        if metrics:
            value = _q(metrics[0]["nome"])
            function, word = _aggregate(metrics[0]["nome"], profile)
            panels.append({"id": "p_tempo_metrica", "titulo": f"{word} de {metrics[0]['nome']} por mês", "tipo": "linha",
                           "sql": f"SELECT strftime(date_trunc('month', {col}), '%Y-%m') AS periodo, {function}({value}) AS total FROM {VIEW_NAME} WHERE {window} GROUP BY 1 ORDER BY 1"})
    for index, dim in enumerate(dims):
        col = _q(dim["nome"])
        if metrics:
            value = _q(metrics[0]["nome"])
            function, word = _aggregate(metrics[0]["nome"], profile)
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
    numeric = [c for c in _pick(profile, "metrica") if c["distintos"] >= 3 and c["taxa_nulos"] < 0.5]
    sql = matrix_sql([(_q(c["nome"]), (labels or {}).get(c["nome"], c["nome"])) for c in numeric], "TRUE", profile.get("linhas"))
    if sql:
        panels.append({"id": "p_correlacao", "titulo": "Correlação entre medidas: Spearman (-1 a 1)", "tipo": "barra", "sql": sql,
                       "visual": {"y": "correlacao", "rotulos": True, "legenda": "Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa."}})
    return panels


def clean_visual(value) -> dict:
    """Preferencias de exibicao do grafico. Nunca alteram a consulta nem o resultado."""
    data = value if isinstance(value, dict) else {}
    try:
        limit = max(0, min(int(data.get("limite") or 0), 200))
    except (TypeError, ValueError):
        limit = 0
    clean = {"ordem": data.get("ordem") if data.get("ordem") in ORDERS else "original", "limite": limit, "rotulos": bool(data.get("rotulos"))}
    for key in ("x", "y"):
        if isinstance(data.get(key), str) and data[key]:
            clean[key] = data[key][:200]
    for key, size in UNIT_KEYS.items():
        if isinstance(data.get(key), str) and data[key].strip():
            clean[key] = data[key].strip()[:size]
    if data.get("forma") in SHAPES:
        clean["forma"] = data["forma"]
    if isinstance(data.get("series"), list):
        series = [str(item)[:200] for item in data["series"] if isinstance(item, str) and item][:MAX_SERIES]
        if len(series) >= 2:
            clean["series"] = series
    return clean


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def chart_series(panel: dict, result: dict, apply_limit: bool = True) -> dict | None:
    """Escolhe colunas, ordena e limita, com as mesmas regras da tela do dashboard."""
    columns = result.get("colunas") or []
    if len(columns) < 2 or not result.get("linhas"):
        return None
    visual = clean_visual(panel.get("visual"))
    x = columns.index(visual["x"]) if visual.get("x") in columns else 0
    numeric = [i for i in range(len(columns)) if i != x and any(is_number(row[i]) for row in result["linhas"])]
    if not numeric:
        return None
    y = columns.index(visual["y"]) if visual.get("y") in columns and columns.index(visual["y"]) in numeric else numeric[0]
    rows = [(row[x], row[y]) for row in result["linhas"] if is_number(row[y])]
    if visual["ordem"] == "maior":
        rows.sort(key=lambda item: item[1], reverse=True)
    elif visual["ordem"] == "menor":
        rows.sort(key=lambda item: item[1])
    elif visual["ordem"] == "rotulo":
        rows.sort(key=lambda item: (not is_number(item[0]), item[0] if is_number(item[0]) else str(item[0])))
    total = len(rows)
    if apply_limit and visual["limite"]:
        rows = rows[: visual["limite"]]
    return {"rotulos": [row[0] for row in rows], "valores": [row[1] for row in rows], "total": total, "x": columns[x], "y": columns[y]}


def is_part_of_whole(panel: dict, values: list) -> bool:
    """Rosca so faz sentido para partes que somam um todo, e nao para medias."""
    # Sem consulta (resultado de um modelo), nao ha como saber se os valores somam um todo.
    return len(values) >= 2 and min(values) >= 0 and sum(values) > 0 and bool(panel.get("sql")) and not NOT_PART_OF_WHOLE.search(panel.get("sql") or "")


def label_kind(labels: list) -> str:
    """Natureza do eixo: periodo, faixa numerica ou categoria."""
    if labels and all(is_number(item) for item in labels):
        return "faixa"
    def temporal(item) -> bool:
        text = str(item)
        return bool(PERIOD_LABEL.match(text)) and 1900 <= int(text[:4]) <= 2100
    return "tempo" if labels and all(temporal(item) for item in labels) else "categoria"


def compatible_charts(panel: dict, result: dict) -> list[str]:
    """Somente os graficos que representam corretamente estes dados."""
    series = chart_series(panel, result, apply_limit=False)
    if not series or len(series["valores"]) < 2:
        return ["tabela"]
    shape = shape_of(panel, result)
    if shape:
        return [shape, *SHAPES[shape]["outros"], "tabela"]
    if clean_visual(panel.get("visual")).get("series"):
        return ["linha", "tabela"]  # varias linhas no mesmo eixo, como realizado e projecao
    kind = label_kind(series["rotulos"])
    if kind == "tempo":
        return ["linha", "area", "coluna", "tabela"]
    # Estados ou codigos IBGE de municipio: mapa. Codigos numericos nao sao faixa, entao nada de histograma.
    area = map_level(series["rotulos"], series["x"])
    if area and kind == "faixa":
        return ["barra", "coluna", "mapa", "tabela"]
    if kind == "faixa":
        return ["histograma", "coluna", "linha", "tabela"]
    charts = ["barra", "coluna"]
    whole = is_part_of_whole(panel, series["valores"])
    if len(series["valores"]) <= MAX_SLICES and whole:
        charts.append("rosca")
    # Mosaico: partes de um todo com mais fatias do que a rosca comporta.
    if whole and len(series["valores"]) >= 3:
        charts.append("mosaico")
    if area:
        charts.append("mapa")
    return [*charts, "tabela"]


def shape_of(panel: dict, result: dict) -> str | None:
    """A forma especial so vale quando o resultado tem as colunas que ela precisa."""
    shape = clean_visual(panel.get("visual")).get("forma")
    if not shape:
        return None
    rule, columns, rows = SHAPES[shape], result.get("colunas") or [], result.get("linhas") or []
    if any(name not in columns for name in rule.get("exige", [])):
        return None
    size = rule.get("colunas")
    if size:
        numeric = lambda index: any(is_number(row[index]) for row in rows)
        if len(columns) < size or not numeric(size - 1):
            return None
        if shape in {"dispersao", "degrau"} and not numeric(0):
            return None
        if shape == "referencia" and not numeric(1):
            return None
    return shape


def resolve_chart(panel: dict, result: dict) -> str:
    """Mantem a escolha quando compativel. Se um filtro a invalidar, usa o primeiro tipo adequado."""
    options = compatible_charts(panel, result)
    return panel["tipo"] if panel["tipo"] in options else options[0]


def donut_slices(labels: list, values: list) -> tuple[list[str], list[float]]:
    pairs = sorted(zip((str(item) for item in labels), values), key=lambda item: item[1], reverse=True)
    if len(pairs) > MAX_SLICES:
        pairs = pairs[: MAX_SLICES - 1] + [("Outros", sum(item[1] for item in pairs[MAX_SLICES - 1:]))]
    return [item[0] for item in pairs], [item[1] for item in pairs]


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
    from .sigilo import split_sizes, with_group_size
    try:
        sql = validate_select(panel["sql"], "duckdb", {VIEW_NAME})
        # O tamanho de cada grupo vem junto, para a protecao de grupos pequenos na entrega.
        sized = with_group_size(sql)
        try:
            cursor = source.con.execute(sized or sql)
        except Exception:
            sized, cursor = None, source.con.execute(sql)
        columns = [item[0] for item in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS + 1)
        columns, rows, sizes = split_sizes(columns, rows) if sized else (columns, rows, None)
    except UnsafeSQL as error:
        return {"erro": str(error), "colunas": [], "linhas": [], "sha256": None}
    except Exception as error:
        return {"erro": f"Falha ao executar ({type(error).__name__}).", "colunas": [], "linhas": [], "sha256": None}
    truncated = len(rows) > MAX_ROWS
    clean = [[_json_value(v) for v in row] for row in rows[:MAX_ROWS]]
    digest = hashlib.sha256(json.dumps([columns, clean], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    result = {"erro": None, "colunas": columns, "linhas": clean, "truncado": truncated, "sha256": digest}
    if sizes is not None:
        result["tamanhos"] = [int(size) if size is not None else None for size in sizes[:MAX_ROWS]]
    return result
