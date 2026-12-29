"""Identidade de auditoria e o codigo; rotulo e so texto. O teste que mede isso e a mutacao.

"Todos os testes passam" mede o proxy. O que mede o passo 4 do roteiro de i18n e trocar o TEXTO de
dois rotulos no mapa e exigir que nada mude: o parecer, os pontos, as contagens, a ordenacao e o
paragrafo de diagnostico do PDF e do Word continuam exatamente os mesmos. Antes do passo 4 essa
troca mudava o parecer -- um painel divergente deixava de bloquear -- e nenhum teste ficava vermelho.

Aqui tambem fica a prova de que ler o cofre nao o reescreve: o dossie congelado da versao 0.22.0,
que nao tem campo `codigo` nenhum, e lido pelo codigo novo, ganha os derivados EM MEMORIA e sai com
o mesmo `sha256`, com o mesmo JSON e com a revisao antiga ainda valendo como atual.
"""

from __future__ import annotations

import copy
import json

import pytest

from safe_analytics import service as servico_mod
from safe_analytics.audit_report import blocks
from safe_analytics.rotulos_auditoria import CHECKLIST, ENUMS, REPRODUCAO, ROTULOS
from safe_analytics.service import _normalizar_dossie
from test_cofre_dossie import DOSSIE_CONGELADO, REVISAO_CONGELADA, congelado
from test_dossie import criar, servico  # noqa: F401  (fixture)

# Os dois rotulos cujo TEXTO a mutacao troca. Um deles e "Divergente", porque e o que decidia se o
# painel bloqueava o parecer e se o paragrafo de diagnostico entrava no documento entregue.
MUTACAO = (("reproducao", "divergente"), ("checklist", "nao_conforme"))
TEXTO_MUTANTE = "ROTULO TROCADO {}"


def _identidade(dossie: dict) -> dict:
    """Tudo o que e decisao no dossie, sem nenhum rotulo: e isto que a troca de texto nao pode mexer."""
    return {
        "parecer": dossie["parecer"]["codigo"],
        "motivos": dossie["parecer"]["motivos"],
        "checklist_codigo": dossie["parecer"]["checklist_codigo"],
        "checklist_gravado": dossie["parecer"]["checklist"],
        "checklist": [(item["area"], item["pergunta"], item["codigo"], item["critico"]) for item in dossie["checklist"]],
        "pontos": [(ponto["codigo"], ponto["ponto"], ponto["evidencia"]) for ponto in dossie["pontos"]],
        "contagem_codigo": dossie["reprodutibilidade"]["contagem_codigo"],
        "contagem_gravada": dossie["reprodutibilidade"]["contagem"],
        "paineis": [(p["id"], p["codigo"], (p.get("diagnostico") or {}).get("codigo")) for p in dossie["reprodutibilidade"]["paineis"]],
        "resultados": [(achado["id"], achado["codigo"]) for achado in dossie["resultados"]],
        "criterios": [(item["criterio"], item["codigo"]) for item in dossie["criterios_analise"]],
        "aptidao": dossie["aptidao"]["codigo"],
        "achados_relevantes": dossie["parecer"]["achados_relevantes"],
        "reproduzidos": dossie["parecer"]["reproduzidos"],
    }


def _paragrafos_de_diagnostico(dossie: dict) -> list[str]:
    titulos = [p["titulo"] for p in dossie["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
    return [bloco[1] for bloco in blocks(dossie) if bloco[0] == "p" and any(titulo in bloco[1] for titulo in titulos)]


def _plano(valor, prefixo: str = "") -> dict:
    """Todo campo folha do dossie, por caminho: serve para comparar dois dossies campo a campo."""
    if isinstance(valor, dict):
        return {chave: item for nome, dentro in valor.items() for chave, item in _plano(dentro, f"{prefixo}{nome}.").items()}
    if isinstance(valor, list):
        return {chave: item for i, dentro in enumerate(valor) for chave, item in _plano(dentro, f"{prefixo}{i}.").items()}
    return {prefixo.rstrip("."): valor}


def _adulterar(service, doc_id: str) -> None:
    salvo = service.vault.read_json(f"analises/{doc_id}")
    salvo["resultado"]["paineis"]["p_total"]["linhas"] = [[1]]
    service.vault.write_json(f"analises/{doc_id}", salvo)


def test_trocar_a_redacao_de_dois_rotulos_nao_muda_nada(servico, monkeypatch):
    """A mutacao que mede o passo 4: texto novo, comportamento igual ao ultimo detalhe."""
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    antes = service.generate_dossier(doc["id"])
    assert antes["parecer"]["codigo"] == "nao_apta", "sem painel divergente a mutacao mediria vazio"
    assert _paragrafos_de_diagnostico(antes), "o paragrafo de diagnostico precisa existir ANTES da troca"
    identidade_antes = _identidade(antes)

    for enum, codigo in MUTACAO:
        monkeypatch.setitem(ENUMS[enum], codigo, TEXTO_MUTANTE.format(codigo))
    depois = service.generate_dossier(doc["id"])

    # A mutacao tem de ter pegado: senao este teste nao mediria nada.
    assert depois["reprodutibilidade"]["paineis"] != antes["reprodutibilidade"]["paineis"]
    mutantes = {TEXTO_MUTANTE.format(codigo) for _, codigo in MUTACAO}
    assert mutantes & {p["status"] for p in depois["reprodutibilidade"]["paineis"]} | {i["status"] for i in depois["checklist"]}

    assert _identidade(depois) == identidade_antes, "trocar o texto de um rotulo mudou o comportamento do dossie"
    assert len(_paragrafos_de_diagnostico(depois)) == len(_paragrafos_de_diagnostico(antes))
    # O paragrafo continua trazendo a correcao, que e o que o auditor usa.
    diagnostico = next(p["diagnostico"] for p in depois["reprodutibilidade"]["paineis"] if p.get("diagnostico"))
    assert any(diagnostico["correcao"] in texto for texto in _paragrafos_de_diagnostico(depois))


def test_a_ordem_dos_achados_e_dos_pontos_sai_do_codigo(servico):
    """Ordenar por rotulo quebraria em qualquer idioma; a ordem vem da declaracao do enum."""
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])

    ordem_relevancia = tuple(ENUMS["relevancia"])
    escolhidos = [achado["escolhido"] for achado in dossie["resultados"]]
    assert escolhidos == sorted(escolhidos, reverse=True), "achado escolhido tem de vir antes"
    posicoes = [ordem_relevancia.index(achado["codigo"]) for achado in dossie["resultados"] if achado["escolhido"]] or \
               [ordem_relevancia.index(achado["codigo"]) for achado in dossie["resultados"]]
    assert posicoes == sorted(posicoes), f"relevancia fora de ordem: {posicoes}"

    ordem_severidade = tuple(ENUMS["severidade"])
    graus = [ordem_severidade.index(ponto["codigo"]) for ponto in dossie["pontos"]]
    assert graus == sorted(graus), f"severidade fora de ordem: {graus}"


def test_todo_campo_de_enum_do_dossie_novo_tem_codigo_e_rotulo_do_mapa(servico):
    """Nenhum campo de enum sai do dossie sem codigo, e todo rotulo sai do mapa."""
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])
    pares = [
        ("situacao", dossie["parecer"]["codigo"], dossie["parecer"]["situacao"]),
        ("faixa", dossie["aptidao"]["codigo"], dossie["aptidao"]["faixa"]),
        *[("checklist", item["codigo"], item["status"]) for item in dossie["checklist"]],
        *[("severidade", ponto["codigo"], ponto["severidade"]) for ponto in dossie["pontos"]],
        *[("avaliacao", item["codigo"], item["avaliacao"]) for item in dossie["criterios_analise"]],
        *[("relevancia", achado["codigo"], achado["relevancia"]) for achado in dossie["resultados"]],
        *[("reproducao", painel["codigo"], painel["status"]) for painel in dossie["reprodutibilidade"]["paineis"]],
    ]
    assert pares
    erros = [f"{enum}: codigo {codigo!r} com rotulo {rotulo!r}" for enum, codigo, rotulo in pares
             if ENUMS[enum].get(codigo) != rotulo]
    assert not erros, "campo de enum com codigo e rotulo que nao se correspondem no mapa:\n" + "\n".join(erros)


def test_ler_o_dossie_congelado_nao_reescreve_nem_um_byte():
    """Aceite (c): derivado em memoria, `sha256` intocado, JSON do arquivo igual ao do disco."""
    bruto = DOSSIE_CONGELADO.read_text(encoding="utf-8")
    gravado = json.loads(bruto)
    lido = _normalizar_dossie(copy.deepcopy(gravado))

    assert lido["sha256"] == gravado["sha256"], "o normalizador nao pode recalcular o hash"
    assert DOSSIE_CONGELADO.read_text(encoding="utf-8") == bruto, "a leitura mexeu no arquivo"

    # O que o normalizador acrescentou: so campo novo. Nenhum campo que ja estava gravado pode ter
    # mudado de valor, e nenhum pode ter desaparecido -- o dossie e a evidencia do auditor.
    antes, depois = _plano(gravado), _plano(lido)
    mudados = {chave: (valor, depois.get(chave)) for chave, valor in antes.items() if depois.get(chave) != valor}
    assert not mudados, f"o normalizador alterou campo ja gravado: {mudados}"
    acrescentados = sorted(set(depois) - set(antes))
    assert acrescentados, "o normalizador nao acrescentou nada e os testes abaixo mediriam vazio"


def test_o_dossie_congelado_ganha_os_derivados_em_memoria():
    """Aceite (c): `codigo` por painel, `contagem_codigo` e `checklist_codigo` aparecem na leitura."""
    gravado = congelado()
    assert "contagem_codigo" not in gravado["reprodutibilidade"], "a fixture nao e mais a de antes do passo 4"
    assert "checklist_codigo" not in gravado["parecer"]
    lido = _normalizar_dossie(gravado)

    assert lido["parecer"]["codigo"] == "nao_apta"
    assert lido["reprodutibilidade"]["contagem_codigo"] == {
        "reproduzido": lido["reprodutibilidade"]["contagem"]["Reproduzido"],
        "divergente": lido["reprodutibilidade"]["contagem"]["Divergente"],
        "fonte_alterada": lido["reprodutibilidade"]["contagem"]["Fonte alterada"],
        "com_erro": lido["reprodutibilidade"]["contagem"]["Com erro"],
    }
    assert sum(lido["parecer"]["checklist_codigo"].values()) == len(lido["checklist"])
    assert set(lido["parecer"]["checklist_codigo"]) == set(CHECKLIST)
    assert all(painel["codigo"] in REPRODUCAO for painel in lido["reprodutibilidade"]["paineis"])
    assert all(item["codigo"] in CHECKLIST for item in lido["checklist"])
    assert all(ponto["codigo"] in ENUMS["severidade"] for ponto in lido["pontos"])
    assert all(item["codigo"] in ENUMS["avaliacao"] for item in lido["criterios_analise"])
    assert all(achado["codigo"] in ENUMS["relevancia"] for achado in lido["resultados"])
    assert lido["aptidao"]["codigo"] in ENUMS["faixa"]


def test_o_pdf_do_dossie_congelado_ainda_sai_com_o_diagnostico():
    """O caminho de entrega le o dossie antigo normalizado, e o paragrafo continua la."""
    lido = _normalizar_dossie(congelado())
    conteudo = blocks(lido)
    titulos = [p["titulo"] for p in lido["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
    assert titulos
    paragrafos = [b[1] for b in conteudo if b[0] == "p" and any(titulo in b[1] for titulo in titulos)]
    assert len(paragrafos) == len(titulos), f"diagnostico do dossie congelado nao saiu: {paragrafos}"
    sintese = [b[1] for b in conteudo if b[0] == "p" and b[1].startswith("Checklist:")]
    assert len(sintese) == 1 and "0 conformes" not in sintese[0], sintese


def test_revisao_gravada_com_rotulo_antigo_continua_atual():
    """Aceite (e): o parecer do auditor sobrevive, porque o hash nao foi recalculado."""
    revisao = json.loads(REVISAO_CONGELADA.read_text(encoding="utf-8"))
    assert "decisao_codigo" not in revisao, "a revisao congelada deixou de ser a de antes do passo 4"
    dossie = congelado()
    assert revisao["dossie_sha256"] == dossie["sha256"]
    dossie["revisao"] = revisao
    lido = _normalizar_dossie(dossie)
    assert lido["revisao"]["decisao_codigo"] == "aprovado_com_ressalvas"
    assert lido["revisao"]["decisao"] == ENUMS["decisao"]["aprovado_com_ressalvas"]


@pytest.mark.parametrize("entrada,esperado", [
    ("aprovado", "aprovado"),
    ("Aprovado", "aprovado"),
    ("Aprovado com ressalvas", "aprovado_com_ressalvas"),
    ("reprovado", "reprovado"),
    ("", None),
    ("Aprovado   ", None),
    (None, None),
    ("qualquer coisa", None),
])
def test_decisao_de_revisao_aceita_codigo_ou_rotulo_antigo(entrada, esperado):
    """Cliente antigo manda rotulo, a tela manda codigo; tudo o mais e decisao invalida."""
    assert servico_mod._codigo_de_rotulo("decisao", entrada) == esperado


def test_revisao_grava_rotulo_e_codigo(servico):
    service, fonte = servico
    doc = criar(service, fonte)
    service.generate_dossier(doc["id"])
    with pytest.raises(ValueError, match="Decisão inválida"):
        service.save_review(doc["id"], "Auditor", "sim, pode")
    with pytest.raises(ValueError, match="Justifique"):
        service.save_review(doc["id"], "Auditor", "reprovado", "")
    revisado = service.save_review(doc["id"], "Auditor", "aprovado_com_ressalvas", "comentario")
    assert revisado["revisao"]["decisao_codigo"] == "aprovado_com_ressalvas"
    assert revisado["revisao"]["decisao"] == ENUMS["decisao"]["aprovado_com_ressalvas"]
    # Cliente antigo, mandando o rotulo: grava o mesmo par.
    pelo_rotulo = service.save_review(doc["id"], "Auditor", ENUMS["decisao"]["reprovado"], "comentario")
    assert pelo_rotulo["revisao"]["decisao_codigo"] == "reprovado"


def test_o_mapa_de_rotulos_nao_tem_codigo_repetido_nem_rotulo_vazio():
    """O mapa e o unico lugar dos rotulos, entao ele tem de estar inteiro."""
    assert len(ENUMS) == 8, f"a tabela de enums mudou de tamanho: {sorted(ENUMS)}"
    for nome, enum in ENUMS.items():
        assert enum, nome
        for codigo, rotulo in enum.items():
            assert codigo == codigo.lower() and " " not in codigo, f"{nome}.{codigo}: codigo tem de ser estavel e sem espaco"
            assert rotulo.strip() == rotulo and rotulo, f"{nome}.{codigo}: rotulo vazio ou com espaco sobrando"
    assert len(ROTULOS) == 23, f"o conjunto de rotulos mudou de tamanho: {len(ROTULOS)}"


def test_rename_em_tempo_de_execucao_nao_cega_a_leitura_do_dossie_ja_gravado(monkeypatch):
    """Renomear o mapa EM TEMPO DE EXECUCAO nao muda o que o dossie gravado significa.

    ALCANCE DESTE TESTE, dito com precisao porque a versao anterior prometia mais do que alcancava.
    Ele troca o texto do mapa com `monkeypatch.setitem` DEPOIS do import, entao ele mede uma coisa
    so: que a leitura do dossie gravado nao consulta o mapa vivo no momento do acesso.

    Ele NAO alcanca a regressao de verdade -- a tabela trocada por uma derivacao do mapa --, porque
    essa derivacao e avaliada no IMPORT e um `monkeypatch` posterior nao toca num dicionario ja
    construido. Com a derivacao no lugar da tabela, esta funcao ficava verde. Medido.

    Quem alcanca a forma de import e `tests/test_tabela_do_cofre.py`:
    `test_a_tabela_do_cofre_e_literal_escrita_a_mao_e_isso_e_procedencia` le o texto-fonte com `ast`
    e reprova qualquer coisa que nao seja literal escrito a mao, e
    `test_a_tabela_do_cofre_confere_chave_por_chave_com_a_testemunha_que_nao_se_move` compara par por
    par com uma testemunha independente. Este teste fica porque o alcance que ele tem e real; o que
    mudou foi a promessa.
    """
    antes = _normalizar_dossie(congelado())
    for enum, codigo in MUTACAO:
        monkeypatch.setitem(ENUMS[enum], codigo, TEXTO_MUTANTE.format(codigo))
    depois = _normalizar_dossie(congelado())

    assert depois["reprodutibilidade"]["contagem_codigo"] == antes["reprodutibilidade"]["contagem_codigo"]
    assert depois["reprodutibilidade"]["contagem_codigo"]["divergente"] >= 1, (
        "o painel divergente do dossie gravado deixou de ser reconhecido depois de renomear o rotulo"
    )
    assert depois["parecer"]["codigo"] == antes["parecer"]["codigo"] == "nao_apta"
    assert depois["parecer"]["checklist_codigo"] == antes["parecer"]["checklist_codigo"]
    assert [p["codigo"] for p in depois["reprodutibilidade"]["paineis"]] == [p["codigo"] for p in antes["reprodutibilidade"]["paineis"]]
    assert [i["codigo"] for i in depois["checklist"]] == [i["codigo"] for i in antes["checklist"]]
    assert [p["codigo"] for p in depois["pontos"]] == [p["codigo"] for p in antes["pontos"]]
    # E o PDF daquele dossie antigo continua saindo com o diagnostico.
    titulos = [p["titulo"] for p in depois["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
    paragrafos = [b[1] for b in blocks(depois) if b[0] == "p" and any(titulo in b[1] for titulo in titulos)]
    assert len(paragrafos) == len(titulos) and titulos


def test_a_tabela_congelada_aponta_para_todos_os_codigos_de_cada_enum():
    """A tabela congelada esta inteira: nenhum codigo de enum sem rotulo gravado que o alcance.

    O nome anterior deste teste dizia "e nao e a inversa do mapa", e ele NAO verificava isso: tres
    asercoes sobre nomes, conjunto de valores e quantidade, todas invariantes a permutacao e todas
    satisfeitas por uma derivacao programatica do mapa. Medido: a derivacao passava.

    O que ele verifica de verdade e completude por codigo, e e isso que o nome diz agora. Quem
    verifica chave por chave e procedencia e `tests/test_tabela_do_cofre.py`.
    """
    from safe_analytics.rotulos_auditoria import GRAVADOS_0_22

    assert set(GRAVADOS_0_22) == set(ENUMS), f"a tabela congelada cobre {sorted(GRAVADOS_0_22)} e o mapa {sorted(ENUMS)}"
    for nome, tabela in GRAVADOS_0_22.items():
        assert set(tabela.values()) == set(ENUMS[nome]), (
            f"{nome}: a tabela congelada aponta para {sorted(set(tabela.values()))} e os codigos sao {sorted(ENUMS[nome])}"
        )
        assert len(tabela) == len(ENUMS[nome]), f"{nome}: rotulo gravado repetido ou faltando"


# =============================================================================================
# RODADA 5: a prosa do modulo do cofre passa a dizer o medido, e o fato contavel sai dela
# =============================================================================================
#
# A docstring de `rotulos_auditoria.py` negava o mapa inverso que mora DENTRO dele (`GRAVADOS_0_22`,
# que entrou no commit `81bbb7b` desta mesma PR), apontava a funcao para `service` quando ela mora
# em `identidade` desde a rodada anterior, e dizia que ela "existe so para" dois motivos quando ha
# quatro chamadores. E a classe do achado C -- prosa afirmando fato contavel sem nada que a sustente
# -- e doi mais ali, porque e o modulo que define a verdade do cofre e e o primeiro lugar onde
# alguem procura.
#
# O numero de chamadores saiu da prosa e virou ESTE inventario: fato contavel vem de onde um teste o
# prende. Quem acrescentar chamador reprova aqui, com o nome da funcao, e decide na hora.

# Os chamadores do mapa inverso rotulo -> codigo, por modulo e funcao que o chama. Exato, nao piso.
CHAMADORES_DO_MAPA_INVERSO = {
    ("src/safe_analytics/identidade.py", "codigo_de_rotulo"):
        "o unico lugar que le a tabela congelada `GRAVADOS_0_22` direto; os outros passam por ele. "
        "Apareceu quando a varredura passou a olhar a tabela e nao so o nome da funcao",
    ("src/safe_analytics/identidade.py", "derivar"):
        "deriva o codigo do rotulo gravado em dossie de antes do passo 4",
    ("src/safe_analytics/identidade.py", "texto_da_trilha"):
        "resolve o rotulo de entrada antiga da trilha, que e append-only e nao se reescreve",
    ("src/safe_analytics/identidade.py", "mensagem_da_trilha"):
        "o IRMAO de `texto_da_trilha`: a MESMA arvore de decisao, devolvendo a chave de catalogo em "
        "vez do texto, porque a trilha do dossie passou a gravar o par {chave, args} ao lado do "
        "texto. Ele abre a mesma porta pelo mesmo motivo -- entrada antiga da trilha so tem o "
        "rotulo --, e e por isso que ele e um chamador declarado e nao uma excecao: duas arvores de "
        "decisao para a mesma escolha fariam o campo gravado afirmar um enum e o irmao outro",
    ("src/safe_analytics/identidade.py", "divergencia_do_par"):
        "confere se o rotulo gravado resolve para o codigo gravado, e nomeia quando nao",
    ("src/safe_analytics/service.py", "save_review"):
        "aceita decisao de revisao vinda de cliente antigo, que manda o rotulo em vez do codigo",
}

# A frase falsa que foi corrigida. Ela nao pode voltar: o teste reprova se voltar, com o texto.
FRASE_QUE_MENTIA = "nao ha mapa inverso neste modulo"


# Os nomes BASE do mapa inverso: a funcao que o consulta, o apelido reimportado em `service`, e a
# PROPRIA TABELA congelada.
#
# `GRAVADOS_0_22` entra porque o inventario se chama "os chamadores do MAPA INVERSO" e media
# "chamadas a dois nomes de funcao dentro de FunctionDef". Quem importa a tabela e faz
# `GRAVADOS_0_22[enum].get(texto)` abre a mesma porta R1 sem passar pela funcao, e passava calado.
NOMES_BASE = frozenset({"codigo_de_rotulo", "_codigo_de_rotulo", "GRAVADOS_0_22"})

# AS FORMAS DE CHAMADA, uma por uma, com o que a varredura faz com cada uma. MEDIDO, nao prometido:
# `test_as_formas_de_chamada_que_a_varredura_ve_e_as_que_nao_ve` constroi um modulo sintetico por
# forma e afirma `ve`.
#
# POR QUE ESTA TABELA EXISTE. A versao anterior desta guarda cobrava igualdade exata, nos dois
# sentidos, sobre uma varredura que entrava SO em `FunctionDef` e casava SO o texto do identificador:
# sete das dez formas abaixo passavam caladas. Igualdade exata sobre varredura cega e PRECISAO FALSA,
# e e a quinta vez que essa forma aparece nesta serie -- numero exato tem de ter alcance medido.
# Seis das sete foram fechadas; a que sobra esta declarada aqui, com caso executavel afirmando que
# ela NAO e detectada. Lacuna medida e divida com endereco; numero exato sobre varredura cega, nao.
FORMAS_DE_CHAMADA = (
    ("importe com alias", True,
     "from .identidade import codigo_de_rotulo as _x\ndef f(e, t):\n    return _x(e, t)\n"),
    ("modulo com alias", True,
     "from . import identidade as _i\ndef f(e, t):\n    return _i.codigo_de_rotulo(e, t)\n"),
    ("funcao aninhada", True,
     "from .identidade import codigo_de_rotulo\ndef fora():\n    def dentro(e, t):\n        return codigo_de_rotulo(e, t)\n    return dentro\n"),
    ("compreensao de lista", True,
     "from .identidade import codigo_de_rotulo\ndef f(itens):\n    return [codigo_de_rotulo('situacao', i) for i in itens]\n"),
    ("reexportacao sob outro nome", True,
     "from .identidade import codigo_de_rotulo as _cr\n_resolver = _cr\ndef f(e, t):\n    return _resolver(e, t)\n"),
    ("nivel de modulo", True,
     "from .identidade import codigo_de_rotulo\nPADRAO = codigo_de_rotulo('situacao', 'Apta')\n"),
    ("corpo de classe", True,
     "from .identidade import codigo_de_rotulo\nclass C:\n    PADRAO = codigo_de_rotulo('situacao', 'Apta')\n"),
    ("lambda em nivel de modulo", True,
     "from .identidade import codigo_de_rotulo\nresolver = lambda e, t: codigo_de_rotulo(e, t)\n"),
    ("uso direto da tabela congelada", True,
     "from .rotulos_auditoria import GRAVADOS_0_22\ndef f(e, t):\n    return GRAVADOS_0_22[e].get(t)\n"),
    # A UNICA que fica de fora, e ela fica declarada. `getattr` com nome montado em tempo de
    # execucao nao e resolvivel por `ast` sem interpretar o programa, e varredura que tentasse
    # adivinhar nome dinamico passaria a gritar no legitimo.
    ("getattr com nome dinamico", False,
     "from . import identidade as _i\ndef f(e, t):\n    nome = 'codigo' + '_de_rotulo'\n    return getattr(_i, nome)(e, t)\n"),
)

# O furo, com contagem e condicao de saida, no formato que este repositorio ja usa para furo.
FORMAS_QUE_A_VARREDURA_NAO_VE = {
    "getattr com nome dinamico":
        "nome montado em tempo de execucao nao e resolvivel por `ast` sem interpretar o programa, e "
        "varredura que tentasse adivinhar nome dinamico passaria a reprovar no legitimo. O caminho "
        "que cobre isto e a revisao de codigo.",
}


def _nomes_vigiados(fonte: str) -> set[str]:
    """Os nomes que, NAQUELE modulo, apontam para o mapa inverso: os base e os apelidos deles.

    Resolve `import ... as`, atribuicao de nome (`_r = _cr`) e cadeia de atribuicoes, por ponto
    fixo. A varredura anterior casava o texto do identificador, entao apelido passava calado.
    """
    import ast

    arvore = ast.parse(fonte)
    nomes = set(NOMES_BASE)
    for _ in range(5):  # ponto fixo, para cadeia de apelidos
        antes = set(nomes)
        for no in ast.walk(arvore):
            if isinstance(no, (ast.Import, ast.ImportFrom)):
                for alias in no.names:
                    if alias.name.split(".")[-1] in nomes and alias.asname:
                        nomes.add(alias.asname)
            elif isinstance(no, ast.Assign) and isinstance(no.value, ast.Name) and no.value.id in nomes:
                nomes.update(alvo.id for alvo in no.targets if isinstance(alvo, ast.Name))
        if nomes == antes:
            break
    return nomes


def _escopos_que_usam_o_mapa_inverso(fonte: str) -> set[str]:
    """Os ESCOPOS do modulo que usam o mapa inverso, e nao so as funcoes.

    A versao anterior entrava so em `ast.FunctionDef`, entao uso em nivel de modulo, em corpo de
    classe e em `lambda` solta nao era olhado -- tres das sete formas que passavam caladas. Aqui o
    modulo inteiro e percorrido e cada uso e atribuido ao escopo que o contem: o nome da funcao,
    `<modulo>`, `<classe X>` ou `<lambda>`.

    Importe NAO e uso: o `alias` de um `ImportFrom` nao e um `ast.Name`, e a definicao da tabela em
    `rotulos_auditoria.py` e um alvo de atribuicao (`Store`), nao uma leitura.
    """
    import ast

    nomes = _nomes_vigiados(fonte)
    achados: set[str] = set()

    def usa(no) -> bool:
        if isinstance(no, ast.Name):
            return no.id in nomes and isinstance(no.ctx, ast.Load)
        return isinstance(no, ast.Attribute) and no.attr in nomes

    def visitar(no, escopo: str) -> None:
        for filho in ast.iter_child_nodes(no):
            if isinstance(filho, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visitar(filho, filho.name)
            elif isinstance(filho, ast.ClassDef):
                visitar(filho, f"<classe {filho.name}>")
            elif isinstance(filho, ast.Lambda):
                visitar(filho, escopo if escopo != "<modulo>" else "<lambda>")
            else:
                if usa(filho):
                    achados.add(escopo)
                visitar(filho, escopo)

    visitar(ast.parse(fonte), "<modulo>")
    return achados


def test_os_chamadores_do_mapa_inverso_estao_inventariados():
    """EIXO: chamador novo do mapa inverso reprova NOMEANDO a funcao, e chamador que saiu tambem.

    Motivo esperado, se falhar: o mapa inverso rotulo -> codigo ganhou (ou perdeu) um chamador. Ele e
    o unico lugar do backend onde rotulo volta a virar identidade, e cada chamador novo e uma porta
    nova para o defeito R1 -- entao o numero nao fica em prosa solta num comentario, fica aqui.
    """
    from pathlib import Path as _Path

    raiz = _Path(__file__).resolve().parents[1]
    medidos: set[tuple[str, str]] = set()
    for modulo in sorted((raiz / "src" / "safe_analytics").glob("*.py")):
        # O nome do arquivo sai de `relative_to(raiz)`, nunca de cortar texto num nome de pasta.
        # A versao anterior cortava texto no nome da pasta de worktree da maquina de quem
        # construiu, e este repositorio vai a publico. Em qualquer checkout com outro nome de pasta
        # aquela linha devolvia o caminho ABSOLUTO inteiro, entao era codigo morto que mentia, e o
        # portao de segredo nao tinha padrao para ela.
        nome = modulo.relative_to(raiz).as_posix()
        medidos |= {(nome, escopo)
                    for escopo in _escopos_que_usam_o_mapa_inverso(modulo.read_text(encoding="utf-8"))}
    escritos = set(CHAMADORES_DO_MAPA_INVERSO)
    faltando = sorted(escritos - medidos)
    sobrando = sorted(medidos - escritos)
    assert not (faltando or sobrando), (
        "o inventario dos chamadores do mapa inverso nao fecha.\n"
        f"  declarado e nao achado: {faltando}\n"
        f"  achado e nao declarado: {sobrando}\n"
        "Cada chamador e uma porta onde rotulo volta a virar identidade. Declare o novo aqui, com o "
        "motivo, no mesmo commit -- e nao em prosa solta, que foi o defeito que esta guarda fecha."
    )
    for chave, motivo in CHAMADORES_DO_MAPA_INVERSO.items():
        assert len(motivo) > 40, f"{chave}: motivo curto demais"


def test_as_formas_de_chamada_que_a_varredura_ve_e_as_que_nao_ve():
    """EIXO: o ALCANCE da varredura e medido forma por forma, e nao prometido pela igualdade exata.

    Motivo esperado, se falhar: uma forma de chamada mudou de status -- passou a ser vista, ou deixou
    de ser. Nos dois sentidos reprova: forma que a tabela diz que e vista e nao e torna a igualdade
    exata do inventario uma precisao falsa; forma que a tabela diz que NAO e vista e passou a ser
    pode simplesmente entrar no inventario, mas a tabela deixou de descrever o mecanismo.

    Esta e a parte que faltava. A igualdade exata do inventario era cobrada sobre uma varredura que
    entrava so em `FunctionDef` e casava so o texto do identificador: sete de dez formas passavam
    caladas. Seis foram fechadas; a setima esta declarada, com motivo e condicao de saida, e este
    caso afirma que ela de fato NAO e detectada -- lacuna medida, nao lacuna prometida.
    """
    vistas, cegas = [], []
    for forma, esperado, fonte in FORMAS_DE_CHAMADA:
        escopos = _escopos_que_usam_o_mapa_inverso(fonte)
        if bool(escopos) != esperado:
            (vistas if esperado else cegas).append((forma, sorted(escopos)))
    assert not vistas, (
        "forma de chamada declarada como VISTA que a varredura nao ve: "
        + ", ".join(f"{forma} (escopos: {escopos})" for forma, escopos in vistas)
        + ". Igualdade exata sobre varredura cega e precisao falsa: ou a varredura passa a ver a "
          "forma, ou ela entra em FORMAS_QUE_A_VARREDURA_NAO_VE com motivo e condicao de saida."
    )
    assert not cegas, (
        "forma de chamada declarada como NAO VISTA que a varredura passou a ver: "
        + ", ".join(f"{forma} (escopos: {escopos})" for forma, escopos in cegas)
        + ". Isso e bom, e a tabela tem de acompanhar: mova a forma para `ve=True` e tire-a do furo, "
          "senao a tabela deixa de descrever o mecanismo e volta a ser promessa."
    )
    # E a declaracao do furo fecha com a tabela, nos dois sentidos.
    nao_vistas = {forma for forma, esperado, _ in FORMAS_DE_CHAMADA if not esperado}
    assert nao_vistas == set(FORMAS_QUE_A_VARREDURA_NAO_VE), (
        f"o furo declarado diz {sorted(FORMAS_QUE_A_VARREDURA_NAO_VE)} e a tabela medida diz "
        f"{sorted(nao_vistas)}. Furo que nao descreve a medida serve para calar surpresa."
    )
    for forma, motivo in FORMAS_QUE_A_VARREDURA_NAO_VE.items():
        assert len(motivo) > 80, f"{forma}: motivo curto demais para um furo declarado"
    assert len(FORMAS_DE_CHAMADA) >= 10, f"a tabela de formas encolheu para {len(FORMAS_DE_CHAMADA)}"
    # A varredura tem de ter OLHADO: forma nenhuma detectada e tao suspeito quanto todas.
    assert sum(1 for _, esperado, _ in FORMAS_DE_CHAMADA if esperado) >= 9


# O padrao CONGELADO de caminho de maquina, e ele mora aqui E em `scripts/guard_commit.py`, que roda
# no gancho de commit. Os dois sao conferidos byte a byte um contra o outro em
# `test_o_portao_de_commit_e_esta_guarda_usam_o_mesmo_padrao`, porque padrao duplicado que divergisse
# deixaria o gancho passar o que a suite reprova.
#
# `.venv` NAO entra: `.venv\\Scripts\\python.exe` e caminho RELATIVO e e o jeito padrao de invocar o
# interpretador do projeto, escrito nas linhas de uso de quatro scripts. Padrao que grita no legitimo
# acaba desligado.
#
# E O LITERAL DE NOME DE PASTA SAIU, com o motivo medido. Ele era `[\/]<nome>[\/]|<nome>/` para uma
# pasta de workspace de uma maquina -- isto e, um nome de maquina dentro do padrao que existe para
# manter esses nomes fora de um repositorio publico. Para ficar, ele precisaria de um motivo escrito
# que justificasse exatamente a coisa que o padrao proibe, e esse motivo nao existe: a forma de
# caminho COMPLETO do mesmo vazamento ja e pega genericamente por `orca[\/]+workspaces`, e a forma de
# nome NU passou a ser coberta pela derivacao da pasta de trabalho (ver abaixo). O que sobra depois
# dessas duas e furo declarado, medido em
# `test_o_furo_do_nome_nu_de_pasta_esta_declarado_e_medido`.
PADRAO_DE_CAMINHO_DE_MAQUINA = (
    r"[A-Za-z]:[\\/]+Users[\\/]|/home/[a-z]|/Users/[A-Za-z]|"
    r"orca[\\/]+workspaces"
)

# O furo do nome nu de pasta MUDOU DE LUGAR nesta rodada: ele agora vive logo DEPOIS de
# `CAMINHO_ABSOLUTO_LEGITIMO`, porque a contagem que ele cita passou a ser COMPOSTA da coluna daquele
# dicionario em vez de digitada. Ver o comentario de la.

# As ocorrencias LEGITIMAS, com CONTAGEM EXATA e motivo. Mesma forma do furo declarado: linha nova
# que case o padrao em qualquer um dos dois arquivos reprova nomeando o arquivo e a contagem.
CAMINHO_DE_MAQUINA_DECLARADO = {
    "scripts/teste_sandbox.ps1": (
        2,
        "o caminho da area de trabalho DENTRO do Windows Sandbox. `WDAGUtilityAccount` e a conta fixa "
        "que o Sandbox cria sozinho em qualquer maquina -- nao e usuario desta nem de nenhuma outra, "
        "e o roteiro precisa do caminho literal para copiar o pacote e disparar o teste lá dentro. "
        "Este arquivo era INVISIVEL a varredura ate esta rodada, porque ela lia so `.py`.",
    ),
    "tests/test_entregas.py": (
        3,
        "caminhos SINTETICOS do classificador de destino: o usuario 'A' nao existe em maquina "
        "nenhuma, e a tabela existe para medir que OneDrive, Dropbox e Box contam como nuvem e "
        "Toolbox nao. Anteriores a esta rodada, sem nome de maquina nem de usuario real.",
    ),
    "tests/test_identidade_auditoria.py": (
        13,
        "este arquivo DEFINE o padrao congelado e MEDE as duas pontas dele: caminho de usuario "
        "Windows, caminho de usuario Linux, as duas formas de caminho completo de pasta de "
        "workspace, o caso do furo, os dois que afirmam que o permitido vale SO no arquivo "
        "declarado, as tres cenas da bateria do padrao NOVO que tem de continuar saindo pelo rotulo "
        "ANTIGO, e a tabela das formas vazadas que nenhum permitido pode reabrir. Varrer o proprio "
        "definidor procurando o que ele define reprovaria por definicao, e tirar os casos positivos "
        "deixaria a guarda verde sem nunca ter provado que pega o que promete. Subiu de 7 para 13 "
        "nesta rodada, e cada linha nova e uma cena de teste com valor INVENTADO: o que este arquivo "
        "NAO carrega, e nao pode, e nome de maquina, nome de pasta de trabalho ou valor historico de "
        "um vazamento real -- a parte derivada nunca e escrita e o valor que vazou nao se copia.",
    ),
}


def _universo_de_texto() -> list[str]:
    """Todo arquivo VERSIONADO que pode carregar texto, derivado como a particao da rodada 5.

    A varredura lia `raiz.rglob("*.py")`. A arvore versionada tem, fora de `.py`, 39 arquivos --
    `.jsx`, `.js`, `.md`, `.json`, `.html`, `.yml`, `.ps1`, `.toml`, `.mjs`, `.css`, `.svg`, `.cs` e
    tres sem sufixo -- e caminho de usuario em qualquer um deles nao era visto por ninguem. Medido: o
    roteiro de Windows Sandbox (`scripts/teste_sandbox.ps1`) carrega duas linhas que casam o padrao e
    era invisivel.
    #
    O universo nao e outra lista a mao: ele sai de `git ls-files`, como a particao total que este
    repositorio construiu na rodada 5 para a varredura de rotulo, menos os sufixos declarados como
    binarios ali. Arquivo novo de qualquer tipo entra no universo sem ninguem lembrar de
    acrescenta-lo.
    """
    import subprocess
    from pathlib import Path as _Path

    from test_sem_rotulo_literal import SUFIXOS_BINARIOS

    raiz = _Path(__file__).resolve().parents[1]
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=raiz, capture_output=True, check=True)
    versionados = sorted(nome for nome in saida.stdout.decode("utf-8").split("\0") if nome)
    return [nome for nome in versionados if _Path(nome).suffix not in SUFIXOS_BINARIOS]


def test_nenhum_caminho_de_maquina_nos_testes_nem_no_produto():
    """EIXO: nome de pasta de workspace, caminho de usuario ou nome de maquina reprova, com arquivo.

    Motivo esperado, se falhar: um arquivo versionado passou a carregar caminho de usuario, o nome
    desta maquina ou o nome da pasta em que esta arvore esta. Este repositorio vai a publico, e
    `tests/test_identidade_auditoria.py` chegou a carregar o nome da pasta de worktree de quem
    construiu sem o portao de segredo ter padrao para isso -- e o portao passou.

    DUAS VERIFICACOES, lado a lado, porque elas tem naturezas diferentes:

      - o padrao CONGELADO, que e igual byte a byte ao do portao de commit;
      - os padroes DERIVADOS de quem roda (nome da maquina, nome da pasta de trabalho), que nao
        podem morar num padrao congelado porque escrever o nome seria cometer o vazamento dentro da
        guarda que o proibe. Eles vem de `guard_commit`, que e o mesmo lugar de onde o portao os
        tira -- uma implementacao, dois chamadores, e a suite confere que as duas portas usam a
        mesma.

    A declaracao e conferida NOS DOIS SENTIDOS, com contagem: arquivo que diz carregar o padrao tem
    de carregar exatamente aquele numero de linhas, e arquivo que nao diz nao pode carregar nenhuma.
    Assim a marca nao serve para calar uma surpresa.

    A falha nomeia ARQUIVO E LINHA e **nao** o conteudo da linha: imprimir o trecho casado poria o
    nome da maquina no log do CI, que e publico. O endereco basta para quem vai consertar.
    """
    import re as _re
    from pathlib import Path as _Path

    from guard_commit import motivos_de_inaplicavel, padroes_derivados

    raiz = _Path(__file__).resolve().parents[1]
    congelado = _re.compile(PADRAO_DE_CAMINHO_DE_MAQUINA, _re.I)
    derivados = padroes_derivados(raiz)
    universo = _universo_de_texto()
    assert len(universo) >= 140, f"so {len(universo)} arquivo(s) no universo; a varredura pode estar cega"
    assert sum(1 for n in universo if not n.endswith(".py")) >= 30, (
        "o universo perdeu os arquivos que nao sao .py, que e exatamente o que esta rodada abriu"
    )

    por_arquivo: dict[str, list[str]] = {}
    for nome in universo:
        try:
            conteudo = (raiz / nome).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # arquivo que nao e texto utf-8 nao carrega caminho legivel
        linhas = []
        for numero, linha in enumerate(conteudo.splitlines(), start=1):
            if congelado.search(linha):
                linhas.append(f"linha {numero} (padrao congelado)")
            else:
                bruta = linha.encode("utf-8")
                casou = [rotulo for rotulo, padrao in derivados.items() if padrao.search(bruta)]
                if casou:
                    linhas.append(f"linha {numero} ({', '.join(sorted(casou))})")
        if linhas:
            por_arquivo[nome] = linhas
    assert len(por_arquivo) < 20, "a varredura pode estar cega ou o padrao largo demais"
    # E os derivados que NAO entraram ficam ditos, com o motivo, em vez de sumirem calados.
    inaplicaveis = motivos_de_inaplicavel(raiz)
    for rotulo, motivo in inaplicaveis.items():
        assert len(motivo) > 40, f"{rotulo}: declarado inaplicavel sem motivo escrito"

    nao_declarados = {rel: linhas for rel, linhas in por_arquivo.items()
                      if rel not in CAMINHO_DE_MAQUINA_DECLARADO}
    assert not nao_declarados, (
        "caminho de maquina em arquivo versionado que ninguem declarou:\n"
        + "\n".join(f"  {rel}\n      " + "\n      ".join(linhas) for rel, linhas in sorted(nao_declarados.items()))
        + "\n\nNome de pasta de workspace, caminho de usuario e nome de maquina nao entram num "
          "repositorio que vai a publico. Derive caminho de `relative_to` da raiz, nunca cortando "
          "texto num nome de pasta local."
    )
    erradas = {}
    for rel, (quantas, motivo) in CAMINHO_DE_MAQUINA_DECLARADO.items():
        medidas = len(por_arquivo.get(rel, []))
        if medidas != quantas:
            erradas[rel] = (medidas, quantas)
        assert len(motivo) > 80, f"{rel}: motivo curto demais"
    assert not erradas, (
        "contagem de caminho de maquina declarado que nao fecha (medido, escrito): "
        + ", ".join(f"{rel}: medido {m}, escrito {e}" for rel, (m, e) in sorted(erradas.items()))
        + ". Linha nova que case o padrao e decisao para tomar na hora, nao numero para atualizar."
    )


def test_o_portao_de_commit_e_esta_guarda_usam_o_mesmo_padrao():
    """O gancho de commit tem de reprovar o que esta guarda reprova, senao o padrao mora em dois.

    Motivo esperado, se falhar: `scripts/guard_commit.py` perdeu o padrao de caminho de maquina, ou
    os dois divergiram. O portao do commit e o que pega a linha ANTES de ela entrar; esta guarda e o
    que pega depois. Divergentes, o commit passa o que a suite reprova -- que foi exatamente o que
    aconteceu com o nome de pasta de worktree desta rodada.
    """
    from guard_commit import SECRET_PATTERNS, check_content

    assert "caminho de maquina" in SECRET_PATTERNS, (
        "o portao de commit nao tem padrao de caminho de maquina. Ele deixou entrar um corte por "
        "nome de pasta local, e e ele que roda antes de o commit existir."
    )
    assert SECRET_PATTERNS["caminho de maquina"].pattern.decode("utf-8") == PADRAO_DE_CAMINHO_DE_MAQUINA, (
        "o padrao do portao de commit divergiu do desta guarda. Padrao em dois lugares que discordam "
        "deixa uma das duas portas aberta."
    )
    # E as duas listas de permitido nao podem divergir: o portao diz QUAIS arquivos podem carregar
    # o padrao, esta guarda diz QUANTAS linhas em cada um. Lista so num dos dois lugares deixaria a
    # contagem sem quem a prendesse, ou o commit do proprio padrao impossivel.
    from guard_commit import CAMINHO_DE_MAQUINA_PERMITIDO

    assert CAMINHO_DE_MAQUINA_PERMITIDO == set(CAMINHO_DE_MAQUINA_DECLARADO), (
        f"o portao permite {sorted(CAMINHO_DE_MAQUINA_PERMITIDO)} e esta guarda declara "
        f"{sorted(CAMINHO_DE_MAQUINA_DECLARADO)}. Arquivo permitido no portao e nao declarado aqui "
        "carrega o padrao sem contagem que o prenda; o contrario torna o commit dele impossivel."
    )
    # E o permitido vale SO no arquivo declarado: o mesmo conteudo em outro arquivo reprova.
    assert check_content(b'x = "/home/joao/dados"', "tests/test_identidade_auditoria.py") is None
    assert check_content(b'x = "/home/joao/dados"', "src/safe_analytics/service.py") == "caminho de maquina"

    # E as duas pontas do CONGELADO, medidas: o que tem de reprovar reprova, o que e legitimo passa.
    # O caso que media o literal de nome de pasta passou a medir a FORMA e nao o nome: a forma de
    # caminho completo do mesmo vazamento, que e generica.
    assert check_content(rb"C:\Users\Maria\dados") == "caminho de maquina"
    assert check_content(b"/home/joao/projeto") == "caminho de maquina"
    assert check_content(rb"D:\orca\workspaces\projeto\pasta") == "caminho de maquina"
    assert check_content(b'rel = caminho.split("/orca/workspaces/x/")[-1]') == "caminho de maquina"
    assert check_content(rb"Uso:  .venv\Scripts\python.exe scripts\e2e.py") is None
    assert check_content(b"caminho = Path(__file__).resolve().parents[1]") is None

    # E OS DERIVADOS vem do MESMO lugar nas duas portas. Sem isto a parte derivada moraria numa porta
    # so: na suite (e o gancho deixaria entrar) ou no gancho (e conteudo pre-existente passaria).
    from pathlib import Path as _Path

    from guard_commit import padroes_derivados

    raiz = _Path(__file__).resolve().parents[1]
    do_portao = padroes_derivados(raiz)
    assert do_portao is not None and isinstance(do_portao, dict), (
        "o portao deixou de expor os padroes derivados, entao a suite nao tem como usar os mesmos"
    )
    assert set(do_portao) <= {"nome de maquina", "pasta de workspace"}, (
        f"rotulo derivado que esta guarda nao conhece: {sorted(set(do_portao) - {chr(0)})}"
    )


# ------------------------------------------------------------------------------------------------
# O INVENTARIO DA SONDA LARGA: caminho absoluto com letra de unidade, contado arquivo por arquivo
# ------------------------------------------------------------------------------------------------
#
# O furo do eixo de nome nu de pasta era prosa: "a maioria das ocorrencias e legitima". Agora e
# MEDIDA, na mesma forma que `CAMINHO_DE_MAQUINA_DECLARADO` ja usa -- contagem exata por arquivo,
# motivo escrito em cada um, e zero nao declaradas.
#
# A ASSIMETRIA ENTRE AS DUAS PORTAS FECHOU NESTA RODADA, e e por isso que o bloco abaixo mudou.
#
# Ate aqui a sonda existia SO na suite, de proposito, com o argumento de que as ocorrencias que ela
# acha sao todas legitimas e padrao que grita no legitimo acaba desligado. O custo estava escrito e
# era real: caminho com letra de unidade passava pelo gancho de commit e so a suite o reprovava
# depois, e isso so seria inofensivo se `main` fosse alcancada apenas por PR -- condicao que este
# repositorio NUNCA teve, porque `main` nao tem protecao de branch. Um push direto pulava a suite
# inteira, e a porta mais larga era justamente a que nao rodava.
#
# MEDIDO nesta rodada, e e a medida que desarma o argumento original: o padrao congelado so casa
# caminho de unidade QUE PASSE POR `Users`, entao unidade nua e caminho de rede passavam pelas duas
# portas -- e foi essa a forma dos dois vazamentos desta serie. O universo estava certo e o padrao
# errado.
#
# Entao a sonda VIROU PADRAO DO PORTAO, com rotulo e permitido proprios
# (`guard_commit.SECRET_PATTERNS["caminho absoluto de unidade"]` e `CAMINHO_ABSOLUTO_PERMITIDO`), e
# o que esta tabela faz continua sendo a outra metade: ela prende o INVENTARIO -- quantas linhas em
# cada arquivo --, para caminho absoluto novo em arquivo JA PERMITIDO mudar uma contagem e reprovar
# nomeando o arquivo. Sem esta tabela o permitido por arquivo seria cego dentro dos arquivos
# permitidos; com ela, cada linha nova ali e decisao para tomar na hora.
#
# PERMITIDO E POR ARQUIVO E NAO POR LINHA, e isto vai escrito e nao subentendido. Com a entrada,
# aquele arquivo INTEIRO deixa de ser varrido por esse rotulo -- nao so a linha que motivou a
# entrada. O que segura a cobertura dentro dele e o PINO DE CONTAGEM desta tabela, e so ele: uma
# segunda ocorrencia naquele arquivo fica VERMELHA NOMEANDO O ARQUIVO, e e so isso que sobra de
# guarda nele. Vale para todas as entradas, e vale em particular para `frontend/e2e/jornada.mjs`, que
# entrou nesta rodada com a contagem presa em 1.
#
# E o permitido e de ROTULO SEPARADO pelo motivo medido em
# `test_o_permitido_do_caminho_absoluto_nao_reabre_a_forma_vazada`: arquivo permitido aqui continua
# varrido pelo padrao congelado nas entradas que NAO estao tambem em `CAMINHO_DE_MAQUINA_PERMITIDO`,
# e e so dessas que se pode dizer que a permissao daqui nao reabre a forma que vazou. O numero delas
# NAO fica escrito aqui: ele e composto das duas listas no corpo daquele caso, que afirma a particao
# inteira -- as medidas, as puladas, e a soma fechando o total das entradas. Esta e a QUARTA vez que
# um numero desta familia envelhece nesta historia, e comentario nao compoe: aqui fica a estrutura e
# o nome do caso, e o digito fica onde ha quem o reprove.
#
# AS DA INTERSECAO -- `scripts/teste_sandbox.ps1`, `tests/test_entregas.py` e este proprio arquivo --
# estao TAMBEM em `CAMINHO_DE_MAQUINA_PERMITIDO`, logo sao cegas aos DOIS rotulos congelados do
# portao: caminho de perfil de usuario plantado dentro delas passa calado ali. Quantas cenas o
# cruzamento da tambem e composto no corpo daquele caso (entradas medidas vezes formas vazadas), e
# nao contado aqui.
#
# O QUE DE FATO PRENDE ESSAS TRES, e por isso a afirmacao e de escopo e nao buraco aberto:
#   (a) os rotulos DERIVADOS -- nome de maquina e pasta de trabalho -- nao tem permitido nenhum, em
#       arquivo nenhum, e reprovam nas tres;
#   (b) a contagem EXATA por arquivo, em DOIS inventarios independentes e sem permitido nenhum: esta
#       tabela e `CAMINHO_DE_MAQUINA_DECLARADO`, as duas varridas sobre a arvore inteira e as duas
#       fechando no head. Linha nova em qualquer uma das tres muda uma contagem e reprova NOMEANDO o
#       arquivo. As contagens de cada uma ficam nas colunas, e nao repetidas nesta prosa.
# A forma `/home/<usuario>/` nao casa a sonda deste rotulo e escaparia do pino (b) desta tabela --
# e e o inventario do rotulo ANTIGO que a prende, que e por que os dois precisam existir.
#
# Antes do item 6 de uma rodada anterior havia SETE linhas que eram estrutura local de verdade, em
# tres arquivos: `scripts/preparar_malhas.py` (docstring e os dois defaults de `sys.argv`),
# `scripts/validar_estudos.py` (duas constantes de modulo) e `VALIDACAO.md` (a raiz, em prosa). As
# tres sairam: a pasta passa a vir de argumento ou de `SAFE_ANALYTICS_DADOS`, e a ausencia dela e
# erro nomeado. Hoje sao ZERO reais contra as legitimas abaixo.
#
# A expressao, igual byte a byte a do portao. TRES alternativas: corrida de separadores que CONTEM ao
# menos uma barra invertida (pura ou MISTA), corrida PURA de barra normal, e caminho de REDE (UNC).
# As escolhas estreitas estao medidas no comentario do portao -- o `{2,}` impede que o padrao case
# `class C:` seguido de barra num fonte sintetico e que case o proprio padrao de URL do portao; a
# negativa antes do UNC impede que ele case barra de escape, que era 17 das 19 ocorrencias da arvore
# quando o padrao de rede foi medido sem ela.
#
# A PARTICAO DAS CORRIDAS DE SEPARADOR, que e o desenho que esta rodada devolveu, e ela e TOTAL e
# DISJUNTA: toda corrida ou CONTEM pelo menos uma barra invertida, ou e PURA de barra normal, e cai
# em exatamente um dos dois lados. A ancora de palavra so vale no lado que a exige -- barra invertida
# nao aparece em URL nao escapada, entao a alternativa que a contem dispensa a ancora; a corrida pura
# de barra normal a mantem, que e o que impede esquema de URL de acender.
#
# POR QUE A RODADA 1 PRECISOU SER CONSERTADA: ela trocou a corrida que aceitava as duas barras
# MISTURADAS por duas alternativas de corrida PURA, e com isso a classe de corrida MISTA saiu da
# cobertura do portao INTEIRO -- unidade nua seguida de uma corrida com as duas barras na mesma
# corrida deixou de casar o rotulo. Nao era vazamento presente: nas duas arvores, o conjunto de
# linhas do padrao velho menos o conjunto do novo dava ZERO linha. Era cobertura do instrumento,
# medida por comparacao de CONJUNTOS -- de linhas e de formas -- e nunca de totais, porque total
# maior convive com perder uma e ganhar duas.
#
# O CUSTO DESTE CONSERTO NAO E ZERO, e isto substitui a frase que apresentava o aperto como gratuito:
# devolver a classe MISTA custa UMA linha nova, e essa linha precisou de UMA entrada nova no
# permitido. O custo e de URL ESCAPADA, e nao de URL -- dentro de um literal de regex do JavaScript a
# convencao manda escapar cada barra normal, e a corrida sai mista. A medida inteira, com o universo,
# a contencao por conjunto e o furo que sobra, esta no comentario do padrao em
# `scripts/guard_commit.py`; as cenas estao na bateria, montadas de `chr()`.
SONDA_DE_CAMINHO_ABSOLUTO = (
    r"[A-Za-z]:[\\/]*\\[\\/]*[A-Za-z0-9_.-]{2,}|"
    r"\b[A-Za-z]:/+[A-Za-z0-9_.-]{2,}|"
    r"(?<![\\A-Za-z0-9_.:-])\\{2,4}[A-Za-z0-9][A-Za-z0-9._-]{1,62}\\{1,2}[A-Za-z0-9]"
)

CAMINHO_ABSOLUTO_LEGITIMO = {
    "frontend/e2e/jornada.mjs": (
        1,
        "a URL de LOOPBACK que o roteiro de ponta a ponta espera ver na saida do servidor, "
        "escrita dentro de um literal de expressao regular do JavaScript. A forma, dita por FORMA "
        "e nunca por valor: byte de palavra imediatamente antes da letra que ocupa o lugar da "
        "letra de unidade -- COLADA --, essa letra sendo a ultima de um esquema de URL, corrida de "
        "separadores de comprimento 4 e MISTA logo depois dos dois-pontos, e cauda de loopback. A "
        "corrida e mista porque a convencao do JavaScript manda escapar cada barra normal dentro "
        "de um literal de regex, e a do JSON faz o mesmo -- isto e, a forma e PRODUZIDA por "
        "convencao de escape, nao digitada por engano. Nao e caminho de maquina nenhuma: e "
        "endereco de loopback, e o rotulo `caminho de maquina` nao a ve, porque ela nao passa por "
        "`Users` nem por `home` -- e por isso `CAMINHO_DE_MAQUINA_PERMITIDO` NAO ganhou esta "
        "entrada. Ela entrou nesta rodada e e o CUSTO MEDIDO de devolver a classe de corrida MISTA "
        "a cobertura do portao: uma linha nova, a mesma nas duas arvores, e o unico custo.",
    ),
    "frontend/public/tutorial.html": (
        1,
        "o texto do tutorial que ENSINA a digitar um endereco de servidor no campo de destino, para "
        "o arquivo ir direto para a pasta aprovada pela empresa em vez de passar pelo pen drive. E "
        "a forma de um caminho de rede escrita como exemplo, com servidor e compartilhamento "
        "genericos; nao e servidor de empresa nenhuma. Entrou no inventario nesta rodada, com a "
        "alternativa de caminho de rede: antes dela o padrao nao via caminho de rede em lugar "
        "nenhum.",
    ),
    "frontend/src/App.jsx": (
        1,
        "texto de EXEMPLO do campo de pasta na tela (`placeholder`): mostra ao usuario a forma de um "
        "caminho local e de um caminho de rede. Nao e caminho de maquina nenhuma.",
    ),
    "scripts/build_portable.py": (
        2,
        "caminhos do PROPRIO WINDOWS: o compilador C# do .NET Framework e a pasta `System32`. Sao "
        "iguais em qualquer maquina Windows e o empacotamento precisa deles por caminho absoluto.",
    ),
    "scripts/teste_pacote_limpo.py": (
        2,
        "um exemplo de pasta com espaco e acento na docstring, que e o que o teste existe para "
        "exercitar, e a reserva `C:\\Windows` quando a variavel `SystemRoot` nao vem do ambiente.",
    ),
    "scripts/teste_sandbox.ps1": (
        2,
        "a area de trabalho DENTRO do Windows Sandbox: `WDAGUtilityAccount` e a conta que o Sandbox "
        "cria sozinho em qualquer maquina, e o roteiro precisa do caminho literal para copiar o "
        "pacote e disparar o teste la dentro.",
    ),
    "src/safe_analytics/exportacao.py": (
        1,
        "caminho de EXEMPLO dentro da consulta Power Query que o programa gera: o cliente troca pelo "
        "caminho dele ao abrir no Power BI. Nao e pasta de maquina nenhuma.",
    ),
    "tests/test_entregas.py": (
        4,
        "caminhos SINTETICOS do classificador de destino: o usuario 'A' nao existe em maquina "
        "nenhuma, e a tabela existe para medir que OneDrive, Dropbox, Box e Meu Drive contam como "
        "nuvem, que Toolbox nao conta, e que caminho de rede conta como rede.",
    ),
    "tests/test_exportacao.py": (
        1,
        "a asercao sobre o caminho de exemplo da consulta Power Query: ela cita o mesmo texto que "
        "`exportacao.py` gera, e tirar a citacao deixaria a asercao sem o que afirmar.",
    ),
    "tests/test_identidade_auditoria.py": (
        22,
        "este arquivo DEFINE a sonda, que desde a rodada passada e tambem o padrao do portao, e MEDE "
        "as duas pontas dela: a expressao, o motivo desta tabela e o de `teste_pacote_limpo` (que "
        "citam `C:\\Windows`), os casos positivos do padrao congelado, as TREZE linhas de cena da "
        "bateria do padrao novo -- unidade nua em docstring, em default de argumento e em constante, "
        "caminho de rede nu e escapado, servidor com hifen e ponto, barra para a frente, letra "
        "minuscula, e as TRES cenas COLADAS desta rodada --, e a cena do controle "
        "positivo do permitido. Varrer o definidor procurando o que ele define reprovaria por "
        "definicao, e tirar as cenas deixaria a guarda verde sem nunca ter provado que pega o que "
        "promete. Subiu de 19 para 22 nesta rodada, e as tres linhas novas sao exatamente as cenas "
        "coladas que o aperto da ancora passou a pegar: elas sao INVISIVEIS ao padrao anterior -- "
        "medido, a arvore de hoje da 35 linhas sob o padrao antigo e 38 sob o novo --, e e por isso "
        "que a propria tabela mostra o antes e o depois. TODO valor novo e inventado e neutro: "
        "nenhuma pasta, nenhum servidor e nenhuma rodada de captura real entra aqui, porque copiar o "
        "valor historico cometeria, dentro da bateria, o vazamento que ela mede.",
    ),
    "tests/test_plataforma.py": (
        2,
        "caminhos SINTETICOS da rota que escolhe pasta: o teste manda um caminho e confere que a API "
        "devolve o mesmo, sem tocar em disco. Nao e pasta de maquina nenhuma.",
    ),
}

# Nome nu de pasta que a varredura NAO ve, com motivo e condicao de saida. Qualquer palavra pode ser
# nome de pasta, entao o eixo e genuinamente indetectavel em geral -- e o que a derivacao cobre e o
# nome da pasta EM QUE A VERIFICACAO RODA, que e precisamente o nome que vaza.
#
# POR QUE ELE FICA AQUI, abaixo do dicionario, e nao mais acima do padrao congelado: a contagem que
# este texto cita e COMPOSTA da coluna de `CAMINHO_ABSOLUTO_LEGITIMO`, logo acima, em vez de
# digitada. Esta e a TERCEIRA vez que esse mesmo numero sai errado neste mesmo texto -- 22, depois
# 35, e 35 de novo depois de a coluna passar a somar 38 --, e na segunda falha da mesma correcao o
# que se revisa e o DESENHO, nao o numero. Entao nao sobra numero para envelhecer: quem mexe na
# coluna mexe nesta frase junto, sem precisar lembrar. O unico numero digitado aqui e o do padrao
# ANTERIOR, que nao tem coluna de onde sair, e ele vem nomeado como medida daquele padrao.
# A composicao e FUNCAO, e nao uma f-string solta no corpo do modulo, por um motivo medido: constante
# montada no import nao pode ser testada: mudar o dicionario depois nao mexeria nela, e o teste so
# ficaria verde reimplementando a propria f-string, isto e, provando a si mesmo. Como funcao que
# RECEBE o inventario, o caso de baixo chama exatamente este montador -- o mesmo que a constante
# publica usa -- com uma copia alterada, e a frase tem de acompanhar.
def _texto_do_furo_do_nome_nu(inventario: dict[str, tuple[int, str]] | None = None) -> str:
    """O texto do furo, com a contagem COMPOSTA da coluna de `inventario`.

    `inventario` existe para a testemunha poder passar uma copia alterada; em producao e sempre o
    dicionario de verdade.
    """
    inventario = CAMINHO_ABSOLUTO_LEGITIMO if inventario is None else inventario
    arquivos = len(inventario)
    linhas = sum(quantas for quantas, _motivo in inventario.values())
    return (
        "nome NU de pasta, SEM letra de unidade, nao e detectado por nada: nem pelo padrao congelado "
        "nem pela sonda do inventario. Qualquer palavra pode ser nome de pasta, e `split('umapasta/')` "
        "ou `Path('umapasta') / 'dados'` sao indistinguiveis de codigo legitimo. MEDIDO no head "
        f"final, com a arvore conferida limpa: a sonda de caminho absoluto casa em {arquivos} "
        f"arquivos versionados, {linhas} linhas, TODAS legitimas e todas declaradas em "
        "`CAMINHO_ABSOLUTO_LEGITIMO` -- e esses dois numeros sao COMPOSTOS do dicionario logo acima, "
        "nao digitados aqui, que e o conserto de desenho desta rodada: a primeira versao desta frase "
        "dizia 22, a segunda dizia 35, e as duas envelheceram caladas enquanto a coluna do lado dizia "
        "outra coisa. AGORA HA TRES PADROES NESTA HISTORIA, e cada numero digitado tem de dizer QUAL "
        "deles mede, senao ele envelhece sem ninguem notar de que medida era. Medidos no head final, "
        "sobre a mesma arvore e o mesmo universo: sob o padrao da BASE desta branch -- uma alternativa "
        "so de unidade, com fronteira de palavra obrigatoria e com a corrida de separadores aceitando "
        "as duas barras MISTURADAS -- a arvore da 35 linhas; sob o padrao da RODADA 1 -- duas corridas "
        "PURAS, fronteira so na de barra normal, que e o que deixou a classe MISTA de fora -- ela da "
        "38; e sob o padrao DESTA rodada ela da o numero composto acima. Os dois primeiros continuam "
        "digitados porque nao ha coluna de onde tira-los, e vem nomeados como medida de qual padrao "
        "cada um e. As ocorrencias sao o texto de exemplo de caminho de rede no "
        "tutorial, `C:\\Windows` em dois scripts de empacotamento, o texto de exemplo do campo de "
        "pasta na tela, os caminhos sinteticos do classificador de destino e da rota de pasta, o "
        "caminho de exemplo do pacote do Power Query, a URL de LOOPBACK que o roteiro de ponta a ponta "
        "espera na saida do servidor -- dita por forma: esquema de URL dentro de um literal de regex do "
        "JavaScript, onde a convencao manda escapar cada barra normal e a corrida sai MISTA --, e as "
        "cenas que medem a propria sonda. Padrao "
        "generico sobre isso gritaria no legitimo e acabaria desligado, que e o mesmo motivo de "
        "`.venv` estar fora do congelado. "
        "O FURO ENCOLHEU DE NOVO, e o texto diz o tamanho de agora: caminho com letra de unidade e "
        "caminho de rede passaram a ter pino NAS DUAS PORTAS -- o portao de commit os reprova antes "
        "de o commit existir, com permitido declarado por arquivo, e o inventario acima reprova linha "
        f"nova dentro dos {arquivos} arquivos permitidos. O que sobra sem testemunha nenhuma e so a "
        "forma sem letra de unidade. "
        "Condicao de saida: nao sai -- a deteccao generica de nome nu nao existe sem reprovar o "
        "legitimo."
    )


FURO_DO_NOME_NU_DE_PASTA = _texto_do_furo_do_nome_nu()


def test_a_contagem_do_furo_sai_da_coluna_e_nao_de_numero_digitado():
    """EIXO: mexer na coluna do inventario move a frase do furo junto, sem ninguem lembrar.

    Motivo esperado, se falhar: ou a frase voltou a carregar numero DIGITADO, ou ela deixou de sair
    do montador. `sum()` dentro de uma f-string prova que alguem escreveu uma soma, nao que ela soma
    a coluna certa -- e o modo de falhar que sobraria sem este caso e o pior de todos: frase com
    numero errado que PARECE derivada, e que por parecer derivada ninguem mais confere. Este numero
    ja saiu errado tres vezes neste mesmo texto (22, 35, e 35 contra uma coluna de 38).

    O caso chama `_texto_do_furo_do_nome_nu`, que e o MESMO montador de que a constante publica sai
    -- reimplementar a f-string aqui provaria esta funcao a si mesma, e seria verde cego.
    """
    real = sum(quantas for quantas, _motivo in CAMINHO_ABSOLUTO_LEGITIMO.values())

    # Copia com a coluna alterada. O acrescimo e escolhido para que os dois totais sejam
    # DISTINGUIVEIS: nenhum e substring do outro, senao a segunda metade da asercao nao pegaria nada.
    alvo = "tests/test_identidade_auditoria.py"
    quantas, motivo = CAMINHO_ABSOLUTO_LEGITIMO[alvo]
    copia = dict(CAMINHO_ABSOLUTO_LEGITIMO)
    copia[alvo] = (quantas + 433, motivo)
    novo = sum(q for q, _m in copia.values())
    assert str(novo) not in str(real) and str(real) not in str(novo), (
        f"os dois totais ({real} e {novo}) precisam ser distinguiveis para esta asercao valer"
    )

    frase = _texto_do_furo_do_nome_nu(copia)

    # Metade 1: a frase traz o valor NOVO.
    assert str(novo) in frase, (
        f"a coluna somaria {novo} e a frase do furo nao diz esse numero. Ou a frase parou de sair da "
        "coluna, ou ela voltou a carregar numero digitado."
    )
    # Metade 2, e e esta que pega o defeito: o valor REAL nao sobrou ao lado do derivado. So a
    # metade 1 deixaria passar texto carregando os dois numeros -- frase antiga mantida ao lado da
    # derivada, sufixo colado --, que e exatamente como este defeito sobreviveu as duas correcoes
    # anteriores.
    assert str(real) not in frase, (
        f"a frase composta sobre a coluna alterada ainda carrega o total real ({real}). Numero "
        "digitado sobrando ao lado do derivado e o modo de falhar que este caso existe para pegar."
    )
    # E a constante publica continua sendo a composicao do inventario DE VERDADE.
    assert FURO_DO_NOME_NU_DE_PASTA == _texto_do_furo_do_nome_nu(CAMINHO_ABSOLUTO_LEGITIMO)
    assert str(real) in FURO_DO_NOME_NU_DE_PASTA


def test_o_inventario_de_caminho_absoluto_esta_medido_arquivo_por_arquivo():
    """EIXO: caminho absoluto novo em arquivo versionado muda uma contagem e reprova NOMEANDO.

    Motivo esperado, se falhar: ou apareceu caminho absoluto em arquivo que nao declara nenhum -- e
    aí a pergunta e se ele e estrutura local de quem desenvolve, que nao entra num repositorio
    publico --, ou uma contagem declarada deixou de fechar.

    Este e o pino que faltava ao eixo de nome nu de pasta. Ele NAO e regra nova no portao: a sonda e
    mais larga que o padrao do portao de proposito, porque as ocorrencias que ela acha hoje sao todas
    legitimas e padrao que grita no legitimo acaba desligado. O que ele prende e o INVENTARIO.
    """
    import re as _re
    from pathlib import Path as _Path

    raiz = _Path(__file__).resolve().parents[1]
    sonda = _re.compile(SONDA_DE_CAMINHO_ABSOLUTO, _re.I)
    por_arquivo: dict[str, int] = {}
    for nome in _universo_de_texto():
        try:
            conteudo = (raiz / nome).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        quantas = sum(1 for linha in conteudo.splitlines() if sonda.search(linha))
        if quantas:
            por_arquivo[nome] = quantas

    # A SONDA TEM DE TER OLHADO. Sonda cega acha zero, e zero nao declarado passa vazio -- que e o
    # modo de falhar desta familia inteira, e o motivo de esta asercao vir primeiro.
    total = sum(por_arquivo.values())
    assert total >= 15, (
        f"a sonda achou so {total} linha(s) em {len(por_arquivo)} arquivo(s). Ela pode estar cega, e "
        "contagem zero passaria vazia por nao ter olhado."
    )

    nao_declarados = {nome: q for nome, q in por_arquivo.items()
                      if nome not in CAMINHO_ABSOLUTO_LEGITIMO}
    assert not nao_declarados, (
        "caminho absoluto com letra de unidade em arquivo versionado que ninguem declarou:\n"
        + "\n".join(f"  {nome}: {q} linha(s)" for nome, q in sorted(nao_declarados.items()))
        + "\n\nSe for estrutura local de quem desenvolve, ela nao entra num repositorio que vai a "
          "publico: a pasta vem de argumento ou de variavel de ambiente, e a ausencia dela e erro "
          "nomeado (ver `scripts/pastas_locais.py`). Se for legitimo, declare aqui com motivo."
    )
    erradas = {}
    for nome, (quantas, motivo) in CAMINHO_ABSOLUTO_LEGITIMO.items():
        medidas = por_arquivo.get(nome, 0)
        if medidas != quantas:
            erradas[nome] = (medidas, quantas)
        assert len(motivo) > 80, f"{nome}: motivo curto demais para uma ocorrencia declarada"
    assert not erradas, (
        "contagem de caminho absoluto declarado que nao fecha (medido, escrito): "
        + ", ".join(f"{nome}: medido {m}, escrito {e}" for nome, (m, e) in sorted(erradas.items()))
        + ". Linha nova e decisao para tomar na hora, nao numero para atualizar."
    )
    # E os tres arquivos que carregavam estrutura local de verdade continuam sem nenhuma.
    for limpo in ("scripts/preparar_malhas.py", "scripts/validar_estudos.py", "VALIDACAO.md"):
        assert limpo not in por_arquivo, (
            f"{limpo} voltou a carregar caminho absoluto. A pasta vem de argumento ou de "
            "`SAFE_ANALYTICS_DADOS`, e default local de volta e o defeito que o item 6 fechou."
        )


# ------------------------------------------------------------------------------------------------
# A BATERIA DO PADRAO NOVO: as cenas que tem de reprovar, as que tem de passar, e o furo que sobra
# ------------------------------------------------------------------------------------------------
#
# TODO VALOR AQUI E INVENTADO E NEUTRO. As formas sao as dos dois vazamentos desta serie; os valores
# nao sao. Copiar o valor historico para dentro do repositorio cometeria, dentro da bateria, o
# vazamento que ela mede -- e e por isso que a pasta, o servidor e o numero de rodada abaixo nao
# existem em maquina nenhuma.
#
# Cada cena diz o VEREDITO ESPERADO E O MOTIVO, e nao um booleano: cena que reprova pelo rotulo
# errado conta como cena que nao reprova. Foi assim que a forma de unidade nua ficou tres rodadas
# "coberta" -- o portao reprovava alguma coisa em volta, e ninguem olhou qual rotulo era.
# O ALFABETO DA MEDIDA NAO E ESCRITO: ele sai de `chr()`, e a premissa de cada cena e afirmada ANTES
# de a cena servir. Alfabeto de medicao escrito como literal atravessa shell, arquivo e captura de
# tela e chega adulterado -- a sonda da propria auditoria dirigida foi corrompida assim nesta rodada.
# Entao as cenas de corrida MISTA montam o separador de `chr()` e conferem o byte, e a conferencia
# REPROVA em vez de medir errado.
BARRA_INVERTIDA = chr(92)
BARRA_NORMAL = chr(47)
assert ord(BARRA_INVERTIDA) == 92 and ord(BARRA_NORMAL) == 47, (
    "o alfabeto da medida chegou adulterado: `chr()` nao devolveu os bytes 92 e 47"
)


def _corrida(*separadores: str) -> str:
    """Uma corrida de separadores montada de `chr()`, com a premissa afirmada antes de servir.

    Cena montada com byte que nao e separador mediria outra coisa calada, e e assim que uma bateria
    fica verde sem exercitar o caminho que ela promete medir.
    """
    assert separadores, "corrida vazia: a cena nao teria separador nenhum"
    assert all(c in (BARRA_INVERTIDA, BARRA_NORMAL) for c in separadores), (
        "cena montada com byte que nao e separador de caminho"
    )
    return "".join(separadores)


def _mista(*separadores: str) -> str:
    """Uma corrida MISTA, que so serve se de fato tiver os DOIS bytes."""
    corrida = _corrida(*separadores)
    assert BARRA_INVERTIDA in corrida and BARRA_NORMAL in corrida, (
        "a corrida que esta cena chama de MISTA nao tem os dois bytes; ela mediria uma corrida pura"
    )
    return corrida


CENAS_DE_CAMINHO_ABSOLUTO = (
    # As quatro que o portao DEIXAVA PASSAR ate esta rodada, e que sao a forma dos dois incidentes.
    (r"guardada em D:\Pasta-de-dados\13_Conjunto_Qualquer.", "caminho absoluto de unidade",
     "docstring com unidade nua: a forma do primeiro incidente, que ficou 11 dias publica"),
    (r'alvo = sys.argv[1] if len(sys.argv) > 1 else r"D:\Pasta-de-dados\13_Conjunto_Qualquer"',
     "caminho absoluto de unidade",
     "default de argumento com unidade nua: a mesma linha, na forma que de fato vazou"),
    (r"BASE = r'E:\Pasta-exemplo\Contabil\2026'", "caminho absoluto de unidade",
     "constante de modulo com outra letra de unidade: a unidade nao precisa ser a do perfil"),
    (r"share = r'\\servidor01\compartilhado$'", "caminho absoluto de unidade",
     "caminho de rede: nenhuma das duas portas via esta forma antes desta rodada"),
    # As tres que o padrao congelado JA reprovava, e que tem de continuar reprovando COM O MESMO
    # ROTULO -- se elas passassem a sair como "caminho absoluto de unidade", o rotulo novo teria
    # engolido o antigo e a mensagem de falha mandaria a pessoa para a lista de permitidos errada.
    (r"x = r'C:\Users\Maria\dados'", "caminho de maquina",
     "caminho de usuario do Windows: continua no rotulo antigo, que e o que tem a lista certa"),
    (r"x = '/home/joao/dados'", "caminho de maquina",
     "caminho de usuario de Linux: nao tem letra de unidade, entao so o padrao congelado o pega"),
    (r"x = r'D:\orca\workspaces\projeto'", "caminho de maquina",
     "caminho completo de pasta de workspace: os dois padroes casam, e o congelado vem primeiro"),
    # A legitima, que tem de continuar passando: guarda que grita no legitimo acaba desligada.
    (r"Uso:  .venv\Scripts\python.exe scripts\e2e.py", None,
     "caminho RELATIVO do interpretador do projeto, escrito na linha de uso de quatro scripts"),
    # E as cenas novas desta rodada, que a tabela do relatorio nao tinha.
    (r"DESTINO = " + '"' + r"\\\\servidor02\\publico" + '"', "caminho absoluto de unidade",
     "caminho de rede ESCAPADO dentro de uma string Python: a forma em que ele de fato se escreve"),
    (r"share = r'\\srv-arq.local\dados'", "caminho absoluto de unidade",
     "servidor com hifen e ponto no nome: o padrao nao pode parar no primeiro caractere estranho"),
    (r"BASE = 'D:/Pasta-exemplo/sub'", "caminho absoluto de unidade",
     "unidade com barra para a frente, que e como o Python costuma escrever caminho do Windows"),
    (r"BASE = r'd:\pasta-exemplo\sub'", "caminho absoluto de unidade",
     "letra de unidade em minuscula: o padrao e insensivel a caixa, e ninguem escreve so maiuscula"),
    (r"caminho = Path(__file__).resolve().parents[1]", None,
     "a forma CERTA de derivar caminho neste repositorio: tem de passar, senao ninguem a usa"),
    (r"SPACES = " + '"' + r"[\\s\\u00a0]+" + '"', None,
     "classe de regex com barra de escape dobrada: nao e caminho de rede, e havia 17 assim na arvore"),
    (r'arquivos = {"python/python312._pth": b"python312.zip\n.\n..\\lib\n..\\app\n"}', None,
     "caminho RELATIVO com barra dobrada dentro de uma string: `..` nao e nome de servidor"),
    (r'"class C:\n    PADRAO = x\n"', None,
     "fonte Python sintetico dentro de uma string: `C:` seguido de `\\n` nao e caminho de unidade, e "
     "e por isso que o padrao exige dois caracteres de nome depois da barra"),
    # AS CENAS COLADAS, que esta rodada passou a pegar. Ate o aperto da ancora as tres PASSAVAM: `\b`
    # exigia fronteira de palavra antes da letra de unidade, e alfanumerico grudado nela apagava o
    # padrao com o caminho inteiro legivel. E a forma que a auditoria dirigida de 2026-12-15 mediu na
    # saida de OCR, e ela vale igual dentro de arquivo versionado.
    (r"livre9D:\Pasta-exemplo\sub", "caminho absoluto de unidade",
     "DIGITO colado na letra de unidade: a forma exata da corrupcao medida, e a que motivou o aperto"),
    (r"abcD:\Pasta-exemplo\sub", "caminho absoluto de unidade",
     "LETRA colada na letra de unidade: mesma classe, sem depender de o vizinho ser digito"),
    (r"nome_7E:\Pasta-exemplo\Contabil", "caminho absoluto de unidade",
     "colado depois de sublinhado e digito: `\\b` tambem nao via esta, porque sublinhado e de palavra"),
    # AS CENAS DE CORRIDA MISTA, que esta rodada devolveu a cobertura.
    #
    # ACHADO DA AUDITORIA DIRIGIDA: entre a base desta branch e o head da rodada 1, a corrida de
    # separadores que aceitava as duas barras MISTURADAS na mesma corrida virou duas alternativas de
    # corrida PURA -- so barra invertida, ou so barra normal --, e com isso a classe de corrida MISTA
    # saiu da cobertura do portao INTEIRO. Nao era vazamento presente: nas duas arvores, o conjunto de
    # linhas do padrao velho menos o conjunto do novo dava ZERO linha. Era cobertura do instrumento, e
    # e por isso que bloqueia antes de mesclar e nao depois.
    #
    # AS DUAS ORDENS, e nao uma: a corrida e mista nos dois sentidos, e cobrir so uma ordem deixaria a
    # outra metade da classe de fora sem ninguem ver. A premissa de cada cena -- que o separador
    # montado e mesmo o byte 92 ou o 47, e que a corrida dita MISTA tem os DOIS -- e afirmada em
    # `_mista` antes de a cena servir.
    ("BASE = " + chr(39) + "D:" + _mista(BARRA_INVERTIDA, BARRA_NORMAL) + "Pasta-exemplo" + chr(39),
     "caminho absoluto de unidade",
     "corrida MISTA na ordem invertida-normal, unidade NAO colada: o padrao da base reprovava esta "
     "cena, o head da rodada 1 a deixava passar, e e essa a regressao que este conserto desfaz"),
    ("BASE = " + chr(39) + "D:" + _mista(BARRA_NORMAL, BARRA_INVERTIDA) + "Pasta-exemplo" + chr(39),
     "caminho absoluto de unidade",
     "corrida MISTA na ordem normal-invertida, unidade NAO colada: a mesma classe no outro sentido, "
     "que uma alternativa de uma ordem so deixaria de fora"),
    ("total9D:" + _mista(BARRA_INVERTIDA, BARRA_NORMAL) + "Pasta-exemplo",
     "caminho absoluto de unidade",
     "corrida MISTA com a unidade COLADA: os dois eixos ao mesmo tempo, que e o cruzamento em que a "
     "cobertura se perdeu. A alternativa que contem barra invertida nao tem retrovisor NENHUM, entao "
     "no eixo da cola os 63 bytes de palavra sao UMA classe indistinguivel ao veredito, e esta cena "
     "representa a classe toda e nao um caso"),
    ("total9D:" + _mista(BARRA_NORMAL, BARRA_INVERTIDA) + "Pasta-exemplo",
     "caminho absoluto de unidade",
     "corrida MISTA colada na outra ordem: fecha o cruzamento dos dois eixos nos dois sentidos, e sem "
     "ela a metade normal-invertida do cruzamento ficaria sem cena"),
    ("const m = String(d).match(/http:" + _mista(BARRA_INVERTIDA, BARRA_NORMAL,
                                                BARRA_INVERTIDA, BARRA_NORMAL) + "loopback/)",
     "caminho absoluto de unidade",
     "corrida MISTA de comprimento 4 PRODUZIDA POR CONVENCAO: dentro de um literal de expressao "
     "regular do JavaScript cada barra normal se escreve escapada, e a convencao do JSON faz o mesmo, "
     "entao o esquema de URL chega ao padrao como letra colada mais dois-pontos mais quatro "
     "separadores misturados. Esta e a forma do CUSTO medido deste conserto -- a entrada de "
     "`frontend/e2e/jornada.mjs` no permitido --, e e ela que mostra por que a corrida mista NAO "
     "podia herdar a condicao de saida da barra normal pura: a mista tem custo de URL ESCAPADA, e "
     "nao de URL"),
)

# O QUE O PADRAO NOVO NAO VE, medido e com condicao de saida -- lacuna declarada, nao frase de
# cobertura. As duas formas abaixo sao reais e passam; elas estao aqui porque furo medido e divida
# com endereco, e furo calado e surpresa.
FORMAS_QUE_O_CAMINHO_ABSOLUTO_NAO_VE = {
    "primeiro segmento de um caractere": (
        r"BASE = r'D:\x\y'",
        "o padrao exige DOIS caracteres de nome depois da barra, e essa exigencia nao e enfeite: sem "
        "ela ele casa `class C:` seguido de barra-n dentro de um fonte sintetico e casa o proprio "
        "padrao de URL com senha do portao, isto e, o portao passaria a precisar de permissao para "
        "si mesmo. Uma pasta de raiz com UMA letra escapa. Condicao de saida: nao sai sem um leitor "
        "que saiba a diferenca entre texto e codigo, que nao se justifica aqui."
    ),
    "servidor de rede de um caractere": (
        r"share = r'\\a\b'",
        "o padrao exige servidor com pelo menos dois caracteres, pelo mesmo motivo: sem o minimo ele "
        "casa barra de escape dobrada seguida de qualquer letra, que e a forma de 17 das 19 "
        "ocorrencias da arvore. Servidor de rede de um caractere so escapa. Condicao de saida: nao "
        "sai -- baixar o minimo reabre os 17 falsos positivos e a guarda acaba desligada."
    ),
    "colado com corrida PURA de barra normal": (
        r"BASE = 'total9D:/Pasta-exemplo/sub'",
        "A LACUNA, DITA POR CLASSE E COM OS DOIS EIXOS. "
        "EIXO DA COLA: a alternativa que contem barra invertida nao tem retrovisor NENHUM, entao para "
        "ela o byte anterior e irrelevante e os 256 se comportam igual. Quem parte esse eixo e a "
        "ancora de palavra da alternativa de barra normal pura, e a particao TOTAL dos 256 bytes "
        "mede onde: os 63 bytes de palavra -- letra, digito e sublinhado -- passam, e os outros 193 "
        "reprovam. Os 63 sao UMA classe indistinguivel ao veredito, e nao 63 casos: as tres cenas "
        "coladas da bateria sao tres REPRESENTANTES do mesmo caso, e nao tres formas, e dizer 'das 4 "
        "formas coladas medidas, 3 reprovam e 1 escapa' contava representantes como se fossem "
        "classes. "
        "EIXO DO SEPARADOR: cruzado com a cola ha TRES classes de corrida -- pura de barra invertida, "
        "pura de barra normal, e MISTA. Antes deste conserto DUAS escapavam: esta, declarada, e a "
        "mista, que nao estava declarada em lugar nenhum -- e foi esse o achado que bloqueou a rodada "
        "1 da PR. Depois dele sobra UMA, que e esta. "
        "Condicao de saida, e ela vale SO para esta classe: a ancora teve de ficar na alternativa de "
        "barra normal pura porque sem ela o padrao casa esquema de URL -- a ultima letra do esquema "
        "ocupa o lugar da letra de unidade, e as duas barras normais depois dos dois-pontos sao a "
        "corrida. Medido no head final desta rodada, tirar a ancora das duas alternativas custa 155 "
        "linhas novas em 24 arquivos sobre os 195 de texto, das quais 154 sao esquema de URL (128 so "
        "no manifesto do npm) e UMA e a cena desta propria entrada -- isto e, a unica forma de fechar "
        "esta classe hoje tambem acende em toda URL do repositorio. Nao sai enquanto for assim: furo "
        "declarado com numero vale mais que guarda que grita no legitimo e acaba desligada. "
        "E A MISTA NAO HERDAVA ESTA CONDICAO, nem a favor nem contra, e e essa a correcao desta "
        "rodada: corrida mista TAMBEM tem custo de URL, mas de URL ESCAPADA -- uma linha, em "
        "`frontend/e2e/jornada.mjs`, adjudicada no permitido. Custo de uma entrada e custo pago; "
        "custo de 128 linhas de manifesto e guarda desligada. Foi por tratar os dois como o mesmo "
        "custo que a classe mista saiu da cobertura carregando a condicao de saida da classe vizinha."
    ),
}

# As formas VAZADAS, que nenhum permitido pode reabrir. Elas existem como tabela porque o teste de
# baixo as roda contra TODO arquivo da lista de permitidos, um por um.
FORMAS_VAZADAS_QUE_NAO_PODEM_REABRIR = (
    (rb"x = r'C:\Users\Maria\dados'", "caminho de maquina"),
    (rb"x = '/home/joao/dados'", "caminho de maquina"),
    (rb"x = r'D:\orca\workspaces\projeto'", "caminho de maquina"),
)


def test_a_bateria_do_caminho_absoluto_mede_as_duas_pontas():
    """EIXO: unidade nua e caminho de rede reprovam no PORTAO, e o legitimo continua passando.

    Motivo esperado, se falhar: o padrao novo saiu do portao, encolheu, ou engoliu o rotulo antigo.
    As quatro primeiras cenas sao as que o portao DEIXAVA PASSAR ate esta rodada, e sao a forma dos
    dois caminhos que de fato ficaram publicos nesta serie.

    O veredito conferido e o ROTULO, nao um booleano: cena que reprova pelo rotulo errado manda quem
    for consertar para a lista de permitidos errada, e la ela seria permitida por engano.
    """
    from guard_commit import check_content

    erradas = []
    for cena, esperado, motivo in CENAS_DE_CAMINHO_ABSOLUTO:
        medido = check_content(cena.encode("utf-8"))
        if medido != esperado:
            erradas.append((motivo, esperado, medido))
        assert len(motivo) > 40, f"cena sem motivo escrito: {motivo!r}"
    assert not erradas, (
        "cena da bateria com veredito errado (motivo, esperado, medido):\n"
        + "\n".join(f"  {m}\n      esperado {e!r}, medido {d!r}" for m, e, d in erradas)
    )
    # A BATERIA TEM DE TER OLHADO dos dois lados: so reprovacoes mede um padrao largo demais, e so
    # aprovacoes mede um padrao morto.
    # O PISO SOBE JUNTO COM AS CENAS NOVAS, e e por isso que ele nao e decorativo: piso que fica
    # parado deixa apagar uma cena sem ninguem ver. Ele subiu de 11 para 14 quando as tres cenas
    # COLADAS entraram, e desta rodada vai a 19 com as CINCO cenas de corrida MISTA -- as duas ordens
    # sem cola, as duas ordens com cola, e a corrida de comprimento 4 produzida por convencao de
    # escape. O piso das que passam continua em 5.
    reprovam = sum(1 for _, e, _ in CENAS_DE_CAMINHO_ABSOLUTO if e is not None)
    passam = sum(1 for _, e, _ in CENAS_DE_CAMINHO_ABSOLUTO if e is None)
    assert reprovam >= 19, (
        f"a bateria tem {reprovam} cena(s) que reprovam e o piso desta rodada e 19. Cena apagada sem "
        "o piso descer junto e exatamente o que o piso existe para pegar."
    )
    assert passam >= 5, (
        f"a bateria tem {passam} cena(s) que passam e o piso e 5. So reprovacoes mede um padrao largo "
        "demais, e padrao que grita no legitimo acaba desligado."
    )
    # E a bateria tem de ter medido as DUAS ORDENS da corrida mista: cobrir so uma ordem deixa metade
    # da classe de fora, e metade de classe coberta apresentada como classe e a forma deste defeito.
    mistas = [m for cena, e, m in CENAS_DE_CAMINHO_ABSOLUTO
              if e is not None and BARRA_INVERTIDA in cena and BARRA_NORMAL in cena]
    assert len(mistas) >= 5, (
        f"so {len(mistas)} cena(s) de corrida MISTA reprovam, e a classe tem dois eixos (ordem e "
        "cola) mais a forma produzida por convencao de escape. Faltando uma, a classe volta a ficar "
        "meio coberta -- que e o achado que bloqueou a rodada 1."
    )


def test_o_furo_do_caminho_absoluto_esta_declarado_e_medido():
    """O que o padrao novo NAO ve, afirmado como lacuna em vez de prometido como cobertura.

    Motivo esperado, se falhar: ou a deteccao dessas formas apareceu (bom: tire a entrada do furo e
    mova a cena para a bateria), ou o furo deixou de descrever a medida.
    """
    from guard_commit import check_content

    for forma, (cena, motivo) in FORMAS_QUE_O_CAMINHO_ABSOLUTO_NAO_VE.items():
        assert check_content(cena.encode("utf-8")) is None, (
            f"{forma}: a cena do furo passou a ser detectada. Se a deteccao existe agora, o furo tem "
            "de sair daqui e a cena vira caso positivo da bateria."
        )
        assert len(motivo) > 150, f"{forma}: motivo curto demais para um furo declarado"
        assert "ondicao de saida" in motivo, f"{forma}: furo sem condicao de saida"


def test_o_portao_e_a_sonda_de_caminho_absoluto_usam_o_mesmo_padrao():
    """As duas portas cobram a MESMA forma, e sobre o MESMO conjunto de arquivos.

    Motivo esperado, se falhar: o padrao de caminho absoluto saiu do portao, ou os dois divergiram,
    ou uma das duas listas de permitido ganhou um arquivo que a outra nao tem. Padrao em dois lugares
    que discordam deixa uma das duas portas aberta -- e este eixo passou tres rodadas com a porta do
    gancho aberta justamente porque a sonda morava so aqui.
    """
    from guard_commit import CAMINHO_ABSOLUTO_PERMITIDO, PERMITIDOS_POR_PADRAO, SECRET_PATTERNS

    assert "caminho absoluto de unidade" in SECRET_PATTERNS, (
        "o portao de commit perdeu o padrao de caminho absoluto de unidade. Ele e o que pega a linha "
        "ANTES de ela entrar, e e a forma dos dois vazamentos desta serie."
    )
    assert (SECRET_PATTERNS["caminho absoluto de unidade"].pattern.decode("utf-8")
            == SONDA_DE_CAMINHO_ABSOLUTO), (
        "o padrao do portao divergiu da sonda desta guarda. O portao diz QUAIS arquivos podem "
        "carregar a forma e a sonda diz QUANTAS linhas em cada um: expressoes diferentes fariam as "
        "duas contarem coisas diferentes, e a contagem deixaria de prender o permitido."
    )
    assert CAMINHO_ABSOLUTO_PERMITIDO == set(CAMINHO_ABSOLUTO_LEGITIMO), (
        f"o portao permite {sorted(CAMINHO_ABSOLUTO_PERMITIDO)} e esta guarda declara "
        f"{sorted(CAMINHO_ABSOLUTO_LEGITIMO)}. Arquivo permitido no portao e nao declarado aqui "
        "carrega a forma sem contagem que o prenda, que e um permitido cego."
    )
    # E as duas listas de permitido sao SEPARADAS. Fundi-las e exatamente o erro que o teste de
    # baixo mede, e aqui fica a forma dele: rotulo com permitido proprio, nao um permitido global.
    # Igualdade de CONTEUDO, e nao identidade de objeto: a mutacao que funde as duas listas escreve
    # `A | B` nas duas chaves, que sao objetos diferentes com o mesmo conteudo. Medido na bateria --
    # com `is not` esta asercao ficava verde debaixo da propria mutacao que ela existe para pegar.
    assert (PERMITIDOS_POR_PADRAO["caminho de maquina"]
            != PERMITIDOS_POR_PADRAO["caminho absoluto de unidade"]), (
        "as duas listas de permitido viraram a mesma. Cada permitido de caminho absoluto passaria a "
        "cegar aquele arquivo tambem para caminho de usuario e para pasta de workspace."
    )


def test_o_permitido_do_caminho_absoluto_nao_reabre_a_forma_vazada():
    """EIXO: nenhum dos permitidos novos deixa passar o que o padrao congelado pega.

    Motivo esperado, se falhar: os dois rotulos foram fundidos, ou um arquivo entrou na lista errada.
    Permitido largo demais e falha aberta, e falha aberta e pior que guarda ausente -- a pessoa que
    ve o arquivo na lista acredita que ele foi pensado.

    QUAIS ENTRADAS ESTE CASO MEDE, dito por ESTRUTURA e nao por digito: ele mede as entradas de
    `CAMINHO_ABSOLUTO_PERMITIDO` que NAO estao tambem em `CAMINHO_DE_MAQUINA_PERMITIDO`, e PULA as da
    intersecao -- nessas o portao e cego aos dois rotulos congelados, entao medir reabertura dentro
    delas nao mediria nada. Os dois numeros nao sao escritos em lugar nenhum desta docstring: eles sao
    COMPOSTOS no corpo, das proprias listas, e afirmados contra a contagem do laco. Esta e a quarta
    vez que um numero desta familia envelhece neste arquivo, e f-string como primeira instrucao nao
    vira docstring -- `__doc__` sairia `None` --, entao aqui fica a estrutura e o digito fica onde ha
    quem o reprove.

    O que prende as entradas puladas nao e este caso, e esta dito inteiro no comentario de
    `CAMINHO_ABSOLUTO_LEGITIMO`: os rotulos derivados, que nao tem permitido nenhum, e a contagem
    exata por arquivo em dois inventarios independentes, os dois fechando no head.
    """
    from pathlib import Path as _Path

    from guard_commit import (CAMINHO_ABSOLUTO_PERMITIDO, CAMINHO_DE_MAQUINA_PERMITIDO,
                              check_content)

    raiz = _Path(__file__).resolve().parents[1]
    reabertas = []
    medidos: set[str] = set()
    pulados: set[str] = set()
    cenas_medidas = 0
    for arquivo in sorted(CAMINHO_ABSOLUTO_PERMITIDO):
        if arquivo in CAMINHO_DE_MAQUINA_PERMITIDO:
            # ja tinha permissao declarada e contada no outro inventario: o portao e cego aos dois
            # rotulos congelados dentro dele, entao nao ha reabertura para medir aqui.
            pulados.add(arquivo)
            continue
        medidos.add(arquivo)
        for cena, rotulo in FORMAS_VAZADAS_QUE_NAO_PODEM_REABRIR:
            cenas_medidas += 1
            medido = check_content(cena, arquivo, raiz)
            if medido != rotulo:
                reabertas.append((arquivo, rotulo, medido))
    assert not reabertas, (
        "permitido de caminho absoluto que REABRIU uma forma vazada (arquivo, esperado, medido):\n"
        + "\n".join(f"  {a}: esperado {e!r}, medido {d!r}" for a, e, d in reabertas)
    )

    # A AFIRMACAO QUE SUBSTITUIU O "SETE DE DEZ" DIGITADO, e ela e contra as PROPRIAS listas: o laco
    # conta quantas entradas mediu e quantas pulou, e as duas contagens tem de bater com a particao
    # das duas listas. Numero digitado numa frase envelhece calado; numero composto reprova quando
    # mente. Os digitos aparecem SO na mensagem de assercao, que so e montada quando ja falhou.
    de_fora = set(CAMINHO_ABSOLUTO_PERMITIDO) - set(CAMINHO_DE_MAQUINA_PERMITIDO)
    intersecao = set(CAMINHO_ABSOLUTO_PERMITIDO) & set(CAMINHO_DE_MAQUINA_PERMITIDO)
    assert medidos == de_fora, (
        f"o laco mediu {len(medidos)} entrada(s) e as de fora da intersecao sao {len(de_fora)}. "
        f"Medidas e nao esperadas: {sorted(medidos - de_fora)}; esperadas e nao medidas: "
        f"{sorted(de_fora - medidos)}."
    )
    assert pulados == intersecao, (
        f"o laco pulou {len(pulados)} entrada(s) e a intersecao das duas listas tem {len(intersecao)}. "
        f"Puladas e nao esperadas: {sorted(pulados - intersecao)}; esperadas e nao puladas: "
        f"{sorted(intersecao - pulados)}."
    )
    assert len(medidos) + len(pulados) == len(CAMINHO_ABSOLUTO_PERMITIDO), (
        f"{len(medidos)} medidas mais {len(pulados)} puladas nao fecham as "
        f"{len(CAMINHO_ABSOLUTO_PERMITIDO)} entradas do permitido. A particao tem de ser TOTAL: "
        "entrada que nao cai num dos dois lados fica sem ninguem a conferir."
    )
    # E O LACO TEM DE TER OLHADO: zero cenas medidas passaria vazio por nao ter exercitado o caminho.
    assert cenas_medidas == len(medidos) * len(FORMAS_VAZADAS_QUE_NAO_PODEM_REABRIR), (
        f"o laco rodou {cenas_medidas} cena(s) e deveria rodar "
        f"{len(medidos) * len(FORMAS_VAZADAS_QUE_NAO_PODEM_REABRIR)} "
        f"({len(medidos)} entradas medidas x {len(FORMAS_VAZADAS_QUE_NAO_PODEM_REABRIR)} formas "
        "vazadas). Cena que nem alcanca o caminho que diverge fica verde cega para sempre."
    )
    assert medidos and pulados, (
        "um dos dois lados da particao ficou vazio: com `medidos` vazio este caso nao mede nada, e "
        "com `pulados` vazio as duas listas se fundiram sem ninguem ver."
    )

    # E o controle positivo do proprio permitido: a forma permitida PASSA no arquivo declarado e
    # REPROVA em qualquer outro. Permissao que valesse em toda parte nao seria permissao.
    declarado = sorted(CAMINHO_ABSOLUTO_PERMITIDO)[0]
    cena = rb"BASE = r'E:\Pasta-exemplo\Contabil\2026'"
    assert check_content(cena, declarado, raiz) is None, (
        f"o permitido nao vale no arquivo declarado ({declarado}); entao ele nao pode ser comitado"
    )
    assert check_content(cena, "src/safe_analytics/service.py", raiz) == "caminho absoluto de unidade", (
        "o permitido passou a valer fora do arquivo declarado"
    )


def test_os_dois_portoes_concordam_sobre_quais_arquivos_tambem():
    """EIXO: nenhum arquivo versionado pode ser reprovado pelo portao e invisivel a esta varredura.

    O teste que compara os dois padroes byte a byte nao pega esta porta, porque o padrao e o MESMO; o
    que divergia era o CONJUNTO DE ARQUIVOS sobre o qual cada um rodava. Medido antes desta rodada:
    `scripts/teste_sandbox.ps1` carrega duas linhas que o portao de commit reprova, e a varredura --
    que lia so `.py` -- nunca o via. A suite ficava verde em cima de um arquivo que o portao bloqueia,
    e o proximo commit que tocasse aquele arquivo seria barrado sem saida declarada: a pessoa
    descobre isso no meio de outro trabalho, e o reflexo e desligar o portao.

    Divergencia entre as duas portas e porta aberta NOS DOIS SENTIDOS: aqui ela bloqueava o legitimo,
    e na direcao oposta ela passaria o ilegitimo.

    Motivo esperado, se falhar: um arquivo versionado passou a ser reprovado pelo portao sem estar
    declarado aqui -- ou seja, ou o conteudo sai, ou ele entra na lista com motivo e contagem.
    """
    from pathlib import Path as _Path

    from guard_commit import (CAMINHO_ABSOLUTO_PERMITIDO, CAMINHO_DE_MAQUINA_PERMITIDO,
                              PERMITIDOS_POR_PADRAO, SECRET_PATTERNS, check_content)

    raiz = _Path(__file__).resolve().parents[1]
    universo = _universo_de_texto()
    # POR ROTULO, e nao so pelo veredito do portao. `check_content` aplica o permitido e devolve o
    # PRIMEIRO rotulo que casa: um arquivo que carregasse as duas formas sairia so com a primeira, e
    # a permissao da segunda ficaria sem ninguem a conferir. Entao aqui o cruzamento e padrao a
    # padrao, cada um contra a lista DAQUELE rotulo -- que e a forma que o permitido tem desde que
    # ele deixou de ser um so.
    reprovados: dict[str, str] = {}
    for nome in universo:
        try:
            bruto = (raiz / nome).read_bytes()
        except OSError:
            continue
        for rotulo, padrao in SECRET_PATTERNS.items():
            if nome in PERMITIDOS_POR_PADRAO.get(rotulo, frozenset()):
                continue
            if padrao.search(bruto):
                reprovados[nome] = rotulo
        # E o portao com o caminho REAL: e assim que ele roda no gancho, arquivo por arquivo.
        veredito = check_content(bruto, nome, raiz)
        if veredito is not None:
            reprovados[nome] = veredito

    assert not reprovados, (
        "arquivo versionado que o PORTAO DE COMMIT reprova e que esta varredura nao declara:\n"
        + "\n".join(f"  {nome}: {veredito}" for nome, veredito in sorted(reprovados.items()))
        + "\n\nOs dois portoes tem de concordar sobre QUAIS ARQUIVOS, e nao so sobre qual padrao. "
          "Enquanto nao concordam, a suite fica verde em cima de um arquivo que o commit bloqueia, e "
          "quem tocar nele descobre no meio de outro trabalho -- e desliga o portao."
    )
    # E o outro sentido: arquivo permitido no portao tem de estar DENTRO do universo que a varredura
    # olha, senao a permissao vale sobre algo que ninguem conta. Vale para as DUAS listas.
    fora_do_universo = sorted((set(CAMINHO_DE_MAQUINA_PERMITIDO) | set(CAMINHO_ABSOLUTO_PERMITIDO))
                              - set(universo))
    assert not fora_do_universo, (
        f"arquivo permitido no portao que a varredura nem olha: {fora_do_universo}. A permissao "
        "existe para ser contada, e contagem sobre arquivo invisivel nao prende nada."
    )
    # E a guarda tem de ter OLHADO por rotulo: sem permissao nenhuma exercitada, o cruzamento acima
    # passaria por nao haver nada para cruzar.
    assert len(CAMINHO_ABSOLUTO_PERMITIDO) >= 10 and len(CAMINHO_DE_MAQUINA_PERMITIDO) >= 3
    # E a guarda tem de ter OLHADO: o universo inclui os tipos que nao sao `.py`, que e onde a
    # divergencia morava.
    assert any(not nome.endswith(".py") for nome in CAMINHO_DE_MAQUINA_PERMITIDO), (
        "nenhum arquivo que nao e .py esta na lista de permitidos; a divergencia que esta guarda "
        "fecha era exatamente num `.ps1`, e sem ele o cruzamento nao mede o caso que aconteceu"
    )


def test_a_verificacao_derivada_pega_o_nome_de_quem_roda():
    """EIXO: nome da maquina e nome da pasta de trabalho, derivados, reprovam em arquivo versionado.

    Motivo esperado, se falhar: a verificacao derivada saiu, ou deixou de ser usada por uma das duas
    portas. A docstring e a mensagem de falha da varredura prometem "nome de maquina" desde que o
    padrao existe, e o padrao congelado nunca teve isso: o nome desta maquina entrava em qualquer
    arquivo versionado e as duas portas passavam caladas.

    O nome NUNCA e escrito: ele e derivado aqui, usado em memoria e descartado. Escreve-lo seria
    cometer o vazamento dentro da guarda que o proibe, num repositorio que vai a publico -- e e por
    isso que esta parte nao cabe no padrao congelado que o portao compara byte a byte.
    """
    from pathlib import Path as _Path

    from guard_commit import check_content, nome_da_maquina, nome_da_pasta_de_trabalho, padroes_derivados

    raiz = _Path(__file__).resolve().parents[1]
    derivados = padroes_derivados(raiz)
    maquina, motivo_maquina = nome_da_maquina()
    pasta, motivo_pasta = nome_da_pasta_de_trabalho(raiz)

    # A guarda tem de ter OLHADO: nenhum dos dois derivado e tao suspeito quanto os dois.
    assert derivados or (motivo_maquina and motivo_pasta), (
        "nenhum padrao derivado entrou e nenhum motivo foi declarado: a verificacao esta cega"
    )

    for rotulo, nome in (("nome de maquina", maquina), ("pasta de workspace", pasta)):
        if nome is None:
            continue  # inaplicavel nesta maquina, com o motivo medido no caso de baixo
        # Arquivo sintetico CARREGANDO o nome derivado: reprova, e reprova com o rotulo certo.
        com = f'ALVO = "{nome}"\n'.encode("utf-8")
        assert check_content(com, "", raiz) == rotulo, (
            f"{rotulo}: conteudo carregando o nome derivado passou pelo portao"
        )
        # O MESMO conteudo sem o nome: passa. Guarda que reprova tudo nao reprova nada.
        sem = com.replace(nome.encode("utf-8"), b"nome-que-nao-e-de-ninguem")
        assert check_content(sem, "", raiz) is None, (
            f"{rotulo}: o conteudo sem o nome derivado tambem reprovou; o padrao esta largo demais"
        )
        # E fronteira de palavra: o nome colado dentro de outra palavra NAO conta.
        colado = f'x = "prefixo{nome}sufixo"\n'.encode("utf-8")
        assert check_content(colado, "", raiz) is None, (
            f"{rotulo}: o padrao derivado casou o nome dentro de outra palavra, sem fronteira"
        )
        # E o permitido do padrao congelado NAO alcanca o derivado: nem nos definidores.
        assert check_content(com, "tests/test_identidade_auditoria.py", raiz) == rotulo, (
            f"{rotulo}: o permitido do congelado passou a valer para o derivado"
        )


def test_o_ramo_de_nome_generico_demais_esta_declarado_e_medido():
    """O que acontece quando o nome derivado e generico demais: INAPLICAVEL, com o motivo nomeado.

    A escolha entre "inaplicavel" e "acusa" e deliberada e fica presa aqui. Uma maquina chamada
    `test` ou `dev` faria a busca acusar o repositorio inteiro, e guarda que grita no legitimo acaba
    desligada -- e o mesmo principio que deixou `.venv` fora do padrao congelado. Entao nome generico
    demais nao e procurado, e a verificacao DIZ que nao esta sendo aplicada.

    Motivo esperado, se falhar: o ramo mudou de comportamento sem a escolha ser revista -- passou a
    acusar, ou passou a calar sem dizer.
    """
    from pathlib import Path as _Path

    from guard_commit import GENERICOS_DEMAIS, MINIMO_DO_NOME, _procuravel, motivos_de_inaplicavel

    # Nome curto, nome generico, nome vazio e nome com caractere estranho: nenhum e procurado, e
    # cada um diz por que.
    for entrada, pedaco in (("pc", "minimo"), ("desktop", "genericos"), ("", "nao foi possivel"),
                            ("nome com espaco", "caractere")):
        nome, motivo = _procuravel(entrada)
        assert nome is None, f"{entrada!r} foi aceito como procuravel; ele acusaria o legitimo"
        assert pedaco in motivo, f"{entrada!r}: o motivo nao diz o que esta errado: {motivo!r}"
        assert len(motivo) > 40, f"{entrada!r}: motivo curto demais"

    # E um nome que PASSA o crivo e de fato procurado -- senao o crivo reprovaria tudo.
    nome, motivo = _procuravel("maquina-de-alguem")
    assert nome == "maquina-de-alguem" and motivo == "", f"nome legitimo recusado: {motivo!r}"
    assert len(GENERICOS_DEMAIS) >= 20 and MINIMO_DO_NOME >= 5, (
        "a lista de genericos ou o minimo encolheu; o crivo pode ter deixado de crivar"
    )

    # E quando um derivado nao entra, o motivo esta disponivel para a varredura dizer -- em vez de o
    # eixo sumir calado, que e a classe de defeito desta rodada.
    motivos = motivos_de_inaplicavel(_Path(__file__).resolve().parents[1])
    for rotulo, motivo in motivos.items():
        assert len(motivo) > 40, f"{rotulo}: inaplicavel sem motivo escrito"


def test_o_furo_do_nome_nu_de_pasta_esta_declarado_e_medido():
    """O furo que sobra depois da derivacao: nome NU de pasta que nao e o desta arvore.

    Qualquer palavra pode ser nome de pasta, entao o eixo e genuinamente indetectavel em geral. O que
    a derivacao cobre e o nome da pasta EM QUE A VERIFICACAO RODA, que e precisamente o nome que
    vaza. O resto e furo, e este caso afirma que ele NAO e detectado -- lacuna medida, nao prometida.

    Motivo esperado, se falhar: ou a deteccao generica desse eixo apareceu (bom: tire o furo e mova a
    cena para os casos positivos), ou o furo deixou de descrever a medida.
    """
    from pathlib import Path as _Path

    from guard_commit import check_content

    raiz = _Path(__file__).resolve().parents[1]
    # Nome nu de pasta que nao e o desta arvore nem de maquina nenhuma: NAO detectado.
    assert check_content(b'rel = caminho.split("uma-pasta-qualquer/")[-1]', "", raiz) is None, (
        "o nome nu de pasta desconhecido passou a ser detectado. Se a deteccao generica existe agora, "
        "o furo declarado tem de sair e esta cena vira caso positivo."
    )
    # E a forma de CAMINHO COMPLETO do mesmo vazamento continua pega, genericamente.
    assert check_content(rb"C:\orca\workspaces\uma-pasta-qualquer\x", "", raiz) == "caminho de maquina"
    # O furo tem motivo e condicao de saida escritos.
    assert len(FURO_DO_NOME_NU_DE_PASTA) > 200, "o furo do nome nu esta sem motivo escrito"
    assert "ondicao de saida" in FURO_DO_NOME_NU_DE_PASTA, "o furo esta sem condicao de saida"
    # E o literal de nome de pasta NAO voltou ao padrao congelado: ele era um nome de maquina dentro
    # do padrao que existe para manter esses nomes fora de um repositorio publico.
    assert "workspaces" in PADRAO_DE_CAMINHO_DE_MAQUINA, "a forma generica do caminho completo saiu"
    assert PADRAO_DE_CAMINHO_DE_MAQUINA.count("|") == 3, (
        f"o padrao congelado mudou de tamanho: {PADRAO_DE_CAMINHO_DE_MAQUINA!r}. Alternativa nova "
        "nele tem de ser GENERICA -- nome proprio de maquina ou de pasta nao entra em padrao escrito."
    )


def test_a_prosa_do_modulo_do_cofre_diz_o_medido():
    """EIXO: a docstring do modulo que define a verdade do cofre nao pode contradizer o modulo.

    Motivo esperado, se falhar: a prosa voltou a negar o mapa inverso que mora ali, ou voltou a
    apontar a funcao para `service`, ou voltou a cravar um numero de chamadores em prosa solta.
    """
    import re as _re
    from pathlib import Path as _Path

    raiz = _Path(__file__).resolve().parents[1]
    modulo = raiz / "src" / "safe_analytics" / "rotulos_auditoria.py"
    fonte = modulo.read_text(encoding="utf-8")
    docstring = fonte.split('"""')[1]

    assert FRASE_QUE_MENTIA not in docstring, (
        f"a prosa voltou a dizer {FRASE_QUE_MENTIA!r}, e `GRAVADOS_0_22` -- rotulo -> codigo para os "
        "oito enums -- mora neste mesmo arquivo. Prosa que nega o proprio modulo desorienta quem "
        "procura o mecanismo, e este e o primeiro arquivo onde alguem procura."
    )
    assert "GRAVADOS_0_22" in docstring, (
        "a prosa nao nomeia `GRAVADOS_0_22` como o mapa inverso que mora aqui. O leitor tem de saber "
        "que ele existe e que e congelado, senao procura em outro modulo."
    )
    assert "identidade.codigo_de_rotulo" in docstring, (
        "a prosa nao aponta para `identidade.codigo_de_rotulo`, que e onde a funcao mora. "
        "`service._codigo_de_rotulo` e so o nome reimportado."
    )
    # E o fato contavel nao volta para a prosa: numero de chamadores escrito em palavra ou digito.
    numeros = _re.findall(r"\b(um|dois|tres|quatro|cinco|seis|sete|oito|\d+)\s+chamador", docstring)
    assert not numeros, (
        f"a prosa voltou a cravar o numero de chamadores ({numeros}). Fato contavel vem de onde um "
        "teste o prende: test_os_chamadores_do_mapa_inverso_estao_inventariados."
    )
    assert "test_os_chamadores_do_mapa_inverso_estao_inventariados" in docstring, (
        "a prosa tirou o numero e nao disse onde ele e conferido; o leitor fica sem o inventario."
    )
