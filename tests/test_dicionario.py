"""Dicionario de dados oficial, em formatos baguncados, vira nome legivel das colunas. Dados sinteticos."""

from openpyxl import Workbook

from safe_analytics.dicionario import apply, read_dictionary
from safe_analytics.service import Service
from safe_analytics.vault import Vault
from test_nivel import _modelo, fontes  # noqa: F401  (fontes e fixture)


def _dicionario_excel(path):
    """Como os do INEP: titulo, linhas vazias, cabecalho em duas linhas, tipo entre o nome e a descricao."""
    book = Workbook()
    capa = book.active
    capa.title = "Capa"
    capa.append(["DICIONÁRIO DE VARIÁVEIS - DADOS SINTÉTICOS"])
    folha = book.create_sheet("Variaveis")
    folha.append([])
    folha.append(["N", "NOME DA VARIÁVEL", "TIPO", "DESCRIÇÃO", "CATEGORIAS"])
    folha.append([None, None, None, None, "Código", "Descrição"])
    folha.append([1, "saldomovimentacao", "Num", "Saldo de admissões menos desligamentos", None])
    folha.append([2, "MdaPotenciaInstaladaKW", "Num", "Potência instalada em kW", None])
    folha.append([3, "NM_VOTAVEL", "Char", "Nome do candidato votado", None])
    folha.append([4, "COLUNA_QUE_NAO_EXISTE", "Char", "Nao deve aparecer", None])
    book.save(path)
    return str(path)


def test_le_dicionario_baguncado_sem_layout_fixo(tmp_path):
    caminho = _dicionario_excel(tmp_path / "dicionario.xlsx")
    lido = read_dictionary(caminho, ["saldomovimentacao", "mda_potencia_instalada_kw", "nm_votavel", "outra"])
    assert lido == {"saldomovimentacao": "Saldo de admissões menos desligamentos", "mda_potencia_instalada_kw": "Potência instalada em kW",
                    "nm_votavel": "Nome do candidato votado"}
    csv = tmp_path / "dic.csv"
    csv.write_text("variavel;descricao\nsaldomovimentacao;Saldo de admissões menos desligamentos\n", encoding="latin-1")
    assert read_dictionary(csv, ["saldomovimentacao"]) == {"saldomovimentacao": "Saldo de admissões menos desligamentos"}


def test_rotulo_mantem_calculo_e_fonte():
    rotulos = {"emprego_saldomovimentacao_media": "Média de saldomovimentacao (emprego)",
               "energia_mda_potencia_instalada_kw_por_mil": "Mda potencia instalada kw por mil de qt_votos (energia)",
               "saldomovimentacao": "Saldomovimentacao"}
    saida = apply(rotulos, {"saldomovimentacao": "Saldo de empregos", "mda_potencia_instalada_kw": "Potência instalada"}, ["emprego", "energia"])
    assert saida["emprego_saldomovimentacao_media"] == "Média de saldo de empregos (emprego)"
    assert saida["energia_mda_potencia_instalada_kw_por_mil"] == "Potência instalada por mil de qt_votos (energia)"
    assert saida["saldomovimentacao"] == "Saldo de empregos"


def test_dicionario_na_analise_cruzada(tmp_path, fontes):  # noqa: F811
    servico = Service(tmp_path / "workspace")
    servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    try:
        tabelas, nivel = _modelo(fontes)
        doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
        resposta = servico.apply_dictionary(doc["id"], _dicionario_excel(tmp_path / "d.xlsx"))
        assert resposta["descricoes"] == 2  # NM_VOTAVEL foi aberto em categorias e nao e coluna da analise
        rotulos = resposta["analise"]["rotulos"]
        assert rotulos["emprego_saldomovimentacao"] == "Saldo de admissões menos desligamentos (emprego)"
        assert rotulos["energia_mda_potencia_instalada_kw_media"] == "Média de potência instalada em kW (energia)"
        # O nome escolhido pelo analista continua valendo por ultimo.
        servico.update_labels(doc["id"], {"emprego_saldomovimentacao": "Saldo"})
        assert servico.get(doc["id"])["rotulos"]["emprego_saldomovimentacao"] == "Saldo"
        assert servico.clear_dictionary(doc["id"])["rotulos"]["energia_mda_potencia_instalada_kw_media"] != "Média de potência instalada em kW (energia)"
    finally:
        servico.shutdown()
