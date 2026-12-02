"""Dicionario de dados: descricoes das colunas lidas do dicionario oficial que acompanha a base.

Dicionarios publicos (INEP, MTE, TSE, DataSUS) tem formatos variados: abas, cabecalhos em varias linhas,
celulas mescladas. Por isso nao ha um layout fixo: em qualquer aba e linha, a celula cujo texto e o nome
de uma coluna da analise e a chave, e o primeiro texto descritivo a direita e a descricao. So nomes e
descricoes de colunas sao lidos; o dicionario nao tem dados de pessoas.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from .cleaning import snake_case

MAX_ROWS = 50000
MAX_LABEL = 80
SUFFIXES = ("_por_mil", "_media", "_pct_sim")


def _rows(path: Path):
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            count = 0
            for sheet in book.worksheets:
                for row in sheet.iter_rows(values_only=True):
                    count += 1
                    if count > MAX_ROWS:
                        return
                    yield ["" if cell is None else str(cell) for cell in row]
        finally:
            book.close()
    elif suffix in {".csv", ".txt", ".tsv"}:
        raw = path.read_bytes()[:20_000_000]
        for encoding in ("utf-8-sig", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        dialect = csv.Sniffer().sniff(text[:5000], delimiters=";,\t|") if text.strip() else csv.excel
        for number, row in enumerate(csv.reader(text.splitlines(), dialect)):
            if number >= MAX_ROWS:
                return
            yield row
    else:
        raise ValueError("Use um dicionário em Excel (.xlsx) ou texto (.csv).")


def _description(cells: list[str], start: int, known: set[str]) -> str | None:
    for cell in cells[start + 1:]:
        text = re.sub(r"\s+", " ", str(cell)).strip()
        # Descricao tem letras e espacos; outro nome de coluna, numero ou tipo (Num, Char) nao serve.
        if len(text) >= 4 and " " in text and re.search(r"[A-Za-zÀ-ÿ]{3,}", text) and snake_case(text) not in known:
            return text[:MAX_LABEL]
    return None


def read_dictionary(path: str | Path, columns: list[str]) -> dict[str, str]:
    """Descricao de cada coluna conhecida, pela forma snake_case do nome. A primeira ocorrencia vale."""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError("Arquivo do dicionário não encontrado.")
    known = {snake_case(column) for column in columns if column}
    found: dict[str, str] = {}
    for cells in _rows(file):
        for index, cell in enumerate(cells):
            key = snake_case(str(cell).strip()) if cell and len(str(cell)) <= 64 else ""
            if key in known and key not in found:
                text = _description(cells, index, known)
                if text:
                    found[key] = text
                break
    return found


def source_columns(columns: list[str], sources: list[str]) -> dict[str, str]:
    """Nome de cada coluna sem a fonte e sem o sufixo de calculo: enem_nu_nota_mt_media -> nu_nota_mt."""
    out = {}
    for column in columns:
        rest = column
        for source in sorted(sources, key=len, reverse=True):
            if column.startswith(f"{source}_"):
                rest = column[len(source) + 1:]
                break
        rest = re.sub(r"_pct_(?!sim$).*$", "", rest)
        for suffix in SUFFIXES:
            if rest.endswith(suffix):
                rest = rest[: -len(suffix)]
        out[column] = rest
    return out


def apply(labels: dict[str, str], dictionary: dict[str, str], sources: list[str]) -> dict[str, str]:
    """Troca o nome tecnico pela descricao, mantendo o calculo e a fonte: Media de Nota da prova de Matematica (enem)."""
    if not dictionary:
        return labels
    out = dict(labels)
    base = source_columns(list(labels), sources)
    for column, core in base.items():
        text = dictionary.get(core) or dictionary.get(snake_case(column))
        if not text:
            continue
        source = next((s for s in sorted(sources, key=len, reverse=True) if column.startswith(f"{s}_")), None) if core != column else None
        # "Média de nota da prova", mas siglas como "UF" ou "IBGE" continuam em maiusculas.
        inner = text[0].lower() + text[1:] if len(text) > 1 and text[1].islower() else text
        rest = column[len(source) + 1:] if source else column
        if "_pct_" in rest and not rest.endswith("_pct_sim"):
            category = rest.split("_pct_", 1)[1].removesuffix("_por_mil").replace("_", " ")
            label = f"% de {inner}: {category}"
        elif rest.endswith("_pct_sim"):
            label = f"% com {inner}"
        elif rest.endswith("_media"):
            label = f"Média de {inner}"
        else:
            label = text
        if rest.endswith("_por_mil"):
            tail = re.search(r" por mil[^()]*", labels.get(column, ""))
            label += tail.group(0).rstrip() if tail else " por mil"
        out[column] = f"{label} ({source})" if source else label
    return out
