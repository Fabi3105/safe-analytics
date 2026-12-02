"""Protecao de grupos pequenos nas entregas, como fazem IBGE e DataSUS.

Um grupo com 1 a 3 registros pode identificar alguem ("salario medio dos diretores da filial X"). Na
execucao de cada painel agrupado, o tamanho de cada grupo (count(*)) e calculado junto, sem mudar o
resultado nem o hash. Na entrega (PDF, Word, resumo e painel HTML), as linhas de grupos menores que o
minimo escolhido pelo analista tem os numeros ocultados. A tela do analista continua completa.
"""

from __future__ import annotations

import copy

import sqlglot
from sqlglot import exp

SIZE_COLUMN = "__registros_do_grupo__"
OPTIONS = (0, 3, 5, 10, 20)
HIDDEN = None


def with_group_size(sql: str) -> str | None:
    """A mesma consulta com count(*) por grupo no fim. So para SELECT simples com GROUP BY."""
    try:
        tree = sqlglot.parse_one(sql, dialect="duckdb")
    except Exception:
        return None
    if not isinstance(tree, exp.Select) or not tree.args.get("group") or tree.args.get("distinct"):
        return None
    if any(isinstance(node, exp.Window) for node in tree.find_all(exp.Window)) or tree.find(exp.Union):
        return None
    tree = tree.copy()
    tree.select(exp.alias_(exp.Count(this=exp.Star()), SIZE_COLUMN, quoted=True), copy=False)
    return tree.sql(dialect="duckdb")


def split_sizes(columns: list[str], rows: list) -> tuple[list[str], list, list[int] | None]:
    if not columns or columns[-1] != SIZE_COLUMN:
        return columns, rows, None
    return columns[:-1], [list(row[:-1]) for row in rows], [row[-1] for row in rows]


def suppress(result: dict, minimum: int) -> tuple[dict, int]:
    """Copia do resultado com os numeros dos grupos pequenos ocultados. Rotulos (1a coluna) ficam."""
    sizes = result.get("tamanhos")
    if not minimum or not sizes or result.get("erro"):
        return result, 0
    out = copy.deepcopy(result)
    hidden = 0
    for row, size in zip(out["linhas"], sizes):
        if size is not None and 0 < size < minimum:
            hidden += 1
            for index in range(1, len(row)):
                if isinstance(row[index], (int, float)) and not isinstance(row[index], bool):
                    row[index] = HIDDEN
    out["suprimidas"] = hidden
    return out, hidden


def protect_view(view: dict, minimum: int) -> dict:
    """Aplica a protecao a todos os paineis de uma copia de exibicao e anota o que foi ocultado."""
    if not minimum:
        return view
    results = (view.get("resultado") or {}).get("paineis") or {}
    total = 0
    protected = {}
    for panel_id, result in results.items():
        protected[panel_id], hidden = suppress(result, minimum)
        total += hidden
    view = {**view, "resultado": {**view["resultado"], "paineis": protected}}
    note = (f"Proteção de grupos pequenos: números de grupos com menos de {minimum} registros foram ocultados "
            f"({total} {'linha' if total == 1 else 'linhas'} em todos os painéis).")
    view["sigilo"] = {"minimo": minimum, "ocultadas": total, "nota": note}
    if view.get("negocio"):
        # Vai para os limites da leitura, que aparecem no relatorio, no resumo e no painel exportado.
        view["negocio"] = {**view["negocio"], "limites": [*(view["negocio"].get("limites") or []), note]}
    return view
