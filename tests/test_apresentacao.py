"""Preparo da apresentacao: repeticoes, nomes de valores, ordem, secoes e comentarios, com dados sinteticos."""

import pytest
from docx import Document

from safe_analytics.repeticoes import find_repeats, group_sections
from safe_analytics.valores import apply_result, apply_text, for_panel, suggestion
from test_jornada import analise, servico  # noqa: F401  (fixtures)


def test_repeticoes_por_consulta_resultado_e_escala():
    paineis = [
        {"id": "a", "titulo": "Vendas por loja", "tipo": "barra", "sql": "SELECT loja, sum(v) FROM dados GROUP BY 1"},
        {"id": "b", "titulo": "Outra", "tipo": "barra", "sql": "SELECT  loja, sum(v)\nFROM dados GROUP BY 1"},
        {"id": "c", "titulo": "Participação por loja", "tipo": "barra", "sql": "SELECT loja, pct FROM x"},
        {"id": "d", "titulo": "Nota por loja", "tipo": "barra", "sql": "SELECT loja, nota FROM x"},
        {"id": "n_pareto", "titulo": "Pareto", "tipo": "linha", "sql": "p"},
        {"id": "n_abc", "titulo": "ABC", "tipo": "coluna", "sql": "q"},
    ]
    resultados = {
        "a": {"linhas": [["L1", 500.0], ["L2", 300.0], ["L3", 200.0]], "sha256": "1"},
        "b": {"linhas": [["L1", 500.0], ["L2", 300.0], ["L3", 200.0]], "sha256": "1"},
        "c": {"linhas": [["L3", 20.0], ["L1", 50.0], ["L2", 30.0]], "sha256": "2"},
        "d": {"linhas": [["L1", 4.1], ["L2", 3.9], ["L3", 4.5]], "sha256": "3"},
        "n_pareto": {"linhas": [[1, 20]], "sha256": "4"}, "n_abc": {"linhas": [["A", 80]], "sha256": "5"},
    }
    for item in resultados.values():
        item["colunas"] = ["categoria", "valor"]
    achados = find_repeats(paineis, resultados)
    assert achados["b"]["repete"] == "a" and "consulta" in achados["b"]["motivo"]
    assert achados["c"]["repete"] == "a" and "escala" in achados["c"]["motivo"], "percentual e soma em outra ordem"
    assert "d" not in achados and "a" not in achados, "o primeiro fica; nota nao e proporcional a venda"
    assert achados["n_pareto"]["repete"] == "n_abc"


def test_secoes_agrupam_na_ordem_da_primeira_aparicao():
    paineis = [{"id": "k", "tipo": "indicador"}, {"id": "1", "tipo": "barra", "secao": "Vendas"}, {"id": "2", "tipo": "barra", "secao": "Entrega"},
               {"id": "3", "tipo": "barra", "secao": "Vendas"}, {"id": "4", "tipo": "barra"}]
    assert [p["id"] for p in group_sections(paineis)] == ["k", "1", "3", "2", "4"]
    assert group_sections(paineis[:1] + [{"id": "x", "tipo": "barra"}]) == paineis[:1] + [{"id": "x", "tipo": "barra"}]


def test_sugestao_e_troca_de_valores_em_frases():
    assert suggestion("cama_mesa_banho") == "Cama mesa banho" and suggestion("SP") == "SP"
    nomes = {"beleza_saude": "Beleza e saúde", "SP": "São Paulo"}
    assert apply_text("Lideram beleza_saude e SP; SPX fica.", nomes) == "Lideram Beleza e saúde e São Paulo; SPX fica."


def test_nomes_de_valores_valem_no_painel_e_no_relatorio(analise, servico):  # noqa: F811
    doc, _caminho = analise
    valores = servico.list_values(doc["id"], "regiao")["valores"]
    assert {v["valor"] for v in valores} == {"Sul", "Norte"} and all(v["registros"] > 0 for v in valores)
    versao = doc["resultado"]["versao"]
    doc = servico.update_value_labels(doc["id"], "regiao", {"Sul": "Região Sul", "Norte": ""})
    assert doc["rotulos_valores"] == {"regiao": {"Sul": "Região Sul"}} and doc["resultado"]["versao"] == versao
    celulas = [c for r in doc["resultado"]["paineis"].values() for linha in r.get("linhas") or [] for c in linha]
    assert "Região Sul" in celulas and "Sul" not in celulas
    guardado = servico._load(doc["id"])["resultado"]["paineis"]
    assert "Sul" in [c for r in guardado.values() for linha in r.get("linhas") or [] for c in linha], "o resultado guardado nao muda"
    with pytest.raises(ValueError):
        servico.update_value_labels(doc["id"], "customer_unique_id", {"x": "y"})
    with pytest.raises(ValueError):
        servico.list_values(doc["id"], "price")


def test_ordem_secao_e_comentario(analise, servico):  # noqa: F811
    doc, _caminho = analise
    graficos = [p for p in doc["paineis"] if p["tipo"] != "indicador"]
    versao = doc["resultado"]["versao"]
    ids = [p["id"] for p in doc["paineis"]]
    trocado = ids.copy()
    i, j = ids.index(graficos[0]["id"]), ids.index(graficos[1]["id"])
    trocado[i], trocado[j] = trocado[j], trocado[i]
    doc = servico.reorder_panels(doc["id"], trocado)
    assert [p["id"] for p in doc["paineis"]] == trocado and doc["resultado"]["versao"] == versao
    with pytest.raises(ValueError):
        servico.reorder_panels(doc["id"], trocado[:-1])
    alvo = graficos[-1]
    doc = servico.update_texts(doc["id"], "painel", alvo["id"], {"titulo": alvo["titulo"], "secao": "Entrega", "comentario": "Rota nova reduziu o atraso."})
    editado = next(p for p in doc["paineis"] if p["id"] == alvo["id"])
    assert editado["secao"] == "Entrega" and editado["comentario"] == "Rota nova reduziu o atraso."
    assert servico._load(doc["id"])["textos"]["painel"][alvo["id"]].keys() >= {"secao", "comentario"}
    assert "titulo" not in servico._load(doc["id"])["textos"]["painel"][alvo["id"]], "titulo igual ao automatico nao vira texto proprio"
    texto = " ".join(p.text for p in Document(servico.build_report(doc["id"], "docx")["caminho"]).paragraphs)
    assert "Entrega" in texto and "Comentário do analista: Rota nova reduziu o atraso." in texto


def test_codigo_numerico_e_trocado_so_no_painel_da_coluna():
    mapas = {"tp_ensino": {"1": "Regular", "2": "Especial"}}
    assert for_panel(mapas, 'SELECT "tp_escola", count(*) FROM dados GROUP BY 1') == {}
    nomes = for_panel(mapas, 'SELECT "tp_ensino" AS categoria, avg(nota) FROM dados GROUP BY 1')
    resultado = apply_result({"colunas": ["categoria", "media"], "linhas": [[1, 2.0], [2.0, 1.0]]}, nomes)
    assert resultado["linhas"] == [["Regular", 2.0], ["Especial", 1.0]], "numero da medida nao e trocado"
