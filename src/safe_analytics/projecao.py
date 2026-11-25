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
