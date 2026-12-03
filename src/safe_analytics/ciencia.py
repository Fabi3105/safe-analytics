"""Modelos classicos de ciencia de dados para as perguntas aos dados, sem IA.

Todos sao deterministicos e explicaveis: a mesma base da a mesma resposta, e cada resposta
diz o metodo, a qualidade do ajuste e os limites. Usam so DuckDB, NumPy e SciPy.

- previsao: Holt-Winters, Holt, tendencia linear e ingenuo sazonal, escolhidos por teste nos ultimos meses;
- benford: primeiro e dois primeiros digitos, com o desvio medio de Nigrini;
- registros_atipicos: z robusto (mediana e MAD) dentro de cada grupo;
- chance: regressao logistica, com razao de chances e AUC na validacao;
- perfis: k-means com k escolhido pela silhueta;
- cesta: pares de itens com suporte, confianca e lift;
- sobrevivencia: Kaplan-Meier e log-rank;
- funil: etapas acumuladas, por registro ou por entidade (sessao, cliente), com comparacao entre grupos.

Este modulo e carregado por perguntas.py, que registra os HANDLERS.
"""

from __future__ import annotations

import hashlib
import json
import math

import numpy as np
from scipy import stats as scipy_stats
from scipy.spatial.distance import cdist

from .analysis import is_summable
from .audit_checks import BENFORD_LIMITS, BENFORD_MIN_RANGE
from .connectors import VIEW_NAME
from . import estatistica as est
from .perguntas import (MODEL_LEVELS, _condition, _dimensions, _drop_duplicates, _features, _follow, _is_numeric, _lit, _measure, _month_window, _num, _q, _result,
                        _row_value, _sample, _value, _where, design_matrix, measure_label, strongest_features)

HORIZON = 6
MIN_FORECAST_MONTHS = 12
SEASON = 12
SERIES = ["realizado", "projecao", "minimo", "maximo"]
BENFORD_FEW = 300
BENFORD_TWO_LIMITS = ((0.0012, "Conformidade próxima"), (0.0018, "Conformidade aceitável"), (0.0022, "Conformidade marginal"))
ROBUST_Z = 3.5
LOGIT_SAMPLE = 50_000
LEAK_ACCURACY = 0.99
CLUSTER_SAMPLE = 50_000
SILHOUETTE_SAMPLE = 2_000
CLUSTER_FEATURES = 8
MAX_ITEMS = 300
MAX_BASKET = 50
INACTIVE_MONTHS = 3
SURVIVAL_GROUPS = 6
FUNNEL_GROUPS = 8


def _digest(columns: list[str], rows: list[list]) -> dict:
    """Resultado calculado em Python, com hash como os paineis SQL."""
    result = {"erro": None, "colunas": columns, "linhas": rows, "truncado": False}
    result["sha256"] = hashlib.sha256(json.dumps([columns, rows], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return result


def _round(value: float, digits: int = 2) -> float | None:
    # Somar 0.0 tira o sinal de -0.0, que apareceria como "-0" na tela.
    return round(float(value), digits) + 0.0 if value is not None and math.isfinite(value) else None


# ---------------------------------------------------------------- previsao


def _next_month(label: str, steps: int = 1) -> str:
    year, month = int(label[:4]), int(label[5:7]) - 1 + steps
    return f"{year + month // 12}-{month % 12 + 1:02d}"


def _smooth(y: np.ndarray, season: int, alpha: float, beta: float, gamma: float, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """Holt-Winters aditivo (season > 0) ou Holt (season = 0). Devolve os erros de um passo e a previsao."""
    n = len(y)
    if season:
        level = y[:season].mean()
        trend = (y[season:2 * season].mean() - y[:season].mean()) / season
        seasonal = list(y[:season] - level)
        start = season
    else:
        level, trend, seasonal, start = y[0], y[1] - y[0], [0.0], 1
    errors = []
    for t in range(start, n):
        s = seasonal[t % season] if season else 0.0
        predicted = level + trend + s
        errors.append(y[t] - predicted)
        previous = level
        level = alpha * (y[t] - s) + (1 - alpha) * (level + trend)
        trend = beta * (level - previous) + (1 - beta) * trend
        if season:
            seasonal[t % season] = gamma * (y[t] - level) + (1 - gamma) * s
    forecast = np.array([level + k * trend + (seasonal[(n + k - 1) % season] if season else 0.0) for k in range(1, horizon + 1)])
    return np.array(errors), forecast


ALPHAS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9)
BETAS = (0.01, 0.05, 0.1, 0.2, 0.3)
GAMMAS = (0.05, 0.1, 0.2, 0.3, 0.5)


def _fit(name: str, y: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """Ajusta o modelo pelo menor erro quadratico de um passo. Devolve os erros no ajuste e a previsao."""
    if name in {"ingenuo", "ultimo"}:
        lag = SEASON if name == "ingenuo" else 1
        errors = y[lag:] - y[:-lag]
        forecast = np.array([y[len(y) - lag + (k % lag)] for k in range(horizon)])
        return errors, forecast
    if name == "linear":
        window = y[-min(SEASON, len(y)):]
        t = np.arange(len(window))
        slope, intercept = np.polyfit(t, window, 1)
        errors = window - (intercept + slope * t)
        return errors, intercept + slope * (len(window) + np.arange(horizon))
    season = SEASON if name == "holt_winters" else 0
    best = None
    for alpha in ALPHAS:
        for beta in BETAS:
            for gamma in (GAMMAS if season else (0.0,)):
                errors, forecast = _smooth(y, season, alpha, beta, gamma, horizon)
                score = float((errors ** 2).sum())
                if best is None or score < best[0]:
                    best = (score, errors, forecast)
    return best[1], best[2]


MODEL_NAMES = {"holt_winters": "Holt-Winters (tendência e sazonalidade)", "holt": "Holt (tendência, sem sazonalidade)",
               "linear": "tendência linear dos últimos 12 meses", "ingenuo": "repetição do mesmo mês do ano anterior",
               "ultimo": "repetição do último mês"}


def _forecast(con, spec, columns, context, labels, roles) -> dict:
    d = _q(spec["data"])
    window, period = _month_window(con, spec, spec["data"])
    w = _where(spec, context, columns, (f"{d} IS NOT NULL", window))
    measure = _measure(spec, columns)[0]
    sql = f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') AS periodo, ({measure})::DOUBLE AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 1"
    found = {row[0]: row[1] for row in con.execute(sql).fetchall() if row[1] is not None and math.isfinite(row[1])}
    if not found:
        raise ValueError(f"São necessários ao menos {MIN_FORECAST_MONTHS} meses para prever.")
    additive = spec["medida"]["funcao"] in {"soma", "contagem"}
    months, values, filled = [min(found)], [], 0
    while months[-1] < max(found):
        months.append(_next_month(months[-1]))
    for month in months:
        if month in found:
            values.append(found[month])
        else:
            # Mes sem registros: zero para totais, e o mes anterior para medias e taxas.
            filled += 1
            values.append(0.0 if additive else (values[-1] if values else 0.0))
    y = np.array(values, dtype=float)
    n = len(y)
    if n < MIN_FORECAST_MONTHS:
        raise ValueError(f"São necessários ao menos {MIN_FORECAST_MONTHS} meses para prever.")
    test = min(6, n // 4)
    # A repeticao do ano anterior so existe com dois anos de treino; antes disso, a regra ingenua e repetir o ultimo mes.
    naive = "ingenuo" if n - test >= 2 * SEASON else "ultimo"
    candidates = [naive, "linear", "holt"] + (["holt_winters"] if n - test >= 2 * SEASON else [])
    scores = {}
    for name in candidates:
        _errors, predicted = _fit(name, y[:-test], test)
        scores[name] = float(np.abs(y[-test:] - predicted).mean())
    # Empate fica com o modelo mais simples, que vem primeiro na lista.
    chosen = min(candidates, key=lambda name: (round(scores[name], 9), candidates.index(name)))
    errors, forecast = _fit(chosen, y, HORIZON)
    spread = float(np.std(errors, ddof=1)) if len(errors) > 2 else 0.0
    band = 1.96 * spread * np.sqrt(np.arange(1, HORIZON + 1))
    # Faixa medida fora da amostra: o modelo escolhido refaz a previsao a partir de varios pontos do passado
    # (origem movel) e a faixa de cada horizonte usa o erro real dessas previsoes, quando ha pontos suficientes.
    origins = [t for t in range(max(MIN_FORECAST_MONTHS, n - 12), n) if t >= 2 * SEASON or chosen != "holt_winters"]
    outside: dict[int, list[float]] = {}
    for t in origins:
        _e, path = _fit(chosen, y[:t], HORIZON)
        for k in range(min(HORIZON, n - t)):
            outside.setdefault(k, []).append(float(y[t + k] - path[k]))
    if all(len(outside.get(k, [])) >= 3 for k in range(min(3, HORIZON))):
        measured = np.array([math.sqrt(np.mean(np.square(outside[k]))) if len(outside.get(k, [])) >= 3 else np.nan for k in range(HORIZON)])
        # Horizontes sem erros suficientes herdam o ultimo medido, crescendo com a raiz do horizonte.
        last = max(k for k in range(HORIZON) if not np.isnan(measured[k]))
        for k in range(last + 1, HORIZON):
            measured[k] = measured[last] * math.sqrt((k + 1) / (last + 1))
        band = np.maximum(band, 1.96 * measured)
        inside = [abs(error) <= band[k] for k, items in outside.items() for error in items]
        coverage = float(100 * sum(inside) / len(inside))
    else:
        coverage = None
    # MASE: erro medio dividido pelo erro da repeticao ingenua dentro do proprio historico. Abaixo de 1, o modelo ganha do ingenuo.
    lag = SEASON if naive == "ingenuo" else 1
    naive_scale = float(np.mean(np.abs(y[lag:-test] - y[:-test - lag]))) if n - test > lag + 1 else 0.0
    mase = float(scores[chosen] / naive_scale) if naive_scale else None
    floor = 0.0 if y.min() >= 0 else -math.inf
    if spec["medida"]["funcao"] == "taxa":
        forecast = np.clip(forecast, 0, 100)
    forecast = np.maximum(forecast, floor)
    low, high = np.maximum(forecast - band, floor), forecast + band
    if spec["medida"]["funcao"] == "taxa":
        high = np.minimum(high, 100)
    typical = float(np.abs(y[-test:]).mean()) or 1.0
    error_pct = 100 * scores[chosen] / typical
    naive_pct = 100 * scores[naive] / typical
    future = [_next_month(months[-1], k) for k in range(1, HORIZON + 1)]
    shown = max(0, n - 36)
    table = [[months[i], _round(y[i]), _round(y[i]) if i == n - 1 else None, None, None] for i in range(shown, n)]
    table += [[future[k], None, _round(forecast[k]), _round(low[k]), _round(high[k])] for k in range(HORIZON)]
    label = measure_label(spec, labels)
    if additive:
        answer = (f"Para os próximos {HORIZON} meses ({future[0]} a {future[-1]}), a previsão de {label} soma {_value(forecast.sum(), spec)}, "
                  f"contra {_value(y[-HORIZON:].sum(), spec)} nos últimos {HORIZON} meses.")
    else:
        answer = f"Para {future[0]} a {future[-1]}, a previsão de {label} fica entre {_value(forecast.min(), spec)} e {_value(forecast.max(), spec)}."
    answer += f" O modelo escolhido foi {MODEL_NAMES[chosen]}, que errou em média {_num(error_pct, 1)}% nos últimos {test} meses, testado sem vê-los."
    details = [f"{future[k]}: {_value(forecast[k], spec)} (faixa provável de {_value(low[k], spec)} a {_value(high[k], spec)})." for k in range(min(3, HORIZON))]
    ranking = ", ".join(f"{MODEL_NAMES[name]} {_num(100 * scores[name] / typical, 1)}%" for name in sorted(candidates, key=lambda name: scores[name]))
    details.append(f"Erro médio de cada modelo no teste: {ranking}.")
    if mase is not None:
        rule = "o mesmo mês do ano anterior" if lag == SEASON else "o mês anterior"
        details.append(f"Erro escalado (MASE) {_num(mase, 2)}: o erro no teste dividido pelo erro típico de repetir {rule} ao longo do histórico. "
                       f"Abaixo de 1, a previsão erra menos do que essa regra costuma errar.")
    if coverage is not None:
        details.append(f"A faixa provável foi conferida em {len(origins)} previsões feitas a partir do passado: o valor real caiu dentro dela em {_num(coverage, 0)}% dos casos.")
    if chosen == "holt_winters":
        index = np.arange(n) % SEASON
        profile = [float(np.mean(y[index == m] - np.convolve(y, np.ones(SEASON) / SEASON, mode="same")[index == m])) for m in range(SEASON)]
        strong, weak = int(np.argmax(profile)), int(np.argmin(profile))
        month_of = lambda position: int(months[position][5:7])
        names = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
        details.append(f"Sazonalidade: {names[month_of(strong) - 1]} costuma ser o mês mais forte e {names[month_of(weak) - 1]} o mais fraco.")
    caveats = ["Previsão supõe que o padrão do passado continua. Eventos novos, como mudança de preço ou de regra, não entram.",
               "A faixa provável usa o maior entre o erro do ajuste e o erro real de previsões feitas a partir do passado, e cresce com o horizonte."]
    if chosen != naive and error_pct > naive_pct * 0.95:
        caveats.append(f"O modelo escolhido quase não superou a simples {MODEL_NAMES[naive]}: use a previsão com cautela.")
    if mase is not None and mase > 1:
        caveats.append("O erro no teste ficou acima do erro típico da regra ingênua no histórico (MASE acima de 1): os últimos meses foram mais difíceis "
                       "de prever do que o normal. Trate a previsão como ordem de grandeza.")
    if n < 2 * SEASON:
        caveats.append("Com menos de 24 meses, a sazonalidade não entra no modelo: picos de época do ano não aparecem na previsão.")
    if filled:
        caveats.append(f"{filled} {'mês sem registros entrou' if filled == 1 else 'meses sem registros entraram'} como {'zero' if additive else 'igual ao mês anterior'}.")
    if period and period.get("meses_excluidos") and window:
        caveats.append(f"{len(period['meses_excluidos'])} {'mês incompleto ficou' if len(period['meses_excluidos']) == 1 else 'meses incompletos ficaram'} fora.")
    follow = [_follow("Quais meses fogem do padrão?", spec, tipo="atipicos"), _follow("Como evoluiu até aqui?", spec, tipo="evolucao")]
    evidence = {"teste": f"{MODEL_NAMES[chosen].capitalize()}, escolhido entre {len(candidates)} modelos pelo menor erro nos últimos {test} meses; faixa por origem móvel",
                "valor_p": None, "efeito": error_pct, "efeito_nome": "erro médio no teste (%)", "leitura": None, "n": n, "consulta_dados": sql,
                "mase": mase, "cobertura_faixa": coverage}
    panel = {"titulo": f"{label.capitalize()}: realizado e previsão dos próximos {HORIZON} meses", "tipo": "linha", "sql": None,
             "visual": {"series": SERIES, "legenda": "Linha cheia: realizado. Tracejada: previsão. Pontilhadas: faixa provável (95%)."}}
    output = _result(spec, labels, answer, details, evidence, caveats, panel, follow)
    output["resultado"] = _digest(["periodo", *SERIES], table)
    return output


# ---------------------------------------------------------------- benford


def _benford(con, spec, columns, context, labels, roles) -> dict:
    v = _q(spec["valor"])
    w = _where(spec, context, columns, (f"{v} IS NOT NULL", f"isfinite({v}::DOUBLE)", f"abs({v}::DOUBLE) >= 10"))
    digits = f"printf('%e', abs({v}::DOUBLE))"
    rows = con.execute(f"SELECT left({digits}, 1) || substr({digits}, 3, 1), count(*) FROM {VIEW_NAME} WHERE {w} GROUP BY 1").fetchall()
    two = np.zeros(90)
    for pair, count in rows:
        if pair.isdigit() and pair[0] != "0":
            two[int(pair) - 10] += count
    n = int(two.sum())
    name = labels.get(spec["valor"], spec["valor"])
    if n < BENFORD_FEW:
        raise ValueError(f"São necessários ao menos {BENFORD_FEW} valores a partir de 10 para a Lei de Benford.")
    first = two.reshape(9, 10).sum(axis=1)
    expected_first = np.log10(1 + 1 / np.arange(1, 10))
    expected_two = np.log10(1 + 1 / np.arange(10, 100))
    mad = float(np.abs(first / n - expected_first).mean())
    mad_two = float(np.abs(two / n - expected_two).mean())
    reading = next((text for limit, text in BENFORD_LIMITS if mad < limit), "Não conformidade")
    reading_two = next((text for limit, text in BENFORD_TWO_LIMITS if mad_two < limit), "Não conformidade")
    chi, p_value = scipy_stats.chisquare(first, expected_first * n)
    low, high = con.execute(f"SELECT quantile_cont(abs({v}::DOUBLE), 0.05), quantile_cont(abs({v}::DOUBLE), 0.95) FROM {VIEW_NAME} WHERE {w}").fetchone()
    answer = f"{name}: {reading.lower()} com a Lei de Benford no primeiro dígito (desvio médio {_num(mad, 4)}), em {_num(n, 0)} valores."
    if reading == "Não conformidade":
        answer += " Os dígitos fogem do padrão natural: vale investigar de onde vêm os valores."
    details = [f"Dois primeiros dígitos: {reading_two.lower()} (desvio médio {_num(mad_two, 4)})."]
    # Excessos nos dois primeiros digitos, como valores logo abaixo de um limite de aprovacao.
    observed = two / n
    z = (np.abs(observed - expected_two) - 1 / (2 * n)) / np.sqrt(expected_two * (1 - expected_two) / n)
    excess = [i for i in np.argsort(-z) if observed[i] > expected_two[i] and z[i] > 2.57][:3]
    for i in excess:
        details.append(f"Valores começando em {i + 10} aparecem {_num(observed[i] / expected_two[i], 1)} vezes o esperado ({_num(100 * observed[i], 2)}% contra {_num(100 * expected_two[i], 2)}%).")
    repeated = con.execute(f"SELECT {v}::DOUBLE, count(*) FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 1").fetchone()
    if repeated and repeated[1] > max(5, n * 0.01):
        details.append(f"O valor mais repetido ({_num(repeated[0], 2)}) aparece {_num(repeated[1], 0)} vezes ({_num(100 * repeated[1] / n, 1)}% dos valores).")
    details.append(f"Qui-quadrado {_num(chi, 1)} com valor-p {_num(p_value, 4) if p_value >= 0.0001 else 'menor que 0,0001'}. Com muitos valores, o qui-quadrado acusa até desvios pequenos; por isso a leitura usa o desvio médio.")
    caveats = ["Desvio da Lei de Benford é indício para investigar, nunca prova de erro ou fraude.",
               "Só valores a partir de 10 entram, como recomenda a literatura de auditoria."]
    if not low or not high or high / low < BENFORD_MIN_RANGE:
        caveats.insert(0, "Os valores cobrem menos de duas ordens de grandeza. Valores com faixa estreita, como preços tabelados ou limites fixos, não seguem Benford naturalmente.")
    if n < 1000:
        caveats.append("Com menos de 1.000 valores, a leitura é menos estável.")
    sql = (f"WITH v AS (SELECT CAST(left({digits}, 1) AS INTEGER) AS d FROM {VIEW_NAME} WHERE {w}), c AS (SELECT d, count(*) AS n FROM v GROUP BY 1), "
           "r AS (SELECT unnest(range(1, 10)) AS d), t AS (SELECT sum(n) AS total FROM c) "
           "SELECT r.d AS digito, round(100.0 * coalesce(c.n, 0) / t.total, 2) AS observado_pct, round(100 * log10(1 + 1.0 / r.d), 2) AS esperado_pct "
           "FROM r CROSS JOIN t LEFT JOIN c ON c.d = r.d ORDER BY 1")
    follow = []
    dimension = next(iter(_dimensions(columns)), None)
    if dimension:
        follow.append(_follow(f"Quais grupos de {labels.get(dimension, dimension)} têm valores fora do comum?", spec, tipo="registros_atipicos", grupo=dimension))
    evidence = {"teste": "Lei de Benford: desvio absoluto médio de Nigrini no primeiro dígito", "valor_p": None, "efeito": mad, "efeito_nome": "desvio médio",
                "leitura": reading.lower(), "n": n}
    panel = {"titulo": f"Primeiro dígito de {name}: observado e esperado pela Lei de Benford (%)", "tipo": "referencia", "sql": sql,
             "visual": {"forma": "referencia", "legenda": "Colunas: o que a base tem. Pontos: o esperado pela Lei de Benford."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


# ---------------------------------------------------------------- registros atipicos


def _record_outliers(con, spec, columns, context, labels, roles) -> dict:
    v, g = _q(spec["valor"]), _q(spec["grupo"])
    base = _where(spec, context, columns, (f"{v} IS NOT NULL", f"isfinite({v}::DOUBLE)", f"{g} IS NOT NULL"))
    low, high, smallest = con.execute(f"SELECT quantile_cont({v}::DOUBLE, 0.05), quantile_cont({v}::DOUBLE, 0.95), min({v}::DOUBLE) FROM {VIEW_NAME} WHERE {base}").fetchone()
    if low is None:
        raise ValueError("Não há valores para analisar.")
    # Valores positivos e assimetricos, como gastos, sao comparados em escala logaritmica: o dobro pesa igual em qualquer faixa.
    log = smallest > 0 and low > 0 and high / low >= 10
    w = f"{base} AND {v}::DOUBLE > 0" if log else base
    expression = f"ln({v}::DOUBLE)" if log else f"{v}::DOUBLE"
    core = (f"a AS (SELECT {g}::VARCHAR AS categoria, {expression} AS v FROM {VIEW_NAME} WHERE {w}), "
            f"s AS (SELECT categoria, median(v) AS med FROM a GROUP BY 1 HAVING count(*) >= {spec['minimo']}), "
            "d AS (SELECT a.categoria, a.v, s.med, abs(a.v - s.med) AS dev FROM a JOIN s USING (categoria)), "
            "m AS (SELECT categoria, median(dev) AS mad, avg(dev) AS mean_dev FROM d GROUP BY 1), "
            # Com MAD zero (mais da metade igual), usa o desvio absoluto medio, como recomendam Iglewicz e Hoaglin.
            f"z AS (SELECT d.categoria, d.v - d.med AS dif, CASE WHEN m.mad > 0 THEN 0.6745 * (d.v - d.med) / m.mad "
            "WHEN m.mean_dev > 0 THEN (d.v - d.med) / (1.253314 * m.mean_dev) END AS z FROM d JOIN m USING (categoria))")
    sql = (f"WITH {core} SELECT categoria, count(*) AS registros, count(*) FILTER (z > {ROBUST_Z}) AS acima, count(*) FILTER (z < -{ROBUST_Z}) AS abaixo, "
           f"round(100.0 * count(*) FILTER (abs(z) > {ROBUST_Z}) / count(*), 2) AS atipicos_pct FROM z GROUP BY 1 ORDER BY atipicos_pct DESC, registros DESC, 1 LIMIT 25")
    total, flagged, above, groups, flat = con.execute(
        f"WITH {core} SELECT count(*), count(*) FILTER (abs(z) > {ROBUST_Z}), count(*) FILTER (z > {ROBUST_Z}), count(DISTINCT categoria), "
        "count(DISTINCT categoria) FILTER (z IS NULL) FROM z").fetchone()
    if not total:
        raise ValueError("Não há grupos com o mínimo de registros.")
    extreme = con.execute(f"WITH {core} SELECT categoria, dif FROM z WHERE z IS NOT NULL ORDER BY abs(z) DESC, categoria LIMIT 1").fetchone()
    leaders = con.execute(f"{sql}").fetchall()
    name, group_name = labels.get(spec["valor"], spec["valor"]), labels.get(spec["grupo"], spec["grupo"])
    share = 100 * flagged / total
    answer = (f"{_num(flagged, 0)} de {_num(total, 0)} registros ({_num(share, 2)}%) têm {name} muito fora do comum para o seu grupo de {group_name}"
              f"{f', {_num(above, 0)} deles acima' if flagged else ''}.")
    details = []
    top = [row for row in leaders if row[4] and row[4] > 0][:3]
    if top:
        details.append("Grupos com maior proporção: " + "; ".join(f"{row[0]} ({_num(row[4], 1)}% de {_num(row[1], 0)})" for row in top) + ".")
    if extreme:
        if log:
            factor = math.exp(abs(extreme[1]))
            details.append(f"O registro mais extremo está em {extreme[0]}, {_num(factor, 1)} vezes {'acima' if extreme[1] > 0 else 'abaixo'} da mediana do grupo.")
        else:
            details.append(f"O registro mais extremo está em {extreme[0]}, {_num(abs(extreme[1]), 2)} {'acima' if extreme[1] > 0 else 'abaixo'} da mediana do grupo.")
    if flat:
        details.append(f"Em {_num(flat, 0)} de {_num(groups, 0)} grupos todos os valores são iguais; nesses, nenhum registro foi marcado.")
    caveats = ["Atípico não quer dizer erro ou fraude: pode ser uma compra grande legítima. Confira os registros antes de concluir.",
               f"Cada registro é comparado com o seu próprio grupo; grupos com menos de {spec['minimo']} registros ficaram fora."]
    if log:
        caveats.append("Os valores foram comparados em escala logarítmica, porque são positivos e muito assimétricos.")
    follow = [_follow(f"{name} segue a Lei de Benford?", spec, tipo="benford")]
    evidence = {"teste": f"z robusto (mediana e MAD) dentro de cada grupo, limite {_num(ROBUST_Z, 1)}", "valor_p": None, "efeito": share, "efeito_nome": "% de registros atípicos",
                "leitura": None, "n": total}
    panel = {"titulo": f"% de registros com {name} fora do comum, por {group_name}", "tipo": "barra", "sql": sql,
             "visual": {"y": "atipicos_pct", "legenda": f"Registros a mais de {_num(ROBUST_Z, 1)} desvios robustos da mediana do próprio grupo."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


# ---------------------------------------------------------------- chance (regressao logistica)


def _logistic(x: np.ndarray, y: np.ndarray, ridge: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Newton-Raphson com uma penalidade leve, para categorias raras nao explodirem. Devolve coeficientes e covariancia."""
    penalty = ridge * np.eye(x.shape[1])
    penalty[0, 0] = 0
    beta = np.zeros(x.shape[1])
    rate = min(max(y.mean(), 1e-6), 1 - 1e-6)
    beta[0] = math.log(rate / (1 - rate))
    hessian = penalty
    for _ in range(30):
        p = 1 / (1 + np.exp(-np.clip(x @ beta, -30, 30)))
        weight = p * (1 - p)
        hessian = x.T @ (x * weight[:, None]) + penalty
        step = np.linalg.solve(hessian, x.T @ (y - p) - penalty @ beta)
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    return beta, np.linalg.inv(hessian)


def _auc(y: np.ndarray, score: np.ndarray) -> float | None:
    positives, negatives = int(y.sum()), int(len(y) - y.sum())
    if not positives or not negatives:
        return None
    ranks = scipy_stats.rankdata(score)
    return float((ranks[y == 1].sum() - positives * (positives + 1) / 2) / (positives * negatives))


def _calibration(y: np.ndarray, predicted: np.ndarray) -> dict | None:
    """Brier, Hosmer-Lemeshow em dez faixas de chance prevista e captura dos 10% de maior chance."""
    if len(y) < 100 or not y.sum():
        return None
    order = np.argsort(-predicted, kind="stable")
    bins = np.array_split(order, 10)
    statistic, gaps = 0.0, []
    for part in bins:
        observed, expected, n = y[part].sum(), predicted[part].sum(), len(part)
        mean = expected / n
        if 0 < mean < 1:
            statistic += (observed - expected) ** 2 / (n * mean * (1 - mean))
        gaps.append(abs(observed - expected) / n * 100)
    top = bins[0]
    rate = y.mean()
    return {"brier": float(np.mean((predicted - y) ** 2)), "brier_base": float(rate * (1 - rate)), "p": float(scipy_stats.chi2.sf(statistic, 8)),
            "desvio": float(np.mean(gaps)), "captura": float(100 * y[top].sum() / y.sum()), "lift": float(y[top].mean() / rate)}


def _separates(y: np.ndarray, values: list, kind: str) -> bool:
    """A coluna sozinha acerta o evento em pelo menos 99% dos registros (por categoria ou por um corte numerico)."""
    if kind == "categoria":
        counts: dict = {}
        for value, event in zip(values, y):
            hits = counts.setdefault(value, [0, 0])
            hits[int(event)] += 1
        right = sum(max(hits) for hits in counts.values())
        return len(counts) <= MODEL_LEVELS * 3 and right >= LEAK_ACCURACY * len(y) and right > max(y.sum(), len(y) - y.sum())
    data = np.array([np.nan if v is None else float(v) for v in values])
    known = ~np.isnan(data)
    if known.sum() < 0.9 * len(y):
        return False
    score = _auc(y[known], data[known])
    return score is not None and max(score, 1 - score) >= LEAK_ACCURACY


def _chance(con, spec, columns, context, labels, roles) -> dict:
    labels = {**labels, "__atraso": "Atraso na entrega", "__prazo": "Prazo de entrega (dias)"}
    features, excluded = _features(spec, columns, roles)
    if not features:
        raise ValueError("Não há colunas suficientes para montar o modelo.")
    value = _row_value(spec, columns)
    w = _where(spec, context, columns)
    features, left_out = strongest_features(con, features, value, w)
    excluded += left_out
    query = f"SELECT {value} AS y, " + ", ".join(f"{item['expressao']} AS f{index}" for index, item in enumerate(features)) + f" FROM {VIEW_NAME} WHERE {w}"
    total_rows = con.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
    rows = con.execute(_sample(query, LOGIT_SAMPLE)).fetchall()
    rows.sort(key=lambda row: hashlib.sha256(repr(row).encode("utf-8")).digest())
    y = np.array([1.0 if row[0] and row[0] > 50 else 0.0 for row in rows])
    events = int(y.sum())
    if events < 30 or len(y) - events < 30:
        raise ValueError("São necessários ao menos 30 registros com o evento e 30 sem ele.")
    # Coluna que separa o evento quase perfeitamente costuma ser o proprio evento registrado de outro jeito
    # (situacao "cancelada" para prever cancelamento). Ela sai do modelo e a resposta avisa.
    leaks = [item["nome"] for index, item in enumerate(features, 1) if _separates(y, [row[index] for row in rows], item["tipo"])]
    if leaks:
        keep = [index for index, item in enumerate(features, 1) if item["nome"] not in leaks]
        features = [features[index - 1] for index in keep]
        rows = [(row[0], *[row[index] for index in keep]) for row in rows]
        if not features:
            raise ValueError("Todas as colunas disponíveis repetem o próprio evento: não há o que explicar.")
    x, names, groups, references = design_matrix(rows, features, spec)
    x, names, groups, duplicates = _drop_duplicates(x, names, groups)
    # Validacao cruzada em 5 partes: cada registro recebe uma chance prevista por um modelo que nao o viu.
    fold = np.arange(len(y)) % 5
    predicted = np.zeros(len(y))
    for k in range(5):
        held = fold == k
        coefficients, _cov = _logistic(x[~held], y[~held])
        predicted[held] = 1 / (1 + np.exp(-np.clip(x[held] @ coefficients, -30, 30)))
    auc_test = _auc(y, predicted)
    beta, covariance = _logistic(x, y)
    auc_train = _auc(y, x @ beta)
    calibration = _calibration(y, predicted)
    # Peso de cada coluna: teste de Wald do bloco inteiro, que dispensa reajustar o modelo sem ela.
    weights = []
    for name, positions in groups:
        block = beta[positions]
        try:
            wald = float(block @ np.linalg.solve(covariance[np.ix_(positions, positions)], block))
        except np.linalg.LinAlgError:
            wald = 0.0
        weights.append((name, wald, float(scipy_stats.chi2.sf(wald, len(positions))), positions))
    # Varias colunas testadas de uma vez: Benjamini-Hochberg nos valores-p do teste de Wald.
    weights = [(name, wald, adjusted, positions) for (name, wald, _p, positions), adjusted in zip(weights, est.bh([item[2] for item in weights]))]
    weights.sort(key=lambda item: item[1], reverse=True)
    readable = lambda name: labels.get(name, name)
    event = measure_label(spec, labels).replace("taxa de ", "", 1)
    effects = []
    for name, _wald, p_value, positions in weights:
        for i in positions:
            level = names[i].split("|", 1)[1]
            base = f" em relação a {references[name]}" if name in references else ""
            effects.append((name, level, base, float(beta[i]), p_value))
    relevant = [item for item in effects if item[4] < 0.05]
    strongest = sorted(relevant or effects, key=lambda item: abs(item[3]), reverse=True)
    rate = 100 * events / len(y)
    answer = f"O evento ({event}) acontece em {_num(rate, 1)}% dos registros."
    if strongest:
        name, level, base, size, _p = strongest[0]
        ratio = math.exp(size)
        sense = ("praticamente nula" if ratio < 0.01 else "mais de 100 vezes maior" if ratio > 100
                 else f"{_num(ratio, 1)} vezes maior" if ratio >= 1 else f"{_num(1 / ratio, 1)} vezes menor")
        subject = f"{readable(name)} = {level}" if name in references else f"{readable(name)} ({level})"
        answer += f" O que mais muda a chance é {subject}: chance {sense}{base}, mantidas as demais colunas."
    if auc_test is not None:
        answer += f" O modelo separa quem tem e quem não tem o evento com AUC {_num(auc_test, 2)} em validação cruzada (0,5 é acaso e 1 é perfeito)."
    details = []
    if calibration:
        ceiling = min(100.0, 1000 / rate)
        details.append(f"Os 10% com maior chance prevista concentram {_num(calibration['captura'], 1)}% dos eventos ({_num(calibration['lift'], 1)} vezes a média)"
                       + (f"; o máximo possível, com o evento em {_num(rate, 1)}% dos registros, seria {_num(ceiling, 1)}%." if ceiling < 100 else "."))
        details.append(f"Calibração: nos dez grupos de chance prevista, a taxa real fica a {_num(calibration['desvio'], 1)} pontos percentuais da prevista, em média "
                       f"({'bem calibrado' if calibration['p'] >= 0.05 else 'bem calibrado na prática: com muitos registros, o teste acusa até desvios pequenos' if calibration['desvio'] <= 2 else 'a chance prevista se afasta da real em parte das faixas'}; "
                       f"Hosmer-Lemeshow valor-p {_num(calibration['p'], 3) if calibration['p'] >= 0.001 else 'menor que 0,001'}). "
                       f"Brier {_num(calibration['brier'], 3)}, contra {_num(calibration['brier_base'], 3)} chutando a taxa média.")
    for name, wald, p_value, positions in weights[:6]:
        options = sorted(((item, index) for item, index in zip((item for item in effects if item[0] == name), positions)), key=lambda pair: abs(pair[0][3]), reverse=True)
        (_name, level, base, size, _p), index = options[0]
        error = math.sqrt(max(covariance[index, index], 0.0))
        ratio, low, high = math.exp(size), math.exp(size - 1.96 * error), math.exp(size + 1.96 * error)
        times = lambda value: "menos de 0,01" if value < 0.01 else _num(value, 2)  # noqa: E731
        details.append(f"{readable(name)}: {'confirmado' if p_value < 0.05 else 'sem efeito confirmado'} (valor-p ajustado {_num(p_value, 3) if p_value >= 0.001 else 'menor que 0,001'}). "
                       f"Maior efeito: {level}, chance {times(ratio)} vezes{base}" + (" (praticamente zero)." if high < 0.01 else f" (de {times(low)} a {times(high)})."))
    table = sorted(effects, key=lambda item: abs(item[3]), reverse=True)[:12]
    rows_out = [[f"{readable(item[0])}: {item[1]}", _round(100 * (math.exp(item[3]) - 1), 1)] for item in table]
    caveats = ["Chance aqui é a razão entre acontecer e não acontecer (razão de chances). Para eventos raros, ela fica perto da razão entre probabilidades.",
               "O modelo mede associação, descontando as outras colunas da base. Fatores que não estão na base podem explicar parte do resultado.",
               "Categorias raras foram agrupadas em outros."]
    if auc_test is not None and auc_train is not None and auc_train - auc_test > 0.05:
        caveats.append("O modelo acerta bem menos em validação cruzada do que no ajuste: parte do ajuste pode ser acaso.")
    if rate < 10:
        caveats.append(f"Evento raro ({_num(rate, 1)}%): a captura nos 10% de maior chance diz mais sobre o uso prático do que a AUC.")
    if total_rows > LOGIT_SAMPLE:
        caveats.append(f"Calculado sobre uma amostra reproduzível de {_num(LOGIT_SAMPLE, 0)} de {_num(total_rows, 0)} registros.")
    if excluded:
        caveats.append("Fora do modelo para evitar explicação circular, excesso de categorias ou limite de colunas: " + ", ".join(readable(name) for name in excluded[:5]) + ".")
    if duplicates:
        caveats.append("Fora do modelo por repetirem quase exatamente outra coluna: " + "; ".join(f"{readable(name)} (igual a {readable(twin)})" for name, twin in duplicates[:4]) + ".")
    if leaks:
        caveats.insert(0, "Fora do modelo por separar o evento quase sem erro, o que indica ser o próprio evento registrado de outra forma: "
                       + ", ".join(readable(name) for name in leaks) + ".")
    follow = []
    for name, _wald, _p, _positions in weights[:3]:
        if not name.startswith("__") and columns.get(name, {}).get("classe") == "dimensao":
            follow.append(_follow(f"Comparar a taxa por {readable(name)}", spec, tipo="comparar", grupo=name))
    evidence = {"teste": "Regressão logística, validação cruzada em 5 partes, calibração de Hosmer-Lemeshow", "valor_p": None, "efeito": auc_test, "efeito_nome": "AUC em validação cruzada",
                "leitura": None if auc_test is None else "fraco" if auc_test < 0.6 else "razoável" if auc_test < 0.7 else "bom" if auc_test < 0.8 else "forte",
                "n": len(y), "consulta_dados": query}
    panel = {"titulo": f"Quanto cada característica muda a chance de {event} (%)", "tipo": "barra", "sql": None,
             "visual": {"legenda": "+100% é o dobro da chance e -50% é a metade, mantidas as demais colunas."}}
    output = _result(spec, labels, answer, details, evidence, caveats, panel, follow)
    output["resultado"] = _digest(["fator", "variacao_chance_pct"], rows_out)
    return output


# ---------------------------------------------------------------- perfis (k-means)


def _kmeans(x: np.ndarray, k: int, seed: int) -> tuple[np.ndarray, np.ndarray, float]:
    """k-means++ com semente fixa: a mesma base da sempre os mesmos perfis."""
    rng = np.random.default_rng(seed)
    centers = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        distance = cdist(x, np.array(centers), "sqeuclidean").min(axis=1)
        total = distance.sum()
        centers.append(x[rng.choice(len(x), p=distance / total)] if total > 0 else x[rng.integers(len(x))])
    centers = np.array(centers)
    for _ in range(100):
        labels = cdist(x, centers, "sqeuclidean").argmin(axis=1)
        moved = np.array([x[labels == j].mean(axis=0) if (labels == j).any() else centers[j] for j in range(k)])
        if np.allclose(moved, centers):
            break
        centers = moved
    labels = cdist(x, centers, "sqeuclidean").argmin(axis=1)
    return labels, centers, float(((x - centers[labels]) ** 2).sum())


def _adjusted_rand(first: np.ndarray, second: np.ndarray) -> float:
    """Indice de Rand ajustado: 1 e a mesma classificacao, 0 e o que o acaso daria."""
    comb = lambda value: value * (value - 1) / 2
    a_levels, a = np.unique(first, return_inverse=True)
    b_levels, b = np.unique(second, return_inverse=True)
    table = np.zeros((len(a_levels), len(b_levels)))
    np.add.at(table, (a, b), 1)
    index = comb(table).sum()
    rows, cols = comb(table.sum(axis=1)).sum(), comb(table.sum(axis=0)).sum()
    expected = rows * cols / comb(len(first))
    top = (rows + cols) / 2
    return float((index - expected) / (top - expected)) if top != expected else 1.0


def _silhouette(x: np.ndarray, labels: np.ndarray) -> float:
    distance = cdist(x, x)
    groups = np.unique(labels)
    if len(groups) < 2:
        return 0.0
    mean_to = np.column_stack([distance[:, labels == g].sum(axis=1) / np.maximum((labels == g).sum() - (labels == g), 1) for g in groups])
    own = mean_to[np.arange(len(x)), np.searchsorted(groups, labels)]
    other = np.where(groups[None, :] == labels[:, None], np.inf, mean_to).min(axis=1)
    score = (other - own) / np.maximum(np.maximum(own, other), 1e-12)
    return float(np.nan_to_num(score).mean())


def _profiles(con, spec, columns, context, labels, roles) -> dict:
    e = _q(spec["entidade"])
    numeric = [c["nome"] for c in sorted(columns.values(), key=lambda c: (c["taxa_nulos"], c["nome"]))
               if _is_numeric(c) and c["classe"] != "identificador" and c["taxa_nulos"] <= 0.5 and c["distintos"] >= 3 and c["nome"] != spec["entidade"]][:CLUSTER_FEATURES - 1]
    profile = {"detalhe_colunas": list(columns.values())}
    parts = [("registros", "count(*)::DOUBLE", "Registros")]
    for name in numeric:
        if is_summable(name, profile):
            parts.append((name, f"sum({_q(name)}::DOUBLE)", f"Total de {labels.get(name, name)}"))
        else:
            parts.append((name, f"avg({_q(name)}::DOUBLE)", f"Média de {labels.get(name, name)}"))
    w = _where(spec, context, columns, (f"{e} IS NOT NULL",))
    # Uma categoria descreve os perfis depois de formados (nao entra na distancia): o valor mais comum de cada entidade.
    describe_by = next((name for name in _dimensions(columns, {spec["entidade"]}) if columns[name]["distintos"] <= 30), None)
    extra = f", mode({_q(describe_by)}::VARCHAR) AS cat" if describe_by else ""
    query = f"SELECT {e}::VARCHAR AS k, " + ", ".join(f"{sql} AS f{i}" for i, (_name, sql, _label) in enumerate(parts)) + f"{extra} FROM {VIEW_NAME} WHERE {w} GROUP BY 1"
    total = con.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
    rows = con.execute(f"SELECT * FROM ({query}) ORDER BY hash(k), k LIMIT {CLUSTER_SAMPLE}").fetchall()
    who = labels.get(spec["entidade"], spec["entidade"])
    if len(rows) < 50:
        raise ValueError("São necessários ao menos 50 para formar perfis.")
    categories = [row[-1] for row in rows] if describe_by else None
    raw = np.array([[np.nan if value is None else float(value) for value in (row[1:-1] if describe_by else row[1:])] for row in rows])
    matrix, kept = [], []
    for j in range(raw.shape[1]):
        column = raw[:, j].copy()
        if np.isnan(column).all():
            continue
        column[np.isnan(column)] = np.nanmedian(column)
        if column.min() >= 0 and scipy_stats.skew(column) > 1:
            column = np.log1p(column)
        low, high = np.percentile(column, [1, 99])
        column = np.clip(column, low, high)
        if column.std() == 0:
            continue
        matrix.append((column - column.mean()) / column.std())
        kept.append(j)
    if len(kept) < 2:
        raise ValueError("São necessárias ao menos duas características que variem para formar perfis.")
    x = np.column_stack(matrix)
    sample = x[:SILHOUETTE_SAMPLE]
    best = None
    for k in range(2, 7):
        if len(rows) < k * 10:
            break
        runs = [_kmeans(x, k, seed) for seed in range(4)]
        labels_k, centers, inertia = min(runs, key=lambda item: item[2])
        score = _silhouette(sample, labels_k[:SILHOUETTE_SAMPLE])
        if best is None or score > best[0] + 1e-9:
            best = (score, k, labels_k)
    score, k, assigned = best
    # Estabilidade: refaz os perfis em duas metades da base e compara as classificacoes (indice de Rand ajustado).
    halves = []
    for half in (0, 1):
        part = x[np.arange(len(x)) % 2 == half]
        _labels, centers, _inertia = min((_kmeans(part, k, seed) for seed in range(4)), key=lambda item: item[2])
        halves.append(cdist(x, centers, "sqeuclidean").argmin(axis=1))
    stability = _adjusted_rand(halves[0], halves[1])
    # O que mais separa os perfis: parte da variacao de cada caracteristica explicada pelo perfil.
    separation = []
    for position in range(x.shape[1]):
        column = x[:, position]
        between = sum((assigned == j).sum() * (column[assigned == j].mean() - column.mean()) ** 2 for j in range(k))
        total_var = ((column - column.mean()) ** 2).sum()
        separation.append(float(between / total_var) if total_var else 0.0)
    order = sorted(range(k), key=lambda j: (-(assigned == j).sum(), j))
    names = {cluster: f"Perfil {position + 1}" for position, cluster in enumerate(order)}
    feature_names = [parts[j][2] for j in kept]
    table, details = [], []
    for cluster in order:
        members = assigned == cluster
        means = x[members].mean(axis=0)
        medians = np.nanmedian(raw[members][:, kept], axis=0)
        for position, feature in enumerate(feature_names):
            table.append([names[cluster], feature, _round(means[position], 2), _round(medians[position], 2)])
        marks = sorted(range(len(kept)), key=lambda position: -abs(means[position]))[:3]
        text = ", ".join(f"{feature_names[p].lower() if not feature_names[p][:2].isupper() else feature_names[p]} {'alto' if means[p] > 0 else 'baixo'} (mediana {_num(medians[p], 2)})"
                         for p in marks if abs(means[p]) >= 0.3) or "perto da média em tudo"
        line = f"{names[cluster]}: {_num(100 * members.mean(), 1)}% ({_num(members.sum(), 0)}). {text[0].upper() + text[1:]}."
        if categories:
            inside = [categories[i] for i in np.flatnonzero(members) if categories[i] is not None]
            if inside:
                common = max(set(inside), key=lambda level: (inside.count(level), level))
                share_in = inside.count(common) / len(inside)
                share_all = sum(1 for item in categories if item == common) / max(1, sum(1 for item in categories if item is not None))
                if share_all and share_in / share_all >= 1.3:
                    line += f" {labels.get(describe_by, describe_by)} mais comum: {common} ({_num(100 * share_in, 0)}%, contra {_num(100 * share_all, 0)}% no geral)."
        details.append(line)
    quality = "forte" if score >= 0.5 else "razoável" if score >= 0.25 else "fraca"
    answer = f"Agrupando {who} ({_num(len(rows), 0)}), surgem {k} perfis, com separação {quality} (silhueta {_num(score, 2)}). {details[0]}"
    if score < 0.2:
        answer = (f"Não há grupos bem separados em {who} (silhueta {_num(score, 2)}): os {k} perfis abaixo são faixas de um contínuo, úteis para descrever, "
                  "mas não grupos naturais.")
    stable = "estáveis" if stability >= 0.8 else "razoavelmente estáveis" if stability >= 0.6 else "instáveis"
    answer += f" Os perfis são {stable}: refeitos em duas metades da base, classificam igual com índice de Rand ajustado {_num(stability, 2)}."
    ranked = sorted(range(len(kept)), key=lambda position: -separation[position])
    details.insert(0, "O que mais separa os perfis: " + ", ".join(f"{feature_names[p].lower() if not feature_names[p][:2].isupper() else feature_names[p]} ({_num(100 * separation[p], 0)}% da variação)"
                                                          for p in ranked[:3]) + ".")
    caveats = ["Perfis descrevem semelhança, não causa.",
               "As características foram padronizadas. Valores muito assimétricos entraram em escala logarítmica, e os extremos foram limitados ao percentil 1 e 99."]
    if stability < 0.6:
        caveats.insert(0, "Perfis instáveis: com outra amostra eles mudariam bastante. Use como descrição, não como segmentação fixa.")
    if total > CLUSTER_SAMPLE:
        caveats.append(f"Calculado sobre uma amostra reproduzível de {_num(CLUSTER_SAMPLE, 0)} de {_num(total, 0)}.")
    evidence = {"teste": f"k-means com k de 2 a 6 escolhido pela silhueta; {len(kept)} características; estabilidade em duas metades", "valor_p": None, "efeito": score,
                "efeito_nome": "silhueta", "leitura": quality, "n": len(rows), "consulta_dados": query, "estabilidade": stability}
    panel = {"titulo": f"Perfis de {who}: quanto cada característica fica acima ou abaixo da média (desvios)", "tipo": "calor", "sql": None,
             "visual": {"forma": "calor", "legenda": "Cores quentes: acima da média. Frias: abaixo. A dica mostra a mediana de cada perfil."}}
    output = _result(spec, labels, answer, details[1:], evidence, caveats, panel, [])
    output["resultado"] = _digest(["perfil", "caracteristica", "desvios", "mediana"], table)
    return output


# ---------------------------------------------------------------- cesta


def _basket(con, spec, columns, context, labels, roles) -> dict:
    e, g = _q(spec["entidade"]), _q(spec["grupo"])
    w = _where(spec, context, columns, (f"{e} IS NOT NULL", f"{g} IS NOT NULL"))
    support = max(5, min(spec["minimo"], 30))
    core = (f"b AS (SELECT DISTINCT {e}::VARCHAR AS k, {g}::VARCHAR AS i FROM {VIEW_NAME} WHERE {w}), "
            "total AS (SELECT count(DISTINCT k) AS n FROM b), "
            f"s AS (SELECT k FROM b GROUP BY 1 HAVING count(*) BETWEEN 2 AND {MAX_BASKET}), "
            f"top AS (SELECT i, count(*) AS c FROM b GROUP BY 1 ORDER BY c DESC, i LIMIT {MAX_ITEMS}), "
            "bb AS (SELECT b.k, b.i FROM b JOIN s USING (k) JOIN top USING (i)), "
            f"p AS (SELECT x.i AS a, y.i AS b2, count(*) AS juntos FROM bb x JOIN bb y ON x.k = y.k AND x.i < y.i GROUP BY 1, 2 HAVING count(*) >= {support}), "
            "r AS (SELECT p.a, p.b2, p.juntos, ta.c AS ca, tb.c AS cb, total.n FROM p JOIN top ta ON ta.i = p.a JOIN top tb ON tb.i = p.b2 CROSS JOIN total)")
    sql = (f"WITH {core} SELECT a || ' + ' || b2 AS par, round(juntos * n::DOUBLE / (ca * cb), 2) AS lift, juntos AS cestas, "
           "round(100.0 * juntos / ca, 1) AS a_leva_b_pct, round(100.0 * juntos / cb, 1) AS b_leva_a_pct FROM r ORDER BY lift DESC, juntos DESC, par LIMIT 20")
    baskets, multi, items = con.execute(f"WITH {core} SELECT (SELECT n FROM total), (SELECT count(*) FROM s), (SELECT count(DISTINCT i) FROM b)").fetchone()
    basket_name, item_name = labels.get(spec["entidade"], spec["entidade"]), labels.get(spec["grupo"], spec["grupo"])
    if not multi:
        raise ValueError(f"Cada {basket_name} tem um só {item_name}: não há o que combinar.")
    pairs = con.execute(f"WITH {core} SELECT a, b2, juntos, ca, cb, n, juntos * n::DOUBLE / (ca * cb) AS lift FROM r ORDER BY lift DESC, juntos DESC, a, b2 LIMIT 20").fetchall()
    if not pairs:
        raise ValueError(f"Nenhum par de {item_name} aparece junto em ao menos {support} vezes.")
    a, b, together, count_a, count_b, total, lift = pairs[0]
    p_value = float(scipy_stats.hypergeom.sf(together - 1, total, count_a, count_b))
    answer = (f"{a} e {b} aparecem juntos {_num(lift, 1)} vezes mais do que o acaso ({_num(together, 0)} vezes). "
              f"Quem leva {a} também leva {b} em {_num(100 * together / count_a, 1)}% das vezes.")
    details = [f"{_num(baskets, 0)} no total, {_num(100 * multi / baskets, 1)}% com mais de um {item_name}; {_num(items, 0)} itens diferentes."]
    for row in pairs[1:4]:
        details.append(f"{row[0]} + {row[1]}: {_num(row[6], 1)} vezes o acaso, em {_num(row[2], 0)} vezes.")
    tested = con.execute(f"WITH {core} SELECT count(*) FROM r").fetchone()[0] or len(pairs)
    # Todos os pares com o suporte minimo foram olhados: Benjamini-Hochberg sobre os mostrados, contando os testados.
    p_values = [float(scipy_stats.hypergeom.sf(row[2] - 1, row[5], row[3], row[4])) for row in pairs]
    adjusted = [min(1.0, p * tested / (rank + 1)) for rank, p in enumerate(sorted(p_values))]
    for i in range(len(adjusted) - 2, -1, -1):
        adjusted[i] = min(adjusted[i], adjusted[i + 1])
    lookup = dict(zip(sorted(range(len(p_values)), key=lambda i: p_values[i]), adjusted))
    confirmed = sum(1 for i in range(len(pairs)) if lookup[i] < 0.05 and pairs[i][6] > 1)
    details.append(f"{confirmed} dos {len(pairs)} pares de maior lift passam no teste de acaso, considerando os {_num(tested, 0)} pares comparados (Benjamini-Hochberg).")
    p_value = lookup[0]
    caveats = [f"Só pares que aparecem juntos ao menos {support} vezes, entre os {MAX_ITEMS} itens mais frequentes e cestas de até {MAX_BASKET} itens.",
               "Lift alto em pares raros pode ser acaso: confira a quantidade de vezes antes de agir.",
               "Comprar junto não prova que um item leva ao outro."]
    if p_value >= 0.05:
        caveats.insert(0, "O par principal não passa no teste de acaso quando se considera quantos pares foram comparados.")
    evidence = {"teste": "Suporte, confiança e lift entre pares de itens; teste hipergeométrico com correção de Benjamini-Hochberg", "valor_p": p_value, "efeito": lift,
                "efeito_nome": "lift", "leitura": None, "n": baskets}
    follow = [_follow(f"Quanto se concentra em poucos {item_name}?", {**spec, "medida": {"funcao": "contagem", "coluna": None, "condicao": None}}, tipo="concentracao")]
    panel = {"titulo": f"{item_name} que aparecem juntos: vezes acima do acaso (lift)", "tipo": "barra", "sql": sql,
             "visual": {"y": "lift", "legenda": "Lift 1 é o acaso. Lift 3 é aparecer junto três vezes mais do que se os itens fossem independentes."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


# ---------------------------------------------------------------- sobrevivencia


def _logrank(table: dict[str, dict[int, tuple[int, int]]]) -> float | None:
    """Log-rank para k grupos, a partir de saidas e censuras por mes."""
    groups = list(table)
    times = sorted({t for counts in table.values() for t in counts})
    at_risk = {g: sum(d + c for d, c in table[g].values()) for g in groups}
    observed = np.zeros(len(groups))
    expected = np.zeros(len(groups))
    variance = np.zeros((len(groups), len(groups)))
    for t in times:
        n = np.array([at_risk[g] for g in groups], dtype=float)
        d = np.array([table[g].get(t, (0, 0))[0] for g in groups], dtype=float)
        total_n, total_d = n.sum(), d.sum()
        if total_n > 1 and total_d:
            share = n / total_n
            observed += d
            expected += total_d * share
            factor = total_d * (total_n - total_d) / (total_n - 1)
            variance += factor * (np.diag(share) - np.outer(share, share))
        for g in groups:
            at_risk[g] -= sum(table[g].get(t, (0, 0)))
    difference = (observed - expected)[:-1]
    try:
        chi = float(difference @ np.linalg.solve(variance[:-1, :-1], difference))
    except np.linalg.LinAlgError:
        return None
    return float(scipy_stats.chi2.sf(chi, len(groups) - 1))


def _survival(con, spec, columns, context, labels, roles) -> dict:
    e, d = _q(spec["entidade"]), _q(spec["data"])
    window, _period = _month_window(con, spec, spec["data"])
    w = _where(spec, context, columns, (f"{e} IS NOT NULL", f"{d} IS NOT NULL", window))
    group = spec.get("grupo")
    pick = f", arg_min({_q(group)}::VARCHAR, {d}) AS grp" if group else ""
    # Saiu: sem atividade nos ultimos 3 meses da base. Quem ainda esta ativo entra como censurado.
    core = (f"a AS (SELECT {e}::VARCHAR AS k, date_trunc('month', {d})::DATE AS m FROM {VIEW_NAME} WHERE {w} GROUP BY 1, 2), "
            "l AS (SELECT max(m) AS fim FROM a), "
            f"f AS (SELECT k, min(m) AS p, max(m) AS u FROM a GROUP BY 1), "
            f"t AS (SELECT f.k, CASE WHEN u <= fim - to_months({INACTIVE_MONTHS}) THEN 1 ELSE 0 END AS saiu, "
            f"date_diff('month', p, CASE WHEN u <= fim - to_months({INACTIVE_MONTHS}) THEN u ELSE fim END) + 1 AS meses FROM f, l)")
    sql = (f"WITH {core}, c AS (SELECT meses, sum(saiu) AS saidas, count(*) AS n FROM t GROUP BY 1), "
           "r AS (SELECT meses, saidas, sum(n) OVER (ORDER BY meses DESC ROWS UNBOUNDED PRECEDING) AS em_risco FROM c), "
           "s AS (SELECT meses, round(100 * exp(sum(ln(greatest(1 - saidas / em_risco, 1e-12))) OVER (ORDER BY meses)), 2) AS permanecem_pct, em_risco FROM r) "
           f"SELECT 0 AS meses, 100.0 AS permanecem_pct, (SELECT count(*) FROM t) AS em_risco UNION ALL "
           f"SELECT meses, permanecem_pct, em_risco FROM s WHERE em_risco >= {min(spec['minimo'], 30)} ORDER BY meses")
    months = con.execute("SELECT date_diff('month', min(m), max(m)) + 1 FROM (" + f"WITH {core} SELECT m FROM a" + ")").fetchone()[0]
    if not months or months < 2 * INACTIVE_MONTHS:
        raise ValueError(f"São necessários ao menos {2 * INACTIVE_MONTHS} meses de dados para medir permanência.")
    curve = con.execute(sql).fetchall()
    entities, left = con.execute(f"WITH {core} SELECT count(*), sum(saiu) FROM t").fetchone()
    if len(curve) < 3 or not left:
        raise ValueError("Ninguém ficou sem atividade por 3 meses: ainda não dá para medir permanência.")
    who = labels.get(spec["entidade"], spec["entidade"]).replace(" (principal)", "")
    median = next((row[0] for row in curve if row[1] <= 50), None)
    points = {row[0]: row[1] for row in curve}
    answer = f"{who}: metade deixa de ter atividade em até {median} {'mês' if median == 1 else 'meses'}." if median else f"{who}: mais da metade continua ativa durante todo o período observado."
    marks = [m for m in (3, 6, 12, 24) if m in points]
    if marks:
        answer += " " + "; ".join(f"{_num(points[m], 1)}% seguem ativos depois de {m} meses" for m in marks[:3]) + "."
    details = [f"{_num(entities, 0)} no total; {_num(left, 0)} saíram (sem atividade nos últimos {INACTIVE_MONTHS} meses) e {_num(entities - left, 0)} seguem ativos."]
    # Intervalo de 95% de Greenwood (escala log-log, que respeita os limites de 0% e 100%) nos pontos citados.
    steps = con.execute(f"WITH {core} SELECT meses, sum(saiu), count(*) FROM t GROUP BY 1 ORDER BY 1").fetchall()
    at_risk, survival, variance, bands = entities, 1.0, 0.0, {}
    for month, gone, total in steps:
        if at_risk and gone:
            survival *= 1 - gone / at_risk
            variance += gone / (at_risk * (at_risk - gone)) if at_risk > gone else 0.0
        if 0 < survival < 1 and variance:
            spread = math.sqrt(variance) / abs(math.log(survival))
            bands[int(month)] = (100 * survival ** math.exp(1.96 * spread), 100 * survival ** math.exp(-1.96 * spread))
        at_risk -= total
    cited = [m for m in marks[:3] if m in bands]
    if cited:
        details.append("Intervalos de 95%: " + "; ".join(f"{m} meses de {_num(bands[m][0], 1)}% a {_num(bands[m][1], 1)}%" for m in cited) + ".")
    evidence = {"teste": "Curva de Kaplan-Meier com intervalo de Greenwood", "valor_p": None, "efeito": median, "efeito_nome": "mediana de permanência (meses)", "leitura": None, "n": entities}
    if group:
        rows = con.execute(f"""WITH {core}, gk AS (SELECT {e}::VARCHAR AS k{pick} FROM {VIEW_NAME} WHERE {w} GROUP BY 1),
            tg AS (SELECT t.*, gk.grp FROM t JOIN gk USING (k) WHERE gk.grp IS NOT NULL),
            big AS (SELECT grp FROM tg GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY count(*) DESC, 1 LIMIT {SURVIVAL_GROUPS})
            SELECT grp, meses, sum(saiu), count(*) - sum(saiu) FROM tg WHERE grp IN (SELECT grp FROM big) GROUP BY 1, 2 ORDER BY 1, 2""").fetchall()
        table: dict[str, dict[int, tuple[int, int]]] = {}
        for name, month, gone, stayed in rows:
            table.setdefault(name, {})[int(month)] = (int(gone), int(stayed))
        if len(table) >= 2:
            p_value = _logrank(table)
            medians = []
            for name, counts in table.items():
                at_risk, survival, middle = sum(a + b for a, b in counts.values()), 1.0, None
                for month in sorted(counts):
                    gone, stayed = counts[month]
                    if at_risk:
                        survival *= 1 - gone / at_risk
                    if middle is None and survival <= 0.5:
                        middle = month
                    at_risk -= gone + stayed
                medians.append((name, middle))
            medians.sort(key=lambda item: (item[1] is None, -(item[1] or 0)), reverse=False)
            details.append("Mediana de permanência por " + labels.get(group, group) + ": " + "; ".join(f"{name} {f'{m} meses' if m else 'acima do período'}" for name, m in medians) + ".")
            evidence.update(teste="Curva de Kaplan-Meier com intervalo de Greenwood; comparação entre grupos pelo teste log-rank", valor_p=p_value)
            if p_value is not None:
                details.append("A diferença entre os grupos é estatisticamente confirmada." if p_value < 0.05 else "A diferença entre os grupos não é estatisticamente confirmada.")
    caveats = [f"Saída é ficar {INACTIVE_MONTHS} meses sem atividade até o fim da base. Quem ainda está ativo conta até o último mês, sem ser tratado como saída.",
               "Depende de o identificador representar a mesma entidade ao longo do tempo."]
    follow = [_follow(f"{who} volta depois da primeira atividade?", spec, tipo="retencao")]
    panel = {"titulo": f"{who}: % que segue ativo depois de N meses", "tipo": "degrau", "sql": sql,
             "visual": {"forma": "degrau", "legenda": "Curva de Kaplan-Meier. Cada degrau é uma saída. A dica mostra quantos ainda estavam em acompanhamento."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


# ---------------------------------------------------------------- funil


def _funnel(con, spec, columns, context, labels, roles) -> dict:
    stages, entity, group = spec["etapas"], spec.get("entidade"), spec.get("grupo")
    same = {}
    for item in stages:
        if item["op"] == "=":
            same.setdefault(item["coluna"], set()).add(str(item["valor"]).strip().lower())
    if not entity and any(len(values) > 1 for values in same.values()):
        raise ValueError("Sem \"Contar por\", cada registro teria de ter dois valores na mesma coluna ao mesmo tempo, e ninguém passaria da primeira etapa. "
                         "Escolha quem acompanhar (sessão, cliente ou pedido).")
    conditions = [_condition(item, columns) for item in stages]
    count = len(stages)
    extra = [f"{_q(entity)} IS NOT NULL"] if entity else []
    w = _where(spec, context, columns, tuple(extra))
    def units_sql(grouped: bool) -> str:
        grp = f"{_q(group)}::VARCHAR AS grp, " if grouped else ""
        if entity:
            # Por entidade: chegou a uma etapa quem teve ao menos um registro que a cumpre (no mesmo grupo, ao comparar grupos).
            flags = ", ".join(f"coalesce(bool_or({c}), false) AS f{i}" for i, c in enumerate(conditions))
            return f"SELECT {_q(entity)}::VARCHAR AS k, {grp}{flags} FROM {VIEW_NAME} WHERE {w} GROUP BY ALL"
        flags = ", ".join(f"coalesce({c}, false) AS f{i}" for i, c in enumerate(conditions))
        return f"SELECT {grp}{flags} FROM {VIEW_NAME} WHERE {w}"

    unit = units_sql(False)
    reach = [" AND ".join(f"f{j}" for j in range(i + 1)) for i in range(count)]
    totals = ", ".join(f"count(*) FILTER (WHERE {r}) AS n{i}" for i, r in enumerate(reach))
    column = "quantidade" if entity else "registros"
    steps = " UNION ALL ".join(f"SELECT {i + 1} AS ordem, {_lit(item['nome'])} AS etapa, n{i} AS n FROM t" for i, item in enumerate(stages))
    sql = (f"WITH u AS ({unit}), t AS (SELECT {totals} FROM u), e AS ({steps}) "
           f"SELECT etapa, n AS {column}, round(100.0 * n / nullif(first_value(n) OVER (ORDER BY ordem), 0), 1) AS pct_inicio, "
           f"round(100.0 * n / nullif(lag(n, 1, n) OVER (ORDER BY ordem), 0), 1) AS pct_anterior FROM e ORDER BY ordem")
    alone = ", ".join(f"count(*) FILTER (WHERE f{i})" for i in range(count))
    row = con.execute(f"WITH u AS ({unit}) SELECT count(*), {totals.replace(' AS n', ' AS m')}, {alone} FROM u").fetchone()
    units, reached, separate = row[0], list(row[1:1 + count]), list(row[1 + count:])
    if not reached[0]:
        raise ValueError(f"Nenhum registro cumpre a primeira etapa ({stages[0]['nome']}).")
    who = labels.get(entity, entity).replace(" (principal)", "") if entity else "registros"
    unit_name = f"{who}" if not entity else f"{who} (contagem distinta)"
    share = lambda value, base: 100 * value / base if base else 0.0
    drops = [(share(reached[i + 1], reached[i]), i) for i in range(count - 1)]
    worst_pass, worst = min(drops)
    answer = (f"De {_num(reached[0], 0)} em \"{stages[0]['nome']}\", {_num(reached[-1], 0)} chegam a \"{stages[-1]['nome']}\": "
              f"{_num(share(reached[-1], reached[0]), 1)}% do início.")
    if count > 2:
        answer += f" A maior perda é de \"{stages[worst]['nome']}\" para \"{stages[worst + 1]['nome']}\": só {_num(worst_pass, 1)}% passam."
    details = [f"Contagem por {unit_name}: {_num(units, 0)} no total."]
    band = lambda part, whole: est.wilson(part, whole) if whole else None
    def step(i: int) -> str:
        ci = band(reached[i + 1], reached[i])
        text = f"{stages[i + 1]['nome']}: {_num(reached[i + 1], 0)} ({_num(share(reached[i + 1], reached[i]), 1)}% da etapa anterior"
        return text + (f", de {_num(100 * ci[0], 1)}% a {_num(100 * ci[1], 1)}% com 95% de confiança)." if ci and reached[i] < 1_000_000 else ").")
    details += [step(i) for i in range(count - 1)]
    overall_ci = band(reached[-1], reached[0])
    if overall_ci and reached[0] < 1_000_000:
        details.append(f"Conversão total: de {_num(100 * overall_ci[0], 1)}% a {_num(100 * overall_ci[1], 1)}% com 95% de confiança.")
    caveats = ["Cada etapa conta só quem também passou por todas as anteriores."]
    if entity:
        caveats.append("A ordem no tempo não é conferida: conta quem teve as etapas anteriores em algum momento do período, em qualquer ordem.")
    skipped = [(stages[i]["nome"], separate[i] - reached[i]) for i in range(1, count) if separate[i] > reached[i]]
    for name, amount in skipped[:3]:
        caveats.append(f"{_num(amount, 0)} chegaram a \"{name}\" sem passar por alguma etapa anterior e ficaram fora da contagem dessa etapa.")
    evidence = {"teste": "Funil acumulado de etapas", "valor_p": None, "efeito": None, "efeito_nome": None, "leitura": None, "n": reached[0]}
    if group:
        rows = con.execute(f"WITH u AS ({units_sql(True)}) SELECT grp, count(*) FILTER (WHERE {reach[0]}) AS inicio, count(*) FILTER (WHERE {reach[-1]}) AS fim "
                           f"FROM u WHERE grp IS NOT NULL GROUP BY 1 HAVING count(*) FILTER (WHERE {reach[0]}) >= {spec['minimo']} "
                           f"ORDER BY inicio DESC, grp LIMIT {FUNNEL_GROUPS}").fetchall()
        if len(rows) >= 2:
            table = [[end, start - end] for _name, start, end in rows]
            rates = sorted(((share(end, start), name) for name, start, end in rows), reverse=True)
            details.append(f"Conversão até \"{stages[-1]['nome']}\" por {labels.get(group, group)}: "
                           + "; ".join(f"{name} {_num(rate, 1)}%" for rate, name in rates) + ".")
            size_of = {name: (start, end) for name, start, end in rows}
            best, worst = rates[0][1], rates[-1][1]
            gap = est.two_proportions(size_of[best][1], size_of[best][0], size_of[worst][1], size_of[worst][0])
            if gap is not None:
                pairs = len(rows) * (len(rows) - 1) / 2
                verdict = "confirmada" if min(1.0, gap * pairs) < 0.05 else "não confirmada"
                details.append(f"A diferença entre {best} e {worst} é {verdict}, já considerando as {_num(pairs, 0)} comparações possíveis (Bonferroni).")
            if all(sum(col) > 0 for col in zip(*table)):
                chi, p_value, _dof, _expected = scipy_stats.chi2_contingency(table)
                size = math.sqrt(chi / sum(map(sum, table)) / max(1, min(len(table), 2) - 1))
                evidence.update(teste="Funil acumulado de etapas; conversão entre grupos pelo qui-quadrado", valor_p=float(p_value), efeito=size,
                                efeito_nome="V de Cramér", leitura="desprezível" if size < 0.1 else "pequeno" if size < 0.3 else "moderado" if size < 0.5 else "grande")
            caveats.append(f"A comparação usa os {len(rows)} grupos maiores com ao menos {spec['minimo']} no início do funil.")
    panel = {"titulo": f"Funil: {' › '.join(item['nome'] for item in stages)}"[:140], "tipo": "funil", "sql": sql,
             "visual": {"forma": "funil", "y": column,
                        "legenda": "Cada etapa mostra quantos chegaram até ela e a % da etapa anterior. A largura é proporcional à quantidade."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, [])


HANDLERS = {"funil": _funnel, "previsao": _forecast, "benford": _benford, "registros_atipicos": _record_outliers, "chance": _chance,
            "perfis": _profiles, "cesta": _basket, "sobrevivencia": _survival}
