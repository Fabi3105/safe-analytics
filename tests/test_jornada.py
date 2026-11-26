"""Jornada do analista: previa, colunas, periodo, conferencia, modelo, historico e SQL, com dados sinteticos."""

import duckdb
import pytest
from docx import Document

from safe_analytics.service import Service
from safe_analytics.vault import Vault
from test_aprofundamento import COLUNAS, vendas
from test_negocio import grava


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


@pytest.fixture
def analise(tmp_path, servico):
    caminho = grava(tmp_path / "v.csv", COLUNAS + ["regiao"], [linha + ["Sul" if n % 3 else "Norte"] for n, linha in enumerate(vendas())])
    return servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {"customer_unique_id": "pseudonimizar"}, objetivo="Por que a nota caiu?"), caminho


def test_previa_mascara_pessoais_e_conta_repetidas(tmp_path, servico):
    linhas = [["Ana Souza", "ana@exemplo.com", 10], ["Bruno Lima", "bruno@exemplo.com", 20]] * 3
    caminho = grava(tmp_path / "c.csv", ["nome_cliente", "email", "valor"], linhas)
    previa = servico.preview_source({"tipo": "arquivo", "caminho": caminho})
    assert previa["total"] == 6 and previa["duplicadas"] == 4 and len(previa["linhas"]) == 6
    assert previa["linhas"][0][1] == "•••" and "email" in previa["pessoais"]
    assert previa["linhas"][0][2] == "10", "a previa le como texto, antes da conversao de tipos"
    assert any("cópias exatas" in aviso for aviso in previa["avisos"])
    sem_cabecalho = grava(tmp_path / "s.csv", ["column0", "column1", "column2"], [[1, 2, 3]])
    assert any("cabeçalho" in aviso for aviso in servico.preview_source({"tipo": "arquivo", "caminho": sem_cabecalho})["avisos"])


def test_avisos_de_colunas(tmp_path, servico):
    linhas = [[f"o{n}", f"c{n % 50}", f"2024-{n % 12 + 1:02d}-10", f"2024-{n % 12 + 1:02d}-12", 10.0 + n % 7, 1 + n % 4, 50.0] for n in range(600)]
    caminho = grava(tmp_path / "p.csv", ["order_id", "customer_id", "order_date", "order_approved_date", "price", "quantidade", "payment_value"], linhas)
    # Por padrao, preco x quantidade vira o valor de venda e o aviso de preco unitario nao e necessario.
    padrao = servico.create("Itens calculados", {"tipo": "arquivo", "caminho": caminho}, {})
    assert padrao["negocio"]["papeis"]["valor"] == "valor_total_calculado"
    assert not any(a["papel"] == "valor" and a["severidade"] == "critico" for a in padrao["negocio"]["avisos_papeis"])
    # Com o calculo desligado, o aviso critico volta.
    doc = servico.create("Itens", {"tipo": "arquivo", "caminho": caminho}, {}, {"calcular_valor_total": False})
    avisos = doc["negocio"]["avisos_papeis"]
    assert any(a["papel"] == "valor" and a["severidade"] == "critico" and "quantidade" in a["texto"] for a in avisos)
    assert any(a["papel"] == "valor" and "colunas que podem ser" in a["texto"] for a in avisos)
    fotos = grava(tmp_path / "f.csv", ["order_id", "customer_id", "order_date", "price", "product_photos_qty"], [linha[:3] + [linha[4], 1 + n % 5] for n, linha in enumerate(linhas)])
    avisos = servico.create("Fotos", {"tipo": "arquivo", "caminho": fotos}, {})["negocio"]["avisos_papeis"]
    assert not any(a["severidade"] == "critico" for a in avisos), "quantidade de fotos nao e quantidade vendida"


def test_confirmar_colunas_com_justificativa(analise, servico):
    doc, _caminho = analise
    assert not doc.get("papeis_conferidos")
    assert next(i for i in servico.checklist(doc["id"])["itens"] if i["id"] == "colunas")["situacao"] == "atencao"
    papeis = doc["negocio"]["papeis"]
    doc = servico.update_roles(doc["id"], {**papeis, "_conferido": True})
    assert doc["papeis_conferidos"] and not doc.get("justificativas"), "confirmar sem mudar nao exige justificativa"
    doc = servico.update_roles(doc["id"], {**papeis, "nota": "", "_justificativa": "A nota vem de outra pesquisa."})
    assert doc["justificativas"][0]["acao"] == "colunas" and "nota" in doc["justificativas"][0]["alvo"]
    eventos = [e for e in servico.audit.events_for(doc["id"]) if e["evento"] == "Justificativa do analista registrada"]
    assert eventos and "outra pesquisa" not in str(servico.audit._entries()), "a trilha guarda so a acao, nunca o texto"


def test_periodo_escolhido_vale_para_indicadores_e_perguntas(analise, servico):
    doc, _caminho = analise
    total = doc["resultado"]["paineis"]["n_pedidos"]["linhas"][0][0]
    doc = servico.set_period(doc["id"], {"inicio": "2024-01", "fim": "2024-06"}, "Pedido do cliente: primeiro semestre.")
    assert doc["negocio"]["periodo"]["manual"] and doc["negocio"]["periodo"]["meses"] == 6
    assert doc["resultado"]["paineis"]["n_pedidos"]["linhas"][0][0] == 900 < total
    assert any("fora do período escolhido" in a["texto"] for a in doc["negocio"]["avisos_papeis"])
    resposta = servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "regiao"})
    assert sum(linha[1] for linha in resposta["resultado"]["linhas"]) == 900
    for invalido in ({"inicio": "2024-13", "fim": "2024-14"}, {"inicio": "2024-06", "fim": "2024-01"}, {"inicio": "2030-01", "fim": "2030-02"}):
        with pytest.raises(ValueError):
            servico.set_period(doc["id"], invalido)
    assert servico.set_period(doc["id"], None)["resultado"]["paineis"]["n_pedidos"]["linhas"][0][0] == total


def test_conferencia_antes_da_entrega(analise, servico):
    doc, _caminho = analise
    itens = {i["id"]: i for i in servico.checklist(doc["id"])["itens"]}
    assert itens["objetivo"]["situacao"] == "ok" and itens["erros"]["situacao"] == "ok" and itens["pessoais"]["situacao"] == "ok"
    assert "manuais" not in itens, "indicadores de negocio gerados pelas regras nao sao alteracao manual"
    paineis = doc["paineis"] + [{"id": "p_quebrado", "titulo": "Quebrado", "tipo": "tabela", "sql": "SELECT coluna_que_nao_existe FROM dados"}]
    servico.update_panels(doc["id"], paineis)
    conferencia = servico.checklist(doc["id"])
    itens = {i["id"]: i for i in conferencia["itens"]}
    assert itens["erros"]["situacao"] == "critico" and "Quebrado" in itens["erros"]["detalhe"] and conferencia["criticos"] >= 1
    assert itens["manuais"]["situacao"] == "atencao"


def test_remover_painel_guarda_a_justificativa_e_vai_ao_relatorio(analise, servico):
    doc, _caminho = analise
    servico.update_panels(doc["id"], [p for p in doc["paineis"] if p["id"] != "n_pareto"], "Repete a curva ABC.")
    doc = servico.get(doc["id"])
    assert doc["justificativas"][0]["acao"] == "painel_removido"
    relatorio = Document(servico.build_report(doc["id"], "docx")["caminho"])
    textos = " ".join(p.text for p in relatorio.paragraphs) + " ".join(c.text for t in relatorio.tables for r in t.rows for c in r.cells)
    assert "Por que a nota caiu?" in textos and "Repete a curva ABC." in textos and "Decisões do analista" in textos
    assert servico.get(doc["id"])["entregas"] == 1


def test_comparar_dois_recortes(analise, servico):
    doc, _caminho = analise
    comparacao = servico.compare_cuts(doc["id"], "regiao", "Sul", "Norte")
    pedidos = next(linha for linha in comparacao["linhas"] if linha["painel"] == "n_pedidos")
    assert pedidos["a"] + pedidos["b"] == doc["resultado"]["paineis"]["n_pedidos"]["linhas"][0][0]
    assert pedidos["a"] == pytest.approx(2 * pedidos["b"], rel=0.05)
    with pytest.raises(ValueError):
        servico.compare_cuts(doc["id"], "regiao", "Sul", "Sul")
    assert servico.filtered(doc["id"], {})["n_pedidos"]["linhas"] == doc["resultado"]["paineis"]["n_pedidos"]["linhas"], "a base volta intacta"


def test_historico_mostra_o_que_mudou(tmp_path, analise, servico):
    doc, caminho = analise
    assert servico.differences(doc["id"])["linhas"] == []
    grava(tmp_path / "v.csv", COLUNAS + ["regiao"], [linha + ["Sul"] for linha in vendas()[:-450]])
    servico.refresh(doc["id"])
    mudancas = servico.differences(doc["id"])
    pedidos = next(linha for linha in mudancas["linhas"] if linha["painel"] == "n_pedidos")
    assert mudancas["atual"] == 2 and mudancas["comparada"] == 1 and pedidos["depois"] < pedidos["antes"] and pedidos["variacao"] < 0


def test_sql_exportado_roda_no_duckdb_com_outro_periodo(tmp_path, analise, servico):
    doc, caminho = analise
    pacote = servico.sql_bundle(doc["id"])
    assert pacote["nome"].endswith(".sql") and "getvariable('inicio')" in pacote["texto"]
    con = duckdb.connect()
    con.execute(f"CREATE VIEW dados AS SELECT * FROM read_csv_auto('{caminho}')")
    texto = pacote["texto"].replace("DATE '2023-01-01'", "DATE '2024-01-01'", 1)
    resultados = []
    for comando in [parte.strip() for parte in texto.split(";\n") if parte.strip()]:
        linhas = [linha for linha in comando.splitlines() if linha.strip() and not linha.startswith("--")]
        if "n_pedidos" in comando:
            resultados.append(con.execute("\n".join(linhas)).fetchone()[0])
        elif linhas and linhas[0].startswith("SET VARIABLE"):
            con.execute("\n".join(linhas))
    assert resultados == [1200], "8 meses de 2024 com 150 pedidos cada"


def test_modelo_reaproveita_escolhas_em_outra_fonte(tmp_path, analise, servico):
    doc, _caminho = analise
    servico.update_terms(doc["id"], [{"tema": "Atraso", "palavras": ["atras*"]}])
    servico.update_targets(doc["id"], {"n_nota": {"valor": 4.5, "sentido": "maior"}})
    servico.add_crossing(doc["id"], {"medida": {"funcao": "contagem"}, "grupo": "regiao"})
    outra = grava(tmp_path / "w.csv", COLUNAS + ["regiao"], [linha + ["Leste"] for linha in vendas(semente=9)])
    novo = servico.create("Vendas mês seguinte", {"tipo": "arquivo", "caminho": outra}, {}, modelo=doc["id"])
    assert novo["termos"] == [{"tema": "Atraso", "palavras": ["atras*"]}] and novo["metas"]["n_nota"]["valor"] == 4.5
    assert novo["objetivo"] == "Por que a nota caiu?" and novo["modelo"]["id"] == doc["id"]
    assert any(p["id"].startswith("c_") for p in novo["paineis"]) and "n_termos" in novo["resultado"]["paineis"]


def test_preferencia_de_nivel(servico):
    assert servico.preferences()["nivel"] == "analista"
    assert servico.save_preferences({"nivel": "guiado"})["nivel"] == "guiado"
    with pytest.raises(ValueError):
        servico.save_preferences({"nivel": "mestre"})
