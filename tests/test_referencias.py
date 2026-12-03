"""Conferencia dos numeros contra referencias independentes.

Cada teste compara uma ferramenta estatistica do programa com uma implementacao de outra origem:
funcoes do SciPy, valores publicados em artigos e livros, ou um calculo por outro caminho
(por exemplo, o jackknife para o erro HC3 e a otimizacao numerica para a regressao logistica).
Assim um erro de formula aparece aqui, e nao no relatorio de um cliente. So dados sinteticos.
"""

import math

import numpy as np
import pytest
from scipy import optimize, stats

from safe_analytics import estatistica as est
from safe_analytics.ciencia import _auc, _logistic, _logrank


@pytest.fixture(scope="module")
def rng():
    return np.random.default_rng(20261203)


# ---------------------------------------------------------------- correcoes e intervalos


def test_benjamini_hochberg_igual_ao_scipy(rng):
    p = rng.uniform(0, 0.2, 40).tolist()
    assert est.bh(p) == pytest.approx(stats.false_discovery_control(p, method="bh").tolist())


def test_holm_igual_a_definicao_passo_a_passo(rng):
    p = rng.uniform(0, 0.1, 15).tolist()
    order = np.argsort(p)
    m = len(p)
    esperado = np.empty(m)
    corrente = 0.0
    for posicao, i in enumerate(order):
        corrente = max(corrente, min(1.0, (m - posicao) * p[i]))
        esperado[i] = corrente
    assert est.holm(p) == pytest.approx(esperado.tolist())


@pytest.mark.parametrize("k,n", [(0, 20), (3, 50), (50, 100), (97, 100), (1234, 5000)])
def test_wilson_igual_ao_scipy(k, n):
    ref = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
    assert est.wilson(k, n) == pytest.approx((ref.low, ref.high), abs=1e-9)


def test_intervalo_da_media_igual_ao_scipy(rng):
    x = rng.normal(50, 12, 37)
    ref = stats.t.interval(0.95, len(x) - 1, loc=x.mean(), scale=stats.sem(x))
    assert est.mean_ci(len(x), x.mean(), x.var(ddof=1)) == pytest.approx(ref)


def test_welch_igual_ao_scipy(rng):
    a, b = rng.normal(10, 2, 40), rng.normal(11, 5, 70)
    p, (low, high) = est.welch(len(a), a.mean(), a.var(ddof=1), len(b), b.mean(), b.var(ddof=1))
    ref = stats.ttest_ind(b, a, equal_var=False)
    ci = ref.confidence_interval(0.95)
    assert p == pytest.approx(ref.pvalue) and (low, high) == pytest.approx((ci.low, ci.high))


def test_duas_proporcoes_igual_ao_qui_quadrado_sem_correcao():
    p = est.two_proportions(120, 1000, 150, 1000)
    ref = stats.chi2_contingency([[120, 880], [150, 850]], correction=False)
    assert p == pytest.approx(ref.pvalue)


def test_eta_quadrado_p_igual_a_anova_do_scipy(rng):
    grupos = [rng.normal(m, 1, 30) for m in (0, 0.3, 0.6)]
    todos = np.concatenate(grupos)
    entre = sum(len(g) * (g.mean() - todos.mean()) ** 2 for g in grupos)
    eta = entre / ((todos - todos.mean()) ** 2).sum()
    assert est.eta_squared_p(eta, 3, len(todos)) == pytest.approx(stats.f_oneway(*grupos).pvalue)


# ---------------------------------------------------------------- tendencia, mudanca e concentracao


def test_mann_kendall_tau_e_inclinacao_iguais_ao_scipy(rng):
    y = np.arange(9) * 0.5 + rng.normal(0, 1, 9)  # n < 10: sem correcao de autocorrelacao
    found = est.mann_kendall(y)
    assert found["tau"] == pytest.approx(stats.kendalltau(np.arange(9), y).statistic)
    assert found["inclinacao"] == pytest.approx(stats.theilslopes(y, np.arange(9)).slope)
    # Valor-p de livro (Gilbert, 1987): z = (S - 1) / raiz(var), var = n(n-1)(2n+5)/18 sem empates.
    s = sum(np.sign(y[j] - y[i]) for i in range(8) for j in range(i + 1, 9))
    z = (s - np.sign(s)) / math.sqrt(9 * 8 * 23 / 18)
    assert found["p"] == pytest.approx(2 * stats.norm.sf(abs(z)))


def test_pettitt_igual_a_forca_bruta(rng):
    y = np.r_[rng.normal(0, 1, 20), rng.normal(2, 1, 20)]
    n = len(y)
    u = [sum(np.sign(y[i] - y[j]) for i in range(t + 1) for j in range(t + 1, n)) for t in range(n - 1)]
    k = int(np.argmax(np.abs(u)))
    found = est.pettitt(y)
    assert found["posicao"] == k + 1 and 18 <= k + 1 <= 23
    assert found["p"] == pytest.approx(min(1.0, 2 * math.exp(-6 * u[k] ** 2 / (n ** 3 + n ** 2))))


def test_gini_confere_com_casos_de_livro():
    assert est.gini([5, 5, 5, 5]) == pytest.approx(0.0)
    assert est.gini([0, 0, 0, 10]) == pytest.approx(0.75)  # (n - 1) / n
    valores = np.array([1.0, 2, 3, 4, 10])
    media_diferencas = np.abs(valores[:, None] - valores[None, :]).sum() / (2 * len(valores) ** 2 * valores.mean())
    assert est.gini(valores) == pytest.approx(media_diferencas)


def test_dunn_igual_a_implementacao_independente(rng):
    grupos = [rng.normal(m, 1, n) for m, n in ((0, 25), (0.8, 30), (0.1, 20))]
    dados = np.concatenate(grupos)
    postos = stats.rankdata(dados)
    n = len(dados)
    inicio, medias = 0, []
    for g in grupos:
        medias.append(postos[inicio:inicio + len(g)].mean())
        inicio += len(g)
    brutos = []
    for a, b in ((0, 1), (0, 2), (1, 2)):
        z = (medias[a] - medias[b]) / math.sqrt(n * (n + 1) / 12 * (1 / len(grupos[a]) + 1 / len(grupos[b])))
        brutos.append(2 * stats.norm.sf(abs(z)))
    assert [p for _a, _b, p in est.dunn(grupos)] == pytest.approx(est.holm(brutos))


# ---------------------------------------------------------------- modelos


def test_regressao_igual_ao_lstsq_e_hc3_proximo_do_jackknife(rng):
    n = 200
    x = np.column_stack([np.ones(n), rng.normal(0, 1, n), rng.normal(0, 1, n)])
    erro = rng.normal(0, 1, n) * (0.5 + np.abs(x[:, 1]))  # variancia nao constante
    y = x @ np.array([2.0, 1.5, -0.7]) + erro
    beta = est.wls_fit(x, y, ridge_scale=0)
    assert beta == pytest.approx(np.linalg.lstsq(x, y, rcond=None)[0])
    hc3 = est.hc3_covariance(x, y, beta)
    # Jackknife: refaz o ajuste sem cada registro. O HC3 e uma aproximacao proxima dele (MacKinnon e White, 1985).
    saidas = np.array([np.linalg.lstsq(np.delete(x, i, 0), np.delete(y, i), rcond=None)[0] for i in range(n)])
    jackknife = (n - 1) / n * ((saidas - saidas.mean(0)).T @ (saidas - saidas.mean(0)))
    assert np.sqrt(np.diag(hc3)) == pytest.approx(np.sqrt(np.diag(jackknife)), rel=0.03)


def test_regressao_ponderada_igual_ao_mqo_nas_linhas_transformadas(rng):
    n = 150
    x = np.column_stack([np.ones(n), rng.normal(0, 1, n)])
    y = x @ np.array([1.0, 2.0]) + rng.normal(0, 1, n)
    peso = rng.uniform(0.2, 3.0, n)
    raiz = np.sqrt(peso)
    beta = est.wls_fit(x, y, peso, ridge_scale=0)
    assert beta == pytest.approx(np.linalg.lstsq(x * raiz[:, None], y * raiz, rcond=None)[0])
    assert est.hc3_covariance(x, y, beta, peso) == pytest.approx(est.hc3_covariance(x * raiz[:, None], y * raiz, beta))


def test_logistica_igual_a_otimizacao_numerica(rng):
    n = 600
    x = np.column_stack([np.ones(n), rng.normal(0, 1, n), rng.integers(0, 2, n)])
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-(x @ np.array([-1.0, 0.8, 0.5]))))).astype(float)
    beta, covariance = _logistic(x, y, ridge=0.0)

    def menos_verossimilhanca(b):
        z = x @ b
        return -(y * z - np.logaddexp(0, z)).sum()

    ref = optimize.minimize(menos_verossimilhanca, np.zeros(3), method="BFGS", options={"gtol": 1e-10})
    assert beta == pytest.approx(ref.x, abs=1e-5)
    p = 1 / (1 + np.exp(-(x @ beta)))
    informacao = x.T @ (x * (p * (1 - p))[:, None])
    assert covariance == pytest.approx(np.linalg.inv(informacao), rel=1e-6)


def test_auc_igual_ao_mann_whitney(rng):
    y = rng.integers(0, 2, 300)
    score = rng.normal(0, 1, 300) + y
    u = stats.mannwhitneyu(score[y == 1], score[y == 0]).statistic
    assert _auc(y, score) == pytest.approx(u / ((y == 1).sum() * (y == 0).sum()))


# ---------------------------------------------------------------- permanencia


def test_kaplan_meier_e_greenwood_iguais_ao_scipy(rng):
    tempos = rng.integers(1, 15, 120)
    saiu = rng.uniform(size=120) < 0.7
    passos = [(t, int(saiu[tempos == t].sum()), int((tempos == t).sum())) for t in sorted(set(tempos.tolist()))]
    curva = est.km_greenwood(passos, len(tempos))
    ref = stats.ecdf(stats.CensoredData(uncensored=tempos[saiu], right=tempos[~saiu]))
    banda = ref.sf.confidence_interval(0.95, method="log-log")
    for t, (sobrevivencia, baixo, alto) in curva.items():
        assert sobrevivencia == pytest.approx(float(ref.sf.evaluate(t)))
        if baixo is not None:
            assert (baixo, alto) == pytest.approx((float(banda.low.evaluate(t)), float(banda.high.evaluate(t))), abs=1e-6)


def test_log_rank_igual_ao_scipy(rng):
    a_t, b_t = rng.integers(1, 12, 80), rng.integers(1, 9, 70)
    a_e, b_e = rng.uniform(size=80) < 0.8, rng.uniform(size=70) < 0.8
    tabela = {}
    for nome, tempos, eventos in (("a", a_t, a_e), ("b", b_t, b_e)):
        tabela[nome] = {int(t): (int(eventos[tempos == t].sum()), int((~eventos[tempos == t]).sum())) for t in set(tempos.tolist())}
    ref = stats.logrank(stats.CensoredData(uncensored=a_t[a_e], right=a_t[~a_e]), stats.CensoredData(uncensored=b_t[b_e], right=b_t[~b_e]))
    assert _logrank(tabela) == pytest.approx(ref.pvalue, rel=1e-6)
