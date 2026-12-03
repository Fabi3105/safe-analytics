"""Teste A/B e tamanho de amostra, sem IA e com formulas classicas.

- tamanho de amostra: duas proporcoes (Fleiss, sem correcao de continuidade) e duas medias
  (aproximacao normal refinada pela t de Student), com a menor diferenca detectavel para um n dado;
- teste A/B: cada variante contra o controle. Taxas pela diferenca com intervalo de Newcombe
  (hibrido de Wilson) e teste z; medias por Welch. Varias variantes usam correcao de Holm.
  Confere a divisao entre os grupos (sample ratio mismatch) antes de ler o resultado.

Este modulo e carregado por perguntas.py, que registra o HANDLER.
"""

from __future__ import annotations

import hashlib
import json
import math
import re

from scipy import stats as scipy_stats

from . import estatistica as est
from . import pesos
from .connectors import VIEW_NAME
from .perguntas import _follow, _lit, _measure, _num, _p, _q, _result, _row_value, _value, _where, heavy_tail, measure_label, spec_not_null

CONTROL_WORDS = re.compile(r"^(a|controle|control|original|atual|antigo|baseline|padrao|padrão|grupo a|versao a|versão a|sem)$", re.IGNORECASE)
MAX_VARIANTS = 6
SRM_ALPHA = 0.001
LIMITS = {"alfa": (0.001, 0.2), "poder": (0.5, 0.99), "proporcao": (0.0001, 0.9999)}


def _z(p: float) -> float:
    return float(scipy_stats.norm.ppf(p))


def n_proportions(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8, ratio: float = 1.0) -> int:
    """Registros no grupo de controle para detectar p1 contra p2 (teste bilateral). O outro grupo tem ratio vezes isso."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("Informe taxas entre 0% e 100%, diferentes entre si.")
    pooled = (p1 + ratio * p2) / (1 + ratio)
    a = _z(1 - alpha / 2) * math.sqrt(pooled * (1 - pooled) * (1 + 1 / ratio))
    b = _z(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / ratio)
    return math.ceil((a + b) ** 2 / (p1 - p2) ** 2)


def n_means(difference: float, sd: float, alpha: float = 0.05, power: float = 0.8, ratio: float = 1.0) -> int:
    """Registros no grupo de controle para detectar uma diferenca de medias. Refina a normal com a t de Student."""
    if difference == 0 or sd <= 0:
        raise ValueError("Informe uma diferença diferente de zero e um desvio-padrão positivo.")
    effect = abs(difference) / sd
    n = (1 + 1 / ratio) * (_z(1 - alpha / 2) + _z(power)) ** 2 / effect ** 2
    for _ in range(20):
        dof = max(n * (1 + ratio) - 2, 1)
        updated = (1 + 1 / ratio) * (scipy_stats.t.ppf(1 - alpha / 2, dof) + scipy_stats.t.ppf(power, dof)) ** 2 / effect ** 2
        if abs(updated - n) < 1e-6:
            break
        n = updated
    return math.ceil(n)


def mde_proportion(p1: float, n: float, alpha: float = 0.05, power: float = 0.8, ratio: float = 1.0) -> float | None:
    """Menor aumento de taxa (em pontos, 0 a 1) que um teste com n no controle detectaria."""
    if n < 2 or not 0 < p1 < 1:
        return None
    low, high = 1e-7, 1 - p1 - 1e-7
    if high <= low or n_proportions(p1, p1 + high, alpha, power, ratio) > n:
        return None
    for _ in range(60):
        middle = (low + high) / 2
        if n_proportions(p1, p1 + middle, alpha, power, ratio) > n:
            low = middle
        else:
            high = middle
    return high


def mde_mean(sd: float, n: float, alpha: float = 0.05, power: float = 0.8, ratio: float = 1.0) -> float | None:
    if n < 2 or sd <= 0:
        return None
    return sd * math.sqrt((1 + 1 / ratio) / n) * (_z(1 - alpha / 2) + _z(power))


def newcombe(k1: float, n1: float, k2: float, n2: float) -> tuple[float, float] | None:
    """Intervalo de 95% da diferenca p2 - p1 pelo hibrido de Wilson (Newcombe, metodo 10)."""
    first, second = est.wilson(k1, n1), est.wilson(k2, n2)
    if not first or not second:
        return None
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = first
    l2, u2 = second
    difference = p2 - p1
    low = difference - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    high = difference + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return low, high


def calculator(params: dict) -> dict:
    """Calculadora de tamanho de amostra para a tela. Entradas em percentuais, como o analista pensa."""
    kind = params.get("tipo")
    try:
        alpha = float(params.get("alfa", 5)) / 100
        power = float(params.get("poder", 80)) / 100
        ratio = float(params.get("proporcao_grupos", 1) or 1)
    except (TypeError, ValueError) as error:
        raise ValueError("Preencha os campos com números.") from error
    if not LIMITS["alfa"][0] <= alpha <= LIMITS["alfa"][1] or not LIMITS["poder"][0] <= power <= LIMITS["poder"][1] or not 0.1 <= ratio <= 10:
        raise ValueError("Use significância de 0,1% a 20%, poder de 50% a 99% e proporção entre grupos de 0,1 a 10.")
    try:
        if kind == "taxa":
            base = float(params["base"]) / 100
            target = base + float(params["efeito"]) / 100
            control = n_proportions(base, target, alpha, power, ratio)
            text = (f"Para detectar uma taxa de {_num(100 * target, 2)}% contra {_num(100 * base, 2)}% (diferença de {_num(float(params['efeito']), 2)} pontos), "
                    f"com {_num(100 * alpha, 1)}% de significância e {_num(100 * power, 0)}% de poder")
        elif kind == "media":
            difference, sd = float(params["efeito"]), float(params["desvio"])
            control = n_means(difference, sd, alpha, power, ratio)
            text = (f"Para detectar uma diferença de {_num(difference, 2)} na média, com desvio-padrão de {_num(sd, 2)} "
                    f"({_num(abs(difference) / sd, 2)} desvio), {_num(100 * alpha, 1)}% de significância e {_num(100 * power, 0)}% de poder")
        else:
            raise ValueError("Escolha taxa ou média.")
    except (KeyError, TypeError) as error:
        raise ValueError("Preencha os campos com números.") from error
    other = math.ceil(control * ratio)
    return {"controle": control, "variante": other, "total": control + other,
            "texto": f"{text}, são necessários {_num(control, 0)} registros no controle e {_num(other, 0)} na variante ({_num(control + other, 0)} no total).",
            "cuidados": ["Defina o tamanho antes de começar e leia o resultado só no fim: olhar todo dia e parar quando der \"significativo\" aumenta muito o falso positivo.",
                         "Com mais de uma variante, divida a significância pelo número de comparações (correção de Bonferroni) ou use a resposta do teste A/B, que aplica Holm."]}


def _pick_control(names: list[str], chosen: str | None) -> str:
    if chosen and chosen in names:
        return chosen
    found = [name for name in names if CONTROL_WORDS.match(name.strip())]
    return found[0] if found else sorted(names)[0]


def _ab(con, spec, columns, context, labels, roles) -> dict:
    """Cada variante contra o controle, com conferencia da divisao dos grupos."""
    function = spec["medida"]["funcao"]
    if function not in {"taxa", "media"}:
        raise ValueError("No teste A/B, meça uma taxa (conversão) ou uma média (valor por registro).")
    g = _q(spec["grupo"])
    w = _where(spec, context, columns, (f"{g} IS NOT NULL", spec_not_null(spec)))
    value = _row_value(spec, columns)
    weight = pesos.weight_sql(spec["peso"]) if spec.get("peso") else None
    rows = con.execute(f"SELECT {g}::VARCHAR, count(*), {pesos.sums_sql(value, weight)} FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 2 DESC").fetchall()
    if len(rows) > MAX_VARIANTS:
        raise ValueError(f"O teste A/B aceita até {MAX_VARIANTS} grupos. Escolha a coluna que identifica a variante (A, B...) ou filtre os grupos.")
    groups = {row[0]: {"registros": row[1], **(pesos.estimate(row[2:]) or {})} for row in rows if row[1] >= 2}
    if len(groups) < 2:
        raise ValueError("São necessários ao menos dois grupos (controle e variante) com registros.")
    names = list(groups)
    control = _pick_control(names, spec.get("controle"))
    variants = [name for name in names if name != control]
    label = measure_label(spec, labels)
    rate = function == "taxa"
    unit = (lambda v: f"{_num(v, 2)}%") if rate else (lambda v: _value(v, spec))
    points = (lambda v: f"{'+' if v >= 0 else ''}{_num(v, 2)} pontos") if rate else (lambda v: f"{'+' if v >= 0 else ''}{_value(v, spec)}")
    base = groups[control]
    # Divisao esperada: partes iguais. Uma divisao muito diferente indica falha no sorteio ou no registro.
    counts = [groups[name]["registros"] for name in names]
    srm = float(scipy_stats.chisquare(counts).pvalue) if len(counts) >= 2 else None
    results, raw = [], []
    for name in variants:
        item = groups[name]
        if rate and not weight:
            k1, n1 = base["media"] * base["n"] / 100, base["n"]
            k2, n2 = item["media"] * item["n"] / 100, item["n"]
            p_value = est.two_proportions(k1, n1, k2, n2)
            ci = newcombe(k1, n1, k2, n2)
            ci = (100 * ci[0], 100 * ci[1]) if ci else None
        else:
            test = est.welch(*pesos.as_welch(base), *pesos.as_welch(item))
            p_value, ci = (test[0], test[1]) if test else (None, None)
        difference = item["media"] - base["media"]
        relative = 100 * difference / base["media"] if base["media"] else None
        results.append({"nome": name, "diferenca": difference, "relativa": relative, "ic": ci, "p": p_value, "item": item})
        raw.append(p_value if p_value is not None else 1.0)
    adjusted = est.holm(raw) if len(raw) > 1 else raw
    for result, p_value in zip(results, adjusted):
        result["p_ajustado"] = p_value
    best = max(results, key=lambda item: item["diferenca"])
    confirmed = [item for item in results if item["p_ajustado"] < 0.05]
    lead = best if best in confirmed else min(results, key=lambda item: item["p_ajustado"])
    relative_text = f" ({'+' if (lead['relativa'] or 0) >= 0 else ''}{_num(lead['relativa'], 1)}%)" if lead["relativa"] is not None else ""
    interval_text = f", intervalo de 95% de {points(lead['ic'][0])} a {points(lead['ic'][1])}" if lead["ic"] else ""
    if srm is not None and srm < SRM_ALPHA:
        answer = (f"Atenção antes de ler o resultado: a divisão entre os grupos não é a esperada (valor-p {_p(srm)}). "
                  f"Isso costuma indicar falha no sorteio ou registros perdidos em um dos grupos, e o resultado pode estar enviesado. "
                  f"{lead['nome']} contra {control}: {points(lead['diferenca'])} em {label}{relative_text}.")
    elif lead in confirmed:
        answer = (f"{lead['nome']} {'supera' if lead['diferenca'] > 0 else 'fica abaixo de'} {control} em {label}: {unit(lead['item']['media'])} contra {unit(base['media'])}, "
                  f"{points(lead['diferenca'])}{relative_text}{interval_text}. A diferença é estatisticamente confirmada.")
    else:
        answer = (f"Nenhuma variante tem diferença confirmada em relação a {control}. A maior distância é de {lead['nome']}: {points(lead['diferenca'])}{relative_text}"
                  f"{interval_text}. O intervalo inclui o zero: pode não haver efeito.")
    details = [f"{name}: {unit(groups[name]['media'])} em {_num(groups[name]['registros'], 0)} registros{' (controle)' if name == control else ''}." for name in names]
    for item in results:
        interval = f", intervalo de {points(item['ic'][0])} a {points(item['ic'][1])}" if item["ic"] else ""
        adjusted_note = " (ajustado por Holm)" if len(results) > 1 else ""
        details.append(f"{item['nome']} contra {control}: {points(item['diferenca'])}, valor-p {_p(item['p_ajustado'])}{adjusted_note}{interval}.")
    # Poder: menor diferenca que este tamanho de amostra detectaria com 80% de poder.
    n_control = base["n_efetivo"] if weight else base["n"]
    ratio = (lead["item"]["n_efetivo"] if weight else lead["item"]["n"]) / n_control if n_control else 1
    if rate:
        mde = mde_proportion(min(max(base["media"] / 100, 1e-4), 1 - 1e-4), n_control, ratio=max(ratio, 0.1))
        mde_text = f"{_num(100 * mde, 2)} pontos" if mde else None
        needed = (n_proportions(base["media"] / 100, (base["media"] + lead["diferenca"]) / 100) if 0 < base["media"] < 100 and 0 < base["media"] + lead["diferenca"] < 100 and lead["diferenca"] else None)
    else:
        sd = math.sqrt(base["var_media"] * base["n"]) if base["var_media"] else None
        mde = mde_mean(sd, n_control, ratio=max(ratio, 0.1)) if sd else None
        mde_text = _value(mde, spec) if mde else None
        needed = n_means(lead["diferenca"], sd) if sd and lead["diferenca"] else None
    if mde_text:
        details.append(f"Com este tamanho de amostra, o teste detectaria com 80% de poder uma diferença a partir de {mde_text}.")
    if lead not in confirmed and needed:
        details.append(f"Para confirmar uma diferença do tamanho da observada seriam necessários cerca de {_num(needed, 0)} registros por grupo.")
    caveats = ["Vale como teste A/B só se cada registro foi sorteado para um grupo. Sem sorteio, a diferença pode vir de quem entrou em cada grupo.",
               "Leia o resultado no fim do período planejado: parar quando a diferença \"aparece\" aumenta o falso positivo."]
    if srm is not None and srm < SRM_ALPHA:
        caveats.insert(0, f"Divisão entre grupos fora do esperado (qui-quadrado contra partes iguais, valor-p {_p(srm)}). Se a divisão planejada não era igual, desconsidere este aviso.")
    if len(results) > 1:
        caveats.append(f"{len(results)} variantes comparadas com o controle: valores-p ajustados por Holm.")
    tail = heavy_tail(con, spec["medida"]["coluna"], w) if function == "media" else None
    if tail:
        caveats.append(f"A medida tem valores extremos (o 1% maior soma {_num(tail[2], 1)}% do total): poucos registros podem decidir o teste. Confira também a mediana.")
    measure = _measure(spec, columns)[0]
    sql = f"SELECT {g}::VARCHAR AS categoria, {measure} AS valor, count(*) AS registros FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 1"
    panel = {"titulo": f"{label.capitalize()} por {labels.get(spec['grupo'], spec['grupo'])}", "tipo": "barra", "sql": sql}
    if rate:
        panel["visual"] = {"sufixo": "%"}
    evidence = {"teste": ("Diferença de proporções (teste z, intervalo de Newcombe)" if rate and not weight else "Teste t de Welch" + (" com pesos amostrais" if weight else ""))
                + "; divisão dos grupos pelo qui-quadrado" + ("; correção de Holm" if len(results) > 1 else ""),
                "valor_p": float(lead["p_ajustado"]), "efeito": lead["relativa"], "efeito_nome": "variação relativa (%)", "leitura": None,
                "n": sum(groups[name]["registros"] for name in names), "controle": control, "divisao_p": srm}
    follow = []
    date = next((name for name, column in columns.items() if column["classe"] == "temporal" and column["tipo"].startswith(("DATE", "TIMESTAMP"))), None)
    if date:
        follow.append(_follow(f"Como {label} evoluiu em cada grupo?", spec, tipo="evolucao", data=date, filtros=[*spec["filtros"], {"coluna": spec["grupo"], "op": "=", "valor": lead["nome"]}]))
    follow.append(_follow("Comparar todos os grupos", spec, tipo="comparar"))
    output = _result(spec, labels, answer, details, evidence, caveats, panel, follow)
    return output


HANDLERS = {"ab": _ab}
