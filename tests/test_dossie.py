"""Dossie de auditoria, com padroes sinteticos de resposta conhecida."""

import json
import random
from datetime import date

import numpy as np
import pytest
from scipy import stats

from safe_analytics.connectors import open_source
from safe_analytics.evidence import _canonical, _classify, evaluate_findings, fitness
from safe_analytics.profiler import profile_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"
NOME = "PESSOA_SINTETICA_Z"


def base(path, efeito=True, linhas=3000):
    rng = random.Random(11)
    saida = ["id;nome_cliente;canal;receita;custo;dia"]
    for i in range(1, linhas + 1):
        canal = "Web" if i % 2 else "Loja"
        centro = (300 if canal == "Web" else 100) if efeito else 200
        receita = rng.gauss(centro, 20)
        mes = (i % 24)
        saida.append(f"{i};{NOME}{i};{canal};{receita:.2f};{receita * 0.6 + rng.gauss(0, 3):.2f};{date(2023 + mes // 12, mes % 12 + 1, rng.randint(1, 28))}")
    path.write_text("\n".join(saida), encoding="utf-8")
    return path


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    return service, base(tmp_path / "base.csv")


def criar(service, fonte):
    return service.create("Auditada", {"tipo": "arquivo", "caminho": str(fonte)}, {"nome_cliente": "mascarar"})


def test_dossie_completo_e_sem_dado_pessoal(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    service.choose_focus(doc["id"], [doc["focos"][0]["id"]])
    dossie = service.generate_dossier(doc["id"])
    assert dossie["parecer"]["codigo"] in {"apta", "apta_com_ressalvas"} and dossie["parecer"]["trilha_integra"]
    assert dossie["reprodutibilidade"]["contagem_codigo"]["reproduzido"] == dossie["reprodutibilidade"]["total"]
    grupos = next(f for f in dossie["resultados"] if f["tipo"] == "diferenca" and "canal" in f["colunas"] and "receita" in f["colunas"])
    assert grupos["sustentacao"] == "Significativo" and grupos["codigo"] == "alta" and grupos["efeito"]["banda"] == "Grande"
    assert grupos["intervalo"]["inferior"] > 150 and grupos["intervalo"]["superior"] < 250
    assert grupos["p_ajustado"] is not None and grupos["metodo"].startswith("Kruskal")
    assert {d["coluna"] for d in dossie["descritivas"]} >= {"receita", "custo"}
    assert NOME not in json.dumps(dossie, ensure_ascii=False)
    assert any(e["evento"] == "Análise executada" for e in dossie["trilha"]["eventos"])
    assert service.get_dossier(doc["id"])["sha256"] == dossie["sha256"] and service.audit.verify()[0]


def test_estatistica_confere_com_calculo_independente(tmp_path):
    fonte = base(tmp_path / "b.csv")
    with open_source(fonte) as source:
        perfil = profile_source(source)
        web = np.array([r[0] for r in source.con.execute("SELECT receita FROM dados WHERE canal='Web'").fetchall()])
        loja = np.array([r[0] for r in source.con.execute("SELECT receita FROM dados WHERE canal='Loja'").fetchall()])
        item = {"id": "x", "tipo": "diferenca", "tipo_nome": "D", "titulo": "t", "por_que": "p", "colunas": ["canal", "receita"]}
        achado = evaluate_findings(source, perfil, [item], ["x"])[0]
    h, p = stats.kruskal(web, loja)
    assert achado["estatistica"]["valor"] == pytest.approx(h) and achado["p"] == pytest.approx(p)
    assert achado["efeito"]["valor"] == pytest.approx(h / (len(web) + len(loja) - 1))


def test_sem_efeito_real_nao_e_sustentado(tmp_path):
    fonte = base(tmp_path / "c.csv", efeito=False)
    with open_source(fonte) as source:
        perfil = profile_source(source)
        item = {"id": "x", "tipo": "diferenca", "tipo_nome": "D", "titulo": "t", "por_que": "p", "colunas": ["canal", "receita"]}
        achado = evaluate_findings(source, perfil, [item], ["x"])[0]
    assert achado["codigo"] == "nao_sustentada" and achado["sustentacao"] == "Não significativo"


def test_efeito_minusculo_em_base_grande_nao_vira_alta():
    entrada = {"tipo": "diferenca", "p_ajustado": 1e-20, "efeito": {"banda": "Desprezível"}}
    assert _classify(entrada)["codigo"] == "baixa"


def test_multiplas_comparacoes_sao_corrigidas(tmp_path):
    fonte = base(tmp_path / "d.csv")
    with open_source(fonte) as source:
        perfil = profile_source(source)
        itens = [{"id": f"i{n}", "tipo": "diferenca", "tipo_nome": "D", "titulo": "t", "por_que": "p", "colunas": ["canal", m]} for n, m in enumerate(("receita", "custo", "id"))]
        achados = evaluate_findings(source, perfil, itens, [])
    assert all(a["p_ajustado"] >= a["p"] for a in achados)


def test_repetir_dossie_gera_os_mesmos_numeros(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    a, b = service.generate_dossier(doc["id"]), service.generate_dossier(doc["id"])
    assert [(x["id"], x["p"], x["efeito"]["valor"], x["intervalo"]) for x in a["resultados"]] == [(x["id"], x["p"], x["efeito"]["valor"], x["intervalo"]) for x in b["resultados"]]


def test_detecta_fonte_alterada(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    with fonte.open("a", encoding="utf-8") as handle:
        handle.write(f"\n99999;{NOME}X;Web;9000.00;1.00;2024-06-10")
    dossie = service.generate_dossier(doc["id"])
    assert not dossie["reprodutibilidade"]["fonte_inalterada"] and dossie["reprodutibilidade"]["contagem_codigo"]["fonte_alterada"] > 0
    assert dossie["parecer"]["codigo"] == "apta_com_ressalvas"


def test_resultado_adulterado_e_nao_apto(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    salvo = service.vault.read_json(f"analises/{doc['id']}")
    salvo["resultado"]["paineis"]["p_total"]["linhas"] = [[1]]
    service.vault.write_json(f"analises/{doc['id']}", salvo)
    dossie = service.generate_dossier(doc["id"])
    assert dossie["reprodutibilidade"]["contagem_codigo"]["divergente"] == 1 and dossie["parecer"]["codigo"] == "nao_apta"
    # O dossie diz qual painel, a causa provavel e como corrigir, sem repetir o motivo.
    linha = next(p for p in dossie["reprodutibilidade"]["paineis"] if p["codigo"] == "divergente")
    assert linha["diagnostico"]["codigo"] == "desatualizado" and linha["diagnostico"]["linhas_diferentes"] == 1
    assert any(linha["titulo"] in motivo and "Atualizar a análise" in motivo for motivo in dossie["parecer"]["motivos"])
    assert len(dossie["parecer"]["motivos"]) == len(set(dossie["parecer"]["motivos"]))
    ponto = next(p for p in dossie["pontos"] if p["ponto"].startswith("Os resultados são reproduzíveis"))
    assert linha["titulo"] in ponto["evidencia"] and "Atualizar a análise" in ponto["recomendacao"]
    # A correcao indicada resolve: atualizar recalcula o resultado guardado.
    service.refresh(doc["id"])
    assert service.generate_dossier(doc["id"])["reprodutibilidade"]["contagem_codigo"]["divergente"] == 0


def test_painel_cortado_no_limite_e_explicado(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    service.update_panels(doc["id"], [*doc["paineis"], {"id": "p_linhas", "titulo": "Todas as linhas", "tipo": "tabela", "sql": "SELECT id, canal FROM dados"}])
    salvo = service.vault.read_json(f"analises/{doc['id']}")
    salvo["resultado"]["paineis"]["p_linhas"]["linhas"] = salvo["resultado"]["paineis"]["p_linhas"]["linhas"][:-1]
    salvo["resultado"]["paineis"]["p_linhas"]["truncado"] = True
    service.vault.write_json(f"analises/{doc['id']}", salvo)
    linha = next(p for p in service.generate_dossier(doc["id"])["reprodutibilidade"]["paineis"] if p["id"] == "p_linhas")
    assert linha["codigo"] == "divergente" and linha["diagnostico"]["codigo"] == "corte" and "GROUP BY" in linha["diagnostico"]["correcao"]


def test_trilha_alterada_e_nao_apta(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    caminho = service.audit.path
    caminho.write_text(caminho.read_text(encoding="utf-8").replace('"linhas": 3000', '"linhas": 1'), encoding="utf-8")
    assert service.generate_dossier(doc["id"])["parecer"]["codigo"] == "nao_apta"


def test_conciliacao_fecha_com_fonte(tmp_path):
    fonte = tmp_path / "br.csv"
    fonte.write_text("id;regiao;valor\n1;Sul;1.000,50\n2;Norte;N/A\n3;Sul;10,25\n4;Norte;2.000,00\n", encoding="utf-8")
    service = Service(tmp_path / "ws" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("C", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    conciliacao = service.generate_dossier(doc["id"])["conciliacao"]
    valor = next(c for c in conciliacao["colunas"] if c["coluna"] == "valor")
    assert valor["soma_origem"] == pytest.approx(3010.75) and valor["soma_final"] == pytest.approx(3010.75)
    assert valor["anulados"] == 1 and valor["status"] == "Conciliado" and conciliacao["linhas_diferenca"] == 0 and conciliacao["divergentes"] == 0


def test_conciliacao_acusa_perda_de_valor(tmp_path):
    from safe_analytics.audit_checks import reconcile, source_controls
    fonte = tmp_path / "x.csv"
    fonte.write_text("id;valor\n1;10\n2;20\n3;30\n", encoding="utf-8")
    log = {"duplicatas_removidas": 0, "colunas": [{"original": "valor", "final": "valor", "tipo_original": "VARCHAR", "tipo_final": "BIGINT", "anulados": 0, "observacao": "convertida para inteiro"}]}
    with open_source(fonte, all_text=True) as raw:
        controles = source_controls(raw, log)
    with open_source(fonte) as final:
        final.con.execute("CREATE TABLE t AS SELECT id, CASE WHEN id = 3 THEN 3 ELSE valor END AS valor FROM dados")
        final.con.execute("DROP VIEW dados")
        final.con.execute("ALTER TABLE t RENAME TO dados")
        resultado = reconcile(controles, final, log, {})
    assert resultado["divergentes"] == 1 and resultado["colunas"][0]["diferenca"] == pytest.approx(-27)


def test_benford_distingue_dados_naturais_de_manipulados(tmp_path):
    from safe_analytics.audit_checks import _benford
    rng = np.random.default_rng(5)
    natural = np.exp(rng.uniform(0, np.log(1e6), 8000))
    fabricado = rng.uniform(9000, 9999, 7000).tolist() + rng.uniform(10, 100000, 1000).tolist()
    fonte = tmp_path / "b.csv"
    fonte.write_text("valor;total\n" + "\n".join(f"{a:.2f};{b:.2f}" for a, b in zip(natural, fabricado)), encoding="utf-8")
    with open_source(fonte) as source:
        resultado = {b["coluna"]: b for b in _benford(source.con, profile_source(source))}
    assert resultado["valor"]["mad"] < 0.006
    assert resultado["total"]["leitura"] == "Não conformidade" or not resultado["total"]["aplicavel"]


def test_duplicata_de_negocio_e_lacuna_temporal(tmp_path):
    from safe_analytics.audit_checks import integrity
    fonte = tmp_path / "d.csv"
    linhas = ["id_venda;regiao;valor;dia"]
    for i in range(1, 61):
        mes = 1 + (i % 6)
        mes = 8 if mes == 4 else mes
        linhas.append(f"{i};{'Sul' if i % 2 else 'Norte'};{i * 3.5};2025-{mes:02d}-10")
    linhas.append("61;Norte;7.0;2025-01-10")
    linhas.append("62;Norte;7.0;2025-01-10")
    fonte.write_text("\n".join(linhas), encoding="utf-8")
    with open_source(fonte) as source:
        resultado = integrity(source, profile_source(source), [])
    assert resultado["duplicadas_negocio"]["linhas"] == 1 and "2025-04" in resultado["periodo"]["meses_ausentes"]


def test_checklist_amostra_linhagem_e_robustez(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    dossie = service.generate_dossier(doc["id"])
    assert len(dossie["checklist"]) >= 18 and all(c["evidencia"] for c in dossie["checklist"])
    assert dossie["linhagem"][0]["arquivos"][0]["arquivo"] == fonte.name and str(fonte.parent) not in json.dumps(dossie["linhagem"])
    assert dossie["amostra"]["disponivel"] and len(dossie["amostra"]["itens"]) == 25
    assert len({i["registro"] for i in dossie["amostra"]["itens"]}) == 25
    assert any(r["estavel"] for r in dossie["robustez"])
    assert dossie["amostra"]["itens"] == service.generate_dossier(doc["id"])["amostra"]["itens"]


def test_painel_manual_aparece_para_o_auditor(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    paineis = doc["paineis"] + [{"titulo": "Minha consulta", "tipo": "tabela", "sql": "SELECT canal, count(*) n FROM dados GROUP BY 1"}]
    service.update_panels(doc["id"], paineis)
    dossie = service.generate_dossier(doc["id"])
    assert [m["titulo"] for m in dossie["alteracoes_manuais"]] == ["Minha consulta"]


def test_revisao_vale_para_o_dossie_lido(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    with pytest.raises(ValueError, match="Gere"):
        service.save_review(doc["id"], "Auditor", "aprovado")
    service.generate_dossier(doc["id"])
    with pytest.raises(ValueError, match="Justifique"):
        service.save_review(doc["id"], "Auditor", "reprovado", "")
    revisado = service.save_review(doc["id"], "Auditor Senior", "aprovado_com_ressalvas", "COMENTARIO_RESERVADO")
    assert revisado["revisao"]["decisao_codigo"] == "aprovado_com_ressalvas"
    assert "COMENTARIO_RESERVADO" not in service.audit.path.read_text(encoding="utf-8")
    novo = service.generate_dossier(doc["id"])
    assert service.get_dossier(doc["id"])["revisao"] is None and service.get_dossier(doc["id"])["revisao_anterior"]["revisor"] == "Auditor Senior"
    assert novo["sha256"]


def cruzada(tmp_path):
    rng = random.Random(3)
    vendas = ["id_venda;cod_produto;quantidade;valor"]
    for i in range(1, 2001):
        vendas.append(f"{i};P{rng.randint(1, 8)};{rng.randint(1, 9)};{rng.uniform(10, 900):.2f}")
    a = tmp_path / "vendas.csv"
    a.write_text("\n".join(vendas), encoding="utf-8")
    b = tmp_path / "produtos.csv"
    b.write_text("cod_produto;categoria;custo\n" + "\n".join(f"P{i};{'A' if i <= 4 else 'B'};{10 + i}" for i in range(1, 9)), encoding="utf-8")
    return {"tipo": "cruzamento", "tabelas": [{"apelido": "vendas", "caminho": str(a)}, {"apelido": "produtos", "caminho": str(b)}],
            "ligacoes": [{"esquerda": "vendas", "direita": "produtos", "coluna_esquerda": "cod_produto", "coluna_direita": "cod_produto"}]}


def test_atributo_cruzado_nao_gera_pseudorreplicacao(tmp_path):
    from safe_analytics.joins import open_join
    fonte = cruzada(tmp_path)
    with open_join(fonte["tabelas"], fonte["ligacoes"]) as source:
        source.con.execute("ALTER TABLE dados ALTER COLUMN produtos_custo TYPE DOUBLE")
        perfil = profile_source(source)
        item = {"id": "x", "tipo": "diferenca", "tipo_nome": "D", "titulo": "t", "por_que": "p", "colunas": ["produtos_categoria", "produtos_custo"]}
        ingenuo = evaluate_findings(source, perfil, [item], ["x"])[0]
        correto = evaluate_findings(source, perfil, [item], ["x"], ("produtos",))[0]
    assert ingenuo["n"] == 2000 and correto["n"] == 8
    assert correto["p"] > ingenuo["p"] and any("valores distintos" in r for r in correto["ressalvas"])


def test_materialidade_nao_usa_identificador(tmp_path):
    service = Service(tmp_path / "w" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    doc = service.create("X", cruzada(tmp_path), {})
    conciliacao = service.generate_dossier(doc["id"])["conciliacao"]
    assert conciliacao["base_materialidade"] == "vendas_valor"
    assert next(c for c in conciliacao["colunas"] if c["coluna"] == "vendas_id_venda")["soma_origem"] is None


def test_benford_nao_se_aplica_a_faixa_curta(tmp_path):
    from safe_analytics.audit_checks import _benford
    fonte = tmp_path / "q.csv"
    fonte.write_text("quantidade\n" + "\n".join(str(i % 12 + 1) for i in range(3000)), encoding="utf-8")
    with open_source(fonte) as source:
        assert not _benford(source.con, profile_source(source))[0]["aplicavel"]


def test_textos_nao_trocam_ponto_final_por_virgula(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    for achado in service.generate_dossier(doc["id"])["resultados"]:
        assert achado["leitura"].endswith(".") and not achado["leitura"].endswith(",")


def test_canonico_ignora_ordem_e_ruido():
    assert _canonical([["a", 0.1 + 0.2], ["b", 1]]) == _canonical([["b", 1], ["a", 0.3]])
    assert _canonical([["a", 1.0]]) != _canonical([["a", 1.01]])


def test_aptidao_penaliza_vazios():
    perfil = {"linhas": 100, "linhas_duplicadas": 0, "detalhe_colunas": [
        {"classe": "metrica", "nome": "a", "taxa_nulos": 0.8, "problemas": [{"severidade": "alerta"}]},
        {"classe": "metrica", "nome": "b", "taxa_nulos": 0.0, "problemas": []}]}
    resultado = fitness(perfil, {"valores_anulados": 0}, [])
    assert resultado["nota"] < 90 and {d["nome"] for d in resultado["dimensoes"]} >= {"Completude", "Consistência", "Unicidade", "Validade"}


@pytest.mark.parametrize("formato,assinatura", [("pdf", b"%PDF"), ("docx", b"PK\x03\x04")])
def test_exporta_dossie(servico, tmp_path, formato, assinatura):
    service, fonte = servico
    doc = criar(service, fonte)
    with pytest.raises(ValueError, match="Gere o dossiê"):
        service.export_dossier(doc["id"], formato)
    service.generate_dossier(doc["id"])
    destino = tmp_path / "auditor"
    destino.mkdir()
    saida = service.export_dossier(doc["id"], formato, str(destino), "dossie")
    conteudo = (destino / f"dossie.{formato}").read_bytes()
    assert conteudo[:4] == assinatura and saida["sha256"] and NOME.encode() not in conteudo
