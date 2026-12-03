"""Uso real (0.20): ficha tecnica, script reproduzivel, contador de perguntas, backup do cofre,
teste A/B, pesos amostrais, preparacao de dados e atualizacao guiada. So dados sinteticos."""

import csv
import random
import subprocess
import sys
from datetime import date, timedelta

import pytest

from safe_analytics.service import Service
from safe_analytics.vault import Vault, WrongPassword

FRASE = "frase-de-teste-123"


def gravar(caminho, cabecalho, linhas):
    with caminho.open("w", newline="", encoding="utf-8") as saida:
        escrita = csv.writer(saida)
        escrita.writerow(cabecalho)
        escrita.writerows(linhas)
    return caminho


def vendas(caminho, n=3000, semente=5, deslocamento=0.0):
    rng = random.Random(semente)
    inicio = date(2023, 1, 1)
    linhas = []
    for i in range(n):
        regiao = "NSLO"[i % 4]
        nota = min(5, max(1, round(rng.gauss(3.0 + (0.6 if regiao == "S" else 0.0) + deslocamento, 1.0))))
        linhas.append([f"p{i}", f"c{rng.randint(1, 800)}", (inicio + timedelta(days=i % 700)).isoformat(), regiao,
                       f"{rng.uniform(20, 400):.2f}", rng.randint(1, 4), nota, f"{rng.uniform(0.5, 3.0):.3f}"])
    return gravar(caminho, ["pedido", "cliente", "data_venda", "regiao", "preco", "quantidade", "nota", "desconto"], linhas)


@pytest.fixture()
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


# ---------------------------------------------------------------- ficha tecnica, script e contador


def test_resposta_traz_ficha_tecnica_e_script_reproduzivel(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    resposta = servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"})
    ficha = resposta["ficha"]
    assert ficha["registros_base"] == 3000 and 0 < ficha["registros_recorte"] <= 3000
    assert ficha["registros_fora"] == ficha["registros_base"] - ficha["registros_recorte"]
    assert ficha["metodo"] and ficha["premissas"] and ficha["limites"] and ficha["numero_pergunta"] == 1
    assert ficha["versao_dados"] == 1 and ficha["fonte_hash"] and ficha["filtro_sql"]
    script = servico.question_script(doc["id"], resposta["id"])
    assert script["nome"].endswith(".py") and "read_parquet" in script["texto"] and "alexandergovern" in script["texto"]
    compile(script["texto"], script["nome"], "exec")


def test_script_reproduz_o_numero_sobre_a_base_exportada(servico, tmp_path):
    """O script roda de verdade sobre o Parquet exportado e chega ao mesmo n do programa."""
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    resposta = servico.ask(doc["id"], {"tipo": "relacao", "medida": {"funcao": "media", "coluna": "nota"}, "x": "preco"})
    base = servico.export_base(doc["id"], "parquet", str(tmp_path), "base", confirmado=True)
    texto = servico.question_script(doc["id"], resposta["id"])["texto"].replace("COLOQUE_AQUI_O_CAMINHO_DA_BASE.parquet", base["caminho"].replace("\\", "/"))
    roteiro = tmp_path / "roteiro.py"
    roteiro.write_text(texto, encoding="utf-8")
    saida = subprocess.run([sys.executable, str(roteiro)], capture_output=True, text=True, timeout=120)
    assert saida.returncode == 0, saida.stderr[-500:]
    assert f"Registros no recorte: {resposta['ficha']['registros_recorte']}" in saida.stdout
    assert "Spearman" in saida.stdout


def test_muitas_perguntas_na_mesma_base_geram_aviso(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    spec = {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"}
    for _ in range(9):
        resposta = servico.ask(doc["id"], spec)
    assert not any("ª pergunta" in linha for linha in resposta["cuidados"])
    resposta = servico.ask(doc["id"], spec)
    assert resposta["ficha"]["numero_pergunta"] == 10
    assert any("10ª pergunta" in linha and "acaso" in linha for linha in resposta["cuidados"])
    assert servico.build_report(doc["id"], "pdf")["sha256"] and servico.build_report(doc["id"], "docx")["sha256"]


# ---------------------------------------------------------------- backup e migracao do cofre


def test_backup_restaura_em_programa_novo_e_confere_tudo(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    assert servico.backup_status()["lembrar"]
    guarda = tmp_path / "pendrive_reserva"
    guarda.mkdir()
    feito = servico.create_backup(str(guarda))
    assert feito["analises"] == 1 and feito["caminho"].endswith(".sabk")
    assert not servico.backup_status()["lembrar"] and servico.backup_status()["dias"] == 0
    assert [item["caminho"] for item in Service.list_backups(str(guarda))] == [feito["caminho"]]
    # Programa novo, sem cofre: restaura com a senha e encontra a mesma analise.
    novo = Service(tmp_path / "programa_novo" / "workspace")
    with pytest.raises(WrongPassword):
        novo.restore_backup(feito["caminho"], "senha-errada-123")
    assert not novo.has_vault()
    info = novo.restore_backup(feito["caminho"], FRASE)
    assert info["analises"] == 1 and novo.vault is not None
    assert [item["id"] for item in novo.list_analyses()] == [doc["id"]]
    # Nunca sobrescreve um cofre que ja existe.
    with pytest.raises(FileExistsError):
        novo.restore_backup(feito["caminho"], FRASE)
    novo.shutdown()
    eventos = (tmp_path / "workspace" / "auditoria.jsonl").read_text(encoding="utf-8")
    assert "backup_criado" in eventos and str(guarda) not in eventos


def test_backup_alterado_e_recusado(servico, tmp_path):
    servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    guarda = tmp_path / "reserva"
    guarda.mkdir()
    caminho = servico.create_backup(str(guarda))["caminho"]
    import zipfile
    alterado = guarda / "alterado.sabk"
    with zipfile.ZipFile(caminho) as origem, zipfile.ZipFile(alterado, "w") as destino:
        for nome in origem.namelist():
            corpo = origem.read(nome)
            if nome.startswith("cifrado/analises/"):
                corpo = corpo[:-1] + bytes([corpo[-1] ^ 1])
            destino.writestr(nome, corpo)
    novo = Service(tmp_path / "outro" / "workspace")
    with pytest.raises(ValueError, match="corrompido"):
        novo.restore_backup(str(alterado), FRASE)
    assert not novo.has_vault() and not list((tmp_path / "outro").glob(".restaurando_*"))


def test_versao_nova_traz_o_cofre_da_anterior_sem_mexer_no_original(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    servico.shutdown()
    antigo = tmp_path / "workspace"
    antes = sorted(p.relative_to(antigo).as_posix() for p in antigo.rglob("*") if p.is_file())
    novo = Service(tmp_path / "SafeAnalytics-nova" / "workspace")
    with pytest.raises(ValueError):
        novo.import_previous(str(tmp_path / "vazia_inexistente"), FRASE)
    with pytest.raises(WrongPassword):
        novo.import_previous(str(tmp_path), "senha-errada-123")
    info = novo.import_previous(str(tmp_path), FRASE)
    assert info["analises"] == 1 and [item["id"] for item in novo.list_analyses()] == [doc["id"]]
    assert sorted(p.relative_to(antigo).as_posix() for p in antigo.rglob("*") if p.is_file()) == antes
    novo.shutdown()


# ---------------------------------------------------------------- teste A/B e tamanho de amostra


def test_tamanho_de_amostra_confere_com_valores_publicados():
    from safe_analytics import amostra
    # Fleiss sem correcao de continuidade: 10% contra 12%, 5% e 80% -> 3.841 por grupo.
    assert amostra.n_proportions(0.10, 0.12) == 3841
    # Diferenca de meio desvio-padrao, 5% e 80%: 64 por grupo (Cohen, teste t).
    assert amostra.n_means(0.5, 1.0) == 64
    # A menor diferenca detectavel com o n calculado volta para a diferenca pedida.
    assert amostra.mde_proportion(0.10, 3841) == pytest.approx(0.02, abs=2e-4)
    calculo = amostra.calculator({"tipo": "taxa", "base": 10, "efeito": 2, "alfa": 5, "poder": 80})
    assert calculo["controle"] == 3841 and calculo["total"] == 7682
    with pytest.raises(ValueError):
        amostra.calculator({"tipo": "taxa", "base": 10, "efeito": 0})


def test_intervalo_de_newcombe_confere_com_o_artigo():
    from safe_analytics import amostra
    # Newcombe (1998), exemplo 56/70 contra 48/80: diferenca 0,20, intervalo de 0,0524 a 0,3339 (metodo 10).
    low, high = amostra.newcombe(48, 80, 56, 70)
    assert low == pytest.approx(0.0524, abs=1e-4) and high == pytest.approx(0.3339, abs=1e-4)


def experimento(caminho, n=4000, efeito=0.03, desequilibrio=False, semente=11):
    rng = random.Random(semente)
    linhas = []
    for i in range(n):
        grupo = "A" if (rng.random() < (0.6 if desequilibrio else 0.5)) else "B"
        taxa = 0.10 + (efeito if grupo == "B" else 0.0)
        linhas.append([f"u{i}", grupo, "sim" if rng.random() < taxa else "nao", f"{rng.gauss(100 + (5 if grupo == 'B' else 0), 30):.2f}"])
    return gravar(caminho, ["usuario", "variante", "converteu", "valor_compra"], linhas)


def test_teste_ab_confirma_efeito_plantado_e_avisa_divisao_errada(servico, tmp_path):
    doc = servico.create("Experimento", {"tipo": "arquivo", "caminho": str(experimento(tmp_path / "ab.csv"))}, {})
    taxa = {"funcao": "taxa", "coluna": None, "condicao": {"coluna": "converteu", "op": "=", "valor": "sim"}}
    resposta = servico.ask(doc["id"], {"tipo": "ab", "medida": taxa, "grupo": "variante", "escopo": False})
    assert resposta["evidencia"]["controle"] == "A" and resposta["evidencia"]["valor_p"] < 0.05
    assert "supera A" in resposta["resposta"] and "intervalo de 95%" in resposta["resposta"]
    assert any("detectaria com 80% de poder" in linha for linha in resposta["detalhes"])
    media = servico.ask(doc["id"], {"tipo": "ab", "medida": {"funcao": "media", "coluna": "valor_compra"}, "grupo": "variante", "escopo": False})
    assert media["evidencia"]["valor_p"] < 0.05 and "Welch" in media["evidencia"]["teste"]
    nulo = servico.create("Sem efeito", {"tipo": "arquivo", "caminho": str(experimento(tmp_path / "nulo.csv", efeito=0.0, semente=3))}, {})
    sem = servico.ask(nulo["id"], {"tipo": "ab", "medida": taxa, "grupo": "variante", "escopo": False})
    assert "Nenhuma variante tem diferença confirmada" in sem["resposta"] and any("seriam necessários" in linha for linha in sem["detalhes"])
    torto = servico.create("Divisao", {"tipo": "arquivo", "caminho": str(experimento(tmp_path / "torto.csv", desequilibrio=True))}, {})
    aviso = servico.ask(torto["id"], {"tipo": "ab", "medida": taxa, "grupo": "variante", "escopo": False})
    assert aviso["resposta"].startswith("Atenção antes de ler o resultado") and aviso["evidencia"]["divisao_p"] < 0.001


def test_texto_livre_reconhece_teste_ab(servico, tmp_path):
    doc = servico.create("Experimento", {"tipo": "arquivo", "caminho": str(experimento(tmp_path / "ab.csv"))}, {})
    entendido = servico.interpret_question(doc["id"], "teste A/B do valor de compra por variante")
    assert entendido["spec"]["tipo"] == "ab" and entendido["spec"]["medida"]["funcao"] in {"media", "taxa"}


# ---------------------------------------------------------------- pesos amostrais


def pesquisa(caminho, semente=21):
    """Sul sobre-representado de proposito: 50% da amostra, 20% da populacao. O peso corrige."""
    rng = random.Random(semente)
    linhas = []
    for i in range(4000):
        sul = i % 2 == 0
        renda = rng.gauss(4000 if sul else 2500, 600)
        peso = 0.4 if sul else 1.6  # 0,5 x 0,4 = 0,2 da populacao; 0,5 x 1,6 = 0,8
        linhas.append([f"d{i}", "Sul" if sul else "Outras", ["urbano", "rural"][i % 3 == 0], f"{renda:.2f}", rng.randint(18, 80), peso])
    return gravar(caminho, ["domicilio", "regiao", "zona", "renda", "idade", "peso_amostral"], linhas)


def test_estimativa_ponderada_confere_com_calculo_independente():
    import numpy as np
    from safe_analytics import pesos
    rng = np.random.default_rng(4)
    y, w = rng.normal(10, 3, 500), rng.uniform(0.5, 3, 500)
    sums = (len(y), w.sum(), (w * y).sum(), (w * w).sum(), (w * w * y).sum(), (w * w * y * y).sum())
    item = pesos.estimate(sums)
    media = (w * y).sum() / w.sum()
    # Linearizacao do estimador de razao (com reposicao): n/(n-1) * soma(w²(y - media)²) / (soma w)²
    variancia = len(y) / (len(y) - 1) * (w * w * (y - media) ** 2).sum() / w.sum() ** 2
    assert item["media"] == pytest.approx(media) and item["var_media"] == pytest.approx(variancia)
    assert item["n_efetivo"] == pytest.approx(w.sum() ** 2 / (w * w).sum())
    # Pesos iguais: volta a media simples e a variancia s²/n de sempre.
    um = pesos.estimate((len(y), len(y), y.sum(), len(y), y.sum(), (y * y).sum()))
    assert um["media"] == pytest.approx(y.mean()) and um["var_media"] == pytest.approx(y.var(ddof=1) / len(y))


def test_pesos_amostrais_corrigem_a_media_e_entram_nos_testes(servico, tmp_path):
    doc = servico.create("PNAD sintetica", {"tipo": "arquivo", "caminho": str(pesquisa(tmp_path / "pnad.csv"))}, {})
    assert doc["negocio"]["papeis"].get("peso") == "peso_amostral"
    sem_peso = servico.update_roles(doc["id"], {**doc["negocio"]["papeis"], "peso": None})
    assert "peso" not in sem_peso["negocio"]["papeis"]
    contagem = {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "renda"}, "grupo": "zona", "escopo": False}
    simples = servico.ask(doc["id"], contagem)
    assert "pesos" not in simples["evidencia"]["teste"]
    servico.update_roles(doc["id"], {**doc["negocio"]["papeis"], "peso": "peso_amostral"})
    ponderada = servico.ask(doc["id"], contagem)
    assert "pesos amostrais" in ponderada["evidencia"]["teste"] and ponderada["ficha"]["peso"] == "peso_amostral"
    assert any("linearização" in linha for linha in ponderada["cuidados"])
    assert any("Tamanho efetivo" in linha for linha in ponderada["detalhes"])
    # Media da populacao: 0,2 x 4000 + 0,8 x 2500 = 2800. Sem peso, a amostra da 3250: o grafico tambem muda.
    assert ponderada["resultado"]["sha256"] != simples["resultado"]["sha256"]
    modelo = servico.ask(doc["id"], {"tipo": "modelo", "medida": {"funcao": "media", "coluna": "renda"}, "escopo": False})
    assert "ponderada" in modelo["evidencia"]["teste"]
    fora = servico.ask(doc["id"], {"tipo": "relacao", "medida": {"funcao": "media", "coluna": "renda"}, "x": "idade", "escopo": False})
    assert any("não usa os pesos" in linha for linha in fora["cuidados"])


def test_media_ponderada_estima_a_populacao(tmp_path):
    from safe_analytics.cleaning import clean_source
    from safe_analytics.connectors import open_source
    from safe_analytics.negocio import detect_roles
    from safe_analytics.perguntas import answer_question
    from safe_analytics.profiler import profile_source
    with open_source(pesquisa(tmp_path / "pnad.csv"), all_text=True) as fonte:
        clean_source(fonte)
        perfil = profile_source(fonte)
        papeis = detect_roles(perfil)
        spec = {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "regiao", "escopo": False}
        resposta = answer_question(fonte, perfil, spec, papeis, {})
        # Com pesos, a contagem vira populacao estimada: Sul 2000 x 0,4 = 800; Outras 2000 x 1,6 = 3200.
        assert "população estimada" in resposta["resposta"] and "(3.200)" in resposta["resposta"] and "(800)" in resposta["resposta"]
        media = answer_question(fonte, perfil, {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "renda"}, "grupo": "zona", "escopo": False}, papeis, {})
        valores = [linha[1] for linha in media["resultado"]["linhas"]]
        assert all(2600 < valor < 3000 for valor in valores)  # sem peso, ficariam perto de 3250
        media = fonte.con.execute("SELECT sum(renda * peso_amostral) / sum(peso_amostral) FROM dados").fetchone()[0]
        assert 2700 < media < 2900


# ---------------------------------------------------------------- preparacao de dados


def test_formula_segura_aceita_contas_e_recusa_o_resto():
    from safe_analytics.preparo import FormulaError, formula_sql
    colunas = ["receita", "custo", "data_pedido", "data_entrega", "Nome Cliente"]
    sql, usadas = formula_sql("(receita - custo) / receita * 100", colunas)
    assert usadas == {"receita", "custo"} and "nullif" in sql
    assert formula_sql("dias_entre(data_pedido, data_entrega)", colunas)[1] == {"data_pedido", "data_entrega"}
    assert formula_sql("se(receita > 100, 'alto', 'baixo')", colunas)[0].startswith("(CASE WHEN")
    assert formula_sql("maiusculas([Nome Cliente])", colunas)[1] == {"Nome Cliente"}
    for ruim in ["receita; DROP TABLE dados", "lucro * 2", "read_csv('x')", "receita -- comentario", "10 + 2", "receita + 'a'' OR 1=1"]:
        with pytest.raises(FormulaError):
            formula_sql(ruim, colunas)


def pedidos_sujos(caminho):
    linhas = []
    for i in range(400):
        linhas.append([f"p{i % 300}", f"2024-{1 + i % 12:02d}-{1 + i % 27:02d}", f"{1000 + i},{i % 100:02d}", f"{500 + i}", f"{3 + i % 20:02d}/{1 + i % 12:02d}/2024", "S" if i % 2 else "N"])
    return gravar(caminho, ["pedido", "atualizado_em", "receita_texto", "custo", "entrega_br", "regiao"], linhas)


def test_preparacao_corrige_tipos_remove_duplicatas_e_calcula(servico, tmp_path):
    doc = servico.create("Pedidos", {"tipo": "arquivo", "caminho": str(pedidos_sujos(tmp_path / "p.csv"))}, {}, {"converter_tipos": False})
    assert doc["resultado"]["perfil"]["linhas"] == 400
    preparo = {
        "tipos": {"receita_texto": {"tipo": "numero"}, "custo": {"tipo": "numero"}, "entrega_br": {"tipo": "data", "formato": "dd/mm/aaaa"}, "atualizado_em": {"tipo": "data"}},
        "duplicatas": {"chaves": ["pedido"], "manter": "ultimo", "ordem": "atualizado_em"},
        "calculadas": [{"nome": "Margem", "formula": "receita_texto - custo"}, {"nome": "margem_pct", "formula": "margem / receita_texto * 100"},
                       {"nome": "dias_ate_entrega", "formula": "dias_entre(atualizado_em, entrega_br)"}],
    }
    novo = servico.update_preparation(doc["id"], preparo, "Receita veio como texto no padrão brasileiro")
    registro = novo["higienizacao_registro"]["preparo"]
    assert {item["coluna"]: item["falhas"] for item in registro["tipos"]} == {"receita_texto": 0, "custo": 0, "entrega_br": 0, "atualizado_em": 0}
    assert registro["duplicatas"]["removidas"] == 100 and novo["resultado"]["perfil"]["linhas"] == 300
    nomes = {c["nome"]: c for c in novo["resultado"]["perfil"]["detalhe_colunas"]}
    assert {"margem", "margem_pct", "dias_ate_entrega"} <= set(nomes) and nomes["margem"]["estatisticas"].get("media") is not None
    # A coluna calculada serve nas perguntas como qualquer outra.
    resposta = servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "margem"}, "grupo": "regiao", "escopo": False})
    assert resposta["ficha"]["registros_base"] == 300
    # Desempate deterministico: a mesma regra mantem os mesmos registros.
    de_novo = servico.update_preparation(doc["id"], preparo)
    assert de_novo["resultado"]["fonte_hash"] == novo["resultado"]["fonte_hash"] and de_novo["higienizacao_registro"]["preparo"] == registro
    # Formula invalida nao estraga a preparacao anterior.
    with pytest.raises(ValueError, match="não existe"):
        servico.update_preparation(doc["id"], {**preparo, "calculadas": [{"nome": "x", "formula": "coluna_inexistente * 2"}]})
    assert servico.get(doc["id"])["preparo"]["calculadas"][0]["nome"] == "margem"
    eventos = (tmp_path / "workspace" / "auditoria.jsonl").read_text(encoding="utf-8")
    assert "preparo_alterado" in eventos and "receita_texto - custo" not in eventos


def test_cruzamento_por_chave_composta(servico, tmp_path):
    vendas_loja = gravar(tmp_path / "vendas.csv", ["loja", "mes", "vendas"], [[f"L{l}", f"2024-{m:02d}", 100 * l + m] for l in range(1, 6) for m in range(1, 13)])
    metas = gravar(tmp_path / "metas.csv", ["cod_loja", "competencia", "meta"], [[f"L{l}", f"2024-{m:02d}", 90 * l + m] for l in range(1, 6) for m in range(1, 13)])
    tabelas = [{"apelido": "vendas", "caminho": str(vendas_loja)}, {"apelido": "metas", "caminho": str(metas)}]
    so_loja = [{"esquerda": "vendas", "direita": "metas", "coluna_esquerda": "loja", "coluna_direita": "cod_loja"}]
    assert servico.join_preview(tabelas, so_loja)["multiplica"]  # so a loja repete cada linha 12 vezes
    composta = [{**so_loja[0], "colunas_extras": [{"esquerda": "mes", "direita": "competencia"}]}]
    previa = servico.join_preview(tabelas, composta)
    assert not previa["multiplica"] and previa["linhas_resultado"] == 60 and previa["ligacoes"][0]["taxa"] == 1.0
    doc = servico.create("Metas", {"tipo": "cruzamento", "tabelas": tabelas, "ligacoes": composta}, {})
    assert doc["resultado"]["perfil"]["linhas"] == 60
    with pytest.raises(ValueError):
        servico.join_preview(tabelas, [{**so_loja[0], "colunas_extras": [{"esquerda": "mes"}]}])


# ---------------------------------------------------------------- atualizacao guiada


def test_atualizacao_guiada_troca_o_arquivo_e_compara_as_perguntas(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "jan.csv"))}, {})
    regiao = servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao", "escopo": False})
    assert regiao["evidencia"]["valor_p"] < 0.05
    servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "contagem"}, "grupo": "regiao", "escopo": False})
    # Mes seguinte: a diferenca do Sul some (deslocamento igual para todos e sem efeito proprio).
    novo = tmp_path / "fev.csv"
    rng = random.Random(11)
    linhas = [[f"q{i}", f"c{rng.randint(1, 800)}", (date(2023, 1, 1) + timedelta(days=i % 700)).isoformat(), "NSLO"[i % 4], f"{rng.uniform(20, 400):.2f}",
               rng.randint(1, 4), min(5, max(1, round(rng.gauss(3.2, 1.0)))), f"{rng.uniform(0.5, 3.0):.3f}"] for i in range(3200)]
    gravar(novo, ["pedido", "cliente", "data_venda", "regiao", "preco", "quantidade", "nota", "desconto"], linhas)
    conferido = servico.check_new_source(doc["id"], {"tipo": "arquivo", "caminho": str(novo)})
    assert conferido["linhas"] == 3200 and not conferido["faltando"]
    atualizado = servico.guided_update(doc["id"], {"tipo": "arquivo", "caminho": str(novo)})
    resultado = atualizado["atualizacao_guiada"]
    assert resultado["linhas_antes"] == 3000 and resultado["linhas_depois"] == 3200 and resultado["versao_depois"] == resultado["versao_antes"] + 1
    situacoes = {item["id"]: item["situacao"] for item in resultado["perguntas"]}
    assert situacoes[regiao["id"]] == "virou" and resultado["perguntas"][0]["id"] == regiao["id"]
    historico = servico.questions(doc["id"])["historico"]
    assert not any(item["desatualizada"] for item in historico)
    assert atualizado["fonte"]["caminho"] == str(novo)
    # Arquivo sem uma coluna usada: pede confirmacao antes de trocar.
    faltando = gravar(tmp_path / "mar.csv", ["pedido", "regiao", "nota"], [[f"r{i}", "NSLO"[i % 4], 3] for i in range(100)])
    with pytest.raises(ValueError, match="confirme"):
        servico.guided_update(doc["id"], {"tipo": "arquivo", "caminho": str(faltando)})
    assert servico.get(doc["id"])["fonte"]["caminho"] == str(novo)


def test_aviso_de_tamanho_so_aparece_em_base_grande(servico, monkeypatch, tmp_path):
    from safe_analytics import capacidade

    class Memoria:
        available = 6 * 1024 ** 3

    monkeypatch.setattr(capacidade.psutil, "virtual_memory", lambda: Memoria())
    assert capacidade.notice(200_000, 10) is None
    grande = capacidade.notice(8_000_000, 8)
    assert grande["severidade"] == "atencao" and "8,0 milhões" in grande["texto"] and not grande["usa_disco"]
    enorme = capacidade.notice(30_000_000, 8)
    assert enorme["usa_disco"] and "disco" in enorme["texto"] and not enorme["inviavel"]
    inviavel = capacidade.notice(50_000_000, 30)
    assert inviavel["inviavel"] and "não terminar" in inviavel["texto"] and "Filtre" in inviavel["texto"]
    # Parquet nao passa pela leitura de texto: a mesma base so recebe o aviso de tempo.
    parquet = capacidade.notice(50_000_000, 30, text_file=False)
    assert not parquet["inviavel"] and "não terminar" not in parquet["texto"]
    caminho = tmp_path / "pequena.csv"
    caminho.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    previa = servico.preview_source({"tipo": "arquivo", "caminho": str(caminho)})
    assert previa["tamanho"] is None and "1,2" not in str(previa["tamanho"])


def test_dossie_concilia_analise_preparada(servico, tmp_path):
    from safe_analytics.audit_report import blocks

    doc = servico.create("Pedidos", {"tipo": "arquivo", "caminho": str(pedidos_sujos(tmp_path / "p.csv"))}, {}, {"converter_tipos": False})
    preparo = {"tipos": {"receita_texto": {"tipo": "numero"}, "atualizado_em": {"tipo": "data"}},
               "duplicatas": {"chaves": ["pedido"], "manter": "ultimo", "ordem": "atualizado_em"},
               "calculadas": [{"nome": "dobro", "formula": "receita_texto * 2"}]}
    servico.update_preparation(doc["id"], preparo, "Regra de duplicatas combinada com o cliente")
    dossie = servico.generate_dossier(doc["id"])
    assert dossie["conciliacao"]["duplicatas_removidas"] == 100 and dossie["conciliacao"]["linhas_diferenca"] == 0
    assert dossie["conciliacao"]["divergentes"] == 0 and dossie["parecer"]["situacao"] != "Não apta"
    assert ("h2", "Preparação do analista") in [b[:2] for b in blocks(dossie)]


def test_script_sql_refaz_contagem_e_medias_por_grupo(servico, tmp_path):
    """O SQL roda de verdade no DuckDB sobre o Parquet exportado e repete o n e as medias do programa."""
    import duckdb

    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    resposta = servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"})
    base = servico.export_base(doc["id"], "parquet", str(tmp_path), "base", confirmado=True)
    script = servico.question_script(doc["id"], resposta["id"], "sql")
    assert script["nome"].endswith(".sql")
    texto = script["texto"].replace("COLOQUE_AQUI_O_CAMINHO_DA_BASE.parquet", base["caminho"].replace("\\", "/"))
    con = duckdb.connect()
    resultados = [con.execute(comando).fetchall() for comando in texto.split(";\n") if comando.strip() and not all(l.startswith("--") or not l.strip() for l in comando.splitlines())]
    contagem = resultados[1]
    assert contagem[0][0] == contagem[0][1] == resposta["ficha"]["registros_recorte"]
    grupos = next(r for r in resultados if r and len(r[0]) == 9)
    programa = {linha[0]: (linha[-1], linha[-2]) for linha in resposta["resultado"]["linhas"]}
    assert {linha[0]: (linha[1], round(linha[2], 4)) for linha in grupos} == programa
    with pytest.raises(ValueError):
        servico.question_script(doc["id"], resposta["id"], "r")
