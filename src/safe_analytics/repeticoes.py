"""Paineis que repetem outro: mesma consulta, mesmo resultado ou os mesmos numeros em outra escala.

Ajuda o analista a limpar o painel antes da apresentacao. So aponta: quem decide remover e o analista.
"""

from __future__ import annotations

import re

# Pares gerados pelas regras que contam a mesma historia. O primeiro repete o segundo.
KNOWN = {
    "n_pareto": ("n_abc", "mostra a mesma concentração do faturamento que a curva ABC, em outro formato"),
}
MIN_ROWS = 3
TOLERANCE = 0.005


def _sql_key(sql: str) -> str:
    return re.sub(r"\s+", " ", str(sql or "")).strip().lower()


def _numeric_columns(result: dict) -> list[list[float]]:
    rows = result.get("linhas") or []
    columns = []
    for index in range(1, len(result.get("colunas") or [])):
        values = [row[index] for row in rows]
        if values and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
            columns.append([float(v) for v in values])
    return columns


def _proportional(a: list[float], b: list[float]) -> bool:
    """Mesmos numeros em outra escala, como a soma e o percentual da soma."""
    if len(a) != len(b) or not any(b):
        return False
    ratios = [x / y for x, y in zip(a, b) if y]
    if len(ratios) < len(a) or not ratios[0]:
        return False
    return all(abs(r / ratios[0] - 1) <= TOLERANCE for r in ratios)


def _same_numbers(left: dict, right: dict) -> bool:
    rows_left, rows_right = left.get("linhas") or [], right.get("linhas") or []
    if len(rows_left) < MIN_ROWS or len(rows_left) != len(rows_right):
        return False
    by_label = {str(row[0]): index for index, row in enumerate(rows_right)}
    if set(by_label) != {str(row[0]) for row in rows_left} or len(by_label) != len(rows_right):
        return False
    order = [by_label[str(row[0])] for row in rows_left]
    right = {**right, "linhas": [rows_right[index] for index in order]}
    # So a medida principal (a primeira numerica): contagens auxiliares iguais, como "lugares", nao fazem dois paineis repetidos.
    first_left, first_right = _numeric_columns(left)[:1], _numeric_columns(right)[:1]
    return bool(first_left and first_right) and _proportional(first_left[0], first_right[0])


def find_repeats(panels: list[dict], results: dict) -> dict[str, dict]:
    """Para cada painel que repete um anterior: qual e o motivo. O primeiro da lista e o que fica."""
    found: dict[str, dict] = {}
    present = {panel["id"]: panel for panel in panels}
    for panel_id, (other, reason) in KNOWN.items():
        if panel_id in present and other in present:
            found[panel_id] = {"repete": other, "titulo": present[other]["titulo"], "motivo": reason}
    seen: list[dict] = []
    for panel in panels:
        if panel["tipo"] == "indicador" or panel["id"] in found:
            continue
        result = results.get(panel["id"]) or {}
        if result.get("erro"):
            continue
        for earlier in seen:
            before = results.get(earlier["id"]) or {}
            if _sql_key(panel["sql"]) == _sql_key(earlier["sql"]):
                reason = "usa a mesma consulta"
            elif result.get("linhas") and result.get("sha256") == before.get("sha256"):
                reason = "tem exatamente o mesmo resultado"
            elif panel["titulo"].strip().lower() == earlier["titulo"].strip().lower():
                reason = "tem o mesmo título"
            elif _same_numbers(result, before):
                reason = "mostra os mesmos números em outra escala"
            else:
                continue
            found[panel["id"]] = {"repete": earlier["id"], "titulo": earlier["titulo"], "motivo": reason}
            break
        else:
            seen.append(panel)
    return found


def group_sections(panels: list[dict]) -> list[dict]:
    """Junta os paineis da mesma secao, na ordem em que cada secao aparece primeiro.

    Indicadores ficam no topo e nao entram em secoes. Sem secoes, a ordem nao muda.
    """
    if not any(panel.get("secao") for panel in panels):
        return panels
    groups: dict[str, list[dict]] = {}
    for panel in panels:
        # Indicadores tem grupo proprio: paineis sem secao ficam onde aparecem, e nao no topo.
        key = "__indicadores__" if panel["tipo"] == "indicador" else (panel.get("secao") or "").strip()
        groups.setdefault(key, []).append(panel)
    return [panel for group in groups.values() for panel in group]
