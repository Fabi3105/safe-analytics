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

from . import mensagens
from .rotulos_auditoria import ENUMS, GRAVADOS_0_22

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


def codigo_de_rotulo(enum: str, texto) -> str | None:
    """Codigo do enum a partir do codigo (passa reto) ou do rotulo antigo. `None` se nao reconhece.

    O UNICO mapa inverso rotulo -> codigo do backend, e por isso ele mora aqui e nao em
    `service.py`: a partir desta rodada quem DERIVA o codigo (o normalizador) e quem CONFERE o par
    (rotulo, codigo) tem de usar a mesma tabela. Duas tabelas inversas, ainda que iguais no dia em
    que sao escritas, e a forma do defeito que esta serie ja pagou.

    A tabela e a CONGELADA (`GRAVADOS_0_22`), nunca a inversa do mapa vivo: derivada do mapa vivo,
    ela acompanhava rename e fazia o dossie JA GRAVADO parar de ser entendido.
    """
    if not isinstance(texto, str):
        return None
    if texto in ENUMS[enum]:
        return texto
    return GRAVADOS_0_22[enum].get(texto)


def derivar(item, enum: str) -> None:
    """Escreve o campo de codigo daquele enum SEMPRE: o codigo do rotulo gravado, ou a marca.

    O `if codigo:` que estava aqui deixava a chave AUSENTE quando a tabela congelada nao reconhecia
    o valor gravado, e isso fazia o PDF e o DOCX estourarem `KeyError`, a contagem derivada cair em
    silencio e o bloco de divergencia desaparecer da tela. Campo de identidade e total: ou e um
    codigo valido, ou e a marca declarada. Nunca ausente, nunca `None`.

    Os dois nomes de campo saem de `CAMPO_GRAVADO`, e nao dos argumentos: o chamador dizia qual era
    o campo bruto e qual o campo de codigo, e chamador que erra o par deriva para o lugar errado em
    silencio.
    """
    if not isinstance(item, dict):
        return
    rotulo, destino = CAMPO_GRAVADO[enum]
    if item.get(destino) in ENUMS[enum]:
        return  # dossie novo ja nasce com codigo valido; nada a derivar
    item[destino] = codigo_de_rotulo(enum, item.get(rotulo)) or CODIGO_NAO_RECONHECIDO


def rotulo(enum: str, codigo: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O rotulo de exibicao de um codigo, NO IDIOMA PEDIDO. A unica porta para o texto de um enum.

    O PASSO 6 TROCOU A FONTE DO TEXTO, e nao a identidade: `rotulos_auditoria.ENUMS` continua sendo a
    tabela congelada de identidade do passo 4 (as guardas de premissa dependem dela, e `GRAVADOS_0_22`
    resolve rotulo de dossie antigo por ela), e o TEXTO que o documento imprime passa a vir do
    catalogo, por `enum.<enum>.<codigo>`.

    Duas fontes para o mesmo rotulo e risco, e por isso ele e medido: `tests/test_catalogo_do_resumo.py`
    afirma, NOS DOIS SENTIDOS, que `enum.*` do `pt-BR.json` e exatamente `ENUMS`. Se divergirem, o
    passo 4 reprova pela premissa e o 6 pela igualdade.
    """
    return mensagens.t(f"enum.{enum}.{codigo}", idioma)


def para_documento(item, enum: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O texto de um campo de enum para IMPRIMIR. A APRESENTACAO VEM DO CODIGO, nunca do rotulo.

    O documento entregue ao cliente nao pode saber menos que a tela. A tela marca o valor gravado
    que nenhuma tabela reconhece; o documento imprimia o mesmo texto limpo, como se o tivesse
    entendido -- um PDF dizendo "Situacao da analise: Apta com reservas" para um veredito que o
    programa nao reconheceu, e que na tela sai em vermelho com o aviso ao lado. Quem recebe o
    documento nao tinha como saber.

    E A VERSAO ANTERIOR DISTO AINDA ERA PARCIAL, achado medido: ela imprimia `item[rotulo]` e so
    acrescentava o aviso. Com o codigo VALIDO, o rotulo gravado nunca era consultado, entao um
    rotulo que nenhuma tabela conhece saia LIMPO no PDF e no DOCX dos sete enums do dossie -- o dano
    exato do achado, entrando pela porta que a bateria nao abria (ela apagava o codigo antes de
    plantar o rotulo).

    A regra agora e uma so, e vale para o passo 5 inteiro, quando codigo valido com rotulo em outro
    idioma passa a ser o caso NORMAL: com codigo valido, o texto impresso e o rotulo do mapa DE
    HOJE para aquele codigo -- o idioma da sessao, nao o que estava gravado. Rotulo gravado que
    discorda do codigo nao e escondido nem impresso: e NOMEADO, por `divergencia_do_par`, do mesmo
    jeito que o campo de contagem gravado que discorda do derivado.

    So quando o codigo nao e reconhecido o texto gravado e impresso -- com o aviso ao lado, porque
    ali ele e a unica coisa que existe e o auditor precisa ve-lo.
    """
    campo_do_rotulo, campo_do_codigo = CAMPO_GRAVADO[enum]
    codigo = codigo_de(item, enum, campo_do_codigo)
    if codigo != CODIGO_NAO_RECONHECIDO:
        return rotulo(enum, codigo, idioma)
    return _com_aviso("" if not isinstance(item, dict) else item.get(campo_do_rotulo), idioma)


def _com_aviso(texto, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O texto gravado seguido do aviso -- e so o aviso, quando nem texto existe."""
    limpo = "" if texto is None else " ".join(str(texto).split())
    if limpo:
        return mensagens.t("enum.nao_reconhecido.com_texto", idioma, dado_texto=limpo)
    return mensagens.t("enum.nao_reconhecido.sem_texto", idioma)


def rotulo_do_codigo(codigo, enum: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O rotulo do mapa DE HOJE para um codigo, para quem tem o codigo e nao o item inteiro.

    A trilha de auditoria e o caso: ela guarda identidade solta no detalhe do evento, nao um item de
    dossie com o par (rotulo, codigo) ao lado. Codigo que o mapa nao conhece sai com o aviso, pela
    mesma regra de `para_documento`: calar sobre valor estranho e o que o passo 4 existe para matar.
    """
    if isinstance(codigo, str) and codigo in ENUMS[enum]:
        return rotulo(enum, codigo, idioma)
    return _com_aviso(codigo, idioma)


# Os enums de identidade que a TRILHA registra, por nome do campo de codigo no detalhe do evento.
#
# NONO SITIO, medido: a trilha gravava o ROTULO e o documento o imprimia cru. `service` logava
# `situacao=dossier["parecer"]["situacao"]` no `dossie_gerado` e `situacao=DECISAO[codigo]` no
# `revisao_registrada` -- dois enums diferentes sob a MESMA chave --, `audit._describe` montava o
# detalhe com `str()` e a secao 11 do PDF o imprimia: `dados v1, Não apta` chegando ao cliente.
#
# Invisivel as tres guardas: o pino do documento varria so `audit_report.py`, a varredura de
# subscrito nu exigia COMPARACAO com codigo de auditoria, e `str(details["situacao"])` nao compara
# nada. O rotulo era congelado no instante do log e nunca mais conferido nem traduzido -- no passo 7
# a secao 11 imprimiria portugues do dia do evento ao lado de uma secao 1 traduzida.
#
# Agora a trilha grava o CODIGO, sob chave que diz de qual enum se trata, e quem imprime resolve
# pelo mapa de hoje.
ENUM_DA_TRILHA = {"situacao_codigo": "situacao", "decisao_codigo": "decisao"}


def texto_da_trilha(detalhes: dict, idioma: str = mensagens.IDIOMA_PADRAO) -> str | None:
    """O texto de identidade de um evento da trilha, ou `None` se o evento nao carrega nenhum.

    Entrada gravada ANTES desta rodada tem so o rotulo, sob a chave `situacao`, e sem dizer de qual
    enum. Trilha e registro encadeado por hash: entrada escrita nao se reescreve, entao esta leitura
    tem de continuar correta para ela. Os dois mapas congelados sao DISJUNTOS, entao o rotulo antigo
    resolve para no maximo um enum -- e a suite cobra essa disjuncao, porque um rename que a
    quebrasse tornaria esta leitura ambigua em silencio.
    """
    for campo, enum in ENUM_DA_TRILHA.items():
        if campo in detalhes:
            return rotulo_do_codigo(detalhes.get(campo), enum, idioma)
    if "situacao" not in detalhes:
        return None
    gravado = detalhes.get("situacao")
    for enum in ENUM_DA_TRILHA.values():
        codigo = codigo_de_rotulo(enum, gravado)
        if codigo:
            return rotulo(enum, codigo, idioma)
    return _com_aviso(gravado, idioma)


def _mensagem_com_aviso(texto):
    """O IRMAO de `_com_aviso`: a especificacao do texto gravado seguido do aviso.

    A MESMA normalizacao de espacos do original, e nao uma parecida: o texto do aviso chega ao
    documento do cliente, e duas normalizacoes divergiriam no campo gravado contra o irmao.
    """
    limpo = "" if texto is None else " ".join(str(texto).split())
    if limpo:
        return mensagens.especificacao("enum.nao_reconhecido.com_texto", dado_texto=limpo)
    return mensagens.especificacao("enum.nao_reconhecido.sem_texto")


def mensagem_de_codigo(codigo, enum: str):
    """A ESPECIFICACAO do rotulo de um codigo -- o par (chave, args) que `rotulo_do_codigo` renderiza.

    O IRMAO DE `rotulo_do_codigo`, e os dois tem de responder a MESMA coisa: um devolve o texto, o
    outro devolve a chave que produz aquele texto. Sitio que GRAVA o rotulo precisa dos dois -- o
    texto para o campo gravado (porta de tras de quem le sem irmao) e a chave para o irmao --, e
    deriva-los de duas tabelas faria o irmao renderizar um enum e o campo gravado outro.
    """
    if isinstance(codigo, str) and codigo in ENUMS[enum]:
        return mensagens.especificacao(f"enum.{enum}.{codigo}")
    return _mensagem_com_aviso(codigo)


def mensagem_para_documento(item, enum: str):
    """A ESPECIFICACAO do que `para_documento` imprime. O IRMAO dele, pela MESMA arvore de decisao.

    Sitio que GRAVA uma frase com rotulo de enum dentro dela precisa dos dois: o texto para o campo
    gravado (porta de tras de quem le sem irmao) e a chave para o irmao, que renderiza no idioma da
    analise. Deriva-los de duas arvores faria o campo gravado afirmar um rotulo e o irmao outro --
    exatamente a discordancia entre tela e documento que o passo 4 existe para matar.
    """
    campo_do_rotulo, campo_do_codigo = CAMPO_GRAVADO[enum]
    codigo = codigo_de(item, enum, campo_do_codigo)
    if codigo != CODIGO_NAO_RECONHECIDO:
        return mensagens.especificacao(f"enum.{enum}.{codigo}")
    return _mensagem_com_aviso("" if not isinstance(item, dict) else item.get(campo_do_rotulo))


def mensagem_da_trilha(detalhes: dict):
    """A ESPECIFICACAO do texto de identidade de um evento da trilha, ou `None` quando nao ha nenhum.

    A MESMA ARVORE DE DECISAO de `texto_da_trilha`, e e por isso que os dois ficam lado a lado: a
    trilha do dossie GRAVA o texto (porta de tras para dossie sem irmao) e grava o irmao ao lado, e
    duas arvores de decisao para a mesma escolha deixariam o dossie novo afirmar um enum no campo
    gravado e outro no irmao -- a classe de defeito que o passo 4 existe para matar.
    """
    for campo, enum in ENUM_DA_TRILHA.items():
        if campo in detalhes:
            return mensagem_de_codigo(detalhes.get(campo), enum)
    if "situacao" not in detalhes:
        return None
    gravado = detalhes.get("situacao")
    for enum in ENUM_DA_TRILHA.values():
        codigo = codigo_de_rotulo(enum, gravado)
        if codigo:
            return mensagens.especificacao(f"enum.{enum}.{codigo}")
    return mensagem_de_codigo(gravado, "situacao")


def divergencia_do_par(caminho: str, item, enum: str) -> list[dict]:
    """Uma linha de divergencia quando o ROTULO gravado nao resolve para o CODIGO gravado.

    O par (rotulo, codigo) e o assunto do passo 4 e era a unica coisa que nunca era conferida entre
    si: a rodada anterior passou a conferir gravado contra derivado nos DOIS campos de contagem e
    nao nos OITO pares. Com o codigo valido, o rotulo era ignorado, e `para_documento` imprimia
    texto desconhecido como se o tivesse entendido.

    Nao e divergencia:
      - codigo nao reconhecido -- ja esta nomeado pelo aviso, em todo sitio que imprime;
      - rotulo ausente ou vazio -- dossie de antes do passo 4 simplesmente nao tinha o par.
    """
    if not isinstance(item, dict):
        return []
    rotulo, campo_do_codigo = CAMPO_GRAVADO[enum]
    codigo = codigo_de(item, enum, campo_do_codigo)
    if codigo == CODIGO_NAO_RECONHECIDO:
        return []
    texto = item.get(rotulo)
    if not isinstance(texto, str) or not texto:
        return []
    if codigo_de_rotulo(enum, texto) == codigo:
        return []
    return [{"campo": f"{caminho}.{rotulo}", "gravado": texto, "derivado": codigo}]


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


# Teto do que a frase da divergencia imprime, e o aviso de que cortou.
#
# A linha da divergencia interpolava `str()` de um dicionario LIDO DO COFRE no documento do cliente,
# chaves inclusive e verbatim, em *repr* de Python:
# `Gravado: {'ACHADO AUTORAL DO ANALISTA <b>marcado</b> & cliente ACME-12345': 99, 'conforme': 1}`.
# O escape de XML de `audit_report` fecha injecao, entao nao e segredo cruzando fronteira (cofre do
# cliente -> documento do cliente). O que sobra e o alargamento: forma e TAMANHO do que chega ao
# entregavel decididos pelo conteudo do cofre em vez de por nos, num campo que antes nunca era
# impresso -- antes liam-se so os quatro inteiros, por chave conhecida.
#
# A regra: a frase e montada campo por campo, e tudo o que entra nela tem teto. Quando estoura, o
# corte e NOMEADO -- texto cortado em silencio e um valor que o leitor acredita estar inteiro.
# E A DESMONTAGEM NAO TEM FUNDO, que foi o achado da rodada seguinte. A primeira versao desta regra
# desmontava so o dicionario de PRIMEIRO NIVEL e imprimia cada valor com `str()`: valor ANINHADO
# voltava a sair como `repr` de Python, e sem o aviso de corte, porque o `repr` cabia no teto de 60.
# Medido no PDF e no DOCX entregues:
#
#   Gravado: divergente: {'ACHADO AUTORAL <b>x</b>': 1, 'cliente': 'ACME-12345'}.
#
# O tamanho estava fechado e a FORMA nao: um nivel abaixo, ela voltava a ser escolhida pelo conteudo
# do cofre. As tres cenas da bateria ficavam verdes porque nenhuma delas aninhava -- a promessa
# estava medida exatamente no formato em que valia, que e a classe que esta serie ja pagou.
TETO_DO_VALOR = 60  # caracteres de cada escalar impresso (chave ou valor)
TETO_DE_ITENS = 6  # itens de um dicionario ou de uma lista, POR NIVEL
TETO_DE_NIVEIS = 3  # niveis desmontados antes de resumir por tipo e tamanho
TETO_DA_FRASE = 700  # caracteres da FRASE INTEIRA que o documento imprime
AVISO_DE_CORTE = "texto cortado"

# Os tipos que tem texto proprio. Qualquer outra coisa sai pelo NOME DO TIPO, nunca por `str()`:
# para objeto, `str()` cai no `repr`, e e exatamente o que nao pode chegar ao documento.
ESCALARES = (str, int, float)


def _no_teto(valor) -> tuple[str, bool]:
    """O texto de um valor, em uma linha e no teto. Devolve (texto, cortou)."""
    texto = " ".join(str(valor).split())
    return (texto, False) if len(texto) <= TETO_DO_VALOR else (texto[:TETO_DO_VALOR], True)


def _escalar(valor) -> str:
    """Um escalar no teto, com o corte NOMEADO ali mesmo onde aconteceu."""
    texto, cortou = _no_teto(valor)
    if not texto:
        return "vazio"
    return f"{texto} ({AVISO_DE_CORTE})" if cortou else texto


def texto_do_cofre(valor, nivel: int = 0) -> str:
    """Um valor lido do cofre, com forma e tamanho decididos por NOS em QUALQUER profundidade.

    Dicionario e lista saem campo por campo (`chave: valor`), nunca por `str()` do recipiente, e a
    desmontagem e RECURSIVA: nenhuma profundidade do cofre chega ao documento como `repr` de Python.
    Abaixo de `TETO_DE_NIVEIS` o recipiente sai resumido por tipo e tamanho -- que tambem e forma
    nossa --, e o corte e nomeado no NIVEL em que aconteceu, nao so no fim da frase.
    """
    if isinstance(valor, dict):
        if nivel >= TETO_DE_NIVEIS:
            return f"dicionario com {len(valor)} item(ns) ({AVISO_DE_CORTE})"
        if not valor:
            return "vazio"
        corpo = "; ".join(f"{_escalar(chave)}: {texto_do_cofre(conteudo, nivel + 1)}"
                          for chave, conteudo in list(valor.items())[:TETO_DE_ITENS])
        sobrando = len(valor) - TETO_DE_ITENS
        return f"{corpo}; e mais {sobrando} ({AVISO_DE_CORTE})" if sobrando > 0 else corpo
    if isinstance(valor, (list, tuple)):
        if nivel >= TETO_DE_NIVEIS:
            return f"lista com {len(valor)} item(ns) ({AVISO_DE_CORTE})"
        if not valor:
            return "lista vazia"
        corpo = f"lista de {len(valor)}: " + ", ".join(
            texto_do_cofre(item, nivel + 1) for item in list(valor)[:TETO_DE_ITENS])
        sobrando = len(valor) - TETO_DE_ITENS
        return f"{corpo}; e mais {sobrando} ({AVISO_DE_CORTE})" if sobrando > 0 else corpo
    if valor is None:
        return "vazio"
    if isinstance(valor, ESCALARES):
        return _escalar(valor)
    return f"valor de tipo {type(valor).__name__} ({AVISO_DE_CORTE})"


def _frase_montada(campo: str, gravado: str, derivado: str) -> str:
    """A frase, com os tres trechos ja no teto. A prosa e fixa: e ela que diz o que o leitor ve."""
    return (f"ATENÇÃO: o campo {campo} gravado no cofre não corresponde ao recalculado a partir dos "
            f"itens deste dossiê. Gravado: {gravado}. Recalculado: {derivado}. A revisão do auditor "
            f"está presa ao conteúdo gravado; confira a origem do dossiê antes de usar estes números.")


def _no_teto_da_frase(texto: str, corte: int) -> tuple[str, bool]:
    """Um trecho da frase no teto. Devolve (texto, cortou), e A MARCA E DE QUEM CORTOU.

    A versao anterior do teto da frase cortava as duas metades e acrescentava `(texto cortado)` as
    DUAS, sem perguntar se aquela metade tinha sido cortada. O `derivado` e o numero RECALCULADO POR
    NOS -- `contar_por_codigo`, uns 70 caracteres -- e praticamente nunca estoura o corte: o
    documento entregue dizia que o numero recalculado foi cortado com ele inteiro, em 1043 de 6000
    frases sorteadas. E o espelho exato da regra escrita algumas linhas acima: texto cortado em
    silencio e um valor que o leitor acredita estar inteiro; aviso de corte falso e um valor inteiro
    que o leitor acredita estar cortado. O paragrafo existe para o auditor comparar gravado contra
    recalculado, e era sobre o recalculado que ele mentia.
    """
    if len(texto) <= corte:
        return texto, False
    return texto[:corte].rstrip(), True


def frase_de_divergencia(divergencia: dict) -> str:
    """A frase que o documento imprime para uma divergencia: campo por campo, com teto e sem `repr`.

    O teto vale para a FRASE INTEIRA, e nao so por valor: com teto por valor, um dicionario de seis
    chaves cujos valores sao dicionarios de seis chaves ainda produzia um paragrafo de milhares de
    caracteres no documento do cliente. Quem cede e o conteudo do cofre, nunca a prosa que diz ao
    leitor o que ele esta vendo.

    DUAS REGRAS QUE O TETO TEM DE RESPEITAR, as duas medidas no documento entregue:

      - a marca de corte aparece SO NO LADO QUE FOI CORTADO. Ver `_no_teto_da_frase`.
      - o que o documento precisa AFIRMAR nunca e cortado por caber. O sufixo
        `(tipo inesperado: X)` era montado ANTES do corte, entao era a primeira coisa a cair: a
        garantia de que o campo gravado veio presente e de outro tipo desaparecia do PDF e do DOCX
        em 926 de 3734 frases com tipo inesperado. Corta-se o CONTEUDO do cofre, nunca a afirmacao
        sobre ele -- entao o sufixo e montado DEPOIS do corte, e entra no orcamento do teto como
        parte fixa, junto da prosa.
    """
    campo = _escalar(divergencia.get("campo"))
    gravado = texto_do_cofre(divergencia.get("gravado"))
    derivado = texto_do_cofre(divergencia.get("derivado"))
    # Tipo inesperado em campo gravado e NOMEADO com o tipo, porque "presente de outro tipo" e um
    # estado diferente de "ausente" e o leitor nao tem como distinguir os dois pelo valor.
    tipo = divergencia.get("tipo_inesperado")
    sufixo = f" (tipo inesperado: {_escalar(tipo)})" if tipo else ""
    frase = _frase_montada(campo, gravado + sufixo, derivado)
    if len(frase) <= TETO_DA_FRASE:
        return frase
    marca = f" ({AVISO_DE_CORTE})"
    # O orcamento do corte desconta a prosa, o nome do campo, O SUFIXO e as duas marcas possiveis:
    # tudo o que a frase tem de dizer de todo jeito. O que sobra e dividido entre os dois conteudos.
    folga = TETO_DA_FRASE - len(_frase_montada(campo, sufixo, "")) - 2 * len(marca)
    corte = max(folga // 2, TETO_DO_VALOR)
    cortado_gravado, cortou_gravado = _no_teto_da_frase(gravado, corte)
    cortado_derivado, cortou_derivado = _no_teto_da_frase(derivado, corte)
    return _frase_montada(
        campo,
        cortado_gravado + (marca if cortou_gravado else "") + sufixo,
        cortado_derivado + (marca if cortou_derivado else ""),
    )
