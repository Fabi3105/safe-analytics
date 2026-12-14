"""Cruza varios arquivos por colunas-chave, medindo a qualidade da ligacao antes de executar."""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

from . import formato
from . import progresso
from .analysis import is_additive
from .cleaning import snake_case
from .connectors import (
    VIEW_NAME, Source, _folder_fingerprint, create_relation, file_sha256, new_engine, resolve_selection,
)

MAX_TABLES = 16
JOIN_TYPES = {"esquerda": "LEFT JOIN", "interna": "INNER JOIN"}
NORMALIZERS = {"texto", "digitos"}
LOW_MATCH = 0.5
MIN_KEY_OVERLAP = 0.5
NOISE = {"dataset", "dados", "data", "tabela", "base", "arquivo"}
KEY_NAME = re.compile(r"(^|_)(id|cod|codigo|chave|key|cpf|cnpj|sku)($|_)")
ID_NAME = re.compile(r"(^|_)(id|uuid|cod|codigo|chave|key|cpf|cnpj|sku)($|_)", re.IGNORECASE)
DATE_NAME = re.compile(r"(^|_)(data|date|dt|timestamp|at|datahora|emissao|vencimento)($|_)", re.IGNORECASE)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def key_sql(alias: str, column: str, normalizer: str) -> str:
    """Chave comparavel. Vazios nunca casam entre si."""
    value = f"{alias}.{_q(column)}::VARCHAR"
    if normalizer == "digitos":
        # 529.982.247-25, 52998224725 e zeros a esquerda perdidos viram a mesma chave.
        return f"nullif(ltrim(regexp_replace({value}, '[^0-9]', '', 'g'), '0'), '')"
    return f"nullif(lower(trim({value})), '')"


MAX_EXTRA_KEYS = 3


def link_columns(link: dict, side: str) -> list[str]:
    """Colunas da chave de um lado da ligacao: a principal e as extras (chave composta, como loja + data)."""
    return [link[f"coluna_{side}"], *[item[side] for item in link.get("colunas_extras") or []]]


def multi_key_sql(alias: str, columns: list[str], normalizer: str) -> str:
    """Chave composta: as partes normalizadas unidas por um separador invisivel. Parte vazia anula a chave."""
    parts = [key_sql(alias, column, normalizer) for column in columns]
    if len(parts) == 1:
        return parts[0]
    empty = " OR ".join(f"({part}) IS NULL" for part in parts)
    return f"(CASE WHEN {empty} THEN NULL ELSE {' || chr(31) || '.join(parts)} END)"


def _normalize_tables(tabelas: list[dict]) -> list[dict]:
    if not 2 <= len(tabelas) <= MAX_TABLES:
        raise ValueError(f"Selecione de 2 a {MAX_TABLES} fontes para cruzar.")
    result, seen = [], set()
    for table in tabelas:
        name = snake_case(table.get("apelido") or "")[:30]
        if name in seen:
            raise ValueError("Use um nome diferente para cada fonte.")
        seen.add(name)
        result.append({
            "apelido": name, "caminho": str(table.get("caminho") or ""), "padrao": table.get("padrao") or None,
            "arquivos": [str(item) for item in table.get("arquivos") or []],
            "aba": table.get("aba") or None, "linhas_ignoradas": int(table.get("linhas_ignoradas") or 0),
        })
    return result


def _ordered_links(tables: list[dict], ligacoes: list[dict]) -> list[dict]:
    names = [table["apelido"] for table in tables]
    links = [{**link, "esquerda": snake_case(link.get("esquerda") or ""), "direita": snake_case(link.get("direita") or "")} for link in ligacoes]
    if sorted(link["direita"] for link in links) != sorted(names[1:]):
        raise ValueError("Cada fonte, exceto a principal, precisa de uma ligação.")
    placed, ordered, pending = {names[0]}, [], links
    while pending:
        ready = [link for link in pending if link["esquerda"] in placed]
        if not ready:
            raise ValueError("As ligações precisam partir da fonte principal.")
        for link in ready:
            if link.get("tipo", "esquerda") not in JOIN_TYPES or link.get("normalizacao", "texto") not in NORMALIZERS:
                raise ValueError("Ligação inválida.")
            extras = link.get("colunas_extras") or []
            if not isinstance(extras, list) or len(extras) > MAX_EXTRA_KEYS or not all(isinstance(item, dict) and item.get("esquerda") and item.get("direita") for item in extras):
                raise ValueError(f"Use até {MAX_EXTRA_KEYS} colunas extras na chave, com as duas colunas preenchidas.")
            link["colunas_extras"] = [{"esquerda": str(item["esquerda"]), "direita": str(item["direita"])} for item in extras]
            placed.add(link["direita"])
            ordered.append({"tipo": "esquerda", "normalizacao": "texto", **link})
        pending = [link for link in pending if link not in ready]
    return ordered


def _open_relations(tables: list[dict], memory_limit: str | None = None, hash_files: bool = True):
    resolved = []
    for table in tables:
        resolved.append(resolve_selection(table["arquivos"] or table["caminho"], table["padrao"]))
    every_file = [item for _path, files in resolved for item in files]
    con, temp_dir = new_engine(every_file, memory_limit)
    try:
        for index, (table, (_path, files)) in enumerate(zip(tables, resolved)):
            progresso.part(2, 10, index, len(tables), f"Lendo fontes ({index + 1} de {len(tables)})")
            create_relation(con, f"t{index}", files, table["aba"], True, table["linhas_ignoradas"])
        con.execute("SET lock_configuration=true")
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    if not hash_files:
        return con, temp_dir, None  # so para reconhecer colunas: o hash le o arquivo inteiro
    digest = hashlib.sha256()
    for path, files in resolved:
        digest.update((file_sha256(path) if path.is_file() else _folder_fingerprint(path, files)).encode())
    return con, temp_dir, digest.hexdigest()


def _columns(con, index: int) -> list[str]:
    return [row[0] for row in con.execute(f"DESCRIBE t{index}").fetchall()]


def _from_clause(con, tables: list[dict], links: list[dict]) -> str:
    position = {table["apelido"]: index for index, table in enumerate(tables)}
    clause = "t0"
    for link in links:
        left, right = position[link["esquerda"]], position[link["direita"]]
        if not set(link_columns(link, "esquerda")) <= set(_columns(con, left)) or not set(link_columns(link, "direita")) <= set(_columns(con, right)):
            raise ValueError("Coluna de ligação não encontrada.")
        condition = (f"{multi_key_sql(f't{left}', link_columns(link, 'esquerda'), link['normalizacao'])} = "
                     f"{multi_key_sql(f't{right}', link_columns(link, 'direita'), link['normalizacao'])}")
        clause += f" {JOIN_TYPES[link['tipo']]} t{right} ON {condition}"
    return clause


def _text_profile(con, relation: str, column: str) -> dict:
    """Reconhece numero e data sem expor valores. Codigos com zero a esquerda continuam texto."""
    v = f"{_q(column)}::VARCHAR"
    total, plain, br, leading, three, scale, dates = con.execute(f"""
        SELECT count({v}),
          count(*) FILTER (regexp_matches({v}, '^-?\\d+(\\.\\d+)?$')),
          count(*) FILTER (regexp_matches({v}, '^-?(\\d{{1,3}}(\\.\\d{{3}})+|\\d*),\\d+$')),  -- ",5" e 0,5 sem o zero
          count(*) FILTER (regexp_matches({v}, '^-?0\\d')),
          count(*) FILTER (regexp_matches({v}, '^-?\\d{{1,3}}\\.\\d{{3}}$')),
          coalesce(max(length(regexp_extract({v}, '[.,](\\d+)$', 1))), 0),
          count(try_cast({v} AS TIMESTAMP))
        FROM {relation}""").fetchone()
    if not total:
        return {"tipo": "vazia"}
    if dates >= total * 0.95 and DATE_NAME.search(column):
        return {"tipo": "data"}
    dotted = plain - con.execute(f"SELECT count(*) FILTER (regexp_matches({v}, '^-?\\d+$')) FROM {relation}").fetchone()[0]
    if leading or plain + br < total or (dotted and dotted == three) or scale > 10:
        return {"tipo": "texto"}
    text = f"replace(replace({v}, '.', ''), ',', '.')" if br else v
    return {"tipo": "numero", "expressao": f"try_cast({text} AS DECIMAL(38,{scale}))"}


def _aggregate_child(con, relation: str, columns: list[str], keys: list[str], link: dict, own: list[str], target: str) -> tuple[list[str], str]:
    """Leva uma tabela "muitos" ao nivel da chave, para a ligacao nao multiplicar linhas."""
    normalized = multi_key_sql("x", keys, link["normalizacao"])
    others = [column for column in columns if column not in keys]
    profiles = {column: _text_profile(con, relation, column) for column in others}
    identifier = lambda column: bool(ID_NAME.search(column))
    additive = [c for c in others if c in own and profiles[c]["tipo"] == "numero" and not identifier(c) and is_additive(c)]
    dated = [c for c in others if c in own and profiles[c]["tipo"] == "data"]
    if not additive and dated:
        # Sem valor a somar, como avaliacoes: vale o registro mais recente de cada chave.
        order = ", ".join(f"try_cast(x.{_q(c)}::VARCHAR AS TIMESTAMP) DESC NULLS LAST" for c in reversed(dated))
        tie = ", ".join(f"x.{_q(c)}::VARCHAR" for c in others)
        selected = ", ".join(f"x.{_q(c)}" for c in others)
        con.execute(f"""CREATE TABLE {target} AS SELECT {normalized} AS _k, {selected}, count(*) OVER (PARTITION BY {normalized}) AS {_q(f"{link['direita']}_qtd_registros")}
                        FROM {relation} x WHERE {normalized} IS NOT NULL QUALIFY row_number() OVER (PARTITION BY {normalized} ORDER BY {order}, {tie}) = 1""")
        return [*others, f"{link['direita']}_qtd_registros"], "mais recente"
    weight = next((profiles[c]["expressao"].replace(_q(c), f"x.{_q(c)}") for c in additive), None)
    selected, names = [], []
    for column in others:
        profile, source = profiles[column], f"x.{_q(column)}"
        if profile["tipo"] == "numero" and not identifier(column):
            value = profile["expressao"].replace(_q(column), source)
            if column in additive:
                selected.append(f"sum({value}) AS {_q(column)}")
                names.append(column)
            else:
                selected.append(f"avg({value}::DOUBLE) AS {_q(column + '_media')}")
                names.append(column + "_media")
        elif profile["tipo"] != "vazia":
            pick = f"arg_max({source}, {weight}) FILTER ({source} IS NOT NULL)" if weight else f"mode({source})"
            selected.append(f"{pick} AS {_q(column + '_principal')}")
            names.append(column + "_principal")
    count_name = f"{link['direita']}_qtd_registros"
    con.execute(f"CREATE TABLE {target} AS SELECT {normalized} AS _k, {', '.join([*selected, f'count(*) AS {_q(count_name)}'])} FROM {relation} x WHERE {normalized} IS NOT NULL GROUP BY 1")
    return [*names, count_name], "soma"


def _build_model(con, tables: list[dict], links: list[dict], target: str) -> list[dict]:
    """Monta a base de baixo para cima, respeitando o nivel de cada tabela."""
    position = {table["apelido"]: index for index, table in enumerate(tables)}
    children: dict[str, list[dict]] = {}
    for link in links:
        children.setdefault(link["esquerda"], []).append(link)
    rules: list[dict] = []
    temporary: list[str] = []

    def build(name: str, relation: str) -> list[str]:
        index = position[name]
        own = _columns(con, index)
        if any(not set(link_columns(link, "esquerda")) <= set(own) for link in children.get(name, [])):
            raise ValueError("Coluna de ligação não encontrada.")
        selected = [f"t{index}.{_q(c)} AS {_q(f'{name}_{c}')}" for c in own]
        names = [f"{name}_{c}" for c in own]
        joins = []
        for number, link in enumerate(children.get(name, [])):
            child = link["direita"]
            if not set(link_columns(link, "direita")) <= set(_columns(con, position[child])):
                raise ValueError("Coluna de ligação não encontrada.")
            built = f"_m{position[child]}"
            temporary.append(built)
            child_columns = build(child, built)
            keys = [f"{child}_{column}" for column in link_columns(link, "direita")]
            alias = f"j{index}_{number}"
            left = multi_key_sql(f"t{index}", link_columns(link, "esquerda"), link["normalizacao"])
            if link.get("agregar"):
                grouped = f"{built}_g"
                temporary.append(grouped)
                own_child = [f"{child}_{c}" for c in _columns(con, position[child])]
                child_columns, strategy = _aggregate_child(con, built, child_columns, keys, link, own_child, grouped)
                rules.append({"fonte": child, "ligada_a": link["esquerda"], "regra": strategy})
                condition, source = f"{left} = {alias}._k", grouped
            else:
                condition, source = f"{left} = {multi_key_sql(alias, keys, link['normalizacao'])}", built
                child_columns = [c for c in child_columns if c not in keys]
            joins.append(f"{JOIN_TYPES[link['tipo']]} {source} AS {alias} ON {condition}")
            for column in child_columns:
                selected.append(f"{alias}.{_q(column)} AS {_q(column)}")
                names.append(column)
        if len({item.lower() for item in names}) != len(names):
            raise ValueError("Há colunas com o mesmo nome. Use nomes diferentes para as fontes.")
        con.execute(f"CREATE TABLE {relation} AS SELECT {', '.join(selected)} FROM t{index} {' '.join(joins)}")
        return names

    try:
        build(tables[0]["apelido"], target)
    finally:
        for item in temporary:
            con.execute(f"DROP TABLE IF EXISTS {item}")
    return rules


def _shorten(names: list[str]) -> list[str]:
    """Tira prefixos e sufixos comuns: empresa_pedidos_base vira pedidos."""
    parts = [[p for p in snake_case(name).split("_") if p not in NOISE] or [snake_case(name)] for name in names]
    # Um arquivo auxiliar sem o prefixo da empresa nao impede de limpar os demais.
    while True:
        heads = [p[0] for p in parts if len(p) > 1]
        common = max(set(heads), key=heads.count) if heads else None
        if common is None or heads.count(common) < max(2, len(parts) * 0.6):
            break
        parts = [p[1:] if len(p) > 1 and p[0] == common else p for p in parts]
    short = ["_".join(p)[:30] for p in parts]
    return short if len(set(short)) == len(short) else [snake_case(name)[:30] for name in names]


def suggest_model(arquivos: list[str]) -> dict:
    """Descobre chaves e o nivel de cada arquivo, usando so nomes de colunas e contagens."""
    files = list(dict.fromkeys(str(item) for item in arquivos))
    if not 2 <= len(files) <= MAX_TABLES:
        raise ValueError(f"Selecione de 2 a {MAX_TABLES} arquivos.")
    names = _shorten([Path(item).stem for item in files])
    tables = _normalize_tables([{"apelido": name, "caminho": item, "arquivos": [item]} for name, item in zip(names, files)])
    con, temp_dir, _digest = _open_relations(tables)
    try:
        info = []
        for index, table in enumerate(tables):
            progresso.part(10, 60, index, len(tables), f"Procurando chaves ({index + 1} de {len(tables)})")
            columns = _columns(con, index)
            rows = con.execute(f"SELECT count(*) FROM t{index}").fetchone()[0]
            keys = {}
            for column in columns:
                if KEY_NAME.search(snake_case(column)):
                    filled, distinct = con.execute(f"SELECT count({_q(column)}), count(DISTINCT {_q(column)}) FROM t{index}").fetchone()
                    if filled:
                        keys[snake_case(column)] = {"coluna": column, "unica": filled == distinct}
            info.append({**table, "colunas": columns, "linhas": rows, "chaves": keys})
        edges = []
        progresso.step(65, "Comparando as chaves entre arquivos")
        for a in range(len(info)):
            for b in range(a + 1, len(info)):
                for shared in set(info[a]["chaves"]) & set(info[b]["chaves"]):
                    left, right = info[a]["chaves"][shared], info[b]["chaves"][shared]
                    if not left["unica"] and not right["unica"]:
                        continue
                    l, r = key_sql("a", left["coluna"], "texto"), key_sql("b", right["coluna"], "texto")
                    common = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {l} k FROM t{a} a WHERE {l} IS NOT NULL) x JOIN (SELECT DISTINCT {r} k FROM t{b} b WHERE {r} IS NOT NULL) y USING (k)").fetchone()[0]
                    smaller = min(*[con.execute(f"SELECT count(DISTINCT {_q(c)}) FROM t{i}").fetchone()[0] for i, c in ((a, left["coluna"]), (b, right["coluna"]))])
                    if smaller and common / smaller >= MIN_KEY_OVERLAP:
                        edges.append((a, b, left, right))
        parents = [sum((a == i and l["unica"] and not r["unica"]) or (b == i and r["unica"] and not l["unica"]) for a, b, l, r in edges) for i in range(len(info))]
        dated = [sum(bool(DATE_NAME.search(c)) for c in table["colunas"]) for table in info]
        main = max(range(len(info)), key=lambda i: (parents[i], dated[i], info[i]["linhas"]))
        order, links, queue = [main], [], [main]
        while queue:
            current = queue.pop(0)
            for a, b, l, r in edges:
                if current not in (a, b):
                    continue
                other, mine, theirs = (b, l, r) if current == a else (a, r, l)
                if other in order:
                    continue
                order.append(other)
                queue.append(other)
                links.append({
                    "esquerda": info[current]["apelido"], "direita": info[other]["apelido"], "coluna_esquerda": mine["coluna"], "coluna_direita": theirs["coluna"],
                    "tipo": "esquerda", "normalizacao": "texto", "agregar": not theirs["unica"],
                    "cardinalidade": "1:1" if mine["unica"] and theirs["unica"] else "1:N" if not theirs["unica"] else "N:1",
                })
        return {
            "tabelas": [{key: info[i][key] for key in ("apelido", "caminho", "arquivos", "colunas", "linhas")} for i in order],
            "ligacoes": links, "nao_ligadas": [info[i]["apelido"] for i in range(len(info)) if i not in order],
        }
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)


def describe_table(table: dict) -> dict:
    """Retorna so nomes de colunas e contagem de linhas."""
    tables = _normalize_tables([table, {**table, "apelido": "auxiliar"}])[:1]
    con, temp_dir, _digest = _open_relations(tables)
    try:
        return {"apelido": tables[0]["apelido"], "colunas": _columns(con, 0), "linhas": con.execute("SELECT count(*) FROM t0").fetchone()[0]}
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)


def preview_join(tabelas: list[dict], ligacoes: list[dict]) -> dict:
    """Mede a ligacao sem expor valores: cobertura, chaves repetidas e linhas finais."""
    tables = _normalize_tables(tabelas)
    links = _ordered_links(tables, ligacoes)
    position = {table["apelido"]: index for index, table in enumerate(tables)}
    con, temp_dir, _digest = _open_relations(tables)
    try:
        clause = _from_clause(con, tables, links)
        report, warnings = [], []
        for number, link in enumerate(links):
            progresso.part(15, 70, number, len(links), f"Conferindo ligações ({number + 1} de {len(links)})")
            left, right = position[link["esquerda"]], position[link["direita"]]
            left_key = multi_key_sql("a", link_columns(link, "esquerda"), link["normalizacao"])
            right_key = multi_key_sql("b", link_columns(link, "direita"), link["normalizacao"])
            rows, with_key, matched, pairs, repeated = con.execute(f"""
                WITH r AS (SELECT {right_key} AS k, count(*) AS n FROM t{right} b WHERE {right_key} IS NOT NULL GROUP BY 1),
                     l AS (SELECT {left_key} AS k FROM t{left} a)
                SELECT count(*), count(l.k), count(r.k), coalesce(sum(r.n), 0)::BIGINT,
                       (SELECT count(*) FROM r WHERE n > 1)
                FROM l LEFT JOIN r ON l.k = r.k""").fetchone()
            rate = matched / rows if rows else 0
            multiplies = pairs > matched and not link.get("agregar")
            report.append({
                "esquerda": link["esquerda"], "direita": link["direita"], "linhas_esquerda": rows, "com_chave": with_key,
                "com_correspondencia": matched, "taxa": rate, "chaves_repetidas_direita": repeated, "multiplica": multiplies,
                "agregada": bool(link.get("agregar")),
            })
            if not matched:
                warnings.append({"severidade": "critico", "texto": f"{link['esquerda']} e {link['direita']} não têm nenhuma chave em comum. Revise as colunas ou a normalização."})
            elif rate < LOW_MATCH:
                warnings.append({"severidade": "atencao", "texto": f"Só {formato.percentual(rate * 100, 1, milhar=False)} das linhas de {link['esquerda']} encontram {link['direita']}."})
            if multiplies:
                warnings.append({"severidade": "atencao", "texto": f"{link['direita']} tem {repeated} chave(s) repetida(s). Linhas de {link['esquerda']} serão multiplicadas e somas podem ficar infladas."})
        base = con.execute("SELECT count(*) FROM t0").fetchone()[0]
        rules: list[dict] = []
        if any(link.get("agregar") for link in links):
            progresso.step(75, "Montando o modelo de dados")
            rules = _build_model(con, tables, links, "_previa")
            final = con.execute("SELECT count(*) FROM _previa").fetchone()[0]
            con.execute("DROP TABLE _previa")
        else:
            final = con.execute(f"SELECT count(*) FROM {clause}").fetchone()[0]
        return {
            "regras": rules,
            "tabelas": [{"apelido": table["apelido"], "linhas": con.execute(f"SELECT count(*) FROM t{i}").fetchone()[0], "colunas": len(_columns(con, i))} for i, table in enumerate(tables)],
            "ligacoes": report, "linhas_principal": base, "linhas_resultado": final,
            "multiplica": any(item["multiplica"] for item in report),
            "sem_correspondencia": any(not item["com_correspondencia"] for item in report),
            "avisos": warnings,
        }
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)


def open_join(tabelas: list[dict], ligacoes: list[dict], memory_limit: str | None = None) -> Source:
    """Materializa o cruzamento. As tabelas originais deixam de existir no motor."""
    tables = _normalize_tables(tabelas)
    links = _ordered_links(tables, ligacoes)
    con, temp_dir, digest = _open_relations(tables, memory_limit)
    try:
        clause = _from_clause(con, tables, links)
        if any(link.get("agregar") for link in links):
            _build_model(con, tables, links, VIEW_NAME)
        else:
            used: dict[str, int] = {}
            selected = []
            for index, table in enumerate(tables):
                for column in _columns(con, index):
                    alias = f"{table['apelido']}_{column}"
                    used[alias.lower()] = used.get(alias.lower(), 0) + 1
                    if used[alias.lower()] > 1:
                        alias = f"{alias}_{used[alias.lower()]}"
                    selected.append(f"t{index}.{_q(column)} AS {_q(alias)}")
            con.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT {', '.join(selected)} FROM {clause}")
        kinds = {row[0]: row[1] for row in con.execute("SELECT table_name, table_type FROM information_schema.tables").fetchall()}
        for index in range(len(tables)):
            con.execute(f"DROP {'VIEW' if kinds[f't{index}'] == 'VIEW' else 'TABLE'} t{index}")
        return Source(None, digest, con, temp_dir)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
