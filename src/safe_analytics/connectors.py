"""Abre arquivos e bancos em um DuckDB isolado, somente leitura e sem rede."""

from __future__ import annotations

import codecs
import hashlib
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import duckdb
import psutil
import pyarrow as pa
from openpyxl import load_workbook

VIEW_NAME = "dados"
FAMILY = {
    ".csv": "texto", ".tsv": "texto", ".txt": "texto", ".parquet": "parquet", ".json": "json",
    ".jsonl": "json", ".ndjson": "json", ".xlsx": "excel", ".xlsm": "excel",
}
SUPPORTED = set(FAMILY)
MAX_SELECTED = 1000
MIN_SHARED_COLUMNS = 0.5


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
        if sheet and sheet not in workbook.sheetnames:
            raise ValueError("Aba do Excel não encontrada.")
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


def _resolve_files(path: Path, pattern: str | None) -> list[Path]:
    """Um arquivo, ou todos os arquivos de uma pasta que seguem o mesmo formato."""
    if path.is_file():
        return [path]
    if pattern and (".." in pattern or Path(pattern).is_absolute()):
        raise ValueError("Padrão de nome inválido.")
    files = sorted(p for p in path.rglob(pattern or "*") if p.is_file() and p.suffix.lower() in SUPPORTED)
    if not files:
        raise ValueError("Nenhum arquivo compatível na pasta.")
    if len({FAMILY[p.suffix.lower()] for p in files}) > 1:
        raise ValueError("A pasta mistura formatos. Informe um padrão de nome.")
    return files


def resolve_selection(selection: str | Path | list, pattern: str | None = None) -> tuple[Path, list[Path]]:
    """Aceita um arquivo, uma pasta ou uma lista de arquivos escolhidos um a um."""
    if not isinstance(selection, (list, tuple)):
        path = Path(selection).resolve(strict=True)
        return path, _resolve_files(path, pattern)
    files = list(dict.fromkeys(Path(item).resolve(strict=True) for item in selection))
    if not files or len(files) > MAX_SELECTED:
        raise ValueError(f"Selecione de 1 a {MAX_SELECTED} arquivos.")
    if any(not item.is_file() or item.suffix.lower() not in SUPPORTED for item in files):
        raise ValueError("A seleção tem um arquivo em formato não suportado.")
    if len({FAMILY[item.suffix.lower()] for item in files}) > 1:
        raise ValueError("Selecione arquivos do mesmo formato. Para formatos diferentes, use Cruzar arquivos.")
    try:
        root = Path(os.path.commonpath(files))
    except ValueError:  # arquivos em unidades diferentes
        root = files[0].parent
    return root, sorted(files)


def _folder_fingerprint(root: Path, files: list[Path]) -> str:
    """Identifica o conjunto sem reler dezenas de GB a cada atualizacao."""
    digest = hashlib.sha256()
    for item in files:
        stat = item.stat()
        name = item.relative_to(root).as_posix() if item.is_relative_to(root) else item.name
        digest.update(f"{name}|{stat.st_size}|{stat.st_mtime_ns}\n".encode("utf-8"))
    return digest.hexdigest()


def new_engine(allowed_file: Path | list[Path] | None, memory_limit: str | None = None) -> tuple[duckdb.DuckDBPyConnection, Path]:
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
            allowed = allowed_file if isinstance(allowed_file, list) else [allowed_file]
            con.execute(f"SET allowed_paths=[{', '.join(_sql_str(str(item)) for item in allowed)}]")
        con.execute(f"SET allowed_directories=[{_sql_str(str(temp_dir))}]")
        con.execute("SET enable_external_access=false")
        return con, temp_dir
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def _file_columns(con, item: Path, skip_lines: int) -> list[str]:
    """Le so o cabecalho de uma parte, sem trazer valores."""
    suffix, path = item.suffix.lower(), _sql_str(str(item))
    if suffix == ".parquet":
        reader = f"read_parquet({path})"
    elif suffix in {".json", ".jsonl", ".ndjson"}:
        reader = f"read_json_auto({path})"
    else:
        skip = f", skip={int(skip_lines)}" if skip_lines else ""
        reader = f"read_csv({path}, auto_detect=true, sample_size=100, all_varchar=true, encoding={_sql_str(detect_encoding(item))}{skip})"
    return [row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {reader}").fetchall()]


def require_same_structure(column_sets: list[list[str]]) -> None:
    """Empilhar so faz sentido para partes da mesma tabela, como um arquivo por mes."""
    first = {str(item).strip().lower() for item in column_sets[0]}
    for columns in column_sets[1:]:
        current = {str(item).strip().lower() for item in columns}
        # Mede sobre o menor arquivo: uma coluna nova ao longo do tempo nao muda a natureza da tabela.
        if len(first & current) / max(1, min(len(first), len(current))) < MIN_SHARED_COLUMNS:
            raise ValueError(
                "Os arquivos selecionados têm estruturas diferentes e não podem ser empilhados. "
                "Em Cruzar arquivos, marque os arquivos e use Detectar relações."
            )


def create_relation(con, name: str, files: list[Path], sheet: str | None, all_text: bool, skip_lines: int) -> None:
    """Expoe um arquivo, ou varias partes do mesmo formato, como uma tabela do motor."""
    suffix = files[0].suffix.lower()
    quoted = "[" + ", ".join(_sql_str(str(item)) for item in files) + "]"
    merge = ", union_by_name=true" if len(files) > 1 else ""
    if len(files) > 1 and suffix not in {".xlsx", ".xlsm"}:
        require_same_structure([_file_columns(con, item, skip_lines) for item in files])
    if suffix in {".xlsx", ".xlsm"}:
        sheets = [_excel_to_arrow(item, sheet) for item in files]
        if len(sheets) > 1:
            require_same_structure([table.column_names for table in sheets])
        for index, table in enumerate(sheets):
            con.register(f"_excel{index}", table)
        union = " UNION ALL BY NAME ".join(f"SELECT * FROM _excel{index}" for index in range(len(files)))
        con.execute(f"CREATE TABLE {name} AS {union}")
        for index in range(len(files)):
            con.unregister(f"_excel{index}")
    elif suffix == ".parquet":
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet({quoted}{merge})")
    elif suffix in {".json", ".jsonl", ".ndjson"}:
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_json_auto({quoted}{merge})")
    else:
        encodings = {detect_encoding(item) for item in files}
        if len(encodings) > 1:
            raise ValueError("Os arquivos da pasta usam codificações diferentes.")
        skip = f", skip={int(skip_lines)}" if skip_lines else ""
        con.execute(
            f"CREATE VIEW {name} AS SELECT * FROM read_csv({quoted}, auto_detect=true, sample_size=-1, "
            f"all_varchar={str(all_text).lower()}, encoding={_sql_str(encodings.pop())}{skip}{merge})"
        )


def open_source(
    path: str | Path | list, sheet: str | None = None, memory_limit: str | None = None, all_text: bool = False,
    pattern: str | None = None, skip_lines: int = 0,
) -> Source:
    """Abre um arquivo ou uma pasta com varias partes do mesmo formato.

    Com all_text, o CSV entra como texto para a higienizacao decidir os tipos.
    A deteccao automatica leria "1.234" (mil duzentos e trinta e quatro) como 1,234.
    """
    if not 0 <= int(skip_lines) <= 1000:
        raise ValueError("Linhas a ignorar devem ficar entre 0 e 1000.")
    file_path, files = resolve_selection(path, pattern)
    suffix = files[0].suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Formato nao suportado: {suffix or '(sem extensao)'}")

    con, temp_dir = new_engine(files, memory_limit)
    try:
        create_relation(con, VIEW_NAME, files, sheet, all_text, skip_lines)
        con.execute("SET lock_configuration=true")
        fingerprint = file_sha256(file_path) if file_path.is_file() else _folder_fingerprint(file_path, files)
        return Source(file_path, fingerprint, con, temp_dir)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
