"""TEXTO DE PAINEL, TEMA E ASSINATURA: a caracterizacao de hoje e a grade congelada da ancora.

O PRIMEIRO COMMIT DA PR D DO PASSO 7. Ele nao muda produto nenhum: ele PRENDE o estado de hoje para
que o commit seguinte, que poe o texto de painel no catalogo, nao possa mudar o portugues entregue
sem ficar vermelho nomeando o pedaco.

A PR D NAO LIGA O INGLES. `IDIOMAS_DISPONIVEIS` continua `("pt-BR",)`, e a receita e a das
conclusoes: GRAVADO NAO MUDA DE VALOR, `_readable` RENDERIZA POR IDIOMA, TEXTO DO ANALISTA CONTINUA
AUTORAL E POR CIMA.

================================================================================================
ERA E ORIGEM, ESCRITAS SEPARADAS -- e nenhuma das duas substitui a outra
================================================================================================

Duas propriedades diferentes, e sem a distincao escrita uma delas e apagada por "redundancia" que
nao existe:

  - UMA **ERA**: nada mudou desde um commit X. Quem prende era neste projeto e o golden dos trinta
    entregaveis (digesto gravado em arquivo) e `PAINEL_MEDIDO`, de
    `tests/test_resumo_em_pseudo_idioma.py`. A GRADE DESTE ARQUIVO tambem prende uma era: ela e
    literal congelado, escrito a mao, do texto que `62c7703` produzia.
  - UMA **ORIGEM**: o artefato foi REGERADO sob a versao nova e bate com o que aquele commit
    gravava. Quem prende origem aqui e
    `test_o_painel_regerado_e_identico_ao_da_ancora` (o aceite q4), e ela NAO e redundante com a
    grade: a grade mede o que o produto CONSTROI do zero hoje; a prova de origem mede o que sai de
    uma analise GRAVADA na forma anterior quando o fluxo de atualizacao a reescreve. Defeito que so
    aparece na reescrita passa pela grade e e pego so pela origem.

================================================================================================
DE ONDE VEM CADA LADO DA COMPARACAO (a regra das testemunhas, que esta serie ja pagou cinco vezes)
================================================================================================

  1. O LADO ANTIGO VEM DE FORA DO CODIGO SOB TESTE: `GRADE` e `GRADE_DE_LEVEL_PANELS` sao literais
     congelados NESTE ARQUIVO, anotados com o sha de onde foram copiados. Nenhum deles e produzido
     chamando `build_panels`/`level_panels` no head. Foi exatamente isso -- sintetizar o lado
     "antigo" chamando o produto de hoje -- que fez a primeira testemunha da PR A1 comparar dois
     caminhos de leitura do mesmo head, ficar verde e nao provar nada.
  2. CANARIO DE CORRUPCAO COM CONTAGEM DE ACERTOS, e o contador mora NO CAMINHO DO PRODUTO. SAO DOIS,
     e cada um diz o que pega: o de ROTULO instala um dicionario de rotulos cujo `get` devolve a
     sentinela e CONTA -- e o metodo que a resolucao de `col_*` executa; o de CATALOGO instala um mapa
     de mensagens cujo `get` conta -- e o metodo que `mensagens.t` executa, que e o sitio que o produto
     passou a consultar no commit do conserto. Na PR A2 o contador era incrementado pelo TESTE logo
     depois de instalar o patch, e `acertos > 0` virou tautologia que media o patch CARREGAR e nunca
     CASAR; aqui nenhum teste incrementa nada.
  3. CONTAGEM SAUDAVEL PINADA POR IGUALDADE, nunca `> 0`. `> 0` nao distingue "casou o que tinha de
     casar" de "casou alguma coisa", e e a contagem exata que torna o zero legivel. CADA canario tem
     CASO PROPRIO para a cena deformada, afirmando o zero, e a mensagem do aborto acusa A CENA, nunca
     o produto.
  4. A CENA E ESCRITA NA FORMA QUE O PRODUTO USA DE VERDADE, resolvida LENDO O SITIO. Aqui o sitio e
     f-string com rotulo de coluna dentro (`negocio.build_panels`, na `indicator("vendas", ...)`),
     entao a cena corrompe o dicionario que AQUELA f-string le. E MEDIDO que a cena so acende com a
     leitura marcada como desatualizada: com `refresh` sozinho, `_update_business` nao e chamado e a
     sentinela e entregue 20 vezes sem casar FOLHA NENHUMA -- verde que seria lido como cobertura.
     Veja `_cena_de_rotulo_corrompido`.
  5. ERA E ORIGEM, acima.

O QUE A GUARDA PEGA E O QUE O PINO PEGA, dito em cada caso: atribuir a uma guarda a suficiencia que
vem de outro instrumento foi achado de auditoria em `c61044a`, e nao se repete aqui.

Base sintetica, gerada pelo proprio teste, relogio congelado, em pasta descartavel. Nenhum dado real,
nenhum caminho de maquina em mensagem de assertiva.
"""

from __future__ import annotations

import copy
import inspect
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

import golden_documentos as golden
from safe_analytics import brand, mensagens, negocio, nivel
from safe_analytics.service import Service

RAIZ = Path(__file__).resolve().parents[1]

# ------------------------------------------------------------------------------------------------
# A ANCORA. Ela e `62c7703` -- a base desta PR --, E NAO `0def2ee`, e a correcao e MEDIDA.
#
# O plano mandava congelar o lado antigo de `doc["paineis"]` gerado em `0def2ee`. MEDIDO: a base de
# cruzamento (`nivel`) NAO EXISTIA na tabela do golden em `0def2ee` -- a PR A2 a criou --, entao a
# ancora nao teria de onde copiar justamente a parte que a PR D tem de cobrir.
#
# E A IDENTIDADE DAS CINCO BASES ANTIGAS FOI MEDIDA, nao assumida. A PR B mexeu no caminho do rotulo
# de coluna (212 linhas em `rotulos.py`) e prometia portugues identico; "promete identico" e a frase
# que ja produziu testemunha vazia nesta serie. A medida: `doc["paineis"]` das cinco bases antigas
# (gravado E vista de `_readable`) gerado numa arvore em `0def2ee` e comparado com o de `62c7703` --
# IDENTICO nas cinco, campo a campo. O comando e o resultado estao no corpo da PR.
COMMIT_DA_ANCORA = "62c7703"

# UMA SEGUNDA ANCORA, DE ERA MAIS ANTIGA, NAO ENTRA AQUI -- e isto e declaracao, nao esquecimento.
# `81b789b` prende a era anterior ao passo 7 inteiro e ja tem testemunha propria
# (`tests/test_regeneracao_do_resumo.py`, que prende ORIGEM contra o golden daquele commit). Uma
# copia dela aqui seria uma era a mais sem propriedade a mais, e a PR D nao a usa para nada: o texto
# de painel de `81b789b` e o mesmo de `62c7703` nas cinco bases antigas (medido acima) e inexistente
# na sexta.

# ------------------------------------------------------------------------------------------------
# A VERSAO QUE A ANCORA GRAVAVA, LIDA DO BLOB -- e nao `BUSINESS_VERSION - 1`
# ------------------------------------------------------------------------------------------------
#
# A CLASSE QUE ESTA LEITURA FECHA, e ela ja custou TRES VEZES nesta serie: valor de cena derivado por
# ARITMETICA sobre uma constante VIVA do produto, em vez de lido da ORIGEM da cena. Aritmetica sobre o
# valor de hoje e RELATIVA: ela acompanha qualquer valor que a constante assuma, entao a cena nunca
# para de valer e o aumento da constante deixa de ser medido por ela. Foi assim na PR A1
# (`VERSAO_GRAVADA = BUSINESS_VERSION - 1`, uma rodada), de novo na A2, e na PR do ano -- onde deixou
# uma mutacao sobreviver com 447 casos verdes.
#
# AQUI A MEDIDA E DIRETA, e ela nao e de estilo. Ate este commit as tres cenas deste arquivo escreviam
# `negocio.BUSINESS_VERSION - 1`, que em `ffc3a87` vale 11 -- e 11 e a versao de `d7c797c`, NAO a de
# `COMMIT_DA_ANCORA`, que gravava 10. A cena se declarava "a leitura na forma de `62c7703`" e escrevia
# uma versao que `62c7703` nunca gravou: rotulo errado sobre a cena certa, verde, porque o unico efeito
# do campo `versao` e ser DIFERENTE da atual. E MEDIDO que a forma relativa nao segurava nada: com
# `BUSINESS_VERSION` revertida de 12 para os 10 da ancora, os 37 casos deste modulo continuavam VERDES.
#
# COM A LEITURA DA ORIGEM a cena passa a dizer o que ela e, e a mutacao morre nomeando: revertida a
# constante para o valor da ancora, o documento da cena fica com `versao` IGUAL a atual,
# `service._execute` nao o enxerga desatualizado, `_update_business` nao roda, e
# `test_a_cena_de_regeneracao_esta_mesmo_na_forma_anterior` -- que e a guarda de premissa, e vem
# primeiro de proposito -- reprova dizendo que nao houve regeneracao nenhuma.
#
# PREGUICOSA E SEM CAMINHO, pelas duas razoes que `tests/test_regeneracao_do_resumo.py` ja pagou em
# rodada de auditoria: resolvida NA CHAMADA para que a COLETA termine mesmo em clone raso (clone
# `--depth 1` quebrava na coleta com `CalledProcessError` nu, e o diagnostico sumia), e com o checkout
# em `cwd=` em vez de `-C <caminho>` no `argv`, para que nenhuma mensagem de erro imprima o caminho
# absoluto do checkout -- este repositorio e publico, e a regra e descrever a FORMA e nunca o valor.
#
# A QUEBRA DE LINHA VEM DE `golden.QUEBRA_DE_LINHA`, a mesma do golden: `str.splitlines()` quebraria
# tambem em U+2028 e companhia, e a leitura de ancora nao pode depender disso.
#
# E A VOLTA DA FORMA RELATIVA A ESTE ARQUIVO E BARRADA POR VARREDURA EXECUTAVEL, nao por este
# comentario: `tests/test_ano_nao_agrupa.py` lista este arquivo em `ARQUIVOS_COM_A_CLASSE` e varre o
# fonte dele por FICHA, reprovando com o nome do arquivo e a linha. A varredura mora la, com o controle
# positivo e o negativo dela, porque uma copia aqui seria uma segunda implementacao da mesma guarda --
# e guarda duplicada diverge. Este comentario e so o ponteiro para ela.
@lru_cache(maxsize=1)
def versao_gravada_na_ancora() -> int:
    """A `BUSINESS_VERSION` que `COMMIT_DA_ANCORA` declarava, lida do BLOB daquele commit.

    UMA FONTE PARA AS TRES CENAS deste arquivo (os dois canarios de corrupcao e a fixture de
    regeneracao). Nenhuma delas deriva valor da constante de hoje.

    Uma unica linha do fonte daquele commit, achada pelo nome da constante: se ela sumir, mudar de nome
    ou aparecer duas vezes, isto ESTOURA pela assertiva em vez de devolver um numero plausivel --
    numero plausivel aqui seria pior que numero nenhum.

    Motivo esperado, se falhar: CLONE RASO (no CI, `fetch-depth: 0` ausente no checkout; localmente, um
    clone com `--depth`), ou historico reescrito. Nos dois casos a ancora some e a cena voltaria a ser
    sobre o head.
    """
    lido = subprocess.run(["git", "show", f"{COMMIT_DA_ANCORA}:src/safe_analytics/negocio.py"],
                          cwd=RAIZ, capture_output=True)
    assert lido.returncode == 0, (
        f"o fonte de `negocio.py` nao pode ser lido em {COMMIT_DA_ANCORA}. A causa mais provavel e "
        "CLONE RASO: no CI, `fetch-depth: 0` ausente no passo de checkout; localmente, um clone com "
        "`--depth`. O caminho do checkout NAO entra nesta mensagem, de proposito."
    )
    achadas = [linha for linha in golden.QUEBRA_DE_LINHA.split(lido.stdout.decode("utf-8"))
               if linha.startswith("BUSINESS_VERSION = ")]
    assert len(achadas) == 1, (
        f"{COMMIT_DA_ANCORA} tem {len(achadas)} linha(s) `BUSINESS_VERSION = `; a leitura da ancora "
        "ficou ambigua, e um numero plausivel aqui seria pior que numero nenhum"
    )
    return int(achadas[0].split("=", 1)[1].strip())


# ------------------------------------------------------------------------------------------------
# A GRADE (F): o texto de painel que `62c7703` produz, LITERAL CONGELADO, copiado de `doc["paineis"]`
# das seis bases do golden e anotado com o sha acima.
#
# O RECORTE DA GRADE E O QUE A PR D MIGRA, e ele e conferido por DERIVACAO em
# `test_a_grade_cobre_todo_painel_das_superficies_que_a_pr_migra`: paineis `n_*` (de
# `negocio._panel`/`indicator`), `v_*` (de `nivel.level_panels`) e o painel inline da conclusao de
# nivel (de `nivel.level_reading`). `p_*` (de `analysis.default_panels`) e `f_*` de `insights.py`
# FICAM FORA, declarados em `FORA_DA_GRADE` com motivo e contagem.
#
# `prefixo` NAO esta na grade: ele e a MOEDA (`R$`), que a PR D deixa como residuo declarado -- veja
# `tests/test_resumo_em_pseudo_idioma.py`.
GRADE: dict[str, dict[str, dict[str, str]]] = {
    'categorias': {
        'n_pedidos': {"titulo": 'Pedidos efetivos', "legenda": 'Quantidade de pedidos distintos no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'pedidos'},
        'n_vendas': {"titulo": 'Faturamento no período', "legenda": 'Soma de valor venda. É valor em dinheiro, não quantidade.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_ticket': {"titulo": 'Ticket médio por pedido', "legenda": 'Faturamento dividido pelo número de pedidos. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_clientes': {"titulo": 'Clientes', "legenda": 'Clientes distintos que compraram no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'clientes'},
        'n_recompra': {"titulo": 'Clientes que compraram mais de uma vez', "legenda": 'Percentual dos clientes com dois pedidos ou mais. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": '%'},
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_categoria': {"titulo": 'Faturamento por categoria (12 maiores, % do total)'},
        'n_abc': {"titulo": 'Curva ABC de categorias: % do faturamento por classe', "legenda": 'Classe A: itens que somam os primeiros 80% do faturamento. B: os 15% seguintes. C: os 5% finais.'},
        'n_pareto': {"titulo": 'Concentração do faturamento: % acumulado por % dos categorias', "legenda": 'Cada ponto mostra quanto do faturamento vem dos itens que mais vendem. Ex.: 20 no eixo e 80 na linha = 20% dos itens fazem 80% do faturamento.'},
        'n_rfm': {"titulo": 'Clientes por segmento de recência, frequência e valor (% dos clientes)', "legenda": 'Recente: o terço dos clientes que comprou por último. Alto valor: o terço que mais gastou. Fiel: duas compras ou mais. Recência em dias até o fim do período.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'negocio': {
        'n_pedidos': {"titulo": 'Pedidos efetivos', "legenda": 'Quantidade de pedidos distintos no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'pedidos'},
        'n_vendas': {"titulo": 'Faturamento no período', "legenda": 'Soma de valor venda. É valor em dinheiro, não quantidade.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_ticket': {"titulo": 'Ticket médio por pedido', "legenda": 'Faturamento dividido pelo número de pedidos. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_clientes': {"titulo": 'Clientes', "legenda": 'Clientes distintos que compraram no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'clientes'},
        'n_recompra': {"titulo": 'Clientes que compraram mais de uma vez', "legenda": 'Percentual dos clientes com dois pedidos ou mais. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": '%'},
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_categoria': {"titulo": 'Faturamento por categoria (12 maiores, % do total)'},
        'n_abc': {"titulo": 'Curva ABC de categorias: % do faturamento por classe', "legenda": 'Classe A: itens que somam os primeiros 80% do faturamento. B: os 15% seguintes. C: os 5% finais.'},
        'n_pareto': {"titulo": 'Concentração do faturamento: % acumulado por % dos categorias', "legenda": 'Cada ponto mostra quanto do faturamento vem dos itens que mais vendem. Ex.: 20 no eixo e 80 na linha = 20% dos itens fazem 80% do faturamento.'},
        'n_rfm': {"titulo": 'Clientes por segmento de recência, frequência e valor (% dos clientes)', "legenda": 'Recente: o terço dos clientes que comprou por último. Alto valor: o terço que mais gastou. Fiel: duas compras ou mais. Recência em dias até o fim do período.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'nivel': {
        'v_total': {"titulo": 'Total de municipio', "legenda": 'Valores do campo comum encontrados em pelo menos uma fonte.'},
        # O PAINEL INLINE DA CONCLUSAO DE NIVEL, de `nivel.level_reading`. O titulo carrega o NOME
        # TECNICO das duas colunas, e quem o troca pelo rotulo hoje e `relabel`, na leitura.
        'f_f05a22a6272f_0': {"titulo": 'Média de saude_gasto_media por faixa de escola_nota_media'},
    },
    'pequena': {
        'n_mensal': {"titulo": 'Pedidos por mês (meses completos)'},
    },
    'qualidade': {
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_correlacao': {"titulo": 'Correlação entre medidas: Spearman (-1 a 1)', "legenda": 'Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'vendas': {
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_correlacao': {"titulo": 'Correlação entre medidas: Spearman (-1 a 1)', "legenda": 'Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
}

# OS `v_*` DE `nivel.level_panels`, chamados DIRETAMENTE -- e a medida que corrige o plano.
#
# O plano dizia que depois da A2 a base `nivel` "traz os `v_*` de `nivel.level_panels` (7 titulos, 3
# legendas)" ao resumo. MEDIDO em `62c7703`: `level_panels` produz 7 paineis com 4 legendas, e
# `doc["paineis"]` da base do golden carrega SO O `v_total` -- `service.choose_focus` substitui o
# painel padrao pelos paineis do foco escolhido e guarda apenas os indicadores do padrao. Os outros
# seis `v_*` existem na funcao e nao chegam ao cofre daquela base. Por isso eles tem grade PROPRIA,
# medida por chamada direta, e nao pela analise construida.
GRADE_DE_LEVEL_PANELS: dict[str, dict[str, str]] = {
    'v_total': {"titulo": 'Total de municipio', "legenda": 'Valores do campo comum encontrados em pelo menos uma fonte.'},
    'v_cobertura': {"titulo": 'Cobertura de cada fonte (% dos valores de municipio)', "legenda": 'Uma fonte que não cobre um lugar deixa as colunas dela vazias nesse lugar. As relações usam só os lugares que as duas fontes cobrem.', "sufixo": '%'},
    'v_correlacao': {"titulo": 'O que anda junto entre as fontes: correlação de Spearman por municipio (-1 a 1)', "legenda": 'Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.'},
    'v_controle_uf': {"titulo": 'A relação continua dentro da mesma UF? Correlação geral e dentro do estado', "legenda": 'Dentro da UF, cada lugar é comparado só com os do próprio estado. Se a correlação cai perto de zero, a relação vinha da diferença entre estados, e não de algo que acontece em cada lugar.'},
    'v_ranking': {"titulo": 'Maiores valores de escola_nota_media (lugares com 30 registros ou mais)'},
    'v_uf_0': {"titulo": 'Mediana de escola_nota_media por municipio_uf'},
    'v_uf_1': {"titulo": 'Mediana de saude_gasto_media por municipio_uf'},
}

# O QUE FICA FORA DA GRADE, com a unidade e o caso que re-mede cada numero.
# A contagem e re-medida por `test_o_que_fica_fora_da_grade_tem_contagem_remedida`, na unidade
# "painel em `doc["paineis"]` das seis bases do golden".
FORA_DA_GRADE: dict[str, tuple[int, str]] = {
    "p_": (14, "paineis de `analysis.default_panels`: o painel padrao de base sem indicador de "
              "negocio. A superficie dele nao e a do passo 7 e nao ha decisao do dono sobre ela; "
              "sai no passo 8 ou 9, junto com o painel HTML e o pacote do Power BI."),
    "f_": (4, "paineis de foco de `insights.py` (o da base `nivel` e o UNICO que vem de "
              "`nivel.level_reading` e esta DENTRO da grade). O texto de foco e do RELATORIO "
              "COMPLETO e ja esta declarado fora do recorte em `tests/recorte_do_resumo.py`; sai no "
              "passo 8."),
}

CAMPOS_DA_GRADE = ("titulo", "legenda", "comparacao", "sufixo")

# A base cujo painel inline de conclusao de nivel entra na grade. Buscada por NOME na tabela do
# golden pelos casos, nunca por indice.
BASE_DE_NIVEL = "nivel"

# A base em que o canario de rotulo acende, e POR QUE ela. Medido nas seis: a sentinela so chega a
# uma folha da grade nas bases que tem `indicator("vendas", ...)` COM rotulo de coluna dentro da
# legenda (`negocio` e `categorias`, uma folha cada). Nas outras quatro ela e entregue ao produto
# dezenas de vezes e nao alcanca folha nenhuma, porque os titulos delas nao leem rotulo de coluna.
# `negocio` e a escolhida porque ela e a base que o historico do projeto ja nomeia para o regime de
# indicador de vendas (veja `tests/test_regeneracao_do_resumo.py`).
BASE_DO_CANARIO = "negocio"

# A CONTAGEM SAUDAVEL DO CANARIO, POR IGUALDADE. Medida em `62c7703`: a cena casa exatamente UMA
# folha da grade na base `negocio` -- a legenda de `n_vendas`, que e
# `f"Soma de {source}{freight_note}. É valor em dinheiro, não quantidade."` com
# `source = _lower(labels.get(roles["valor"], ...))` dentro. A unidade e FOLHA DA GRADE (par painel x
# campo), e nao entrega da sentinela: o produto recebe a sentinela 44 vezes nessa mesma cena, e
# contar entregas mediria o patch CARREGAR, nunca CASAR.
FOLHAS_DO_CANARIO = 1

SENTINELA = "ZZ-SENTINELA-DE-ROTULO-ZZ"



# ================================================================================================
# A CONSTRUCAO DAS SEIS ANALISES
# ================================================================================================

@pytest.fixture(scope="module")
def analises(tmp_path_factory):
    """As seis bases do golden construidas pelo caminho do produto. Cara: uma vez por modulo."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    raiz = tmp_path_factory.mktemp("painel")
    feitas: dict[str, dict] = {}
    servicos = []
    try:
        for base in golden.BASES:
            service, analise, _pasta = golden.construir_analise(raiz / base.nome, base)
            servicos.append(service)
            doc = service._load(analise)
            feitas[base.nome] = {"doc": doc, "id": analise, "service": service}
        yield feitas
    finally:
        for service in servicos:
            service.shutdown()
        patch.undo()


def _base_do_golden(nome: str) -> golden.Base:
    """A `Base` do golden por NOME, nunca por indice: base nova na frente trocaria a desta prova."""
    achada = next((base for base in golden.BASES if base.nome == nome), None)
    assert achada is not None, f"a base {nome!r} saiu da tabela do golden; esta prova perdeu a ancora"
    return achada


def _folhas(paineis: list[dict]) -> dict[str, dict[str, str]]:
    """Titulo, legenda, janela e unidade de cada painel, na forma da grade."""
    saida: dict[str, dict[str, str]] = {}
    for painel in paineis:
        visual = painel.get("visual") or {}
        item = {"titulo": painel.get("titulo")}
        for campo in ("legenda", "comparacao", "sufixo"):
            if visual.get(campo):
                item[campo] = visual[campo]
        saida[painel["id"]] = {chave: valor for chave, valor in item.items() if valor}
    return saida


def _ids_inline_do_nivel(doc: dict) -> set[str]:
    """Os paineis inline que `nivel.level_reading` poe nas conclusoes, DERIVADOS do proprio doc.

    Derivado e nao listado: o id de um painel de foco e digesto das colunas, e uma lista a mao aqui
    envelheceria em silencio no dia em que a base sintetica mudasse de coluna. A derivacao e: entre
    os focos ESCOLHIDOS, os de tipo `correlacao` -- que e o tipo que `level_reading` constroi -- e
    deles os paineis que de fato entraram em `doc["paineis"]`.
    """
    presentes = {painel["id"] for painel in doc["paineis"]}
    escolhidos = set(doc.get("focos_escolhidos") or [])
    return {painel["id"]
            for foco in doc.get("focos") or []
            if foco["id"] in escolhidos and foco.get("tipo") == "correlacao"
            for painel in foco.get("paineis") or []
            if painel["id"] in presentes}


# ================================================================================================
# GUARDAS DE PREMISSA -- elas vem primeiro, e cada uma diz O QUE ELA PEGA
# ================================================================================================

def test_a_ancora_da_grade_e_alcancavel_e_e_a_base_desta_pr():
    """GUARDA: a ancora tem de estar no historico, senao a grade nao descreve commit nenhum.

    O QUE ESTA GUARDA PEGA: ancora inalcancavel (clone raso, historico reescrito, branch recriada).
    O QUE ELA NAO PEGA, e quem pega: que o TEXTO da grade seja o daquele commit -- isso e a grade
    contra o produto, em `test_o_texto_de_painel_de_hoje_bate_com_a_grade_congelada`. Guarda de
    alcance nao e guarda de conteudo, e confundir as duas foi achado de auditoria em `c61044a`.

    Motivo esperado, se falhar: clone RASO (no CI, `fetch-depth: 0` ausente; localmente, `--depth`)
    ou rebase sobre historico reescrito. O caminho do checkout NAO entra nesta mensagem, de
    proposito -- o repositorio e publico.
    """
    raso = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=RAIZ,
                          check=True, capture_output=True).stdout.decode("utf-8").strip()
    assert raso == "false", (
        "o clone e RASO, entao a ancora da grade nao esta nele. No CI isso significa `fetch-depth: 0`"
        " ausente no passo de checkout; localmente, um clone com `--depth`."
    )
    ancestral = subprocess.run(["git", "merge-base", "--is-ancestor", COMMIT_DA_ANCORA, "HEAD"],
                               cwd=RAIZ)
    assert ancestral.returncode == 0, (
        f"{COMMIT_DA_ANCORA} nao e ancestral do head: a grade desta prova nao esta ancorada no "
        "historico desta branch."
    )


def test_a_grade_cobre_todo_painel_das_superficies_que_a_pr_migra(analises):
    """GUARDA DE VACUIDADE, por IGUALDADE DE CONJUNTO e nunca por contagem.

    Guarda escrita como relacao entre CONTAGENS so pega vacuidade total: ela toleraria perder metade
    do conjunto e nao olharia conteudo nenhum. Entao a afirmacao e de CONJUNTO, contra a derivacao
    feita aqui -- paineis `n_*`, `v_*` e os inline de nivel que de fato estao no cofre.

    E ELA PROVA A PROPRIA NAO-VACUIDADE: o lado derivado tambem e medido do produto, entao o tamanho
    dele e afirmado MAIOR QUE ZERO antes da comparacao. Sem isso, uma construcao que devolvesse zero
    painel faria `set() == set()` passar.

    O QUE ESTA GUARDA PEGA: painel novo numa superficie migrada que ninguem poe na grade, e painel
    da grade que sumiu do produto. O QUE ELA NAO PEGA: texto errado -- isso e o pino da grade.
    """
    for nome, feita in sorted(analises.items()):
        doc = feita["doc"]
        derivado = {painel["id"] for painel in doc["paineis"]
                    if painel["id"].startswith(("n_", "v_"))} | _ids_inline_do_nivel(doc)
        assert len(derivado) > 0, (
            f"{nome}: a construcao nao deixou painel nenhum das superficies que a PR D migra em "
            "`doc[\"paineis\"]`; sem isso a igualdade de conjunto abaixo seria `set() == set()`"
        )
        assert set(GRADE[nome]) == derivado, (
            f"{nome}: a grade e o produto divergem de CONJUNTO.\n"
            f"  so na grade  : {sorted(set(GRADE[nome]) - derivado)}\n"
            f"  so no produto: {sorted(derivado - set(GRADE[nome]))}"
        )


def test_a_grade_tem_folha_em_todos_os_quatro_campos(analises):
    """GUARDA DE VACUIDADE DO CAMPO: grade so de titulo deixaria legenda, janela e unidade sem pino.

    O QUE ESTA GUARDA PEGA: uma grade regravada que perdesse um campo inteiro -- ela continuaria
    passando contra o produto e o campo perdido ficaria sem testemunha. Por isso a afirmacao e que
    CADA um dos quatro campos aparece em pelo menos uma folha, com a contagem ao lado no erro.
    """
    por_campo = {campo: sum(1 for base in GRADE.values() for item in base.values() if campo in item)
                 for campo in CAMPOS_DA_GRADE}
    vazios = sorted(campo for campo, quantas in por_campo.items() if quantas == 0)
    assert not vazios, (
        f"campo(s) sem nenhuma folha na grade: {vazios}. Contagem por campo: {por_campo}"
    )


def test_o_que_fica_fora_da_grade_tem_contagem_remedida(analises):
    """DECLARACAO NUNCA MAIOR QUE A MEDIDA: todo numero de `FORA_DA_GRADE` e re-medido aqui.

    A unidade e PAINEL em `doc["paineis"]` das seis bases do golden, e o instrumento e este caso.
    Numero em prosa sem instrumento que o re-meca envelhece calado -- e a classe que ja custou caro
    neste repositorio.

    Motivo esperado, se falhar: uma base do golden passou a construir mais (ou menos) painel de
    `default_panels` ou de `insights`. Isso nao e defeito do produto: e a declaracao ficando velha, e
    o conserto e remedir e reescrever a contagem no mesmo commit.
    """
    inline = {nome: _ids_inline_do_nivel(feita["doc"]) for nome, feita in analises.items()}
    medido = {prefixo: sum(1 for nome, feita in analises.items()
                           for painel in feita["doc"]["paineis"]
                           if painel["id"].startswith(prefixo) and painel["id"] not in inline[nome])
              for prefixo in FORA_DA_GRADE}
    declarado = {prefixo: quantos for prefixo, (quantos, _motivo) in FORA_DA_GRADE.items()}
    assert medido == declarado, (
        f"o que fica fora da grade mudou de tamanho: medido {medido}, declarado {declarado}"
    )
    for prefixo, (_quantos, motivo) in sorted(FORA_DA_GRADE.items()):
        assert len(motivo) > 120, f"{prefixo}: motivo curto demais para ser declaracao"


# ================================================================================================
# (F) A GRADE CONTRA O PRODUTO
# ================================================================================================

def test_o_texto_de_painel_de_hoje_bate_com_a_grade_congelada(analises):
    """O EIXO (F): literal congelado de `62c7703` contra o que o produto constroi HOJE.

    Um lado e literal escrito a mao neste arquivo; o outro e `doc["paineis"]` do produto. Nenhum
    caminho da comparacao passa duas vezes pelo mesmo render, e por isso defeito no construtor de
    titulo nao se cancela entre os dois lados.

    Motivo esperado, se falhar: o texto de painel mudou. No commit que migra a superficie, isso
    significa que o portugues entregue mudou -- e ai o conserto e no produto, nunca na grade. O erro
    nomeia BASE, ID DO PAINEL e CAMPO.
    """
    diferentes: list[str] = []
    for nome, feita in sorted(analises.items()):
        atual = _folhas(feita["doc"]["paineis"])
        for painel_id, esperado in sorted(GRADE[nome].items()):
            achado = atual.get(painel_id, {})
            for campo in CAMPOS_DA_GRADE:
                if esperado.get(campo) != achado.get(campo):
                    diferentes.append(
                        f"  {nome}/{painel_id}.{campo}:\n"
                        f"    {COMMIT_DA_ANCORA}: {esperado.get(campo)!r}\n"
                        f"    hoje           : {achado.get(campo)!r}")
    assert not diferentes, (
        f"{len(diferentes)} folha(s) de texto de painel divergem da grade de {COMMIT_DA_ANCORA}:\n"
        + "\n".join(diferentes[:12])
    )


def test_os_paineis_de_level_panels_batem_com_a_grade_congelada(analises):
    """A GRADE DOS `v_*`, por CHAMADA DIRETA de `nivel.level_panels` com a base sintetica.

    Por chamada direta, e nao pela analise: `choose_focus` deixa so o `v_total` no cofre da base do
    golden, entao seis dos sete paineis desta superficie nao teriam testemunha nenhuma se a grade
    fosse so o que o cofre guarda. A correcao do plano esta escrita em `GRADE_DE_LEVEL_PANELS`.

    Motivo esperado, se falhar: o titulo ou a legenda de um painel de nivel mudou. O erro nomeia o id
    e o campo.
    """
    feita = analises[BASE_DE_NIVEL]
    doc = feita["doc"]
    perfil = doc["resultado"]["perfil"]
    paineis = nivel.level_panels(perfil, doc["fonte"]["nivel"], Service._labels(doc))
    atual = _folhas(paineis)
    assert set(atual) == set(GRADE_DE_LEVEL_PANELS), (
        "os paineis de `level_panels` divergem de CONJUNTO.\n"
        f"  so na grade  : {sorted(set(GRADE_DE_LEVEL_PANELS) - set(atual))}\n"
        f"  so no produto: {sorted(set(atual) - set(GRADE_DE_LEVEL_PANELS))}"
    )
    assert len(atual) > 0, "`level_panels` devolveu lista vazia; a comparacao seria de nada"
    diferentes = []
    for painel_id, esperado in sorted(GRADE_DE_LEVEL_PANELS.items()):
        for campo in CAMPOS_DA_GRADE:
            if esperado.get(campo) != atual[painel_id].get(campo):
                diferentes.append(f"  {painel_id}.{campo}:\n"
                                  f"    {COMMIT_DA_ANCORA}: {esperado.get(campo)!r}\n"
                                  f"    hoje           : {atual[painel_id].get(campo)!r}")
    assert not diferentes, (
        f"{len(diferentes)} folha(s) de `level_panels` divergem da grade de {COMMIT_DA_ANCORA}:\n"
        + "\n".join(diferentes[:12])
    )


# ================================================================================================
# O CANARIO DE CORRUPCAO, com contagem de acertos NO CAMINHO DO PRODUTO
# ================================================================================================

class _RotulosComSentinela(dict):
    """Dicionario de rotulos que devolve a SENTINELA e CONTA, DENTRO do metodo que o produto chama.

    O CONTADOR MORA AQUI, e nao no teste, e essa e a correcao do defeito da PR A2: la o teste
    incrementava o contador logo depois de instalar o patch, e `acertos > 0` virava tautologia que
    media o patch CARREGAR e nunca CASAR. Aqui quem incrementa e o `get`/`__getitem__` que a f-string
    do sitio de painel de fato executa.
    """

    entregas = 0

    def get(self, chave, padrao=None):  # noqa: D102
        if dict.__contains__(self, chave):
            _RotulosComSentinela.entregas += 1
            return SENTINELA
        return padrao

    def __getitem__(self, chave):  # noqa: D105
        if dict.__contains__(self, chave):
            _RotulosComSentinela.entregas += 1
            return SENTINELA
        return dict.__getitem__(self, chave)


def _cena_de_rotulo_corrompido(tmp_path, nome: str, alvo=None) -> dict:
    """Reconstroi os paineis de UMA base com o dicionario de rotulos corrompido, e conta as folhas.

    A CENA SO ACENDE COM A LEITURA MARCADA COMO DESATUALIZADA, e isto e MEDIDO e nao suposto: com
    `refresh` sozinho, `service._execute` nao enxerga a leitura como velha, `_update_business` nao e
    chamado, e a sentinela e entregue ao produto 20 vezes sem casar FOLHA NENHUMA. Esse verde seria
    lido como cobertura. Por isso `negocio["versao"]` e rebaixada antes da atualizacao.

    `alvo` e o conjunto de colunas que a cena corrompe; `None` corrompe todas as que o dicionario
    tem. A cena DEFORMADA passa um nome de coluna que nao existe no perfil, e o caso proprio dela
    afirma o zero.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    service, analise, _pasta = golden.construir_analise(tmp_path / nome, _base_do_golden(nome))
    try:
        original = Service._labels
        _RotulosComSentinela.entregas = 0

        def com_sentinela(doc):
            rotulos = original(doc)
            return _RotulosComSentinela(rotulos if alvo is None
                                        else {chave: valor for chave, valor in rotulos.items()
                                              if chave in alvo})

        patch.setattr(Service, "_labels", staticmethod(com_sentinela))
        velho = service._load(analise)
        # A VERSAO VEM DA ORIGEM, lida do blob de `COMMIT_DA_ANCORA`: a cena se declara a leitura
        # na forma daquele commit, entao e aquele commit quem diz qual versao ela gravava.
        # `BUSINESS_VERSION - 1` seria relativo e acompanharia a constante de hoje.
        velho["negocio"]["versao"] = versao_gravada_na_ancora()
        service._save(velho)
        service.refresh(analise)
        doc = service._load(analise)
        casadas = [f"{painel_id}.{campo}"
                   for painel_id, item in sorted(_folhas(doc["paineis"]).items())
                   for campo, valor in sorted(item.items())
                   if SENTINELA in str(valor)]
        return {"entregas": _RotulosComSentinela.entregas, "folhas": casadas}
    finally:
        service.shutdown()
        patch.undo()


def test_a_cena_de_corrupcao_casa_a_contagem_declarada_de_folhas(tmp_path):
    """O CANARIO: a cena tem de CASAR, e a contagem saudavel e pinada por IGUALDADE.

    `> 0` nao distingue "casou o que tinha de casar" de "casou alguma coisa", e e a contagem exata
    que torna o zero legivel. Medido em `62c7703`: UMA folha, a legenda de `n_vendas`.

    O QUE ESTE CANARIO PEGA: grade que nao observa o sitio -- se a comparacao de (F) nao enxergasse o
    que a f-string de painel le, corromper o rotulo nao mudaria folha nenhuma e este caso ficaria
    vermelho. O QUE ELE NAO PEGA: texto errado no produto; quem pega isso e a grade.

    Motivo esperado, se falhar: ou o sitio deixou de ler o rotulo de coluna pelo dicionario (e ai a
    cena precisa ser reescrita na forma nova, LENDO O SITIO), ou a atualizacao parou de reconstruir
    os paineis. A mensagem acusa A CENA, nunca o produto.
    """
    resultado = _cena_de_rotulo_corrompido(tmp_path, BASE_DO_CANARIO)
    assert len(resultado["folhas"]) == FOLHAS_DO_CANARIO, (
        f"A CENA, e nao o produto: ela casou {len(resultado['folhas'])} folha(s) da grade na base "
        f"{BASE_DO_CANARIO!r} e esta declarada {FOLHAS_DO_CANARIO}. Folhas casadas: "
        f"{resultado['folhas']}. A sentinela foi entregue {resultado['entregas']} vez(es) ao "
        "produto -- entrega NAO e acerto, e contar entrega mediria o patch carregar e nunca casar."
    )
    assert resultado["entregas"] > len(resultado["folhas"]), (
        "A CENA: a sentinela foi entregue menos vezes do que casou folha, o que e impossivel; o "
        "contador do caminho do produto parou de contar"
    )


def test_a_cena_deformada_nao_casa_folha_nenhuma(tmp_path):
    """A CENA DEFORMADA E CASO PROPRIO, e ele AFIRMA O ZERO.

    Sem este caso, "a cena casa uma folha" seria um numero sem referencia: nao haveria nada dizendo
    que uma cena escrita na forma ERRADA casa zero. Foi uma cena na forma errada -- escrita sobre a
    forma percentual enquanto o sitio usava a forma numero -- que ficou verde na PR A1.

    A deformacao e a que a A1 cometeu sem querer: corromper um nome que o sitio nao le. O alvo e uma
    coluna que nao existe no perfil de base nenhuma.

    Motivo esperado, se falhar: a cena deformada passou a casar, o que significa que o produto
    comecou a ler rotulo de uma coluna inexistente -- ou que o alvo deixou de ser inexistente.
    """
    resultado = _cena_de_rotulo_corrompido(tmp_path, BASE_DO_CANARIO,
                                           alvo={"coluna_que_nao_existe_no_perfil"})
    assert resultado["folhas"] == [], (
        f"A CENA deformada casou {resultado['folhas']}; ela deveria casar zero, e e esse zero que "
        f"torna a contagem de {FOLHAS_DO_CANARIO} legivel"
    )
    assert resultado["entregas"] == 0, (
        f"A CENA deformada entregou a sentinela {resultado['entregas']} vez(es): o alvo deixou de "
        "ser uma coluna inexistente, e a deformacao nao e mais a deformacao escrita"
    )


# ================================================================================================
# A INVERSAO (ii): o que o commit do conserto passou a afirmar, no lugar da caracterizacao
# ================================================================================================
#
# Cada caso abaixo substituiu, no MESMO commit que mudou o produto, uma caracterizacao que dizia o
# contrario. Os quatro pares, para ninguem procurar a caracterizacao que sumiu:
#
#   `painel.get("mensagens") is None` em todo painel  ->  todo painel das superficies migradas TEM
#                                                         irmao, com o conjunto derivado por `ast`
#   `level_panels` sem `idioma`                       ->  `level_panels` recebe `idioma`
#   `report` sem `_texto_do_tema`                      ->  o tema resolve por idioma nos dois ramos
#   `marca.assinatura` fora do catalogo                ->  a assinatura sai por `t`, com `SIGNATURE`
#                                                         congelado por igualdade

# As duas contagens do recorte de `negocio.py`, DERIVADAS por `ast` e pinadas por igualdade.
# Confirmadas em `62c7703`: 9 chamadas a `indicator()` e 14 chamadas diretas a `_panel()`. A 15a
# ocorrencia de `_panel(` e a chamada que o proprio `indicator()` faz por dentro, e ela NAO e contada
# duas vezes -- a derivacao so conta chamada cujo primeiro argumento e literal de texto, e a de dentro
# passa a variavel `key`.
CHAMADAS_DE_INDICADOR = 9
CHAMADAS_DIRETAS_DE_PAINEL = 14


def _chaves_de_painel_do_fonte() -> dict[str, set[str]]:
    """As chaves de painel que `negocio.py` constroi, DERIVADAS do fonte por `ast`.

    Por `ast` e nao por lista a mao: painel novo entra sozinho na derivacao e reprova a declaracao ate
    alguem a reescrever. Lista a mao envelhece calada, que e a classe de defeito que esta serie ja
    pagou mais de uma vez.
    """
    import ast as _ast

    arvore = _ast.parse((RAIZ / "src" / "safe_analytics" / "negocio.py").read_text(encoding="utf-8"))
    achadas: dict[str, set[str]] = {"indicator": set(), "_panel": set()}
    for no in _ast.walk(arvore):
        if not isinstance(no, _ast.Call) or not isinstance(no.func, _ast.Name):
            continue
        if no.func.id not in achadas or not no.args:
            continue
        primeiro = no.args[0]
        if isinstance(primeiro, _ast.Constant) and isinstance(primeiro.value, str):
            achadas[no.func.id].add(primeiro.value)
    return achadas


def test_as_chamadas_de_painel_do_fonte_batem_com_a_contagem_declarada():
    """GUARDA DE PREMISSA DA DERIVACAO: `ast` que pare de achar deixaria o caso seguinte vazio.

    O QUE ESTA GUARDA PEGA: a derivacao por `ast` deixando de enxergar os sitios -- um rename de
    `_panel`/`indicator`, ou a chave deixando de ser literal. Sem ela, o conjunto derivado viria vazio
    e "todo painel tem irmao" ficaria verde por nao haver painel nenhum na conta.
    O QUE ELA NAO PEGA: painel sem irmao; quem pega isso e o caso seguinte.

    Motivo esperado, se falhar: um painel novo entrou (ou saiu) de `negocio.build_panels`. Remeca e
    reescreva as duas contagens no mesmo commit.
    """
    achadas = _chaves_de_painel_do_fonte()
    medido = {"indicator": len(achadas["indicator"]), "_panel": len(achadas["_panel"])}
    declarado = {"indicator": CHAMADAS_DE_INDICADOR, "_panel": CHAMADAS_DIRETAS_DE_PAINEL}
    assert medido == declarado, (
        f"as chamadas de painel de `negocio.py` mudaram: medido {medido}, declarado {declarado}.\n"
        f"  `indicator()`: {sorted(achadas['indicator'])}\n"
        f"  `_panel()`   : {sorted(achadas['_panel'])}"
    )


def test_todo_painel_das_superficies_migradas_tem_irmao_mensagens(analises):
    """A INVERSAO DE (i): todo painel migrado tem irmao para `titulo` e para o que existir ao lado.

    No commit anterior esta linha dizia `painel.get("mensagens") is None` em TODO painel. Agora ela
    diz que o irmao existe, com `titulo` sempre e com `legenda`, `comparacao` e `sufixo` sempre que o
    campo correspondente de `visual` existir -- e que ele RENDERIZA exatamente o texto gravado, que e
    a propriedade que impede o cofre de guardar um texto e a leitura de produzir outro.

    O CONJUNTO VEM DA DERIVACAO POR `ast` (as chaves que `negocio.py` constroi) somada aos `v_*` e ao
    painel inline de nivel, e nao da grade: a grade e literal congelado, e usar o congelado como
    universo faria a prova medir a propria grade.

    `prefixo` fica DE FORA por regra: ele e a moeda, declarada como residuo.

    Motivo esperado, se falhar: um painel das superficies migradas ficou sem irmao, ou o irmao nao
    reproduz o texto gravado. O segundo e o pior: a tela leria um texto e o resumo imprimiria outro.
    """
    do_fonte = {f"n_{chave}" for chaves in _chaves_de_painel_do_fonte().values() for chave in chaves}
    sem_irmao: list[str] = []
    divergentes: list[str] = []
    conferidos = 0
    for nome, feita in sorted(analises.items()):
        doc = feita["doc"]
        rotulos = Service._labels(doc)
        no_recorte = [painel for painel in doc["paineis"]
                      if painel["id"] in do_fonte or painel["id"].startswith("v_")
                      or painel["id"] in _ids_inline_do_nivel(doc)]
        for painel in no_recorte:
            irmao = painel.get("mensagens") or {}
            visual = painel.get("visual") or {}
            esperados = ["titulo"] + [campo for campo in ("legenda", "comparacao", "sufixo")
                                      if visual.get(campo)
                                      and visual[campo] not in SIMBOLOS_SEM_IRMAO]
            for campo in esperados:
                if campo not in irmao:
                    sem_irmao.append(f"{nome}/{painel['id']}.{campo}")
                    continue
                conferidos += 1
                gravado = painel["titulo"] if campo == "titulo" else visual[campo]
                # A RESOLUCAO DE `col_*` NO TEXTO GRAVADO E ASSIMETRICA, e a assimetria e do PRODUTO e
                # nao deste teste. `negocio._panel` recebe `rotulos=labels` e grava o ROTULO ("Soma de
                # valor venda."); `nivel` nao passa rotulo nenhum e grava o NOME TECNICO ("Média de
                # saude_gasto_media por faixa de escola_nota_media"), porque e `relabel` quem o troca na
                # leitura daquela superficie. As duas reproduzem o que `62c7703` gravava, que e o aceite;
                # o prefixo do id diz qual e qual porque e o PROPRIO CONSTRUTOR quem o escreve
                # (`negocio._panel` sempre `n_<chave>`, `nivel.level_panels` sempre `v_*`).
                de_negocio = painel["id"].startswith("n_")
                lido = mensagens.render(irmao[campo], mensagens.IDIOMA_PADRAO,
                                        rotulos=rotulos if de_negocio else None)
                if lido != gravado:
                    divergentes.append(f"  {nome}/{painel['id']}.{campo}:\n"
                                       f"    gravado : {gravado!r}\n"
                                       f"    do irmao: {lido!r}")
    # A NAO-VACUIDADE VEM PRIMEIRO, por igualdade: com zero folha conferida as duas listas abaixo
    # estariam vazias e as duas assertivas passariam sem ter comparado nada.
    assert conferidos + len(sem_irmao) == FOLHAS_COM_IRMAO, (
        f"o irmao foi procurado em {conferidos + len(sem_irmao)} folha(s) e esta declarado "
        f"{FOLHAS_COM_IRMAO}; sem esta igualdade as duas listas abaixo poderiam estar vazias por nao "
        "haver o que conferir"
    )
    assert sem_irmao == [], f"painel(eis) sem irmao `mensagens`: {sem_irmao}"
    assert divergentes == [], (
        "o irmao `mensagens` nao reproduz o texto GRAVADO:\n" + "\n".join(divergentes[:10])
    )


# OS SIMBOLOS QUE NAO GANHAM IRMAO, declarados. `%` e simbolo e nao texto: ele e o mesmo nos dois
# idiomas, e `report._change_cell` o LE para decidir se a variacao e em pontos percentuais
# (`visual.get("sufixo") == "%"`). Poe-lo no catalogo nao traduziria nada e poria uma decisao de
# comportamento atras de uma chave de texto. E a mesma classe da MOEDA (`prefixo`), que tambem fica
# como residuo declarado -- veja `tests/test_resumo_em_pseudo_idioma.py`.
SIMBOLOS_SEM_IRMAO = ("%",)

# Quantas folhas (par painel x campo) carregam irmao nas seis bases, medido no commit do conserto.
# Unidade: folha conferida. Re-medido por `test_todo_painel_das_superficies_migradas_tem_irmao_mensagens`.
FOLHAS_COM_IRMAO = 68


def test_o_col_so_carrega_nome_de_coluna_que_existe_no_perfil(analises):
    """(P4) PARA O PREFIXO NOVO: `col_*` so aceita nome de coluna que esta no perfil da analise.

    A REGRA TEM DUAS METADES, em dois instrumentos, e cada uma pega uma coisa:
      - a FORMA (minuscula, digito e `_`, sem acento) e cobrada por `_args_fora_da_regra`, em
        `tests/test_frases_do_resumo.py`, que e onde (P4) mora;
      - a EXISTENCIA no perfil e cobrada AQUI, porque so aqui ha perfil. Atribuir a uma das duas a
        suficiencia da outra seria a confusao de instrumento que a auditoria de `c61044a` achou.

    Motivo esperado, se falhar: um `col_*` passou a carregar rotulo humanizado em vez do nome cru da
    coluna -- e ai o cofre guardaria o portugues de quem gravou dentro do `args`, que e o defeito que
    o prefixo existe para fechar.
    """
    fora: list[str] = []
    conferidos = 0
    for nome, feita in sorted(analises.items()):
        doc = feita["doc"]
        colunas = {c["nome"] for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
        for painel in doc["paineis"]:
            for campo, spec in sorted((painel.get("mensagens") or {}).items()):
                for arg, valor in mensagens.folhas_da_especificacao(spec):
                    if not arg.startswith(mensagens.PREFIXO_DE_COLUNA):
                        continue
                    conferidos += 1
                    if valor not in colunas:
                        fora.append(f"{nome}/{painel['id']}.{campo}.{arg} = {valor!r}")
    assert conferidos == FOLHAS_COM_COLUNA, (
        f"o perfil foi conferido em {conferidos} folha(s) `col_*` e esta declarado "
        f"{FOLHAS_COM_COLUNA}; sem esta igualdade a lista abaixo poderia estar vazia por vacuidade"
    )
    assert fora == [], f"`col_*` com valor que nao e coluna do perfil: {fora}"


# Quantas folhas `col_*` as seis bases gravam, medido no commit do conserto. Unidade: par (painel,
# argumento). Re-medido por `test_o_col_so_carrega_nome_de_coluna_que_existe_no_perfil`.
FOLHAS_COM_COLUNA = 4


# Quantas chamadas a `level_labels` o corpo de `level_panels` faz. Unidade: chamada. Re-medido por
# `test_level_panels_recebe_idioma`, que e tambem quem afirma que todas elas passam `idioma`.
CHAMADAS_DE_LEVEL_LABELS = 2


def test_level_panels_recebe_idioma():
    """A INVERSAO DE (C4): `level_panels` passou a receber `idioma`, e quem o deu foi ESTA PR.

    A PR A2 deu idioma a `level_labels`, nao a esta. No commit anterior esta linha afirmava a
    AUSENCIA do parametro.

    Motivo esperado, se falhar: o parametro saiu, ou mudou de nome. Sem ele, as chamadas a
    `level_labels` de dentro de `level_panels` -- `CHAMADAS_DE_LEVEL_LABELS` delas -- voltariam a cair
    no portugues CALADO.

    A FRASE CITA A CONSTANTE em vez de repetir o numero, e isso e conserto da auditoria da PR #21: ela
    dizia "as tres chamadas" dez linhas acima do proprio caso afirmar DUAS por igualdade sobre a
    derivacao por `ast`. Numero repetido em prosa envelhece sozinho; numero citado pelo nome da
    constante que o re-mede, nao.
    """
    parametros = tuple(inspect.signature(nivel.level_panels).parameters)
    assert parametros == ("profile", "nivel", "labels", "idioma"), (
        f"a assinatura de `level_panels` e {parametros}"
    )
    # E O PARAMETRO TEM CONSUMIDOR, que e a outra metade: parametro aceito e ignorado seria pior que
    # parametro ausente -- ele faria a chamada parecer correta. A conferencia e por `ast` sobre o corpo
    # da funcao, e nao por busca de texto: o consumidor e uma CHAMADA, e chamada se deriva.
    import ast as _ast
    import textwrap

    corpo = _ast.parse(textwrap.dedent(inspect.getsource(nivel.level_panels)))
    chamadas = [no for no in _ast.walk(corpo)
                if isinstance(no, _ast.Call) and isinstance(no.func, _ast.Name)
                and no.func.id == "level_labels"]
    assert len(chamadas) == CHAMADAS_DE_LEVEL_LABELS, (
        f"`level_panels` faz {len(chamadas)} chamada(s) a `level_labels` e estao declaradas "
        f"{CHAMADAS_DE_LEVEL_LABELS}; sem esta igualdade a afirmacao abaixo poderia passar por nao "
        "haver chamada nenhuma"
    )
    sem_idioma = [no.lineno for no in chamadas
                  if not any(isinstance(arg, _ast.Name) and arg.id == "idioma" for arg in no.args)
                  and not any(palavra.arg == "idioma" for palavra in no.keywords)]
    assert sem_idioma == [], (
        f"chamada(s) a `level_labels` sem `idioma`: o parametro viraria peso morto, e peso morto e "
        f"porta de tras. Linha(s) relativa(s) ao inicio da funcao: {sem_idioma}"
    )


def test_a_assinatura_sai_por_chave_de_catalogo_e_a_constante_fica_congelada():
    """A INVERSAO DE (q3): a assinatura e `marca.assinatura`, com `SIGNATURE` congelado por igualdade.

    TRES AFIRMACOES, e cada uma pega uma coisa diferente:
      - a IGUALDADE entre `brand.SIGNATURE` e a chave renderizada em portugues: ela e o que impede as
        duas fontes de divergirem, e e o mesmo desenho de `rotulos_auditoria.ENUMS` <-> `enum.*`;
      - `report.py` nao cita mais a CONSTANTE: enquanto ela estiver escrita la, o sitio imprime
        portugues em qualquer idioma e a igualdade acima nao percebe;
      - `audit_report.py` CONTINUA citando a constante: o dossie e segunda superficie, declarada fora
        deste passo, e "declarado" sem caso vira esquecimento.

    Motivo esperado, se falhar: a constante divergiu do catalogo, um sitio de `report` voltou a
    constante, ou o dossie foi traduzido por acidente.
    """
    assert brand.SIGNATURE == mensagens.t("marca.assinatura", mensagens.IDIOMA_PADRAO,
                                          dado_produto=brand.NAME), (
        "`brand.SIGNATURE` divergiu de `marca.assinatura`; as duas formas da assinatura tem de dizer "
        "a mesma coisa em portugues"
    )
    fonte_do_report = (RAIZ / "src" / "safe_analytics" / "report.py").read_text(encoding="utf-8")
    assert "SIGNATURE" not in fonte_do_report, (
        "`report.py` voltou a citar `SIGNATURE`: o sitio imprimiria portugues em qualquer idioma"
    )
    assert 'marca.assinatura' in fonte_do_report, "`report.py` nao cita a chave da assinatura"
    fonte_do_dossie = (RAIZ / "src" / "safe_analytics" / "audit_report.py").read_text(encoding="utf-8")
    assert "SIGNATURE" in fonte_do_dossie, (
        "`audit_report.py` deixou de citar `SIGNATURE`: o dossie e segunda superficie e esta "
        "declarado fora deste passo -- se ele foi migrado, a declaracao e que esta velha"
    )

# ================================================================================================
# (q4) A PROVA DE REGENERACAO: ela prende ORIGEM, e NAO era
# ================================================================================================
#
# O QUE ELA PRENDE, dito em voz alta para ninguem a apagar por redundancia que nao existe: a GRADE
# acima e `PAINEL_MEDIDO` prendem uma ERA (o texto nao mudou desde `62c7703`); esta prova prende uma
# ORIGEM (uma analise GRAVADA na forma de `62c7703` foi REGERADA sob a versao nova e o painel que o
# leitor ve continua o mesmo byte a byte). Defeito que so aparece na reescrita atravessa a grade.
#
# A ANCORA E `62c7703`, UMA POR BASE, AS SEIS. Ela NAO e `81b789b`: aquele commit nao alcanca nem a
# base de cruzamento (a PR A2 a criou) nem a versao 10 das regras de negocio, e e justamente este
# aceite que a PR A1 custou duas rodadas para deixar de pe.
#
# O QUE A ATUALIZACAO RECONSTROI, MEDIDO E NAO SUPOSTO (a medida que o plano mandava fazer no commit
# 1, com o comando e o resultado no corpo da PR): o fluxo de atualizacao reconstroi `doc["paineis"]`
# SO PARA OS PAINEIS DE `negocio.build_panels` (`n_*`). Medido corrompendo todo titulo e toda legenda
# no cofre, rebaixando `negocio["versao"]` e chamando `service.refresh`: na base `negocio` voltaram
# os 11 `n_*` e o `f_*` ficou com a sentinela; na `pequena` voltou so o `n_mensal` e os sete `p_*`
# ficaram; na `nivel` NAO VOLTOU NENHUM -- `_update_level` nao reconstroi painel.
#
# A CONSEQUENCIA JA ESTAVA DITADA: reconstroi, entao a prova de regeneracao ENTRA. Ela entra no
# escopo em que a reconstrucao acontece (`n_*`), e para `v_*` e para o painel inline de nivel vale a
# prova de LEITURA pela porta de tras, declarada em `SEM_REGENERACAO` com a contagem ao lado.

# A VISTA DE LEITURA de `62c7703`: o painel como `service._readable` o entrega, LITERAL CONGELADO.
# Ela e DIFERENTE da `GRADE` de proposito -- a vista passa por `relabel`, e e por isso que o titulo
# inline da conclusao de nivel aparece aqui com o rotulo da coluna no lugar do nome tecnico.
GRADE_RENDERIZADA = {
    'categorias': {
        'n_pedidos': {"titulo": 'Pedidos efetivos', "legenda": 'Quantidade de pedidos distintos no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'pedidos'},
        'n_vendas': {"titulo": 'Faturamento no período', "legenda": 'Soma de valor venda. É valor em dinheiro, não quantidade.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_ticket': {"titulo": 'Ticket médio por pedido', "legenda": 'Faturamento dividido pelo número de pedidos. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_clientes': {"titulo": 'Clientes', "legenda": 'Clientes distintos que compraram no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'clientes'},
        'n_recompra': {"titulo": 'Clientes que compraram mais de uma vez', "legenda": 'Percentual dos clientes com dois pedidos ou mais. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": '%'},
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_categoria': {"titulo": 'Faturamento por categoria (12 maiores, % do total)'},
        'n_abc': {"titulo": 'Curva ABC de categorias: % do faturamento por classe', "legenda": 'Classe A: itens que somam os primeiros 80% do faturamento. B: os 15% seguintes. C: os 5% finais.'},
        'n_pareto': {"titulo": 'Concentração do faturamento: % acumulado por % dos categorias', "legenda": 'Cada ponto mostra quanto do faturamento vem dos itens que mais vendem. Ex.: 20 no eixo e 80 na linha = 20% dos itens fazem 80% do faturamento.'},
        'n_rfm': {"titulo": 'Clientes por segmento de recência, frequência e valor (% dos clientes)', "legenda": 'Recente: o terço dos clientes que comprou por último. Alto valor: o terço que mais gastou. Fiel: duas compras ou mais. Recência em dias até o fim do período.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'negocio': {
        'n_pedidos': {"titulo": 'Pedidos efetivos', "legenda": 'Quantidade de pedidos distintos no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'pedidos'},
        'n_vendas': {"titulo": 'Faturamento no período', "legenda": 'Soma de valor venda. É valor em dinheiro, não quantidade.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_ticket': {"titulo": 'Ticket médio por pedido', "legenda": 'Faturamento dividido pelo número de pedidos. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025'},
        'n_clientes': {"titulo": 'Clientes', "legenda": 'Clientes distintos que compraram no período.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": 'clientes'},
        'n_recompra': {"titulo": 'Clientes que compraram mais de uma vez', "legenda": 'Percentual dos clientes com dois pedidos ou mais. A margem de erro (95%) mostra quanto o número pode variar só pelo acaso.', "comparacao": 'out a dez/2026 contra out a dez/2025', "sufixo": '%'},
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_categoria': {"titulo": 'Faturamento por categoria (12 maiores, % do total)'},
        'n_abc': {"titulo": 'Curva ABC de categorias: % do faturamento por classe', "legenda": 'Classe A: itens que somam os primeiros 80% do faturamento. B: os 15% seguintes. C: os 5% finais.'},
        'n_pareto': {"titulo": 'Concentração do faturamento: % acumulado por % dos categorias', "legenda": 'Cada ponto mostra quanto do faturamento vem dos itens que mais vendem. Ex.: 20 no eixo e 80 na linha = 20% dos itens fazem 80% do faturamento.'},
        'n_rfm': {"titulo": 'Clientes por segmento de recência, frequência e valor (% dos clientes)', "legenda": 'Recente: o terço dos clientes que comprou por último. Alto valor: o terço que mais gastou. Fiel: duas compras ou mais. Recência em dias até o fim do período.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'nivel': {
        'v_total': {"titulo": 'Total de municipio', "legenda": 'Valores do campo comum encontrados em pelo menos uma fonte.'},
        'f_f05a22a6272f_0': {"titulo": 'Média de gasto (saude) por faixa de média de nota (escola)'},
    },
    'pequena': {
        'n_mensal': {"titulo": 'Pedidos por mês (meses completos)'},
    },
    'qualidade': {
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_correlacao': {"titulo": 'Correlação entre medidas: Spearman (-1 a 1)', "legenda": 'Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
    'vendas': {
        'n_mensal': {"titulo": 'Faturamento (R$) por mês (meses completos)'},
        'n_correlacao': {"titulo": 'Correlação entre medidas: Spearman (-1 a 1)', "legenda": 'Perto de 1 ou -1, as medidas andam juntas. Perto de 0, não há relação. Correlação não prova causa.'},
        'n_projecao': {"titulo": 'Faturamento (R$): realizado e projeção dos próximos 3 meses', "legenda": 'Tendência linear dos últimos meses completos. A faixa mostra onde o valor deve ficar em 95% dos casos, se o ritmo continuar. Não considera sazonalidade nem eventos futuros.'},
    },
}


# O QUE NAO E REGENERADO, declarado com a unidade e o caso que o re-mede. Unidade: painel em
# `doc["paineis"]` das seis bases. Re-medido por
# `test_a_atualizacao_reconstroi_so_os_paineis_de_negocio`.
SEM_REGENERACAO = (
    "os paineis `v_*` de `nivel.level_panels`, o painel inline da conclusao de nivel e os `p_*`/`f_*` "
    "de `analysis.default_panels` e `insights.py`: `service._execute` chama `_update_level` para base "
    "de cruzamento, e ele nao reconstroi painel nenhum; `default_panels` e os paineis de foco so sao "
    "montados na criacao e na troca de foco. Para eles vale a prova de LEITURA pela porta de tras -- "
    "painel sem irmao imprime o gravado --, e nao a de regeneracao."
)

# O titulo que o ANALISTA escreveu, para a prova de que texto autoral continua por cima e NAO e
# traduzido. Sem acento e sem palavra do catalogo, de proposito: assim ele nao pode ser confundido
# com nada que o produto saiba escrever.
TITULO_DO_ANALISTA = "Titulo escrito pelo analista ZZ"

# O total de paineis que a atualizacao reconstroi nas seis bases, medido em `62c7703`. Unidade:
# painel `n_*` em `doc["paineis"]`. Re-medido por
# `test_a_atualizacao_reconstroi_so_os_paineis_de_negocio`.
PAINEIS_RECONSTRUIDOS_TOTAL = 29

# Quantas FOLHAS (par painel x campo) a prova de regeneracao compara, medido em `62c7703`. Unidade:
# folha comparada, somando os quatro campos de cada painel reconstruido que nao e o do analista.
# Re-medido por `test_o_painel_regerado_e_identico_ao_da_ancora`.
FOLHAS_COMPARADAS_NA_REGENERACAO = 96


@pytest.fixture(scope="module")
def regeneradas(tmp_path_factory):
    """As seis bases postas na forma de `62c7703` e REGERADAS sob a versao nova. Cara: uma por modulo.

    Tres coisas fazem a cena, e as tres sao necessarias:

      1. TODO titulo e TODA legenda do cofre viram SENTINELA. E isto que torna a reconstrucao
         MEDIVEL: sem a sentinela, painel reconstruido e painel intocado tem a mesma cara, e a
         comparacao com a vista congelada ficaria verde sem haver regeneracao nenhuma.
      2. `negocio["versao"]` e rebaixada, que e o que faz `service._execute` enxergar a leitura como
         desatualizada e chamar `_update_business`.
      3. UM painel de cada base ganha titulo do ANALISTA em `textos.painel`, para a prova de que o
         autoral vale por cima.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    raiz = tmp_path_factory.mktemp("regeneracao-de-painel")
    feitas: dict[str, dict] = {}
    servicos = []
    try:
        for base in golden.BASES:
            service, analise, _pasta = golden.construir_analise(raiz / base.nome, base)
            servicos.append(service)
            doc = service._load(analise)
            antes = _folhas(doc["paineis"])
            editado = sorted(GRADE[base.nome])[0]
            for painel in doc["paineis"]:
                painel["titulo"] = SENTINELA
                if (painel.get("visual") or {}).get("legenda"):
                    painel["visual"]["legenda"] = SENTINELA
            doc.setdefault("textos", {}).setdefault("painel", {})[editado] = {
                "titulo": TITULO_DO_ANALISTA,
                "versao": (doc.get("resultado") or {}).get("versao"),
            }
            # A VERSAO VEM DA ORIGEM: o que `COMMIT_DA_ANCORA` GRAVAVA, lido do blob. Com
            # `BUSINESS_VERSION - 1` a cena declarava 11 -- a versao de `d7c797c` -- e a
            # mutacao da constante sobrevivia; veja `versao_gravada_na_ancora`.
            doc["negocio"]["versao"] = versao_gravada_na_ancora()
            service._save(doc)
            service.refresh(analise)
            depois = service._load(analise)
            feitas[base.nome] = {
                "antes": antes,
                "gravado": _folhas(depois["paineis"]),
                "vista": _folhas(Service._readable(depois)["paineis"]),
                "editado": editado,
                "versao": depois["negocio"]["versao"],
            }
        yield feitas
    finally:
        for service in servicos:
            service.shutdown()
        patch.undo()


def test_a_cena_de_regeneracao_esta_mesmo_na_forma_anterior(regeneradas):
    """GUARDA DE PREMISSA, e ela vem primeiro: cena que nao esta na forma anterior prova nada.

    O QUE ESTA GUARDA PEGA: a versao nao foi rebaixada, ou a sentinela nao entrou no cofre -- nos
    dois casos a comparacao abaixo seria entre o painel de hoje e o painel de hoje, e ficaria verde
    sem haver regeneracao nenhuma. E a forma mais barata de uma prova de regeneracao mentir.

    Motivo esperado, se falhar: `negocio` deixou de carregar o campo `versao`, ou a atualizacao parou
    de subi-lo.
    """
    for nome, feita in sorted(regeneradas.items()):
        assert feita["versao"] == negocio.BUSINESS_VERSION, (
            f"{nome}: `negocio` continuou na versao {feita['versao']}; a atualizacao nao regenerou a "
            "leitura e esta prova nao mediu regeneracao nenhuma"
        )
        assert len(feita["antes"]) > 0, (
            f"{nome}: a construcao nao deixou painel nenhum; a comparacao seria de nada"
        )


def test_a_atualizacao_reconstroi_so_os_paineis_de_negocio(regeneradas):
    """A MEDIDA DITADA: QUAIS paineis o fluxo de atualizacao reconstroi, por ORIGEM.

    O plano pedia uma resposta binaria ("reconstroi" ou "nao reconstroi"). MEDIDO, a resposta e por
    ORIGEM: reconstroi os `n_*` de `negocio.build_panels` e NAO reconstroi os `v_*`, `p_*` nem `f_*`.
    A divergencia esta no corpo da PR como achado; ela nao foi ajustada para bater.

    O lado direito e DERIVADO da propria construcao (os ids `n_*` que estao no cofre), e nao uma
    lista a mao -- e o tamanho dele e afirmado por IGUALDADE antes de qualquer conclusao, senao a
    comparacao poderia ser entre seis conjuntos vazios.

    O QUE ESTE CASO PEGA: a reconstrucao mudando de escopo -- se um dia `_update_level` passar a
    reconstruir painel, ou se `_update_business` parar de reconstruir, este pino reprova nomeando a
    base. O QUE ELE NAO PEGA: texto errado no painel reconstruido; quem pega isso e o caso seguinte.
    """
    medido: dict[str, set[str]] = {}
    derivado: dict[str, set[str]] = {}
    for nome, feita in sorted(regeneradas.items()):
        medido[nome] = {painel_id for painel_id, item in feita["gravado"].items()
                        if item.get("titulo") != SENTINELA}
        derivado[nome] = {painel_id for painel_id in feita["antes"] if painel_id.startswith("n_")}
    total = sum(len(ids) for ids in derivado.values())
    assert total == PAINEIS_RECONSTRUIDOS_TOTAL, (
        f"as seis bases reconstruiram {total} painel(eis) e estao declaradas "
        f"{PAINEIS_RECONSTRUIDOS_TOTAL}; sem esta igualdade a comparacao abaixo poderia ser entre "
        "seis conjuntos vazios"
    )
    assert medido == derivado, (
        "o escopo da reconstrucao mudou.\n"
        + "".join(f"  {nome}:\n    reconstruidos : {sorted(medido[nome])}\n"
                  f"    `n_*` no cofre: {sorted(derivado[nome])}\n" for nome in sorted(medido))
    )
    assert len(SEM_REGENERACAO) > 200


def test_o_painel_regerado_e_identico_ao_da_ancora(regeneradas):
    """O EIXO (q4): a vista de leitura do painel REGERADO contra a vista congelada de `62c7703`.

    Um lado e literal congelado neste arquivo (`GRADE_RENDERIZADA`); o outro sai de uma analise posta
    na forma anterior e REGERADA pelo fluxo de atualizacao. Nenhum caminho da comparacao passa duas
    vezes pelo mesmo render.

    O recorte e o que a atualizacao DE FATO reconstroi (medido no caso acima): comparar painel que
    nao e reconstruido mediria a sentinela que a propria cena escreveu, e nao o produto. O que fica
    fora esta em `SEM_REGENERACAO`, com a contagem re-medida.

    O PAINEL COM TITULO DO ANALISTA FICA DE FORA desta igualdade e tem caso proprio: o autoral vale
    por cima, entao a vista dele NAO e a da ancora, e e isso que o caso seguinte afirma.

    Motivo esperado, se falhar: a regra nova escreve texto diferente da antiga para o mesmo dado. O
    erro nomeia BASE, ID DO PAINEL e CAMPO -- e e ai que se decide se a mudanca foi intencional (e vai
    para a secao "Mudancas em portugues" do corpo da PR) ou se e regressao.
    """
    diferentes: list[str] = []
    comparadas = 0
    for nome, feita in sorted(regeneradas.items()):
        for painel_id, esperado in sorted(GRADE_RENDERIZADA[nome].items()):
            if painel_id == feita["editado"] or not painel_id.startswith("n_"):
                continue
            achado = feita["vista"].get(painel_id, {})
            for campo in CAMPOS_DA_GRADE:
                comparadas += 1
                if esperado.get(campo) != achado.get(campo):
                    diferentes.append(
                        f"  {nome}/{painel_id}.{campo}:\n"
                        f"    {COMMIT_DA_ANCORA}: {esperado.get(campo)!r}\n"
                        f"    regerado       : {achado.get(campo)!r}")
    assert comparadas == FOLHAS_COMPARADAS_NA_REGENERACAO, (
        f"a regeneracao comparou {comparadas} folha(s) e esta declarada "
        f"{FOLHAS_COMPARADAS_NA_REGENERACAO}; comparacao de tamanho inesperado nao e comparacao"
    )
    assert not diferentes, (
        f"{len(diferentes)} folha(s) do painel regerado divergem da vista de {COMMIT_DA_ANCORA}:\n"
        + "\n".join(diferentes[:12])
    )


def test_o_titulo_escrito_pelo_analista_sobrevive_a_regeneracao(regeneradas):
    """O AUTORAL VALE POR CIMA, inclusive depois de o painel ser reconstruido.

    E o eixo que a decisao do dono exige: o texto gravado pode ser titulo que o analista editou, e
    regenerar nao pode come-lo nem traduzi-lo.

    Motivo esperado, se falhar: `_own_panel_text` deixou de valer sobre o painel reconstruido, ou a
    renderizacao por idioma passou por cima do autoral. O erro nomeia a base e o painel.
    """
    perdidos = [f"{nome}/{feita['editado']}: "
                f"{feita['vista'].get(feita['editado'], {}).get('titulo')!r}"
                for nome, feita in sorted(regeneradas.items())
                if feita["vista"].get(feita["editado"], {}).get("titulo") != TITULO_DO_ANALISTA]
    assert perdidos == [], f"titulo(s) do analista perdido(s) na regeneracao: {perdidos}"


# ================================================================================================
# (q2) O TEMA POR IDIOMA, NOS DOIS RAMOS -- e o cofre intocado nos dois
# ================================================================================================
#
# A DECISAO DO DONO, de 2026-12-15: o padrao resolve pelo idioma; o tema EDITADO e autoral e sai byte
# a byte. Os dois ramos tem caso proprio, porque um so deles verde nao distingue "resolve o padrao" de
# "resolve tudo" -- e resolver tudo apagaria a identidade do cliente.
#
# O PSEUDO-IDIOMA E O INSTRUMENTO, e ele vem do modulo que ja o define: `xx` envolve cada segmento do
# catalogo em `[xx: ... ]`, entao texto que SAIU do catalogo aparece envolvido e texto GRAVADO aparece
# nu. Importar `_registrar_pseudo` em vez de copiar a montagem e deliberado: duas montagens do
# pseudo-idioma, ainda que iguais no dia em que sao escritas, divergiriam sem nada ficar vermelho.

# O tema que o ANALISTA escreveu, para o ramo autoral. Sem acento e sem palavra do catalogo, de
# proposito: assim ele nao pode ser confundido com nada que o produto saiba escrever.
TEMA_DO_ANALISTA = {"titulo": "Relatorio da Loja ZZ", "rodape": "Rodape da Loja ZZ"}

# A base em que os dois ramos sao medidos, e POR QUE ela: `pequena` e a mais barata das seis (120
# linhas) e o tema nao depende de nada que as outras tenham a mais -- ele vem do COFRE, e nao da
# analise. Medir nas seis custaria seis geracoes de documento para prender a mesma propriedade.
BASE_DO_TEMA = "pequena"

# Os seis sitios do tema, por entregavel e por campo, como `report` os imprime. A contagem de cada um
# e re-medida pelos casos abaixo; ela NAO e previsao.
#
#   PDF  : titulo na capa, titulo nos metadados do arquivo, rodape em toda pagina
#   DOCX : titulo no cabecalho do corpo, titulo nas propriedades do arquivo, rodape no rodape
#
# O extrator do golden alcanca o texto do CORPO e o do rodape; titulo de metadado de PDF e propriedade
# de .docx NAO sao texto de fluxo e ficam fora do alcance dele -- quem os prende e
# `test_os_seis_sitios_do_tema_passam_por_texto_do_tema`, por leitura do FONTE, e isso esta dito para
# ninguem atribuir ao artefato uma cobertura que ele nao tem.
SITIOS_DO_TEMA = 6


def _gerar_resumo_com_tema(tmp_path, tema: dict | None, idioma: str,
                           titulo_de_painel: str = "") -> dict:
    """Gera o resumo de uma base com o tema pedido, e devolve o texto mais o cofre antes e depois.

    O COFRE E LIDO ANTES E DEPOIS da geracao e devolvido nos dois estados: a decisao do dono diz que
    LEITURA QUE RENDERIZA NAO GRAVA NADA, e isso e afirmado comparando os dois -- nao conferido a olho.
    """
    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    patch = MonkeyPatch()
    pseudo._registrar_pseudo(patch)
    golden.congelar(patch)
    base = _base_do_golden(BASE_DO_TEMA)
    pasta = tmp_path / "tema"
    pasta.mkdir(parents=True, exist_ok=True)
    service = Service(pasta / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, golden.FRASE)
    try:
        origem = base.construir(pasta / "base.csv")
        fonte = origem if isinstance(origem, dict) else {"tipo": "arquivo", "caminho": str(origem)}
        doc = service.create(base.nome.capitalize(), fonte, base.mascaras)
        if tema is not None:
            service.save_theme(dict(tema))
        interno = service._load(doc["id"])
        interno[mensagens.CAMPO_DO_IDIOMA] = idioma
        alvo = ""
        if titulo_de_painel:
            # O PAINEL ESCOLHIDO E O PRIMEIRO QUE TEM IRMAO, derivado e nao escrito: painel sem irmao
            # provaria so a porta de tras, e o que este caso mede e o autoral vencendo a RENDERIZACAO.
            alvo = next(painel["id"] for painel in interno["paineis"] if painel.get("mensagens"))
            interno.setdefault("textos", {}).setdefault("painel", {})[alvo] = {
                "titulo": titulo_de_painel,
                "versao": (interno.get("resultado") or {}).get("versao"),
            }
        service._save(interno)
        antes = service.require_vault().read_json("tema", {})
        destino = pasta / "saida"
        destino.mkdir(exist_ok=True)
        nos: dict[str, list[str]] = {}
        for formato_ in ("docx", "pdf"):
            service.build_report(doc["id"], formato_, str(destino), "resumo", resumo=True)
            nos[formato_] = golden.sequencia(f"x.{formato_}", destino / f"resumo.{formato_}")
        depois = service.require_vault().read_json("tema", {})
        return {"nos": nos, "cofre_antes": antes, "cofre_depois": depois, "painel_editado": alvo}
    finally:
        service.shutdown()
        patch.undo()


def test_o_tema_padrao_resolve_pelo_idioma_e_o_cofre_fica_intocado(tmp_path):
    """RAMO 1 (q2): tema igual ao padrao PT sai no idioma da analise, e o cofre nao e tocado.

    O pseudo-idioma envolve o texto do catalogo em `[xx: ... ]`. Entao o titulo e o rodape do tema,
    que ate `62c7703` saiam NUS no artefato em `xx` (eram valor GRAVADO), passam a sair envolvidos.

    O QUE ESTE CASO PEGA: um dos sitios do tema ainda imprimindo o valor gravado. O QUE ELE NAO PEGA:
    os dois sitios que nao sao texto de fluxo (titulo de metadado do PDF e propriedade do .docx) --
    quem os prende e o caso de leitura do fonte, e isso esta dito em `SITIOS_DO_TEMA`.

    Motivo esperado, se falhar: `_texto_do_tema` deixou de ser chamado num dos sitios alcancaveis, ou
    a comparacao com o padrao parou de casar.
    """
    import test_resumo_em_pseudo_idioma as pseudo

    saida = _gerar_resumo_com_tema(tmp_path, None, pseudo.PSEUDO)
    padrao = {campo: mensagens.t(f"resumo.tema.{campo}", mensagens.IDIOMA_PADRAO)
              for campo in ("titulo", "rodape")}
    for formato_, nos in sorted(saida["nos"].items()):
        cru = "\n".join(no.partition("\t")[2] for no in nos)
        assert len(nos) >= 20, (
            f"resumo.{formato_}: so {len(nos)} no(s); a geracao ou o extrator colapsou e a busca "
            "abaixo concordaria com qualquer coisa"
        )
        for campo, texto in sorted(padrao.items()):
            assert f"{pseudo.ABRE}{texto}{pseudo.FECHA}" in cru, (
                f"resumo.{formato_}: o {campo} do tema NAO saiu do catalogo -- procurei o envelope do "
                f"pseudo-idioma em volta do padrao e nao achei"
            )
            assert cru.count(texto) == cru.count(f"{pseudo.ABRE}{texto}{pseudo.FECHA}"), (
                f"resumo.{formato_}: o {campo} do tema aparece tambem NU, fora do envelope; ha sitio "
                "que ainda imprime o valor gravado"
            )
    assert saida["cofre_antes"] == saida["cofre_depois"], (
        "a geracao do documento MUDOU `vault[\"tema\"]`; leitura que renderiza nao grava nada "
        "(decisao do dono, 2026-12-15)"
    )


def test_o_tema_editado_sai_byte_a_byte_e_o_cofre_fica_intocado(tmp_path):
    """RAMO 2 (q2): tema editado e AUTORAL -- sai como esta gravado, mesmo em analise noutro idioma.

    Sem este ramo, o ramo 1 verde nao distinguiria "resolve o padrao" de "resolve tudo", e resolver
    tudo trocaria o titulo do cliente quando ele mudasse o idioma da analise.

    O QUE ESTE CASO PEGA: o tema autoral sendo traduzido ou perdido. O QUE ELE NAO PEGA: o tema padrao
    ficando em portugues -- isso e o ramo 1.

    Motivo esperado, se falhar: `_texto_do_tema` passou a resolver pelo idioma mesmo com valor
    diferente do padrao.
    """
    import test_resumo_em_pseudo_idioma as pseudo

    saida = _gerar_resumo_com_tema(tmp_path, TEMA_DO_ANALISTA, pseudo.PSEUDO)
    for formato_, nos in sorted(saida["nos"].items()):
        cru = "\n".join(no.partition("\t")[2] for no in nos)
        for campo, texto in sorted(TEMA_DO_ANALISTA.items()):
            assert texto in cru, (
                f"resumo.{formato_}: o {campo} do tema escrito pelo analista sumiu do documento"
            )
            assert f"{pseudo.ABRE}{texto}{pseudo.FECHA}" not in cru, (
                f"resumo.{formato_}: o {campo} do tema escrito pelo analista saiu ENVOLVIDO pelo "
                "pseudo-idioma, ou seja, foi tratado como texto do catalogo -- ele e autoral"
            )
    assert saida["cofre_antes"] == saida["cofre_depois"], (
        "a geracao do documento MUDOU `vault[\"tema\"]` no ramo autoral"
    )


def test_os_seis_sitios_do_tema_passam_por_texto_do_tema():
    """OS SEIS SITIOS, por leitura do FONTE -- porque dois deles nao sao alcancaveis pelo extrator.

    Titulo de metadado do PDF (`SimpleDocTemplate(title=...)`) e titulo nas propriedades do .docx
    (`core_properties.title`) nao sao texto de fluxo: nenhum extrator de texto os ve, e por isso os
    casos de artefato acima NAO os cobrem. Quem os cobre e esta leitura, e e so por isso que ela
    existe -- atribuir ao artefato a cobertura que vem daqui seria a confusao de instrumento que a
    auditoria de `c61044a` achou.

    Motivo esperado, se falhar: um sitio voltou a ler `theme["titulo"]`/`theme["rodape"]` direto.
    """
    fonte = (RAIZ / "src" / "safe_analytics" / "report.py").read_text(encoding="utf-8")
    chamadas = fonte.count("_texto_do_tema(theme,")
    assert chamadas == SITIOS_DO_TEMA, (
        f"`report.py` chama `_texto_do_tema` {chamadas} vez(es) e os sitios do tema sao "
        f"{SITIOS_DO_TEMA}"
    )
    crus = [linha.strip() for linha in fonte.split("\n")
            if ('theme["titulo"]' in linha or "theme['rodape']" in linha
                or 'theme.get("rodape")' in linha) and "_texto_do_tema" not in linha
            and not linha.strip().startswith("#")]
    assert crus == [], f"sitio(s) lendo o tema direto do cofre: {crus}"


# ================================================================================================
# O SEGUNDO CANARIO: a cena na forma que o produto usa DEPOIS da migracao
# ================================================================================================
#
# POR QUE DOIS, e o que cada um pega -- a distincao importa porque atribuir a um a suficiencia do
# outro foi achado de auditoria em `c61044a`:
#
#   - o canario de ROTULO (acima) corrompe o dicionario que a resolucao de `col_*` le. Ele pega a
#     grade deixando de observar o rotulo de coluna dentro do texto, e casa UMA folha.
#   - este canario corrompe O CATALOGO, que e o sitio que o produto passou a consultar no commit do
#     conserto. Ele pega a grade deixando de observar o texto que vem do catalogo, e casa as folhas
#     das superficies migradas. Antes do conserto ele casaria ZERO -- nenhum texto de painel vinha
#     do catalogo --, e e por isso que ele nasce aqui e nao no commit 1.
#
# O CONTADOR MORA NO CAMINHO DO PRODUTO: quem conta e o `get` do proprio mapa de mensagens, que
# `mensagens.t` executa. O teste nao incrementa nada.

PREFIXO_CORROMPIDO = "painel."
SENTINELA_DE_CATALOGO = "ZZ-SENTINELA-DE-CATALOGO-ZZ"

# A CONTAGEM SAUDAVEL, POR IGUALDADE, medida no commit do conserto na base `negocio`. Unidade: FOLHA
# (par painel x campo) de `doc["paineis"]` que carrega a sentinela depois da reconstrucao.
FOLHAS_DO_CANARIO_DE_CATALOGO = 27


class _MensagensComSentinela(dict):
    """Mapa de mensagens que devolve a SENTINELA para as chaves de painel, e CONTA no proprio `get`."""

    entregas = 0

    def get(self, chave, padrao=None):  # noqa: D102
        if isinstance(chave, str) and chave.startswith(PREFIXO_CORROMPIDO) and chave in self:
            _MensagensComSentinela.entregas += 1
            return SENTINELA_DE_CATALOGO
        return dict.get(self, chave, padrao)


def _cena_de_catalogo_corrompido(tmp_path, nome: str, prefixo: str) -> dict:
    """Reconstroi os paineis de UMA base com as chaves de `prefixo` trocadas pela sentinela."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    service, analise, _pasta = golden.construir_analise(tmp_path / nome, _base_do_golden(nome))
    try:
        original = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
        _MensagensComSentinela.entregas = 0
        global PREFIXO_CORROMPIDO
        anterior, PREFIXO_CORROMPIDO = PREFIXO_CORROMPIDO, prefixo
        try:
            patch.setitem(mensagens.CATALOGOS, mensagens.IDIOMA_PADRAO,
                          mensagens.Catalogo(original.idioma,
                                             _MensagensComSentinela(original.mensagens),
                                             original.pendentes))
            velho = service._load(analise)
            # A VERSAO VEM DA ORIGEM, lida do blob de `COMMIT_DA_ANCORA`: a cena se declara a leitura
            # na forma daquele commit, entao e aquele commit quem diz qual versao ela gravava.
            # `BUSINESS_VERSION - 1` seria relativo e acompanharia a constante de hoje.
            velho["negocio"]["versao"] = versao_gravada_na_ancora()
            service._save(velho)
            service.refresh(analise)
            doc = service._load(analise)
        finally:
            PREFIXO_CORROMPIDO = anterior
        casadas = [f"{painel_id}.{campo}"
                   for painel_id, item in sorted(_folhas(doc["paineis"]).items())
                   for campo, valor in sorted(item.items())
                   if SENTINELA_DE_CATALOGO in str(valor)]
        return {"entregas": _MensagensComSentinela.entregas, "folhas": casadas}
    finally:
        service.shutdown()
        patch.undo()


def test_a_cena_de_catalogo_corrompido_casa_a_contagem_declarada(tmp_path):
    """O CANARIO DO CATALOGO: trocar as chaves `painel.*` tem de acender as folhas da grade.

    A contagem saudavel e pinada por IGUALDADE: `> 0` nao distinguiria "casou o que tinha de casar" de
    "casou alguma coisa", e e a contagem exata que torna o zero do caso seguinte legivel.

    O QUE ESTE CANARIO PEGA: o texto de painel deixando de vir do catalogo -- se um sitio voltasse a
    f-string, a sentinela nao chegaria aquela folha e a contagem cairia, nomeando quantas. O QUE ELE
    NAO PEGA: texto errado no catalogo; quem pega isso e a grade.

    Motivo esperado, se falhar: a contagem mudou porque um painel entrou ou saiu da base, ou porque um
    campo deixou de sair do catalogo. A mensagem acusa A CENA e a contagem, nunca o produto.
    """
    resultado = _cena_de_catalogo_corrompido(tmp_path, BASE_DO_CANARIO, "painel.")
    assert len(resultado["folhas"]) == FOLHAS_DO_CANARIO_DE_CATALOGO, (
        f"A CENA, e nao o produto: ela casou {len(resultado['folhas'])} folha(s) na base "
        f"{BASE_DO_CANARIO!r} e esta declarada {FOLHAS_DO_CANARIO_DE_CATALOGO}. Folhas casadas: "
        f"{resultado['folhas']}. A sentinela foi entregue {resultado['entregas']} vez(es) ao produto "
        "-- entrega NAO e acerto."
    )


def test_a_cena_de_catalogo_deformada_nao_casa_folha_nenhuma(tmp_path):
    """A CENA DEFORMADA E CASO PROPRIO, e ele AFIRMA O ZERO.

    A deformacao e corromper uma familia de chaves que o texto de painel NAO usa (`enum.`, que e
    vocabulario do dossie). Sem este caso, a contagem acima seria um numero sem referencia.

    Motivo esperado, se falhar: o texto de painel passou a citar chave de `enum.*`, ou o prefixo da
    deformacao deixou de ser uma familia alheia.
    """
    resultado = _cena_de_catalogo_corrompido(tmp_path, BASE_DO_CANARIO, "enum.")
    assert resultado["folhas"] == [], (
        f"A CENA deformada casou {resultado['folhas']}; ela deveria casar zero, e e esse zero que "
        f"torna a contagem de {FOLHAS_DO_CANARIO_DE_CATALOGO} legivel"
    )
    # A DEFORMACAO TEM DE SER UMA CENA DE VERDADE: ela corrompe uma familia que EXISTE no catalogo e
    # que o texto de painel nao cita. Zero ENTREGA aqui e o resultado certo -- o painel nao consulta
    # `enum.*` --, e por isso a premissa afirmada e a existencia da familia, e nao a entrega. Afirmar
    # entrega seria pedir a cena deformada que acendesse, que e o oposto do que ela existe para medir.
    assert any(chave.startswith("enum.") for chave in mensagens.chaves(mensagens.IDIOMA_PADRAO)), (
        "A CENA deformada nao corrompe nada: a familia `enum.*` sumiu do catalogo, e entao ela nao e "
        "a deformacao escrita -- ela e cena nenhuma"
    )


def test_o_titulo_de_painel_editado_nao_e_traduzido_em_analise_noutro_idioma(tmp_path):
    """(q1) O AUTORAL VENCE A RENDERIZACAO, e nao so a reconstrucao.

    `test_o_titulo_escrito_pelo_analista_sobrevive_a_regeneracao` mede o autoral contra a RECONSTRUCAO,
    em portugues. Este mede o autoral contra a RENDERIZACAO POR IDIOMA, que e outra coisa: o painel tem
    irmao, a analise esta em `xx`, e o titulo tinha de sair do catalogo -- envolvido em `[xx: ... ]`. O
    que sai e o texto do analista, NU, porque `_own_panel_text` vale por cima.

    Sem este caso, "texto do analista continua autoral e por cima" seria afirmado so no idioma em que a
    renderizacao nao muda nada -- e e justamente no outro idioma que ele poderia ser comido.

    Motivo esperado, se falhar: `_own_panel_text` deixou de valer sobre o painel renderizado, ou o
    painel escolhido parou de ter irmao (e ai a cena mediria a porta de tras, nao a renderizacao).
    """
    import test_resumo_em_pseudo_idioma as pseudo

    saida = _gerar_resumo_com_tema(tmp_path, None, pseudo.PSEUDO,
                                   titulo_de_painel=TITULO_DO_ANALISTA)
    assert saida["painel_editado"], (
        "a cena nao achou painel com irmao na base: ela mediria a porta de tras e nao a renderizacao"
    )
    for formato_, nos in sorted(saida["nos"].items()):
        cru = "\n".join(no.partition("\t")[2] for no in nos)
        assert TITULO_DO_ANALISTA in cru, (
            f"resumo.{formato_}: o titulo de painel escrito pelo analista sumiu do documento"
        )
        assert f"{pseudo.ABRE}{TITULO_DO_ANALISTA}{pseudo.FECHA}" not in cru, (
            f"resumo.{formato_}: o titulo do analista saiu ENVOLVIDO pelo pseudo-idioma, ou seja, foi "
            "tratado como texto do catalogo -- ele e autoral"
        )


# ================================================================================================
# (A1) O SANEAMENTO DO IRMAO: por RENDERIZABILIDADE, e ANTES do `_save`
# ================================================================================================
#
# O ACHADO QUE ESTES CASOS FECHAM, medido ponta a ponta pelo caminho da API na auditoria da PR #21:
# `_irmao_de_painel` conferia so se as CHAVES EXISTIAM no catalogo. Especificacao com chave existente e
# `args` INCOMPLETOS passava, era GRAVADA no cofre, e o `ValueError` de argumento faltando so estourava
# DEPOIS do `_save` -- dali em diante TODA LEITURA daquela analise estourava o mesmo erro (tela,
# relatorio e dossie), e a recuperacao exigia outro `update_panels` com lista limpa, que a tela nao
# alcanca porque ela nao consegue carregar a analise para montar a lista.
#
# A REGRESSAO ERA INERTE EM `62c7703`: o `_validated_panels` de la montava o item sem `mensagens`, entao
# a entrada da API era descartada por construcao. Foi a propria funcao de conserto desta PR que abriu a
# superficie e a fechou pela metade.
#
# O CAMINHO EXERCITADO E O DA API, e nao o do produto: `service.update_panels`, que
# `PUT /api/analises/{id}/paineis` expoe. E a LEITURA e conferida pela CADEIA INTEIRA
# (`get` -> `_readable` -> `_texto_do_painel` -> `render`), nunca so pelo retorno do `update_panels`:
# foi justamente na leitura seguinte que o defeito aparecia.

# A base das cenas, e por que ela: `pequena` e a mais barata das seis (120 linhas) e o que se mede aqui
# nao depende de nada que as outras tenham a mais -- o saneamento roda sobre a lista que a API manda,
# e nao sobre o que a analise calculou.
BASE_DA_API = "pequena"

# A chave que as cenas usam, e ela precisa de DOIS argumentos (`col_valor` e `msg_frete`). A cena 1 a
# manda SEM nenhum: chave que existe, especificacao que nao renderiza.
CHAVE_COM_ARGS = "painel.vendas.legenda"
# Uma chave que NAO existe no catalogo, para a cena 2. O sufixo diz o que ela e, e nenhum catalogo a tem.
CHAVE_INEXISTENTE = "painel.chave.que.nao.existe.zz"
# Uma chave SEM argumento nenhum, para a cena do irmao bem formado. O texto dela e distinto do titulo
# gravado do painel de proposito: e essa diferenca que prova que a leitura veio do IRMAO.
CHAVE_SEM_ARGS = "painel.clientes.titulo"

# O texto de cliente que a cena do `col_*` manda. Ele tem espaco e maiuscula -- a cara de texto de
# cliente --, e por isso a FORMA de nome de coluna o recusa.
TEXTO_DE_CLIENTE = "Texto do cliente ZZ"
# E A SONDA E O TEXTO SEM A PRIMEIRA LETRA, de proposito e medido: a resolucao de `col_*` passa pela
# regra de caixa do meio da frase (`rotulos.inicial_minuscula`), entao o que chega ao titulo renderizado
# e "texto do cliente ZZ", com inicial minuscula. Sondar o texto inteiro faria a cena medir a regra de
# caixa em vez da fuga de dado.
SONDA_DE_CLIENTE = TEXTO_DE_CLIENTE[1:]


def _mandar_pela_api(service, analise: str, irmao, limpos: list[dict]) -> dict:
    """Manda a lista de paineis de volta pela API com o irmao pedido no PRIMEIRO painel.

    A lista sai da VISTA DE LEITURA (`service.get`), que e exatamente o que a tela recebe e reenvia --
    nao de `doc["paineis"]`. Devolve o que ficou GRAVADO e o que a leitura seguinte produziu.

    O COFRE E REPOSTO AO ESTADO LIMPO ANTES DE CADA CENA, e isso e conserto medido e nao zelo: com as
    cenas em sequencia sobre a mesma analise, a primeira a deixar estado invalido no cofre fazia o
    `service.get` das SEGUINTES estourar, e elas ficavam vermelhas por contagio em vez de por medida
    propria. Cena que so e vermelha porque a anterior quebrou nao mede nada.
    """
    interno = service._load(analise)
    interno["paineis"] = copy.deepcopy(limpos)
    service._save(interno)
    vista = service.get(analise)
    paineis = [{"id": painel["id"], "titulo": painel["titulo"], "tipo": painel["tipo"],
                "sql": painel["sql"], "visual": painel.get("visual")}
               for painel in vista["paineis"]]
    alvo = paineis[0]["id"]
    paineis[0] = {**paineis[0], "mensagens": irmao}
    estouro = ""
    try:
        service.update_panels(analise, paineis)
    except Exception as erro:  # noqa: BLE001 -- o que importa e SE estourou e com que mensagem
        estouro = f"{type(erro).__name__}: {erro}"
    interno = service._load(analise)
    gravado = next(painel for painel in interno["paineis"] if painel["id"] == alvo)
    leitura, erro_de_leitura = None, ""
    try:
        lido = service.get(analise)
        leitura = next(painel for painel in lido["paineis"] if painel["id"] == alvo)
    except Exception as erro:  # noqa: BLE001
        erro_de_leitura = f"{type(erro).__name__}: {erro}"
    return {"alvo": alvo, "estouro": estouro, "gravado": gravado, "leitura": leitura,
            "erro_de_leitura": erro_de_leitura}


@pytest.fixture(scope="module")
def pela_api(tmp_path_factory):
    """Uma analise construida pelo caminho do produto, para as cenas da API baterem nela.

    Cara: uma vez por modulo. As cenas rodam em sequencia sobre a mesma analise de proposito -- cada
    uma manda a lista INTEIRA de volta, entao o estado que a anterior deixou nao atravessa.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    raiz = tmp_path_factory.mktemp("pela-api")
    service, analise, _pasta = golden.construir_analise(raiz / BASE_DA_API,
                                                        _base_do_golden(BASE_DA_API))
    try:
        yield service, analise, copy.deepcopy(service._load(analise)["paineis"])
    finally:
        service.shutdown()
        patch.undo()


def test_a_premissa_das_cenas_da_api_esta_de_pe():
    """GUARDA DE PREMISSA: as tres chaves das cenas tem de ser o que as cenas pensam que elas sao.

    O QUE ESTA GUARDA PEGA: a cena 1 passando por motivo errado. Se `CHAVE_COM_ARGS` deixasse de pedir
    argumento, ela renderizaria sem `args` e a cena 1 ficaria verde sem medir renderizabilidade
    nenhuma; se `CHAVE_INEXISTENTE` passasse a existir, a cena 2 mediria outra coisa; e se
    `CHAVE_SEM_ARGS` passasse a pedir argumento, a cena do irmao bem formado seria descartada e o caso
    reprovaria no legitimo.

    Motivo esperado, se falhar: o catalogo mudou debaixo das cenas.
    """
    chaves = mensagens.chaves(mensagens.IDIOMA_PADRAO)
    assert CHAVE_COM_ARGS in chaves, f"{CHAVE_COM_ARGS} saiu do catalogo"
    assert CHAVE_SEM_ARGS in chaves, f"{CHAVE_SEM_ARGS} saiu do catalogo"
    assert CHAVE_INEXISTENTE not in chaves, f"{CHAVE_INEXISTENTE} entrou no catalogo"
    # A chave da cena 1 PRECISA de argumento, e isso e afirmado pelo proprio render.
    with pytest.raises(ValueError):
        mensagens.t(CHAVE_COM_ARGS, mensagens.IDIOMA_PADRAO)
    # A da cena do irmao bem formado NAO precisa de nenhum.
    assert mensagens.t(CHAVE_SEM_ARGS, mensagens.IDIOMA_PADRAO)
    # E o texto de cliente da cena do `col_*` nao pode ter a forma de nome de coluna, senao ela passaria
    # e o caso mediria o contrario do que diz medir.
    assert not mensagens.e_nome_de_coluna(TEXTO_DE_CLIENTE)


def test_irmao_com_chave_existente_e_args_incompletos_nao_chega_ao_cofre(pela_api):
    """CENA 1, O ACHADO: especificacao que NAO RENDERIZA e descartada, e o cofre fica INTACTO.

    As tres metades importam e cada uma pega uma coisa: o campo descartado diz que o saneamento agiu;
    o cofre intacto diz que ele agiu ANTES do `_save` (a versao anterior gravava e so depois estourava);
    e a leitura seguinte OK diz que a analise nao ficou inacessivel -- que era o estrago de verdade,
    porque dela nao havia volta pela tela.

    Motivo esperado, se falhar: o saneamento voltou a conferir existencia de chave em vez de
    renderizabilidade, ou passou a rodar depois do `_save`.
    """
    service, analise, limpos = pela_api
    cena = _mandar_pela_api(service, analise,
                            {"titulo": {"chave": CHAVE_COM_ARGS, "args": {}}}, limpos)
    assert cena["estouro"] == "", (
        f"`update_panels` estourou: {cena['estouro']}. A especificacao tinha de ser DESCARTADA pelo "
        "saneamento, nao renderizada"
    )
    assert cena["gravado"].get("mensagens") is None, (
        f"o irmao foi GRAVADO no cofre: {cena['gravado'].get('mensagens')!r}. Estado invalido nao pode "
        "chegar ao cofre por caminho nenhum"
    )
    assert cena["erro_de_leitura"] == "", (
        f"a leitura seguinte estourou: {cena['erro_de_leitura']}. Era este o estrago -- a analise ficava "
        "inacessivel pela tela, pelo relatorio e pelo dossie, sem volta pela interface"
    )
    assert cena["leitura"] is not None and cena["leitura"]["titulo"], (
        "a leitura devolveu painel sem titulo; a porta de tras (sem irmao, vale o gravado) nao agiu"
    )


def test_irmao_com_chave_inexistente_continua_descartado(pela_api):
    """CENA 2: o comportamento que a PR JA TINHA nao se perde no conserto.

    Sem este caso, trocar a conferencia de existencia por renderizabilidade poderia reabrir a porta da
    chave inexistente -- e ela estoura `KeyError` na leitura, que e o mesmo estrago da cena 1.

    Motivo esperado, se falhar: o saneamento deixou de recusar chave que nao existe. Renderizar PROVA
    que a chave existe, entao isto so cai se o saneamento parar de renderizar.
    """
    service, analise, limpos = pela_api
    cena = _mandar_pela_api(service, analise,
                            {"titulo": {"chave": CHAVE_INEXISTENTE, "args": {}}}, limpos)
    assert cena["estouro"] == "", f"`update_panels` estourou: {cena['estouro']}"
    assert cena["gravado"].get("mensagens") is None, (
        f"irmao com chave inexistente foi gravado: {cena['gravado'].get('mensagens')!r}"
    )
    assert cena["erro_de_leitura"] == "", f"a leitura seguinte estourou: {cena['erro_de_leitura']}"


def test_irmao_bem_formado_sobrevive_e_renderiza(pela_api):
    """CENA 3: o conserto nao pode virar "descarta tudo", e e este caso que o impede.

    A prova de que ele RENDERIZOU, e nao so sobreviveu: o texto da chave e DIFERENTE do titulo que a
    tela mandou, entao a leitura so pode ter saido do irmao.

    Motivo esperado, se falhar: o saneamento ficou severo demais e passou a descartar irmao legitimo --
    e ai a superficie inteira volta ao portugues gravado, que e o defeito que `_irmao_de_painel` existe
    para consertar.
    """
    service, analise, limpos = pela_api
    irmao = {"titulo": {"chave": CHAVE_SEM_ARGS, "args": {}}}
    cena = _mandar_pela_api(service, analise, irmao, limpos)
    assert cena["estouro"] == "", f"`update_panels` estourou: {cena['estouro']}"
    assert (cena["gravado"].get("mensagens") or {}).get("titulo") == irmao["titulo"], (
        f"o irmao bem formado nao sobreviveu: {cena['gravado'].get('mensagens')!r}"
    )
    assert cena["erro_de_leitura"] == "", f"a leitura seguinte estourou: {cena['erro_de_leitura']}"
    esperado = mensagens.t(CHAVE_SEM_ARGS, mensagens.IDIOMA_PADRAO)
    assert cena["leitura"]["titulo"] == esperado, (
        f"a leitura devolveu {cena['leitura']['titulo']!r} e o irmao renderiza {esperado!r}; ele "
        "sobreviveu mas nao foi renderizado"
    )
    assert cena["gravado"]["titulo"] != esperado, (
        "o titulo GRAVADO e igual ao que o irmao renderiza, entao este caso nao distingue "
        "'renderizou o irmao' de 'imprimiu o gravado' -- troque a chave da cena"
    )


def test_o_col_da_api_com_texto_de_cliente_e_descartado(pela_api):
    """A METADE SECUNDARIA DO ACHADO: `col_*` que chega pela API nao carrega texto de cliente.

    A especificacao desta cena RENDERIZA -- os dois argumentos estao la --, entao a conferencia de
    renderizabilidade sozinha a deixaria passar, e `_argumento_renderizado` resolveria o `col_*`
    colocando texto de cliente dentro do titulo renderizado. Quem a recusa e a FORMA de nome de coluna.

    O QUE ESTE CASO PEGA e o que ELE NAO PEGA: ele pega o que tem ESPACO, ACENTO ou MAIUSCULA no
    caminho da API. Ele NAO pega `snake_case` nem digito puro -- a forma os aceita, e eles PODEM
    carregar dado de pessoa; veja `FORMAS_DE_COLUNA`, que descreve a forma pelo que ela faz. O que
    protege o campo nao e a forma ser inocente: e quem chama ja controlar o titulo, que ele escreve
    direto, sem irmao nenhum. E ele NAO pega valor com a forma de nome de coluna que nao exista no
    perfil -- essa lacuna esta declarada em `service._irmao_de_painel`, com motivo e condicao de saida,
    e quem cobra a existencia no perfil e
    `test_o_col_so_carrega_nome_de_coluna_que_existe_no_perfil`, sobre o painel do PRODUTO.

    Motivo esperado, se falhar: o saneamento deixou de conferir o valor de `col_*`.
    """
    service, analise, limpos = pela_api
    spec = {"chave": CHAVE_COM_ARGS,
            "args": {"col_valor": TEXTO_DE_CLIENTE, "msg_frete": {"chave": "lista.vazio", "args": {}}}}
    # A PREMISSA DA CENA: esta especificacao RENDERIZA. Sem isto ela seria recusada pela conferencia de
    # renderizabilidade e o caso nao mediria a forma de `col_*` coisa nenhuma.
    assert SONDA_DE_CLIENTE in mensagens.render(spec, mensagens.IDIOMA_PADRAO), (
        "a cena nao renderiza, entao ela seria recusada pela outra metade do saneamento e este caso "
        "mediria a regra errada"
    )
    cena = _mandar_pela_api(service, analise, {"titulo": spec}, limpos)
    assert cena["estouro"] == "", f"`update_panels` estourou: {cena['estouro']}"
    assert cena["gravado"].get("mensagens") is None, (
        f"`col_*` com texto de cliente foi gravado: {cena['gravado'].get('mensagens')!r}"
    )
    assert SONDA_DE_CLIENTE not in str(cena["leitura"]), (
        f"o texto de cliente chegou a vista de leitura: {cena['leitura']!r}"
    )


def test_o_saneamento_recusa_por_renderizabilidade_e_nao_por_existencia_de_chave():
    """O CASO QUE ACENDE SE O SANEAMENTO VOLTAR A OLHAR SO EXISTENCIA DE CHAVE.

    As cenas acima passam pelo produto inteiro e sao caras; esta afirma a PROPRIEDADE direto na funcao,
    e e ela que a proxima refatoracao vai encontrar primeiro. Sem ela, trocar `render` por uma
    conferencia de chaves reabriria a porta em silencio -- as cenas da API diriam onde doi, mas nenhuma
    diria QUAL regra se perdeu.

    A PREMISSA VEM JUNTO e e o que impede o caso de passar pelo motivo errado: a especificacao da cena
    tem TODAS as chaves no catalogo. Se ela fosse recusada por chave ausente, este caso ficaria verde
    com a regra antiga em vigor.

    Motivo esperado, se falhar: `_irmao_de_painel` deixou de renderizar para decidir.
    """
    from safe_analytics.service import _irmao_de_painel

    spec = {"chave": CHAVE_COM_ARGS, "args": {}}
    chaves = mensagens.chaves_da_especificacao(spec)
    assert chaves and chaves <= mensagens.chaves(mensagens.IDIOMA_PADRAO), (
        "a cena nao tem todas as chaves no catalogo; com a regra ANTIGA ela ja seria recusada, e este "
        "caso passaria sem distinguir regra nenhuma"
    )
    assert _irmao_de_painel({"titulo": spec}) == {}, (
        "o saneamento aceitou especificacao que nao renderiza: ele voltou a conferir existencia de "
        "chave em vez de renderizabilidade"
    )
    # E O LADO DE CIMA: a mesma funcao ACEITA o que renderiza. Sem este par, "recusa tudo" passaria.
    bem_formada = {"chave": CHAVE_SEM_ARGS, "args": {}}
    assert _irmao_de_painel({"titulo": bem_formada}) == {"titulo": bem_formada}, (
        "o saneamento recusou especificacao bem formada"
    )


# ================================================================================================
# (A2) A INVARIANTE CENTRAL DA PR, provada COM DOIS IDIOMAS e nao com um so
# ================================================================================================
#
# "O GRAVADO NAO MUDA DE VALOR" e a promessa desta PR, e a auditoria mediu que ela era verdadeira SO
# POR HAVER UM IDIOMA. A tela recebe o painel JA RENDERIZADO e devolve a mesma lista; ate o conserto,
# `_validated_panels` gravava o que recebeu. Medido na base `negocio`, ida-e-volta real
# (`get` -> `update_panels`):
#
#     idioma pt-BR : titulos gravados que mudaram = 0 de 11   (renderizado e gravado coincidem)
#     idioma nao-pt: titulos gravados que mudaram = 11 de 11
#
# E um segundo defeito da mesma ida-e-volta, em QUALQUER idioma: o irmao SUMIA, porque a tela nao o
# manda de volta -- 11 paineis com irmao antes, 0 depois. O painel voltava ao portugues congelado ate
# a proxima regeneracao, calado.
#
# NADA NA SUITE VERIA: o golden e a grade sao em `pt-BR`, onde renderizado e gravado coincidem, e
# nenhum caso exercitava `get` -> `update_panels`. E a classe do pino relativo que esta serie ja pagou
# duas rodadas para fechar -- afirmacao verdadeira so enquanto uma premissa vale, com a premissa nao
# escrita -- e a premissa cairia na PR que ligasse o segundo idioma.
#
# O PONTO DE CORTE ESCOLHIDO, e o porque: `service._sem_eco_do_irmao`, chamado em `update_panels` e em
# `update_visual`. Ele repoe do GRAVADO todo campo que o irmao possui quando o que chegou e o ECO da
# leitura, e deixa passar -- como edicao autoral, soltando o irmao daquele campo -- o que for diferente.
# Os outros dois pontos de corte considerados e por que nao: NAO DEVOLVER o renderizado no campo que a
# tela reenvia desmontaria a propria PR (a tela e o relatorio leem esse campo); NAO GRAVAR NUNCA quando
# ha irmao derrubaria a renomeacao pelo editor de SQL, que hoje funciona. O corte pelo ECO preserva as
# duas: em portugues a leitura e o gravado coincidem, entao repor devolve valor IDENTICO, e renomeacao
# continua diferindo da leitura e continua aceita.

# As duas pontas da medida. `pt-BR` e o controle -- ele ja era 0 antes do conserto, e precisa continuar
# 0, senao o conserto teria consertado uma ponta quebrando a outra.
IDIOMAS_DA_IDA_E_VOLTA = ("pt-BR", "xx")

# A base da medida, e por que ela: `negocio` e a que tem indicador de negocio com os onze paineis `n_*`,
# que sao os que carregam irmao. Base sem indicador mediria a invariante sobre zero painel.
BASE_DA_IDA_E_VOLTA = "negocio"

# Quantos paineis com irmao a base tem. Unidade: painel `n_*` em `doc["paineis"]`. Re-medido pelos casos
# abaixo, que afirmam este numero ANTES de concluir qualquer coisa sobre mudanca.
PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA = 11


def _ida_e_volta(tmp_path, idioma: str, mexer=None) -> dict:
    """Constroi a analise no idioma pedido, le pela tela e devolve a MESMA lista pela API.

    `mexer(paineis)` altera a lista antes de devolve-la, para a cena da edicao de verdade.
    """
    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo

    patch = MonkeyPatch()
    pseudo._registrar_pseudo(patch)
    golden.congelar(patch)
    service, analise, _pasta = golden.construir_analise(tmp_path / idioma,
                                                        _base_do_golden(BASE_DA_IDA_E_VOLTA))
    try:
        interno = service._load(analise)
        interno[mensagens.CAMPO_DO_IDIOMA] = idioma
        service._save(interno)
        antes = {painel["id"]: painel for painel in service._load(analise)["paineis"]
                 if painel["id"].startswith("n_")}
        vista = service.get(analise)
        enviados = [{"id": painel["id"], "titulo": painel["titulo"], "tipo": painel["tipo"],
                     "sql": painel["sql"], "visual": painel.get("visual")}
                    for painel in vista["paineis"]]
        if mexer is not None:
            mexer(enviados)
        service.update_panels(analise, enviados)
        depois = {painel["id"]: painel for painel in service._load(analise)["paineis"]
                  if painel["id"].startswith("n_")}
        return {"antes": antes, "depois": depois, "enviados": enviados,
                "vista": {painel["id"]: painel for painel in vista["paineis"]},
                "service": service, "analise": analise}
    finally:
        service.shutdown()
        patch.undo()


@pytest.mark.parametrize("idioma", IDIOMAS_DA_IDA_E_VOLTA)
def test_a_ida_e_volta_pela_tela_nao_reescreve_o_gravado(tmp_path, idioma):
    """O EIXO DE (A2): o campo GRAVADO nao muda, e isso e afirmado COM DOIS IDIOMAS.

    O caso em `xx` estava VERMELHO antes do conserto, medido: 11 de 11 titulos mudavam. O caso em
    `pt-BR` ja estava verde e continua -- ele e o controle, e sem ele o conserto poderia ter arrumado
    uma ponta quebrando a outra.

    Motivo esperado, se falhar: o eco da tela voltou a gravar. Em `xx` o titulo gravado vira o texto
    envolvido em `[xx: ... ]`; em `pt-BR` ele muda se a reposicao passar a repor a coisa errada.
    """
    cena = _ida_e_volta(tmp_path, idioma)
    assert len(cena["antes"]) == PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA, (
        f"a base construiu {len(cena['antes'])} painel(eis) `n_*` e estao declarados "
        f"{PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA}; sem esta igualdade a comparacao abaixo seria entre dois "
        "conjuntos vazios"
    )
    mudados = {painel_id: (painel["titulo"], cena["depois"].get(painel_id, {}).get("titulo"))
               for painel_id, painel in sorted(cena["antes"].items())
               if painel["titulo"] != cena["depois"].get(painel_id, {}).get("titulo")}
    assert not mudados, (
        f"{len(mudados)} de {len(cena['antes'])} titulo(s) GRAVADO(s) mudaram na ida-e-volta em "
        f"{idioma!r}:\n"
        + "".join(f"  {painel_id}:\n    antes : {a!r}\n    depois: {b!r}\n"
                  for painel_id, (a, b) in list(mudados.items())[:5])
    )


@pytest.mark.parametrize("idioma", IDIOMAS_DA_IDA_E_VOLTA)
def test_o_irmao_sobrevive_a_ida_e_volta_pela_tela(tmp_path, idioma):
    """A OUTRA METADE DE (A2): o irmao nao some, mesmo a tela nao o devolvendo.

    Medido antes do conserto, em QUALQUER idioma: 11 paineis com irmao antes da ida-e-volta, 0 depois.
    O painel voltava ao portugues congelado ate a proxima regeneracao, sem nada ficar vermelho -- e em
    `pt-BR` nem o titulo mudava, entao o unico sinal era o irmao ausente.

    Motivo esperado, se falhar: a reposicao parou de carregar o irmao do gravado. O efeito nao aparece
    no texto entregue em portugues; ele aparece no idioma seguinte, e por isso este caso mede o IRMAO e
    nao o texto.
    """
    cena = _ida_e_volta(tmp_path, idioma)
    com_irmao_antes = sorted(pid for pid, p in cena["antes"].items() if p.get("mensagens"))
    com_irmao_depois = sorted(pid for pid, p in cena["depois"].items() if p.get("mensagens"))
    assert len(com_irmao_antes) == PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA, (
        f"a base deixou {len(com_irmao_antes)} painel(eis) com irmao e estao declarados "
        f"{PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA}; sem esta igualdade a comparacao seria de nada"
    )
    assert com_irmao_depois == com_irmao_antes, (
        f"painel(eis) que perderam o irmao na ida-e-volta em {idioma!r}: "
        f"{sorted(set(com_irmao_antes) - set(com_irmao_depois))}"
    )


def test_a_renomeacao_de_verdade_continua_passando_e_solta_o_irmao(tmp_path):
    """O CONSERTO NAO PODE VIRAR "congela tudo", e e este caso que o impede.

    A reposicao distingue ECO de EDICAO: o que a tela devolve igual ao que recebeu e eco e nao grava; o
    que vem diferente e renomeacao de verdade, vale, e SOLTA o irmao daquele campo -- porque o texto
    deixou de ser derivado do catalogo e passou a ser autoral.

    Sem este caso, repor sempre o gravado derrubaria a renomeacao pelo editor de SQL, que hoje
    funciona, e ninguem veria -- o golden nao renomeia painel nenhum.

    Motivo esperado, se falhar: a reposicao passou a repor tambem o que o analista escreveu, ou deixou
    de soltar o irmao do campo renomeado (e ai o gravado e o irmao passariam a discordar, que e o
    estado que a porta de tras nao sabe ler).
    """
    novo = "Titulo renomeado no editor ZZ"

    def renomear(paineis: list[dict]) -> None:
        """Renomeia o PRIMEIRO painel que carrega irmao, e nao o primeiro da lista.

        Derivado e nao por indice: o primeiro da lista e o painel de FOCO, que nao tem irmao -- a cena
        mediria a reposicao sobre um painel que ela nunca toca.
        """
        posicao = next(i for i, painel in enumerate(paineis) if painel["id"].startswith("n_"))
        paineis[posicao] = {**paineis[posicao], "titulo": novo}

    cena = _ida_e_volta(tmp_path, mensagens.IDIOMA_PADRAO, mexer=renomear)
    alvo = next(painel["id"] for painel in cena["enviados"] if painel["titulo"] == novo)
    assert alvo in cena["depois"], f"o painel renomeado ({alvo}) sumiu da analise"
    assert cena["depois"][alvo]["titulo"] == novo, (
        f"a renomeacao nao foi gravada: {cena['depois'][alvo]['titulo']!r}. A reposicao esta repondo "
        "tambem o que o analista escreveu"
    )
    assert "titulo" not in (cena["depois"][alvo].get("mensagens") or {}), (
        "o irmao do titulo continuou no painel renomeado: o gravado e o irmao passariam a discordar, e "
        "a leitura imprimiria o do catalogo por cima do que o analista escreveu"
    )
    # E OS OUTROS PAINEIS NAO SE MEXEM: a cena edita UM, e o resto tem de continuar com irmao e com o
    # mesmo texto. Sem isto, "a renomeacao passa" poderia estar verde porque TUDO passa.
    intactos = [pid for pid in cena["antes"] if pid != alvo]
    assert intactos, "a cena ficou sem painel de controle"
    mexidos = [pid for pid in intactos
               if cena["depois"][pid]["titulo"] != cena["antes"][pid]["titulo"]
               or not cena["depois"][pid].get("mensagens")]
    assert not mexidos, f"a renomeacao de um painel afetou outros: {mexidos}"


def test_o_titulo_do_analista_continua_por_cima_depois_da_ida_e_volta(tmp_path):
    """O AUTORAL SOBREVIVE A IDA-E-VOLTA, que e o terceiro eixo da invariante.

    A reposicao compara o que chegou com a leitura QUE A TELA RECEBEU -- e essa leitura ja tem o texto
    do analista por cima (`_painel_lido` aplica `_own_panel_text`). Se ela comparasse com a
    renderizacao crua, o titulo do analista seria lido como edicao nova a cada ida-e-volta, e o irmao
    seria solto sem ninguem ter editado nada.

    Motivo esperado, se falhar: a comparacao do eco deixou de passar por `_own_panel_text`.
    """
    def editar(service, analise, alvo):
        service.update_texts(analise, "painel", alvo, {"titulo": TITULO_DO_ANALISTA})

    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo

    patch = MonkeyPatch()
    pseudo._registrar_pseudo(patch)
    golden.congelar(patch)
    service, analise, _pasta = golden.construir_analise(tmp_path / "autoral",
                                                        _base_do_golden(BASE_DA_IDA_E_VOLTA))
    try:
        interno = service._load(analise)
        interno[mensagens.CAMPO_DO_IDIOMA] = pseudo.PSEUDO
        service._save(interno)
        alvo = next(painel["id"] for painel in interno["paineis"] if painel.get("mensagens"))
        gravado_antes = next(painel["titulo"] for painel in interno["paineis"]
                             if painel["id"] == alvo)
        editar(service, analise, alvo)
        vista = service.get(analise)
        lido = next(painel for painel in vista["paineis"] if painel["id"] == alvo)
        assert lido["titulo"] == TITULO_DO_ANALISTA, (
            f"a leitura nao trouxe o titulo do analista: {lido['titulo']!r}"
        )
        service.update_panels(analise, [{"id": painel["id"], "titulo": painel["titulo"],
                                         "tipo": painel["tipo"], "sql": painel["sql"],
                                         "visual": painel.get("visual")}
                                        for painel in vista["paineis"]])
        depois = next(painel for painel in service._load(analise)["paineis"]
                      if painel["id"] == alvo)
        assert depois["titulo"] == gravado_antes, (
            f"o titulo GRAVADO mudou com o texto do analista por cima: {depois['titulo']!r}, antes "
            f"{gravado_antes!r}"
        )
        assert (depois.get("mensagens") or {}).get("titulo"), (
            "o irmao foi solto so porque o analista tinha titulo proprio: a comparacao do eco deixou "
            "de passar por `_own_panel_text`"
        )
        de_novo = next(painel for painel in service.get(analise)["paineis"]
                       if painel["id"] == alvo)
        assert de_novo["titulo"] == TITULO_DO_ANALISTA, (
            f"depois da ida-e-volta a leitura perdeu o titulo do analista: {de_novo['titulo']!r}"
        )
    finally:
        service.shutdown()
        patch.undo()


def test_a_troca_de_tipo_de_grafico_nao_reescreve_o_gravado(tmp_path):
    """O SEGUNDO PONTO DE ENTRADA: `update_visual` tem a mesma classe de defeito que `update_panels`.

    A auditoria mediu so `update_panels`, mas `update_visual` substitui `panel["visual"]` INTEIRO pelo
    que a tela manda -- e a tela manda a legenda, a janela e a unidade JA RENDERIZADAS. Sem a mesma
    reposicao, trocar o tipo de grafico de uma analise em outro idioma gravaria o texto renderizado por
    cima do gravado, exatamente como a ida-e-volta de painel fazia.

    O QUE ESTE CASO PEGA e o que ele NAO PEGA: ele pega o eco de `visual` gravando em `update_visual`.
    Ele NAO pega o titulo -- `update_visual` nao o recebe da tela, e por isso o sitio arbitra so os
    campos de `visual` (veja o parametro `campos` de `_sem_eco_do_irmao`).

    Motivo esperado, se falhar: `update_visual` deixou de repor, ou passou a arbitrar tambem o titulo e
    soltou o irmao dele a cada troca de tipo.
    """
    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo

    patch = MonkeyPatch()
    pseudo._registrar_pseudo(patch)
    golden.congelar(patch)
    service, analise, _pasta = golden.construir_analise(tmp_path / "visual",
                                                        _base_do_golden(BASE_DA_IDA_E_VOLTA))
    try:
        interno = service._load(analise)
        interno[mensagens.CAMPO_DO_IDIOMA] = pseudo.PSEUDO
        service._save(interno)
        # O ALVO E DERIVADO: o primeiro painel de GRAFICO que tem irmao de legenda. Por nome fixo, um
        # painel que saisse da base trocaria a cena em silencio.
        alvo = next(painel for painel in interno["paineis"]
                    if painel["tipo"] != "indicador"
                    and "legenda" in (painel.get("mensagens") or {}))
        antes = dict(alvo["visual"])
        irmao_antes = dict(alvo["mensagens"])
        lido = next(painel for painel in service.get(analise)["paineis"]
                    if painel["id"] == alvo["id"])
        assert lido["visual"]["legenda"] != antes["legenda"], (
            "a leitura trouxe a MESMA legenda que esta gravada, entao esta cena nao distingue eco de "
            "gravado -- ela precisa de uma analise em idioma que renderize diferente"
        )
        # O TIPO E DERIVADO do que o proprio produto considera compativel com os dados daquele painel:
        # mandar o tipo de hoje pode ser recusado quando `clean_visual` muda o eixo, e a cena reprovaria
        # por compatibilidade em vez de medir a reposicao.
        from safe_analytics.analysis import compatible_charts

        resultado = (interno.get("resultado") or {}).get("paineis", {}).get(alvo["id"]) or {}
        tipos = compatible_charts({**alvo, "visual": lido["visual"]}, resultado)
        assert tipos, f"o produto nao considera tipo nenhum compativel com {alvo['id']}; a cena perdeu o pe"
        service.update_visual(analise, alvo["id"], sorted(tipos)[0], dict(lido["visual"]))
        depois = next(painel for painel in service._load(analise)["paineis"]
                      if painel["id"] == alvo["id"])
        assert depois["visual"].get("legenda") == antes["legenda"], (
            f"a legenda GRAVADA mudou na troca de tipo: {depois['visual'].get('legenda')!r}, antes "
            f"{antes['legenda']!r}"
        )
        assert (depois.get("mensagens") or {}) == irmao_antes, (
            f"o irmao mudou na troca de tipo: {depois.get('mensagens')!r}, antes {irmao_antes!r}"
        )
    finally:
        service.shutdown()
        patch.undo()


# O que a FORMA de nome de coluna aceita e o que ela recusa, escrito como CENA e nao como adjetivo.
# Cada entrada e (valor, aceita). Os tres primeiros sao o achado da reconferencia da PR #21: a forma
# admite digito puro e `snake_case` qualquer, e os dois PODEM carregar dado de pessoa. Nenhum valor
# aqui e dado real -- sao formas sinteticas escolhidas para exercitar a regra.
FORMAS_DE_COLUNA = (
    ("valor_venda", True),
    ("123456789", True),
    ("cpf_12345678900", True),
    ("nome_da_pessoa_zz", True),
    ("Valor de venda", False),
    ("coluna com espaco", False),
    ("acentuação", False),
    ("", False),
)


def test_a_forma_de_nome_de_coluna_aceita_o_que_ela_aceita():
    """A FORMA E DESCRITA PELO QUE ELA FAZ, nao pelo que seria conveniente dizer que ela faz.

    O ACHADO QUE ESTE CASO PRENDE: a declaracao da lacuna de `col_*` dizia que o que passa pelo
    saneamento "nao e texto de cliente". Medido na reconferencia da PR #21, isso e FALSO -- a forma
    `[a-z0-9_]+` admite digito puro e `snake_case` qualquer, e os dois podem carregar dado de pessoa.
    O que protege o campo nao e a forma ser inocente: e QUEM CHAMA JA CONTROLAR O TITULO, que ele pode
    escrever direto, sem irmao nenhum. A capacidade que o `col_*` acrescenta e zero.

    Com esta tabela, a frase da declaracao passa a ter instrumento: se alguem apertar a forma achando
    que ela filtra dado de pessoa, as tres primeiras linhas reprovam e dizem que o filtro nunca foi
    esse; se alguem a afrouxar, as cinco ultimas reprovam.

    Motivo esperado, se falhar: `mensagens.NOME_DE_COLUNA` mudou. Remeca a tabela E releia a
    declaracao de `service._irmao_de_painel`, porque as duas falam da mesma regra.
    """
    errados = [(valor, aceita) for valor, aceita in FORMAS_DE_COLUNA
               if mensagens.e_nome_de_coluna(valor) is not aceita]
    assert not errados, (
        "a forma de nome de coluna mudou de comportamento nestas cenas (valor, aceita esperado): "
        f"{errados}"
    )
    # E A TABELA TEM OS DOIS LADOS: so aceites, ou so recusas, nao distinguiria regra nenhuma.
    assert any(aceita for _valor, aceita in FORMAS_DE_COLUNA)
    assert any(not aceita for _valor, aceita in FORMAS_DE_COLUNA)
