"""As CENAS SINTETICAS da grade do dossie: estruturas e bases geradas pelos proprios testes.

NENHUM DADO REAL, nenhuma leitura de arquivo do cliente, nenhuma base vinda de disco: tudo nasce aqui,
por semente fixa, como no golden e nas grades do resumo e do nivel.

POR QUE AS CENAS MORAM NUM MODULO PROPRIO: elas sao chamadas pelos DOIS lados da grade -- o pacote de
hoje e o pacote da ancora (`tests/ancora_do_dossie.py`) -- e uma cena construida dentro do caso de
teste de um dos lados seria cena de um lado so. O que a grade mede e a FRASE sobre a MESMA entrada, e
"a mesma" precisa de um lugar so que a produza.
"""

from __future__ import annotations

import random

import duckdb

# ------------------------------------------------------------------------------------------------
# AS CENAS DE ESTRUTURA: dicionarios no formato que o dossie monta, sem banco nenhum.
# ------------------------------------------------------------------------------------------------


def perfil(linhas: int = 1200, colunas: tuple = ()) -> dict:
    """Um perfil de base, no formato que `profiler` produz."""
    detalhe = [dict(nome=nome, classe=classe, tipo=tipo, distintos=50, nulos=nulos,
                    taxa_nulos=taxa, problemas=list(problemas),
                    estatisticas=dict(estatisticas or {}))
               for nome, classe, tipo, nulos, taxa, problemas, estatisticas in colunas]
    return {"linhas": linhas, "colunas": len(detalhe), "linhas_duplicadas": 3,
            "detalhe_colunas": detalhe, "total_problemas": 0}


COLUNAS_PADRAO = (
    ("canal", "dimensao", "VARCHAR", 0, 0.0, (), None),
    ("receita", "metrica", "DOUBLE", 12, 0.01, (), {"p25": 10.0, "p75": 90.0}),
    ("pedido_id", "identificador", "BIGINT", 0, 0.0, (), None),
)


def aptidao(nota: float = 82.0, codigo: str = "adequada", faixa: str = "Adequada") -> dict:
    return {"nota": nota, "faixa": faixa, "codigo": codigo, "dimensoes": []}


def periodo(meses: int = 24) -> dict:
    return {"coluna": "data_venda", "inicio": "2024-01-01", "fim": "2025-12-31", "meses": meses}


def reproducao(reproduzidos: int = 2, divergentes: int = 0, com_erro: int = 0,
               fonte_alterada: int = 0, inalterada: bool = True, paineis: tuple = ()) -> dict:
    total = reproduzidos + divergentes + com_erro + fonte_alterada
    return {"fonte_inalterada": inalterada, "paineis": list(paineis),
            "contagem_codigo": {"reproduzido": reproduzidos, "divergente": divergentes,
                                "fonte_alterada": fonte_alterada, "com_erro": com_erro},
            "total": total or len(paineis)}


def painel_divergente(titulo: str = "Painel sintetico", causa: str = "instavel",
                      causas: dict | None = None) -> dict:
    """Um painel com diagnostico, no formato que `_diagnose` grava.

    `causas` e o `DIVERGENCE_CAUSES` DO LADO que monta a cena: o painel carrega o diagnostico como o
    produto o grava, com os campos de texto (e, no lado de hoje, o irmao `mensagens`). Receber o mapa
    por argumento e o que permite a MESMA cena rodar nos dois lados sem o teste escolher um deles.
    """
    diagnostico = {"codigo": causa, **(causas or {}).get(causa, {}),
                   "linhas_guardadas": 12, "linhas_agora": 9, "linhas_diferentes": 4}
    return {"id": "p_sintetico", "titulo": titulo, "sql": "SELECT 1", "linhas": 9,
            "sha256": "0" * 64, "status": "Divergente", "codigo": "divergente",
            "diagnostico": diagnostico}


def achados(relevantes: int = 2, total: int = 3) -> list[dict]:
    """Achados ja avaliados, so com os campos que os criterios e o checklist leem."""
    saida = [{"escolhido": True, "codigo": "alta", "titulo": f"Achado {indice}"}
             for indice in range(relevantes)]
    saida += [{"escolhido": True, "codigo": "nao_sustentada", "titulo": f"Achado {indice}"}
              for indice in range(relevantes, total)]
    return saida


def dossie(*, com_orfaos: bool = True, com_periodo: bool = True, com_benford: bool = True,
           com_vazios: bool = True, com_manuais: bool = True, com_amostra: bool = True,
           duplicadas_exatas: int | None = 4, trilha_integra: bool = True,
           nota: float = 82.0, divergentes: int = 0, paineis: tuple = (),
           protegidas: tuple = ("nome_cliente",)) -> dict:
    """Um dossie sintetico no formato que `build_dossier` monta, pronto para `build_checklist`.

    OS BOTOES ESCOLHEM O RAMO, como na base da grade do nivel: `com_orfaos`, `com_periodo` e
    `com_benford` ligam os TRES itens condicionais do checklist, e e por eles que a grade alcanca os
    vinte e dois sitios -- inclusive os dois que nenhuma base do golden exercita.
    """
    return {
        "conciliacao": {"linhas_origem": 1200, "linhas_final": 1190, "linhas_diferenca": 0,
                        "duplicatas_removidas": 10, "linhas_retiradas": 10,
                        "divergentes": 0, "colunas": [{"coluna": "receita"}, {"coluna": "custo"}]},
        "integridade": {
            "chaves": [{"coluna": "pedido_id", "repetidos": 0, "vazios": 0}],
            "duplicadas_exatas": duplicadas_exatas,
            "duplicadas_negocio": {"linhas": 2, "taxa": 0.002, "ignorando": ["pedido_id"]},
            "periodo": ({"coluna": "data_venda", "meses_esperados": 24, "meses_ausentes": ["2024-03"],
                         "meses_com_queda": [], "datas_futuras": 0, "datas_soltas": 2,
                         "meses_soltos": ["1999-01", "1999-02"]} if com_periodo else None),
            "benford": ([{"coluna": "receita", "aplicavel": True, "leitura": "Não conformidade",
                          "n": 1200, "mad": 0.02, "p": 0.001}] if com_benford else []),
            "vazios": ([{"coluna": "desconto", "leitura": "Vazios concentrados", "taxa_vazios": 0.14,
                         "agrupado_por": "canal", "p": 0.01, "v_cramer": 0.2}] if com_vazios else []),
            "orfaos": ([{"ligacao": "vendas -> cadastro", "sem_correspondencia": 7, "taxa": 0.08,
                         "chaves_repetidas": 0}] if com_orfaos else []),
            "negativos": [],
        },
        "reprodutibilidade": reproducao(divergentes=divergentes, paineis=paineis),
        "parecer": {"achados_relevantes": 2, "achados_total": 3},
        "resultados": achados(),
        "linhagem": [{"fonte": "principal", "tipo": "Arquivos",
                      "arquivos": [{"arquivo": "base.csv", "bytes": 10, "modificado_em": "2026-12-31T00:00:00",
                                    "sha256": "a" * 64}]}],
        "robustez": [{"titulo": "Achado 0", "estavel": False, "detalhe": "detalhe"}],
        "sensibilidade": [{"coluna": "receita", "leitura": "Sensível", "extremos": 3, "media": 1.0,
                           "media_sem_extremos": 1.1, "variacao": 0.1}],
        "alteracoes_manuais": ([{"id": "p1", "titulo": "Painel manual", "origem": "Criado pelo analista",
                                 "sql": "SELECT 1"}] if com_manuais else []),
        "aptidao": aptidao(nota),
        "tratamento": {"protecao": [{"coluna": nome, "acao": "mascarar"} for nome in protegidas],
                       "higienizacao": {"valores_ajustados": 17}, "colunas": [], "cruzamento": []},
        "pessoais_sem_mascara": ["email"],
        "escopo": {"periodo": periodo() if com_periodo else None},
        "trilha": {"integra": trilha_integra, "eventos_totais": 42},
        "amostra": ({"disponivel": True, "metodo": "Amostra por valor e aleatória.",
                     "coluna_chave": "pedido_id", "coluna_valor": "receita", "itens": []}
                    if com_amostra else {"disponivel": False, "motivo": "Sem coluna de valor."}),
    }


# ------------------------------------------------------------------------------------------------
# AS CENAS DE BANCO: uma tabela `dados` em memoria, por semente fixa, para os nove sitios de `_result`.
#
# Em UMA instrucao, e nao por `executemany`: no DuckDB a insercao linha a linha leva minutos, licao ja
# paga pela grade do nivel.
# ------------------------------------------------------------------------------------------------

class FonteSintetica:
    """O minimo que `evaluate_findings` pede de uma `Source`: uma conexao e um `sha256`."""

    def __init__(self, con) -> None:
        self.con = con
        self.sha256 = "0" * 64


def _tabela(colunas: tuple[tuple[str, str], ...], linhas: list[list]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    nomes = ", ".join(f'"{nome}"' for nome, _tipo in colunas)

    def sql(valor, tipo: str) -> str:
        if valor is None:
            return "NULL"
        if tipo == "VARCHAR":
            return "'" + str(valor).replace("'", "''") + "'"
        if tipo == "DATE":
            return f"DATE '{valor}'"
        return repr(float(valor)) if tipo == "DOUBLE" else str(int(valor))

    corpo = ", ".join("(" + ", ".join(sql(valor, tipo) for valor, (_n, tipo) in zip(linha, colunas)) + ")"
                      for linha in linhas)
    con.execute(f"CREATE TABLE dados AS SELECT * FROM (VALUES {corpo}) AS t({nomes})")
    return con


# `cadastro_receita` existe para UM motivo medido: `_from_secondary` reconhece como vinda de fonte
# secundaria toda coluna cujo nome comeca pelo apelido da fonte mais `_`. Com ela na base e
# `secundarias=("cadastro",)` na chamada, `_groups` e `_correlation` entram no ramo de MEDIDA
# REPETIDA -- a ressalva que diz que as observacoes nao sao independentes. Sem uma coluna com esse
# nome, o ponto simplesmente nao avalia e o ramo fica sem cena.
#
# `nao_linear` existe para outro: uma relacao monotonica mas CURVA, em que Pearson e Spearman
# divergem por mais de 0,15 -- a terceira ressalva de `_correlation`.
COLUNAS_DA_BASE = (("canal", "VARCHAR"), ("receita", "DOUBLE"), ("custo", "DOUBLE"),
                   ("cadastro_receita", "DOUBLE"), ("nao_linear", "DOUBLE"),
                   ("data_venda", "DATE"))


def base_de_achados(*, meses: int = 30, por_mes: int = 40, grupo_pequeno: bool = True,
                    semente: int = 17):
    """Uma base com grupo, medida correlacionada e serie mensal longa.

    `grupo_pequeno` acrescenta um terceiro canal com POUCAS linhas (abaixo de `MIN_GROUP`), e e ele
    que faz `_groups` usar menos observacoes que o total -- o unico jeito de alcancar, sem base de
    200 mil linhas, a ressalva de amostra deterministica de `_result`.
    """
    rng = random.Random(semente)
    linhas: list[list] = []
    for indice in range(meses * por_mes):
        mes = indice % meses
        ano, mes_do_ano = 2023 + mes // 12, mes % 12 + 1
        canal = "Web" if indice % 2 else "Loja"
        centro = 300.0 if canal == "Web" else 120.0
        receita = rng.gauss(centro + mes * 2.0, 18.0)
        linhas.append([canal, receita, receita * 0.6 + rng.gauss(0, 3),
                       centro + rng.gauss(0, 1.0), receita ** 3 / 1e6,
                       f"{ano:04d}-{mes_do_ano:02d}-{rng.randint(1, 28):02d}"])
    if grupo_pequeno:
        for indice in range(7):
            linhas.append(["Quiosque", rng.gauss(500.0, 20.0), rng.gauss(300.0, 10.0),
                           rng.gauss(500.0, 1.0), rng.gauss(100.0, 1.0),
                           f"2025-01-{indice + 1:02d}"])
    # Um extremo bem fora das cercas de Tukey, para o sitio de extremos ter o que achar.
    linhas.append(["Web", 99999.0, 50000.0, 300.0, 1e6, "2025-06-15"])
    return FonteSintetica(_tabela(COLUNAS_DA_BASE, linhas))


def base_curta(*, meses: int = 14, por_mes: int = 30, semente: int = 29):
    """A base CURTA: menos de 24 meses, e por isso sem sazonalidade confirmada.

    O QUE ELA ALCANCA, e nenhum destes ramos sai da base longa: `trend_reading` e `expected_months`
    so confirmam sazonalidade com 24 meses OU MAIS, entao aqui a tendencia sai pelo Mann-Kendall com
    correcao de Yue-Wang (e nao pelo sazonal de Hirsch), a ressalva de "menos de 24 meses" aparece, e
    o mes atipico e comparado so com a vizinhanca -- sem o efeito do mes do ano.

    A ONDA LENTA (`seno`) existe para a AUTOCORRELACAO dos residuos passar de 0,4: com tendencia
    limpa, os residuos de Theil-Sen ficam sem memoria e a ressalva de autocorrelacao nao sai. E o
    MERGULHO de um mes existe para o desvio ser NEGATIVO, que e o ramo `abaixo` da leitura.
    """
    import math

    rng = random.Random(semente)
    linhas: list[list] = []
    mergulho = meses // 2
    for indice in range(meses * por_mes):
        mes = indice % meses
        ano, mes_do_ano = 2024 + mes // 12, mes % 12 + 1
        canal = "Web" if indice % 2 else "Loja"
        nivel = 200.0 + mes * 3.0 + 40.0 * math.sin(mes / 2.2)
        if mes == mergulho:
            nivel *= 0.35
        receita = rng.gauss(nivel, 6.0)
        linhas.append([canal, receita, receita * 0.6 + rng.gauss(0, 2),
                       200.0 + rng.gauss(0, 1.0), receita ** 3 / 1e6,
                       f"{ano:04d}-{mes_do_ano:02d}-{rng.randint(1, 28):02d}"])
    return FonteSintetica(_tabela(COLUNAS_DA_BASE, linhas))


def perfil_dos_achados() -> dict:
    """O perfil que acompanha `base_de_achados`, com as estatisticas que `_extremes` le."""
    return perfil(1207, (
        ("canal", "dimensao", "VARCHAR", 0, 0.0, (), None),
        ("receita", "metrica", "DOUBLE", 0, 0.0, (), {"p25": 120.0, "p75": 320.0, "min": 0.0, "max": 99999.0}),
        ("custo", "metrica", "DOUBLE", 0, 0.0, (), {"p25": 70.0, "p75": 200.0, "min": 0.0, "max": 50000.0}),
        ("cadastro_receita", "metrica", "DOUBLE", 0, 0.0, (), {"p25": 120.0, "p75": 320.0, "min": 0.0, "max": 500.0}),
        ("nao_linear", "metrica", "DOUBLE", 0, 0.0, (), {"p25": 1.0, "p75": 40.0, "min": 0.0, "max": 1e6}),
        ("data_venda", "temporal", "DATE", 0, 0.0, (), None),
    ))


def ponto(tipo: str, colunas: list[str], identificador: str = "", **extras) -> dict:
    """Um ponto de foco no formato que `insights` produz e que `evaluate_findings` consome."""
    return {"id": identificador or f"f_{tipo}", "tipo": tipo, "tipo_nome": tipo.capitalize(),
            "titulo": f"Ponto de {tipo}", "por_que": "Motivo sintetico.", "colunas": colunas, **extras}


def csv_de_vendas(linhas: int = 400, semente: int = 61) -> str:
    """Um CSV de venda em TEXTO, por semente fixa. A base da cena do SELO.

    Em texto e nao em arquivo: quem escreve o arquivo e o teste, na pasta temporaria dele, porque a
    cena do selo precisa de um cofre no disco -- e o modulo de cenas nao toca disco (ha caso que o
    afirma, varrendo este fonte por forma de leitura).
    """
    rng = random.Random(semente)
    saida = ["pedido_id;cliente_id;canal;valor_venda;data_venda"]
    for indice in range(1, linhas + 1):
        mes = indice % 18
        ano, mes_do_ano = 2024 + mes // 12, mes % 12 + 1
        saida.append(f"{10000 + indice};C-{rng.randint(1, 80):04d};"
                     f"{'Web' if indice % 2 else 'Loja'};{rng.gauss(200.0, 25.0):.2f};"
                     f"{ano:04d}-{mes_do_ano:02d}-{rng.randint(1, 28):02d}")
    return "\n".join(saida)


def csv_com_duplicatas(linhas: int = 1400, repetidas: int = 40, semente: int = 83) -> str:
    """Um CSV de venda com LINHAS EXATAMENTE DUPLICADAS e vinte e quatro meses de historia.

    A cena do motivo `checklist_em_atencao`: ela precisa de um dossie em que NENHUM criterio fique em
    atencao (mil registros ou mais, dois anos de periodo, aptidao suficiente, achado sustentado,
    painel reproduzido) e em que AO MENOS UM item do checklist fique em atencao. As duplicatas exatas
    fazem o item de duplicatas ficar em atencao sem derrubar nenhum criterio.
    """
    rng = random.Random(semente)
    saida = ["pedido_id;cliente_id;canal;valor_venda;data_venda"]
    corpo = []
    for indice in range(1, linhas + 1):
        mes = indice % 24
        ano, mes_do_ano = 2024 + mes // 12, mes % 12 + 1
        canal = "Web" if indice % 2 else "Loja"
        centro = 300.0 if canal == "Web" else 120.0
        corpo.append(f"{10000 + indice};C-{rng.randint(1, 120):04d};{canal};"
                     f"{rng.gauss(centro, 20.0):.2f};"
                     f"{ano:04d}-{mes_do_ano:02d}-{rng.randint(1, 28):02d}")
    # As repetidas sao copias BYTE A BYTE das primeiras, que e o que `duplicadas_exatas` conta.
    corpo += corpo[:repetidas]
    return "\n".join(saida + corpo)
