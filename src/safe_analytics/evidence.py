"""Embasamento estatistico do dossie de auditoria.

Cada achado recebe metodo, hipotese, estatistica, valor-p ajustado, tamanho de efeito, intervalo de
confianca e ressalvas. A classificacao usa regras fixas e publicadas no proprio dossie.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import math
import platform
import statistics as pystats
from datetime import datetime, timezone

import duckdb
import numpy as np
import scipy
from scipy import stats

from . import __version__
from . import estatistica as est
from . import mensagens
from .analysis import MAX_ROWS, run_panel
from .audit_checks import audit_points, build_checklist, codigo_da_area, integrity, manual_changes, reconcile, robustness, sensitivity, test_sample
from .connectors import VIEW_NAME, Source
from .insights import _monthly, _typical_months
from .privacy import personal_columns
from .identidade import mensagem_para_documento, para_documento
from .rotulos_auditoria import AVALIACAO, FAIXA, RELEVANCIA, REPRODUCAO, SITUACAO

# Chaves com que o dossie e GRAVADO no cofre, congeladas na versao 0.22. Escritas a mao, de
# proposito, e nao tiradas de rotulos_auditoria: elas nao sao rotulo de exibicao, sao formato de
# arquivo. O sha256 do dossie inteiro prende a revisao do auditor, entao re-chavear estes dois
# dicionarios desligaria em silencio toda revisao ja registrada. tests/test_cofre_dossie.py cobra.
CHAVE_GRAVADA_DE_CONTAGEM = {"reproduzido": "Reproduzido", "divergente": "Divergente", "fonte_alterada": "Fonte alterada", "com_erro": "Com erro"}
CHAVE_GRAVADA_DE_CHECKLIST = {"conforme": "Conforme", "atencao": "Atenção", "nao_conforme": "Não conforme", "nao_aplicavel": "Não aplicável"}

ALPHA = 0.05
CONFIDENCE = 0.95
MAX_SAMPLE = 200_000
BOOTSTRAP_ROWS = 20_000
BOOTSTRAP_RUNS = 1000
SEED = 42
MIN_GROUP = 30
BANDS = {
    "epsilon2": (0.01, 0.06, 0.14), "tau": (0.1, 0.3, 0.5), "r": (0.1, 0.3, 0.5),
    "hhi": (0.05, 0.15, 0.25), "desvio": (0.1, 0.25, 0.5), "peso": (0.02, 0.05, 0.15),
}
BAND_NAMES = ("Desprezível", "Pequeno", "Moderado", "Grande")

# ------------------------------------------------------------------------------------------------
# AS CHAVES DE CATALOGO DO TEXTO QUE O DOSSIE GRAVA.
#
# O QUE MUDA E O QUE NAO MUDA. Cada campo de texto que este modulo grava no dossie passa a ter um
# irmao `{chave, args}` ao lado, sob a chave `mensagens`, e o TEXTO GRAVADO continua em portugues
# byte a byte -- renderizado da propria chave, em `pt-BR`. E a receita das conclusoes do passo 6
# (`negocio._finding`), do nivel (A2) e dos paineis (D), e a decisao 1 do dono, de 17/12.
#
# E AQUI O MOTIVO PESA MAIS QUE NAS OUTRAS SUPERFICIES, porque o dossie tem SELO: `hash_do_dossie`
# cobre os bytes GRAVADOS, antes da normalizacao. Regenerar o texto de um dossie antigo em outro
# idioma quebraria o selo de toda revisao ja assinada -- so o irmao NOVO, em dossie NOVO, e
# compativel. Dossie gravado sem irmao sai como esta (porta de tras em `audit_report`), e gerar
# dossie novo continua sendo ato do auditor, nunca efeito de atualizacao de versao.
# ------------------------------------------------------------------------------------------------
# O PREFIXO LIDO DE VOLTA, e a unica constante de chave que sobra neste modulo.
#
# As chaves sao MONTADAS com o prefixo LITERAL dentro da f-string (`f"dossie.criterio.{codigo}..."`),
# e nao a partir desta constante, e isso e exigencia do instrumento e nao estilo:
# `tests/inventario_de_texto.chaves_por_modulo` deriva por `ast` as chaves que cada modulo cita, e de
# uma f-string ela so entende o caso em que o PRIMEIRO pedaco e constante. Com o prefixo vindo de uma
# variavel, as chaves desta superficie ficariam invisiveis para a derivacao -- e `pendentes.dossie` do
# catalogo traduzido sairia VAZIO, fazendo `pendentes.dossie == []` da E3b ser verdade a vazio.
#
# Esta constante existe para o caminho CONTRARIO: recortar o codigo de dentro da chave gravada. Que
# ela continua de acordo com o prefixo que os sitios escrevem e afirmado por comportamento, e nao por
# leitura de fonte, em `tests/test_frases_do_dossie.py`.
CHAVE_DO_CRITERIO = "dossie.criterio."

# Atalho local. `_m("chave", arg=...)` e a especificacao de uma mensagem do catalogo -- o mesmo nome
# que `negocio.py` e `nivel.py` ja usam, e um dos nomes que a derivacao de chaves por `ast` conhece.
_m = mensagens.especificacao


def _num(valor, casas: int = 2) -> dict:
    """A especificacao numerica das frases do dossie: duas casas, com agrupamento de milhar.

    ELA SUBSTITUI `_br`, que ate `d5180c8` era `formato.numero(value, digits)` e escrevia a string
    PRONTA dentro da frase. String formatada congela a convencao de quem gravou dentro do cofre, e
    nenhum idioma de saida a alcanca -- o defeito que o passo 7 mediu nas conclusoes e fechou. Com a
    migracao, `_br` ficou sem UMA chamada e saiu junto com o import de `formato`: forma sem consumidor
    e porta de tras, e esta em especial reabriria o buraco que a especificacao fecha.
    """
    return mensagens.numero(valor, casas)


def _inteiro(valor) -> dict:
    """A especificacao equivalente a `formato.inteiro`: zero casas, COM agrupamento de milhar."""
    return mensagens.numero(valor, 0)


def _contagem(valor) -> dict:
    """A especificacao de um numero que a f-string interpolava CRU, logo SEM agrupamento de milhar.

    A distincao em relacao a `_inteiro` e medida e nao estetica: `f"{n}"` escreve `1200` e
    `formato.inteiro(n)` escreve `1.200`. Trocar um pelo outro mudaria o portugues entregue, que e o
    que esta PR nao faz.
    """
    return mensagens.numero(valor, 0, milhar=False)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _clean(value):
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _band(value: float, kind: str) -> str:
    limits = BANDS[kind]
    size = abs(value)
    return BAND_NAMES[sum(size >= limit for limit in limits)]


def _sample(con, expressions: list[str], where: str, distinct: bool = False) -> tuple[dict, int, int]:
    """Amostra deterministica por hash: repetir a auditoria gera exatamente os mesmos numeros."""
    if distinct:
        columns = ", ".join(f"{expr} AS c{index}" for index, expr in enumerate(expressions))
        data = con.execute(f"SELECT DISTINCT {columns} FROM {VIEW_NAME} WHERE {where}").fetchnumpy()
        size = len(next(iter(data.values()))) if data else 0
        return data, size, size
    total = con.execute(f"SELECT count(*) FROM {VIEW_NAME} WHERE {where}").fetchone()[0]
    columns = ", ".join(f"{expr} AS c{index}" for index, expr in enumerate(expressions))
    order = f"ORDER BY hash({', '.join(expressions)}, {SEED}), {', '.join(expressions)} LIMIT {MAX_SAMPLE}" if total > MAX_SAMPLE else ""
    data = con.execute(f"SELECT {columns} FROM {VIEW_NAME} WHERE {where} {order}").fetchnumpy()
    return data, total, len(next(iter(data.values()))) if data else 0


def _wilson(successes: int, trials: int) -> dict | None:
    if not trials:
        return None
    interval = stats.binomtest(int(successes), int(trials)).proportion_ci(CONFIDENCE, method="wilson")
    return {"nivel": CONFIDENCE, "inferior": float(interval.low), "superior": float(interval.high), "unidade": "proporcao"}


def _metodo(codigo: str, campo: str, **args) -> dict:
    """A especificacao de um campo de texto de um metodo. UM lugar monta a chave, e nao nove."""
    return _m(f"dossie.metodo.{codigo}.{campo}", **args)


def _result(item: dict, method: dict, hypothesis: dict, n: int, total: int, statistic: dict | None, p: float | None,
            effect: dict, interval: dict | None, reading: dict, caveats: list) -> dict:
    """Um achado avaliado. OS QUATRO CAMPOS DE TEXTO chegam como especificacao e saem nas duas formas.

    `metodo`, `hipotese`, `leitura` e `ressalvas` sao GRAVADOS no dossie e impressos na secao 7 do
    documento entregue. Eles continuam gravados em portugues byte a byte -- a porta de tras de quem
    le um dossie sem irmao -- e o par `{chave, args}` vai ao lado, sob `mensagens`.

    O QUE NAO MUDA NESTA PR, e esta dito para ninguem contar com o que nao existe: `efeito.nome`,
    `efeito.banda` (de `BAND_NAMES`), `intervalo.unidade` e `sustentacao` (de `_classify`) continuam
    literais em portugues. Eles nao sao os campos que a E3a nomeia, continuam na divida declarada de
    `tests/pinos_dossie.py`, e a contagem la mede exatamente quanto sobrou.
    """
    if total > n:
        caveats = [*caveats, _m("dossie.metodo.amostra", num_n=_inteiro(n), num_total=_inteiro(total))]
    textos = mensagens.com_irmao({"metodo": method, "hipotese": hypothesis,
                                  "leitura": reading, "ressalvas": caveats})
    return {
        "id": item["id"], "tipo": item["tipo"], "tipo_nome": item["tipo_nome"], "titulo": item["titulo"], "achado": item["por_que"],
        "colunas": item["colunas"], "metodo": textos["metodo"], "hipotese": textos["hipotese"], "n": n, "n_total": total, "estatistica": statistic,
        "p": _clean(p), "p_ajustado": None, "efeito": effect, "intervalo": interval, "leitura": textos["leitura"], "ressalvas": textos["ressalvas"],
        "mensagens": textos["mensagens"],
    }


def _from_secondary(column: str, secondary: tuple[str, ...]) -> str | None:
    return next((alias for alias in secondary if column.startswith(f"{alias}_")), None)


def _groups(con, item: dict, secondary: tuple[str, ...] = ()) -> dict | None:
    dim, metric = item["colunas"]
    d, v = _q(dim), _q(metric)
    origin = _from_secondary(metric, secondary)
    # Atributo de cadastro se repete a cada linha cruzada. Testar as repeticoes inflaria a significancia.
    data, total, n = _sample(con, [f"{d}::VARCHAR", f"{v}::DOUBLE"], f"{d} IS NOT NULL AND {v} IS NOT NULL AND isfinite({v}::DOUBLE)", distinct=bool(origin))
    labels, values = data["c0"].astype(str), np.asarray(data["c1"], dtype=float)
    names, counts = np.unique(labels, return_counts=True)
    minimum = 3 if origin else MIN_GROUP
    groups = {name: values[labels == name] for name, size in zip(names, counts) if size >= minimum}
    if len(groups) < 2:
        return None
    used = sum(len(group) for group in groups.values())
    if len({float(x) for x in np.unique(np.concatenate(list(groups.values())))}) < 2:
        return None
    h, p = stats.kruskal(*groups.values())
    epsilon = float(h) / (used - 1)
    medians = {name: float(np.median(group)) for name, group in groups.items()}
    high, low = max(medians, key=medians.get), min(medians, key=medians.get)
    u = stats.mannwhitneyu(groups[high], groups[low], alternative="two-sided")
    biserial = 2 * float(u.statistic) / (len(groups[high]) * len(groups[low])) - 1
    rng = np.random.default_rng(SEED)
    a, b = groups[high], groups[low]
    if len(a) > 5000:
        a = rng.choice(a, 5000, replace=False)
    if len(b) > 5000:
        b = rng.choice(b, 5000, replace=False)
    boots = [np.median(rng.choice(a, len(a))) - np.median(rng.choice(b, len(b))) for _ in range(BOOTSTRAP_RUNS)]
    low_ci, high_ci = np.percentile(boots, [2.5, 97.5])
    return _result(
        item, _metodo("diferenca", "metodo"),
        # O NOME DA COLUNA ENTRA COMO `dado_`, e nao como `col_`: `col_` resolve o rotulo humanizado
        # na renderizacao, e a frase estatistica do dossie sempre citou o nome CRU. Trocar o prefixo
        # mudaria o portugues entregue em toda hipotese e em toda leitura desta secao.
        _metodo("diferenca", "hipotese", dado_medida=str(metric), dado_grupo=str(dim)), used, total,
        {"nome": "H", "valor": float(h), "gl": len(groups) - 1},
        float(p), {"nome": "ε² (variação explicada pelos postos)", "valor": epsilon, "banda": _band(epsilon, "epsilon2"), "regua": "epsilon2"},
        {"nivel": CONFIDENCE, "inferior": float(low_ci), "superior": float(high_ci), "unidade": f"diferença de medianas ({high} − {low})"},
        _metodo("diferenca", "leitura", dado_maior=str(high), num_mediana_maior=_num(medians[high]),
                dado_menor=str(low), num_mediana_menor=_num(medians[low]), num_bisserial=_num(biserial)),
        [_metodo("diferenca", "causa"), _metodo("diferenca", "nao_parametrico"),
         *([_metodo("diferenca", "repeticao", dado_medida=str(metric), dado_fonte=str(origin),
                    num_usados=_contagem(used))] if origin else [])],
    )


def _concentration(con, item: dict) -> dict | None:
    dim, label = item["colunas"]
    d = _q(dim)
    is_count = label == "registros"
    measure = "count(*)" if is_count else f"sum({_q(label)})"
    rows = con.execute(f"SELECT {d}::VARCHAR, {measure}::DOUBLE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 HAVING {measure} > 0 ORDER BY 2 DESC, 1").fetchall()
    if len(rows) < 2:
        return None
    values = np.array([row[1] for row in rows], dtype=float)
    shares = values / values.sum()
    hhi = float((shares ** 2).sum())
    normalized = (hhi - 1 / len(shares)) / (1 - 1 / len(shares))
    top, top_share = rows[0][0], float(shares[0])
    effect = {"nome": "HHI normalizado (0 = igual, 1 = total concentração)", "valor": normalized, "banda": _band(normalized, "hhi"), "regua": "hhi"}
    # A leitura e a MESMA nos dois ramos, e por isso ela e uma chave so: `concentracao.leitura`. O
    # que muda entre os ramos e o metodo, a hipotese e a ressalva, e cada ramo tem codigo proprio.
    reading = _metodo("concentracao", "leitura", dado_maior=str(top),
                      num_participacao=_num(top_share * 100, 1), num_hhi=_num(hhi * 10000, 0))
    if is_count:
        chi, p = stats.chisquare(values)
        total = int(values.sum())
        return _result(item, _metodo("concentracao_contagem", "metodo"),
                       _metodo("concentracao_contagem", "hipotese", dado_grupo=str(dim)),
                       total, total, {"nome": "χ²", "valor": float(chi), "gl": len(values) - 1}, float(p), effect,
                       {**_wilson(int(values[0]), total), "unidade": f"participação de {top}"}, reading,
                       [_metodo("concentracao_contagem", "ressalva")])
    v = _q(label)
    data, total, n = _sample(con, [f"{d}::VARCHAR", f"{v}::DOUBLE"], f"{d} IS NOT NULL AND {v} IS NOT NULL AND isfinite({v}::DOUBLE)")
    labels, amounts = data["c0"].astype(str), np.asarray(data["c1"], dtype=float)
    rng = np.random.default_rng(SEED)
    if n > BOOTSTRAP_ROWS:
        chosen = rng.choice(n, BOOTSTRAP_ROWS, replace=False)
        labels, amounts = labels[chosen], amounts[chosen]
    flags = labels == top
    boots = []
    for _ in range(BOOTSTRAP_RUNS):
        draw = rng.integers(0, len(amounts), len(amounts))
        whole = amounts[draw].sum()
        if whole > 0:
            boots.append(amounts[draw][flags[draw]].sum() / whole)
    low, high = np.percentile(boots, [2.5, 97.5])
    return _result(item, _metodo("concentracao_valor", "metodo"),
                   _metodo("concentracao_valor", "hipotese"), n, total, None, None, effect,
                   {"nivel": CONFIDENCE, "inferior": float(low), "superior": float(high), "unidade": f"participação de {top}"}, reading,
                   [_metodo("concentracao_valor", "ressalva")])


def _metric_from_label(label: str, profile: dict) -> dict | None:
    if label == "registros":
        return None
    name = label.removeprefix("média de ")
    return next((col for col in profile["detalhe_colunas"] if col["nome"] == name), None)


def _month_rows(con, item: dict, profile: dict):
    time_name, label = item["colunas"][:2]
    time_col = next(col for col in profile["detalhe_colunas"] if col["nome"] == time_name)
    return _monthly(con, time_col, _metric_from_label(label, profile))[0], label


def _trend(con, item: dict, profile: dict) -> dict | None:
    rows, label = _month_rows(con, item, profile)
    typical = _typical_months(rows)
    if len(typical) < 6:
        return None
    x = np.array([entry[0] for entry in typical], dtype=float)
    y = np.array([entry[2] for entry in typical], dtype=float)
    reading = est.trend_reading(y, [int(entry[1][5:7]) for entry in typical])
    tau, p = reading["tau"], reading["p"]
    slope, _intercept, low, high = stats.theilslopes(y, x, CONFIDENCE)
    median = float(np.median(y))
    residual = y - (slope * x + _intercept)
    lag = float(np.corrcoef(residual[:-1], residual[1:])[0, 1]) if len(y) > 3 and np.std(residual[:-1]) and np.std(residual[1:]) else 0.0
    caveats: list = [_metodo("tendencia", "futuro")]
    if abs(lag) > 0.4:
        caveats.append(_metodo("tendencia", "autocorrelacao_corrigida", num_lag=_num(lag))
                       if not reading["sazonal"] else _metodo("tendencia", "autocorrelacao", num_lag=_num(lag)))
    if len(y) < 24:
        caveats.append(_metodo("tendencia", "poucos_meses"))
    elif reading["sazonal"]:
        caveats.append(_metodo("tendencia", "sazonalidade"))
    pct = slope / median * 100 if median else 0
    method = (_metodo("tendencia", "metodo_sazonal") if reading["sazonal"]
              else _metodo("tendencia", "metodo"))
    return _result(item, method, _metodo("tendencia", "hipotese", dado_medida=str(label)), len(y), len(rows),
                   {"nome": "τ", "valor": float(tau)}, float(p), {"nome": "|τ|", "valor": abs(float(tau)), "banda": _band(float(tau), "tau"), "regua": "tau"},
                   {"nivel": CONFIDENCE, "inferior": float(low), "superior": float(high), "unidade": "variação por mês"},
                   _metodo("tendencia", "leitura", num_inclinacao=_num(slope), num_percentual=_num(pct, 1)),
                   caveats)


def _atypical(con, item: dict, profile: dict) -> dict | None:
    rows, label = _month_rows(con, item, profile)
    per_day = not label.startswith("média de")
    values = [v / calendar.monthrange(int(m[:4]), int(m[5:7]))[1] if per_day else v for m, v in rows]
    scores, expected, adjust, _seasonal = est.monthly_outliers(values, [int(m[5:7]) for m, _v in rows])
    scored = [(z, month, value, guess) for z, (month, _v), value, guess in zip(scores, rows, values, expected)]
    if not scored:
        return None
    z, month, value, guess = next((entry for entry in scored if entry[1] == item.get("periodo")), max(scored, key=lambda entry: abs(entry[0])))
    if not guess:
        return None
    gap = value / guess - 1
    # O METODO E A BASE DA COMPARACAO SAO DUAS CHAVES CADA, e nao uma com concatenacao: ate `d5180c8`
    # o metodo era um literal MAIS um sufixo opcional, e frase montada por soma de pedacos nao se
    # traduz -- a ordem das partes e a concordancia mudam de lingua para lingua.
    basis = _metodo("atipico", "base_ajustada" if adjust else "base")
    return _result(item, _metodo("atipico", "metodo_ajustado" if adjust else "metodo"),
                   _metodo("atipico", "hipotese"), len(rows), len(rows),
                   {"nome": "z modificado", "valor": float(z)}, None, {"nome": "Desvio frente ao esperado", "valor": abs(gap), "banda": _band(gap, "desvio"), "regua": "desvio"}, None,
                   _metodo("atipico", "leitura", dado_mes=str(month), num_desvio=_num(abs(gap) * 100, 1),
                           msg_direcao=_metodo("atipico", "acima" if gap > 0 else "abaixo"), msg_base=basis),
                   [_metodo("atipico", "evento")])


def _correlation(con, item: dict, secondary: tuple[str, ...] = ()) -> dict | None:
    left, right = item["colunas"]
    a, b = _q(left), _q(right)
    data, total, n = _sample(con, [f"{a}::DOUBLE", f"{b}::DOUBLE"], f"{a} IS NOT NULL AND {b} IS NOT NULL AND isfinite({a}::DOUBLE) AND isfinite({b}::DOUBLE)")
    x, y = np.asarray(data["c0"], dtype=float), np.asarray(data["c1"], dtype=float)
    if n < 4 or np.std(x) == 0 or np.std(y) == 0:
        return None
    pearson = stats.pearsonr(x, y)
    interval = pearson.confidence_interval(CONFIDENCE)
    spearman = stats.spearmanr(x, y)
    caveats: list = [_metodo("correlacao", "causa")]
    repeated = _from_secondary(left, secondary) or _from_secondary(right, secondary)
    if repeated:
        caveats.append(_metodo("correlacao", "repeticao", dado_fonte=str(repeated)))
    if abs(pearson.statistic - spearman.statistic) > 0.15:
        caveats.append(_metodo("correlacao", "divergem"))
    return _result(item, _metodo("correlacao", "metodo"),
                   _metodo("correlacao", "hipotese", dado_esquerda=str(left), dado_direita=str(right)), n, total,
                   {"nome": "r", "valor": float(pearson.statistic)}, float(pearson.pvalue),
                   {"nome": "|r|", "valor": abs(float(pearson.statistic)), "banda": _band(float(pearson.statistic), "r"), "regua": "r"},
                   {"nivel": CONFIDENCE, "inferior": float(interval.low), "superior": float(interval.high), "unidade": "r de Pearson"},
                   _metodo("correlacao", "leitura", num_pearson=_num(pearson.statistic),
                           num_spearman=_num(spearman.statistic),
                           num_explicada=_num(pearson.statistic ** 2 * 100, 1)), caveats)


def _extremes(con, item: dict, profile: dict) -> dict | None:
    name = item["colunas"][0]
    col = next(c for c in profile["detalhe_colunas"] if c["nome"] == name)
    q1, q3 = col["estatisticas"].get("p25"), col["estatisticas"].get("p75")
    if q1 is None or q3 is None or q3 <= q1:
        return None
    high, low = q3 + 3 * (q3 - q1), q1 - 3 * (q3 - q1)
    v = _q(name)
    flag = f"({v}::DOUBLE > {high!r} OR {v}::DOUBLE < {low!r})"
    k, n, part, whole = con.execute(f"SELECT count(*) FILTER ({flag}), count(*), sum(abs({v}::DOUBLE)) FILTER ({flag}), sum(abs({v}::DOUBLE)) FROM {VIEW_NAME} WHERE {v} IS NOT NULL AND isfinite({v}::DOUBLE)").fetchone()
    if not n or not whole:
        return None
    share = (part or 0) / whole
    return _result(item, _metodo("extremos", "metodo"), _metodo("extremos", "hipotese"), n, n, None, None,
                   {"nome": "Peso dos extremos no total", "valor": share, "banda": _band(share, "peso"), "regua": "peso"},
                   {**_wilson(k, n), "unidade": "proporção de registros extremos"},
                   _metodo("extremos", "leitura", num_extremos=_num(k, 0),
                           num_taxa=_num(k / n * 100), num_peso=_num(share * 100, 1)),
                   [_metodo("extremos", "ressalva")])


def _caution(item: dict, profile: dict) -> dict:
    flagged = [c for c in profile["detalhe_colunas"] if c["nome"] in item["colunas"]]
    worst = max((c["taxa_nulos"] for c in flagged), default=0)
    return _result(item, _metodo("cuidado", "metodo"), _metodo("cuidado", "hipotese"), profile["linhas"], profile["linhas"], None, None,
                   {"nome": "Maior taxa de vazios", "valor": worst, "banda": _band(worst, "peso"), "regua": "peso"}, None,
                   _metodo("cuidado", "leitura", num_colunas=_contagem(len(flagged))),
                   [_metodo("cuidado", "ressalva")])


def evaluate_findings(source: Source, profile: dict, items: list[dict], chosen: list[str], secondary: tuple[str, ...] = ()) -> list[dict]:
    """Avalia todos os pontos e corrige os valores-p por multiplas comparacoes (Benjamini-Hochberg)."""
    con = source.con
    results = []
    for item in items:
        try:
            if item["tipo"] == "diferenca":
                entry = _groups(con, item, secondary)
            elif item["tipo"] == "concentracao":
                entry = _concentration(con, item)
            elif item["tipo"] == "tendencia":
                entry = _trend(con, item, profile)
            elif item["tipo"] == "atipico":
                entry = _atypical(con, item, profile)
            elif item["tipo"] == "correlacao":
                entry = _correlation(con, item, secondary)
            elif item["tipo"] == "extremos":
                entry = _extremes(con, item, profile)
            else:
                entry = _caution(item, profile)
        except (duckdb.Error, ValueError, StopIteration, ZeroDivisionError, FloatingPointError):
            entry = None
        if entry is None:
            entry = _result(item, _metodo("nao_avaliado", "metodo"), _metodo("nao_avaliado", "hipotese"), 0, 0, None, None,
                            {"nome": "Sem medida", "valor": 0.0, "banda": "Desprezível", "regua": "peso"}, None,
                            _metodo("nao_avaliado", "leitura"), [_metodo("nao_avaliado", "ressalva")])
            entry["nao_avaliado"] = True
        entry["escolhido"] = item["id"] in chosen
        results.append(entry)
    tested = [entry for entry in results if entry["p"] is not None]
    if tested:
        adjusted = stats.false_discovery_control([max(entry["p"], 1e-300) for entry in tested], method="bh")
        for entry, value in zip(tested, adjusted):
            entry["p_ajustado"] = float(value)
    for entry in results:
        entry.update(_classify(entry))
    ordem = tuple(RELEVANCIA)  # a ordem de declaracao do enum e a ordem canonica da relevancia
    return sorted(results, key=lambda e: (not e["escolhido"], ordem.index(e["codigo"])))


def _relevancia(codigo: str, sustentacao: str) -> dict:
    """`codigo` e a identidade; `relevancia` e o texto que o leitor ve, vindo do mapa."""
    return {"sustentacao": sustentacao, "relevancia": RELEVANCIA[codigo], "codigo": codigo}


def _classify(entry: dict) -> dict:
    band = entry["efeito"]["banda"]
    by_band = {"Grande": "alta", "Moderado": "moderada", "Pequeno": "baixa", "Desprezível": "baixa"}
    if entry.get("nao_avaliado"):
        return _relevancia("nao_sustentada", "Não avaliado")
    if entry["tipo"] == "cuidado":
        return _relevancia("limitacao", "Limitação dos dados")
    if entry["p_ajustado"] is None:
        return _relevancia(by_band[band], "Descritivo")
    if entry["p_ajustado"] >= ALPHA:
        return _relevancia("nao_sustentada", "Não significativo")
    return _relevancia(by_band[band], "Significativo")


def describe_metrics(source: Source, profile: dict) -> list[dict]:
    rows = []
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] == "metrica"][:10]
    for col in columns:
        v = _q(col["nome"])
        median = "approx_quantile" if profile.get("estatisticas_aproximadas") else "quantile_cont"
        n, mean, sd, q, low, high, skew, kurt = source.con.execute(
            f"SELECT count({v}), avg({v}::DOUBLE), stddev_samp({v}::DOUBLE), {median}({v}::DOUBLE, [0.25, 0.5, 0.75]), min({v}::DOUBLE), max({v}::DOUBLE), skewness({v}::DOUBLE), kurtosis({v}::DOUBLE) "
            f"FROM {VIEW_NAME} WHERE {v} IS NULL OR isfinite({v}::DOUBLE)"
        ).fetchone()
        if not n:
            continue
        margin = float(stats.t.ppf(0.975, n - 1) * sd / math.sqrt(n)) if n > 1 and sd is not None else None
        skew = _clean(skew)
        rows.append({
            "coluna": col["nome"], "n": n, "vazios": col["nulos"], "media": _clean(mean), "ic_inferior": _clean(mean - margin) if margin is not None else None,
            "ic_superior": _clean(mean + margin) if margin is not None else None, "desvio": _clean(sd), "q1": _clean(q[0]), "mediana": _clean(q[1]), "q3": _clean(q[2]),
            "minimo": _clean(low), "maximo": _clean(high), "assimetria": skew, "curtose": _clean(kurt),
            "cv": _clean(sd / abs(mean)) if sd is not None and mean else None,
            "medida_recomendada": "Mediana" if skew is not None and abs(skew) > 1 else "Média",
        })
    return rows


# ------------------------------------------------------------------------------------------------
# A REGRA DE CANONICALIZACAO, escrita UMA VEZ SO.
#
# Soma paralela nao devolve o mesmo bit toda vez: a ordem em que as parcelas se somam muda com o
# escalonamento das threads, e os ultimos digitos vao junto (`0.2914507772020726` contra
# `0.29145077720207263`). Nove digitos significativos sao mais que qualquer numero que o produto
# imprime (o documento arredonda para uma a quatro casas) e menos que o ruido, entao a regra apaga o
# ruido sem apagar informacao.
#
# ELA E UMA SO, de proposito, e `tests/test_hash_do_dossie.py` cobra isso varrendo o fonte atras da
# FORMA da regra -- qualquer formato de nove digitos significativos, com o numero escrito a mao ou
# vindo da constante --, por padrao e nao por texto exato: copia quase nunca e copiada letra por
# letra, e e a copia com outra aparencia que escapa de busca por texto. (O padrao esta escrito la,
# e nao aqui, justamente para este comentario nao casar com ele.)
# Duas regras de canonicalizacao -- ainda que iguais no dia em que sao escritas --
# e como o produto volta a divergir daqui a tres meses: uma e corrigida, a outra nao, e os dois
# lugares que deviam concordar passam a discordar em silencio.
DIGITOS_SIGNIFICATIVOS = 9


def valor_canonico(item):
    """Um escalar na forma canonica. Float perde o ruido do ultimo bit; o resto passa intacto."""
    return float(f"{item:.{DIGITOS_SIGNIFICATIVOS}g}") if isinstance(item, float) else item


def canonico(valor):
    """A MESMA regra, recursiva sobre uma estrutura inteira (dicionario, lista, escalar).

    Nada aqui reordena nem descarta: so os floats mudam de forma. Usada pelo hash do dossie, que
    precisa percorrer a estrutura toda -- um float em qualquer profundidade muda o hash.
    """
    if isinstance(valor, dict):
        return {chave: canonico(item) for chave, item in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [canonico(item) for item in valor]
    return valor_canonico(valor)


def _canonical(rows: list) -> str:
    """Ignora a ordem de empates e ruido de ponto flutuante de somas paralelas."""
    normalized = sorted(json.dumps([valor_canonico(item) for item in row], ensure_ascii=False, default=str) for row in rows)
    return hashlib.sha256("\n".join(normalized).encode("utf-8")).hexdigest()


# Os campos que ficam FORA do payload que o `sha256` cobre, e por que cada um.
#
#   - `sha256`: o proprio selo. Ele nao pode cobrir a si mesmo.
#   - `regra_do_hash`: QUAL regra produziu o selo. Fica fora pelo mesmo motivo -- dentro, o hash
#     passaria a cobrir a declaracao sobre como ele mesmo e calculado, que morde o proprio rabo.
#     Por ficar fora, ele e ROTULO, e nao afirmacao selada: quem confere um dossie antigo usa o
#     campo para saber por qual regra recomputar, e nao como prova de nada.
#
# A lista e usada pelo calculo do hash, e nao conferida contra o dossie: campo ausente (dossie
# gravado antes desta mudanca) simplesmente nao esta no dicionario, e `in` ja responde isso.
FORA_DO_HASH = ("sha256", "regra_do_hash")

# A ERA do selo. O dossie gravado ANTES desta mudanca nao tem o campo, e o `sha256` dele foi
# calculado sobre o JSON em precisao total -- por isso recomputar um dossie antigo com o codigo de
# hoje da outro valor. Nenhum caminho do produto recomputa um hash guardado (conferido por teste em
# `tests/test_hash_do_dossie.py`), entao nenhum dossie ja emitido e invalidado retroativamente: a
# revisao do auditor compara o que ela GRAVOU com o campo GRAVADO no dossie, e os dois sao de antes.
REGRA_DO_HASH = "sha256-json-canonico-9g"


def hash_do_dossie(dossie: dict) -> str:
    """O `sha256` do dossie, sobre a forma CANONICA -- o selo que o documento imprime.

    Por que a canonicalizacao e aqui e nao no campo: o dossie GRAVADO continua com a precisao total
    de cada numero (quem recalcula fora do programa confere o valor cheio, e as linhas de painel
    nao mudam de comportamento). O que fica canonico e so o que entra no hash.
    """
    corpo = {chave: valor for chave, valor in dossie.items() if chave not in FORA_DO_HASH}
    bruto = json.dumps(canonico(corpo), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


# Causa provavel de uma divergencia, em linguagem simples, com o que o analista deve fazer.
#
# OS TRES CODIGOS SAO A IDENTIDADE e ficam aqui; o TEXTO de cada um passa a vir do catalogo, por
# `dossie.divergencia.<codigo>.{causa,causa_minuscula,explicacao,correcao}`. O diagnostico e GRAVADO
# dentro do dossie (`reprodutibilidade.paineis[].diagnostico`), entao ele ganha irmao `mensagens` ao
# lado, como todo campo gravado desta superficie.
CAUSA_PADRAO = "desatualizado"
CAMPOS_DA_CAUSA = ("causa", "explicacao", "correcao")
# A FORMA MINUSCULA E CHAVE PROPRIA, e nao `.lower()` sobre o rotulo. Duas razoes medidas: a
# gramatica do catalogo nao tem funcao de caixa (de proposito -- caixa e regra de lingua, e `lower()`
# em turco baixa `I` para `ı`), e a frase da sintese insere a causa NO MEIO de uma oracao, onde cada
# lingua decide a propria caixa. Com chave propria, o ingles da E3b escolhe; com `.lower()`, nao.
SUFIXO_MINUSCULO = "_minuscula"

# O limite de linhas guardadas entra como ARGUMENTO e nao dentro da frase: ele e numero do produto
# (`analysis.MAX_ROWS`) e congela-lo no texto obrigaria a editar o catalogo -- em TODO idioma -- no
# dia em que o limite mudar. Ate `d5180c8` ele era interpolado por f-string na importacao do modulo.
ARGS_DA_CAUSA = {"corte": {"explicacao": {"num_limite": _inteiro(MAX_ROWS)}}}


def _mensagens_da_causa(codigo: str) -> dict:
    """Os tres campos de texto de uma causa de divergencia, como especificacao."""
    extras = ARGS_DA_CAUSA.get(codigo, {})
    return {campo: _m(f"dossie.divergencia.{codigo}.{campo}", **extras.get(campo, {}))
            for campo in CAMPOS_DA_CAUSA}


def _causa(codigo: str) -> dict:
    """Uma causa provavel: os tres textos em portugues, com o irmao `mensagens` ao lado."""
    return mensagens.com_irmao(_mensagens_da_causa(codigo))


DIVERGENCE_CAUSES = {codigo: _causa(codigo) for codigo in ("instavel", "corte", CAUSA_PADRAO)}


def _rows_changed(before: list, after: list) -> int:
    """Quantas linhas mudaram, ignorando a ordem: uma linha trocada conta uma vez, e nao duas."""
    def key(row):
        return json.dumps([valor_canonico(item) for item in row], ensure_ascii=False, default=str)
    left, right = {}, {}
    for row in before:
        left[key(row)] = left.get(key(row), 0) + 1
    for row in after:
        right[key(row)] = right.get(key(row), 0) + 1
    only_before = sum(max(0, left.get(k, 0) - right.get(k, 0)) for k in left)
    only_after = sum(max(0, right.get(k, 0) - left.get(k, 0)) for k in right)
    return max(only_before, only_after)


def _diagnose(source: Source, panel: dict, before: dict, after: dict) -> dict:
    """Investiga por que o painel nao repetiu o resultado guardado. So contagens, nunca valores."""
    again = run_panel(source, panel)
    if not again.get("erro") and _canonical(again["linhas"]) != _canonical(after["linhas"]):
        cause = "instavel"
    elif after.get("truncado") or before.get("truncado"):
        cause = "corte"
    else:
        cause = "desatualizado"
    stored, now = before.get("linhas", []), after.get("linhas", [])
    return {"codigo": cause, **DIVERGENCE_CAUSES[cause], "linhas_guardadas": len(stored), "linhas_agora": len(now), "linhas_diferentes": _rows_changed(stored, now)}


def mensagem_de_divergencia(row: dict) -> dict:
    """A frase curta da sintese como ESPECIFICACAO: qual painel, o que houve e como corrigir.

    O CODIGO VEM DO DIAGNOSTICO e cai em `CAUSA_PADRAO` quando nao ha diagnostico -- exatamente o
    `row.get("diagnostico") or DIVERGENCE_CAUSES["desatualizado"]` que `divergence_text` sempre fez.
    Codigo gravado que nenhuma causa conhece tambem cai no padrao, em vez de estourar `KeyError` no
    caminho que monta o parecer: um dossie que nao se consegue gerar e pior que um dossie que nomeia
    a causa pelo padrao.
    """
    diagnostico = row.get("diagnostico") or {}
    codigo = diagnostico.get("codigo")
    if codigo not in DIVERGENCE_CAUSES:
        codigo = CAUSA_PADRAO
    return _m("dossie.divergencia.frase", dado_titulo=str(row.get("titulo", "")),
              msg_causa=_m(f"dossie.divergencia.{codigo}.causa{SUFIXO_MINUSCULO}"),
              msg_correcao=_m(f"dossie.divergencia.{codigo}.correcao"))


def check_reproducibility(source: Source, doc: dict) -> dict:
    stored = doc["resultado"]["paineis"]
    same_source = source.sha256 == doc["resultado"]["fonte_hash"]
    rows = []
    for panel in doc["paineis"]:
        before = stored.get(panel["id"]) or {}
        after = run_panel(source, panel)
        diagnosis = None
        if after.get("erro") or before.get("erro"):
            codigo = "com_erro"
        elif _canonical(before.get("linhas", [])) == _canonical(after["linhas"]):
            codigo = "reproduzido"
        else:
            codigo = "fonte_alterada" if not same_source else "divergente"
            if same_source:
                diagnosis = _diagnose(source, panel, before, after)
        rows.append({"id": panel["id"], "titulo": panel["titulo"], "sql": panel["sql"], "linhas": len(after.get("linhas", [])), "sha256": before.get("sha256"),
                     "status": REPRODUCAO[codigo], "codigo": codigo, "diagnostico": diagnosis})
    # Contado por codigo; `contagem` e so o mesmo numero sob a chave gravada, para o cofre nao mudar
    # de formato. Renomear o rotulo nao mexe nestes numeros, e e isso que torna a renomeacao inocua.
    by_code = {codigo: sum(1 for row in rows if row["codigo"] == codigo) for codigo in REPRODUCAO}
    counts = {chave: by_code[codigo] for codigo, chave in CHAVE_GRAVADA_DE_CONTAGEM.items()}
    return {"fonte_inalterada": same_source, "paineis": rows, "contagem": counts, "contagem_codigo": by_code, "total": len(rows)}


def divergence_text(row: dict) -> str:
    """A MESMA frase em portugues, renderizada do irmao. O texto que o parecer grava."""
    return mensagens.em_portugues(mensagem_de_divergencia(row))


def _dimensao(codigo: str, nota: float, **args) -> dict:
    """Uma dimensao da aptidao: `nome` e `leitura` por chave, com o texto portugues gravado ao lado.

    A ORDEM DAS CHAVES E A DE `d5180c8` (`nome`, `nota`, `leitura`), e o irmao vem por ultimo: a
    ordem nao entra no selo (ele serializa com `sort_keys`), mas entra no JSON que um auditor abre.
    """
    irmao = {"nome": _m(f"dossie.aptidao.{codigo}.nome"),
             "leitura": _m(f"dossie.aptidao.{codigo}.leitura", **args)}
    textos = mensagens.com_irmao(irmao)
    return {"nome": textos["nome"], "nota": nota, "leitura": textos["leitura"],
            "mensagens": textos["mensagens"]}


def fitness(profile: dict, cleaning: dict, joins: list[dict]) -> dict:
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    rows = max(profile["linhas"], 1)
    completeness = 1 - (sum(c["taxa_nulos"] for c in columns) / len(columns) if columns else 0)
    clean_columns = sum(1 for c in columns if not any(p["severidade"] == "alerta" for p in c["problemas"]))
    dimensions = [
        _dimensao("completude", completeness * 100,
                  num_taxa=mensagens.percentual(completeness * 100, 1, milhar=False)),
        _dimensao("consistencia", clean_columns / len(columns) * 100 if columns else 0,
                  num_limpas=_contagem(clean_columns), num_colunas=_contagem(len(columns))),
    ]
    if profile["linhas_duplicadas"] is not None:
        unique = 1 - profile["linhas_duplicadas"] / rows
        dimensions.append(_dimensao("unicidade", unique * 100,
                                    num_duplicadas=_contagem(profile["linhas_duplicadas"])))
    adjusted = cleaning.get("valores_anulados", 0)
    cells = rows * max(len(profile["detalhe_colunas"]), 1)
    dimensions.append(_dimensao("validade", (1 - adjusted / cells) * 100,
                                num_anulados=_contagem(adjusted)))
    if joins:
        coverage = min(item["taxa"] for item in joins)
        dimensions.append(_dimensao("cobertura", coverage * 100,
                                    num_taxa=mensagens.percentual(coverage * 100, 1, milhar=False)))
    score = sum(item["nota"] for item in dimensions) / len(dimensions)
    codigo = "alta" if score >= 90 else "adequada" if score >= 75 else "baixa" if score >= 60 else "insuficiente"
    return {"nota": score, "faixa": FAIXA[codigo], "codigo": codigo, "dimensoes": dimensions}


def _period(source: Source, profile: dict) -> dict | None:
    # Uma data igual em todas as linhas, como a data de geracao do arquivo, nao define o periodo.
    times = [c for c in profile["detalhe_colunas"] if c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["distintos"] > 1]
    if not times:
        return None
    col = times[0]
    low, high = source.con.execute(f"SELECT min({_q(col['nome'])})::DATE, max({_q(col['nome'])})::DATE FROM {VIEW_NAME}").fetchone()
    if low is None:
        return None
    months = (high.year - low.year) * 12 + high.month - low.month + 1
    return {"coluna": col["nome"], "inicio": low.isoformat(), "fim": high.isoformat(), "meses": months}


def _criterion(criterio: dict, resultado: dict, codigo: str, porque: dict) -> dict:
    """`codigo` decide; `avaliacao` e o texto para o leitor.

    OS TRES CAMPOS DE TEXTO CHEGAM COMO ESPECIFICACAO e saem gravados nos dois: o portugues, que e a
    porta de tras, e o irmao `mensagens`, que `audit_report` renderiza no idioma da analise. A ordem
    das chaves e a de `d5180c8`, com o irmao no fim.
    """
    textos = mensagens.com_irmao({"criterio": criterio, "resultado": resultado, "porque": porque})
    return {"criterio": textos["criterio"], "resultado": textos["resultado"],
            "avaliacao": AVALIACAO[codigo], "codigo": codigo, "porque": textos["porque"],
            "mensagens": textos["mensagens"]}


def _criterio(codigo: str, campo: str, **args) -> dict:
    """A especificacao de um campo de texto de um criterio. UM lugar monta a chave, e nao seis."""
    return _m(f"dossie.criterio.{codigo}.{campo}", **args)


def _relevance_of_analysis(profile: dict, period: dict | None, fit: dict, findings: list[dict], summary: dict, joins: list[dict]) -> list[dict]:
    selected = [f for f in findings if f["escolhido"]] or findings
    supported = [f for f in selected if f["codigo"] in {"alta", "moderada"}]
    rows = profile["linhas"]
    repro = summary["contagem_codigo"]
    criteria = [
        _criterion(_criterio("volume", "criterio"),
                   _criterio("volume", "resultado", num_registros=_inteiro(rows)),
                   "adequado" if rows >= 1000 else "atencao" if rows >= 100 else "insuficiente",
                   _criterio("volume", "porque")),
        _criterion(_criterio("temporal", "criterio"),
                   # A CONTAGEM DE MESES E CRUA, como a f-string a escrevia: `plural` com `#` dentro
                   # chamaria `formato.inteiro`, que AGRUPA -- `1.032 meses` onde `d5180c8` escreve
                   # `1032 meses`. Entao `n_meses` escolhe o ramo e `num_meses` escreve o numero.
                   _criterio("temporal", "resultado", n_meses=period["meses"],
                             num_meses=_contagem(period["meses"])) if period
                   else _criterio("temporal", "sem_data"),
                   "nao_aplicavel" if not period else "adequado" if period["meses"] >= 24 else "atencao",
                   _criterio("temporal", "porque")),
        # O rotulo da faixa sai por `para_documento`, nao por subscrito: este texto e GRAVADO no
        # dossie e impresso na secao 3 do documento entregue, entao rotulo congelado aqui chega ao
        # cliente sem passar pela identidade -- o mesmo sitio que a trilha era. O IRMAO sai por
        # `mensagem_para_documento`, que e a mesma arvore de decisao com a chave no lugar do texto.
        _criterion(_criterio("aptidao", "criterio"),
                   _criterio("aptidao", "resultado",
                             num_nota=mensagens.numero(fit["nota"], 1, milhar=False),
                             msg_faixa=mensagem_para_documento(fit, "faixa")),
                   "adequado" if fit["nota"] >= 75 else "atencao" if fit["nota"] >= 60 else "insuficiente",
                   _criterio("aptidao", "porque")),
        _criterion(_criterio("sustentacao", "criterio"),
                   _criterio("sustentacao", "resultado", num_sustentados=_contagem(len(supported)),
                             num_selecionados=_contagem(len(selected))),
                   "adequado" if supported else "atencao",
                   _criterio("sustentacao", "porque")),
        _criterion(_criterio("reproducao", "criterio"),
                   _criterio("reproducao", "resultado",
                             num_reproduzidos=_contagem(repro["reproduzido"]),
                             num_total=_contagem(summary["total"])),
                   "adequado" if repro["reproduzido"] == summary["total"] else "insuficiente" if repro["divergente"] else "atencao",
                   _criterio("reproducao", "porque")),
    ]
    if joins:
        worst = min(item["taxa"] for item in joins)
        criteria.append(_criterion(
            _criterio("cobertura", "criterio"),
            _criterio("cobertura", "resultado",
                      num_taxa=mensagens.percentual(worst * 100, 1, milhar=False)),
            "adequado" if worst >= 0.95 else "atencao" if worst >= 0.7 else "insuficiente",
            _criterio("cobertura", "porque")))
    return criteria


def _parecer(codigo: str, motivos: list) -> dict:
    """`codigo` e a identidade do parecer; `situacao` e o texto que o auditor le.

    `motivos` chega como LISTA DE ESPECIFICACAO e e gravada nas duas formas: a lista de texto em
    portugues (porta de tras) e a lista de especificacao sob `mensagens.motivos`. Elas sao
    renderizadas item a item e nunca juntadas -- o documento imprime um marcador por motivo.
    """
    textos = mensagens.com_irmao({"motivos": motivos})
    return {"situacao": SITUACAO[codigo], "codigo": codigo, "motivos": textos["motivos"],
            "mensagens": textos["mensagens"]}


def _sem_repetir(especificacoes: list) -> list:
    """A lista sem motivos repetidos, pela ORDEM DE CHEGADA. O `dict.fromkeys` de `d5180c8`.

    A DEDUPLICACAO E PELO TEXTO EM PORTUGUES, e nao pela especificacao: duas especificacoes podem
    diferir num campo que nao chega ao leitor (um argumento numerico com a mesma forma) e duas iguais
    sao dicionarios distintos, que nao sao hashaveis nem comparaveis por identidade. O que o parecer
    nao pode ter e a MESMA FRASE duas vezes, e e a frase que se compara.

    E ela so e chamada onde `d5180c8` tambem deduplicava -- no cruzamento dos motivos do parecer com
    os itens bloqueantes do checklist. `_opinion` nao deduplica, e continua nao deduplicando:
    acrescentar a deduplicacao la mudaria o parecer de uma analise com dois motivos iguais, que e
    mudanca de portugues entregue.
    """
    vistos: set[str] = set()
    saida: list = []
    for especificacao in especificacoes:
        texto = mensagens.em_portugues(especificacao)
        if texto in vistos:
            continue
        vistos.add(texto)
        saida.append(especificacao)
    return saida


def _motivo_do_criterio(item: dict) -> dict:
    """`<criterio>: <resultado>.` como especificacao, reusando o IRMAO do proprio criterio.

    O PAR VEM DO CRITERIO e nao e remontado: o motivo do parecer cita literalmente dois campos que o
    criterio ja gravou, e remonta-los daria ao parecer uma chance de discordar do criterio que o
    documento imprime tres secoes depois.
    """
    irmao = item.get(mensagens.CAMPO_DO_IRMAO) or {}
    return _m("dossie.parecer.criterio",
              msg_criterio=irmao.get("criterio", item["criterio"]),
              msg_resultado=irmao.get("resultado", item["resultado"]))


# A AREA de checklist cujo item critico NAO vira motivo de parecer, pelo mesmo motivo do criterio de
# reproducao logo abaixo: a divergencia ja entra no parecer com o nome do painel e a correcao, e a
# linha generica seria a mesma noticia duas vezes. E, como la, a comparacao era pelo TEXTO EM
# PORTUGUES (`item["area"] != "Reprodução"`) e passa a ser por CODIGO, lido da chave do irmao.
AREA_FORA_DO_PARECER = "reproducao"

# O criterio cujo `insuficiente` NAO vira motivo de parecer: a divergencia de reproducao ja entra
# com o nome do painel e a correcao, e a linha generica seria a mesma noticia duas vezes. A
# comparacao e por CODIGO desde esta PR -- antes era pelo texto em portugues `"Reprodutibilidade"`,
# que e o unico lugar do produto em que uma decisao dependia de um rotulo traduzivel.
CRITERIO_FORA_DO_PARECER = "reproducao"


def _codigo_do_criterio(item: dict) -> str:
    """A identidade de um criterio, LIDA DA CHAVE do irmao -- nunca do rotulo em portugues.

    ERA ESTE O UNICO SITIO do produto em que uma DECISAO dependia de texto traduzivel: `_opinion`
    comparava `item["criterio"] != "Reprodutibilidade"` para nao repetir, como motivo generico, a
    divergencia que ja entra com o nome do painel. No dia em que o criterio sair em ingles, aquela
    comparacao daria falso para todo criterio e o parecer ganharia a linha repetida -- em silencio, e
    so no idioma traduzido. A identidade agora sai da chave, que nao muda de lingua.

    Criterio sem irmao (nao ha nenhum; `_relevance_of_analysis` sempre o grava) devolve vazio, que
    nao e igual a codigo nenhum -- o lado conservador: o motivo entra, como entrava antes.
    """
    chave = ((item.get(mensagens.CAMPO_DO_IRMAO) or {}).get("criterio") or {}).get("chave", "")
    if not chave.startswith(CHAVE_DO_CRITERIO):
        return ""
    return chave[len(CHAVE_DO_CRITERIO):].partition(".")[0]


def _opinion(criteria: list[dict], chain_ok: bool, summary: dict) -> dict:
    reasons: list = []
    if not chain_ok:
        reasons.append(_m("dossie.parecer.trilha_alterada"))
    reasons += [mensagem_de_divergencia(row) for row in summary["paineis"] if row["codigo"] == "divergente"]
    reasons += [_motivo_do_criterio(item) for item in criteria
                if item["codigo"] == "insuficiente" and _codigo_do_criterio(item) != CRITERIO_FORA_DO_PARECER]
    if reasons:
        return _parecer("nao_apta", reasons)
    warnings: list = [_motivo_do_criterio(item) for item in criteria if item["codigo"] == "atencao"]
    if not summary["fonte_inalterada"]:
        warnings.append(_m("dossie.parecer.fonte_mudou"))
    com_erro = summary["contagem_codigo"]["com_erro"]
    if com_erro:
        warnings.append(_m("dossie.parecer.paineis_com_erro", num_com_erro=_contagem(com_erro)))
    if warnings:
        return _parecer("apta_com_ressalvas", warnings)
    return _parecer("apta", [_m("dossie.parecer.tudo_atendido")])


CRITERIA_TEXT = [
    {"termo": "Valor-p ajustado", "definicao": "Probabilidade de observar um resultado tão extremo se não houvesse efeito, corrigida por Benjamini-Hochberg porque vários testes são feitos ao mesmo tempo. Considera-se significativo abaixo de 0,05."},
    {"termo": "Tamanho de efeito", "definicao": "Mede a importância prática. Em bases grandes, efeitos mínimos ficam significativos, por isso a relevância depende do efeito e não só do valor-p."},
    {"termo": "Intervalo de confiança de 95%", "definicao": "Faixa de valores compatíveis com os dados, considerando a variação amostral."},
    {"termo": "ε² (Kruskal-Wallis)", "definicao": "Pequeno a partir de 0,01, moderado de 0,06 e grande de 0,14."},
    {"termo": "r e τ", "definicao": "Pequeno a partir de 0,1, moderado de 0,3 e grande de 0,5, em valor absoluto."},
    {"termo": "HHI normalizado", "definicao": "Pequeno a partir de 0,05, moderado de 0,15 e grande de 0,25."},
    {"termo": "Relevância", "definicao": "Alta para efeito grande, moderada para efeito moderado e baixa para efeito pequeno. Testes não significativos ficam como não sustentados."},
    {"termo": "Situação da análise", "definicao": "Não apta se houver divergência, trilha alterada ou critério insuficiente. Apta com ressalvas se houver critério em atenção. Apta nos demais casos."},
    {"termo": "Conciliação", "definicao": "Compara linhas, preenchimento e somas da fonte bruta com a base analisada, por um cálculo independente da higienização."},
    {"termo": "Materialidade de referência", "definicao": "0,5% do maior total somável. É um ponto de partida: o auditor deve aplicar a materialidade definida para o trabalho."},
    {"termo": "Lei de Benford", "definicao": "Distribuição esperada do primeiro dígito em valores de várias ordens de grandeza. Pelo MAD de Nigrini: até 0,006 próxima, até 0,012 aceitável, até 0,015 marginal, acima disso não conformidade."},
    {"termo": "V de Cramér", "definicao": "Mede a associação entre estar vazio e pertencer a um grupo. A partir de 0,1, com valor-p abaixo de 0,05, os vazios são tratados como concentrados."},
    {"termo": "Replicação em duas metades", "definicao": "A base é dividida por hash. O achado é estável se a direção e a ordem dos grupos se repetem nas duas partes."},
    {"termo": "Referências", "definicao": "Conceitos inspirados em ISA 500 (evidência), ISA 520 (procedimentos analíticos), ISA 530 (amostragem) e nas dimensões de qualidade do DAMA-DMBOK. O dossiê não atesta conformidade a essas normas."},
    {"termo": "População ou amostra", "definicao": "Se a base contém todos os registros do período, ela é um censo: o valor-p indica se o padrão é distinguível de variação aleatória, e o tamanho de efeito é a principal medida."},
]


def build_dossier(doc: dict, source: Source, events: list[dict], chain: tuple, joins: list[dict], controls: dict, sources: list[dict]) -> dict:
    result = doc["resultado"]
    profile = result["perfil"]
    cleaning = doc.get("higienizacao_registro") or {}
    findings = evaluate_findings(source, profile, doc.get("focos") or [], doc.get("focos_escolhidos") or [], tuple(item["direita"] for item in joins))
    reproduction = check_reproducibility(source, doc)
    fit = fitness(profile, cleaning, joins)
    period = _period(source, profile)
    criteria = _relevance_of_analysis(profile, period, fit, findings, reproduction, joins)
    chain_ok, chain_total, chain_bad = chain
    opinion = _opinion(criteria, chain_ok, reproduction)
    selected = [f for f in findings if f["escolhido"]] or findings
    caveats = list(dict.fromkeys(item for finding in selected for item in finding["ressalvas"]))
    if profile.get("estatisticas_aproximadas"):
        caveats.insert(0, "Base grande: percentis e contagens de distintos do perfil são aproximados, e duplicatas não foram calculadas.")
    protected = {k: v for k, v in doc.get("decisoes", {}).items() if v != "manter"}
    if protected:
        caveats.append("Colunas protegidas não participam dos testes estatísticos.")
    identity = doc.get("identificacao") or {}
    kept_personal = personal_columns([c["nome"] for c in profile["detalhe_colunas"] if c["classe"] != "protegida" and not c.get("pseudonimizada")])
    dossier = {
        "gerado_em": datetime.now(timezone.utc).isoformat(), "versao_dados": result["versao"],
        "ambiente": {"safe_analytics": __version__, "python": platform.python_version(), "duckdb": duckdb.__version__, "scipy": scipy.__version__, "numpy": np.__version__},
        "identificacao": {"analise": doc["nome"], "empresa": identity.get("empresa", ""), "analista": identity.get("analista", ""), "cargo": identity.get("cargo", ""), "contato": identity.get("contato", "")},
        "parecer": {**opinion, "aptidao": fit["nota"], "achados_relevantes": sum(1 for f in selected if f["codigo"] in {"alta", "moderada"}), "achados_total": len(selected),
                    "reproduzidos": reproduction["contagem_codigo"]["reproduzido"], "paineis": reproduction["total"], "trilha_integra": chain_ok},
        "escopo": {"linhas": profile["linhas"], "colunas": profile["colunas"], "periodo": period, "fonte_hash": result["fonte_hash"], "dados_de": result["atualizado_em"], "aproximado": bool(profile.get("estatisticas_aproximadas"))},
        "criterios_analise": criteria, "aptidao": fit,
        "tratamento": {"protecao": [{"coluna": k, "acao": v} for k, v in protected.items()], "higienizacao": {key: value for key, value in cleaning.items() if key != "colunas"},
                       "colunas": cleaning.get("colunas", []), "cruzamento": joins},
        "resultados": findings, "descritivas": describe_metrics(source, profile), "reprodutibilidade": reproduction, "ressalvas": caveats,
        "trilha": {"integra": chain_ok, "eventos_totais": chain_total, "primeiro_invalido": chain_bad, "eventos": events}, "glossario": CRITERIA_TEXT,
        "linhagem": sources, "conciliacao": reconcile(controls, source, cleaning, doc.get("decisoes", {}), {c["nome"] for c in profile["detalhe_colunas"] if c["classe"] == "metrica"}), "integridade": integrity(source, profile, joins),
        "robustez": robustness(source, selected), "sensibilidade": sensitivity(source, profile), "amostra": test_sample(source, profile),
        "alteracoes_manuais": manual_changes(doc), "pessoais_sem_mascara": kept_personal,
    }
    checklist = build_checklist(dossier)
    dossier["checklist"] = checklist
    dossier["pontos"] = audit_points(checklist)
    # O parecer considera tambem os procedimentos de auditoria, e nao so os testes estatisticos.
    # A divergencia de reproducao ja entra no parecer com o nome do painel e a correcao.
    # A EVIDENCIA DO ITEM ENTRA COMO `dado_`, E ISSO E DECISAO DECLARADA: ela e montada A PARTIR DA
    # BASE (contagens, nomes de coluna, meses) e nao tem conjunto finito de chaves, entao ela e DADO
    # e dado nao se traduz. Ela esta na gaveta `dado` do inventario da E1, com o caso que afirma que
    # nenhum literal de catalogo aparece nela. A `pergunta`, essa, vem do irmao do proprio item.
    blocking = [_m("dossie.parecer.item_bloqueante",
                   msg_pergunta=(item.get(mensagens.CAMPO_DO_IRMAO) or {}).get("pergunta", item["pergunta"]),
                   dado_evidencia=str(item["evidencia"]))
                for item in checklist
                if item["codigo"] == "nao_conforme" and item["critico"]
                and codigo_da_area(item) != AREA_FORA_DO_PARECER]
    if reproduction["contagem_codigo"]["divergente"] and dossier["parecer"]["codigo"] != "nao_apta":
        dossier["parecer"].update(_parecer("nao_apta", [mensagem_de_divergencia(row) for row in reproduction["paineis"] if row["codigo"] == "divergente"]))
    attention = sum(1 for item in checklist if item["codigo"] == "atencao")
    if blocking:
        reasons = (dossier["parecer"].get(mensagens.CAMPO_DO_IRMAO) or {}).get("motivos", []) if dossier["parecer"]["codigo"] == "nao_apta" else []
        dossier["parecer"].update(_parecer("nao_apta", _sem_repetir([*reasons, *blocking])))
    elif attention and dossier["parecer"]["codigo"] == "apta":
        dossier["parecer"].update(_parecer("apta_com_ressalvas",
                                           [_m("dossie.parecer.checklist_em_atencao",
                                               num_atencao=_contagem(attention))]))
    # Contado por codigo. `checklist` repete os mesmos numeros sob a chave gravada no cofre, que nao
    # pode mudar; `checklist_codigo` e o irmao que o resto do programa le.
    por_codigo = {codigo: sum(1 for item in checklist if item["codigo"] == codigo) for codigo in CHAVE_GRAVADA_DE_CHECKLIST}
    dossier["parecer"]["checklist"] = {chave: por_codigo[codigo] for codigo, chave in CHAVE_GRAVADA_DE_CHECKLIST.items()}
    dossier["parecer"]["checklist_codigo"] = por_codigo
    return dossier
