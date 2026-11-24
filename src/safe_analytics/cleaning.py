"""Higieniza a base usada na analise e exporta o resultado com dicionario de dados."""

from __future__ import annotations

import csv
import re
import sqlite3
import unicodedata
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from . import progresso
from .connectors import VIEW_NAME, Source
from .delivery import deliver

DEFAULTS = {
    "padronizar_nomes": True,
    "aparar_espacos": True,
    "vazios_para_nulo": True,
    "placeholders_para_nulo": True,
    "converter_tipos": True,
    "remover_duplicatas": False,
    "remover_colunas_vazias": False,
}
FORMATS = {"parquet", "csv", "xlsx", "sqlite", "duckdb"}
EXCEL_MAX_ROWS = 1_048_575
# "NA" e "ND" ficam de fora porque podem ser codigos validos.
PLACEHOLDERS = ("n/a", "n/d", "null", "none", "nan", "tbd", "sem informacao", "sem informação", "-", "--", "?")
KEEP_TEXT = re.compile(r"(^|_)(cpf|cnpj|cep|rg|pis|telefone|fone|celular|cartao|conta|agencia)($|_)")
DATE_FORMATS = (
    ("%Y-%m-%d", "DATE"), ("%d/%m/%Y", "DATE"), ("%d-%m-%Y", "DATE"),
    ("%Y-%m-%d %H:%M:%S", "TIMESTAMP"), ("%Y-%m-%dT%H:%M:%S", "TIMESTAMP"), ("%d/%m/%Y %H:%M:%S", "TIMESTAMP"), ("%d/%m/%Y %H:%M", "TIMESTAMP"),
)
INT_RE = r"^-?\d+$"
BR_DECIMAL = r"^-?(\d{1,3}(\.\d{3})+|\d+),\d+$"
GROUPED = r"^-?\d{1,3}(\.\d{3})+$"
DOT_DECIMAL = r"^-?\d+\.\d+$"
ISO_FRACTION = r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d{1,9})?$"


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def normalize_options(options: dict | None) -> dict:
    given = options or {}
    return {key: bool(given.get(key, default)) for key, default in DEFAULTS.items()}


def snake_case(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text).lower()
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_") or "coluna"
    return f"c_{text}" if text[0].isdigit() else text


def _unique(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        result.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    return result


def _text_expression(col: str, options: dict) -> str:
    expression = col
    if options["aparar_espacos"]:
        expression = f"regexp_replace({expression}, '^\\s+|\\s+$', '', 'g')"
    if options["vazios_para_nulo"]:
        expression = f"nullif({expression}, '')"
    if options["placeholders_para_nulo"]:
        items = ", ".join("'" + item + "'" for item in PLACEHOLDERS)
        expression = f"CASE WHEN lower(trim({expression})) IN ({items}) THEN NULL ELSE {expression} END"
    return expression


def _infer_type(con, expression: str) -> tuple[str, str | None, str | None]:
    """Converte somente quando todos os valores convertem sem perda."""
    base = f"(SELECT {expression} AS v FROM {VIEW_NAME}) WHERE v IS NOT NULL"
    total, ints, leading, longest, br, grouped, dotted, three = con.execute(f"""
        SELECT count(*),
          count(*) FILTER (regexp_matches(v, '{INT_RE}')),
          count(*) FILTER (regexp_matches(v, '^-?0\\d')),
          max(length(v)),
          count(*) FILTER (regexp_matches(v, '{BR_DECIMAL}')),
          count(*) FILTER (regexp_matches(v, '{GROUPED}')),
          count(*) FILTER (regexp_matches(v, '{DOT_DECIMAL}')),
          count(*) FILTER (regexp_matches(v, '^-?\\d{{1,3}}\\.\\d{{3}}$'))
        FROM {base}""").fetchone()
    if not total:
        return "VARCHAR", None, None
    # Datas vem antes da regra de zeros: 01/02/2025 comeca com zero e nao e um codigo.
    if ints < total:
        temporal = _infer_temporal(con, expression, base, total)
        if temporal:
            return temporal
    if leading:
        return "VARCHAR", None, "mantida como texto: possui zeros à esquerda"
    if ints == total and longest <= 15:
        return "BIGINT", f"CAST({expression} AS BIGINT)", "convertida para inteiro"
    if br and ints + br + grouped == total:
        scale = con.execute(f"SELECT max(length(split_part(v, ',', 2))) FROM {base} AND contains(v, ',')").fetchone()[0]
        if scale <= 10 and longest <= 26:
            cleaned = f"replace(replace({expression}, '.', ''), ',', '.')"
            return f"DECIMAL(38,{scale})", f"CAST({cleaned} AS DECIMAL(38,{scale}))", "convertida de número brasileiro"
    if dotted and ints + dotted == total:
        if dotted == three:
            return "VARCHAR", None, "mantida como texto: ponto ambíguo entre milhar e decimal"
        scale = con.execute(f"SELECT max(length(split_part(v, '.', 2))) FROM {base} AND contains(v, '.')").fetchone()[0]
        if scale <= 10 and longest <= 26:
            return f"DECIMAL(38,{scale})", f"CAST({expression} AS DECIMAL(38,{scale}))", "convertida para decimal"
    if grouped and ints + grouped == total:
        return "VARCHAR", None, "mantida como texto: ponto ambíguo entre milhar e decimal"
    booleans = con.execute(f"SELECT count(*) FILTER (lower(v) IN ('true', 'false')) FROM {base}").fetchone()[0]
    if booleans == total:
        return "BOOLEAN", f"CAST({expression} AS BOOLEAN)", "convertida para booleano"
    return "VARCHAR", None, None


def _infer_temporal(con, expression: str, base: str, total: int) -> tuple[str, str, str] | None:
    # Horarios com e sem fracao de segundo na mesma coluna, sem arredondar nanossegundos.
    iso, fractional, valid = con.execute(
        f"SELECT count(*) FILTER (regexp_matches(v, '{ISO_FRACTION}')), count(*) FILTER (contains(v, '.')), "
        f"count(try_cast(v AS TIMESTAMP_NS)) FROM {base}"
    ).fetchone()
    if fractional and iso == total and valid == total:
        return "TIMESTAMP_NS", f"CAST({expression} AS TIMESTAMP_NS)", "convertida para data e hora com fração de segundo"
    for pattern, kind in DATE_FORMATS:
        parsed = con.execute(f"SELECT count(try_strptime(v, '{pattern}')) FROM {base}").fetchone()[0]
        if parsed == total:
            return kind, f"CAST(strptime({expression}, '{pattern}') AS {kind})", f"convertida para data ({pattern})"
    return None


def clean_source(source: Source, options: dict | None = None, progress: tuple[float, float] | None = None) -> dict:
    """Substitui a tabela pela versao higienizada e devolve o registro, sem valores."""
    settings = normalize_options(options)
    con = source.con
    schema = [(row[0], row[1]) for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    rows_in = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    finals = _unique([snake_case(name) if settings["padronizar_nomes"] else name for name, _ in schema])
    selected, log = [], []
    changed = False

    for position, ((name, dtype), final) in enumerate(zip(schema, finals)):
        if progress:
            progresso.part(progress[0], progress[1], position, len(schema), f"Higienizando colunas ({position + 1} de {len(schema)})")
        col = _q(name)
        expression, new_type, note, adjusted, nulled = col, dtype, None, 0, 0
        if dtype == "VARCHAR":
            text = _text_expression(col, settings)
            if text != col:
                adjusted, nulled = con.execute(
                    f"SELECT count(*) FILTER ({col} IS DISTINCT FROM {text}), "
                    f"count(*) FILTER ({col} IS NOT NULL AND {text} IS NULL) FROM {VIEW_NAME}"
                ).fetchone()
                if adjusted:
                    expression = text
            if settings["converter_tipos"] and not KEEP_TEXT.search(snake_case(name)):
                inferred, converted, note = _infer_type(con, expression)
                if converted:
                    expression, new_type = converted, inferred
        empty = con.execute(f"SELECT count({col}) = 0 FROM {VIEW_NAME}").fetchone()[0] if settings["remover_colunas_vazias"] else False
        if empty and rows_in:
            changed = True
            log.append({"original": name, "final": None, "tipo_original": dtype, "tipo_final": None, "ajustados": 0, "anulados": 0, "observacao": "removida: coluna vazia"})
            continue
        if expression != col or final != name:
            changed = True
        selected.append(f"{expression} AS {_q(final)}")
        log.append({"original": name, "final": final, "tipo_original": dtype, "tipo_final": new_type, "ajustados": adjusted, "anulados": nulled, "observacao": note})

    if not selected:
        raise ValueError("A higienização removeria todas as colunas.")
    distinct = "DISTINCT " if settings["remover_duplicatas"] else ""
    if changed or distinct:
        kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
        con.execute(f"CREATE TABLE _higienizada AS SELECT {distinct}{', '.join(selected)} FROM {VIEW_NAME}")
        con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} {VIEW_NAME}")
        con.execute(f"ALTER TABLE _higienizada RENAME TO {VIEW_NAME}")
    rows_out = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    return {
        "opcoes": settings, "linhas_entrada": rows_in, "linhas_saida": rows_out,
        "duplicatas_removidas": rows_in - rows_out, "valores_ajustados": sum(c["ajustados"] for c in log),
        "valores_anulados": sum(c["anulados"] for c in log),
        "colunas_convertidas": sum(1 for c in log if c["final"] and c["tipo_final"] != c["tipo_original"]),
        "colunas": log,
    }


def _sqlite_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, (bool, int, float, str)) or value is None:
        return value
    return str(value)


def _to_sqlite(con, target: Path) -> None:
    columns = [row[0] for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    output = sqlite3.connect(target)
    try:
        output.execute(f"CREATE TABLE dados ({', '.join(_q(c) for c in columns)})")
        insert = f"INSERT INTO dados VALUES ({', '.join('?' for _ in columns)})"
        cursor = con.execute(f"SELECT * FROM {VIEW_NAME}")
        while rows := cursor.fetchmany(50_000):
            output.executemany(insert, [[_sqlite_value(v) for v in row] for row in rows])
        output.commit()
    finally:
        output.close()


def _to_excel(con, target: Path) -> None:
    if con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0] > EXCEL_MAX_ROWS:
        raise ValueError("A base excede o limite do Excel. Use Parquet, CSV, SQLite ou DuckDB.")
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("dados")
    cursor = con.execute(f"SELECT * FROM {VIEW_NAME}")
    sheet.append([item[0] for item in cursor.description])
    while rows := cursor.fetchmany(20_000):
        for row in rows:
            cells = []
            for value in row:
                if isinstance(value, str):
                    # Grava como texto para um valor iniciado por "=" nao virar formula.
                    cell = WriteOnlyCell(sheet, value="")
                    cell.value = value
                    cell.data_type = "s"
                    cells.append(cell)
                else:
                    cells.append(float(value) if isinstance(value, Decimal) else value)
            sheet.append(cells)
    workbook.save(target)


def export_clean(source: Source, folder: Path, stem: str, fmt: str, log: dict, decisions: dict[str, str], overwrite: bool = False) -> dict:
    if fmt not in FORMATS:
        raise ValueError("Formato inválido.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{stem}.{fmt}"
    work = source.temp_dir / f"saida.{fmt}"
    con = source.con
    if fmt == "parquet":
        con.execute(f"COPY {VIEW_NAME} TO '{work.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    elif fmt == "csv":
        con.execute(f"COPY {VIEW_NAME} TO '{work.as_posix()}' (FORMAT csv, HEADER, DELIMITER ';')")
    elif fmt == "xlsx":
        _to_excel(con, work)
    elif fmt == "sqlite":
        _to_sqlite(con, work)
    else:
        middle = source.temp_dir / "saida_intermediaria.parquet"
        con.execute(f"COPY {VIEW_NAME} TO '{middle.as_posix()}' (FORMAT parquet)")
        output = duckdb.connect(str(work))
        try:
            output.execute("CREATE TABLE dados AS SELECT * FROM read_parquet(?)", [str(middle)])
        finally:
            output.close()
    dictionary = folder / f"{stem}_dicionario.csv"
    if not overwrite and (target.exists() or dictionary.exists()):
        raise FileExistsError("Já existe um arquivo com este nome.")
    digest = deliver(work, target, overwrite)

    draft = source.temp_dir / "dicionario.csv"
    profile = {row[0]: row[1] for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()}
    with draft.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["coluna_original", "coluna_final", "tipo_original", "tipo_final", "protecao", "valores_ajustados", "valores_anulados", "observacao"])
        for item in log["colunas"]:
            action = decisions.get(item["original"], "manter")
            final_type = profile.get(item["final"], item["tipo_final"]) if item["final"] else ""
            writer.writerow([item["original"], item["final"] or "(removida)", item["tipo_original"], final_type, action, item["ajustados"], item["anulados"], item["observacao"] or ""])
    deliver(draft, dictionary, overwrite)
    return {"caminho": str(target), "dicionario": str(dictionary), "sha256": digest, "linhas": log["linhas_saida"]}
