"""Correcoes do analista: regras guardadas no cofre e aplicadas depois da higienizacao e da preparacao.

Quatro tipos, aplicados na ordem da lista:
- trocar: valores de uma coluna (de -> para), como "Loja Ctr" -> "Loja Centro";
- definir: um valor para uma coluna quando as condicoes valem (valor = 0 quando status = cortesia);
- registro: um valor para um registro achado pela chave do negocio (pedido 123), e nao pela posicao da linha;
- excluir: registros que atendem as condicoes (pedidos de teste, vendas internas).

As regras valem para os dados novos: a atualizacao refaz tudo e avisa a regra que deixou de achar registros.
Nenhum valor entra no texto SQL: trocas vao por uma tabela temporaria e condicoes por parametros.
O registro guarda so contagens.
"""

from __future__ import annotations

import uuid

from .connectors import VIEW_NAME

KINDS = {"trocar", "definir", "registro", "excluir"}
OPERATORS = {"=": "=", "<>": "<>", ">": ">", "<": "<", ">=": ">=", "<=": "<=", "contem": "contem", "vazio": "vazio", "preenchido": "preenchido"}
NO_VALUE = {"vazio", "preenchido"}
MAX_RULES = 200
MAX_PAIRS = 5000
MAX_CONDITIONS = 6
MAX_TEXT = 500


class RuleError(ValueError):
    """Erro de uma regra, mostrado ao analista. Cita colunas e contagens, nunca valores."""


PAGE = 100
MAX_VALUES = 500


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


quote = _q


def _text(value, limit: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    return str(value)[:limit]


def conditions(items) -> list[dict]:
    """Filtros da tela de navegacao: a mesma forma das condicoes, que podem faltar."""
    return _conditions(items, "filtro") if items else []


def _conditions(items, kind: str) -> list[dict]:
    out = []
    for item in (items or [])[:MAX_CONDITIONS]:
        column, operator = str(item.get("coluna") or "").strip(), str(item.get("op") or "=")
        if not column:
            continue
        if operator not in OPERATORS:
            raise RuleError("Condição inválida.")
        out.append({"coluna": column, "op": operator, "valor": None if operator in NO_VALUE else _text(item.get("valor"))})
    if not out and kind != "filtro":
        raise RuleError("Uma regra de " + ("exclusão" if kind == "excluir" else "correção") + " precisa de ao menos uma condição.")
    return out


def clean(rules) -> list[dict]:
    """Valida a forma das regras. As colunas sao conferidas na hora de aplicar."""
    out = []
    for raw in (rules or [])[:MAX_RULES]:
        kind = raw.get("tipo")
        if kind not in KINDS:
            raise RuleError("Tipo de correção inválido.")
        rule = {"id": str(raw.get("id") or uuid.uuid4().hex[:10])[:20], "tipo": kind, "ativa": raw.get("ativa", True) is not False,
                "nota": _text(raw.get("nota"), 200) or ""}
        if kind == "trocar":
            column = str(raw.get("coluna") or "").strip()
            pairs = []
            for pair in (raw.get("pares") or [])[:MAX_PAIRS]:
                old = _text(pair.get("de"))
                if old is None or old == "":
                    continue
                new = pair.get("para")
                pairs.append({"de": old, "para": None if new is None or str(new) == "" else _text(new)})
            if not column or not pairs:
                raise RuleError("Escolha a coluna e ao menos um valor para trocar.")
            rule.update(coluna=column, pares=pairs)
        elif kind == "definir":
            column = str(raw.get("coluna") or "").strip()
            if not column:
                raise RuleError("Escolha a coluna que recebe o novo valor.")
            rule.update(coluna=column, valor=_text(raw.get("valor")), condicoes=_conditions(raw.get("condicoes"), kind))
        elif kind == "registro":
            column = str(raw.get("coluna") or "").strip()
            keys = [{"coluna": str(item.get("coluna") or "").strip(), "op": "=", "valor": _text(item.get("valor"))} for item in (raw.get("chave") or [])[:MAX_CONDITIONS]]
            keys = [item for item in keys if item["coluna"] and item["valor"] not in (None, "")]
            if not column or not keys:
                raise RuleError("Informe a chave do registro e a coluna a corrigir.")
            rule.update(coluna=column, valor=_text(raw.get("valor")), chave=keys)
        else:
            rule.update(condicoes=_conditions(raw.get("condicoes"), kind))
        out.append(rule)
    return out


def column_types(con) -> dict[str, str]:
    return {row[0]: row[1] for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()}


def _check_column(types: dict, column: str, protected: set[str]) -> None:
    if column not in types:
        raise RuleError(f"A coluna {column} não existe na base. Ela pode ter sido renomeada ou removida.")
    if column in protected:
        raise RuleError(f"A coluna {column} está protegida (dados pessoais) e não pode ser corrigida.")


def _typed(con, value: str | None, dtype: str, column: str):
    """Confere se o valor serve para a coluna. Devolve o SQL do parametro."""
    if value is None or dtype == "VARCHAR":
        return f"CAST(? AS {dtype})"
    if con.execute(f"SELECT try_cast(? AS {dtype}) IS NULL", [value]).fetchone()[0]:
        raise RuleError(f"O valor informado não serve para a coluna {column} ({kind_name(dtype)}). Use o formato 1234.56 para números e aaaa-mm-dd para datas.")
    return f"CAST(? AS {dtype})"


def kind_name(dtype: str) -> str:
    if dtype.startswith(("DATE", "TIMESTAMP")):
        return "data"
    if dtype == "VARCHAR":
        return "texto"
    if dtype == "BOOLEAN":
        return "sim/não"
    return "número"


def where_sql(con, conditions: list[dict], types: dict) -> tuple[str, list]:
    """Condicoes ligadas por E. Valores sempre como parametros."""
    parts, params = [], []
    for item in conditions:
        _check_column(types, item["coluna"], set())
        col, dtype, operator = _q(item["coluna"]), types[item["coluna"]], item["op"]
        if operator == "vazio":
            parts.append(f"{col} IS NULL")
        elif operator == "preenchido":
            parts.append(f"{col} IS NOT NULL")
        elif operator == "contem":
            parts.append(f"contains(lower({col}::VARCHAR), lower(?))")
            params.append(item["valor"] or "")
        else:
            parts.append(f"{col} {OPERATORS[operator]} {_typed(con, item['valor'], dtype, item['coluna'])}")
            params.append(item["valor"])
    return " AND ".join(parts), params


def _apply_one(con, rule: dict, protected: set[str]) -> int:
    types = column_types(con)
    kind = rule["tipo"]
    if kind == "trocar":
        _check_column(types, rule["coluna"], protected)
        col, dtype = _q(rule["coluna"]), types[rule["coluna"]]
        con.execute("CREATE OR REPLACE TEMP TABLE _trocas (de VARCHAR, para VARCHAR)")
        try:
            con.executemany("INSERT INTO _trocas VALUES (?, ?)", [(pair["de"], pair["para"]) for pair in rule["pares"]])
            bad = con.execute(f"SELECT count(*) FROM _trocas WHERE para IS NOT NULL AND try_cast(para AS {dtype}) IS NULL").fetchone()[0]
            if bad:
                raise RuleError(f"{bad} valor(es) novo(s) não servem para a coluna {rule['coluna']} ({kind_name(dtype)}).")
            # O valor atual e comparado como texto: "10" acha o numero 10 e "2024-01-31" acha a data.
            return con.execute(f"UPDATE {VIEW_NAME} SET {col} = CAST(t.para AS {dtype}) FROM _trocas t WHERE {VIEW_NAME}.{col}::VARCHAR = t.de").fetchone()[0]
        finally:
            con.execute("DROP TABLE IF EXISTS _trocas")
    if kind in {"definir", "registro"}:
        _check_column(types, rule["coluna"], protected)
        conditions = rule["condicoes"] if kind == "definir" else rule["chave"]
        where, params = where_sql(con, conditions, types)
        if kind == "registro":
            found = con.execute(f"SELECT count(*) FROM {VIEW_NAME} WHERE {where}", params).fetchone()[0]
            if found > 1:
                raise RuleError(f"A chave da correção acha {found} registros. Acrescente outra coluna à chave para achar só um.")
        value_sql = _typed(con, rule["valor"], types[rule["coluna"]], rule["coluna"])
        return con.execute(f"UPDATE {VIEW_NAME} SET {_q(rule['coluna'])} = {value_sql} WHERE {where}", [rule["valor"], *params]).fetchone()[0]
    where, params = where_sql(con, rule["condicoes"], types)
    return con.execute(f"DELETE FROM {VIEW_NAME} WHERE {where}", params).fetchone()[0]


def apply(con, rules: list[dict] | None, protected: set[str] | None = None) -> dict:
    """Aplica as regras ativas na ordem. Devolve contagens por regra; nunca valores.

    Uma regra que nao pode ser aplicada (coluna que sumiu dos dados novos, chave que passou a achar
    dois registros) fica marcada com o motivo e as demais seguem: a atualizacao do mes nao para.
    """
    log = {"regras": [], "valores_alterados": 0, "linhas_excluidas": 0, "sem_efeito": 0, "com_erro": 0, "colunas": []}
    protected = protected or set()
    touched = set()
    for rule in rules or []:
        entry = {"id": rule["id"], "tipo": rule["tipo"], "coluna": rule.get("coluna"), "ativa": bool(rule.get("ativa", True)), "afetados": 0, "descricao": describe(rule)}
        log["regras"].append(entry)
        if not entry["ativa"]:
            continue
        try:
            affected = int(_apply_one(con, rule, protected))
        except RuleError as error:
            entry["erro"] = str(error)
            log["com_erro"] += 1
            continue
        entry["afetados"] = affected
        if rule["tipo"] == "excluir":
            log["linhas_excluidas"] += affected
        else:
            log["valores_alterados"] += affected
            if affected:
                touched.add(rule["coluna"])
        log["sem_efeito"] += not affected
    log["colunas"] = sorted(touched)
    return log


def is_empty(rules) -> bool:
    return not rules


def describe(rule: dict) -> str:
    """Resumo sem valores, para o dossie e a trilha."""
    kind = rule["tipo"]
    if kind == "trocar":
        return f"Trocar {len(rule['pares'])} valor(es) em {rule['coluna']}"
    if kind == "definir":
        return f"Definir {rule['coluna']} quando " + " e ".join(f"{c['coluna']} {c['op']}" for c in rule["condicoes"])
    if kind == "registro":
        return f"Corrigir {rule['coluna']} do registro com chave " + ", ".join(c["coluna"] for c in rule["chave"])
    return "Excluir registros quando " + " e ".join(f"{c['coluna']} {c['op']}" for c in rule["condicoes"])
