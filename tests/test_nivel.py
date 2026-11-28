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
        assert dossie["reprodutibilidade"]["contagem"]["Divergente"] == 0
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
        assert {"v_total", "v_cobertura", "v_correlacao", "v_ranking"} <= set(ids) and not any(i.startswith("p_") for i in ids)
        corr = doc["resultado"]["paineis"]["v_correlacao"]["linhas"]
        assert corr and all(" × " in linha[0] for linha in corr)
        primeiro = corr[0][0]
        assert "escola_nu_nota_mt_media" in primeiro and "voto_qt_votos_pct_" in primeiro and abs(corr[0][1]) >= 0.7, "a relacao plantada aparece primeiro"
        assert all(linha[0].split(" × ")[0].split("_")[0] != linha[0].split(" × ")[1].split("_")[0] for linha in corr), "so pares de fontes diferentes"
        conclusoes = doc["negocio"]["conclusoes"]
        assert conclusoes and conclusoes[0]["painel"] == "v_correlacao" and "não descreve pessoas" in conclusoes[0]["limite"]
        assert any(f["tipo"] == "correlacao" for f in doc["focos"])
        ranking = next(p for p in doc["paineis"] if p["id"] == "v_ranking")
        assert "DESC, " in ranking["sql"], "desempate fixo: o dossie reproduz o mesmo ranking"
        rotulos = doc["rotulos"]
        assert rotulos["escola_nu_nota_mt_media"].endswith("(escola)") and rotulos["voto_qt_votos_pct_ana"].startswith("% de qt votos: ana")
        assert "escola_in_treineiro_pct_sim" in rotulos, "indicador 0/1 vira percentual"
        assert not any(k.startswith(("escola_tp_lingua", "escola_cd_cargo")) for k in rotulos), "codigo 0/1 e valor unico nao viram medida"
        assert rotulos["municipio_uf"] == "UF"
        votos = {c for linha in corr for c in linha[0].split(" × ") if c.startswith("voto_qt_votos_pct_")}
        assert len(votos) == 1, "so um candidato: o % do outro e o espelho"
        saude = next(c for c in doc["resultado"]["perfil"]["detalhe_colunas"] if c["nome"] == "saude_registros")
        assert not any(p["codigo"] == "muitos_nulos" for p in saude["problemas"]), "metade sem saude e cobertura, nao defeito"
        assert not doc.get("repeticoes")
    finally:
        servico.shutdown()
