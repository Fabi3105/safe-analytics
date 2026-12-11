"""Os rotulos de exibicao que, na versao 0.22, tambem sao a identidade logica dos enums de auditoria.

Conjunto congelado, nao uma leitura do codigo: ele existe justamente para reprovar quando o codigo
muda. Quem renomeia um rotulo tem de vir aqui e decidir, em vez de ver o teste ficar verde sozinho.

Usado por tests/test_e2e_sem_rotulo.py (nenhum destes pode virar conhecimento do e2e) e previsto para
o aceite do passo 4, que introduz o campo `codigo` em cada enum e passa a comparar por ele.

Cada entrada e conferida por test_e2e_sem_rotulo.py: tem de existir como literal de string em
src/safe_analytics/evidence.py, audit_checks.py ou service.py. Rotulo renomeado reprova la.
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
