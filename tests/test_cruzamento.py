"""Cruzamento de varios arquivos, somente com dados sinteticos."""

import duckdb
import pytest
from openpyxl import Workbook

from safe_analytics.joins import describe_table, open_join, preview_join
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"
NOME = "PESSOA_SINTETICA_X"


@pytest.fixture
def fontes(tmp_path):
    pasta = tmp_path / "vendas"
    pasta.mkdir()
    (pasta / "jan.csv").write_text("Atualizado em 2026\nid_venda;cpf;cod_produto;valor\n1;529.982.247-25;P1;1.000,50\n2;529.982.247-25;P2;10,00\n", encoding="utf-8")
    (pasta / "fev.csv").write_text("Atualizado em 2026\nid_venda;cpf;cod_produto;valor\n3;11144477735;P1;20,00\n4;00000000191;P9;30,00\n", encoding="utf-8")
    clientes = tmp_path / "clientes.csv"
    clientes.write_text(f"CPF,nome,regiao\n52998224725,{NOME}A,Sul\n111.444.777-35,{NOME}B,Norte\n", encoding="utf-8")
    livro = Workbook()
    aba = livro.active
    aba.append(["Código", "categoria"])
    aba.append([" p1 ", "Limpeza"])
    aba.append(["P2", "Bebidas"])
    produtos = tmp_path / "produtos.xlsx"
    livro.save(produtos)
    return pasta, clientes, produtos


def montar(fontes):
    pasta, clientes, produtos = fontes
    tabelas = [
        {"apelido": "vendas", "caminho": str(pasta), "padrao": "*.csv", "linhas_ignoradas": 1},
        {"apelido": "clientes", "caminho": str(clientes)},
        {"apelido": "produtos", "caminho": str(produtos)},
    ]
    ligacoes = [
        {"esquerda": "vendas", "direita": "clientes", "coluna_esquerda": "cpf", "coluna_direita": "CPF", "normalizacao": "digitos"},
        {"esquerda": "vendas", "direita": "produtos", "coluna_esquerda": "cod_produto", "coluna_direita": "Código"},
    ]
    return tabelas, ligacoes


def test_colunas_nao_expoem_valores(fontes):
    _pasta, clientes, _produtos = fontes
    info = describe_table({"apelido": "clientes", "caminho": str(clientes)})
    assert info == {"apelido": "clientes", "colunas": ["CPF", "nome", "regiao"], "linhas": 2}


def test_previa_mede_cobertura_sem_multiplicar(fontes):
    tabelas, ligacoes = montar(fontes)
    previa = preview_join(tabelas, ligacoes)
    assert previa["linhas_principal"] == 4 and previa["linhas_resultado"] == 4 and not previa["multiplica"]
    por_fonte = {item["direita"]: item for item in previa["ligacoes"]}
    assert por_fonte["clientes"]["com_correspondencia"] == 3 and por_fonte["clientes"]["taxa"] == 0.75
    assert por_fonte["produtos"]["com_correspondencia"] == 3
    assert NOME not in str(previa)


def test_cruzamento_liga_formatos_diferentes(fontes):
    tabelas, ligacoes = montar(fontes)
    with open_join(tabelas, ligacoes) as source:
        assert source.con.execute("SELECT count(*), count(clientes_nome), count(produtos_categoria) FROM dados").fetchone() == (4, 3, 3)
        assert source.con.execute("SELECT clientes_regiao, produtos_categoria FROM dados WHERE vendas_id_venda = '3'").fetchone() == ("Norte", "Limpeza")
        tables = {row[0] for row in source.con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        assert tables == {"dados"}


def test_ligacao_interna_mantem_so_correspondencias(fontes):
    tabelas, ligacoes = montar(fontes)
    ligacoes[0]["tipo"] = "interna"
    with open_join(tabelas, ligacoes) as source:
        assert source.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 3


def test_vazio_nunca_casa_com_vazio(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("k,x\n,1\n1,2\n", encoding="utf-8")
    b.write_text("k,y\n,9\n1,8\n", encoding="utf-8")
    tabelas = [{"apelido": "a", "caminho": str(a)}, {"apelido": "b", "caminho": str(b)}]
    previa = preview_join(tabelas, [{"esquerda": "a", "direita": "b", "coluna_esquerda": "k", "coluna_direita": "k"}])
    assert previa["ligacoes"][0]["com_correspondencia"] == 1 and previa["linhas_resultado"] == 2


def test_multiplicacao_exige_confirmacao(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("k,valor\n1,100\n2,200\n", encoding="utf-8")
    b.write_text("k,y\n1,x\n1,z\n2,w\n", encoding="utf-8")
    fonte = {"tipo": "cruzamento", "tabelas": [{"apelido": "a", "caminho": str(a)}, {"apelido": "b", "caminho": str(b)}],
             "ligacoes": [{"esquerda": "a", "direita": "b", "coluna_esquerda": "k", "coluna_direita": "k"}]}
    previa = preview_join(fonte["tabelas"], fonte["ligacoes"])
    assert previa["multiplica"] and previa["linhas_resultado"] == 3 and previa["ligacoes"][0]["chaves_repetidas_direita"] == 1
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE)
    with pytest.raises(ValueError, match="multiplica"):
        service.create("X", fonte, {})
    doc = service.create("X", {**fonte, "aceitar_multiplicacao": True}, {})
    assert doc["resultado"]["perfil"]["linhas"] == 3


def test_sem_chave_em_comum_e_bloqueado(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("k,v\n1,2\n", encoding="utf-8")
    b.write_text("k,y\n9,3\n", encoding="utf-8")
    fonte = {"tipo": "cruzamento", "tabelas": [{"apelido": "a", "caminho": str(a)}, {"apelido": "b", "caminho": str(b)}],
             "ligacoes": [{"esquerda": "a", "direita": "b", "coluna_esquerda": "k", "coluna_direita": "k"}]}
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE)
    with pytest.raises(ValueError, match="nenhuma chave"):
        service.create("X", fonte, {})


@pytest.mark.parametrize("ligacoes", [
    [],
    [{"esquerda": "b", "direita": "a", "coluna_esquerda": "k", "coluna_direita": "k"}],
    [{"esquerda": "a", "direita": "b", "coluna_esquerda": "inexistente", "coluna_direita": "k"}],
    [{"esquerda": "a", "direita": "b", "coluna_esquerda": "k", "coluna_direita": "k", "tipo": "x"}],
])
def test_ligacoes_invalidas_sao_recusadas(tmp_path, ligacoes):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("k,v\n1,2\n", encoding="utf-8")
    b.write_text("k,y\n1,3\n", encoding="utf-8")
    with pytest.raises(ValueError):
        preview_join([{"apelido": "a", "caminho": str(a)}, {"apelido": "b", "caminho": str(b)}], ligacoes)


def test_codigo_de_cliente_e_pseudonimizado_e_custo_unitario_nao_soma(tmp_path):
    from safe_analytics.analysis import is_additive
    from safe_analytics.connectors import open_source
    from safe_analytics.privacy import detect_personal
    path = tmp_path / "c.csv"
    path.write_text("vendas_codigo_cliente,nome_cliente\nC-1,Pessoa\n", encoding="utf-8")
    with open_source(path, all_text=True) as source:
        found = {item["coluna"]: item for item in detect_personal(source)}
    assert found["vendas_codigo_cliente"]["categoria"] == "Código de pessoa"
    assert found["vendas_codigo_cliente"]["sugestao"] == "pseudonimizar"
    assert found["nome_cliente"]["categoria"] == "Nome"
    assert not is_additive("produtos_custo_unitario") and is_additive("vendas_valor_total")


def test_fluxo_cruzado_protege_higieniza_e_exporta(fontes, tmp_path):
    tabelas, ligacoes = montar(fontes)
    fonte = {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": ligacoes}
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    sugestoes = {item["coluna"]: item for item in service.suggest_privacy(fonte)}
    assert sugestoes["clientes_nome"]["categoria"] == "Nome" and sugestoes["clientes_CPF"]["categoria"] == "CPF"
    decisoes = {nome: item["sugestao"] for nome, item in sugestoes.items() if item["categoria"]}
    doc = service.create("Cruzada", fonte, decisoes)
    tipos = {c["nome"]: c["tipo"] for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
    assert tipos["vendas_valor"].startswith("DECIMAL")
    assert service.refresh(doc["id"])["resultado"]["versao"] == 1
    saida = service.export_base(doc["id"], "parquet")
    conteudo = str(duckdb.sql(f"SELECT * FROM '{saida['caminho'].replace(chr(92), '/')}'").fetchall())
    assert NOME not in conteudo and "529.982.247-25" not in conteudo
    assert float(duckdb.sql(f"SELECT sum(vendas_valor) FROM '{saida['caminho'].replace(chr(92), '/')}'").fetchone()[0]) == pytest.approx(1060.5)
    assert service.audit.verify()[0]
