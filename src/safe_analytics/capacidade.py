"""Aviso de tamanho antes de abrir uma base grande: tempo e memoria esperados neste computador.

Os coeficientes vem do teste de carga (scripts/teste_desempenho.py --carga 5,20,50), num computador
de 4 nucleos e 8 GB de RAM com pouca memoria livre: o caso dificil de um notebook de empresa.
O aviso e uma estimativa, e diz isso. So contagens: nenhum valor da base entra aqui.
"""

from __future__ import annotations

import psutil

from . import formato

# Medido em 0.20.0 (vendas com 8 colunas, 0,6 GB livres): 5 milhoes de linhas em 137 s (27,4 s por milhao),
# 1,07 GB de pico (219 MB por milhao), pergunta em 8 s; 20 milhoes em 740 s (37 s por milhao, usando o disco),
# pergunta em 86 s. Com o disco, a memoria fica no limite do motor e o tempo sobe cerca de 35%.
# 50 milhoes (10,7 GB necessarios para 1,45 GB do motor, 7 vezes o limite) nao terminaram em 3,5 horas:
# o Windows passa a trocar memoria com o disco o tempo todo. Acima de 6 vezes, o aviso diz isso.
SECONDS_PER_MILLION = 27.5
QUESTION_SECONDS_PER_MILLION = 1.7
MB_PER_MILLION = 220.0
SPILL_SLOWDOWN = 1.35
QUESTION_SPILL_SLOWDOWN = 2.5
UNFEASIBLE_RATIO = 6.0
REFERENCE_COLUMNS = 8
# Acima disto (milhoes de linhas x colunas / 8), a base e tratada como grande mesmo com memoria sobrando.
LARGE_ROWS = 5_000_000
# O motor usa ate metade da memoria livre (connectors.default_memory_limit) e grava o resto no disco.
ENGINE_SHARE = 0.5


def estimate(rows: int, columns: int, text_file: bool = True) -> dict:
    """Tempo e memoria estimados para a primeira analise (protecao, limpeza, perfil e paineis)."""
    width = max(columns, 1) / REFERENCE_COLUMNS
    millions = rows / 1_000_000
    memory_gb = millions * MB_PER_MILLION * width / 1024
    available_gb = psutil.virtual_memory().available / 1024 ** 3
    engine_gb = max(1.0, available_gb * ENGINE_SHARE)
    spills = memory_gb > engine_gb
    # Um pouco acima do limite o motor ainda folga; o atraso aparece quando a base passa de 1,5 vez o limite.
    heavy = memory_gb > engine_gb * 1.5
    seconds = millions * SECONDS_PER_MILLION * width * (SPILL_SLOWDOWN if heavy else 1.0)
    question = millions * QUESTION_SECONDS_PER_MILLION * width * (QUESTION_SPILL_SLOWDOWN if heavy else 1.0)
    return {"linhas": rows, "colunas": columns, "memoria_gb": round(memory_gb, 1), "livre_gb": round(available_gb, 1),
            "minutos": round(seconds / 60, 1), "pergunta_segundos": round(question), "usa_disco": spills,
            # Parquet e banco nao passam pela leitura de texto: a base de 42 milhoes de linhas do funil
            # (Parquet, 9 colunas) abriu em cerca de 15 min no mesmo computador. Nelas o aviso fica no tempo.
            "inviavel": text_file and memory_gb > engine_gb * UNFEASIBLE_RATIO}


def notice(rows: int, columns: int, text_file: bool = True) -> dict | None:
    """Aviso para a tela de previa, ou None para bases que abrem rapido. text_file: CSV, texto ou Excel."""
    found = estimate(rows, columns, text_file)
    if rows < LARGE_ROWS and not found["usa_disco"] and found["minutos"] < 2:
        return None
    minutes = found["minutos"]
    if minutes < 2:
        duration = "menos de 2 minutos"
    elif minutes < 90:
        duration = f"cerca de {round(minutes)} minutos"
    else:
        duration = f"cerca de {_br(minutes / 60)} horas"
    if found["inviavel"]:
        text = (f"{_br(rows / 1_000_000)} milhões de linhas e {columns} colunas. Ela precisa de cerca de {_br(found['memoria_gb'])} GB de memória e há "
                f"{_br(found['livre_gb'])} GB livres: neste computador, a primeira análise pode levar várias horas ou não terminar. "
                "Filtre antes de abrir (um período menor, uma pasta com menos arquivos ou só as colunas necessárias) ou use um computador com mais memória.")
        return {"severidade": "critico", "texto": text, **found}
    text = (f"{_br(rows / 1_000_000)} milhões de linhas e {columns} colunas."
            f" A primeira análise deve levar {duration} neste computador; depois, cada pergunta leva {_seconds(found['pergunta_segundos'])}.")
    level = "atencao"
    if found["usa_disco"]:
        text += (f" Ela precisa de cerca de {_br(found['memoria_gb'])} GB de memória e há {_br(found['livre_gb'])} GB livres: o programa vai usar o disco, "
                 "o que deixa tudo mais lento. Feche outros programas ou filtre o período (uma pasta com menos arquivos, ou só as colunas necessárias).")
        level = "critico" if found["memoria_gb"] > 4 * max(found["livre_gb"], 0.5) else "atencao"
    return {"severidade": level, "texto": text, **found}


def _seconds(value: int) -> str:
    return "poucos segundos" if value < 10 else f"cerca de {value} segundos" if value < 120 else f"cerca de {round(value / 60)} minutos"


def _br(value: float) -> str:
    """Numero com uma casa decimal, na convencao do idioma."""
    return formato.numero(value, 1, milhar=False)
