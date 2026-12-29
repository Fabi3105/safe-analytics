"""Transforma nomes tecnicos de colunas em nomes legiveis, por regras locais e editaveis.

O PASSO 7 DO ROTEIRO DE I18N, PR B. Ate `0def2ee` este modulo era a ultima superficie do resumo com
texto em portugues escrito DENTRO do codigo: seis tabelas e cinco sitios de concordancia. Agora o
TEXTO mora no catalogo (`rotulos.*`) e chega por `idioma`; o que fica aqui e a GRAMATICA -- ordem de
palavra, genero e caixa --, que e comportamento e nao texto.

A FRONTEIRA ENTRE TEXTO E GRAMATICA, e ela e a decisao de desenho desta PR:

  - TEXTO vai para o catalogo, com chave: o nome inteiro de uma coluna conhecida
    (`rotulos.coluna.*`), a palavra acentuada de um token (`rotulos.palavra.*`), as molduras
    (`rotulos.moldura.*`) e as tres preposicoes (`rotulos.preposicao.*`).
  - GRAMATICA fica em CODIGO, numa tabela por idioma (`GRAMATICAS`), espelhando
    `formato.CONVENCOES`. Ordem de palavra e selecao de artigo sao comportamento, e catalogo e para
    texto. O precedente do repositorio e `formato`, e ele e seguido de proposito.

AS TABELAS CONTINUAM AQUI, CONGELADAS, e isso nao e duplicacao por descuido: e o mesmo desenho de
`rotulos_auditoria.ENUMS` <-> `enum.*`. `PHRASES` e `PORTUGUESE` guardam a PERTINENCIA -- quais nomes
e quais tokens o produto conhece --, e o catalogo guarda o TEXTO. As duas fontes sao conferidas uma
contra a outra, NOS DOIS SENTIDOS, em `tests/test_catalogo_do_resumo.py`; divergencia reprova la.

O IDIOMA CHEGA POR PARAMETRO, nunca por global: `service._labels` resolve
`mensagens.idioma_da_analise(doc)` e passa a `labels_for`, que passa adiante. `relabel` NAO recebe
idioma de proposito -- ele recebe o dicionario de rotulos JA no idioma, e opera sobre texto GRAVADO,
que e portugues enquanto a moldura dos sitios de painel nao for migrada (passo D).

O CAMINHO `en-US` DESTA PR E DE TESTE, E ISSO E DECLARACAO E NAO LACUNA. `IDIOMAS_DISPONIVEIS`
continua `("pt-BR",)`, entao nenhuma analise pode ter `idioma = en-US` e `service._labels` nunca passa
`en-US` a ninguem: o parametro existe, a gramatica inglesa existe, e quem os alcanca e o teste. O
motivo de nao ligar o ingles aqui esta MEDIDO e vai no corpo da PR: a moldura dos sitios que compoem
titulo de painel (`insights.py:267`, por exemplo) e literal em portugues e e do passo D, entao um
rotulo ingles dentro dela produziria texto misto. Ligar o idioma antes de D entregaria isso ao
cliente.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from . import mensagens

PHRASES = {
    "order_purchase_timestamp": "Data da compra", "purchase_timestamp": "Data da compra", "order_approved_at": "Data de aprovação",
    "order_delivered_carrier_date": "Data de envio à transportadora", "order_delivered_customer_date": "Data de entrega",
    "order_estimated_delivery_date": "Data prometida", "shipping_limit_date": "Prazo de postagem", "order_status": "Situação do pedido",
    "freight_value": "Frete", "price": "Preço", "payment_value": "Valor pago", "payment_type": "Forma de pagamento",
    "payment_installments": "Parcelas", "payment_sequential": "Sequência do pagamento", "review_score": "Nota da avaliação",
    "review_comment_title": "Título do comentário", "review_comment_message": "Comentário", "review_creation_date": "Data da avaliação",
    "review_answer_timestamp": "Data da resposta", "customer_unique_id": "Cliente", "customer_id": "Código do cliente no pedido",
    "order_id": "Pedido", "order_item_id": "Item do pedido", "product_id": "Produto", "seller_id": "Vendedor", "review_id": "Avaliação",
    "customer_state": "Estado do cliente", "customer_city": "Cidade do cliente", "seller_state": "Estado do vendedor", "seller_city": "Cidade do vendedor",
    "customer_zip_code_prefix": "CEP do cliente", "seller_zip_code_prefix": "CEP do vendedor", "product_category_name": "Categoria do produto",
    "product_name_lenght": "Tamanho do nome do produto", "product_description_lenght": "Tamanho da descrição", "product_photos_qty": "Fotos do produto",
    "product_weight_g": "Peso do produto (g)", "product_length_cm": "Comprimento do produto (cm)", "product_height_cm": "Altura do produto (cm)",
    "product_width_cm": "Largura do produto (cm)", "preco_m2": "Preço por m²", "area_m2": "Área (m²)", "preco_pedido": "Preço pedido",
    "preco_venda": "Preço de venda", "preco_compra": "Preço de compra", "pib_per_capita": "PIB per capita", "pib_mil_reais": "PIB (R$ mil)",
    "n_anuncios": "Número de anúncios", "cresc_pop_aa": "Crescimento da população ao ano", "moradores_por_domicilio": "Moradores por domicílio",
}
# TRADUTOR INGLES -> PORTUGUES, e a tabela INVERTE DE PAPEL entre os dois idiomas. Em `pt-BR` quem sai
# e o VALOR (a palavra em portugues); em `en-US` quem sai e a CHAVE (o token, que ja e ingles) e o
# valor nunca e lido. Por isso ela e gaveta NEUTRA DE IDIOMA no inventario: nao ha o que traduzir numa
# tabela cuja chave ja esta no idioma de destino.
#
# E A NEUTRALIDADE E CONDICIONAL, nao geral: ela vale ENQUANTO a chave servir como saida. Num idioma em
# que nem a chave nem o valor sirvam, esta gaveta deixa de ser neutra e as 46 entradas viram divida de
# traducao (`rotulos.palavra.<token>` no catalogo daquele idioma). Isto nao promete trabalho nenhum --
# a condicao esta escrita porque o codigo afirmava uma generalizacao que a medida nao sustenta, e esse
# tipo de afirmacao apodrece calada justamente quando nada no horizonte a derruba. Quem a mede:
# `tests/test_gavetas_neutras_de_idioma.py`.
ENGLISH = {
    "order": "pedido", "orders": "pedido", "customer": "cliente", "customers": "cliente", "seller": "vendedor", "sellers": "vendedor", "product": "produto",
    "products": "produto", "item": "item", "items": "item", "payment": "pagamento", "payments": "pagamento", "review": "avaliação", "reviews": "avaliação", "category": "categoria",
    "state": "estado", "city": "cidade", "country": "país", "region": "região", "status": "situação", "date": "data", "time": "hora", "timestamp": "data",
    "price": "preço", "cost": "custo", "value": "valor", "amount": "valor", "total": "total", "revenue": "receita", "sales": "vendas", "quantity": "quantidade",
    "qty": "quantidade", "name": "nome", "type": "tipo", "score": "nota", "rating": "nota", "weight": "peso", "height": "altura", "width": "largura",
    "length": "comprimento", "employee": "funcionário", "department": "departamento", "company": "empresa", "branch": "filial", "store": "loja", "age": "idade",
}
PORTUGUESE = {
    "preco": "preço", "regiao": "região", "municipio": "município", "situacao": "situação", "cod": "código", "codigo": "código", "area": "área", "numero": "número",
    "populacao": "população", "pop": "população", "mes": "mês", "media": "média", "descricao": "descrição", "avaliacao": "avaliação", "servico": "serviço",
    "contribuicao": "contribuição", "producao": "produção", "duracao": "duração", "endereco": "endereço", "domicilios": "domicílios", "anuncios": "anúncios",
    "credito": "crédito", "debito": "débito", "orgao": "órgão", "unidade": "unidade", "qtd": "quantidade", "qtde": "quantidade", "dt": "data", "vlr": "valor", "vl": "valor",
}
# SIGLA NAO SE TRADUZ: gaveta NEUTRA DE IDIOMA. Varias sao brasileiras (`cep`, `cpf`, `cnpj`, `pib`,
# `icms`, `ipca`, `nf`) e duas sao universais (`id`, `sku`); `m2` sai como `m²`, que e glifo WinAnsi e
# por isso atravessa o extrator de texto do golden.
UPPER = {"uf", "cep", "cpf", "cnpj", "pib", "id", "icms", "ipca", "sku", "nf", "m2"}
# GENERO GRAMATICAL DO PORTUGUES, e so dele: as duas tabelas existem para escolher `do`/`da`/`de` em
# `_english`. Gaveta NEUTRA DE IDIOMA POR AUSENCIA -- numa gramatica sem genero elas nao sao
# consultadas, e o teste do inventario mede isso palavra por palavra.
#
# A CONDICAO EM QUE ELA DEIXA DE SER NEUTRA, e ela e a razao de a afirmacao acima ser condicional e nao
# geral: no dia em que um SEGUNDO idioma tiver `tem_genero`, `_english` religa estas catorze palavras
# -- que sao PORTUGUESAS -- e passa a escolher a preposicao daquele idioma olhando para elas. O
# resultado seria plausivel e errado, e o pino de `IDIOMAS_COM_GRAMATICA` nao acusa (ele acusa idioma
# SEM gramatica, nao gramatica com tabela no idioma errado). O que acusa e
# `test_o_conjunto_de_idiomas_com_genero_e_exatamente_o_portugues`, em
# `tests/test_gavetas_neutras_de_idioma.py`, por igualdade; e o conserto, quando chegar a hora, e o
# genero virar DADO POR IDIOMA no catalogo, e nao mais uma linha nestas tabelas.
MASCULINE = {"pedido", "cliente", "vendedor", "produto", "item", "pagamento", "funcionário", "departamento"}
FEMININE = {"avaliação", "categoria", "cidade", "empresa", "filial", "loja"}

# ------------------------------------------------------------------------------------------------
# AS CHAVES DE CATALOGO. Guardadas em constante para o inventario poder deriva-las por `ast`.
# ------------------------------------------------------------------------------------------------
PREFIXO_DA_COLUNA = "rotulos.coluna."
PREFIXO_DA_PALAVRA = "rotulos.palavra."
CHAVE_DA_MEDIA = "rotulos.moldura.media_de"
CHAVE_DOS_REGISTROS = "rotulos.moldura.registros_de"
CHAVE_DO_ITEM_PRINCIPAL = "rotulos.moldura.item_principal"
# O `id` SOZINHO nao tem substantivo para qualificar, e `_english` escreve a palavra inteira. Ela e
# TEXTO e por isso tem chave: sem ela, `friendly_name("id")` seria o unico literal em portugues que
# sobrou no modulo depois desta PR.
CHAVE_DO_CODIGO = "rotulos.moldura.codigo"
# AS TRES PREPOSICOES. O plano listava so as tres molduras e nao viu que `do`/`da`/`de` tambem sao
# TEXTO -- divergencia declarada no corpo da PR. Deixa-las literais aqui faria a gaveta "traduzido"
# de `MASCULINE`/`FEMININE` ser uma frase: o genero escolhe a preposicao, e a preposicao e palavra.
CHAVE_DO_MASCULINO = "rotulos.preposicao.do"
CHAVE_DO_FEMININO = "rotulos.preposicao.da"
CHAVE_DO_NEUTRO = "rotulos.preposicao.de"


# ------------------------------------------------------------------------------------------------
# A GRAMATICA, POR IDIOMA. Tabela de modulo, como `formato.CONVENCOES`.
# ------------------------------------------------------------------------------------------------

class Gramatica(NamedTuple):
    """Como um idioma monta um nome de coluna a partir dos tokens. Comportamento, nunca texto."""

    # `pt-BR` poe o NUCLEO POR ULTIMO e inverte a ordem dos tokens (`seller_state` -> "Estado do
    # vendedor"); o ingles mantem a ordem do proprio nome ("Seller state").
    nucleo_por_ultimo: bool
    # `pt-BR` escolhe `do`/`da`/`de` pelo genero do nucleo; uma gramatica sem genero usa uma
    # preposicao so e NAO consulta `MASCULINE` nem `FEMININE`.
    tem_genero: bool
    # `pt-BR` minusculiza a inicial do rotulo no meio da frase ("Média de estado do vendedor"), com
    # excecao de sigla; o ingles nao ("Average of Seller state"). Decisao do redator desta PR.
    minuscula_no_meio: bool


GRAMATICAS = {
    "pt-BR": Gramatica(nucleo_por_ultimo=True, tem_genero=True, minuscula_no_meio=True),
    "en-US": Gramatica(nucleo_por_ultimo=False, tem_genero=False, minuscula_no_meio=False),
}

# OS IDIOMAS COM GRAMATICA, PINADOS POR IGUALDADE no inventario. A QUEDA DE `gramatica()` E
# SILENCIOSA de proposito -- e e por isso que o conjunto e pinado: sem o pino, um idioma de verdade
# acrescentado ao produto sem gramatica cairia no portugues CALADO, que e a classe de defeito que
# esta serie acabou de pagar caro. Com o pino, idioma real sem gramatica fica VERMELHO; o
# pseudo-idioma dos testes continua caindo no portugues por desenho, porque ele nao e idioma do
# produto e nao entra neste conjunto.
IDIOMAS_COM_GRAMATICA = frozenset(GRAMATICAS)


def gramatica(idioma: str = mensagens.IDIOMA_PADRAO) -> Gramatica:
    """A gramatica de um idioma. Idioma sem gramatica cai no portugues -- veja `IDIOMAS_COM_GRAMATICA`.

    A queda existe para o PSEUDO-IDIOMA dos testes (`xx`), que mede texto e nao gramatica: sem ela,
    `xx` tomaria um caminho de montagem que nenhum idioma do produto toma, e `(P1)` ficaria vermelha
    por motivo que nao e defeito. Para idioma de VERDADE a queda e proibida, e quem a proibe e o pino
    de `IDIOMAS_COM_GRAMATICA` contra `mensagens.IDIOMAS_DISPONIVEIS`.
    """
    return GRAMATICAS.get(idioma, GRAMATICAS[mensagens.IDIOMA_PADRAO])


def inicial_minuscula(texto: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """A inicial em minuscula no MEIO da frase. Regra do portugues; sigla fica de fora.

    `base[:2].isupper()` e a excecao de sigla: "Média de UF", e nao "Média de uF".

    PUBLICA DESDE A PR D DO PASSO 7, e ela e a FONTE UNICA da regra. Tres sitios precisavam dela:
    este modulo (na montagem do rotulo), `negocio._lower` (no titulo e na legenda de painel) e a
    resolucao de `col_*` em `mensagens.render`. Antes da PR D, `negocio._lower` era uma copia da
    regra escrita em outro corpo; duas fontes para a mesma escolha e onde uma divergencia se
    esconde, e por isso ela virou uma so.
    """
    if not texto or not gramatica(idioma).minuscula_no_meio or texto[:2].isupper():
        return texto
    return texto[0].lower() + texto[1:]


def _tudo_minusculo(texto: str, idioma: str) -> str:
    """O rotulo INTEIRO em minuscula. A outra regra de caixa do portugues, e ela e distinta da de cima.

    Os dois sitios que a usam -- "Quantidade de registros de {fonte}" e o desempate "({fonte})" --
    chamavam `.lower()` sobre a string toda, e nao so sobre a inicial. Juntar as duas regras numa so
    mudaria portugues entregue.
    """
    return texto.lower() if gramatica(idioma).minuscula_no_meio else texto


def _word(token: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    if token in UPPER:
        return "m²" if token == "m2" else token.upper()
    if re.fullmatch(r"[a-z]+\d+", token):
        return token.upper()
    if token in PORTUGUESE:
        return mensagens.t(f"{PREFIXO_DA_PALAVRA}{token}", idioma)
    return token


def _english(tokens: list[str], idioma: str = mensagens.IDIOMA_PADRAO) -> str | None:
    """Em pt-BR o nucleo vem por ultimo: seller_state vira Estado do vendedor.

    Em ingles a tabela INVERTE DE PAPEL: a CHAVE de `ENGLISH` ja e a palavra, a ordem do proprio nome
    ja e a ordem do idioma, e nao ha genero -- entao nem o valor da tabela nem `MASCULINE`/`FEMININE`
    sao consultados. `seller_state` vira "Seller state".
    """
    if not tokens or not all(token in ENGLISH or token == "id" for token in tokens):
        return None
    regra = gramatica(idioma)
    if not regra.nucleo_por_ultimo:
        palavras = list(dict.fromkeys(token for token in tokens if token != "id"))
        if not palavras:
            return mensagens.t(CHAVE_DO_CODIGO, idioma)
        texto = " ".join(palavras)
        return texto[0].upper() + texto[1:]
    if tokens[-1] == "id":
        words = [ENGLISH[token] for token in tokens[:-1]]
        return " ".join(words[::-1]).capitalize() if words else mensagens.t(CHAVE_DO_CODIGO, idioma)
    words = [ENGLISH[token] for token in tokens if token != "name" or len(tokens) == 1]
    words = list(dict.fromkeys(words))[::-1]
    text = words[0]
    for word in words[1:]:
        if regra.tem_genero and word in MASCULINE:
            chave = CHAVE_DO_MASCULINO
        elif regra.tem_genero and word in FEMININE:
            chave = CHAVE_DO_FEMININO
        else:
            chave = CHAVE_DO_NEUTRO
        text += f" {mensagens.t(chave, idioma)} {word}"
    return text[0].upper() + text[1:]


def _base(name: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    if name in PHRASES:
        return mensagens.t(f"{PREFIXO_DA_COLUNA}{name}", idioma)
    tokens = [token for token in name.lower().split("_") if token]
    translated = _english(tokens, idioma)
    if translated:
        return translated
    words = [_word(token, idioma) for token in tokens] or [name]
    text = " ".join(words)
    return text[0].upper() + text[1:]


def friendly_name(column: str, sources: list[str] | tuple = (),
                  idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """Nome legivel de uma coluna, sem a fonte, a menos que o proprio nome seja a fonte."""
    name, source = column, ""
    for alias in sorted(sources, key=len, reverse=True):
        if name.startswith(f"{alias}_") and len(name) > len(alias) + 1:
            source, name = alias, name[len(alias) + 1:]
            break
    if name == "qtd_registros":
        return mensagens.t(CHAVE_DOS_REGISTROS, idioma,
                           tem_fonte="sim" if source else "nao",
                           fonte=_tudo_minusculo(_base(source, idioma), idioma) if source else "")
    if name.endswith("_principal"):
        # O "item de maior valor" ja esta nos limites da leitura: o rotulo fica limpo para a apresentacao.
        return _base(name[:-10], idioma)
    if name.endswith("_media"):
        return mensagens.t(CHAVE_DA_MEDIA, idioma,
                           rotulo=inicial_minuscula(_base(name[:-6], idioma), idioma))
    return _base(name, idioma)


def labels_for(columns: list[str], sources: list[str] | tuple = (), custom: dict | None = None,
               idioma: str = mensagens.IDIOMA_PADRAO) -> dict[str, str]:
    """Um nome por coluna. Nomes repetidos recebem a fonte, para nao confundir o leitor.

    A DESAMBIGUACAO RODA SOBRE O DICIONARIO JA NO IDIOMA, e nao sobre o portugues: duas colunas que
    divergem num idioma podem coincidir no outro, e desambiguar antes de traduzir deixaria a colisao
    do idioma de saida sem tratamento. O caso plantado com colisao so em ingles esta em
    `tests/test_rotulos_por_idioma.py`.
    """
    labels = {column: friendly_name(column, sources, idioma) for column in columns}
    seen: dict[str, list[str]] = {}
    for column, label in labels.items():
        seen.setdefault(label.casefold(), []).append(column)
    for group in seen.values():
        if len(group) < 2:
            continue
        principal = [column for column in group if column.endswith("_principal")]
        for column in principal:
            labels[column] = f"{labels[column]} {mensagens.t(CHAVE_DO_ITEM_PRINCIPAL, idioma)}"
        group = [column for column in group if column not in principal]
        if len(group) < 2:
            continue
        for column in group:
            source = next((alias for alias in sorted(sources, key=len, reverse=True) if column.startswith(f"{alias}_")), "")
            labels[column] = (f"{labels[column]} ({_tudo_minusculo(_base(source, idioma), idioma)})"
                              if source else f"{labels[column]} [{column}]")
    for column, label in (custom or {}).items():
        if column in labels and str(label or "").strip():
            labels[column] = str(label).strip()[:80]
    return labels


def relabel(text, labels: dict[str, str]):
    """Troca nomes tecnicos em textos de exibicao. Nunca deve ser usado em SQL.

    SEM `idioma`, de proposito e declarado: ele recebe o dicionario de rotulos JA no idioma e opera
    sobre TEXTO GRAVADO -- titulo de painel, titulo de foco, conclusao --, que e portugues enquanto a
    moldura dos sitios que o compoem nao for migrada (passo D). As duas regras de portugues que
    sobram aqui (a minusculizacao no meio da frase e o colapso de "Mediana de média de") estao
    declaradas na gaveta "fora, com condicao de saida" do inventario, com a medida ao lado.
    """
    if not isinstance(text, str) or not labels:
        return text
    names = sorted(labels, key=len, reverse=True)
    pattern = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(name) for name in names) + r")(?![A-Za-z0-9_])")

    def replace(match: re.Match) -> str:
        label = labels[match.group(1)]
        before = text[:match.start()].rstrip()
        # No meio da frase o nome fica em minuscula, exceto siglas como UF e PIB.
        if before and before[-1] not in ".:!?" and not label[:2].isupper():
            return label[0].lower() + label[1:]
        return label

    result = pattern.sub(replace, text)
    result = re.sub(r"\b(Mediana|Média|mediana|média) de (média|Média) de ", r"\1 de ", result)
    return result[0].upper() + result[1:] if result else result
