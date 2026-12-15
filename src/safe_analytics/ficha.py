"""Ficha tecnica de cada resposta e script que a reproduz fora do programa.

A ficha diz como o numero foi calculado: metodo, quantos registros entraram, o que ficou de fora,
premissas e limites. O script refaz a consulta e o teste principal com DuckDB e scipy sobre a base
higienizada exportada em Parquet, para o analista conferir o resultado longe do programa.
Nada aqui le dados: so organiza o que a resposta ja calculou.
"""

from __future__ import annotations

import json
import re

from . import __version__
from . import formato

# Premissas e limites de cada tipo de pergunta, na linguagem de quem revisa o metodo.
METHODS: dict[str, dict] = {
    "comparar": {
        "premissas": ["Registros independentes entre si.", "Médias: teste de Alexander-Govern e pares por Welch, sem supor variâncias iguais.",
                      "Medianas: Kruskal-Wallis e pares por Dunn, sem supor distribuição.", "Taxas: qui-quadrado e pares por teste z de duas proporções."],
        "limites": ["Grupos com menos registros que o mínimo ficam de fora.", "Pares comparados com correção de Holm."],
    },
    "evolucao": {
        "premissas": ["Meses completos, em ordem.", "Tendência monotônica (Mann-Kendall), sem supor reta.",
                      "Autocorrelação corrigida (Yue-Wang); sazonalidade confirmada usa o Mann-Kendall sazonal."],
        "limites": ["Pelo menos 6 meses.", "A inclinação de Theil-Sen é a mediana das inclinações entre pares de meses."],
    },
    "variacao": {
        "premissas": ["Os dois períodos têm a mesma duração e comparam os mesmos meses do ano quando possível.",
                      "A decomposição soma exatamente a variação total."],
        "limites": ["Mediana não se decompõe entre grupos."],
    },
    "fatores": {
        "premissas": ["Variância explicada (η²) de cada coluna sozinha; medidas em dez faixas, para captar curvas.",
                      "Medida limitada aos percentis 1 e 99.", "Teste F com correção de Benjamini-Hochberg."],
        "limites": ["Cada coluna é avaliada sozinha: colunas ligadas entre si dividem a mesma explicação. Para descontar as demais, use Peso de cada fator."],
    },
    "relacao": {
        "premissas": ["Correlação de postos de Spearman: relação monotônica, não precisa ser reta.", "Intervalo por Fisher z com erro de Bonett-Wright."],
        "limites": ["Associação não é causa.", "Curvas em U aparecem pela variância explicada por faixas, citada nos detalhes."],
    },
    "concentracao": {
        "premissas": ["Grupos com total zero ou negativo ficam de fora do Gini."],
        "limites": ["Descreve a base: não há teste estatístico."],
    },
    "segmentos": {
        "premissas": ["Cada combinação contra o resto da base (Welch ou duas proporções).", "Correção de Benjamini-Hochberg pelo número de combinações."],
        "limites": ["Combinações com menos registros que o mínimo ficam de fora."],
    },
    "retencao": {
        "premissas": ["Safra = mês da primeira atividade.", "Intervalo de Wilson para cada taxa de retorno."],
        "limites": ["Safras recentes ainda não tiveram tempo de voltar e ficam de fora das janelas longas."],
    },
    "atipicos": {
        "premissas": ["Esperado = tendência (mediana móvel de 7 meses) mais efeito do mês do ano quando a sazonalidade é confirmada.",
                      "z robusto pela mediana e MAD; séries positivas em logaritmo."],
        "limites": ["Precisa de pelo menos 12 meses para separar a época do ano."],
    },
    "modelo": {
        "premissas": ["Regressão linear múltipla; categorias como variáveis indicadoras.", "Erros robustos HC3 (sem supor variância constante).",
                      "Validação cruzada em 5 partes, divisão pelo conteúdo do registro (reproduzível).", "Medida limitada aos percentis 1 e 99 (exceto taxas)."],
        "limites": ["Efeitos lineares e aditivos.", "Associação, não causa.", "Colunas com VIF acima de 10 têm peso individual instável."],
    },
    "previsao": {
        "premissas": ["Modelo escolhido pelo menor erro nos últimos meses, fora do ajuste.", "Faixa de 80% medida em previsões feitas a partir do passado (origem móvel)."],
        "limites": ["Supõe que o padrão recente continua.", "Com menos de 24 meses não há como separar a época do ano."],
    },
    "benford": {
        "premissas": ["Primeiro dígito de valores positivos.", "Desvio absoluto médio com os limites de Nigrini."],
        "limites": ["Valores com teto, preço fixo ou poucas ordens de grandeza não seguem Benford por natureza."],
    },
    "registros_atipicos": {
        "premissas": ["z robusto (mediana e MAD) dentro de cada grupo.", "Quando mais da metade dos valores é igual, usa o desvio absoluto médio."],
        "limites": ["Atípico não quer dizer errado: é um registro para conferir."],
    },
    "chance": {
        "premissas": ["Regressão logística com penalidade leve (ridge).", "Validação cruzada em 5 partes; calibração de Hosmer-Lemeshow e Brier."],
        "limites": ["Razões de chance são associações, não causas.", "Eventos raros deixam os intervalos largos."],
    },
    "perfis": {
        "premissas": ["k-means sobre características padronizadas, k de 2 a 6 pela silhueta.", "Estabilidade medida em duas metades (Rand ajustado)."],
        "limites": ["Perfis descrevem a base; não provam grupos naturais quando a silhueta é baixa."],
    },
    "cesta": {
        "premissas": ["Suporte, confiança e lift entre pares.", "Teste hipergeométrico com correção de Benjamini-Hochberg pelo número de pares."],
        "limites": ["Só pares de itens; combinações de três ou mais não são avaliadas."],
    },
    "sobrevivencia": {
        "premissas": ["Kaplan-Meier com censura de quem ainda está ativo.", "Intervalo de Greenwood; grupos comparados pelo log-rank."],
        "limites": ["Inativo = sem atividade no período de corte definido na resposta."],
    },
    "funil": {
        "premissas": ["Cada etapa conta só quem cumpriu as anteriores.", "Intervalo de Wilson por etapa; grupos comparados por duas proporções com Holm."],
        "limites": ["A ordem das etapas é a informada, não a ordem no tempo de cada registro."],
    },
    "ab": {
        "premissas": ["Grupos sorteados de forma independente (teste A/B).", "Taxas: diferença com intervalo de Newcombe e teste z; médias: Welch.",
                      "Proporção entre os grupos conferida contra a divisão esperada (qui-quadrado)."],
        "limites": ["Olhar o resultado várias vezes antes do fim aumenta o falso positivo.", "Sem sorteio, a diferença pode vir de quem entrou em cada grupo."],
    },
}

SCRIPT_TYPES = {"comparar", "evolucao", "relacao", "fatores", "modelo", "concentracao", "chance", "benford", "ab", "segmentos", "funil"}


def _type_name(kind: str) -> str:
    from .perguntas import TYPES
    return TYPES.get(kind, {}).get("nome", kind)


def build(spec: dict, evidence: dict, where: str, rows_base: int, rows_scope: int, peso: str | None, numero: int,
          data_version: int | None, source_hash: str | None) -> dict:
    """Ficha tecnica da resposta. Contagens e nomes de colunas, sem valores da base."""
    method = METHODS.get(spec["tipo"], {"premissas": [], "limites": []})
    excluded = max(0, rows_base - rows_scope)
    scope = []
    if spec.get("escopo", True):
        scope.append("Só registros válidos (sem situação de perda, quando há coluna de situação) e meses completos.")
    if spec.get("filtros"):
        scope.append(f"{len(spec['filtros'])} recorte(s) definidos pelo analista.")
    if spec.get("inicio") or spec.get("fim"):
        scope.append("Intervalo de datas definido na pergunta.")
    sheet = {
        "tipo": _type_name(spec["tipo"]),
        "metodo": evidence.get("teste"),
        "significancia": "5% (valor-p abaixo de 0,05 conta como confirmado)" if evidence.get("valor_p") is not None else None,
        "registros_base": rows_base,
        "registros_recorte": rows_scope,
        "registros_fora": excluded,
        "n_calculo": evidence.get("n"),
        "grupo_minimo": spec.get("minimo"),
        "recorte": scope,
        "filtro_sql": where,
        "premissas": method["premissas"],
        "limites": method["limites"],
        "peso": peso,
        "numero_pergunta": numero,
        "versao_dados": data_version,
        "fonte_hash": source_hash,
        "versao_programa": __version__,
        "reproduzivel": "Sim: mesma base e mesma pergunta dão o mesmo resultado (sem sorteio; amostras usam ordem fixa).",
    }
    return sheet


def multiplicity_note(count: int) -> str | None:
    """Quem faz muitas perguntas na mesma base acaba achando algo por acaso."""
    if count < 10:
        return None
    expected = count * 0.05
    return (f"Esta é a {count}ª pergunta sobre esta versão dos dados. Com 5% de significância, cerca de {formato.numero(expected, 1, milhar=False)}"
            + " resultado(s) \"confirmado(s)\" podem ser só acaso. Trate achados novos como hipóteses e confirme os importantes em outro período ou em dados novos.")


def _py(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def script(item: dict, analysis_name: str, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Script Python que reproduz a resposta com DuckDB e scipy sobre a base exportada em Parquet.

    `idioma` chega por parametro e ainda nao muda nada: a ficha e o script sao TEXTO PARA O ANALISTA,
    declarados fora do recorte do passo 6. O parametro chega agora para a trilha do idioma alcancar os
    onze pontos de entrada -- senao, no dia em que alguem migrar a ficha, ela inventa um segundo
    caminho. `tests/test_idioma_por_analise.py` mede que ele chega.
    """
    spec, evidence, sheet = item["spec"], item.get("evidencia") or {}, item.get("ficha") or {}
    kind = spec["tipo"]
    where = sheet.get("filtro_sql") or "TRUE"
    panel_sql = (item.get("painel") or {}).get("sql")
    data_sql = evidence.get("consulta_dados")
    measure = spec.get("medida") or {}
    lines = [
        "# -*- coding: utf-8 -*-",
        f'"""Reprodução da pergunta: {item.get("pergunta", "")}',
        "",
        f"Análise: {analysis_name}",
        f"Gerado pelo Safe Analytics {__version__}. Método do programa: {evidence.get('teste') or '-'}",
        "",
        "Como usar:",
        "  1. No programa, exporte a base higienizada em Parquet (Exportar base > Parquet).",
        "  2. Informe o caminho do arquivo em BASE, abaixo.",
        "  3. Rode com Python 3.11+ e os pacotes duckdb, numpy e scipy (pip install duckdb numpy scipy).",
        "",
        "O script não acessa a internet nem altera a base. Diferenças pequenas na última casa decimal",
        "podem vir de arredondamento; diferenças maiores indicam outra versão dos dados.",
        '"""',
        "",
        "import duckdb",
        "import numpy as np",
        "from scipy import stats",
        "",
        'BASE = r"COLOQUE_AQUI_O_CAMINHO_DA_BASE.parquet"',
        "",
        "con = duckdb.connect()",
        "con.execute(\"CREATE VIEW dados AS SELECT * FROM read_parquet('\" + BASE.replace(\"'\", \"''\") + \"')\")",
        "",
        "# Recorte usado pela pergunta (registros válidos, meses completos e recortes do analista).",
        f"RECORTE = {_py(where)}",
        f"print('Registros no recorte:', con.execute(f'SELECT count(*) FROM dados WHERE {{RECORTE}}').fetchone()[0], '(programa: {sheet.get('registros_recorte', '-')})')",
        "",
    ]
    if panel_sql:
        lines += ["# Consulta do gráfico da resposta.", f"GRAFICO = {_py(panel_sql)}", "for linha in con.execute(GRAFICO).fetchmany(30):", "    print(linha)", ""]
    if data_sql:
        lines += ["# Dados usados no cálculo do programa (antes de amostrar).", f"DADOS = {_py(data_sql)}", ""]
    lines += _test_lines(kind, spec, measure, where)
    if kind not in SCRIPT_TYPES:
        lines += ["", f"# O teste de {_type_name(kind)} tem várias etapas; o script reproduz a consulta e os dados usados.",
                  "# Compare com a ficha técnica da resposta (método, n e premissas)."]
    return "\n".join(lines) + "\n"


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _value_sql(measure: dict) -> str:
    """Valor por registro, como no programa: taxa vira 0/100, medida vira o numero, contagem vira 1."""
    if measure.get("funcao") == "taxa":
        return "__TAXA__"
    if measure.get("coluna"):
        return f"{_q(measure['coluna'])}::DOUBLE"
    return "1.0"


def _test_lines(kind: str, spec: dict, measure: dict, where: str) -> list[str]:
    value = _value_sql(measure)
    rate_note = []
    if value == "__TAXA__":
        rate_note = ["# Taxa: copie aqui a condição do evento como aparece no SQL do gráfico (CASE WHEN ... THEN 100 ELSE 0 END).",
                     "VALOR = 'CASE WHEN <condição> THEN 100.0 ELSE 0.0 END'"]
    else:
        rate_note = [f"VALOR = {_py(value)}"]
    if kind in {"comparar", "ab"} and spec.get("grupo"):
        g = _q(spec["grupo"])
        return [*rate_note,
                f"linhas = con.execute(f'SELECT {g}::VARCHAR, {{VALOR}} FROM dados WHERE {{RECORTE}} AND {g} IS NOT NULL').fetchall()",
                "grupos = {}",
                "for chave, valor in linhas:",
                "    if valor is not None:",
                "        grupos.setdefault(chave, []).append(valor)",
                f"grupos = {{k: np.array(v) for k, v in grupos.items() if len(v) >= {int(spec.get('minimo') or 30)}}}",
                "amostras = list(grupos.values())",
                "if len(amostras) == 2:",
                "    print('Welch:', stats.ttest_ind(amostras[0], amostras[1], equal_var=False))",
                "if len(amostras) >= 2:",
                "    print('Alexander-Govern:', stats.alexandergovern(*amostras))",
                "    print('Kruskal-Wallis:', stats.kruskal(*amostras))",
                "for chave, valores in sorted(grupos.items(), key=lambda kv: -kv[1].mean())[:15]:",
                "    print(chave, len(valores), round(valores.mean(), 4), round(float(np.median(valores)), 4))"]
    if kind == "relacao" and spec.get("x"):
        x = _q(spec["x"])
        return [*rate_note,
                f"linhas = con.execute(f'SELECT {x}::DOUBLE, {{VALOR}} FROM dados WHERE {{RECORTE}} AND {x} IS NOT NULL').fetchall()",
                "x, y = np.array([[a, b] for a, b in linhas if b is not None], dtype=float).T",
                "print('Spearman:', stats.spearmanr(x, y))"]
    if kind == "evolucao" and spec.get("data"):
        d = _q(spec["data"])
        return [f"serie = con.execute(GRAFICO).fetchall() if 'GRAFICO' in dir() else []",
                "y = np.array([linha[-1] for linha in serie if linha[-1] is not None], dtype=float)",
                "if len(y) >= 6:",
                "    print('Kendall (tendência, sem a correção de autocorrelação do programa):', stats.kendalltau(np.arange(len(y)), y))",
                "    print('Inclinação de Theil-Sen por mês:', stats.theilslopes(y, np.arange(len(y)))[0])",
                f"# Coluna de data usada: {spec['data']} ({d})."]
    if kind == "fatores":
        return [*rate_note,
                "# Variância explicada de uma coluna categórica (η²). Troque COLUNA pela coluna desejada.",
                "COLUNA = '\"nome_da_coluna\"'",
                "linhas = con.execute(f'SELECT {COLUNA}::VARCHAR, {VALOR} FROM dados WHERE {RECORTE}').fetchall()",
                "y = np.array([b for _a, b in linhas if b is not None], dtype=float)",
                "baixo, alto = np.quantile(y, [0.01, 0.99])",
                "grupos = {}",
                "for chave, valor in linhas:",
                "    if valor is not None:",
                "        grupos.setdefault(chave, []).append(min(max(valor, baixo), alto))",
                "todos = np.concatenate([np.array(v) for v in grupos.values()])",
                "entre = sum(len(v) * (np.mean(v) - todos.mean()) ** 2 for v in grupos.values())",
                "print('η²:', entre / ((todos - todos.mean()) ** 2).sum())"]
    if kind == "modelo":
        return ["# Regressão linear com erros robustos HC3, como no programa (sem amostrar nem agrupar categorias raras).",
                "linhas = con.execute(DADOS).fetchall()",
                "print('Registros:', len(linhas))",
                "# Monte a matriz X com indicadoras para colunas de texto e rode, por exemplo:",
                "#   beta = np.linalg.lstsq(X, y, rcond=None)[0]",
                "#   pão = np.linalg.pinv(X.T @ X); h = np.einsum('ij,jk,ik->i', X, pão, X)",
                "#   cov = pão @ (X.T * ((y - X @ beta) / (1 - h)) ** 2) @ X @ pão"]
    if kind == "chance":
        return ["# Regressão logística: com statsmodels instalado, use statsmodels.api.Logit(y, X).fit().",
                "linhas = con.execute(DADOS).fetchall()",
                "y = np.array([linha[0] for linha in linhas], dtype=float)",
                "print('Registros:', len(y), 'taxa do evento (%):', round(100 * (y > 0).mean(), 2))"]
    if kind == "concentracao" and spec.get("grupo"):
        g = _q(spec["grupo"])
        return [*rate_note,
                f"totais = np.array([linha[0] for linha in con.execute(f'SELECT sum({{VALOR}}) FROM dados WHERE {{RECORTE}} GROUP BY {g}').fetchall() if linha[0] is not None and linha[0] >= 0])",
                "totais = np.sort(totais)",
                "n = len(totais)",
                "print('Gini:', (2 * (np.arange(1, n + 1) * totais).sum()) / (n * totais.sum()) - (n + 1) / n)",
                "print('Os 20% maiores somam (%):', 100 * totais[-max(1, n // 5):].sum() / totais.sum())"]
    if kind == "benford" and spec.get("valor"):
        v = _q(spec["valor"])
        return [f"valores = np.array([linha[0] for linha in con.execute(f'SELECT {v}::DOUBLE FROM dados WHERE {{RECORTE}} AND {v} > 0').fetchall()])",
                "digitos = np.array([int(str(f'{x:e}')[0]) for x in valores])",
                "observado = np.array([(digitos == d).mean() for d in range(1, 10)])",
                "esperado = np.log10(1 + 1 / np.arange(1, 10))",
                "print('Desvio absoluto médio (Nigrini):', np.abs(observado - esperado).mean())"]
    if kind == "segmentos" and spec.get("grupo") and spec.get("grupo2"):
        g1, g2 = _q(spec["grupo"]), _q(spec["grupo2"])
        return [*rate_note,
                f"linhas = con.execute(f'SELECT {g1}::VARCHAR, {g2}::VARCHAR, count(*), avg({{VALOR}}), var_samp({{VALOR}}) FROM dados WHERE {{RECORTE}} GROUP BY 1, 2').fetchall()",
                "for linha in sorted(linhas, key=lambda l: -(l[3] or 0))[:15]:",
                "    print(linha)"]
    if kind == "funil":
        return ["# O gráfico já traz quantos chegaram a cada etapa. Intervalo de Wilson da passagem entre etapas:",
                "etapas = con.execute(GRAFICO).fetchall()",
                "for anterior, atual in zip(etapas, etapas[1:]):",
                "    n, k = anterior[-1], atual[-1]",
                "    if n:",
                "        print(atual[0], k, n, stats.binomtest(int(k), int(n)).proportion_ci(method='wilsonscore'))"]
    return []


def sql_script(item: dict, analysis_name: str, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Script SQL (DuckDB) que refaz a contagem, o grafico e os numeros por grupo. O teste estatistico fica no script Python.

    `idioma` chega por parametro pelo mesmo motivo de `script`.
    """
    spec, evidence, sheet = item["spec"], item.get("evidencia") or {}, item.get("ficha") or {}
    kind = spec["tipo"]
    where = sheet.get("filtro_sql") or "TRUE"
    panel_sql = ((item.get("painel") or {}).get("sql") or "").strip().rstrip(";")
    data_sql = (evidence.get("consulta_dados") or "").strip().rstrip(";")
    measure = spec.get("medida") or {}
    value = _value_sql(measure)
    rate = value == "__TAXA__"
    if rate:
        value = "CASE WHEN <condição do evento> THEN 100.0 ELSE 0.0 END"
    question = " ".join(str(item.get("pergunta", "")).split())
    lines = [
        f"-- Reprodução da pergunta: {question}",
        f"-- Análise: {' '.join(analysis_name.split())}",
        f"-- Gerado pelo Safe Analytics {__version__}. Método do programa: {evidence.get('teste') or '-'}",
        "--",
        "-- Como usar:",
        "--   1. No programa, exporte a base higienizada em Parquet (Exportar base > Parquet).",
        "--   2. Troque COLOQUE_AQUI_O_CAMINHO_DA_BASE.parquet pelo caminho do arquivo.",
        "--   3. Rode no DuckDB (duckdb.exe -c \".read este_arquivo.sql\" ou em qualquer cliente DuckDB).",
        "-- Este SQL refaz as contagens, o gráfico e os números por grupo. O teste estatístico",
        "-- (valor-p, intervalos exatos) está no script Python da mesma resposta.",
    ]
    if rate:
        lines += ["--", "-- Taxa: troque <condição do evento> pela condição que aparece no SQL do gráfico (CASE WHEN ... THEN 100 ELSE 0 END)."]
    lines += [
        "",
        "CREATE OR REPLACE VIEW dados AS SELECT * FROM read_parquet('COLOQUE_AQUI_O_CAMINHO_DA_BASE.parquet');",
        "",
        "-- Recorte usado pela pergunta (registros válidos, meses completos e recortes do analista).",
        f"SELECT count(*) AS registros_no_recorte, {int(sheet['registros_recorte']) if isinstance(sheet.get('registros_recorte'), int) else 'NULL'} AS no_programa FROM dados WHERE {where};",
        "",
    ]
    if panel_sql:
        lines += ["-- Consulta do gráfico da resposta.", panel_sql + ";", ""]
    group = spec.get("grupo")
    if kind in {"comparar", "ab", "concentracao"} and group:
        g = _q(group)
        lines += ["-- Números por grupo. O intervalo usa 1,96 desvios-padrão (aproximação normal; o programa usa t de Student).",
                  "SELECT grupo, n, media, mediana, desvio, media - 1.96 * desvio / sqrt(n) AS media_ic_baixo, media + 1.96 * desvio / sqrt(n) AS media_ic_alto,",
                  "       soma, round(100 * soma / sum(soma) OVER (), 4) AS pct_do_total",
                  f"FROM (SELECT {g}::VARCHAR AS grupo, count(v) AS n, avg(v) AS media, median(v) AS mediana, stddev_samp(v) AS desvio, sum(v) AS soma",
                  f"      FROM (SELECT {g}, {value} AS v FROM dados WHERE {where} AND {g} IS NOT NULL) GROUP BY 1)",
                  "ORDER BY media DESC;", ""]
    if kind == "segmentos" and group and spec.get("grupo2"):
        g1, g2 = _q(group), _q(spec["grupo2"])
        lines += ["-- Cada combinação com n, média e variância (o programa compara cada uma com o resto pelo teste de Welch).",
                  f"SELECT {g1}::VARCHAR AS grupo, {g2}::VARCHAR AS grupo2, count(v) AS n, avg(v) AS media, var_samp(v) AS variancia",
                  f"FROM (SELECT {g1}, {g2}, {value} AS v FROM dados WHERE {where}) GROUP BY 1, 2 ORDER BY media DESC;", ""]
    if kind == "relacao" and spec.get("x"):
        x = _q(spec["x"])
        lines += ["-- Correlação de Pearson e inclinação (o programa usa Spearman, que está no script Python).",
                  f"SELECT count(*) AS n, corr(x, y) AS pearson, regr_slope(y, x) AS inclinacao",
                  f"FROM (SELECT {x}::DOUBLE AS x, {value} AS y FROM dados WHERE {where} AND {x} IS NOT NULL) WHERE y IS NOT NULL;", ""]
    if kind == "benford" and spec.get("valor"):
        v = _q(spec["valor"])
        lines += ["-- Primeiro dígito observado e esperado pela Lei de Benford.",
                  "SELECT digito, count(*) AS n, round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct_observado, round(100 * log10(1 + 1 / digito), 3) AS pct_esperado",
                  f"FROM (SELECT left(regexp_replace(printf('%e', {v}::DOUBLE), '[^1-9].*', ''), 1)::INTEGER AS digito FROM dados WHERE {where} AND {v} > 0)",
                  "GROUP BY 1 ORDER BY 1;", ""]
    if data_sql:
        lines += ["-- Dados usados no cálculo do programa (antes de amostrar). Os 30 primeiros:", f"SELECT * FROM ({data_sql}) LIMIT 30;", ""]
    return "\n".join(lines) + "\n"


def clean_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text)[:60].strip("_") or "pergunta"
