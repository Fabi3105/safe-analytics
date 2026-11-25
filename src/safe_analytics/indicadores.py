"""Comparacao entre periodos e margem de erro dos indicadores, tudo dentro do SQL do painel.

O indicador continua devolvendo `valor` na primeira coluna. Quando ha meses suficientes, a mesma
conta e repetida para os 3 meses mais recentes (`recente`) e para um periodo de referencia
(`anterior`): os mesmos meses do ano anterior, com 15 meses ou mais, ou os 3 meses anteriores.
Medias e taxas ganham `margem`, a metade da faixa de 95% de confianca.
"""

from __future__ import annotations

from datetime import date

Z95 = 1.96
RECENT = 3
MIN_MONTHS = 6
YEAR_MONTHS = 15
MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
MARGIN_CAPTION = "A margem de erro (95%) mostra quanto o número pode variar só pelo acaso."


def shift(iso: str, months: int) -> str:
    """Primeiro dia do mes deslocado: shift('2018-09-01', -3) e '2018-06-01'."""
    total = int(iso[:4]) * 12 + int(iso[5:7]) - 1 + months
    return date(total // 12, total % 12 + 1, 1).isoformat()


def _label(start: str, end: str) -> str:
    last = shift(end, -1)
    first = f"{MONTHS[int(start[5:7]) - 1]}"
    if start[:4] != last[:4]:
        first += f"/{start[:4]}"
    return f"{first} a {MONTHS[int(last[5:7]) - 1]}/{last[:4]}"


def windows(period: dict | None) -> dict | None:
    """Janelas da comparacao, ou None quando o periodo e curto demais para comparar."""
    if not period or period.get("meses", 0) < MIN_MONTHS:
        return None
    end = period["fim"]
    recent = (shift(end, -RECENT), end)
    if period["meses"] >= YEAR_MONTHS:
        previous = (shift(end, -RECENT - 12), shift(end, -12))
    else:
        previous = (shift(end, -2 * RECENT), recent[0])
    return {"recente": recent, "anterior": previous, "rotulo": f"{_label(*recent)} contra {_label(*previous)}"}


def between(column_sql: str, start: str, end: str) -> str:
    return f"{column_sql} >= DATE '{start}' AND {column_sql} < DATE '{end}'"


def compose(make, full: str, recent: str | None = None, previous: str | None = None) -> str:
    """Junta o periodo inteiro e as duas janelas numa unica consulta de uma linha."""
    if recent is None or previous is None:
        return make(full)
    return f"SELECT a.*, r.valor AS recente, p.valor AS anterior FROM ({make(full)}) a, ({make(recent)}) r, ({make(previous)}) p"


def mean_margin(expr: str) -> str:
    return f"round({Z95} * stddev_samp({expr}) / sqrt(count({expr})), 2)"


def share_margin(hits: str, total: str) -> str:
    """Margem de uma proporcao em pontos percentuais."""
    p = f"({hits})::DOUBLE / nullif({total}, 0)"
    return f"round(100 * {Z95} * sqrt({p} * (1 - {p}) / nullif({total}, 0)), 2)"
