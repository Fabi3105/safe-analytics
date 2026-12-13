"""Cruzamento por campo comum entre fontes de origens diferentes, com dados sinteticos."""

import random

import pytest

from safe_analytics.nivel import key_sql, open_level, preview_level
from safe_analytics.service import Service
from safe_analytics.vault import Vault

# Municipios ficticios: codigo IBGE de 7 digitos, nome com acento e UF.
CIDADES = [("3500105", "São Tomé", "SP", 900), ("3500204", "Água Clara", "SP", 300), ("3100104", "Monte Alegre", "MG", 600),
           ("3100203", "São Tomé", "MG", 150), ("3300100", "Paraíso", "RJ", 450)]


def _grava(path, header, rows):
    path.write_text(";".join(header) + "\n" + "\n".join(";".join(str(v) for v in row) for row in rows), encoding="utf-8")
    return str(path)


@pytest.fixture
def fontes(tmp_path):
    rng = random.Random(4)
    # Emprego: uma linha por movimentacao, codigo IBGE de 6 digitos.
    emprego = [[codigo[:6], rng.choice([1, -1]) * (1 if rng.random() < 0.6 else 1)] for codigo, _n, _uf, peso in CIDADES for _ in range(peso)]
    # Energia: codigo de 7 digitos e nome; serve de dicionario para a fonte eleitoral.
    energia = [[codigo, nome, uf, f"{rng.uniform(3, 12):.2f}".replace(".", ",")] for codigo, nome, uf, peso in CIDADES for _ in range(peso // 3)]
    energia.append([CIDADES[0][0], CIDADES[0][1], CIDADES[0][2], ",50"])  # 0,50 sem o zero, como na ANEEL
    # Eleicao: so nome (sem acento, maiusculo) e UF, dois turnos e dois candidatos.
    eleicao = []
    for _codigo, nome, uf, peso in CIDADES:
        plain = nome.upper().replace("Ã", "A").replace("Á", "A").replace("Í", "I").replace("É", "E")
        for turno in (1, 2):
            eleicao.append([plain, uf, turno, "ANA", peso * (2 if uf == "SP" else 1)])
            eleicao.append([plain, uf, turno, "BRUNO", peso])
    return {
        "emprego": _grava(tmp_path / "emprego.csv", ["municipio", "saldomovimentacao"], emprego),
        "energia": _grava(tmp_path / "energia.csv", ["CodMunicipioIbge", "NomMunicipio", "SigUF", "MdaPotenciaInstaladaKW"], energia),
        "eleicao": _grava(tmp_path / "eleicao.csv", ["NM_MUNICIPIO", "SG_UF", "NR_TURNO", "NM_VOTAVEL", "QT_VOTOS"], eleicao),
    }


def _modelo(fontes):
    tabelas = [{"apelido": nome, "caminho": caminho} for nome, caminho in fontes.items()]
    nivel = {"nome": "municipio", "denominador": {"fonte": "eleicao", "coluna": "QT_VOTOS"}, "fontes": [
        {"apelido": "emprego", "colunas": ["municipio"], "normalizacao": "ibge6"},
        {"apelido": "energia", "colunas": ["CodMunicipioIbge"], "normalizacao": "ibge6", "rotulos": {"nome": "NomMunicipio", "uf": "SigUF"}},
        {"apelido": "eleicao", "colunas": ["NM_MUNICIPIO", "SG_UF"], "normalizacao": "nome", "filtro": {"coluna": "NR_TURNO", "valor": "2"},
         "abrir": {"coluna": "NM_VOTAVEL", "medida": "QT_VOTOS"},
         "traducao": {"fonte": "energia", "colunas": ["NomMunicipio", "SigUF"], "para": "CodMunicipioIbge", "normalizacao_para": "ibge6"}},
    ]}
    return tabelas, nivel


def test_chave_ibge_e_nome_sem_acento():
    import duckdb
    con = duckdb.connect()
    ibge = con.execute(f"SELECT {key_sql('x', ['c'], 'ibge6')} FROM (SELECT '3550308' c UNION ALL SELECT '355030') x").fetchall()
    assert {row[0] for row in ibge} == {"355030"}
    nome = con.execute(f"SELECT {key_sql('x', ['n', 'u'], 'nome')} FROM (SELECT 'SÃO TOMÉ' n, 'sp' u UNION ALL SELECT 'São  Tomé', 'SP') x").fetchall()
    assert {row[0] for row in nome} == {"sao tome|sp"}


def test_cobertura_antes_de_executar(fontes):
    tabelas, nivel = _modelo(fontes)
    previa = preview_level(tabelas, nivel)
    cobertura = {f["fonte"]: f for f in previa["fontes"]}
    assert previa["chaves"] == 5 and previa["chaves_em_todas"] == 5 and not previa["sem_correspondencia"]
    assert cobertura["eleicao"]["traduzida"] and cobertura["eleicao"]["taxa"] == 1.0, "nome e UF traduzidos pelo dicionario da energia"
    assert cobertura["emprego"]["chaves"] == 5 and previa["ligacoes"][0]["direita"] == "municipio"


def test_uma_linha_por_municipio_sem_multiplicar(fontes):
    tabelas, nivel = _modelo(fontes)
    with open_level(tabelas, nivel) as fonte:
        con = fonte.con
        assert con.execute("SELECT count(*), count(DISTINCT municipio) FROM dados").fetchone() == (5, 5)
        colunas = [row[0] for row in con.execute("DESCRIBE dados").fetchall()]
        assert {"municipio_nome", "municipio_uf", "emprego_saldomovimentacao", "emprego_registros", "energia_mda_potencia_instalada_kw", "eleicao_qt_votos"} <= set(colunas)
        assert "eleicao_qt_votos_pct_ana" in colunas and "emprego_registros_por_mil" in colunas
        # Os totais conferem com as fontes: nada foi multiplicado.
        assert con.execute("SELECT sum(emprego_registros) FROM dados").fetchone()[0] == sum(c[3] for c in CIDADES)
        sp = con.execute("SELECT eleicao_qt_votos, eleicao_qt_votos_pct_ana FROM dados WHERE municipio = '350010'").fetchone()
        assert sp == (2700, pytest.approx(66.67, abs=0.01)), "so o 2o turno, e Ana com dois tercos em SP"
        homonimos = con.execute("SELECT count(*) FROM dados WHERE municipio_nome = 'São Tomé'").fetchone()[0]
        assert homonimos == 2, "o mesmo nome em UFs diferentes nao se mistura"


def test_analise_completa_por_municipio(tmp_path, fontes):
    servico = Service(tmp_path / "workspace")
    servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    try:
        tabelas, nivel = _modelo(fontes)
        doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
        assert doc["resultado"]["perfil"]["linhas"] == 5 and doc["aviso_nivel"]
        assert not [p for p in doc["paineis"] if (doc["resultado"]["paineis"].get(p["id"]) or {}).get("erro")]
        dossie = servico.generate_dossier(doc["id"])
        assert dossie["tratamento"]["cruzamento"][0]["direita"] == "municipio"
        assert dossie["reprodutibilidade"]["contagem_codigo"]["divergente"] == 0
    finally:
        servico.shutdown()


def test_configuracao_invalida(fontes):
    tabelas, nivel = _modelo(fontes)
    with pytest.raises(ValueError):
        preview_level(tabelas, {**nivel, "fontes": nivel["fontes"][:2]})
    with pytest.raises(ValueError):
        preview_level(tabelas, {**nivel, "fontes": [{**nivel["fontes"][0], "normalizacao": "magica"}, *nivel["fontes"][1:]]})


def test_leitura_compara_fontes_e_nao_trata_cobertura_como_defeito(tmp_path):
    """80 municipios: a nota da escola anda contra o voto em Ana, e so metade tem dado de saude."""
    rng = random.Random(9)
    escola, voto, saude, cadastro = [], [], [], []
    for n in range(80):
        codigo, uf = f"35{n:04d}0", rng.choice(["SP", "MG", "BA"])
        base = rng.uniform(400, 700)
        cadastro.append([codigo, f"Cidade {n}", uf])
        escola += [[codigo, f"{base + rng.gauss(0, 20):.1f}", rng.randint(0, 1), rng.randint(0, 1), 1] for _ in range(30)]
        ana = max(5, min(95, 120 - base / 7 + rng.gauss(0, 4)))
        voto += [[f"CIDADE {n}", uf, "ANA", int(ana * 10)], [f"CIDADE {n}", uf, "BRUNO", int((100 - ana) * 10)]]
        if n % 2:
            saude += [[codigo[:6], rng.randint(1, 90)] for _ in range(rng.randint(1, 20))]
    tabelas = [{"apelido": "cadastro", "caminho": _grava(tmp_path / "cadastro.csv", ["CodIbge", "Nome", "UF"], cadastro)},
               {"apelido": "escola", "caminho": _grava(tmp_path / "escola.csv", ["CO_MUNICIPIO", "NU_NOTA_MT", "IN_TREINEIRO", "TP_LINGUA", "CD_CARGO"], escola)},
               {"apelido": "voto", "caminho": _grava(tmp_path / "voto.csv", ["NM_MUNICIPIO", "SG_UF", "NM_VOTAVEL", "QT_VOTOS"], voto)},
               {"apelido": "saude", "caminho": _grava(tmp_path / "saude.csv", ["CO_MUN_NOT", "NU_IDADE_N"], saude)}]
    nivel = {"nome": "municipio", "fontes": [
        {"apelido": "cadastro", "colunas": ["CodIbge"], "normalizacao": "ibge6", "rotulos": {"nome": "Nome", "uf": "UF"}},
        {"apelido": "escola", "colunas": ["CO_MUNICIPIO"], "normalizacao": "ibge6"},
        {"apelido": "voto", "colunas": ["NM_MUNICIPIO", "SG_UF"], "normalizacao": "nome", "abrir": {"coluna": "NM_VOTAVEL", "medida": "QT_VOTOS"},
         "traducao": {"fonte": "cadastro", "colunas": ["Nome", "UF"], "para": "CodIbge", "normalizacao_para": "ibge6"}},
        {"apelido": "saude", "colunas": ["CO_MUN_NOT"], "normalizacao": "ibge6"}]}
    servico = Service(tmp_path / "workspace")
    servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    try:
        doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
        ids = [p["id"] for p in doc["paineis"]]
        assert {"v_total", "v_cobertura", "v_correlacao", "v_ranking", "v_controle_uf"} <= set(ids) and not any(i.startswith("p_") for i in ids)
        controle = doc["resultado"]["paineis"]["v_controle_uf"]
        assert not controle["erro"] and controle["colunas"] == ["par", "geral", "dentro_da_uf", "lugares"]
        corr = doc["resultado"]["paineis"]["v_correlacao"]["linhas"]
        assert corr and all(" × " in linha[0] for linha in corr)
        primeiro = corr[0][0]
        assert primeiro.startswith("Média de nu nota mt (escola) × % de qt votos:") and abs(corr[0][1]) >= 0.7, "a relacao plantada aparece primeiro, com nomes legiveis"
        fonte = lambda texto: texto.rsplit("(", 1)[1].rstrip(")")  # noqa: E731
        assert all(fonte(linha[0].split(" × ")[0]) != fonte(linha[0].split(" × ")[1]) for linha in corr), "so pares de fontes diferentes"
        conclusoes = doc["negocio"]["conclusoes"]
        assert conclusoes and conclusoes[0]["painel"] == "v_correlacao" and "não descreve pessoas" in conclusoes[0]["limite"]
        assert "Dentro da mesma UF" in conclusoes[0]["o_que"], "a conclusao diz se a relacao vale dentro do estado"
        assert any(f["tipo"] == "correlacao" for f in doc["focos"])
        ranking = next(p for p in doc["paineis"] if p["id"] == "v_ranking")
        assert "DESC, " in ranking["sql"], "desempate fixo: o dossie reproduz o mesmo ranking"
        rotulos = doc["rotulos"]
        assert rotulos["escola_nu_nota_mt_media"].endswith("(escola)") and rotulos["voto_qt_votos_pct_ana"].startswith("% de qt votos: ana")
        assert "escola_in_treineiro_pct_sim" in rotulos, "indicador 0/1 vira percentual"
        assert not any(k.startswith(("escola_tp_lingua", "escola_cd_cargo")) for k in rotulos), "codigo 0/1 e valor unico nao viram medida"
        assert rotulos["municipio_uf"] == "UF"
        votos = {c for linha in corr for c in linha[0].split(" × ") if c.startswith("% de qt votos:")}
        assert len(votos) == 1, "so um candidato: o % do outro e o espelho"
        saude = next(c for c in doc["resultado"]["perfil"]["detalhe_colunas"] if c["nome"] == "saude_registros")
        assert not any(p["codigo"] == "muitos_nulos" for p in saude["problemas"]), "metade sem saude e cobertura, nao defeito"
        assert not doc.get("repeticoes")
    finally:
        servico.shutdown()


def test_base_cruzada_fica_guardada_no_cofre(tmp_path, fontes, monkeypatch):
    """Reabrir ou gerar o dossie nao refaz o cruzamento; arquivo alterado refaz; excluir a analise apaga a base guardada."""
    from safe_analytics import nivel as nivel_module
    contagem = {"resumos": 0}
    original = nivel_module._aggregate

    def conta(*args, **kwargs):
        contagem["resumos"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(nivel_module, "_aggregate", conta)
    servico = Service(tmp_path / "workspace")
    servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    try:
        tabelas, nivel = _modelo(fontes)
        doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
        assert contagem["resumos"] == 3, "uma vez por fonte"
        guardadas = servico.vault.list("nivel")
        assert len(guardadas) == 1 and doc["id"] in guardadas[0]
        # O arquivo guardado e cifrado: nenhum nome de municipio aparece em texto aberto.
        bruto = servico.vault._path(guardadas[0]).read_bytes()
        assert b"Tom" not in bruto and b"PAR1" not in bruto
        servico._close_ready()
        dossie = servico.generate_dossier(doc["id"])
        assert contagem["resumos"] == 3, "o dossie reaproveita a base guardada"
        assert dossie["reprodutibilidade"]["contagem_codigo"]["divergente"] == 0
        # Fonte alterada: a base guardada nao vale mais.
        caminho = fontes["emprego"]
        with open(caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write("\n350010;1")
        servico._close_ready()
        servico.refresh(doc["id"])
        assert contagem["resumos"] == 6
        servico.delete(doc["id"])
        assert servico.vault.list("nivel") == []
    finally:
        servico.shutdown()


def test_sugere_o_campo_comum_pelos_valores(fontes):
    from safe_analytics.nivel import preview_level, suggest_level
    tabelas, _nivel = _modelo(fontes)
    sugestao = suggest_level(tabelas)
    fontes_sugeridas = {f["apelido"]: f for f in sugestao["nivel"]["fontes"]}
    assert sugestao["completa"] and sugestao["nivel"]["nome"] == "municipio"
    assert fontes_sugeridas["emprego"] == {"apelido": "emprego", "colunas": ["municipio"], "normalizacao": "ibge6"}
    assert fontes_sugeridas["energia"]["rotulos"] == {"nome": "NomMunicipio", "uf": "SigUF"}
    eleicao = fontes_sugeridas["eleicao"]
    assert eleicao["colunas"] == ["NM_MUNICIPIO", "SG_UF"] and eleicao["traducao"]["fonte"] == "energia", "sem codigo: traduz pelo cadastro"
    # A sugestao funciona direto na verificacao.
    previa = preview_level(tabelas, sugestao["nivel"])
    assert previa["chaves"] == 5 and previa["chaves_em_todas"] == 5
    # Nenhum valor aparece na explicacao, so nomes de colunas.
    assert not any(cidade in texto for texto in sugestao["explicacao"] for cidade in ("Tomé", "Clara", "Paraíso", "3500105"))


def test_modelo_de_cruzamento_salvo_e_conferido(tmp_path, fontes):
    servico = Service(tmp_path / "workspace")
    servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    try:
        tabelas, nivel = _modelo(fontes)
        modelo = servico.save_crossing_template("Municipios mensal", "nivel", tabelas, nivel=nivel)
        lista = servico.crossing_templates()
        assert [m["nome"] for m in lista] == ["Municipios mensal"] and lista[0]["fontes"] == ["emprego", "energia", "eleicao"]
        assert servico.crossing_template(modelo["id"])["nivel"]["fontes"][2]["traducao"]["fonte"] == "energia"
        assert servico.check_template_files(modelo["id"], tabelas)["ok"]
        # No mes seguinte a eleicao chega com a coluna renomeada: o programa avisa antes de rodar.
        novo = tmp_path / "eleicao_nova.csv"
        novo.write_text(open(fontes["eleicao"], encoding="utf-8").read().replace("NM_VOTAVEL", "NOME_CANDIDATO"), encoding="utf-8")
        trocadas = [t if t["apelido"] != "eleicao" else {**t, "caminho": str(novo)} for t in tabelas]
        conferencia = servico.check_template_files(modelo["id"], trocadas)
        assert conferencia == {"faltando": {"eleicao": ["NM_VOTAVEL"]}, "ok": False}
        with pytest.raises(ValueError):
            servico.save_crossing_template(" ", "nivel", tabelas, nivel=nivel)
        servico.delete_crossing_template(modelo["id"])
        assert servico.crossing_templates() == []
        eventos = [e["evento"] for e in servico.audit._entries()]
        assert "modelo_cruzamento_salvo" in eventos and "modelo_cruzamento_excluido" in eventos
    finally:
        servico.shutdown()


def test_nomes_parecidos_viram_sugestao_e_so_ligam_se_aceitos(tmp_path, fontes):
    tabelas, nivel = _modelo(fontes)
    # A eleicao escreve "PARAIZO" (com Z): a traducao pelo nome nao encontra Paraiso do cadastro.
    caminho = tmp_path / "eleicao_grafia.csv"
    caminho.write_text(open(fontes["eleicao"], encoding="utf-8").read().replace("PARAISO", "PARAIZO"), encoding="utf-8")
    tabelas = [t if t["apelido"] != "eleicao" else {**t, "caminho": str(caminho)} for t in tabelas]
    previa = preview_level(tabelas, nivel)
    eleicao = next(f for f in previa["fontes"] if f["fonte"] == "eleicao")
    assert eleicao["taxa"] < 1 and eleicao["sem_traducao"]["chaves"] == 1
    assert eleicao["sem_traducao"]["sugestoes"] == [{"origem": "paraizo|rj", "destino": "paraiso|rj", "similaridade": pytest.approx(0.92, abs=0.05), "linhas": 2}]
    # O analista aceita: a traducao passa a cobrir tudo.
    fontes_nivel = [f if f["apelido"] != "eleicao" else {**f, "traducao": {**f["traducao"], "equivalencias": {"paraizo|rj": "paraiso|rj"}}} for f in nivel["fontes"]]
    previa = preview_level(tabelas, {**nivel, "fontes": fontes_nivel})
    eleicao = next(f for f in previa["fontes"] if f["fonte"] == "eleicao")
    assert eleicao["taxa"] == 1.0 and eleicao["sem_traducao"]["chaves"] == 0


def test_controle_por_uf_separa_regiao_de_relacao_local():
    import duckdb
    from safe_analytics.nivel import _within_pair, within_reading
    rng = random.Random(3)
    linhas = []
    for uf, nivel_uf in (("AA", 0), ("BB", 50), ("CC", 100), ("DD", 150)):
        for _ in range(40):
            local = rng.gauss(0, 10)
            # x e y so dependem do estado (regiao); z acompanha x dentro de cada estado.
            x = nivel_uf + rng.gauss(0, 5)
            linhas.append((uf, x, nivel_uf + rng.gauss(0, 5), x + local * 0.2 + rng.gauss(0, 1)))
    con = duckdb.connect()
    con.execute("CREATE TABLE dados (municipio_uf VARCHAR, x DOUBLE, y DOUBLE, z DOUBLE)")
    con.executemany("INSERT INTO dados VALUES (?, ?, ?, ?)", linhas)
    _par, geral, dentro, lugares = con.execute(_within_pair("x", "y", "municipio_uf", "x × y")).fetchone()
    assert geral > 0.8 and abs(dentro) < 0.25 and lugares == 160
    assert "some" in within_reading(geral, dentro)
    _par, geral, dentro, _n = con.execute(_within_pair("x", "z", "municipio_uf", "x × z")).fetchone()
    assert geral > 0.8 and dentro > 0.5
    assert "continua" in within_reading(geral, dentro)


def test_por_mil_em_palavras():
    from safe_analytics.nivel import per_thousand_words
    assert per_thousand_words("populacao_censo_2022") == "por mil habitantes"
    assert per_thousand_words("QT_VOTOS") == "por mil votos"
    assert per_thousand_words("total_eleitores") == "por mil eleitores"
    assert per_thousand_words("area_km2") == "por mil de area km2"


def test_denominador_e_contagem_tecnica_nao_viram_medida():
    from safe_analytics.nivel import choose_measures
    coluna = lambda nome: {"nome": nome, "classe": "metrica", "distintos": 50, "problemas": []}  # noqa: E731
    perfil = {"detalhe_colunas": [coluna(n) for n in (
        "ibge_populacao_media", "ibge_populacao", "tse_registros_por_mil", "tse_qt_votos_pct_ana", "saude_registros_por_mil", "saude_idade_media")]}
    nivel = {"denominador": {"fonte": "ibge", "coluna": "populacao"}, "fontes": [
        {"apelido": "ibge"}, {"apelido": "tse", "abrir": {"coluna": "NM_VOTAVEL", "medida": "QT_VOTOS"}}, {"apelido": "saude"}]}
    escolhidas = [c for c, _f in choose_measures(perfil, nivel)]
    assert "ibge_populacao_media" not in escolhidas, "populacao e a regua, nao medida"
    assert "tse_registros_por_mil" not in escolhidas, "linhas secao x candidato nao sao eventos"
    assert {"tse_qt_votos_pct_ana", "saude_registros_por_mil", "saude_idade_media"} <= set(escolhidas)
