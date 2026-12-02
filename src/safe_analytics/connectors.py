"""Abre arquivos e bancos em um DuckDB isolado, somente leitura e sem rede."""

from __future__ import annotations

import codecs
import hashlib
import time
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


# Hash ja calculado nesta sessao: o dossie confere as mesmas fontes tres vezes, e um arquivo de 2 GB leva
# quase um minuto. Qualquer mudanca de tamanho ou data de alteracao calcula de novo; o valor vale 30 minutos.
_HASHES: dict[tuple, tuple[float, str]] = {}
_HASH_TTL = 30 * 60


def file_sha256(path: Path) -> str:
    stat = path.stat()
    key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
    known = _HASHES.get(key)
    if known and time.monotonic() - known[0] < _HASH_TTL:
        return known[1]
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    value = digest.hexdigest()
    if len(_HASHES) > 500:
        _HASHES.clear()
    _HASHES[key] = (time.monotonic(), value)
    return value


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


ALL_SHEETS = "*"


HEADER_SCAN = 20


def _header_row(worksheet) -> int:
    """Linha do cabecalho quando a planilha comeca com titulo ("Relatorio exportado em...").

    O cabecalho e a primeira linha com o maior numero de celulas preenchidas entre as 20 primeiras.
    So troca a primeira linha quando ela tem menos da metade das celulas do cabecalho encontrado."""
    filled = []
    for number, row in enumerate(worksheet.iter_rows(min_row=1, max_row=HEADER_SCAN, values_only=True), start=1):
        filled.append((number, sum(1 for cell in row if cell not in (None, ""))))
    if not filled:
        return 1
    most = max(count for _n, count in filled)
    first = filled[0][1]
    if most < 2 or first * 2 > most:
        return 1
    return next(number for number, count in filled if count == most)


def _read_sheet(worksheet, skip: int = 0) -> tuple[list[str], list[list]]:
    """`skip` conta linhas fisicas da planilha, como o usuario as ve no Excel. Sem `skip`, o titulo e reconhecido."""
    start = skip + 1 if skip else _header_row(worksheet)
    rows = worksheet.iter_rows(min_row=start, values_only=True)
    headers = _unique_headers(next(rows, ()))
    columns: list[list] = [[] for _ in headers]
    for row in rows:
        for index in range(len(headers)):
            columns[index].append(row[index] if index < len(row) else None)
    return headers, columns


def _excel_to_arrow(path: Path, sheet: str | None, skip: int = 0) -> pa.Table:
    """Le uma aba, ou todas as abas com as mesmas colunas, empilhadas (como um ano por aba)."""
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet == ALL_SHEETS:
            headers, columns = None, None
            for worksheet in workbook.worksheets:
                names, values = _read_sheet(worksheet, skip)
                if not names or not any(name for name in names):
                    continue
                if headers is None:
                    headers, columns = names, values
                elif [str(n).strip().lower() for n in names] != [str(n).strip().lower() for n in headers]:
                    raise ValueError(f"As abas do Excel têm colunas diferentes ({workbook.sheetnames[0]} e {worksheet.title}) e não podem ser empilhadas. Escolha uma aba.")
                else:
                    for index in range(len(headers)):
                        columns[index].extend(values[index])
            if headers is None:
                raise ValueError("O Excel não tem abas com dados.")
            # Sem coluna de origem: abas que se sobrepoem num periodo geram linhas identicas, e a
            # opcao Remover linhas totalmente duplicadas consegue retira-las.
        else:
            if sheet and sheet not in workbook.sheetnames:
                raise ValueError("Aba do Excel não encontrada.")
            headers, columns = _read_sheet(workbook[sheet] if sheet else workbook.worksheets[0], skip)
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
    # Linhas malformadas do CSV (aspas sem fechar, colunas a mais) que ficaram fora da leitura.
    linhas_defeituosas: int = 0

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
        # Sem a extensao httpfs, o modulo de cifra padrao so le. Sem isto, toda consulta que
        # passa da memoria e grava temporarios falha. O mbedtls embutido cifra os temporarios,
        # mas o DuckDB o classifica como nao recomendado (ver SECURITY.md).
        con.execute("SET force_mbedtls_unsafe='true'")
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


# Resultado da conferencia de cada CSV por caminho, tamanho e data, para nao reler a cada abertura.
_CSV_CHECKED: dict[tuple, int] = {}


def _physical_lines(files: list[Path]) -> int:
    total = 0
    for item in files:
        with item.open("rb") as handle:
            last = b""
            for chunk in iter(lambda: handle.read(1 << 24), b""):
                total += chunk.count(b"\n")
                last = chunk
            total += bool(last) and not last.endswith(b"\n")
    return total


def _tolerate_bad_lines(con, name: str, files: list[Path], view_sql: str, skip_lines: int) -> int:
    """Le o CSV inteiro uma vez. Se uma linha estiver malformada, pula so essa linha e conta quantas ficaram fora.

    A leitura tolerante precisa ser sequencial: em paralelo, o motor perde linhas boas depois do erro.
    """
    key = tuple((str(item), item.stat().st_size, item.stat().st_mtime_ns) for item in files)
    if key in _CSV_CHECKED and not _CSV_CHECKED[key]:
        return 0
    if key not in _CSV_CHECKED:
        try:
            con.execute(f"SELECT count(*) FROM {name}").fetchone()
            _CSV_CHECKED[key] = 0
            return 0
        except duckdb.InvalidInputException as error:
            # A mensagem do motor cita o conteudo da linha: nunca e repassada.
            if "CSV Error" not in str(error):
                raise ValueError("O arquivo não pôde ser lido como CSV.") from None
    con.execute(f"DROP VIEW {name}")
    # A visao termina no parentese que fecha read_csv.
    con.execute(view_sql[:-1] + ", ignore_errors=true, parallel=false)")
    if key not in _CSV_CHECKED:
        read = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        _CSV_CHECKED[key] = max(1, _physical_lines(files) - len(files) * (1 + int(skip_lines)) - read)
    return _CSV_CHECKED[key]


def create_relation(con, name: str, files: list[Path], sheet: str | None, all_text: bool, skip_lines: int) -> int:
    """Expoe um arquivo, ou varias partes do mesmo formato, como uma tabela do motor.

    Devolve quantas linhas malformadas do CSV ficaram fora da leitura.
    """
    suffix = files[0].suffix.lower()
    quoted = "[" + ", ".join(_sql_str(str(item)) for item in files) + "]"
    merge = ", union_by_name=true" if len(files) > 1 else ""
    if len(files) > 1 and suffix not in {".xlsx", ".xlsm"}:
        require_same_structure([_file_columns(con, item, skip_lines) for item in files])
    if suffix in {".xlsx", ".xlsm"}:
        sheets = [_excel_to_arrow(item, sheet, int(skip_lines or 0)) for item in files]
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
        # Como texto, a amostra so define separador e aspas. Ler o arquivo inteiro para isso
        # repetia uma varredura completa a cada consulta na visao.
        sample = 20480 if all_text else -1
        view_sql = (f"CREATE VIEW {name} AS SELECT * FROM read_csv({quoted}, auto_detect=true, sample_size={sample}, "
                    f"all_varchar={str(all_text).lower()}, encoding={_sql_str(encodings.pop())}{skip}{merge})")
        con.execute(view_sql)
        return _tolerate_bad_lines(con, name, files, view_sql, skip_lines)
    return 0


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
        bad_lines = create_relation(con, VIEW_NAME, files, sheet, all_text, skip_lines)
        con.execute("SET lock_configuration=true")
        fingerprint = file_sha256(file_path) if file_path.is_file() else _folder_fingerprint(file_path, files)
        return Source(file_path, fingerprint, con, temp_dir, bad_lines)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
