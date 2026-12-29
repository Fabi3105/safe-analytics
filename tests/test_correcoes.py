"""Correcoes do analista por regra e navegacao pelos registros. So dados sinteticos."""

import copy
import csv

import pytest
from fastapi.testclient import TestClient

import recorte_sem_campo_variavel as recorte
from safe_analytics.correcoes import RuleError
from safe_analytics.server import create_app
from safe_analytics.service import Service
from safe_analytics.vault import Vault

FRASE = "frase-de-teste-123"
LOJAS = ["Loja Centro", "Loja Norte", "Loja Sul", "Loja Ctr"]


def gravar(caminho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["pedido", "loja", "situacao", "valor", "cpf", "data_venda"])
        writer.writerows(linhas)
    return caminho


def vendas(caminho, n=240, extra=()):
    linhas = []
    for i in range(n):
        situacao = "teste" if i % 40 == 0 else "cortesia" if i % 15 == 0 else "normal"
        linhas.append([1000 + i, LOJAS[i % 4], situacao, f"{100 + i % 50}.{i % 100:02d}", f"{i:011d}", f"2024-{1 + i % 12:02d}-{1 + i % 27:02d}"])
    return gravar(caminho, linhas + list(extra))


@pytest.fixture()
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    service.save_identity({"analista": "A", "empresa": "E"})
    yield service
    service.shutdown()


def contar(servico, doc_id, filtros):
    return servico.browse(doc_id, filtros)["total"]


# Os valores da base que o registro de correcoes NAO pode carregar: o nome de loja trocado, a
# situacao usada em condicao e a chave do registro corrigido. Um por tipo de regra, de proposito.
VALORES_DA_BASE = ("Ctr", "cortesia", "1001")

# Quantas ocorrencias de campo que varia o recorte tira do registro de correcoes: o `id` de cada uma
# das quatro regras, e so ele. O numero e MEDIDO -- ele sai da comparacao de duas aplicacoes da mesma
# regra, nao de uma lista de nomes de campo --, e ele entra na asercao porque recorte que nao casa com
# nada passa sobre o texto inteiro e recorte que casa com demais cega a agulha. Campo novo que varie
# no registro muda este numero e para o caso para alguem olhar, que e o ponto.
CAMPOS_QUE_VARIAM_NO_REGISTRO = 4

REGRAS = [
    {"tipo": "trocar", "coluna": "loja", "pares": [{"de": "Loja Ctr", "para": "Loja Centro"}]},
    {"tipo": "definir", "coluna": "valor", "valor": "0", "condicoes": [{"coluna": "situacao", "op": "=", "valor": "cortesia"}]},
    {"tipo": "registro", "coluna": "valor", "valor": "999.5", "chave": [{"coluna": "pedido", "valor": "1001"}]},
    {"tipo": "excluir", "condicoes": [{"coluna": "situacao", "op": "=", "valor": "teste"}]},
]


def test_regras_corrigem_a_base_e_o_dossie_concilia(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {"cpf": "pseudonimizar"})
    novo = servico.update_corrections(doc["id"], REGRAS, "Loja Ctr é a mesma loja; pedidos de teste não são vendas")
    log = novo["higienizacao_registro"]["correcoes"]
    assert [r["afetados"] for r in log["regras"]] == [60, 14, 1, 6]
    assert log["linhas_excluidas"] == 6 and log["valores_alterados"] == 75 and log["sem_efeito"] == 0
    assert novo["resultado"]["perfil"]["linhas"] == 234
    assert contar(servico, doc["id"], [{"coluna": "loja", "op": "=", "valor": "Loja Ctr"}]) == 0
    assert contar(servico, doc["id"], [{"coluna": "loja", "op": "=", "valor": "Loja Centro"}]) == 114, "120 menos os 6 pedidos de teste excluidos"
    assert contar(servico, doc["id"], [{"coluna": "valor", "op": "=", "valor": "999.5"}]) == 1
    # A MESMA REGRA DA SEMPRE O MESMO RESULTADO -- e a segunda aplicacao e tambem a SEGUNDA
    # OBSERVACAO de que o recorte precisa. Ela ficava no fim do caso; subiu para ca porque e dela
    # que sai, derivado, QUAIS CAMPOS DO REGISTRO VARIAM entre duas execucoes. Nenhum nome de campo
    # e escrito aqui: a estrutura declara o que nela varia por ser observada duas vezes.
    de_novo = servico.update_corrections(doc["id"], REGRAS)
    assert de_novo["resultado"]["fonte_hash"] == novo["resultado"]["fonte_hash"]
    # O registro guarda o que a regra faz, sem os valores. A conferencia se faz sobre o RECORTE do
    # registro -- a estrutura sem os campos que variam --, e nao sobre o texto inteiro: `str(log)`
    # carrega tambem o id sorteado de cada regra, e `1001` e hexadecimal, entao o texto inteiro dizia
    # sim ou nao conforme o sorteio. `acertos` e a prova de que o recorte CASOU com as quatro regras;
    # sem ele, um par de observacoes errado faria a conferencia voltar a passar sobre o texto inteiro,
    # verde e cega -- e um recorte LARGO demais daria contagem maior e reprovaria tambem.
    variaveis = recorte.valores_que_variam(log, de_novo["higienizacao_registro"]["correcoes"])
    sobraram, acertos = recorte.valores_que_sobraram(log, variaveis, VALORES_DA_BASE)
    assert (sobraram, acertos) == ([], CAMPOS_QUE_VARIAM_NO_REGISTRO), (
        f"valor(es) da base que sobraram no registro: {sobraram}; ocorrencias de campo que varia "
        f"tiradas do recorte: {acertos}, e o registro tem {CAMPOS_QUE_VARIAM_NO_REGISTRO} (o id de "
        "cada uma das quatro regras)"
    )
    dossie = servico.generate_dossier(doc["id"])
    conciliacao = dossie["conciliacao"]
    assert conciliacao["linhas_diferenca"] == 0 and conciliacao["divergentes"] == 0 and conciliacao["linhas_excluidas_correcao"] == 6
    status = {c["coluna"]: c["status"] for c in conciliacao["colunas"]}
    assert status["valor"] == "Explicado por correção"
    eventos = (tmp_path / "workspace" / "auditoria.jsonl").read_text(encoding="utf-8")
    assert "correcoes_alteradas" in eventos and "Ctr" not in eventos and "cortesia" not in eventos


# O `id` de cada regra e SORTEADO por `correcoes.clean` com `uuid.uuid4().hex[:10]` -- dez caracteres
# do alfabeto hexadecimal minusculo --, e a mesma funcao aceita um id que ja venha pronto na regra.
# Forcar o id aqui NAO mexe no gerador do produto: toda regra que chega sem id continua sorteando o
# dela. O id abaixo carrega `1001` de proposito, que e um dos valores da base que o caso de cima
# afirma nao ter sobrado no registro -- e `1001` e hexadecimal, entao o sorteio pode produzi-lo.
ID_FORCADO_COM_A_AGULHA = "ab1001cdef"


def test_com_o_id_sorteado_contendo_a_agulha_a_conferencia_do_registro_nao_muda(servico, tmp_path):
    """CARACTERIZACAO INVERTIDA: com o sorteio forcado contra o caso, a conferencia passa assim mesmo.

    `test_regras_corrigem_a_base_e_o_dossie_concilia` afirmava `"1001" not in str(log)`. A afirmacao
    que ele QUER fazer e "o valor 1001 da coluna pedido nao sobrou no registro depois da correcao".
    A que ele FAZIA era sobre o texto inteiro do registro, e esse texto carrega tambem o id sorteado
    de cada regra. Medido no gerador de verdade (`uuid.uuid4().hex[:10]`, agulha `1001`):
    117422593/1099511627776 por id, 1 em 9364; com as quatro regras do caso, 1 em 2341 execucoes
    reprovavam sem que nada do produto tivesse mudado. Das tres agulhas daquela linha so `1001`
    alcanca o sorteio: `Ctr` tem maiuscula e `t`/`r`, `cortesia` tem `o`/`r`/`s`/`i`, e nada disso e
    hexadecimal.

    O COMMIT ANTERIOR afirmou aqui o comportamento de HOJE -- que o texto inteiro CONTEM a agulha --
    e este inverte a afirmacao: sobre o RECORTE do registro, nenhum valor da base sobra. O id forcado
    nao vem de um gerador previsivel: `correcoes.clean` aceita id que ja chegue na regra, e o
    gerador do produto continua sorteando para toda regra que chega sem id. Nao ha `xfail` em
    nenhuma das duas voltas: `xfail` registraria "sabemos que falha" sem dizer o que falha, e viraria
    verde sozinho no dia em que qualquer outra coisa mudasse o texto do registro.

    E a ultima conferencia e a que mede que o conserto NAO foi mudar o produto: o texto inteiro
    continua carregando a agulha, e e so a CONFERENCIA que deixou de ser feita sobre ele.
    """
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {"cpf": "pseudonimizar"})
    regras = [{**REGRAS[0], "id": ID_FORCADO_COM_A_AGULHA}, *REGRAS[1:]]
    novo = servico.update_corrections(doc["id"], regras, "Loja Ctr é a mesma loja")
    log = novo["higienizacao_registro"]["correcoes"]
    # A premissa, medida e nao suposta: o id forcado chegou ao registro, e as outras tres regras
    # continuaram sorteando o delas. Sem esta linha o caso abaixo poderia estar medindo outra coisa.
    ids = [regra["id"] for regra in log["regras"]]
    assert ids[0] == ID_FORCADO_COM_A_AGULHA, f"o id forcado nao chegou ao registro: {ids}"
    assert len(set(ids)) == 4 and all(len(item) == 10 for item in ids[1:]), (
        f"as outras tres regras deveriam ter id sorteado de dez caracteres: {ids}"
    )
    assert [r["afetados"] for r in log["regras"]] == [60, 14, 1, 6], "forcar o id nao muda o que a regra faz"
    # A SEGUNDA OBSERVACAO, com a regra chegando SEM id: e dela que sai, derivado, quais campos do
    # registro variam. O par e legitimo porque as duas observacoes sao a mesma operacao sobre a mesma
    # base -- forcar o id e aparato do caso, nao propriedade do campo, e o campo `id` continua sendo
    # o que varia entre duas execucoes de verdade.
    referencia = servico.update_corrections(doc["id"], REGRAS)
    variaveis = recorte.valores_que_variam(log, referencia["higienizacao_registro"]["correcoes"])
    # A AFIRMACAO INVERTIDA: sobre o recorte, com o sorteio forcado contra o caso, nada sobra.
    sobraram, acertos = recorte.valores_que_sobraram(log, variaveis, VALORES_DA_BASE)
    assert (sobraram, acertos) == ([], CAMPOS_QUE_VARIAM_NO_REGISTRO), (
        f"valor(es) da base que sobraram no recorte do registro: {sobraram}; ocorrencias tiradas: "
        f"{acertos}. Com o id forcado a conter a agulha, e o recorte que faz o caso nao depender dela"
    )
    # E O QUE MUDOU FOI A CONFERENCIA, NAO O PRODUTO: desligando o recorte (conjunto vazio), o mesmo
    # instrumento acusa `1001` sobre o mesmo registro -- que e exatamente o que a conferencia antiga
    # fazia, e por isso ela REPROVAVA nesta cena.
    sem_recorte, nenhum = recorte.valores_que_sobraram(log, (), VALORES_DA_BASE)
    assert (sem_recorte, nenhum) == (["1001"], 0), (
        f"sem o recorte, a conferencia antiga deveria acusar a agulha que o id carrega: {sem_recorte}"
    )


# Cinco posicoes DIFERENTES da estrutura do registro em que um valor da base pode vazar, cada uma com
# o valor que tem de ser acusado. A lista existe porque uma cena so provaria que o recorte olha UM
# campo: o que ele tem de fazer e percorrer a estrutura inteira, folha e chave.
CENAS_DE_VAZAMENTO = (
    ("dentro da descricao da regra, no meio de uma frase",
     lambda log: log["regras"][0].update(descricao=log["regras"][0]["descricao"] + " (de Loja Ctr para Loja Centro)"),
     "Ctr"),
    ("como folha propria de um campo novo da regra",
     lambda log: log["regras"][2].update(chave_usada="1001"),
     "1001"),
    ("dentro da lista de colunas tocadas",
     lambda log: log["colunas"].append("cortesia"),
     "cortesia"),
    ("como CHAVE de um dicionario novo, e nao como valor",
     lambda log: log.update(por_situacao={"cortesia": 14}),
     "cortesia"),
    ("numa condicao aninhada que o registro passasse a copiar da regra",
     lambda log: log["regras"][1].update(condicoes=[{"coluna": "situacao", "op": "=", "valor": "cortesia"}]),
     "cortesia"),
)


def test_a_conferencia_do_registro_ainda_acusa_valor_da_base_que_vaza(servico, tmp_path):
    """O CONTROLE POSITIVO do conserto: o recorte nao pode ABSOLVER o que a conferencia acusa.

    Tirar o ruido do sorteio e metade do trabalho; a outra metade e provar que a conferencia
    continua reprovando quando o registro de verdade passa a carregar valor da base. Sem este caso o
    conserto viraria instrumento que casa com qualquer produto -- e foi exatamente esse o achado que
    abriu o item 69 desta serie.

    A cena e DIRIGIDA sobre o registro de verdade: o caso roda a correcao inteira, pega o registro
    que o produto gravou e planta o vazamento em cinco posicoes diferentes da estrutura, uma de cada
    vez, sobre uma copia. Em todas as cinco a conferencia tem de acusar E o recorte tem de continuar
    casando com as quatro regras -- um recorte que parasse de casar tambem acusaria, pelo motivo
    errado, e a contagem e o que separa um caso do outro.
    """
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {"cpf": "pseudonimizar"})
    novo = servico.update_corrections(doc["id"], REGRAS, "Loja Ctr é a mesma loja")
    log = novo["higienizacao_registro"]["correcoes"]
    outra = servico.update_corrections(doc["id"], REGRAS)
    variaveis = recorte.valores_que_variam(log, outra["higienizacao_registro"]["correcoes"])
    # A premissa: no registro que o produto grava de verdade, nada sobra.
    assert recorte.valores_que_sobraram(log, variaveis, VALORES_DA_BASE) == ([], CAMPOS_QUE_VARIAM_NO_REGISTRO), (
        "a premissa da cena nao vale"
    )
    for onde, plantar, esperado in CENAS_DE_VAZAMENTO:
        vazado = copy.deepcopy(log)
        plantar(vazado)
        sobraram, acertos = recorte.valores_que_sobraram(vazado, variaveis, VALORES_DA_BASE)
        assert acertos == CAMPOS_QUE_VARIAM_NO_REGISTRO, (
            f"{onde}: o recorte deixou de casar com as quatro regras ({acertos}) -- esta cena "
            "passaria a acusar pelo motivo errado"
        )
        assert esperado in sobraram, (
            f"{onde}: o valor {esperado!r} da base vazou para o registro e a conferencia NAO acusou. "
            f"Sobraram: {sobraram}. O recorte esta largo demais e absolve o que existe para acusar."
        )


def test_regra_invalida_nao_estraga_as_anteriores(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {"cpf": "pseudonimizar"})
    servico.update_corrections(doc["id"], REGRAS[:1])
    ruins = [
        ({"tipo": "definir", "coluna": "valor", "valor": "abc", "condicoes": [{"coluna": "situacao", "op": "=", "valor": "cortesia"}]}, "não serve"),
        ({"tipo": "registro", "coluna": "valor", "valor": "1", "chave": [{"coluna": "loja", "valor": "Loja Sul"}]}, "acha 60 registros"),
        ({"tipo": "trocar", "coluna": "cpf", "pares": [{"de": "x", "para": "y"}]}, "protegida"),
        ({"tipo": "excluir", "condicoes": [{"coluna": "nao_existe", "op": "vazio"}]}, "não existe"),
    ]
    for regra, motivo in ruins:
        with pytest.raises(RuleError, match=motivo):
            servico.update_corrections(doc["id"], [*REGRAS[:1], regra])
    atual = servico.get(doc["id"])
    assert len(atual["correcoes"]) == 1 and atual["higienizacao_registro"]["correcoes"]["regras"][0]["afetados"] == 60
    for forma in ([{"tipo": "apagar"}], [{"tipo": "excluir", "condicoes": []}], [{"tipo": "trocar", "coluna": "loja", "pares": []}]):
        with pytest.raises(RuleError):
            servico.update_corrections(doc["id"], forma)


def test_regra_inativa_e_regra_sem_efeito(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    regras = [{**REGRAS[3], "ativa": False}, {"tipo": "trocar", "coluna": "loja", "pares": [{"de": "Loja Oeste", "para": "Loja Sul"}]}]
    novo = servico.update_corrections(doc["id"], regras)
    log = novo["higienizacao_registro"]["correcoes"]
    assert novo["resultado"]["perfil"]["linhas"] == 240 and log["sem_efeito"] == 1 and not log["regras"][0]["ativa"]


def test_atualizacao_com_dados_novos_avisa_regras_sem_efeito_e_nao_para(servico, tmp_path):
    caminho = vendas(tmp_path / "v.csv")
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(caminho)}, {})
    servico.update_corrections(doc["id"], REGRAS)
    # Mes seguinte: a loja foi corrigida na origem e o pedido 1001 aparece duas vezes.
    linhas = [[2000 + i, LOJAS[i % 3], "normal", "10.00", f"{i:011d}", "2024-02-01"] for i in range(200)] + [[1001, "Loja Sul", "normal", "1.00", "1", "2024-02-02"]] * 2
    gravar(caminho, linhas)
    resultado = servico.guided_update(doc["id"])
    aviso = resultado["atualizacao_guiada"]["correcoes"]
    assert aviso["regras"] == 4 and len(aviso["sem_efeito"]) == 3 and len(aviso["com_erro"]) == 1
    assert "acha 2 registros" in aviso["com_erro"][0]
    # Mesma forma do registro de correcoes, mesma conferencia: o aviso tambem e conferido sobre o
    # RECORTE. Hoje ele nao carrega id de regra nenhum, e `acertos == 0` e a MEDIDA disso, nao uma
    # suposicao -- no dia em que o aviso passar a carregar o id, este numero muda e o caso para
    # para alguem olhar, em vez de voltar a decidir no sorteio.
    de_novo = servico.guided_update(doc["id"])["atualizacao_guiada"]["correcoes"]
    variaveis = recorte.valores_que_variam(aviso, de_novo)
    sobraram, acertos = recorte.valores_que_sobraram(aviso, variaveis, VALORES_DA_BASE)
    assert (sobraram, acertos) == ([], 0), (
        f"valor(es) da base que sobraram no aviso: {sobraram}; folhas de id trocadas: {acertos} "
        "(o aviso nao carrega id de regra: se passou a carregar, a conferencia precisa do recorte "
        "com a contagem nova)"
    )
    assert resultado["resultado"]["perfil"]["linhas"] == 202


def test_navegar_filtrar_ordenar_e_listar_valores(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {"cpf": "pseudonimizar"})
    pagina = servico.browse(doc["id"], [{"coluna": "loja", "op": "contem", "valor": "ctr"}], {"coluna": "pedido", "desc": True})
    nomes = [c["nome"] for c in pagina["colunas"]]
    assert pagina["total"] == 60 and len(pagina["linhas"]) == 60
    assert pagina["linhas"][0][nomes.index("pedido")] == "1239"
    assert "pedido" in pagina["chaves"] and "cpf" not in pagina["chaves"]
    assert next(c for c in pagina["colunas"] if c["nome"] == "cpf")["protegida"]
    tudo = servico.browse(doc["id"], None, None, 2)
    assert tudo["total"] == 240 and len(tudo["linhas"]) == 40 and tudo["pagina"] == 2
    valores = servico.column_values(doc["id"], "loja")
    assert valores["distintos"] == 4 and {v["valor"] for v in valores["valores"]} == set(LOJAS)
    assert servico.column_values(doc["id"], "loja", "nor")["valores"] == [{"valor": "Loja Norte", "registros": 60}]
    with pytest.raises(ValueError):
        servico.column_values(doc["id"], "nao_existe")


def test_rotas_devolvem_o_motivo_da_regra(servico, tmp_path):
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    cliente = TestClient(create_app(servico, "token", 1), headers={"origin": "http://testserver"})
    cliente.get("/entrar?t=token", follow_redirects=False)
    resposta = cliente.post(f"/api/analises/{doc['id']}/registros", json={"filtros": [{"coluna": "situacao", "op": "=", "valor": "teste"}], "pagina": 0})
    assert resposta.status_code == 200 and resposta.json()["total"] == 6
    ruim = {"tipo": "registro", "coluna": "valor", "valor": "1", "chave": [{"coluna": "loja", "valor": "Loja Sul"}]}
    resposta = cliente.put(f"/api/analises/{doc['id']}/correcoes", json={"regras": [ruim]})
    assert resposta.status_code == 400 and "acha 60 registros" in resposta.json()["detail"]
    resposta = cliente.put(f"/api/analises/{doc['id']}/correcoes", json={"regras": REGRAS[:1], "justificativa": "Mesma loja"})
    assert resposta.status_code == 200 and resposta.json()["higienizacao_registro"]["correcoes"]["valores_alterados"] == 60
    resposta = cliente.post(f"/api/analises/{doc['id']}/valores-coluna", json={"coluna": "loja"})
    assert resposta.status_code == 200 and resposta.json()["distintos"] == 3


def test_relatorio_resume_as_correcoes_sem_valores(servico, tmp_path):
    from safe_analytics.report import _summary_lines

    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": str(vendas(tmp_path / "v.csv"))}, {})
    servico.update_corrections(doc["id"], REGRAS, "Pedidos de teste")
    linhas = _summary_lines(servico._load(doc["id"]))
    linha = next(item for item in linhas if item.startswith("Correções do analista"))
    assert "4 regra(s) ativa(s)" in linha and "6 registros excluídos" in linha and "Ctr" not in linha
