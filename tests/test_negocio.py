"""Modelo de dados e leitura de negocio, somente com dados sinteticos."""

import csv
from datetime import date, timedelta

import pytest
from docx import Document

from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.joins import open_join, preview_join, suggest_model
from safe_analytics.negocio import build_business, complete_period, detect_roles
from safe_analytics.privacy import personal_columns
from safe_analytics.profiler import profile_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault


def grava(caminho, colunas, linhas):
    with caminho.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(colunas)
        escritor.writerows(linhas)
    return str(caminho)


@pytest.fixture
def loja(tmp_path):
    """Pedidos com dois itens e dois pagamentos: um cruzamento ingenuo quadruplicaria o valor."""
    pedidos, itens, pagamentos, avaliacoes, clientes = [], [], [], [], []
    inicio = date(2024, 1, 1)
    for n in range(600):
        dia = inicio + timedelta(days=n % 365)
        atrasado = n % 10 == 0
        prometida = dia + timedelta(days=10)
        entrega = prometida + timedelta(days=5 if atrasado else -3)
        status = "canceled" if n % 50 == 1 else "delivered"
        pedidos.append([f"o{n:04d}", f"c{n:04d}", status, f"{dia} 10:00:00", f"{entrega} 10:00:00" if status == "delivered" else "", f"{prometida} 00:00:00"])
        clientes.append([f"c{n:04d}", f"u{n % 500:04d}", "SP" if n % 3 else "BA"])
        itens += [[f"o{n:04d}", 1, f"p{n % 5}", f"s{n % 25:02d}", "100.00", "10.00"], [f"o{n:04d}", 2, f"p{(n + 1) % 5}", f"s{n % 25:02d}", "50.00", "5.00"]]
        pagamentos += [[f"o{n:04d}", 1, "cartao", "2", "100.00"], [f"o{n:04d}", 2, "voucher", "1", "65.00"]]
        avaliacoes.append([f"r{n}a", f"o{n:04d}", 1, f"{entrega} 11:00:00"])
        avaliacoes.append([f"r{n}b", f"o{n:04d}", 2 if atrasado else 5, f"{entrega} 12:00:00"])
    pedidos.append(["o9998", "c9998", "delivered", "2023-06-10 10:00:00", "2023-06-12 10:00:00", "2023-06-20 00:00:00"])
    pedidos.append(["o9999", "c9999", "delivered", "2025-03-02 10:00:00", "2025-03-04 10:00:00", "2025-03-20 00:00:00"])
    produtos = [[f"p{i}", f"categoria_{i}"] for i in range(5)]
    vendedores = [[f"s{i:02d}", "SP"] for i in range(25)]
    return [
        grava(tmp_path / "loja_orders_dataset.csv", ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"], pedidos),
        grava(tmp_path / "loja_order_items_dataset.csv", ["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"], itens),
        grava(tmp_path / "loja_order_payments_dataset.csv", ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"], pagamentos),
        grava(tmp_path / "loja_order_reviews_dataset.csv", ["review_id", "order_id", "review_score", "review_answer_timestamp"], avaliacoes),
        grava(tmp_path / "loja_customers_dataset.csv", ["customer_id", "customer_unique_id", "customer_state"], clientes),
        grava(tmp_path / "loja_products_dataset.csv", ["product_id", "product_category_name"], produtos),
        grava(tmp_path / "loja_sellers_dataset.csv", ["seller_id", "seller_state"], vendedores),
    ]


def montar(arquivos):
    modelo = suggest_model(arquivos)
    return modelo, [{k: t[k] for k in ("apelido", "caminho", "arquivos")} for t in modelo["tabelas"]], modelo["ligacoes"]


def test_arquivos_de_estruturas_diferentes_nao_sao_empilhados(loja):
    with pytest.raises(ValueError, match="estruturas diferentes"):
        open_source(loja[:2], all_text=True)


def test_partes_da_mesma_tabela_continuam_empilhando(tmp_path):
    a = grava(tmp_path / "jan.csv", ["id", "valor"], [[1, 10]])
    b = grava(tmp_path / "fev.csv", ["id", "valor", "extra"], [[2, 20, 1]])
    with open_source([a, b], all_text=True) as fonte:
        assert fonte.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 2


def test_modelo_detecta_nivel_e_relacoes(loja):
    modelo, _tabelas, ligacoes = montar(loja)
    assert modelo["tabelas"][0]["apelido"] == "orders" and not modelo["nao_ligadas"]
    tipos = {link["direita"]: link["cardinalidade"] for link in ligacoes}
    assert tipos == {"customers": "1:1", "order_items": "1:N", "order_payments": "1:N", "order_reviews": "1:N", "products": "N:1", "sellers": "N:1"}
    assert next(link for link in ligacoes if link["direita"] == "products")["esquerda"] == "order_items"


def test_agregacao_nao_infla_valores(loja):
    _modelo, tabelas, ligacoes = montar(loja)
    previa = preview_join(tabelas, ligacoes)
    assert previa["linhas_resultado"] == previa["linhas_principal"] == 602 and not previa["multiplica"]
    with open_join(tabelas, ligacoes) as fonte:
        linhas, preco, pago = fonte.con.execute('SELECT count(*), sum(order_items_price), sum(order_payments_payment_value) FROM dados').fetchone()
        assert linhas == 602 and float(preco) == 600 * 150 and float(pago) == 600 * 165
        # Com duas avaliacoes, vale a mais recente.
        nota = fonte.con.execute("SELECT order_reviews_review_score FROM dados WHERE orders_order_id = 'o0000'").fetchone()[0]
        assert str(nota) == "2"
        categoria = fonte.con.execute("SELECT products_product_category_name_principal FROM dados WHERE orders_order_id = 'o0003'").fetchone()[0]
        assert categoria == "categoria_3"  # item de maior valor


def test_periodo_ignora_pontas_residuais(loja):
    _modelo, tabelas, ligacoes = montar(loja)
    with open_join(tabelas, ligacoes) as fonte:
        clean_source(fonte)
        periodo = complete_period(fonte.con, "orders_order_purchase_timestamp")
    assert periodo["inicio"] == "2024-01-01" and periodo["fim"] == "2025-01-01"
    assert periodo["meses_excluidos"] == ["2023-06", "2025-03"] and periodo["linhas_excluidas"] == 2


def test_leitura_de_negocio(loja):
    _modelo, tabelas, ligacoes = montar(loja)
    with open_join(tabelas, ligacoes) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis = detect_roles(perfil)
        assert papeis["valor"] == "order_items_price" and papeis["cliente"] == "customers_customer_unique_id"
        assert papeis["data_evento"] == "orders_order_purchase_timestamp" and papeis["data_prometida"] == "orders_order_estimated_delivery_date"
        negocio, paineis = build_business(fonte.con, perfil, papeis)
        valores = {p["id"]: fonte.con.execute(p["sql"]).fetchone()[0] for p in paineis if p["tipo"] == "indicador"}
    cancelados = sum(1 for n in range(600) if n % 50 == 1)
    assert valores["n_pedidos"] == 600 - cancelados and float(valores["n_vendas"]) == (600 - cancelados) * 150
    assert float(valores["n_ticket"]) == 150 and float(valores["n_frete_pct"]) == 10
    assert {item["id"] for item in negocio["conclusoes"]} >= {"atraso_nota", "perdas"}
    assert all(item["acao"] and item["por_que"] for item in negocio["conclusoes"])


def test_nome_de_categoria_nao_e_dado_pessoal():
    assert personal_columns(["products_product_category_name", "nome_produto"]) == []
    assert personal_columns(["customer_name", "nome", "nome_cliente_loja"]) == ["customer_name", "nome", "nome_cliente_loja"]


def test_base_sem_papeis_mantem_paineis_gerais(tmp_path):
    caminho = grava(tmp_path / "medidas.csv", ["sensor", "leitura"], [[f"s{i % 3}", i] for i in range(60)])
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    doc = service.create("Geral", {"tipo": "arquivo", "caminho": caminho}, {})
    assert not any(p["id"].startswith("n_") for p in doc["paineis"]) and any(p["id"] == "p_total" for p in doc["paineis"])


def test_relatorio_comeca_pelo_resumo_executivo(loja, tmp_path):
    _modelo, tabelas, ligacoes = montar(loja)
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    doc = service.create("Loja", {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": ligacoes}, {})
    assert doc["paineis"][0]["id"] == "n_pedidos" and doc["negocio"]["periodo"]["meses"] == 12
    atualizado = service.update_roles(doc["id"], {**doc["negocio"]["papeis"], "frete": ""})
    assert not any(p["id"] == "n_frete_pct" for p in atualizado["paineis"])
    assert service.build_report(doc["id"], "pdf")["sha256"]
    relatorio = service.build_report(doc["id"], "docx")
    texto = " ".join(paragrafo.text for paragrafo in Document(relatorio["caminho"]).paragraphs)
    assert "Resumo executivo" in texto and "Próximo passo sugerido" in texto and texto.index("Resumo executivo") < texto.index("Anexo de verificação")
