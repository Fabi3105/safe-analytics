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

import inspect
import subprocess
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
        velho["negocio"]["versao"] = negocio.BUSINESS_VERSION - 1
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

    Motivo esperado, se falhar: o parametro saiu, ou mudou de nome. Sem ele, as tres chamadas a
    `level_labels` de dentro de `level_panels` voltariam a cair no portugues CALADO.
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
            doc["negocio"]["versao"] = negocio.BUSINESS_VERSION - 1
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
            velho["negocio"]["versao"] = negocio.BUSINESS_VERSION - 1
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
