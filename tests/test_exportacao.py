"""Exportacao do painel em HTML e do pacote para Power BI, com dados sinteticos."""

import codecs
import csv
import io
import json
import re
import zipfile
from pathlib import Path

import duckdb
import pytest

from safe_analytics.exportacao import dax_measures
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
    linhas = [linha + ["canceled" if n % 40 == 0 else "delivered"] for n, linha in enumerate(vendas())]
    caminho = grava(tmp_path / "v.csv", COLUNAS + ["order_status"], linhas)
    doc = servico.create("Vendas </script>", {"tipo": "arquivo", "caminho": caminho}, {"customer_unique_id": "pseudonimizar"}, objetivo="Onde agir primeiro?")
    servico.update_targets(doc["id"], {"n_nota": {"valor": 4.5, "sentido": "maior"}})
    return servico.get(doc["id"])


def test_painel_html_autocontido_e_sem_sql(tmp_path, analise, servico):
    saida = servico.export_dashboard(analise["id"], "html", str(tmp_path), "painel")
    texto = open(saida["caminho"], encoding="utf-8").read()
    assert saida["caminho"].endswith(".html") and "Content-Security-Policy" in texto and "default-src 'none'" in texto
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=", texto), "nada pode ser buscado fora do arquivo"
    dados = json.loads(re.search(r'<script id="dados" type="application/json">(.*?)</script>', texto, re.S).group(1))
    assert dados["nome"] == "Vendas </script>" and dados["objetivo"] == "Onde agir primeiro?" and dados["metas"]["n_nota"]["valor"] == 4.5
    assert "sql" not in json.dumps(dados["paineis"]) and "chave_pseudonimo" not in texto
    assert dados["resultados"]["n_pedidos"]["linhas"] == analise["resultado"]["paineis"]["n_pedidos"]["linhas"]
    assert texto.count("</script>") == 2, "o nome com </script> nao pode fechar a tag antes da hora"
    eventos = [e for e in servico.audit.events_for(analise["id"]) if e["evento"] == "Painel exportado"]
    assert eventos and "HTML" in eventos[-1]["detalhe"]


def test_pacote_power_bi(tmp_path, analise, servico):
    saida = servico.export_dashboard(analise["id"], "powerbi", str(tmp_path), "pacote")
    with zipfile.ZipFile(saida["caminho"]) as pacote:
        nomes = set(pacote.namelist())
        assert nomes == {"base.parquet", "base_dicionario.csv", "carregar.pq", "medidas.dax", "indicadores_referencia.csv", "painel.html", "LEIA-ME.txt"}
        pacote.extract("base.parquet", tmp_path / "pbi")
        medidas = pacote.read("medidas.dax").decode("utf-8")
        referencia = list(csv.reader(io.StringIO(pacote.read("indicadores_referencia.csv").decode("utf-8-sig")), delimiter=";"))
        consulta = pacote.read("carregar.pq").decode("utf-8")
    linhas = duckdb.sql(f"SELECT count(*) FROM '{(tmp_path / 'pbi' / 'base.parquet').as_posix()}'").fetchone()[0]
    assert linhas == analise["resultado"]["perfil"]["linhas"]
    assert "Parquet.Document" in consulta and 'Pasta = "C:\\Pasta\\do\\pacote\\"' in consulta
    assert "Pedidos efetivos =" in medidas and "Nota média =" in medidas and "Recompra (%) =" in medidas
    assert 'NOT (base[order_status] IN { "canceled" })' in medidas and "DATE(2023, 1, 1)" in medidas and "DATE(2024, 9, 1)" in medidas
    valores = {linha[0]: linha[1] for linha in referencia[1:]}
    assert valores["Pedidos efetivos"] == str(analise["resultado"]["paineis"]["n_pedidos"]["linhas"][0][0])


def test_pacote_avisa_dados_pessoais(tmp_path, servico):
    caminho = grava(tmp_path / "p.csv", ["email", "valor"], [[f"p{i}@exemplo.com", i] for i in range(50)])
    doc = servico.create("Pessoais", {"tipo": "arquivo", "caminho": caminho}, {"email": "manter"})
    aviso = servico.destination_check(doc["id"], str(tmp_path), "powerbi", "zip")
    assert aviso["exige_confirmacao"] and any("dados pessoais" in item["texto"] for item in aviso["avisos"])
    with pytest.raises(ValueError, match="Confirme"):
        servico.export_dashboard(doc["id"], "powerbi", str(tmp_path), "x")
    assert not servico.destination_check(doc["id"], str(tmp_path), "painel", "html")["exige_confirmacao"]


def test_medidas_sem_papeis_de_negocio():
    medidas = dax_measures({"papeis": {}, "periodo": None})
    assert medidas == [("Pedidos efetivos", "CALCULATE(COUNTROWS(base), FILTER(base, TRUE()))", "n_pedidos")]
    com_aspas = dax_measures({"papeis": {"status": "situacao", "valor": "valor]x"}, "perdidos": ['can"celado']})
    assert 'IN { "can""celado" }' in com_aspas[0][1] and "base[valor]]x]" in com_aspas[1][1]


def test_todo_csv_entregue_sai_na_mesma_convencao(tmp_path, analise, servico):
    """Separador ';', decimal com virgula e BOM em todo CSV entregue, de dentro e de fora do zip.

    O COPY do DuckDB nao tem opcao de decimal virgula, entao a base saia com ponto enquanto o
    resto do pacote saia com virgula: duas convencoes no mesmo zip e nenhuma abrindo certa no
    Excel em ingles. A conversao vale so para o CSV, e o parquet aqui prova que nos outros
    formatos o numero continua numero.
    """
    cabecalhos = {
        "base.csv": b"order_id;customer_unique_id;product_id;order_purchase_date;order_delivered_customer_date;order_estimated_delivery_date;price;review_score;review_comment_message;order_status",
        "base_dicionario.csv": b"coluna_original;coluna_final;tipo_original;tipo_final;protecao;valores_ajustados;valores_anulados;observacao",
        "zip/base_dicionario.csv": b"coluna_original;coluna_final;tipo_original;tipo_final;protecao;valores_ajustados;valores_anulados;observacao",
        "zip/indicadores_referencia.csv": b"medida;valor_safe_analytics;unidade",
    }
    pasta = tmp_path / "parquet"
    pasta.mkdir()
    servico.export_base(analise["id"], "csv", str(tmp_path), "base")
    pacote = servico.export_dashboard(analise["id"], "powerbi", str(tmp_path), "pacote")
    base_parquet = Path(servico.export_base(analise["id"], "parquet", str(pasta), "base")["caminho"])
    tipos = {linha[0]: linha[1] for linha in duckdb.sql(f"DESCRIBE SELECT * FROM '{base_parquet.as_posix()}'").fetchall()}
    assert "price" in tipos, "base sintética sem decimal"
    assert tipos["price"].startswith(("DECIMAL", "DOUBLE", "FLOAT")), "o numero virado texto nao pode sair do CSV"

    with zipfile.ZipFile(pacote["caminho"]) as empacotado:
        arquivos = {
            "base.csv": (tmp_path / "base.csv").read_bytes(),
            "base_dicionario.csv": (tmp_path / "base_dicionario.csv").read_bytes(),
            "zip/base_dicionario.csv": empacotado.read("base_dicionario.csv"),
            "zip/indicadores_referencia.csv": empacotado.read("indicadores_referencia.csv"),
        }
    for nome, bruto in arquivos.items():
        assert bruto.startswith(codecs.BOM_UTF8), f"{nome} sem BOM: o Excel abriria os acentos errados"
        corpo = bruto[len(codecs.BOM_UTF8):]
        primeira = corpo.split(b"\n", 1)[0].rstrip(b"\r")
        assert primeira == cabecalhos[nome], nome
        assert b";" in primeira and b"," not in primeira, nome
        assert not re.search(rb"\d\.\d", bruto), f"{nome} com decimal em ponto"
        linhas = [linha for linha in csv.reader(io.StringIO(corpo.decode("utf-8")), delimiter=";") if linha]
        assert len({len(linha) for linha in linhas}) == 1, f"{nome} com numero de colunas irregular"
    for nome in ("base.csv", "zip/indicadores_referencia.csv"):
        assert re.search(rb"\d,\d", arquivos[nome]), f"{nome} sem decimal em virgula"
