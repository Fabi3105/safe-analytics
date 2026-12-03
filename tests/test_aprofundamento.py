"""Comparacao, margem de erro, metas, alertas, curva ABC, RFM, projecao e temas, com dados sinteticos."""

import random
import statistics
from datetime import date, timedelta

import pytest
from docx import Document
from scipy import stats

from safe_analytics.acompanhamento import build_alerts, clean_targets, target_status
from safe_analytics.analysis import compatible_charts, run_panel
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.indicadores import windows
from safe_analytics.negocio import build_business, detect_roles
from safe_analytics.profiler import profile_source
from safe_analytics.report import small_groups
from safe_analytics.service import Service
from safe_analytics.termos import clean_terms, normalize
from safe_analytics.vault import Vault
from test_negocio import grava

COLUNAS = ["order_id", "customer_unique_id", "product_id", "order_purchase_date", "order_delivered_customer_date",
           "order_estimated_delivery_date", "price", "review_score", "review_comment_message"]
FRASES = ["chegou atrasado", "entrega atrazada", "muito atrasso", "otimo produto", "produto exelente", "nao chegou ainda", "chegou bem", "bem embalado"]


def vendas(meses=20, por_mes=150, crescimento=0.0, semente=5, atraso_extra=0.0):
    """Vendas mensais com atraso, nota e comentarios com erros de digitacao."""
    rng = random.Random(semente)
    linhas, n = [], 0
    for mes in range(meses):
        primeiro = date(2023 + mes // 12, mes % 12 + 1, 1)
        for _ in range(por_mes):
            dia = primeiro + timedelta(days=rng.randint(0, 27))
            prometida = dia + timedelta(days=12)
            atrasou = rng.random() < 0.1 + atraso_extra
            entrega = prometida + timedelta(days=rng.randint(1, 9)) if atrasou else prometida - timedelta(days=rng.randint(0, 5))
            texto = rng.choice(FRASES[:3]) if atrasou else rng.choice(FRASES[3:])
            preco = round(rng.uniform(50, 150) * (1 + crescimento * mes), 2)
            linhas.append([f"o{n}", f"c{rng.randint(0, 2500)}", f"p{min(int(rng.paretovariate(1.2)), 400)}", dia, entrega, prometida,
                           preco, rng.choice([1, 2]) if atrasou else rng.choice([4, 5, 5]), texto])
            n += 1
    return linhas


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


def abre(caminho, temas=None):
    fonte = open_source(caminho, all_text=True)
    clean_source(fonte)
    perfil = profile_source(fonte)
    papeis = detect_roles(perfil)
    negocio, paineis = build_business(fonte.con, perfil, papeis, themes=temas)
    return fonte, papeis, negocio, {p["id"]: p for p in paineis}


def resultado(fonte, painel):
    saida = run_panel(fonte, painel)
    assert saida["erro"] is None, painel["id"]
    return saida


def test_janelas_de_comparacao():
    assert windows({"meses": 5, "fim": "2024-06-01"}) is None
    curto = windows({"meses": 8, "fim": "2024-09-01"})
    assert curto["recente"] == ("2024-06-01", "2024-09-01") and curto["anterior"] == ("2024-03-01", "2024-06-01")
    longo = windows({"meses": 20, "fim": "2024-09-01"})
    assert longo["anterior"] == ("2023-06-01", "2023-09-01") and longo["rotulo"] == "jun a ago/2024 contra jun a ago/2023"
    virada = windows({"meses": 8, "fim": "2024-02-01"})
    assert virada["rotulo"] == "nov/2023 a jan/2024 contra ago a out/2023"


def test_indicadores_trazem_comparacao_e_margem(tmp_path):
    linhas = vendas()
    fonte, papeis, _negocio, paineis = abre(grava(tmp_path / "v.csv", COLUNAS, linhas))
    with fonte:
        vendas_ = resultado(fonte, paineis["n_vendas"])
        nota = resultado(fonte, paineis["n_nota"])
        atraso = resultado(fonte, paineis["n_atraso"])
    assert vendas_["colunas"] == ["valor", "recente", "anterior"] and nota["colunas"] == ["valor", "margem", "recente", "anterior"]
    assert paineis["n_vendas"]["visual"]["comparacao"] == "jun a ago/2024 contra jun a ago/2023"
    assert paineis["n_atraso"]["visual"]["melhor"] == "menor" and paineis["n_vendas"]["visual"]["melhor"] == "maior"
    # Conferencia independente: faturamento dos meses recentes e margem da nota calculados em Python.
    recentes = sum(linha[6] for linha in linhas if date(2024, 6, 1) <= linha[3] < date(2024, 9, 1))
    assert vendas_["linhas"][0][1] == pytest.approx(recentes, abs=0.05)
    notas = [linha[7] for linha in linhas]
    assert nota["linhas"][0][1] == round(1.96 * statistics.stdev(notas) / len(notas) ** 0.5, 2)
    taxa = sum(1 for linha in linhas if linha[4] > linha[5]) / len(linhas)
    assert atraso["linhas"][0][1] == pytest.approx(round(100 * 1.96 * (taxa * (1 - taxa) / len(linhas)) ** 0.5, 2), abs=0.011)


def test_meta_e_semaforo():
    meta = {"valor": 100, "sentido": "maior", "tolerancia": 5}
    assert target_status(101, meta)["situacao"] == "verde" and target_status(96, meta)["situacao"] == "amarelo" and target_status(90, meta)["situacao"] == "vermelho"
    menor = {"valor": 10, "sentido": "menor", "tolerancia": 10}
    assert target_status(9, menor)["situacao"] == "verde" and target_status(10.5, menor)["situacao"] == "amarelo" and target_status(12, menor)["situacao"] == "vermelho"
    paineis = [{"id": "n_vendas", "tipo": "indicador"}, {"id": "n_mensal", "tipo": "linha"}]
    assert clean_targets({"n_vendas": {"valor": "1500,5", "sentido": "maior"}}, paineis)["n_vendas"]["valor"] == 1500.5
    for invalida in ({"n_mensal": {"valor": 1}}, {"n_vendas": {"valor": "abc"}}, {"n_vendas": {"valor": 1, "tolerancia": 80}}):
        with pytest.raises(ValueError):
            clean_targets(invalida, paineis)


def test_alertas_por_meta_e_por_variacao():
    paineis = [{"id": "n_vendas", "titulo": "Faturamento", "tipo": "indicador", "visual": {"prefixo": "R$", "melhor": "maior"}},
               {"id": "n_atraso", "titulo": "Atraso", "tipo": "indicador", "visual": {"sufixo": "%", "melhor": "menor"}}]
    antes = {"n_vendas": {"colunas": ["valor"], "linhas": [[1000]]}, "n_atraso": {"colunas": ["valor"], "linhas": [[5.0]]}}
    depois = {"n_vendas": {"colunas": ["valor"], "linhas": [[850]]}, "n_atraso": {"colunas": ["valor"], "linhas": [[5.5]]}}
    alertas = build_alerts(paineis, antes, depois, {"n_vendas": {"valor": 950, "sentido": "maior", "tolerancia": 5}}, 2)
    tipos = {(a["painel"], a["tipo"], a["severidade"]) for a in alertas}
    assert ("n_vendas", "meta", "critico") in tipos and ("n_vendas", "variacao", "atencao") in tipos
    assert not any(a["painel"] == "n_atraso" for a in alertas), "meio ponto percentual nao e variacao forte"
    assert "R$ 850" in next(a["texto"] for a in alertas if a["tipo"] == "meta")


def test_atualizacao_com_dados_novos_gera_alerta_e_metas_ficam(tmp_path, servico):
    caminho = grava(tmp_path / "v.csv", COLUNAS, vendas())
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {})
    faturamento = doc["resultado"]["paineis"]["n_vendas"]["linhas"][0][0]
    doc = servico.update_targets(doc["id"], {"n_vendas": {"valor": faturamento * 0.98, "sentido": "maior"}, "n_atraso": {"valor": 30, "sentido": "menor"}})
    assert doc["metas"]["n_vendas"]["sentido"] == "maior" and not doc.get("alertas")
    # Mudar painel ou papel nao e dado novo: nao gera alerta.
    servico.update_visual(doc["id"], "n_mensal", "coluna", {})
    assert not servico.get(doc["id"]).get("alertas")
    grava(tmp_path / "v.csv", COLUNAS, vendas(semente=5)[:-900])
    doc = servico.refresh(doc["id"])
    assert any(a["painel"] == "n_vendas" and a["tipo"] == "meta" for a in doc["alertas"])
    assert all(not a["lido"] for a in doc["alertas"]) and doc["metas"]["n_atraso"]["valor"] == 30
    assert all(a["lido"] for a in servico.read_alerts(doc["id"])["alertas"])
    relatorio = Document(servico.build_report(doc["id"], "docx")["caminho"])
    celulas = " ".join(cell.text for table in relatorio.tables for row in table.rows for cell in row.cells)
    assert "Fora da meta" in celulas and "Meses recentes" in celulas and "± " in celulas


def test_curva_abc_confere_com_python(tmp_path):
    linhas = vendas()
    fonte, _papeis, negocio, paineis = abre(grava(tmp_path / "v.csv", COLUNAS, linhas))
    with fonte:
        abc = {linha[0]: linha for linha in resultado(fonte, paineis["n_abc"])["linhas"]}
        pareto = resultado(fonte, paineis["n_pareto"])["linhas"]
    por_produto: dict[str, float] = {}
    for linha in linhas:
        if date(2023, 1, 1) <= linha[3] < date(2024, 9, 1):
            por_produto[linha[2]] = por_produto.get(linha[2], 0) + linha[6]
    ordem = sorted(por_produto.items(), key=lambda item: (-item[1], item[0]))
    total, acumulado, classe_a = sum(por_produto.values()), 0.0, 0
    for _produto, valor in ordem:
        if acumulado / total < 0.8:
            classe_a += 1
        acumulado += valor
    assert abc["Classe A"][1] == classe_a and sum(linha[1] for linha in abc.values()) == len(por_produto)
    assert sum(linha[4] for linha in abc.values()) == pytest.approx(100, abs=0.2)
    assert pareto[-1] == [100, 100.0] and all(a[1] <= b[1] for a, b in zip(pareto, pareto[1:]))
    assert any(item["id"] == "abc" for item in negocio["conclusoes"])
    assert compatible_charts(paineis["n_pareto"], {"colunas": ["itens_pct", "faturamento_pct"], "linhas": pareto})[0] == "histograma"


def test_rfm_separa_clientes_pelas_regras(tmp_path):
    hoje = date(2024, 6, 28)
    linhas, n = [], 0
    for mes in range(18):
        primeiro = date(2023, 1 + mes % 12, 1) if mes < 12 else date(2024, mes - 11, 1)
        for k in range(60):
            linhas.append([f"o{n}", f"novo{mes}_{k}", "p1", primeiro + timedelta(days=k % 27), "", "", 80 + k, 5, ""])
            n += 1
    for k in range(40):  # fieis: compram em 2023 e voltam no ultimo mes
        for dia in (date(2023, 3, 5), hoje - timedelta(days=k % 20)):
            linhas.append([f"o{n}", f"fiel{k}", "p1", dia, "", "", 200, 5, ""])
            n += 1
    for k in range(40):  # alto valor que sumiu: uma compra grande no comeco
        linhas.append([f"o{n}", f"sumido{k}", "p1", date(2023, 1, 10 + k % 15), "", "", 5000, 5, ""])
        n += 1
    fonte, _papeis, negocio, paineis = abre(grava(tmp_path / "rfm.csv", COLUNAS, linhas))
    with fonte:
        grupos = {linha[0]: linha for linha in resultado(fonte, paineis["n_rfm"])["linhas"]}
    clientes = len({linha[1] for linha in linhas})
    assert sum(linha[1] for linha in grupos.values()) == clientes
    assert grupos["1. Fiéis ativos"][1] == 40 and grupos["5. Alto valor sem retorno"][1] >= 40
    assert sum(linha[4] for linha in grupos.values()) == pytest.approx(100, abs=0.2)
    rfm = next(item for item in negocio["conclusoes"] if item["id"] == "rfm")
    assert "costuma voltar em" in rfm["o_que"], "a ausencia e medida contra o intervalo tipico de recompra"


def test_projecao_segue_a_tendencia(tmp_path):
    linhas, n = [], 0
    for mes in range(14):
        primeiro = date(2023 + mes // 12, mes % 12 + 1, 1)
        for k in range(20 + 2 * mes):  # dois pedidos a mais por mes, cada um de 100
            linhas.append([f"o{n}", f"c{n}", "p1", primeiro + timedelta(days=k % 27), "", "", 100, 5, ""])
            n += 1
    fonte, _papeis, negocio, paineis = abre(grava(tmp_path / "p.csv", COLUNAS, linhas))
    with fonte:
        saida = resultado(fonte, paineis["n_projecao"])
    futuro = [linha for linha in saida["linhas"] if linha[1] is None]
    assert [linha[0] for linha in futuro] == ["2024-03", "2024-04", "2024-05"]
    # Ultimos 12 meses: 2400 a 4600, +200 por mes. A reta perfeita da 4800, 5000 e 5200, com faixa estreita.
    assert [linha[2] for linha in futuro] == pytest.approx([4800, 5000, 5200], abs=0.5)
    assert all(linha[3] <= linha[2] <= linha[4] for linha in futuro)
    assert saida["linhas"][len(saida["linhas"]) - 4][2] == saida["linhas"][len(saida["linhas"]) - 4][1], "a projecao parte do ultimo mes real"
    assert paineis["n_projecao"]["visual"]["series"] == ["realizado", "projecao", "minimo", "maximo"]
    assert compatible_charts(paineis["n_projecao"], saida) == ["linha", "tabela"]
    assert any(item["id"] == "projecao" for item in negocio["conclusoes"])


def test_intervalo_da_projecao_confere_com_scipy(tmp_path):
    rng = random.Random(9)
    linhas, n, totais = [], 0, []
    for mes in range(12):
        primeiro = date(2023, mes + 1, 1)
        quantidade = 30 + mes + rng.randint(-6, 6)
        totais.append(quantidade * 100)
        for k in range(quantidade):
            linhas.append([f"o{n}", f"c{n}", "p1", primeiro + timedelta(days=k % 27), "", "", 100, 5, ""])
            n += 1
    fonte, _papeis, _negocio, paineis = abre(grava(tmp_path / "p.csv", COLUNAS, linhas))
    with fonte:
        futuro = [linha for linha in resultado(fonte, paineis["n_projecao"])["linhas"] if linha[1] is None]
    x = list(range(1, 13))
    reta = stats.linregress(x, totais)
    residuo = (sum((y - (reta.intercept + reta.slope * t)) ** 2 for t, y in zip(x, totais)) / 10) ** 0.5
    sxx = sum((t - 6.5) ** 2 for t in x)
    meio = reta.intercept + reta.slope * 13
    erro = stats.t.ppf(0.975, 10) * residuo * (1 + 1 / 12 + (13 - 6.5) ** 2 / sxx) ** 0.5
    assert futuro[0][2] == pytest.approx(meio, abs=0.02) and futuro[0][4] == pytest.approx(meio + erro, abs=0.05)


def test_temas_toleram_erros_de_digitacao(tmp_path):
    textos = ["Chegou atrasado", "entrega ATRAZADA", "muito atrasso", "Ótimo produto", "produto exelente", "não chegou ainda", "chegou bem", "Não tem defeito, chegou"]
    linhas = [[f"o{i}", f"c{i}", "p1", date(2024, 1, 1) + timedelta(days=i % 180), "", "", 100, 1 if i % 8 < 3 else 5, textos[i % 8]] for i in range(800)]
    temas = clean_terms([{"tema": "Atraso", "palavras": ["atraso", "atrasado"]}, {"tema": "Elogio", "palavras": ["otimo", "excelente", "perfeito"]},
                         {"tema": "Não chegou", "palavras": ["nao chegou"]}, {"tema": "Bom", "palavras": ["bom"]}, {"tema": "Prefixo", "palavras": ["atras*"]}])
    fonte, papeis, negocio, paineis = abre(grava(tmp_path / "c.csv", COLUNAS, linhas), temas)
    assert papeis["comentario"] == "review_comment_message"
    with fonte:
        resumo = {linha[0]: linha for linha in resultado(fonte, paineis["n_termos"])["linhas"]}
        variantes = {(linha[0], linha[1]) for linha in resultado(fonte, paineis["n_termos_variantes"])["linhas"]}
    assert resumo["Atraso"][1] == 300 and resumo["Atraso"][3] == 1.0, "atrasado, atrazada e atrasso entram no tema"
    assert {("Atraso", "atrazada"), ("Atraso", "atrasso"), ("Elogio", "exelente"), ("Não chegou", "nao chegou")} <= variantes
    assert ("Elogio", "defeito") not in variantes, "a primeira letra precisa ser igual: perfeito nao vira defeito"
    assert resumo["Elogio"][1] == 200 and resumo["Não chegou"][1] == 100, "a expressao exige as palavras juntas e em ordem"
    assert resumo["Bom"][1] == 0, "palavras curtas exigem igualdade: bem nao vira bom"
    assert resumo["Prefixo"][1] == 300
    conclusao = next(item for item in negocio["conclusoes"] if item["id"] == "termos")
    assert "Atraso" in conclusao["titulo"] and conclusao["painel"] == "n_termos"


def test_validacao_dos_temas():
    assert normalize("  NÃO   Chegou!! ") == "nao chegou"
    assert clean_terms([{"tema": "A", "palavras": ["Atraso", "atraso", " "]}]) == [{"tema": "A", "palavras": ["atraso"]}]
    for invalido in ([{"tema": "", "palavras": ["x1"]}], [{"tema": "A", "palavras": []}], [{"tema": "A", "palavras": ["a*b"]}],
                     [{"tema": "A", "palavras": ["ok"]}, {"tema": "a", "palavras": ["ok"]}], [{"tema": f"T{i}", "palavras": ["ok"]} for i in range(21)], "texto"):
        with pytest.raises(ValueError):
            clean_terms(invalido)


def test_temas_pelo_servico_e_no_relatorio(tmp_path, servico):
    caminho = grava(tmp_path / "v.csv", COLUNAS, vendas())
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {})
    assert not any(p["id"] == "n_termos" for p in doc["paineis"])
    servico.update_panels(doc["id"], [p for p in doc["paineis"] if p["id"] != "n_abc"])
    doc = servico.update_terms(doc["id"], [{"tema": "Atraso", "palavras": ["atras*"]}])
    ids = [p["id"] for p in doc["paineis"]]
    assert "n_termos" in ids and "n_termos_variantes" in ids and "n_abc" not in ids, "um painel retirado nao volta"
    assert doc["resultado"]["paineis"]["n_termos"]["linhas"][0][1] > 0
    relatorio = Document(servico.build_report(doc["id"], "docx")["caminho"])
    assert any("Temas citados" in p.text for p in relatorio.paragraphs)
    pdf = servico.build_report(doc["id"], "pdf")
    assert pdf["caminho"].endswith(".pdf")


def test_grupos_pequenos_sao_apontados(tmp_path, servico):
    rng = random.Random(4)
    linhas = [[rng.choice(["Sul"] * 30 + ["Norte"] * 30 + ["Ilha"]), round(rng.uniform(10, 50), 1)] for _ in range(900)]
    caminho = grava(tmp_path / "g.csv", ["regiao", "custo_medio"], linhas)
    doc = servico.create("Grupos", {"tipo": "arquivo", "caminho": caminho}, {})
    doc = servico.add_crossing(doc["id"], {"medida": {"funcao": "media", "coluna": "custo_medio"}, "grupo": "regiao"})
    painel = next(p for p in doc["paineis"] if p["id"].startswith("c_"))
    saida = doc["resultado"]["paineis"][painel["id"]]
    assert saida["colunas"] == ["categoria", "valor", "registros"] and small_groups(saida, painel) == 1
    assert small_groups(saida, {**painel, "visual": {"y": "registros"}}) == 0
