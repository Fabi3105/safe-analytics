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

# Onde a leitura registra que o CAMPO GRAVADO no cofre discorda do que foi recalculado a partir dos
# itens. Campo gravado esta dentro dos bytes que o `sha256` cobre, e e a esse hash que a revisao do
# auditor se prende -- entao substituir o gravado pelo derivado em silencio faz a tela e o documento
# mostrarem um numero que nao e o que foi assinado, sem ninguem saber.
#
# A regra: recalcular e NOMEAR a divergencia. O campo abaixo existe so em memoria (nunca e gravado,
# nunca entra no hash) e o documento o imprime quando ele nao esta vazio -- porque nomear so no
# dicionario e o mesmo erro da frase do checklist, que somava certo e imprimia errado.
CAMPO_DE_DIVERGENCIA = "divergencias_do_cofre"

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


# Para cada um dos oito enums: o nome do campo que carrega o ROTULO gravado no dossie, e o nome do
# campo que carrega o CODIGO ao lado dele.
#
# ESTA TABELA E O MECANISMO, e nao uma conveniencia. A guarda do modulo de entrega DERIVA dela: para
# cada enum, o nome do campo bruto e leitura proibida em `audit_report.py` a menos que passe por
# `para_documento`. A versao anterior da guarda era uma lista de dois nomes de campo escrita a mao
# (`codigo`, `decisao_codigo`), e foi exatamente isso que deixou seis sitios de fora: o documento
# imprimia `opinion["situacao"]` e `p["severidade"]` -- o texto GRAVADO -- como se tivesse
# entendido, enquanto a tela marcava o mesmo valor como nao reconhecido. Lista a mao tambem deixaria
# enum novo de fora, calado, no dia em que o passo 6 acrescentar um.
#
# `status` serve a dois enums (item de checklist e painel de reproducao). Quem imprime diz de qual
# enum esta falando, como no resto deste modulo.
CAMPO_GRAVADO = {
    "situacao": ("situacao", "codigo"),
    "decisao": ("decisao", "decisao_codigo"),
    "checklist": ("status", "codigo"),
    "reproducao": ("status", "codigo"),
    "relevancia": ("relevancia", "codigo"),
    "avaliacao": ("avaliacao", "codigo"),
    "severidade": ("severidade", "codigo"),
    "faixa": ("faixa", "codigo"),
}


def para_documento(item, enum: str) -> str:
    """O texto de um campo de enum para IMPRIMIR, com o aviso quando o valor nao foi reconhecido.

    O documento entregue ao cliente nao pode saber menos que a tela. A tela marca o valor gravado
    que nenhuma tabela reconhece; o documento imprimia o mesmo texto limpo, como se o tivesse
    entendido -- um PDF dizendo "Situacao da analise: Apta com reservas" para um veredito que o
    programa nao reconheceu, e que na tela sai em vermelho com o aviso ao lado. Quem recebe o
    documento nao tinha como saber.

    Imprime o texto gravado -- nunca o esconde, porque e o que esta no cofre e o auditor precisa
    ve-lo -- e acrescenta o aviso quando a identidade nao foi reconhecida.
    """
    rotulo, campo_do_codigo = CAMPO_GRAVADO[enum]
    texto = "" if not isinstance(item, dict) else str(item.get(rotulo) or "")
    if nao_reconhecido(item, enum, campo_do_codigo):
        return f"{texto} ({AVISO_NAO_RECONHECIDO})" if texto else f"({AVISO_NAO_RECONHECIDO})"
    return texto


def frase_de_contagem(contagem: dict[str, int], enum: str, nomes: dict[str, str], total: int) -> str:
    """A frase de um total impresso: as contagens conhecidas, o total, e a marca quando existe.

    A frase do checklist no documento somava so as quatro chaves conhecidas e nao dava o total: num
    checklist de 20 com um item nao reconhecido ela dizia 19, sem dizer 19 de que. A chave da marca
    existia no dicionario e nunca era impressa -- a promessa de "soma que bate" valia para o
    dicionario, que o teste media, e nao para a frase, que e o que o cliente le.
    """
    partes = [f"{contagem.get(codigo, 0)} {nomes[codigo]}" for codigo in ENUMS[enum] if codigo in nomes]
    frase = ", ".join(partes[:-1]) + (f" e {partes[-1]}" if len(partes) > 1 else "".join(partes))
    frase = f"{frase}, de {total} {'item' if total == 1 else 'itens'}."
    marcados = contagem.get(CODIGO_NAO_RECONHECIDO, 0)
    if marcados:
        frase += f" {marcados} com {AVISO_NAO_RECONHECIDO}."
    return frase
