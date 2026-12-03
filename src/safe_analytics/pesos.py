"""Pesos amostrais: estimativas e testes que representam a populacao, e nao so a amostra.

Pesquisas como a PNAD e o Censo amostral trazem um peso por registro (quantas pessoas ou domicilios
cada linha representa). Sem o peso, medias e proporcoes descrevem a amostra, que costuma ter grupos
sobre ou sub-representados de proposito.

Metodo: media ponderada (estimador de razao) com variancia por linearizacao de Taylor, supondo
selecao com reposicao e sem estratos ou conglomerados informados. Isso costuma subestimar um pouco
o erro de desenhos com conglomerados; o aviso acompanha cada resposta. O tamanho efetivo de Kish
(soma dos pesos ao quadrado sobre a soma dos quadrados) entra nos graus de liberdade.

As somas guardadas por grupo permitem subtrair um grupo do total (um grupo contra o resto) sem reler a base.
"""

from __future__ import annotations

import math

# Tipos de pergunta em que os pesos entram no calculo. Os demais avisam que descrevem a amostra.
WEIGHTED_TESTS = {"comparar", "ab", "segmentos", "modelo"}
WEIGHTED_ESTIMATES = {"evolucao", "variacao", "concentracao", "atipicos", "previsao"}
SUPPORTED = WEIGHTED_TESTS | WEIGHTED_ESTIMATES
DESIGN_NOTE = ("Com pesos amostrais: estimativas ponderadas e erro por linearização, supondo seleção com reposição e sem estratos ou "
               "conglomerados informados. Em pesquisas com conglomerados, o erro real costuma ser um pouco maior.")


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def weight_sql(column: str) -> str:
    """Peso nulo, zero ou negativo nao conta (o registro sai da estimativa)."""
    return f"(CASE WHEN {_q(column)}::DOUBLE > 0 THEN {_q(column)}::DOUBLE ELSE NULL END)"


def sums_sql(value: str, weight: str | None) -> str:
    """Somas que bastam para media, erro e tamanho efetivo: n, Sw, Swy, Sw2, Sw2y, Sw2y2.

    Sem peso, w = 1 e as formulas viram as de sempre (media simples e variancia da media s²/n)."""
    y = f"({value})::DOUBLE"
    w = weight or "1.0"
    valid = f"{y} IS NOT NULL AND isfinite({y})" + (f" AND {weight} IS NOT NULL" if weight else "")
    return (f"count(*) FILTER ({valid}), sum({w}) FILTER ({valid}), sum({w} * {y}) FILTER ({valid}), sum({w} * {w}) FILTER ({valid}), "
            f"sum({w} * {w} * {y}) FILTER ({valid}), sum({w} * {w} * {y} * {y}) FILTER ({valid})")


def subtract(total: tuple, part: tuple) -> tuple:
    return tuple((a or 0) - (b or 0) for a, b in zip(total, part))


def estimate(sums: tuple) -> dict | None:
    """Media ponderada, variancia da media (linearizacao), tamanho efetivo de Kish e n."""
    n, sw, swy, sw2, sw2y, sw2y2 = (float(item or 0) for item in sums)
    if n < 2 or sw <= 0:
        return None
    mean = swy / sw
    residual = max(sw2y2 - 2 * mean * sw2y + mean * mean * sw2, 0.0)
    variance = n / (n - 1) * residual / (sw * sw)
    effective = sw * sw / sw2 if sw2 > 0 else n
    return {"n": int(n), "media": mean, "var_media": variance, "n_efetivo": effective, "soma_pesos": sw}


def as_welch(item: dict) -> tuple[float, float, float]:
    """(n, media, variancia) para o teste de Welch, que divide a variancia por n: assim var/n = var_media."""
    n = max(item["n_efetivo"], 2.0)
    return n, item["media"], item["var_media"] * n


def interval(item: dict, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if item is None or not math.isfinite(item["var_media"]):
        return None
    half = z * math.sqrt(item["var_media"])
    return item["media"] - half, item["media"] + half


def wald_equal(items: list[dict]) -> float | None:
    """Teste de Wald de igualdade das medias de grupos independentes (qui-quadrado com k-1 graus)."""
    from scipy import stats

    usable = [item for item in items if item and item["var_media"] > 0]
    if len(usable) < 2:
        return None
    inverse = [1 / item["var_media"] for item in usable]
    pooled = sum(item["media"] * w for item, w in zip(usable, inverse)) / sum(inverse)
    statistic = sum((item["media"] - pooled) ** 2 * w for item, w in zip(usable, inverse))
    return float(stats.chi2.sf(statistic, len(usable) - 1))
