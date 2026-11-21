"""Abre arquivos e bancos em um DuckDB isolado, somente leitura e sem rede."""

from __future__ import annotations

import codecs
import hashlib
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import duckdb
import psutil
import pyarrow as pa
from openpyxl import load_workbook

VIEW_NAME = "dados"
SUPPORTED = {".csv", ".tsv", ".txt", ".parquet", ".json", ".jsonl", ".ndjson", ".xlsx", ".xlsm"}


def _sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def default_memory_limit() -> str:
    """Usa metade da memoria livre para nao travar o computador da empresa."""
    available = psutil.virtual_memory().available / 1024**3
    return f"{max(1.0, round(available * 0.5, 1))}GB"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def detect_encoding(path: Path) -> str:
    """Detecta UTF-16, UTF-8 ou Latin-1 sem carregar o arquivo na memoria."""
    with path.open("rb") as handle:
        start = handle.read(4)
        if start.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            return "utf-16"
        handle.seek(0)
        decoder = codecs.getincrementaldecoder("utf-8")()
        try:
            while chunk := handle.read(1024 * 1024):
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            return "latin-1"
    return "utf-8"


def _unique_headers(raw: tuple) -> list[str]:
    seen: dict[str, int] = {}
    headers = []
    for index, value in enumerate(raw, start=1):
        name = str(value).strip() if value not in (None, "") else f"coluna_{index}"
        seen[name] = seen.get(name, 0) + 1
        headers.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    return headers


def _excel_to_arrow(path: Path, sheet: str | None) -> pa.Table:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[sheet] if sheet else workbook.worksheets[0]
        rows = worksheet.iter_rows(values_only=True)
        headers = _unique_headers(next(rows, ()))
        columns: list[list] = [[] for _ in headers]
        for row in rows:
            for index in range(len(headers)):
                columns[index].append(row[index] if index < len(row) else None)
    finally:
        workbook.close()

    arrays = []
    for values in columns:
        try:
            arrays.append(pa.array(values))
        except (pa.ArrowInvalid, pa.ArrowTypeError):
            arrays.append(pa.array([None if v is None else str(v) for v in values], pa.string()))
    return pa.table(arrays, names=headers)


@dataclass
class Source:
    path: Path | None
    sha256: str
    con: duckdb.DuckDBPyConnection
    temp_dir: Path

    def close(self) -> None:
        self.con.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def __enter__(self) -> "Source":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def new_engine(allowed_file: Path | None, memory_limit: str | None = None) -> tuple[duckdb.DuckDBPyConnection, Path]:
    temp_dir = Path(tempfile.mkdtemp(prefix="safe-analytics-"))
    try:
        con = duckdb.connect(
            ":memory:",
            config={
                "memory_limit": memory_limit or default_memory_limit(),
                "temp_directory": str(temp_dir),
                "autoinstall_known_extensions": "false",
                "autoload_known_extensions": "false",
            },
        )
        con.execute("SET temp_file_encryption=true")
        # A ordem importa: o motor recusa mudar as listas depois do bloqueio.
        if allowed_file is not None:
            con.execute(f"SET allowed_paths=[{_sql_str(str(allowed_file))}]")
        con.execute(f"SET allowed_directories=[{_sql_str(str(temp_dir))}]")
        con.execute("SET enable_external_access=false")
        return con, temp_dir
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def open_source(path: str | Path, sheet: str | None = None, memory_limit: str | None = None, all_text: bool = False) -> Source:
    """Com all_text, o CSV entra como texto para a higienizacao decidir os tipos.

    A deteccao automatica leria "1.234" (mil duzentos e trinta e quatro) como 1,234.
    """
    file_path = Path(path).resolve(strict=True)
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Formato nao suportado: {suffix or '(sem extensao)'}")

    con, temp_dir = new_engine(file_path, memory_limit)
    try:
        quoted = _sql_str(str(file_path))
        if suffix in {".xlsx", ".xlsm"}:
            con.register("_excel", _excel_to_arrow(file_path, sheet))
            con.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT * FROM _excel")
            con.unregister("_excel")
        elif suffix == ".parquet":
            con.execute(f"CREATE VIEW {VIEW_NAME} AS SELECT * FROM read_parquet({quoted})")
        elif suffix in {".json", ".jsonl", ".ndjson"}:
            con.execute(f"CREATE VIEW {VIEW_NAME} AS SELECT * FROM read_json_auto({quoted})")
        else:
            encoding = detect_encoding(file_path)
            con.execute(
                f"CREATE VIEW {VIEW_NAME} AS SELECT * FROM read_csv({quoted}, "
                f"auto_detect=true, sample_size=-1, all_varchar={str(all_text).lower()}, encoding={_sql_str(encoding)})"
            )
        con.execute("SET lock_configuration=true")
        return Source(file_path, file_sha256(file_path), con, temp_dir)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
