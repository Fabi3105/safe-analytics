"""Curva ABC e segmentacao RFM de clientes, em SQL que o auditor pode ler e reexecutar."""

from __future__ import annotations

from .connectors import VIEW_NAME

ABC_CAPTION = "Classe A: itens que somam os primeiros 80% do faturamento. B: os 15% seguintes. C: os 5% finais."
PARETO_CAPTION = "Cada ponto mostra quanto do faturamento vem dos itens que mais vendem. Ex.: 20 no eixo e 80 na linha = 20% dos itens fazem 80% do faturamento."
RFM_CAPTION = ("Recente: o terço dos clientes que comprou por último. Alto valor: o terço que mais gastou. "
               "Fiel: duas compras ou mais. Recência em dias até o fim do período.")
SEGMENTS = ("1. Fiéis ativos", "2. Fiéis sumidos", "3. Novos de alto valor", "4. Novos", "5. Alto valor sem retorno", "6. Ocasionais sem retorno")


def _ranked(entity: str, value: str, where: str) -> str:
    """Itens do maior para o menor faturamento, com o acumulado. O codigo desempata, para o resultado ser estavel."""
    return (f"g AS (SELECT {entity}::VARCHAR AS k, sum({value})::DOUBLE AS v FROM {VIEW_NAME} WHERE {where} AND {entity} IS NOT NULL "
            f"GROUP BY 1 HAVING sum({value}) > 0), "
            "r AS (SELECT k, v, row_number() OVER (ORDER BY v DESC, k) AS pos, count(*) OVER () AS n, "
            "sum(v) OVER (ORDER BY v DESC, k ROWS UNBOUNDED PRECEDING) / sum(v) OVER () AS acum, v / sum(v) OVER () AS parte FROM g)")


def abc_sql(entity: str, value: str, where: str) -> str:
    # O item que cruza os 80% ainda e A: conta o acumulado antes dele.
    return (f"WITH {_ranked(entity, value, where)}, "
            "c AS (SELECT CASE WHEN acum - parte < 0.8 THEN 'A' WHEN acum - parte < 0.95 THEN 'B' ELSE 'C' END AS classe, v FROM r) "
            "SELECT 'Classe ' || classe AS categoria, count(*) AS itens, round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS itens_pct, "
            "round(sum(v), 2) AS faturamento, round(100.0 * sum(v) / sum(sum(v)) OVER (), 1) AS percentual FROM c GROUP BY classe ORDER BY classe")


def pareto_sql(entity: str, value: str, where: str) -> str:
    return (f"WITH {_ranked(entity, value, where)} "
            "SELECT CAST(ceil(100.0 * pos / n) AS INTEGER) AS itens_pct, round(100 * max(acum), 1) AS faturamento_pct FROM r GROUP BY 1 ORDER BY 1")


def rfm_sql(client: str, order: str, when: str, value: str, where: str) -> str:
    """Recencia, frequencia e valor por cliente, em seis grupos com regra escrita no proprio SQL."""
    reference = f"(SELECT max({when})::DATE FROM {VIEW_NAME} WHERE {where})"
    cases = (f"CASE WHEN freq >= 2 AND r3 <= 2 THEN '{SEGMENTS[0]}' WHEN freq >= 2 THEN '{SEGMENTS[1]}' "
             f"WHEN r3 = 1 AND m3 = 1 THEN '{SEGMENTS[2]}' WHEN r3 = 1 THEN '{SEGMENTS[3]}' WHEN m3 = 1 THEN '{SEGMENTS[4]}' "
             f"ELSE '{SEGMENTS[5]}' END")
    return (f"WITH c AS (SELECT {client}::VARCHAR AS k, date_diff('day', max({when})::DATE, {reference}) AS rec, count(DISTINCT {order}) AS freq, "
            f"sum({value})::DOUBLE AS val FROM {VIEW_NAME} WHERE {where} AND {client} IS NOT NULL AND {when} IS NOT NULL GROUP BY 1), "
            "s AS (SELECT *, ntile(3) OVER (ORDER BY rec, k) AS r3, ntile(3) OVER (ORDER BY val DESC, k) AS m3 FROM c), "
            f"g AS (SELECT {cases} AS segmento, rec, val FROM s) "
            "SELECT segmento AS categoria, count(*) AS clientes, round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percentual, "
            "round(sum(val), 2) AS faturamento, round(100.0 * sum(val) / sum(sum(val)) OVER (), 1) AS faturamento_pct, "
            "CAST(median(rec) AS INTEGER) AS recencia_dias FROM g GROUP BY 1 ORDER BY 1")

# AS DUAS FORMAS DE CADA LEGENDA DE PAINEL, desde a PR D do passo 7: a constante continua
# congelada em portugues (ela e o texto GRAVADO de quem nao regenerar) e a CHAVE e de onde a
# renderizacao por idioma a tira. As duas sao conferidas uma contra a outra por igualdade em
# `tests/test_catalogo_do_resumo.py`.
CHAVE_DA_LEGENDA_ABC = "painel.abc.legenda"
CHAVE_DA_LEGENDA_PARETO = "painel.pareto.legenda"
CHAVE_DA_LEGENDA_RFM = "painel.rfm.legenda"
