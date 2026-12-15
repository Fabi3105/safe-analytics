"""Higieniza a base usada na analise e exporta o resultado com dicionario de dados."""

from __future__ import annotations

import codecs
import csv
import re
import shutil
import sqlite3
import unicodedata
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from . import formato
from . import progresso
from .connectors import VIEW_NAME, Source
from .delivery import deliver
from .privacy import personal_columns

DEFAULTS = {
    "padronizar_nomes": True,
    "aparar_espacos": True,
    "vazios_para_nulo": True,
    "placeholders_para_nulo": True,
    "corrigir_acentos": True,
    "converter_tipos": True,
    "tolerar_valores_invalidos": True,
    "datas_sentinela_para_nulo": True,
    "unificar_grafias": True,
    "remover_linhas_vazias": True,
    "remover_cabecalhos_repetidos": True,
    "remover_duplicatas": False,
    "remover_colunas_vazias": False,
    "calcular_valor_total": True,
}
DERIVED_VALUE = "valor_total_calculado"
UNIT_PRICE_NAME = re.compile(r"(^|_)(preco|price|unit_price|preco_unitario|valor_unitario|vl_unitario)($|_)")
QUANTITY_NAME = re.compile(r"(^|_)(qtd|qtde|quantidade|quantity|qty|unidades)($|_)")
NUMERIC_TYPE = re.compile(r"^(TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT|FLOAT|DOUBLE|DECIMAL)")
DECIMAL_TYPE = re.compile(r"^(FLOAT|REAL|DOUBLE|DECIMAL)")
TEMPORAL_TYPE = re.compile(r"^(DATE|TIMESTAMP)")
CSV_BOM = codecs.BOM_UTF8
FORMATS = {"parquet", "csv", "xlsx", "sqlite", "duckdb"}
EXCEL_MAX_ROWS = 1_048_575
# "NA" e "ND" ficam de fora porque podem ser codigos validos. "Não informado" e "Ignorado" tambem:
# em bases publicas sao categorias de verdade (como o codigo 9 do SRAG), e o analista decide.
PLACEHOLDERS = ("n/a", "n/d", "null", "none", "nan", "tbd", "sem informacao", "sem informação", "-", "--", "?",
                "#n/d", "#n/a", "#valor!", "#value!", "#div/0!", "#ref!", "#nome?", "#name?", "#null!", "#num!",
                "(vazio)", "(em branco)", "(blank)", "undefined", "n/i")
KEEP_TEXT = re.compile(r"(^|_)(cpf|cnpj|cep|rg|pis|telefone|fone|celular|cartao|conta|agencia)($|_)")
# Codigos e identificadores: a caixa pode fazer parte do codigo (85123a e 85123A).
CODE_NAME = re.compile(r"(^|_)(cod|codigo|code|id|sku|stock|chave|key|lote|lot|serial|placa|num|numero|nr|nu|sq|seq|hash)($|_)")
DATE_FORMATS = (
    ("%Y-%m-%d", "DATE"), ("%d/%m/%Y", "DATE"), ("%d-%m-%Y", "DATE"), ("%Y/%m/%d", "DATE"), ("%d.%m.%Y", "DATE"),
    ("%Y-%m-%d %H:%M:%S", "TIMESTAMP"), ("%Y-%m-%dT%H:%M:%S", "TIMESTAMP"), ("%d/%m/%Y %H:%M:%S", "TIMESTAMP"), ("%d/%m/%Y %H:%M", "TIMESTAMP"),
    ("%Y-%m-%d %H:%M", "TIMESTAMP"), ("%Y/%m/%d %H:%M:%S", "TIMESTAMP"),
)
# Datas como 20240131 so quando o nome da coluna diz que e data: sem isso, viram um inteiro qualquer.
COMPACT_DATE_NAME = re.compile(r"(^|_)(data|dt|date|dia)($|_)|^dt")
INT_RE = r"^-?\d+$"
# A parte inteira pode faltar: sistemas exportam ",50" para meio.
BR_DECIMAL = r"^-?(\d{1,3}(\.\d{3})+|\d+)?,\d+$"
GROUPED = r"^-?\d{1,3}(\.\d{3})+$"
DOT_DECIMAL = r"^-?\d+\.\d+$"
# Aceita o "Z" (UTC) e o fuso no fim, como em 2024-01-03T00:00:00.000Z, comum em exportacoes de sistemas.
ISO_FRACTION = r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:?\d{2})?$"
ZONED = r"(Z|[+-]\d{2}:?\d{2})$"
# Valores que tem cara de data (31/02/2024, 00/00/0000) mesmo quando a data nao existe.
DATE_SHAPE = r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}([ T]\d{1,2}:\d{2}(:\d{2})?)?$"
# Moeda, percentual e negativo contabil: R$ 1.234,56, 12,5%, (1.234,56) e 1.234,56-.
SYMBOLS = r"^\(?\s*-?\s*(R\$|US\$|\$|€)|%\s*$|^\(\s*-?[\d.,]+\s*\)$|^[\d.,]+-$"
# Ate 0,5% de valores sem nenhum digito (como "erro" ou "x") numa coluna de numeros ou datas
# viram vazios e sao contados, em vez de deixar a coluna inteira como texto.
TOLERANCE = 0.005
MIN_VALID = 20
# Espacos que o trim comum nao ve: sem quebra, estreitos e de largura zero.
INVISIBLE = "[\u200b\u200c\u200d\u2060\ufeff]"
SPACES = "[\\s\u00a0\u2007\u202f]+"
# Acentos quebrados: texto em UTF-8 lido como Windows-1252 ("SÃ£o" no lugar de "São").
_ACCENTED = "áàâãäçéêèëíìîóòôõöúùûüñÁÀÂÃÄÇÉÊÈÍÓÔÕÖÚÜÑºª°"
MOJIBAKE = sorted({(char.encode("utf-8").decode(codec, errors="ignore"), char) for char in _ACCENTED for codec in ("cp1252", "latin-1")
                   if len(char.encode("utf-8").decode(codec, errors="ignore")) == 2}, key=lambda pair: pair[0])
SENTINEL_DATES = ("1900-01-01", "1899-12-30", "1899-12-31")
# Grafias unificadas so em colunas de categorias: ate este numero de valores distintos.
UNIFY_MAX_DISTINCT = 20_000
UNIFY_MAX_SHARE = 0.5
# A grafia trocada aparece no maximo na metade das vezes da grafia mantida.
UNIFY_MINORITY = 0.5


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _lit(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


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


def _fix_accents(expression: str) -> str:
    fixed = expression
    for broken, right in MOJIBAKE:
        fixed = f"replace({fixed}, {_lit(broken)}, {_lit(right)})"
    # So entra na troca o texto com o primeiro caractere de uma sequencia quebrada.
    return f"CASE WHEN regexp_matches({expression}, '[ÃÂ]') THEN {fixed} ELSE {expression} END"


def _text_expression(col: str, options: dict) -> str:
    expression = col
    if options["corrigir_acentos"]:
        expression = _fix_accents(expression)
    if options["aparar_espacos"]:
        expression = f"regexp_replace(regexp_replace(regexp_replace({expression}, '{INVISIBLE}', '', 'g'), '{SPACES}', ' ', 'g'), '^ | $', '', 'g')"
    if options["vazios_para_nulo"]:
        expression = f"nullif({expression}, '')"
    if options["placeholders_para_nulo"]:
        items = ", ".join(_lit(item) for item in PLACEHOLDERS)
        expression = f"CASE WHEN lower(trim({expression})) IN ({items}) THEN NULL ELSE {expression} END"
    return expression


def numeric_text_sql(expression: str) -> str:
    """Tira moeda, percentual e espacos e poe o sinal na frente: (1.234,56) e 1.234,56- viram -1.234,56."""
    core = f"regexp_replace({expression}, '^\\(|\\)$|R\\$|US\\$|€|\\$|%|\\s|-', '', 'g')"
    negative = f"regexp_matches(trim({expression}), '^\\(.*\\)$|^-|-$|^(R\\$|US\\$|\\$|€)\\s*-')"
    return f"CASE WHEN {negative} THEN '-' || {core} ELSE {core} END"


def _infer_type(con, expression: str, name: str, settings: dict) -> tuple[str, str | None, str | None]:
    """Converte quando todos os valores convertem sem perda, ou quando so poucos valores sem digito ficam de fora."""
    base = f"(SELECT {expression} AS v FROM {VIEW_NAME}) WHERE v IS NOT NULL"
    total, digits, symbols = con.execute(
        f"SELECT count(*), count(*) FILTER (regexp_matches(v, '\\d')), count(*) FILTER (regexp_matches(v, '{SYMBOLS}')) FROM {base}").fetchone()
    if not total:
        return "VARCHAR", None, None
    garbage = total - digits
    tolerate = settings["tolerar_valores_invalidos"] and 0 < garbage <= total * TOLERANCE and digits >= MIN_VALID
    if garbage and not tolerate:
        # Sem digito em parte dos valores, nao e numero nem data: evita testar cada formato de data.
        booleans = con.execute(f"SELECT count(*) FILTER (lower(v) IN ('true', 'false')) FROM {base}").fetchone()[0]
        return ("BOOLEAN", f"CAST({expression} AS BOOLEAN)", "convertida para booleano") if booleans == total else ("VARCHAR", None, None)
    guarded = f"CASE WHEN regexp_matches({expression}, '\\d') THEN {expression} END" if garbage else expression
    suffix = f"; {garbage} valor(es) sem número ficaram vazios" if garbage else ""
    if symbols:
        found = _classify(con, numeric_text_sql(guarded), name, settings, numeric_only=True)
        if found[1]:
            kind = "valor com símbolo de moeda ou percentual" if symbols else ""
            return found[0], found[1], f"{found[2]} ({kind}){suffix}"
    found = _classify(con, guarded, name, settings)
    return (found[0], found[1], (found[2] or "") + suffix if found[1] else found[2])


def _classify(con, expression: str, name: str, settings: dict, numeric_only: bool = False) -> tuple[str, str | None, str | None]:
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
    if ints < total and not numeric_only:
        temporal = _infer_temporal(con, expression, base, total, settings)
        if temporal:
            return temporal
    if ints == total and longest == 8 and not numeric_only and COMPACT_DATE_NAME.search(snake_case(name)):
        parsed = con.execute(f"SELECT count(*) FILTER (year(try_strptime(v, '%Y%m%d')) BETWEEN 1900 AND 2100) FROM {base}").fetchone()[0]
        if parsed == total:
            return "DATE", f"CAST(strptime({expression}, '%Y%m%d') AS DATE)", "convertida para data (aaaammdd)"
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
    if numeric_only:
        return "VARCHAR", None, None
    booleans = con.execute(f"SELECT count(*) FILTER (lower(v) IN ('true', 'false')) FROM {base}").fetchone()[0]
    if booleans == total:
        return "BOOLEAN", f"CAST({expression} AS BOOLEAN)", "convertida para booleano"
    return "VARCHAR", None, None


def _infer_temporal(con, expression: str, base: str, total: int, settings: dict) -> tuple[str, str, str] | None:
    # Horarios com e sem fracao de segundo na mesma coluna, sem arredondar nanossegundos.
    iso, fractional, valid, shaped = con.execute(
        f"SELECT count(*) FILTER (regexp_matches(v, '{ISO_FRACTION}')), count(*) FILTER (contains(v, '.') OR regexp_matches(v, '{ZONED}')), "
        f"count(try_cast(v AS TIMESTAMP_NS)), count(*) FILTER (regexp_matches(v, '{DATE_SHAPE}')) FROM {base}"
    ).fetchone()
    if fractional and iso == total and valid == total:
        return "TIMESTAMP_NS", f"CAST({expression} AS TIMESTAMP_NS)", "convertida para data e hora com fração de segundo"
    candidates = []
    for pattern, kind in DATE_FORMATS:
        # Uma amostra descarta rapido os formatos que nao servem; so o candidato le a coluna inteira.
        sample = con.execute(f"SELECT count(*), count(try_strptime(v, '{pattern}')) FROM (SELECT v FROM {base} LIMIT 2000)").fetchone()
        if sample[0] == sample[1]:
            parsed = con.execute(f"SELECT count(try_strptime(v, '{pattern}')) FROM {base}").fetchone()[0]
            if parsed == total:
                return kind, f"CAST(strptime({expression}, '{pattern}') AS {kind})", f"convertida para data ({pattern})"
        if sample[1]:
            candidates.append((pattern, kind))
    # Formatos misturados na mesma coluna (31/01/2024 e 2024-01-31), ou datas que nao existem (31/02/2024):
    # so quando todos os valores tem cara de data, para nao transformar codigos em datas.
    if shaped < total or not candidates:
        return None
    kind = "TIMESTAMP" if any(item[1] == "TIMESTAMP" for item in candidates) else "DATE"
    parse = "coalesce(" + ", ".join(f"try_strptime({expression}, '{pattern}')" for pattern, _kind in candidates) + ")"
    parsed = con.execute(f"SELECT count({parse.replace(expression, 'v')}) FROM {base}").fetchone()[0]
    invalid = total - parsed
    if invalid and not (settings["tolerar_valores_invalidos"] and invalid <= total * TOLERANCE and parsed >= MIN_VALID):
        return None
    formats = " e ".join(pattern for pattern, _kind in candidates)
    note = f"convertida para data ({formats})" + (f"; {invalid} data(s) inexistente(s) ficaram vazias" if invalid else "")
    return kind, f"CAST({parse} AS {kind})", note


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


def _count(result) -> int:
    row = result.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def _remove_repeated_headers(con, schema: list[tuple[str, str]]) -> int:
    """Linhas iguais ao cabecalho no meio dos dados: exportacoes coladas uma depois da outra."""
    texts = [name for name, dtype in schema if dtype == "VARCHAR"]
    if len(texts) < 2 or len(texts) < len(schema):
        return 0
    condition = " AND ".join(f"lower(trim({_q(name)})) = {_lit(name.strip().lower())}" for name in texts)
    removed = _count(con.execute(f"DELETE FROM {VIEW_NAME} WHERE {condition}"))
    if removed:
        # O motor ainda converte as linhas apagadas ao mudar o tipo da coluna: o texto do cabecalho
        # quebraria a conversao. Regravar a tabela (raro: so quando ha cabecalho repetido) resolve.
        con.execute(f"CREATE TABLE _sem_cabecalho AS SELECT * FROM {VIEW_NAME}")
        con.execute(f"DROP TABLE {VIEW_NAME}")
        con.execute(f"ALTER TABLE _sem_cabecalho RENAME TO {VIEW_NAME}")
    return removed


def _null_sentinel_dates(con, column: str, dtype: str) -> int:
    col = _q(column)
    days = ", ".join(f"DATE '{day}'" for day in SENTINEL_DATES)
    return _count(con.execute(f"UPDATE {VIEW_NAME} SET {col} = NULL WHERE {col} IS NOT NULL AND "
                              f"(year({col}) < 1800 OR year({col}) >= 9999 OR CAST({col} AS DATE) IN ({days}))"))


def _unify_spellings(con, column: str) -> tuple[int, int]:
    """SAO PAULO, Sao Paulo e São Paulo viram a grafia mais frequente. Devolve (valores trocados, grupos unificados)."""
    col = _q(column)
    distinct, filled = con.execute(f"SELECT approx_count_distinct({col}), count({col}) FROM {VIEW_NAME}").fetchone()
    if not filled or distinct > UNIFY_MAX_DISTINCT or distinct > filled * UNIFY_MAX_SHARE:
        return 0, 0
    rows = con.execute(f"""
        SELECT k, v, n FROM (
          SELECT strip_accents(lower({col})) AS k, {col} AS v, count(*) AS n, count(*) OVER (PARTITION BY strip_accents(lower({col}))) AS variantes
          FROM {VIEW_NAME} WHERE {col} IS NOT NULL GROUP BY 1, 2)
        WHERE variantes > 1""").fetchall()
    if not rows:
        return 0, 0
    groups: dict[str, list[tuple[str, int]]] = {}
    for key, value, n in rows:
        groups.setdefault(key, []).append((value, n))
    # Diferenca so de acento (GOIANA e GOIANÁ, IPIRA e IPIRÁ) pode ser outro municipio ou outra pessoa:
    # nunca e unificada. So entram diferencas de maiusculas e minusculas (SAO PAULO e São Paulo, sp e SP).
    mapping, changed, merged = [], 0, 0
    for variants in groups.values():
        keep, top = sorted(variants, key=lambda item: (-item[1], item[0]))[0]
        # So a grafia minoritaria muda: duas grafias com frequencia parecida podem ser coisas diferentes
        # (duas cidades que so diferem no acento), e o analista decide pela Preparacao.
        minority = [(value, n) for value, n in variants if value != keep and n <= top * UNIFY_MINORITY and _case_differs(value, keep)]
        for value, n in minority:
            mapping.append((value, keep))
            changed += n
        merged += bool(minority)
    if not mapping:
        return 0, 0
    con.execute("CREATE OR REPLACE TEMP TABLE _grafias (antigo VARCHAR, novo VARCHAR)")
    con.executemany("INSERT INTO _grafias VALUES (?, ?)", mapping)
    con.execute(f"UPDATE {VIEW_NAME} SET {col} = g.novo FROM _grafias g WHERE {VIEW_NAME}.{col} = g.antigo")
    con.execute("DROP TABLE _grafias")
    return changed, merged


def _case_differs(value: str, keep: str) -> bool:
    """Verdadeiro quando as duas grafias usam caixa diferente: uma toda em maiusculas ou minusculas e a outra nao,
    ou as mesmas letras com caixa trocada. Com a mesma caixa, a diferenca e so de acento."""
    if value.lower() == keep.lower():
        return True
    shape = lambda text: "maiusculas" if text == text.upper() else "minusculas" if text == text.lower() else "mista"  # noqa: E731
    return shape(value) != shape(keep)


def _remove_empty_rows(con) -> int:
    columns = [row[0] for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    condition = " AND ".join(f"{_q(name)} IS NULL" for name in columns)
    return _count(con.execute(f"DELETE FROM {VIEW_NAME} WHERE {condition}"))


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
    is_table = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0] != "VIEW"
    headers = _remove_repeated_headers(con, schema) if settings["remover_cabecalhos_repetidos"] and is_table else 0
    finals = _unique([snake_case(name) if settings["padronizar_nomes"] else name for name, _ in schema])
    selected, log, plan = [], [], []
    changed = False

    for position, ((name, dtype), final) in enumerate(zip(schema, finals)):
        if progress:
            progresso.part(progress[0], progress[1], position, len(schema), f"Higienizando colunas ({position + 1} de {len(schema)})")
        col = _q(name)
        expression, new_type, note, adjusted, nulled, accents = col, dtype, None, 0, 0, 0
        if dtype == "VARCHAR":
            text = _text_expression(col, settings)
            if text != col:
                fixed = _fix_accents(col) if settings["corrigir_acentos"] else col
                adjusted, nulled, accents = con.execute(
                    f"SELECT count(*) FILTER ({col} IS DISTINCT FROM {text}), "
                    f"count(*) FILTER ({col} IS NOT NULL AND {text} IS NULL), "
                    f"count(*) FILTER ({col} IS DISTINCT FROM {fixed}) FROM {VIEW_NAME}"
                ).fetchone()
                if adjusted:
                    expression = text
            if settings["converter_tipos"] and not KEEP_TEXT.search(snake_case(name)):
                inferred, converted, note = _infer_type(con, expression, name, settings)
                if converted:
                    # Valores que nao converteram (tolerados) tambem viram vazios e entram na conta.
                    nulled = con.execute(f"SELECT count(*) FILTER ({col} IS NOT NULL AND ({converted}) IS NULL) FROM {VIEW_NAME}").fetchone()[0]
                    expression, new_type = converted, inferred
        empty = con.execute(f"SELECT count({col}) = 0 FROM {VIEW_NAME}").fetchone()[0] if settings["remover_colunas_vazias"] else False
        if empty and rows_in:
            changed = True
            log.append({"original": name, "final": None, "tipo_original": dtype, "tipo_final": None, "ajustados": 0, "anulados": 0, "observacao": "removida: coluna vazia"})
            plan.append((name, None, col, dtype))
            continue
        if expression != col or final != name:
            changed = True
        if accents:
            note = (note + "; " if note else "") + f"{accents} valor(es) com acentos corrigidos"
        selected.append(f"{expression} AS {_q(final)}")
        plan.append((name, final, expression, new_type))
        entry = {"original": name, "final": final, "tipo_original": dtype, "tipo_final": new_type, "ajustados": adjusted, "anulados": nulled, "observacao": note}
        if accents:
            entry["acentos"] = accents
        if new_type != dtype and "símbolo de moeda" in (note or ""):
            entry["simbolos"] = True
        log.append(entry)

    if not selected:
        raise ValueError("A higienização removeria todas as colunas.")
    derived = _derived_value(selected, log) if settings["calcular_valor_total"] else None
    if derived:
        selected.append(derived[0])
        log.append(derived[1])
        changed = True
    distinct = "DISTINCT " if settings["remover_duplicatas"] else ""
    kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
    before_distinct = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    if changed and not distinct and kind != "VIEW":
        # A base ja esta no motor: altera coluna por coluna, sem uma segunda copia da base inteira.
        # Copiar tudo de uma vez dobrava o uso de memoria e estourava em bases largas.
        _apply_in_place(con, plan, derived)
    elif changed or distinct:
        con.execute(f"CREATE TABLE _higienizada AS SELECT {distinct}{', '.join(selected)} FROM {VIEW_NAME}")
        con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} {VIEW_NAME}")
        con.execute(f"ALTER TABLE _higienizada RENAME TO {VIEW_NAME}")
    after_distinct = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    # Depois da conversao, a base e sempre uma tabela: datas-sentinela, grafias e linhas vazias sao feitas nela.
    final_kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
    sentinels = unified = groups = 0
    if final_kind != "VIEW":
        types = dict(con.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '{VIEW_NAME}'").fetchall())
        # Nomes de pessoas e codigos ficam como estao: JOSE SILVA e José Silva podem ser duas pessoas.
        personal = set(personal_columns([entry["final"] for entry in log if entry["final"]]))
        for entry in log:
            final_name = entry["final"]
            if not final_name or final_name not in types:
                continue
            if settings["datas_sentinela_para_nulo"] and TEMPORAL_TYPE.match(types[final_name]):
                found = _null_sentinel_dates(con, final_name, types[final_name])
                if found:
                    entry["sentinelas"] = found
                    entry["anulados"] += found
                    entry["observacao"] = (entry["observacao"] + "; " if entry["observacao"] else "") + f"{found} data(s)-sentinela (como 01/01/1900) ficaram vazias"
                    sentinels += found
            if (settings["unificar_grafias"] and types[final_name] == "VARCHAR" and entry["original"] is not None
                    and not KEEP_TEXT.search(final_name) and not CODE_NAME.search(final_name) and final_name not in personal):
                values, merged = _unify_spellings(con, final_name)
                if values:
                    entry["grafias"] = values
                    entry["observacao"] = (entry["observacao"] + "; " if entry["observacao"] else "") + f"{merged} grupo(s) com grafias diferentes unificados ({values} valores)"
                    unified += values
                    groups += merged
    empty_rows = _remove_empty_rows(con) if settings["remover_linhas_vazias"] and final_kind != "VIEW" else 0
    rows_out = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    return {
        "opcoes": settings, "linhas_entrada": rows_in, "linhas_saida": rows_out,
        "duplicatas_removidas": before_distinct - after_distinct, "linhas_vazias_removidas": empty_rows, "cabecalhos_repetidos_removidos": headers,
        "valores_ajustados": sum(c["ajustados"] for c in log),
        "valores_anulados": sum(c["anulados"] for c in log),
        "colunas_convertidas": sum(1 for c in log if c["final"] and c["tipo_final"] != c["tipo_original"]),
        "acentos_corrigidos": sum(c.get("acentos", 0) for c in log), "datas_sentinela": sentinels,
        "grafias_unificadas": unified, "grupos_de_grafias": groups,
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


def _csv_query(con, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """A consulta que o CSV exporta, com o numero decimal ja virado texto com virgula.

    O COPY do DuckDB nao tem opcao de decimal virgula, so de delimitador, entao a troca e feita aqui.
    Vale apenas para o CSV: em parquet, xlsx, sqlite e duckdb o numero continua numero.
    """
    decimal = formato.dialeto_csv(idioma).decimal
    columns = []
    for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall():
        col = _q(row[0])
        columns.append(f"replace(CAST({col} AS VARCHAR), '.', '{decimal}') AS {col}" if DECIMAL_TYPE.match(row[1]) else col)
    return f"SELECT {', '.join(columns)} FROM {VIEW_NAME}"


def _to_csv(con, work: Path, idioma: str = formato.IDIOMA_PADRAO) -> None:
    """Uma convencao unica para todo CSV entregue: ';' como separador, decimal com virgula e BOM.

    Assim o arquivo abre igual no Excel em portugues e em ingles, sem o assistente de importacao.
    """
    dialeto = formato.dialeto_csv(idioma)
    raw = work.with_name("saida_sem_bom.csv")
    con.execute(f"COPY ({_csv_query(con, idioma)}) TO '{raw.as_posix()}' (FORMAT csv, HEADER, DELIMITER '{dialeto.separador}')")
    with raw.open("rb") as origin, work.open("wb") as handle:
        if dialeto.bom:
            handle.write(CSV_BOM)
        shutil.copyfileobj(origin, handle)
    raw.unlink(missing_ok=True)


def export_clean(source: Source, folder: Path, stem: str, fmt: str, log: dict, decisions: dict[str, str], overwrite: bool = False,
                 idioma: str = formato.IDIOMA_PADRAO) -> dict:
    if fmt not in FORMATS:
        raise ValueError("Formato inválido.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{stem}.{fmt}"
    work = source.temp_dir / f"saida.{fmt}"
    con = source.con
    if fmt == "parquet":
        con.execute(f"COPY {VIEW_NAME} TO '{work.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    elif fmt == "csv":
        _to_csv(con, work, idioma)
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
    dialeto = formato.dialeto_csv(idioma)
    with draft.open("w", encoding="utf-8-sig" if dialeto.bom else "utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=dialeto.separador)
        writer.writerow(["coluna_original", "coluna_final", "tipo_original", "tipo_final", "protecao", "valores_ajustados", "valores_anulados", "observacao"])
        for item in log["colunas"]:
            action = decisions.get(item["original"], "manter")
            final_type = profile.get(item["final"], item["tipo_final"]) if item["final"] else ""
            writer.writerow([item["original"] or "(calculada)", item["final"] or "(removida)", item["tipo_original"] or "", final_type, action, item["ajustados"], item["anulados"], item["observacao"] or ""])
    deliver(draft, dictionary, overwrite)
    return {"caminho": str(target), "dicionario": str(dictionary), "sha256": digest, "linhas": log["linhas_saida"]}
