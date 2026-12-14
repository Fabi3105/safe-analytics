"""Ranqueia os pontos mais relevantes da base para o analista escolher o foco.

Tudo e calculado por regras estatisticas fixas e reproduziveis, sem IA. A pontuacao
usa tamanho de efeito, e nao valor-p, porque em bases grandes quase tudo e "significativo".
"""

from __future__ import annotations

import hashlib
import calendar
import math
import re
import statistics

from scipy import stats as scipy_stats

from . import estatistica as est
from . import formato
from .analysis import is_additive, is_summable
from .cleaning import DERIVED_VALUE
from .connectors import VIEW_NAME, Source
from .negocio import complete_period, period_filter

MAX_ITEMS = 12
MAX_PER_KIND = 3
REDUNDANT = 0.95  # correlacao a partir da qual duas colunas repetem a mesma informacao
MIN_GROUP = 30
MAX_NULLS = 0.5
MIN_ATYPICAL = 0.25
TIME_PART = re.compile(r"(^|_)(ano|mes|dia|trimestre|semestre|semana|year|month|day|quarter|week)($|_)", re.IGNORECASE)
# Colunas tecnicas: numeram linhas ou contam registros agregados pelo modelo.
SEQUENCE = re.compile(r"(^|_)(seq|sequencial|sequential|sequencia|sequence)($|_)|_qtd_registros$", re.IGNORECASE)
STATUS = re.compile(r"(^|_)(status|situacao)($|_)", re.IGNORECASE)
RECENT_MONTHS = 8
KINDS = {
    "concentracao": "Concentração",
    "diferenca": "Diferença entre grupos",
    "tendencia": "Tendência",
    "atipico": "Período atípico",
    "correlacao": "Relação entre medidas",
    "extremos": "Valores extremos",
    "cuidado": "Cuidado com os dados",
}


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _num(value: float, digits: int = 0) -> str:
    return formato.numero(value, digits)


def _pct(value: float) -> str:
    """O valor chega como FRACAO aqui, entao a multiplicacao por cem fica na chamada."""
    return formato.percentual(value * 100, 1)


def _item(kind: str, columns: list[str], title: str, why: str, score: float, panels: list[dict]) -> dict:
    key = hashlib.sha256(f"{kind}|{'|'.join(columns)}".encode("utf-8")).hexdigest()[:12]
    built = [{"id": f"f_{key}_{index}", **panel} for index, panel in enumerate(panels)]
    return {
        "id": key, "tipo": kind, "tipo_nome": KINDS[kind], "colunas": columns, "titulo": title,
        "por_que": why, "relevancia": round(max(0.0, min(100.0, score))), "paineis": built,
    }


def _columns(profile: dict) -> tuple[list[dict], list[dict], list[dict]]:
    columns = profile["detalhe_colunas"]
    # Colunas majoritariamente vazias entram so como alerta: um padrao nelas nao representa a base.
    metrics = sorted((c for c in columns if c["classe"] == "metrica" and c["distintos"] > 1 and c["taxa_nulos"] <= MAX_NULLS and not SEQUENCE.search(c["nome"])), key=lambda c: c["taxa_nulos"])[:5]
    # Situacao do registro quase sempre concentra em "concluido" e nao orienta uma decisao.
    dims = sorted((c for c in columns if c["classe"] == "dimensao" and 2 <= c["distintos"] <= 200 and c["taxa_nulos"] <= MAX_NULLS and not TIME_PART.search(c["nome"]) and not STATUS.search(c["nome"])),
                  key=lambda c: (c["taxa_nulos"], c["distintos"]))[:6]
    times = [c for c in columns if c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["distintos"] > 1][:2]
    return metrics, dims, times


def _concentration(con, dim: dict, metric: dict | None) -> dict | None:
    d = _q(dim["nome"])
    additive = metric is not None and (metric["estatisticas"].get("min") or 0) >= 0 and metric.get("somavel", is_additive(metric["nome"]))
    measure = f"sum({_q(metric['nome'])})" if additive else "count(*)"
    label = metric["nome"] if additive else "registros"
    rows = con.execute(f"SELECT {d}::VARCHAR, {measure}::DOUBLE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 HAVING {measure} > 0 ORDER BY 2 DESC").fetchall()
    if len(rows) < 3:
        return None
    total = sum(row[1] for row in rows)
    count = math.ceil(len(rows) * 0.2)
    top_share = sum(row[1] for row in rows[:count]) / total
    first_share = rows[0][1] / total
    baseline = count / len(rows)
    if top_share < 0.5 and first_share < 0.3:
        return None
    score = 100 * (top_share - baseline) / (1 - baseline)
    why = f"{rows[0][0]} responde por {_pct(first_share)} de {label}, entre {len(rows)} grupos de {dim['nome']}."
    if count > 1:
        why += f" Os {count} maiores somam {_pct(top_share)}."
    # A participacao e calculada sobre todos os grupos, antes de limitar aos 15 maiores.
    sql = (f"WITH g AS (SELECT {d}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1) "
           "SELECT categoria, valor, round(100.0 * valor / nullif(sum(valor) OVER (), 0), 1) AS percentual FROM g ORDER BY valor DESC LIMIT 15")
    return _item("concentracao", [dim["nome"], label], f"Concentração de {label} em {dim['nome']}", why, score,
                 [{"titulo": f"Concentração de {label} por {dim['nome']} (% do total)", "tipo": "barra", "sql": sql, "visual": {"y": "percentual", "rotulos": True}}])


def _group_difference(con, dim: dict, metric: dict, large: bool = False) -> dict | None:
    """Compara medianas e limita a variancia entre p1 e p99 para extremos nao esconderem o efeito."""
    d, v = _q(dim["nome"]), _q(metric["nome"])
    median = "approx_quantile({}, 0.5)" if large else "median({})"
    base = f"SELECT {d}::VARCHAR AS g, {v}::DOUBLE AS v FROM {VIEW_NAME} WHERE {d} IS NOT NULL AND {v} IS NOT NULL AND isfinite({v}::DOUBLE)"
    row = con.execute(f"""
        WITH b AS ({base}),
        q AS (SELECT approx_quantile(v, 0.01) lo, approx_quantile(v, 0.99) hi FROM b),
        c AS (SELECT g, v, least(greatest(v, lo), hi) w FROM b, q),
        k AS (SELECT g FROM c GROUP BY 1 HAVING count(*) >= {MIN_GROUP}),
        f AS (SELECT c.* FROM c JOIN k USING (g)),
        s AS (SELECT g, count(*) n, avg(w) m, {median.format('v')} med, min(v) = max(v) fixo FROM f GROUP BY 1),
        t AS (SELECT avg(w) gm, var_pop(w) tv, count(*) tn FROM f)
        SELECT sum(n * (m - gm) * (m - gm)) / nullif(any_value(tn) * any_value(tv), 0), count(*),
               arg_max(g, med), max(med), arg_min(g, med), min(med),
               arg_max(g, m), max(m), arg_min(g, m), min(m),
               bool_or(fixo) FILTER (WHERE med = (SELECT max(med) FROM s) OR med = (SELECT min(med) FROM s))
        FROM s, t""").fetchone()
    if row[0] is None or row[1] < 2 or row[0] < 0.01:
        return None
    if row[10]:
        # Um grupo extremo com valor unico e regra do negocio, nao descoberta: debito sempre tem 1 parcela.
        return None
    eta, _groups, high, high_value, low, low_value = row[:6]
    word, function = "mediana", median.format(v)
    if high_value == low_value:
        # Medianas iguais (comum em notas de 1 a 5) nao mostram a diferenca: usa a media.
        high, high_value, low, low_value = row[6:]
        word, function = "média", f"avg({v})"
    ratio = f" ({_num(high_value / low_value, 1)} vezes)" if low_value > 0 and high_value / low_value >= 1.1 else ""
    why = f"A {word} em {high} é {_num(high_value, 2)}, contra {_num(low_value, 2)} em {low}{ratio}. {dim['nome']} explica {_pct(eta)} da variação."
    verb = "muda bastante" if eta >= 0.06 else "varia pouco"
    sql = (f"SELECT {d}::VARCHAR AS categoria, {function} AS {word.replace('é', 'e')} FROM {VIEW_NAME} WHERE {d} IS NOT NULL AND {v} IS NOT NULL "
           f"GROUP BY 1 HAVING count(*) >= {MIN_GROUP} ORDER BY 2 DESC LIMIT 15")
    return _item("diferenca", [dim["nome"], metric["nome"]], f"{metric['nome']} {verb} entre {dim['nome']}", why, 90 * min(1, eta / 0.14) + 10,
                 [{"titulo": f"{word.capitalize()} de {metric['nome']} por {dim['nome']}", "tipo": "barra", "sql": sql}])


def _monthly(con, time_col: dict, metric: dict | None) -> tuple[list[tuple[str, float]], str, str]:
    t = _q(time_col["nome"])
    if metric is None:
        measure, label = "count(*)", "registros"
    elif metric.get("somavel", is_additive(metric["nome"])):
        measure, label = f"sum({_q(metric['nome'])})", metric["nome"]
    else:
        measure, label = f"avg({_q(metric['nome'])})", f"média de {metric['nome']}"
    # Meses de ponta com volume residual ou cobertura parcial criariam tendencias e quedas falsas.
    period = complete_period(con, time_col["nome"])
    window = period_filter(time_col["nome"], period) if period and period["meses_excluidos"] else f"{t} IS NOT NULL"
    sql = f"SELECT strftime(date_trunc('month', {t}), '%Y-%m') AS periodo, {measure} AS total FROM {VIEW_NAME} WHERE {window} GROUP BY 1 ORDER BY 1"
    rows = [(row[0], float(row[1])) for row in con.execute(sql).fetchall() if row[1] is not None]
    return rows, label, sql


def _typical_months(rows: list[tuple[str, float]]) -> list[tuple[int, str, float]]:
    """Remove meses atipicos para um pico isolado nao esconder nem criar uma tendencia."""
    values = [row[1] for row in rows]
    median = statistics.median(values)
    mad = statistics.median(abs(value - median) for value in values)
    return [(index, month, value) for index, (month, value) in enumerate(rows)
            if mad == 0 or abs(0.6745 * (value - median) / mad) <= 3.5]


def _trend(rows: list[tuple[str, float]], label: str, sql: str, time_name: str) -> dict | None:
    if len(rows) < 6:
        return None
    typical = _typical_months(rows)
    if len(typical) < 6:
        return None
    rows = [(month, value) for _index, month, value in typical]
    values = [row[1] for row in rows]
    third = max(2, len(values) // 3)
    first, last = statistics.fmean(values[:third]), statistics.fmean(values[-third:])
    if first <= 0:
        return None
    change = last / first - 1
    x = [index for index, _month, _value in typical]
    if statistics.pstdev(values) == 0:
        return None
    fit = statistics.correlation(x, values) ** 2
    if abs(change) < 0.1 or fit < 0.3:
        return None
    # A tendencia precisa ser confirmada por um teste que respeita sazonalidade e meses vizinhos parecidos.
    reading = est.trend_reading(values, [int(month[5:7]) for month, _value in rows])
    if reading["p"] >= 0.05 or reading["inclinacao"] * change <= 0:
        return None
    direction = "alta" if change > 0 else "queda"
    method = "Mann-Kendall sazonal" if reading["sazonal"] else "Mann-Kendall"
    why = (f"{label} está em {direction}: o último terço do período ({rows[-third][0]} a {rows[-1][0]}) ficou {_pct(abs(change))} "
           f"{'acima' if change > 0 else 'abaixo'} do primeiro. A tendência explica {_pct(fit)} da variação mensal e é confirmada pelo teste de {method}.")
    subject = "O volume de registros" if label == "registros" else label
    title = f"{subject} em {direction} ao longo do tempo"
    recent = values[-RECENT_MONTHS:]
    if len(values) >= 12 and statistics.median(recent) > 0:
        # Uma alta antiga nao pode esconder que a serie parou de crescer nos ultimos meses.
        slope = scipy_stats.theilslopes(recent, range(len(recent)))[0] / statistics.median(recent)
        moved = f"{subject} {'subiu' if change > 0 else 'caiu'} {_pct(abs(change))} entre o primeiro e o último terço do período"
        window = f"últimos {len(recent)} meses ({rows[-len(recent)][0]} a {rows[-1][0]})"
        if scipy_stats.kendalltau(range(len(recent)), recent).pvalue >= 0.1 or abs(slope) < 0.01:
            title = f"{subject} estabilizou depois de {'subir' if change > 0 else 'cair'}"
            why = f"{moved}, mas não há tendência clara nos {window}."
        elif slope * change < 0:
            title = f"{subject} mudou de direção e agora está em {'queda' if slope < 0 else 'alta'}"
            why = f"{moved}, mas nos {window} a variação típica foi de {_num(slope * 100, 1)}% ao mês."
    return _item("tendencia", [time_name, label], title, why, min(100, abs(change) * 120) * (0.5 + fit / 2),
                 [{"titulo": f"Evolução mensal de {label}", "tipo": "linha", "sql": sql}])


def value_gap(value: float, reference: float) -> float:
    return value / reference - 1


def _atypical(rows: list[tuple[str, float]], label: str, sql: str, time_name: str) -> dict | None:
    if len(rows) < 12:
        return None
    # Totais sao comparados por dia para fevereiro nao parecer uma queda. O esperado de cada mes segue a tendencia
    # (mediana movel) e a epoca do ano, quando a sazonalidade e confirmada: crescimento e dezembro forte nao sao atipicos.
    per_day = not label.startswith("média de")
    values = [value / calendar.monthrange(int(month[:4]), int(month[5:7]))[1] if per_day else value for month, value in rows]
    scores, expected, adjust, _seasonal = est.monthly_outliers(values, [int(month[5:7]) for month, _value in rows])
    scored = sorted(((z, rows[i][0], values[i], expected[i]) for i, z in enumerate(scores) if expected[i] > 0),
                    key=lambda item: abs(value_gap(item[2], item[3])), reverse=True)
    flagged = [item for item in scored if abs(item[0]) > 3.5 and abs(value_gap(item[2], item[3])) >= MIN_ATYPICAL]
    if not flagged:
        return None
    z, month, value, guess = flagged[0]
    gap = abs(value_gap(value, guess))
    basis = "do esperado para a época do ano e a vizinhança" if adjust else "do esperado para a vizinhança"
    why = (f"{month} ficou {_pct(gap)} {'acima' if z > 0 else 'abaixo'} {basis}{', por dia' if per_day else ''}, em {label}. "
           f"{len(flagged)} de {len(rows)} meses fogem do padrão. Pode ser um evento real ou erro de carga.")
    item = _item("atipico", [time_name, label, "atipico"], f"Mês atípico em {label}: {month}", why, 30 + min(gap, 1) * 70,
                 [{"titulo": f"Meses atípicos de {label}", "tipo": "linha", "sql": sql}])
    item["periodo"] = month
    return item


def _correlations(con, metrics: list[dict]) -> list[dict]:
    found = []
    # O valor calculado e o produto de duas outras medidas: a relacao com elas e construida, nao descoberta.
    metrics = [metric for metric in metrics if metric["nome"] != DERIVED_VALUE]
    for index, left in enumerate(metrics):
        for right in metrics[index + 1:]:
            a, b = _q(left["nome"]), _q(right["nome"])
            pearson, total = con.execute(f"SELECT corr({a}::DOUBLE, {b}::DOUBLE), count(*) FROM {VIEW_NAME} WHERE {a} IS NOT NULL AND {b} IS NOT NULL").fetchone()
            # Acima de 0,95 uma coluna praticamente contem a outra (valor pago e preco): nao e descoberta.
            if pearson is None or not math.isfinite(pearson) or abs(pearson) >= REDUNDANT or not total:
                continue
            # Spearman numa amostra fixa pelo conteudo: nao depende de uma reta nem de poucos valores extremos.
            keep = max(1, int(1_000_000 * min(1.0, 50_000 / total)))
            pairs = con.execute(f"SELECT {a}::DOUBLE, {b}::DOUBLE FROM {VIEW_NAME} WHERE {a} IS NOT NULL AND {b} IS NOT NULL "
                                f"AND hash({a}, {b}) % 1000000 < {keep}").fetchall()
            if len(pairs) < 30:
                continue
            r = float(scipy_stats.spearmanr([pair[0] for pair in pairs], [pair[1] for pair in pairs]).statistic)
            if not math.isfinite(r) or abs(r) < 0.5 or abs(r) >= REDUNDANT:
                continue
            sense = "sobem juntas" if r > 0 else "se movem em direções opostas"
            why = f"{left['nome']} e {right['nome']} têm correlação de Spearman {_num(r, 2)} (Pearson {_num(pearson, 2)}): {sense}. Correlação não prova causa."
            sql = (f"WITH a AS (SELECT {a}::DOUBLE x, {b}::DOUBLE y FROM {VIEW_NAME} WHERE {a} IS NOT NULL AND {b} IS NOT NULL), "
                   "f AS (SELECT x, y, ntile(10) OVER (ORDER BY x) AS d FROM (SELECT * FROM a ORDER BY hash(x, y) LIMIT 200000)) "
                   "SELECT round(avg(x), 2) AS faixa, avg(y) AS media FROM f GROUP BY d ORDER BY d")
            found.append(_item("correlacao", [left["nome"], right["nome"]], f"{left['nome']} e {right['nome']} andam juntas", why, abs(r) * 85,
                               [{"titulo": f"Média de {right['nome']} por faixa de {left['nome']}", "tipo": "linha", "sql": sql}]))
    return found


def _lit(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _extremes(con, metric: dict) -> dict | None:
    stats = metric["estatisticas"]
    q1, q3 = stats.get("p25"), stats.get("p75")
    if q1 is None or q3 is None or q3 <= q1:
        return None
    high = q3 + 3 * (q3 - q1)
    low = q1 - 3 * (q3 - q1)
    v = _q(metric["nome"])
    condition = f"({v}::DOUBLE > {high!r} OR {v}::DOUBLE < {low!r})"
    count, part, total, rows = con.execute(
        f"SELECT count(*) FILTER ({condition}), sum(abs({v}::DOUBLE)) FILTER ({condition}), sum(abs({v}::DOUBLE)), count({v}) FROM {VIEW_NAME} WHERE isfinite({v}::DOUBLE)"
    ).fetchone()
    if not count or not total or not rows:
        return None
    share = (part or 0) / total
    row_share = count / rows
    if row_share < 0.001 or share < 0.05:
        return None
    name = metric["nome"]
    limits = f"acima de {_num(high, 2)}" + (f" ou abaixo de {_num(low, 2)}" if low > (stats.get("min") or 0) else "")
    why = (f"Só {_pct(row_share)} dos registros têm {name} extremo ({limits}), mas eles somam {_pct(share)} do total de {name}. "
           "Médias e somas dependem desses poucos casos: confira se são reais, como grandes clientes ou vendas no atacado, ou erros de digitação.")
    # Duas porcentagens lado a lado contam a historia: poucos registros, grande parte do total.
    sql = (f"WITH b AS (SELECT count(*) FILTER ({condition}) e, count(*) n, sum(abs({v}::DOUBLE)) FILTER ({condition}) pe, sum(abs({v}::DOUBLE)) pt "
           f"FROM {VIEW_NAME} WHERE isfinite({v}::DOUBLE)) "
           f"SELECT 'Registros com valor extremo' AS categoria, round(100.0 * e / nullif(n, 0), 1) AS percentual FROM b "
           f"UNION ALL SELECT {_lit('Parte do total de ' + name)}, round(100.0 * coalesce(pe, 0) / nullif(pt, 0), 1) FROM b")
    caption = (f"Extremo é o valor {limits}, além de 3 intervalos interquartis da mediana. "
               "Se a segunda barra é muito maior que a primeira, poucos registros concentram o total.")
    item = _item("extremos", [name], f"Poucos valores extremos pesam em {name}", why, min(100, share * 160 + 15),
                 [{"titulo": f"Valores extremos de {name}: % dos registros e % do total", "tipo": "barra", "sql": sql,
                   "visual": {"y": "percentual", "rotulos": True, "sufixo": "%", "legenda": caption}}])
    return {**item, "peso": _pct(share)}


def _merge_extremes(found: list[dict]) -> dict:
    """Varias medidas com extremos viram um ponto so: e o mesmo recado repetido para cada coluna."""
    found = sorted(found, key=lambda item: -item["relevancia"])
    main = {key: value for key, value in found[0].items() if key != "peso"}
    if len(found) == 1:
        return main
    others = ", ".join(f"{item['colunas'][0]} ({item['peso']})" for item in found[1:])
    names = [item["colunas"][0] for item in found]
    title = f"Poucos valores extremos pesam em {', '.join(names[:-1])} e {names[-1]}"
    why = main["por_que"] + f" O mesmo acontece em {others}, parte do total que vem dos extremos."
    panels = [panel for item in found for panel in item["paineis"]]
    return {**main, "titulo": title, "por_que": why, "paineis": panels}


def _caution(profile: dict) -> list[dict]:
    """Agrupa as colunas com alerta em um unico ponto, para nao ocupar a lista inteira."""
    flagged = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida" and any(p["severidade"] == "alerta" for p in c["problemas"])]
    if not flagged:
        return []
    flagged.sort(key=lambda c: c["taxa_nulos"], reverse=True)
    shown = flagged[:12]
    parts = [
        "SELECT '" + c["nome"].replace("'", "''") + f"' AS categoria, 100.0 * count({_q(c['nome'])}) / count(*) AS valor FROM {VIEW_NAME}"
        for c in shown
    ]
    sql = f"SELECT * FROM ({' UNION ALL '.join(parts)}) ORDER BY valor"
    names = ", ".join(c["nome"] for c in flagged[:4]) + (f" e mais {len(flagged) - 4}" if len(flagged) > 4 else "")
    worst = flagged[0]
    why = (f"{len(flagged)} coluna(s) têm apontamento grave: {names}. A mais incompleta tem {_pct(worst['taxa_nulos'])} de vazios. "
           "Revise antes de usá-las em conclusões.")
    return [_item("cuidado", [c["nome"] for c in flagged], "Colunas que exigem revisão", why, 25 + worst["taxa_nulos"] * 45,
                  [{"titulo": "Preenchimento das colunas com alerta (%)", "tipo": "barra", "sql": sql}])]


CODE_LIKE = re.compile(r"^(nr|sq|cd|co|cod|id|num|numero|codigo)_|_(id|cod|codigo|numero|nr|sq)$")


def _distinct_dims(con, dims: list[dict]) -> list[dict]:
    """Tira colunas equivalentes: nome, numero e sequencial do mesmo candidato contam a mesma historia.

    Duas colunas sao equivalentes quando quase todo valor de uma corresponde a um unico valor da outra.
    Fica a mais legivel (nome, e nao codigo).
    """
    ordered = sorted(dims, key=lambda c: bool(CODE_LIKE.search(c["nome"].lower())))
    kept: list[dict] = []
    for dim in ordered:
        twin = False
        for other in kept:
            # A contagem do perfil pode ser aproximada em bases grandes: so serve de filtro, a prova e exata.
            if min(other["distintos"], dim["distintos"]) < 0.75 * max(other["distintos"], dim["distintos"]):
                continue
            a, b = _q(other["nome"]), _q(dim["nome"])
            try:
                pairs, left, right = con.execute(f"SELECT count(*), count(DISTINCT x), count(DISTINCT y) FROM (SELECT DISTINCT {a} x, {b} y FROM {VIEW_NAME} "
                                                 f"WHERE {a} IS NOT NULL AND {b} IS NOT NULL)").fetchone()
            except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
                continue
            # Quase um para um basta: o codigo do candidato muda entre turnos, mas conta a mesma historia.
            exact = pairs == left == right
            near = min(left, right) >= 3 and pairs <= 1.15 * max(left, right) and min(left, right) >= 0.75 * max(left, right)
            if exact or near:
                twin = True
                break
        if not twin:
            kept.append(dim)
    return [dim for dim in dims if dim in kept]


def suggest_focus(source: Source, profile: dict) -> list[dict]:
    """Retorna os pontos ordenados por relevancia. Uma regra que falha nao derruba as demais."""
    con = source.con
    metrics, dims, times = _columns(profile)
    metrics = [{**metric, "somavel": is_summable(metric["nome"], profile)} for metric in metrics]
    dims = _distinct_dims(con, dims)
    items: list[dict] = []

    def attempt(function, *args):
        try:
            result = function(*args)
        except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
            return
        if isinstance(result, list):
            items.extend(result)
        elif result:
            items.append(result)

    for dim in dims:
        attempt(_concentration, con, dim, metrics[0] if metrics else None)
        for metric in metrics[:3]:
            attempt(_group_difference, con, dim, metric, bool(profile.get("estatisticas_aproximadas")))
    for time_col in times[:1]:
        for metric in [None, *metrics[:2]]:
            try:
                rows, label, sql = _monthly(con, time_col, metric)
            except Exception:
                continue
            attempt(_trend, rows, label, sql, time_col["nome"])
            attempt(_atypical, rows, label, sql, time_col["nome"])
    attempt(_correlations, con, metrics)
    extremes: list[dict] = []
    for metric in metrics:
        try:
            found = _extremes(con, metric)
        except Exception:
            continue
        if found:
            extremes.append(found)
    if extremes:
        items.append(_merge_extremes(extremes))
    attempt(_caution, profile)

    selected: list[dict] = []
    per_kind: dict[str, int] = {}
    months: set[str] = set()
    for item in sorted(items, key=lambda entry: (-entry["relevancia"], entry["id"])):
        if per_kind.get(item["tipo"], 0) >= MAX_PER_KIND or item.get("periodo") in months:
            continue
        if item.get("periodo"):
            months.add(item["periodo"])
        per_kind[item["tipo"]] = per_kind.get(item["tipo"], 0) + 1
        selected.append(item)
        if len(selected) == MAX_ITEMS:
            break
    return selected
