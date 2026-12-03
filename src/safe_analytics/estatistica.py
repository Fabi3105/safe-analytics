"""Ferramentas estatisticas comuns as perguntas aos dados, sem IA e deterministicas.

- intervalos de confianca: media (t), proporcao (Wilson), mediana (estatisticas de ordem), Spearman (Fisher z);
- correcao de testes multiplos: Holm e Benjamini-Hochberg;
- tendencia: Mann-Kendall com correcao de autocorrelacao (Yue-Wang) e Mann-Kendall sazonal (Hirsch);
- mudanca de patamar: teste de Pettitt;
- concentracao: indice de Gini;
- comparacoes par a par: teste de Dunn e probabilidade de superioridade.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats as scipy_stats

Z95 = 1.959963984540054



def holm(p_values: list[float]) -> list[float]:
    """Valores-p ajustados por Holm: controla a chance de qualquer falso positivo."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted, running = [1.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def bh(p_values: list[float]) -> list[float]:
    """Valores-p ajustados por Benjamini-Hochberg: controla a proporcao de falsos achados."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i], reverse=True)
    adjusted, running = [1.0] * m, 1.0
    for position, i in enumerate(order):
        rank = m - position
        running = min(running, p_values[i] * m / rank)
        adjusted[i] = min(1.0, running)
    return adjusted


def mean_ci(n: int, mean: float, variance: float) -> tuple[float, float] | None:
    if n < 2 or variance is None or not math.isfinite(variance):
        return None
    half = scipy_stats.t.ppf(0.975, n - 1) * math.sqrt(max(variance, 0.0) / n)
    return mean - half, mean + half


def wilson(events: float, n: float) -> tuple[float, float] | None:
    """Intervalo de Wilson para uma proporcao (0 a 1): funciona bem perto de 0% e 100%."""
    if not n:
        return None
    p = events / n
    denominator = 1 + Z95 ** 2 / n
    center = (p + Z95 ** 2 / (2 * n)) / denominator
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95 ** 2 / (4 * n * n)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def median_ci(values) -> tuple[float, float] | None:
    """Intervalo da mediana por estatisticas de ordem, sem supor distribuicao: posicoes n/2 +- 1,96 raiz(n)/2."""
    data = np.sort(np.asarray(values, dtype=float))
    n = len(data)
    if n < 10:
        return None
    half = Z95 * math.sqrt(n) / 2
    low, high = max(0, int(math.floor(n / 2 - half)) - 1), min(n - 1, int(math.ceil(n / 2 + half)))
    return float(data[low]), float(data[high])


def spearman_ci(rho: float, n: int) -> tuple[float, float] | None:
    """Fisher z com o erro de Bonett e Wright, proprio para Spearman."""
    if n < 10 or not math.isfinite(rho) or abs(rho) >= 1:
        return None
    se = math.sqrt((1 + rho * rho / 2) / (n - 3))
    z = math.atanh(rho)
    return math.tanh(z - Z95 * se), math.tanh(z + Z95 * se)


def eta_squared_p(eta: float, groups: int, n: int) -> float | None:
    """Valor-p do teste F que corresponde a uma variancia explicada (ANOVA de um fator)."""
    if groups < 2 or n <= groups or eta is None or not math.isfinite(eta):
        return None
    eta = min(max(eta, 0.0), 1 - 1e-12)
    f = (eta / (groups - 1)) / ((1 - eta) / (n - groups))
    return float(scipy_stats.f.sf(f, groups - 1, n - groups))


def binned_eta(x, y, bins: int = 10) -> tuple[float, int] | None:
    """Razao de correlacao (eta²) de y nas faixas de x: capta relacao nao linear, como uma curva em U."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) < 3 * bins:
        return None
    edges = np.unique(np.quantile(x, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return None
    labels = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2)
    total = ((y - y.mean()) ** 2).sum()
    if not total:
        return None
    between = sum(((labels == g).sum() * (y[labels == g].mean() - y.mean()) ** 2) for g in np.unique(labels))
    return float(between / total), int(len(np.unique(labels)))


def _mk_s(values: np.ndarray) -> tuple[float, float]:
    """Estatistica S de Mann-Kendall e sua variancia, com correcao de empates."""
    n = len(values)
    s = float(sum(np.sign(values[j] - values[i]) for i in range(n - 1) for j in range(i + 1, n)))
    _, counts = np.unique(values, return_counts=True)
    variance = (n * (n - 1) * (2 * n + 5) - sum(c * (c - 1) * (2 * c + 5) for c in counts)) / 18
    return s, float(variance)


def _z(s: float, variance: float) -> float:
    if variance <= 0:
        return 0.0
    return (s - 1) / math.sqrt(variance) if s > 0 else (s + 1) / math.sqrt(variance) if s < 0 else 0.0


def mann_kendall(values) -> dict:
    """Mann-Kendall com a correcao de Yue e Wang para meses vizinhos parecidos (autocorrelacao).

    Sem a correcao, uma serie que oscila devagar parece ter tendencia com mais certeza do que tem."""
    y = np.asarray(values, dtype=float)
    n = len(y)
    s, variance = _mk_s(y)
    slope = float(scipy_stats.theilslopes(y, np.arange(n))[0])
    residual = y - slope * np.arange(n)
    residual = residual - residual.mean()
    factor = 1.0
    denominator = float((residual ** 2).sum())
    if n >= 10 and denominator > 0:
        limit = 1.96 / math.sqrt(n)
        for lag in range(1, min(n // 3, 12) + 1):
            r = float((residual[:-lag] * residual[lag:]).sum() / denominator)
            if abs(r) > limit:
                factor += 2 * (1 - lag / n) * r
        factor = max(factor, 1.0)
    z = _z(s, variance * factor)
    tau = s / (n * (n - 1) / 2)
    return {"tau": float(tau), "p": float(2 * scipy_stats.norm.sf(abs(z))), "inclinacao": slope, "fator_autocorrelacao": float(factor)}


def seasonal_mann_kendall(values, months: list[int]) -> dict:
    """Mann-Kendall sazonal de Hirsch: compara cada mes so com o mesmo mes de outros anos.

    A inclinacao e a mediana das inclinacoes dentro de cada mes do ano, por mes da serie."""
    y = np.asarray(values, dtype=float)
    s_total, var_total, slopes = 0.0, 0.0, []
    for month in range(1, 13):
        positions = [i for i, m in enumerate(months) if m == month]
        if len(positions) < 2:
            continue
        part = y[positions]
        s, variance = _mk_s(part)
        s_total += s
        var_total += variance
        for a in range(len(positions) - 1):
            for b in range(a + 1, len(positions)):
                slopes.append((part[b] - part[a]) / (positions[b] - positions[a]))
    z = _z(s_total, var_total)
    counts = [sum(1 for m in months if m == month) for month in range(1, 13)]
    pairs = sum(c * (c - 1) / 2 for c in counts)
    return {"tau": float(s_total / pairs) if pairs else 0.0, "p": float(2 * scipy_stats.norm.sf(abs(z))),
            "inclinacao": float(np.median(slopes)) if slopes else 0.0}


def seasonal_strength(values, months: list[int]) -> tuple[float, float] | None:
    """Quanto o mes do ano explica da serie sem tendencia (eta²) e o valor-p do teste F.

    A tendencia sai pela media movel centrada de 12 meses (decomposicao classica). Series positivas
    usam logaritmo, porque a sazonalidade de totais costuma ser proporcional (dezembro com o dobro)."""
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < 24:
        return None
    work = np.log(y) if (y > 0).all() else y
    kernel = np.r_[0.5, np.ones(11), 0.5] / 12
    trend = np.convolve(work, kernel, mode="valid")
    detrended = work[6:6 + len(trend)] - trend
    labels = np.asarray(months[6:6 + len(trend)])
    groups = [detrended[labels == month] for month in range(1, 13) if (labels == month).sum() >= 1]
    if len(groups) < 12 or len(detrended) <= 12:
        return None
    total = ((detrended - detrended.mean()) ** 2).sum()
    if not total:
        return None
    between = sum(len(g) * (g.mean() - detrended.mean()) ** 2 for g in groups)
    eta = float(between / total)
    return eta, eta_squared_p(eta, len(groups), len(detrended)) or 1.0


def pettitt(values) -> dict | None:
    """Teste de Pettitt: o ponto em que a serie mais provavelmente mudou de patamar."""
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < 8:
        return None
    signs = np.sign(y[:, None] - y[None, :])
    u = np.array([signs[:t + 1, t + 1:].sum() for t in range(n - 1)])
    k = int(np.argmax(np.abs(u)))
    statistic = float(abs(u[k]))
    p_value = float(min(1.0, 2 * math.exp(-6 * statistic ** 2 / (n ** 3 + n ** 2))))
    before, after = float(np.median(y[:k + 1])), float(np.median(y[k + 1:]))
    return {"posicao": k + 1, "p": p_value, "antes": before, "depois": after}


def gini(values) -> float | None:
    data = np.sort(np.asarray([v for v in values if v is not None and v >= 0], dtype=float))
    n = len(data)
    if n < 2 or not data.sum():
        return None
    index = np.arange(1, n + 1)
    return float((2 * (index * data).sum()) / (n * data.sum()) - (n + 1) / n)


def dunn(groups: list[np.ndarray]) -> list[tuple[int, int, float]]:
    """Teste de Dunn par a par depois do Kruskal-Wallis, com valores-p ajustados por Holm."""
    data = np.concatenate(groups)
    ranks = scipy_stats.rankdata(data)
    n = len(data)
    _, ties = np.unique(data, return_counts=True)
    correction = (ties ** 3 - ties).sum() / (12 * (n - 1)) if n > 1 else 0.0
    means, sizes, start = [], [], 0
    for group in groups:
        means.append(ranks[start:start + len(group)].mean())
        sizes.append(len(group))
        start += len(group)
    pairs, raw = [], []
    for a in range(len(groups)):
        for b in range(a + 1, len(groups)):
            variance = (n * (n + 1) / 12 - correction) * (1 / sizes[a] + 1 / sizes[b])
            z = (means[a] - means[b]) / math.sqrt(variance) if variance > 0 else 0.0
            pairs.append((a, b))
            raw.append(float(2 * scipy_stats.norm.sf(abs(z))))
    adjusted = holm(raw)
    return [(a, b, p) for (a, b), p in zip(pairs, adjusted)]


def superiority(first, second) -> float | None:
    """Probabilidade de um registro do primeiro grupo superar um do segundo (A de Vargha-Delaney)."""
    a, b = np.asarray(first, dtype=float), np.asarray(second, dtype=float)
    if not len(a) or not len(b):
        return None
    u = scipy_stats.mannwhitneyu(a, b, alternative="two-sided").statistic
    return float(u / (len(a) * len(b)))


def two_proportions(events_a: float, n_a: float, events_b: float, n_b: float) -> float | None:
    """Valor-p do teste z de duas proporcoes."""
    if not n_a or not n_b:
        return None
    pooled = (events_a + events_b) / (n_a + n_b)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    if not se:
        return None
    z = (events_a / n_a - events_b / n_b) / se
    return float(2 * scipy_stats.norm.sf(abs(z)))


def welch(n_a: float, mean_a: float, var_a: float, n_b: float, mean_b: float, var_b: float) -> tuple[float, tuple[float, float]] | None:
    """Teste t de Welch a partir de resumos: valor-p e intervalo de 95% da diferenca (b - a)."""
    if n_a < 2 or n_b < 2:
        return None
    se2 = var_a / n_a + var_b / n_b
    if se2 <= 0:
        return None
    dof = se2 ** 2 / ((var_a / n_a) ** 2 / (n_a - 1) + (var_b / n_b) ** 2 / (n_b - 1))
    difference = mean_b - mean_a
    t = difference / math.sqrt(se2)
    half = scipy_stats.t.ppf(0.975, dof) * math.sqrt(se2)
    return float(2 * scipy_stats.t.sf(abs(t), dof)), (difference - half, difference + half)


def trend_reading(values, month_numbers: list[int]) -> dict:
    """Tendencia que respeita a sazonalidade e os meses vizinhos parecidos.

    Com 24 meses ou mais e sazonalidade confirmada, usa o Mann-Kendall sazonal (cada mes contra o mesmo mes
    de outros anos). Sem isso, usa o Mann-Kendall com a correcao de Yue e Wang para autocorrelacao."""
    seasonal = seasonal_strength(values, month_numbers) if len(values) >= 24 else None
    use_seasonal = bool(seasonal and seasonal[1] < 0.05 and seasonal[0] >= 0.2)
    trend = seasonal_mann_kendall(values, month_numbers) if use_seasonal else mann_kendall(values)
    trend["sazonal"] = use_seasonal
    trend["sazonalidade"] = seasonal
    return trend


def expected_months(values, month_numbers: list[int]) -> tuple[list[float], bool, tuple[float, float] | None]:
    """Esperado de cada mes: mediana movel de 7 meses mais o efeito do mes do ano, quando ha sazonalidade confirmada.

    O efeito do mes vem dos outros anos (o proprio mes fica de fora), para um pico nao se esconder na sua propria media."""
    import statistics

    values = [float(v) for v in values]
    trend = [statistics.median(values[max(0, i - 3):i + 4]) for i in range(len(values))]
    detrended = [value - level for value, level in zip(values, trend)]
    seasonal = seasonal_strength(values, month_numbers) if len(values) >= 24 else None
    adjust = bool(seasonal and seasonal[1] < 0.05 and seasonal[0] >= 0.2)
    effect = [0.0] * len(values)
    if adjust:
        for i, month in enumerate(month_numbers):
            others = [detrended[j] for j, other in enumerate(month_numbers) if other == month and j != i]
            effect[i] = statistics.median(others) if others else 0.0
    return [level + shift for level, shift in zip(trend, effect)], adjust, seasonal


def robust_scores(values, expected) -> list[float]:
    """z robusto de cada mes frente ao esperado. Com MAD zero, usa o desvio absoluto medio (Iglewicz e Hoaglin)."""
    import statistics

    residuals = [float(v) - float(e) for v, e in zip(values, expected)]
    center = statistics.median(residuals)
    mad = statistics.median(abs(item - center) for item in residuals)
    scale = mad / 0.6745 if mad else statistics.fmean(abs(item - center) for item in residuals) * 1.2533
    return [(item - center) / scale if scale else 0.0 for item in residuals]


def monthly_outliers(values, month_numbers: list[int]) -> tuple[list[float], list[float], bool, tuple[float, float] | None]:
    """z robusto e esperado de cada mes. Series positivas sao lidas em logaritmo: tendencia e sazonalidade
    costumam ser proporcionais (dezembro com o dobro, num negocio que cresce), e nao somas fixas."""
    values = [float(v) for v in values]
    positive = all(v > 0 for v in values)
    work = [math.log(v) for v in values] if positive else values
    expected, adjust, seasonal = expected_months(work, month_numbers)
    scores = robust_scores(work, expected)
    return scores, [math.exp(e) for e in expected] if positive else expected, adjust, seasonal


def seasonal_factors(values, month_numbers: list[int]) -> dict[int, float] | None:
    """Fator de cada mes do ano (1,0 e o mes tipico), so quando a sazonalidade e confirmada.

    Decomposicao classica multiplicativa: media movel centrada de 12 meses e media do log por mes do ano."""
    y = np.asarray(values, dtype=float)
    if len(y) < 24 or not (y > 0).all():
        return None
    found = seasonal_strength(y, month_numbers)
    if not found or found[1] >= 0.05 or found[0] < 0.2:
        return None
    work = np.log(y)
    kernel = np.r_[0.5, np.ones(11), 0.5] / 12
    trend = np.convolve(work, kernel, mode="valid")
    detrended = work[6:6 + len(trend)] - trend
    labels = np.asarray(month_numbers[6:6 + len(trend)])
    effect = {month: float(detrended[labels == month].mean()) for month in range(1, 13) if (labels == month).any()}
    if len(effect) < 12:
        return None
    center = float(np.mean(list(effect.values())))
    return {month: math.exp(value - center) for month, value in effect.items()}


def wls_fit(x: np.ndarray, y: np.ndarray, weights: np.ndarray | None = None, ridge_scale: float = 1e-6) -> np.ndarray:
    """Minimos quadrados (ponderados, se houver pesos) com uma penalidade minima para matrizes quase singulares.

    O intercepto (primeira coluna) nao e penalizado. Com ridge_scale=0, e o MQO/MQP exato."""
    wt = np.ones(len(y)) if weights is None else np.asarray(weights, dtype=float)
    ridge = ridge_scale * len(y) * np.eye(x.shape[1])
    ridge[0, 0] = 0
    return np.linalg.solve(x.T @ (x * wt[:, None]) + ridge, x.T @ (y * wt))


def hc3_covariance(x: np.ndarray, y: np.ndarray, beta: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    """Covariancia robusta HC3 (MacKinnon e White): nao supoe variancia constante dos erros.

    Com pesos, vale para o modelo transformado (linhas multiplicadas pela raiz do peso)."""
    root = np.ones(len(y)) if weights is None else np.sqrt(np.asarray(weights, dtype=float))
    xs = x * root[:, None]
    bread = np.linalg.pinv(xs.T @ xs)
    residual = (y - x @ beta) * root
    leverage = np.clip(np.einsum("ij,jk,ik->i", xs, bread, xs), 0, 0.999999)
    meat = (residual / (1 - leverage)) ** 2
    return bread @ (xs.T @ (xs * meat[:, None])) @ bread


def km_greenwood(steps: list[tuple[int, int, int]], entities: int) -> dict[int, tuple[float, float | None, float | None]]:
    """Kaplan-Meier por tempo: (sobrevivencia, limite inferior, limite superior) de 95%.

    `steps` traz (tempo, saidas, total que termina naquele tempo); censurados no mesmo tempo ainda contam
    como em risco. O intervalo usa Greenwood na escala log-log, que respeita os limites de 0 e 1."""
    at_risk, survival, variance, curve = entities, 1.0, 0.0, {}
    for time_point, gone, total in steps:
        if at_risk and gone:
            survival *= 1 - gone / at_risk
            variance += gone / (at_risk * (at_risk - gone)) if at_risk > gone else 0.0
        low = high = None
        if 0 < survival < 1 and variance:
            spread = math.sqrt(variance) / abs(math.log(survival))
            low, high = survival ** math.exp(Z95 * spread), survival ** math.exp(-Z95 * spread)
        curve[int(time_point)] = (survival, low, high)
        at_risk -= total
    return curve
