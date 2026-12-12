"""Os rotulos que a versao 0.22 GRAVOU NO DISCO, por enum, com o codigo de cada um. NUNCA SE MOVE.

Esta e a testemunha independente de `src/safe_analytics/rotulos_auditoria.GRAVADOS_0_22`, e existe
porque aquela tabela e o artefato de que depende a leitura do cofre: ela traduz o texto gravado num
dossie antigo para o codigo por onde o programa decide. Chave errada ali -- um til perdido em
"Não sustentada", por exemplo -- faz um achado NAO SUSTENTADO, o pior da escala, aparecer na tela
como alerta brando, sem nenhum teste vermelho. Medido: era o caso de 8 dos 23 rotulos.

## DOIS FATOS DIFERENTES, DOIS ARQUIVOS, E ELES NAO PODEM SER FUNDIDOS

Este arquivo e `tests/rotulos_0_22.py` parecem o mesmo e sao coisas opostas. Quem fundir os dois
reabre, pela porta do teste, exatamente o defeito que o commit 4 consertou:

| arquivo | de que fato ele e testemunha | ele se move? |
|---|---|---|
| `tests/rotulos_0_22.py` | os rotulos que o produto USA HOJE na tela e nos documentos | **SIM**, quando um rename e declarado |
| este arquivo | os rotulos que a versao 0.22 ESCREVEU NO DISCO de clientes | **NUNCA** |

Renomear um rotulo de exibicao e uma operacao legitima e ja aceita (o rename declarado). Mas o
arquivo que um cliente tem no cofre dele nao muda de texto porque alguem reescreveu a redacao da
tela. Entao:

  - a testemunha do fato de hoje TEM de acompanhar o rename -- e `tests/rotulos_0_22.py` acompanha.
  - a testemunha do fato gravado NAO pode acompanhar -- e este arquivo nao acompanha.

**NAO troque a comparacao por `set(tabela) == set(ENUMS[nome].values())`.** Parece a simplificacao
obvia e e armadilha: compara a tabela do cofre com os rotulos DE HOJE, entao um rename declarado
deixa o teste vermelho e empurra quem conserta a renomear as chaves da tabela do cofre -- que e o
defeito do commit 4 inteiro, de volta, agora com um teste exigindo que ele volte.

## POR QUE ESCRITO A MAO, E NAO DERIVADO

Testemunha derivada de `GRAVADOS_0_22` nao testemunha nada: ela concorda com o que for escrito la.
Testemunha derivada de `ENUMS` e a armadilha do paragrafo acima. Os 23 pares abaixo foram conferidos
um por um contra o que a 0.22 gravava (`git show 9c96cdd:src/safe_analytics/evidence.py`,
`audit_checks.py`, `service.py`), e e so isso que faz deles prova.
"""

from __future__ import annotations

# rotulo gravado -> codigo, por enum. 23 pares, nenhum derivado, nenhum movel.
GRAVADOS_NO_DISCO_0_22 = {
    "situacao": {
        "Apta": "apta",
        "Apta com ressalvas": "apta_com_ressalvas",
        "Não apta": "nao_apta",
    },
    "decisao": {
        "Aprovado": "aprovado",
        "Aprovado com ressalvas": "aprovado_com_ressalvas",
        "Reprovado": "reprovado",
    },
    "checklist": {
        "Conforme": "conforme",
        "Atenção": "atencao",
        "Não conforme": "nao_conforme",
        "Não aplicável": "nao_aplicavel",
    },
    "reproducao": {
        "Reproduzido": "reproduzido",
        "Divergente": "divergente",
        "Fonte alterada": "fonte_alterada",
        "Com erro": "com_erro",
    },
    "relevancia": {
        "Alta": "alta",
        "Moderada": "moderada",
        "Baixa": "baixa",
        "Limitação": "limitacao",
        "Não sustentada": "nao_sustentada",
    },
    "avaliacao": {
        "Adequado": "adequado",
        "Atenção": "atencao",
        "Insuficiente": "insuficiente",
        "Não aplicável": "nao_aplicavel",
    },
    "severidade": {
        "Alta": "alta",
        "Média": "media",
    },
    "faixa": {
        "Alta": "alta",
        "Adequada": "adequada",
        "Baixa": "baixa",
        "Insuficiente": "insuficiente",
    },
}
