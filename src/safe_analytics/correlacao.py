"""Correlacao de Spearman calculada em SQL, para o auditor ler e reexecutar a consulta.

Spearman mede se duas medidas sobem e descem juntas, sem exigir uma reta. Empates, comuns
em notas de 1 a 5, recebem a posicao media, como no calculo estatistico usual.
"""

from __future__ import annotations

from .connectors import VIEW_NAME

MAX_MEASURES = 8
MAX_ROWS = 200_000
MIN_PAIRS = 30
SHOWN = 12


def _lit(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def strength(rho: float) -> str:
    size = abs(rho)
    return "forte" if size >= 0.5 else "moderada" if size >= 0.3 else "fraca" if size >= 0.1 else "muito fraca"


def _strength_sql(column: str) -> str:
    return (f"CASE WHEN abs({column}) >= 0.5 THEN 'forte' WHEN abs({column}) >= 0.3 THEN 'moderada' "
            f"WHEN abs({column}) >= 0.1 THEN 'fraca' ELSE 'muito fraca' END")


def _rank(column: str) -> str:
    """Posicao media nos empates: rank minimo mais metade do tamanho do empate."""
    return f"rank() OVER (ORDER BY {column}) + (count(*) OVER (PARTITION BY {column}) - 1) / 2.0"


def _base(measures: list[tuple[str, str]], where: str, rows: int | None) -> str:
    columns = ", ".join(f"({expr})::DOUBLE AS m{index}" for index, (expr, _label) in enumerate(measures))
    base = f"SELECT {columns} FROM {VIEW_NAME} WHERE {where}"
    if rows and rows > MAX_ROWS:
        # Amostra fixa pelo conteudo da linha: a mesma base da sempre o mesmo resultado, em qualquer
        # ordem de leitura, e o filtro dispensa ordenar a base inteira.
        keep = max(1, int(1_000_000 * MAX_ROWS / rows))
        values = ", ".join(f"m{index}" for index in range(len(measures)))
        base = f"SELECT * FROM ({base}) WHERE hash({values}) % 1000000 < {keep}"
    return base


def _pair(left: int, right: int, label: str) -> str:
    a, b = f"m{left}", f"m{right}"
    return (f"SELECT {_lit(label)} AS par, corr(r1, r2) AS rho, count(*) AS registros FROM "
            f"(SELECT {_rank(a)} AS r1, {_rank(b)} AS r2 FROM b WHERE isfinite({a}) AND isfinite({b}))")


def _finish(parts: list[str], base: str) -> str:
    return (f"WITH b AS ({base}), p AS ({' UNION ALL '.join(parts)}) "
            f"SELECT par, round(rho, 2) AS correlacao, {_strength_sql('rho')} AS forca, registros FROM p "
            f"WHERE isfinite(rho) AND registros >= {MIN_PAIRS} ORDER BY round(abs(rho), 6) DESC, par LIMIT {SHOWN}")  # empates exatos: a ultima casa varia com o paralelismo


def matrix_sql(measures: list[tuple[str, str]], where: str = "TRUE", rows: int | None = None) -> str | None:
    """Todos os pares entre as medidas, do mais forte para o mais fraco."""
    measures = measures[:MAX_MEASURES]
    if len(measures) < 2:
        return None
    parts = [_pair(i, j, f"{measures[i][1]} × {measures[j][1]}") for i in range(len(measures)) for j in range(i + 1, len(measures))]
    return _finish(parts, _base(measures, where, rows))


def target_sql(target: tuple[str, str], measures: list[tuple[str, str]], where: str = "TRUE", rows: int | None = None) -> str | None:
    """Cada medida contra um alvo, como a nota: mostra o que acompanha o resultado."""
    measures = measures[:MAX_MEASURES - 1]
    if not measures:
        return None
    every = [target, *measures]
    parts = [_pair(0, index, label) for index, (_expr, label) in enumerate(every) if index]
    return _finish(parts, _base(every, where, rows))
