"""(F): cada frase do resumo, com a forma de 5754e46 ao lado da chamada do produto de hoje.

CONTRA O QUE A EQUIVALENCIA E PROVADA. Contra a FRASE ANTIGA DAQUELE SITIO, e nao contra a chamada
nova. E a mesma correcao de desenho que `tests/test_equivalencia_por_sitio.py` carrega no cabecalho: a
versao anterior daquela prova comparava a forma nova com uma reimplementacao da forma nova, as duas
andavam juntas, e tres sitios mudaram o portugues entregue por baixo dela.

E AQUI A FRASE ANTIGA E O TEXTO MEDIDO, byte a byte. Para cada funcao de conclusao, o teste monta uma
base sintetica que a leva a um RAMO nomeado, chama a funcao DO PRODUTO e compara os cinco campos com o
texto que `negocio.py` em 5754e46 escrevia para a mesma base. Esse texto esta pinado abaixo, verbatim.

POR QUE VERBATIM, e nao reimplementando a f-string. Varias conclusoes citam numero que sai de
estatistica de dentro da propria funcao (a inclinacao de Theil-Sen em `_trend`, o rho de Spearman em
`_correlation`, a mediana de recompra em `_rfm`): reimplementar a f-string exigiria reimplementar a
estatistica, e ai a prova compararia duas reimplementacoes -- o defeito que esta familia de testes
existe para fechar. Com a base por SEMENTE FIXA, o texto e deterministico, e o texto medido no commit
anterior E a forma antiga daquele sitio.

AS BASES SAO SINTETICAS E GERADAS POR SEMENTE, nenhuma vem de arquivo e nenhuma tem dado real -- mesma
regra do golden. Empate de ordenacao e evitado de proposito: uma primeira versao destas bases deixava
`Sul` e `Oeste` com a mesma taxa de atraso, e o DuckDB devolvia ora um ora outro. Caso que muda sozinho
acaba desligado, nao consertado.

ESTE ARQUIVO E O PRIMEIRO COMMIT DA PR e fica VERDE NA `main` DE HOJE: antes da migracao, `antigo` e
`atual` sao o mesmo codigo e a igualdade e trivial. E assim que a ordem fica provada, como no passo 4.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Callable, NamedTuple

import duckdb
import pytest

import recorte_do_resumo as rec
from safe_analytics import negocio

CAMPOS = ("titulo", "o_que", "por_que", "acao", "limite")


# ================================================================================================
# AS BASES SINTETICAS
# ================================================================================================

def _sql(valor, tipo: str) -> str:
    if valor is None:
        return f"CAST(NULL AS {tipo})"
    if tipo == "DATE":
        return f"DATE '{valor.isoformat()}'"
    if tipo == "DOUBLE":
        return f"CAST({valor!r} AS DOUBLE)"
    return "'" + str(valor).replace("'", "''") + "'"


def _con(linhas: list[list], colunas: tuple[tuple[str, str], ...]):
    """A base em UMA instrucao. `executemany` no DuckDB insere linha a linha e leva minutos."""
    con = duckdb.connect()
    corpo = ", ".join("(" + ", ".join(_sql(v, t) for v, (_c, t) in zip(linha, colunas)) + ")"
                      for linha in linhas)
    nomes = ", ".join(f'"{c}"' for c, _t in colunas)
    con.execute(f"CREATE TABLE dados AS SELECT * FROM (VALUES {corpo}) AS t({nomes})")
    return con


def _perfil(colunas: tuple[tuple[str, str], ...]) -> dict:
    return {"linhas": 0, "linhas_duplicadas": None, "total_problemas": 0,
            "detalhe_colunas": [{"nome": c, "classe": "metrica", "tipo": t, "distintos": 50,
                                 "nulos": 0, "taxa_nulos": 0.0, "problemas": [],
                                 "estatisticas": {"min": 0, "max": 10}}
                                for c, t in colunas]}


COLUNAS_VENDA = (("pedido_id", "VARCHAR"), ("valor_venda", "DOUBLE"), ("data_venda", "DATE"))
PAPEIS_VENDA = {"pedido": "pedido_id", "valor": "valor_venda", "data_evento": "data_venda"}


def base_tendencia(inclinacao: float, meses: int = 18, sazonal: bool = False):
    rng = random.Random(7)
    linhas = []
    for m in range(meses):
        ano, mes = 2024 + m // 12, m % 12 + 1
        fator = (1.6 if mes in (11, 12) else 1.0) if sazonal else 1.0
        base = (1000 + inclinacao * m) * fator
        for i in range(30):
            linhas.append([f"P{m}-{i}", float(base + rng.gauss(0, 5)), dt.date(ano, mes, (i % 27) + 1)])
    return _con(linhas, COLUNAS_VENDA)


def base_tendencia_parou():
    rng = random.Random(11)
    linhas = []
    for m in range(18):
        ano, mes = 2024 + m // 12, m % 12 + 1
        base = 500 if m < 3 else 1000
        for i in range(30):
            linhas.append([f"P{m}-{i}", float(base + rng.gauss(0, 4)), dt.date(ano, mes, (i % 27) + 1)])
    return _con(linhas, COLUNAS_VENDA)


COLUNAS_ATRASO = (("pedido_id", "VARCHAR"), ("regiao", "VARCHAR"), ("data_venda", "DATE"),
                  ("data_prometida", "DATE"), ("data_entrega", "DATE"), ("nota", "DOUBLE"))
PAPEIS_ATRASO = {"pedido": "pedido_id", "regiao": "regiao", "data_evento": "data_venda",
                 "data_prometida": "data_prometida", "data_entrega": "data_entrega", "nota": "nota"}
# As quatro regioes recebem taxas de atraso DISTINTAS de proposito: com duas regioes empatadas em
# 0,0%, o `ORDER BY 3 DESC` do DuckDB devolvia ora uma ora outra, e o caso mudava sozinho.
ATRASO_POR_REGIAO = {"Norte": 3, "Sul": 5, "Leste": 9, "Oeste": 0}


def base_atraso(queda_de_nota: float):
    rng = random.Random(13)
    linhas = []
    regioes = tuple(ATRASO_POR_REGIAO)
    for i in range(1200):
        regiao = regioes[i % 4]
        passo = ATRASO_POR_REGIAO[regiao]
        atrasa = bool(passo) and (i // 4) % passo == 0
        compra = dt.date(2024, (i % 12) + 1, (i % 27) + 1)
        prometida = compra + dt.timedelta(days=10)
        entrega = prometida + dt.timedelta(days=5 if atrasa else -2)
        nota = (5.0 - queda_de_nota) if atrasa else 5.0
        linhas.append([f"P{i}", regiao, compra, prometida, entrega, float(nota) + rng.gauss(0, 0.05)])
    return _con(linhas, COLUNAS_ATRASO)


COLUNAS_VENDEDOR = (("vendedor_id", "VARCHAR"), ("valor_venda", "DOUBLE"), ("data_venda", "DATE"))


def base_concentracao():
    rng = random.Random(17)
    linhas = []
    for v in range(40):
        peso = 100.0 if v < 4 else 1.0
        for i in range(20):
            linhas.append([f"V{v:03d}", float(peso * (1 + rng.random() * 0.1)),
                           dt.date(2024, (i % 12) + 1, (i % 27) + 1)])
    return _con(linhas, COLUNAS_VENDEDOR)


COLUNAS_CLIENTE = (("cliente_id", "VARCHAR"), ("pedido_id", "VARCHAR"), ("valor_venda", "DOUBLE"),
                   ("data_venda", "DATE"))


def base_recompra(taxa: float):
    linhas = []
    for c in range(400):
        pedidos = 2 if c < int(400 * taxa) else 1
        for p in range(pedidos):
            linhas.append([f"C{c:04d}", f"P{c:04d}-{p}", 10.0,
                           dt.date(2024, (c % 12) + 1, (c % 27) + 1)])
    return _con(linhas, COLUNAS_CLIENTE)


COLUNAS_FRETE = (("pedido_id", "VARCHAR"), ("valor_venda", "DOUBLE"), ("frete_valor", "DOUBLE"),
                 ("data_venda", "DATE"))


def base_frete():
    rng = random.Random(19)
    linhas = []
    for i in range(800):
        valor = 20.0 + rng.random() * 10 if i % 4 == 0 else 200.0 + rng.random() * 50
        frete = valor * (0.6 if valor < 40 else 0.08)
        linhas.append([f"P{i}", float(valor), float(frete), dt.date(2024, (i % 12) + 1, (i % 27) + 1)])
    return _con(linhas, COLUNAS_FRETE)


COLUNAS_STATUS = (("pedido_id", "VARCHAR"), ("status", "VARCHAR"), ("valor_venda", "DOUBLE"),
                  ("data_venda", "DATE"))


def base_perdas(taxa: float, com_valor: bool):
    linhas = []
    for i in range(1000):
        perdido = i < int(1000 * taxa)
        valor = None if (perdido and not com_valor and i % 2 == 0) else 100.0
        linhas.append([f"P{i}", "cancelado" if perdido else "entregue", valor,
                       dt.date(2024, (i % 12) + 1, (i % 27) + 1)])
    return _con(linhas, COLUNAS_STATUS)


COLUNAS_CATEGORIA = (("pedido_id", "VARCHAR"), ("categoria", "VARCHAR"), ("valor_venda", "DOUBLE"),
                     ("data_venda", "DATE"))


def base_categorias():
    """Nove categorias com CONTAGEM e VALOR distintos: sem empate, a ordem e a mesma sempre."""
    linhas = []
    nomes = [f"Categoria {chr(65 + i)}" for i in range(9)]
    for indice, nome in enumerate(nomes):
        # A categoria `i` tem `30 - 2*i` registros de valor `10 - i`: duas ordens sem empate.
        for j in range(30 - 2 * indice):
            linhas.append([f"P{indice}-{j}", nome, float(10 - indice),
                           dt.date(2024, (j % 12) + 1, (j % 27) + 1)])
    return _con(linhas, COLUNAS_CATEGORIA)


COLUNAS_CORRELACAO = (("pedido_id", "VARCHAR"), ("valor_venda", "DOUBLE"), ("nota", "DOUBLE"),
                      ("dias", "DOUBLE"), ("data_venda", "DATE"), ("data_entrega", "DATE"))


def base_correlacao(forte: bool):
    rng = random.Random(29)
    linhas = []
    for i in range(600):
        prazo = float(i % 40)
        nota = 10.0 - (prazo / 5 if forte else prazo / 40) + rng.gauss(0, 0.2)
        compra = dt.date(2024, (i % 12) + 1, (i % 27) + 1)
        linhas.append([f"P{i}", float(100 + prazo), max(0.0, min(10.0, nota)), prazo, compra,
                       compra + dt.timedelta(days=int(prazo))])
    return _con(linhas, COLUNAS_CORRELACAO)


COLUNAS_PRODUTO = (("produto_id", "VARCHAR"), ("pedido_id", "VARCHAR"), ("valor_venda", "DOUBLE"),
                   ("data_venda", "DATE"))


def base_abc(concentrado: bool):
    rng = random.Random(31)
    linhas = []
    for p in range(60):
        peso = (50.0 if p < 6 else 1.0) if concentrado else (3.0 if p < 30 else 1.0)
        for i in range(12):
            linhas.append([f"PR{p:03d}", f"P{p}-{i}", float(peso * (1 + rng.random() * 0.05)),
                           dt.date(2024, (i % 12) + 1, (i % 27) + 1)])
    return _con(linhas, COLUNAS_PRODUTO)


def base_rfm():
    rng = random.Random(37)
    linhas = []
    fim = dt.date(2024, 12, 20)
    for c in range(300):
        if c < 60:
            compras, quando, valor = 1, fim - dt.timedelta(days=330), 900.0
        elif c < 120:
            compras, quando, valor = 4, fim - dt.timedelta(days=15), 400.0
        else:
            compras, quando, valor = 1, fim - dt.timedelta(days=200), 20.0
        for p in range(compras):
            linhas.append([f"C{c:04d}", f"P{c:04d}-{p}", float(valor * (1 + rng.random() * 0.02)),
                           quando + dt.timedelta(days=p * 20)])
    return _con(linhas, COLUNAS_CLIENTE)


def base_projecao(meses: int):
    rng = random.Random(41)
    linhas = []
    for m in range(meses):
        ano, mes = 2022 + m // 12, m % 12 + 1
        base = 1000 + 20 * m
        for i in range(25):
            linhas.append([f"P{m}-{i}", float(base + rng.gauss(0, 8)), dt.date(ano, mes, (i % 27) + 1)])
    return _con(linhas, COLUNAS_VENDA)


COLUNAS_TEMA = (("pedido_id", "VARCHAR"), ("comentario", "VARCHAR"), ("nota", "DOUBLE"),
                ("valor_venda", "DOUBLE"), ("data_venda", "DATE"))
TEMAS = [{"tema": "atraso", "palavras": ["atraso", "atrasado", "demora"]},
         {"tema": "produto", "palavras": ["produto", "item"]}]


def base_temas():
    rng = random.Random(43)
    linhas = []
    for i in range(600):
        cita = i % 5 == 0
        texto = "o produto chegou com atraso enorme" if cita else "tudo certo e produto otimo"
        nota = (2.0 if cita else 9.0) + rng.gauss(0, 0.2)
        linhas.append([f"P{i}", texto, max(0.0, min(10.0, nota)), 100.0,
                       dt.date(2024, (i % 12) + 1, (i % 27) + 1)])
    return _con(linhas, COLUNAS_TEMA)


# ================================================================================================
# COMO CADA CONCLUSAO E INVOCADA
# ================================================================================================

def _simples(funcao: str, construir: Callable, papeis: dict) -> Callable:
    """Conclusao que so precisa de `(con, roles, context)`."""
    def chamar():
        con = construir()
        return getattr(negocio, funcao)(con, papeis, negocio._context(con, papeis))
    return chamar


def _com_paineis(funcao: str, construir: Callable, papeis: dict, colunas, rotulos=None,
                 temas=None, sazonal: bool = False) -> Callable:
    """Conclusao que precisa dos paineis: `(con, roles, panels, currency, context)`."""
    def chamar():
        con = construir()
        contexto = negocio._context(con, papeis)
        paineis = negocio.build_panels(papeis, contexto, rotulos or {}, "R$", _perfil(colunas), temas)
        if sazonal:
            negocio._seasonal_projection(con, papeis, contexto, paineis)
        return getattr(negocio, funcao)(con, papeis, paineis, "R$", contexto)
    return chamar


def _correlacao(construir: Callable, papeis: dict, rotulos: dict) -> Callable:
    """`_correlation` recebe `(con, roles, panels)` e nao a moeda nem o contexto."""
    def chamar():
        con = construir()
        contexto = negocio._context(con, papeis)
        paineis = negocio.build_panels(papeis, contexto, rotulos, "R$",
                                       _perfil(COLUNAS_CORRELACAO[1:4]), None)
        return negocio._correlation(con, papeis, paineis)
    return chamar


class Frase(NamedTuple):
    """Um ramo de uma conclusao: como chama-lo, e o texto que 5754e46 escrevia para a mesma base."""

    chamar: Callable
    antigo: dict[str, str]
    nota: str


ROTULOS_CORRELACAO = {"valor_venda": "Valor de venda", "nota": "Nota da avaliação", "dias": "Dias (dias)"}

PAPEIS_CORRELACAO = {"pedido": "pedido_id", "valor": "valor_venda", "data_evento": "data_venda",
                     "data_entrega": "data_entrega", "nota": "nota"}
PAPEIS_CORRELACAO_SEM_NOTA = {k: v for k, v in PAPEIS_CORRELACAO.items() if k != "nota"}


# ------------------------------------------------------------------------------------------------
# A GRADE. Chave = (funcao, ramo). O texto antigo e o MEDIDO em 5754e46, byte a byte.
# ------------------------------------------------------------------------------------------------
FRASES: dict[tuple[str, str], Frase] = {
    ("_trend", "estavel"): Frase(
        _simples("_trend", lambda: base_tendencia(0), PAPEIS_VENDA),
        {"titulo": "As vendas estão estáveis",
         "o_que": "De nov/2024 a jun/2025, não há tendência estatística de alta ou queda (inclinação estimada de -0,0% ao mês, sem confirmação).",
         "por_que": "Sem crescimento, a meta do próximo ciclo depende de uma alavanca nova, e não da inércia.",
         "acao": "Separar o efeito de volume e de ticket para decidir entre atrair clientes ou aumentar o valor por compra.",
         "limite": ""},
        "o ramo que as quatro bases do golden alcancam"),
    ("_trend", "alta"): Frase(
        _simples("_trend", lambda: base_tendencia(120), PAPEIS_VENDA),
        {"titulo": "As vendas estão em alta",
         "o_que": "De nov/2024 a jun/2025, a variação típica foi de 4,6% ao mês.",
         "por_que": "A direção recente é o melhor sinal do resultado dos próximos meses.",
         "acao": "Identificar os grupos que mais explicam o movimento antes de ajustar metas.",
         "limite": ""},
        "ramo de alta confirmada; o golden nao o alcanca"),
    ("_trend", "queda"): Frase(
        _simples("_trend", lambda: base_tendencia(-40), PAPEIS_VENDA),
        {"titulo": "As vendas estão em queda",
         "o_que": "De nov/2024 a jun/2025, a variação típica foi de -8,7% ao mês.",
         "por_que": "A direção recente é o melhor sinal do resultado dos próximos meses.",
         "acao": "Abrir a queda por categoria, região e vendedor para localizar a origem.",
         "limite": ""},
        "ramo de queda confirmada, com a acao propria dele"),
    ("_trend", "sazonal"): Frase(
        _simples("_trend", lambda: base_tendencia(0, meses=30, sazonal=True), PAPEIS_VENDA),
        {"titulo": "As vendas estão estáveis",
         "o_que": "De nov/2025 a jun/2026, não há tendência estatística de alta ou queda (inclinação estimada de 0,0% ao mês, sem confirmação, descontada a sazonalidade).",
         "por_que": "Sem crescimento, a meta do próximo ciclo depende de uma alavanca nova, e não da inércia.",
         "acao": "Separar o efeito de volume e de ticket para decidir entre atrair clientes ou aumentar o valor por compra.",
         "limite": ""},
        "o ramo que acrescenta `, descontada a sazonalidade` -- 24 meses ou mais"),
    ("_trend", "parou"): Frase(
        _simples("_trend", base_tendencia_parou, PAPEIS_VENDA),
        {"titulo": "As vendas pararam de crescer",
         "o_que": "De nov/2024 a jun/2025, não há tendência estatística de alta ou queda (inclinação estimada de -0,0% ao mês, sem confirmação). Antes disso, o patamar havia subido 100%.",
         "por_que": "Sem crescimento, a meta do próximo ciclo depende de uma alavanca nova, e não da inércia.",
         "acao": "Separar o efeito de volume e de ticket para decidir entre atrair clientes ou aumentar o valor por compra.",
         "limite": ""},
        "o ramo do patamar que subiu antes e parou"),
    ("_trend", "registros"): Frase(
        _simples("_trend", lambda: base_tendencia(0),
                 {"pedido": "pedido_id", "data_evento": "data_venda"}),
        {"titulo": "Os registros estão estáveis",
         "o_que": "De nov/2024 a jun/2025, não há tendência estatística de alta ou queda (inclinação estimada de -0,0% ao mês, sem confirmação).",
         "por_que": "Sem crescimento, a meta do próximo ciclo depende de uma alavanca nova, e não da inércia.",
         "acao": "Separar o efeito de volume e de ticket para decidir entre atrair clientes ou aumentar o valor por compra.",
         "limite": ""},
        "sem coluna de valor o sujeito vira `Os registros` -- o `select` do catalogo"),

    ("_concentration", "poucos_vendedores"): Frase(
        _simples("_concentration", base_concentracao,
                 {"vendedor": "vendedor_id", "valor": "valor_venda", "data_evento": "data_venda"}),
        {"titulo": "O resultado depende de poucos vendedores",
         "o_que": "Os 4 maiores (10% de 40) respondem por 91,8% das vendas.",
         "por_que": "A perda de um grupo pequeno teria efeito direto no resultado total.",
         "acao": "Criar acompanhamento dos maiores vendedores e um plano para desenvolver a faixa intermediária.",
         "limite": "Quando um pedido tem mais de um vendedor, vale o do item de maior valor."},
        "FORA DO ALCANCE de (P1): as quatro bases do golden nao tem coluna de vendedor"),

    ("_repeat", "muito_baixa"): Frase(
        _simples("_repeat", lambda: base_recompra(0.02),
                 {"cliente": "cliente_id", "pedido": "pedido_id", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Poucos clientes voltam a comprar",
         "o_que": "Só 2,0% dos 400 clientes compraram mais de uma vez no período.",
         "por_que": "Com recompra baixa, crescer exige conquistar clientes novos o tempo todo.",
         "acao": "Confirmar se a compra é naturalmente pouco frequente e testar uma ação de segunda compra.",
         "limite": "Depende de o identificador representar a mesma pessoa ao longo do tempo."},
        "FORA DO ALCANCE de (P1); ramo de impacto 72 (taxa abaixo de 5%)"),
    ("_repeat", "baixa"): Frase(
        _simples("_repeat", lambda: base_recompra(0.12),
                 {"cliente": "cliente_id", "pedido": "pedido_id", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Poucos clientes voltam a comprar",
         "o_que": "Só 12,0% dos 400 clientes compraram mais de uma vez no período.",
         "por_que": "Com recompra baixa, crescer exige conquistar clientes novos o tempo todo.",
         "acao": "Confirmar se a compra é naturalmente pouco frequente e testar uma ação de segunda compra.",
         "limite": "Depende de o identificador representar a mesma pessoa ao longo do tempo."},
        "o outro ramo de impacto, com o mesmo texto"),

    ("_freight", "compras_pequenas"): Frase(
        _simples("_freight", base_frete,
                 {"pedido": "pedido_id", "valor": "valor_venda", "frete": "frete_valor",
                  "data_evento": "data_venda"}),
        {"titulo": "O frete pesa mais nas compras pequenas",
         "o_que": "O frete equivale a 9,8% das vendas, mas chega a 60,0% no quarto de menor valor (até 157,49).",
         "por_que": "Um custo alto em compras pequenas pode afastar o cliente antes de fechar o pedido.",
         "acao": "Avaliar frete mínimo, compra combinada ou incentivo para aumentar o valor por pedido.",
         "limite": "A base não indica quem define o frete nem as compras que deixaram de acontecer."},
        "FORA DO ALCANCE de (P1): as quatro bases nao tem coluna de frete"),

    ("_losses", "peso_pequeno"): Frase(
        _simples("_losses", lambda: base_perdas(0.02, True),
                 {"pedido": "pedido_id", "status": "status", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Cancelamentos têm peso pequeno",
         "o_que": "2,0% dos registros foram perdidos e 2,0% do valor.",
         "por_que": "Medir a perda evita priorizar um problema pequeno ou ignorar um grande.",
         "acao": "Manter o indicador em acompanhamento.",
         "limite": ""},
        "FORA DO ALCANCE de (P1); o ramo de taxa abaixo de 3%, com titulo e acao proprios"),
    ("_losses", "relevante"): Frase(
        _simples("_losses", lambda: base_perdas(0.20, True),
                 {"pedido": "pedido_id", "status": "status", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Cancelamentos consomem parte relevante das vendas",
         "o_que": "20,0% dos registros foram perdidos e 20,0% do valor.",
         "por_que": "Medir a perda evita priorizar um problema pequeno ou ignorar um grande.",
         "acao": "Abrir os motivos de cancelamento e atacar os mais frequentes.",
         "limite": ""},
        "o ramo de taxa acima de 3%, com o outro titulo e a outra acao"),
    ("_losses", "sem_valor"): Frase(
        _simples("_losses", lambda: base_perdas(0.20, False),
                 {"pedido": "pedido_id", "status": "status", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Cancelamentos consomem parte relevante das vendas",
         "o_que": "20,0% dos registros foram perdidos.",
         "por_que": "Medir a perda evita priorizar um problema pequeno ou ignorar um grande.",
         "acao": "Abrir os motivos de cancelamento e atacar os mais frequentes.",
         "limite": "50% dos registros perdidos não têm valor informado, então a perda em valor não foi estimada."},
        "o ramo sem o detalhe de valor, E com a ressalva -- dois `select` numa frase so"),

    ("_categories", "com_valor"): Frase(
        _simples("_categories", base_categorias,
                 {"pedido": "pedido_id", "categoria": "categoria", "valor": "valor_venda",
                  "data_evento": "data_venda"}),
        {"titulo": "Onde está o volume de vendas",
         "o_que": "As 5 maiores de 9 categorias somam 81,0% das vendas. As líderes são Categoria A, Categoria B, Categoria C.",
         "por_que": "Mostra onde uma melhoria de operação ou de oferta alcança mais vendas.",
         "acao": "Priorizar as ações de estoque, preço e prazo nessas categorias.",
         "limite": "Em pedidos com vários itens, vale a categoria do item de maior valor."},
        "FORA DO ALCANCE de (P1): a base `negocio` tem so duas categorias, e a conclusao exige cinco"),
    ("_categories", "sem_valor"): Frase(
        _simples("_categories", base_categorias,
                 {"pedido": "pedido_id", "categoria": "categoria", "data_evento": "data_venda"}),
        {"titulo": "Onde está o volume de registros",
         "o_que": "As 5 maiores de 9 categorias somam 65,7% dos registros. As líderes são Categoria A, Categoria B, Categoria C.",
         "por_que": "Mostra onde uma melhoria de operação ou de oferta alcança mais vendas.",
         "acao": "Priorizar as ações de estoque, preço e prazo nessas categorias.",
         "limite": "Em pedidos com vários itens, vale a categoria do item de maior valor."},
        "sem valor a medida vira `registros`: o mesmo `select` aparece no titulo E no meio da frase"),

    ("_abc", "concentrado"): Frase(
        _com_paineis("_abc", lambda: base_abc(True),
                     {"produto": "produto_id", "pedido": "pedido_id", "valor": "valor_venda",
                      "data_evento": "data_venda"}, (("valor_venda", "DOUBLE"),)),
        {"titulo": "Poucos produtos concentram o faturamento",
         "o_que": "10,0% dos produtos (6 de 60) fazem 84,8% do faturamento. A classe C reúne 28,3% dos produtos e só 4,8% do faturamento.",
         "por_que": "Mostra onde falta de estoque, atraso ou preço errado custam mais caro.",
         "acao": "Garantir estoque e prazo dos produtos da classe A e revisar a utilidade dos itens da classe C.",
         "limite": "Considera o faturamento do período, sem margem de lucro nem custo de estoque."},
        "FORA DO ALCANCE de (P1); o ramo concentrado, com a palavra da entidade em tres lugares"),
    ("_abc", "espalhado"): Frase(
        _com_paineis("_abc", lambda: base_abc(False),
                     {"produto": "produto_id", "pedido": "pedido_id", "valor": "valor_venda",
                      "data_evento": "data_venda"}, (("valor_venda", "DOUBLE"),)),
        {"titulo": "O faturamento está espalhado entre muitos produtos",
         "o_que": "60,0% dos produtos (36 de 60) fazem 80,0% do faturamento. A classe C reúne 10,0% dos produtos e só 5,0% do faturamento.",
         "por_que": "Mostra onde falta de estoque, atraso ou preço errado custam mais caro.",
         "acao": "Garantir estoque e prazo dos produtos da classe A e revisar a utilidade dos itens da classe C.",
         "limite": "Considera o faturamento do período, sem margem de lucro nem custo de estoque."},
        "o outro ramo do titulo, com a mesma palavra de entidade"),

    ("_rfm", "alto_valor_sem_retorno"): Frase(
        _com_paineis("_rfm", base_rfm,
                     {"cliente": "cliente_id", "pedido": "pedido_id", "valor": "valor_venda",
                      "data_evento": "data_venda"}, (("valor_venda", "DOUBLE"),)),
        {"titulo": "Clientes de alto valor não voltaram",
         "o_que": "16 clientes (6,7%) gastaram muito, compraram uma vez e não voltam há cerca de 225 dias. Eles somam 0,4% do faturamento. Só 25,0% dos clientes compraram duas vezes ou mais. Quem volta costuma voltar em 20 dias (mediana entre duas compras seguidas), e 100,0% das recompras acontecem em até 225 dias: a ausência desse grupo está bem acima do ritmo normal de recompra.",
         "por_que": "Trazer de volta quem já gastou muito costuma custar menos do que conquistar um cliente novo.",
         "acao": "Testar uma ação de reativação com esse grupo e medir o retorno contra um grupo sem contato.",
         "limite": "Depende de o identificador do cliente representar a mesma pessoa ao longo do tempo."},
        "FORA DO ALCANCE de (P1); a frase mais longa do resumo, com `select` aninhado"),

    ("_projection", "linear"): Frase(
        _com_paineis("_projection", lambda: base_projecao(24), PAPEIS_VENDA,
                     (("valor_venda", "DOUBLE"),), sazonal=True),
        {"titulo": "Projeção para os próximos meses",
         "o_que": "Se o padrão dos últimos meses continuar, o faturamento de jan/2024 a mar/2024 deve ficar perto de R$ 37,5 mil por mês, numa faixa provável de R$ 36,9 mil a R$ 38,1 mil.",
         "por_que": "Dá uma referência objetiva para metas, compras e caixa dos próximos meses.",
         "acao": "Comparar a projeção com a meta do período e revisar o plano se a faixa ficar abaixo dela.",
         "limite": "Tendência linear dos últimos meses. Com menos de 30 meses, ou sem ganho claro da regra sazonal, a sazonalidade não entra; promoções e mudanças de mercado também não."},
        "o ramo que o golden alcanca; a notacao larga (`mil`) entra pelo catalogo"),
    ("_projection", "longo"): Frase(
        _com_paineis("_projection", lambda: base_projecao(40), PAPEIS_VENDA,
                     (("valor_venda", "DOUBLE"),), sazonal=True),
        {"titulo": "Projeção para os próximos meses",
         "o_que": "Se o padrão dos últimos meses continuar, o faturamento de mai/2025 a jul/2025 deve ficar perto de R$ 45,5 mil por mês, numa faixa provável de R$ 44,9 mil a R$ 46,1 mil.",
         "por_que": "Dá uma referência objetiva para metas, compras e caixa dos próximos meses.",
         "acao": "Comparar a projeção com a meta do período e revisar o plano se a faixa ficar abaixo dela.",
         "limite": "Tendência linear dos últimos meses. Com menos de 30 meses, ou sem ganho claro da regra sazonal, a sazonalidade não entra; promoções e mudanças de mercado também não."},
        "com 40 meses a regra sazonal e TESTADA e nao vence: o limite continua o linear"),

    ("_themes", "com_nota"): Frase(
        _com_paineis("_themes", base_temas,
                     {"pedido": "pedido_id", "comentario": "comentario", "nota": "nota",
                      "valor": "valor_venda", "data_evento": "data_venda"},
                     (("valor_venda", "DOUBLE"), ("nota", "DOUBLE")), temas=TEMAS),
        {"titulo": "Quem cita “atraso” dá notas mais baixas",
         "o_que": "“atraso” aparece em 20,0% dos comentários (120). Esses comentários têm nota média 2,02, contra 7,61 no conjunto dos comentários. A diferença para quem não cita o tema passa no teste de Welch (valor-p menor que 0,001).",
         "por_que": "Mostra, nas palavras do cliente, o assunto que mais pesa na avaliação.",
         "acao": "Ler uma amostra desses comentários e atacar a causa mais citada.",
         "limite": "A busca tolera pequenos erros de digitação. Confira as palavras encontradas antes de concluir."},
        "FORA DO ALCANCE de (P1): as quatro bases nao tem coluna de comentario"),
    ("_themes", "sem_nota"): Frase(
        _com_paineis("_themes", base_temas,
                     {"pedido": "pedido_id", "comentario": "comentario", "valor": "valor_venda",
                      "data_evento": "data_venda"},
                     (("valor_venda", "DOUBLE"),), temas=TEMAS),
        {"titulo": "“produto” é o tema mais citado",
         "o_que": "“produto” aparece em 100,0% dos comentários (600).",
         "por_que": "Mostra o assunto que mais aparece nas palavras do cliente.",
         "acao": "Ler uma amostra desses comentários para entender o contexto.",
         "limite": "A busca tolera pequenos erros de digitação. Confira as palavras encontradas antes de concluir."},
        "sem nota, o tema mais citado vence pela contagem e o texto e outro"),

    ("_correlation", "com_nota_forte"): Frase(
        _correlacao(lambda: base_correlacao(True), PAPEIS_CORRELACAO, ROTULOS_CORRELACAO),
        {"titulo": "Dias é o que mais acompanha a nota",
         "o_que": "Entre as medidas, a que mais acompanha a nota é dias: correlação forte de -1,00, em 600 registros. As duas andam em sentidos opostos. Em seguida vêm prazo de entrega (-1,00) e valor de venda (-1,00).",
         "por_que": "Mostra onde vale investigar primeiro. Uma correlação moderada ou forte merece um teste de causa antes de virar decisão.",
         "acao": "Usar Perguntar aos dados, em Peso de cada fator, para separar o efeito de cada medida descontando as demais.",
         "limite": "Spearman mede se as medidas sobem e descem juntas, mesmo sem uma reta. Correlação não prova causa."},
        "o ramo com nota, SEM margem (rho de 1,00 nao tem intervalo) e COM `Em seguida vem`"),
    ("_correlation", "com_nota_com_margem"): Frase(
        _correlacao(lambda: base_correlacao(False), PAPEIS_CORRELACAO, ROTULOS_CORRELACAO),
        {"titulo": "Dias é o que mais acompanha a nota",
         "o_que": "Entre as medidas, a que mais acompanha a nota é dias: correlação forte de -0,83, em 600 registros. As duas andam em sentidos opostos. Com 95% de confiança, a correlação fica entre -0,86 e -0,80, ainda na mesma faixa de força. Em seguida vêm prazo de entrega (-0,83) e valor de venda (-0,83).",
         "por_que": "Mostra onde vale investigar primeiro. Uma correlação moderada ou forte merece um teste de causa antes de virar decisão.",
         "acao": "Usar Perguntar aos dados, em Peso de cada fator, para separar o efeito de cada medida descontando as demais.",
         "limite": "Spearman mede se as medidas sobem e descem juntas, mesmo sem uma reta. Correlação não prova causa."},
        "o ramo COM a margem de confianca e com `ainda na mesma faixa de forca`"),
    ("_correlation", "sem_nota"): Frase(
        _correlacao(lambda: base_correlacao(True), PAPEIS_CORRELACAO_SEM_NOTA, ROTULOS_CORRELACAO),
        {"titulo": "As medidas que mais andam juntas",
         "o_que": "A relação mais forte é Prazo de entrega (dias) × Dias (dias): correlação forte de 1,00, em 600 registros. As duas andam no mesmo sentido.",
         "por_que": "Mostra onde vale investigar primeiro. Uma correlação moderada ou forte merece um teste de causa antes de virar decisão.",
         "acao": "Usar Perguntar aos dados, em Peso de cada fator, para separar o efeito de cada medida descontando as demais.",
         "limite": "Spearman mede se as medidas sobem e descem juntas, mesmo sem uma reta. Correlação não prova causa."},
        "sem nota o titulo e outro e a frase e a do par de medidas; o ramo que o golden alcanca"),

    ("_delay", "notas_muito_menores"): Frase(
        _simples("_delay", lambda: base_atraso(1.5), PAPEIS_ATRASO),
        {},  # `_delay` devolve LISTA: o texto de cada achado esta em `ANTIGO_DO_DELAY`
        "FORA DO ALCANCE de (P1): as quatro bases nao tem data de entrega nem data prometida"),
    ("_delay", "notas_menores"): Frase(
        _simples("_delay", lambda: base_atraso(0.4), PAPEIS_ATRASO),
        {},
        "o outro ramo do titulo (`notas menores`), com a mesma lista de dois achados"),
}

# `_delay` e a unica conclusao que devolve uma LISTA de achados (`atraso_nota` e `regiao_atraso`), e
# por isso o texto antigo dela fica numa tabela propria: a chave e (ramo, id do achado).
ANTIGO_DO_DELAY: dict[tuple[str, str], dict[str, str]] = {
    ("notas_muito_menores", "atraso_nota"): {
        "titulo": "Pedidos atrasados têm notas muito menores",
        "o_que": "16,2% das entregas atrasam. A nota média é 5,00 no prazo e 3,50 com atraso.",
        "por_que": "Se os pedidos atrasados tivessem a nota dos pedidos no prazo, a nota geral iria de 4,76 para 5,00. Este é um cenário de referência, não uma previsão.",
        "acao": "Monitorar pedidos perto do prazo e atuar nas rotas com mais atraso.",
        "limite": "Associação observada. Outros fatores podem influenciar a nota."},
    ("notas_muito_menores", "regiao_atraso"): {
        "titulo": "O atraso se concentra em poucas regiões",
        "o_que": "As maiores taxas de atraso estão em Norte (33,3%), Sul (20,0%), Leste (11,3%), contra 16,2% no total.",
        "por_que": "Concentrar a ação nessas rotas custa menos do que mudar toda a operação.",
        "acao": "Revisar transportadora e prazo prometido nessas regiões, começando por um piloto.",
        "limite": "Considera grupos com ao menos 0,5% das entregas."},
    ("notas_menores", "atraso_nota"): {
        "titulo": "Pedidos atrasados têm notas menores",
        "o_que": "16,2% das entregas atrasam. A nota média é 5,00 no prazo e 4,60 com atraso.",
        "por_que": "Se os pedidos atrasados tivessem a nota dos pedidos no prazo, a nota geral iria de 4,93 para 5,00. Este é um cenário de referência, não uma previsão.",
        "acao": "Monitorar pedidos perto do prazo e atuar nas rotas com mais atraso.",
        "limite": "Associação observada. Outros fatores podem influenciar a nota."},
    ("notas_menores", "regiao_atraso"): {
        "titulo": "O atraso se concentra em poucas regiões",
        "o_que": "As maiores taxas de atraso estão em Norte (33,3%), Sul (20,0%), Leste (11,3%), contra 16,2% no total.",
        "por_que": "Concentrar a ação nessas rotas custa menos do que mudar toda a operação.",
        "acao": "Revisar transportadora e prazo prometido nessas regiões, começando por um piloto.",
        "limite": "Considera grupos com ao menos 0,5% das entregas."},
}


# ================================================================================================
# OS CASOS
# ================================================================================================

def test_a_grade_cobre_todas_as_doze_conclusoes_derivadas():
    """PARTICAO: toda funcao de conclusao DERIVADA tem ao menos um ramo na grade.

    Motivo esperado, se falhar: entrou uma conclusao nova e ninguem escreveu a frase antiga dela. Sem
    isto, a grade seria mais uma lista a mao -- e a conclusao nova ficaria so com (P2), que afirma
    que o literal esta no catalogo e nao que a frase montada e a mesma.
    """
    derivadas = set(rec.funcoes_de_conclusao())
    com_caso = {chave[0] for chave in FRASES}
    faltando = sorted(derivadas - com_caso)
    assert not faltando, f"conclusao(oes) sem nenhum ramo na grade: {faltando}"
    sobrando = sorted(com_caso - derivadas)
    assert not sobrando, f"ramo(s) na grade para conclusao que nao existe mais: {sobrando}"
    assert len(derivadas) == 12, f"{len(derivadas)} conclusoes derivadas; o relatorio cita 12"
    assert len(FRASES) >= 24, f"so {len(FRASES)} ramos na grade; a cobertura encolheu"


@pytest.mark.parametrize("chave", sorted(k for k in FRASES if k[0] != "_delay"),
                         ids=lambda c: f"{c[0]}:{c[1]}")
def test_a_frase_e_a_mesma_de_5754e46(chave):
    """O ACEITE (f): os cinco campos da conclusao, byte a byte, contra o texto de 5754e46.

    Motivo esperado, se falhar: a migracao para o catalogo mudou o portugues. A mensagem diz o campo,
    o texto esperado e o que saiu -- compare os dois e veja se a mudanca foi intencional. Se foi, ela
    e `diverge_de_proposito` e tem de estar na secao "Mudancas em portugues" do corpo da PR.
    """
    item = FRASES[chave].chamar()
    assert item is not None, f"{chave}: a base sintetica deixou de levar a conclusao a este ramo"
    diferentes = {campo: (FRASES[chave].antigo[campo], item.get(campo, ""))
                  for campo in CAMPOS if item.get(campo, "") != FRASES[chave].antigo[campo]}
    assert not diferentes, (
        f"{chave[0]}:{chave[1]} -- o portugues mudou em {len(diferentes)} campo(s):\n"
        + "".join(f"  {campo}:\n    5754e46: {antigo!r}\n    hoje   : {agora!r}\n"
                  for campo, (antigo, agora) in sorted(diferentes.items()))
    )


@pytest.mark.parametrize("ramo", ["notas_muito_menores", "notas_menores"])
def test_as_frases_do_atraso_sao_as_mesmas_de_5754e46(ramo):
    """`_delay` devolve DOIS achados, e os dois sao comparados -- inclusive a ordem.

    Motivo esperado, se falhar: um dos dois achados mudou de texto, ou a ordem deles mudou. A ordem
    importa: ela e a ordem em que `build_business` os acrescenta, e o resumo imprime nessa ordem.
    """
    achados = FRASES[("_delay", ramo)].chamar()
    assert [item["id"] for item in achados] == ["atraso_nota", "regiao_atraso"], (
        f"os achados de `_delay` mudaram de conjunto ou de ordem: {[i['id'] for i in achados]}"
    )
    diferentes = []
    for item in achados:
        antigo = ANTIGO_DO_DELAY[(ramo, item["id"])]
        for campo in CAMPOS:
            if item.get(campo, "") != antigo[campo]:
                diferentes.append(f"  {item['id']}.{campo}:\n    5754e46: {antigo[campo]!r}\n"
                                  f"    hoje   : {item.get(campo, '')!r}")
    assert not diferentes, f"_delay:{ramo} -- o portugues mudou:\n" + "\n".join(diferentes)


@pytest.mark.parametrize("chave", sorted(k for k in FRASES if k[0] != "_delay"),
                         ids=lambda c: f"{c[0]}:{c[1]}")
def test_cada_ramo_grava_o_par_chave_args_ao_lado_do_texto(chave):
    """O irmao `mensagens` existe em TODO ramo, e ele renderiza exatamente o texto gravado.

    Motivo esperado, se falhar: um ramo voltou a montar texto por f-string, ou o par (chave, args)
    nao reproduz o texto. O segundo e o pior dos dois: o cofre teria um texto e a leitura produziria
    outro, e a analise mudaria de portugues ao ser reaberta.
    """
    from safe_analytics import mensagens

    item = FRASES[chave].chamar()
    assert item.get("mensagens"), f"{chave}: a conclusao nao gravou o irmao `mensagens`"
    for campo in CAMPOS:
        spec = item["mensagens"].get(campo)
        if not item.get(campo):
            assert spec is None, f"{chave}: campo {campo} vazio com especificacao"
            continue
        assert spec is not None, f"{chave}: campo {campo} com texto e sem especificacao"
        assert mensagens.render(spec, mensagens.IDIOMA_PADRAO) == item[campo], (
            f"{chave}: o par (chave, args) do campo {campo} nao reproduz o texto gravado"
        )


@pytest.mark.parametrize("chave", sorted(k for k in FRASES if k[0] != "_delay"),
                         ids=lambda c: f"{c[0]}:{c[1]}")
def test_os_args_gravados_nao_carregam_portugues(chave):
    """(P4) DO ACEITE, por REGRA derivada do NOME do argumento -- nunca por lista de valor.

    Os prefixos sao a regra, e ela e total:

      `n_`    numero CRU, usado so como seletor de plural -- nunca impresso;
      `num_`  ESPECIFICACAO numerica (`mensagens.numero`/`percentual`): valor mais casas, sem
              convencao de idioma nenhuma dentro. String com digito REPROVA;
      `cod_`  codigo: minuscula, sem acento e sem espaco;
      `data_` data ISO (`AAAA-MM` ou `AAAA-MM-DD`);
      `dado_` texto que vem do DADO do cliente ou da humanizacao de um nome de coluna;
      `msg_`  outra especificacao de mensagem (nunca texto cru).

    Motivo esperado, se falhar: alguem pos prosa em portugues num `args`. Seria texto GRAVADO no
    cofre fora do catalogo, e ele chegaria ao resumo em portugues com o resto traduzido -- o defeito
    exato que o par (chave, args) existe para fechar.
    """
    from safe_analytics import mensagens

    item = FRASES[chave].chamar()
    maus = []
    for campo, spec in sorted((item.get("mensagens") or {}).items()):
        for nome, valor in mensagens.folhas_da_especificacao(spec):
            motivo = _args_fora_da_regra(nome, valor)
            if motivo:
                maus.append(f"  {campo}.{nome} = {valor!r}: {motivo}")
    assert not maus, f"{chave} -- argumento(s) fora da regra:\n" + "\n".join(maus)


def _args_fora_da_regra(nome: str, valor) -> str:
    """O motivo pelo qual um argumento viola a regra, ou string vazia quando ele a obedece."""
    import re
    import unicodedata

    if nome.startswith("n_"):
        return "" if isinstance(valor, (int, float)) and not isinstance(valor, bool) \
            else "prefixo `n_` e para numero CRU de seletor de plural"
    if nome.startswith("num_"):
        # A REGRA INVERTEU NO PASSO 7, e a inversao e o conserto. Ate `81b789b` ela ACEITAVA string
        # ("numero JA FORMATADO por `formato`") e so recusava prosa -- entao ela estava certa sobre a
        # FONTE do numero e cega sobre o IDIOMA dele: `"2.214,4"` e portugues gravado no cofre, e
        # nenhum idioma de saida o alcanca. Agora a unica forma aceita e a especificacao, e string
        # com digito reprova.
        from safe_analytics import mensagens as _mensagens

        if isinstance(valor, str):
            return ("prefixo `num_` nao aceita mais string: numero formatado grava a convencao do "
                    "idioma de quem gravou dentro do cofre, e nenhum idioma de saida o alcanca. Use "
                    "`mensagens.numero`/`mensagens.percentual`.")
        if not _mensagens.e_numero(valor):
            return "prefixo `num_` e para ESPECIFICACAO numerica (`numero` ou `percentual` mais `casas`)"
        if "casas" not in valor or not isinstance(valor["casas"], int) or isinstance(valor["casas"], bool):
            return "especificacao numerica sem `casas` inteiro"
        forma = next(f for f in _mensagens.FORMAS_DE_NUMERO if f in valor)
        bruto = valor[forma]
        if isinstance(bruto, bool) or not isinstance(bruto, (int, float)):
            return "o valor da especificacao numerica tem de ser numero"
        # E nada alem dos campos da forma: campo novo no dicionario gravado seria convencao entrando
        # por uma porta que ninguem declarou.
        extras = set(valor) - {forma, "casas", "milhar", "minimo"}
        if extras:
            return f"campo(s) nao declarado(s) na especificacao numerica: {sorted(extras)}"
        return ""
    if nome.startswith("cod_"):
        if not isinstance(valor, str):
            return "prefixo `cod_` e para codigo em texto"
        if any(ord(c) > 127 for c in unicodedata.normalize("NFD", valor)):
            return "codigo com acento nao e codigo"
        return "" if re.fullmatch(r"[a-z0-9_]+", valor) else "codigo so tem minuscula, digito e `_`"
    if nome.startswith("data_"):
        return "" if isinstance(valor, str) and re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", valor) \
            else "prefixo `data_` e para data ISO"
    if nome.startswith("dado_"):
        return "" if isinstance(valor, str) else "prefixo `dado_` e para texto"
    if nome.startswith("col_"):
        # O PREFIXO QUE A PR D DO PASSO 7 ACRESCENTOU. O valor e o NOME CRU da coluna, nunca o rotulo
        # humanizado: o rotulo depende do idioma e de `rotulos_personalizados`, e grava-lo congelaria o
        # portugues de quem gravou dentro do `args` -- o mesmo defeito que o numero formatado tinha ate
        # `0def2ee`. Quem o resolve e `mensagens.render`, com o dicionario de rotulos ja no idioma.
        #
        # ESTA METADE DA REGRA E A FORMA. A outra metade -- a coluna EXISTIR no perfil da analise -- e
        # cobrada por `tests/test_texto_de_painel_por_idioma.py`, que e onde ha perfil. Atribuir a uma
        # das duas a suficiencia da outra seria confundir instrumento, que ja foi achado de auditoria.
        if not isinstance(valor, str):
            return "prefixo `col_` e para o nome de uma coluna, em texto"
        if any(ord(c) > 127 for c in unicodedata.normalize("NFD", valor)):
            return "nome de coluna deste produto nao tem acento (`cleaning.snake_case` o remove)"
        return ("" if re.fullmatch(r"[a-z0-9_]+", valor)
                else "nome de coluna so tem minuscula, digito e `_`")
    if nome.startswith("msg_"):
        return "prefixo `msg_` so recebe outra especificacao, e esta chegou como folha"
    return (f"prefixo desconhecido: `{nome}` nao comeca com `n_`, `num_`, `cod_`, `data_`, `dado_`, "
            "`col_` nem `msg_`. Prefixo novo e porta de tras: ele deixaria prosa em portugues entrar "
            "num `args` gravado sem nenhuma regra olhando.")


def test_a_regra_dos_args_reprova_prosa_em_portugues():
    """A PROPRIEDADE DO INSTRUMENTO: prosa num `args` tem de violar a regra.

    Sem este caso, (P4) poderia estar verde por a regra aceitar tudo -- e regra que aceita tudo nao e
    regra. As cenas sao sinteticas.
    """
    from safe_analytics import mensagens

    assert _args_fora_da_regra("texto", "As vendas subiram"), "prefixo desconhecido tem de reprovar"
    assert _args_fora_da_regra("cod_estado", "Em Alta"), "codigo com maiuscula e espaco tem de reprovar"
    assert _args_fora_da_regra("cod_estado", "situação"), "codigo com acento tem de reprovar"
    assert _args_fora_da_regra("num_taxa", "muito alta"), "numero com prosa tem de reprovar"
    assert _args_fora_da_regra("num_taxa", 12), "numero cru em `num_` tem de reprovar"
    assert _args_fora_da_regra("n_itens", "2"), "texto em `n_` tem de reprovar"
    assert _args_fora_da_regra("data_inicio", "janeiro"), "data por extenso tem de reprovar"
    # O PREFIXO DA PR D, nos dois sentidos: nome cru de coluna passa; rotulo humanizado reprova, que e
    # exatamente o erro que ele existe para pegar.
    assert not _args_fora_da_regra("col_valor", "valor_venda"), "nome cru de coluna tem de passar"
    assert _args_fora_da_regra("col_valor", "Valor de venda"), "rotulo humanizado tem de reprovar"
    assert _args_fora_da_regra("col_valor", "preço"), "nome com acento tem de reprovar"
    assert _args_fora_da_regra("col_valor", 12), "numero em `col_` tem de reprovar"
    # A INVERSAO DO PASSO 7, nos dois sentidos. O que a regra ANTIGA aceitava -- numero ja formatado
    # em portugues -- passa a reprovar, e o motivo tem de citar a convencao, nao o formato:
    for formatado in ("19,7%", "-0,0", "1.234,56", "2.214,4", "12"):
        motivo = _args_fora_da_regra("num_taxa", formatado)
        assert motivo, f"string formatada {formatado!r} tinha de reprovar"
        assert "idioma" in motivo, f"o motivo nao diz por que: {motivo!r}"
    # E especificacao malformada tambem reprova, cada forma pelo seu motivo.
    assert _args_fora_da_regra("num_taxa", {"numero": 1.0}), "especificacao sem `casas` tem de reprovar"
    assert _args_fora_da_regra("num_taxa", {"numero": 1.0, "casas": "2"}), "`casas` em texto tem de reprovar"
    assert _args_fora_da_regra("num_taxa", {"numero": "1,0", "casas": 2}), "valor em texto tem de reprovar"
    assert _args_fora_da_regra("num_taxa", {"casas": 2}), "especificacao sem forma tem de reprovar"
    assert _args_fora_da_regra("num_taxa", {"numero": 1.0, "percentual": 1.0, "casas": 2}), (
        "especificacao com DUAS formas tem de reprovar: ela nao diz qual funcao escreve o valor"
    )
    assert _args_fora_da_regra("num_taxa", {"numero": 1.0, "casas": 2, "idioma": "pt-BR"}), (
        "campo nao declarado na especificacao tem de reprovar -- seria convencao entrando por fora"
    )
    # E a regra ACEITA o que tem de aceitar, senao ela gritaria no legitimo e seria desligada.
    assert not _args_fora_da_regra("num_taxa", mensagens.percentual(19.7, 1))
    assert not _args_fora_da_regra("num_variacao", mensagens.numero(-0.0, 1))
    assert not _args_fora_da_regra("num_total", mensagens.numero(1400, 0, milhar=False))
    assert not _args_fora_da_regra("num_valor", mensagens.numero(1.5, 2, minimo=1))
    assert not _args_fora_da_regra("cod_estado", "parou")
    assert not _args_fora_da_regra("n_total", 4)
    assert not _args_fora_da_regra("dado_tema", "atraso")
    assert not _args_fora_da_regra("data_inicio", "2026-12")


def test_toda_frase_da_grade_tem_nota_e_as_bases_sao_sinteticas():
    """Cada ramo diz o que ele exercita, e nenhuma base vem de arquivo.

    Nota curta e ramo que ninguem sabe por que esta ali; base de arquivo seria dado fora do controle
    do teste, e a regra do projeto e dado sintetico gerado pelos proprios testes.
    """
    for chave, frase in sorted(FRASES.items()):
        assert len(frase.nota) > 30, f"{chave}: nota curta demais"
    fonte = (rec.RAIZ / "tests" / "test_frases_do_resumo.py").read_text(encoding="utf-8")
    # Nenhuma base LE DADO de lugar nenhum: nem arquivo do cliente, nem CSV, nem banco. `read_text`
    # nao entra nesta lista de proposito -- ler o FONTE para derivar as doze conclusoes nao e ler
    # dado, e a primeira versao desta guarda reprovava justamente a derivacao que ela depende.
    das_bases = fonte.split("# OS CASOS")[0]
    for forma in ("open(", "read_bytes", "read_csv", "read_parquet", "read_json"):
        assert forma not in das_bases, (
            f"alguma base deste arquivo usa `{forma}`; todas tem de ser geradas por semente fixa"
        )
    assert "random.Random(" in fonte, "as bases perderam a semente fixa"
    assert fonte.count("random.Random(") >= 8, "as bases perderam variedade de semente"
