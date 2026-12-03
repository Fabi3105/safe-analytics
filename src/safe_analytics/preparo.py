"""Preparacao de dados definida pelo analista, depois da protecao e da higienizacao automaticas.

Ordem fixa e registrada:
1. correcao manual de tipos (numero, inteiro, texto, data com formato);
2. remocao de duplicatas por regra (chaves e qual registro manter, com desempate deterministico);
3. colunas calculadas por formula.

As formulas passam por um analisador proprio: so colunas existentes, numeros, textos entre aspas
simples, operadores e uma lista fechada de funcoes viram SQL. Nada do texto vai direto ao motor.
O registro guarda contagens (convertidos, falhas, removidos, vazios), nunca valores.
"""

from __future__ import annotations

import re

from .cleaning import snake_case
from .connectors import VIEW_NAME

TYPES = {"numero": "DOUBLE", "inteiro": "BIGINT", "texto": "VARCHAR", "data": "DATE", "data_hora": "TIMESTAMP"}
DATE_FORMATS = {"dd/mm/aaaa": "%d/%m/%Y", "aaaa-mm-dd": "%Y-%m-%d", "mm/dd/aaaa": "%m/%d/%Y", "dd-mm-aaaa": "%d-%m-%Y",
                "dd/mm/aaaa hh:mm": "%d/%m/%Y %H:%M", "aaaa-mm-dd hh:mm:ss": "%Y-%m-%d %H:%M:%S", "aaaammdd": "%Y%m%d"}
KEEP = {"primeiro", "ultimo"}
MAX_FORMULAS = 20
MAX_FORMULA = 300
MAX_KEYS = 6
# Funcao: (minimo de argumentos, maximo, como montar o SQL)
FUNCTIONS = {
    "abs": (1, 1, lambda a: f"abs({a[0]})"),
    "arredondar": (1, 2, lambda a: f"round({a[0]}, {a[1] if len(a) > 1 else 0})"),
    "raiz": (1, 1, lambda a: f"(CASE WHEN {a[0]} >= 0 THEN sqrt({a[0]}) END)"),
    "ln": (1, 1, lambda a: f"(CASE WHEN {a[0]} > 0 THEN ln({a[0]}) END)"),
    "log10": (1, 1, lambda a: f"(CASE WHEN {a[0]} > 0 THEN log10({a[0]}) END)"),
    "minimo": (2, 6, lambda a: f"least({', '.join(a)})"),
    "maximo": (2, 6, lambda a: f"greatest({', '.join(a)})"),
    "se_vazio": (2, 2, lambda a: f"coalesce({a[0]}, {a[1]})"),
    "se": (3, 3, lambda a: f"(CASE WHEN {a[0]} THEN {a[1]} ELSE {a[2]} END)"),
    "dias_entre": (2, 2, lambda a: f"date_diff('day', ({a[0]})::DATE, ({a[1]})::DATE)"),
    "meses_entre": (2, 2, lambda a: f"date_diff('month', ({a[0]})::DATE, ({a[1]})::DATE)"),
    "ano": (1, 1, lambda a: f"year(({a[0]})::DATE)"),
    "mes": (1, 1, lambda a: f"month(({a[0]})::DATE)"),
    "dia_semana": (1, 1, lambda a: f"isodow(({a[0]})::DATE)"),
    "maiusculas": (1, 1, lambda a: f"upper(({a[0]})::VARCHAR)"),
    "juntar": (2, 6, lambda a: "concat_ws(' ', " + ", ".join(f"({item})::VARCHAR" for item in a) + ")"),
}
TOKEN = re.compile(r"\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<str>'(?:[^']|'')*')|(?P<col>\[[^\]]{1,120}\])|(?P<name>[A-Za-z_][A-Za-z0-9_]*)|(?P<op><=|>=|<>|!=|[-+*/(),<>=]))")


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class FormulaError(ValueError):
    pass


def _tokens(text: str) -> list[tuple[str, str]]:
    position, found = 0, []
    text = text.strip()
    while position < len(text):
        match = TOKEN.match(text, position)
        if not match or match.end() == position:
            raise FormulaError(f"Não entendi a fórmula a partir de \"{text[position:position + 12]}\".")
        kind = match.lastgroup
        found.append((kind, match.group(kind)))
        position = match.end()
    return found


class _Parser:
    """Descida recursiva: comparacao > soma/subtracao > multiplicacao/divisao > sinal > valor."""

    def __init__(self, text: str, columns: dict[str, str]):
        self.items = _tokens(text)
        self.at = 0
        self.columns = columns  # nome em minusculas -> nome real
        self.used: set[str] = set()

    def peek(self) -> tuple[str, str] | None:
        return self.items[self.at] if self.at < len(self.items) else None

    def take(self, value: str | None = None) -> tuple[str, str]:
        item = self.peek()
        if item is None or (value is not None and item[1] != value):
            raise FormulaError(f"Esperava \"{value}\" na fórmula." if value else "A fórmula terminou antes do esperado.")
        self.at += 1
        return item

    def parse(self) -> str:
        sql = self.comparison()
        if self.peek() is not None:
            raise FormulaError(f"Sobrou \"{self.peek()[1]}\" no fim da fórmula.")
        return sql

    def comparison(self) -> str:
        left = self.additive()
        item = self.peek()
        if item and item[1] in {"<", ">", "<=", ">=", "=", "<>", "!="}:
            self.take()
            operator = "<>" if item[1] == "!=" else item[1]
            return f"({left} {operator} {self.additive()})"
        return left

    def additive(self) -> str:
        sql = self.term()
        while self.peek() and self.peek()[1] in {"+", "-"}:
            operator = self.take()[1]
            sql = f"({sql} {operator} {self.term()})"
        return sql

    def term(self) -> str:
        sql = self.unary()
        while self.peek() and self.peek()[1] in {"*", "/"}:
            operator = self.take()[1]
            right = self.unary()
            # Divisao por zero vira vazio, e nao erro que derruba a analise inteira.
            sql = f"({sql} * {right})" if operator == "*" else f"({sql} / nullif({right}, 0))"
        return sql

    def unary(self) -> str:
        if self.peek() and self.peek()[1] == "-":
            self.take()
            return f"(-{self.unary()})"
        return self.primary()

    def column(self, raw: str) -> str:
        name = self.columns.get(raw.lower()) or self.columns.get(snake_case(raw))
        if name is None:
            raise FormulaError(f"A coluna \"{raw}\" não existe na base.")
        self.used.add(name)
        return _q(name)

    def primary(self) -> str:
        item = self.peek()
        if item is None:
            raise FormulaError("A fórmula terminou antes do esperado.")
        kind, value = item
        if kind == "num":
            self.take()
            return value
        if kind == "str":
            self.take()
            return value
        if kind == "col":
            self.take()
            return self.column(value[1:-1])
        if value == "(":
            self.take()
            sql = self.comparison()
            self.take(")")
            return sql
        if kind == "name":
            self.take()
            if self.peek() and self.peek()[1] == "(":
                function = FUNCTIONS.get(value.lower())
                if function is None:
                    raise FormulaError(f"A função \"{value}\" não existe. Use: {', '.join(sorted(FUNCTIONS))}.")
                self.take("(")
                arguments = []
                if self.peek() and self.peek()[1] != ")":
                    arguments.append(self.comparison())
                    while self.peek() and self.peek()[1] == ",":
                        self.take()
                        arguments.append(self.comparison())
                self.take(")")
                low, high, build = function
                if not low <= len(arguments) <= high:
                    raise FormulaError(f"A função {value} recebe de {low} a {high} valores.")
                return build(arguments)
            return self.column(value)
        raise FormulaError(f"Não entendi \"{value}\" na fórmula.")


def formula_sql(text: str, columns: list[str]) -> tuple[str, set[str]]:
    """SQL de uma formula, validado contra as colunas da base. Devolve tambem as colunas usadas."""
    if not text or len(text) > MAX_FORMULA:
        raise FormulaError(f"Escreva uma fórmula com até {MAX_FORMULA} caracteres.")
    parser = _Parser(text, {name.lower(): name for name in columns})
    sql = parser.parse()
    if not parser.used:
        raise FormulaError("A fórmula precisa usar ao menos uma coluna da base.")
    return sql, parser.used


def clean(preparo: dict | None) -> dict:
    """Valida a estrutura (as colunas sao conferidas na hora de aplicar, contra a base real)."""
    preparo = preparo or {}
    types = {}
    for column, spec in (preparo.get("tipos") or {}).items():
        spec = spec if isinstance(spec, dict) else {"tipo": spec}
        if spec.get("tipo") not in TYPES:
            raise ValueError("Tipo de coluna inválido.")
        fmt = spec.get("formato") or None
        if fmt is not None and fmt not in DATE_FORMATS:
            raise ValueError("Formato de data inválido.")
        types[str(column)] = {"tipo": spec["tipo"], "formato": fmt if spec["tipo"] in {"data", "data_hora"} else None}
    dedup = preparo.get("duplicatas") or None
    if dedup:
        keys = [str(item) for item in dedup.get("chaves") or [] if item]
        if not 1 <= len(keys) <= MAX_KEYS or len(set(keys)) != len(keys):
            raise ValueError(f"Escolha de 1 a {MAX_KEYS} colunas diferentes que identificam um registro.")
        keep = dedup.get("manter") or "primeiro"
        if keep not in KEEP:
            raise ValueError("Escolha manter o primeiro ou o último registro.")
        order = dedup.get("ordem") or None
        dedup = {"chaves": keys, "manter": keep, "ordem": str(order) if order else None}
    formulas, names = [], set()
    for item in (preparo.get("calculadas") or [])[:MAX_FORMULAS + 1]:
        name = snake_case(str(item.get("nome") or ""))[:60]
        text = str(item.get("formula") or "").strip()
        if not item.get("nome") or name in names:
            raise ValueError("Dê um nome diferente para cada coluna calculada.")
        names.add(name)
        formulas.append({"nome": name, "formula": text})
    if len(formulas) > MAX_FORMULAS:
        raise ValueError(f"Use até {MAX_FORMULAS} colunas calculadas.")
    return {"tipos": types, "duplicatas": dedup, "calculadas": formulas}


def is_empty(preparo: dict | None) -> bool:
    return not preparo or not (preparo.get("tipos") or preparo.get("duplicatas") or preparo.get("calculadas"))


def _columns(con) -> list[tuple[str, str]]:
    return [(row[0], row[1]) for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]


def _replace(con, select: str) -> None:
    kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
    con.execute(f"CREATE TABLE _preparada AS {select}")
    con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} {VIEW_NAME}")
    con.execute(f"ALTER TABLE _preparada RENAME TO {VIEW_NAME}")


def _cast(column: str, current: str, spec: dict) -> str:
    q = _q(column)
    target = spec["tipo"]
    text = f"trim({q}::VARCHAR)"
    if target == "texto":
        return f"{q}::VARCHAR"
    if target in {"numero", "inteiro"}:
        if current.startswith(("DOUBLE", "FLOAT", "DECIMAL", "INT", "BIGINT", "SMALLINT", "TINYINT", "HUGEINT")):
            return f"TRY_CAST({q} AS {TYPES[target]})" if target == "numero" else f"TRY_CAST(round({q}) AS BIGINT)"
        # Aceita 1.234,56 (padrao brasileiro) e 1234.56. Com virgula, o ponto e separador de milhar.
        number = f"(CASE WHEN {text} LIKE '%,%' THEN replace(replace({text}, '.', ''), ',', '.') ELSE {text} END)"
        return f"TRY_CAST({number} AS DOUBLE)" if target == "numero" else f"TRY_CAST(round(TRY_CAST({number} AS DOUBLE)) AS BIGINT)"
    if spec.get("formato"):
        parsed = f"try_strptime({text}, '{DATE_FORMATS[spec['formato']]}')"
        return f"({parsed})::DATE" if target == "data" else parsed
    return f"TRY_CAST({q} AS {TYPES[target]})"


def apply(con, preparo: dict | None) -> dict:
    """Aplica a preparacao na base protegida e higienizada. Devolve so contagens."""
    log = {"tipos": [], "duplicatas": None, "calculadas": []}
    if is_empty(preparo):
        return log
    schema = dict(_columns(con))
    if preparo.get("tipos"):
        missing = [name for name in preparo["tipos"] if name not in schema]
        if missing:
            raise ValueError(f"Coluna para corrigir o tipo não existe mais: {missing[0]}.")
        casts = {name: _cast(name, schema[name], spec) for name, spec in preparo["tipos"].items()}
        counts = con.execute("SELECT " + ", ".join(f"count({_q(name)}), count({expression})" for name, expression in casts.items()) + f" FROM {VIEW_NAME}").fetchone()
        for index, (name, spec) in enumerate(preparo["tipos"].items()):
            before, after = counts[2 * index], counts[2 * index + 1]
            log["tipos"].append({"coluna": name, "tipo": spec["tipo"], "formato": spec.get("formato"), "convertidos": int(after), "falhas": int(before - after)})
        selected = ", ".join(f"{casts[name]} AS {_q(name)}" if name in casts else _q(name) for name in schema)
        _replace(con, f"SELECT {selected} FROM {VIEW_NAME}")
        schema = dict(_columns(con))
    dedup = preparo.get("duplicatas")
    if dedup:
        needed = [*dedup["chaves"], *([dedup["ordem"]] if dedup["ordem"] else [])]
        missing = [name for name in needed if name not in schema]
        if missing:
            raise ValueError(f"Coluna da regra de duplicatas não existe: {missing[0]}.")
        before = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
        direction = "ASC" if dedup["manter"] == "primeiro" else "DESC"
        # Desempate pelo conteudo do registro: a mesma base sempre mantem o mesmo registro.
        order = (f"{_q(dedup['ordem'])} {direction} NULLS LAST, " if dedup["ordem"] else "") + f"md5(to_json(d)::VARCHAR) {direction}"
        partition = ", ".join(f"d.{_q(name)}" for name in dedup["chaves"])
        _replace(con, f"SELECT * FROM {VIEW_NAME} d QUALIFY row_number() OVER (PARTITION BY {partition} ORDER BY {order}) = 1")
        after = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
        log["duplicatas"] = {**dedup, "linhas_antes": int(before), "removidas": int(before - after)}
    for item in preparo.get("calculadas") or []:
        names = [name for name, _type in _columns(con)]
        if item["nome"] in names:
            raise ValueError(f"Já existe uma coluna chamada {item['nome']}. Escolha outro nome para a coluna calculada.")
        try:
            sql, used = formula_sql(item["formula"], names)
        except FormulaError as error:
            raise ValueError(f"Coluna calculada {item['nome']}: {error}") from error
        try:
            _replace(con, f"SELECT *, {sql} AS {_q(item['nome'])} FROM {VIEW_NAME}")
        except Exception as error:  # a mensagem do motor pode citar valores
            raise ValueError(f"Coluna calculada {item['nome']}: os tipos não combinam (por exemplo, texto numa conta). Corrija o tipo da coluna antes.") from error
        empty = con.execute(f"SELECT count(*) FILTER ({_q(item['nome'])} IS NULL), count(*) FROM {VIEW_NAME}").fetchone()
        log["calculadas"].append({"nome": item["nome"], "formula": item["formula"], "colunas": sorted(used), "vazios": int(empty[0]), "linhas": int(empty[1])})
    return log
