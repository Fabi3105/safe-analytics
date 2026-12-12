"""Leitura TOTAL dos campos de identidade do dossie. O campo existe sempre, e desconhecido nunca e benigno.

O passo 4 trocou a identidade de rotulo em portugues por codigo. A primeira versao disso deixou um
buraco medido: o campo de codigo era preenchido so quando o valor gravado era reconhecido, entao um
dossie de cliente antigo com um valor que a tabela congelada nao conhece saia do cofre SEM a chave.
Os tres danos, todos medidos, nenhum com teste vermelho:

  1. `export_dossier` em PDF e em DOCX estourava `KeyError: 'codigo'` -- o auditor nao conseguia
     reexportar o dossie. Antes do passo 4 a mesma linha lia `status`, que e campo sempre presente:
     a PR trocou leitura total por leitura parcial no caminho que entrega o documento.
  2. `reprodutibilidade.contagem` dizia 1 painel divergente e `contagem_codigo` dizia 0, lado a lado
     no mesmo dossie, sem erro nenhum.
  3. o bloco "Como resolver a divergencia" desaparecia da tela, com causa provavel, tamanho da
     diferenca e correcao dentro. O mesmo dano do defeito que o passo 4 existe para matar.

POR QUE `codigo: None` NAO RESOLVE, e e o ponto deste modulo. `None` conserta so o estouro (1). Com
`None`, `codigo == "divergente"` continua falso, e os danos (2) e (3) ficam de pe: o painel continua
deixando de bloquear, calado. Entao a identidade e TOTAL em dois sentidos:

  - **sempre escrita.** Valor gravado que nenhuma tabela reconhece recebe `CODIGO_NAO_RECONHECIDO`,
    que e marca DECLARADA: distinta de ausente e distinta de todo codigo valido de todo enum.
  - **nunca benigna.** Quem decide por codigo pergunta por `conta_como`, e desconhecido conta como o
    PIOR CASO daquele enum. Painel que nao se sabe o que e continua bloqueando; ponto que nao se
    sabe o que e continua sendo a pior noticia. Calar sobre dado estranho e a unica resposta que o
    dossie de auditoria nao admite.

DE ONDE VEM A GARANTIA DE PRESENCA, e ela vem de um lugar so: `service._normalizar_dossie`. Todo
dossie que sai do `Service` passa por ele -- `get_dossier`, `audit_overview` e tambem
`generate_dossier`, que normaliza DEPOIS de gravar, para o byte gravado nao mudar. Quem le campo de
identidade usa as funcoes deste modulo e nunca subscrito nu, de forma que o leitor fica correto
mesmo se um dia chegar nele um dossie que nao passou pelo normalizador.
"""

from __future__ import annotations

from .rotulos_auditoria import ENUMS

# A marca. Nao e codigo de nenhum enum, de proposito: assim ela nunca se confunde com um veredito
# valido, e qualquer comparacao por codigo valido contra ela da falso.
CODIGO_NAO_RECONHECIDO = "valor_gravado_nao_reconhecido"

# Frase para o leitor humano, nos lugares onde a tela ou o documento precisa dizer em vez de calar.
AVISO_NAO_RECONHECIDO = "valor gravado não reconhecido"

# O pior caso de cada um dos oito enums. E para ele que valor desconhecido conta, e nao para o mais
# brando nem para o do meio: dado estranho num dossie de auditoria e motivo de alerta, nunca de
# silencio. `tests/test_identidade_auditoria.py` cobra que cada codigo aqui exista no enum.
PIOR_CASO = {
    "situacao": "nao_apta",
    "decisao": "reprovado",
    "checklist": "nao_conforme",
    "reproducao": "divergente",
    "relevancia": "nao_sustentada",
    "avaliacao": "insuficiente",
    "severidade": "alta",
    "faixa": "insuficiente",
}


def codigo_de(item, enum: str, campo: str = "codigo") -> str:
    """O codigo de identidade do item, SEMPRE. Nunca estoura e nunca devolve vazio.

    Chave ausente, valor vazio, valor que nao e texto e valor que nao e codigo daquele enum dao
    todos a mesma resposta: `CODIGO_NAO_RECONHECIDO`. Nao ha caso em que esta funcao devolva algo
    que o chamador tenha de testar antes de usar.
    """
    if not isinstance(item, dict):
        return CODIGO_NAO_RECONHECIDO
    codigo = item.get(campo)
    if isinstance(codigo, str) and codigo in ENUMS[enum]:
        return codigo
    return CODIGO_NAO_RECONHECIDO


def nao_reconhecido(item, enum: str, campo: str = "codigo") -> bool:
    """O valor gravado neste campo nao foi reconhecido? Para quem precisa DIZER, nao decidir."""
    return codigo_de(item, enum, campo) == CODIGO_NAO_RECONHECIDO


def conta_como(item, enum: str, codigo: str) -> bool:
    """O item conta como `codigo`? Desconhecido conta como o pior caso do enum, nunca como benigno.

    E por aqui que todo sitio de decisao pergunta. Comparar `item["codigo"] == "divergente"` na mao
    volta a deixar o desconhecido passar calado, que e o defeito que este modulo fecha.
    """
    lido = codigo_de(item, enum)
    if lido == CODIGO_NAO_RECONHECIDO:
        return codigo == PIOR_CASO[enum]
    return lido == codigo


def contar_por_codigo(itens, enum: str) -> dict[str, int]:
    """Conta os itens por codigo, e a soma bate com o numero de itens, SEMPRE.

    Os codigos do enum aparecem todos, mesmo zerados, para o formato do dicionario nao depender do
    dado. `CODIGO_NAO_RECONHECIDO` aparece apenas quando existe, e e assim que a divergencia entre o
    que esta gravado e o que foi derivado fica VISIVEL E NOMEADA em vez de virar uma contagem que
    silenciosamente nao fecha.
    """
    contagem = {codigo: 0 for codigo in ENUMS[enum]}
    for item in itens or []:
        codigo = codigo_de(item, enum)
        contagem[codigo] = contagem.get(codigo, 0) + 1
    return contagem
