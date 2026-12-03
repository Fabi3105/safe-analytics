"""Higienizacao dos problemas comuns em dados brutos reais. So dados sinteticos."""

import pytest

from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"


def limpar(tmp_path, texto, opcoes=None, nome="bruto.csv", encoding="utf-8"):
    path = tmp_path / nome
    path.write_bytes(texto.encode(encoding))
    source = open_source(path, all_text=True)
    return source, clean_source(source, opcoes)


def tipos(source):
    return {row[0]: row[1] for row in source.con.execute("DESCRIBE dados").fetchall()}


def coluna(log, nome):
    return next(c for c in log["colunas"] if c["final"] == nome)


def test_moeda_percentual_e_negativo_contabil(tmp_path):
    linhas = ["valor;taxa;saldo"] + [f"R$ {i}.234,5{i % 10};{i % 7},5%;({i},00)" if i % 3 == 0 else f"R$ {i},00;{i % 7}%;{i}.000,00-" for i in range(1, 41)]
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        kinds = tipos(source)
        assert all(kinds[name].startswith("DECIMAL") for name in ("valor", "taxa", "saldo"))
        assert source.con.execute("SELECT count(*) FROM dados WHERE saldo < 0").fetchone()[0] == 40
        assert source.con.execute("SELECT min(valor) FROM dados").fetchone()[0] > 0
        assert float(source.con.execute("SELECT max(taxa) FROM dados").fetchone()[0]) == pytest.approx(6.5)
        assert coluna(log, "valor").get("simbolos") and "moeda" in coluna(log, "valor")["observacao"]
        assert "R$" not in str(log)


def test_poucos_valores_sem_numero_nao_impedem_a_conversao(tmp_path):
    linhas = ["quantidade;data_pedido"] + [f"{i};{1 + i % 28:02d}/03/2024" for i in range(1, 400)] + ["erro;31/02/2024"]
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        kinds = tipos(source)
        assert kinds["quantidade"] == "BIGINT" and kinds["data_pedido"] == "DATE"
        assert coluna(log, "quantidade")["anulados"] == 1 and coluna(log, "data_pedido")["anulados"] == 1
        assert "inexistente" in coluna(log, "data_pedido")["observacao"]
    # Sem a tolerancia, a regra antiga vale: a coluna inteira fica como texto.
    source, _log = limpar(tmp_path, "\n".join(linhas) + "\n", {"tolerar_valores_invalidos": False}, nome="estrito.csv")
    with source:
        assert tipos(source)["quantidade"] == "VARCHAR"


def test_muitos_valores_invalidos_ou_codigos_continuam_texto(tmp_path):
    # 10% sem numero: e uma coluna mista, nao um erro de digitacao.
    linhas = ["v;codigo"] + [f"{i};{i}" for i in range(90)] + [f"x;A{i}" for i in range(10)]
    source, _log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert tipos(source) == {"v": "VARCHAR", "codigo": "VARCHAR"}


def test_formatos_de_data_novos_e_misturados(tmp_path):
    linhas = ["dt_compra;data_entrega;data_misturada;codigo_produto"]
    for i in range(1, 61):
        dia = 1 + i % 28
        misturada = f"2024-04-{dia:02d}" if i % 2 else f"{dia:02d}/04/2024"
        linhas.append(f"202405{dia:02d};2024/06/{dia:02d};{misturada};202405{dia:02d}")
    source, _log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        kinds = tipos(source)
        assert kinds["dt_compra"] == "DATE" and kinds["data_entrega"] == "DATE" and kinds["data_misturada"] == "DATE"
        # Mesmo formato, mas o nome nao diz que e data: continua numero.
        assert kinds["codigo_produto"] == "BIGINT"
        assert source.con.execute("SELECT count(data_misturada), min(data_misturada) FROM dados").fetchone()[0] == 60


def test_datas_sentinela_viram_ausentes(tmp_path):
    linhas = ["nascimento"] + [f"{1 + i % 28:02d}/05/19{50 + i % 40}" for i in range(50)] + ["01/01/1900", "31/12/9999"]
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert source.con.execute("SELECT count(nascimento), min(year(nascimento)) FROM dados").fetchone() == (50, 1950)
        assert coluna(log, "nascimento")["sentinelas"] == 2 and log["datas_sentinela"] == 2


def test_grafias_acentos_e_espacos_invisiveis(tmp_path):
    cidades = ["São Paulo"] * 30 + ["SAO PAULO"] * 5 + ["sao  paulo"] * 3 + ["Rio de Janeiro"] * 20 + [" Rio de Janeiro"] * 2
    texto = "cidade;uf\n" + "\n".join(f"{c};{'SP' if 'aulo' in c.lower() or 'AULO' in c else 'rj'}" for c in cidades) + "\nSÃ£o Paulo;SP\n"
    source, log = limpar(tmp_path, texto)
    with source:
        grupos = dict(source.con.execute("SELECT cidade, count(*) FROM dados GROUP BY 1").fetchall())
        assert grupos == {"São Paulo": 39, "Rio de Janeiro": 22}
        # Duas grafias da UF: "rj" vira "RJ"? Nao: "rj" e a mais frequente entre as variantes dela.
        assert set(dict(source.con.execute("SELECT uf, count(*) FROM dados GROUP BY 1").fetchall())) == {"SP", "rj"}
        assert log["acentos_corrigidos"] == 1 and coluna(log, "cidade")["grafias"] == 8
        assert "Paulo" not in str(log)


def test_grafias_com_frequencia_parecida_nao_sao_unificadas(tmp_path):
    # Duas grafias quase empatadas podem ser coisas diferentes: o programa nao escolhe sozinho.
    linhas = ["municipio"] + ["Itaú"] * 30 + ["Itau"] * 25 + ["Outra"] * 40
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert len(source.con.execute("SELECT DISTINCT municipio FROM dados").fetchall()) == 3 and "grafias" not in coluna(log, "municipio")


def test_municipios_que_so_diferem_no_acento_nao_sao_unificados(tmp_path):
    # Visto no TSE: GOIANA (PE) e GOIANÁ (MG), IPIRÁ (BA) e IPIRA (SC) sao municipios diferentes.
    linhas = ["nm_municipio;sg_uf"] + ["GOIANA;PE"] * 60 + ["GOIANÁ;MG"] * 5 + ["IPIRÁ;BA"] * 50 + ["IPIRA;SC"] * 4
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert len(source.con.execute("SELECT DISTINCT nm_municipio FROM dados").fetchall()) == 4 and "grafias" not in coluna(log, "nm_municipio")


def test_codigos_e_nomes_de_pessoas_nao_sao_unificados(tmp_path):
    # Visto no Varejo: 85123A e 85123a sao codigos de produto; nomes iguais podem ser pessoas diferentes.
    linhas = ["stock_code;nome_portador;loja"] + [f"85123A;JOSE SILVA;Centro" for _ in range(40)] + ["85123a;Jose Silva;CENTRO"] * 3
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert "grafias" not in coluna(log, "stock_code") and "grafias" not in coluna(log, "nome_portador")
        assert coluna(log, "loja")["grafias"] == 3


def test_grafias_nao_mexem_em_texto_livre_nem_em_identificadores(tmp_path):
    linhas = ["comentario;cpf"] + [f"Comentário número {i} sobre a entrega;{i:011d}" for i in range(60)] + ["COMENTÁRIO NÚMERO 1 SOBRE A ENTREGA;00000000001"]
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert "grafias" not in coluna(log, "comentario") and "grafias" not in coluna(log, "cpf")


def test_linhas_vazias_e_cabecalhos_repetidos(tmp_path):
    bloco = "\n".join(f"{i};Loja {i % 3};{i * 10}" for i in range(20))
    texto = f"pedido;loja;valor\n{bloco}\n;;\n;;\npedido;loja;valor\n{bloco}\n"
    source, log = limpar(tmp_path, texto)
    with source:
        assert log["linhas_vazias_removidas"] == 2 and log["cabecalhos_repetidos_removidos"] == 1
        assert log["linhas_saida"] == 40 and tipos(source)["valor"] == "BIGINT"


def test_placeholders_do_excel(tmp_path):
    linhas = ["valor"] + [str(i) for i in range(30)] + ["#N/D", "#VALOR!", "#DIV/0!", "(em branco)"]
    source, log = limpar(tmp_path, "\n".join(linhas) + "\n")
    with source:
        assert tipos(source)["valor"] == "BIGINT" and coluna(log, "valor")["anulados"] == 4


def test_dossie_concilia_arquivo_sujo(tmp_path):
    """Moeda, linhas vazias, cabecalho repetido, data-sentinela e valor invalido: o dossie fecha com a fonte."""
    linhas = ["pedido;regiao;valor;data_venda"]
    for i in range(300):
        regiao = ["Sul", "Sul", "SUL", "Norte", "Nordeste", "Sul"][i % 6]
        data = "01/01/1900" if i == 7 else f"{1 + i % 28:02d}/{1 + i % 12:02d}/2024"
        valor = "erro" if i == 11 else f"R$ {i}.{i % 1000:03d},{i % 100:02d}"
        linhas.append(f"{i};{regiao};{valor};{data}")
        if i == 150:
            linhas += [";;;", "pedido;regiao;valor;data_venda"]
    path = tmp_path / "vendas_sujas.csv"
    path.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    service.save_identity({"analista": "A", "empresa": "E"})
    try:
        doc = service.create("Sujas", {"tipo": "arquivo", "caminho": str(path)}, {})
        registro = doc["higienizacao_registro"]
        assert registro["linhas_saida"] == 300 and registro["grafias_unificadas"] == 50
        dossie = service.generate_dossier(doc["id"])
        conciliacao = dossie["conciliacao"]
        assert conciliacao["linhas_diferenca"] == 0 and conciliacao["divergentes"] == 0, conciliacao
        valor = next(c for c in conciliacao["colunas"] if c["coluna"] == "valor")
        assert valor["status"] == "Conciliado" and valor["soma_origem"] == pytest.approx(valor["soma_final"])
    finally:
        service.shutdown()
