"""Leitura de negocio: papeis das colunas, indicadores e conclusoes para o gestor.

Tudo vem de regras fixas e consultas SQL visiveis, sem IA. Um indicador so existe quando
as colunas necessarias existem. As acoes sao sugestoes a validar, nunca afirmacoes de causa.
"""

from __future__ import annotations

import math
import re
import statistics
from datetime import date

from scipy import stats as scipy_stats

from . import estatistica as est
from . import formato
from . import carteira, projecao, termos
from .analysis import is_additive
from .cleaning import DERIVED_VALUE
from .connectors import VIEW_NAME
from .correlacao import matrix_sql, strength, target_sql
from .indicadores import MARGIN_CAPTION, between, compose, mean_margin, share_margin, windows

MIN_EDGE_SHARE = 0.10
STRAY_SHARE = 0.01
MAX_NEGATIVE_SHARE = 0.05
MIN_GROUP = 30
MIN_REGION_SHARE = 0.005
MIN_MONTHS_TREND = 6
DELAY_MEASURES = ("Entrega atrasada (1 = sim)", "Dias além do prazo")
CORRELATION_CAPTION = "Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa."
RECENT_MONTHS = 8
STABLE_SLOPE = 1.0
LOST_STATUS = re.compile(r"cancel|unavailable|indispon|estorn|recusad|denied|devolvid|refund|rejeitad", re.IGNORECASE)
# Sobe quando as regras mudam, para analises antigas ganharem os indicadores novos na proxima execucao.
BUSINESS_VERSION = 7
SELLER_CAPTION = ("Vendedores ordenados do que mais vende para o que menos vende. Cada barra mostra quanto do total vem daquela faixa: "
                  "se os 10% maiores fazem a maior parte, o resultado depende de poucos.")
# O simbolo aparece antes dos valores no painel e no relatorio. A ordem e a da lista na tela.
CURRENCIES = {
    "R$": "Real (R$)", "US$": "Dólar americano (US$)", "€": "Euro (€)", "£": "Libra esterlina (£)",
    "C$": "Dólar canadense (C$)", "A$": "Dólar australiano (A$)", "CHF": "Franco suíço (CHF)",
    "¥": "Iene japonês (¥)", "CN¥": "Yuan chinês (CN¥)",
    "AR$": "Peso argentino (AR$)", "CLP$": "Peso chileno (CLP$)", "COL$": "Peso colombiano (COL$)",
    "MX$": "Peso mexicano (MX$)", "UY$": "Peso uruguaio (UY$)", "S/": "Sol peruano (S/)", "Gs": "Guarani paraguaio (Gs)",
    "": "Sem moeda",
}
DEFAULT_CURRENCY = "R$"
MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
ENTITY_WORDS = {"produto": "produtos", "categoria": "categorias"}

ROLES = {
    "valor": "Valor de venda", "frete": "Frete", "nota": "Nota ou avaliação", "pedido": "Pedido ou transação", "cliente": "Cliente",
    "vendedor": "Vendedor ou fornecedor", "produto": "Produto", "categoria": "Categoria", "regiao": "Estado ou região", "status": "Situação",
    "data_evento": "Data da venda", "data_entrega": "Data da entrega", "data_prometida": "Data prometida", "comentario": "Comentário ou texto livre",
    "peso": "Peso amostral (pesquisas)",
}
ROLE_CLASSES = {
    "valor": {"metrica"}, "frete": {"metrica"}, "nota": {"metrica", "dimensao"}, "pedido": {"identificador"}, "cliente": {"identificador"},
    "vendedor": {"identificador"}, "produto": {"identificador"}, "categoria": {"dimensao", "texto"}, "regiao": {"dimensao"}, "status": {"dimensao"},
    "data_evento": {"temporal"}, "data_entrega": {"temporal"}, "data_prometida": {"temporal"}, "comentario": {"texto", "dimensao"},
    "peso": {"metrica"},
}
FREIGHT = re.compile(r"(^|_)(frete|freight)($|_)", re.IGNORECASE)
UNIT_PRICE = re.compile(r"(^|_)(preco|price)($|_)", re.IGNORECASE)
PATTERNS = {
    "valor": [r"(^|_)(price|preco|receita|revenue|faturamento|gmv|sales)($|_)", r"(^|_)(valor|value|amount|montante|total)($|_)"],
    "frete": [FREIGHT.pattern],
    "nota": [r"(^|_)(review_score|score|rating|nota|avaliacao|satisfacao)($|_)"],
    "pedido": [r"(^|_)(order|pedido|venda|transacao)_(id|codigo|cod)($|_)", r"(^|_)(id|codigo|cod)_(order|pedido|venda|transacao)($|_)",
               r"(^|_)(invoice|invoice_no|invoice_id|fatura|cupom|cupom_fiscal|receipt)($|_)"],
    "cliente": [r"(customer|cliente).*unique|unique.*(customer|cliente)", r"(^|_)(customer|cliente|cpf)(_id|_codigo|_cod|$|_)"],
    "vendedor": [r"(^|_)(seller|vendedor|lojista|fornecedor|supplier)(_id|_codigo|_cod|$|_)"],
    "produto": [r"(^|_)(product|produto|sku)(_id|_codigo|_cod|$|_)"],
    "categoria": [r"(^|_)(category|categoria|segmento)($|_)"],
    "regiao": [r"(customer|cliente).*(state|uf|estado|regiao)", r"(^|_)(uf|estado|state|regiao|region)($|_)"],
    "status": [r"(^|_)(status|situacao)($|_)"],
    "data_evento": [r"(purchase|compra|emissao|venda)", r"(^|_)(order|pedido)_(date|data)($|_)"],
    "data_entrega": [r"delivered_customer|data_entrega|entrega_real|entregue|delivery_date"],
    "data_prometida": [r"estimated|previst|prometid|expected|(^|_)due($|_)"],
    # So nomes explicitos de pesquisa: "peso" sozinho costuma ser peso em quilos.
    "peso": [r"(^|_)(peso_amostral|pesos_amostrais|fator_(de_)?expansao|sample_weight|survey_weight|peso_(pessoa|domicilio|final|calibrado)|pesofinal|wgtp?)($|_)"],
    "comentario": [r"(comment|comentario).*(message|mensagem|texto|text)", r"(review|resenha|avaliacao|opiniao|feedback).*(text|texto|body|corpo|descricao)",r"(^|_)(comment|comentario|comentarios|mensagem|message|feedback|opiniao|observacao|observacoes)($|_)"],
}
EXCLUDE = {
    "valor": FREIGHT, "pedido": re.compile(r"item", re.IGNORECASE), "nota": re.compile(r"fiscal", re.IGNORECASE),
    "regiao": re.compile(r"seller|vendedor|geolocation|fornecedor|civil", re.IGNORECASE),
    "data_entrega": re.compile(r"estimated|previst|carrier|limit", re.IGNORECASE),
    "data_evento": re.compile(r"estimated|previst|deliver|entrega|limit|review", re.IGNORECASE),
    "cliente": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "vendedor": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "produto": re.compile(r"categor|name|lenght|length|weight|height|width|photos", re.IGNORECASE),
}
# "Total" sozinho pode ser contagem: total de pedidos especiais, de noites, de hospedes.
COUNT_TOTAL = re.compile(r"(^|_)total(_of|_de)?_|(^|_)(requests?|pedidos|count|contagem|qtd|quantidade|quantity|numero|number|nights|noites|guests|hospedes|adults|adultos|children|criancas|babies|days|dias|vezes|times|itens|items|votos|votes)($|_)", re.IGNORECASE)
MONEY_WORD = re.compile(r"(^|_)(valor|value|amount|montante|preco|price|receita|revenue|faturamento|sales|vendas|custo|cost|fare|pago|paid|gmv)($|_)", re.IGNORECASE)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _lit(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _num(value: float, digits: int = 0) -> str:
    return formato.numero(value, digits)


def _pct(value: float, digits: int = 1) -> str:
    """O valor ja chega em pontos percentuais aqui, diferente de `insights._pct`."""
    return formato.percentual(value, digits)


def _large(value: float) -> str:
    size = abs(value)
    for limit, word in ((1e9, "bilhões"), (1e6, "milhões"), (1e3, "mil")):
        if size >= limit:
            return f"{_num(value / limit, 1)} {word}"
    return _num(value, 2)


def _month(text: str) -> str:
    return f"{MONTHS[int(text[5:7]) - 1]}/{text[:4]}"


def _usable(column: dict, role: str, rows: int = 0) -> bool:
    if column["classe"] not in ROLE_CLASSES[role] or not column["distintos"]:
        return False
    if role in {"valor", "frete"}:
        # Poucos negativos sao estornos e devolucoes. Muitos indicam saldo, e nao venda.
        filled = max(rows - column.get("nulos", 0), 1)
        negatives = (column["estatisticas"].get("negativos") or 0) if (column["estatisticas"].get("min") or 0) < 0 else 0
        if not is_additive(column["nome"]) or (negatives and (not rows or negatives / filled > MAX_NEGATIVE_SHARE)):
            return False
    if role == "nota":
        values = column["estatisticas"]
        return values.get("min") is not None and 0 <= values["min"] and values["max"] <= 10
    if role.startswith("data_"):
        # Uma data igual em todas as linhas, como a data de geracao do arquivo, e metadado e nao evento.
        return column["tipo"].startswith(("DATE", "TIMESTAMP")) and column["distintos"] > 1
    return True


def detect_roles(profile: dict) -> dict:
    """Sugere o papel de cada coluna pelo nome e pela classe. O analista pode corrigir."""
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    found: dict[str, str] = {}
    for role, patterns in PATTERNS.items():
        for pattern in patterns:
            options = [c for c in columns if _usable(c, role, profile.get("linhas") or 0) and re.search(pattern, c["nome"], re.IGNORECASE)
                       and not (role in EXCLUDE and EXCLUDE[role].search(c["nome"]))
                       and not (role == "valor" and COUNT_TOTAL.search(c["nome"]) and not MONEY_WORD.search(c["nome"]))]
            if options:
                found[role] = min(options, key=lambda c: c["taxa_nulos"])["nome"]
                break
    if "data_evento" not in found:
        dates = [c for c in columns if _usable(c, "data_evento") and not EXCLUDE["data_evento"].search(c["nome"])]
        if dates:
            found["data_evento"] = min(dates, key=lambda c: c["taxa_nulos"])["nome"]
    # Preco x quantidade calculado na higienizacao e o valor de venda da linha.
    derived = next((c for c in columns if c["nome"] == "valor_total_calculado" and _usable(c, "valor", profile.get("linhas") or 0)), None)
    if derived:
        found["valor"] = derived["nome"]
    # Sem pedido ou transacao, preco e uma observacao (pesquisa, anuncio) e nao uma venda a somar.
    if found.get("valor") and is_unit_price(found["valor"], profile):
        del found["valor"]
    return found


def is_unit_price(name: str, profile: dict) -> bool:
    """Preco so vira receita quando existe um pedido ou transacao na mesma base."""
    if not UNIT_PRICE.search(name):
        return False
    return not any(c["classe"] == "identificador" and any(re.search(pattern, c["nome"], re.IGNORECASE) for pattern in PATTERNS["pedido"])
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
        if role in {"valor", "frete", "nota", "peso"} and column["estatisticas"].get("min") is None:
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
    # Datas erradas soltas (um registro em 2009 numa base de 2024) puxam a mediana para baixo.
    # Por isso a ponta tambem cai quando tem menos de 1% do maior mes.
    limit = max(statistics.median(row[1] for row in rows) * MIN_EDGE_SHARE, max(row[1] for row in rows) * STRAY_SHARE)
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
    months = (year - int(first[:4])) * 12 + month - int(first[5:7]) + 1
    return {
        "inicio": f"{first}-01", "fim": stop.isoformat(), "rotulo": _month(first) if first == last else f"{_month(first)} a {_month(last)}", "meses": months,
        "primeiro_dado": rows[0][2].isoformat(), "ultimo_dado": rows[-1][3].isoformat(),
        "meses_excluidos": [row[0] for index, row in enumerate(rows) if index < start or index > end],
        "linhas_excluidas": sum(row[1] for index, row in enumerate(rows) if index < start or index > end),
    }


def period_filter(date_column: str, period: dict | None) -> str:
    if not period:
        return "TRUE"
    d = _q(date_column)
    return f"{d} >= DATE {_lit(period['inicio'])} AND {d} < DATE {_lit(period['fim'])}"


MONTH_TEXT = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def chosen_period(con, date_column: str, chosen: dict) -> dict:
    """Periodo escolhido pelo analista, de um mes inicial a um final, inclusive."""
    start, end = str(chosen.get("inicio") or ""), str(chosen.get("fim") or "")
    if not MONTH_TEXT.match(start) or not MONTH_TEXT.match(end) or start > end:
        raise ValueError("Escolha o mês inicial e o final no formato AAAA-MM.")
    d = _q(date_column)
    rows = con.execute(
        f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') m, count(*), min({d})::DATE, max({d})::DATE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    inside = [row for row in rows if start <= row[0] <= end]
    if not inside:
        raise ValueError("Não há dados no período escolhido.")
    year, month = int(end[:4]), int(end[5:7])
    stop = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    months = (year - int(start[:4])) * 12 + month - int(start[5:7]) + 1
    outside = [row for row in rows if not start <= row[0] <= end]
    return {
        "inicio": f"{start}-01", "fim": stop.isoformat(), "rotulo": f"{_month(start)} a {_month(end)}", "meses": months,
        "primeiro_dado": rows[0][2].isoformat(), "ultimo_dado": rows[-1][3].isoformat(), "manual": True,
        "meses_excluidos": [row[0] for row in outside], "linhas_excluidas": sum(row[1] for row in outside),
        # Mes escolhido com volume muito abaixo dos demais costuma estar incompleto.
        "meses_fracos": [row[0] for row in inside if row[1] < statistics.median(item[1] for item in inside) * MIN_EDGE_SHARE],
        # Meses escolhidos sem nenhum dado: o periodo pedido vai alem do que a base tem.
        "meses_sem_dados": [m for m in _months_between(start, end) if m not in {row[0] for row in inside}],
    }


def _months_between(start: str, end: str) -> list[str]:
    year, month = int(start[:4]), int(start[5:7])
    out = []
    while f"{year:04d}-{month:02d}" <= end:
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _context(con, roles: dict, chosen: dict | None = None) -> dict:
    if roles.get("data_evento") and chosen:
        period = chosen_period(con, roles["data_evento"], chosen)
    else:
        period = complete_period(con, roles["data_evento"]) if roles.get("data_evento") else None
    in_period = period_filter(roles["data_evento"], period) if period else "TRUE"
    lost: list[str] = []
    if roles.get("status"):
        s = _q(roles["status"])
        lost = [row[0] for row in con.execute(f"SELECT DISTINCT {s}::VARCHAR FROM {VIEW_NAME} WHERE {s} IS NOT NULL ORDER BY 1 LIMIT 200").fetchall() if LOST_STATUS.search(row[0])]
    conditions = []
    if lost:
        conditions.append(f"({_q(roles['status'])}::VARCHAR IS NULL OR {_q(roles['status'])}::VARCHAR NOT IN ({', '.join(_lit(item) for item in lost)}))")
    if roles.get("valor"):
        conditions.append(f"{_q(roles['valor'])} IS NOT NULL")
    context = {"periodo": period, "no_periodo": in_period, "perdidos": lost, "efetivos": " AND ".join([in_period, *conditions])}
    # Mesmas condicoes em outra janela de datas, para comparar os meses recentes com os de referencia.
    window = windows(period) if roles.get("data_evento") else None
    if window:
        d = _q(roles["data_evento"])
        context["janelas"] = {"rotulo": window["rotulo"], **{key: " AND ".join([between(d, *window[key]), *conditions]) for key in ("recente", "anterior")}}
    return context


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
    used = {roles.get(role) for role in ("nota", "valor", "frete", "peso")}
    for role in ("valor", "frete"):
        # O valor calculado (preco x quantidade) anda junto com as proprias fontes por construcao.
        if roles.get(role) and roles[role] != DERIVED_VALUE:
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
                 profile: dict | None = None, themes: list[dict] | None = None) -> list[dict]:
    """Cada indicador e grafico e uma consulta que o auditor pode ler e reexecutar."""
    labels = labels or {}
    w, base = context["efetivos"], f"FROM {VIEW_NAME} WHERE {context['efetivos']}"
    value = _q(roles["valor"]) if roles.get("valor") else None
    order = f"count(DISTINCT {_q(roles['pedido'])})" if roles.get("pedido") else "count(*)"
    unit = "pedidos" if roles.get("pedido") else "registros"
    lost = " Exclui cancelados e indisponíveis." if context.get("perdidos") else ""
    janelas = context.get("janelas") or {}

    def indicator(key: str, title: str, make, prefix: str = "", suffix: str = "", caption: str = "", better: str = "maior", margin: bool = False) -> dict:
        """Indicador do periodo inteiro, mais a comparacao dos meses recentes quando ha meses suficientes."""
        panel = _panel(key, title, "indicador", compose(make, w, janelas.get("recente"), janelas.get("anterior")), prefix, suffix,
                       f"{caption} {MARGIN_CAPTION}" if margin else caption)
        panel.setdefault("visual", {})["melhor"] = better
        if janelas:
            panel["visual"]["comparacao"] = janelas["rotulo"]
        return panel

    panels = [indicator("pedidos", "Pedidos efetivos" if roles.get("pedido") else "Registros efetivos", lambda where: f"SELECT {order} AS valor FROM {VIEW_NAME} WHERE {where}",
                        suffix=unit, caption=f"Quantidade de {unit} distintos no período.{lost}" if roles.get("pedido") else f"Quantidade de registros no período.{lost}")]
    if value:
        source = _lower(labels.get(roles["valor"], roles["valor"]))
        freight_note = ", sem frete" if roles.get("frete") else ""
        if roles.get("pedido"):
            orders = _q(roles["pedido"])
            ticket = lambda where: (f"SELECT round(avg(v), 2) AS valor, {mean_margin('v')} AS margem FROM "
                                    f"(SELECT {orders} AS k, sum({value})::DOUBLE AS v FROM {VIEW_NAME} WHERE {where} AND {orders} IS NOT NULL GROUP BY 1) o")
        else:
            ticket = lambda where: f"SELECT round(avg({value}), 2) AS valor, {mean_margin(value)} AS margem FROM {VIEW_NAME} WHERE {where}"
        # Sem frete, o nome diz isso: quem compara com o valor pago nao confunde os dois totais.
        panels += [indicator("vendas", "Faturamento no período (sem frete)" if roles.get("frete") else "Faturamento no período", lambda where: f"SELECT sum({value}) AS valor FROM {VIEW_NAME} WHERE {where}", prefix=currency,
                             caption=f"Soma de {source}{freight_note}. É valor em dinheiro, não quantidade."),
                   indicator("ticket", "Ticket médio por pedido" if roles.get("pedido") else "Valor médio por registro", ticket, prefix=currency,
                             caption=f"Faturamento dividido pelo número de {unit}{freight_note}.", margin=True)]
    if value and roles.get("frete"):
        freight = _q(roles["frete"])
        panels.append(indicator("frete_pct", "Frete sobre o faturamento",
                                lambda where: f"SELECT round(100.0 * sum({freight}) / nullif(sum({value}), 0), 1) AS valor FROM {VIEW_NAME} WHERE {where}",
                                suffix="%", caption="Frete somado dividido pelo faturamento.", better="menor"))
    if roles.get("cliente"):
        client = _q(roles["cliente"])
        panels.append(indicator("clientes", "Clientes", lambda where: f"SELECT count(DISTINCT {client}) AS valor FROM {VIEW_NAME} WHERE {where}",
                                suffix="clientes", caption="Clientes distintos que compraram no período."))
        if roles.get("pedido"):
            orders = _q(roles["pedido"])
            repeat = lambda where: (f"SELECT round(100.0 * count(*) FILTER (n >= 2) / count(*), 1) AS valor, {share_margin('count(*) FILTER (n >= 2)', 'count(*)')} AS margem "
                                    f"FROM (SELECT {client} AS k, count(DISTINCT {orders}) AS n FROM {VIEW_NAME} WHERE {where} AND {client} IS NOT NULL GROUP BY 1) c")
            panels.append(indicator("recompra", "Clientes que compraram mais de uma vez", repeat, suffix="%",
                                    caption="Percentual dos clientes com dois pedidos ou mais.", margin=True))
    delivery = _delivery_sql(roles)
    if delivery:
        delivered, days, late = delivery
        panels.append(indicator("prazo", "Prazo de entrega (mediana)", lambda where: f"SELECT median({days}) AS valor FROM {VIEW_NAME} WHERE {where} AND {delivered} IS NOT NULL",
                                suffix="dias", caption="Dias corridos da compra até a entrega. Metade dos pedidos chega antes disso.", better="menor"))
        if late:
            panels.append(indicator("atraso", "Entregas com atraso",
                                    lambda where: (f"SELECT round(100.0 * count(*) FILTER ({late}) / nullif(count(*), 0), 1) AS valor, "
                                                   f"{share_margin(f'count(*) FILTER ({late})', 'count(*)')} AS margem FROM {VIEW_NAME} WHERE {where} AND {delivered} IS NOT NULL"),
                                    suffix="%", caption="Percentual das entregas feitas depois da data prometida.", better="menor", margin=True))
    if roles.get("nota"):
        stats = next((c["estatisticas"] for c in (profile or {}).get("detalhe_colunas", []) if c["nome"] == roles["nota"]), {})
        top = stats.get("max")
        scale = f"de {_num(top)}" if isinstance(top, (int, float)) and top in (5, 10, 100) else ""
        score = _q(roles["nota"])
        panels.append(indicator("nota", "Nota média", lambda where: f"SELECT round(avg({score}), 2) AS valor, {mean_margin(score)} AS margem FROM {VIEW_NAME} WHERE {where}",
                                suffix=scale, caption="Média das avaliações dadas pelos clientes.", margin=True))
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
                                 f"SELECT {r}::VARCHAR AS categoria, round(100.0 * count(*) FILTER ({delivery[2]}) / count(*), 1) AS atraso_pct, count(*) AS registros {base} AND {delivery[0]} IS NOT NULL AND {r} IS NOT NULL GROUP BY 1 HAVING count(*) >= {minimum} ORDER BY 2 DESC LIMIT 30"))
    if delivery and delivery[2] and roles.get("nota"):
        promised = _q(roles["data_prometida"])
        gap = f"date_diff('day', {promised}::DATE, {delivery[0]}::DATE)"
        band = (f"CASE WHEN {gap} <= 0 THEN '1. No prazo' WHEN {gap} <= 3 THEN '2. 1 a 3 dias de atraso' WHEN {gap} <= 7 THEN '3. 4 a 7 dias de atraso' "
                f"WHEN {gap} <= 14 THEN '4. 8 a 14 dias de atraso' ELSE '5. 15 dias ou mais' END")
        panels.append(_panel("atraso_nota", "Nota média por faixa de atraso", "coluna",
                             f"SELECT {band} AS categoria, round(avg({_q(roles['nota'])}), 2) AS nota_media, count(*) AS registros {base} AND {delivery[0]} IS NOT NULL AND {_q(roles['nota'])} IS NOT NULL GROUP BY 1 ORDER BY 1"))
    if roles.get("vendedor"):
        # Grafico da conclusao de concentracao: mesma regra de corte dos 10% maiores.
        seller = _q(roles["vendedor"])
        panels.append({**_panel("vendedores", f"{label} por faixa de vendedores, dos maiores para os menores (% do total)", "coluna",
                                f"WITH v AS (SELECT {seller} AS k, {measure}::DOUBLE AS v {base} AND {seller} IS NOT NULL GROUP BY 1 HAVING v > 0), "
                                "r AS (SELECT v, row_number() OVER (ORDER BY v DESC) AS n, count(*) OVER () AS t FROM v) "
                                "SELECT CASE WHEN n <= greatest(1, floor(t * 0.1 + 0.5)) THEN '1. 10% maiores' WHEN n <= floor(t * 0.3 + 0.5) THEN '2. Do 11% ao 30%' "
                                "WHEN n <= floor(t * 0.6 + 0.5) THEN '3. Do 31% ao 60%' ELSE '4. Os 40% menores' END AS categoria, "
                                "count(*) AS vendedores, round(100.0 * sum(v) / sum(sum(v)) OVER (), 1) AS percentual FROM r GROUP BY 1 ORDER BY 1"),
                       "visual": {"y": "percentual", "rotulos": True, "sufixo": "%", "legenda": SELLER_CAPTION}})
    if roles.get("status") and context.get("perdidos"):
        status = _q(roles["status"])
        panels.append({**_panel("status", "Registros por situação (% do total)", "barra",
                                f"SELECT {status}::VARCHAR AS categoria, count(*) AS registros, round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percentual "
                                f"FROM {VIEW_NAME} WHERE {context['no_periodo']} AND {status} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15"),
                       "visual": {"y": "percentual", "rotulos": True, "sufixo": "%", "legenda": "Situações consideradas perdidas: " + ", ".join(context["perdidos"][:6]) + "."}})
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
    money = {"prefixo": currency} if currency else {}
    if value:
        entity = next((role for role in ("produto", "categoria") if roles.get(role)), None)
        if entity:
            name = ENTITY_WORDS[entity]
            e = _q(roles[entity])
            panels.append({**_panel("abc", f"Curva ABC de {name}: % do faturamento por classe", "coluna", carteira.abc_sql(e, value, w)),
                           "visual": {"y": "percentual", "rotulos": True, "legenda": carteira.ABC_CAPTION, **money}})
            panels.append({**_panel("pareto", f"Concentração do faturamento: % acumulado por % dos {name}", "linha", carteira.pareto_sql(e, value, w)),
                           "visual": {"legenda": carteira.PARETO_CAPTION}})
        if roles.get("cliente") and roles.get("pedido") and roles.get("data_evento"):
            panels.append({**_panel("rfm", "Clientes por segmento de recência, frequência e valor (% dos clientes)", "barra",
                                    carteira.rfm_sql(_q(roles["cliente"]), _q(roles["pedido"]), _q(roles["data_evento"]), value, w)),
                           "visual": {"y": "percentual", "rotulos": True, "legenda": carteira.RFM_CAPTION, **money}})
        if roles.get("data_evento") and context.get("periodo"):
            forecast = projecao.projection_sql(_q(roles["data_evento"]), f"sum({value})", w, context["periodo"]["meses"])
            if forecast:
                panels.append({**_panel("projecao", f"{money_label}: realizado e projeção dos próximos {projecao.HORIZON} meses", "linha", forecast),
                               "visual": {"series": projecao.SERIES, "legenda": projecao.CAPTION, **money}})
    if roles.get("comentario") and themes:
        comment = _q(roles["comentario"])
        score = _q(roles["nota"]) if roles.get("nota") else None
        panels.append({**_panel("termos", "Temas citados nos comentários (% dos comentários)", "barra", termos.summary_sql(comment, w, themes, score)),
                       "visual": {"y": "percentual", "rotulos": True, "legenda": termos.CAPTION}})
        panels.append({**_panel("termos_variantes", "Palavras encontradas em cada tema", "tabela", termos.variants_sql(comment, w, themes)),
                       "visual": {"legenda": termos.VARIANTS_CAPTION}})
    return panels


def _finding(key: str, title: str, what: str, why: str, action: str, impact: float, panel: str | None, caveat: str = "") -> dict:
    return {"id": key, "titulo": title, "o_que": what, "por_que": why, "acao": action, "impacto": round(min(100, max(0, impact))), "painel": f"n_{panel}" if panel else None, "limite": caveat}


def _trend(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("data_evento"):
        return None
    d = _q(roles["data_evento"])
    measure, label = (f"sum({_q(roles['valor'])})::DOUBLE", "As vendas") if roles.get("valor") else ("count(*)::DOUBLE", "Os registros")
    rows = con.execute(f"SELECT strftime(date_trunc('month', {d}), '%Y-%m'), {measure} FROM {VIEW_NAME} WHERE {context['efetivos']} GROUP BY 1 ORDER BY 1").fetchall()
    if len(rows) < MIN_MONTHS_TREND:
        return None
    recent = rows[-min(RECENT_MONTHS, len(rows)):]
    # Com sazonalidade confirmada (24 meses ou mais), cada mes e dividido pelo fator da sua epoca do ano:
    # a alta de novembro e dezembro nao pode parecer tendencia.
    factors = est.seasonal_factors([row[1] or 0.0 for row in rows], [int(row[0][5:7]) for row in rows])
    values = [row[1] / factors[int(row[0][5:7])] if factors else row[1] for row in recent]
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
        return _finding("tendencia", f"{label} estão em {word}", f"De {window}, a variação típica foi de {_num(slope, 1)}% ao mês"
                        + (", descontada a sazonalidade." if factors else "."),
                        "A direção recente é o melhor sinal do resultado dos próximos meses.",
                        "Identificar os grupos que mais explicam o movimento antes de ajustar metas." if slope > 0 else "Abrir a queda por categoria, região e vendedor para localizar a origem.",
                        75 if slope < 0 else 55, "mensal")
    context_text = f" Antes disso, o patamar havia subido {_pct(grew * 100, 0)}." if grew and grew >= 0.3 else ""
    return _finding("tendencia", f"{label} pararam de crescer" if grew and grew >= 0.3 else f"{label} estão estáveis",
                    f"De {window}, não há tendência estatística de alta ou queda (inclinação estimada de {_num(slope, 1)}% ao mês, sem confirmação"
                    f"{', descontada a sazonalidade' if factors else ''}).{context_text}",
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
    top = max(1, math.floor(len(values) * 0.1 + 0.5))
    share = 100 * sum(values[:top]) / sum(values)
    if share < 40:
        return None
    return _finding("concentracao", "O resultado depende de poucos vendedores", f"Os {_num(top)} maiores ({_pct(10, 0)} de {_num(len(values))}) respondem por {_pct(share)} das vendas.",
                    "A perda de um grupo pequeno teria efeito direto no resultado total.", "Criar acompanhamento dos maiores vendedores e um plano para desenvolver a faixa intermediária.",
                    35 + share / 2, "vendedores", "Quando um pedido tem mais de um vendedor, vale o do item de maior valor.")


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
                    20 if rate < 3 else 55 + min(30, rate * 2), "status", caveat)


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
    # Sem coluna de valor, a contagem e de registros, e nao de vendas.
    what = "das vendas" if roles.get("valor") else "dos registros"
    return _finding("categorias", "Onde está o volume de vendas" if roles.get("valor") else "Onde está o volume de registros",
                    f"As 5 maiores de {len(rows)} categorias somam {_pct(share)} {what}. As líderes são {names}.",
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
    band = est.spearman_ci(rho, n)
    margin = (f" Com 95% de confiança, a correlação fica entre {_num(band[0], 2)} e {_num(band[1], 2)}"
              + (", ainda na mesma faixa de força." if strength(band[0]) == strength(band[1]) == word else ".")) if band else ""
    if roles.get("nota"):
        what = (f"Entre as medidas, a que mais acompanha a nota é {_lower(_plain(pair))}: correlação {word} de {_num(rho, 2)}, "
                f"em {_num(n)} registros. As duas {sense}.{margin}")
        others = [f"{_lower(_plain(row[0]))} ({_num(row[1], 2)})" for row in rows[1:3] if abs(row[1]) >= 0.1]
        if others:
            what += " Em seguida vêm " + " e ".join(others) + "."
        title = f"{_plain(pair)} é o que mais acompanha a nota"
    else:
        what = f"A relação mais forte é {pair}: correlação {word} de {_num(rho, 2)}, em {_num(n)} registros. As duas {sense}.{margin}"
        title = "As medidas que mais andam juntas"
    why = ("Mostra onde vale investigar primeiro. Uma correlação moderada ou forte merece um teste de causa antes de virar decisão."
           if abs(rho) >= 0.3 else
           "As relações são fracas quando medidas ponto a ponto. O efeito pode estar concentrado em faixas, como atrasos longos, e aparece melhor nos gráficos por faixa.")
    item = _finding("correlacao", title, what, why, "Usar Perguntar aos dados, em Peso de cada fator, para separar o efeito de cada medida descontando as demais.",
                    40 + min(40, abs(rho) * 60), "correlacao",
                    "Spearman mede se as medidas sobem e descem juntas, mesmo sem uma reta. Correlação não prova causa.")
    item["medida"], item["rho"], item["forca"] = pair, rho, word
    return item


def _rows(con, panels: list[dict], panel_id: str) -> list[tuple]:
    panel = next((item for item in panels if item["id"] == panel_id), None)
    return con.execute(panel["sql"]).fetchall() if panel else []


def _money(value: float, currency: str) -> str:
    return f"{currency} {_large(value)}".strip()


def _abc(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = {row[0]: row for row in _rows(con, panels, "n_abc")}
    a, c = rows.get("Classe A"), rows.get("Classe C")
    total = sum(row[1] for row in rows.values())
    if not a or total < 20:
        return None
    name = ENTITY_WORDS["produto" if roles.get("produto") else "categoria"]
    what = f"{_pct(a[2])} dos {name} ({_num(a[1])} de {_num(total)}) fazem {_pct(a[4])} do faturamento."
    if c:
        what += f" A classe C reúne {_pct(c[2])} dos {name} e só {_pct(c[4])} do faturamento."
    return _finding("abc", f"Poucos {name} concentram o faturamento" if a[2] <= 30 else f"O faturamento está espalhado entre muitos {name}", what,
                    "Mostra onde falta de estoque, atraso ou preço errado custam mais caro.",
                    f"Garantir estoque e prazo dos {name} da classe A e revisar a utilidade dos itens da classe C.",
                    35 + max(0, 30 - a[2]), "abc", "Considera o faturamento do período, sem margem de lucro nem custo de estoque.")


def _repurchase_gap(con, roles: dict, context: dict, horizon: int) -> tuple[float, float] | None:
    """Intervalo tipico entre duas compras seguidas do mesmo cliente: a regua para dizer que alguem nao voltou."""
    client, order, when = _q(roles["cliente"]), _q(roles["pedido"]), _q(roles["data_evento"])
    try:
        row = con.execute(
            f"WITH o AS (SELECT {client}::VARCHAR AS k, {order}::VARCHAR AS p, min({when})::DATE AS d FROM {VIEW_NAME} "
            f"WHERE {context['efetivos']} AND {client} IS NOT NULL AND {when} IS NOT NULL GROUP BY 1, 2), "
            "g AS (SELECT date_diff('day', lag(d) OVER (PARTITION BY k ORDER BY d, p), d) AS dias FROM o) "
            f"SELECT median(dias)::DOUBLE, count(*), 100.0 * avg((dias <= {int(horizon)})::INTEGER) FROM g WHERE dias IS NOT NULL").fetchone()
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        return None
    if not row or row[0] is None or row[1] < 30:
        return None
    return row[0], row[2]


def _rfm(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = {row[0]: row for row in _rows(con, panels, "n_rfm")}
    total = sum(row[1] for row in rows.values())
    lost = rows.get(carteira.SEGMENTS[4])
    # Um grupo minusculo nao merece uma conclusao propria.
    if total < 100 or not lost or (lost[2] < 5 and lost[4] < 5):
        return None
    loyal = sum(rows[key][1] for key in carteira.SEGMENTS[:2] if key in rows)
    what = (f"{_num(lost[1])} clientes ({_pct(lost[2])}) gastaram muito, compraram uma vez e não voltam há cerca de {_num(lost[5])} dias. "
            f"Eles somam {_pct(lost[4])} do faturamento. Só {_pct(100 * loyal / total)} dos clientes compraram duas vezes ou mais.")
    gap = _repurchase_gap(con, roles, context, lost[5]) if lost[5] is not None else None
    if gap:
        typical, share = gap
        relation = "bem acima do" if lost[5] >= 2 * typical else "acima do" if lost[5] > typical else "ainda dentro do"
        what += (f" Quem volta costuma voltar em {_num(typical)} dias (mediana entre duas compras seguidas), e {_pct(share)} das recompras "
                 f"acontecem em até {_num(lost[5])} dias: a ausência desse grupo está {relation} ritmo normal de recompra.")
    return _finding("rfm", "Clientes de alto valor não voltaram", what,
                    "Trazer de volta quem já gastou muito costuma custar menos do que conquistar um cliente novo.",
                    "Testar uma ação de reativação com esse grupo e medir o retorno contra um grupo sem contato.",
                    40 + min(30, lost[4]), "rfm", "Depende de o identificador do cliente representar a mesma pessoa ao longo do tempo.")


def _seasonal_projection(con, roles: dict, context: dict, panels: list[dict]) -> None:
    """Troca a reta pela regra sazonal quando ela erra claramente menos em previsoes feitas a partir do passado."""
    panel = next((item for item in panels if item["id"] == "n_projecao"), None)
    if not panel or not roles.get("valor"):
        return
    try:
        date, value = _q(roles["data_evento"]), _q(roles["valor"])
        values = [row[1] or 0.0 for row in con.execute(projecao.monthly_sql(date, f"sum({value})", context["efetivos"])).fetchall()]
        choice = projecao.choose(values)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        return
    if choice:
        panel["sql"] = projecao.seasonal_sql(date, f"sum({value})", context["efetivos"], choice["faixa"])
        panel["visual"] = {**panel.get("visual", {}), "legenda": projecao.SEASONAL_CAPTION}


def _projection(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    future = [row for row in _rows(con, panels, "n_projecao") if row[1] is None and row[2] is not None]
    if not future:
        return None
    middle = statistics.fmean(row[2] for row in future)
    low, high = min(row[3] for row in future), max(row[4] for row in future)
    panel = next((item for item in panels if item["id"] == "n_projecao"), {})
    seasonal = (panel.get("visual") or {}).get("legenda") == projecao.SEASONAL_CAPTION
    window = f"{_month(future[0][0] + '-01')} a {_month(future[-1][0] + '-01')}"
    return _finding("projecao", "Projeção para os próximos meses",
                    f"Se o padrão dos últimos meses continuar, o faturamento de {window} deve ficar perto de {_money(middle, currency)} por mês, "
                    f"numa faixa provável de {_money(low, currency)} a {_money(high, currency)}.",
                    "Dá uma referência objetiva para metas, compras e caixa dos próximos meses.",
                    "Comparar a projeção com a meta do período e revisar o plano se a faixa ficar abaixo dela.", 42, "projecao",
                    "Mesmo mês do ano anterior corrigido pelo crescimento, escolhido por errar menos que a reta em testes. Não considera promoções nem mudanças de mercado."
                    if seasonal else "Tendência linear dos últimos meses. Com menos de 30 meses, ou sem ganho claro da regra sazonal, a sazonalidade não entra; "
                    "promoções e mudanças de mercado também não.")


def _themes(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = [row for row in _rows(con, panels, "n_termos") if row[1]]
    if not rows:
        return None
    if roles.get("nota") and len(rows[0]) > 3:
        comment, score = _q(roles["comentario"]), _q(roles["nota"])
        overall, total, variance = con.execute(
            f"SELECT avg({score})::DOUBLE, count({score}), var_samp({score})::DOUBLE FROM {VIEW_NAME} "
            f"WHERE {context['efetivos']} AND {comment} IS NOT NULL AND length(trim({comment}::VARCHAR)) > 0").fetchone()
        scored = [row for row in rows if row[3] is not None and row[1] >= MIN_GROUP]
        worst = min(scored, key=lambda row: row[3]) if scored else None
        test = None
        if overall is not None and worst and variance and total - worst[1] >= 2:
            # Quem cita o tema contra quem nao cita, com a variancia do conjunto (aproximacao conservadora).
            rest = (overall * total - worst[3] * worst[1]) / (total - worst[1])
            test = est.welch(worst[1], worst[3], variance, total - worst[1], rest, variance)
        if overall is not None and worst and overall - worst[3] >= 0.2 and (test is None or test[0] < 0.05):
            proof = f" A diferença para quem não cita o tema passa no teste de Welch (valor-p {'menor que 0,001' if test[0] < 0.001 else _num(test[0], 3)})." if test else ""
            return _finding("termos", f"Quem cita “{worst[0]}” dá notas mais baixas",
                            f"“{worst[0]}” aparece em {_pct(worst[2])} dos comentários ({_num(worst[1])}). Esses comentários têm nota média {_num(worst[3], 2)}, "
                            f"contra {_num(overall, 2)} no conjunto dos comentários.{proof}",
                            "Mostra, nas palavras do cliente, o assunto que mais pesa na avaliação.",
                            "Ler uma amostra desses comentários e atacar a causa mais citada.", 45 + min(35, max(0, (overall - worst[3]) * 20)), "termos",
                            "A busca tolera pequenos erros de digitação. Confira as palavras encontradas antes de concluir.")
    top = max(rows, key=lambda row: row[1])
    return _finding("termos", f"“{top[0]}” é o tema mais citado", f"“{top[0]}” aparece em {_pct(top[2])} dos comentários ({_num(top[1])}).",
                    "Mostra o assunto que mais aparece nas palavras do cliente.", "Ler uma amostra desses comentários para entender o contexto.", 40, "termos",
                    "A busca tolera pequenos erros de digitação. Confira as palavras encontradas antes de concluir.")


def role_warnings(con, profile: dict, roles: dict, context: dict | None = None) -> list[dict]:
    """Avisos para o analista conferir o significado das colunas antes de confiar nos indicadores."""
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    warnings: list[dict] = []

    def add(role: str, severity: str, text: str) -> None:
        warnings.append({"papel": role, "severidade": severity, "texto": text})

    for role in ("valor", "data_evento", "cliente", "pedido", "nota"):
        options = [c["nome"] for c in columns if _usable(c, role) and any(re.search(pattern, c["nome"], re.IGNORECASE) for pattern in PATTERNS[role])
                   and not (role in EXCLUDE and EXCLUDE[role].search(c["nome"]))]
        if len(options) > 1:
            add(role, "atencao", f"Há {len(options)} colunas que podem ser {ROLES[role].lower()}: {', '.join(options[:4])}. Confira qual é a certa.")
    value = roles.get("valor")
    if value:
        if UNIT_PRICE.search(value):
            # Quantidade de itens vendidos, e nao de fotos, parcelas ou medias vindas de outra tabela.
            quantity = [c["nome"] for c in columns if re.search(r"(^|_)(qtd|quantidade|quantity|qty|unidades)($|_)", c["nome"], re.IGNORECASE) and c["classe"] == "metrica"
                        and not re.search(r"photo|foto|imag|parcela|installment|lenght|length|_media$|_registros$", c["nome"], re.IGNORECASE)]
            if quantity:
                add("valor", "critico", f"O valor escolhido parece preço unitário e há uma coluna de quantidade ({quantity[0]}). Se cada linha tem várias unidades, o faturamento fica subestimado.")
            else:
                add("valor", "info", "O valor escolhido parece um preço. Confirme que cada linha é uma venda e não a cotação de um item.")
        if roles.get("frete") is None and any(FREIGHT.search(c["nome"]) for c in columns):
            add("frete", "info", "Existe uma coluna de frete que não foi indicada. Indique-a para separar o frete do faturamento.")
    else:
        add("valor", "atencao", "Sem coluna de valor: faturamento, ticket, curva ABC, projeção e RFM não serão calculados.")
    when = roles.get("data_evento")
    if when:
        if re.search(r"approv|aprova|entreg|deliver|review|carrier|limit|pagamento|payment", when, re.IGNORECASE):
            add("data_evento", "atencao", f"A data da venda escolhida ({when}) parece ser de outra etapa, como aprovação ou entrega. Os meses podem ficar deslocados.")
    else:
        add("data_evento", "atencao", "Sem data da venda: não haverá evolução mensal, comparação de períodos nem projeção.")
    if roles.get("pedido") is None and value:
        add("pedido", "info", "Sem número do pedido, o ticket médio é calculado por linha, e não por pedido.")
    period = (context or {}).get("periodo")
    if period and period.get("meses_excluidos"):
        excluded = period["meses_excluidos"]
        shown = ", ".join(_month(item) for item in excluded[:4]) + (f" e mais {len(excluded) - 4}" if len(excluded) > 4 else "")
        reason = "fora do período escolhido" if period.get("manual") else "incompletos ou com volume residual"
        add("data_evento", "atencao", f"{_num(period['linhas_excluidas'])} registros de {len(excluded)} meses ficaram fora das conclusões, por estarem {reason}: {shown}.")
    if period and period.get("meses_sem_dados"):
        empty = period["meses_sem_dados"]
        add("data_evento", "critico", f"O período escolhido tem {len(empty)} meses sem nenhum dado ({_month(empty[0])} a {_month(empty[-1])}). "
            f"A base só tem dados de {_month(period['primeiro_dado'][:7])} a {_month(period['ultimo_dado'][:7])}. "
            "Se os dados estão em outro arquivo ou em outra aba do Excel, crie a análise com Todas as abas ou com a pasta inteira.")
    if period and period.get("meses_fracos"):
        add("data_evento", "atencao", "Meses com volume muito abaixo dos demais no período escolhido: " + ", ".join(_month(item) for item in period["meses_fracos"][:4]) + ". Podem estar incompletos.")
    if (context or {}).get("perdidos"):
        add("status", "info", "Considerados perdidos e fora dos indicadores: " + ", ".join(context["perdidos"][:6]) + ".")
    return warnings


def build_business(con, profile: dict, roles: dict, labels: dict | None = None, currency: str = DEFAULT_CURRENCY,
                   themes: list[dict] | None = None, period: dict | None = None) -> tuple[dict, list[dict]]:
    """Retorna a leitura executiva e os paineis que a comprovam."""
    context = _context(con, roles, period)
    currency = currency if currency in CURRENCIES else DEFAULT_CURRENCY
    panels = build_panels(roles, context, labels, currency, profile, themes)
    _seasonal_projection(con, roles, context, panels)
    found: list[dict] = []
    for rule in (_trend, _concentration, _repeat, _freight, _losses, _categories):
        try:
            item = rule(con, roles, context)
        except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
            item = None
        if item:
            found.append(item)
    for rule in (_abc, _rfm, _projection, _themes):
        try:
            item = rule(con, roles, panels, currency, context)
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
    try:
        warnings = role_warnings(con, profile, roles, context)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        warnings = []
    return {"versao": BUSINESS_VERSION, "avisos_papeis": warnings, "perdidos": context["perdidos"], "moeda": currency, "moedas": CURRENCIES, "papeis": roles, "rotulos_papeis": ROLES, "periodo": period, "conclusoes": found, "limites": limits, "indicadores": [panel["id"] for panel in panels if panel["tipo"] == "indicador"]}, panels
