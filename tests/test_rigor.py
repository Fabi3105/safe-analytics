"""Rigor estatistico das analises (0.19): sinais plantados em dados sinteticos, conferidos contra a resposta."""

import csv
import math
import random
from datetime import date, timedelta

import numpy as np
import pytest
from scipy import stats

from safe_analytics import estatistica as est
from safe_analytics import projecao
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.negocio import detect_roles
from safe_analytics.perguntas import answer_question
from safe_analytics.profiler import profile_source
from safe_analytics.rotulos import labels_for


def abrir(caminho):
    fonte = open_source(caminho, all_text=True)
    clean_source(fonte)
    perfil = profile_source(fonte)
    return fonte, perfil, detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]])


def perguntar(base, spec):
    fonte, perfil, papeis, rotulos = base
    return answer_question(fonte, perfil, spec, papeis, rotulos)


def gravar(caminho, cabecalho, linhas):
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(cabecalho)
        escrita.writerows(linhas)
    return caminho


# ---------------------------------------------------------------- ferramentas


def test_correcoes_multiplas_conferem_com_a_definicao():
    p = [0.01, 0.04, 0.03, 0.20]
    assert est.holm(p) == pytest.approx([0.04, 0.09, 0.09, 0.20])
    assert est.bh(p) == pytest.approx([0.04, 0.0533333, 0.0533333, 0.20], abs=1e-6)


def test_intervalos_conferem_com_scipy():
    low, high = est.wilson(5, 100)
    assert (low, high) == pytest.approx((0.02154, 0.11175), abs=1e-4)
    mean_low, mean_high = est.mean_ci(30, 10.0, 4.0)
    half = stats.t.ppf(0.975, 29) * math.sqrt(4 / 30)
    assert (mean_low, mean_high) == pytest.approx((10 - half, 10 + half))
    rng = np.random.default_rng(3)
    amostra = rng.normal(5, 1, 2001)
    baixo, alto = est.median_ci(amostra)
    assert baixo < np.median(amostra) < alto and alto - baixo < 0.2


def test_mann_kendall_sazonal_ve_tendencia_escondida_pela_estacao():
    meses = [(i % 12) + 1 for i in range(48)]
    rng = np.random.default_rng(5)
    serie = 100 + 40 * np.array([m == 12 for m in meses]) + 0.4 * np.arange(48) + rng.normal(0, 1, 48)
    leitura = est.trend_reading(serie, meses)
    assert leitura["sazonal"] and leitura["p"] < 0.001 and leitura["inclinacao"] == pytest.approx(0.4, abs=0.1)
    plana = 100 + 40 * np.array([m == 12 for m in meses]) + rng.normal(0, 1, 48)
    assert est.trend_reading(plana, meses)["p"] > 0.05


def test_pettitt_gini_e_rand():
    degrau = np.r_[np.full(15, 10.0), np.full(15, 20.0)] + np.random.default_rng(1).normal(0, 0.5, 30)
    mudanca = est.pettitt(degrau)
    assert mudanca["posicao"] == 15 and mudanca["p"] < 0.01
    assert est.gini([5, 5, 5, 5]) == pytest.approx(0) and est.gini([0, 0, 0, 10]) == pytest.approx(0.75)
    from safe_analytics.ciencia import _adjusted_rand
    assert _adjusted_rand(np.array([0, 0, 1, 1]), np.array([1, 1, 0, 0])) == pytest.approx(1.0)


def test_dunn_separa_so_o_grupo_diferente():
    rng = np.random.default_rng(2)
    pares = est.dunn([rng.normal(0, 1, 80), rng.normal(0, 1, 80), rng.normal(1.5, 1, 80)])
    assert pares[0][2] > 0.05 and pares[1][2] < 0.001 and pares[2][2] < 0.001


# ---------------------------------------------------------------- perguntas


@pytest.fixture(scope="module")
def mensal(tmp_path_factory):
    """48 meses. Pedidos com dezembro em dobro e alta de 1% ao mes. Nota igual em A e B e menor em C.
    Valor em U contra a idade. Uma queda unica em 2023-06 nos pedidos."""
    rng = random.Random(21)
    linhas = []
    for mes in range(48):
        ano, m = 2021 + mes // 12, mes % 12 + 1
        pedidos = round(60 * (1.01 ** mes) * (2 if m == 12 else 1) * (0.4 if (ano, m) == (2023, 6) else 1))
        for k in range(pedidos):
            grupo = "ABC"[k % 3]
            nota = rng.gauss(4.0 if grupo != "C" else 3.2, 0.7)
            idade = rng.uniform(18, 70)
            valor = 50 + 0.08 * (idade - 44) ** 2 + rng.gauss(0, 5)
            canal = ["loja", "site"][k % 2]
            linhas.append([f"p{mes}_{k}", date(ano, m, 1) + timedelta(days=k % 28), grupo, canal, round(nota, 2), round(idade, 1), round(valor, 2),
                           round(rng.random(), 4)])
    caminho = gravar(tmp_path_factory.mktemp("rigor") / "mensal.csv", ["pedido_id", "data_venda", "grupo", "canal", "nota", "idade", "valor", "ruido"], linhas)
    base = abrir(caminho)
    yield base
    base[0].close()


def test_comparar_mostra_pares_intervalos_e_empate(mensal):
    r = perguntar(mensal, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "grupo"})
    texto = " ".join(r["detalhes"])
    assert r["evidencia"]["teste"].startswith("Alexander-Govern") and r["evidencia"]["valor_p"] < 0.001
    assert "Intervalo de 95%" in texto and "correção de Holm" in texto
    assert r["evidencia"]["pares_confirmados"] == 2 and "não se distingue estatisticamente" in texto
    mediana = perguntar(mensal, {"tipo": "comparar", "medida": {"funcao": "mediana", "coluna": "nota"}, "grupo": "grupo"})
    assert mediana["evidencia"]["teste"] == "Kruskal-Wallis" and mediana["evidencia"]["pares_confirmados"] == 2


def test_evolucao_desconta_sazonalidade_e_mostra_tendencia(mensal):
    r = perguntar(mensal, {"tipo": "evolucao", "medida": {"funcao": "contagem"}, "data": "data_venda"})
    assert "em alta" in r["resposta"] and "sazonal" in r["evidencia"]["teste"]
    assert any("Dezembro costuma ser o mais forte" in item for item in r["detalhes"])
    assert r["painel"]["visual"]["series"] == ["valor", "tendencia"] and r["resultado"]["colunas"] == ["periodo", "valor", "tendencia"]


def test_atipicos_nao_marca_dezembro_e_acha_a_queda_unica(mensal):
    r = perguntar(mensal, {"tipo": "atipicos", "medida": {"funcao": "contagem"}, "data": "data_venda"})
    marcados = " ".join(r["detalhes"][:5])
    assert "2023-06" in marcados and "-12:" not in marcados
    assert r["resultado"]["colunas"] == ["periodo", "valor", "esperado"] and r["painel"]["sql"] is None


def test_variacao_diz_se_a_mudanca_supera_a_oscilacao(mensal):
    r = perguntar(mensal, {"tipo": "variacao", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "canal", "data": "data_venda"})
    assert "dentro da oscilação normal" in r["resposta"] and r["evidencia"]["valor_p"] > 0.05
    curto = perguntar(mensal, {"tipo": "variacao", "medida": {"funcao": "contagem"}, "grupo": "canal", "data": "data_venda",
                               "inicio": "2021-01-01", "fim": "2022-07-01"})
    assert "2021-01 a 2021-06 contra 2022-01 a 2022-06" in curto["resposta"]
    assert any("mesmos meses do ano anterior" in item for item in curto["cuidados"])


def test_fatores_acham_curva_e_nao_confirmam_ruido(mensal):
    r = perguntar(mensal, {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "valor"}})
    idade = next(item for item in r["detalhes"] if item.startswith("Idade"))
    assert "curva" in idade and "confirmado" in idade
    ruido = next((item for item in r["detalhes"] if item.startswith("Ruido")), "")
    assert not ruido or "sem confirmação" in ruido
    assert r["evidencia"]["colunas_testadas"] >= 3


def test_relacao_tem_intervalo_e_avisa_curva(mensal):
    r = perguntar(mensal, {"tipo": "relacao", "medida": {"funcao": "media", "coluna": "valor"}, "x": "idade"})
    assert "não é sempre no mesmo sentido" in r["resposta"]
    assert any(item.startswith("Intervalo de 95% da correlação") for item in r["detalhes"])


def test_segmentos_sem_efeito_proprio_dizem_que_e_soma_de_efeitos(mensal):
    r = perguntar(mensal, {"tipo": "segmentos", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "grupo", "grupo2": "canal"})
    assert r["evidencia"]["combinacoes_testadas"] == 6
    assert "soma de dois efeitos" in r["detalhes"][0]
    nada = perguntar(mensal, {"tipo": "segmentos", "medida": {"funcao": "media", "coluna": "ruido"}, "grupo": "grupo", "grupo2": "canal"})
    assert nada["resposta"].startswith("Nenhuma combinação foge do padrão além do acaso")


def test_modelo_tira_coluna_repetida_e_usa_validacao_cruzada(tmp_path):
    rng = random.Random(4)
    linhas = []
    for n in range(1500):
        preco = rng.uniform(10, 100)
        regiao = ["N", "S"][n % 2]
        nota = 3 + (0.8 if regiao == "S" else 0) + 0.01 * preco + rng.gauss(0, 0.5)
        linhas.append([f"r{n}", regiao, round(preco, 2), round(preco * 0.1, 3), round(nota, 2)])
    base = abrir(gravar(tmp_path / "m.csv", ["registro_id", "regiao", "preco", "imposto", "nota"], linhas))
    with base[0]:
        r = perguntar(base, {"tipo": "modelo", "medida": {"funcao": "media", "coluna": "nota"}})
    assert "validação cruzada" in r["evidencia"]["teste"] and "HC3" in r["evidencia"]["teste"]
    assert any("repetirem quase exatamente outra coluna" in item for item in r["cuidados"])
    assert r["evidencia"]["efeito"] > 0.3 and "Validação cruzada em 5 partes" in r["detalhes"][0]


def test_registros_atipicos_funcionam_com_mad_zero(tmp_path):
    linhas = [[f"r{n}", "L1", 100] for n in range(60)] + [["r60", "L1", 101], ["r61", "L1", 5000]]
    base = abrir(gravar(tmp_path / "r.csv", ["registro_id", "loja", "valor"], linhas))
    with base[0]:
        r = perguntar(base, {"tipo": "registros_atipicos", "valor": "valor", "grupo": "loja"})
    assert r["resposta"].startswith("2 de 62") or r["resposta"].startswith("1 de 62")


def test_previsao_curta_nao_diz_ano_anterior(mensal):
    r = perguntar(mensal, {"tipo": "previsao", "medida": {"funcao": "contagem"}, "data": "data_venda", "inicio": "2021-01-01", "fim": "2022-05-01"})
    texto = r["resposta"] + " ".join(r["detalhes"])
    assert "ano anterior" not in texto and "repetição do último mês" in texto
    assert any("menos de 24 meses" in item for item in r["cuidados"])


@pytest.fixture(scope="module")
def notas(tmp_path_factory):
    """Nota inteira de 1 a 5, quase sempre 4 em todas as regioes; recomenda depende da nota."""
    rng = random.Random(8)
    linhas = []
    for n in range(3000):
        regiao = ["N", "S", "L", "O"][n % 4]
        nota = rng.choices([1, 2, 3, 4, 5], [5, 5, 10, 60, 20])[0]
        recomenda = "sim" if rng.random() < (0.9 if nota >= 4 else 0.2) else "nao"
        linhas.append([f"r{n}", regiao, nota, recomenda, round(rng.uniform(0, 100), 1)])
    base = abrir(gravar(tmp_path_factory.mktemp("notas") / "n.csv", ["registro_id", "regiao", "nota", "recomenda", "idade"], linhas))
    yield base
    base[0].close()


def test_chance_nao_repete_a_mesma_coluna_e_mostra_o_teto_da_captura(notas):
    r = perguntar(notas, {"tipo": "chance", "medida": {"funcao": "taxa", "condicao": {"coluna": "recomenda", "op": "=", "valor": "sim"}}})
    assert sum(item.startswith("Nota:") for item in r["detalhes"]) == 1
    assert "desvio" not in r["resposta"] or "em relação a" not in r["resposta"]
    assert any("o máximo possível" in item for item in r["detalhes"])


def test_comparar_mediana_empatada_nao_aponta_maior_e_menor(notas):
    r = perguntar(notas, {"tipo": "comparar", "medida": {"funcao": "mediana", "coluna": "nota"}, "grupo": "regiao"})
    assert "têm o mesmo resultado" in r["resposta"] and "o menor" not in r["resposta"]


@pytest.fixture(scope="module")
def salarios(tmp_path_factory):
    """15 colunas de ruido antes da experiencia, que e a unica forte. Salario fixo repete o salario com nome colado.
    Alguns salarios absurdos puxam a media."""
    rng = random.Random(5)
    linhas = []
    for n in range(2500):
        experiencia = rng.uniform(0, 30)
        salario = 2000 + 150 * experiencia + rng.gauss(0, 300) + (5_000_000 if n % 500 == 0 else 0)
        ruidos = [["a", "b", "c"][rng.randrange(3)] for _ in range(15)]
        linhas.append([f"r{n}", ["N", "S"][n % 2], *ruidos, round(salario, 2), round(salario, 2), round(experiencia, 1)])
    cabecalho = ["registro_id", "regiao", *[f"d{i}" for i in range(15)], "salario", "valorsalariofixo", "experiencia"]
    base = abrir(gravar(tmp_path_factory.mktemp("sal") / "s.csv", cabecalho, linhas))
    yield base
    base[0].close()


def test_nome_colado_conta_como_a_propria_medida(salarios):
    r = perguntar(salarios, {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "salario"}})
    assert not any(item.startswith("Valorsalariofixo") for item in r["detalhes"])


def test_modelo_fica_com_as_colunas_mais_fortes_e_avisa_extremos(salarios):
    r = perguntar(salarios, {"tipo": "modelo", "medida": {"funcao": "media", "coluna": "salario"}})
    assert any(item.startswith("Experiencia") for item in r["detalhes"]), "a coluna forte nao pode cair pelo limite de colunas"
    assert any("valores extremos" in item for item in r["cuidados"])


def test_comparar_media_avisa_extremos_e_sugere_mediana(salarios):
    r = perguntar(salarios, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "salario"}, "grupo": "regiao"})
    assert "Há valores extremos" in r["cuidados"][0]
    assert r["proximas"][0]["spec"]["medida"]["funcao"] == "mediana"


# ---------------------------------------------------------------- painel de projecao


def test_projecao_usa_regra_sazonal_quando_erra_menos():
    valores = [100 * (1.01 ** i) * (2 if i % 12 == 11 else 1) for i in range(36)]
    escolha = projecao.choose(valores)
    assert escolha and escolha["erro_sazonal"] < escolha["erro_linear"]
    reta = [100 + 3 * i for i in range(36)]
    assert projecao.choose(reta) is None, "sem sazonalidade, a reta continua"


def test_painel_de_projecao_sazonal_preve_janeiro_alto(tmp_path):
    linhas, n = [], 0
    for mes in range(36):
        primeiro = date(2022 + mes // 12, mes % 12 + 1, 1)
        for k in range((60 if mes % 12 == 0 else 30) + mes // 6):  # janeiro forte todo ano
            linhas.append([f"o{n}", f"c{n % 50}", "p1", primeiro + timedelta(days=k % 27), "", "", 100, 5, ""])
            n += 1
    cabecalho = ["order_id", "customer_id", "product_id", "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date",
                 "price", "review_score", "review_comment_message"]
    caminho = gravar(tmp_path / "s.csv", cabecalho, linhas)
    from safe_analytics.analysis import run_panel
    from safe_analytics.negocio import build_business
    fonte, perfil, papeis, rotulos = abrir(caminho)
    with fonte:
        _negocio, paineis = build_business(fonte.con, perfil, papeis, rotulos)
        painel = next(item for item in paineis if item["id"] == "n_projecao")
        assert painel["visual"]["legenda"] == projecao.SEASONAL_CAPTION
        futuro = [linha for linha in run_panel(fonte, painel)["linhas"] if linha[1] is None]
    assert [linha[0] for linha in futuro] == ["2025-01", "2025-02", "2025-03"]
    assert all(linha[3] <= linha[2] <= linha[4] for linha in futuro)
    assert futuro[0][2] > 1.6 * futuro[1][2], "janeiro segue forte"
