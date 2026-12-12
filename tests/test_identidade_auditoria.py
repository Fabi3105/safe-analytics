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
    ("src/safe_analytics/identidade.py", "derivar"):
        "deriva o codigo do rotulo gravado em dossie de antes do passo 4",
    ("src/safe_analytics/identidade.py", "texto_da_trilha"):
        "resolve o rotulo de entrada antiga da trilha, que e append-only e nao se reescreve",
    ("src/safe_analytics/identidade.py", "divergencia_do_par"):
        "confere se o rotulo gravado resolve para o codigo gravado, e nomeia quando nao",
    ("src/safe_analytics/service.py", "save_review"):
        "aceita decisao de revisao vinda de cliente antigo, que manda o rotulo em vez do codigo",
}

# A frase falsa que foi corrigida. Ela nao pode voltar: o teste reprova se voltar, com o texto.
FRASE_QUE_MENTIA = "nao ha mapa inverso neste modulo"


def _chamadas_por_funcao(caminho, nomes: set[str]) -> set[tuple[str, str]]:
    """Para cada funcao do modulo, se ela chama algum dos nomes dados. (arquivo, funcao)."""
    import ast

    achados: set[tuple[str, str]] = set()
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    rel = caminho.as_posix().split("petrel/")[-1]
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dentro in ast.walk(no):
            if isinstance(dentro, ast.Call):
                chamada = dentro.func.id if isinstance(dentro.func, ast.Name) else getattr(dentro.func, "attr", "")
                if chamada in nomes:
                    achados.add((rel, no.name))
    return achados


def test_os_chamadores_do_mapa_inverso_estao_inventariados():
    """EIXO: chamador novo do mapa inverso reprova NOMEANDO a funcao, e chamador que saiu tambem.

    Motivo esperado, se falhar: o mapa inverso rotulo -> codigo ganhou (ou perdeu) um chamador. Ele e
    o unico lugar do backend onde rotulo volta a virar identidade, e cada chamador novo e uma porta
    nova para o defeito R1 -- entao o numero nao fica em prosa solta num comentario, fica aqui.
    """
    from pathlib import Path as _Path

    raiz = _Path(__file__).resolve().parents[1]
    nomes = {"codigo_de_rotulo", "_codigo_de_rotulo"}
    medidos: set[tuple[str, str]] = set()
    for modulo in sorted((raiz / "src" / "safe_analytics").glob("*.py")):
        medidos |= {(f"src/safe_analytics/{modulo.name}", funcao)
                    for _, funcao in _chamadas_por_funcao(modulo, nomes)}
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
