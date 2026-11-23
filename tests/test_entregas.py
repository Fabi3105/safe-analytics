"""Selecao de arquivos, destino das exportacoes e opcoes de grafico, com dados sinteticos."""

import base64
from pathlib import Path

import duckdb
import pytest
from openpyxl import Workbook

from safe_analytics.analysis import chart_series, clean_visual, donut_slices, is_part_of_whole
from safe_analytics.connectors import open_source
from safe_analytics.delivery import classify, deliver, inspect_folder, safe_filename
from safe_analytics.joins import open_join
from safe_analytics.report import _chart
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"


@pytest.fixture
def pasta(tmp_path):
    folder = tmp_path / "origem"
    folder.mkdir()
    for mes in range(1, 5):
        (folder / f"vendas_{mes}.csv").write_text(f"id;regiao;valor\n{mes};Sul;10,50\n{mes + 10};Norte;20,00\n", encoding="utf-8")
    return folder


@pytest.fixture
def servico(tmp_path, pasta):
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("Vendas", {"tipo": "arquivo", "caminho": str(pasta)}, {})
    return service, doc


def test_seleciona_so_alguns_arquivos_da_pasta(pasta):
    escolhidos = [str(pasta / "vendas_1.csv"), str(pasta / "vendas_3.csv")]
    with open_source(escolhidos, all_text=True) as source:
        assert source.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 4
        assert source.con.execute("SELECT count(*) FROM dados WHERE id = '2'").fetchone()[0] == 0
        with pytest.raises(duckdb.Error):
            source.con.execute(f"SELECT * FROM read_csv('{(pasta / 'vendas_2.csv').as_posix()}')").fetchall()


def test_selecao_exige_mesmo_formato(pasta):
    outro = pasta / "x.json"
    outro.write_text('[{"id": 1}]', encoding="utf-8")
    with pytest.raises(ValueError, match="mesmo formato"):
        open_source([str(pasta / "vendas_1.csv"), str(outro)])


def test_empilha_varios_excel(tmp_path):
    arquivos = []
    for numero in range(2):
        livro = Workbook()
        livro.active.append(["id", "valor"])
        livro.active.append([numero, numero * 2.5])
        caminho = tmp_path / f"p{numero}.xlsx"
        livro.save(caminho)
        arquivos.append(str(caminho))
    with open_source(arquivos) as source:
        assert source.con.execute("SELECT count(*), sum(valor) FROM dados").fetchone() == (2, 2.5)


def test_cruzamento_aceita_arquivos_escolhidos(pasta, tmp_path):
    clientes = tmp_path / "regioes.csv"
    clientes.write_text("regiao,gerente\nSul,G1\nNorte,G2\n", encoding="utf-8")
    tabelas = [{"apelido": "vendas", "arquivos": [str(pasta / "vendas_1.csv"), str(pasta / "vendas_2.csv")]}, {"apelido": "regioes", "caminho": str(clientes)}]
    ligacoes = [{"esquerda": "vendas", "direita": "regioes", "coluna_esquerda": "regiao", "coluna_direita": "regiao"}]
    with open_join(tabelas, ligacoes) as source:
        assert source.con.execute("SELECT count(*), count(regioes_gerente) FROM dados").fetchone() == (4, 4)


@pytest.mark.parametrize("caminho,tipo", [
    (r"C:\Users\A\OneDrive - Empresa\Docs", "nuvem"), (r"C:\Users\A\Dropbox\x", "nuvem"),
    (r"G:\Meu Drive\x", "nuvem"), ("\\\\servidor\\dados", "rede"),
])
def test_classifica_destino(caminho, tipo):
    assert classify(Path(caminho)) == tipo


def test_box_so_conta_como_nuvem_quando_e_a_pasta(tmp_path):
    assert classify(Path(r"C:\Users\A\Box\relatorios")) == "nuvem"
    assert classify(Path(r"C:\Users\A\Toolbox\relatorios")) != "nuvem"


@pytest.mark.parametrize("nome", ["", "   ", "CON", "..."])
def test_nome_invalido(nome):
    with pytest.raises(ValueError):
        safe_filename(nome, "pdf")


def test_nome_nao_escapa_da_pasta():
    assert "/" not in safe_filename("../../segredo", "pdf") and "\\" not in safe_filename("..\\..\\segredo", "pdf")
    assert safe_filename("relatorio.pdf", "pdf") == "relatorio.pdf"


def test_entrega_nao_sobrescreve_sem_pedir(tmp_path):
    origem, alvo = tmp_path / "a.bin", tmp_path / "b.bin"
    origem.write_bytes(b"novo")
    alvo.write_bytes(b"antigo")
    with pytest.raises(FileExistsError):
        deliver(origem, alvo)
    assert alvo.read_bytes() == b"antigo"
    deliver(origem, alvo, overwrite=True)
    assert alvo.read_bytes() == b"novo" and not list(tmp_path.glob("*.parcial"))


def test_exporta_para_pasta_escolhida(servico, tmp_path):
    service, doc = servico
    destino = tmp_path / "servidor"
    destino.mkdir()
    relatorio = service.build_report(doc["id"], "pdf", str(destino), "entrega")
    assert Path(relatorio["caminho"]) == destino / "entrega.pdf" and (destino / "entrega.pdf").read_bytes()[:4] == b"%PDF"
    base = service.export_base(doc["id"], "csv", str(destino), "base")
    assert (destino / "base.csv").exists() and (destino / "base_dicionario.csv").exists()
    with pytest.raises(FileExistsError):
        service.export_base(doc["id"], "csv", str(destino), "base")
    assert service.export_base(doc["id"], "csv", str(destino), "base", sobrescrever=True)["sha256"] == base["sha256"]
    log = (service.workspace / "auditoria.jsonl").read_text(encoding="utf-8")
    assert str(destino).replace("\\", "\\\\") not in log and service.audit.verify()[0]
    assert service.default_destination()["pasta"] == str(destino.resolve())


def test_dado_pessoal_sem_mascara_exige_confirmacao(tmp_path):
    fonte = tmp_path / "p.csv"
    fonte.write_text("nome_cliente;valor\nPessoa A;1\nPessoa B;2\n", encoding="utf-8")
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("P", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    destino = tmp_path / "saida"
    destino.mkdir()
    info = service.destination_check(doc["id"], str(destino), "base", "csv")
    assert info["exige_confirmacao"] and any("nome_cliente" in item["texto"] for item in info["avisos"])
    with pytest.raises(ValueError, match="Confirme"):
        service.export_base(doc["id"], "csv", str(destino), "x")
    assert not list(destino.iterdir())
    assert service.export_base(doc["id"], "csv", str(destino), "x", confirmado=True)["linhas"] == 2
    protegido = service.create("Q", {"tipo": "arquivo", "caminho": str(fonte)}, {"nome_cliente": "mascarar"})
    assert not service.destination_check(protegido["id"], str(destino), "base", "csv", "y")["exige_confirmacao"]


def test_inspeciona_destino_sem_deixar_arquivo(tmp_path):
    info = inspect_folder(str(tmp_path), tmp_path)
    assert info["gravavel"] and info["avisos"] and not list(tmp_path.iterdir())
    with pytest.raises(ValueError):
        inspect_folder("relativo/pasta", tmp_path)


def test_trocar_cliente_nao_sugere_pasta_anterior(servico, tmp_path):
    service, doc = servico
    destino = tmp_path / "cliente_a"
    destino.mkdir()
    service.save_identity({"analista": "A", "empresa": "Cliente A"})
    service.build_report(doc["id"], "pdf", str(destino), "r")
    service.save_identity({"analista": "A", "empresa": "Cliente B"})
    assert service.default_destination()["pasta"] != str(destino.resolve())


def test_visual_nao_reexecuta_nem_altera_hash(servico):
    service, doc = servico
    painel = next(p for p in doc["paineis"] if p["tipo"] == "barra")
    antes = doc["resultado"]["paineis"][painel["id"]]["sha256"]
    versao = doc["resultado"]["versao"]
    assert service.update_visual(doc["id"], painel["id"], "coluna", {"ordem": "menor", "limite": 5, "rotulos": True})["tipo"] == "coluna"
    atual = service.get(doc["id"])
    salvo = next(p for p in atual["paineis"] if p["id"] == painel["id"])
    assert salvo["tipo"] == "coluna" and salvo["visual"]["ordem"] == "menor"
    assert atual["resultado"]["paineis"][painel["id"]]["sha256"] == antes and atual["resultado"]["versao"] == versao
    assert service.build_report(doc["id"], "docx")["sha256"]
    assert next(p for p in service.refresh(doc["id"])["paineis"] if p["id"] == painel["id"])["tipo"] == "coluna"
    with pytest.raises(ValueError):
        service.update_visual(doc["id"], painel["id"], "pizza3d", {})
    indicador = next(p for p in doc["paineis"] if p["tipo"] == "indicador")
    with pytest.raises(ValueError):
        service.update_visual(doc["id"], indicador["id"], "barra", {})


def test_serie_ordena_limita_e_escolhe_colunas():
    resultado = {"colunas": ["cat", "qtd", "valor"], "linhas": [["A", 1, 30.0], ["B", 3, 10.0], ["C", 2, 20.0]]}
    painel = {"tipo": "barra", "sql": "SELECT 1", "visual": {"y": "valor", "ordem": "menor", "limite": 2}}
    serie = chart_series(painel, resultado)
    assert serie["rotulos"] == ["B", "C"] and serie["valores"] == [10.0, 20.0] and serie["total"] == 3
    assert clean_visual({"ordem": "x", "limite": "abc"}) == {"ordem": "original", "limite": 0, "rotulos": False}


def test_rosca_so_para_partes_de_um_todo():
    assert is_part_of_whole({"sql": "SELECT a, sum(v) FROM dados GROUP BY 1"}, [1, 2])
    assert not is_part_of_whole({"sql": "SELECT a, avg(v) FROM dados GROUP BY 1"}, [1, 2])
    assert not is_part_of_whole({"sql": "SELECT a, sum(v) FROM dados GROUP BY 1"}, [1, -2])
    nomes, valores = donut_slices(list("ABCDEFGH"), [8, 7, 6, 5, 4, 3, 2, 1])
    assert len(nomes) == 6 and nomes[-1] == "Outros" and valores[-1] == 6 and sum(valores) == 36


@pytest.mark.parametrize("tipo", ["barra", "coluna", "linha", "area", "rosca", "histograma"])
def test_relatorio_desenha_todos_os_tipos(tipo):
    resultado = {"colunas": ["periodo", "valor"], "linhas": [[f"2025-0{i}", i * 10] for i in range(1, 9)]}
    imagem = _chart({"tipo": tipo, "sql": "SELECT periodo, sum(v) FROM dados", "visual": {"rotulos": True}}, resultado, "#1c5cab")
    assert imagem[:4] == base64.b64decode("iVBORw==")
