"""Modelos de ciencia de dados nas perguntas, com sinais plantados em dados sinteticos."""

import csv
import math
import random
from datetime import date, timedelta

import pytest

from safe_analytics.analysis import compatible_charts
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.negocio import detect_roles
from safe_analytics.perguntas import answer_question, clean_spec, interpret
from safe_analytics.profiler import profile_source
from safe_analytics.rotulos import labels_for


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """36 meses com sazonalidade, pares de produtos, clientes que saem mais no Norte e uma loja com valores inflados."""
    rng = random.Random(7)
    caminho = tmp_path_factory.mktemp("ciencia") / "vendas.csv"
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["pedido_id", "cliente_codigo", "data_venda", "regiao", "canal", "loja", "produto", "valor_venda", "valor_digitado", "cancelado"])
        pedido = 0
        for cliente in range(900):
            regiao = ["Norte", "Sul", "Leste"][cliente % 3]
            grande = cliente % 4 == 0
            inicio = rng.randrange(0, 30)
            # No Norte o cliente fica pouco; nos demais, bem mais.
            duracao = rng.randrange(1, 5) if regiao == "Norte" else rng.randrange(6, 36)
            for mes in range(inicio, min(36, inicio + duracao)):
                # Sazonalidade: dezembro com o dobro de pedidos.
                ano, m = 2022 + mes // 12, mes % 12 + 1
                for _ in range(2 if m == 12 else 1):
                    pedido += 1
                    dia = date(ano, m, 1) + timedelta(days=rng.randrange(0, 27))
                    canal = "site" if pedido % 2 else "loja"
                    loja = f"L{pedido % 12}"
                    itens = ["Cafe", "Filtro"] if rng.random() < 0.5 else [rng.choice(["Pao", "Leite", "Queijo", "Suco", "Bolo", "Agua"])]
                    if rng.random() < 0.3:
                        itens.append(rng.choice(["Pao", "Leite", "Agua"]))
                    for produto in itens:
                        valor = math.exp(rng.gauss(5.5 if grande else 3.5, 1.2))
                        if loja == "L3" and rng.random() < 0.08:
                            valor *= 40
                        cancelado = 1 if rng.random() < (0.35 if canal == "site" else 0.05) else 0
                        escrita.writerow([f"p{pedido}", f"c{cliente}", f"{dia} 10:00:00", regiao, canal, loja, produto, round(valor, 2),
                                          rng.randrange(100, 1000), cancelado])
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        yield fonte, perfil, detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]])


def responder(base, spec):
    fonte, perfil, papeis, rotulos = base
    return answer_question(fonte, perfil, spec, papeis, rotulos)


def grafico(resposta):
    return compatible_charts(resposta["painel"], resposta["resultado"])[0]


def test_previsao_escolhe_modelo_sazonal_e_preve_dezembro(base):
    resposta = responder(base, {"tipo": "previsao", "medida": {"funcao": "contagem"}, "data": "data_venda"})
    linhas = resposta["resultado"]["linhas"]
    futuro = [linha for linha in linhas if linha[1] is None]
    assert len(futuro) == 6 and all(linha[3] <= linha[2] <= linha[4] for linha in futuro)
    assert "errou em média" in resposta["resposta"] and resposta["evidencia"]["efeito"] is not None
    assert grafico(resposta) == "linha"
    segunda = responder(base, {"tipo": "previsao", "medida": {"funcao": "contagem"}, "data": "data_venda"})
    assert segunda["resultado"]["sha256"] == resposta["resultado"]["sha256"], "mesma base, mesma previsao"


def test_benford_separa_valores_naturais_de_digitados(base):
    natural = responder(base, {"tipo": "benford", "valor": "valor_venda"})
    digitado = responder(base, {"tipo": "benford", "valor": "valor_digitado"})
    assert natural["evidencia"]["leitura"] != "não conformidade"
    assert digitado["evidencia"]["leitura"] == "não conformidade" and "investigar" in digitado["resposta"]
    assert grafico(natural) == "referencia" and len(natural["resultado"]["linhas"]) == 9
    esperado = [linha[2] for linha in natural["resultado"]["linhas"]]
    assert esperado[0] == pytest.approx(30.10, abs=0.01) and esperado[-1] == pytest.approx(4.58, abs=0.01)


def test_registros_atipicos_acha_a_loja_com_valores_inflados(base):
    resposta = responder(base, {"tipo": "registros_atipicos", "valor": "valor_venda", "grupo": "loja"})
    assert resposta["resultado"]["linhas"][0][0] == "L3"
    assert "escala logarítmica" in " ".join(resposta["cuidados"])


def test_chance_mostra_que_o_site_cancela_mais(base):
    resposta = responder(base, {"tipo": "chance", "medida": {"funcao": "taxa", "condicao": {"coluna": "cancelado", "op": "=", "valor": "1"}}})
    assert "Canal" in resposta["resposta"] and "vezes maior" in resposta["resposta"]
    assert resposta["evidencia"]["efeito"] > 0.7, "AUC alta: o canal separa bem"
    assert resposta["painel"]["sql"] is None and resposta["resultado"]["sha256"]
    with pytest.raises(ValueError):
        clean_spec({"tipo": "chance", "medida": {"funcao": "media", "coluna": "valor_venda"}}, base[1])


def test_perfis_separa_clientes_grandes(base):
    resposta = responder(base, {"tipo": "perfis", "entidade": "cliente_codigo"})
    assert resposta["evidencia"]["efeito_nome"] == "silhueta"
    assert grafico(resposta) == "calor"
    perfis = {linha[0] for linha in resposta["resultado"]["linhas"]}
    assert 2 <= len(perfis) <= 6
    assert responder(base, {"tipo": "perfis", "entidade": "cliente_codigo"})["resultado"]["sha256"] == resposta["resultado"]["sha256"]


def test_cesta_acha_cafe_com_filtro(base):
    resposta = responder(base, {"tipo": "cesta", "entidade": "pedido_id", "grupo": "produto"})
    assert resposta["resultado"]["linhas"][0][0] == "Cafe + Filtro"
    assert resposta["evidencia"]["valor_p"] < 0.001


def test_sobrevivencia_mostra_que_o_norte_sai_antes(base):
    resposta = responder(base, {"tipo": "sobrevivencia", "entidade": "cliente_codigo", "data": "data_venda", "grupo": "regiao"})
    assert grafico(resposta) == "degrau"
    curva = [linha[1] for linha in resposta["resultado"]["linhas"]]
    assert curva[0] == 100 and all(a >= b for a, b in zip(curva, curva[1:])), "a curva nunca sobe"
    assert resposta["evidencia"]["valor_p"] < 0.001
    norte = next(item for item in resposta["detalhes"] if "Mediana" in item)
    assert norte.index("Norte") > norte.index("Sul"), "o Norte tem a menor permanencia e fica por ultimo"


def test_graficos_novos_nas_perguntas_antigas(base):
    caixa = responder(base, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "valor_venda"}, "grupo": "regiao"})
    assert compatible_charts(caixa["painel"], caixa["resultado"]) == ["caixa", "barra", "tabela"]
    dispersao = responder(base, {"tipo": "relacao", "medida": {"funcao": "media", "coluna": "valor_venda"}, "x": "valor_digitado"})
    assert grafico(dispersao) == "dispersao" and len(dispersao["resultado"]["linhas"]) <= 1500
    pareto = responder(base, {"tipo": "concentracao", "medida": {"funcao": "soma", "coluna": "valor_venda"}, "grupo": "cliente_codigo"})
    acumulado = [linha[3] for linha in pareto["resultado"]["linhas"]]
    assert grafico(pareto) == "pareto" and acumulado == sorted(acumulado)
    cascata = responder(base, {"tipo": "variacao", "medida": {"funcao": "contagem"}, "grupo": "regiao", "data": "data_venda"})
    linhas = cascata["resultado"]["linhas"]
    assert grafico(cascata) == "cascata" and linhas[0][2] == linhas[-1][2] == "total"
    assert linhas[0][1] + sum(linha[1] for linha in linhas[1:-1]) == pytest.approx(linhas[-1][1]), "a cascata fecha do total anterior ao atual"
    calor = responder(base, {"tipo": "segmentos", "medida": {"funcao": "media", "coluna": "valor_venda"}, "grupo": "regiao", "grupo2": "canal"})
    assert grafico(calor) == "calor"


@pytest.mark.parametrize("texto, tipo", [
    ("os valores seguem a lei de benford?", "benford"),
    ("previsao de vendas para os proximos meses", "previsao"),
    ("qual a chance de cancelar?", "chance"),
    ("quais produtos sao comprados juntos?", "cesta"),
    ("quanto tempo os clientes ficam ativos?", "sobrevivencia"),
    ("quais perfis de clientes existem?", "perfis"),
])
def test_texto_livre_reconhece_os_modelos(base, texto, tipo):
    assert interpret(texto, base[1], base[2], base[3])["spec"]["tipo"] == tipo


def test_chance_tira_coluna_que_repete_o_evento(tmp_path):
    """Situacao "cancelada" e o proprio cancelamento: nao pode virar o principal fator da chance de cancelar."""
    rng = random.Random(11)
    caminho = tmp_path / "reservas.csv"
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["reserva_id", "canal", "antecedencia", "cancelado", "situacao_reserva"])
        for reserva in range(2000):
            canal = "site" if reserva % 2 else "balcao"
            cancelado = int(rng.random() < (0.4 if canal == "site" else 0.1))
            escrita.writerow([f"r{reserva}", canal, rng.randrange(0, 300), cancelado, "cancelada" if cancelado else "concluida"])
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis, rotulos = {}, labels_for([c["nome"] for c in perfil["detalhe_colunas"]])
        spec = {"tipo": "chance", "escopo": False, "medida": {"funcao": "taxa", "condicao": {"coluna": "cancelado", "op": "=", "valor": "1"}}}
        resposta = answer_question(fonte, perfil, spec, papeis, rotulos)
    assert "Situação reserva" in resposta["cuidados"][0] or "situacao_reserva" in resposta["cuidados"][0]
    assert "quase sem erro" in resposta["cuidados"][0]
    assert "O que mais muda a chance é Canal = " in resposta["resposta"]
