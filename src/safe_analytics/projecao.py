"""Projecao de 3 meses por tendencia linear, com faixa de previsao de 95%, em SQL visivel.

Usa os ultimos 12 meses completos (ou todos, se houver menos). Nao modela sazonalidade nem
eventos futuros: serve de referencia para o planejamento, nao como meta.
"""

from __future__ import annotations

from scipy import stats

from .connectors import VIEW_NAME

WINDOW = 12
HORIZON = 3
MIN_MONTHS = 6
SERIES = ["realizado", "projecao", "minimo", "maximo"]
CAPTION = ("Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, "
           "se o ritmo continuar. Não considera sazonalidade nem eventos futuros.")


def projection_sql(date_column: str, measure: str, where: str, months: int) -> str | None:
    points = min(WINDOW, months)
    if points < MIN_MONTHS:
        return None
    # O valor critico da t de Student depende so do numero de meses, entao entra como constante.
    critical = stats.t.ppf(0.975, points - 2)
    steps = ", ".join(f"({k})" for k in range(1, HORIZON + 1))
    return (f"WITH m AS (SELECT date_trunc('month', {date_column})::DATE AS mes, ({measure})::DOUBLE AS total FROM {VIEW_NAME} WHERE {where} GROUP BY 1), "
            f"x AS (SELECT mes, total, row_number() OVER (ORDER BY mes) AS t FROM (SELECT * FROM m ORDER BY mes DESC LIMIT {points})), "
            "f AS (SELECT regr_slope(total, t) AS b, regr_intercept(total, t) AS a, count(*) AS n, avg(t) AS tm, regr_sxx(total, t) AS sxx, "
            "sqrt(greatest(regr_syy(total, t) - pow(regr_sxy(total, t), 2) / regr_sxx(total, t), 0) / (count(*) - 2)) AS s, "
            "max(t) AS tn, max(mes) AS ultimo FROM x), "
            f"p AS (SELECT strftime(ultimo + to_months(k), '%Y-%m') AS periodo, a + b * (tn + k) AS y, "
            f"{critical:.4f} * s * sqrt(1 + 1.0 / n + pow(tn + k - tm, 2) / sxx) AS e FROM f, (VALUES {steps}) h(k)) "
            "SELECT strftime(mes, '%Y-%m') AS periodo, round(total, 2) AS realizado, "
            "CASE WHEN t = (SELECT tn FROM f) THEN round(total, 2) END AS projecao, CAST(NULL AS DOUBLE) AS minimo, CAST(NULL AS DOUBLE) AS maximo FROM x "
            "UNION ALL SELECT periodo, NULL, round(greatest(y, 0), 2), round(greatest(y - e, 0), 2), round(greatest(y + e, 0), 2) FROM p ORDER BY 1")


SEASONAL_CAPTION = ("Mesmo mês do ano anterior, corrigido pelo crescimento dos últimos 12 meses. Foi escolhido porque errou menos que a tendência "
                    "linear em previsões feitas a partir dos últimos meses, sem vê-los. A faixa vem do erro real dessas previsões.")
BACKTEST = 6


def monthly_sql(date_column: str, measure: str, where: str) -> str:
    return f"SELECT date_trunc('month', {date_column})::DATE AS mes, ({measure})::DOUBLE AS total FROM {VIEW_NAME} WHERE {where} GROUP BY 1 ORDER BY 1"


def _linear(history: list[float], step: int) -> float:
    window = history[-WINDOW:]
    t = list(range(1, len(window) + 1))
    fit = stats.linregress(t, window)
    return fit.intercept + fit.slope * (len(window) + step)


def _seasonal(history: list[float], step: int) -> float | None:
    before = sum(history[-24:-12])
    return history[-12 + step - 1] * sum(history[-12:]) / before if before else None


def choose(values: list[float]) -> dict | None:
    """Com 30 meses ou mais, testa as duas regras em previsoes feitas a partir dos ultimos 6 meses, sem ve-los.

    A regra sazonal so substitui a reta se errar pelo menos 10% menos. A faixa de 95% vem do erro real em cada horizonte."""
    n = len(values)
    if n < 24 + BACKTEST:
        return None
    errors: dict[str, dict[int, list[float]]] = {"linear": {}, "sazonal": {}}
    for origin in range(n - BACKTEST, n):
        history = values[:origin]
        for step in range(1, HORIZON + 1):
            if origin + step - 1 >= n:
                break
            seasonal = _seasonal(history, step)
            if seasonal is None:
                return None
            actual = values[origin + step - 1]
            errors["linear"].setdefault(step, []).append(actual - _linear(history, step))
            errors["sazonal"].setdefault(step, []).append(actual - seasonal)
    mae = {name: sum(abs(e) for items in found.values() for e in items) / sum(len(items) for items in found.values()) for name, found in errors.items()}
    if mae["sazonal"] >= 0.9 * mae["linear"]:
        return None
    half = []
    for step in range(1, HORIZON + 1):
        items = errors["sazonal"].get(step, [])
        rmse = (sum(e * e for e in items) / len(items)) ** 0.5 if len(items) >= 3 else half[-1] * ((step / (step - 1)) ** 0.5)
        half.append(1.96 * rmse)
    return {"faixa": half, "erro_linear": mae["linear"], "erro_sazonal": mae["sazonal"]}


def seasonal_sql(date_column: str, measure: str, where: str, half: list[float]) -> str:
    """Mesmo mes do ano anterior vezes o crescimento dos ultimos 12 meses sobre os 12 anteriores. A faixa medida no teste entra como numero fixo."""
    bands = ", ".join(f"({k}, {value:.4f})" for k, value in enumerate(half, 1))
    return (f"WITH m AS (SELECT date_trunc('month', {date_column})::DATE AS mes, ({measure})::DOUBLE AS total FROM {VIEW_NAME} WHERE {where} GROUP BY 1), "
            "l AS (SELECT max(mes) AS u FROM m), "
            "g AS (SELECT sum(total) FILTER (WHERE mes > u - INTERVAL 12 MONTH) / nullif(sum(total) FILTER (WHERE mes <= u - INTERVAL 12 MONTH AND mes > u - INTERVAL 24 MONTH), 0) AS r FROM m, l), "
            "x AS (SELECT mes, total FROM m, l WHERE mes > u - INTERVAL 12 MONTH), "
            f"p AS (SELECT strftime(l.u + to_months(h.k), '%Y-%m') AS periodo, m.total * g.r AS y, h.e FROM l, g, (VALUES {bands}) h(k, e), m "
            "WHERE m.mes = CAST(l.u + to_months(h.k - 12) AS DATE)) "
            "SELECT strftime(mes, '%Y-%m') AS periodo, round(total, 2) AS realizado, "
            "CASE WHEN mes = (SELECT u FROM l) THEN round(total, 2) END AS projecao, CAST(NULL AS DOUBLE) AS minimo, CAST(NULL AS DOUBLE) AS maximo FROM x "
            "UNION ALL SELECT periodo, NULL, round(greatest(y, 0), 2), round(greatest(y - e, 0), 2), round(greatest(y + e, 0), 2) FROM p ORDER BY 1")

# AS DUAS FORMAS DE CADA LEGENDA DE PAINEL, desde a PR D do passo 7: a constante continua
# congelada em portugues (ela e o texto GRAVADO de quem nao regenerar) e a CHAVE e de onde a
# renderizacao por idioma a tira. As duas sao conferidas uma contra a outra por igualdade em
# `tests/test_catalogo_do_resumo.py`.
CHAVE_DA_LEGENDA = "painel.projecao.legenda"
CHAVE_DA_LEGENDA_SAZONAL = "painel.projecao.legenda_sazonal"
