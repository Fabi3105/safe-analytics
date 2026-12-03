"""Modelo multivariado, cruzamento livre, percentual do total e progresso, com dados sinteticos."""

import csv
import random
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from safe_analytics import progresso
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.negocio import detect_roles
from safe_analytics.perguntas import answer_question, build_crossing
from safe_analytics.profiler import profile_source
from safe_analytics.rotulos import labels_for
from safe_analytics.server import create_app
from safe_analytics.service import Service
from safe_analytics.vault import Vault


@pytest.fixture
def arquivo(tmp_path):
    """Regiao e canal pesam na nota. O canal esta concentrado no Norte, o que confunde a comparacao simples."""
    rng = random.Random(5)
    caminho = tmp_path / "pedidos.csv"
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["id_venda", "data_venda", "regiao", "canal", "tamanho", "valor_venda", "nota"])
        for n in range(4000):
            regiao = ["Norte", "Sul", "Leste", "Oeste"][n % 4]
            canal = "site" if (regiao == "Norte" and rng.random() < 0.8) or rng.random() < 0.2 else "loja"
            tamanho = rng.choice(["P", "M", "G"])
            nota = 4.0 - (1.2 if regiao == "Norte" else 0) - (0.6 if canal == "site" else 0) + rng.gauss(0, 0.5)
            dia = date(2024, 1, 1) + timedelta(days=n % 360)
            escrita.writerow([f"v{n}", f"{dia} 09:00:00", regiao, canal, tamanho, round(50 + rng.random() * 100, 2), round(nota, 2)])
    return caminho


@pytest.fixture
def base(arquivo):
    with open_source(arquivo, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        yield fonte, perfil, detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]])


def test_modelo_separa_o_efeito_de_cada_coluna(base):
    fonte, perfil, papeis, rotulos = base
    resposta = answer_question(fonte, perfil, {"tipo": "modelo", "medida": {"funcao": "media", "coluna": "nota"}}, papeis, rotulos)
    pesos = {linha[0]: linha[1] for linha in resposta["resultado"]["linhas"]}
    assert pesos["Região"] > pesos["Canal"] > pesos.get("Tamanho", 0)
    assert resposta["evidencia"]["efeito"] > 0.4 and "validação cruzada" in resposta["evidencia"]["teste"]
    canal = next(linha for linha in resposta["detalhes"] if linha.startswith("Canal"))
    # O efeito isolado do canal fica perto de -0,6, e nao do valor inflado pela regiao.
    assert "Maior efeito: site, -0,5" in canal or "Maior efeito: site, -0,6" in canal, canal
    repetida = answer_question(fonte, perfil, {"tipo": "modelo", "medida": {"funcao": "media", "coluna": "nota"}}, papeis, rotulos)
    assert repetida["resultado"]["sha256"] == resposta["resultado"]["sha256"]
    assert resposta["resultado"]["sha256"] and resposta["painel"]["sql"] is None


def test_modelo_recusa_soma(base):
    fonte, perfil, papeis, rotulos = base
    with pytest.raises(ValueError):
        answer_question(fonte, perfil, {"tipo": "modelo", "medida": {"funcao": "soma", "coluna": "valor_venda"}}, papeis, rotulos)


def test_cruzamento_livre_com_percentual_sobre_o_total(base):
    fonte, perfil, papeis, rotulos = base
    painel = build_crossing({"medida": {"funcao": "contagem"}, "grupo": "regiao", "grupo2": "canal"}, perfil, papeis, rotulos, fonte.con)
    linhas = fonte.con.execute(painel["sql"]).fetchall()
    assert painel["visual"]["y"] == "percentual" and round(sum(linha[2] for linha in linhas)) == 100
    assert all(" · " in linha[0] for linha in linhas)
    tempo = build_crossing({"medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao", "data": "data_venda"}, perfil, papeis, rotulos, fonte.con)
    assert tempo["tipo"] == "tabela" and fonte.con.execute(tempo["sql"]).fetchall()


def test_percentual_considera_grupos_fora_do_limite(tmp_path):
    caminho = tmp_path / "uf.csv"
    caminho.write_text("uf,id_venda\n" + "".join(f"U{i % 40},{i}\n" for i in range(4000)), encoding="utf-8")
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        painel = build_crossing({"medida": {"funcao": "contagem"}, "grupo": "uf"}, perfil, {}, {}, fonte.con)
        linhas = fonte.con.execute(painel["sql"]).fetchall()
    assert len(linhas) == 30 and linhas[0][2] == 2.5


def test_progresso_mede_a_tarefa_sem_dados():
    alca = progresso.begin("teste_progresso_1")
    with progresso.scope(20, 60):
        progresso.step(50, "Etapa interna")
    assert progresso.read("teste_progresso_1") == {"percentual": 40, "etapa": "Etapa interna", "concluido": False}
    progresso.step(10)
    assert progresso.read("teste_progresso_1")["percentual"] == 40
    progresso.end(alca)
    assert progresso.read("teste_progresso_1")["concluido"] is True
    assert progresso.begin("../x") is None


def test_api_de_cruzamento_e_progresso(arquivo, tmp_path):
    service = Service(tmp_path / "workspace")
    client = TestClient(create_app(service, "token-uso-unico", 8000))
    assert client.get("/entrar?t=token-uso-unico", follow_redirects=False).status_code == 303
    origem = {"Origin": "http://testserver"}
    assert client.post("/api/desbloquear", json={"senha": "frase-de-teste-123"}, headers=origem).status_code == 200
    assert client.put("/api/identificacao", json={"dados": {"analista": "A", "empresa": "E"}}, headers=origem).status_code == 200
    criado = client.post("/api/analises", json={"nome": "Teste", "fonte": {"tipo": "arquivo", "caminho": str(arquivo)}, "decisoes": {}},
                         headers={**origem, "X-Progresso": "progresso_criacao_1"})
    assert criado.status_code == 200
    assert client.get("/api/progresso/progresso_criacao_1").json() == {"percentual": 100, "etapa": "Concluído", "concluido": True}
    assert client.get("/api/progresso/x").status_code == 400
    analise = criado.json()["id"]
    resposta = client.post(f"/api/analises/{analise}/cruzamentos", json={"spec": {"medida": {"funcao": "contagem"}, "grupo": "regiao"}}, headers=origem)
    assert resposta.status_code == 200
    painel = next(p for p in resposta.json()["paineis"] if p["id"].startswith("c_"))
    assert resposta.json()["resultado"]["paineis"][painel["id"]]["colunas"] == ["categoria", "valor", "percentual"]
    assert client.post(f"/api/analises/{analise}/foco", json={"ids": []}, headers=origem).status_code == 200
    assert any(p["id"] == painel["id"] for p in client.get(f"/api/analises/{analise}").json()["paineis"])
    service.shutdown()
