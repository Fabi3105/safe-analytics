"""Perfil generico de qualquer tabela: estrutura, classificacao e qualidade."""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from . import progresso, relogio
from .connectors import VIEW_NAME, Source

NUMERIC = re.compile(r"^(TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT|UTINYINT|USMALLINT|UINTEGER|UBIGINT|UHUGEINT|FLOAT|DOUBLE|DECIMAL)")
INTEGER = re.compile(r"^U?(TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT)")
TEMPORAL = re.compile(r"^(DATE|TIMESTAMP|TIME)")
STRUCTURAL = re.compile(r"(\[\]$|^STRUCT|^MAP|^UNION|^JSON)")
ID_NAME = re.compile(r"(^|_)(id|uuid|codigo|cod|code|chave|key|cpf|cnpj|invoice|fatura|cupom|receipt)($|_)", re.IGNORECASE)
# Nomes em camelCase, como VendorID ou PULocationID.
CAMEL_ID = re.compile(r"[a-z](ID|Id)$")
CODE_NAME = re.compile(r"(^|_)(uf|municipio|municipios|regiao|subclasse|classe|cnae|cbo\w*|secao|categoria|tipo\w*|grau\w*|raca\w*|sexo|"
                       r"escolaridade|natureza|porte|situacao|zona|secao_eleitoral|cep|ibge|ocupacao\w*|competencia\w*|ano_mes|anomes)($|_)", re.IGNORECASE)
# Prefixos de codigo comuns em dados publicos: TP_ (tipo), CS_ e CO_ (codigo), NU_ e NR_ (numero).
CODE_PREFIX = re.compile(r"^(tp|cs|co|cd|sg|in|st)_", re.IGNORECASE)
NUMBER_PREFIX = re.compile(r"^(nu|nr)_", re.IGNORECASE)
MEASURE_WORD = re.compile(r"(^|_)(nota|idade|qtd|qtde|quantidade|valor|peso|altura|imc|horas|dias|score|media|total|votos)($|_)", re.IGNORECASE)
CALENDAR_PART = re.compile(r"(^|_)(year|ano|month|mes|week|semana|day|dia|quarter|trimestre|hour|hora)($|_)", re.IGNORECASE)

METRIC_NAME = re.compile(r"(^|_)(qtd|qtde|quantidade|quantity|qty|valor|value|total|preco|price|custo|cost|receita|revenue|saldo|peso|volume|montante|prazo|tempo|dias|horas|minutos|duracao|idade|nota|taxa|percentual|indice|score)($|_)", re.IGNORECASE)

PLACEHOLDERS = ("n/a", "na", "nd", "n/d", "null", "none", "tbd", "test", "teste", "xxx", "-", "?", "sem informacao")
NUMBER_TEXT = r"^\s*-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?\s*$|^\s*-?\d+\.\d+\s*$"
DATE_TEXT = r"^\s*(\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2})"
APPROX_DISTINCT_ROWS = 5_000_000


def _ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _clean(value: Any) -> Any:
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _one(source: Source, sql: str, parametros: list | None = None) -> tuple:
    return source.con.execute(sql, parametros).fetchone() if parametros else source.con.execute(sql).fetchone()


def _numeric(source: Source, col: str, large: bool = False) -> dict:
    # Em tabelas grandes, percentis aproximados evitam ordenar dezenas de milhoes de valores.
    quantile = "approx_quantile" if large else "quantile_cont"
    row = _one(
        source,
        f"""SELECT min({col})::DOUBLE, max({col})::DOUBLE, avg({col})::DOUBLE, stddev_samp({col})::DOUBLE,
        {quantile}({col}::DOUBLE, [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]),
        count(*) FILTER ({col} = 0), count(*) FILTER ({col} < 0)
        FROM {VIEW_NAME} WHERE {col} IS NOT NULL AND NOT isnan({col}::DOUBLE)""",
    )
    q = row[4] or [None] * 7
    return {
        "min": _clean(row[0]), "max": _clean(row[1]), "media": _clean(row[2]), "desvio": _clean(row[3]),
        "p01": _clean(q[0]), "p05": _clean(q[1]), "p25": _clean(q[2]), "mediana": _clean(q[3]),
        "p75": _clean(q[4]), "p95": _clean(q[5]), "p99": _clean(q[6]),
        "zeros": row[5], "negativos": row[6],
    }


def _text(source: Source, col: str) -> dict:
    items = ", ".join("'" + p.replace("'", "''") + "'" for p in PLACEHOLDERS)
    row = _one(
        source,
        f"""SELECT min(length({col})), max(length({col})), avg(length({col})),
        count(*) FILTER (trim({col}) = ''),
        count(*) FILTER ({col} <> trim({col})),
        count(*) FILTER (lower(trim({col})) IN ({items})),
        count(*) FILTER (regexp_matches({col}, '{NUMBER_TEXT}')),
        count(*) FILTER (regexp_matches({col}, '{DATE_TEXT}'))
        FROM {VIEW_NAME} WHERE {col} IS NOT NULL""",
    )
    return {
        "tam_min": row[0], "tam_max": row[1], "tam_medio": _clean(row[2]), "vazios": row[3],
        "espacos_borda": row[4], "placeholders": row[5], "parece_numero": row[6], "parece_data": row[7],
    }


def _classify(name: str, dtype: str, distinct: int, non_null: int, stats: dict) -> str:
    ratio = distinct / non_null if non_null else 0
    if dtype == "BOOLEAN":
        return "booleano"
    if TEMPORAL.match(dtype):
        return "temporal"
    if STRUCTURAL.search(dtype):
        return "estrutural"
    if NUMERIC.match(dtype):
        if INTEGER.match(dtype) and (ID_NAME.search(name) or CAMEL_ID.search(name)):
            return "identificador"
        # Ano, mes, semana e dia do mes sao partes de data: agrupam, nao somam.
        if INTEGER.match(dtype) and CALENDAR_PART.search(name) and distinct <= 400:
            return "dimensao"
        # Codigos inteiros de UF, municipio, atividade ou ocupacao classificam, nao medem.
        if INTEGER.match(dtype) and (CODE_NAME.search(name) or CODE_PREFIX.search(name) or (NUMBER_PREFIX.search(name) and not MEASURE_WORD.search(name))):
            return "dimensao" if distinct <= 200 else "identificador"
        if METRIC_NAME.search(name):
            return "metrica"
        if INTEGER.match(dtype) and distinct <= 20 and ratio < 0.5:
            return "dimensao"
        return "metrica"
    if ID_NAME.search(name) or (ratio >= 0.99 and non_null > 20 and (stats.get("tam_max") or 0) <= 40):
        return "identificador"
    if distinct <= 50 or ratio < 0.05:
        return "dimensao"
    return "texto"


def _issues(col: dict, rows: int) -> list[dict]:
    found = []
    add = lambda severity, code, count=None: found.append({"severidade": severity, "codigo": code, "ocorrencias": count})
    non_null = rows - col["nulos"]
    if col["taxa_nulos"] > 0.20:
        add("alerta", "muitos_nulos", col["nulos"])
    elif col["taxa_nulos"] > 0.05:
        add("aviso", "nulos_relevantes", col["nulos"])
    if non_null and col["distintos"] == 1 and rows > 1:
        add("aviso", "coluna_constante")
    stats = col["estatisticas"]
    for key, code in (("placeholders", "valores_placeholder"), ("espacos_borda", "espacos_nas_bordas"), ("vazios", "textos_vazios")):
        if stats.get(key):
            add("aviso", code, stats[key])
    if non_null and stats.get("parece_numero", 0) / non_null >= 0.95:
        add("alerta", "numero_armazenado_como_texto", stats["parece_numero"])
    if non_null and stats.get("parece_data", 0) / non_null >= 0.95:
        add("alerta", "data_armazenada_como_texto", stats["parece_data"])
    if stats.get("futuras"):
        add("aviso", "datas_futuras", stats["futuras"])
    # Codigo que se repete muito referencia outra tabela: nao e uma chave com defeito.
    if col["classe"] == "identificador" and non_null * 0.5 <= col["distintos"] < non_null and rows <= APPROX_DISTINCT_ROWS:
        add("alerta", "identificador_com_duplicatas", non_null - col["distintos"])
    if stats.get("desvio") and stats.get("media") is not None and stats.get("mediana") is not None:
        if abs(stats["media"] - stats["mediana"]) / stats["desvio"] > 0.5:
            add("aviso", "distribuicao_assimetrica")
    return found


def _estatisticas_do_instante(source: Source, col: str, dtype: str, momento: datetime) -> dict:
    """As estatisticas do perfil que sao FUNCAO do instante carimbado -- e este e o UNICO lugar delas.

    UM LUGAR SO, DE PROPOSITO. `profile_source` chama daqui quando calcula o perfil do zero, e
    `reaplicar_instante` chama daqui quando o `service` reaproveita um perfil do cache. Nao existe,
    em lugar nenhum, uma lista dizendo "estes campos dependem do instante": lista seria mais uma
    coisa a manter em sincronia com estes dois caminhos, e lista a mao nao reprova o que ninguem
    lembrou de escrever nela -- foi uma lista a mao de sete modulos, sem o oitavo, que deixou passar
    o vazamento de relogio da `9f49bdc`. Estatistica nova que dependa do instante nasce DENTRO desta
    funcao e, por isso, ja nasce recalculada no reuso.

    `tests/test_instante_do_perfil_reusado.py` deriva do PRODUTO quais campos do perfil mudam com o
    instante -- perfilando a mesma base em instantes diferentes -- e cobra que perfil reusado e
    perfil fresco no mesmo instante sejam iguais. Campo que escapar daqui aparece la, nomeado.
    """
    if not dtype.startswith(("DATE", "TIMESTAMP")):
        return {}
    # O instante vem CARIMBADO de fora (veja `relogio.agora`): ate `9f49bdc` esta consulta lia
    # `now()` do SQL, o relogio da parede, e o documento media "futuro" contra uma hora diferente da
    # que ele mesmo declarava ter sido produzido.
    return {
        "futuras": _one(
            source,
            f"SELECT count(*) FILTER ({col}::TIMESTAMP > ?::TIMESTAMP) FROM {VIEW_NAME}",
            [momento.astimezone(timezone.utc).replace(tzinfo=None)],
        )[0]
    }


def reaplicar_instante(profile: dict, source: Source, momento: datetime) -> dict:
    """Num perfil REAPROVEITADO do cache, recalcula o que depende do instante -- e nada mais.

    POR QUE EXISTE. Quando fonte e preparacao nao mudam, `service._execute` reaproveita o perfil
    inteiro do cache, e esse perfil foi calculado contra o instante da execucao ANTERIOR. Se no mesmo
    passe o resultado de um painel mudar, o documento e regravado: o `atualizado_em` impresso avanca
    e a contagem de datas futuras nao. E a contradicao da `9f49bdc` outra vez -- documento que declara
    a hora em que foi produzido e mede "futuro" contra outra hora --, so que entre execucoes em vez de
    dentro de uma. O cache CONTINUA: o que custa caro no perfil e varrer a base coluna a coluna, e o
    que depende do instante e uma contagem por coluna temporal.

    O APONTAMENTO E REDERIVADO, e nao remendado. Quem decide a ordem e a severidade da lista de
    problemas e `_issues`; enfiar "datas_futuras" nela a mao devolveria a lista noutra ordem que a do
    perfil fresco, e a guarda compara os dois. Os apontamentos que o `service` filtra depois do perfil
    (coluna protegida, codigo com zero a esquerda, lacuna esperada de fonte) voltam a aparecer aqui e
    sao filtrados de novo pelos mesmos tres passos, que so REMOVEM -- entao o perfil reusado termina
    exatamente onde o fresco termina.
    """
    rows = profile["linhas"]
    for item in profile["detalhe_colunas"]:
        # Sem valor nao-nulo o perfil nao calculou estatistica nenhuma, e recalcular criaria campo
        # que o perfil fresco nao tem.
        if rows - item["nulos"] <= 0:
            continue
        novas = _estatisticas_do_instante(source, _ident(item["nome"]), item["tipo"], momento)
        if not novas:
            continue
        item["estatisticas"].update(novas)
        item["problemas"] = _issues(item, rows)
    profile["total_problemas"] = (sum(len(c["problemas"]) for c in profile["detalhe_colunas"])
                                  + (1 if profile.get("linhas_duplicadas") else 0))
    return profile


def profile_source(source: Source, top_n: int = 5, progress: tuple[float, float] | None = None,
                   momento: datetime | None = None) -> dict:
    """O perfil da base. `momento` e o instante da analise, e ele decide o que e "data futura".

    QUEM CARIMBA PASSA O VALOR. O `service` le o relogio UMA vez por execucao de analise e usa a
    MESMA leitura aqui e no `atualizado_em` que vai impresso no documento -- e por isso que o
    apontamento de data futura nao pode mais discordar da hora que o proprio documento declara.
    Sem `momento` (caminho do `cli`, que so perfila e nao carimba documento nenhum) a leitura sai do
    mesmo lugar, `relogio.agora`, e nunca de `now()` do SQL.
    """
    momento = momento or relogio.agora()
    rows = _one(source, f"SELECT count(*) FROM {VIEW_NAME}")[0]
    schema = source.con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()
    large = rows > APPROX_DISTINCT_ROWS
    # Em tabelas grandes a checagem exata de duplicatas fica para a higienizacao, se escolhida.
    duplicates = None if large else _one(source, f"SELECT {rows} - count(*) FROM (SELECT DISTINCT * FROM {VIEW_NAME})")[0]
    distinct_fn = "approx_count_distinct({})" if large else "count(DISTINCT {})"

    columns = []
    for position, entry in enumerate(schema):
        if progress:
            progresso.part(progress[0], progress[1], position, len(schema), f"Analisando colunas ({position + 1} de {len(schema)})")
        name, dtype = entry[0], entry[1]
        col = _ident(name)
        non_null, distinct = _one(source, f"SELECT count({col}), {distinct_fn.format(col)} FROM {VIEW_NAME}")
        nulls = rows - non_null
        stats: dict[str, Any] = {}
        if non_null and NUMERIC.match(dtype):
            stats = _numeric(source, col, large)
        elif non_null and dtype == "VARCHAR":
            stats = _text(source, col)
        elif non_null and TEMPORAL.match(dtype):
            low, high = _one(source, f"SELECT min({col}), max({col}) FROM {VIEW_NAME}")
            stats = {"min": _clean(low), "max": _clean(high)}
            # O que depende do instante sai de UM lugar so, o mesmo que o reuso do perfil chama.
            stats.update(_estatisticas_do_instante(source, col, dtype, momento))
        elif non_null and dtype == "BOOLEAN":
            stats = {"verdadeiros": _one(source, f"SELECT count(*) FILTER ({col}) FROM {VIEW_NAME}")[0]}

        top = []
        if non_null and not STRUCTURAL.search(dtype) and (not large or distinct <= 100_000):
            top = [
                {"valor": _clean(value), "contagem": count}
                for value, count in source.con.execute(
                    f"SELECT {col}, count(*) c FROM {VIEW_NAME} WHERE {col} IS NOT NULL "
                    f"GROUP BY 1 ORDER BY c DESC, 1 LIMIT {int(top_n)}"
                ).fetchall()
            ]

        item = {
            "nome": name, "tipo": dtype, "classe": _classify(name, dtype, distinct, non_null, stats),
            "nulos": nulls, "taxa_nulos": nulls / rows if rows else 0, "distintos": distinct,
            "estatisticas": stats, "mais_frequentes": top,
        }
        item["problemas"] = _issues(item, rows)
        columns.append(item)

    classes: dict[str, int] = {}
    for item in columns:
        classes[item["classe"]] = classes.get(item["classe"], 0) + 1
    return {
        "arquivo_sha256": source.sha256,
        "linhas": rows,
        "colunas": len(columns),
        "linhas_duplicadas": duplicates,
        "estatisticas_aproximadas": large,
        "classes": classes,
        "total_problemas": sum(len(c["problemas"]) for c in columns) + (1 if duplicates else 0),
        "detalhe_colunas": columns,
    }
