"""Licoes da validacao em 10 bases publicas, reproduzidas com dados sinteticos."""

import random
from datetime import date, timedelta

import pytest

from safe_analytics.analysis import default_panels, is_summable
from safe_analytics.connectors import open_source
from safe_analytics.correlacao import matrix_sql
from safe_analytics.negocio import complete_period, detect_roles
from safe_analytics.privacy import detect_personal
from safe_analytics.profiler import profile_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault


def perfil(path):
    with open_source(path) as fonte:
        return profile_source(fonte)


def test_total_de_pedidos_especiais_nao_e_valor_de_venda(tmp_path):
    # Hotel: "total_of_special_requests" e uma contagem, e nao faturamento.
    path = tmp_path / "reservas.csv"
    rng = random.Random(3)
    linhas = ["hotel,is_canceled,lead_time,arrival_date_week_number,arrival_date_day_of_month,total_of_special_requests,adr,reservation_status_date"]
    for i in range(600):
        linhas.append(f"{'City' if i % 2 else 'Resort'},{int(i % 3 == 0)},{rng.randint(0, 300)},{i % 53 + 1},{i % 28 + 1},{i % 4},{rng.uniform(50, 200):.2f},{date(2016, 1, 1) + timedelta(days=i % 500)}")
    path.write_text("\n".join(linhas), encoding="utf-8")
    p = perfil(path)
    papeis = detect_roles(p)
    assert papeis.get("valor") != "total_of_special_requests"
    classes = {c["nome"]: c["classe"] for c in p["detalhe_colunas"]}
    # Semana do ano e dia do mes agrupam, nao somam.
    assert classes["arrival_date_week_number"] == "dimensao" and classes["arrival_date_day_of_month"] == "dimensao"
    # Coluna 0 ou 1 vira taxa (media); prazo em ingles tambem pede media.
    assert not is_summable("is_canceled", p) and not is_summable("lead_time", p)
    titulos = [painel["titulo"] for painel in default_panels(p)]
    assert not any(t.startswith("Soma de lead") or "week" in t and t.startswith("Soma") for t in titulos)


def test_valor_com_poucos_estornos_continua_valor(tmp_path):
    # Taxi: 1% de valores negativos sao estornos, e o valor continua sendo receita.
    path = tmp_path / "viagens.csv"
    linhas = ["VendorID,PULocationID,trip_distance,total_amount,tpep_pickup_datetime"]
    for i in range(1000):
        linhas.append(f"{i % 2 + 1},{i % 250 + 1},{(i % 30) / 3:.2f},{-12.5 if i % 100 == 0 else 10 + i % 40},2024-01-{i % 28 + 1:02d} 10:00:00")
    path.write_text("\n".join(linhas), encoding="utf-8")
    p = perfil(path)
    assert detect_roles(p).get("valor") == "total_amount"
    classes = {c["nome"]: c["classe"] for c in p["detalhe_colunas"]}
    assert classes["PULocationID"] == "identificador"


def test_codigos_inteiros_nao_sao_somados(tmp_path):
    # CAGED: UF, municipio e subclasse sao codigos numericos, e nao medidas.
    path = tmp_path / "caged.csv"
    linhas = ["uf;municipio;subclasse;graudeinstrucao;saldomovimentacao;salario"]
    linhas += [f"{11 + i % 27};{1100015 + i % 900};{4711302 + i % 300};{i % 11 + 1};{1 if i % 3 else -1};{1412 + i % 5000},50" for i in range(3000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    p = perfil(path)
    classes = {c["nome"]: c["classe"] for c in p["detalhe_colunas"]}
    assert classes["uf"] == "dimensao" and classes["graudeinstrucao"] == "dimensao"
    assert classes["municipio"] == "identificador" and classes["subclasse"] == "identificador"
    titulos = [painel["titulo"] for painel in default_panels(p)]
    assert not any(t.startswith("Soma de") and any(c in t for c in ("uf", "municipio", "subclasse")) for t in titulos)


def test_preco_vezes_quantidade_vira_o_valor_de_venda(tmp_path):
    # Online Retail: somar so o preco unitario subestimava o faturamento em 4 vezes.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "itens.csv"
    linhas = ["Invoice,StockCode,Quantity,InvoiceDate,Price,Customer ID"]
    linhas += [f"{500000 + i // 3},S{i % 50},{i % 6 + 1},{date(2023, 1, 1) + timedelta(days=i % 400)} 10:00:00,{(i % 9) + 0.5},{1000 + i % 120}" for i in range(3000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    doc = service.create("Itens", {"tipo": "arquivo", "caminho": str(path)}, {})
    assert doc["negocio"]["papeis"]["valor"] == "valor_total_calculado" and doc["negocio"]["papeis"]["pedido"] == "invoice"
    calculada = next(c for c in doc["higienizacao_registro"]["colunas"] if c["final"] == "valor_total_calculado")
    assert calculada["original"] is None and "price" in calculada["observacao"]
    assert not any("preço unitário" in a["texto"] for a in doc["negocio"]["avisos_papeis"])
    # A conciliacao do dossie ignora a coluna calculada e continua fechando com a fonte.
    dossie = service.generate_dossier(doc["id"])
    assert dossie["conciliacao"]["divergentes"] == 0
    # O valor de cada linha e preco vezes quantidade.
    stats = next(c for c in doc["resultado"]["perfil"]["detalhe_colunas"] if c["nome"] == "valor_total_calculado")["estatisticas"]
    assert stats["max"] == pytest.approx(6 * 8.5) and stats["min"] == pytest.approx(0.5)
    # O analista pode desligar o calculo.
    doc2 = service.create("Itens sem calculo", {"tipo": "arquivo", "caminho": str(path)}, {}, {"calcular_valor_total": False})
    assert "valor_total_calculado" not in {c["nome"] for c in doc2["resultado"]["perfil"]["detalhe_colunas"]}


def test_data_iso_com_z_e_prefixos_de_codigo(tmp_path):
    # SRAG: datas no formato 2024-01-03T00:00:00.000Z ficavam como texto, e NU_NOTIFIC era somado.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "srag.csv"
    linhas = ["NU_NOTIFIC;DT_NOTIFIC;SG_UF_NOT;TP_IDADE;NU_IDADE_N;CS_SEXO;DOSE_1_COV"]
    linhas += [f"{24000000000 + i * 7};{date(2024, 1, 1) + timedelta(days=i % 360)}T00:00:00.000Z;{('SP', 'MG', 'RS')[i % 3]};{i % 3 + 1};{i % 90};{i % 2 + 1};{'' if i % 4 else '10/05/2021'}" for i in range(2000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    doc = service.create("Srag", {"tipo": "arquivo", "caminho": str(path)}, {})
    colunas = {c["nome"]: c for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
    assert colunas["dt_notific"]["tipo"].startswith("TIMESTAMP")
    assert colunas["nu_notific"]["classe"] == "identificador" and colunas["tp_idade"]["classe"] == "dimensao"
    assert colunas["nu_idade_n"]["classe"] == "metrica"
    assert doc["negocio"]["papeis"]["data_evento"] == "dt_notific"


def test_decimal_sem_parte_inteira_data_constante_e_coordenadas(tmp_path):
    # ANEEL: ",50" impedia a conversao da potencia, a data de geracao do arquivo virava a data do evento
    # e as coordenadas eram somadas.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "gd.csv"
    linhas = ['"DatGeracaoConjuntoDados";"SigUF";"DthAtualizaCadastralEmpreend";"MdaPotenciaInstaladaKW";"NumCoordNSub"']
    linhas += [f'"2026-11-25";"{("RS", "SP", "MG")[i % 3]}";"{date(2022, 1, 1) + timedelta(days=i % 700)}";"{"" if i % 10 else ""}{"," if i % 10 == 0 else str(i % 90) + ","}{i % 100:02d}";"-{20 + i % 10},{i % 1000:03d}"' for i in range(3000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    doc = service.create("GD", {"tipo": "arquivo", "caminho": str(path)}, {})
    colunas = {c["nome"]: c for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
    assert colunas["mda_potencia_instalada_kw"]["tipo"].startswith("DECIMAL")
    assert doc["negocio"]["papeis"]["data_evento"] == "dth_atualiza_cadastral_empreend"
    assert not any(p["titulo"].startswith("Soma de num_coord") for p in doc["paineis"])
    # O dossie tambem ignora a data constante ao medir o periodo.
    assert service.generate_dossier(doc["id"])["escopo"]["periodo"]["coluna"] == "dth_atualiza_cadastral_empreend"


def test_saldo_com_muitos_negativos_nao_vira_valor(tmp_path):
    path = tmp_path / "saldo.csv"
    linhas = ["conta,valor_total,data"] + [f"{i},{(-1) ** i * (10 + i)},2024-01-{i % 28 + 1:02d}" for i in range(400)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    assert "valor" not in detect_roles(perfil(path))


def test_datas_erradas_soltas_nao_esticam_o_periodo(tmp_path):
    path = tmp_path / "datas.csv"
    linhas = ["evento"] + ["2009-01-01", "2002-12-31", "2008-12-31"] + [f"2024-01-{i % 31 + 1:02d}" for i in range(5000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    with open_source(path) as fonte:
        periodo = complete_period(fonte.con, "evento")
    assert periodo["inicio"] == "2024-01-01" and periodo["meses"] == 1 and periodo["rotulo"] == "jan/2024"
    assert set(periodo["meses_excluidos"]) == {"2002-12", "2008-12", "2009-01"}
    # No dossie, as datas soltas sao contadas a parte, e nao viram 255 meses ausentes.
    from safe_analytics.audit_checks import _time_gaps
    with open_source(path) as fonte:
        lacunas = _time_gaps(fonte.con, profile_source(fonte))
    assert lacunas["meses_esperados"] == 1 and not lacunas["meses_ausentes"] and lacunas["datas_soltas"] == 3


def test_comentario_de_avaliacao_e_reconhecido(tmp_path):
    path = tmp_path / "avaliacoes.csv"
    textos = ["produto otimo chegou rapido e bem embalado", "nao recebi o produto ate hoje e ninguem responde", "veio com defeito e a troca demorou demais"]
    linhas = ["submission_date,product_id,review_title,overall_rating,review_text"]
    linhas += [f"2018-0{i % 5 + 1}-10,p{i % 40},titulo {i},{i % 5 + 1},{textos[i % 3]} numero {i}" for i in range(300)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    assert detect_roles(perfil(path)).get("comentario") == "review_text"


def test_temas_aparecem_no_painel_mesmo_sem_valor_de_venda(tmp_path):
    # B2W: base de avaliacoes sem valor. Os temas pedidos pelo analista precisam aparecer no painel.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "avaliacoes.csv"
    textos = ["produto otimo chegou rapido e muito bem embalado pela loja", "nao recebi o produto ate hoje e ninguem responde as mensagens",
              "veio com defeito na caixa e a troca esta demorando demais"]
    linhas = ["submission_date,product_id,overall_rating,review_text"]
    linhas += [f"2018-0{i % 5 + 1}-10,p{i % 40},{(5, 1, 2)[i % 3]},{textos[i % 3]} pedido {i}" for i in range(600)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    doc = service.create("Avaliacoes", {"tipo": "arquivo", "caminho": str(path)}, {})
    doc = service.update_terms(doc["id"], [{"tema": "Nao recebeu", "palavras": ["nao recebi"]}, {"tema": "Defeito", "palavras": ["defeito"]}])
    assert {"n_termos", "n_termos_variantes"} <= {p["id"] for p in doc["paineis"]}
    temas = dict((linha[0], linha[2]) for linha in doc["resultado"]["paineis"]["n_termos"]["linhas"])
    assert temas["Nao recebeu"] == pytest.approx(33.3, abs=0.2) and temas["Defeito"] == pytest.approx(33.3, abs=0.2)


def test_nome_de_orgao_publico_nao_e_dado_pessoal(tmp_path):
    path = tmp_path / "cartao.csv"
    linhas = ["NOME ÓRGÃO SUPERIOR;NOME UNIDADE GESTORA;NOME PORTADOR;VALOR TRANSAÇÃO"] + [f"Ministerio {i % 3};Unidade {i % 7};Pessoa Sintetica {i};{i},50" for i in range(50)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    with open_source(path) as fonte:
        sugestoes = {item["coluna"]: item["sugestao"] for item in detect_personal(fonte)}
    assert sugestoes["NOME ÓRGÃO SUPERIOR"] == "manter" and sugestoes["NOME UNIDADE GESTORA"] == "manter"
    assert sugestoes["NOME PORTADOR"] == "mascarar"


def test_dado_pessoal_em_nome_camelcase():
    # ANEEL: NumCPFCNPJ e NomTitularEmpreendimento passavam sem protecao.
    from safe_analytics.privacy import personal_columns
    achadas = personal_columns(["NumCPFCNPJ", "NomTitularEmpreendimento", "NomAgente", "NomMunicipio", "NomSubEstacao", "SigUF"])
    assert achadas == ["NumCPFCNPJ", "NomTitularEmpreendimento"]


def test_linha_malformada_fica_fora_e_e_contada(tmp_path):
    # ANEEL: uma linha com aspas sem fechar travava a leitura do arquivo inteiro.
    # O erro so aparece na leitura paralela, por isso o arquivo precisa ter dezenas de MB.
    path = tmp_path / "geracao.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        handle.write('"uf";"potencia";"titular"\r\n')
        for i in range(700000):
            if i == 350000:
                handle.write('"RS";"1.0";"EMPRESA X ("APELIDO")"\r\n')
            handle.write(f'"RS";"{i}.5";"Empresa numero {i} LTDA"\r\n')
    with open_source(path, all_text=True) as fonte:
        assert fonte.linhas_defeituosas == 1
        assert fonte.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 700000


def test_correlacao_em_base_grande_repete_o_resultado(tmp_path):
    path = tmp_path / "grande.csv"
    rng = random.Random(5)
    linhas = ["a,b,c"] + [f"{rng.randint(0, 50)},{rng.random():.4f},{rng.randint(0, 9)}" for _ in range(30000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    sql = matrix_sql([('"a"', "a"), ('"b"', "b"), ('"c"', "c")], "TRUE", rows=10_000_000)
    with open_source(path) as fonte:
        primeiro = fonte.con.execute(sql).fetchall()
        assert primeiro and all(fonte.con.execute(sql).fetchall() == primeiro for _ in range(3))


def test_consulta_que_passa_da_memoria_nao_falha(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("a\n1\n", encoding="utf-8")
    with open_source(path, memory_limit="64MB") as fonte:
        total = fonte.con.execute("SELECT count(*) FROM (SELECT range r, hash(range) h FROM range(6000000) ORDER BY h)").fetchone()[0]
    assert total == 6000000


@pytest.fixture
def reservas(tmp_path):
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "reservas.csv"
    linhas = ["reserva_id,hotel,status,cancelada,valor_total,data_venda"]
    for i in range(1200):
        cancelada = int(i % 5 < 2) if i % 2 else int(i % 5 < 1)
        linhas.append(f"{i},{'City' if i % 2 else 'Resort'},{'Canceled' if cancelada else 'Check-Out'},{cancelada},{100 + i % 50},{date(2023, 1, 1) + timedelta(days=i % 600)}")
    path.write_text("\n".join(linhas), encoding="utf-8")
    return service, service.create("Reservas", {"tipo": "arquivo", "caminho": str(path)}, {})


def test_pergunta_sobre_cancelamento_mantem_os_cancelados(reservas):
    service, doc = reservas
    assert "Canceled" in service.get(doc["id"])["negocio"]["perdidos"]
    resposta = service.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "cancelada"}, "grupo": "hotel"})
    taxas = dict(resposta["resultado"]["linhas"])
    assert taxas["City"] == pytest.approx(0.4, abs=0.02) and taxas["Resort"] == pytest.approx(0.2, abs=0.02)
    assert any("Canceled" in item and "mantidos" in item for item in resposta["cuidados"])
    # Outras medidas continuam so com as reservas efetivas.
    valor = service.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "valor_total"}, "grupo": "hotel"})
    assert not any("mantidos" in item for item in valor["cuidados"])


def test_estado_civil_nao_e_regiao(tmp_path):
    # ENEM: TP_ESTADO_CIVIL era tomado como "Estado ou regiao".
    path = tmp_path / "enem.csv"
    linhas = ["TP_ESTADO_CIVIL;SG_UF_PROVA;NU_NOTA_MT"] + [f"{i % 4};{('SP', 'RJ', 'BA')[i % 3]};{400 + i % 300}.5" for i in range(900)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    assert detect_roles(perfil(path)).get("regiao") == "SG_UF_PROVA"


def test_codigo_de_cliente_pseudonimizado_continua_servindo(tmp_path):
    # Online Retail: Customer ID nao era sugerido para protecao. Pseudonimizado, ainda conta clientes.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "itens.csv"
    linhas = ["Invoice,Quantity,InvoiceDate,Price,Customer ID"]
    linhas += [f"{500000 + i // 3},{i % 6 + 1},{date(2023, 1, 1) + timedelta(days=i % 400)} 10:00:00,{(i % 9) + 0.5},{12000 + i % 120}" for i in range(3000)]
    path.write_text("\n".join(linhas), encoding="utf-8")
    sugestoes = {s["coluna"]: s["sugestao"] for s in service.suggest_privacy({"tipo": "arquivo", "caminho": str(path)})}
    assert sugestoes["Customer ID"] == "pseudonimizar"
    doc = service.create("Itens", {"tipo": "arquivo", "caminho": str(path)}, {"Customer ID": "pseudonimizar"})
    assert doc["negocio"]["papeis"]["cliente"] == "customer_id"
    clientes = next(p for p in doc["paineis"] if p["id"] == "n_clientes")
    assert doc["resultado"]["paineis"][clientes["id"]]["linhas"][0][0] > 100
    pessoais = next(i for i in service.checklist(doc["id"])["itens"] if i["id"] == "pessoais")
    assert pessoais["situacao"] == "ok"


def test_libra_esterlina_disponivel(tmp_path):
    # Online Retail: vendas do Reino Unido, em libras. Antes so havia real, dolar e euro.
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "itens.csv"
    linhas = ["Invoice,Quantity,InvoiceDate,Price,Customer ID"]
    linhas += [f"{500000 + i // 3},{i % 6 + 1},{date(2023, 1, 1) + timedelta(days=i % 400)} 10:00:00,{(i % 9) + 0.5},{12000 + i % 120}" for i in range(3000)]
    path.write_text(chr(10).join(linhas), encoding="utf-8")
    doc = service.create("Itens", {"tipo": "arquivo", "caminho": str(path)}, {})
    assert "£" in doc["negocio"]["moedas"]
    doc = service.update_roles(doc["id"], {**doc["negocio"]["papeis"], "_moeda": "£"})
    faturamento = next(p for p in doc["paineis"] if p["id"] == "n_vendas")
    assert doc["negocio"]["moeda"] == "£" and faturamento["visual"]["prefixo"] == "£"


def _excel_duas_abas(path):
    from openpyxl import Workbook
    book = Workbook()
    for index, (title, year) in enumerate((("Year 2009-2010", 2010), ("Year 2010-2011", 2011))):
        sheet = book.active if index == 0 else book.create_sheet()
        sheet.title = title
        sheet.append(["Invoice", "Quantity", "InvoiceDate", "Price", "Country"])
        for i in range(600):
            sheet.append([f"{year}{i // 3:05d}", i % 5 + 1, f"{year}-{i % 12 + 1:02d}-10 10:00:00", 2.5, ("United Kingdom", "France")[i % 2]])
    book.save(path)


def test_todas_as_abas_do_excel_empilhadas(tmp_path):
    # Online Retail: cada aba e um ano. Uma aba so trazia 12 meses dos 25 da base.
    path = tmp_path / "vendas.xlsx"
    _excel_duas_abas(path)
    with open_source(path, sheet="*") as fonte:
        assert fonte.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 1200
    with open_source(path) as fonte:
        assert fonte.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 600


def test_periodo_escolhido_alem_dos_dados_avisa(tmp_path):
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    path = tmp_path / "vendas.xlsx"
    _excel_duas_abas(path)
    doc = service.create("Uma aba", {"tipo": "arquivo", "caminho": str(path)}, {})
    doc = service.set_period(doc["id"], {"inicio": "2010-01", "fim": "2011-12"})
    aviso = next(a for a in doc["negocio"]["avisos_papeis"] if "sem nenhum dado" in a["texto"])
    assert aviso["severidade"] == "critico" and "Todas as abas" in aviso["texto"]
    todas = service.create("Todas", {"tipo": "arquivo", "caminho": str(path), "aba": "*"}, {})
    assert todas["negocio"]["periodo"]["meses"] >= 23  # o ultimo mes so tem o dia 10 e sai como incompleto


def test_valores_extremos_mostram_parte_dos_registros_e_do_total(tmp_path):
    from safe_analytics.insights import suggest_focus
    path = tmp_path / "extremos.csv"
    linhas = ["pedido,quantidade"] + [f"{i},{5000 if i % 50 == 0 else 2 + i % 3}" for i in range(2000)]
    path.write_text(chr(10).join(linhas), encoding="utf-8")
    with open_source(path) as fonte:
        item = next(f for f in suggest_focus(fonte, profile_source(fonte)) if f["tipo"] == "extremos")
        painel = item["paineis"][0]
        linhas = dict(fonte.con.execute(painel["sql"]).fetchall())
    assert linhas["Registros com valor extremo"] == 2.0 and linhas["Parte do total de quantidade"] > 90
    assert painel["visual"]["sufixo"] == "%" and "intervalos interquartis" in painel["visual"]["legenda"]



def test_abas_sobrepostas_avisam_e_duplicadas_saem(tmp_path):
    # Online Retail: as duas abas repetem 1 a 9 de dez/2010. Empilhadas, essas vendas contariam duas vezes.
    from openpyxl import Workbook
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    book = Workbook()
    for index, meses in enumerate(((1, 2, 3), (3, 4, 5))):
        sheet = book.active if index == 0 else book.create_sheet()
        sheet.title = f"Parte {index + 1}"
        sheet.append(["Invoice", "Quantity", "InvoiceDate", "Price"])
        for mes in meses:
            for i in range(100):
                sheet.append([f"{mes}{i:04d}", i % 5 + 1, f"2024-{mes:02d}-{i % 28 + 1:02d} 10:00:00", 2.5])
    path = tmp_path / "vendas.xlsx"
    book.save(path)
    previa = service.preview_source({"tipo": "arquivo", "caminho": str(path), "aba": "*"})
    assert any("se repetem" in aviso and "Remover linhas totalmente duplicadas" in aviso for aviso in previa["avisos"])
    doc = service.create("Sem repeticao", {"tipo": "arquivo", "caminho": str(path), "aba": "*"}, {}, {"remover_duplicatas": True})
    assert doc["resultado"]["perfil"]["linhas"] == 500 and doc["higienizacao_registro"]["duplicatas_removidas"] == 100
