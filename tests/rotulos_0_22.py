"""Os rotulos de exibicao que, na versao 0.22, tambem sao a identidade logica dos enums de auditoria.

Conjunto congelado, nao uma leitura do codigo: ele existe justamente para reprovar quando o codigo
muda. Quem renomeia um rotulo tem de vir aqui e decidir, em vez de ver o teste ficar verde sozinho.

Usado por tests/test_e2e_sem_rotulo.py (nenhum destes pode virar conhecimento do e2e) e previsto para
o aceite do passo 4, que introduz o campo `codigo` em cada enum e passa a comparar por ele.

Cada entrada e conferida por test_e2e_sem_rotulo.py: tem de ser valor do mapa de rotulos. Rotulo
renomeado sem ser declarado aqui reprova la.

## NAO CONFUNDIR COM tests/rotulos_gravados_0_22.py, E NAO FUNDIR OS DOIS

Os dois arquivos listam os mesmos 23 textos e testemunham fatos OPOSTOS:

  - este arquivo e testemunha dos rotulos que o produto USA HOJE, e ele SE MOVE: quando um rename e
    declarado, e aqui que a decisao e registrada, e e por isso que a guarda de premissa fica
    vermelha quando alguem renomeia sem passar por aqui.
  - `tests/rotulos_gravados_0_22.py` e testemunha dos rotulos que a versao 0.22 ESCREVEU NO DISCO
    dos clientes, por enum, e ele NUNCA SE MOVE -- o arquivo que esta no cofre de alguem nao muda de
    texto porque a redacao da tela foi reescrita.

Fundir os dois faria a testemunha do disco acompanhar o rename, e e exatamente assim que o defeito
do commit 4 volta: a tabela que le o cofre deixando de reconhecer o texto que esta gravado nele.
"""

from __future__ import annotations

# parecer.situacao (evidence.py) | revisao.decisao (service.py) | checklist status (audit_checks.py)
# reproducao status | achado relevancia | criterio avaliacao | aptidao.faixa | ponto severidade
ROTULOS_0_22 = frozenset({
    "Apta",
    "Apta com ressalvas",
    "Não apta",
    "Aprovado",
    "Aprovado com ressalvas",
    "Reprovado",
    "Conforme",
    "Atenção",
    "Não conforme",
    "Não aplicável",
    "Reproduzido",
    "Divergente",
    "Fonte alterada",
    "Com erro",
    "Alta",
    "Moderada",
    "Baixa",
    "Limitação",
    "Não sustentada",
    "Adequado",
    "Adequada",
    "Insuficiente",
    "Média",
})
