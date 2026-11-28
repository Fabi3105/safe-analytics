"""Base reaproveitada entre acoes, unidades dos indicadores e correlacao, com dados sinteticos."""

import random

import pytest
from docx import Document
from scipy import stats

from safe_analytics import service as service_module
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.correlacao import matrix_sql, strength
from safe_analytics.joins import open_join
from safe_analytics.negocio import build_business, detect_roles
from safe_analytics.profiler import profile_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault
from test_negocio import grava, loja, montar  # noqa: F401  (loja e fixture)


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


@pytest.fixture
def contadores(monkeypatch, servico):
    """Conta quantas vezes a fonte e lida e quantas vezes o perfil completo e calculado."""
    contagem = {"leituras": 0, "perfis": 0}
    abrir, perfilar = servico._open, service_module.profile_source

    def conta_leitura(*args, **kwargs):
        contagem["leituras"] += 1
        return abrir(*args, **kwargs)

    def conta_perfil(*args, **kwargs):
        contagem["perfis"] += 1
        return perfilar(*args, **kwargs)

    monkeypatch.setattr(servico, "_open", conta_leitura)
    monkeypatch.setattr(service_module, "profile_source", conta_perfil)
    return contagem


def test_acoes_depois_da_higienizacao_nao_releem_a_base(loja, servico, contadores):
    _modelo, tabelas, ligacoes = montar(loja)
    doc = servico.create("Loja", {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": ligacoes}, {})
    assert contadores == {"leituras": 1, "perfis": 1}
    analise = doc["id"]
    papeis = doc["negocio"]["papeis"]
    servico.add_crossing(analise, {"medida": {"funcao": "contagem"}, "grupo": papeis["regiao"]})
    servico.choose_focus(analise, [])
    servico.update_panels(analise, servico.get(analise)["paineis"])
    servico.ask(analise, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": papeis["nota"]}, "grupo": papeis["regiao"]})
    servico.update_roles(analise, {**papeis, "frete": ""})
    servico.export_base(analise, "csv")
    assert contadores == {"leituras": 1, "perfis": 1}, "cada acao voltou a ler ou perfilar a base"
    # Atualizar le a fonte de novo, para perceber dados novos, mas reaproveita o perfil se nada mudou.
    servico.refresh(analise)
    assert contadores == {"leituras": 2, "perfis": 1}


def test_filtro_nao_altera_a_base_guardada(loja, servico):
    _modelo, tabelas, ligacoes = montar(loja)
    doc = servico.create("Loja", {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": ligacoes}, {})
    coluna = doc["resultado"]["filtros"][0]["coluna"]
    valor = doc["resultado"]["filtros"][0]["valores"][0]
    completo = servico.filtered(doc["id"], {})
    recorte = servico.filtered(doc["id"], {coluna: valor})
    assert recorte["n_pedidos"]["linhas"][0][0] < completo["n_pedidos"]["linhas"][0][0]
    assert servico.filtered(doc["id"], {})["n_pedidos"]["sha256"] == completo["n_pedidos"]["sha256"]
    with pytest.raises(ValueError):
        servico.filtered(doc["id"], {"coluna_inexistente": "x"})


def test_indicadores_dizem_a_grandeza(loja, servico):
    _modelo, tabelas, ligacoes = montar(loja)
    doc = servico.create("Loja", {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": ligacoes}, {})
    visual = {p["id"]: p.get("visual") or {} for p in doc["paineis"]}
    titulos = {p["id"]: p["titulo"] for p in doc["paineis"]}
    assert titulos["n_vendas"] == "Faturamento no período (sem frete)" and visual["n_vendas"]["prefixo"] == "R$"
    assert "dinheiro" in visual["n_vendas"]["legenda"] and "sem frete" in visual["n_vendas"]["legenda"]
    assert visual["n_ticket"]["prefixo"] == "R$" and visual["n_pedidos"]["sufixo"] == "pedidos"
    assert visual["n_prazo"]["sufixo"] == "dias" and visual["n_atraso"]["sufixo"] == "%" and visual["n_nota"]["sufixo"] == "de 5"
    assert visual["n_categoria"]["prefixo"] == "R$" and visual["n_categoria"]["y"] == "percentual"
    # O analista troca a moeda. A escolha de grafico continua.
    servico.update_visual(doc["id"], "n_mensal", "coluna", {"rotulos": True})
    dolar = servico.update_roles(doc["id"], {**doc["negocio"]["papeis"], "_moeda": "US$"})
    mensal = next(p for p in dolar["paineis"] if p["id"] == "n_mensal")
    assert next(p for p in dolar["paineis"] if p["id"] == "n_vendas")["visual"]["prefixo"] == "US$"
    assert mensal["tipo"] == "coluna" and mensal["visual"]["rotulos"] and mensal["visual"]["prefixo"] == "US$"
    with pytest.raises(ValueError):
        servico.update_roles(doc["id"], {**doc["negocio"]["papeis"], "_moeda": "XYZ"})
    relatorio = servico.build_report(doc["id"], "docx")
    documento = Document(relatorio["caminho"])
    celulas = " ".join(cell.text for table in documento.tables for row in table.rows for cell in row.cells)
    assert "US$ " in celulas and " pedidos" in celulas and "O que mede" in celulas


def test_correlacao_aponta_o_atraso_como_ligado_a_nota(loja):
    _modelo, tabelas, ligacoes = montar(loja)
    with open_join(tabelas, ligacoes) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        negocio, paineis = build_business(fonte.con, perfil, detect_roles(perfil))
        painel = next(p for p in paineis if p["id"] == "n_correlacao")
        linhas = fonte.con.execute(painel["sql"]).fetchall()
    assert linhas[0][0].startswith(("Entrega atrasada", "Dias além do prazo")) and linhas[0][1] <= -0.9
    assert linhas[0][2] == "forte"
    # A correlacao do atraso entra na conclusao do atraso, que aparece primeiro para o gestor.
    conclusao = next(item for item in negocio["conclusoes"] if item["id"] == "atraso_nota")
    assert "correlação de Spearman entre atraso e nota é forte" in conclusao["o_que"]
    assert not any(item["id"] == "correlacao" for item in negocio["conclusoes"])


def test_spearman_em_sql_confere_com_scipy_inclusive_com_empates(tmp_path):
    rng = random.Random(7)
    linhas = []
    for _ in range(3000):
        x = rng.randint(1, 5)  # muitos empates, como uma nota de 1 a 5
        y = x * 2 + rng.gauss(0, 3)
        z = rng.random()
        linhas.append([x, round(y, 3), round(z, 4)])
    caminho = grava(tmp_path / "medidas.csv", ["nota", "gasto", "ruido"], linhas)
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        sql = matrix_sql([('"nota"', "Nota"), ('"gasto"', "Gasto"), ('"ruido"', "Ruído")])
        resultado = {linha[0]: linha[1] for linha in fonte.con.execute(sql).fetchall()}
    colunas = list(zip(*linhas))
    esperado = stats.spearmanr(colunas[0], colunas[1]).statistic
    assert resultado["Nota × Gasto"] == round(esperado, 2)
    assert abs(resultado["Nota × Ruído"]) < 0.1
    assert strength(-0.55) == "forte" and strength(0.31) == "moderada" and strength(0.05) == "muito fraca"


def test_correlacao_sem_atraso_vira_conclusao_propria(tmp_path):
    rng = random.Random(11)
    linhas = []
    for n in range(800):
        gasto = rng.randint(50, 500)
        nota = min(5, max(1, round(1 + gasto / 110 + rng.gauss(0, 0.6))))
        linhas.append([f"o{n}", f"2024-{n % 12 + 1:02d}-10", f"c{n % 300}", gasto, nota])
    caminho = grava(tmp_path / "vendas.csv", ["order_id", "order_date", "customer_id", "valor", "nota"], linhas)
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        negocio, _paineis = build_business(fonte.con, perfil, detect_roles(perfil))
    conclusao = next(item for item in negocio["conclusoes"] if item["id"] == "correlacao")
    assert "mesmo sentido" in conclusao["o_que"] and conclusao["painel"] == "n_correlacao" and "rho" not in conclusao


def test_painel_padrao_ganha_correlacao_sem_papeis_de_negocio(tmp_path, servico):
    rng = random.Random(3)
    caminho = grava(tmp_path / "imoveis.csv", ["area_m2", "quartos", "preco_pedido"],
                    [[a, max(1, a // 40), a * 5000 + rng.randint(0, 90000)] for a in (rng.randint(30, 300) for _ in range(400))])
    doc = servico.create("Imóveis", {"tipo": "arquivo", "caminho": caminho}, {})
    painel = next(p for p in doc["paineis"] if p["id"] == "p_correlacao")
    resultado = doc["resultado"]["paineis"]["p_correlacao"]
    assert painel["visual"]["legenda"] and resultado["colunas"] == ["par", "correlacao", "forca", "registros"]
    assert resultado["linhas"][0][1] > 0.8
