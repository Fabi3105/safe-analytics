"""Transforma nomes tecnicos de colunas em nomes legiveis, por regras locais e editaveis."""

from __future__ import annotations

import re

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
UPPER = {"uf", "cep", "cpf", "cnpj", "pib", "id", "icms", "ipca", "sku", "nf", "m2"}
MASCULINE = {"pedido", "cliente", "vendedor", "produto", "item", "pagamento", "funcionário", "departamento"}
FEMININE = {"avaliação", "categoria", "cidade", "empresa", "filial", "loja"}


def _word(token: str) -> str:
    if token in UPPER:
        return "m²" if token == "m2" else token.upper()
    if re.fullmatch(r"[a-z]+\d+", token):
        return token.upper()
    return PORTUGUESE.get(token, token)


def _english(tokens: list[str]) -> str | None:
    """Em ingles o nucleo vem por ultimo: seller_state vira Estado do vendedor."""
    if not tokens or not all(token in ENGLISH or token == "id" for token in tokens):
        return None
    if tokens[-1] == "id":
        words = [ENGLISH[token] for token in tokens[:-1]]
        return " ".join(words[::-1]).capitalize() if words else "Código"
    words = [ENGLISH[token] for token in tokens if token != "name" or len(tokens) == 1]
    words = list(dict.fromkeys(words))[::-1]
    text = words[0]
    for word in words[1:]:
        text += f" do {word}" if word in MASCULINE else f" da {word}" if word in FEMININE else f" de {word}"
    return text[0].upper() + text[1:]


def _base(name: str) -> str:
    if name in PHRASES:
        return PHRASES[name]
    tokens = [token for token in name.lower().split("_") if token]
    translated = _english(tokens)
    if translated:
        return translated
    words = [_word(token) for token in tokens] or [name]
    text = " ".join(words)
    return text[0].upper() + text[1:]


def friendly_name(column: str, sources: list[str] | tuple = ()) -> str:
    """Nome legivel de uma coluna, sem a fonte, a menos que o proprio nome seja a fonte."""
    name, source = column, ""
    for alias in sorted(sources, key=len, reverse=True):
        if name.startswith(f"{alias}_") and len(name) > len(alias) + 1:
            source, name = alias, name[len(alias) + 1:]
            break
    if name == "qtd_registros":
        return f"Quantidade de registros de {_base(source).lower()}" if source else "Quantidade de registros"
    if name.endswith("_principal"):
        # O "item de maior valor" ja esta nos limites da leitura: o rotulo fica limpo para a apresentacao.
        return _base(name[:-10])
    if name.endswith("_media"):
        base = _base(name[:-6])
        return f"Média de {base[0].lower()}{base[1:]}" if not base[:2].isupper() else f"Média de {base}"
    return _base(name)


def labels_for(columns: list[str], sources: list[str] | tuple = (), custom: dict | None = None) -> dict[str, str]:
    """Um nome por coluna. Nomes repetidos recebem a fonte, para nao confundir o leitor."""
    labels = {column: friendly_name(column, sources) for column in columns}
    seen: dict[str, list[str]] = {}
    for column, label in labels.items():
        seen.setdefault(label.casefold(), []).append(column)
    for group in seen.values():
        if len(group) < 2:
            continue
        principal = [column for column in group if column.endswith("_principal")]
        for column in principal:
            labels[column] = f"{labels[column]} (item principal)"
        group = [column for column in group if column not in principal]
        if len(group) < 2:
            continue
        for column in group:
            source = next((alias for alias in sorted(sources, key=len, reverse=True) if column.startswith(f"{alias}_")), "")
            labels[column] = f"{labels[column]} ({_base(source).lower()})" if source else f"{labels[column]} [{column}]"
    for column, label in (custom or {}).items():
        if column in labels and str(label or "").strip():
            labels[column] = str(label).strip()[:80]
    return labels


def relabel(text, labels: dict[str, str]):
    """Troca nomes tecnicos em textos de exibicao. Nunca deve ser usado em SQL."""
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
