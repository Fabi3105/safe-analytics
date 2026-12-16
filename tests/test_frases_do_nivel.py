"""(F-nivel): cada frase da ANALISE POR NIVEL, com a forma de `0def2ee` ao lado da chamada de hoje.

ESTE ARQUIVO E O PRIMEIRO COMMIT DA PR A2 e fica VERDE NA `main` DE HOJE: antes da migracao, o lado
"antigo" e o lado "atual" descrevem o mesmo codigo e a igualdade e trivial. E assim que a ordem fica
provada, como no passo 4 e como em `tests/test_frases_do_resumo.py`.

CONTRA O QUE A EQUIVALENCIA E PROVADA -- e esta e a correcao C2 ditada para esta PR. Na A1, uma
testemunha desta familia passou A VAZIO: o lado "antigo" era SINTETIZADO chamando o mesmo render que o
teste exercitava, entao a prova comparava dois caminhos de leitura do MESMO head, ficava verde e nao
provava nada. Aqui o lado antigo e LITERAL CONGELADO neste arquivo, medido em `0def2ee` (o head da
`main` quando esta PR nasceu) e escrito aqui byte a byte. Nenhuma linha dele e produzida por chamada
ao produto em tempo de execucao.

E O LITERAL VALE TAMBEM PARA `81b789b`, medido e nao suposto: `git diff 81b789b..0def2ee --
src/safe_analytics/nivel.py` e VAZIO (as duas PRs que entraram no meio, #15 e #18, nao tocam
`nivel.py`), entao o texto congelado aqui e o mesmo que o plano do passo 7 mediu naquele commit.

QUAL PROPRIEDADE CADA TESTEMUNHA PRENDE, porque sao DUAS e elas nao se substituem:

  - ESTA GRADE prende a FRASE DE CADA RAMO, inclusive os ramos que nenhum entregavel do golden
    alcanca (sem UF, UF com um lugar so, relacao que some dentro da UF, robustez que enfraquece, sem
    intervalo). Ela chama a funcao do produto e compara com o literal congelado: prende a ORIGEM da
    frase, ramo a ramo.
  - O GOLDEN DA BASE `nivel` (`tests/golden/nivel-*.txt`, gravado neste mesmo commit, ANTES de
    `nivel.py` passar a construir especificacao) prende o ARTEFATO INTEIRO da base, byte a byte, mas
    so dos ramos que ela alcanca. Ele prende uma ERA.

  Nenhuma das duas e redundante com a outra, e contagem de cobertura nao autoriza apagar nenhuma: a
  grade cobre ramo que o artefato nao mostra, e o artefato cobre a composicao que a grade nao monta
  (rotulo substituido por `relabel`, quebra de linha do PDF, rodape, ordem dos paragrafos).

AS BASES SAO SINTETICAS E GERADAS POR SEMENTE, nenhuma vem de arquivo e nenhuma tem dado real --
mesma regra do golden e da grade do resumo. Empate de ordenacao e evitado de proposito.

AS DUAS CARACTERIZACOES QUE ESTE COMMIT AFIRMA E O COMMIT SEGUINTE INVERTE, cada uma com o nome do que
afirma:

  - `IDIOMA_EM_LEVEL_LABELS = False`: `level_labels` NAO tem o parametro `idioma` hoje. Quem lhe da
    `idioma` e esta PR (A2), e so ela -- `friendly_name`, `labels_for`, `_base` e `_english` estao
    FORA desta caracterizacao de proposito: quem os caracteriza e a PR B, que corre em paralelo
    (correcao do Mestre, 16/12). Caracterizacao de assinatura nao se remede como pino de contagem: ela
    se atribui a UMA PR so, senao a outra nasceria vermelha na `main` por configuracao e nao por
    defeito.
  - `MECANISMO_DO_TEXTO = "constante de modulo"`: hoje a frase de limite da analise por nivel mora
    numa CONSTANTE DE MODULO de `nivel.py`. Depois da migracao ela mora numa CHAVE DE CATALOGO. O
    canario abaixo descobre onde ela mora LENDO O SITIO e pelo VALOR, nunca pelo nome -- veja
    `_onde_mora_o_limite`.
"""

from __future__ import annotations

import ast
import inspect
import random
from pathlib import Path

import duckdb
import pytest

from safe_analytics import correlacao, mensagens, nivel

RAIZ = Path(__file__).resolve().parents[1]
FONTE_DO_NIVEL = RAIZ / "src" / "safe_analytics" / "nivel.py"

# O commit em que TODO literal congelado deste arquivo foi medido.
COMMIT_DA_MEDIDA = "0def2ee"

CAMPOS = ("titulo", "o_que", "por_que", "acao", "limite")


# ================================================================================================
# A BASE SINTETICA: uma tabela no formato que `open_level` produz, sem passar pelo cruzamento.
#
# POR QUE SEM O CRUZAMENTO: `level_reading` recebe `(con, profile, nivel)` e le a view `dados`. Montar
# quatro CSVs e cruza-los para cada CENA custaria minutos por cena e mediria o
# CRUZAMENTO, que tem prova propria em `tests/test_nivel.py` e golden proprio na base `nivel`. O que
# esta grade mede e a FRASE.
# ================================================================================================

COLUNAS = (("municipio", "VARCHAR"), ("municipio_uf", "VARCHAR"),
           ("escola_nota_media", "DOUBLE"), ("saude_gasto_media", "DOUBLE"),
           ("escola_registros", "BIGINT"), ("saude_registros", "BIGINT"))

NIVEL = {"nome": "municipio", "fontes": [{"apelido": "escola"}, {"apelido": "saude"}]}


def _sql(valor, tipo: str) -> str:
    if valor is None:
        return "NULL"
    if tipo == "VARCHAR":
        return "'" + str(valor).replace("'", "''") + "'"
    return repr(float(valor)) if tipo == "DOUBLE" else str(int(valor))


def _con(linhas: list[list], colunas: tuple):
    """A base em UMA instrucao. `executemany` no DuckDB insere linha a linha e leva minutos."""
    con = duckdb.connect()
    nomes = ", ".join(f'"{nome}"' for nome, _tipo in colunas)
    corpo = ", ".join("(" + ", ".join(_sql(valor, tipo) for valor, (_nome, tipo) in zip(linha, colunas)) + ")"
                      for linha in linhas)
    con.execute(f"CREATE TABLE dados AS SELECT * FROM (VALUES {corpo}) AS t({nomes})")
    return con


def _perfil(colunas: tuple) -> dict:
    return {"linhas": 0, "linhas_duplicadas": None, "total_problemas": 0,
            "detalhe_colunas": [{"nome": nome,
                                 "classe": "metrica" if tipo in ("DOUBLE", "BIGINT") else "texto",
                                 "tipo": tipo, "distintos": 50, "nulos": 0, "taxa_nulos": 0.0,
                                 "problemas": [], "estatisticas": {"min": 0, "max": 100}}
                                for nome, tipo in colunas]}


def base(*, lugares: int = 90, ufs: int = 3, sinal: int = 1, entre: float = 1.0, dentro: float = 1.0,
         ruido: float = 10.0, perfeito: bool = False, registros: bool = True,
         so_pequenos: bool = False, semente: int = 5):
    """Uma base no nivel do campo comum, por SEMENTE FIXA. Os botoes escolhem o RAMO.

    `entre` e `dentro` separam o sinal ENTRE estados do sinal DENTRO de cada estado, que e exatamente
    a pergunta de `within_reading`; `so_pequenos` poe o sinal so nos lugares com POUCO registro, que e
    a pergunta do ramo de robustez; `perfeito` faz a relacao ser monotonica perfeita, e ai
    `estatistica.spearman_ci` devolve `None` (|rho| >= 1) e a frase sai sem o intervalo.
    """
    rng = random.Random(semente)
    linhas = []
    for n in range(lugares):
        uf = f"U{n % ufs}" if ufs else None
        patamar = (n % ufs) * 100.0 if ufs else 0.0
        miolo = rng.gauss(0, 30)
        if perfeito:
            nota, gasto = 400.0 + n, 100.0 + sinal * n
        elif so_pequenos and n % 2 == 0:
            nota, gasto = 400 + rng.gauss(0, 30), 100 + rng.gauss(0, 30)
        else:
            nota = 400 + entre * patamar + dentro * miolo + rng.gauss(0, ruido)
            gasto = 100 + sinal * (entre * patamar + dentro * miolo) + rng.gauss(0, ruido)
        linhas.append([f"35{n:04d}0", uf, nota, gasto, 32 if n % 2 == 0 else 4, 31 if n % 3 != 2 else 5])
    colunas = COLUNAS if ufs else tuple(c for c in COLUNAS if c[0] != "municipio_uf")
    if not registros:
        colunas = tuple(c for c in colunas if not c[0].endswith("_registros"))
    manter = {nome for nome, _tipo in colunas}
    linhas = [[valor for valor, (nome, _tipo) in zip(linha, COLUNAS) if nome in manter] for linha in linhas]
    return _con(linhas, colunas), _perfil(colunas)


# AS CENAS, com o botao que leva a cada uma e o que cada uma existe para prender. QUANTAS SAO nao esta
# escrito aqui: `test_a_grade_cobre_os_ramos_de_level_reading_e_cada_um_diz_o_que_prende` deriva o
# numero de `len(CENAS)` e o afirma contra `CONCLUSOES_CONGELADAS`.
#
# E AS DUAS UNIDADES NAO SAO A MESMA, e isso e conserto da rodada 1 da auditoria: a primeira versao
# deste comentario dizia "os nove ramos" sobre uma tabela de DEZ entradas. Medido pelo auditor: dez
# TEXTOS distintos de `o_que` (uma cena por conclusao congelada, todas executando) e nove ASSINATURAS
# DE LINHA percorrida -- dois ramos escolhem o SENTIDO por valor e nao por linha. Entao nao bastava
# trocar nove por dez: o numero so vale com a unidade ao lado, e por isso ele e DERIVADO e nao escrito.
CENAS = {
    "positivo_forte": ({}, "o ramo que a base `nivel` do golden alcanca: sentido positivo, intervalo, "
                           "relacao que continua dentro da UF e robustez que se mantem"),
    "negativo_forte": ({"sinal": -1}, "o outro ramo do sentido: as duas medidas andam em sentidos opostos"),
    "sem_uf": ({"ufs": 0}, "sem coluna de UF a frase sai SEM a sentenca de dentro do estado"),
    "uf_com_um_lugar": ({"ufs": 90}, "UF existe mas nenhuma tem os 5 lugares do minimo: `within` e "
                                     "`None` e sai a frase de lugares insuficientes"),
    "dentro_da_uf_some": ({"entre": 6.0, "dentro": 0.05, "ruido": 30.0},
                          "o sinal e todo ENTRE estados: dentro da UF a relacao praticamente some"),
    "dentro_da_uf_enfraquece": ({"entre": 2.0, "dentro": 0.6, "ruido": 25.0},
                                "parte do sinal e entre estados: dentro da UF a relacao enfraquece"),
    "sem_intervalo": ({"perfeito": True}, "|rho| >= 1 e `spearman_ci` devolve `None`: a frase sai sem "
                                          "o intervalo de 95%"),
    "sem_robustez": ({"registros": False}, "sem coluna `_registros` nao ha o que filtrar por tamanho: "
                                           "a frase sai sem a sentenca de robustez"),
    "robustez_enfraquece": ({"so_pequenos": True}, "o sinal esta so nos lugares pequenos: so com os "
                                                   "lugares grandes a relacao enfraquece"),
    "forca_moderada": ({"ruido": 100.0}, "ruido alto derruba a correlacao para a faixa em que "
                                         "`correlacao.strength` devolve `moderada` em vez de `forte`"),
}


def _conclusao(nome: str) -> dict:
    con, perfil = base(**CENAS[nome][0])
    _focos, conclusoes = nivel.level_reading(con, perfil, NIVEL)
    assert len(conclusoes) == 1, (
        f"{nome}: a base sintetica deixou de levar `level_reading` a UMA conclusao "
        f"({len(conclusoes)} agora); o ramo que esta cena existe para prender nao foi exercitado"
    )
    return conclusoes[0]


CENAS_DE_ROTULO = {
    "proprio_campo": (["municipio"], {"nome": "municipio"}, {}),
    "uf": (["municipio_uf"], {"nome": "municipio"}, {}),
    "nome_do_lugar": (["municipio_nome"], {"nome": "municipio"}, {}),
    "outro_campo_da_chave": (["municipio_regiao_norte"], {"nome": "municipio"}, {}),
    "registros_da_fonte": (["escola_registros"],
                           {"nome": "municipio", "fontes": [{"apelido": "escola"}]}, {}),
    "categoria_aberta": (["eleicao_qt_votos_pct_ana"],
                         {"nome": "municipio", "fontes": [{"apelido": "eleicao"}]}, {}),
    "medida_com_rotulo": (["escola_nota_media"],
                          {"nome": "municipio", "fontes": [{"apelido": "escola"}]},
                          {"escola_nota_media": "Média de nota (escola)"}),
    "medida_sem_rotulo": (["escola_nota_media"],
                          {"nome": "municipio", "fontes": [{"apelido": "escola"}]}, {}),
    "por_mil_de_habitantes": (["escola_registros_por_mil"],
                              {"nome": "municipio", "denominador": {"coluna": "populacao"},
                               "fontes": [{"apelido": "escola"}]}, {}),
    "por_mil_sem_denominador": (["escola_registros_por_mil"],
                                {"nome": "municipio", "fontes": [{"apelido": "escola"}]}, {}),
}


# ------------------------------------------------------------------------------------------------
# A GRADE. O texto abaixo e o MEDIDO em `0def2ee`, byte a byte.
# ------------------------------------------------------------------------------------------------
CONCLUSOES_CONGELADAS = {
    'positivo_forte': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,98). Intervalo de 95%: de 0,97 a 0,99. Dentro da mesma UF a relação continua (0,89): não é só diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,97: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 98, 'painel': 'v_correlacao',
    },
    'negativo_forte': {
        'titulo': 'escola_nota_media e saude_gasto_media andam em sentidos opostos',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (-0,99). Intervalo de 95%: de -0,99 a -0,98. Dentro da mesma UF a relação continua (-0,89): não é só diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é -0,97: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 99, 'painel': 'v_correlacao',
    },
    'sem_uf': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,9). Intervalo de 95%: de 0,84 a 0,94. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,9: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 90, 'painel': 'v_correlacao',
    },
    'uf_com_um_lugar': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (1,0). Não há lugares suficientes por UF para comparar dentro do mesmo estado. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 1,0: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 100, 'painel': 'v_correlacao',
    },
    'dentro_da_uf_some': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,89). Intervalo de 95%: de 0,83 a 0,93. Dentro da mesma UF a relação praticamente some (0,02): ela vem sobretudo da diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,76: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 89, 'painel': 'v_correlacao',
    },
    'dentro_da_uf_enfraquece': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,93). Intervalo de 95%: de 0,89 a 0,96. Dentro da mesma UF a relação enfraquece (0,34): parte dela é diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,83: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 93, 'painel': 'v_correlacao',
    },
    'sem_intervalo': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (1,0). Dentro da mesma UF a relação continua (1,0): não é só diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 1,0: a relação se mantém.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 100, 'painel': 'v_correlacao',
    },
    'sem_robustez': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,98). Intervalo de 95%: de 0,97 a 0,99. Dentro da mesma UF a relação continua (0,89): não é só diferença entre estados.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 98, 'painel': 'v_correlacao',
    },
    'robustez_enfraquece': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é forte (0,73). Intervalo de 95%: de 0,6 a 0,82. Dentro da mesma UF a relação continua (0,71): não é só diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,09: a relação enfraquece: parte dela vem de lugares pequenos, de médias instáveis.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 73, 'painel': 'v_correlacao',
    },
    'forca_moderada': {
        'titulo': 'escola_nota_media e saude_gasto_media sobem juntas',
        'o_que': 'Nos 90 lugares que as duas fontes cobrem, a correlação de Spearman é moderada (0,38). Intervalo de 95%: de 0,18 a 0,55. Dentro da mesma UF a relação praticamente some (0,1): ela vem sobretudo da diferença entre estados. Só com os 30 lugares com 30 registros ou mais em cada fonte, a correlação é 0,19: a relação enfraquece: parte dela vem de lugares pequenos, de médias instáveis.',
        'por_que': 'As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por municipio. Mostra onde vale investigar primeiro.',
        'acao': 'Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.',
        'limite': 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.',
        'impacto': 38, 'painel': 'v_correlacao',
    },
}

WITHIN_CONGELADO = {
    (0.8, None): 'Não há lugares suficientes por UF para comparar dentro do mesmo estado.',
    (0.8, 0.05): 'Dentro da mesma UF a relação praticamente some (0,05): ela vem sobretudo da diferença entre estados.',
    (0.8, 0.3): 'Dentro da mesma UF a relação enfraquece (0,3): parte dela é diferença entre estados.',
    (0.8, 0.75): 'Dentro da mesma UF a relação continua (0,75): não é só diferença entre estados.',
    (-0.8, 0.2): 'Dentro da mesma UF a relação praticamente some (0,2): ela vem sobretudo da diferença entre estados.',
    (0.8, -0.2): 'Dentro da mesma UF a relação praticamente some (-0,2): ela vem sobretudo da diferença entre estados.',
}

AVISO_CONGELADO = {
    'com_nome': 'Totais por municipio crescem com o tamanho do lugar: cidades grandes têm mais empregos, mais votos e mais casos ao mesmo tempo. Para comparar lugares, use as médias, os percentuais ou as colunas divididas pelo denominador escolhido.',
    'sem_nome': 'Totais por lugar crescem com o tamanho do lugar: cidades grandes têm mais empregos, mais votos e mais casos ao mesmo tempo. Para comparar lugares, use as médias, os percentuais ou as colunas divididas pelo denominador escolhido.',
    'nome_vazio': 'Totais por lugar crescem com o tamanho do lugar: cidades grandes têm mais empregos, mais votos e mais casos ao mesmo tempo. Para comparar lugares, use as médias, os percentuais ou as colunas divididas pelo denominador escolhido.',
}

POR_MIL_CONGELADO = {
    'populacao': 'por mil habitantes',
    'habitantes': 'por mil habitantes',
    'residentes': 'por mil habitantes',
    'QT_VOTOS': 'por mil votos',
    'qt_eleitores': 'por mil eleitores',
    'eleitorado': 'por mil eleitores',
    'leitos_ativos': 'por mil de leitos ativos',
}

ROTULOS_CONGELADOS = {
    'proprio_campo': {'municipio': 'Municipio'},
    'uf': {'municipio_uf': 'UF'},
    'nome_do_lugar': {'municipio_nome': 'Nome do municipio'},
    'outro_campo_da_chave': {'municipio_regiao_norte': 'Municipio: regiao norte'},
    'registros_da_fonte': {'escola_registros': 'Registros (escola)'},
    'categoria_aberta': {'eleicao_qt_votos_pct_ana': '% de qt votos: ana (eleicao)'},
    'medida_com_rotulo': {'escola_nota_media': 'Média de nota (escola)'},
    'medida_sem_rotulo': {'escola_nota_media': 'nota media (escola)'},
    'por_mil_de_habitantes': {'escola_registros_por_mil': 'Registros por mil habitantes (escola)'},
    'por_mil_sem_denominador': {'escola_registros_por_mil': 'Registros por mil de denominador (escola)'},
}

COMMA_CONGELADO = (
    (0.31, '0,31'),
    (1.0, '1,0'),
    (0.0, '0,0'),
    (-0.0, '-0,0'),
    (-0.66, '-0,66'),
    (0.995, '0,99'),
    (2.0, '2,0'),
    # ACIMA DO LIMIAR DO AGRUPAMENTO, de proposito: abaixo de 999,95 o agrupamento nem aparece, e uma
    # grade so com coeficiente pequeno nao distinguiria `milhar=False` de `milhar=True`. O coeficiente
    # de Spearman nao passa de 1 em uso real, mas a FORMA e a mesma de qualquer numero, e e ela que
    # esta prova prende -- a sensibilidade ao agrupamento tinha caso proprio em
    # `tests/test_equivalencia_por_sitio.py` enquanto `_comma` chamava `formato` direto.
    (1000.0, '1000,0'),
    (1234.567, '1234,57'),
    (-1234.5, '-1234,5'),
)


# ================================================================================================
# OS CASOS DA GRADE
# ================================================================================================

def test_a_grade_cobre_os_ramos_de_level_reading_e_cada_um_diz_o_que_prende():
    """PARTICAO: toda cena tem frase congelada, e toda frase congelada tem cena.

    Motivo esperado, se falhar: alguem acrescentou cena sem congelar a frase dela (ou o contrario). A
    grade so vale enquanto os dois conjuntos sao o mesmo -- cena sem frase nao mede nada, e frase sem
    cena e texto que ninguem exercita.
    """
    assert set(CENAS) == set(CONCLUSOES_CONGELADAS), (
        f"  so em CENAS: {sorted(set(CENAS) - set(CONCLUSOES_CONGELADAS))}\n"
        f"  so em CONCLUSOES_CONGELADAS: {sorted(set(CONCLUSOES_CONGELADAS) - set(CENAS))}"
    )
    for nome, (_botoes, nota) in sorted(CENAS.items()):
        assert len(nota) > 40, f"{nome}: a cena nao diz o que prende"
    # AS DUAS UNIDADES, DERIVADAS e ditas pelo nome -- nenhuma escrita. A de cima e CENA (uma por
    # conclusao congelada); esta e TEXTO DISTINTO de `o_que`, que e o que a grade de fato prende. Elas
    # coincidem hoje, e e isso que a assercao afirma: se duas cenas passarem a render o mesmo `o_que`,
    # uma delas deixou de exercitar o ramo que ela diz exercitar, e a contagem de cenas continuaria
    # subindo sem a cobertura subir junto.
    #
    # E OS RAMOS DE VERDADE ESTAO LA: sem estas marcas, as cenas poderiam ser todas variacoes do MESMO
    # ramo, e a grade pareceria larga sem ser. Cada marca e um pedaco que SO aparece no ramo que ela
    # nomeia.
    frases = [item["o_que"] for item in CONCLUSOES_CONGELADAS.values()]
    titulos = [item["titulo"] for item in CONCLUSOES_CONGELADAS.values()]
    assert len(set(frases)) == len(CENAS), (
        f"{len(CENAS)} cena(s) e so {len(set(frases))} texto(s) distinto(s) de `o_que`: duas "
        "cenas renderam a mesma frase, entao uma delas nao exercita o ramo que diz exercitar"
    )
    marcas = ("praticamente some", "a relação enfraquece (", "Não há lugares suficientes por UF",
              "vem de lugares pequenos", "é moderada", "é forte", "andam em sentidos opostos",
              "sobem juntas", "Intervalo de 95%")
    for marca in marcas:
        assert any(marca in frase for frase in frases) or any(marca in titulo for titulo in titulos), (
            f"nenhum ramo congelado contem {marca!r}; a grade deixou de cobrir esse ramo"
        )
    # E os ramos de AUSENCIA, que nao tem marca propria: eles se medem pelo que NAO esta na frase.
    assert "Intervalo de 95%" not in CONCLUSOES_CONGELADAS["sem_intervalo"]["o_que"]
    assert "Dentro da mesma UF" not in CONCLUSOES_CONGELADAS["sem_uf"]["o_que"]
    assert "registros ou mais em cada fonte" not in CONCLUSOES_CONGELADAS["sem_robustez"]["o_que"]


@pytest.mark.parametrize("nome", sorted(CENAS))
def test_a_frase_do_nivel_e_a_mesma_de_0def2ee(nome):
    """O ACEITE (f-nivel): os cinco campos da conclusao, byte a byte, contra o texto de `0def2ee`.

    Motivo esperado, se falhar: a migracao para o catalogo mudou o portugues da analise por nivel. A
    mensagem diz o campo, o texto esperado e o que saiu. Se a mudanca for intencional, ela e
    `diverge_de_proposito` e tem de estar na secao "Mudancas em portugues" do corpo da PR.
    """
    item = _conclusao(nome)
    esperado = CONCLUSOES_CONGELADAS[nome]
    diferentes = {campo: (esperado[campo], item.get(campo, ""))
                  for campo in CAMPOS if item.get(campo, "") != esperado[campo]}
    assert not diferentes, (
        f"{nome} -- o portugues mudou em {len(diferentes)} campo(s):\n"
        + "".join(f"  {campo}:\n    {COMMIT_DA_MEDIDA}: {antigo!r}\n    hoje   : {agora!r}\n"
                  for campo, (antigo, agora) in sorted(diferentes.items()))
    )
    assert item["impacto"] == esperado["impacto"], f"{nome}: o impacto mudou"
    assert item["painel"] == esperado["painel"], f"{nome}: o painel de apoio mudou"


# `None` nao se ordena contra `float`, entao a ordem aqui e a de INSERCAO da tabela, que e a ordem
# dos ramos de `within_reading` de cima para baixo no corpo da funcao.
@pytest.mark.parametrize("chave", list(WITHIN_CONGELADO), ids=lambda c: f"{c[0]}:{c[1]}")
def test_a_frase_de_within_reading_e_a_mesma_de_0def2ee(chave):
    """Os quatro ramos de `within_reading`, chamados DIRETO -- inclusive os de sinal cruzado.

    `(-0.8, 0.2)` e `(0.8, -0.2)` existem porque o primeiro ramo tem DUAS condicoes (`abs(within) <
    0.15` OU sinal trocado com `abs(within) < 0.3`), e so a segunda precisa de sinal cruzado para
    disparar. Uma grade com um caso por frase deixaria essa condicao sem exercicio.
    """
    rho, within = chave
    assert nivel.within_reading(rho, within) == WITHIN_CONGELADO[chave]


@pytest.mark.parametrize("chave", sorted(AVISO_CONGELADO))
def test_o_aviso_de_tamanho_e_o_mesmo_de_0def2ee(chave):
    """`size_note` com nome, sem a chave e com a chave vazia.

    Os tres casos existem porque `nivel.get("nome") or "lugar"` trata AUSENTE e VAZIO igual, e
    `report._summary_items` carrega um comentario dizendo que em OUTRO sitio (`nivel["nome"]`) os dois
    NAO sao iguais. Prender os tres aqui impede que alguem "uniformize" os dois sitios.
    """
    dicionarios = {"com_nome": {"nome": "municipio"}, "sem_nome": {}, "nome_vazio": {"nome": ""}}
    assert nivel.size_note(dicionarios[chave]) == AVISO_CONGELADO[chave]


@pytest.mark.parametrize("coluna", sorted(POR_MIL_CONGELADO))
def test_a_palavra_de_por_mil_e_a_mesma_de_0def2ee(coluna):
    """As quatro formas de `per_thousand_words`, com um caso para cada ramo das duas regex."""
    assert nivel.per_thousand_words(coluna) == POR_MIL_CONGELADO[coluna]


@pytest.mark.parametrize("chave", sorted(ROTULOS_CONGELADOS))
def test_o_rotulo_de_coluna_do_nivel_e_o_mesmo_de_0def2ee(chave):
    """As formas de `level_labels`, uma cena por forma, com o rotulo de entrada congelado junto."""
    colunas, dicionario, rotulos = CENAS_DE_ROTULO[chave]
    assert nivel.level_labels(colunas, dicionario, rotulos) == ROTULOS_CONGELADOS[chave]


def test_a_grade_de_rotulo_cobre_toda_forma_de_level_labels():
    """PARTICAO: cena para cada forma, e cada forma reconhecida pelo texto que so ela produz."""
    assert set(CENAS_DE_ROTULO) == set(ROTULOS_CONGELADOS)
    saidas = [valor for item in ROTULOS_CONGELADOS.values() for valor in item.values()]
    for marca in ("UF", "Nome do ", "Registros (", "% de ", ": ", " (escola)", "por mil habitantes",
                  "por mil de "):
        assert any(marca in saida for saida in saidas), (
            f"nenhuma cena de rotulo produz {marca!r}; a grade deixou de cobrir essa forma"
        )


@pytest.mark.parametrize("valor,esperado", COMMA_CONGELADO)
def test_o_coeficiente_e_o_mesmo_de_0def2ee(valor, esperado):
    """`_comma`: duas casas com UMA no minimo. `-0.0` entra como PAR e nao como chave de dicionario.

    Em Python `-0.0 == 0.0`, entao num dicionario as duas chaves colapsariam numa so e o caso de
    `-0,0` -- o sinal que sobrevive ao arredondamento -- sumiria calado.

    O LITERAL CONGELADO NAO MUDOU; a CHAMADA mudou. Ate o commit anterior `_comma` devolvia TEXTO,
    escrito por `formato.numero` sem idioma; agora ela devolve a ESPECIFICACAO (valor mais casas), e
    quem escreve o numero e `formato`, no idioma da renderizacao. O que esta prova continua prendendo
    e o portugues de `0def2ee`, agora com a especificacao no meio do caminho.
    """
    especificacao = nivel._comma(valor)
    assert mensagens.e_numero(especificacao), (
        f"`_comma({valor!r})` devolveu {especificacao!r}, que nao e especificacao de numero"
    )
    assert mensagens.render(especificacao, mensagens.IDIOMA_PADRAO) == esperado


# ================================================================================================
# AS DUAS CARACTERIZACOES QUE O COMMIT SEGUINTE INVERTE
# ================================================================================================

# A assinatura de `level_labels` HOJE. ESTA E A INVERSAO: o commit anterior desta PR declarava
# `("columns", "nivel", "labels")` e `IDIOMA_EM_LEVEL_LABELS = False`, e ficava verde na `main`.
ASSINATURA_DE_LEVEL_LABELS = ("columns", "nivel", "labels", "idioma")
IDIOMA_EM_LEVEL_LABELS = True

# As quatro funcoes de `rotulos.py` que esta caracterizacao NAO cobre, com o dono de cada uma escrito:
# quem as caracteriza e a PR B, que corre em paralelo. Escrito aqui para que ninguem "complete a
# tabela" depois -- completar faria as duas PRs afirmarem a mesma assinatura, e a que mesclasse em
# segundo nasceria vermelha na `main` por configuracao e nao por defeito.
FORA_DESTA_CARACTERIZACAO = {
    "rotulos.friendly_name": "PR B",
    "rotulos.labels_for": "PR B",
    "rotulos._base": "PR B",
    "rotulos._english": "PR B",
}

# E AS TRES IRMAS DE `level_labels` DENTRO DE `nivel.py`, que NAO ganham `idioma` -- nem agora nem no
# commit que migra. Elas estao aqui e nao em `FORA_DESTA_CARACTERIZACAO` porque a caracterizacao
# delas E desta PR: a decisao de que so UMA das quatro fala idioma e a decisao que esta PR toma.
#
#   `size_note`          escreve o campo GRAVADO `doc["aviso_nivel"]`, que e portugues no cofre;
#   `within_reading`     e a forma em TEXTO da frase de dentro da UF, usada por esta grade;
#   `per_thousand_words` e a forma em TEXTO da palavra de "por mil", usada por esta grade.
#
# Quem fala idioma e `level_labels`, e o motivo e de CAMADA: o rotulo de coluna e montado na LEITURA,
# sobre a copia de exibicao, entao ele acompanha o idioma de quem le. As tres acima ou escrevem no
# cofre ou servem a prova, e nos dois casos o idioma seria parametro sem consumidor.
IRMAS_SEM_IDIOMA = ("size_note", "within_reading", "per_thousand_words")


def test_level_labels_ainda_nao_tem_idioma():
    """CARACTERIZACAO: `level_labels(columns, nivel, labels)` nao fala idioma nenhum hoje.

    Motivo esperado, se falhar: `level_labels` ganhou (ou perdeu) o parametro `idioma`. Ganhou e e a
    migracao desta PR -- inverta `IDIOMA_EM_LEVEL_LABELS` NO MESMO COMMIT e acrescente os casos do
    caminho novo. Perdeu depois de ganhar, e o caminho por idioma foi embora.
    """
    parametros = tuple(inspect.signature(nivel.level_labels).parameters)
    assert ("idioma" in parametros) is IDIOMA_EM_LEVEL_LABELS, (
        f"`level_labels` tem os parametros {parametros}; a caracterizacao diz que `idioma` "
        f"{'esta' if IDIOMA_EM_LEVEL_LABELS else 'nao esta'} entre eles."
    )
    if not IDIOMA_EM_LEVEL_LABELS:
        assert parametros == ASSINATURA_DE_LEVEL_LABELS, (
            f"a assinatura mudou sem o idioma entrar: {parametros}"
        )
    # E as quatro de `rotulos.py` continuam FORA daqui, com o dono escrito. Esta assercao nao mede o
    # produto: ela mede a DECLARACAO, para o motivo nao se perder quando as duas PRs mesclarem.
    assert set(FORA_DESTA_CARACTERIZACAO) == {
        "rotulos.friendly_name", "rotulos.labels_for", "rotulos._base", "rotulos._english"}
    assert set(FORA_DESTA_CARACTERIZACAO.values()) == {"PR B"}
    # E AS TRES IRMAS CONTINUAM SEM `idioma`, nos dois commits. Sem esta metade, "level_labels ganhou
    # idioma" nao diria nada sobre o resto do modulo, e um parametro a mais em qualquer uma delas
    # passaria calado -- parametro sem consumidor e a porta de tras que esta serie fecha a cada passo.
    com_idioma = sorted(nome for nome in IRMAS_SEM_IDIOMA
                        if "idioma" in inspect.signature(getattr(nivel, nome)).parameters)
    assert not com_idioma, (
        f"{com_idioma} ganhou(aram) o parametro `idioma`. So `level_labels` fala idioma neste modulo, "
        "e o motivo esta escrito ao lado de `IRMAS_SEM_IDIOMA`."
    )


# Onde a frase de limite da analise por nivel mora HOJE. ESTA E A OUTRA INVERSAO: o commit anterior
# declarava "constante de modulo" (era `nivel.LEVEL_CAVEAT`) e ficava verde na `main`.
MECANISMO_DO_TEXTO = "chave de catalogo"

# A frase que o canario procura, congelada. Ela NAO e lida do produto: e o literal medido em
# `0def2ee`, e e por ele que o canario ACHA o sitio, em vez de conhece-lo pelo nome.
LIMITE_CONGELADO = CONCLUSOES_CONGELADAS["positivo_forte"]["limite"]


def _onde_mora_o_limite() -> tuple[str, str]:
    """ONDE o produto guarda a frase de limite, resolvido LENDO O SITIO e pelo VALOR, nao pelo nome.

    DUAS FORMAS POSSIVEIS, e a particao e total:

      - `constante de modulo`: existe uma atribuicao de topo em `nivel.py` cujo valor e exatamente a
        frase congelada (hoje e `LEVEL_CAVEAT`, mas o nome nao aparece neste arquivo);
      - `chave de catalogo`: nao existe tal constante, e existe UMA chave do `pt-BR.json` cujo valor e
        exatamente a frase.

    NENHUMA DAS DUAS nao e resposta, e e por isso que esta funcao ESTOURA em vez de devolver "nao
    achei": uma cena que nao acha o alvo fica verde por nao corromper nada, e verde de cena que errou
    o alvo e indistinguivel de verde de cobertura. Foi exatamente o que aconteceu na A1 -- a cena foi
    escrita sobre a forma percentual enquanto o sitio usava a forma numero, casou zero folhas e passou.
    """
    arvore = ast.parse(FONTE_DO_NIVEL.read_text(encoding="utf-8"), filename="nivel.py")
    for no in arvore.body:
        if not isinstance(no, ast.Assign):
            continue
        alvos = [alvo.id for alvo in no.targets if isinstance(alvo, ast.Name)]
        if not alvos:
            continue
        try:
            valor = ast.literal_eval(no.value)
        except (ValueError, TypeError, SyntaxError):
            continue
        if valor == LIMITE_CONGELADO:
            return "constante de modulo", alvos[0]
    catalogo = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
    chaves = sorted(chave for chave, texto in catalogo.items() if texto == LIMITE_CONGELADO)
    assert len(chaves) == 1, (
        "a frase de limite da analise por nivel nao esta nem numa constante de modulo de `nivel.py` "
        f"nem em UMA chave do catalogo (achadas: {chaves}). O canario abaixo ficaria sem alvo, e cena "
        "sem alvo fica verde por nao corromper nada."
    )
    return "chave de catalogo", chaves[0]


def test_o_mecanismo_do_texto_de_nivel_e_o_declarado():
    """CARACTERIZACAO: hoje a frase mora em constante de modulo; depois da migracao, no catalogo.

    Motivo esperado, se falhar: a migracao aconteceu (e ai `MECANISMO_DO_TEXTO` vira "chave de
    catalogo" no mesmo commit) ou a frase sumiu das duas formas, e ai o canario B perdeu o alvo.
    """
    forma, onde = _onde_mora_o_limite()
    assert forma == MECANISMO_DO_TEXTO, (
        f"a frase de limite mora em {forma!r} ({onde}) e a caracterizacao declara "
        f"{MECANISMO_DO_TEXTO!r}"
    )


# ================================================================================================
# O CANARIO DE CORRUPCAO, COM CONTAGEM DE ACERTOS
#
# A REGRA (C2, ditada para esta PR): a cena que DEVERIA quebrar a grade e aplicada, e o teste ABORTA
# quando ela casa ZERO folhas. Cena que nao casa nada deixa o teste verde, e esse verde seria lido
# como cobertura -- e isso tem de ser impossivel.
#
# SAO DOIS CANARIOS, e eles atingem partes diferentes da frase:
#
#   A. a PALAVRA DE FORCA da correlacao, dentro de `o_que`. O alvo foi resolvido LENDO O SITIO:
#      `level_reading` faz `from .correlacao import strength` DENTRO do corpo, entao o nome
#      `nivel.strength` nao existe e corromper o modulo `nivel` nao atingiria nada. Quem tem de ser
#      corrompido e `correlacao.strength`.
#   B. a FRASE DE LIMITE inteira, que chega ao campo `limite` e ao fim de `o_que`. O alvo e resolvido
#      pelo VALOR (veja `_onde_mora_o_limite`), e por isso o canario continua achando o sitio depois
#      da migracao, quando ele muda de constante de modulo para chave de catalogo.
#
# As cenas sao SINTETICAS, em memoria, e passam pelas MESMAS funcoes que a grade usa.
# ================================================================================================

# A palavra que o canario A poe no lugar da verdadeira. Ela e uma palavra VALIDA de `strength` de
# proposito: palavra inventada estouraria em `negocio.CODIGO_DA_FORCA` depois da migracao, e o canario
# mediria o estouro em vez de medir a frase.
PALAVRA_DO_CANARIO = "muito fraca"

# As chamadas que o caminho saudavel faz, medidas e pinadas por IGUALDADE. O numero fica aqui pelo
# mesmo motivo de `LEITURAS_DO_CANARIO_B`: `> 0` nao distingue "casou o que tinha de casar" de "casou
# alguma coisa", e a contagem saudavel e o que torna o zero legivel.
CHAMADAS_DO_CANARIO_A = 1


def test_o_canario_da_palavra_de_forca_derruba_a_grade_e_casa_mais_de_zero(monkeypatch):
    """CANARIO A: troque a palavra de forca e a frase TEM de mudar, com os acertos contados.

    Motivo esperado, se falhar: ou a grade parou de olhar `o_que` (e ai ela nao mede a frase), ou a
    cena errou o alvo (e ai ela nao corrompe nada). Os dois casos sao fatais para a prova, e e por
    isso que o acerto e CONTADO e o zero ABORTA.
    """
    acertos = {"n": 0}
    original = correlacao.strength

    def corrompida(rho: float) -> str:
        palavra = original(rho)
        if palavra != PALAVRA_DO_CANARIO:
            acertos["n"] += 1
            return PALAVRA_DO_CANARIO
        return palavra

    monkeypatch.setattr(correlacao, "strength", corrompida)
    item = _conclusao("positivo_forte")
    assert acertos["n"] == CHAMADAS_DO_CANARIO_A, (
        f"a cena do canario A casou {acertos['n']} chamada(s) de `strength` e o medido e "
        f"{CHAMADAS_DO_CANARIO_A}. ZERO significa que ela errou o alvo: `level_reading` importa "
        "`strength` DE DENTRO do corpo, entao corromper o nome no modulo errado nao atinge nada -- e "
        "cena que nao corrompe nada deixaria esta prova verde sem medir."
    )
    assert item["o_que"] != CONCLUSOES_CONGELADAS["positivo_forte"]["o_que"], (
        f"a palavra de forca foi trocada em {acertos['n']} chamada(s) e `o_que` continua igual ao "
        "congelado. A grade nao esta olhando o texto que ela diz olhar."
    )
    assert PALAVRA_DO_CANARIO in item["o_que"], (
        "a palavra do canario nao apareceu na frase: o sitio de `strength` deixou de alimentar `o_que`"
    )


def _instalar_sentinela(monkeypatch, forma: str, onde: str, sentinela: str,
                        tabela: str = mensagens.IDIOMA_PADRAO) -> None:
    """Poe a sentinela NO SITIO achado por `_onde_mora_o_limite`, sem contar nada.

    `tabela` existe para a cena do ALVO NO LUGAR ERRADO: com outro idioma, o catalogo corrompido nao e
    o que o produto consulta, e o contador tem de dar zero. Instalar e contar sao passos SEPARADOS de
    proposito -- foi juntar os dois que fez a primeira versao deste canario contar o proprio patch.
    """
    if forma == "constante de modulo":
        assert getattr(nivel, onde) == LIMITE_CONGELADO, (
            f"a constante {onde!r} de `nivel.py` nao guarda mais a frase congelada"
        )
        monkeypatch.setattr(nivel, onde, sentinela)
        return
    catalogo = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    corrompido = mensagens.Catalogo(catalogo.idioma, dict(catalogo.mensagens), catalogo.pendentes)
    assert corrompido.mensagens.get(onde) is not None, (
        f"a cena aponta para a chave {onde!r}, que nao existe no catalogo: cena sem alvo nao corrompe "
        "nada, e e justamente isso que o contador abaixo existe para pegar"
    )
    corrompido.mensagens[onde] = sentinela
    monkeypatch.setitem(mensagens.CATALOGOS, tabela, corrompido)


def _contar_leituras_da_sentinela(monkeypatch, sentinela: str) -> dict:
    """O CONTADOR, e ele mora NO CAMINHO DO PRODUTO: `mensagens.t` devolvendo a sentinela.

    ISTO E O CONSERTO DA RODADA 1 DA AUDITORIA, e a correcao e de classe e nao de forma. A primeira
    versao deste canario incrementava o contador NO PROPRIO TESTE, logo depois de instalar o patch,
    nos dois ramos da particao -- entao `acertos > 0` era TAUTOLOGIA: ele media que o patch CARREGOU,
    nunca que ele CASOU com alguma coisa. Medido pelo auditor: com a cena apontada para uma chave que
    o sitio NAO le, a contagem ficava em 1, a assertiva nao disparava, e o teste abortava por outra
    via -- com mensagem que CULPAVA O PRODUTO por uma falha da CENA.
    #
    AGORA QUEM INCREMENTA E O PRODUTO. `mensagens.render` resolve `t` nos globais do modulo na hora da
    chamada (medido: o envelope e visto pelas duas leituras da frase de limite), e a contagem sobe so
    quando `t` DEVOLVE a sentinela -- isto e, so quando o produto de fato leu o sitio corrompido.
    Comparar por IGUALDADE e nao por `in` e de proposito: a frase de limite entra composta dentro de
    `nivel.foco.correlacao`, e contar por `in` somaria a mensagem de fora junto com a de dentro.
    """
    original = mensagens.t
    acertos = {"n": 0}

    def contando(chave, idioma=mensagens.IDIOMA_PADRAO, **args):
        saida = original(chave, idioma, **args)
        if saida == sentinela:
            acertos["n"] += 1
        return saida

    monkeypatch.setattr(mensagens, "t", contando)
    return acertos


# AS LEITURAS QUE O CAMINHO SAUDAVEL FAZ, medidas e pinadas por IGUALDADE: duas -- uma para o campo
# `limite` da conclusao e outra para o `msg_limite` da frase do foco. O numero fica aqui para a
# contagem nao poder virar "achei alguma coisa": cair para uma significa que um dos dois sitios deixou
# de ler a frase, e isso tem de reprovar tanto quanto cair para zero.
LEITURAS_DO_CANARIO_B = 2

# A cena DEFORMADA: uma chave que EXISTE no catalogo e que este caminho NAO le. Ela esta aqui como
# dado e nao escondida dentro do caso porque e ela que mede o contador -- com o contador antigo, esta
# mesma cena dava 1.
CHAVE_QUE_O_SITIO_NAO_LE = "negocio.tendencia.acao_alta"


def test_o_canario_da_frase_de_limite_conta_leitura_real_e_aborta_em_zero(monkeypatch):
    """CANARIO B, SAUDAVEL: corrompa a frase de limite ONDE ELA MORA e conte as leituras do PRODUTO.

    O alvo e descoberto por `_onde_mora_o_limite`, pelo VALOR: antes da migracao era uma constante de
    modulo de `nivel.py`, depois e uma chave do catalogo. O canario nao precisa saber qual das duas.

    O QUE SE CONTA E LEITURA DO PRODUTO, nunca a instalacao do patch -- veja
    `_contar_leituras_da_sentinela` para o defeito que essa distincao conserta.
    """
    sentinela = "FRASE SINTETICA DO CANARIO"
    forma, onde = _onde_mora_o_limite()
    assert forma == MECANISMO_DO_TEXTO
    _instalar_sentinela(monkeypatch, forma, onde, sentinela)
    acertos = _contar_leituras_da_sentinela(monkeypatch, sentinela)
    item = _conclusao("positivo_forte")
    assert acertos["n"] == LEITURAS_DO_CANARIO_B, (
        f"a cena do canario B casou {acertos['n']} leitura(s) da sentinela e o medido sao "
        f"{LEITURAS_DO_CANARIO_B}. ZERO significa que a cena nao casou nada -- e cena que nao casa "
        "nada deixaria esta prova verde sem medir; confira o ALVO da cena antes de qualquer outra "
        "coisa. Menos que o medido significa que um dos dois sitios que leem a frase de limite "
        "deixou de le-la."
    )
    atingidos = [campo for campo in CAMPOS
                 if item.get(campo, "") != CONCLUSOES_CONGELADAS["positivo_forte"][campo]]
    assert atingidos == ["limite"], (
        f"a sentinela foi lida {acertos['n']} vez(es) e os campos que mudaram foram {atingidos}; o "
        "esperado e exatamente `limite`, que e o campo que esta cena existe para medir"
    )
    assert sentinela in item["limite"]


def test_o_canario_da_frase_de_limite_aborta_quando_a_cena_erra_a_chave(monkeypatch):
    """BATERIA, CENA 2: a cena aponta para uma chave EXISTENTE que este caminho nao le.

    Com o contador antigo (incrementado pelo teste) esta cena dava 1 e nao disparava nada. Com o
    contador no caminho do produto ela da ZERO, e o caso afirma o zero -- e e o zero que diz que a
    CENA errou o alvo.

    A cena e sintetica e passa pela MESMA funcao de instalacao e pelo MESMO contador do caso saudavel.
    """
    sentinela = "FRASE SINTETICA DO CANARIO"
    forma, _onde = _onde_mora_o_limite()
    _instalar_sentinela(monkeypatch, forma, CHAVE_QUE_O_SITIO_NAO_LE, sentinela)
    acertos = _contar_leituras_da_sentinela(monkeypatch, sentinela)
    item = _conclusao("positivo_forte")
    assert acertos["n"] == 0, (
        f"a chave {CHAVE_QUE_O_SITIO_NAO_LE!r} passou a ser lida por este caminho ({acertos['n']} "
        "leitura(s)): ela nao serve mais de cena deformada, e a bateria precisa de outra chave que o "
        "caminho nao leia."
    )
    # E o produto segue intacto: nenhum dos cinco campos muda, porque nada foi corrompido no caminho.
    assert not [campo for campo in CAMPOS
                if item.get(campo, "") != CONCLUSOES_CONGELADAS["positivo_forte"][campo]]


def test_o_canario_da_frase_de_limite_aborta_quando_o_alvo_esta_no_lugar_errado(monkeypatch):
    """BATERIA, CENA 3: a chave certa, corrompida num catalogo que o produto NAO consulta.

    E a forma do erro que a A1 pagou: alvo certo, lugar errado. O contador tem de dar ZERO -- o
    produto leu a frase de verdade, e nao a sentinela.
    """
    sentinela = "FRASE SINTETICA DO CANARIO"
    forma, onde = _onde_mora_o_limite()
    if forma != "chave de catalogo":
        pytest.fail("esta cena so existe na forma de catalogo; na forma de constante o 'lugar errado' "
                    "seria outro modulo, e `_instalar_sentinela` nao o alcanca")
    _instalar_sentinela(monkeypatch, forma, onde, sentinela, tabela="zz-cena-do-canario")
    acertos = _contar_leituras_da_sentinela(monkeypatch, sentinela)
    item = _conclusao("positivo_forte")
    assert acertos["n"] == 0, (
        f"a sentinela foi lida {acertos['n']} vez(es) de um catalogo que o produto nao consulta: o "
        "contador esta casando por outra via que nao a leitura, e com isso ele deixaria de "
        "discriminar o alvo no lugar errado."
    )
    assert item["limite"] == CONCLUSOES_CONGELADAS["positivo_forte"]["limite"]


# ================================================================================================
# O CAMINHO NOVO: o par (chave, args) gravado, a regra dos argumentos e o idioma do rotulo
#
# Estes casos NAO existiam no commit so de testes -- eles nao podiam existir, porque o caminho que
# eles medem nao existia. Eles entram no mesmo commit que o cria.
# ================================================================================================

@pytest.mark.parametrize("nome", sorted(CENAS))
def test_cada_conclusao_do_nivel_grava_o_par_chave_args_ao_lado_do_texto(nome):
    """O irmao `mensagens` existe em TODO ramo, e ele renderiza exatamente o texto gravado.

    Motivo esperado, se falhar: um ramo voltou a montar texto por f-string, ou o par (chave, args) nao
    reproduz o texto. O segundo e o pior dos dois: o cofre teria um texto e a leitura produziria
    outro, e a analise mudaria de portugues ao ser reaberta.
    """
    item = _conclusao(nome)
    assert item.get("mensagens"), f"{nome}: a conclusao nao gravou o irmao `mensagens`"
    assert set(item["mensagens"]) == set(CAMPOS), (
        f"{nome}: o irmao cobre {sorted(item['mensagens'])} e os campos sao {list(CAMPOS)}"
    )
    for campo in CAMPOS:
        spec = item["mensagens"][campo]
        assert mensagens.render(spec, mensagens.IDIOMA_PADRAO) == item[campo], (
            f"{nome}: o par (chave, args) do campo {campo} nao reproduz o texto gravado"
        )


@pytest.mark.parametrize("nome", sorted(CENAS))
def test_os_args_gravados_do_nivel_nao_carregam_portugues(nome):
    """(P4) DO ACEITE, pela MESMA regra de `tests/test_frases_do_resumo.py` -- importada, nao copiada.

    Duas copias da regra dos prefixos, ainda que iguais no dia em que sao escritas, deixariam uma
    delas afrouxar sem nada ficar vermelho. A regra mora la e e chamada daqui.

    Motivo esperado, se falhar: alguem pos prosa em portugues num `args` da analise por nivel. Seria
    texto GRAVADO no cofre fora do catalogo, e ele chegaria ao resumo em portugues com o resto
    traduzido.
    """
    import test_frases_do_resumo as do_resumo

    item = _conclusao(nome)
    maus = []
    for campo, spec in sorted(item["mensagens"].items()):
        for argumento, valor in mensagens.folhas_da_especificacao(spec):
            motivo = do_resumo._args_fora_da_regra(argumento, valor)
            if motivo:
                maus.append(f"  {campo}.{argumento} = {valor!r}: {motivo}")
    assert not maus, f"{nome} -- argumento(s) fora da regra:\n" + "\n".join(maus)


def test_os_limites_da_leitura_por_nivel_tem_irmao_e_ele_reproduz_o_texto():
    """O ACEITE (c2) do lado dos LIMITES: `_update_level` grava `limites_mensagens`.

    `service._update_level` usa do `source` apenas o `con`, entao a cena passa um objeto com esse
    unico atributo -- nada de analise completa, nada de arquivo. O que se mede e o que fica GRAVADO.

    Motivo esperado, se falhar: os limites voltaram a ser texto sem irmao, e ai uma analise por nivel
    em outro idioma imprimiria os dois limites em portugues.
    """
    from types import SimpleNamespace

    from safe_analytics.service import Service

    con, perfil = base()
    doc = {"fonte": {"tipo": "cruzamento", "nivel": NIVEL}, "moeda": "R$"}
    Service._update_level(doc, SimpleNamespace(con=con), perfil)
    negocio_do_doc = doc["negocio"]
    assert len(negocio_do_doc["limites"]) == 2, negocio_do_doc["limites"]
    assert len(negocio_do_doc["limites_mensagens"]) == 2
    for texto, spec in zip(negocio_do_doc["limites"], negocio_do_doc["limites_mensagens"]):
        assert mensagens.render(spec, mensagens.IDIOMA_PADRAO) == texto
    # E o texto gravado e o de `0def2ee`: o aviso de tamanho com o nome do campo, e o limite de pessoas.
    assert negocio_do_doc["limites"] == [AVISO_CONGELADO["com_nome"], LIMITE_CONGELADO]
    # A leitura usa o irmao quando ele existe -- e e esse o caminho que um idioma de saida alcanca.
    assert Service._limites_da_analise(negocio_do_doc, mensagens.IDIOMA_PADRAO) == negocio_do_doc["limites"]
    # E sem o irmao ela cai no texto gravado, que e a porta de tras das analises antigas.
    antiga = {chave: valor for chave, valor in negocio_do_doc.items() if chave != "limites_mensagens"}
    assert Service._limites_da_analise(antiga, mensagens.IDIOMA_PADRAO) == negocio_do_doc["limites"]


# O pseudo-idioma desta grade: um catalogo em memoria em que as molduras de rotulo de nivel sao
# DIFERENTES das do portugues. Ele nao e o `xx` de (P1) -- ele mede uma coisa so, e menor: que o
# parametro `idioma` de `level_labels` chega ate a busca no catalogo, em vez de ser decorativo.
PSEUDO_DA_GRADE = "zz"

# As diferencas de rotulo que o caminho saudavel produz, medidas e pinadas por IGUALDADE. Dez cenas de
# rotulo, e nove delas tem moldura de catalogo: a decima (`proprio_campo`) e DADO puro e nao muda de
# idioma -- e essa diferenca entre 10 e 9 e justamente o que o caso afirma logo abaixo.
DIFERENCAS_DO_CANARIO_DAS_MOLDURAS = 9
MOLDURAS_DO_PSEUDO = {
    "nivel.rotulo.uf": "ZZUF",
    "nivel.rotulo.nome_do": "ZZNOME {dado_campo}",
    "nivel.rotulo.registros": "ZZREGISTROS",
    "nivel.rotulo.percentual_de": "ZZPCT {dado_medida} {dado_categoria}",
    "nivel.rotulo.prefixo": "ZZPREFIXO {dado_campo} {dado_resto}",
    "nivel.rotulo.com_fonte": "ZZFONTE {dado_texto} {dado_fonte}",
    "nivel.por_mil.habitantes": "ZZPORMIL",
    "nivel.por_mil.generico": "ZZPORMILDE {dado_nome}",
    "lista.espaco": "~",
}


def test_o_idioma_de_level_labels_chega_as_molduras_do_catalogo(monkeypatch):
    """CANARIO COM CONTAGEM DE ACERTOS: troque a moldura no catalogo e o rotulo TEM de mudar.

    E a prova de que `idioma` nao e parametro decorativo. A cena troca SO as molduras de `nivel.*` por
    marcas sinteticas; o DADO (nome de coluna, apelido de fonte) continua o mesmo, e e isso que
    separa "a moldura veio do catalogo" de "o rotulo inteiro veio do catalogo".

    ABORTA EM ZERO ACERTOS: uma cena que trocasse chave que o sitio nao le deixaria esta prova verde
    sem medir nada -- o defeito que custou duas rodadas na A1.
    """
    catalogo = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    assert set(MOLDURAS_DO_PSEUDO) <= set(catalogo.mensagens), (
        "a cena declara moldura que nao existe no catalogo: "
        f"{sorted(set(MOLDURAS_DO_PSEUDO) - set(catalogo.mensagens))}"
    )
    pseudo = mensagens.Catalogo(PSEUDO_DA_GRADE, {**catalogo.mensagens, **MOLDURAS_DO_PSEUDO},
                                dict(catalogo.pendentes))
    monkeypatch.setitem(mensagens.CATALOGOS, PSEUDO_DA_GRADE, pseudo)
    acertos = 0
    for chave, (colunas, dicionario, rotulos) in sorted(CENAS_DE_ROTULO.items()):
        em_portugues = nivel.level_labels(colunas, dicionario, rotulos)
        em_pseudo = nivel.level_labels(colunas, dicionario, rotulos, PSEUDO_DA_GRADE)
        assert set(em_pseudo) == set(em_portugues), chave
        acertos += sum(1 for coluna in em_portugues if em_pseudo[coluna] != em_portugues[coluna])
    assert acertos == DIFERENCAS_DO_CANARIO_DAS_MOLDURAS, (
        f"a cena trocou as molduras de `nivel.rotulo.*` e produziu {acertos} diferenca(s) de rotulo; "
        f"o medido sao {DIFERENCAS_DO_CANARIO_DAS_MOLDURAS}. ZERO significa que ou `level_labels` nao "
        "le o catalogo, ou nao le o idioma que recebe -- e cena que nao casa nada deixaria esta prova "
        "verde sem medir."
    )
    # E o DADO sobrevive a troca: o apelido da fonte continua la, no idioma sintetico.
    (coluna,) = CENAS_DE_ROTULO["registros_da_fonte"][0]
    rotulo = nivel.level_labels(*CENAS_DE_ROTULO["registros_da_fonte"], PSEUDO_DA_GRADE)[coluna]
    assert rotulo == "ZZFONTE ZZREGISTROS escola", rotulo
    # O ramo que NAO tem moldura continua igual nos dois idiomas: o nome do proprio campo comum e DADO
    # puro, e dado nao se traduz. Sem este caso, "o rotulo todo mudou" passaria por "o idioma chegou".
    (proprio,) = CENAS_DE_ROTULO["proprio_campo"][0]
    assert (nivel.level_labels(*CENAS_DE_ROTULO["proprio_campo"], PSEUDO_DA_GRADE)[proprio]
            == ROTULOS_CONGELADOS["proprio_campo"][proprio])
