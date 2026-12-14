"""O formato com que o dossie fica GRAVADO no cofre, e o unico lugar que le rotulo de proposito.

Por que existe um teste so para o formato de armazenamento: o `sha256` e calculado sobre o dossie
inteiro, na forma canonica (`evidence.hash_do_dossie`, chamado por `service.generate_dossier`), e a
revisao do auditor fica presa a esse hash exato (`service.get_dossier`: hash diferente vira
`revisao_anterior`). Entao trocar a chave de um
dicionario gravado nao e refatoracao, e desligar silenciosamente toda revisao ja registrada. Os dois
dicionarios chaveados por rotulo em portugues -- `reprodutibilidade.contagem` e
`parecer.checklist` -- ficam gravados exatamente como hoje, para sempre, e este arquivo e o que
cobra isso.

Em todo o resto do produto, rotulo e so texto de apresentacao e identidade e codigo. Aqui e ao
contrario de proposito: as chaves em portugues estao escritas a mao, sem vir de mapa nenhum, porque
elas nao sao rotulo -- sao formato de arquivo. Se viessem do mapa, renomear um rotulo renomearia a
chave gravada, que e justamente o que nao pode acontecer.

A fixture `dossie_0_22_0.json` e um dossie de verdade, gerado na `main` da versao 0.22.0 com os
dados sinteticos de `test_dossie.py`, com um painel divergente e uma revisao registrada com o rotulo
antigo. Ela nao e regerada: e prova de leitura nao destrutiva, e para isso ela tem de ser um arquivo
que o codigo novo nunca escreveu.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from safe_analytics.evidence import REGRA_DO_HASH, hash_do_dossie
from test_dossie import criar, servico  # noqa: F401  (fixture)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
DOSSIE_CONGELADO = FIXTURES / "dossie_0_22_0.json"
REVISAO_CONGELADA = FIXTURES / "revisao_0_22_0.json"

# As chaves gravadas, escritas a mao. Nao vem de mapa de rotulo de proposito: ver o cabecalho.
CHAVES_DE_CONTAGEM = ["Reproduzido", "Divergente", "Fonte alterada", "Com erro"]
CHAVES_DE_CHECKLIST = ["Conforme", "Atenção", "Não conforme", "Não aplicável"]


def congelado() -> dict:
    return json.loads(DOSSIE_CONGELADO.read_text(encoding="utf-8"))


def _hash_da_era_0_22(dossie: dict) -> str:
    """O calculo do hash COMO ELA ERA na 0.22.0: o JSON do dossie em PRECISAO TOTAL.

    Isto nao e uma segunda regra de canonicalizacao do produto -- e um REGISTRO HISTORICO, e so a
    fixture congelada o usa. A regra do produto e uma so, `evidence.hash_do_dossie`, e
    `tests/test_hash_do_dossie.py` cobra que ela nao tenha copia no fonte.

    Esta forma existe aqui porque a fronteira de era e um FATO MEDIDO que precisa ficar afirmado:
    `sha256` de dossie gravado antes desta versao foi calculado assim, e recomputa-lo com o codigo
    de hoje da outro valor. E e exatamente por isso que nenhum caminho do produto recomputa hash
    guardado.
    """
    sem_hash = {chave: valor for chave, valor in dossie.items() if chave != "sha256"}
    bruto = json.dumps(sem_hash, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


def test_fixture_congelada_confere_com_o_hash_da_propria_era():
    """Se a fixture for editada a mao, o hash gravado deixa de fechar e ela para de provar nada."""
    dossie = congelado()
    assert _hash_da_era_0_22(dossie) == dossie["sha256"], (
        "o dossie congelado nao confere com o sha256 gravado nele, pela regra da propria era. A "
        "fixture foi editada, e ela so vale como prova de leitura nao destrutiva enquanto for byte "
        "a byte o que a versao 0.22.0 gravou. Para trocar de fixture, gere outra na versao que se "
        "quer congelar."
    )


def test_a_fronteira_de_era_do_hash_e_um_fato_medido():
    """O dossie de ontem NAO fecha pela regra de hoje -- e isso nao invalida dossie nenhum.

    O hash passou a sair da forma CANONICA do dossie (nove digitos significativos), porque em
    precisao total ele cobria um qui-quadrado de soma paralela e o mesmo dossie dava hash diferente
    a cada calculo. Dossie ja emitido guarda o valor antigo, e continua valendo: a revisao do
    auditor compara o que ELA gravou com o campo GRAVADO no dossie, sem recomputar nada
    (`service.get_dossier`), e `tests/test_hash_do_dossie.py` cobra que nenhum caminho de codigo
    recompute e compare hash guardado.

    Este caso existe para a fronteira ficar AFIRMADA, e nao descoberta por acidente por quem
    recomputar um dossie antigo daqui a um ano e achar que o cofre foi adulterado.
    """
    dossie = congelado()
    assert hash_do_dossie(dossie) != dossie["sha256"], (
        "o dossie da 0.22.0 passou a fechar pela regra de hoje. Se a regra do hash voltou a ser a "
        "de precisao total, a reprodutibilidade do selo caiu junto; se a fixture foi regerada, ela "
        "deixou de ser prova de leitura nao destrutiva."
    )
    assert "regra_do_hash" not in dossie, (
        "a fixture da era antiga nao pode ter o campo de regra: ele entrou com a regra nova, e e a "
        "AUSENCIA dele que diz que este dossie e de antes."
    )


# O identificador tem de ser 32 digitos hexadecimais: `Service._load` recusa qualquer outra forma.
ANALISE_DA_ERA_ANTIGA = "a1b2c3d4e5f60718293a4b5c6d7e8f90"


def test_dossie_da_era_antiga_atravessa_a_leitura_de_verdade_sem_migracao(servico):
    """O ACEITE do item 4: nenhum dossie ja gravado e invalidado quando a regra do selo muda.

    Nao basta afirmar que o produto nao recomputa hash guardado -- isso esta cobrado por `ast` em
    `tests/test_hash_do_dossie.py`. Aqui o dossie da era antiga passa pelo CAMINHO DE VERDADE
    (`Service.get_dossier`, que le o cofre e normaliza), e se mede o que sai do outro lado:

      - ele e lido inteiro, e o `sha256` gravado continua sendo o que esta la;
      - a revisao registrada na era antiga continua PRESA a ele, e nao escorrega para
        `revisao_anterior` -- que e o que aconteceria se alguem passasse a recomputar o hash;
      - o campo de era e ACRESCIMO puro: dossie antigo simplesmente nao o tem, e nada no caminho de
        leitura exige que ele exista. E isso que significa "cabe sem migracao de cofre".

    A fixture e um arquivo que o codigo de hoje NUNCA escreveu, e e isso que a torna prova.
    """
    service, _fonte = servico
    dossie, revisao = congelado(), json.loads(REVISAO_CONGELADA.read_text(encoding="utf-8"))
    service.vault.write_json(f"auditorias/{ANALISE_DA_ERA_ANTIGA}", dossie)
    service.vault.write_json(f"revisoes/{ANALISE_DA_ERA_ANTIGA}", revisao)
    service.vault.write_json(f"analises/{ANALISE_DA_ERA_ANTIGA}", {
        "id": ANALISE_DA_ERA_ANTIGA, "nome": "Era antiga", "paineis": [],
        "fonte": {"tipo": "arquivo", "caminho": "sintetica.csv", "tabelas": [], "ligacoes": []}})

    lido = service.get_dossier(ANALISE_DA_ERA_ANTIGA)
    assert lido and lido["sha256"] == dossie["sha256"], (
        "a leitura mexeu no selo gravado. O dossie guardado e o que a revisao assinou: nem o hash "
        "nem o conteudo podem ser reescritos na leitura."
    )
    assert "regra_do_hash" not in lido, (
        "a leitura ENXERTOU o campo de era num dossie antigo. O campo diz qual regra PRODUZIU o "
        "selo; preenche-lo na leitura faria o dossie afirmar uma regra que nao foi a dele."
    )
    assert lido["revisao"] and not lido["revisao_anterior"], (
        "a revisao da era antiga deixou de estar presa ao dossie dela. Se ela virou "
        "`revisao_anterior`, algum caminho passou a recomputar o hash guardado -- e ai TODO dossie "
        "emitido antes desta versao perde a revisao em silencio, que e exatamente o dano que a "
        "mudanca de regra do selo nao pode causar."
    )
    assert lido["revisao"]["dossie_sha256"] == dossie["sha256"]


def test_fixture_congelada_tem_o_ramo_divergente_e_a_revisao_antiga():
    """Sem painel divergente e sem revisao, a fixture passaria vazia nos testes que dependem dela."""
    dossie = congelado()
    revisao = json.loads(REVISAO_CONGELADA.read_text(encoding="utf-8"))
    assert dossie["reprodutibilidade"]["contagem"]["Divergente"] >= 1
    assert any(painel.get("diagnostico") for painel in dossie["reprodutibilidade"]["paineis"])
    assert dossie["pontos"], "a fixture precisa de ponto de auditoria para medir severidade"
    assert revisao["dossie_sha256"] == dossie["sha256"], "a revisao congelada tem de ser a do dossie congelado"


def test_dicionarios_gravados_mantem_as_chaves_em_portugues():
    """A fixture de 0.22.0: formato de ontem, e e este que o hash de ontem prende."""
    dossie = congelado()
    assert list(dossie["reprodutibilidade"]["contagem"]) == CHAVES_DE_CONTAGEM
    assert list(dossie["parecer"]["checklist"]) == CHAVES_DE_CHECKLIST


def test_dossie_novo_grava_as_mesmas_chaves_em_portugues(servico):
    """E o formato de hoje tem de ser o mesmo, senao o cofre passa a ter dois formatos.

    Este e o teste que a mutacao de rotulo nao pode quebrar: as chaves aqui estao escritas a mao,
    entao trocar o texto de um rotulo no mapa nao mexe nelas. Se um dia alguem fizer as chaves
    saírem do mapa, esta asercao fica vermelha com a mutacao -- e e esse o aviso.
    """
    service, fonte = servico
    doc = criar(service, fonte)
    service.generate_dossier(doc["id"])
    gravado = service.vault.read_json(f"auditorias/{doc['id']}")
    assert list(gravado["reprodutibilidade"]["contagem"]) == CHAVES_DE_CONTAGEM
    assert list(gravado["parecer"]["checklist"]) == CHAVES_DE_CHECKLIST
    assert hash_do_dossie(gravado) == gravado["sha256"], "o hash gravado nao confere com o dossie gravado"
    assert gravado["regra_do_hash"] == REGRA_DO_HASH, "o dossie novo tem de dizer por qual regra o selo saiu"


@pytest.mark.parametrize("campo", ["status", "situacao", "avaliacao", "relevancia", "severidade", "faixa"])
def test_fixture_congelada_tem_os_rotulos_de_ontem_nos_campos_de_enum(campo):
    """Mapa do que a fixture cobre: so os campos presentes nela podem ser medidos por ela."""
    dossie = congelado()
    presentes = {
        "status": [item["status"] for item in dossie["checklist"]] + [p["status"] for p in dossie["reprodutibilidade"]["paineis"]],
        "situacao": [dossie["parecer"]["situacao"]],
        "avaliacao": [item["avaliacao"] for item in dossie["criterios_analise"]],
        "relevancia": [item["relevancia"] for item in dossie["resultados"]],
        "severidade": [ponto["severidade"] for ponto in dossie["pontos"]],
        "faixa": [dossie["aptidao"]["faixa"]],
    }[campo]
    assert presentes and all(isinstance(valor, str) and valor for valor in presentes)
