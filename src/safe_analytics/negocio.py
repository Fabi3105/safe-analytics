"""Leitura de negocio: papeis das colunas, indicadores e conclusoes para o gestor.

Tudo vem de regras fixas e consultas SQL visiveis, sem IA. Um indicador so existe quando
as colunas necessarias existem. As acoes sao sugestoes a validar, nunca afirmacoes de causa.
"""

from __future__ import annotations

import math
import re
import statistics
from datetime import date

from scipy import stats as scipy_stats

from . import estatistica as est
from . import formato, mensagens
from . import carteira, projecao, termos
from .analysis import is_additive
from .cleaning import DERIVED_VALUE
from .connectors import VIEW_NAME
from .correlacao import matrix_sql, strength, target_sql
from .indicadores import (CHAVE_DA_MARGEM, MARGIN_CAPTION, between, compose, mean_margin,
                          share_margin, windows)

MIN_EDGE_SHARE = 0.10
STRAY_SHARE = 0.01
MAX_NEGATIVE_SHARE = 0.05
MIN_GROUP = 30
MIN_REGION_SHARE = 0.005
MIN_MONTHS_TREND = 6
DELAY_MEASURES = ("Entrega atrasada (1 = sim)", "Dias além do prazo")
CORRELATION_CAPTION = "Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa."
# AS DUAS FORMAS DE CADA LEGENDA DE PAINEL, desde a PR D do passo 7: a constante continua congelada em
# portugues (ela e o texto GRAVADO, que a tela, o painel HTML e o pacote do Power BI leem e que vale
# para quem nao regenerar) e a CHAVE e de onde a renderizacao por idioma tira o texto. As duas sao
# conferidas uma contra a outra POR IGUALDADE em `tests/test_catalogo_do_resumo.py` -- o mesmo desenho
# de `rotulos_auditoria.ENUMS` <-> `enum.*`, e pelo mesmo motivo: uma guarda a PERTINENCIA, a outra o
# TEXTO, e divergencia entre elas reprova nomeando a constante.
CHAVE_DA_LEGENDA_DE_CORRELACAO = "painel.correlacao.legenda"
CHAVE_DA_LEGENDA_DE_VENDEDOR = "painel.vendedores.legenda"
# As duas caudas que o produto costura no fim de uma legenda, e o separador delas. Ate `62c7703` as
# duas entravam por f-string com a pontuacao escrita no sitio.
# `CHAVE_DA_MARGEM` vem de `indicadores`, onde a CONSTANTE dela mora: a chave anda junto
# com o texto que ela nomeia, e nao em duas casas.
CHAVE_DOS_PERDIDOS = "painel.legenda.exclui_perdidos"
CHAVE_DO_ESPACO = "lista.espaco"
RECENT_MONTHS = 8
STABLE_SLOPE = 1.0
LOST_STATUS = re.compile(r"cancel|unavailable|indispon|estorn|recusad|denied|devolvid|refund|rejeitad", re.IGNORECASE)
# Sobe quando as regras mudam, para analises antigas ganharem os indicadores novos na proxima execucao.
#
# 8 = passo 6 do i18n: cada conclusao passou a gravar o irmao `mensagens` (chave de catalogo mais
# argumentos) ao lado do texto, e `negocio` ganhou `limites_mensagens`. Analise gravada na versao 7
# nao tem os irmaos e continua abrindo pelo texto gravado (`service._texto_da_conclusao`); na proxima
# atualizacao ela regenera `negocio` e ganha os irmaos sozinha. O TEXTO EM PORTUGUES E O MESMO, e e
# `tests/test_frases_do_resumo.py` que afirma isso frase por frase.
#
# 9 = passo 7 do i18n: o numero de um `args` gravado deixou de ser string formatada em portugues e
# passou a ser ESPECIFICACAO (valor mais casas), escrita por `formato` no idioma da renderizacao.
# Analise gravada na versao 8 continua abrindo pelo que esta la -- `mensagens.render` aceita string
# onde espera especificacao, que e a mesma porta de tras das conclusoes sem irmao -- e na proxima
# atualizacao ela regenera `negocio` e ganha a forma nova sozinha. O TEXTO EM PORTUGUES E O MESMO, e
# sao `tests/test_frases_do_resumo.py` (frase por frase) e `tests/test_regeneracao_do_resumo.py` (a
# analise na forma anterior, REGERADA, com o resumo byte a byte) que o afirmam.
#
# 10 = passo 7 do i18n, PR A2: a ANALISE POR NIVEL entrou no catalogo. `nivel.level_reading` passou a
# gravar o irmao `mensagens` em cada conclusao e `service._update_level` passou a gravar
# `limites_mensagens`, como `build_business` ja fazia. Analise por nivel gravada na versao 9 nao tem
# os irmaos e continua abrindo pelo texto gravado (`service._texto_da_conclusao` e
# `service._limites_da_analise`); na proxima atualizacao ela regenera `negocio` e ganha os irmaos
# sozinha. O TEXTO EM PORTUGUES E O MESMO, e quem o afirma e `tests/test_frases_do_nivel.py` (ramo a
# ramo, contra o literal congelado de `0def2ee`) mais o golden da base `nivel`, gravado antes da
# mudanca. A versao e do modulo `negocio` e nao de `nivel` porque o CAMPO e `doc["negocio"]["versao"]`
# -- a analise por nivel grava o mesmo campo, e e ele que `service._execute` compara.
#
# 11 = passo 7 do i18n, PR D: o TEXTO DE PAINEL entrou no catalogo. `_panel` passou a gravar o irmao
# `mensagens` (titulo, legenda, janela e unidade) ao lado do texto, e `indicadores.windows` passou a
# devolver a especificacao da janela junto com o `rotulo` gravado. Painel gravado na versao 10 nao tem
# o irmao e continua abrindo pelo texto gravado (`service._texto_do_painel`, a porta de tras); na
# proxima atualizacao a analise regenera os paineis de `negocio` e ganha o irmao sozinha.
#
# O QUE A VERSAO NAO ALCANCA, e isto esta MEDIDO e declarado: a atualizacao reconstroi SO os paineis de
# `build_panels` (`n_*`). Os `v_*` de `nivel.level_panels`, o painel inline da conclusao de nivel e os
# `p_*`/`f_*` de `analysis.default_panels` e de `insights.py` NAO sao reconstruidos por ela -- eles so
# nascem na criacao e na troca de foco --, entao analise antiga continua com o texto gravado deles ate
# que algo os reconstrua. Para eles vale a porta de tras, e quem mede os dois lados e
# `tests/test_texto_de_painel_por_idioma.py`.
#
# O TEXTO EM PORTUGUES E O MESMO, e quem o afirma e a grade congelada de
# `tests/test_texto_de_painel_por_idioma.py` (folha por folha, contra `62c7703`) mais o golden dos
# trinta entregaveis, gravado antes da mudanca.
#
# 12 = passo 7, o conserto do ANO. O ano gravado passou de `{"milhar": false}` para
# `{"milhar": "nunca"}` -- `False` deixa a convencao do idioma sobrepor e `en-US` agrupa sempre, entao
# o ano saia `Jan/2,025`. A FORMA DO QUE SE GRAVA MUDOU, e e por isso que a versao sobe: sem ela, a
# analise criada ate `d7c797c` guardaria `{"milhar": false}` no ano para sempre -- nos irmaos
# `mensagens` dos paineis (a janela da comparacao) e nos `args` das conclusoes -- e o conserto
# alcancaria so analise nova. Com ela, a proxima atualizacao de toda analise existente regenera
# `negocio` e o ano ganha o estado novo sozinho.
#
# O PORTUGUES NAO MUDA EM NENHUMA DAS DUAS FORMAS, porque `pt-BR` nao agrupa sempre: `2024` sai `2024`
# com `False` e com `"nunca"`. Quem afirma isso e o golden dos trinta entregaveis, mais
# `tests/test_regeneracao_do_resumo.py`, mais o caso que mede a regeneracao do ano por VALOR em
# `tests/test_ano_nao_agrupa.py`.
BUSINESS_VERSION = 12
SELLER_CAPTION = ("Vendedores ordenados do que mais vende para o que menos vende. Cada barra mostra quanto do total vem daquela faixa: "
                  "se os 10% maiores fazem a maior parte, o resultado depende de poucos.")
# O simbolo aparece antes dos valores no painel e no relatorio. A ordem e a da lista na tela.
CURRENCIES = {
    "R$": "Real (R$)", "US$": "Dólar americano (US$)", "€": "Euro (€)", "£": "Libra esterlina (£)",
    "C$": "Dólar canadense (C$)", "A$": "Dólar australiano (A$)", "CHF": "Franco suíço (CHF)",
    "¥": "Iene japonês (¥)", "CN¥": "Yuan chinês (CN¥)",
    "AR$": "Peso argentino (AR$)", "CLP$": "Peso chileno (CLP$)", "COL$": "Peso colombiano (COL$)",
    "MX$": "Peso mexicano (MX$)", "UY$": "Peso uruguaio (UY$)", "S/": "Sol peruano (S/)", "Gs": "Guarani paraguaio (Gs)",
    "": "Sem moeda",
}
DEFAULT_CURRENCY = "R$"
MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
ENTITY_WORDS = {"produto": "produtos", "categoria": "categorias"}

ROLES = {
    "valor": "Valor de venda", "frete": "Frete", "nota": "Nota ou avaliação", "pedido": "Pedido ou transação", "cliente": "Cliente",
    "vendedor": "Vendedor ou fornecedor", "produto": "Produto", "categoria": "Categoria", "regiao": "Estado ou região", "status": "Situação",
    "data_evento": "Data da venda", "data_entrega": "Data da entrega", "data_prometida": "Data prometida", "comentario": "Comentário ou texto livre",
    "peso": "Peso amostral (pesquisas)",
}
ROLE_CLASSES = {
    "valor": {"metrica"}, "frete": {"metrica"}, "nota": {"metrica", "dimensao"}, "pedido": {"identificador"}, "cliente": {"identificador"},
    "vendedor": {"identificador"}, "produto": {"identificador"}, "categoria": {"dimensao", "texto"}, "regiao": {"dimensao"}, "status": {"dimensao"},
    "data_evento": {"temporal"}, "data_entrega": {"temporal"}, "data_prometida": {"temporal"}, "comentario": {"texto", "dimensao"},
    "peso": {"metrica"},
}
FREIGHT = re.compile(r"(^|_)(frete|freight)($|_)", re.IGNORECASE)
UNIT_PRICE = re.compile(r"(^|_)(preco|price)($|_)", re.IGNORECASE)
PATTERNS = {
    "valor": [r"(^|_)(price|preco|receita|revenue|faturamento|gmv|sales)($|_)", r"(^|_)(valor|value|amount|montante|total)($|_)"],
    "frete": [FREIGHT.pattern],
    "nota": [r"(^|_)(review_score|score|rating|nota|avaliacao|satisfacao)($|_)"],
    "pedido": [r"(^|_)(order|pedido|venda|transacao)_(id|codigo|cod)($|_)", r"(^|_)(id|codigo|cod)_(order|pedido|venda|transacao)($|_)",
               r"(^|_)(invoice|invoice_no|invoice_id|fatura|cupom|cupom_fiscal|receipt)($|_)"],
    "cliente": [r"(customer|cliente).*unique|unique.*(customer|cliente)", r"(^|_)(customer|cliente|cpf)(_id|_codigo|_cod|$|_)"],
    "vendedor": [r"(^|_)(seller|vendedor|lojista|fornecedor|supplier)(_id|_codigo|_cod|$|_)"],
    "produto": [r"(^|_)(product|produto|sku)(_id|_codigo|_cod|$|_)"],
    "categoria": [r"(^|_)(category|categoria|segmento)($|_)"],
    "regiao": [r"(customer|cliente).*(state|uf|estado|regiao)", r"(^|_)(uf|estado|state|regiao|region)($|_)"],
    "status": [r"(^|_)(status|situacao)($|_)"],
    "data_evento": [r"(purchase|compra|emissao|venda)", r"(^|_)(order|pedido)_(date|data)($|_)"],
    "data_entrega": [r"delivered_customer|data_entrega|entrega_real|entregue|delivery_date"],
    "data_prometida": [r"estimated|previst|prometid|expected|(^|_)due($|_)"],
    # So nomes explicitos de pesquisa: "peso" sozinho costuma ser peso em quilos.
    "peso": [r"(^|_)(peso_amostral|pesos_amostrais|fator_(de_)?expansao|sample_weight|survey_weight|peso_(pessoa|domicilio|final|calibrado)|pesofinal|wgtp?)($|_)"],
    "comentario": [r"(comment|comentario).*(message|mensagem|texto|text)", r"(review|resenha|avaliacao|opiniao|feedback).*(text|texto|body|corpo|descricao)",r"(^|_)(comment|comentario|comentarios|mensagem|message|feedback|opiniao|observacao|observacoes)($|_)"],
}
EXCLUDE = {
    "valor": FREIGHT, "pedido": re.compile(r"item", re.IGNORECASE), "nota": re.compile(r"fiscal", re.IGNORECASE),
    "regiao": re.compile(r"seller|vendedor|geolocation|fornecedor|civil", re.IGNORECASE),
    "data_entrega": re.compile(r"estimated|previst|carrier|limit", re.IGNORECASE),
    "data_evento": re.compile(r"estimated|previst|deliver|entrega|limit|review", re.IGNORECASE),
    "cliente": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "vendedor": re.compile(r"zip|cep|city|cidade|state|estado", re.IGNORECASE),
    "produto": re.compile(r"categor|name|lenght|length|weight|height|width|photos", re.IGNORECASE),
}
# "Total" sozinho pode ser contagem: total de pedidos especiais, de noites, de hospedes.
COUNT_TOTAL = re.compile(r"(^|_)total(_of|_de)?_|(^|_)(requests?|pedidos|count|contagem|qtd|quantidade|quantity|numero|number|nights|noites|guests|hospedes|adults|adultos|children|criancas|babies|days|dias|vezes|times|itens|items|votos|votes)($|_)", re.IGNORECASE)
MONEY_WORD = re.compile(r"(^|_)(valor|value|amount|montante|preco|price|receita|revenue|faturamento|sales|vendas|custo|cost|fare|pago|paid|gmv)($|_)", re.IGNORECASE)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _lit(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _num(value: float, digits: int = 0) -> dict:
    """O numero de um `args` GRAVADO, como ESPECIFICACAO -- nunca como texto ja formatado.

    O PASSO 7 INVERTEU ESTA FUNCAO. Ate `81b789b` ela devolvia `formato.numero(value, digits)`, SEM
    idioma, e a string pronta ia para dentro de `mensagens[campo].args.num_*`, no cofre. Isso gravava
    o portugues no numero: nenhum idioma de saida o alcancava, e regerar nao consertava, porque
    `_update_business` gravava igual. Agora o que vai para o cofre e o valor e as casas, e quem
    escreve o numero e `formato`, no idioma da renderizacao (`mensagens.render`).

    QUEM PRECISA DE TEXTO CHAMA `_num_texto`. Dois sitios deste modulo precisam -- o sufixo do painel
    de nota (`build_panels`) e o aviso de papel (`role_warnings`) --, e os dois escrevem TEXTO GRAVADO
    que nao passa por mensagem nenhuma. Sao duas funcoes e nao uma com dois comportamentos: uma `_num`
    que devolvesse texto ou especificacao conforme o chamador seria a porta de tras desta PR.
    """
    return mensagens.numero(value, digits)


def _num_texto(value: float, digits: int = 0) -> str:
    """O numero em TEXTO, em portugues, para os dois campos GRAVADOS que nao passam por mensagem.

    O sufixo do painel de nota (`de 5`) e texto de painel, classe (v) do pseudo-idioma, declarada fora
    do recorte; o aviso de papel vai para `negocio["avisos_papeis"]`, que tambem esta fora. Os dois
    continuam em portugues ate a PR que migrar aquelas superficies -- e a forma deles e a de 5754e46,
    com caso de equivalencia proprio em `tests/test_equivalencia_por_sitio.py`.
    """
    return formato.numero(value, digits)


def _pct(value: float, digits: int = 1) -> dict:
    """O percentual de um `args` GRAVADO, como especificacao. Veja `_num`.

    O valor ja chega em pontos percentuais aqui, diferente de `insights._pct`.
    """
    return mensagens.percentual(value, digits)


# As tres unidades da notacao larga, por CODIGO. O texto delas mora no catalogo
# (`negocio.grande.*`); aqui fica so a potencia de cada uma, que e aritmetica e nao texto.
UNIDADES_GRANDES = ((1e9, "bilhoes"), (1e6, "milhoes"), (1e3, "mil"))


def _large(value: float) -> dict:  # noqa: D401
    """A especificacao do valor em notacao larga: `1,2 milhões` ou o numero com duas casas.

    Devolve ESPECIFICACAO, nao texto: a palavra da unidade e texto para o leitor e por isso mora no
    catalogo. O numero ja vem formatado por `formato`, como sempre.
    """
    size = abs(value)
    for limit, codigo in UNIDADES_GRANDES:
        if size >= limit:
            return mensagens.especificacao(
                "negocio.grande.valor", num_valor=_num(value / limit, 1),
                msg_unidade=mensagens.especificacao(f"negocio.grande.{codigo}"))
    # Abaixo de mil nao ha palavra de unidade, e mesmo assim o numero sai por chave: argumento de
    # mensagem que as vezes e especificacao e as vezes e texto cru seria uma particao com duas formas,
    # e particao com duas formas e onde esta serie ja perdeu literal de vista.
    return mensagens.especificacao("negocio.grande.simples", num_valor=_num(value, 2))


def _month(text: str) -> dict:
    """O rotulo de um mes `AAAA-MM`, como ESPECIFICACAO: `jan/2024`.

    O nome do mes vem de `periodo.mes.NN`, e nao de `MONTHS`. `MONTHS` continua existindo porque
    `complete_period` grava o `rotulo` do periodo NO COFRE, e campo gravado nao muda de valor nesta
    rodada -- `_month_texto` e quem o escreve.
    """
    return mensagens.especificacao(
        "periodo.rotulo_do_mes",
        msg_mes=mensagens.especificacao(f"periodo.mes.{text[5:7]}"),
        # O ANO E NUMERO SEM AGRUPAMENTO, e isso vale em qualquer idioma: `2.024` nao e ano em
        # lingua nenhuma. A forma de 5754e46 era `{text[:4]}`, e `numero(n, 0, milhar=formato.NUNCA)`
        # a reproduz caractere por caractere -- em portugues E em ingles.
        #
        # ATE `d7c797c` ERA `milhar=False`, QUE NAO CUMPRIA A LINHA ACIMA: `False` diz "este sitio nao
        # agrupa" e deixa a convencao do idioma ter a ultima palavra, e `en-US` agrupa sempre. Medido
        # pela PR C, o ano saia `Jan/2,025` no documento entregue. `NUNCA` e o estado que nenhuma
        # convencao sobrepoe -- veja o bloco de `NUNCA` em `formato.py`.
        num_ano=mensagens.numero(int(text[:4]), 0, milhar=formato.NUNCA))


def _month_texto(text: str) -> str:
    """O rotulo do mes JA EM TEXTO, em portugues, para o campo GRAVADO no cofre."""
    return mensagens.render(_month(text), formato.IDIOMA_PADRAO)


def _janela(inicio: str, fim: str) -> dict:
    """A janela `jan/2024 a dez/2024` como especificacao. SEMPRE a forma com "a".

    A forma condicional ("so o mes quando inicio e fim coincidem") e exclusiva de
    `complete_period`, e por isso ela esta la e nao aqui: generaliza-la mudaria o texto dos sitios
    que sempre escrevem os dois lados.
    """
    return mensagens.especificacao("periodo.janela", msg_inicio=_month(inicio), msg_fim=_month(fim))


# Atalho local. `_m("chave", arg=...)` e a especificacao de uma mensagem do catalogo.
_m = mensagens.especificacao

# A forca da correlacao, de TEXTO para CODIGO. `correlacao.strength` devolve a palavra em portugues
# (ela tambem e o rotulo do painel, gravado, e o `CASE` do SQL), e quem escreve a frase precisa de um
# codigo. A tabela e escrita aqui e CONFERIDA contra `strength` em
# `tests/test_catalogo_do_resumo.py`, nos dois sentidos: palavra nova que `strength` passe a devolver
# e que nao esteja aqui reprova nomeando a palavra, em vez de virar chave inexistente no catalogo.
CODIGO_DA_FORCA = {"muito fraca": "muito_fraca", "fraca": "fraca", "moderada": "moderada", "forte": "forte"}


def _forca(palavra: str) -> dict:
    """A forca da correlacao como especificacao de mensagem, a partir da palavra de `strength`."""
    return _m(f"negocio.forca.{CODIGO_DA_FORCA[palavra]}")


def _usable(column: dict, role: str, rows: int = 0) -> bool:
    if column["classe"] not in ROLE_CLASSES[role] or not column["distintos"]:
        return False
    if role in {"valor", "frete"}:
        # Poucos negativos sao estornos e devolucoes. Muitos indicam saldo, e nao venda.
        filled = max(rows - column.get("nulos", 0), 1)
        negatives = (column["estatisticas"].get("negativos") or 0) if (column["estatisticas"].get("min") or 0) < 0 else 0
        if not is_additive(column["nome"]) or (negatives and (not rows or negatives / filled > MAX_NEGATIVE_SHARE)):
            return False
    if role == "nota":
        values = column["estatisticas"]
        return values.get("min") is not None and 0 <= values["min"] and values["max"] <= 10
    if role.startswith("data_"):
        # Uma data igual em todas as linhas, como a data de geracao do arquivo, e metadado e nao evento.
        return column["tipo"].startswith(("DATE", "TIMESTAMP")) and column["distintos"] > 1
    return True


def detect_roles(profile: dict) -> dict:
    """Sugere o papel de cada coluna pelo nome e pela classe. O analista pode corrigir."""
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    found: dict[str, str] = {}
    for role, patterns in PATTERNS.items():
        for pattern in patterns:
            options = [c for c in columns if _usable(c, role, profile.get("linhas") or 0) and re.search(pattern, c["nome"], re.IGNORECASE)
                       and not (role in EXCLUDE and EXCLUDE[role].search(c["nome"]))
                       and not (role == "valor" and COUNT_TOTAL.search(c["nome"]) and not MONEY_WORD.search(c["nome"]))]
            if options:
                found[role] = min(options, key=lambda c: c["taxa_nulos"])["nome"]
                break
    if "data_evento" not in found:
        dates = [c for c in columns if _usable(c, "data_evento") and not EXCLUDE["data_evento"].search(c["nome"])]
        if dates:
            found["data_evento"] = min(dates, key=lambda c: c["taxa_nulos"])["nome"]
    # Preco x quantidade calculado na higienizacao e o valor de venda da linha.
    derived = next((c for c in columns if c["nome"] == "valor_total_calculado" and _usable(c, "valor", profile.get("linhas") or 0)), None)
    if derived:
        found["valor"] = derived["nome"]
    # Sem pedido ou transacao, preco e uma observacao (pesquisa, anuncio) e nao uma venda a somar.
    if found.get("valor") and is_unit_price(found["valor"], profile):
        del found["valor"]
    return found


def is_unit_price(name: str, profile: dict) -> bool:
    """Preco so vira receita quando existe um pedido ou transacao na mesma base."""
    if not UNIT_PRICE.search(name):
        return False
    return not any(c["classe"] == "identificador" and any(re.search(pattern, c["nome"], re.IGNORECASE) for pattern in PATTERNS["pedido"])
                   for c in profile["detalhe_colunas"])


def clean_roles(profile: dict, roles: dict) -> dict:
    """Aceita so papeis conhecidos, em colunas existentes e nao protegidas."""
    by_name = {c["nome"]: c for c in profile["detalhe_colunas"]}
    clean = {}
    for role, name in (roles or {}).items():
        if not name:
            continue
        column = by_name.get(name)
        if role not in ROLES or column is None or column["classe"] == "protegida":
            raise ValueError("Papel de coluna inválido.")
        if role.startswith("data_") and not column["tipo"].startswith(("DATE", "TIMESTAMP")):
            raise ValueError("Escolha uma coluna de data para este papel.")
        if role in {"valor", "frete", "nota", "peso"} and column["estatisticas"].get("min") is None:
            raise ValueError("Escolha uma coluna numérica para este papel.")
        clean[role] = name
    return clean


def complete_period(con, date_column: str) -> dict | None:
    """Encontra os meses completos. Pontas com volume residual ficam fora das conclusoes."""
    d = _q(date_column)
    rows = con.execute(
        f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') m, count(*), min({d})::DATE, max({d})::DATE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    if not rows:
        return None
    # Datas erradas soltas (um registro em 2009 numa base de 2024) puxam a mediana para baixo.
    # Por isso a ponta tambem cai quando tem menos de 1% do maior mes.
    limit = max(statistics.median(row[1] for row in rows) * MIN_EDGE_SHARE, max(row[1] for row in rows) * STRAY_SHARE)
    start, end = 0, len(rows) - 1
    while start < end and rows[start][1] < limit:
        start += 1
    while end > start and rows[end][1] < limit:
        end -= 1
    if end - start >= 2 and rows[start][2].day > 15:
        start += 1
    if end - start >= 2 and rows[end][3].day < 20:
        end -= 1
    first, last = rows[start][0], rows[end][0]
    year, month = int(last[:4]), int(last[5:7])
    stop = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    months = (year - int(first[:4])) * 12 + month - int(first[5:7]) + 1
    return {
        # `rotulo` e CAMPO GRAVADO: ele sai em texto, em portugues, pela mesma janela do catalogo que
        # a conclusao usa. Campo gravado nao muda de valor nesta rodada, e por isso ele nao vira par
        # (chave, args): quem le a janela traduzida le a da CONCLUSAO, que carrega inicio e fim.
        "inicio": f"{first}-01", "fim": stop.isoformat(),
        "rotulo": mensagens.render(_month(first) if first == last else _janela(first, last),
                                   formato.IDIOMA_PADRAO), "meses": months,
        "primeiro_dado": rows[0][2].isoformat(), "ultimo_dado": rows[-1][3].isoformat(),
        "meses_excluidos": [row[0] for index, row in enumerate(rows) if index < start or index > end],
        "linhas_excluidas": sum(row[1] for index, row in enumerate(rows) if index < start or index > end),
    }


def period_filter(date_column: str, period: dict | None) -> str:
    if not period:
        return "TRUE"
    d = _q(date_column)
    return f"{d} >= DATE {_lit(period['inicio'])} AND {d} < DATE {_lit(period['fim'])}"


MONTH_TEXT = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def chosen_period(con, date_column: str, chosen: dict) -> dict:
    """Periodo escolhido pelo analista, de um mes inicial a um final, inclusive."""
    start, end = str(chosen.get("inicio") or ""), str(chosen.get("fim") or "")
    if not MONTH_TEXT.match(start) or not MONTH_TEXT.match(end) or start > end:
        raise ValueError("Escolha o mês inicial e o final no formato AAAA-MM.")
    d = _q(date_column)
    rows = con.execute(
        f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') m, count(*), min({d})::DATE, max({d})::DATE FROM {VIEW_NAME} WHERE {d} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    inside = [row for row in rows if start <= row[0] <= end]
    if not inside:
        raise ValueError("Não há dados no período escolhido.")
    year, month = int(end[:4]), int(end[5:7])
    stop = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    months = (year - int(start[:4])) * 12 + month - int(start[5:7]) + 1
    outside = [row for row in rows if not start <= row[0] <= end]
    return {
        # `rotulo` gravado, em portugues, pela janela do catalogo (veja `complete_period`). Aqui ele
        # e sempre a forma com "a", mesmo com inicio igual ao fim: e a forma de 5754e46.
        "inicio": f"{start}-01", "fim": stop.isoformat(),
        "rotulo": mensagens.render(_janela(start, end), formato.IDIOMA_PADRAO), "meses": months,
        "primeiro_dado": rows[0][2].isoformat(), "ultimo_dado": rows[-1][3].isoformat(), "manual": True,
        "meses_excluidos": [row[0] for row in outside], "linhas_excluidas": sum(row[1] for row in outside),
        # Mes escolhido com volume muito abaixo dos demais costuma estar incompleto.
        "meses_fracos": [row[0] for row in inside if row[1] < statistics.median(item[1] for item in inside) * MIN_EDGE_SHARE],
        # Meses escolhidos sem nenhum dado: o periodo pedido vai alem do que a base tem.
        "meses_sem_dados": [m for m in _months_between(start, end) if m not in {row[0] for row in inside}],
    }


def _months_between(start: str, end: str) -> list[str]:
    year, month = int(start[:4]), int(start[5:7])
    out = []
    while f"{year:04d}-{month:02d}" <= end:
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _context(con, roles: dict, chosen: dict | None = None) -> dict:
    if roles.get("data_evento") and chosen:
        period = chosen_period(con, roles["data_evento"], chosen)
    else:
        period = complete_period(con, roles["data_evento"]) if roles.get("data_evento") else None
    in_period = period_filter(roles["data_evento"], period) if period else "TRUE"
    lost: list[str] = []
    if roles.get("status"):
        s = _q(roles["status"])
        lost = [row[0] for row in con.execute(f"SELECT DISTINCT {s}::VARCHAR FROM {VIEW_NAME} WHERE {s} IS NOT NULL ORDER BY 1 LIMIT 200").fetchall() if LOST_STATUS.search(row[0])]
    conditions = []
    if lost:
        conditions.append(f"({_q(roles['status'])}::VARCHAR IS NULL OR {_q(roles['status'])}::VARCHAR NOT IN ({', '.join(_lit(item) for item in lost)}))")
    if roles.get("valor"):
        conditions.append(f"{_q(roles['valor'])} IS NOT NULL")
    context = {"periodo": period, "no_periodo": in_period, "perdidos": lost, "efetivos": " AND ".join([in_period, *conditions])}
    # Mesmas condicoes em outra janela de datas, para comparar os meses recentes com os de referencia.
    window = windows(period) if roles.get("data_evento") else None
    if window:
        d = _q(roles["data_evento"])
        # `rotulo_mensagens` anda JUNTO do `rotulo`: um e o texto gravado, o outro a especificacao que
        # `service._readable` renderiza no idioma da analise. Separa-los aqui deixaria o painel com
        # janela em portugues e o resto traduzido.
        context["janelas"] = {"rotulo": window["rotulo"], "rotulo_mensagens": window["rotulo_mensagens"],
                              **{key: " AND ".join([between(d, *window[key]), *conditions]) for key in ("recente", "anterior")}}
    return context


def _panel(key: str, title, kind: str, sql: str, prefix: str = "", suffix="", caption="",
           *, rotulos: dict[str, str] | None = None) -> dict:
    """A unidade e a legenda dizem o que o numero mede: dinheiro, pedidos, dias ou percentual.

    O QUE MUDOU NA PR D DO PASSO 7, e e a MESMA RECEITA das conclusoes: `title`, `suffix` e `caption`
    podem chegar como ESPECIFICACAO (par chave-do-catalogo mais argumentos) em vez de texto. Quando
    chegam assim, o painel ganha o irmao `mensagens` ao lado do texto, e o TEXTO GRAVADO continua
    sendo o portugues de hoje, byte a byte -- ele e `mensagens.render(spec, "pt-BR")`, com os `col_*`
    resolvidos pelos `rotulos` que o construtor tem na mao.

    POR QUE O TEXTO CONTINUA GRAVADO: a tela, o painel HTML e o pacote do Power BI leem o campo
    GRAVADO e nao tem idioma. Analise criada antes desta versao tambem nao tem o irmao, e
    `service._readable` cai no gravado quando ele falta -- e a porta de tras, e ela e obrigatoria.

    `prefixo` NAO entra no irmao: ele e a MOEDA, que e simbolo e nao texto, e esta declarada como
    residuo em `tests/test_resumo_em_pseudo_idioma.py`.
    """
    irmao: dict[str, dict] = {}

    def escrever(campo: str, valor):
        """O texto em portugues do campo, guardando a especificacao no irmao quando ha uma."""
        if isinstance(valor, dict):
            irmao[campo] = valor
            return mensagens.render(valor, mensagens.IDIOMA_PADRAO, rotulos=rotulos)
        return valor

    panel = {"id": f"n_{key}", "titulo": escrever("titulo", title), "tipo": kind, "sql": sql}
    unit = {key: value for key, value in (("prefixo", prefix), ("sufixo", escrever("sufixo", suffix)),
                                          ("legenda", escrever("legenda", caption))) if value}
    if unit:
        panel["visual"] = unit
    if irmao:
        # O irmao fica POR ULTIMO, como em `_finding`: ele entra no JSON gravado, e a ordem das
        # chaves e a que o cofre guarda.
        panel["mensagens"] = irmao
    return panel


def _com_visual(panel: dict, extra: dict) -> dict:
    """Junta ao painel as chaves de `visual` que a REGRA escolhe: eixo, rotulos de barra e serie.

    Ate `62c7703` cada sitio escrevia `{**_panel(...), "visual": {...}}`, e com isso a LEGENDA tinha
    de ser escrita no proprio sitio -- fora de `_panel`, que e quem guarda a especificacao no irmao.
    Juntar aqui e o que permite a legenda desses paineis entrar no catalogo pelo mesmo caminho dos
    indicadores.

    O irmao `mensagens` e reposto POR ULTIMO: ele entra no JSON gravado, e a ordem das chaves do
    painel e a que o cofre guarda.
    """
    visual = {**(panel.get("visual") or {}), **extra}
    irmao = panel.pop("mensagens", None)
    if visual:
        panel["visual"] = visual
    if irmao:
        panel["mensagens"] = irmao
    return panel


def _lower(label: str, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """A inicial em minuscula no meio da frase, DELEGADA a `rotulos` -- ela e gramatica, nao texto.

    Ate `62c7703` a regra estava escrita aqui em outro corpo, igual a de `rotulos`: duas fontes para a
    mesma escolha, e e onde uma divergencia se esconde. Na PR D ela virou uma so, porque a resolucao de
    `col_*` passou a precisar dela tambem -- seriam TRES copias.

    O import e LOCAL porque `rotulos` importa `mensagens`, que importa `formato`, e `negocio` ja importa
    os tres; manter o import dentro do corpo e o padrao que `nivel.level_reading` ja usa aqui.
    """
    from .rotulos import inicial_minuscula

    return inicial_minuscula(label, idioma)


def _plain(label: str) -> str:
    """Sem a unidade entre parenteses, para caber numa frase: Prazo de entrega (dias) vira Prazo de entrega."""
    return re.sub(r"\s*\([^)]*\)$", "", label) or label


def _measures(roles: dict, profile: dict | None, labels: dict) -> list[tuple[str, str]]:
    """Medidas do negocio, mais prazos derivados das datas e outras metricas da base."""
    chosen: list[tuple[str, str]] = []
    delivery = _delivery_sql(roles)
    if delivery:
        if roles.get("data_prometida"):
            # Antecipar 10 ou 20 dias nao muda a experiencia. Contar antecipacao como atraso negativo dilui a relacao.
            chosen.append((f"({delivery[2]})::INT", DELAY_MEASURES[0]))
            chosen.append((f"greatest(0, date_diff('day', {_q(roles['data_prometida'])}::DATE, {delivery[0]}::DATE))", DELAY_MEASURES[1]))
        chosen.append((delivery[1], "Prazo de entrega (dias)"))
    used = {roles.get(role) for role in ("nota", "valor", "frete", "peso")}
    for role in ("valor", "frete"):
        # O valor calculado (preco x quantidade) anda junto com as proprias fontes por construcao.
        if roles.get(role) and roles[role] != DERIVED_VALUE:
            chosen.append((_q(roles[role]), labels.get(roles[role], roles[role])))
    for column in (profile or {}).get("detalhe_colunas", []):
        if len(chosen) >= 7:
            break
        if column["classe"] == "metrica" and column["nome"] not in used and column["distintos"] >= 3 and column["taxa_nulos"] < 0.5:
            chosen.append((_q(column["nome"]), labels.get(column["nome"], column["nome"])))
    return chosen


def _delivery_sql(roles: dict) -> tuple[str, str, str] | None:
    if not roles.get("data_entrega") or not roles.get("data_evento"):
        return None
    delivered, sold = _q(roles["data_entrega"]), _q(roles["data_evento"])
    days = f"date_diff('day', {sold}::DATE, {delivered}::DATE)"
    late = f"{delivered}::DATE > {_q(roles['data_prometida'])}::DATE" if roles.get("data_prometida") else ""
    return delivered, days, late


def build_panels(roles: dict, context: dict, labels: dict | None = None, currency: str = DEFAULT_CURRENCY,
                 profile: dict | None = None, themes: list[dict] | None = None) -> list[dict]:
    """Cada indicador e grafico e uma consulta que o auditor pode ler e reexecutar.

    O TEXTO DE CADA PAINEL E CHAVE DE CATALOGO desde a PR D do passo 7, e o portugues GRAVADO e o
    mesmo de `62c7703`, byte a byte -- quem afirma isso folha por folha e
    `tests/test_texto_de_painel_por_idioma.py`, contra uma grade congelada naquele commit.

    O ROTULO DE COLUNA ENTRA COMO `col_*`, com o NOME CRU da coluna no valor: quem o resolve e
    `mensagens.render`, pelo dicionario de rotulos JA no idioma. Aqui ele e resolvido pelos `labels`
    que o construtor recebeu, para o texto gravado continuar o de hoje; na leitura,
    `service._readable` o resolve de novo, no idioma da analise.
    """
    labels = labels or {}
    w, base = context["efetivos"], f"FROM {VIEW_NAME} WHERE {context['efetivos']}"
    value = _q(roles["valor"]) if roles.get("valor") else None
    order = f"count(DISTINCT {_q(roles['pedido'])})" if roles.get("pedido") else "count(*)"
    unit = "pedidos" if roles.get("pedido") else "registros"
    # O CODIGO DA UNIDADE, e nao a palavra: ele e o seletor dos ramos `{cod_unidade, select, ...}` do
    # catalogo. A palavra em portugues passou a ser `painel.unidade.*`, e o `unit` acima continua
    # existindo porque ele e o SUFIXO GRAVADO do painel de pedidos.
    unidade = _m(f"painel.unidade.{unit}")
    lost = _m(CHAVE_DOS_PERDIDOS) if context.get("perdidos") else None
    janelas = context.get("janelas") or {}

    def legenda(chave: str, *, margem: bool = False, perdidos: bool = False, **args) -> dict:
        """A legenda de um painel: a chave dela, mais as duas caudas que o produto costura.

        AS CAUDAS SAO JUNCAO, e nao concatenacao no sitio: ate `62c7703` a margem entrava por
        `f"{caption} {MARGIN_CAPTION}"` e o aviso de perdidos por `f"...{lost}"`, com a pontuacao
        escrita aqui. Juncao por `lista.espaco` reproduz os dois caractere por caractere e tira a
        pontuacao do sitio, que e o que (P2) cobra de todo corpo do recorte.
        """
        partes: list = [_m(chave, **args)]
        if perdidos and lost is not None:
            partes.append(lost)
        if margem:
            partes.append(_m(CHAVE_DA_MARGEM))
        return partes[0] if len(partes) == 1 else mensagens.juncao(partes, separador=CHAVE_DO_ESPACO)

    def indicator(key: str, title, make, prefix: str = "", suffix="", caption="", better: str = "maior") -> dict:
        """Indicador do periodo inteiro, mais a comparacao dos meses recentes quando ha meses suficientes.

        O `margin` SAIU da assinatura na PR D: a cauda da margem passou a ser costurada por `legenda`,
        junto com a do aviso de perdidos, porque as duas sao JUNCAO por chave de catalogo e nao
        f-string no sitio. Parametro que nao faz mais nada e porta de tras.
        """
        panel = _panel(key, title, "indicador", compose(make, w, janelas.get("recente"), janelas.get("anterior")),
                       prefix, suffix, caption, rotulos=labels)
        panel.setdefault("visual", {})["melhor"] = better
        if janelas:
            panel["visual"]["comparacao"] = janelas["rotulo"]
            # A JANELA TAMBEM GANHA IRMAO. Ela e montada por `indicadores.windows`, que agora devolve
            # a especificacao ao lado do texto gravado -- veja `windows`.
            panel.setdefault("mensagens", {})["comparacao"] = janelas["rotulo_mensagens"]
        return panel

    panels = [indicator("pedidos", _m("painel.pedidos.titulo", cod_unidade=unit),
                        lambda where: f"SELECT {order} AS valor FROM {VIEW_NAME} WHERE {where}",
                        suffix=unidade,
                        caption=legenda("painel.pedidos.legenda", cod_unidade=unit, perdidos=True))]
    if value:
        freight = "com" if roles.get("frete") else "sem"
        sem_frete = _m("painel.legenda.sem_frete") if roles.get("frete") else _m("lista.vazio")
        if roles.get("pedido"):
            orders = _q(roles["pedido"])
            ticket = lambda where: (f"SELECT round(avg(v), 2) AS valor, {mean_margin('v')} AS margem FROM "
                                    f"(SELECT {orders} AS k, sum({value})::DOUBLE AS v FROM {VIEW_NAME} WHERE {where} AND {orders} IS NOT NULL GROUP BY 1) o")
        else:
            ticket = lambda where: f"SELECT round(avg({value}), 2) AS valor, {mean_margin(value)} AS margem FROM {VIEW_NAME} WHERE {where}"
        # Sem frete, o nome diz isso: quem compara com o valor pago nao confunde os dois totais.
        panels += [indicator("vendas", _m("painel.vendas.titulo", cod_frete=freight),
                             lambda where: f"SELECT sum({value}) AS valor FROM {VIEW_NAME} WHERE {where}", prefix=currency,
                             caption=legenda("painel.vendas.legenda", col_valor=roles["valor"], msg_frete=sem_frete)),
                   indicator("ticket", _m("painel.ticket.titulo", cod_unidade=unit), ticket, prefix=currency,
                             caption=legenda("painel.ticket.legenda", msg_unidade=unidade,
                                             msg_frete=sem_frete, margem=True))]
    if value and roles.get("frete"):
        freight_column = _q(roles["frete"])
        panels.append(indicator("frete_pct", _m("painel.frete_pct.titulo"),
                                lambda where: f"SELECT round(100.0 * sum({freight_column}) / nullif(sum({value}), 0), 1) AS valor FROM {VIEW_NAME} WHERE {where}",
                                suffix="%", caption=legenda("painel.frete_pct.legenda"), better="menor"))
    if roles.get("cliente"):
        client = _q(roles["cliente"])
        panels.append(indicator("clientes", _m("painel.clientes.titulo"),
                                lambda where: f"SELECT count(DISTINCT {client}) AS valor FROM {VIEW_NAME} WHERE {where}",
                                suffix=_m("painel.unidade.clientes"), caption=legenda("painel.clientes.legenda")))
        if roles.get("pedido"):
            orders = _q(roles["pedido"])
            repeat = lambda where: (f"SELECT round(100.0 * count(*) FILTER (n >= 2) / count(*), 1) AS valor, {share_margin('count(*) FILTER (n >= 2)', 'count(*)')} AS margem "
                                    f"FROM (SELECT {client} AS k, count(DISTINCT {orders}) AS n FROM {VIEW_NAME} WHERE {where} AND {client} IS NOT NULL GROUP BY 1) c")
            panels.append(indicator("recompra", _m("painel.recompra.titulo"), repeat, suffix="%",
                                    caption=legenda("painel.recompra.legenda", margem=True)))
    delivery = _delivery_sql(roles)
    if delivery:
        delivered, days, late = delivery
        panels.append(indicator("prazo", _m("painel.prazo.titulo"),
                                lambda where: f"SELECT median({days}) AS valor FROM {VIEW_NAME} WHERE {where} AND {delivered} IS NOT NULL",
                                suffix=_m("painel.unidade.dias"), caption=legenda("painel.prazo.legenda"),
                                better="menor"))
        if late:
            panels.append(indicator("atraso", _m("painel.atraso.titulo"),
                                    lambda where: (f"SELECT round(100.0 * count(*) FILTER ({late}) / nullif(count(*), 0), 1) AS valor, "
                                                   f"{share_margin(f'count(*) FILTER ({late})', 'count(*)')} AS margem FROM {VIEW_NAME} WHERE {where} AND {delivered} IS NOT NULL"),
                                    suffix="%", caption=legenda("painel.atraso.legenda", margem=True),
                                    better="menor"))
    if roles.get("nota"):
        stats = next((c["estatisticas"] for c in (profile or {}).get("detalhe_colunas", []) if c["nome"] == roles["nota"]), {})
        top = stats.get("max")
        # A ESCALA DA NOTA agora e chave de catalogo com o numero como ESPECIFICACAO: ate `62c7703`
        # ela era `f"de {_num_texto(top)}"`, texto gravado que nenhum idioma alcancava.
        scale = (_m("painel.unidade.escala", num_escala=mensagens.numero(top, 0, milhar=False))
                 if isinstance(top, (int, float)) and top in (5, 10, 100) else "")
        score = _q(roles["nota"])
        panels.append(indicator("nota", _m("painel.nota.titulo"),
                                lambda where: f"SELECT round(avg({score}), 2) AS valor, {mean_margin(score)} AS margem FROM {VIEW_NAME} WHERE {where}",
                                suffix=scale, caption=legenda("painel.nota.legenda", margem=True)))
    # A MEDIDA DO EIXO: "Faturamento (R$)" quando ha moeda, "Faturamento" quando nao, "Pedidos" sem
    # valor. A moeda entra como DADO (simbolo), e nao como texto do catalogo.
    money_label = (_m("painel.medida.faturamento_com_moeda", dado_moeda=currency) if currency
                   else _m("painel.medida.faturamento"))
    if roles.get("data_evento"):
        d = _q(roles["data_evento"])
        measure, label = (f"sum({value})", money_label) if value else (order, _m("painel.medida.pedidos"))
        panels.append(_panel("mensal", _m("painel.mensal.titulo", msg_medida=label), "linha",
                             f"SELECT strftime(date_trunc('month', {d}), '%Y-%m') AS periodo, {measure} AS total {base} GROUP BY 1 ORDER BY 1",
                             prefix=currency if value else "", rotulos=labels))
    measure, label = (f"sum({value})", _m("painel.medida.faturamento")) if value else ("count(*)", _m("painel.medida.pedidos"))
    # Participacao no total facilita a leitura: 69 mil vendas viram 42% do total.
    share = lambda column, limit: (f"WITH g AS (SELECT {column}::VARCHAR AS categoria, {measure} AS valor FROM {VIEW_NAME} WHERE {context['efetivos']} AND {column} IS NOT NULL GROUP BY 1) "
                                   f"SELECT categoria, valor, round(100.0 * valor / nullif(sum(valor) OVER (), 0), 1) AS percentual FROM g ORDER BY valor DESC LIMIT {limit}")
    if roles.get("categoria"):
        panels.append(_com_visual(_panel("categoria", _m("painel.categoria.titulo", msg_medida=label), "barra",
                                         share(_q(roles["categoria"]), 12), rotulos=labels),
                                  {"y": "percentual", "rotulos": True, **({"prefixo": currency} if value and currency else {})}))
    if roles.get("regiao"):
        r = _q(roles["regiao"])
        panels.append(_com_visual(_panel("regiao", _m("painel.regiao.titulo", msg_medida=label), "barra",
                                         share(r, 30), rotulos=labels),
                                  {"y": "percentual", "rotulos": True, **({"prefixo": currency} if value and currency else {})}))
        if delivery and delivery[2]:
            # Mesmo corte da conclusao, para o grafico e o texto apontarem os mesmos grupos.
            minimum = f"greatest({MIN_GROUP}, (SELECT count(*) {base} AND {delivery[0]} IS NOT NULL) * {MIN_REGION_SHARE})"
            panels.append(_panel("regiao_atraso", _m("painel.regiao_atraso.titulo"), "barra",
                                 f"SELECT {r}::VARCHAR AS categoria, round(100.0 * count(*) FILTER ({delivery[2]}) / count(*), 1) AS atraso_pct, count(*) AS registros {base} AND {delivery[0]} IS NOT NULL AND {r} IS NOT NULL GROUP BY 1 HAVING count(*) >= {minimum} ORDER BY 2 DESC LIMIT 30",
                                 rotulos=labels))
    if delivery and delivery[2] and roles.get("nota"):
        promised = _q(roles["data_prometida"])
        gap = f"date_diff('day', {promised}::DATE, {delivery[0]}::DATE)"
        band = (f"CASE WHEN {gap} <= 0 THEN '1. No prazo' WHEN {gap} <= 3 THEN '2. 1 a 3 dias de atraso' WHEN {gap} <= 7 THEN '3. 4 a 7 dias de atraso' "
                f"WHEN {gap} <= 14 THEN '4. 8 a 14 dias de atraso' ELSE '5. 15 dias ou mais' END")
        panels.append(_panel("atraso_nota", _m("painel.atraso_nota.titulo"), "coluna",
                             f"SELECT {band} AS categoria, round(avg({_q(roles['nota'])}), 2) AS nota_media, count(*) AS registros {base} AND {delivery[0]} IS NOT NULL AND {_q(roles['nota'])} IS NOT NULL GROUP BY 1 ORDER BY 1",
                             rotulos=labels))
    if roles.get("vendedor"):
        # Grafico da conclusao de concentracao: mesma regra de corte dos 10% maiores.
        seller = _q(roles["vendedor"])
        panels.append(_com_visual(
            _panel("vendedores", _m("painel.vendedores.titulo", msg_medida=label), "coluna",
                   f"WITH v AS (SELECT {seller} AS k, {measure}::DOUBLE AS v {base} AND {seller} IS NOT NULL GROUP BY 1 HAVING v > 0), "
                   "r AS (SELECT v, row_number() OVER (ORDER BY v DESC) AS n, count(*) OVER () AS t FROM v) "
                   "SELECT CASE WHEN n <= greatest(1, floor(t * 0.1 + 0.5)) THEN '1. 10% maiores' WHEN n <= floor(t * 0.3 + 0.5) THEN '2. Do 11% ao 30%' "
                   "WHEN n <= floor(t * 0.6 + 0.5) THEN '3. Do 31% ao 60%' ELSE '4. Os 40% menores' END AS categoria, "
                   "count(*) AS vendedores, round(100.0 * sum(v) / sum(sum(v)) OVER (), 1) AS percentual FROM r GROUP BY 1 ORDER BY 1",
                   caption=_m(CHAVE_DA_LEGENDA_DE_VENDEDOR), rotulos=labels),
            {"y": "percentual", "rotulos": True, "sufixo": "%"}))
    if roles.get("status") and context.get("perdidos"):
        status = _q(roles["status"])
        # OS STATUS PERDIDOS ENTRAM POR JUNCAO, e nao por `", ".join` no sitio: a pontuacao de lista e
        # `lista.separador`, no catalogo. Cada status e DADO DO CLIENTE e entra como `dado_status`.
        perdidos = mensagens.juncao([_m("painel.status.perdido", dado_status=item)
                                     for item in context["perdidos"][:6]])
        panels.append(_com_visual(
            _panel("status", _m("painel.status.titulo"), "barra",
                   f"SELECT {status}::VARCHAR AS categoria, count(*) AS registros, round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percentual "
                   f"FROM {VIEW_NAME} WHERE {context['no_periodo']} AND {status} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15",
                   caption=_m("painel.status.legenda", msg_perdidos=perdidos), rotulos=labels),
            {"y": "percentual", "rotulos": True, "sufixo": "%"}))
    rows = (profile or {}).get("linhas")
    measures = _measures(roles, profile, labels)
    if roles.get("nota"):
        sql = target_sql((_q(roles["nota"]), labels.get(roles["nota"], roles["nota"])), measures, w, rows)
        title = _m("painel.correlacao.titulo_com_nota", col_nota=roles["nota"])
    else:
        sql = matrix_sql(measures, w, rows)
        title = _m("painel.correlacao.titulo")
    if sql:
        panels.append(_com_visual(_panel("correlacao", title, "barra", sql,
                                         caption=_m(CHAVE_DA_LEGENDA_DE_CORRELACAO), rotulos=labels),
                                  {"y": "correlacao", "rotulos": True}))
    money = {"prefixo": currency} if currency else {}
    if value:
        entity = next((role for role in ("produto", "categoria") if roles.get(role)), None)
        if entity:
            name = _m(f"negocio.entidade.{ENTITY_WORDS[entity]}")
            e = _q(roles[entity])
            panels.append(_com_visual(
                _panel("abc", _m("painel.abc.titulo", msg_entidade=name), "coluna",
                       carteira.abc_sql(e, value, w), caption=_m(carteira.CHAVE_DA_LEGENDA_ABC),
                       rotulos=labels),
                {"y": "percentual", "rotulos": True, **money}))
            panels.append(_com_visual(
                _panel("pareto", _m("painel.pareto.titulo", msg_entidade=name), "linha",
                       carteira.pareto_sql(e, value, w), caption=_m(carteira.CHAVE_DA_LEGENDA_PARETO),
                       rotulos=labels),
                {}))
        if roles.get("cliente") and roles.get("pedido") and roles.get("data_evento"):
            panels.append(_com_visual(
                _panel("rfm", _m("painel.rfm.titulo"), "barra",
                       carteira.rfm_sql(_q(roles["cliente"]), _q(roles["pedido"]), _q(roles["data_evento"]), value, w),
                       caption=_m(carteira.CHAVE_DA_LEGENDA_RFM), rotulos=labels),
                {"y": "percentual", "rotulos": True, **money}))
        if roles.get("data_evento") and context.get("periodo"):
            forecast = projecao.projection_sql(_q(roles["data_evento"]), f"sum({value})", w, context["periodo"]["meses"])
            if forecast:
                panels.append(_com_visual(
                    _panel("projecao", _m("painel.projecao.titulo", msg_medida=money_label,
                                          num_meses=mensagens.numero(projecao.HORIZON, 0, milhar=False)),
                           "linha", forecast, caption=_m(projecao.CHAVE_DA_LEGENDA), rotulos=labels),
                    {"series": projecao.SERIES, **money}))
    if roles.get("comentario") and themes:
        comment = _q(roles["comentario"])
        score = _q(roles["nota"]) if roles.get("nota") else None
        panels.append(_com_visual(
            _panel("termos", _m("painel.termos.titulo"), "barra",
                   termos.summary_sql(comment, w, themes, score),
                   caption=_m(termos.CHAVE_DA_LEGENDA), rotulos=labels),
            {"y": "percentual", "rotulos": True}))
        panels.append(_com_visual(
            _panel("termos_variantes", _m("painel.termos_variantes.titulo"), "tabela",
                   termos.variants_sql(comment, w, themes),
                   caption=_m(termos.CHAVE_DA_LEGENDA_DE_VARIANTES), rotulos=labels),
            {}))
    return panels


# Os cinco campos de texto de uma conclusao, na ordem em que o documento os imprime. `limite` e o
# unico opcional, e a ausencia dele e string vazia (nunca `None`): e assim que 5754e46 gravava.
CAMPOS_DA_CONCLUSAO = ("titulo", "o_que", "por_que", "acao", "limite")


def _finding(key: str, textos: dict, impact: float, panel: str | None) -> dict:
    """Uma conclusao: o PAR (chave, args) de cada campo, e o texto em portugues ao lado.

    O QUE MUDOU NO PASSO 6, e por que nesta ordem. Antes, os cinco campos chegavam aqui como texto
    pronto, montado por f-string no corpo de cada regra -- doze funcoes, quinze chamadas, e nenhuma
    delas com como falar outra lingua. Agora cada campo chega como ESPECIFICACAO (chave de catalogo
    mais argumentos) e o texto gravado e RENDERIZADO dela, em `pt-BR`, aqui.

    E O TEXTO CONTINUA GRAVADO, de proposito. As conclusoes sao campo do cofre
    (`doc["negocio"]["conclusoes"][]`) e analise gravada antes deste passo nao tem o irmao
    `mensagens`: `service._readable` renderiza do irmao quando ele existe e usa o texto gravado
    quando nao existe. Trocar o texto gravado por chave fecharia a porta de tras -- analise antiga
    abriria sem conclusao nenhuma.

    A regra da rodada vale aqui: o texto renderizado em `pt-BR` tem de ser byte a byte o de 5754e46,
    e e `tests/test_frases_do_resumo.py` que o afirma, frase por frase, sobre base sintetica.
    """
    item = {"id": key, "impacto": round(min(100, max(0, impact))),
            "painel": f"n_{panel}" if panel else None, "mensagens": textos}
    for campo in CAMPOS_DA_CONCLUSAO:
        spec = textos.get(campo)
        item[campo] = mensagens.render(spec, formato.IDIOMA_PADRAO) if spec else ""
    # A ordem das chaves do dicionario e a de 5754e46 (`id`, os cinco campos, `impacto`, `painel`),
    # porque ela entra no JSON gravado e no `sha256` do dossie, que o golden compara.
    return {"id": item["id"], "titulo": item["titulo"], "o_que": item["o_que"],
            "por_que": item["por_que"], "acao": item["acao"], "impacto": item["impacto"],
            "painel": item["painel"], "limite": item["limite"], "mensagens": textos}


def _trend(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("data_evento"):
        return None
    d = _q(roles["data_evento"])
    # O sujeito vira CODIGO: "As vendas" e "Os registros" eram texto em portugues escolhido aqui, e
    # texto escolhido no sitio nao tem como falar outra lingua. O `select` do catalogo o escreve.
    measure, sujeito = (f"sum({_q(roles['valor'])})::DOUBLE", "vendas") if roles.get("valor") else ("count(*)::DOUBLE", "registros")
    rows = con.execute(f"SELECT strftime(date_trunc('month', {d}), '%Y-%m'), {measure} FROM {VIEW_NAME} WHERE {context['efetivos']} GROUP BY 1 ORDER BY 1").fetchall()
    if len(rows) < MIN_MONTHS_TREND:
        return None
    recent = rows[-min(RECENT_MONTHS, len(rows)):]
    # Com sazonalidade confirmada (24 meses ou mais), cada mes e dividido pelo fator da sua epoca do ano:
    # a alta de novembro e dezembro nao pode parecer tendencia.
    factors = est.seasonal_factors([row[1] or 0.0 for row in rows], [int(row[0][5:7]) for row in rows])
    values = [row[1] / factors[int(row[0][5:7])] if factors else row[1] for row in recent]
    middle = statistics.median(values)
    if middle <= 0:
        return None
    slope = scipy_stats.theilslopes(values, range(len(values)))[0] / middle * 100
    p_value = scipy_stats.kendalltau(range(len(values)), values).pvalue
    janela = _janela(recent[0][0], recent[-1][0])
    sazonalidade = "sim" if factors else "nao"
    earlier = rows[:-len(recent)]
    grew = len(earlier) >= 3 and statistics.fmean(row[1] for row in earlier[:3]) > 0 and middle / statistics.fmean(row[1] for row in earlier[:3]) - 1
    if p_value < 0.1 and abs(slope) >= STABLE_SLOPE:
        return _finding("tendencia", {
            "titulo": _m("negocio.tendencia.titulo", cod_sujeito=sujeito,
                         cod_estado="alta" if slope > 0 else "queda"),
            "o_que": _m("negocio.tendencia.o_que_confirmado", msg_janela=janela,
                        num_variacao=_num(slope, 1), cod_sazonalidade=sazonalidade),
            "por_que": _m("negocio.tendencia.por_que_confirmado"),
            "acao": _m("negocio.tendencia.acao_alta" if slope > 0 else "negocio.tendencia.acao_queda"),
        }, 75 if slope < 0 else 55, "mensal")
    parou = bool(grew and grew >= 0.3)
    return _finding("tendencia", {
        "titulo": _m("negocio.tendencia.titulo", cod_sujeito=sujeito,
                     cod_estado="parou" if parou else "estavel"),
        "o_que": _m("negocio.tendencia.o_que_sem_confirmacao", msg_janela=janela,
                    num_variacao=_num(slope, 1), cod_sazonalidade=sazonalidade,
                    cod_patamar="sim" if parou else "nao",
                    **({"num_crescimento": _pct(grew * 100, 0)} if parou else {})),
        "por_que": _m("negocio.tendencia.por_que_estavel"),
        "acao": _m("negocio.tendencia.acao_estavel"),
    }, 80 if parou else 45, "mensal")


def _delay(con, roles: dict, context: dict) -> list[dict]:
    delivery = _delivery_sql(roles)
    if not delivery or not delivery[2]:
        return []
    delivered, _days, late = delivery
    w = f"{context['efetivos']} AND {delivered} IS NOT NULL"
    total, delayed = con.execute(f"SELECT count(*), count(*) FILTER ({late}) FROM {VIEW_NAME} WHERE {w}").fetchone()
    if not total or not delayed:
        return []
    rate = 100 * delayed / total
    found = []
    if roles.get("nota"):
        n = _q(roles["nota"])
        row = con.execute(f"SELECT avg({n}) FILTER (NOT ({late}))::DOUBLE, avg({n}) FILTER ({late})::DOUBLE, avg({n})::DOUBLE, count({n}) FILTER ({late}), count({n}) FILTER (NOT ({late})) FROM {VIEW_NAME} WHERE {w}").fetchone()
        if row[0] is not None and row[1] is not None and min(row[3], row[4]) >= MIN_GROUP and row[0] - row[1] >= 0.2:
            found.append(_finding("atraso_nota", {
                "titulo": _m("negocio.atraso_nota.titulo",
                             cod_intensidade="muito" if row[0] - row[1] >= 1 else "pouco"),
                "o_que": _m("negocio.atraso_nota.o_que", num_taxa=_pct(rate),
                            num_no_prazo=_num(row[0], 2), num_com_atraso=_num(row[1], 2)),
                "por_que": _m("negocio.atraso_nota.por_que", num_geral=_num(row[2], 2),
                              num_no_prazo=_num(row[0], 2)),
                "acao": _m("negocio.atraso_nota.acao"),
                "limite": _m("negocio.atraso_nota.limite"),
            }, 60 + min(35, (row[0] - row[1]) * 15), "atraso_nota"))
    if roles.get("regiao"):
        r = _q(roles["regiao"])
        groups = con.execute(f"SELECT {r}::VARCHAR, count(*), 100.0 * count(*) FILTER ({late}) / count(*) FROM {VIEW_NAME} WHERE {w} AND {r} IS NOT NULL GROUP BY 1 HAVING count(*) >= greatest({MIN_GROUP}, {total} * {MIN_REGION_SHARE}) ORDER BY 3 DESC").fetchall()
        if len(groups) >= 3 and groups[0][2] >= rate * 1.5:
            top = groups[:3]
            found.append(_finding("regiao_atraso", {
                "titulo": _m("negocio.regiao_atraso.titulo"),
                "o_que": _m("negocio.regiao_atraso.o_que", num_taxa=_pct(rate),
                            msg_regioes=mensagens.juncao(
                                [_m("negocio.regiao_atraso.item", dado_regiao=item[0],
                                    num_taxa=_pct(item[2])) for item in top])),
                "por_que": _m("negocio.regiao_atraso.por_que"),
                "acao": _m("negocio.regiao_atraso.acao"),
                "limite": _m("negocio.regiao_atraso.limite"),
            }, 50 + min(30, (groups[0][2] / rate - 1) * 20), "regiao_atraso"))
    return found


def _concentration(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("vendedor"):
        return None
    s = _q(roles["vendedor"])
    measure = f"sum({_q(roles['valor'])})::DOUBLE" if roles.get("valor") else "count(*)::DOUBLE"
    values = [row[0] for row in con.execute(f"SELECT {measure} v FROM {VIEW_NAME} WHERE {context['efetivos']} AND {s} IS NOT NULL GROUP BY {s} HAVING v > 0 ORDER BY v DESC").fetchall()]
    if len(values) < 20:
        return None
    top = max(1, math.floor(len(values) * 0.1 + 0.5))
    share = 100 * sum(values[:top]) / sum(values)
    if share < 40:
        return None
    return _finding("concentracao", {
        "titulo": _m("negocio.concentracao.titulo"),
        "o_que": _m("negocio.concentracao.o_que", num_maiores=_num(top), num_fatia=_pct(10, 0),
                    num_total=_num(len(values)), num_participacao=_pct(share)),
        "por_que": _m("negocio.concentracao.por_que"),
        "acao": _m("negocio.concentracao.acao"),
        "limite": _m("negocio.concentracao.limite"),
    }, 35 + share / 2, "vendedores")


def _repeat(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("cliente") or not roles.get("pedido"):
        return None
    client, order = _q(roles["cliente"]), _q(roles["pedido"])
    total, repeat = con.execute(f"WITH c AS (SELECT {client} k, count(DISTINCT {order}) n FROM {VIEW_NAME} WHERE {context['efetivos']} AND {client} IS NOT NULL GROUP BY 1) SELECT count(*), count(*) FILTER (n >= 2) FROM c").fetchone()
    if not total or total < 100:
        return None
    rate = 100 * repeat / total
    if rate >= 20:
        return None
    return _finding("recompra", {
        "titulo": _m("negocio.recompra.titulo"),
        "o_que": _m("negocio.recompra.o_que", num_taxa=_pct(rate), num_total=_num(total)),
        "por_que": _m("negocio.recompra.por_que"),
        "acao": _m("negocio.recompra.acao"),
        "limite": _m("negocio.recompra.limite"),
    }, 72 if rate < 5 else 55, "recompra")


def _freight(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("frete") or not roles.get("valor"):
        return None
    value, freight = _q(roles["valor"]), _q(roles["frete"])
    row = con.execute(f"""WITH b AS (SELECT {value}::DOUBLE v, {freight}::DOUBLE f FROM {VIEW_NAME} WHERE {context['efetivos']} AND {freight} IS NOT NULL AND {value} > 0),
        q AS (SELECT quantile_cont(v, 0.25) c FROM b)
        SELECT sum(f) / sum(v), sum(f) FILTER (v <= c) / sum(v) FILTER (v <= c), any_value(c) FROM b, q""").fetchone()
    if row[0] is None or row[1] is None or row[1] < 0.2 or row[1] < row[0] * 1.3:
        return None
    return _finding("frete", {
        "titulo": _m("negocio.frete.titulo"),
        "o_que": _m("negocio.frete.o_que", num_geral=_pct(row[0] * 100),
                    num_quarto=_pct(row[1] * 100), num_corte=_num(row[2], 2)),
        "por_que": _m("negocio.frete.por_que"),
        "acao": _m("negocio.frete.acao"),
        "limite": _m("negocio.frete.limite"),
    }, 35 + min(35, row[1] * 60), "frete_pct")


def _losses(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("status") or not context["perdidos"]:
        return None
    s = _q(roles["status"])
    items = ", ".join(_lit(item) for item in context["perdidos"])
    value = (f"sum({_q(roles['valor'])}) FILTER ({s}::VARCHAR IN ({items}))::DOUBLE, sum({_q(roles['valor'])})::DOUBLE, "
             f"count({_q(roles['valor'])}) FILTER ({s}::VARCHAR IN ({items}))") if roles.get("valor") else "NULL, NULL, 0"
    total, lost, lost_value, all_value, valued = con.execute(f"SELECT count(*), count(*) FILTER ({s}::VARCHAR IN ({items})), {value} FROM {VIEW_NAME} WHERE {context['no_periodo']}").fetchone()
    if not total or not lost:
        return None
    rate = 100 * lost / total
    # Registro perdido sem valor subestimaria a perda em dinheiro, entao o percentual nao e mostrado.
    complete = valued >= lost * 0.8
    detalhe = bool(complete and lost_value and all_value)
    peso = "pequeno" if rate < 3 else "relevante"
    textos = {
        "titulo": _m("negocio.perdas.titulo", cod_peso=peso),
        "o_que": _m("negocio.perdas.o_que", num_taxa=_pct(rate),
                    cod_detalhe="sim" if detalhe else "nao",
                    **({"num_valor": _pct(100 * lost_value / all_value)} if detalhe else {})),
        "por_que": _m("negocio.perdas.por_que"),
        "acao": _m("negocio.perdas.acao", cod_peso=peso),
    }
    if not complete and roles.get("valor"):
        textos["limite"] = _m("negocio.perdas.limite",
                              num_taxa=_pct(100 * (lost - valued) / lost, 0))
    return _finding("perdas", textos, 20 if rate < 3 else 55 + min(30, rate * 2), "status")


def _categories(con, roles: dict, context: dict) -> dict | None:
    if not roles.get("categoria"):
        return None
    c = _q(roles["categoria"])
    measure = f"sum({_q(roles['valor'])})::DOUBLE" if roles.get("valor") else "count(*)::DOUBLE"
    rows = con.execute(f"SELECT {c}::VARCHAR, {measure} v FROM {VIEW_NAME} WHERE {context['efetivos']} AND {c} IS NOT NULL GROUP BY 1 HAVING v > 0 ORDER BY v DESC").fetchall()
    if len(rows) < 5:
        return None
    total = sum(row[1] for row in rows)
    share = 100 * sum(row[1] for row in rows[:5]) / total
    # A JUNCAO TAMBEM E CHAVE DE CATALOGO, e nao `", ".join(...)` no sitio -- a mesma forma de
    # `_delay` e `_correlation`. Com o literal aqui, um idioma com outro separador de lista traduzia
    # `regiao_atraso` e NAO traduzia `categorias`: duas regras na mesma superficie. E a lider entra
    # embrulhada em `negocio.categorias.lider` (`{dado_categoria}`) em vez de ir como folha de uma
    # lista, porque folha dentro de `itens` sai do universo de (P4) -- `folhas_da_especificacao` so
    # desce por `args`, entao nome cru de categoria ali dentro nao seria conferido por regra nenhuma.
    lideres = mensagens.juncao([_m("negocio.categorias.lider", dado_categoria=row[0])
                                for row in rows[:3]])
    # Sem coluna de valor, a contagem e de registros, e nao de vendas.
    medida = "vendas" if roles.get("valor") else "registros"
    return _finding("categorias", {
        "titulo": _m("negocio.categorias.titulo", cod_medida=medida),
        # `num_total` nao usa `_num(...)` (que agrupa): a forma de 5754e46 era `{len(rows)}`, SEM
        # agrupamento de milhar. Ate 81b789b isso era `str(len(rows))`, uma string com digito dentro
        # de um `args` gravado; agora e a especificacao `numero(n, 0, milhar=False)`, que escreve o
        # mesmo texto em portugues e, em ingles, agrupa pela convencao do idioma -- a decisao do dono
        # de 2026-12-15 passa por `Convencao.agrupa_sempre`, dentro de `formato`.
        "o_que": _m("negocio.categorias.o_que", num_total=mensagens.numero(len(rows), 0, milhar=False),
                    num_participacao=_pct(share), cod_medida=medida, msg_lideres=lideres),
        "por_que": _m("negocio.categorias.por_que"),
        "acao": _m("negocio.categorias.acao"),
        "limite": _m("negocio.categorias.limite"),
    }, 30 + share / 3, "categoria")


def _correlation(con, roles: dict, panels: list[dict]) -> dict | None:
    """Destaca a relacao mais forte do painel de correlacao, com a forca em palavras."""
    panel = next((item for item in panels if item["id"] == "n_correlacao"), None)
    if not panel:
        return None
    rows = con.execute(panel["sql"]).fetchall()
    if not rows or abs(rows[0][1]) < 0.1:
        return None
    pair, rho, _word, n = rows[0]
    word = strength(rho)
    sentido = "mesmo" if rho > 0 else "opostos"
    band = est.spearman_ci(rho, n)
    # O PEDACO AUSENTE TAMBEM E CHAVE, e nao string vazia: `msg_margem=""` poria TEXTO CRU num
    # argumento de mensagem, e a regra de (P4) -- todo `msg_` carrega outra especificacao -- deixaria
    # de ser total. `lista.vazio` e a mensagem que nao escreve nada, e ela e do catalogo como as outras.
    margem = _m("negocio.correlacao.margem", num_minimo=_num(band[0], 2), num_maximo=_num(band[1], 2),
                cod_faixa="mesma" if strength(band[0]) == strength(band[1]) == word else "outra") \
        if band else _m("lista.vazio")
    if roles.get("nota"):
        outras = [_m("negocio.correlacao.seguinte_item", dado_medida=_lower(_plain(row[0])),
                     num_valor=_num(row[1], 2)) for row in rows[1:3] if abs(row[1]) >= 0.1]
        seguintes = _m("negocio.correlacao.seguintes",
                       msg_medidas=mensagens.juncao(outras, ultima="lista.e")) if outras \
            else _m("lista.vazio")
        o_que = _m("negocio.correlacao.o_que_com_nota", dado_medida=_lower(_plain(pair)),
                   msg_forca=_forca(word), num_valor=_num(rho, 2), num_registros=_num(n),
                   cod_sentido=sentido, msg_margem=margem, msg_seguintes=seguintes)
        titulo = _m("negocio.correlacao.titulo_com_nota", dado_medida=_plain(pair))
    else:
        o_que = _m("negocio.correlacao.o_que", dado_par=pair, msg_forca=_forca(word),
                   num_valor=_num(rho, 2), num_registros=_num(n), cod_sentido=sentido,
                   msg_margem=margem)
        titulo = _m("negocio.correlacao.titulo")
    item = _finding("correlacao", {
        "titulo": titulo,
        "o_que": o_que,
        "por_que": _m("negocio.correlacao.por_que_relevante" if abs(rho) >= 0.3
                      else "negocio.correlacao.por_que_fraca"),
        "acao": _m("negocio.correlacao.acao"),
        "limite": _m("negocio.correlacao.limite"),
    }, 40 + min(40, abs(rho) * 60), "correlacao")
    item["medida"], item["rho"], item["forca"] = pair, rho, word
    return item


def _rows(con, panels: list[dict], panel_id: str) -> list[tuple]:
    panel = next((item for item in panels if item["id"] == panel_id), None)
    return con.execute(panel["sql"]).fetchall() if panel else []


def _money(value: float, currency: str) -> dict:
    """O valor com o simbolo da moeda, como especificacao. Sem moeda, so o numero.

    O simbolo e CODIGO escolhido pelo analista (`CURRENCIES`), nao texto traduzivel: `R$` e `R$` em
    qualquer idioma. O que muda de lingua e a palavra da notacao larga, e ela vem do catalogo.
    """
    grande = _large(value)
    if not currency:
        return grande
    return mensagens.especificacao("negocio.dinheiro", dado_moeda=currency, msg_valor=grande)


def _abc(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = {row[0]: row for row in _rows(con, panels, "n_abc")}
    a, c = rows.get("Classe A"), rows.get("Classe C")
    total = sum(row[1] for row in rows.values())
    if not a or total < 20:
        return None
    entidade = _m(f"negocio.entidade.{ENTITY_WORDS['produto' if roles.get('produto') else 'categoria']}")
    return _finding("abc", {
        "titulo": _m("negocio.abc.titulo", cod_forma="concentrado" if a[2] <= 30 else "espalhado",
                     msg_entidade=entidade),
        "o_que": _m("negocio.abc.o_que", num_fatia=_pct(a[2]), msg_entidade=entidade,
                    num_itens=_num(a[1]), num_total=_num(total), num_faturamento=_pct(a[4]),
                    cod_classe_c="sim" if c else "nao",
                    **({"num_fatia_c": _pct(c[2]), "num_faturamento_c": _pct(c[4])} if c else {})),
        "por_que": _m("negocio.abc.por_que"),
        "acao": _m("negocio.abc.acao", msg_entidade=entidade),
        "limite": _m("negocio.abc.limite"),
    }, 35 + max(0, 30 - a[2]), "abc")


def _repurchase_gap(con, roles: dict, context: dict, horizon: int) -> tuple[float, float] | None:
    """Intervalo tipico entre duas compras seguidas do mesmo cliente: a regua para dizer que alguem nao voltou."""
    client, order, when = _q(roles["cliente"]), _q(roles["pedido"]), _q(roles["data_evento"])
    try:
        row = con.execute(
            f"WITH o AS (SELECT {client}::VARCHAR AS k, {order}::VARCHAR AS p, min({when})::DATE AS d FROM {VIEW_NAME} "
            f"WHERE {context['efetivos']} AND {client} IS NOT NULL AND {when} IS NOT NULL GROUP BY 1, 2), "
            "g AS (SELECT date_diff('day', lag(d) OVER (PARTITION BY k ORDER BY d, p), d) AS dias FROM o) "
            f"SELECT median(dias)::DOUBLE, count(*), 100.0 * avg((dias <= {int(horizon)})::INTEGER) FROM g WHERE dias IS NOT NULL").fetchone()
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        return None
    if not row or row[0] is None or row[1] < 30:
        return None
    return row[0], row[2]


def _rfm(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = {row[0]: row for row in _rows(con, panels, "n_rfm")}
    total = sum(row[1] for row in rows.values())
    lost = rows.get(carteira.SEGMENTS[4])
    # Um grupo minusculo nao merece uma conclusao propria.
    if total < 100 or not lost or (lost[2] < 5 and lost[4] < 5):
        return None
    loyal = sum(rows[key][1] for key in carteira.SEGMENTS[:2] if key in rows)
    gap = _repurchase_gap(con, roles, context, lost[5]) if lost[5] is not None else None
    ritmo: dict = {"cod_ritmo": "nao"}
    if gap:
        typical, share = gap
        ritmo = {"cod_ritmo": "sim", "num_tipico": _num(typical), "num_recompras": _pct(share),
                 "cod_relacao": ("bem_acima" if lost[5] >= 2 * typical
                                 else "acima" if lost[5] > typical else "dentro")}
    return _finding("rfm", {
        "titulo": _m("negocio.rfm.titulo"),
        "o_que": _m("negocio.rfm.o_que", num_clientes=_num(lost[1]), num_fatia=_pct(lost[2]),
                    num_dias=_num(lost[5]), num_faturamento=_pct(lost[4]),
                    num_fieis=_pct(100 * loyal / total), **ritmo),
        "por_que": _m("negocio.rfm.por_que"),
        "acao": _m("negocio.rfm.acao"),
        "limite": _m("negocio.rfm.limite"),
    }, 40 + min(30, lost[4]), "rfm")


def _seasonal_projection(con, roles: dict, context: dict, panels: list[dict]) -> None:
    """Troca a reta pela regra sazonal quando ela erra claramente menos em previsoes feitas a partir do passado."""
    panel = next((item for item in panels if item["id"] == "n_projecao"), None)
    if not panel or not roles.get("valor"):
        return
    try:
        date, value = _q(roles["data_evento"]), _q(roles["valor"])
        values = [row[1] or 0.0 for row in con.execute(projecao.monthly_sql(date, f"sum({value})", context["efetivos"])).fetchall()]
        choice = projecao.choose(values)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        return
    if choice:
        panel["sql"] = projecao.seasonal_sql(date, f"sum({value})", context["efetivos"], choice["faixa"])
        panel["visual"] = {**panel.get("visual", {}), "legenda": projecao.SEASONAL_CAPTION}
        # O IRMAO ACOMPANHA A TROCA. Sem isto, o painel ficaria com o texto sazonal GRAVADO e a
        # especificacao da legenda de tendencia ao lado -- e `_readable` renderizaria a legenda
        # ERRADA, que e pior que legenda em portugues: seria a frase de outro metodo.
        panel["mensagens"] = {**panel.get("mensagens", {}),
                              "legenda": _m(projecao.CHAVE_DA_LEGENDA_SAZONAL)}


def _projection(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    future = [row for row in _rows(con, panels, "n_projecao") if row[1] is None and row[2] is not None]
    if not future:
        return None
    middle = statistics.fmean(row[2] for row in future)
    low, high = min(row[3] for row in future), max(row[4] for row in future)
    panel = next((item for item in panels if item["id"] == "n_projecao"), {})
    seasonal = (panel.get("visual") or {}).get("legenda") == projecao.SEASONAL_CAPTION
    return _finding("projecao", {
        "titulo": _m("negocio.projecao.titulo"),
        "o_que": _m("negocio.projecao.o_que",
                    msg_janela=_janela(future[0][0] + "-01", future[-1][0] + "-01"),
                    msg_medio=_money(middle, currency), msg_minimo=_money(low, currency),
                    msg_maximo=_money(high, currency)),
        "por_que": _m("negocio.projecao.por_que"),
        "acao": _m("negocio.projecao.acao"),
        "limite": _m("negocio.projecao.limite_sazonal" if seasonal
                     else "negocio.projecao.limite_linear"),
    }, 42, "projecao")


def _themes(con, roles: dict, panels: list[dict], currency: str, context: dict) -> dict | None:
    rows = [row for row in _rows(con, panels, "n_termos") if row[1]]
    if not rows:
        return None
    if roles.get("nota") and len(rows[0]) > 3:
        comment, score = _q(roles["comentario"]), _q(roles["nota"])
        overall, total, variance = con.execute(
            f"SELECT avg({score})::DOUBLE, count({score}), var_samp({score})::DOUBLE FROM {VIEW_NAME} "
            f"WHERE {context['efetivos']} AND {comment} IS NOT NULL AND length(trim({comment}::VARCHAR)) > 0").fetchone()
        scored = [row for row in rows if row[3] is not None and row[1] >= MIN_GROUP]
        worst = min(scored, key=lambda row: row[3]) if scored else None
        test = None
        if overall is not None and worst and variance and total - worst[1] >= 2:
            # Quem cita o tema contra quem nao cita, com a variancia do conjunto (aproximacao conservadora).
            rest = (overall * total - worst[3] * worst[1]) / (total - worst[1])
            test = est.welch(worst[1], worst[3], variance, total - worst[1], rest, variance)
        if overall is not None and worst and overall - worst[3] >= 0.2 and (test is None or test[0] < 0.05):
            prova: dict = {"cod_prova": "nao"}
            if test:
                prova = {"cod_prova": "sim",
                         "msg_valor_p": (_m("negocio.termos.valor_p_minimo") if test[0] < 0.001
                                         else _m("negocio.termos.valor_p", num_valor=_num(test[0], 3)))}
            return _finding("termos", {
                "titulo": _m("negocio.termos.titulo_nota", dado_tema=worst[0]),
                "o_que": _m("negocio.termos.o_que_nota", dado_tema=worst[0],
                            num_fatia=_pct(worst[2]), num_quantidade=_num(worst[1]),
                            num_media=_num(worst[3], 2), num_geral=_num(overall, 2), **prova),
                "por_que": _m("negocio.termos.por_que_nota"),
                "acao": _m("negocio.termos.acao_nota"),
                "limite": _m("negocio.termos.limite"),
            }, 45 + min(35, max(0, (overall - worst[3]) * 20)), "termos")
    top = max(rows, key=lambda row: row[1])
    return _finding("termos", {
        "titulo": _m("negocio.termos.titulo", dado_tema=top[0]),
        "o_que": _m("negocio.termos.o_que", dado_tema=top[0], num_fatia=_pct(top[2]),
                    num_quantidade=_num(top[1])),
        "por_que": _m("negocio.termos.por_que"),
        "acao": _m("negocio.termos.acao"),
        "limite": _m("negocio.termos.limite"),
    }, 40, "termos")


def role_warnings(con, profile: dict, roles: dict, context: dict | None = None) -> list[dict]:
    """Avisos para o analista conferir o significado das colunas antes de confiar nos indicadores."""
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]
    warnings: list[dict] = []

    def add(role: str, severity: str, text: str) -> None:
        warnings.append({"papel": role, "severidade": severity, "texto": text})

    for role in ("valor", "data_evento", "cliente", "pedido", "nota"):
        options = [c["nome"] for c in columns if _usable(c, role) and any(re.search(pattern, c["nome"], re.IGNORECASE) for pattern in PATTERNS[role])
                   and not (role in EXCLUDE and EXCLUDE[role].search(c["nome"]))]
        if len(options) > 1:
            add(role, "atencao", f"Há {len(options)} colunas que podem ser {ROLES[role].lower()}: {', '.join(options[:4])}. Confira qual é a certa.")
    value = roles.get("valor")
    if value:
        if UNIT_PRICE.search(value):
            # Quantidade de itens vendidos, e nao de fotos, parcelas ou medias vindas de outra tabela.
            quantity = [c["nome"] for c in columns if re.search(r"(^|_)(qtd|quantidade|quantity|qty|unidades)($|_)", c["nome"], re.IGNORECASE) and c["classe"] == "metrica"
                        and not re.search(r"photo|foto|imag|parcela|installment|lenght|length|_media$|_registros$", c["nome"], re.IGNORECASE)]
            if quantity:
                add("valor", "critico", f"O valor escolhido parece preço unitário e há uma coluna de quantidade ({quantity[0]}). Se cada linha tem várias unidades, o faturamento fica subestimado.")
            else:
                add("valor", "info", "O valor escolhido parece um preço. Confirme que cada linha é uma venda e não a cotação de um item.")
        if roles.get("frete") is None and any(FREIGHT.search(c["nome"]) for c in columns):
            add("frete", "info", "Existe uma coluna de frete que não foi indicada. Indique-a para separar o frete do faturamento.")
    else:
        add("valor", "atencao", "Sem coluna de valor: faturamento, ticket, curva ABC, projeção e RFM não serão calculados.")
    when = roles.get("data_evento")
    if when:
        if re.search(r"approv|aprova|entreg|deliver|review|carrier|limit|pagamento|payment", when, re.IGNORECASE):
            add("data_evento", "atencao", f"A data da venda escolhida ({when}) parece ser de outra etapa, como aprovação ou entrega. Os meses podem ficar deslocados.")
    else:
        add("data_evento", "atencao", "Sem data da venda: não haverá evolução mensal, comparação de períodos nem projeção.")
    if roles.get("pedido") is None and value:
        add("pedido", "info", "Sem número do pedido, o ticket médio é calculado por linha, e não por pedido.")
    period = (context or {}).get("periodo")
    if period and period.get("meses_excluidos"):
        excluded = period["meses_excluidos"]
        shown = ", ".join(_month_texto(item) for item in excluded[:4]) + (f" e mais {len(excluded) - 4}" if len(excluded) > 4 else "")
        reason = "fora do período escolhido" if period.get("manual") else "incompletos ou com volume residual"
        # TEXTO: `avisos_papeis` e campo gravado que nao passa por mensagem (fora do recorte).
        add("data_evento", "atencao", f"{_num_texto(period['linhas_excluidas'])} registros de {len(excluded)} meses ficaram fora das conclusões, por estarem {reason}: {shown}.")
    if period and period.get("meses_sem_dados"):
        empty = period["meses_sem_dados"]
        add("data_evento", "critico", f"O período escolhido tem {len(empty)} meses sem nenhum dado ({_month_texto(empty[0])} a {_month_texto(empty[-1])}). "
            f"A base só tem dados de {_month_texto(period['primeiro_dado'][:7])} a {_month_texto(period['ultimo_dado'][:7])}. "
            "Se os dados estão em outro arquivo ou em outra aba do Excel, crie a análise com Todas as abas ou com a pasta inteira.")
    if period and period.get("meses_fracos"):
        add("data_evento", "atencao", "Meses com volume muito abaixo dos demais no período escolhido: " + ", ".join(_month_texto(item) for item in period["meses_fracos"][:4]) + ". Podem estar incompletos.")
    if (context or {}).get("perdidos"):
        add("status", "info", "Considerados perdidos e fora dos indicadores: " + ", ".join(context["perdidos"][:6]) + ".")
    return warnings


def build_business(con, profile: dict, roles: dict, labels: dict | None = None, currency: str = DEFAULT_CURRENCY,
                   themes: list[dict] | None = None, period: dict | None = None) -> tuple[dict, list[dict]]:
    """Retorna a leitura executiva e os paineis que a comprovam."""
    context = _context(con, roles, period)
    currency = currency if currency in CURRENCIES else DEFAULT_CURRENCY
    panels = build_panels(roles, context, labels, currency, profile, themes)
    _seasonal_projection(con, roles, context, panels)
    found: list[dict] = []
    for rule in (_trend, _concentration, _repeat, _freight, _losses, _categories):
        try:
            item = rule(con, roles, context)
        except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
            item = None
        if item:
            found.append(item)
    for rule in (_abc, _rfm, _projection, _themes):
        try:
            item = rule(con, roles, panels, currency, context)
        except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
            item = None
        if item:
            found.append(item)
    try:
        found.extend(_delay(con, roles, context))
    except Exception:
        pass
    try:
        item = _correlation(con, roles, panels)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        item = None
    delay = next((entry for entry in found if entry["id"] == "atraso_nota"), None)
    if item and delay and item.pop("medida") in DELAY_MEASURES:
        # Mesma historia: a correlacao entra na conclusao do atraso, que o gestor le primeiro.
        #
        # A FRASE EMENDADA VIRA JUNCAO DE MENSAGENS, e nao concatenacao de texto: emendar o texto
        # gravado deixaria metade da conclusao fora do catalogo, e ela chegaria ao resumo em
        # portugues com a outra metade traduzida.
        emenda = _m("negocio.atraso_nota.correlacao", msg_forca=_forca(item["forca"]),
                    num_valor=_num(item["rho"], 2),
                    cod_nota="poucos" if abs(item["rho"]) < 0.5 else "muitos")
        delay["mensagens"]["o_que"] = mensagens.juncao(
            [delay["mensagens"]["o_que"], emenda], separador="lista.vazio")
        delay["o_que"] = mensagens.render(delay["mensagens"]["o_que"], formato.IDIOMA_PADRAO)
        delay["painel_correlacao"] = "n_correlacao"
    elif item:
        item.pop("medida", None)
        found.append({key: value for key, value in item.items() if key not in ("rho", "forca")})
    found.sort(key=lambda item: (-item["impacto"], item["id"]))
    ids = {panel["id"] for panel in panels}
    for item in found:
        if item["painel"] not in ids:
            item["painel"] = None
    # OS LIMITES TAMBEM SAO CAMPO GRAVADO (`negocio.limites`), e por isso eles seguem a mesma regra
    # das conclusoes: a especificacao e a fonte, o texto em portugues sai dela. O irmao vai para
    # `negocio["limites_mensagens"]`, ao lado da lista de texto -- analise gravada antes deste passo
    # nao tem o irmao, e `service._readable` usa o texto gravado nesse caso.
    #
    # `num_registros` e `num_meses` NAO agrupam: a forma de 5754e46 era `{period['linhas_excluidas']}`
    # e `{len(...)}`, e agrupar mudaria `1000` para `1.000` num limite entregue. Ate 81b789b eles saiam
    # com `str()` -- string com digito dentro de um `args` gravado --, e agora saem como especificacao
    # `numero(n, 0, milhar=False)`: mesmo texto em portugues, e o agrupamento do ingles entra pela
    # convencao do idioma, em `formato`, sem este sitio mudar.
    especificacoes: list[dict] = []
    period = context["periodo"]
    if period and period["meses_excluidos"]:
        especificacoes.append(_m("negocio.limite.meses_incompletos",
                                 num_registros=mensagens.numero(period["linhas_excluidas"], 0, milhar=False),
                                 num_meses=mensagens.numero(len(period["meses_excluidos"]), 0, milhar=False)))
    if context["perdidos"]:
        especificacoes.append(_m("negocio.limite.perdidos"))
    if any(name.endswith("_principal") for name in roles.values()):
        especificacoes.append(_m("negocio.limite.item_principal"))
    missing = [role for role in ("valor", "data_evento", "cliente") if role not in roles]
    if missing:
        especificacoes.append(_m("negocio.limite.colunas_faltando", msg_colunas=mensagens.juncao(
            [_m(f"negocio.papel.{role}") for role in missing])))
    especificacoes.append(_m("negocio.limite.sugestao"))
    limits = [mensagens.render(spec, formato.IDIOMA_PADRAO) for spec in especificacoes]
    try:
        warnings = role_warnings(con, profile, roles, context)
    except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
        warnings = []
    return {"versao": BUSINESS_VERSION, "avisos_papeis": warnings, "perdidos": context["perdidos"], "moeda": currency, "moedas": CURRENCIES, "papeis": roles, "rotulos_papeis": ROLES, "periodo": period, "conclusoes": found, "limites": limits, "limites_mensagens": especificacoes, "indicadores": [panel["id"] for panel in panels if panel["tipo"] == "indicador"]}, panels
