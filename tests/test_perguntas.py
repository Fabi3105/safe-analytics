"""Nomes legiveis e perguntas aos dados, somente com dados sinteticos."""

import csv
import random
from datetime import date, timedelta

import duckdb
import pytest

from safe_analytics.analysis import default_panels
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.negocio import detect_roles
from safe_analytics.perguntas import _sample, answer_question, clean_spec, interpret, suggest_questions
from safe_analytics.profiler import profile_source
from safe_analytics.rotulos import friendly_name, labels_for, relabel
from safe_analytics.service import Service
from safe_analytics.vault import Vault

SECRETO = "PESSOA_SINTETICA_Q"


@pytest.fixture
def arquivo(tmp_path):
    """Regiao Norte tem nota menor, e a venda cai no fim do periodo so na regiao Sul."""
    rng = random.Random(11)
    caminho = tmp_path / "vendas.csv"
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(["id_venda", "cliente_codigo", "data_venda", "regiao", "canal", "faixa_valor", "valor_venda", "desconto", "nota", "nome_cliente"])
        inicio = date(2023, 1, 1)
        for n in range(6000):
            dia = inicio + timedelta(days=n % 720)
            regiao = ["Norte", "Sul", "Leste"][n % 3]
            base = 100 + (n % 7) * 10
            if regiao == "Sul" and dia >= date(2024, 1, 1):
                base *= 0.5
            valor = round(base + rng.uniform(-5, 5), 2)
            nota = max(1, min(5, round(rng.gauss(2.5 if regiao == "Norte" else 4.2, 0.6))))
            escrita.writerow([f"v{n}", f"c{n % 800}", f"{dia} 10:00:00", regiao, ["loja", "site"][n % 2], "alta" if valor > 120 else "baixa", valor, round(valor * 0.1, 2), nota, f"{SECRETO}{n}"])
    return caminho


@pytest.fixture
def base(arquivo):
    with open_source(arquivo, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis = detect_roles(perfil)
        yield fonte, perfil, papeis, labels_for([c["nome"] for c in perfil["detalhe_colunas"]])


def responder(base, spec):
    fonte, perfil, papeis, rotulos = base
    return answer_question(fonte, perfil, spec, papeis, rotulos)


def test_nomes_legiveis():
    assert friendly_name("order_items_price", ["orders", "order_items"]) == "Preço"
    assert friendly_name("sellers_seller_state_principal", ["sellers"]) == "Estado do vendedor"
    rotulos = labels_for(["produtos_categoria", "produtos_categoria_principal"], ["produtos"])
    assert rotulos == {"produtos_categoria": "Categoria", "produtos_categoria_principal": "Categoria (item principal)"}
    assert friendly_name("preco_m2") == "Preço por m²"
    assert friendly_name("regiao") == "Região"
    rotulos = labels_for(["a_cidade", "b_cidade"], ["a", "b"], {"b_cidade": "Cidade de destino"})
    assert rotulos["b_cidade"] == "Cidade de destino" and rotulos["a_cidade"] != rotulos["b_cidade"]
    assert relabel("Soma de valor_venda em valor_venda_2", {"valor_venda": "Valor"}) == "Soma de valor em valor_venda_2"
    assert relabel("Mediana de x_media por uf", {"x_media": "Média de nota", "uf": "UF"}) == "Mediana de nota por UF"


def test_comparar_detecta_grupo_com_nota_menor(base):
    resposta = responder(base, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"})
    assert resposta["resposta"].endswith("efeito grande.") is False
    assert "Norte o menor" in resposta["resposta"] and resposta["evidencia"]["teste"].startswith("Alexander-Govern")
    assert resposta["evidencia"]["valor_p"] < 0.001 and resposta["evidencia"]["leitura"] == "grande"
    assert resposta["resultado"]["sha256"] and resposta["proximas"]


def test_variacao_localiza_quem_causou_a_queda(base):
    resposta = responder(base, {"tipo": "variacao", "medida": {"funcao": "soma", "coluna": "valor_venda"}, "grupo": "regiao", "data": "data_venda"})
    assert "caiu" in resposta["resposta"] and "Quem mais puxou: Sul" in resposta["resposta"]


def test_fatores_nao_usam_faixa_da_propria_medida(base):
    resposta = responder(base, {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "valor_venda"}})
    assert "Faixa" not in resposta["resposta"] and "faixa_valor" not in str(resposta["detalhes"])
    nota = responder(base, {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "nota"}})
    assert "Região" in nota["resposta"].split(",")[0]


def test_fatores_calculam_atraso_a_partir_das_datas(tmp_path):
    caminho = tmp_path / "entregas.csv"
    linhas = []
    for n in range(1200):
        compra = date(2024, 1, 1) + timedelta(days=n % 300)
        prometida = compra + timedelta(days=10)
        atrasado = n % 5 == 0
        entrega = prometida + timedelta(days=6 if atrasado else -2)
        linhas.append(f"o{n},c{n % 900},delivered,{compra} 08:00:00,{entrega} 08:00:00,{prometida} 00:00:00,{100 + n % 9}.50,{2 if atrasado else 5}\n")
    caminho.write_text("order_id,customer_id,order_status,order_purchase_timestamp,order_delivered_customer_date,order_estimated_delivery_date,price,review_score\n" + "".join(linhas), encoding="utf-8")
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        resposta = answer_question(fonte, perfil, {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "review_score"}}, detect_roles(perfil), labels_for([c["nome"] for c in perfil["detalhe_colunas"]]))
    assert resposta["resposta"].startswith("As colunas mais ligadas") and "Atraso na entrega" in resposta["resposta"]
    assert "Situação" not in resposta["resposta"] and resposta["resultado"]["linhas"]


def test_taxa_com_condicao_e_recorte(base):
    resposta = responder(base, {"tipo": "comparar", "grupo": "canal", "filtros": [{"coluna": "regiao", "op": "=", "valor": "norte"}],
                                "medida": {"funcao": "taxa", "condicao": {"coluna": "nota", "op": "<=", "valor": "2"}}})
    assert resposta["evidencia"]["teste"] == "Qui-quadrado" and "Recorte" in resposta["pergunta"]


@pytest.mark.parametrize("spec", [
    {"tipo": "concentracao", "medida": {"funcao": "soma", "coluna": "valor_venda"}, "grupo": "cliente_codigo"},
    {"tipo": "segmentos", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao", "grupo2": "canal"},
    {"tipo": "relacao", "medida": {"funcao": "media", "coluna": "nota"}, "x": "valor_venda"},
    {"tipo": "retencao", "entidade": "cliente_codigo", "data": "data_venda"},
    {"tipo": "atipicos", "medida": {"funcao": "contagem"}, "data": "data_venda"},
    {"tipo": "evolucao", "medida": {"funcao": "media", "coluna": "valor_venda"}, "data": "data_venda"},
])
def test_todos_os_tipos_respondem(base, spec):
    resposta = responder(base, spec)
    assert resposta["resposta"] and resposta["cuidados"] and resposta["resultado"]["linhas"]


@pytest.mark.parametrize("spec", [
    {"tipo": "invalido"},
    {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nao_existe"}, "grupo": "regiao"},
    {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": 'regiao" OR 1=1 --'},
    {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "regiao", "filtros": [{"coluna": "regiao", "op": "; DROP", "valor": "x"}]},
    {"tipo": "evolucao", "medida": {"funcao": "contagem"}, "data": "regiao"},
])
def test_pergunta_invalida_e_recusada(base, spec):
    with pytest.raises(ValueError):
        clean_spec(spec, base[1])


def test_mesma_pergunta_da_mesma_resposta(base):
    spec = {"tipo": "fatores", "medida": {"funcao": "media", "coluna": "nota"}}
    primeira, segunda = responder(base, spec), responder(base, spec)
    assert primeira["detalhes"] == segunda["detalhes"] and primeira["resultado"]["sha256"] == segunda["resultado"]["sha256"]


def test_amostra_nao_distorce_valores_repetidos():
    con = duckdb.connect()
    consulta = "SELECT (i % 2)::DOUBLE x, (i % 5)::DOUBLE y FROM range(100000) t(i)"
    primeira = con.execute(_sample(consulta, 2000)).fetchall()
    assert primeira == con.execute(_sample(consulta, 2000)).fetchall() and len(primeira) == 2000
    assert 0.45 < sum(linha[0] for linha in primeira) / 2000 < 0.55
    assert all(0.16 < sum(linha[1] == valor for linha in primeira) / 2000 < 0.24 for valor in range(5))


def test_valor_com_aspas_nao_quebra_a_consulta(base):
    resposta = responder(base, {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "canal", "filtros": [{"coluna": "regiao", "op": "!=", "valor": "x' OR '1'='1"}]})
    assert resposta["evidencia"]["n"] == 6000


def test_texto_livre_e_interpretado_por_regras(base):
    _fonte, perfil, papeis, rotulos = base
    assert interpret("Por que o valor de venda caiu?", perfil, papeis, rotulos)["spec"]["tipo"] == "variacao"
    fator = interpret("O que mais explica a nota?", perfil, papeis, rotulos)
    assert fator["spec"]["tipo"] == "fatores" and fator["spec"]["medida"]["coluna"] == "nota"
    grupo = interpret("Compare a nota por canal", perfil, papeis, rotulos)
    assert grupo["spec"]["tipo"] == "comparar" and grupo["spec"]["grupo"] == "canal"


def test_preco_sem_pedido_nao_vira_venda(tmp_path):
    caminho = tmp_path / "pesquisa.csv"
    linhas = [f"{'AB'[i % 2]},2024-{1 + i % 9:02d}-10,{50 + i % 11}.50\n" for i in range(300)]
    caminho.write_text("cidade,data_coleta,preco_venda\n" + "".join(linhas), encoding="utf-8")
    with open_source(caminho, all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis = detect_roles(perfil)
        assert "valor" not in papeis
        assert not any("sum(" in painel["sql"] for painel in default_panels(perfil))
        sugestoes = suggest_questions(perfil, papeis, labels_for([c["nome"] for c in perfil["detalhe_colunas"]]))
        assert sugestoes and all(item["spec"]["medida"]["funcao"] != "soma" for item in sugestoes if item["spec"].get("medida"))


def test_fluxo_completo_no_cofre(arquivo, tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    doc = service.create("Vendas", {"tipo": "arquivo", "caminho": str(arquivo)}, {"nome_cliente": "mascarar"})
    info = service.questions(doc["id"])
    assert info["sugestoes"] and "nome_cliente" not in {c["nome"] for c in info["colunas"]}
    with pytest.raises(ValueError):
        service.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "nome_cliente"})
    resposta = service.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"})
    assert SECRETO not in str(resposta) and len(service.questions(doc["id"])["historico"]) == 1
    atualizado = service.question_to_panel(doc["id"], resposta["id"])
    assert any(p["id"] == f"q_{resposta['id']}" for p in atualizado["paineis"])
    atualizado = service.update_labels(doc["id"], {"regiao": "Área comercial"})
    assert atualizado["rotulos"]["regiao"] == "Área comercial"
    assert service.build_report(doc["id"], "pdf")["sha256"] and service.build_report(doc["id"], "docx")["sha256"]
    assert service.generate_dossier(doc["id"])["parecer"]["situacao"]
    eventos = (tmp_path / "workspace" / "auditoria.jsonl").read_text(encoding="utf-8")
    assert "pergunta_respondida" in eventos and resposta["resposta"] not in eventos
    service.delete_question(doc["id"], resposta["id"])
    assert not service.questions(doc["id"])["historico"]
    service.shutdown()
    assert service._ready is None
