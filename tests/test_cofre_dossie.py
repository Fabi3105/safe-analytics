"""O formato com que o dossie fica GRAVADO no cofre, e o unico lugar que le rotulo de proposito.

Por que existe um teste so para o formato de armazenamento: o `sha256` e calculado sobre o JSON
inteiro do dossie (`service.py:958`) e a revisao do auditor fica presa a esse hash exato
(`service.py:912-914`: hash diferente vira `revisao_anterior`). Entao trocar a chave de um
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

from test_dossie import criar, servico  # noqa: F401  (fixture)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
DOSSIE_CONGELADO = FIXTURES / "dossie_0_22_0.json"
REVISAO_CONGELADA = FIXTURES / "revisao_0_22_0.json"

# As chaves gravadas, escritas a mao. Nao vem de mapa de rotulo de proposito: ver o cabecalho.
CHAVES_DE_CONTAGEM = ["Reproduzido", "Divergente", "Fonte alterada", "Com erro"]
CHAVES_DE_CHECKLIST = ["Conforme", "Atenção", "Não conforme", "Não aplicável"]


def congelado() -> dict:
    return json.loads(DOSSIE_CONGELADO.read_text(encoding="utf-8"))


def _hash_do_dossie(dossie: dict) -> str:
    """O mesmo calculo de `service.generate_dossier`, sobre o dossie sem o campo `sha256`."""
    sem_hash = {chave: valor for chave, valor in dossie.items() if chave != "sha256"}
    bruto = json.dumps(sem_hash, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


def test_fixture_congelada_confere_com_o_proprio_hash():
    """Se a fixture for editada a mao, o hash gravado deixa de fechar e ela para de provar nada."""
    dossie = congelado()
    assert _hash_do_dossie(dossie) == dossie["sha256"], (
        "o dossie congelado nao confere com o sha256 gravado nele. A fixture foi editada, e ela so "
        "vale como prova de leitura nao destrutiva enquanto for byte a byte o que a versao 0.22.0 "
        "gravou. Para trocar de fixture, gere outra na versao que se quer congelar."
    )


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
    assert _hash_do_dossie(gravado) == gravado["sha256"], "o hash gravado nao confere com o dossie gravado"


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
