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
    "calcular_valor_total": True,
}
DERIVED_VALUE = "valor_total_calculado"
UNIT_PRICE_NAME = re.compile(r"(^|_)(preco|price|unit_price|preco_unitario|valor_unitario|vl_unitario)($|_)")
QUANTITY_NAME = re.compile(r"(^|_)(qtd|qtde|quantidade|quantity|qty|unidades)($|_)")
NUMERIC_TYPE = re.compile(r"^(TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT|FLOAT|DOUBLE|DECIMAL)")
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
# A parte inteira pode faltar: sistemas exportam ",50" para meio.
BR_DECIMAL = r"^-?(\d{1,3}(\.\d{3})+|\d+)?,\d+$"
GROUPED = r"^-?\d{1,3}(\.\d{3})+$"
DOT_DECIMAL = r"^-?\d+\.\d+$"
# Aceita o "Z" (UTC) e o fuso no fim, como em 2024-01-03T00:00:00.000Z, comum em exportacoes de sistemas.
ISO_FRACTION = r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:?\d{2})?$"
ZONED = r"(Z|[+-]\d{2}:?\d{2})$"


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
    total, digits, ints, leading, longest, br, grouped, dotted, three = con.execute(f"""
        SELECT count(*),
          count(*) FILTER (regexp_matches(v, '\\d')),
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
    # Sem digito em todos os valores, nao e numero nem data: evita testar cada formato de data.
    if digits < total:
        booleans = con.execute(f"SELECT count(*) FILTER (lower(v) IN ('true', 'false')) FROM {base}").fetchone()[0]
        return ("BOOLEAN", f"CAST({expression} AS BOOLEAN)", "convertida para booleano") if booleans == total else ("VARCHAR", None, None)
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
        f"SELECT count(*) FILTER (regexp_matches(v, '{ISO_FRACTION}')), count(*) FILTER (contains(v, '.') OR regexp_matches(v, '{ZONED}')), "
        f"count(try_cast(v AS TIMESTAMP_NS)) FROM {base}"
    ).fetchone()
    if fractional and iso == total and valid == total:
        return "TIMESTAMP_NS", f"CAST({expression} AS TIMESTAMP_NS)", "convertida para data e hora com fração de segundo"
    for pattern, kind in DATE_FORMATS:
        # Uma amostra descarta rapido os formatos que nao servem; so o candidato le a coluna inteira.
        sample = con.execute(f"SELECT count(*), count(try_strptime(v, '{pattern}')) FROM (SELECT v FROM {base} LIMIT 2000)").fetchone()
        if sample[0] != sample[1]:
            continue
        parsed = con.execute(f"SELECT count(try_strptime(v, '{pattern}')) FROM {base}").fetchone()[0]
        if parsed == total:
            return kind, f"CAST(strptime({expression}, '{pattern}') AS {kind})", f"convertida para data ({pattern})"
    return None


def _derived_value(selected: list[str], log: list[dict]) -> tuple[str, dict, tuple[str, str]] | None:
    """Preco unitario vezes quantidade, quando a base tem exatamente uma coluna de cada.

    Somar so o preco subestima o faturamento quando uma linha tem varias unidades.
    """
    kept = [(item, expression) for item, expression in zip([entry for entry in log if entry["final"]], selected)]
    numeric = [(item, expression) for item, expression in kept if NUMERIC_TYPE.match(str(item["tipo_final"] or ""))]
    prices = [pair for pair in numeric if UNIT_PRICE_NAME.search(pair[0]["final"].lower()) and not QUANTITY_NAME.search(pair[0]["final"].lower())]
    amounts = [pair for pair in numeric if QUANTITY_NAME.search(pair[0]["final"].lower()) and not re.search(r"photo|foto|parcela|installment", pair[0]["final"].lower())]
    if len(prices) != 1 or len(amounts) != 1 or any(item["final"] == DERIVED_VALUE for item, _ in kept):
        return None
    (price, price_sql), (amount, amount_sql) = prices[0], amounts[0]
    price_sql, amount_sql = price_sql.rsplit(" AS ", 1)[0], amount_sql.rsplit(" AS ", 1)[0]
    entry = {"original": None, "final": DERIVED_VALUE, "tipo_original": None, "tipo_final": "DOUBLE", "ajustados": 0, "anulados": 0,
             "observacao": f"criada: {price['final']} × {amount['final']}"}
    return f"(({price_sql})::DOUBLE * ({amount_sql})::DOUBLE) AS {_q(DERIVED_VALUE)}", entry, (price["final"], amount["final"])


def _apply_in_place(con, plan: list[tuple], derived: tuple | None) -> None:
    """Mesmo resultado do SELECT higienizado, aplicado na propria tabela."""
    table = VIEW_NAME
    for name, final, expression, new_type in plan:
        col = _q(name)
        if final is None:
            con.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
        elif expression != col:
            con.execute(f"ALTER TABLE {table} ALTER COLUMN {col} SET DATA TYPE {new_type} USING {expression}")
    # Em duas etapas, para um nome final nao colidir com um nome original ainda nao renomeado.
    renames = [(name, final) for name, final, _expression, _type in plan if final is not None and final != name]
    for index, (name, _final) in enumerate(renames):
        con.execute(f"ALTER TABLE {table} RENAME COLUMN {_q(name)} TO {_q(f'__sa_tmp_{index}')}")
    for index, (_name, final) in enumerate(renames):
        con.execute(f"ALTER TABLE {table} RENAME COLUMN {_q(f'__sa_tmp_{index}')} TO {_q(final)}")
    if derived:
        price, amount = derived[2]
        con.execute(f"ALTER TABLE {table} ADD COLUMN {_q(DERIVED_VALUE)} DOUBLE")
        con.execute(f"UPDATE {table} SET {_q(DERIVED_VALUE)} = {_q(price)}::DOUBLE * {_q(amount)}::DOUBLE")


def clean_source(source: Source, options: dict | None = None, progress: tuple[float, float] | None = None) -> dict:
    """Substitui a tabela pela versao higienizada e devolve o registro, sem valores."""
    settings = normalize_options(options)
    con = source.con
    # Sobre a visao, cada consulta da higienizacao relia e reinterpretava o arquivo inteiro.
    # Copiar uma vez para o motor deixa as varias consultas por coluna rapidas.
    # Se a copia nao couber na memoria, a higienizacao segue sobre a visao: mais lenta, mas completa.
    if con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0] == "VIEW":
        try:
            con.execute(f"CREATE TABLE _bruta AS SELECT * FROM {VIEW_NAME}")
            con.execute(f"DROP VIEW {VIEW_NAME}")
            con.execute(f"ALTER TABLE _bruta RENAME TO {VIEW_NAME}")
        except duckdb.OutOfMemoryException:
            con.execute("DROP TABLE IF EXISTS _bruta")
    schema = [(row[0], row[1]) for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    rows_in = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    finals = _unique([snake_case(name) if settings["padronizar_nomes"] else name for name, _ in schema])
    selected, log, plan = [], [], []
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
            plan.append((name, None, col, dtype))
            continue
        if expression != col or final != name:
            changed = True
        selected.append(f"{expression} AS {_q(final)}")
        plan.append((name, final, expression, new_type))
        log.append({"original": name, "final": final, "tipo_original": dtype, "tipo_final": new_type, "ajustados": adjusted, "anulados": nulled, "observacao": note})

    if not selected:
        raise ValueError("A higienização removeria todas as colunas.")
    derived = _derived_value(selected, log) if settings["calcular_valor_total"] else None
    if derived:
        selected.append(derived[0])
        log.append(derived[1])
        changed = True
    distinct = "DISTINCT " if settings["remover_duplicatas"] else ""
    kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
    if changed and not distinct and kind != "VIEW":
        # A base ja esta no motor: altera coluna por coluna, sem uma segunda copia da base inteira.
        # Copiar tudo de uma vez dobrava o uso de memoria e estourava em bases largas.
        _apply_in_place(con, plan, derived)
    elif changed or distinct:
        con.execute(f"CREATE TABLE _higienizada AS SELECT {distinct}{', '.join(selected)} FROM {VIEW_NAME}")
        con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} {VIEW_NAME}")
        con.execute(f"ALTER TABLE _higienizada RENAME TO {VIEW_NAME}")
    rows_out = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    return {
        "opcoes": settings, "linhas_entrada": rows_in, "linhas_saida": rows_out,
        "duplicatas_removidas": rows_in - rows_out, "valores_ajustados": sum(c["ajustados"] for c in log),
        "valores_anulados": sum(c["anulados"] for c in log),
        "colunas_convertidas": sum(1 for c in log if c["final"] and c["tipo_final"] != c["tipo_original"]),
        "linhas_defeituosas": getattr(source, "linhas_defeituosas", 0),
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
            writer.writerow([item["original"] or "(calculada)", item["final"] or "(removida)", item["tipo_original"] or "", final_type, action, item["ajustados"], item["anulados"], item["observacao"] or ""])
    deliver(draft, dictionary, overwrite)
    return {"caminho": str(target), "dicionario": str(dictionary), "sha256": digest, "linhas": log["linhas_saida"]}
