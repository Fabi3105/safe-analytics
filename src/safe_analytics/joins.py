"""Cruza varios arquivos por colunas-chave, medindo a qualidade da ligacao antes de executar."""

from __future__ import annotations

import hashlib
import shutil

from .cleaning import snake_case
from .connectors import (
    VIEW_NAME, Source, _folder_fingerprint, create_relation, file_sha256, new_engine, resolve_selection,
)

MAX_TABLES = 8
JOIN_TYPES = {"esquerda": "LEFT JOIN", "interna": "INNER JOIN"}
NORMALIZERS = {"texto", "digitos"}
LOW_MATCH = 0.5


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def key_sql(alias: str, column: str, normalizer: str) -> str:
    """Chave comparavel. Vazios nunca casam entre si."""
    value = f"{alias}.{_q(column)}::VARCHAR"
    if normalizer == "digitos":
        # 529.982.247-25, 52998224725 e zeros a esquerda perdidos viram a mesma chave.
        return f"nullif(ltrim(regexp_replace({value}, '[^0-9]', '', 'g'), '0'), '')"
    return f"nullif(lower(trim({value})), '')"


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
            placed.add(link["direita"])
            ordered.append({"tipo": "esquerda", "normalizacao": "texto", **link})
        pending = [link for link in pending if link not in ready]
    return ordered


def _open_relations(tables: list[dict], memory_limit: str | None = None):
    resolved = []
    for table in tables:
        resolved.append(resolve_selection(table["arquivos"] or table["caminho"], table["padrao"]))
    every_file = [item for _path, files in resolved for item in files]
    con, temp_dir = new_engine(every_file, memory_limit)
    try:
        for index, (table, (_path, files)) in enumerate(zip(tables, resolved)):
            create_relation(con, f"t{index}", files, table["aba"], True, table["linhas_ignoradas"])
        con.execute("SET lock_configuration=true")
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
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
        if link.get("coluna_esquerda") not in _columns(con, left) or link.get("coluna_direita") not in _columns(con, right):
            raise ValueError("Coluna de ligação não encontrada.")
        condition = f"{key_sql(f't{left}', link['coluna_esquerda'], link['normalizacao'])} = {key_sql(f't{right}', link['coluna_direita'], link['normalizacao'])}"
        clause += f" {JOIN_TYPES[link['tipo']]} t{right} ON {condition}"
    return clause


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
        for link in links:
            left, right = position[link["esquerda"]], position[link["direita"]]
            left_key = key_sql("a", link["coluna_esquerda"], link["normalizacao"])
            right_key = key_sql("b", link["coluna_direita"], link["normalizacao"])
            rows, with_key, matched, pairs, repeated = con.execute(f"""
                WITH r AS (SELECT {right_key} AS k, count(*) AS n FROM t{right} b WHERE {right_key} IS NOT NULL GROUP BY 1),
                     l AS (SELECT {left_key} AS k FROM t{left} a)
                SELECT count(*), count(l.k), count(r.k), coalesce(sum(r.n), 0)::BIGINT,
                       (SELECT count(*) FROM r WHERE n > 1)
                FROM l LEFT JOIN r ON l.k = r.k""").fetchone()
            rate = matched / rows if rows else 0
            multiplies = pairs > matched
            report.append({
                "esquerda": link["esquerda"], "direita": link["direita"], "linhas_esquerda": rows, "com_chave": with_key,
                "com_correspondencia": matched, "taxa": rate, "chaves_repetidas_direita": repeated, "multiplica": multiplies,
            })
            if not matched:
                warnings.append({"severidade": "critico", "texto": f"{link['esquerda']} e {link['direita']} não têm nenhuma chave em comum. Revise as colunas ou a normalização."})
            elif rate < LOW_MATCH:
                warnings.append({"severidade": "atencao", "texto": f"Só {rate * 100:.1f}% das linhas de {link['esquerda']} encontram {link['direita']}.".replace(".", ",", 1)})
            if multiplies:
                warnings.append({"severidade": "atencao", "texto": f"{link['direita']} tem {repeated} chave(s) repetida(s). Linhas de {link['esquerda']} serão multiplicadas e somas podem ficar infladas."})
        base = con.execute("SELECT count(*) FROM t0").fetchone()[0]
        final = con.execute(f"SELECT count(*) FROM {clause}").fetchone()[0]
        return {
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
