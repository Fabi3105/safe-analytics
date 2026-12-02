"""Funil de etapas: por registro, por entidade e comparando grupos, com numeros plantados em dados sinteticos."""

import csv
import random

import pytest

from safe_analytics.analysis import compatible_charts
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.negocio import detect_roles
from safe_analytics.perguntas import answer_question, clean_spec, interpret, suggest_questions
from safe_analytics.profiler import profile_source
from safe_analytics.report import _chart
from safe_analytics.rotulos import labels_for

SESSOES = 3000


@pytest.fixture(scope="module")
def eventos(tmp_path_factory):
    """3000 sessoes: todas veem, 1 em 5 poe no carrinho (no celular, 1 em 10), metade dessas compra, e 30 compram sem carrinho."""
    rng = random.Random(3)
    caminho = tmp_path_factory.mktemp("funil") / "eventos.csv"
    esperado = {"view": 0, "cart": 0, "purchase": 0, "sem_carrinho": 0, "celular": [0, 0], "computador": [0, 0]}
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["event_time", "event_type", "product_id", "price", "user_session", "aparelho"])
        for sessao in range(SESSOES):
            aparelho = "celular" if sessao % 2 else "computador"
            eventos_da_sessao = ["view"] * rng.randrange(1, 4)
            carrinho = sessao % (10 if aparelho == "celular" else 5) == 0
            compra = carrinho and sessao % 20 == 0
            if carrinho:
                eventos_da_sessao.append("cart")
            if compra:
                eventos_da_sessao.append("purchase")
            if not carrinho and sessao % 100 == 1:
                eventos_da_sessao.append("purchase")  # compra sem carrinho: fica fora da contagem acumulada
                esperado["sem_carrinho"] += 1
            esperado["view"] += 1
            esperado["cart"] += carrinho
            esperado["purchase"] += compra
            esperado[aparelho][0] += 1
            esperado[aparelho][1] += compra
            for posicao, tipo in enumerate(eventos_da_sessao):
                escrita.writerow([f"2019-10-{1 + sessao % 28:02d} 10:{posicao:02d}:00", tipo, 1000 + sessao % 50, 10.5, f"s{sessao:05d}", aparelho])
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        yield fonte, perfil, detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]]), esperado


def etapas(*valores):
    return [{"coluna": "event_type", "op": "=", "valor": valor} for valor in valores]


def responder(base, spec):
    fonte, perfil, papeis, rotulos, _esperado = base
    return answer_question(fonte, perfil, spec, papeis, rotulos)


def test_funil_por_sessao_bate_com_o_plantado(eventos):
    esperado = eventos[4]
    resposta = responder(eventos, {"tipo": "funil", "etapas": etapas("view", "cart", "purchase"), "entidade": "user_session", "escopo": False})
    linhas = resposta["resultado"]["linhas"]
    assert resposta["resultado"]["colunas"] == ["etapa", "quantidade", "pct_inicio", "pct_anterior"]
    assert [linha[1] for linha in linhas] == [esperado["view"], esperado["cart"], esperado["purchase"]]
    assert linhas[0][2:] == [100.0, 100.0]
    assert linhas[2][3] == round(100 * esperado["purchase"] / esperado["cart"], 1)
    assert "A maior perda é de \"view\" para \"cart\"" in resposta["resposta"]
    assert any(f"{esperado['sem_carrinho']} chegaram a \"purchase\" sem passar" in cuidado for cuidado in resposta["cuidados"])
    assert any("ordem no tempo não é conferida" in cuidado for cuidado in resposta["cuidados"])
    painel = {**resposta["painel"], "tipo": "funil"}
    assert compatible_charts(painel, resposta["resultado"]) == ["funil", "barra", "tabela"]
    assert _chart(painel, resposta["resultado"], "#1c5cab")[:4] == b"\x89PNG"


def test_funil_por_registro_conta_linhas(eventos):
    resposta = responder(eventos, {"tipo": "funil", "etapas": [{"coluna": "event_type", "op": "preenchido"}, {"coluna": "event_type", "op": "=", "valor": "cart", "nome": "Carrinho"}],
                                   "escopo": False})
    linhas = resposta["resultado"]["linhas"]
    assert linhas[0][0] == "event_type preenchido" and linhas[1][0] == "Carrinho"
    assert resposta["resultado"]["colunas"][1] == "registros"
    assert linhas[1][1] == eventos[4]["cart"]
    assert "ordem no tempo" not in " ".join(resposta["cuidados"])
    with pytest.raises(ValueError, match="Contar por"):
        responder(eventos, {"tipo": "funil", "etapas": etapas("view", "cart"), "escopo": False})


def test_funil_compara_grupos(eventos):
    esperado = eventos[4]
    resposta = responder(eventos, {"tipo": "funil", "etapas": etapas("view", "cart", "purchase"), "entidade": "user_session", "grupo": "aparelho", "escopo": False})
    # O total nao muda quando se compara: cada sessao conta uma vez no funil geral.
    assert resposta["resultado"]["linhas"][0][1] == esperado["view"]
    computador = round(100 * esperado["computador"][1] / esperado["computador"][0], 1)
    assert f"computador {str(computador).replace('.', ',')}%" in " ".join(resposta["detalhes"])
    assert resposta["evidencia"]["efeito_nome"] == "V de Cramér" and resposta["evidencia"]["valor_p"] < 0.05


def test_etapas_invalidas_sao_recusadas(eventos):
    perfil = eventos[1]
    with pytest.raises(ValueError, match="de 2 a 8"):
        clean_spec({"tipo": "funil", "etapas": etapas("view")}, perfil)
    with pytest.raises(ValueError, match="nomes diferentes"):
        clean_spec({"tipo": "funil", "etapas": etapas("view", "view")}, perfil)
    with pytest.raises(ValueError):
        clean_spec({"tipo": "funil", "etapas": [{"coluna": "nao_existe", "op": "=", "valor": "x"}, *etapas("view")]}, perfil)
    with pytest.raises(ValueError, match="Nenhum registro"):
        responder(eventos, {"tipo": "funil", "etapas": etapas("nunca", "view"), "entidade": "user_session", "escopo": False})


def test_funil_sugerido_e_texto_livre(eventos):
    _fonte, perfil, papeis, rotulos, _esperado = eventos
    sugestoes = [item for item in suggest_questions(perfil, papeis, rotulos) if item["tipo"] == "funil"]
    assert sugestoes and [item["valor"] for item in sugestoes[0]["spec"]["etapas"]] == ["view", "cart", "purchase"]
    assert sugestoes[0]["spec"]["entidade"] == "user_session"
    entendido = interpret("qual a conversao do funil de compra?", perfil, papeis, rotulos)
    assert entendido["spec"]["tipo"] == "funil" and not entendido["faltando"]
    assert "view › cart › purchase" in entendido["entendido"]


def test_funil_por_datas_preenchidas(tmp_path):
    """Pedidos com datas de aprovacao, envio e entrega: o funil vem das datas, na ordem de preenchimento."""
    caminho = tmp_path / "pedidos.csv"
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["pedido_id", "data_compra", "data_aprovacao", "data_envio", "data_entrega", "data_estimada_entrega", "valor"])
        for pedido in range(400):
            aprovado, enviado, entregue = pedido % 10 != 0, pedido % 5 != 0, pedido % 4 == 0
            escrita.writerow([f"p{pedido}", "2024-01-05", "2024-01-06" if aprovado else "", "2024-01-08" if aprovado and enviado else "",
                              "2024-01-12" if aprovado and enviado and entregue else "", "2024-01-20", 10 + pedido % 7])
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis, rotulos = detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]])
        spec = next(item["spec"] for item in suggest_questions(perfil, papeis, rotulos) if item["tipo"] == "funil")
        assert [item["coluna"] for item in spec["etapas"]] == ["data_compra", "data_aprovacao", "data_envio", "data_entrega"], "a data estimada nao e etapa"
        resposta = answer_question(fonte, perfil, {**spec, "escopo": False}, papeis, rotulos)
        assert [linha[1] for linha in resposta["resultado"]["linhas"]] == [400, 360, 320, 80]


def test_muitas_datas_nao_viram_funil_sugerido(tmp_path):
    """Fichas como a do SRAG tem dezenas de datas sem sequencia: nascimento, vacina, exames."""
    caminho = tmp_path / "fichas.csv"
    nomes = ["dt_notific", "dt_nasc", "dose_1_cov", "dt_pcr", "dt_interna", "dt_entuti", "dt_saiduti", "dt_evoluca", "dt_encerra"]
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["id", *nomes])
        for n in range(300):
            escrita.writerow([n, *[("2024-03-01" if (n + i) % (i + 1) == 0 else "") for i in range(len(nomes))]])
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        rotulos = labels_for([c["nome"] for c in perfil["detalhe_colunas"]])
        assert not [item for item in suggest_questions(perfil, detect_roles(perfil), rotulos) if item["tipo"] == "funil"]
