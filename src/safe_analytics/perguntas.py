"""Perguntas aos dados: analises guiadas, reproduziveis e sem IA.

Cada pergunta e uma especificacao estruturada. A resposta traz o achado, a evidencia,
os limites, a consulta SQL e as proximas perguntas. O texto livre e interpretado por
regras locais e sempre volta para o analista confirmar antes de executar.
"""

from __future__ import annotations

import difflib
import hashlib
import calendar
import json
import math
import re
import statistics
import unicodedata

import numpy as np
from scipy import stats as scipy_stats

from . import estatistica as est
from . import ficha, pesos
from .analysis import UNIT_PRICE, is_summable, run_panel
from .connectors import VIEW_NAME
from .negocio import _context, _delivery_sql, complete_period

MIN_GROUP = 30
SAMPLE = 200_000
MAX_DIMENSION = 60
DERIVED_LIMIT = 0.95
MODEL_FEATURES = 14
PERCENT_VISUAL = {"y": "percentual", "rotulos": True}
MODEL_LEVELS = 12
SCATTER_POINTS = 1500
HEAT_LEVELS = 15
BAND_WORDS = {"faixa", "classe", "bucket", "nivel", "categoria"}
FUNCTIONS = {"contagem", "soma", "media", "mediana", "taxa"}
OPERATORS = {"=", "!=", ">", ">=", "<", "<=", "contem", "preenchido"}
MAX_STAGES = 8
OPERATOR_TEXT = {"=": "igual a", "!=": "diferente de", ">": "acima de", ">=": "de pelo menos", "<": "abaixo de", "<=": "de até", "contem": "contendo", "preenchido": "preenchido"}
FIELDS = {"grupo", "grupo2", "x", "data", "entidade", "valor"}
TYPES = {
    "modelo": {"nome": "Peso de cada fator", "pergunta": "Quanto cada coluna pesa, descontando as demais?", "campos": ["medida"]},
    "comparar": {"nome": "Comparar grupos", "pergunta": "Os grupos são realmente diferentes?", "campos": ["medida", "grupo"]},
    "fatores": {"nome": "O que mais explica", "pergunta": "Quais colunas mais explicam este resultado?", "campos": ["medida"]},
    "evolucao": {"nome": "Evolução no tempo", "pergunta": "Como este resultado mudou?", "campos": ["medida", "data"]},
    "variacao": {"nome": "Por que mudou", "pergunta": "Quais grupos causaram a mudança entre dois períodos?", "campos": ["medida", "grupo", "data"]},
    "segmentos": {"nome": "Onde está o problema", "pergunta": "Quais combinações fogem mais do padrão?", "campos": ["medida", "grupo", "grupo2"]},
    "relacao": {"nome": "Relação entre medidas", "pergunta": "Uma medida acompanha a outra?", "campos": ["medida", "x"]},
    "concentracao": {"nome": "Concentração", "pergunta": "Poucos respondem pela maior parte?", "campos": ["medida", "grupo"]},
    "retencao": {"nome": "Retorno e permanência", "pergunta": "Quem começa continua ativo?", "campos": ["entidade", "data"]},
    "atipicos": {"nome": "Períodos atípicos", "pergunta": "Quais meses fogem do padrão?", "campos": ["medida", "data"]},
    "previsao": {"nome": "Previsão com sazonalidade", "pergunta": "Quanto deve dar nos próximos meses, e com que erro?", "campos": ["medida", "data"]},
    "benford": {"nome": "Lei de Benford", "pergunta": "Os valores seguem o padrão natural dos dígitos?", "campos": ["valor"]},
    "registros_atipicos": {"nome": "Registros atípicos", "pergunta": "Quais grupos têm valores muito fora do comum?", "campos": ["valor", "grupo"],
                           "rotulos": {"grupo": "Comparar dentro de"}},
    "chance": {"nome": "Chance de um evento", "pergunta": "O que aumenta ou reduz a chance de acontecer?", "campos": ["medida"]},
    "perfis": {"nome": "Perfis parecidos", "pergunta": "Que grupos naturais existem entre clientes, lojas ou municípios?", "campos": ["entidade"],
               "rotulos": {"entidade": "Quem agrupar"}},
    "cesta": {"nome": "Comprados juntos", "pergunta": "Quais itens aparecem juntos mais do que o acaso?", "campos": ["entidade", "grupo"],
              "rotulos": {"entidade": "Pedido ou cesta", "grupo": "Item"}},
    "sobrevivencia": {"nome": "Tempo de permanência", "pergunta": "Por quanto tempo quem começa continua ativo?", "campos": ["entidade", "data"],
                      "opcionais": ["grupo"], "rotulos": {"grupo": "Comparar por (opcional)"}},
    "ab": {"nome": "Teste A/B", "pergunta": "A variante é melhor que o controle, além do acaso?", "campos": ["medida", "grupo"],
           "rotulos": {"grupo": "Coluna da variante (A, B...)"}},
    "funil": {"nome": "Funil de etapas", "pergunta": "Quantos passam de uma etapa para a seguinte, e onde se perde mais?", "campos": ["etapas"],
              "opcionais": ["entidade", "grupo"], "rotulos": {"entidade": "Contar por (opcional: sessão, cliente, pedido)", "grupo": "Comparar por (opcional)"}},
}
FUNCTION_NAMES = {"contagem": "quantidade de registros", "soma": "soma", "media": "média", "mediana": "mediana", "taxa": "taxa"}
INTENTS = [
    ("ab", r"teste a ?/ ?b|ab test|variante|grupo de controle|controle (contra|versus|vs)|experimento"),
    ("funil", r"funil|conversao|convertem|etapas?|abandono de carrinho|jornada de compra|passam de"),
    ("benford", r"benford|manipula|maquiad|fraud|digitos?"),
    ("registros_atipicos", r"(registros?|lancamentos?|valores?|notas?|pagamentos?|gastos?) (atipic|suspeit|fora do comum|estranh)"),
    ("previsao", r"previs|projec|proxim[oa]s? mes|quanto (vai|vamos|devemos)|forecast"),
    ("chance", r"chance|probabilidade|risco de|propensao"),
    ("cesta", r"comprad[oa]s? junt|cesta|junto com|venda cruzada|leva junto"),
    ("perfis", r"perfis|perfil|segmentac|clusters?|grupos parecidos|agrupar"),
    ("sobrevivencia", r"quanto tempo .*(fica|permanec|dura|continua)|sobreviv|tempo (ate|de) (sair|cancelar|abandon)|permanencia"),
    ("modelo", r"descontando|isolando|ao mesmo tempo|peso de cada|modelo|multivariad|controlando|mantendo .* constante"),
    ("variacao", r"por ?que .*(cai|caiu|cairam|subi|subiu|mud|aument|diminu|pior|melhor|recu|cresc)|o que (causou|provocou)|motivo d[ao] (queda|alta|mudanca)"),
    ("fatores", r"o que (mais )?(explica|influencia|afeta|determina|impacta)|fatores?|principais causas"),
    ("retencao", r"retencao|retorn|recompr|volta(m|ram)?|continua(m)? ativ|permanenc|abandon|churn|fideliz"),
    ("segmentos", r"onde (esta|fica|se concentra) o problema|combinac|segmento|cruzando|pior(es)? combin"),
    ("concentracao", r"concentr|depende de poucos|pareto|poucos respondem|participacao d[oa]s maiores"),
    ("atipicos", r"atipic|anomal|fora do padrao|outlier|pico|mes(es)? estranh"),
    ("relacao", r"relacao|correlac|acompanha|esta ligad|influencia .* em|quanto maior"),
    ("evolucao", r"evolu|tendencia|ao longo do tempo|por mes|mes a mes|cresc|historico"),
    ("comparar", r"compar|diferenc|qual .* (maior|menor|melhor|pior)|quais .* (maior|menor|melhor|pior)|ranking|por "),
]


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _sample(query: str, limit: int = SAMPLE) -> str:
    """Amostra por posicao da linha. Ordenar por valores concentraria linhas repetidas e criaria vies."""
    return f"SELECT * EXCLUDE (_linha) FROM (SELECT *, row_number() OVER () AS _linha FROM ({query})) ORDER BY hash(_linha), _linha LIMIT {int(limit)}"


def _lit(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _num(value, digits: int = 2) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "-"
    return f"{float(value):,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _value(value, spec: dict) -> str:
    function = spec["medida"]["funcao"]
    if function == "taxa":
        return f"{_num(value, 1)}%"
    if function == "contagem":
        return _num(value, 0)
    return _num(value, 2)


def _p(value: float | None) -> str:
    if value is None:
        return "não calculado"
    return "menor que 0,001" if value < 0.001 else _num(value, 3)


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", plain)).strip()


def available(profile: dict) -> dict[str, dict]:
    """Colunas protegidas nunca entram em uma pergunta."""
    return {c["nome"]: c for c in profile["detalhe_colunas"] if c["classe"] != "protegida" and c["distintos"] > 0}


def _is_numeric(column: dict) -> bool:
    return column["classe"] == "metrica" or (column["estatisticas"].get("media") is not None and column["classe"] != "identificador")


def _is_date(column: dict) -> bool:
    return column["classe"] == "temporal" and column["tipo"].startswith(("DATE", "TIMESTAMP"))


def _condition(item: dict, columns: dict) -> str:
    name, operator, value = item.get("coluna"), item.get("op", "="), item.get("valor")
    if name not in columns or operator not in OPERATORS or (value in (None, "") and operator != "preenchido"):
        raise ValueError("Condição inválida.")
    col = _q(name)
    if operator == "preenchido":
        return f"({col} IS NOT NULL AND trim({col}::VARCHAR) <> '')"
    if operator == "contem":
        return f"contains(lower({col}::VARCHAR), lower({_lit(value)}))"
    if operator in {">", ">=", "<", "<="}:
        if _is_date(columns[name]):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value)):
                raise ValueError("Use datas no formato AAAA-MM-DD.")
            return f"{col} {operator} DATE {_lit(value)}"
        try:
            number = float(str(value).replace(",", "."))
        except ValueError as error:
            raise ValueError("Use um número nesta condição.") from error
        return f"{col}::DOUBLE {operator} {number!r}"
    if _is_numeric(columns[name]):
        try:
            return f"{col}::DOUBLE {'=' if operator == '=' else '<>'} {float(str(value).replace(',', '.'))!r}"
        except ValueError:
            pass
    return f"lower(trim({col}::VARCHAR)) {'=' if operator == '=' else '<>'} lower(trim({_lit(value)}))"


def _stem(name: str) -> set[str]:
    """Termos que identificam o assunto da coluna, sem fonte, ano ou sufixos tecnicos."""
    generic = {"valor", "value", "total", "media", "principal", "order", "orders", "items", "item", "qtd", "registros", "pedido", "faixa", "por", "de", "m2", "n"}
    return {token for token in re.split(r"_+", name.lower()) if token not in generic and not token.isdigit()}


def _related(terms: set[str], name: str) -> bool:
    """A coluna fala do mesmo assunto da medida: termo igual, ou termo longo colado no nome (valorsalariofixo contem salario)."""
    if terms & _stem(name):
        return True
    glued = re.sub(r"[^a-z0-9]", "", name.lower())
    return any(len(term) >= 6 and term in glued for term in terms)


def _span_months(column: dict) -> int:
    low, high = column["estatisticas"].get("min"), column["estatisticas"].get("max")
    if not low or not high:
        return 0
    return (int(high[:4]) - int(low[:4])) * 12 + int(high[5:7]) - int(low[5:7]) + 1


def clean_spec(spec: dict, profile: dict) -> dict:
    """Valida a pergunta contra as colunas reais. Nada do texto vira SQL sem passar por aqui."""
    columns = available(profile)
    kind = spec.get("tipo")
    if kind not in TYPES:
        raise ValueError("Tipo de pergunta inválido.")
    clean = {"tipo": kind, "escopo": spec.get("escopo", True) is not False}
    measure = spec.get("medida") or {}
    function = measure.get("funcao") or "contagem"
    if function not in FUNCTIONS:
        raise ValueError("Medida inválida.")
    column = measure.get("coluna") or None
    if function in {"soma", "media", "mediana"}:
        if column not in columns or not _is_numeric(columns[column]):
            raise ValueError("Escolha uma coluna numérica para a medida.")
    condition = None
    if function == "taxa":
        condition = {key: (measure.get("condicao") or {}).get(key) for key in ("coluna", "op", "valor")}
        condition["op"] = condition["op"] or "="
        _condition(condition, columns)
    clean["medida"] = {"funcao": function, "coluna": column if function in {"soma", "media", "mediana"} else None, "condicao": condition}
    for field in FIELDS:
        value = spec.get(field) or None
        if value is not None and value not in columns:
            raise ValueError("Coluna inválida na pergunta.")
        clean[field] = value
    if kind == "funil":
        clean["etapas"] = _clean_stages(spec.get("etapas"), columns)
    for field in TYPES[kind]["campos"]:
        if field not in {"medida", "etapas"} and not clean.get(field):
            raise ValueError("Preencha todos os campos da pergunta.")
    if clean.get("data") and not _is_date(columns[clean["data"]]):
        raise ValueError("Escolha uma coluna de data.")
    if kind == "relacao" and not _is_numeric(columns[clean["x"]]):
        raise ValueError("Para relacionar medidas, escolha uma coluna numérica. Para categorias, use Comparar grupos.")
    if kind == "relacao" and function not in {"media", "mediana", "soma"}:
        raise ValueError("Escolha uma coluna numérica para a medida.")
    if kind == "variacao" and function == "mediana":
        raise ValueError("Mediana não pode ser decomposta entre grupos. Use média.")
    if clean.get("valor") and not _is_numeric(columns[clean["valor"]]):
        raise ValueError("Escolha uma coluna numérica de valores.")
    if kind == "chance" and function != "taxa":
        raise ValueError("Defina o evento como uma taxa: a condição que conta como acontecer.")
    if kind == "previsao" and function == "mediana":
        raise ValueError("Use soma, quantidade, média ou taxa para prever.")
    if kind == "cesta" and clean["entidade"] == clean["grupo"]:
        raise ValueError("Escolha colunas diferentes para a cesta e o item.")
    if kind == "segmentos" and clean["grupo"] == clean["grupo2"]:
        raise ValueError("Escolha duas colunas diferentes.")
    if kind == "ab":
        if function not in {"taxa", "media"}:
            raise ValueError("No teste A/B, meça uma taxa (conversão) ou uma média (valor por registro).")
        control = str(spec.get("controle") or "").strip()[:200]
        clean["controle"] = control or None
    clean["filtros"] = []
    for item in (spec.get("filtros") or [])[:8]:
        entry = {"coluna": item.get("coluna"), "op": item.get("op", "="), "valor": item.get("valor")}
        _condition(entry, columns)
        clean["filtros"].append(entry)
    for field in ("inicio", "fim"):
        value = spec.get(field) or None
        if value is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value)):
            raise ValueError("Use datas no formato AAAA-MM-DD.")
        clean[field] = value
    # Bases pequenas, como 497 municipios, nao comportam grupos de 30 registros.
    automatic = max(5, min(MIN_GROUP, int(profile.get("linhas") or 0) // 100))
    clean["minimo"] = max(5, min(int(spec.get("minimo") or automatic), 100_000))
    return clean


def _clean_stages(stages, columns: dict) -> list[dict]:
    """Etapas do funil: de 2 a 8 condicoes, cada uma com um nome curto para o grafico."""
    if not isinstance(stages, list) or not 2 <= len(stages) <= MAX_STAGES:
        raise ValueError(f"Defina de 2 a {MAX_STAGES} etapas para o funil.")
    clean, names = [], set()
    for item in stages:
        item = item if isinstance(item, dict) else {}
        entry = {"coluna": item.get("coluna"), "op": item.get("op") or "=", "valor": item.get("valor")}
        _condition(entry, columns)
        if entry["op"] == "preenchido":
            entry["valor"] = None
        name = " ".join(str(item.get("nome") or "").split())[:60] or stage_name(entry)
        if name in names:
            raise ValueError("Use nomes diferentes para as etapas.")
        names.add(name)
        clean.append({**entry, "nome": name})
    return clean


def stage_name(item: dict, labels: dict | None = None) -> str:
    column = (labels or {}).get(item["coluna"], item["coluna"])
    if item["op"] == "preenchido":
        return f"{column} preenchido"[:60]
    if item["op"] == "=":
        return str(item["valor"])[:60]
    return f"{column} {OPERATOR_TEXT[item['op']]} {item['valor']}"[:60]


def _measure(spec: dict, columns: dict) -> tuple[str, str]:
    measure = spec["medida"]
    function, column = measure["funcao"], measure.get("coluna")
    if spec.get("peso"):
        # Estimativa para a populacao: cada registro conta tanto quanto o seu peso amostral.
        w = pesos.weight_sql(spec["peso"])
        if function == "contagem":
            return f"sum({w})", "registros"
        if function == "taxa":
            return f"round(100.0 * sum({w}) FILTER ({_condition(measure['condicao'], columns)}) / nullif(sum({w}), 0), 2)", "taxa"
        x = f"{_q(column)}::DOUBLE"
        if function == "soma":
            return f"sum({x} * {w})", function
        if function == "media":
            return f"(sum({x} * {w}) / nullif(sum({w}) FILTER (WHERE {x} IS NOT NULL), 0))", function
    if function == "contagem":
        return "count(*)", "registros"
    if function == "taxa":
        return f"round(100.0 * count(*) FILTER ({_condition(measure['condicao'], columns)}) / nullif(count(*), 0), 2)", "taxa"
    sql = {"soma": "sum", "media": "avg", "mediana": "median"}[function]
    return f"{sql}({_q(column)}::DOUBLE)", function


def _row_value(spec: dict, columns: dict) -> str:
    measure = spec["medida"]
    if measure["funcao"] == "taxa":
        return f"(CASE WHEN {_condition(measure['condicao'], columns)} THEN 100.0 ELSE 0.0 END)"
    if measure.get("coluna"):
        return f"{_q(measure['coluna'])}::DOUBLE"
    return "1.0"


def _where(spec: dict, context: dict, columns: dict, extra: tuple = ()) -> str:
    parts = []
    if spec.get("escopo", True) and context.get("efetivos"):
        parts.append(context["efetivos"])
    parts += [_condition(item, columns) for item in spec.get("filtros") or []]
    if spec.get("data"):
        d = _q(spec["data"])
        if spec.get("inicio"):
            parts.append(f"{d} >= DATE {_lit(spec['inicio'])}")
        if spec.get("fim"):
            parts.append(f"{d} < DATE {_lit(spec['fim'])}")
    parts += [item for item in extra if item]
    return " AND ".join(parts) or "TRUE"


def measure_label(spec: dict, labels: dict) -> str:
    measure = spec["medida"]
    function = measure["funcao"]
    if function == "contagem":
        return "população estimada (com pesos)" if spec.get("peso") else "quantidade de registros"
    if function == "taxa":
        condition = measure["condicao"]
        if condition["op"] == "preenchido":
            return f"taxa de {labels.get(condition['coluna'], condition['coluna'])} preenchido"
        return f"taxa de {labels.get(condition['coluna'], condition['coluna'])} {OPERATOR_TEXT[condition['op']]} {condition['valor']}"
    name = labels.get(measure["coluna"], measure["coluna"])
    return f"{FUNCTION_NAMES[function]} de {name[0].lower() + name[1:] if not name[:2].isupper() else name}"


def describe(spec: dict, labels: dict) -> str:
    """Escreve a pergunta em portugues, para o historico e para o relatorio."""
    name = lambda field: labels.get(spec.get(field), spec.get(field))
    measure = measure_label(spec, labels)
    kind = spec["tipo"]
    text = {
        "modelo": lambda: f"Quanto cada coluna pesa em {measure}, descontando as demais?",
        "comparar": lambda: f"Como {measure} se compara entre {name('grupo')}?",
        "fatores": lambda: f"O que mais explica {measure}?",
        "evolucao": lambda: f"Como {measure} evoluiu no tempo?",
        "variacao": lambda: f"Quais grupos de {name('grupo')} explicam a mudança em {measure}?",
        "segmentos": lambda: f"Quais combinações de {name('grupo')} e {name('grupo2')} fogem do padrão em {measure}?",
        "relacao": lambda: f"{name('x')} acompanha {measure}?",
        "concentracao": lambda: f"Quanto de {measure} está concentrado em poucos grupos de {name('grupo')}?",
        "retencao": lambda: f"{name('entidade')} continua ativo depois da primeira atividade?",
        "atipicos": lambda: f"Quais meses fogem do padrão em {measure}?",
        "previsao": lambda: f"Quanto deve dar {measure} nos próximos meses?",
        "benford": lambda: f"{name('valor')} segue a Lei de Benford?",
        "registros_atipicos": lambda: f"Quais grupos de {name('grupo')} têm valores de {name('valor')} fora do comum?",
        "chance": lambda: f"O que aumenta ou reduz a {measure.replace('taxa de ', 'chance de ', 1)}?",
        "perfis": lambda: f"Que perfis parecidos existem entre {name('entidade')}?",
        "cesta": lambda: f"Quais {name('grupo')} aparecem juntos no mesmo {name('entidade')}?",
        "sobrevivencia": lambda: f"Por quanto tempo {name('entidade')} continua ativo?" + (f" Comparando por {name('grupo')}." if spec.get("grupo") else ""),
        "ab": lambda: f"No teste A/B por {name('grupo')}, a variante muda {measure} em relação ao controle"
                      + (f" ({spec['controle']})" if spec.get("controle") else "") + "?",
        "funil": lambda: ("Quantos passam por " + " › ".join(item["nome"] for item in spec.get("etapas") or [])
                          + (f", contando por {name('entidade')}" if spec.get("entidade") else "") + "?"
                          + (f" Comparando por {name('grupo')}." if spec.get("grupo") else "")),
    }[kind]()
    if spec.get("filtros"):
        text += " Recorte: " + "; ".join(f"{labels.get(f['coluna'], f['coluna'])} {f['op']}{'' if f['op'] == 'preenchido' else ' ' + str(f['valor'])}" for f in spec["filtros"]) + "."
    return text


def _effect(value: float | None, limits: tuple[float, float, float]) -> str:
    if value is None:
        return "não calculado"
    return "desprezível" if value < limits[0] else "pequeno" if value < limits[1] else "moderado" if value < limits[2] else "grande"


def _follow(title: str, spec: dict, **changes) -> dict:
    return {"titulo": title, "spec": {**{k: v for k, v in spec.items() if k != "filtros"}, "filtros": list(spec.get("filtros") or []), **changes}}


def heavy_tail(con, column: str, where: str) -> tuple[float, float, float] | None:
    """Media puxada por extremos: devolve (media, mediana, % do total no 1% maior) quando a cauda pesa."""
    v = _q(column) + "::DOUBLE"
    try:
        row = con.execute(f"WITH b AS (SELECT {v} AS v FROM {VIEW_NAME} WHERE {where} AND isfinite({v})), "
                          "q AS (SELECT quantile_cont(v, 0.99) AS p99 FROM b) "
                          "SELECT avg(v), median(v), min(v), sum(v) FILTER (WHERE v > p99) / nullif(sum(v), 0) FROM b, q").fetchone()
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        return None
    if not row or None in row[:3] or row[2] < 0 or row[1] <= 0:
        return None
    mean, median, _low, top = row
    top = 100 * (top or 0.0)
    return (mean, median, top) if mean > 1.25 * median or top >= 20 else None


def _dimensions(columns: dict, exclude: set[str] = frozenset()) -> list[str]:
    return [c["nome"] for c in sorted(columns.values(), key=lambda c: (c["taxa_nulos"], c["distintos"]))
            if c["classe"] == "dimensao" and 2 <= c["distintos"] <= MAX_DIMENSION and c["taxa_nulos"] <= 0.5 and c["nome"] not in exclude]


def _first_date(columns: dict, roles: dict) -> str | None:
    """So oferece analise temporal quando a data cobre meses suficientes."""
    if roles.get("data_evento") in columns and _span_months(columns[roles["data_evento"]]) >= 4:
        return roles["data_evento"]
    return next((c["nome"] for c in columns.values() if _is_date(c) and _span_months(c) >= 4), None)


def _result(spec: dict, labels: dict, answer: str, details: list[str], evidence: dict, caveats: list[str], panel: dict | None, follow: list[dict]) -> dict:
    return {"pergunta": describe(spec, labels), "spec": spec, "resposta": answer, "detalhes": details, "evidencia": evidence, "cuidados": caveats, "painel": panel, "proximas": follow[:4]}


def _compare(con, spec, columns, context, labels, roles) -> dict:
    g, measure = _q(spec["grupo"]), _measure(spec, columns)[0]
    w = _where(spec, context, columns, (f"{g} IS NOT NULL",))
    rows = con.execute(f"SELECT {g}::VARCHAR, count(*), {measure} FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 3 DESC NULLS LAST").fetchall()
    valid = [row for row in rows if row[1] >= spec["minimo"] and row[2] is not None]
    if len(valid) < 2:
        raise ValueError("Não há grupos suficientes com o mínimo de registros.")
    hidden = len(rows) - len(valid)
    top, bottom = valid[0], valid[-1]
    function = spec["medida"]["funcao"]
    evidence = {"teste": "Sem teste: a medida é um total por grupo", "valor_p": None, "efeito": None, "efeito_nome": None, "leitura": None, "n": sum(row[1] for row in valid)}
    label = measure_label(spec, labels)
    details = [f"Foram comparados {len(valid)} grupos, com {_num(evidence['n'], 0)} registros."]
    names = [row[0] for row in valid[:40]]
    intervals: dict[str, tuple[float, float] | None] = {}
    pairs: list[tuple[int, int, float]] = []
    if spec.get("peso") and function in {"media", "taxa"}:
        # Com pesos: medias ponderadas, erro por linearizacao e teste de Wald entre os grupos.
        value, weight = _row_value(spec, columns), pesos.weight_sql(spec["peso"])
        quoted = ", ".join(_lit(name) for name in names)
        scope = f"{w} AND {spec_not_null(spec)} AND {g}::VARCHAR IN ({quoted})"
        sums = {row[0]: row[1:] for row in con.execute(f"SELECT {g}::VARCHAR, {pesos.sums_sql(value, weight)} FROM {VIEW_NAME} WHERE {scope} GROUP BY 1").fetchall()}
        items = [pesos.estimate(sums.get(name, (0,) * 6)) for name in names]
        p_value = pesos.wald_equal(items)
        if p_value is not None:
            total_w, total_wy, total_wy2 = con.execute(f"SELECT sum({weight}), sum({weight} * ({value})), sum({weight} * ({value}) * ({value})) FROM {VIEW_NAME} WHERE {scope} AND {weight} IS NOT NULL").fetchone()
            spread = (total_wy2 or 0) - (total_wy or 0) ** 2 / total_w if total_w else 0
            overall = (total_wy or 0) / total_w if total_w else 0
            size = float(sum(item["soma_pesos"] * (item["media"] - overall) ** 2 for item in items if item) / spread) if spread > 0 else 0.0
            evidence.update(teste="Teste de Wald com pesos amostrais (variância por linearização); pares por Welch", valor_p=p_value, efeito=size,
                            efeito_nome="η² ponderado", leitura=_effect(size, (0.01, 0.06, 0.14)),
                            n_efetivo=round(sum(item["n_efetivo"] for item in items if item)))
            raw = []
            for a in range(len(items)):
                for b in range(a + 1, len(items)):
                    test = est.welch(*pesos.as_welch(items[a]), *pesos.as_welch(items[b])) if items[a] and items[b] else None
                    raw.append((a, b, test[0] if test else 1.0))
            pairs = [(a, b, p) for (a, b, _p), p in zip(raw, est.holm([item[2] for item in raw]))]
            for name, item in zip(names, items):
                intervals[name] = pesos.interval(item) if item else None
            details.append(f"Tamanho efetivo da amostra (Kish), somando os grupos: {_num(evidence['n_efetivo'], 0)} de {_num(evidence['n'], 0)} registros.")
    elif function == "taxa":
        table = [[round(row[1] * row[2] / 100), row[1] - round(row[1] * row[2] / 100)] for row in valid]
        if all(sum(column) > 0 for column in zip(*table)):
            chi, p_value, _dof, _expected = scipy_stats.chi2_contingency(table)
            size = math.sqrt(chi / sum(map(sum, table)))
            evidence.update(teste="Qui-quadrado", valor_p=float(p_value), efeito=float(size), efeito_nome="V de Cramér", leitura=_effect(size, (0.1, 0.3, 0.5)))
            events = [(row[1] * row[2] / 100, row[1]) for row in valid[:40]]
            for name, (k, n) in zip(names, events):
                ci = est.wilson(k, n)
                intervals[name] = (100 * ci[0], 100 * ci[1]) if ci else None
            raw = [(a, b, est.two_proportions(*events[a], *events[b])) for a in range(len(events)) for b in range(a + 1, len(events))]
            raw = [item for item in raw if item[2] is not None]
            pairs = [(a, b, p) for (a, b, _p), p in zip(raw, est.holm([item[2] for item in raw]))]
    elif function in {"media", "mediana"}:
        value = _row_value(spec, columns)
        quoted = ", ".join(_lit(name) for name in names)
        sample = con.execute(_sample(f"SELECT {g}::VARCHAR g, {value} v FROM {VIEW_NAME} WHERE {w} AND {spec_not_null(spec)} AND {g}::VARCHAR IN ({quoted})")).fetchall()
        groups: dict[str, list[float]] = {}
        for name, item in sample:
            groups.setdefault(name, []).append(item)
        present = [name for name in names if len(groups.get(name, [])) >= 2]
        arrays = [np.array(groups[name], dtype=float) for name in present]
        if len(arrays) >= 2 and len({item for array in arrays for item in array.tolist()}) > 1:
            total = sum(map(len, arrays))
            if function == "mediana":
                statistic, p_value = scipy_stats.kruskal(*arrays)
                size = max(0.0, (statistic - len(arrays) + 1) / (total - len(arrays))) if total > len(arrays) else None
                evidence.update(teste="Kruskal-Wallis", valor_p=float(p_value), efeito=None if size is None else float(size), efeito_nome="ε²", leitura=_effect(size, (0.01, 0.06, 0.14)))
                found = est.dunn(arrays)
                for name, array in zip(present, arrays):
                    intervals[name] = est.median_ci(array)
            else:
                # Medias com variancias diferentes entre grupos: Alexander-Govern, que nao supoe variancias iguais como a ANOVA classica.
                everything = np.concatenate(arrays)
                spread = float(((everything - everything.mean()) ** 2).sum())
                size = float(sum(len(a) * (a.mean() - everything.mean()) ** 2 for a in arrays) / spread) if spread else 0.0
                try:
                    p_value = float(scipy_stats.alexandergovern(*arrays).pvalue) if all(a.std() > 0 for a in arrays) else None
                except (ValueError, ZeroDivisionError, FloatingPointError):
                    p_value = None
                if p_value is None or not math.isfinite(p_value):
                    p_value = float(scipy_stats.kruskal(*arrays).pvalue)
                evidence.update(teste="Alexander-Govern (médias, sem supor variâncias iguais)", valor_p=p_value, efeito=size, efeito_nome="η²", leitura=_effect(size, (0.01, 0.06, 0.14)))
                raw = []
                for a in range(len(arrays)):
                    for b in range(a + 1, len(arrays)):
                        test = est.welch(len(arrays[a]), arrays[a].mean(), arrays[a].var(ddof=1), len(arrays[b]), arrays[b].mean(), arrays[b].var(ddof=1))
                        raw.append((a, b, test[0] if test else 1.0))
                found = [(a, b, p) for (a, b, _p), p in zip(raw, est.holm([item[2] for item in raw]))]
                for name, array in zip(present, arrays):
                    intervals[name] = est.mean_ci(len(array), float(array.mean()), float(array.var(ddof=1)))
            # Os indices do teste par a par seguem a lista dos grupos presentes na amostra.
            position = {name: names.index(name) for name in present}
            pairs = [(position[present[a]], position[present[b]], p) for a, b, p in found]
            if names[0] in groups and names[-1] in groups and len(valid) <= 40:
                chance = est.superiority(groups[names[0]], groups[names[-1]])
                if chance is not None:
                    details.append(f"Um registro de {names[0]} supera um de {names[-1]} em {_num(100 * chance, 0)}% das comparações (50% seria empate).")
    show = lambda pair: f"{_value(pair[0], spec)} a {_value(pair[1], spec)}"
    if intervals.get(top[0]) and intervals.get(bottom[0]) and bottom[0] in names:
        details.append(f"Intervalo de 95%: {top[0]} de {show(intervals[top[0]])}; {bottom[0]} de {show(intervals[bottom[0]])}.")
    if pairs:
        confirmed = sum(1 for _a, _b, p in pairs if p < 0.05)
        tied = [names[b] for a, b, p in pairs if a == 0 and p >= 0.05]
        details.append(f"{confirmed} de {len(pairs)} pares de grupos têm diferença confirmada, com correção de Holm para comparações múltiplas.")
        if tied:
            details.append(f"{len(tied)} {'grupo não se distingue' if len(tied) == 1 else 'grupos não se distinguem'} estatisticamente de {top[0]}: "
                           + ", ".join(tied[:5]) + ("…" if len(tied) > 5 else "") + ".")
        evidence["pares_confirmados"] = confirmed
    if function == "soma" and not spec.get("peso"):
        records = sum(row[1] for row in valid)
        amount = sum(row[2] for row in valid)
        if records and amount:
            ticket, overall = top[2] / top[1], amount / records
            reason = (f"mais pelo valor por registro, {_num(100 * (ticket / overall - 1), 0)}% acima da média" if ticket >= overall * 1.05
                      else "pelo volume de registros, com valor por registro abaixo da média" if ticket <= overall * 0.95 else "pelo volume de registros")
            details.append(f"{top[0]} tem {_num(100 * top[1] / records, 1)}% dos registros e {_num(100 * top[2] / amount, 1)}% do total: lidera {reason} "
                           f"({_num(ticket, 2)} por registro, contra {_num(overall, 2)} no geral).")
    if _value(top[2], spec) == _value(bottom[2], spec):
        # Todos empatados (comum na mediana de notas inteiras): nao ha maior nem menor para apontar.
        answer = (f"Os {len(valid)} grupos têm o mesmo resultado em {label} ({_value(top[2], spec)}): essa medida não separa os grupos."
                  + (" As diferenças, quando existem, estão na distribuição em volta da mediana, e o teste abaixo considera a distribuição inteira."
                     if function == "mediana" else ""))
    else:
        answer = f"{top[0]} tem o maior resultado em {label} ({_value(top[2], spec)}), e {bottom[0]} o menor ({_value(bottom[2], spec)})."
    if function in {"soma", "contagem"} and sum(row[2] for row in valid) > 0:
        details.insert(1, f"{top[0]} responde por {_num(100 * top[2] / sum(row[2] for row in valid), 1)}% do total.")
    caveats = []
    if evidence["valor_p"] is not None:
        if evidence["valor_p"] >= 0.05:
            answer += " A diferença não é estatisticamente confirmada."
        elif evidence["leitura"] == "desprezível":
            answer += " A diferença existe, mas é pequena demais para orientar uma decisão."
        else:
            details.append(f"A diferença é estatisticamente confirmada, com efeito {evidence['leitura']}.")
    if len(valid) > 40 and evidence["valor_p"] is not None:
        caveats.append("O teste usa os 40 grupos com maior resultado.")
    if hidden:
        caveats.append(f"{hidden} {'grupo' if hidden == 1 else 'grupos'} com menos de {spec['minimo']} registros {'ficou' if hidden == 1 else 'ficaram'} fora.")
    caveats.append("Diferença entre grupos não prova a causa.")
    tail = heavy_tail(con, spec["medida"]["coluna"], w) if function == "media" else None
    if tail:
        caveats.insert(0, f"Há valores extremos: a média geral ({_num(tail[0], 2)}) fica {_num(100 * (tail[0] / tail[1] - 1), 0)}% acima da mediana ({_num(tail[1], 2)}), "
                          f"e o 1% maior dos registros soma {_num(tail[2], 1)}% do total. A média de um grupo pode mudar muito com poucos registros: compare também pela mediana.")
    additive = function in {"soma", "contagem"}
    sql = share_sql(f"{g}::VARCHAR", measure, w, spec["minimo"], 25) if additive else f"SELECT {g}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY 2 DESC NULLS LAST LIMIT 25"
    follow = [_follow(f"O que mais explica {label}?", spec, tipo="fatores")]
    if tail:
        follow.insert(0, _follow("Comparar pela mediana", spec, medida={**spec["medida"], "funcao": "mediana"}))
    date = _first_date(columns, roles)
    worst = {"coluna": spec["grupo"], "op": "=", "valor": top[0]}
    if date:
        follow.append(_follow(f"Como {top[0]} evoluiu no tempo?", spec, tipo="evolucao", data=date, filtros=[*spec["filtros"], worst]))
        follow.append(_follow(f"Quais grupos explicam a mudança em {label}?", spec, tipo="variacao", data=date))
    other = next((item for item in _dimensions(columns, {spec["grupo"]})), None)
    if other:
        follow.append(_follow(f"Cruzar com {labels.get(other, other)}", spec, tipo="segmentos", grupo2=other))
    panel = {"titulo": f"{label.capitalize()} por {labels.get(spec['grupo'], spec['grupo'])}", "tipo": "barra", "sql": sql}
    if additive:
        panel["visual"] = PERCENT_VISUAL
    elif function in {"media", "mediana"} and columns[spec["medida"]["coluna"]]["distintos"] > 2 and not spec.get("peso"):
        # Com pesos, o grafico fica nas barras da media ponderada: os quartis da caixa seriam da amostra.
        # Caixa (so para medidas com mais de dois valores; num 0/1 a caixa nao diz nada): a distribuicao de cada grupo, e nao so o centro. Os bigodes vao de 5% a 95% para um extremo nao achatar o grafico.
        v = _q(spec["medida"]["coluna"]) + "::DOUBLE"
        quantiles = ", ".join(f"round(quantile_cont({v}, {q}), 4) AS {name}" for name, q in (("p5", 0.05), ("q1", 0.25), ("mediana", 0.5), ("q3", 0.75), ("p95", 0.95)))
        panel = {"titulo": f"Distribuição de {labels.get(spec['medida']['coluna'], spec['medida']['coluna'])} por {labels.get(spec['grupo'], spec['grupo'])}", "tipo": "caixa",
                 "sql": f"SELECT {g}::VARCHAR AS categoria, {quantiles}, round(avg({v}), 4) AS media, count(*) AS registros FROM {VIEW_NAME} WHERE {w} AND {spec_not_null(spec)} "
                        f"GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY {'media' if function == 'media' else 'mediana'} DESC, 1 LIMIT 25",
                 "visual": {"forma": "caixa", "y": function, "legenda": "A caixa vai do 1º ao 3º quartil, o traço é a mediana e as linhas vão de 5% a 95% dos registros."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


def spec_not_null(spec: dict) -> str:
    column = spec["medida"].get("coluna")
    return f"{_q(column)} IS NOT NULL" if column else "TRUE"


def _month_window(con, spec, date: str) -> tuple[str, dict | None]:
    period = complete_period(con, date)
    if not period or spec.get("inicio") or spec.get("fim"):
        return "", period
    d = _q(date)
    return f"{d} >= DATE {_lit(period['inicio'])} AND {d} < DATE {_lit(period['fim'])}", period


MONTH_NAMES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def _evolution(con, spec, columns, context, labels, roles) -> dict:
    d = _q(spec["data"])
    window, period = _month_window(con, spec, spec["data"])
    w = _where(spec, context, columns, (f"{d} IS NOT NULL", window))
    measure = _measure(spec, columns)[0]
    sql = f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') AS periodo, {measure} AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 1"
    rows = [(row[0], float(row[1])) for row in con.execute(sql).fetchall() if row[1] is not None]
    if len(rows) < 4:
        raise ValueError("São necessários ao menos 4 meses para analisar a evolução.")
    values = [row[1] for row in rows]
    month_numbers = [int(row[0][5:7]) for row in rows]
    middle = statistics.median(values)
    trend = est.trend_reading(values, month_numbers)
    slope, p_value = trend["inclinacao"], trend["p"]
    relative = 100 * slope / middle if middle else 0
    direction = "estável" if p_value >= 0.05 or abs(relative) < 0.5 else "em alta" if slope > 0 else "em queda"
    label = measure_label(spec, labels)
    if direction == "estável" and p_value >= 0.05 and abs(relative) >= 0.5:
        # Inclinacao que nao passa no teste nao e "variacao tipica": e uma estimativa sem confirmacao.
        answer = (f"{label.capitalize()} não tem tendência confirmada entre {rows[0][0]} e {rows[-1][0]}: a inclinação estimada, de {_num(relative, 1)}% ao mês, "
                  f"não se distingue da oscilação entre os meses (valor-p {_num(p_value, 2)}).")
    else:
        answer = f"{label.capitalize()} está {direction} entre {rows[0][0]} e {rows[-1][0]}, com variação típica de {_num(relative, 1)}% ao mês."
    details = [f"Maior mês: {max(rows, key=lambda r: r[1])[0]} ({_value(max(values), spec)}). Menor mês: {min(rows, key=lambda r: r[1])[0]} ({_value(min(values), spec)})."]
    if len(rows) >= 24 and sum(values[-24:-12]) and spec["medida"]["funcao"] in {"soma", "contagem"}:
        growth = 100 * (sum(values[-12:]) / sum(values[-24:-12]) - 1)
        details.append(f"Os últimos 12 meses ficaram {_num(abs(growth), 1)}% {'acima' if growth >= 0 else 'abaixo'} dos 12 anteriores.")
    seasonal = trend["sazonalidade"]
    if seasonal:
        share, seasonal_p = seasonal
        if trend["sazonal"]:
            detrended = np.array(values) - slope * np.arange(len(values))
            profile = {m: float(np.median(detrended[[i for i, x in enumerate(month_numbers) if x == m]])) for m in set(month_numbers)}
            strong, weak = max(profile, key=profile.get), min(profile, key=profile.get)
            details.append(f"Há sazonalidade: o mês do ano explica {_num(100 * share, 0)}% da oscilação sem tendência. {MONTH_NAMES[strong - 1].capitalize()} costuma ser o mais forte "
                           f"e {MONTH_NAMES[weak - 1]} o mais fraco. Por isso a tendência compara cada mês com o mesmo mês dos outros anos.")
        elif seasonal_p >= 0.05:
            details.append("Não há sazonalidade confirmada: o mês do ano não muda o resultado de forma consistente.")
    change = est.pettitt(values)
    if change and change["p"] < 0.05 and middle and abs(change["depois"] - change["antes"]) >= 0.05 * abs(middle) and 2 <= change["posicao"] <= len(values) - 2:
        details.append(f"Mudança de patamar a partir de {rows[change['posicao']][0]}: a mediana mensal passa de {_value(change['antes'], spec)} para {_value(change['depois'], spec)} "
                       f"(teste de Pettitt, valor-p {_p(change['p'])}).")
        cut = change["posicao"]
        flat = all(len(part) < 4 or est.mann_kendall(part)["p"] >= 0.05 for part in (values[:cut], values[cut:]))
        if flat and direction != "estável":
            answer += (f" A {'alta' if slope > 0 else 'queda'} veio de um degrau em {rows[cut][0]}, e não de um movimento contínuo: "
                       "antes e depois dele a série fica estável.")
        elif direction == "estável":
            answer += (f" Não há movimento contínuo, mas o patamar {'subiu' if change['depois'] > change['antes'] else 'caiu'} a partir de {rows[cut][0]}: "
                       f"a mediana mensal passou de {_value(change['antes'], spec)} para {_value(change['depois'], spec)}.")
    recent = values[-min(8, len(values)):]
    if len(values) >= 12 and statistics.median(recent):
        late = scipy_stats.theilslopes(recent, range(len(recent)))[0] / statistics.median(recent) * 100
        late_p = scipy_stats.kendalltau(range(len(recent)), recent).pvalue
        if direction != "estável" and (late_p >= 0.1 or late * relative < 0):
            answer += f" Nos últimos {len(recent)} meses o movimento perdeu força ({_num(late, 1)}% ao mês)."
    caveats = ["Tendência descreve o passado e não é uma projeção."]
    if trend.get("fator_autocorrelacao", 1.0) > 1.05:
        caveats.append("Meses vizinhos se parecem (autocorrelação). A confirmação da tendência foi corrigida para isso e fica mais exigente.")
    if len(values) < 24:
        caveats.append("Com menos de 24 meses não dá para separar tendência de sazonalidade: uma alta pode ser só a estação do ano.")
    if period and period.get("meses_excluidos") and window:
        caveats.append(f"{len(period['meses_excluidos'])} {'mês incompleto ficou' if len(period['meses_excluidos']) == 1 else 'meses incompletos ficaram'} fora.")
    follow = []
    dimension = next(iter(_dimensions(columns)), None)
    if dimension:
        follow.append(_follow(f"Quais grupos de {labels.get(dimension, dimension)} explicam a mudança?", spec, tipo="variacao", grupo=dimension))
    follow.append(_follow("Quais meses fogem do padrão?", spec, tipo="atipicos"))
    if len(values) >= 12:
        follow.append(_follow("Quanto deve dar nos próximos meses?", spec, tipo="previsao"))
    follow.append(_follow(f"O que mais explica {label}?", spec, tipo="fatores"))
    method = "Mann-Kendall sazonal de Hirsch, com inclinação de Sen por mês do ano" if trend["sazonal"] else "Mann-Kendall com correção de autocorrelação e inclinação de Theil-Sen"
    evidence = {"teste": method, "valor_p": float(p_value), "efeito": float(trend["tau"]), "efeito_nome": "τ de Kendall", "leitura": _effect(abs(trend["tau"]), (0.1, 0.3, 0.5)), "n": len(rows)}
    intercept = float(np.median(np.array(values) - slope * np.arange(len(values))))
    # Linha de tendencia gravada no SQL como numeros fixos, para o auditor reexecutar e ver o mesmo grafico.
    panel_sql = (f"WITH m AS ({sql}) SELECT periodo, valor, round({intercept!r} + {slope!r} * (row_number() OVER (ORDER BY periodo) - 1), 4) AS tendencia FROM m ORDER BY periodo")
    panel = {"titulo": f"{label.capitalize()} por mês", "tipo": "linha", "sql": panel_sql,
             "visual": {"series": ["valor", "tendencia"], "legenda": "Linha cheia: valor do mês. Tracejada: tendência estimada (inclinação robusta de Sen)."}}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


def _variation(con, spec, columns, context, labels, roles) -> dict:
    d, g = _q(spec["data"]), _q(spec["grupo"])
    window, _period = _month_window(con, spec, spec["data"])
    base = _where(spec, context, columns, (f"{d} IS NOT NULL", f"{g} IS NOT NULL", window))
    months = [row[0] for row in con.execute(f"SELECT DISTINCT strftime(date_trunc('month', {d}), '%Y-%m') FROM {VIEW_NAME} WHERE {base} ORDER BY 1").fetchall()]
    if len(months) < 2:
        raise ValueError("São necessários ao menos 2 meses para comparar períodos.")
    # Com 24 meses ou mais: 12 contra 12. De 13 a 23: os meses mais recentes contra os mesmos meses do ano anterior,
    # para a sazonalidade nao parecer mudanca. Com menos de 13: metade contra metade, com aviso.
    shift = lambda label, steps: f"{int(label[:4]) + (int(label[5:7]) - 1 + steps) // 12}-{(int(label[5:7]) - 1 + steps) % 12 + 1:02d}"
    if len(months) >= 24:
        size = 12
        period_a, period_b = months[-24:-12], months[-12:]
        alignment = "ano"
    elif len(months) >= 13 and shift(months[-1], -12) >= months[0]:
        size = min(12, len(months) - 12)
        period_b = months[-size:]
        period_a = [shift(month, -12) for month in period_b]
        alignment = "ano"
    else:
        size = len(months) // 2
        period_a, period_b = months[-2 * size:-size], months[-size:]
        alignment = "metade"
    function = spec["medida"]["funcao"]
    measure = _measure(spec, columns)[0]
    m = f"strftime(date_trunc('month', {d}), '%Y-%m')"
    in_a, in_b = f"{m} BETWEEN {_lit(period_a[0])} AND {_lit(period_a[-1])}", f"{m} BETWEEN {_lit(period_b[0])} AND {_lit(period_b[-1])}"
    value = _row_value(spec, columns)
    rows = con.execute(f"""SELECT {g}::VARCHAR, count(*) FILTER ({in_a}), count(*) FILTER ({in_b}),
        sum({value}) FILTER ({in_a}), sum({value}) FILTER ({in_b}) FROM {VIEW_NAME} WHERE {base} AND {spec_not_null(spec)} GROUP BY 1""").fetchall()
    na, nb = sum(row[1] for row in rows), sum(row[2] for row in rows)
    if not na or not nb:
        raise ValueError("Um dos períodos não tem registros.")
    # A mudanca supera a oscilacao normal? Totais: compara os meses de cada periodo. Medias e taxas: compara os registros.
    if function in {"soma", "contagem"}:
        monthly = dict(con.execute(f"SELECT {m}, ({measure})::DOUBLE FROM {VIEW_NAME} WHERE {base} AND {spec_not_null(spec)} AND ({in_a} OR {in_b}) GROUP BY 1").fetchall())
        series_a = np.array([monthly.get(month, 0.0) or 0.0 for month in period_a])
        series_b = np.array([monthly.get(month, 0.0) or 0.0 for month in period_b])
        check = est.welch(len(series_a), series_a.mean(), series_a.var(ddof=1), len(series_b), series_b.mean(), series_b.var(ddof=1)) if size >= 2 else None
        if check and size >= 2:
            check = (check[0], (check[1][0] * size, check[1][1] * size))
    else:
        v = f"({value})::DOUBLE"
        summary = con.execute(f"SELECT count(*) FILTER ({in_a}), avg({v}) FILTER ({in_a}), var_samp({v}) FILTER ({in_a}), "
                              f"count(*) FILTER ({in_b}), avg({v}) FILTER ({in_b}), var_samp({v}) FILTER ({in_b}) FROM {VIEW_NAME} WHERE {base} AND {spec_not_null(spec)}").fetchone()
        check = est.welch(*summary) if None not in summary else None
    label = measure_label(spec, labels)
    items = []
    if function in {"soma", "contagem"}:
        pick = (lambda row: (row[3] or 0, row[4] or 0)) if function == "soma" else (lambda row: (row[1], row[2]))
        total_a, total_b = sum(pick(row)[0] for row in rows), sum(pick(row)[1] for row in rows)
        change = total_b - total_a
        items = sorted(((row[0], pick(row)[1] - pick(row)[0]) for row in rows), key=lambda item: item[1], reverse=change >= 0)
        details = []
        answer_value = f"{_value(total_a, spec)} para {_value(total_b, spec)}"
    else:
        total_a, total_b = sum(row[3] or 0 for row in rows) / na, sum(row[4] or 0 for row in rows) / nb
        change = total_b - total_a
        mix, within = 0.0, 0.0
        contributions = []
        for row in rows:
            share_a, share_b = row[1] / na, row[2] / nb
            rate_a = (row[3] or 0) / row[1] if row[1] else total_a
            rate_b = (row[4] or 0) / row[2] if row[2] else rate_a
            mix_part, within_part = (share_b - share_a) * (rate_a - total_a), share_b * (rate_b - rate_a)
            mix += mix_part
            within += within_part
            contributions.append((row[0], mix_part + within_part))
        items = sorted(contributions, key=lambda item: item[1], reverse=change >= 0)
        details = [f"Mudança dentro dos grupos: {_num(within, 2)}. Mudança na composição entre grupos: {_num(mix, 2)}."]
        answer_value = f"{_value(total_a, spec)} para {_value(total_b, spec)}"
    leaders = [item for item in items[:3] if item[1] * change > 0]
    names = ", ".join(f"{name} ({_num(100 * part / change, 0)}% da mudança)" for name, part in leaders) if change else ""
    window_text = f"{period_a[0]} a {period_a[-1]} contra {period_b[0]} a {period_b[-1]}"
    word = "subiu" if change > 0 else "caiu" if change < 0 else "não mudou"
    answer = f"{label.capitalize()} {word} de {answer_value} ({window_text})."
    p_value = check[0] if check else None
    if p_value is not None and change:
        answer += (" A mudança supera a oscilação normal." if p_value < 0.05 else
                   " A mudança está dentro da oscilação normal: pode ser acaso, e a decomposição abaixo deve ser lida com cautela.")
        low, high = check[1]
        details.append(f"Intervalo de 95% da mudança: de {_value(low, spec)} a {_value(high, spec)}"
                       + (" (comparando os totais mensais de cada período)." if function in {"soma", "contagem"} else "."))
    if names:
        answer += f" Quem mais puxou: {names}."
    case = "sum(" + value + ")" if function == "soma" else "count(*)" if function == "contagem" else f"sum({value}) / nullif(count(*), 0)"
    filter_case = lambda cond: case.replace("sum(" + value + ")", f"sum({value}) FILTER ({cond})").replace("count(*)", f"count(*) FILTER ({cond})")
    sql = (f"SELECT {g}::VARCHAR AS categoria, coalesce({filter_case(in_b)}, 0) - coalesce({filter_case(in_a)}, 0) AS variacao FROM {VIEW_NAME} "
           f"WHERE {base} AND {spec_not_null(spec)} GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY round(abs(variacao), 6) DESC, 1 LIMIT 20")
    follow = []
    if leaders:
        selected = {"coluna": spec["grupo"], "op": "=", "valor": leaders[0][0]}
        follow.append(_follow(f"Como {leaders[0][0]} evoluiu?", spec, tipo="evolucao", filtros=[*spec["filtros"], selected]))
        follow.append(_follow(f"O que explica o resultado em {leaders[0][0]}?", spec, tipo="fatores", filtros=[*spec["filtros"], selected]))
    other = next((item for item in _dimensions(columns, {spec["grupo"]})), None)
    if other:
        follow.append(_follow(f"Decompor por {labels.get(other, other)}", spec, grupo=other))
    test_name = "teste t de Welch nos totais mensais" if function in {"soma", "contagem"} else "teste t de Welch nos registros"
    relative = 100 * change / total_a if total_a else None
    evidence = {"teste": f"Decomposição exata da variação por grupo; {test_name}", "valor_p": p_value, "efeito": relative, "efeito_nome": "variação (%)",
                "leitura": None, "n": na + nb}
    caveats = ["A decomposição mostra onde a mudança aconteceu, e não por que aconteceu."]
    if alignment == "ano" and size < 12:
        caveats.append(f"Para a sazonalidade não parecer mudança, os {size} meses mais recentes foram comparados com os mesmos meses do ano anterior.")
    elif alignment == "metade":
        caveats.append("Com menos de 13 meses não dá para comparar com o mesmo período do ano anterior: parte da mudança pode ser sazonal.")
    if function in {"media", "taxa"}:
        caveats.append("A contribuição de cada grupo soma a mudança dentro do grupo e o efeito da composição.")
    panel = {"titulo": f"Variação em {label} por {labels.get(spec['grupo'], spec['grupo'])}", "tipo": "barra", "sql": sql}
    if function in {"soma", "contagem"}:
        # Cascata: do total anterior ao atual, somando o que cada grupo acrescentou ou tirou. Os grupos menores ficam em Outros.
        a_value, b_value = f"coalesce({filter_case(in_a)}, 0)", f"coalesce({filter_case(in_b)}, 0)"
        panel = {"titulo": f"{label.capitalize()}: do período anterior ao atual, por {labels.get(spec['grupo'], spec['grupo'])}", "tipo": "cascata",
                 "visual": {"forma": "cascata", "legenda": f"Primeira barra: {period_a[0]} a {period_a[-1]}. Última: {period_b[0]} a {period_b[-1]}. As do meio mostram quanto cada grupo somou ou tirou."},
                 "sql": (f"WITH v AS (SELECT {g}::VARCHAR AS categoria, ({a_value})::DOUBLE AS a, ({b_value})::DOUBLE AS b FROM {VIEW_NAME} WHERE {base} AND {spec_not_null(spec)} GROUP BY 1), "
                         "r AS (SELECT categoria, b - a AS variacao, row_number() OVER (ORDER BY abs(b - a) DESC, categoria) AS n FROM v), t AS (SELECT sum(a) AS a, sum(b) AS b FROM v), "
                         "u AS (SELECT 'Período anterior' AS categoria, round(a, 2) AS valor, 'total' AS etapa, 0 AS ordem FROM t "
                         "UNION ALL SELECT categoria, round(variacao, 2), 'variacao', n FROM r WHERE n <= 12 "
                         "UNION ALL SELECT 'Outros', round(sum(variacao), 2), 'variacao', 13 FROM r WHERE n > 12 HAVING count(*) > 0 "
                         "UNION ALL SELECT 'Período atual', round(b, 2), 'total', 99 FROM t) SELECT categoria, valor, etapa FROM u ORDER BY ordem")}
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


def _factors(con, spec, columns, context, labels, roles) -> dict:
    target = spec["medida"].get("coluna")
    if spec["medida"]["funcao"] == "contagem":
        raise ValueError("Escolha uma medida numérica ou uma taxa para buscar fatores.")
    value = _row_value(spec, columns)
    w = _where(spec, context, columns, (spec_not_null(spec),))
    related = _stem(target) if target else set()
    condition_column = (spec["medida"].get("condicao") or {}).get("coluna")
    if condition_column:
        related |= _stem(condition_column)
    raw_target = set(re.split(r"_+", target.lower())) if target else set()
    labels = dict(labels)
    candidates = []

    def explained(group: str) -> float | None:
        # Winsoriza em p1 e p99 para extremos nao dominarem a variancia explicada.
        row = con.execute(f"""WITH b AS (SELECT {group} g, {value} v FROM {VIEW_NAME} WHERE {w} AND {group} IS NOT NULL),
            q AS (SELECT approx_quantile(v, 0.01) lo, approx_quantile(v, 0.99) hi FROM b),
            c AS (SELECT g, least(greatest(v, lo), hi) v FROM b, q), k AS (SELECT g FROM c GROUP BY 1 HAVING count(*) >= {spec['minimo']}),
            f AS (SELECT c.* FROM c JOIN k USING (g)), s AS (SELECT g, count(*) n, avg(v) m FROM f GROUP BY 1), t AS (SELECT avg(v) gm, var_pop(v) tv, count(*) tn FROM f)
            SELECT sum(n * (m - gm) * (m - gm)) / nullif(any_value(tn) * any_value(tv), 0), count(*), any_value(tn) FROM s, t""").fetchone()
        if row[0] is None or row[1] < 2:
            return None
        # Corrige o ganho artificial de colunas com muitas categorias. O valor-p vem do teste F da ANOVA de um fator.
        return max(0.0, 1 - (1 - row[0]) * (row[2] - 1) / max(1, row[2] - row[1])), est.eta_squared_p(row[0], row[1], row[2]), int(row[2])

    def numeric(x: list[float], y: list[float]) -> dict | None:
        """Mesma regua das categorias: variancia explicada pelas dez faixas da coluna, ajustada. O sinal vem de Spearman."""
        rho = scipy_stats.spearmanr(x, y).statistic
        binned = est.binned_eta(x, y)
        if rho is None or not math.isfinite(rho):
            return None
        n = len(x)
        if binned:
            eta, bins = binned
            adjusted = max(0.0, 1 - (1 - eta) * (n - 1) / max(1, n - bins))
            p_value = est.eta_squared_p(eta, bins, n)
        else:
            adjusted, p_value = float(rho * rho), None
        # Em U ou com faixa: as faixas explicam bem mais do que uma relacao sempre crescente ou decrescente.
        curved = binned is not None and adjusted >= 0.02 and adjusted > rho * rho + 0.05
        return {"forca": float(max(adjusted, rho * rho)), "sinal": float(rho), "valor_p": p_value, "curva": curved, "n": n}

    # A situacao costuma ser consequencia do resultado, e nao uma explicacao dele.
    skipped = {target, condition_column, roles.get("status") if spec.get("escopo", True) else None}
    for name in _dimensions(columns, skipped):
        tokens = set(re.split(r"_+", name.lower()))
        if _related(related, name) or (tokens & BAND_WORDS and (tokens - BAND_WORDS) & raw_target):
            continue  # uma faixa da propria medida explicaria o resultado de forma circular
        found = explained(f"{_q(name)}::VARCHAR")
        if found is not None:
            candidates.append({"coluna": name, "forca": found[0], "tipo": "categoria", "valor_p": found[1], "n": found[2]})
    # Atraso e prazo nao sao colunas: nascem da diferenca entre datas.
    delivery = _delivery_sql({key: item for key, item in roles.items() if item in columns})
    if delivery and delivery[2]:
        gap = f"date_diff('day', {_q(roles['data_prometida'])}::DATE, {delivery[0]}::DATE)"
        band = (f"CASE WHEN {gap} IS NULL THEN NULL WHEN {gap} <= 0 THEN '1. No prazo' WHEN {gap} <= 3 THEN '2. 1 a 3 dias de atraso' WHEN {gap} <= 7 THEN '3. 4 a 7 dias de atraso' "
                f"WHEN {gap} <= 14 THEN '4. 8 a 14 dias de atraso' ELSE '5. 15 dias ou mais' END")
        found = explained(f"({band})")
        if found is not None:
            labels["__atraso"] = "Atraso na entrega"
            candidates.append({"coluna": "__atraso", "forca": found[0], "tipo": "categoria", "expressao": f"({band})", "valor_p": found[1], "n": found[2]})
    if delivery:
        days = f"{delivery[1]}::DOUBLE"
        rows = con.execute(_sample(f"SELECT {days} x, {value} y FROM {VIEW_NAME} WHERE {w} AND {delivery[0]} IS NOT NULL")).fetchall()
        if len(rows) >= 30 and len({r[0] for r in rows}) > 2 and len({r[1] for r in rows}) > 1:
            found = numeric([r[0] for r in rows], [r[1] for r in rows])
            if found:
                labels["__prazo"] = "Prazo de entrega (dias)"
                candidates.append({"coluna": "__prazo", "tipo": "medida", "expressao": days, **found})
    seen = {item["coluna"] for item in candidates}
    for name, column in columns.items():
        if name == target or name == condition_column or name in seen or not _is_numeric(column) or column["taxa_nulos"] > 0.5 or column["distintos"] < 3:
            continue
        if _related(related, name):
            continue  # coluna derivada da propria medida explicaria o resultado de forma circular
        rows = con.execute(_sample(f"SELECT {_q(name)}::DOUBLE x, {value} y FROM {VIEW_NAME} WHERE {w} AND {_q(name)} IS NOT NULL")).fetchall()
        if len(rows) >= max(30, spec["minimo"]) and len({r[0] for r in rows}) > 2 and len({r[1] for r in rows}) > 1:
            found = numeric([r[0] for r in rows], [r[1] for r in rows])
            if found:
                candidates.append({"coluna": name, "tipo": "medida", **found})
    # Relacao quase exata costuma ser a mesma informacao ou um calculo, e nao uma explicacao.
    # Atraso e prazo vem de datas independentes da medida, entao nao entram nessa regra.
    is_derived = lambda item: item["forca"] >= DERIVED_LIMIT and not item["coluna"].startswith("__")
    derived = [item["coluna"] for item in candidates if is_derived(item)]
    candidates = sorted((item for item in candidates if not is_derived(item)), key=lambda item: item["forca"], reverse=True)
    if not candidates:
        raise ValueError("Não há colunas suficientes para buscar fatores.")
    # Muitas colunas testadas de uma vez: Benjamini-Hochberg sobre todas, antes de cortar as 8 primeiras.
    tested = [item for item in candidates if item.get("valor_p") is not None]
    for item, adjusted_p in zip(tested, est.bh([item["valor_p"] for item in tested])):
        item["valor_p_ajustado"] = adjusted_p
    total_tested = len(candidates)
    candidates = candidates[:8]
    label = measure_label(spec, labels)
    leader = candidates[0]
    names = ", ".join(f"{labels.get(item['coluna'], item['coluna'])} ({_num(item['forca'] * 100, 1)}%)" for item in candidates[:3])
    answer = f"As colunas mais ligadas a {label} são {names}."
    if leader["forca"] < 0.01:
        answer = f"Nenhuma coluna da base explica de forma relevante {label}. A mais próxima é {labels.get(leader['coluna'], leader['coluna'])} ({_num(leader['forca'] * 100, 1)}%)."
    def line(item: dict) -> str:
        share = "menos de 0,1%" if item["forca"] < 0.001 else f"{_num(item['forca'] * 100, 1)}%"
        text = f"{labels.get(item['coluna'], item['coluna'])}: explica {share} da variação"
        if item["tipo"] == "medida":
            text += ", com efeito que muda de sentido ao longo da faixa (curva)" if item.get("curva") else f", {'sobe junto' if item['sinal'] > 0 else 'em sentido oposto'}"
        adjusted_p = item.get("valor_p_ajustado")
        if adjusted_p is not None:
            text += ((", confirmado, mas sem peso prático" if item["forca"] < 0.01 else ", confirmado") if adjusted_p < 0.05
                     else ", sem confirmação estatística")
        return text + "."
    details = [line(item) for item in candidates]
    confirmed = [item for item in candidates if item.get("valor_p_ajustado", 1.0) < 0.05]
    if leader["forca"] >= 0.01 and leader.get("valor_p_ajustado") is not None and leader["valor_p_ajustado"] >= 0.05:
        answer += " Nenhuma delas passa no teste de acaso: trate como pista, não como conclusão."
    follow, panel = [], None
    if leader["tipo"] == "categoria":
        col = leader.get("expressao") or _q(leader["coluna"])
        measure = _measure(spec, columns)[0]
        panel = {"titulo": f"{label.capitalize()} por {labels.get(leader['coluna'], leader['coluna'])}", "tipo": "barra",
                 "sql": f"SELECT {col}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {w} AND {col} IS NOT NULL GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY {'1' if leader.get('expressao') else '2 DESC NULLS LAST'} LIMIT 25"}
    for item in candidates[:4]:
        if item["coluna"].startswith("__"):
            continue  # coluna calculada: o grafico ja mostra o detalhe
        if item["tipo"] == "categoria":
            follow.append(_follow(f"Comparar por {labels.get(item['coluna'], item['coluna'])}", spec, tipo="comparar", grupo=item["coluna"]))
        elif spec["medida"]["funcao"] in {"media", "mediana", "soma"}:
            follow.append(_follow(f"Ver relação com {labels.get(item['coluna'], item['coluna'])}", spec, tipo="relacao", x=item["coluna"]))
    if panel is None and candidates[0]["tipo"] == "medida" and spec["medida"]["funcao"] != "taxa":
        x = leader.get("expressao") or _q(leader["coluna"])
        y = _q(target)
        panel = {"titulo": f"{label.capitalize()} por faixa de {labels.get(leader['coluna'], leader['coluna'])}", "tipo": "linha",
                 "sql": _band_sql(con, x, y, f"{w} AND {x} IS NOT NULL")}
    evidence = {"teste": "Variância explicada ajustada (η²): por categoria e por dez faixas de cada medida; teste F com correção de Benjamini-Hochberg",
                "valor_p": leader.get("valor_p_ajustado"), "efeito": leader["forca"], "efeito_nome": "variação explicada",
                "leitura": _effect(leader["forca"], (0.01, 0.06, 0.14)), "n": leader.get("n"), "colunas_testadas": total_tested, "confirmadas": len(confirmed)}
    caveats = ["Mostra associação de uma coluna por vez. Colunas podem se sobrepor, então os percentuais não somam. Para o peso de cada uma descontando as demais, use Peso de cada fator.",
               "Colunas com o mesmo termo da medida foram excluídas para evitar explicação circular."]
    if spec["medida"]["funcao"] in {"media", "mediana", "taxa"} and len(candidates) >= 2:
        follow.insert(0, _follow(f"Quanto cada coluna pesa em {label}, descontando as demais?", spec, tipo="modelo"))
    if derived:
        caveats.append("Desconsideradas por terem relação quase exata com a medida, o que indica cálculo derivado: " + ", ".join(labels.get(name, name) for name in derived[:5]) + ".")
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


def _band_sql(con, x: str, y: str, where: str) -> str:
    """Poucos valores viram um ponto cada. Muitos viram dez faixas, sem repetir rotulos."""
    distinct = con.execute(f"SELECT count(DISTINCT {x}) FROM {VIEW_NAME} WHERE {where}").fetchone()[0]
    if distinct <= 15:
        return f"SELECT round({x}::DOUBLE, 2) AS faixa, avg({y}::DOUBLE) AS valor FROM {VIEW_NAME} WHERE {where} GROUP BY 1 HAVING count(*) >= 5 ORDER BY 1"
    return (f"WITH a AS (SELECT {x}::DOUBLE x, {y}::DOUBLE y FROM {VIEW_NAME} WHERE {where}), f AS (SELECT x, y, ntile(10) OVER (ORDER BY x) d FROM a), "
            "g AS (SELECT d, round(avg(x), 2) m, sum(y) s, count(*) n FROM f GROUP BY d) SELECT m AS faixa, sum(s) / sum(n) AS valor FROM g GROUP BY 1 ORDER BY 1")


def _relation(con, spec, columns, context, labels, roles) -> dict:
    x, y = _q(spec["x"]), _q(spec["medida"]["coluna"])
    w = _where(spec, context, columns, (f"{x} IS NOT NULL", f"{y} IS NOT NULL"))
    control = spec.get("grupo")
    extra = f", {_q(control)}::VARCHAR g" if control else ""
    rows = con.execute(_sample(f"SELECT {x}::DOUBLE x, {y}::DOUBLE y{extra} FROM {VIEW_NAME} WHERE {w}")).fetchall()
    if len(rows) < 30 or len({r[0] for r in rows}) < 3 or len({r[1] for r in rows}) < 2:
        raise ValueError("Não há registros ou variação suficientes.")
    test = scipy_stats.spearmanr([r[0] for r in rows], [r[1] for r in rows])
    rho, p_value = float(test.statistic), float(test.pvalue)
    strength = _effect(abs(rho), (0.1, 0.3, 0.5))
    x_name, label = labels.get(spec["x"], spec["x"]), measure_label(spec, labels)
    sense = "sobem juntas" if rho > 0 else "andam em sentidos opostos"
    feminine = {"pequeno": "pequena", "moderado": "moderada"}.get(strength, strength)
    answer = f"{x_name} e {label} {sense}, com relação {feminine} (Spearman {_num(rho, 2)})."
    if p_value >= 0.05 or abs(rho) < 0.1:
        answer = f"Não há relação relevante entre {x_name} e {label} (Spearman {_num(rho, 2)})."
    details = []
    interval = est.spearman_ci(rho, len(rows))
    if interval:
        details.append(f"Intervalo de 95% da correlação: de {_num(interval[0], 2)} a {_num(interval[1], 2)}, com {_num(len(rows), 0)} registros.")
    xs, ys = [r[0] for r in rows], [r[1] for r in rows]
    binned = est.binned_eta(xs, ys)
    if binned and binned[0] >= 0.02 and binned[0] > rho * rho + 0.05:
        answer += f" A relação não é sempre no mesmo sentido: as faixas de {x_name} explicam {_num(100 * binned[0], 1)}% da variação, bem mais do que a correlação indica (curva ou faixa ideal). Veja o gráfico."
    if p_value < 0.05 and abs(rho) >= 0.1:
        # Inclinacao robusta de Sen em ate 2.000 pontos da amostra reproduzivel: quanto a medida muda por unidade de x.
        part = rows[:2000]
        slope, method = scipy_stats.theilslopes([r[1] for r in part], [r[0] for r in part])[0], "inclinação robusta de Sen"
        if not slope:
            # Medidas com poucos valores, como notas de 1 a 5, zeram a inclinacao de Sen: usa a reta de minimos quadrados.
            slope, method = float(np.polyfit(xs, ys, 1)[0]), "reta de mínimos quadrados"
        if math.isfinite(slope) and slope:
            details.append(f"Em termos práticos: cada 1 a mais em {x_name} acompanha {'+' if slope > 0 else ''}{_num(slope, 4 if abs(slope) < 0.01 else 2)} "
                           f"em {labels.get(spec['medida']['coluna'], spec['medida']['coluna'])} ({method}).")
    if control:
        groups: dict[str, list[tuple[float, float]]] = {}
        for row in rows:
            groups.setdefault(row[2], []).append((row[0], row[1]))
        inner_x, inner_y = [], []
        for items in groups.values():
            if len(items) >= 5:
                mx, my = statistics.fmean(i[0] for i in items), statistics.fmean(i[1] for i in items)
                inner_x += [i[0] - mx for i in items]
                inner_y += [i[1] - my for i in items]
        if len(inner_x) >= 30:
            inside = float(scipy_stats.spearmanr(inner_x, inner_y).statistic)
            band = est.spearman_ci(inside, len(inner_x))
            text = f"Dentro de cada grupo de {labels.get(control, control)}, a relação é {_num(inside, 2)}" + (f" (de {_num(band[0], 2)} a {_num(band[1], 2)})" if band else "")
            if abs(rho) >= 0.1 and abs(inside) < abs(rho) / 2:
                text += ": boa parte da relação geral vem de diferenças entre os grupos, e não de dentro deles"
            elif abs(rho) >= 0.1 and inside * rho > 0:
                text += ": a relação se mantém dentro dos grupos"
            details.append(text + ".")
    # Dispersao com ate 1.500 pontos, escolhidos de forma reproduzivel. A reta de tendencia e calculada sobre eles.
    x_alias, y_alias = labels.get(spec["x"], spec["x"]), labels.get(spec["medida"]["coluna"], spec["medida"]["coluna"])
    if x_alias == y_alias:
        y_alias += " (medida)"
    sql = f"SELECT {x}::DOUBLE AS {_q(x_alias)}, {y}::DOUBLE AS {_q(y_alias)} FROM {VIEW_NAME} WHERE {w} ORDER BY hash({x}, {y}), 1, 2 LIMIT {SCATTER_POINTS}"
    dimension = next(iter(_dimensions(columns, {control} if control else set())), None)
    follow = [_follow(f"A relação se mantém dentro de {labels.get(dimension, dimension)}?", spec, grupo=dimension)] if dimension else []
    follow.append(_follow(f"O que mais explica {label}?", spec, tipo="fatores"))
    evidence = {"teste": "Correlação de Spearman, intervalo por Fisher z (Bonett-Wright)", "valor_p": p_value, "efeito": rho, "efeito_nome": "ρ", "leitura": strength, "n": len(rows)}
    panel = {"titulo": f"{y_alias} contra {x_name}", "tipo": "dispersao", "sql": sql,
             "visual": {"forma": "dispersao", "legenda": f"Cada ponto é um registro (até {_num(SCATTER_POINTS, 0)}, escolhidos de forma reproduzível). A reta é a tendência linear desses pontos."}}
    return _result(spec, labels, answer, details, evidence, ["Correlação não prova causa.", "Uma terceira variável pode explicar as duas."], panel, follow)


def _concentration(con, spec, columns, context, labels, roles) -> dict:
    if spec["medida"]["funcao"] not in {"soma", "contagem"}:
        raise ValueError("Concentração usa soma ou quantidade.")
    g = _q(spec["grupo"])
    measure = _measure(spec, columns)[0]
    w = _where(spec, context, columns, (f"{g} IS NOT NULL",))
    rows = con.execute(f"SELECT {g}::VARCHAR, {measure}::DOUBLE v FROM {VIEW_NAME} WHERE {w} GROUP BY 1 HAVING v > 0 ORDER BY v DESC").fetchall()
    if len(rows) < 3:
        raise ValueError("São necessários ao menos 3 grupos.")
    values = [row[1] for row in rows]
    total, count = sum(values), len(values)
    share = lambda fraction: 100 * sum(values[:max(1, round(count * fraction))]) / total
    hhi = sum((value / total) ** 2 for value in values)
    cumulative, needed = 0.0, 0
    for value in values:
        cumulative += value
        needed += 1
        if cumulative >= total * 0.8:
            break
    name = labels.get(spec["grupo"], spec["grupo"])
    answer = f"Os 10% maiores de {_num(count, 0)} grupos de {name} respondem por {_num(share(0.1), 1)}% do total. {_num(needed, 0)} grupos ({_num(100 * needed / count, 1)}%) chegam a 80%."
    inequality = est.gini(values)
    details = [f"Maior grupo: {rows[0][0]}, com {_num(100 * values[0] / total, 1)}%.", f"Os 1% maiores têm {_num(share(0.01), 1)}% e os 20% maiores têm {_num(share(0.2), 1)}%.",
               f"Índice HHI: {_num(hhi * 10000, 0)} ({'alta' if hhi >= 0.25 else 'moderada' if hhi >= 0.15 else 'baixa'} concentração entre grupos)."]
    if inequality is not None:
        details.insert(0, f"Índice de Gini: {_num(inequality, 2)} (0 é todos iguais e 1 é tudo em um só grupo); {'desigualdade alta' if inequality >= 0.6 else 'desigualdade moderada' if inequality >= 0.4 else 'desigualdade baixa'}.")
    if count < 20:
        details.append(f"Com só {count} grupos, os 10% maiores são {max(1, round(count * 0.1))} {'grupo' if max(1, round(count * 0.1)) == 1 else 'grupos'}: leia as faixas com cuidado.")
    zero = con.execute(f"SELECT count(*) FROM (SELECT {g} FROM {VIEW_NAME} WHERE {w} GROUP BY 1 HAVING coalesce({measure}, 0) <= 0)").fetchone()[0]
    if zero:
        details.append(f"{_num(zero, 0)} grupos com total zero ou negativo ficaram fora do cálculo.")
    sql = share_sql(f"{g}::VARCHAR", measure, w, 0, 15)
    date = _first_date(columns, roles)
    follow = [_follow(f"Comparar {name}", spec, tipo="comparar")]
    if date:
        follow.append(_follow(f"{name} continua ativo?", spec, tipo="retencao", entidade=spec["grupo"], data=date))
        follow.append(_follow(f"Quais grupos explicam a mudança?", spec, tipo="variacao", data=date))
    evidence = {"teste": "Curva de concentração (Lorenz), Gini e HHI", "valor_p": None, "efeito": inequality, "efeito_nome": "Gini",
                "leitura": None if inequality is None else "alta" if inequality >= 0.6 else "moderada" if inequality >= 0.4 else "baixa", "n": count, "hhi": hhi}
    sql = (f"WITH g AS (SELECT {g}::VARCHAR AS categoria, {measure}::DOUBLE AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1), "
           "p AS (SELECT categoria, valor, round(100.0 * valor / nullif(sum(valor) OVER (), 0), 1) AS percentual, "
           "round(100.0 * sum(valor) OVER (ORDER BY valor DESC, categoria ROWS UNBOUNDED PRECEDING) / nullif(sum(valor) OVER (), 0), 1) AS acumulado_pct FROM g WHERE valor > 0) "
           "SELECT categoria, valor, percentual, acumulado_pct FROM p ORDER BY valor DESC, categoria LIMIT 20")
    panel = {"titulo": f"Maiores grupos de {name}: % do total e % acumulado", "tipo": "pareto", "sql": sql,
             "visual": {**PERCENT_VISUAL, "forma": "pareto", "legenda": "As barras são a participação de cada grupo. A linha soma as participações, do maior para o menor."}}
    return _result(spec, labels, answer, details, evidence, ["Concentração alta não é, sozinha, um problema."], panel, follow)


def _segments(con, spec, columns, context, labels, roles) -> dict:
    a, b = _q(spec["grupo"]), _q(spec["grupo2"])
    measure = _measure(spec, columns)[0]
    if spec["medida"]["funcao"] in {"soma", "contagem"}:
        raise ValueError("Use média, mediana ou taxa para encontrar combinações fora do padrão.")
    w = _where(spec, context, columns, (f"{a} IS NOT NULL", f"{b} IS NOT NULL", spec_not_null(spec)))
    value = _row_value(spec, columns)
    overall = con.execute(f"SELECT {measure}::DOUBLE, count(*), sum({value})::DOUBLE, sum(({value})::DOUBLE * ({value})::DOUBLE) FROM {VIEW_NAME} WHERE {w}").fetchone()
    rows = con.execute(f"SELECT {a}::VARCHAR, {b}::VARCHAR, count(*) n, {measure}::DOUBLE v, sum({value})::DOUBLE, sum(({value})::DOUBLE * ({value})::DOUBLE) FROM {VIEW_NAME} WHERE {w} "
                       f"GROUP BY 1, 2 HAVING count(*) >= {spec['minimo']}").fetchall()
    rows = [row for row in rows if row[3] is not None]
    if len(rows) < 3 or overall[0] is None:
        raise ValueError("Não há combinações suficientes com o mínimo de registros.")
    pairs, first, second = con.execute(f"SELECT count(DISTINCT ({a}::VARCHAR, {b}::VARCHAR)), count(DISTINCT {a}), count(DISTINCT {b}) FROM {VIEW_NAME} WHERE {w}").fetchone()
    if pairs <= max(first, second):
        raise ValueError("Uma coluna determina a outra. Escolha colunas independentes.")
    # Cada combinacao contra o resto da base (teste t de Welch a partir de somas), com Benjamini-Hochberg sobre todas as testadas.
    total_n, total_sum, total_square = overall[1], overall[2] or 0.0, overall[3] or 0.0
    tests = []
    weighted = None
    if spec.get("peso"):
        # Com pesos: cada combinacao contra o resto pelas somas ponderadas (linearizacao), subtraindo do total.
        wsql = pesos.sums_sql(value, pesos.weight_sql(spec["peso"]))
        weighted = (con.execute(f"SELECT {wsql} FROM {VIEW_NAME} WHERE {w}").fetchone(),
                    {(r[0], r[1]): r[2:] for r in con.execute(f"SELECT {a}::VARCHAR, {b}::VARCHAR, {wsql} FROM {VIEW_NAME} WHERE {w} GROUP BY 1, 2").fetchall()})
    for row in rows:
        if weighted:
            part = weighted[1].get((row[0], row[1]))
            item, rest = (pesos.estimate(part), pesos.estimate(pesos.subtract(weighted[0], part))) if part else (None, None)
            check = est.welch(*pesos.as_welch(rest), *pesos.as_welch(item)) if item and rest else None
            tests.append(check[0] if check else 1.0)
            continue
        n, total, square = row[2], row[4] or 0.0, row[5] or 0.0
        rest_n = total_n - n
        if n < 2 or rest_n < 2:
            tests.append(1.0)
            continue
        mean, rest_mean = total / n, (total_sum - total) / rest_n
        var = max((square - n * mean * mean) / (n - 1), 0.0)
        rest_var = max(((total_square - square) - rest_n * rest_mean * rest_mean) / (rest_n - 1), 0.0)
        check = est.welch(rest_n, rest_mean, rest_var, n, mean, var)
        tests.append(check[0] if check else 1.0)
    adjusted = est.bh(tests)
    # Parte do desvio vem de cada coluna sozinha: o esperado somando os dois efeitos principais. O que sobra e a interacao.
    by_a = dict(con.execute(f"SELECT {a}::VARCHAR, {measure}::DOUBLE FROM {VIEW_NAME} WHERE {w} GROUP BY 1").fetchall())
    by_b = dict(con.execute(f"SELECT {b}::VARCHAR, {measure}::DOUBLE FROM {VIEW_NAME} WHERE {w} GROUP BY 1").fetchall())
    expected = lambda row: (by_a.get(row[0]) or overall[0]) + (by_b.get(row[1]) or overall[0]) - overall[0]
    scored = [(row, p) for row, p in zip(rows, adjusted)]
    ranked = sorted(scored, key=lambda item: (item[1] >= 0.05, -abs(item[0][3] - overall[0]) * math.sqrt(item[0][2])))
    confirmed = [item for item in scored if item[1] < 0.05]
    top = ranked[:5]
    label = measure_label(spec, labels)
    leader, leader_p = top[0]
    answer = f"A combinação que mais foge do padrão é {leader[0]} com {leader[1]}: {_value(leader[3], spec)}, contra {_value(overall[0], spec)} no geral ({_num(leader[2], 0)} registros)."
    if not confirmed:
        answer = (f"Nenhuma combinação foge do padrão além do acaso, entre {len(rows)} testadas. A mais distante é {leader[0]} com {leader[1]}: "
                  f"{_value(leader[3], spec)}, contra {_value(overall[0], spec)} no geral ({_num(leader[2], 0)} registros).")
    else:
        answer += f" {len(confirmed)} de {len(rows)} combinações têm diferença confirmada, já descontado o número de testes."
    details = []
    guess = expected(leader)
    if math.isfinite(guess) and abs(leader[3] - overall[0]) > 0:
        own = leader[3] - guess
        explained_share = 1 - own / (leader[3] - overall[0])
        if explained_share >= 0.8:
            details.append(f"Quase todo o desvio de {leader[0]} com {leader[1]} já vem de cada coluna sozinha (esperado {_value(guess, spec)} somando os dois efeitos): "
                           "não é uma combinação especial, é a soma de dois efeitos.")
        else:
            details.append(f"Somando o efeito de {leader[0]} e o de {leader[1]} separadamente, o esperado seria {_value(guess, spec)}. "
                           f"A combinação vai {_num(abs(own), 1) + ' pontos percentuais' if spec['medida']['funcao'] == 'taxa' else _value(abs(own), spec)} "
                           f"{'além' if own * (leader[3] - overall[0]) > 0 else 'aquém'} disso: há um efeito próprio do encontro das duas.")
    details += [f"{row[0]} · {row[1]}: {_value(row[3], spec)} em {_num(row[2], 0)} registros{', confirmada' if p < 0.05 else ', sem confirmação'}." for row, p in top[1:]]
    sql = (f"SELECT {a}::VARCHAR || ' · ' || {b}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY {a}, {b} HAVING count(*) >= {spec['minimo']} "
           f"ORDER BY abs(({measure})::DOUBLE - {overall[0]!r}) * sqrt(count(*)) DESC, 1 LIMIT 15")
    chosen = [{"coluna": spec["grupo"], "op": "=", "valor": leader[0]}, {"coluna": spec["grupo2"], "op": "=", "valor": leader[1]}]
    follow = [_follow("O que explica esta combinação?", spec, tipo="fatores", filtros=[*spec["filtros"], *chosen])]
    date = _first_date(columns, roles)
    if date:
        follow.append(_follow("Como esta combinação evoluiu?", spec, tipo="evolucao", data=date, filtros=[*spec["filtros"], *chosen]))
    evidence = {"teste": "Cada combinação contra o resto (teste t de Welch), com correção de Benjamini-Hochberg", "valor_p": float(leader_p),
                "efeito": abs(leader[3] - overall[0]), "efeito_nome": "distância da média geral", "leitura": None, "n": overall[1],
                "combinacoes_testadas": len(rows), "confirmadas": len(confirmed)}
    if weighted:
        evidence["teste"] = "Cada combinação contra o resto (Welch com pesos amostrais e variância por linearização), com correção de Benjamini-Hochberg"
    first_name, second_name = labels.get(spec["grupo"], spec["grupo"]), labels.get(spec["grupo2"], spec["grupo2"])
    if first_name == second_name:
        second_name += " (2)"
    heat = (f"WITH t AS (SELECT {a}::VARCHAR AS l, {b}::VARCHAR AS c, ({measure})::DOUBLE AS v, count(*) AS n FROM {VIEW_NAME} WHERE {w} GROUP BY 1, 2 HAVING count(*) >= {spec['minimo']}), "
            f"rl AS (SELECT l FROM t GROUP BY 1 ORDER BY sum(n) DESC, 1 LIMIT {HEAT_LEVELS}), rc AS (SELECT c FROM t GROUP BY 1 ORDER BY sum(n) DESC, 1 LIMIT {HEAT_LEVELS}) "
            f"SELECT l AS {_q(first_name)}, c AS {_q(second_name)}, round(v, 4) AS valor, n AS registros FROM t WHERE l IN (SELECT l FROM rl) AND c IN (SELECT c FROM rc) ORDER BY 1, 2")
    panel = {"titulo": f"{label.capitalize()} por {first_name} e {second_name}", "tipo": "calor", "sql": heat,
             "visual": {"forma": "calor", "legenda": f"Cores mais intensas indicam valores maiores. Só combinações com ao menos {spec['minimo']} registros."}}
    caveats = [f"Só combinações com ao menos {spec['minimo']} registros.",
               f"Foram testadas {len(rows)} combinações; a correção de Benjamini-Hochberg limita a 5% a proporção esperada de falsos achados entre as confirmadas."]
    if spec["medida"]["funcao"] == "mediana":
        caveats.append("O teste compara médias; a mediana aparece só como valor da combinação.")
    return _result(spec, labels, answer, details, evidence, caveats, panel, follow)


def _retention(con, spec, columns, context, labels, roles) -> dict:
    e, d = _q(spec["entidade"]), _q(spec["data"])
    window, _period = _month_window(con, spec, spec["data"])
    w = _where(spec, context, columns, (f"{e} IS NOT NULL", f"{d} IS NOT NULL", window))
    base = f"a AS (SELECT {e}::VARCHAR k, date_trunc('month', {d})::DATE m FROM {VIEW_NAME} WHERE {w} GROUP BY 1, 2), f AS (SELECT k, min(m) p FROM a GROUP BY 1), l AS (SELECT max(m) u FROM a)"
    sql = (f"WITH {base}, h AS (SELECT unnest([1, 2, 3, 6, 9, 12]) AS n), c AS (SELECT h.n, f.k, f.p FROM f, h, l WHERE f.p + to_months(h.n) <= l.u) "
           "SELECT c.n AS meses, round(100.0 * count(DISTINCT a.k) / count(DISTINCT c.k), 1) AS ativos_pct FROM c LEFT JOIN a ON a.k = c.k AND a.m > c.p AND a.m <= c.p + to_months(c.n) GROUP BY 1 ORDER BY 1")
    curve = con.execute(sql).fetchall()
    if not curve:
        raise ValueError("O período é curto demais para medir retorno.")
    entities, single = con.execute(f"WITH {base}, s AS (SELECT k, count(*) n FROM a GROUP BY 1) SELECT count(*), count(*) FILTER (n = 1) FROM s").fetchone()
    inactive = con.execute(f"""WITH {base}, r AS (SELECT DISTINCT a.k FROM a, l WHERE a.m > l.u - to_months(3))
        SELECT count(*), count(*) FILTER (r.k IS NULL) FROM f CROSS JOIN l LEFT JOIN r ON r.k = f.k WHERE f.p <= l.u - to_months(6)""").fetchone()
    name = labels.get(spec["entidade"], spec["entidade"]).replace(" (principal)", "")
    point = next((row for row in curve if row[0] == 6), curve[-1])
    horizon = int(point[0])
    # Safras por trimestre do primeiro mes: so quem ja teve tempo de completar o prazo.
    cohorts = con.execute(f"""WITH {base}, r AS (SELECT f.k, f.p, bool_or(a.m > f.p AND a.m <= f.p + to_months({horizon})) AS voltou FROM f JOIN a USING (k), l
        WHERE f.p + to_months({horizon}) <= l.u GROUP BY 1, 2)
        SELECT strftime(p, '%Y') || '-T' || quarter(p) AS safra, count(*), count(*) FILTER (voltou) FROM r GROUP BY 1 HAVING count(*) >= {spec['minimo']} ORDER BY 1""").fetchall()
    eligible = sum(row[1] for row in cohorts) or None
    returned = sum(row[2] for row in cohorts)
    answer = f"{name}: {_num(point[1], 1)}% tiveram nova atividade em até {horizon} meses depois do primeiro mês."
    interval = est.wilson(point[1] / 100 * eligible, eligible) if eligible else None
    details = [f"{_num(entities, 0)} no total, e {_num(100 * single / entities, 1)}% tiveram atividade em um único mês."]
    if interval:
        details.insert(0, f"Intervalo de 95%: de {_num(100 * interval[0], 1)}% a {_num(100 * interval[1], 1)}%.")
    p_value = None
    if len(cohorts) >= 2:
        table = [[row[2], row[1] - row[2]] for row in cohorts]
        if all(sum(column) > 0 for column in zip(*table)):
            p_value = float(scipy_stats.chi2_contingency(table)[1])
        rates = [(row[0], 100 * row[2] / row[1]) for row in cohorts]
        best, worst = max(rates, key=lambda item: item[1]), min(rates, key=lambda item: item[1])
        verdict = ("a diferença entre safras é estatisticamente confirmada" if p_value is not None and p_value < 0.05
                   else "a diferença entre safras não é estatisticamente confirmada")
        if round(best[1], 1) == round(worst[1], 1):
            details.append(f"Por safra (trimestre da primeira atividade), o retorno em até {horizon} meses é {_num(best[1], 1)}% em todas as {len(rates)} safras.")
        else:
            details.append(f"Por safra (trimestre da primeira atividade), o retorno em até {horizon} meses vai de {_num(worst[1], 1)}% ({worst[0]}) a {_num(best[1], 1)}% ({best[0]}); {verdict}.")
        recent, older = rates[-1][1], statistics.fmean(item[1] for item in rates[:-1])
        if p_value is not None and p_value < 0.05 and abs(recent - older) >= 2:
            answer += f" A safra mais recente ({rates[-1][0]}) {'volta mais' if recent > older else 'volta menos'} que as anteriores ({_num(recent, 1)}% contra {_num(older, 1)}%)."
    if inactive[0]:
        details.append(f"Entre os que começaram há pelo menos 6 meses, {_num(100 * inactive[1] / inactive[0], 1)}% não tiveram atividade nos últimos 3 meses.")
    measure = {"funcao": "contagem", "coluna": None, "condicao": None}
    follow = [_follow(f"Quanto se concentra em poucos de {name}?", {**spec, "medida": measure}, tipo="concentracao", grupo=spec["entidade"])]
    evidence = {"teste": "Curva de retorno por safra; intervalo de Wilson; safras comparadas pelo qui-quadrado" if p_value is not None else "Curva de retorno por safra; intervalo de Wilson",
                "valor_p": p_value, "efeito": point[1], "efeito_nome": f"% com retorno em até {horizon} meses", "leitura": None, "n": entities}
    caveats = ["Cada ponto considera só quem já teve tempo de completar aquele prazo.", "Depende de o identificador representar a mesma entidade ao longo do tempo."]
    return _result(spec, labels, answer, details, evidence, caveats, {"titulo": f"{name}: % com nova atividade em até N meses", "tipo": "linha", "sql": sql}, follow)


def _atypical(con, spec, columns, context, labels, roles) -> dict:
    d = _q(spec["data"])
    window, _period = _month_window(con, spec, spec["data"])
    w = _where(spec, context, columns, (f"{d} IS NOT NULL", window))
    measure = _measure(spec, columns)[0]
    sql = f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') AS periodo, {measure} AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 1"
    rows = [(row[0], float(row[1])) for row in con.execute(sql).fetchall() if row[1] is not None]
    if len(rows) < 8:
        raise ValueError("São necessários ao menos 8 meses.")
    month_numbers = [int(row[0][5:7]) for row in rows]
    # Totais dependem do numero de dias do mes: fevereiro nao pode parecer queda. A deteccao usa o ritmo por dia.
    additive = spec["medida"]["funcao"] in {"soma", "contagem"}
    days = [calendar.monthrange(int(row[0][:4]), int(row[0][5:7]))[1] / 30.4375 if additive else 1.0 for row in rows]
    values = [row[1] / factor for row, factor in zip(rows, days)]
    scores, level, adjust, seasonal = est.monthly_outliers(values, month_numbers)
    expected = [guess * factor for guess, factor in zip(level, days)]
    flagged = sorted(((z, rows[i][0], rows[i][1], expected[i]) for i, z in enumerate(scores)), key=lambda item: abs(item[0]), reverse=True)
    # Alem de improvavel, o desvio precisa ter tamanho pratico: 5% do esperado ou mais.
    flagged = [item for item in flagged if abs(item[0]) > 3.5 and (not item[3] or abs(item[2] / item[3] - 1) >= 0.05)]
    label = measure_label(spec, labels)
    answer = (f"{len(flagged)} de {len(rows)} meses {'foge' if len(flagged) == 1 else 'fogem'} do padrão em {label}." if flagged else f"Nenhum mês foge do padrão em {label}.")
    details = [f"{month}: {_value(value, spec)}, {'acima' if z > 0 else 'abaixo'} do esperado ({_value(guess, spec)}){' para a época do ano e a vizinhança' if adjust else ' para a vizinhança'}."
               for z, month, value, guess in flagged[:5]]
    if additive:
        details.append("Os totais foram comparados pelo ritmo por dia, para meses curtos, como fevereiro, não parecerem queda.")
    if adjust:
        details.append(f"A sazonalidade foi descontada: o mês do ano explica {_num(100 * seasonal[0], 0)}% da oscilação, e um pico que se repete todo ano não é marcado.")
    elif len(values) < 24:
        details.append("Com menos de 24 meses, a sazonalidade não pode ser descontada: um pico de época do ano pode aparecer como atípico.")
    follow = []
    if flagged:
        month = flagged[0][1]
        year, number = int(month[:4]), int(month[5:7])
        end = f"{year + (number == 12)}-{1 if number == 12 else number + 1:02d}-01"
        dimension = next(iter(_dimensions(columns)), None)
        if dimension:
            follow.append(_follow(f"O que aconteceu em {month}?", spec, tipo="comparar", grupo=dimension, inicio=f"{month}-01", fim=end))
    method = "z robusto sobre a mediana móvel de 7 meses" + (" e o efeito do mês do ano" if adjust else "")
    evidence = {"teste": method, "valor_p": None, "efeito": abs(flagged[0][0]) if flagged else None, "efeito_nome": "z robusto", "leitura": None, "n": len(rows), "consulta_dados": sql}
    table = [[month, _round4(value), _round4(guess)] for (month, value), guess in zip(rows, expected)]
    panel = {"titulo": f"{label.capitalize()} por mês: realizado e esperado", "tipo": "linha", "sql": None,
             "visual": {"series": ["valor", "esperado"], "legenda": "Linha cheia: valor do mês. Tracejada: esperado pela vizinhança" + (" e pela época do ano." if adjust else ".")}}
    caveats = ["Um mês atípico pode ser evento real, mudança de regra ou erro de carga.", "Marcado quando fica a mais de 3,5 desvios robustos do esperado e a 5% ou mais dele."]
    output = _result(spec, labels, answer, details, evidence, caveats, panel, follow)
    output["resultado"] = _digest(["periodo", "valor", "esperado"], table)
    return output


def _round4(value: float | None) -> float | None:
    return round(float(value), 4) + 0.0 if value is not None and math.isfinite(value) else None


def _digest(columns: list[str], rows: list[list]) -> dict:
    """Resultado calculado em Python, com hash como os paineis SQL."""
    result = {"erro": None, "colunas": columns, "linhas": rows, "truncado": False}
    result["sha256"] = hashlib.sha256(json.dumps([columns, rows], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return result


def share_sql(group: str, measure: str, where: str, minimum: int = 0, limit: int = 25, order: str = "valor DESC") -> str:
    """Valor e participacao no total. A participacao usa todos os grupos, antes do limite e do minimo."""
    keep = f"WHERE n >= {int(minimum)} " if minimum else ""
    return (f"WITH g AS (SELECT {group} AS categoria, count(*) AS n, {measure} AS valor FROM {VIEW_NAME} WHERE {where} GROUP BY 1), "
            f"p AS (SELECT categoria, n, valor, round(100.0 * valor / nullif(sum(valor) OVER (), 0), 1) AS percentual FROM g) "
            f"SELECT categoria, valor, percentual FROM p {keep}ORDER BY {order} NULLS LAST LIMIT {int(limit)}")


def _features(spec: dict, columns: dict, roles: dict) -> tuple[list[dict], list[str]]:
    """Colunas candidatas a explicar a medida, sem explicacao circular nem consequencia do resultado."""
    target = spec["medida"].get("coluna")
    condition = (spec["medida"].get("condicao") or {}).get("coluna")
    related = (_stem(target) if target else set()) | (_stem(condition) if condition else set())
    raw_target = set(re.split(r"_+", target.lower())) if target else set()
    skipped = {target, condition, roles.get("status") if spec.get("escopo", True) else None, roles.get("peso")}
    chosen, excluded = [], []
    # Atraso e prazo entram primeiro: nascem de datas e costumam ser os fatores de operacao mais fortes.
    delivery = _delivery_sql({key: item for key, item in roles.items() if item in columns})
    if delivery and delivery[2]:
        gap = f"date_diff('day', {_q(roles['data_prometida'])}::DATE, {delivery[0]}::DATE)"
        # Em faixas, porque o efeito do atraso nao e uma reta: 1 dia pesa diferente de 15.
        band = (f"CASE WHEN {gap} IS NULL THEN NULL WHEN {gap} <= 0 THEN 'no prazo' WHEN {gap} <= 3 THEN '1 a 3 dias de atraso' "
                f"WHEN {gap} <= 7 THEN '4 a 7 dias de atraso' WHEN {gap} <= 14 THEN '8 a 14 dias de atraso' ELSE '15 dias ou mais de atraso' END")
        chosen.append({"nome": "__atraso", "expressao": f"({band})", "tipo": "categoria"})
    if delivery:
        chosen.append({"nome": "__prazo", "expressao": f"{delivery[1]}::DOUBLE", "tipo": "medida"})
    for name in _dimensions(columns, skipped):
        tokens = set(re.split(r"_+", name.lower()))
        if _related(related, name) or (tokens & BAND_WORDS and (tokens - BAND_WORDS) & raw_target) or columns[name]["distintos"] > MODEL_LEVELS * 3:
            excluded.append(name)
            continue
        chosen.append({"nome": name, "expressao": f"{_q(name)}::VARCHAR", "tipo": "categoria"})
    as_category = {item["nome"] for item in chosen}
    for name, column in columns.items():
        if name in skipped or not _is_numeric(column) or column["taxa_nulos"] > 0.5 or column["distintos"] < 3 or column["classe"] == "identificador":
            continue
        if name in as_category:
            continue  # Uma nota de 1 a 5 ja entrou como categoria: entrar de novo como medida repetiria a mesma coluna.
        if _related(related, name):
            excluded.append(name)
            continue
        chosen.append({"nome": name, "expressao": f"{_q(name)}::DOUBLE", "tipo": "medida"})
    return chosen, list(dict.fromkeys(excluded))


def strongest_features(con, features: list[dict], value: str, where: str, limit: int = MODEL_FEATURES) -> tuple[list[dict], list[str]]:
    """Com mais colunas do que o modelo comporta, ficam as que mais explicam a medida sozinhas (eta² numa amostra),
    e nao as primeiras da base: uma coluna forte nunca fica de fora so pela posicao."""
    if len(features) <= limit:
        return features, []
    query = f"SELECT {value} AS y, " + ", ".join(f"{item['expressao']} AS f{index}" for index, item in enumerate(features)) + f" FROM {VIEW_NAME} WHERE {where}"
    rows = [row for row in con.execute(_sample(query, 20_000)).fetchall() if row[0] is not None and math.isfinite(row[0])]
    y = np.array([row[0] for row in rows], dtype=float)
    if len(y):
        y = np.clip(y, *np.quantile(y, [0.01, 0.99]))
    scores = []
    for index, item in enumerate(features, 1):
        if item["tipo"] == "medida":
            pairs = [(row[index], target) for row, target in zip(rows, y) if row[index] is not None and math.isfinite(row[index])]
            score = est.binned_eta(np.array([a for a, _ in pairs]), np.array([b for _, b in pairs])) if len(pairs) >= 30 else None
            score = score[0] if isinstance(score, tuple) else score
        else:
            keys = ["não informado" if row[index] is None else str(row[index]) for row in rows]
            score = _eta_from_labels(keys, y)
        scores.append((score or 0.0, -index))
    order = sorted(range(len(features)), key=lambda i: scores[i], reverse=True)
    keep = sorted(order[:limit])
    return [features[i] for i in keep], [features[i]["nome"] for i in order[limit:]]


def _eta_from_labels(keys: list[str], y: np.ndarray) -> float:
    total = float(((y - y.mean()) ** 2).sum())
    if not total:
        return 0.0
    sums: dict[str, list[float]] = {}
    for key, target in zip(keys, y):
        sums.setdefault(key, []).append(target)
    between = sum(len(items) * (np.mean(items) - y.mean()) ** 2 for items in sums.values())
    return float(between / total)


def design_matrix(rows: list, features: list[dict], spec: dict) -> tuple[np.ndarray, list[str], list, dict]:
    """Matriz do modelo: medidas padronizadas e categorias em colunas 0/1, com a mais comum como referencia."""
    blocks, names, groups = [np.ones((len(rows), 1))], ["intercepto"], []
    references = {}
    for index, item in enumerate(features, 1):
        values = [row[index] for row in rows]
        start = sum(block.shape[1] for block in blocks)
        if item["tipo"] == "medida":
            data = np.array([np.nan if v is None else float(v) for v in values])
            missing = np.isnan(data)
            if missing.all() or np.nanstd(data) == 0:
                continue
            data[missing] = np.nanmedian(data)
            spread = data.std()
            columns_block = [(data - data.mean()) / spread]
            labels_block = [f"{item['nome']}|+1 desvio ({_num(spread, 2)})"]
            if missing.mean() > 0.01:
                columns_block.append(missing.astype(float))
                labels_block.append(f"{item['nome']}|sem informação")
            block = np.column_stack(columns_block)
        else:
            text = ["não informado" if v is None else str(v) for v in values]
            counts: dict[str, int] = {}
            for v in text:
                counts[v] = counts.get(v, 0) + 1
            kept = [level for level, count in sorted(counts.items(), key=lambda pair: -pair[1]) if count >= max(30, spec["minimo"])][:MODEL_LEVELS]
            if len(kept) < 2:
                continue
            reference = kept[0]
            references[item["nome"]] = reference
            mapped = [v if v in kept else "outros" for v in text]
            levels = [level for level in dict.fromkeys(mapped) if level != reference]
            block = np.column_stack([[1.0 if v == level else 0.0 for v in mapped] for level in levels])
            labels_block = [f"{item['nome']}|{level}" for level in levels]
        blocks.append(block)
        names += labels_block
        groups.append((item["nome"], list(range(start, start + block.shape[1]))))
    if not groups:
        raise ValueError("As colunas disponíveis não variam o suficiente para o modelo.")
    return np.column_stack(blocks), names, groups, references


def _drop_duplicates(x: np.ndarray, names: list[str], groups: list, limit: float = 0.98) -> tuple[np.ndarray, list[str], list, list[tuple[str, str]]]:
    """Tira do modelo a medida que repete outra quase exatamente, como desconto sempre igual a 10% do valor."""
    single = [(name, positions[0]) for name, positions in groups if len(positions) == 1 and x[:, positions[0]].std() > 0]
    dropped: list[tuple[str, str]] = []
    gone: set[str] = set()
    for a in range(len(single)):
        for b in range(a + 1, len(single)):
            if single[a][0] in gone or single[b][0] in gone:
                continue
            if abs(np.corrcoef(x[:, single[a][1]], x[:, single[b][1]])[0, 1]) >= limit:
                gone.add(single[b][0])
                dropped.append((single[b][0], single[a][0]))
    if not gone or len(gone) == len(groups):
        return x, names, groups, []
    keep_positions = [0] + [i for name, positions in groups if name not in gone for i in positions]
    remap = {old: new for new, old in enumerate(keep_positions)}
    new_groups = [(name, [remap[i] for i in positions]) for name, positions in groups if name not in gone]
    return x[:, keep_positions], [names[i] for i in keep_positions], new_groups, dropped


def _model(con, spec, columns, context, labels, roles) -> dict:
    """Regressao linear multipla: o peso de cada coluna descontando as demais."""
    if spec["medida"]["funcao"] not in {"media", "mediana", "taxa"}:
        raise ValueError("O modelo explica uma média ou uma taxa. Escolha uma delas.")
    labels = {**labels, "__atraso": "Atraso na entrega", "__prazo": "Prazo de entrega (dias)"}
    features, excluded = _features(spec, columns, roles)
    if not features:
        raise ValueError("Não há colunas suficientes para montar o modelo.")
    value = _row_value(spec, columns)
    w = _where(spec, context, columns, (spec_not_null(spec),))
    features, left_out = strongest_features(con, features, value, w)
    excluded += left_out
    weight_column = pesos.weight_sql(spec["peso"]) if spec.get("peso") else None
    query = (f"SELECT {value} AS y, " + ", ".join(f"{item['expressao']} AS f{index}" for index, item in enumerate(features))
             + (f", {weight_column} AS peso_amostral" if weight_column else "") + f" FROM {VIEW_NAME} WHERE {w}" + (f" AND {weight_column} IS NOT NULL" if weight_column else ""))
    total_rows = con.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
    rows = con.execute(_sample(query)).fetchall()
    rows = [row for row in rows if row[0] is not None and math.isfinite(row[0])]
    sample_weights = None
    if weight_column:
        # Minimos quadrados ponderados: cada registro pesa o quanto representa da populacao (pesos normalizados para media 1).
        sample_weights = np.array([row[-1] for row in rows], dtype=float)
        rows = [row[:-1] for row in rows]
    if len(rows) < max(100, spec["minimo"] * 3):
        raise ValueError("São necessários mais registros para montar o modelo.")
    # A divisao entre ajuste e validacao depende do conteudo, e nao da ordem em que o motor devolve as linhas.
    order = sorted(range(len(rows)), key=lambda i: hashlib.sha256(repr(rows[i]).encode("utf-8")).digest())
    rows = [rows[i] for i in order]
    weights = np.ones(len(rows)) if sample_weights is None else sample_weights[order] / sample_weights[order].mean()
    y = np.array([row[0] for row in rows], dtype=float)
    clipped = 0
    if spec["medida"]["funcao"] != "taxa":
        # Como em "O que mais explica": a medida fica entre os percentis 1 e 99, para poucos extremos nao dominarem o ajuste.
        low, high = np.quantile(y, [0.01, 0.99])
        clipped = int(((y < low) | (y > high)).sum()) if high > low else 0
        if clipped:
            y = np.clip(y, low, high)
    x, names, groups, references = design_matrix(rows, features, spec)
    x, names, groups, duplicates = _drop_duplicates(x, names, groups)

    def fit(matrix: np.ndarray, target: np.ndarray, wt: np.ndarray) -> np.ndarray:
        return est.wls_fit(matrix, target, wt)

    def r2(target: np.ndarray, predicted: np.ndarray, wt: np.ndarray) -> float:
        center = float((target * wt).sum() / wt.sum())
        total = (wt * (target - center) ** 2).sum()
        return float(1 - (wt * (target - predicted) ** 2).sum() / total) if total else 0.0

    # Validacao cruzada em 5 partes: cada registro e previsto uma vez por um modelo que nao o viu.
    fold = np.arange(len(y)) % 5
    scores = []
    for k in range(5):
        held = fold == k
        coefficients = fit(x[~held], y[~held], weights[~held])
        scores.append(r2(y[held], x[held] @ coefficients, weights[held]))
    r2_test = float(np.mean(scores))
    beta = fit(x, y, weights)
    r2_train = r2(y, x @ beta, weights)
    # Erros-padrao robustos HC3: nao supoem variancia constante, o que quase nunca vale em dados de negocio.
    # Com pesos, o HC3 vale para o modelo transformado (linhas multiplicadas pela raiz do peso).
    covariance = est.hc3_covariance(x, y, beta, weights)
    unique = []
    for name, positions in groups:
        keep = [i for i in range(x.shape[1]) if i not in positions]
        reduced = fit(x[:, keep], y, weights)
        block = beta[positions]
        try:
            wald = float(block @ np.linalg.solve(covariance[np.ix_(positions, positions)], block))
            p_value = float(scipy_stats.chi2.sf(wald, len(positions)))
        except np.linalg.LinAlgError:
            p_value = 1.0
        unique.append([name, max(0.0, r2_train - r2(y, x[:, keep] @ reduced, weights)), positions, p_value])
    for item, adjusted in zip(unique, est.bh([item[3] for item in unique])):
        item[3] = adjusted
    unique.sort(key=lambda item: item[1], reverse=True)
    # Colinearidade: VIF de cada coluna do modelo pela inversa da matriz de correlacao.
    inflation: dict[str, float] = {}
    varying = [i for i in range(1, x.shape[1]) if x[:, i].std() > 0]
    if len(varying) >= 2:
        try:
            vif = np.diag(np.linalg.pinv(np.corrcoef(x[:, varying], rowvar=False)))
            for name, positions in groups:
                found = [vif[varying.index(i)] for i in positions if i in varying]
                if found:
                    inflation[name] = float(max(found))
        except np.linalg.LinAlgError:
            pass
    label = measure_label(spec, labels)
    unit = "pontos percentuais" if spec["medida"]["funcao"] == "taxa" else f"em {label}"
    readable = lambda name: labels.get(name, name)
    leader = unique[0]
    answer = (f"Juntas, as colunas explicam {_num(100 * r2_test, 1)}% da variação de {label} em validação cruzada (cada registro previsto sem ser visto). "
              f"Descontando as demais, a que mais pesa é {readable(leader[0])} ({_num(100 * leader[1], 1)} pontos de explicação só dela).")
    if r2_test < 0.02:
        answer = f"As colunas disponíveis explicam pouco de {label}: {_num(100 * r2_test, 1)}% em validação cruzada. O resultado depende de fatores que não estão na base."
    confirmed = [item for item in unique if item[3] < 0.05]
    details = [f"Validação cruzada em 5 partes: de {_num(100 * min(scores), 1)}% a {_num(100 * max(scores), 1)}% de explicação, conforme a parte; "
               f"{len(confirmed)} de {len(unique)} colunas {'tem' if len(confirmed) == 1 else 'têm'} efeito confirmado, com erros robustos e correção de Benjamini-Hochberg."]
    critical = scipy_stats.norm.ppf(0.975)
    for name, part, positions, p_value in unique[:6]:
        effects = sorted(((names[i].split("|", 1)[1], beta[i], math.sqrt(max(covariance[i, i], 0.0))) for i in positions), key=lambda item: abs(item[1]), reverse=True)
        level, size, error = effects[0]
        base = f" em relação a {references[name]}" if name in references else ""
        verdict = ("sem efeito confirmado" if p_value >= 0.05 else "confirmado" if part >= 0.005
                   else "confirmado, mas com peso desprezível")
        details.append(f"{readable(name)}: {_num(100 * part, 1)} pontos de explicação, {verdict}. Maior efeito: {level}, {'+' if size >= 0 else ''}{_num(size, 2)} {unit}{base} "
                       f"(de {_num(size - critical * error, 2)} a {_num(size + critical * error, 2)}), mantidas as demais colunas.")
    table = [[readable(name), round(100 * part, 2)] for name, part, _positions, _p in unique[:12]]
    result = {"erro": None, "colunas": ["fator", "explicacao_unica"], "linhas": table, "truncado": False}
    result["sha256"] = hashlib.sha256(json.dumps([result["colunas"], table], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    caveats = ["O modelo mede associação, descontando as outras colunas da base. Fatores que não estão na base podem explicar parte do resultado.",
               "Os efeitos supõem relação linear. Categorias raras foram agrupadas em outros. Os intervalos usam erros robustos (HC3), que não supõem variância constante; "
               "a confirmação de cada coluna ainda desconta o número de colunas testadas."]
    tangled = sorted((name for name, value in inflation.items() if value >= 10), key=lambda name: -inflation[name])
    if tangled:
        caveats.append("Colunas muito ligadas entre si (VIF acima de 10), cujo peso individual é instável: " + ", ".join(readable(name) for name in tangled[:4])
                       + ". Juntas elas explicam o mesmo; separadas, o peso de cada uma pode trocar.")
    if spec["medida"]["funcao"] == "taxa":
        caveats.append("Para taxas, o efeito é a mudança em pontos percentuais (modelo linear de probabilidade). Para a razão de chances, use Chance de um evento.")
    if r2_train - r2_test > 0.05:
        caveats.append("O modelo explica bem menos em validação cruzada do que no ajuste: parte do ajuste pode ser acaso.")
    tail = heavy_tail(con, spec["medida"]["coluna"], w) if spec["medida"]["funcao"] in {"media", "mediana"} else None
    if tail:
        caveats.append(f"A medida tem valores extremos (o 1% maior dos registros soma {_num(tail[2], 1)}% do total; média {_num(tail[0], 2)} contra mediana {_num(tail[1], 2)}). "
                       "Para não dominarem o ajuste, o modelo limitou a medida aos percentis 1 e 99, como em O que mais explica. Confira os extremos em Registros atípicos.")
    if total_rows > SAMPLE:
        caveats.append(f"Calculado sobre uma amostra reproduzível de {_num(SAMPLE, 0)} de {_num(total_rows, 0)} registros.")
    if excluded:
        caveats.append("Fora do modelo para evitar explicação circular, excesso de categorias ou limite de colunas: " + ", ".join(readable(name) for name in excluded[:5]) + ".")
    if duplicates:
        caveats.append("Fora do modelo por repetirem quase exatamente outra coluna (correlação de 0,98 ou mais): "
                       + "; ".join(f"{readable(name)} (igual a {readable(twin)})" for name, twin in duplicates[:4]) + ".")
    follow = []
    if spec["medida"]["funcao"] == "taxa":
        follow.append(_follow(f"O que muda a {label.replace('taxa de ', 'chance de ', 1)}?", spec, tipo="chance"))
    for name, _part, _positions, _p in unique[:3]:
        if name.startswith("__"):
            continue
        if columns[name]["classe"] == "dimensao":
            follow.append(_follow(f"Comparar por {readable(name)}", spec, tipo="comparar", grupo=name))
        elif spec["medida"]["funcao"] != "taxa":
            follow.append(_follow(f"Ver relação com {readable(name)}", spec, tipo="relacao", x=name))
    evidence = {"teste": ("Regressão linear ponderada pelos pesos amostrais" if weight_column else "Regressão linear múltipla") + " com erros robustos (HC3), validação cruzada em 5 partes",
                "valor_p": leader[3], "efeito": r2_test,
                "efeito_nome": "R² em validação cruzada", "leitura": _effect(r2_test, (0.02, 0.13, 0.26)), "n": len(y), "consulta_dados": query}
    output = _result(spec, labels, answer, details, evidence, caveats, {"titulo": f"Peso de cada coluna em {label}, descontando as demais (pontos de explicação)", "tipo": "barra", "sql": None}, follow)
    output["resultado"] = result
    return output


def build_crossing(spec: dict, profile: dict, roles: dict, labels: dict, con, periodo: dict | None = None) -> dict:
    """Cruzamento pedido pelo analista, fora dos focos sugeridos."""
    kind = "comparar" if spec.get("grupo") else "evolucao"
    clean = clean_spec({**spec, "tipo": kind}, profile)
    clean["grupo2"] = spec.get("grupo2") or None
    columns = available(profile)
    if clean["grupo2"] and (clean["grupo2"] not in columns or clean["grupo2"] == clean["grupo"]):
        raise ValueError("Escolha uma segunda coluna diferente.")
    if kind == "evolucao" and not clean.get("data"):
        raise ValueError("Escolha ao menos uma coluna para cruzar ou uma data.")
    context = _context(con, {key: value for key, value in roles.items() if value in columns}, periodo)
    measure = _measure(clean, columns)[0]
    label = measure_label(clean, labels)
    name = lambda field: labels.get(clean[field], clean[field])
    additive = clean["medida"]["funcao"] in {"soma", "contagem"}
    if clean.get("data"):
        d = _q(clean["data"])
        window, _period = _month_window(con, clean, clean["data"])
        month = f"strftime(date_trunc('month', {d}), '%Y-%m')"
        if clean.get("grupo"):
            g = _q(clean["grupo"])
            w = _where(clean, context, columns, (f"{d} IS NOT NULL", f"{g} IS NOT NULL", window))
            top = f"SELECT {g}::VARCHAR FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY count(*) DESC LIMIT 8"
            sql = f"SELECT {month} AS periodo, {g}::VARCHAR AS grupo, {measure} AS valor FROM {VIEW_NAME} WHERE {w} AND {g}::VARCHAR IN ({top}) GROUP BY 1, 2 ORDER BY 1, 2"
            return {"titulo": f"{label.capitalize()} por mês e {name('grupo').lower() if not name('grupo')[:2].isupper() else name('grupo')}", "tipo": "tabela", "sql": sql}
        w = _where(clean, context, columns, (f"{d} IS NOT NULL", window))
        return {"titulo": f"{label.capitalize()} por mês", "tipo": "linha", "sql": f"SELECT {month} AS periodo, {measure} AS valor FROM {VIEW_NAME} WHERE {w} GROUP BY 1 ORDER BY 1"}
    g = _q(clean["grupo"])
    extra = (f"{g} IS NOT NULL",)
    group = f"{g}::VARCHAR"
    title = f"{label.capitalize()} por {name('grupo')[0].lower() + name('grupo')[1:] if not name('grupo')[:2].isupper() else name('grupo')}"
    if clean["grupo2"]:
        g2 = _q(clean["grupo2"])
        extra += (f"{g2} IS NOT NULL",)
        group = f"{g}::VARCHAR || ' · ' || {g2}::VARCHAR"
        second = name("grupo2")
        title += f" e {second[0].lower() + second[1:] if not second[:2].isupper() else second}"
    w = _where(clean, context, columns, extra)
    if additive:
        panel = {"titulo": title, "tipo": "barra", "sql": share_sql(group, measure, w, 0, 30)}
        if spec.get("percentual", True):
            panel["visual"] = {"y": "percentual", "rotulos": True}
        return panel
    # A contagem por grupo acompanha a media, para a tela avisar quando um grupo e pequeno demais.
    return {"titulo": title, "tipo": "barra", "sql": f"SELECT {group} AS categoria, {measure} AS valor, count(*) AS registros FROM {VIEW_NAME} WHERE {w} GROUP BY 1 HAVING count(*) >= {clean['minimo']} ORDER BY 2 DESC NULLS LAST LIMIT 30"}


HANDLERS = {"modelo": _model, "comparar": _compare, "evolucao": _evolution, "variacao": _variation, "fatores": _factors, "relacao": _relation,
            "concentracao": _concentration, "segmentos": _segments, "retencao": _retention, "atipicos": _atypical}


def _handler(kind: str):
    """Os modelos de ciencia de dados ficam em ciencia.py, que usa as funcoes deste modulo; por isso a carga e tardia."""
    if kind not in HANDLERS:
        from .amostra import HANDLERS as experiments
        from .ciencia import HANDLERS as science
        HANDLERS.update(science)
        HANDLERS.update(experiments)
    return HANDLERS[kind]


def answer_question(source, profile: dict, spec: dict, roles: dict, labels: dict, periodo: dict | None = None) -> dict:
    """Executa a pergunta e devolve a resposta com o resultado verificavel do grafico."""
    clean = clean_spec(spec, profile)
    columns = available(profile)
    # Pesos amostrais: entram nas analises que sabem usa-los. A mediana ponderada nao e calculada.
    weight = roles.get("peso")
    weight_note = None
    if weight and weight in columns and _is_numeric(columns[weight]):
        if clean["tipo"] in pesos.SUPPORTED and clean["medida"]["funcao"] != "mediana":
            clean["peso"] = weight
        else:
            weight_note = ("Esta análise ainda não usa os pesos amostrais: o resultado descreve a amostra, não a população."
                           if clean["tipo"] not in pesos.SUPPORTED else "A mediana foi calculada sem os pesos amostrais: use a média para uma estimativa da população.")
    # O periodo escolhido pelo analista vale tambem para as perguntas.
    context = _context(source.con, {key: value for key, value in roles.items() if value in columns}, periodo)
    # Uma pergunta sobre cancelamento nao pode excluir justamente os cancelados.
    about_loss = clean["escopo"] and context.get("perdidos") and _about_loss(clean, roles)
    if about_loss:
        context = {**context, "efetivos": context["no_periodo"]}
    try:
        result = _handler(clean["tipo"])(source.con, clean, columns, context, labels, roles)
    except ValueError:
        raise
    except Exception as error:  # A mensagem do motor pode citar valores.
        raise ValueError(f"Não foi possível responder a esta pergunta ({type(error).__name__}).") from error
    if clean.get("peso"):
        result["cuidados"] = [*result["cuidados"], pesos.DESIGN_NOTE]
    elif weight_note:
        result["cuidados"] = [weight_note, *result["cuidados"]]
    if about_loss:
        result["cuidados"] = [f"Os registros com situação {', '.join(context['perdidos'])} foram mantidos, porque a pergunta trata justamente deles.", *result["cuidados"]]
    result["proximas"] = [item for item in result["proximas"] if _valid_follow(item, profile)]
    # Ficha tecnica: quantos registros a pergunta considerou e qual filtro foi aplicado.
    w = _where(clean, context, columns)
    scope_rows = source.con.execute(f"SELECT count(*) FROM {VIEW_NAME} WHERE {w}").fetchone()[0]
    result["ficha"] = ficha.build(clean, result.get("evidencia") or {}, w, int(profile.get("linhas") or 0), int(scope_rows), clean.get("peso"), 0, None, None)
    if result["painel"] and result["painel"].get("sql"):
        result["resultado"] = run_panel(source, result["painel"])
        if result["resultado"].get("erro"):
            raise ValueError("Não foi possível montar o gráfico desta resposta.")
    return result


LOSS_WORDS = re.compile(r"cancel|devol|estorn|reembols|refund|return|churn|desist|abandon|no.?show|perdid|lost", re.IGNORECASE)


def _about_loss(spec: dict, roles: dict) -> bool:
    """A medida, a condicao ou um filtro tratam de cancelamento, devolucao ou da propria situacao."""
    measure = spec.get("medida") or {}
    names = [measure.get("coluna"), (measure.get("condicao") or {}).get("coluna"), *[item.get("coluna") for item in spec.get("filtros") or []]]
    return any(name and (name == roles.get("status") or LOSS_WORDS.search(name)) for name in names)


def _valid_follow(item: dict, profile: dict) -> bool:
    try:
        item["spec"] = clean_spec(item["spec"], profile)
        return True
    except ValueError:
        return False


def _default_measure(columns: dict, roles: dict) -> dict:
    value = roles.get("valor")
    if value in columns:
        return {"funcao": "soma", "coluna": value, "condicao": None}
    options = [c for c in sorted(columns.values(), key=lambda c: c["taxa_nulos"]) if c["classe"] == "metrica" and c["taxa_nulos"] <= 0.5]
    # Prefere preco ou valor, e so depois colunas como populacao de um ano.
    metric = next((c["nome"] for c in options if UNIT_PRICE.search(c["nome"])), None) or next((c["nome"] for c in options if not re.search(r"\d{4}", c["nome"])), None)
    if metric:
        return {"funcao": "soma" if is_summable(metric, {"detalhe_colunas": list(columns.values())}) else "media", "coluna": metric, "condicao": None}
    return {"funcao": "contagem", "coluna": None, "condicao": None}


def _independent(con, first: str, second: str) -> bool:
    """Regiao e municipio, por exemplo, nao formam combinacoes novas."""
    a, b = _q(first), _q(second)
    pairs, left, right = con.execute(f"SELECT count(DISTINCT ({a}::VARCHAR, {b}::VARCHAR)), count(DISTINCT {a}), count(DISTINCT {b}) FROM {VIEW_NAME} WHERE {a} IS NOT NULL AND {b} IS NOT NULL").fetchone()
    return pairs > max(left, right)


def suggest_questions(profile: dict, roles: dict, labels: dict, con=None) -> list[dict]:
    """Perguntas prontas, montadas so com as colunas que esta base realmente tem."""
    columns = available(profile)
    measure = _default_measure(columns, roles)
    # Situacao do registro raramente e o eixo de uma pergunta de negocio.
    dims = [d for d in _dimensions(columns) if d != roles.get("status") and not re.search(r"(^|_)(status|situacao)($|_)", d)]
    preferred = [roles[key] for key in ("categoria", "regiao") if roles.get(key) in columns]
    dims = list(dict.fromkeys([*[d for d in preferred if d in dims], *dims]))
    date = _first_date(columns, roles)
    entity = next((roles[key] for key in ("vendedor", "cliente", "produto") if roles.get(key) in columns), None)
    average = measure if measure["funcao"] in {"media", "mediana"} else None
    if roles.get("nota") in columns:
        average = {"funcao": "media", "coluna": roles["nota"], "condicao": None}
    elif not average and measure.get("coluna"):
        average = {"funcao": "media", "coluna": measure["coluna"], "condicao": None}
    specs = []
    if date:
        specs.append({"tipo": "evolucao", "medida": measure, "data": date})
    if average:
        specs.append({"tipo": "fatores", "medida": average})
        specs.append({"tipo": "modelo", "medida": average})
    if dims and date:
        specs.append({"tipo": "variacao", "medida": measure, "grupo": dims[0], "data": date})
    if dims:
        specs.append({"tipo": "comparar", "medida": average or measure, "grupo": dims[0]})
    partner = next((d for d in dims[1:] if not _stem(d) & _stem(dims[0]) and (con is None or _independent(con, dims[0], d))), None) if dims else None
    if partner and average:
        specs.append({"tipo": "segmentos", "medida": average, "grupo": dims[0], "grupo2": partner})
    if entity and measure["funcao"] in {"soma", "contagem"}:
        specs.append({"tipo": "concentracao", "medida": measure, "grupo": entity})
    if entity and date:
        specs.append({"tipo": "retencao", "entidade": entity, "data": date})
    if date:
        specs.append({"tipo": "atipicos", "medida": measure, "data": date})
    target = (average or {}).get("coluna") or ""
    numeric = [c["nome"] for c in columns.values() if c["classe"] == "metrica" and c["taxa_nulos"] <= 0.5 and c["nome"] != target and not _stem(c["nome"]) & _stem(target)]
    if average and numeric:
        specs.append({"tipo": "relacao", "medida": average, "x": numeric[0]})
    # Modelos de ciencia de dados, quando a base tem as colunas que eles pedem.
    if date and _span_months(columns[date]) >= 12:
        specs.append({"tipo": "previsao", "medida": measure, "data": date})
    money = roles.get("valor") if roles.get("valor") in columns else (measure.get("coluna") if measure["funcao"] == "soma" else None)
    if money:
        specs.append({"tipo": "benford", "valor": money})
        if dims:
            specs.append({"tipo": "registros_atipicos", "valor": money, "grupo": dims[0]})
    item = next((roles[key] for key in ("produto", "categoria") if roles.get(key) in columns), None)
    if roles.get("pedido") in columns and item:
        specs.append({"tipo": "cesta", "entidade": roles["pedido"], "grupo": item})
    customer = roles.get("cliente") if roles.get("cliente") in columns else None
    if customer or entity:
        specs.append({"tipo": "perfis", "entidade": customer or entity})
    if customer and date:
        specs.append({"tipo": "sobrevivencia", "entidade": customer, "data": date})
    funnel = suggest_funnel(columns, roles)
    if funnel:
        specs.append(funnel)
    result = []
    for spec in specs:
        try:
            clean = clean_spec(spec, profile)
        except ValueError:
            continue
        result.append({"titulo": describe(clean, labels), "tipo": clean["tipo"], "spec": clean})
    return result


EVENT_COLUMN = re.compile(r"(^|_)(event|events|evento|eventos|acao|action|etapa|etapas|stage|step|fase|funil|funnel)(_|$)", re.IGNORECASE)
FUNNEL_UNIT = re.compile(r"(^|_)(session|sessao|sessoes|visita|visit|user|usuario|cliente|customer|lead)(_|$)", re.IGNORECASE)
NOT_A_STEP = re.compile(r"estimad|previs|prazo|limite|nasc|birth|expira|vencimento|dose|vacin|digita|atualiza|cadastr|geracao", re.IGNORECASE)
MAX_DATE_STAGES = 6


def suggest_funnel(columns: dict, roles: dict) -> dict | None:
    """Funil sugerido pelo que a base tem: uma coluna de evento (etapas pela frequencia) ou varias datas preenchidas em sequencia."""
    for column in columns.values():
        top = column.get("mais_frequentes") or []
        counts = [item["contagem"] for item in top]
        if (column["classe"] == "dimensao" and EVENT_COLUMN.search(column["nome"]) and 2 <= column["distintos"] <= len(top)
                and len(set(counts)) == len(counts)):
            stages = [{"coluna": column["nome"], "op": "=", "valor": item["valor"]} for item in top[:MAX_STAGES]]
            units = sorted((c["nome"] for c in columns.values() if c["nome"] != column["nome"] and FUNNEL_UNIT.search(c["nome"])
                            and c["classe"] in {"identificador", "dimensao", "texto"}),
                           key=lambda name: (not re.search(r"sess|visit", name, re.IGNORECASE), name))
            return {"tipo": "funil", "etapas": stages, "entidade": units[0] if units else None}
    dates = [c for c in columns.values() if _is_date(c) and not NOT_A_STEP.search(c["nome"])]
    dates.sort(key=lambda c: (c["nulos"], c["nome"]))
    # Muitas datas (como nas fichas de saude) nao formam uma sequencia: melhor nao sugerir do que sugerir errado.
    if 3 <= len(dates) <= MAX_DATE_STAGES and dates[-1]["nulos"] > dates[0]["nulos"]:
        return {"tipo": "funil", "etapas": [{"coluna": c["nome"], "op": "preenchido", "valor": None} for c in dates[:MAX_STAGES]], "entidade": None}
    return None


def _match_columns(text: str, columns: dict, labels: dict) -> list[str]:
    """Encontra colunas citadas no texto, pelo nome legivel ou tecnico."""
    compact = " ".join(word for word in text.split() if word not in {"de", "do", "da", "dos", "das"})
    words = compact.split()
    exact, fuzzy = [], []
    for name in columns:
        options = {_norm(labels.get(name, name)), _norm(name.replace("_", " "))}
        best, position, length = 0.0, len(compact), 0
        for option in options:
            option = " ".join(re.sub(r"\b(de|do|da|dos|das|principal|media)\b", " ", option).split())
            if len(option) < 3:
                continue
            match = re.search(rf"\b{re.escape(option)}\b", compact)
            if match:
                if len(option) > length:
                    best, position, length = 2.0, match.start(), len(option)
                continue
            size = len(option.split())
            for start in range(max(0, len(words) - size + 1)):
                piece = " ".join(words[start:start + size])
                ratio = difflib.SequenceMatcher(None, option, piece).ratio()
                if ratio >= 0.86 and len(option) >= 4 and ratio > best:
                    best, position, length = ratio, compact.find(piece), len(piece)
        if best >= 2:
            exact.append((position, length, name))
        elif best:
            fuzzy.append((position, length, name))
    # O trecho mais longo vence: "estado cliente" nao pode virar tambem "cliente".
    chosen, used = [], []
    for position, length, name in sorted(exact, key=lambda item: -item[1]) + sorted(fuzzy, key=lambda item: -item[1]):
        if any(position < end and position + length > start for start, end in used):
            continue
        used.append((position, position + length))
        chosen.append((position, name))
    return [name for _position, name in sorted(chosen)]


def interpret(text: str, profile: dict, roles: dict, labels: dict) -> dict:
    """Converte texto livre em uma pergunta por regras. O analista confirma antes de executar."""
    plain = _norm(text)[:300]
    if not plain:
        raise ValueError("Escreva uma pergunta.")
    columns = available(profile)
    kind = next((name for name, pattern in INTENTS if re.search(pattern, plain)), "comparar")
    found = _match_columns(plain, columns, labels)
    numbers = [name for name in found if _is_numeric(columns[name])]
    groups = [name for name in found if columns[name]["classe"] in {"dimensao", "identificador"}]
    dates = [name for name in found if _is_date(columns[name])]
    measure = _default_measure(columns, roles)
    if numbers:
        summable = is_summable(numbers[0], profile)
        wants_sum = re.search(r"\b(soma|total|faturamento|receita|vendas?)\b", plain) and summable
        measure = {"funcao": "soma" if wants_sum or (summable and kind in {"concentracao", "variacao", "evolucao"}) else "media", "coluna": numbers[0], "condicao": None}
    if re.search(r"\bmediana\b", plain) and measure.get("coluna"):
        measure["funcao"] = "mediana"
    elif re.search(r"\bmedia\b", plain) and measure.get("coluna"):
        measure["funcao"] = "media"
    elif re.search(r"\b(quantos|quantas|quantidade|numero de|volume de)\b", plain) and not numbers:
        measure = {"funcao": "contagem", "coluna": None, "condicao": None}
    if kind in {"segmentos", "fatores", "modelo"} and measure["funcao"] == "soma":
        measure["funcao"] = "media"
    if kind == "concentracao" and measure["funcao"] not in {"soma", "contagem"}:
        measure["funcao"] = "soma" if measure.get("coluna") else "contagem"
    if kind == "variacao" and measure["funcao"] == "mediana":
        measure["funcao"] = "media"
    preferred = [roles[key] for key in ("categoria", "regiao") if roles.get(key) in columns]
    dims = [d for d in dict.fromkeys([*preferred, *_dimensions(columns)]) if d != roles.get("status")] or _dimensions(columns)
    spec = {"tipo": kind, "medida": measure, "escopo": True, "filtros": [],
            "grupo": groups[0] if groups else (dims[0] if dims and TYPES[kind]["campos"].count("grupo") else None),
            "grupo2": groups[1] if len(groups) > 1 else next((d for d in dims if d != (groups[0] if groups else (dims[0] if dims else None))), None) if kind == "segmentos" else None,
            "x": numbers[1] if len(numbers) > 1 else None,
            "data": dates[0] if dates else _first_date(columns, roles) if "data" in TYPES[kind]["campos"] else None,
            "entidade": (groups[0] if groups else next((roles[k] for k in ("cliente", "vendedor", "produto") if roles.get(k) in columns), None)) if kind in {"retencao", "sobrevivencia", "perfis"} else None,
            "valor": (numbers[0] if numbers else measure.get("coluna")) if kind in {"benford", "registros_atipicos"} else None}
    if kind == "cesta":
        # Cesta: o pedido agrupa e o produto (ou a categoria) e o item.
        spec["entidade"] = roles.get("pedido") if roles.get("pedido") in columns else None
        spec["grupo"] = next((name for name in [*groups, roles.get("produto"), roles.get("categoria")] if name in columns and name != spec["entidade"]), None)
    if kind == "chance" and measure["funcao"] != "taxa":
        spec["medida"] = {"funcao": "taxa", "coluna": None, "condicao": None}
    if kind == "ab" and measure["funcao"] not in {"taxa", "media"}:
        spec["medida"] = {**measure, "funcao": "media"} if measure.get("coluna") else {"funcao": "taxa", "coluna": None, "condicao": None}
    if kind in {"perfis", "sobrevivencia", "benford", "registros_atipicos", "funil"} and "grupo" not in TYPES[kind]["campos"]:
        spec["grupo"] = None
    if kind == "funil":
        suggested = suggest_funnel(columns, roles) or {}
        spec["etapas"] = suggested.get("etapas") or []
        spec["entidade"] = suggested.get("entidade")
    missing = [field for field in TYPES[kind]["campos"] if field != "medida" and not spec.get(field)]
    if kind == "funil" and len(spec.get("etapas") or []) < 2:
        missing = ["etapas"]
    try:
        readable = describe(clean_spec(spec, profile), labels) if not missing else None
    except ValueError:
        readable = None
    return {"spec": spec, "faltando": missing, "entendido": readable, "reconhecidas": [labels.get(name, name) for name in found[:6]]}

