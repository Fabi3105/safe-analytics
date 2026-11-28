"""Nomes legiveis para os valores das categorias, como beleza_saude virar Beleza e saude.

So muda a exibicao: consultas, hashes e a base continuam com os valores originais.
"""

from __future__ import annotations

import re

MAX_VALUES = 300
MAX_LABEL = 80


def suggestion(value: str) -> str:
    """Sugestao automatica para codigos como cama_mesa_banho. Nomes ja legiveis ficam como estao."""
    text = str(value)
    if "_" not in text and not (text.islower() and len(text) > 3):
        return text
    words = [word for word in re.split(r"[_\s]+", text) if word]
    if not words:
        return text
    joined = " ".join(words)
    return joined[0].upper() + joined[1:]


def merged(maps: dict[str, dict[str, str]]) -> dict[str, str]:
    """Um mapa unico para os graficos, que nao sabem de qual coluna veio cada valor."""
    out: dict[str, str] = {}
    for column_map in (maps or {}).values():
        out.update(column_map)
    return out


def for_panel(maps: dict[str, dict[str, str]], sql: str) -> dict[str, str]:
    """Nomes so das colunas que a consulta do painel usa: um codigo 1 de outra coluna nao e trocado."""
    out: dict[str, str] = {}
    for column, column_map in (maps or {}).items():
        if '"' + column.replace('"', '""') + '"' in str(sql or ""):
            out.update(column_map)
    return out


def _key(cell) -> str | None:
    if isinstance(cell, str):
        return cell
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        return None
    # Codigos numericos, como tipo de ensino 1 e 2, chegam como numero no resultado.
    return str(int(cell)) if float(cell).is_integer() else str(cell)


def apply_result(result: dict, names: dict[str, str]) -> dict:
    """Troca os valores da tabela de resultado. Texto em qualquer coluna; numero so na primeira, a do grupo."""
    if not names or not result or result.get("erro") or not result.get("linhas"):
        return result
    rows = []
    for row in result["linhas"]:
        out = []
        for index, cell in enumerate(row):
            key = _key(cell) if isinstance(cell, str) or index == 0 else None
            out.append(names.get(key, cell) if key is not None else cell)
        rows.append(out)
    return {**result, "linhas": rows}


def apply_text(text, names: dict[str, str]):
    """Troca o valor inteiro dentro de frases, sem mexer em pedacos de outras palavras."""
    if not isinstance(text, str) or not names:
        return text
    keys = sorted((key for key in names if key), key=len, reverse=True)
    if not keys:
        return text
    pattern = re.compile(r"(?<![\w])(" + "|".join(re.escape(key) for key in keys) + r")(?![\w])")
    return pattern.sub(lambda match: names[match.group(1)], text)


def clean(maps: dict, column: str, labels: dict, allowed: set[str]) -> dict:
    """Valida o pedido do analista. Nome vazio ou igual ao valor volta ao original."""
    if column not in allowed:
        raise ValueError("Coluna inválida.")
    if len(labels or {}) > MAX_VALUES:
        raise ValueError("Valores demais.")
    kept = {}
    for value, label in (labels or {}).items():
        text = str(label or "").strip()[:MAX_LABEL]
        if text and text != str(value):
            kept[str(value)] = text
    out = {key: value for key, value in (maps or {}).items() if key != column}
    if kept:
        out[column] = kept
    return out
