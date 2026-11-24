"""Leitura de negocio: papeis das colunas, indicadores e conclusoes para o gestor.

Tudo vem de regras fixas e consultas SQL visiveis, sem IA. Um indicador so existe quando
as colunas necessarias existem. As acoes sao sugestoes a validar, nunca afirmacoes de causa.
"""

from __future__ import annotations

import re
import statistics
from datetime import date

from scipy import stats as scipy_stats

from .analysis import is_additive
from .connectors import VIEW_NAME
from .correlacao import matrix_sql, strength, target_sql

MIN_EDGE_SHARE = 0.10
MIN_GROUP = 30
MIN_REGION_SHARE = 0.005
MIN_MONTHS_TREND = 6
DELAY_MEASURES = ("Entrega atrasada (1 = sim)", "Dias além do prazo")
CORRELATION_CAPTION = "Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa."
RECENT_MONTHS = 8
STABLE_SLOPE = 1.0
LOST_STATUS = re.compile(r"cancel|unavailable|indispon|estorn|recusad|denied|devolvid|refund|rejeitad", re.IGNORECASE)
# Sobe quando as regras mudam, para analises antigas ganharem os indicadores novos na proxima execucao.
BUSINESS_VERSION = 2
CURRENCIES = {"R$": "Real (R$)", "US$": "Dólar (US$)", "€": "Euro (€)", "": "Sem moeda"}
DEFAULT_CURRENCY = "R$"
MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")

ROLES = {
    "valor": "Valor de venda", "frete": "Frete", "nota": "Nota ou avaliação", "pedido": "Pedido ou transação", "cliente": "Cliente",
    "vendedor": "Vendedor ou fornecedor", "produto": "Produto", "categoria": "Categoria", "regiao": "Estado ou região", "status": "Situação",
    "data_evento": "Data da venda", "data_entrega": "Data da entrega", "data_prometida": "Data prometida",
}
ROLE_CLASSES = {
    "valor": {"metrica"}, "frete": {"metrica"}, "nota": {"metrica", "dimensao"}, "pedido": {"identificador"}, "cliente": {"identificador"},
    "vendedor": {"identificador"}, "produto": {"identificador"}, "categoria": {"dimensao", "texto"}, "regiao": {"dimensao"}, "status": {"dimensao"},
    "data_evento": {"temporal"}, "data_entrega": {"temporal"}, "data_prometida": {"temporal"},
}
FREIGHT = re.compile(r"(^|_)(frete|freight)($|_)", re.IGNORECASE)
UNIT_PRICE = re.compile(r"(^|_)(preco|price)($|_)", re.IGNORECASE)
PATTERNS = {
    "valor": [r"(^|_)(price|preco|receita|revenue|faturamento|gmv|sales)($|_)", r"(^|_)(valor|value|amount|montante|total)($|_)"],
    "frete": [FREIGHT.pattern],
    "nota": [r"(^|_)(review_score|score|rating|nota|avaliacao|satisfacao)($|_)"],
    "pedido": [r"(^|_)(order|pedido|venda|transacao)_(id|codigo|cod)($|_)", r"(^|_)(id|codigo|cod)_(order|pedido|venda|transacao)($|_)"],
    "cliente": [r"(customer|cliente).*unique|unique.*(customer|cliente)", r"(^|_)(customer|cliente|cpf)(_id|_codigo|_cod|$|_)"],
    "vendedor": [r"(^|_)(seller|vendedor|lojista|fornecedor|supplier)(_id|_codigo|_cod|$|_)"],
    "produto": [r"(^|_)(product|produto|sku)(_id|_codigo|_cod|$|_)"],
    "categoria": [r"(^|_)(category|categoria|segmento)($|_)"],
    "regiao": [r"(customer|cliente).*(state|uf|estado|regiao)", r"(^|_)(uf|estado|state|regiao|region)($|_)"],
    "status": [r"(^|_)(status|situacao)($|_)"],
    "data_evento": [r"(purchase|compra|emissao|venda)", r"(^|_)(order|pedido)_(date|data)($|_)"],
    "data_entrega": [r"delivered_customer|data_entrega|entrega_real|entregue|delivery_date"],
    "data_prometida": [r"estimated|previst|prometid|expected|(^|_)due($|_)"],
}
EXCLUDE = {
    "valor": FREIGHT, "pedido": re.compile(r"item", re.IGNORECASE), "nota": re.compile(r"fiscal", re.IGNORECASE),
    "regiao": re.compile(r"seller|vendedor|geolocation|fornecedor", re.IGNORECASE),
    "data_entrega": re.compile(r"estimated|previst|carrier|limit", re.IGNORECASE),
    "data_evento": re.compile(r"estimated|previst|deliver|entrega|limit|review", re.IGNORECASE),
    "cliente": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "vendedor": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "produto": re.compile(r"categor|name|lenght|length|weight|height|width|photos", re.IGNORECASE),
}


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _lit(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _num(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(value: float, digits: int = 1) -> str:
    return f"{_num(value, digits)}%"


def _large(value: float) -> str:
    size = abs(value)
    for limit, word in ((1e9, "bilhões"), (1e6, "milhões"), (1e3, "mil")):
        if size >= limit:
            return f"{_num(value / limit, 1)} {word}"
    return _num(value, 2)


def _month(text: str) -> str:
    return f"{MONTHS[int(text[5:7]) - 1]}/{text[:4]}"


def _usable(column: dict, role: str) -> bool:
    if column["classe"] not in ROLE_CLASSES[role] or not column["distintos"]:
        return False
    if role in {"valor", "frete"} and (not is_additive(column["nome"]) or (column["estatisticas"].get("min") or 0) < 0):
        return False
    if role == "nota":
        values = column["estatisticas"]
        return values.get("min") is not None and 0 <= values["min"] and values["max"] <= 10
    if role.startswith("data_"):
        return column["tipo"].startswith(("DATE", "TIMESTAMP"))
    return True


def detect_roles(profile: dict) -> dict:
    """Sugere o papel de cada coluna pelo nome e pela classe. O analista pode corrigir."""
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    found: dict[str, str] = {}
    for role, patterns in PATTERNS.items():
        for pattern in patterns:
            options = [c for c in columns if _usable(c, role) and re.search(pattern, c["nome"], re.IGNORECASE)
                       and not (role in EXCLUDE and EXCLUDE[role].search(c["nome"]))]
            if options:
                found[role] = min(options, key=lambda c: c["taxa_nulos"])["nome"]
                break
    if "data_evento" not in found:
        dates = [c for c in columns if _usable(c, "data_evento") and not EXCLUDE["data_evento"].search(c["nome"])]
        if dates:
            found["data_evento"] = min(dates, key=lambda c: c["taxa_nulos"])["nome"]
    # Sem pedido ou transacao, preco e uma observacao (pesquisa, anuncio) e nao uma venda a somar.
    if found.get("valor") and is_unit_price(found["valor"], profile):
        del found["valor"]
    return found


def is_unit_price(name: str, profile: dict) -> bool:
    """Preco so vira receita quando existe um pedido ou transacao na mesma base."""
    if not UNIT_PRICE.search(name):
        return False
    return not any(c["classe"] == "identificador" and re.search(PATTERNS["pedido"][0], c["nome"], re.IGNORECASE) or
                   c["classe"] == "identificador" and re.search(PATTERNS["pedido"][1], c["nome"], re.IGNORECASE)
                   for c in profile["detalhe_colunas"])


def clean_roles(profile: dict, roles: dict) -> dict:
    """Aceita so papeis conhecidos, em colunas existentes e nao protegidas."""
    by_name = {c["nome"]: c for c in profile["detalhe_colunas"]}
    clean = {}
    for role, name in (roles or {}).items():
        if not name:
            continue
        column = by_name.get(name)
        if role not in ROLES or column is None or column["classe"] == "protegida":
            raise ValueError("Papel de coluna inválido.")
        if role.startswith("data_") and not column["tipo"].startswith(("DATE", "TIMESTAMP")):
            raise ValueError("Escolha uma coluna de data para este papel.")
        if role in {"valor", "frete", "nota"} and column["estatisticas"].get("min") is None:
            raise ValueError("Escolha uma coluna numérica para este papel.")
        clean[role] = name
    return clean


def complete_period(con, date_column: str) -> dict | None:
    """Encontra os meses completos. Pontas com volume residual ficam fora das conclusoes."""
    d = _q(date_column)
    rows = con.execute(
        f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') m, count(*), min({d})::DATE, max({d})::DATE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    if not rows:
        return None
    limit = statistics.median(row[1] for row in rows) * MIN_EDGE_SHARE
    start, end = 0, len(rows) - 1
    while start < end and rows[start][1] < limit:
        start += 1
    while end > start and rows[end][1] < limit:
        end -= 1
    if end - start >= 2 and rows[start][2].day > 15:
        start += 1
    if end - start >= 2 and rows[end][3].day < 20:
        end -= 1
    first, last = rows[start][0], rows[end][0]
    year, month = int(last[:4]), int(last[5:7])
    stop = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return {
        "inicio": f"{first}-01", "fim": stop.isoformat(), "rotulo": f"{_month(first)} a {_month(last)}", "meses": end - start + 1,
        "primeiro_dado": rows[0][2].isoformat(), "ultimo_dado": rows[-1][3].isoformat(),
        "meses_excluidos": [row[0] for index, row in enumerate(rows) if index < start or index > end],
        "linhas_excluidas": sum(row[1] for index, row in enumerate(rows) if index < start or index > end),
    }


def period_filter(date_column: str, period: dict | None) -> str:
    if not period:
        return "TRUE"
    d = _q(date_column)
    return f"{d} >= DATE {_lit(period['inicio'])} AND {d} < DATE {_lit(period['fim'])}"


def _context(con, roles: dict) -> dict:
    period = complete_period(con, roles["data_evento"]) if roles.get("data_evento") else None
    in_period = period_filter(roles["data_evento"], period) if period else "TRUE"
    lost: list[str] = []
    if roles.get("status"):
        s = _q(roles["status"])
        lost = [row[0] for row in con.execute(f"SELECT DISTINCT {s}::VARCHAR FROM {VIEW_NAME} WHERE {s} IS NOT NULL LIMIT 200").fetchall() if LOST_STATUS.search(row[0])]
    conditions = [in_period]
    if lost:
        conditions.append(f"({_q(roles['status'])}::VARCHAR IS NULL OR {_q(roles['status'])}::VARCHAR NOT IN ({', '.join(_lit(item) for item in lost)}))")
    if roles.get("valor"):
        conditions.append(f"{_q(roles['valor'])} IS NOT NULL")
    return {"periodo": period, "no_periodo": in_period, "perdidos": lost, "efetivos": " AND ".join(conditions)}


def _panel(key: str, title: str, kind: str, sql: str, prefix: str = "", suffix: str = "", caption: str = "") -> dict:
    """A unidade e a legenda dizem o que o numero mede: dinheiro, pedidos, dias ou percentual."""
    panel = {"id": f"n_{key}", "titulo": title, "tipo": kind, "sql": sql}
    unit = {key: value for key, value in (("prefixo", prefix), ("sufixo", suffix), ("legenda", caption)) if value}
    if unit:
        panel["visual"] = unit
    return panel


def _lower(label: str) -> str:
    return label if label[:2].isupper() else label[0].lower() + label[1:]


def _plain(label: str) -> str:
    """Sem a unidade entre parenteses, para caber numa frase: Prazo de entrega (dias) vira Prazo de entrega."""
    return re.sub(r"\s*\([^)]*\)$", "", label) or label


def _measures(roles: dict, profile: dict | None, labels: dict) -> list[tuple[str, str]]:
    """Medidas do negocio, mais prazos derivados das datas e outras metricas da base."""
    chosen: list[tuple[str, str]] = []
    delivery = _delivery_sql(roles)
    if delivery:
        if roles.get("data_prometida"):
            # Antecipar 10 ou 20 dias nao muda a experiencia. Contar antecipacao como atraso negativo dilui a relacao.
            chosen.append((f"({delivery[2]})::INT", DELAY_MEASURES[0]))
            chosen.append((f"greatest(0, date_diff('day', {_q(roles['data_prometida'])}::DATE, {delivery[0]}::DATE))", DELAY_MEASURES[1]))
        chosen.append((delivery[1], "Prazo de entrega (dias)"))
    used = {roles.get(role) for role in ("nota", "valor", "frete")}
    for role in ("valor", "frete"):
        if roles.get(role):
            chosen.append((_q(roles[role]), labels.get(roles[role], roles[role])))
    for column in (profile or {}).get("detalhe_colunas", []):
        if len(chosen) >= 7:
            break
        if column["classe"] == "metrica" and column["nome"] not in used and column["distintos"] >= 3 and column["taxa_nulos"] < 0.5:
            chosen.append((_q(column["nome"]), labels.get(column["nome"], column["nome"])))
    return chosen


def _delivery_sql(roles: dict) -> tuple[str, str, str] | None:
    if not roles.get("data_entrega") or not roles.get("data_evento"):
        return None
    delivered, sold = _q(roles["data_entrega"]), _q(roles["data_evento"])
    days = f"date_diff('day', {sold}::DATE, {delivered}::DATE)"
    late = f"{delivered}::DATE > {_q(roles['data_prometida'])}::DATE" if roles.get("data_prometida") else ""
    return delivered, days, late


def build_panels(roles: dict, context: dict, labels: dict | None = None, currency: str = DEFAULT_CURRENCY,
                 profile: dict | None = None) -> list[dict]:
    """Cada indicador e grafico e uma consulta que o auditor pode ler e reexecutar."""
    labels = labels or {}
    w, base = context["efetivos"], f"FROM {VIEW_NAME} WHERE {context['efetivos']}"
    value = _q(roles["valor"]) if roles.get("valor") else None
    order = f"count(DISTINCT {_q(roles['pedido'])})" if roles.get("pedido") else "count(*)"
    unit = "pedidos" if roles.get("pedido") else "registros"
    lost = " Exclui cancelados e indisponíveis." if context.get("perdidos") else ""
    panels = [_panel("pedidos", "Pedidos efetivos" if roles.get("pedido") else "Registros efetivos", "indicador", f"SELECT {order} AS valor {base}",
                     suffix=unit, caption=f"Quantidade de {unit} distintos no período.{lost}" if roles.get("pedido") else f"Quantidade de registros no período.{lost}")]
    if value:
        source = _lower(labels.get(roles["valor"], roles["valor"]))
        freight_note = ", sem frete" if roles.get("frete") else ""
        panels += [_panel("vendas", "Faturamento no período", "indicador", f"SELECT sum({value}) AS valor {base}", prefix=currency,
                          caption=f"Soma de {source}{freight_note}. É valor em dinheiro, não quantidade."),
                   _panel("ticket", "Ticket médio por pedido" if roles.get("pedido") else "Valor médio por registro", "indicador",
                          f"SELECT round(sum({value}) / nullif({order}, 0), 2) AS valor {base}", prefix=currency,
                          caption=f"Faturamento dividido pelo número de {unit}{freight_note}.")]
    if value and roles.get("frete"):
        freight = _q(roles["frete"])
        panels.append(_panel("frete_pct", "Frete sobre o faturamento", "indicador", f"SELECT round(100.0 * sum({freight}) / nullif(sum({value}), 0), 1) AS valor {base}",
                             suffix="%", caption="Frete somado dividido pelo faturamento."))
    if roles.get("cliente"):
        client = _q(roles["cliente"])
        panels.append(_panel("clientes", "Clientes", "indicador", f"SELECT count(DISTINCT {client}) AS valor {base}", suffix="clientes", caption="Clientes distintos que compraram no período."))
        if roles.get("pedido"):
            orders = _q(roles["pedido"])
            panels.append(_panel("recompra", "Clientes que compraram mais de uma vez", "indicador",
                                 f"WITH c AS (SELECT {client} k, count(DISTINCT {orders}) n FROM {VIEW_NAME} WHERE {w} AND {client} IS NOT NULL GROUP BY 1) SELECT round(100.0 * count(*) FILTER (n >= 2) / count(*), 1) AS valor FROM c",
                                 suffix="%", caption="Percentual dos clientes com dois pedidos ou mais."))
    delivery = _delivery_sql(roles)
    if delivery:
        delivered, days, late = delivery
        panels.append(_panel("prazo", "Prazo de entrega (mediana)", "indicador", f"SELECT median({days}) AS valor {base} AND {delivered} IS NOT NULL",
                             suffix="dias", caption="Dias corridos da compra até a entrega. Metade dos pedidos chega antes disso."))
        if late:
            panels.append(_panel("atraso", "Entregas com atraso", "indicador", f"SELECT round(100.0 * count(*) FILTER ({late}) / nullif(count(*), 0), 1) AS valor {base} AND {delivered} IS NOT NULL",
                                 suffix="%", caption="Percentual das entregas feitas depois da data prometida."))
    if roles.get("nota"):
        stats = next((c["estatisticas"] for c in (profile or {}).get("detalhe_colunas", []) if c["nome"] == roles["nota"]), {})
        top = stats.get("max")
        scale = f"de {_num(top)}" if isinstance(top, (int, float)) and top in (5, 10, 100) else ""
        panels.append(_panel("nota", "Nota média", "indicador", f"SELECT round(avg({_q(roles['nota'])}), 2) AS valor {base}",
                             suffix=scale, caption="Média das avaliações dadas pelos clientes."))
    money_label = f"Faturamento ({currency})" if currency else "Faturamento"
    if roles.get("data_evento"):
        d = _q(roles["data_evento"])
        measure, label = (f"sum({value})", money_label) if value else (order, "Pedidos")
        panels.append(_panel("mensal", f"{label} por mês (meses completos)", "linha", f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') AS periodo, {measure} AS total {base} GROUP BY 1 ORDER BY 1",
                             prefix=currency if value else ""))
    measure, label = (f"sum({value})", "Faturamento") if value else ("count(*)", "Pedidos")
    # Participacao no total facilita a leitura: 69 mil vendas viram 42% do total.
    share = lambda column, limit: (f"WITH g AS (SELECT {column}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {context['efetivos']} AND {column} IS NOT NULL GROUP BY 1) "
                                   f"SELECT categoria, valor, round(100.0 * valor / nullif(sum(valor) OVER (), 0), 1) AS percentual FROM g ORDER BY valor DESC LIMIT {limit}")
    if roles.get("categoria"):
        panels.append({**_panel("categoria", f"{label} por categoria (12 maiores, % do total)", "barra", share(_q(roles["categoria"]), 12)), "visual": {"y": "percentual", "rotulos": True, **({"prefixo": currency} if value and currency else {})}})
    if roles.get("regiao"):
        r = _q(roles["regiao"])
        panels.append({**_panel("regiao", f"{label} por estado ou região (% do total)", "barra", share(r, 30)), "visual": {"y": "percentual", "rotulos": True, **({"prefixo": currency} if value and currency else {})}})
        if delivery and delivery[2]:
            # Mesmo corte da conclusao, para o grafico e o texto apontarem os mesmos grupos.
            minimum = f"greatest({MIN_GROUP}, (SELECT count(*) {base} AND {delivery[0]} IS NOT NULL) * {MIN_REGION_SHARE})"
            panels.append(_panel("regiao_atraso", "Atraso por estado ou região (%), grupos com ao menos 0,5% das entregas", "barra",
                                 f"SELECT {r}::VARCHAR AS categoria, round(100.0 * count(*) FILTER ({delivery[2]}) / count(*), 1) AS atraso_pct {base} AND {delivery[0]} IS NOT NULL AND {r} IS NOT NULL GROUP BY 1 HAVING count(*) >= {minimum} ORDER BY 2 DESC LIMIT 30"))
    if delivery and delivery[2] and roles.get("nota"):
        promised = _q(roles["data_prometida"])
        gap = f"date_diff('day', {promised}::DATE, {delivery[0]}::DATE)"
        band = (f"CASE WHEN {gap} <= 0 THEN '1. No prazo' WHEN {gap} <= 3 THEN '2. 1 a 3 dias de atraso' WHEN {gap} <= 7 THEN '3. 4 a 7 dias de atraso' "
                f"WHEN {gap} <= 14 THEN '4. 8 a 14 dias de atraso' ELSE '5. 15 dias ou mais' END")
        panels.append(_panel("atraso_nota", "Nota média por faixa de atraso", "coluna",
                             f"SELECT {band} AS categoria, round(avg({_q(roles['nota'])}), 2) AS nota_media {base} AND {delivery[0]} IS NOT NULL AND {_q(roles['nota'])} IS NOT NULL GROUP BY 1 ORDER BY 1"))
    rows = (profile or {}).get("linhas")
    measures = _measures(roles, profile, labels)
    if roles.get("nota"):
        sql = target_sql((_q(roles["nota"]), labels.get(roles["nota"], roles["nota"])), measures, w, rows)
        title = f"O que acompanha a {_lower(labels.get(roles['nota'], 'nota'))}: correlação de Spearman (-1 a 1)"
    else:
        sql = matrix_sql(measures, w, rows)
        title = "Correlação entre medidas: Spearman (-1 a 1)"
    if sql:
        panels.append({**_panel("correlacao", title, "barra", sql),
                       "visual": {"y": "correlacao", "rotulos": True, "legenda": CORRELATION_CAPTION}})
    return panels


def _finding(key: str, title: str, what: str, why: str, action: str, impact: float, panel: str | None, caveat: str = "") -> dict:
    return {"id": key, "titulo": title, "o_que": what, "por_que": why, "acao": action, "impacto": round(min(100, max(0, impact))), "painel": f"n_{panel}" if panel else None, "limite": caveat}


def _trend(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("data_evento"):
        return None
    d = _q(roles["data_evento"])
    measure, label = (f"sum({_q(roles['valor'])})::DOUBLE", "As vendas") if roles.get("valor") else ("count(*)::DOUBLE", "O volume")
    rows = con.execute(f"SELECT strftime(date_trunc('month', {d}), '%Y-%m'), {measure} FROM {VIEW_NAME} WHERE {context['efetivos']} GROUP BY 1 ORDER BY 1").fetchall()
    if len(rows) < MIN_MONTHS_TREND:
        return None
    recent = rows[-min(RECENT_MONTHS, len(rows)):]
    values = [row[1] for row in recent]
    middle = statistics.median(values)
    if middle <= 0:
        return None
    slope = scipy_stats.theilslopes(values, range(len(values)))[0] / middle * 100
    p_value = scipy_stats.kendalltau(range(len(values)), values).pvalue
    window = f"{_month(recent[0][0])} a {_month(recent[-1][0])}"
    earlier = rows[:-len(recent)]
    grew = len(earlier) >= 3 and statistics.fmean(row[1] for row in earlier[:3]) > 0 and middle / statistics.fmean(row[1] for row in earlier[:3]) - 1
    if p_value < 0.1 and abs(slope) >= STABLE_SLOPE:
        word = "alta" if slope > 0 else "queda"
        return _finding("tendencia", f"{label} estão em {word}", f"De {window}, a variação típica foi de {_num(slope, 1)}% ao mês.",
                        "A direção recente é o melhor sinal do resultado dos próximos meses.",
                        "Identificar os grupos que mais explicam o movimento antes de ajustar metas." if slope > 0 else "Abrir a queda por categoria, região e vendedor para localizar a origem.",
                        75 if slope < 0 else 55, "mensal")
    context_text = f" Antes disso, o patamar havia subido {_pct(grew * 100, 0)}." if grew and grew >= 0.3 else ""
    return _finding("tendencia", f"{label} pararam de crescer" if grew and grew >= 0.3 else f"{label} estão estáveis",
                    f"De {window}, não há tendência estatística de alta ou queda (variação típica de {_num(slope, 1)}% ao mês).{context_text}",
                    "Sem crescimento, a meta do próximo ciclo depende de uma alavanca nova, e não da inércia.",
                    "Separar o efeito de volume e de ticket para decidir entre atrair clientes ou aumentar o valor por compra.", 80 if grew and grew >= 0.3 else 45, "mensal")


def _delay(con, roles: dict, context: dict) -> list[dict]:
    delivery = _delivery_sql(roles)
    if not delivery or not delivery[2]:
        return []
    delivered, _days, late = delivery
    w = f"{context['efetivos']} AND {delivered} IS NOT NULL"
    total, delayed = con.execute(f"SELECT count(*), count(*) FILTER ({late}) FROM {VIEW_NAME} WHERE {w}").fetchone()
    if not total or not delayed:
        return []
    rate = 100 * delayed / total
    found = []
    if roles.get("nota"):
        n = _q(roles["nota"])
        row = con.execute(f"SELECT avg({n}) FILTER (NOT ({late}))::DOUBLE, avg({n}) FILTER ({late})::DOUBLE, avg({n})::DOUBLE, count({n}) FILTER ({late}), count({n}) FILTER (NOT ({late})) FROM {VIEW_NAME} WHERE {w}").fetchone()
        if row[0] is not None and row[1] is not None and min(row[3], row[4]) >= MIN_GROUP and row[0] - row[1] >= 0.2:
            found.append(_finding("atraso_nota", "Pedidos atrasados têm notas muito menores" if row[0] - row[1] >= 1 else "Pedidos atrasados têm notas menores",
                                  f"{_pct(rate)} das entregas atrasam. A nota média é {_num(row[0], 2)} no prazo e {_num(row[1], 2)} com atraso.",
                                  f"Se os pedidos atrasados tivessem a nota dos pedidos no prazo, a nota geral iria de {_num(row[2], 2)} para {_num(row[0], 2)}. Este é um cenário de referência, não uma previsão.",
                                  "Monitorar pedidos perto do prazo e atuar nas rotas com mais atraso.", 60 + min(35, (row[0] - row[1]) * 15), "atraso_nota",
                                  "Associação observada. Outros fatores podem influenciar a nota."))
    if roles.get("regiao"):
        r = _q(roles["regiao"])
        groups = con.execute(f"SELECT {r}::VARCHAR, count(*), 100.0 * count(*) FILTER ({late}) / count(*) FROM {VIEW_NAME} WHERE {w} AND {r} IS NOT NULL GROUP BY 1 HAVING count(*) >= greatest({MIN_GROUP}, {total} * {MIN_REGION_SHARE}) ORDER BY 3 DESC").fetchall()
        if len(groups) >= 3 and groups[0][2] >= rate * 1.5:
            top = groups[:3]
            names = ", ".join(f"{item[0]} ({_pct(item[2])})" for item in top)
            found.append(_finding("regiao_atraso", "O atraso se concentra em poucas regiões", f"As maiores taxas de atraso estão em {names}, contra {_pct(rate)} no total.",
                                  "Concentrar a ação nessas rotas custa menos do que mudar toda a operação.", "Revisar transportadora e prazo prometido nessas regiões, começando por um piloto.",
                                  50 + min(30, (groups[0][2] / rate - 1) * 20), "regiao_atraso", "Considera grupos com ao menos 0,5% das entregas."))
    return found


def _concentration(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("vendedor"):
        return None
    s = _q(roles["vendedor"])
    measure = f"sum({_q(roles['valor'])})::DOUBLE" if roles.get("valor") else "count(*)::DOUBLE"
    values = [row[0] for row in con.execute(f"SELECT {measure} v FROM {VIEW_NAME} WHERE {context['efetivos']} AND {s} IS NOT NULL GROUP BY {s} HAVING v > 0 ORDER BY v DESC").fetchall()]
    if len(values) < 20:
        return None
    top = max(1, round(len(values) * 0.1))
    share = 100 * sum(values[:top]) / sum(values)
    if share < 40:
        return None
    return _finding("concentracao", "O resultado depende de poucos vendedores", f"Os {_num(top)} maiores ({_pct(10, 0)} de {_num(len(values))}) respondem por {_pct(share)} das vendas.",
                    "A perda de um grupo pequeno teria efeito direto no resultado total.", "Criar acompanhamento dos maiores vendedores e um plano para desenvolver a faixa intermediária.",
                    35 + share / 2, None, "Quando um pedido tem mais de um vendedor, vale o do item de maior valor.")


def _repeat(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("cliente") or not roles.get("pedido"):
        return None
    client, order = _q(roles["cliente"]), _q(roles["pedido"])
    total, repeat = con.execute(f"WITH c AS (SELECT {client} k, count(DISTINCT {order}) n FROM {VIEW_NAME} WHERE {context['efetivos']} AND {client} IS NOT NULL GROUP BY 1) SELECT count(*), count(*) FILTER (n >= 2) FROM c").fetchone()
    if not total or total < 100:
        return None
    rate = 100 * repeat / total
    if rate >= 20:
        return None
    return _finding("recompra", "Poucos clientes voltam a comprar", f"Só {_pct(rate)} dos {_num(total)} clientes compraram mais de uma vez no período.",
                    "Com recompra baixa, crescer exige conquistar clientes novos o tempo todo.", "Confirmar se a compra é naturalmente pouco frequente e testar uma ação de segunda compra.",
                    72 if rate < 5 else 55, "recompra", "Depende de o identificador representar a mesma pessoa ao longo do tempo.")


def _freight(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("frete") or not roles.get("valor"):
        return None
    value, freight = _q(roles["valor"]), _q(roles["frete"])
    row = con.execute(f"""WITH b AS (SELECT {value}::DOUBLE v, {freight}::DOUBLE f FROM {VIEW_NAME} WHERE {context['efetivos']} AND {freight} IS NOT NULL AND {value} > 0),
        q AS (SELECT quantile_cont(v, 0.25) c FROM b)
        SELECT sum(f) / sum(v), sum(f) FILTER (v <= c) / sum(v) FILTER (v <= c), any_value(c) FROM b, q""").fetchone()
    if row[0] is None or row[1] is None or row[1] < 0.2 or row[1] < row[0] * 1.3:
        return None
    return _finding("frete", "O frete pesa mais nas compras pequenas", f"O frete equivale a {_pct(row[0] * 100)} das vendas, mas chega a {_pct(row[1] * 100)} no quarto de menor valor (até {_num(row[2], 2)}).",
                    "Um custo alto em compras pequenas pode afastar o cliente antes de fechar o pedido.", "Avaliar frete mínimo, compra combinada ou incentivo para aumentar o valor por pedido.",
                    35 + min(35, row[1] * 60), "frete_pct", "A base não indica quem define o frete nem as compras que deixaram de acontecer.")


def _losses(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("status") or not context["perdidos"]:
        return None
    s = _q(roles["status"])
    items = ", ".join(_lit(item) for item in context["perdidos"])
    value = (f"sum({_q(roles['valor'])}) FILTER ({s}::VARCHAR IN ({items}))::DOUBLE, sum({_q(roles['valor'])})::DOUBLE, "
             f"count({_q(roles['valor'])}) FILTER ({s}::VARCHAR IN ({items}))") if roles.get("valor") else "NULL, NULL, 0"
    total, lost, lost_value, all_value, valued = con.execute(f"SELECT count(*), count(*) FILTER ({s}::VARCHAR IN ({items})), {value} FROM {VIEW_NAME} WHERE {context['no_periodo']}").fetchone()
    if not total or not lost:
        return None
    rate = 100 * lost / total
    # Registro perdido sem valor subestimaria a perda em dinheiro, entao o percentual nao e mostrado.
    complete = valued >= lost * 0.8
    detail = f" e {_pct(100 * lost_value / all_value)} do valor" if complete and lost_value and all_value else ""
    caveat = "" if complete or not roles.get("valor") else f"{_pct(100 * (lost - valued) / lost, 0)} dos registros perdidos não têm valor informado, então a perda em valor não foi estimada."
    return _finding("perdas", "Cancelamentos têm peso pequeno" if rate < 3 else "Cancelamentos consomem parte relevante das vendas", f"{_pct(rate)} dos registros foram perdidos{detail}.",
                    "Medir a perda evita priorizar um problema pequeno ou ignorar um grande.", "Manter o indicador em acompanhamento." if rate < 3 else "Abrir os motivos de cancelamento e atacar os mais frequentes.",
                    20 if rate < 3 else 55 + min(30, rate * 2), None, caveat)


def _categories(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("categoria"):
        return None
    c = _q(roles["categoria"])
    measure = f"sum({_q(roles['valor'])})::DOUBLE" if roles.get("valor") else "count(*)::DOUBLE"
    rows = con.execute(f"SELECT {c}::VARCHAR, {measure} v FROM {VIEW_NAME} WHERE {context['efetivos']} AND {c} IS NOT NULL GROUP BY 1 HAVING v > 0 ORDER BY v DESC").fetchall()
    if len(rows) < 5:
        return None
    total = sum(row[1] for row in rows)
    share = 100 * sum(row[1] for row in rows[:5]) / total
    names = ", ".join(row[0] for row in rows[:3])
    return _finding("categorias", "Onde está o volume de vendas", f"As 5 maiores de {len(rows)} categorias somam {_pct(share)} das vendas. As líderes são {names}.",
                    "Mostra onde uma melhoria de operação ou de oferta alcança mais vendas.", "Priorizar as ações de estoque, preço e prazo nessas categorias.", 30 + share / 3, "categoria",
                    "Em pedidos com vários itens, vale a categoria do item de maior valor.")


def _correlation(con, roles: dict, panels: list[dict]) -> dict | None:
    """Destaca a relacao mais forte do painel de correlacao, com a forca em palavras."""
    panel = next((item for item in panels if item["id"] == "n_correlacao"), None)
    if not panel:
        return None
    rows = con.execute(panel["sql"]).fetchall()
    if not rows or abs(rows[0][1]) < 0.1:
        return None
    pair, rho, _word, n = rows[0]
    word = strength(rho)
    sense = "andam no mesmo sentido" if rho > 0 else "andam em sentidos opostos"
    if roles.get("nota"):
        what = (f"Entre as medidas, a que mais acompanha a nota é {_lower(_plain(pair))}: correlação {word} de {_num(rho, 2)}, "
                f"em {_num(n)} registros. As duas {sense}.")
        others = [f"{_lower(_plain(row[0]))} ({_num(row[1], 2)})" for row in rows[1:3] if abs(row[1]) >= 0.1]
        if others:
            what += " Em seguida vêm " + " e ".join(others) + "."
        title = f"{_plain(pair)} é o que mais acompanha a nota"
    else:
        what = f"A relação mais forte é {pair}: correlação {word} de {_num(rho, 2)}, em {_num(n)} registros. As duas {sense}."
        title = "As medidas que mais andam juntas"
    why = ("Mostra onde vale investigar primeiro. Uma correlação moderada ou forte merece um teste de causa antes de virar decisão."
           if abs(rho) >= 0.3 else
           "As relações são fracas quando medidas ponto a ponto. O efeito pode estar concentrado em faixas, como atrasos longos, e aparece melhor nos gráficos por faixa.")
    item = _finding("correlacao", title, what, why, "Usar Perguntar aos dados, em Peso de cada fator, para separar o efeito de cada medida descontando as demais.",
                    40 + min(40, abs(rho) * 60), "correlacao",
                    "Spearman mede se as medidas sobem e descem juntas, mesmo sem uma reta. Correlação não prova causa.")
    item["medida"], item["rho"], item["forca"] = pair, rho, word
    return item


def build_business(con, profile: dict, roles: dict, labels: dict | None = None, currency: str = DEFAULT_CURRENCY) -> tuple[dict, list[dict]]:
    """Retorna a leitura executiva e os paineis que a comprovam."""
    context = _context(con, roles)
    currency = currency if currency in CURRENCIES else DEFAULT_CURRENCY
    panels = build_panels(roles, context, labels, currency, profile)
    found: list[dict] = []
    for rule in (_trend, _concentration, _repeat, _freight, _losses, _categories):
        try:
            item = rule(con, roles, context)
        except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
            item = None
        if item:
            found.append(item)
    try:
        found.extend(_delay(con, roles, context))
    except Exception:
        pass
    try:
        item = _correlation(con, roles, panels)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        item = None
    delay = next((entry for entry in found if entry["id"] == "atraso_nota"), None)
    if item and delay and item.pop("medida") in DELAY_MEASURES:
        # Mesma historia: a correlacao entra na conclusao do atraso, que o gestor le primeiro.
        note = ": poucos pedidos atrasam, mas os que atrasam perdem muita nota" if abs(item["rho"]) < 0.5 else ""
        delay["o_que"] += f" A correlação de Spearman entre atraso e nota é {item['forca']} ({_num(item['rho'], 2)}){note}."
        delay["painel_correlacao"] = "n_correlacao"
    elif item:
        item.pop("medida", None)
        found.append({key: value for key, value in item.items() if key not in ("rho", "forca")})
    found.sort(key=lambda item: (-item["impacto"], item["id"]))
    ids = {panel["id"] for panel in panels}
    for item in found:
        if item["painel"] not in ids:
            item["painel"] = None
    limits = []
    period = context["periodo"]
    if period and period["meses_excluidos"]:
        limits.append(f"{period['linhas_excluidas']} registros de {len(period['meses_excluidos'])} meses incompletos ficaram fora das conclusões.")
    if context["perdidos"]:
        limits.append("Faturamento, ticket e prazos desconsideram registros cancelados ou indisponíveis.")
    if any(name.endswith("_principal") for name in roles.values()):
        limits.append("Em registros com vários itens, categoria, produto e vendedor são os do item de maior valor.")
    missing = [ROLES[role] for role in ("valor", "data_evento", "cliente") if role not in roles]
    if missing:
        limits.append("Não foi possível calcular tudo porque faltam colunas de: " + ", ".join(missing) + ".")
    limits.append("As ações são sugestões para validação e não provam relação de causa.")
    return {"versao": BUSINESS_VERSION, "moeda": currency, "moedas": CURRENCIES, "papeis": roles, "rotulos_papeis": ROLES, "periodo": period, "conclusoes": found, "limites": limits, "indicadores": [panel["id"] for panel in panels if panel["tipo"] == "indicador"]}, panels
