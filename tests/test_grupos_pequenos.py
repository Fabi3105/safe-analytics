"""Protecao de grupos pequenos nas entregas. Dados sinteticos."""

import json
import re

import duckdb
import pytest
from docx import Document

import recorte_sem_campo_variavel as recorte
from safe_analytics.service import Service
from safe_analytics.sigilo import protect_view, suppress, with_group_size
from safe_analytics.vault import Vault
from test_negocio import grava


def test_tamanho_do_grupo_so_em_consulta_agrupada():
    assert "count(*)" in with_group_size("SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC").lower()
    assert with_group_size("SELECT count(*) AS valor FROM dados") is None
    assert with_group_size("SELECT a FROM dados UNION ALL SELECT b FROM dados") is None
    con = duckdb.connect()
    con.execute("CREATE TABLE dados AS SELECT * FROM (VALUES ('a', 10), ('a', 20), ('b', 99)) t(cargo, salario)")
    sql = with_group_size("SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC")
    assert con.execute(sql).fetchall() == [("b", 99.0, 1), ("a", 15.0, 2)], "o ORDER BY por posicao continua valendo"


def test_oculta_numeros_so_dos_grupos_pequenos():
    resultado = {"erro": None, "colunas": ["cargo", "media"], "linhas": [["Analista", 3000.0], ["Diretor", 25000.0]], "tamanhos": [40, 2]}
    protegido, ocultas = suppress(resultado, 5)
    assert ocultas == 1 and protegido["linhas"] == [["Analista", 3000.0], ["Diretor", None]]
    assert resultado["linhas"][1][1] == 25000.0, "o resultado guardado nao muda"
    vista = protect_view({"resultado": {"paineis": {"p": resultado}}, "negocio": {"limites": []}}, 5)
    assert "menos de 5 registros" in vista["negocio"]["limites"][-1]


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


# O bloco de dados que o painel exportado declara, na mesma forma que `tests/test_exportacao.py` e
# `tests/pseudo_idioma.py` ja usam. E dele que sai a ESTRUTURA do artefato, e e comparando duas
# observacoes dessa estrutura que se descobre, derivado, o que nela muda a cada execucao.
DADOS_DO_PAINEL = re.compile(r'<script id="dados" type="application/json">(.*?)</script>', re.DOTALL)

# Quantas ocorrencias de campo que varia o recorte tira de cada superficie. Os dois numeros sao
# MEDIDOS, e nao previstos: eles saem da comparacao de duas observacoes da mesma operacao.
#
# Nas TABELAS do relatorio, zero: as duas observacoes sao identicas byte a byte, e a igualdade esta
# afirmada ao lado da contagem. No PAINEL exportado, os dois carimbos de tempo em ISO-8601 --
# `atualizado_em` e `exportado_em` --, cada um uma vez. E e por eles que esta conferencia precisava
# de recorte: medido por enumeracao exata do microssegundo com o formatador do produto, 20 valores em
# 1.000.000 produzem um carimbo que CONTEM `25000`, entao com dois carimbos a conferencia crua
# reprovava em 1 de cada 25.000 execucoes. Numero a mais ou a menos aqui para o caso para alguem
# olhar -- recorte que nao casa com nada passa sobre o texto inteiro, e recorte largo demais cega a
# agulha.
CAMPOS_QUE_VARIAM_NAS_TABELAS = 0
CAMPOS_QUE_VARIAM_NO_PAINEL = 2


def _analise_com_painel(servico, caminho, painel, minimo):
    """Monta a analise do zero com o mesmo painel e o mesmo minimo de celula.

    Serve para produzir a SEGUNDA OBSERVACAO dos casos abaixo. Ela tem de nascer de uma analise
    nova, e nao de uma segunda exportacao da mesma: `atualizado_em` e o instante da ANALISE, e duas
    exportacoes da mesma analise o repetiriam -- o par deixaria esse campo invisivel.
    """
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {})
    doc = servico.update_panels(doc["id"], [*doc["paineis"], painel])
    return servico.set_small_groups(doc["id"], minimo)


def _relatorio_em_docx(servico, doc_id, saida, nome):
    """O relatorio em `.docx`, devolvido como (texto dos paragrafos, texto das celulas de tabela)."""
    servico.build_report(doc_id, "docx", str(saida), nome, confirmado=True)
    arquivo = next(saida.glob(f"{nome}*.docx"))
    documento = Document(arquivo)
    texto = "\n".join(p.text for p in documento.paragraphs)
    tabelas = " ".join(c.text for t in documento.tables for r in t.rows for c in r.cells)
    return texto, tabelas


def _painel_em_html(servico, doc_id, saida, nome):
    servico.export_dashboard(doc_id, "html", str(saida), nome, confirmado=True)
    return next(saida.glob(f"{nome}*.html")).read_text(encoding="utf-8")


def _dados_e_molde(html):
    """O bloco de dados do painel, parseado, e o ARQUIVO com esse bloco trocado por uma marca.

    O molde existe para medir uma coisa so, e ela e a premissa do recorte: comparando os moldes de
    duas exportacoes se prova que todo o nao-determinismo do artefato mora DENTRO do bloco de dados.
    Sem isso, derivar os campos que variam do bloco e afirmar sobre o arquivo inteiro seria recortar
    por um pedaco e concluir sobre o todo.
    """
    achado = DADOS_DO_PAINEL.search(html)
    assert achado, (
        "o painel exportado nao traz mais o bloco `<script id=\"dados\">`: a extracao da estrutura "
        "precisa ser refeita antes de qualquer conferencia de substring sobre o arquivo"
    )
    return json.loads(achado.group(1)), html.replace(achado.group(1), recorte.MARCA)


def test_relatorio_protege_e_tela_continua_completa(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n] for n in range(60)] + [["f99", "Diretor", 25000], ["f98", "Diretor", 27000]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {})
    painel = {"id": "p_cargo", "titulo": "Salário médio por cargo", "tipo": "tabela", "sql": "SELECT cargo, round(avg(salario), 2) AS media FROM dados GROUP BY 1 ORDER BY 1"}
    doc = servico.update_panels(doc["id"], [*doc["paineis"], painel])
    doc = servico.set_small_groups(doc["id"], 5)
    tela = doc["resultado"]["paineis"]["p_cargo"]
    assert tela["linhas"] == [["Analista", 3029.5], ["Diretor", 26000.0]] and tela["tamanhos"] == [60, 2]
    saida = tmp_path / "saida"
    saida.mkdir()
    texto, tabelas = _relatorio_em_docx(servico, doc["id"], saida, "relatorio")
    # A SEGUNDA OBSERVACAO: a mesma analise montada de novo, do zero, e relatada de novo. E dela que
    # sai, derivado, o que no documento muda entre execucoes -- nenhum nome de campo e escrito aqui.
    outro = _analise_com_painel(servico, caminho, painel, 5)
    _texto_b, tabelas_b = _relatorio_em_docx(servico, outro["id"], saida, "relatorio-b")
    # E a MEDIDA: as duas observacoes das tabelas sao IGUAIS byte a byte, entao nenhum campo varia
    # nelas e a conferencia de substring abaixo nao depende de execucao nenhuma. A igualdade e a
    # prova; `acertos == 0` e a mesma coisa dita pelo recorte, e os dois juntos pegam tanto o campo
    # que aparecer quanto o par de observacoes que deixar de ser equivalente.
    # A regra que torna isto obrigatorio esta em tests/test_substring_sobre_campo_variavel.py.
    assert tabelas == tabelas_b, (
        "as tabelas do relatorio deixaram de ser identicas entre duas execucoes: entrou nelas um "
        "campo que varia, e a conferencia de substring abaixo passou a depender dele"
    )
    variaveis = recorte.valores_que_variam(tabelas, tabelas_b)
    sobraram, acertos = recorte.valores_que_sobraram(tabelas, variaveis, ("26.000", "26000"))
    assert (sobraram, acertos) == ([], CAMPOS_QUE_VARIAM_NAS_TABELAS), (
        f"o salario do grupo de 2 diretores saiu no relatorio: {sobraram}; ocorrencias de campo que "
        f"varia tiradas do recorte: {acertos}"
    )
    assert "menos de 5 registros" in texto
    with pytest.raises(ValueError):
        servico.set_small_groups(doc["id"], 4)


def test_pdf_e_painel_html_com_grupo_oculto_em_grafico(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n] for n in range(60)] + [["f99", "Diretor", 25000]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {})
    painel = {"id": "p_barra", "titulo": "Salário médio por cargo", "tipo": "barra", "sql": "SELECT cargo, round(avg(salario), 2) AS media FROM dados GROUP BY 1 ORDER BY 2 DESC"}
    doc = servico.update_panels(doc["id"], [*doc["paineis"], painel])
    servico.set_small_groups(doc["id"], 3)
    saida = tmp_path / "saida"
    saida.mkdir()
    servico.build_report(doc["id"], "pdf", str(saida), "relatorio", confirmado=True)
    html = _painel_em_html(servico, doc["id"], saida, "painel")
    # A SEGUNDA OBSERVACAO: a mesma analise montada e exportada de novo. O painel carrega
    # `atualizado_em` e `exportado_em` em ISO-8601 com microssegundo, e UM so dos dois mudaria entre
    # duas exportacoes da MESMA analise -- por isso o par e de duas analises, e nao de dois arquivos.
    outro = _analise_com_painel(servico, caminho, painel, 3)
    html_b = _painel_em_html(servico, outro["id"], saida, "painel-b")
    # Primeiro a MEDIDA de que o recorte derivado do bloco de dados COBRE o arquivo inteiro: fora
    # desse bloco os dois paineis sao iguais byte a byte, entao todo o nao-determinismo do artefato
    # mora dentro dele. Sem esta linha, recortar pelo bloco seria recortar por um pedaco e afirmar
    # sobre o todo.
    dados, molde = _dados_e_molde(html)
    dados_b, molde_b = _dados_e_molde(html_b)
    assert molde == molde_b, (
        "o painel exportado passou a mudar FORA do bloco de dados: o recorte derivado dele nao "
        "cobre mais o arquivo inteiro, e a conferencia abaixo voltaria a depender de execucao"
    )
    # Agora os campos que variam, derivados do par -- nenhum nome de campo escrito aqui -- e a
    # conferencia sobre o RECORTE do arquivo inteiro, com a contagem na asercao.
    variaveis = recorte.valores_que_variam(dados, dados_b)
    sobraram, acertos = recorte.valores_que_sobraram(html, variaveis, ("25000",))
    assert (sobraram, acertos) == ([], CAMPOS_QUE_VARIAM_NO_PAINEL), (
        f"o salario do grupo oculto saiu no painel exportado: {sobraram}; ocorrencias de campo que "
        f"varia tiradas do recorte: {acertos}"
    )
    assert "menos de 3 registros" in html


def test_aviso_antes_de_entregar(tmp_path, servico):
    linhas = [[f"f{n}", "Analista", 3000 + n, "ana@exemplo.com"] for n in range(60)] + [["f99", "Diretor", 25000, "dir@exemplo.com"]]
    caminho = grava(tmp_path / "folha.csv", ["matricula", "cargo", "salario", "contato"], linhas)
    doc = servico.create("Folha", {"tipo": "arquivo", "caminho": caminho}, {"contato": "manter"})
    painel = {"id": "p_cargo", "titulo": "Salário por cargo", "tipo": "tabela", "sql": "SELECT cargo, avg(salario) AS media FROM dados GROUP BY 1"}
    servico.update_panels(doc["id"], [*doc["paineis"], painel])
    pasta = tmp_path / "saida"
    pasta.mkdir()
    avisos = [a["texto"] for a in servico.destination_check(doc["id"], str(pasta), "relatorio", "pdf")["avisos"]]
    assert any("menos de 3 registros" in texto for texto in avisos)
    assert any("contato" in texto for texto in avisos), "coluna pessoal mantida sem mascara pelo analista"
    servico.set_small_groups(doc["id"], 3)
    avisos = [a["texto"] for a in servico.destination_check(doc["id"], str(pasta), "relatorio", "pdf")["avisos"]]
    assert not any("menos de 3 registros" in texto for texto in avisos)
