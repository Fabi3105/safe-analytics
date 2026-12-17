"""(B) O nome legivel de uma coluna por IDIOMA: o inventario do modulo e a guarda do portugues.

O COMMIT 1 DESTA PR escreveu aqui a caracterizacao de que `friendly_name`, `labels_for`, `_base` e
`_english` NAO recebiam idioma. ESTE COMMIT INVERTE essa afirmacao: as quatro recebem, e a inversao e
medida nos dois sentidos -- o caso de assinatura era verde antes do conserto e so passa a ser verde
na forma invertida depois dele. Zero pulados e nenhum `xfail`: `scripts/trava_ci.py` le `<skipped>`
como suite que encolheu e reprova o job.

O QUE ESTE ARQUIVO PRENDE, e sao propriedades DISTINTAS. A distincao esta escrita porque, sem ela,
uma contagem de cobertura vira argumento para apagar a unica testemunha de uma delas:

  1. UMA ERA: a assinatura das quatro funcoes. Afirmacao sobre a FORMA do modulo, por
     `inspect.signature`. Prende "nada mudou nesta assinatura desde este commit" -- nao prende origem
     de texto nenhum.
  2. UMA ORIGEM: o portugues que cada entrada de `PHRASES` entrega, e o que a amostra derivada das
     bases do golden e da grade de frases entrega, byte a byte, contra LITERAL CONGELADO NESTE
     ARQUIVO. Prende "o texto saiu do produto e bate com o que estava escrito quando foi medido".
  3. UM RAMO DE GRAMATICA: o colapso de `(Mediana|Média) de (média|Média) de` em `relabel`, que e
     literal em portugues. Prende "este ramo EXISTE e dispara", medido, e nao suposto -- e e sobre
     essa medida que a gaveta "fora com condicao de saida" do inventario se apoia.
  4. UM INVENTARIO: cada tabela e cada sitio de concordancia de `rotulos.py` numa das tres gavetas,
     com a medida ao lado e o nome do caso que a re-mede. Prende "nada do modulo ficou fora de toda
     prova", e a completude dele e DERIVADA do modulo, nao uma lista um nivel acima.
  5. UM INVARIANTE: idioma disponivel implica catalogo de rotulos completo para ele. Prende o estado
     perigoso -- `en-US` entrando em `IDIOMAS_DISPONIVEIS` antes de o catalogo dele existir.

`level_labels` NAO ESTA AQUI, de proposito e por decisao do Mestre (16/12). Quem lhe da `idioma` e a
PR A2, e caracterizacao de assinatura se atribui a UMA PR so. Nao a cite como caracterizada aqui.

## O MECANISMO QUE TODA PROVA DE CARACTERIZACAO DESTE ARQUIVO CARREGA (C2, ditado pelo Mestre)

Na PR A1 uma testemunha deste tipo passou A VAZIO: o lado "antigo" era sintetizado chamando o mesmo
`render` que o teste exercitava, entao a prova comparava dois caminhos de leitura do MESMO head --
verde, provando nada. Custou auditoria dirigida, reconferencia externa e duas rodadas. As quatro
regras que saem dali valem em cada caso abaixo:

  1. O LADO ANTIGO VEM DE FORA DO CODIGO SOB TESTE. Aqui ele e literal congelado neste arquivo
     (`PORTUGUES_DA_AMOSTRA`, `PORTUGUES_DOS_PLANTADOS`, `INGLES_DOS_PLANTADOS`), nunca produzido por
     chamada ao produto. Uma tabela gerada por `{c: friendly_name(c) for c in ...}` compararia o
     produto consigo mesmo.
  2. CANARIO DE CORRUPCAO COM CONTAGEM DE ACERTOS. Cada testemunha aplica a cena que DEVERIA
     quebra-la e conta quantas folhas a cena casou. Cena que casa ZERO deixaria a prova verde, e esse
     verde seria lido como cobertura: entao contagem zero ABORTA, nomeando a cena.
  3. O CANARIO E ESCRITO NA FORMA QUE O PRODUTO USA DE VERDADE, resolvida LENDO O SITIO. Na A1 a cena
     foi escrita sobre a forma percentual enquanto o sitio usava a forma numero: casou zero folhas,
     passou, e quase virou "ausencia de cobertura" por engano. ESTE COMMIT MUDOU A FORMA DE DUAS
     CENAS, e por isso: com o texto migrado, corromper o VALOR de `PHRASES` nao muda rotulo nenhum --
     o valor da tabela deixou de ser o que o rotulo le. Agora cada tabela migrada tem DUAS cenas, a
     da PERTINENCIA (esvaziar a tabela) e a do TEXTO (corromper a familia de chaves no catalogo), e
     as duas sao contadas.
  4. AS CONTAGENS SAO PINADAS POR IGUALDADE, nunca por piso. `>= 1` deixaria a cena encolher sem nada
     ficar vermelho, que e a classe do marcador do README.

MEDIDO, e por isso a cena de `FEMININE` tem as colunas `*_total` de nucleo feminino: sem elas,
esvaziar `FEMININE` casava ZERO folhas e a testemunha daquela tabela teria nascido vazia.

NENHUMA CENA TOCA ARQUIVO DO REPOSITORIO. As bases do golden sao escritas em diretorio temporario do
pytest, com trinta linhas, e so o CABECALHO delas e lido: o que esta amostra precisa e o nome das
colunas, nao o conteudo. As cenas de catalogo trocam o objeto EM MEMORIA e desfazem no fim.
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path
from typing import NamedTuple

import pytest

import golden_documentos as golden
import test_frases_do_resumo as frases
from safe_analytics import mensagens, rotulos

CATALOGO = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
# O idioma que esta PR ENSINA O MODULO A FALAR e que o produto ainda NAO oferece. Veja o cabecalho de
# `rotulos.py`: `IDIOMAS_DISPONIVEIS` continua `("pt-BR",)`, entao nenhuma analise pode ter este
# idioma e `service._labels` nunca o passa a ninguem -- quem o alcanca e este arquivo.
INGLES = "en-US"

# ================================================================================================
# A AMOSTRA, DERIVADA -- nunca uma lista a mao
# ================================================================================================
#
# Lista escrita a mao apresentada como enumeracao completa ja produziu achado cinco vezes nesta serie
# (a tabela do cofre, `CAMPOS_DE_IDENTIDADE`, `SUFIXOS_LIDOS`, `FURO_DECLARADO`, o marcador do
# README). Entao as colunas saem de duas fontes que se enumeram sozinhas:
#
#   - o CABECALHO do CSV que cada construtor de base do golden escreve (`golden.BASES`);
#   - as constantes `COLUNAS_*` de `tests/test_frases_do_resumo.py`, por introspecao do modulo.
#
# Coluna nova em qualquer das duas entra na amostra sozinha e reprova nomeando, porque o literal
# congelado nao a tera.

LINHAS_DA_AMOSTRA = 30  # so o cabecalho e lido; trinta linhas e o menor custo que o construtor aceita

# O PARAMETRO DE LINHAS, pelo nome, para a derivacao perguntar a ASSINATURA em vez de supor a forma.
PARAMETRO_DE_LINHAS = "linhas"


def _cabecalho(arquivo: Path) -> list[str]:
    """Os nomes de coluna da primeira linha de um CSV escrito pelo construtor."""
    return arquivo.read_text(encoding="utf-8").splitlines()[0].split(";")


def _colunas_do_golden(raiz: Path) -> set[str]:
    """As colunas de cada base do golden, lidas do cabecalho que o proprio construtor escreve.

    AS BASES NAO TEM TODAS A MESMA FORMA, e a derivacao pergunta em vez de supor. Cinco construtores
    recebem `(caminho, linhas)` e devolvem o CAMINHO de um CSV; o da base de cruzamento recebe so o
    caminho -- ele o usa como PASTA -- e devolve o DESCRITOR da fonte, com uma tabela por arquivo.
    Supor a primeira forma para as seis estourava `TypeError` na sexta, e ler `caminho` como arquivo
    estouraria depois, porque aquele caminho nunca e escrito.

    Decidir pela ASSINATURA e pelo TIPO DE RETORNO, e nao pelo nome da base, e o que faz esta
    derivacao sobreviver a base nova: quem acrescentar uma setima base de cruzamento nao precisa vir
    aqui.
    """
    achadas: set[str] = set()
    for base in golden.BASES:
        alvo = raiz / base.nome
        alvo.mkdir(parents=True, exist_ok=True)
        parametros = inspect.signature(base.construir).parameters
        if PARAMETRO_DE_LINHAS in parametros:
            arquivo = alvo / f"{base.nome}.csv"
            devolvido = base.construir(arquivo, LINHAS_DA_AMOSTRA)
        else:
            devolvido = base.construir(alvo / f"{base.nome}.csv")
        if isinstance(devolvido, dict):
            for tabela in devolvido.get("tabelas") or []:
                achadas.update(_cabecalho(Path(tabela["caminho"])))
        else:
            achadas.update(_cabecalho(Path(devolvido)))
    return achadas


def _colunas_da_grade() -> set[str]:
    """As colunas das bases sinteticas da grade de frases, por introspecao de `COLUNAS_*`."""
    achadas: set[str] = set()
    for nome in dir(frases):
        if nome.startswith("COLUNAS_"):
            achadas.update(coluna for coluna, _tipo in getattr(frases, nome))
    return achadas


@pytest.fixture(scope="module")
def amostra_derivada(tmp_path_factory) -> tuple[str, ...]:
    """As colunas das duas fontes, em ordem. Uma vez por modulo: o construtor escreve arquivo."""
    raiz = tmp_path_factory.mktemp("amostra-de-rotulos")
    return tuple(sorted(_colunas_do_golden(raiz) | _colunas_da_grade()))


# A particao da amostra, medida, por IGUALDADE. Ela existe para a amostra nao encolher em silencio:
# uma base do golden que perdesse colunas deixaria a comparacao concordar com menos.
TAMANHO_DA_AMOSTRA = {"golden": 25, "grade": 15, "uniao": 33}


def test_a_amostra_de_colunas_e_derivada_e_tem_tamanho_pinado(tmp_path_factory, amostra_derivada):
    """A amostra sai das duas fontes e o tamanho dela e exato, nao piso.

    Motivo esperado, se falhar: uma base do golden ou uma base da grade de frases ganhou ou perdeu
    coluna. Atualize o literal congelado e os tres numeros no mesmo commit.
    """
    do_golden = _colunas_do_golden(tmp_path_factory.mktemp("particao-da-amostra"))
    da_grade = _colunas_da_grade()
    medido = {"golden": len(do_golden), "grade": len(da_grade),
              "uniao": len(do_golden | da_grade)}
    assert medido == TAMANHO_DA_AMOSTRA, (
        f"o tamanho da amostra derivada mudou: medido {medido}, declarado {TAMANHO_DA_AMOSTRA}"
    )
    assert set(amostra_derivada) == do_golden | da_grade


# ================================================================================================
# (ii) O PORTUGUES DE HOJE, CONGELADO FORA DO PRODUTO
# ================================================================================================
#
# LITERAL, e nao `{c: friendly_name(c) for c in amostra}`. Este e o lado "antigo" da regra 1 do
# mecanismo C2: ele nao vem de chamada nenhuma ao produto, e por isso a igualdade abaixo nao e dois
# caminhos de leitura do mesmo head. E E ELE QUE SUSTENTA A PROMESSA DESTA PR -- portugues identico
# byte a byte depois de o texto migrar para o catalogo.
PORTUGUES_DA_AMOSTRA = {
    "canal": "Canal",
    "categoria": "Categoria",
    "cliente_id": "Cliente ID",
    "codigo_ibge": "Código ibge",
    "comentario": "Comentario",
    "custo": "Custo",
    "data_entrega": "Data entrega",
    "data_prometida": "Data prometida",
    "data_venda": "Data venda",
    "desconto": "Desconto",
    "dia": "Dia",
    "dias": "Dias",
    "entrega": "Entrega",
    "espera": "Espera",
    "frete_valor": "Frete valor",
    "gasto": "Gasto",
    "id": "Código",
    "indice": "Indice",
    "itens": "Itens",
    "municipio": "Município",
    "nome_cliente": "Nome cliente",
    "nome_municipio": "Nome município",
    "nota": "Nota",
    "pedido_id": "Pedido ID",
    "produto": "Produto",
    "produto_id": "Produto ID",
    "receita": "Receita",
    "regiao": "Região",
    "setor": "Setor",
    "sigla_uf": "Sigla UF",
    "status": "Situação",
    "valor_venda": "Valor venda",
    "vendedor_id": "Vendedor ID",
}

# O INGLES DA MESMA AMOSTRA, congelado do mesmo jeito. RECONGELADO NA PR C, e o motivo e o fim de uma
# queda: ate a PR B este dicionario era DERIVADO do portugues com uma excecao (`status`), porque
# `en-US.json` nao existia e `mensagens.t` caia no idioma padrao por desenho. A propria B escreveu a
# condicao de saida disso. O catalogo ingles entrou, a queda acabou, e as seis colunas abaixo passaram
# a sair do catalogo em vez de cair no portugues.
#
# AGORA ELE E LITERAL E NAO DERIVADO, e a troca importa: derivar do portugues faria a igualdade ser
# dois caminhos de leitura do mesmo head, que e exatamente o que a regra 1 do mecanismo proibe. O lado
# antigo tem de vir de FORA do produto, e e isto aqui.
#
# AS FORMAS MISTAS SAO MEDIDA E ESTAO DECLARADAS, nao descuido: `Nome municipality` e
# `Average of Receita` saem meio em cada idioma porque `nome`, `receita` e `valor venda` sao TOKEN
# PORTUGUES QUE NENHUMA TABELA CONHECE -- o furo (iii-b) que o roteiro declarou como risco 2 e que a B
# registrou na gaveta "fora, com condicao de saida". O catalogo ingles traduz o que ele conhece
# (`municipio` -> `municipality`, a moldura `Média de` -> `Average of`); o que ele nao conhece fica
# como o cliente escreveu, porque nome de coluna do cliente nao se inventa.
INGLES_DA_AMOSTRA = {
    **{coluna: rotulo for coluna, rotulo in PORTUGUES_DA_AMOSTRA.items()
       if coluna not in ("status", "codigo_ibge", "id", "municipio", "nome_municipio", "regiao")},
    # As seis que o catalogo ingles passou a alcancar. `status` ja era da B (caminho `_english`).
    "status": "Status",
    "codigo_ibge": "Code ibge",
    "id": "Code",
    "municipio": "Municipality",
    "nome_municipio": "Nome municipality",
    "regiao": "Region",
}

# OS PLANTADOS, e cada grupo existe por uma medida. A amostra derivada das bases do golden NAO alcanca
# `PHRASES` (cena medida: corromper a familia `rotulos.coluna.*` muda ZERO rotulo dela), nao alcanca
# as molduras, e nao alcanca `MASCULINE`/`FEMININE`. Sem estes, as testemunhas daquelas tabelas
# nasceriam vazias -- que e exatamente o que a regra 2 do mecanismo C2 proibe.
PORTUGUES_DOS_PLANTADOS = {
    # As molduras (`rotulos.moldura.*`), nos sitios `rotulos.py` de `friendly_name` e `labels_for`.
    "qtd_registros": "Quantidade de registros",
    "receita_media": "Média de receita",
    "valor_venda_media": "Média de valor venda",
    "produto_principal": "Produto",
    # A excecao de SIGLA da moldura de media: `base[:2].isupper()` mantem a caixa.
    "uf_media": "Média de UF",
    "pib_media": "Média de PIB",
    # `UPPER`, inclusive o glifo WinAnsi de `m2`.
    "cep": "CEP",
    "pib": "PIB",
    "m2": "M²",
    # `PHRASES` -> `rotulos.coluna.*`, inclusive as duas entradas com `m²` dentro.
    "area_m2": "Área (m²)",
    "preco_m2": "Preço por m²",
    "seller_state": "Estado do vendedor",
    "customer_id": "Código do cliente no pedido",
    "order_id": "Pedido",
    # `ENGLISH` com nucleo MASCULINO (`do`) e com nucleo FEMININO (`da`) -- as duas tabelas de genero
    # e as tres preposicoes de `rotulos.preposicao.*` saem daqui.
    "orders_total": "Total do pedido",
    "order_total": "Total do pedido",
    "employee_total": "Total do funcionário",
    "payment_total": "Total do pagamento",
    "review_total": "Total da avaliação",
    "city_total": "Total da cidade",
    "company_total": "Total da empresa",
    "store_total": "Total da loja",
    "branch_total": "Total da filial",
    "category_total": "Total da categoria",
    # `PORTUGUESE` -> `rotulos.palavra.*` e o token que NENHUMA tabela conhece: sai como esta.
    "qty": "Quantidade",
    "quantity": "Quantidade",
    "coluna_desconhecida": "Coluna desconhecida",
    "average_of_receita": "Average of receita",
    # O PAR DA COLISAO SO EM INGLES: DISTINTOS em portugues (a preposicao do genero entra num e nao
    # no outro) e IDENTICOS em ingles, porque la o `id` sai do nome e os dois viram a mesma coisa.
    "store_city": "Cidade da loja",
    "store_city_id": "Cidade loja",
}

# O INGLES DOS MESMOS PLANTADOS, congelado. A leitura desta tabela e o inventario em forma de dado, e
# ela MUDOU DE SENTIDO NA PR C: ate a B, linha que repetia o portugues era texto CATALOGADO caindo no
# padrao, porque `en-US.json` nao existia. Agora o catalogo existe e essas linhas saem TRADUZIDAS --
# as dez que mudaram estao agrupadas abaixo com o que cada uma prova. O que continua repetindo o
# portugues e so a gaveta NEUTRA (sigla, token que nenhuma tabela conhece) e o que o catalogo nao
# conhece, e ai a repeticao e a MEDIDA e nao mais uma espera.
INGLES_DOS_PLANTADOS = {
    # Molduras, agora de `rotulos.moldura.*` em ingles. A CAIXA ja mudava na B, porque caixa e
    # GRAMATICA e mora em `GRAMATICAS`; o TEXTO da moldura e que passou a vir do catalogo ingles.
    #
    # AS TRES FORMAS MISTAS SAO O FURO (iii-b) DECLARADO, visivel: "Average of Receita",
    # "Average of Valor venda" e "Average of UF" traduzem a MOLDURA e mantem o nome que o cliente deu
    # a coluna. `receita`, `valor`, `venda` nao estao em tabela nenhuma, e nome de coluna do cliente
    # nao se inventa -- e a mesma razao pela qual o nome da ANALISE tambem nao e traduzido.
    "qtd_registros": "Number of records",
    "receita_media": "Average of Receita",
    "valor_venda_media": "Average of Valor venda",
    "produto_principal": "Produto",
    "uf_media": "Average of UF",
    "pib_media": "Average of PIB",
    # `UPPER`: gaveta NEUTRA, identico nos dois idiomas.
    "cep": "CEP",
    "pib": "PIB",
    "m2": "M²",
    # `rotulos.coluna.*`: catalogado, e agora em ingles. As duas entradas com `m²` dentro mantem o
    # glifo WinAnsi, que e o que atravessa o extrator de texto do golden.
    "area_m2": "Area (m²)",
    "preco_m2": "Price per m²",
    "seller_state": "Seller state",
    "customer_id": "Customer code on the order",
    "order_id": "Order",
    # `_english`: O QUE A B PRODUZ SOZINHA. A chave de `ENGLISH` sai, o valor nunca e lido, e nem
    # `MASCULINE` nem `FEMININE` sao consultadas -- nao ha `do`/`da` nenhum nestas dez linhas.
    "orders_total": "Orders total",
    "order_total": "Order total",
    "employee_total": "Employee total",
    "payment_total": "Payment total",
    "review_total": "Review total",
    "city_total": "City total",
    "company_total": "Company total",
    "store_total": "Store total",
    "branch_total": "Branch total",
    "category_total": "Category total",
    "qty": "Qty",
    "quantity": "Quantity",
    # Token que nenhuma tabela conhece: sai como esta, nos dois idiomas.
    "coluna_desconhecida": "Coluna desconhecida",
    "average_of_receita": "Average of receita",
    # A COLISAO: os dois viram o MESMO rotulo em ingles, e sao distintos em portugues.
    "store_city": "Store city",
    "store_city_id": "Store city",
}


def test_o_portugues_da_amostra_derivada_bate_com_o_literal_congelado(amostra_derivada):
    """(ii) A PROMESSA DESTA PR: o rotulo de cada coluna da amostra em `pt-BR`, byte a byte.

    Motivo esperado, se falhar: a migracao do texto para o catalogo mudou portugues entregue. Esta e
    a prova que separa "o texto mudou de lugar" de "o texto mudou".
    """
    assert set(amostra_derivada) == set(PORTUGUES_DA_AMOSTRA), (
        "a amostra derivada e o literal congelado divergiram:\n"
        f"  so na amostra: {sorted(set(amostra_derivada) - set(PORTUGUES_DA_AMOSTRA))}\n"
        f"  so no literal: {sorted(set(PORTUGUES_DA_AMOSTRA) - set(amostra_derivada))}"
    )
    medido = {coluna: rotulos.friendly_name(coluna) for coluna in amostra_derivada}
    assert medido == PORTUGUES_DA_AMOSTRA, _diferenca(medido, PORTUGUES_DA_AMOSTRA)


def test_o_portugues_dos_casos_plantados_bate_com_o_literal_congelado():
    """(ii) Os ramos que a amostra derivada NAO alcanca: molduras, siglas, genero e `PHRASES`.

    Motivo esperado, se falhar: um dos ramos de `friendly_name` mudou de texto. Cada grupo aqui
    existe porque uma cena de corrupcao casava zero folhas sem ele.
    """
    medido = {coluna: rotulos.friendly_name(coluna) for coluna in PORTUGUES_DOS_PLANTADOS}
    assert medido == PORTUGUES_DOS_PLANTADOS, _diferenca(medido, PORTUGUES_DOS_PLANTADOS)


def test_o_ingles_da_amostra_e_dos_plantados_bate_com_o_literal_congelado(amostra_derivada):
    """O INGLES QUE ESTA PR PRODUZ, congelado do mesmo jeito e pela mesma regra.

    Motivo esperado, se falhar: a gramatica inglesa mudou, ou uma chave de catalogo passou (ou
    deixou) de cair no `pt-BR`. A segunda e o que a PR C vai mudar de proposito: quando `en-US.json`
    existir, as linhas catalogadas deixam de repetir o portugues, e e aqui que isso aparece.
    """
    medido = {coluna: rotulos.friendly_name(coluna, idioma=INGLES) for coluna in amostra_derivada}
    assert medido == INGLES_DA_AMOSTRA, _diferenca(medido, INGLES_DA_AMOSTRA)
    medido = {coluna: rotulos.friendly_name(coluna, idioma=INGLES)
              for coluna in INGLES_DOS_PLANTADOS}
    assert medido == INGLES_DOS_PLANTADOS, _diferenca(medido, INGLES_DOS_PLANTADOS)


# ================================================================================================
# (i) AS CINQUENTA ENTRADAS DE `PHRASES`, uma a uma
# ================================================================================================
#
# POR QUE SEPARADO DA AMOSTRA, e a razao e medida: a amostra derivada das bases do golden e da grade
# de frases nao toca `PHRASES` em coluna nenhuma. Entao a cobertura de `PHRASES` sai daqui, e a
# contagem e exata.
ENTRADAS_DE_PHRASES = 50


def test_cada_entrada_de_phrases_sai_inteira_de_friendly_name():
    """(i) `friendly_name(nome) == PHRASES[nome]` para as cinquenta entradas, e sao cinquenta.

    DEPOIS DA MIGRACAO ESTA IGUALDADE MUDOU DE SENTIDO, e e por isso que ela fica: antes ela dizia
    "a primeira porta de `_base` devolve a entrada da tabela sem tocar nela"; agora ela diz "o
    CATALOGO e a TABELA entregam o mesmo texto no caminho do produto". A igualdade estatica entre as
    duas fontes esta em `test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo`; esta aqui
    e pelo caminho que o produto percorre, e as duas juntas fecham os dois sentidos.

    Motivo esperado, se falhar: alguem editou a redacao de um nome de coluna num dos dois lugares, ou
    acrescentou (ou tirou) uma entrada.
    """
    assert len(rotulos.PHRASES) == ENTRADAS_DE_PHRASES, (
        f"`PHRASES` tem {len(rotulos.PHRASES)} entrada(s) e esta declarado {ENTRADAS_DE_PHRASES}; "
        "o corpo da PR e o inventario das gavetas citam este numero"
    )
    erradas = {nome: (rotulos.friendly_name(nome), texto)
               for nome, texto in rotulos.PHRASES.items()
               if rotulos.friendly_name(nome) != texto}
    assert not erradas, (
        "entrada(s) de `PHRASES` que `friendly_name` nao devolve inteira: "
        + ", ".join(f"{n!r}: devolveu {d!r}, tabela diz {e!r}" for n, (d, e) in sorted(erradas.items()))
    )


# ================================================================================================
# (iii) A CARACTERIZACAO DE ASSINATURA -- INVERTIDA NESTE COMMIT
# ================================================================================================
#
# ESCOPO FECHADO POR DECISAO DO MESTRE (16/12): quatro funcoes, e `level_labels` fora.
FUNCOES_CARACTERIZADAS = ("friendly_name", "labels_for", "_base", "_english")
PARAMETRO = "idioma"


def _com_parametro_de_idioma() -> list[str]:
    """As funcoes caracterizadas cuja assinatura TEM `idioma`, por `inspect.signature`.

    No commit 1 desta PR a afirmacao era lista VAZIA. Agora e as quatro, em ordem.
    """
    return [nome for nome in FUNCOES_CARACTERIZADAS
            if PARAMETRO in inspect.signature(getattr(rotulos, nome)).parameters]


def test_as_quatro_funcoes_de_rotulo_recebem_idioma():
    """(iii) A INVERSAO: as quatro recebem `idioma`, e o padrao de cada uma e o idioma padrao.

    Motivo esperado, se falhar: alguem tirou o parametro de uma delas, e com isso um caminho do
    produto voltou a nao poder falar outra lingua -- calado, imprimindo portugues.
    """
    assert len(FUNCOES_CARACTERIZADAS) == 4, "o escopo da caracterizacao e de quatro funcoes"
    assert _com_parametro_de_idioma() == list(FUNCOES_CARACTERIZADAS), (
        f"funcao(oes) de rotulo sem {PARAMETRO!r} na assinatura: "
        f"{sorted(set(FUNCOES_CARACTERIZADAS) - set(_com_parametro_de_idioma()))}"
    )
    # E O PADRAO E O IDIOMA PADRAO, e nao qualquer coisa: parametro com padrao errado seria pior que
    # parametro ausente -- o chamador que esquecesse de passar escreveria na lingua errada em vez de
    # escrever na certa.
    for nome in FUNCOES_CARACTERIZADAS:
        padrao = inspect.signature(getattr(rotulos, nome)).parameters[PARAMETRO].default
        assert padrao == mensagens.IDIOMA_PADRAO, (
            f"`rotulos.{nome}` tem {PARAMETRO!r} com padrao {padrao!r} e devia ser "
            f"{mensagens.IDIOMA_PADRAO!r}"
        )


def test_o_canario_da_caracterizacao_de_assinatura_casa_as_quatro(monkeypatch):
    """O CANARIO COM CONTAGEM: a cena que deveria quebrar a caracterizacao casa as QUATRO funcoes.

    A CENA E A VOLTA AO ESTADO ANTERIOR AO CONSERTO, que e a forma que o sitio de verdade tinha em
    `0def2ee` e nao "uma funcao qualquer com um parametro a menos": cada uma das quatro perde o
    `idioma`.

    Motivo esperado, se falhar: a cena deixou de casar. Contagem ZERO significaria que a
    caracterizacao nao enxerga a mudanca que ela existe para enxergar, e nesse caso o verde do caso
    acima seria lido como cobertura de uma propriedade que ninguem prende.
    """
    def _dublo_sem_idioma(*_args, **_kwargs):
        return ""

    for nome in FUNCOES_CARACTERIZADAS:
        monkeypatch.setattr(rotulos, nome, _dublo_sem_idioma)
    acertos = [nome for nome in FUNCOES_CARACTERIZADAS if nome not in _com_parametro_de_idioma()]
    assert len(acertos) == len(FUNCOES_CARACTERIZADAS), (
        f"a cena de corrupcao casou {len(acertos)} de {len(FUNCOES_CARACTERIZADAS)} funcao(oes) "
        f"({acertos}). Cena que casa zero deixa a caracterizacao verde a vazio."
    )


# ================================================================================================
# OS CANARIOS DAS TESTEMUNHAS DE TEXTO, COM CONTAGEM DE ACERTOS POR CENA
# ================================================================================================
#
# Cada cena corrompe UM sitio, NA FORMA EM QUE O PRODUTO O CONSULTA, e a contagem diz quantas folhas
# de cada conjunto a cena casou. As contagens sao pinadas por IGUALDADE e medidas nesta PR. Zero em
# todas as colunas de uma cena ABORTA.
#
# AS TABELAS MIGRADAS TEM DUAS CENAS CADA, e a divisao e o conserto deste commit: depois da migracao,
# `PHRASES` guarda a PERTINENCIA (`name in PHRASES`, `rotulos.py`) e o catalogo guarda o TEXTO
# (`mensagens.t(f"{PREFIXO_DA_COLUNA}{name}", idioma)`). Corromper so o valor da tabela nao mudaria
# rotulo nenhum -- a cena do commit 1 ficaria verde a vazio na forma nova.
#
# A FORMA DE CADA CENA FOI RESOLVIDA LENDO O SITIO:
#
#   - `PHRASES`/`PORTUGUESE` sao lidas por PERTINENCIA; esvazia-las derruba a porta de catalogo e o
#     nome cai no caminho dos tokens.
#   - o catalogo e lido por `mensagens.t`, que resolve a chave no objeto `mensagens.CATALOGOS`; a
#     cena troca esse objeto EM MEMORIA, que e o unico lugar onde `t` olha.
#   - `ENGLISH` e lida por VALOR em `pt-BR` e por CHAVE em `en-US`: a cena corrompe o valor, que e o
#     que chega ao rotulo portugues.
#   - `UPPER` e consultada por pertinencia, antes de `PORTUGUESE`; esvazia-la derruba a sigla E o
#     glifo de `m2`, e faz `id` cair no caminho de `[a-z]+\\d+` dentro de `pedido_id`.
#   - `MASCULINE`/`FEMININE` so escolhem a preposicao em `_english`: esvazia-las troca `do`/`da` por
#     `de`, e nada mais.
# POR QUE `PHRASES esvaziada` DA 36 E NAO 50, e nao e furo: esvaziar a tabela nao APAGA o rotulo, ela
# tira o nome da primeira porta de `_base` e o faz cair no caminho dos TOKENS. Para 14 das 50 entradas
# o caminho dos tokens escreve EXATAMENTE o mesmo texto -- `order_id` da "Pedido" pela tabela e
# "Pedido" por `_english(["order", "id"])`, e assim por diante --, entao o rotulo nao muda e a cena nao
# as conta. A unidade e ENTRADA DE `PHRASES` cujo rotulo mudou, e as 14 que nao mudaram sao a medida de
# quanto da tabela e redundante com a gramatica, nao de quanto a cena deixou passar.
CENAS_DO_CANARIO = {
    "PHRASES esvaziada": {"amostra": 0, "plantados": 3, "phrases": 36},
    "catalogo de rotulos.coluna corrompido": {"amostra": 0, "plantados": 5, "phrases": 50},
    "PORTUGUESE esvaziada": {"amostra": 4, "plantados": 0, "phrases": 0},
    "catalogo de rotulos.palavra corrompido": {"amostra": 4, "plantados": 0, "phrases": 0},
    "catalogo de rotulos.moldura corrompido": {"amostra": 1, "plantados": 5, "phrases": 0},
    "catalogo de rotulos.preposicao corrompido": {"amostra": 0, "plantados": 11, "phrases": 0},
    "ENGLISH com o valor corrompido": {"amostra": 1, "plantados": 14, "phrases": 0},
    "UPPER esvaziada": {"amostra": 5, "plantados": 5, "phrases": 0},
    "MASCULINE esvaziada": {"amostra": 0, "plantados": 4, "phrases": 0},
    "FEMININE esvaziada": {"amostra": 0, "plantados": 7, "phrases": 0},
}

# AS TABELAS DO MODULO QUE NAO SAO TEXTO, e por isso nao tem cena de corrupcao de texto: a gramatica
# e o conjunto de idiomas que a declara. Elas tem prova propria
# (`test_o_conjunto_de_idiomas_com_gramatica_e_pinado_por_igualdade`), e e por isso que a completude
# das cenas as exclui NOMEANDO, em vez de a lista de cenas simplesmente nao as ter.
TABELAS_QUE_NAO_SAO_TEXTO = ("GRAMATICAS", "IDIOMAS_COM_GRAMATICA")


def _aplicar_cena(monkeypatch, cena: str) -> None:
    """A cena de corrupcao, na forma em que o produto consulta o sitio."""
    if cena.startswith("catalogo de "):
        prefixo = cena.split()[2] + "."
        monkeypatch.setitem(
            mensagens.CATALOGOS, mensagens.IDIOMA_PADRAO,
            mensagens.Catalogo(
                CATALOGO.idioma,
                {chave: (f"{texto} CORROMPIDO" if chave.startswith(prefixo) else texto)
                 for chave, texto in CATALOGO.mensagens.items()},
                CATALOGO.pendentes,
            ),
        )
        return
    tabela = cena.split()[0]
    if cena.endswith("esvaziada"):
        monkeypatch.setattr(rotulos, tabela, type(getattr(rotulos, tabela))())
    elif tabela == "ENGLISH":
        monkeypatch.setattr(rotulos, "ENGLISH",
                            {k: f"{v}corrompido" for k, v in rotulos.ENGLISH.items()})
    else:  # pragma: no cover - cena desconhecida e defeito de escrita, nao estado do produto
        raise AssertionError(f"cena sem receita: {cena!r}")


@pytest.mark.parametrize("cena", sorted(CENAS_DO_CANARIO))
def test_cada_cena_de_corrupcao_casa_a_contagem_declarada(cena, monkeypatch, amostra_derivada):
    """A REGRA 2 DO MECANISMO C2: cena aplicada, acertos contados, zero ABORTA.

    Motivo esperado, se falhar: a cena passou a casar outra quantidade de folhas. Se subiu, a
    testemunha cobre mais e a linha sobe junto; se caiu para zero em todas as colunas, o sitio deixou
    de ser alcancado e a testemunha dele esta verde A VAZIO -- o defeito que custou duas rodadas na
    PR A1.
    """
    antes = {
        "amostra": {c: rotulos.friendly_name(c) for c in amostra_derivada},
        "plantados": {c: rotulos.friendly_name(c) for c in PORTUGUES_DOS_PLANTADOS},
        "phrases": {c: rotulos.friendly_name(c) for c in rotulos.PHRASES},
    }
    _aplicar_cena(monkeypatch, cena)
    medido = {grupo: sum(1 for coluna, rotulo in valores.items()
                         if rotulos.friendly_name(coluna) != rotulo)
              for grupo, valores in antes.items()}
    assert sum(medido.values()) > 0, (
        f"a cena {cena!r} casou ZERO folha em todos os grupos. Cena que nao casa nada deixa a "
        "testemunha daquele sitio verde a vazio, e esse verde seria lido como cobertura."
    )
    assert medido == CENAS_DO_CANARIO[cena], (
        f"a cena {cena!r} mudou de alcance: medido {medido}, declarado {CENAS_DO_CANARIO[cena]}"
    )


def test_nenhuma_cena_do_canario_fica_sem_sitio_e_nenhum_sitio_fica_sem_cena():
    """A COMPLETUDE DAS CENAS, derivada do modulo e das familias DECLARADAS: sitio novo exige cena nova.

    O ALCANCE REAL, e ele e menor do que a versao anterior desta frase prometia -- achado da
    auditoria. Este caso compara as cenas contra `vars(rotulos)` e contra `CHAVES_DE_ROTULOS`, que e
    uma tabela DESTE arquivo. Familia nova no catalogo que ninguem declare aqui deixa este caso VERDE:
    ele nao le o catalogo, le a declaracao. Quem reprova nomeando a chave e
    `test_as_chaves_de_rotulos_do_catalogo_tem_contagem_exata_por_familia`, que varre
    `mensagens.chaves` e acusa chave de rotulo fora de toda familia declarada.

    A frase errada era pior que as outras do mesmo achado: "motivo esperado, se falhar" que aponta
    para a causa errada e o que torna um vermelho ilegivel, e foi disso que a PR A1 pagou uma rodada.

    Motivo esperado, se falhar: `rotulos.py` ganhou (ou perdeu) uma tabela de modulo em caixa alta, ou
    alguem declarou em `CHAVES_DE_ROTULOS` uma familia sem cena (ou o contrario). Tabela de texto sem
    cena de corrupcao e tabela cuja testemunha ninguem mediu.
    """
    do_modulo = {nome for nome in vars(rotulos)
                 if nome.isupper() and isinstance(getattr(rotulos, nome), (dict, set, frozenset))
                 and nome not in TABELAS_QUE_NAO_SAO_TEXTO}
    das_cenas = {cena.split()[0] for cena in CENAS_DO_CANARIO if not cena.startswith("catalogo")}
    assert do_modulo == das_cenas, (
        "as tabelas de texto de `rotulos.py` e as cenas do canario divergiram:\n"
        f"  tabela sem cena: {sorted(do_modulo - das_cenas)}\n"
        f"  cena sem tabela: {sorted(das_cenas - do_modulo)}"
    )
    das_familias = {cena.split()[2] + "." for cena in CENAS_DO_CANARIO if cena.startswith("catalogo")}
    assert das_familias == set(CHAVES_DE_ROTULOS), (
        "as familias de `rotulos.*` no catalogo e as cenas de catalogo divergiram:\n"
        f"  familia sem cena: {sorted(set(CHAVES_DE_ROTULOS) - das_familias)}\n"
        f"  cena sem familia: {sorted(das_familias - set(CHAVES_DE_ROTULOS))}"
    )


# ================================================================================================
# O INGLES QUE ESTA PR PRODUZ SOZINHA, por gaveta
# ================================================================================================

def test_em_ingles_nenhum_valor_de_english_aparece_em_rotulo(amostra_derivada):
    """GAVETA NEUTRA DE `ENGLISH`: em `en-US` quem sai e a CHAVE, e o VALOR nunca e lido.

    A tabela INVERTE DE PAPEL entre os dois idiomas, e e isso que a torna neutra: nao ha o que
    traduzir numa tabela cuja chave ja esta no idioma de destino. Aqui se afirma o outro lado da
    inversao -- nenhuma palavra PORTUGUESA da tabela aparece num rotulo ingles produzido pelo caminho
    `_english`.

    Motivo esperado, se falhar: a gramatica inglesa voltou a ler o valor da tabela, e com isso o
    rotulo "ingles" sairia em portugues.
    """
    do_english = sorted(_colunas_do_caminho_english(amostra_derivada)
                        | _colunas_do_caminho_english(PORTUGUES_DOS_PLANTADOS))
    assert len(do_english) == COLUNAS_DO_CAMINHO_ENGLISH, (
        f"{len(do_english)} coluna(s) chegam ao caminho `_english` e esta declarado "
        f"{COLUNAS_DO_CAMINHO_ENGLISH}. Zero deixaria esta prova verde a vazio."
    )
    vazando = []
    for coluna in do_english:
        rotulo = rotulos.friendly_name(coluna, idioma=INGLES).casefold()
        for token, palavra in rotulos.ENGLISH.items():
            if palavra.casefold() in rotulo and palavra.casefold() != token.casefold():
                vazando.append(f"  {coluna}: {rotulo!r} carrega {palavra!r} (valor de {token!r})")
    assert not vazando, (
        "valor portugues de `ENGLISH` dentro de rotulo em `en-US`:\n" + "\n".join(vazando)
    )


# A UNICA ENTRADA DE `UPPER` QUE DEPENDE DO IDIOMA, e ela e medida e nao concessao.
#
# `id` SOZINHO NAO E RENDERIZADO COMO SIGLA. `_english` com `id` como unico token nao tem substantivo
# para qualificar, e entao escreve a PALAVRA de `rotulos.moldura.codigo` -- "Código" em portugues,
# "Code" em ingles. A regra "sigla nao se traduz" continua inteira: `id` nao sai em caixa alta em
# idioma nenhum, porque nesse caminho ele nem chega a ser tratado como sigla.
#
# Ate a PR C isto nao aparecia, porque `t()` caia no portugues e os dois lados escreviam "Código".
# A auditoria da B ja tinha nomeado esta mesma coluna como a testemunha de que montar o nome e ler o
# texto sao duas coisas (veja o bloco de `COLUNAS_SEM_CATALOGO`); aqui ela aparece de novo, pelo
# mesmo motivo, agora com efeito visivel.
SIGLAS_QUE_DEPENDEM_DO_IDIOMA = {"id": ("Código", "Code")}


def test_cada_sigla_de_upper_sai_igual_nos_dois_idiomas():
    """GAVETA NEUTRA DE `UPPER`: sigla nao se traduz, e as onze sao conferidas UMA A UMA.

    A EXCECAO E `id`, DECLARADA EM `SIGLAS_QUE_DEPENDEM_DO_IDIOMA` com a medida ao lado: ele nao e
    renderizado como sigla neste caminho, e sim como a palavra de `rotulos.moldura.codigo`.

    Motivo esperado, se falhar: uma sigla passou a depender do idioma e nao esta declarada, ou `id`
    parou de depender (e ai a declaracao e que esta sobrando). O `m2` tem caso dentro deste: ele e o
    unico que nao sai em caixa alta do proprio token, e o glifo `m²` e o que atravessa o extrator de
    texto do golden.
    """
    assert len(rotulos.UPPER) == 11, f"`UPPER` tem {len(rotulos.UPPER)} sigla(s) e o inventario diz 11"
    diferentes = {sigla: (rotulos.friendly_name(sigla),
                          rotulos.friendly_name(sigla, idioma=INGLES))
                  for sigla in sorted(rotulos.UPPER)
                  if rotulos.friendly_name(sigla) != rotulos.friendly_name(sigla, idioma=INGLES)}
    assert diferentes == SIGLAS_QUE_DEPENDEM_DO_IDIOMA, (
        f"sigla(s) que mudam de forma por idioma: {diferentes}, declarado "
        f"{SIGLAS_QUE_DEPENDEM_DO_IDIOMA}"
    )
    # E AS OUTRAS DEZ SAO CONFERIDAS UMA A UMA pela igualdade acima: o conjunto declarado e pequeno e
    # nomeado, entao sigla nova que passe a depender do idioma reprova aqui em vez de entrar calada.
    assert len(rotulos.UPPER) - len(SIGLAS_QUE_DEPENDEM_DO_IDIOMA) == 10
    assert rotulos.friendly_name("m2") == "M²", "o glifo WinAnsi de `m2` mudou"
    assert rotulos.friendly_name("m2", idioma=INGLES) == "M²"


def test_as_quatorze_palavras_de_genero_nao_alteram_a_saida_em_ingles(monkeypatch):
    """GAVETA NEUTRA POR AUSENCIA de `MASCULINE`/`FEMININE`: em ingles elas NAO SAO CONSULTADAS.

    A NEUTRALIDADE AQUI E POR AUSENCIA, e nao por a saida coincidir -- e a diferenca importa: uma
    tabela que fosse consultada e por acaso devolvesse o mesmo passaria nesta prova escrita de outro
    jeito. Entao a cena ESVAZIA as duas e afirma que nenhum rotulo em `en-US` muda, enquanto em
    `pt-BR` onze mudam (a contagem esta nas cenas do canario). Esvaziar e a unica forma de medir
    "nao consultada" sem ler o corpo da funcao.

    Motivo esperado, se falhar: a gramatica inglesa passou a escolher preposicao por genero.
    """
    assert len(rotulos.MASCULINE) + len(rotulos.FEMININE) == 14, (
        f"as duas tabelas de genero tem {len(rotulos.MASCULINE) + len(rotulos.FEMININE)} palavras e "
        "o inventario diz 14 (8 + 6)"
    )
    colunas = sorted(PORTUGUES_DOS_PLANTADOS)
    antes = {coluna: rotulos.friendly_name(coluna, idioma=INGLES) for coluna in colunas}
    monkeypatch.setattr(rotulos, "MASCULINE", set())
    monkeypatch.setattr(rotulos, "FEMININE", set())
    depois = {coluna: rotulos.friendly_name(coluna, idioma=INGLES) for coluna in colunas}
    assert depois == antes, (
        "esvaziar as tabelas de genero mudou rotulo em `en-US`: "
        f"{ {c: (antes[c], depois[c]) for c in colunas if antes[c] != depois[c]} }"
    )


# A COLISAO SO EM INGLES, plantada. O risco esta declarado no plano: duas colunas que divergem num
# idioma podem coincidir no outro, e desambiguar antes de traduzir deixaria a colisao do idioma de
# saida sem tratamento. Em `pt-BR` o par e DISTINTO (a preposicao do genero entra num e nao no outro);
# em `en-US` os dois viram "Store city", porque la o `id` sai do nome.
PAR_DA_COLISAO_SO_EM_INGLES = ("store_city", "store_city_id")


def test_a_colisao_que_so_existe_em_ingles_e_desambiguada_no_idioma_de_saida():
    """A DESAMBIGUACAO RODA SOBRE O DICIONARIO JA NO IDIOMA, e e isso que esta prova mede.

    Motivo esperado, se falhar: `labels_for` voltou a desambiguar sobre o portugues. O par sairia com
    o mesmo rotulo nos dois lados em ingles, e o leitor veria duas colunas diferentes com um nome so
    -- que e exatamente o que a desambiguacao existe para impedir.
    """
    em_portugues = rotulos.labels_for(list(PAR_DA_COLISAO_SO_EM_INGLES))
    assert len(set(em_portugues.values())) == 2, (
        f"o par deixou de ser distinto em `pt-BR`: {em_portugues}. Sem isso a prova mede uma colisao "
        "que existe nos dois idiomas, e nao uma que so existe em ingles."
    )
    assert all("[" not in rotulo for rotulo in em_portugues.values()), (
        f"`labels_for` desambiguou em `pt-BR`, onde nao ha colisao: {em_portugues}"
    )
    crus = {coluna: rotulos.friendly_name(coluna, idioma=INGLES)
            for coluna in PAR_DA_COLISAO_SO_EM_INGLES}
    assert len(set(crus.values())) == 1, (
        f"o par deixou de colidir em `en-US`: {crus}. A cena perdeu o pe."
    )
    em_ingles = rotulos.labels_for(list(PAR_DA_COLISAO_SO_EM_INGLES), idioma=INGLES)
    assert len(set(em_ingles.values())) == 2, (
        f"a colisao em `en-US` nao foi desambiguada: {em_ingles}"
    )
    for coluna, rotulo in em_ingles.items():
        assert rotulo.endswith(f"[{coluna}]"), (
            f"{coluna}: esperava o desempate por nome tecnico e veio {rotulo!r}"
        )


# ================================================================================================
# (iii) O RAMO DE GRAMATICA DE `relabel`: o colapso de "Mediana de média de"
# ================================================================================================
#
# A REGEX (no corpo de `relabel`) e LITERAL EM PORTUGUES. A gaveta do inventario que a declara "fora,
# com condicao de saida" so vale se o ramo EXISTIR e DISPARAR -- ramo que ninguem alcanca nao precisa
# de gaveta, precisa de remocao. Entao aqui ele e alcancado, MEDIDO, e nao suposto.
#
# A FORMA DO TITULO FOI LIDA DO SITIO, e nao inventada: `insights.py` monta
# `f"Média de {right['nome']} por faixa de {left['nome']}"` com o NOME TECNICO da coluna dentro, e
# `service._readable` passa esse titulo por `relabel` com os rotulos do idioma. E essa composicao --
# moldura em portugues NO SITIO, que o passo D ainda nao migrou, mais rotulo que tambem comeca com
# "Média de" -- que produz "Média de média de" e faz o colapso disparar.
COLAPSO_MEDIDO = (
    # (titulo cru do sitio, o que `relabel` entrega, se a regex do colapso disparou)
    ("Média de receita_media por faixa de canal", "Média de receita por faixa de canal", True),
    ("Mediana de receita_media por faixa de canal", "Mediana de receita por faixa de canal", True),
    # O CONTROLE DA OUTRA DIRECAO: sem o rotulo que repete a moldura, nada colapsa.
    ("Média de receita por faixa de canal", "Média de receita por faixa de canal", False),
)


def test_o_colapso_de_mediana_de_media_de_dispara_em_portugues():
    """O RAMO EXISTE E DISPARA, medido pela funcao do produto sobre cena sintetica em memoria.

    Motivo esperado, se falhar: a regex do colapso mudou, saiu, ou deixou de ser alcancada pela
    composicao `moldura do sitio + rotulo de coluna`. Qualquer um dos tres derruba a gaveta que a
    declara, porque ela se apoia nesta medida.

    O CANARIO E A TERCEIRA LINHA: sem um caso em que o colapso NAO dispara, esta prova ficaria verde
    com uma regex que colapsasse tudo -- e ai ela nao mediria o ramo, mediria a existencia da funcao.
    """
    rotulo_que_repete_a_moldura = rotulos.friendly_name("receita_media")
    assert rotulo_que_repete_a_moldura.startswith("Média de "), (
        f"a cena perdeu o pe: `friendly_name('receita_media')` devolveu "
        f"{rotulo_que_repete_a_moldura!r} e a cena precisa de um rotulo que comece com a moldura"
    )
    labels = {"receita_media": rotulo_que_repete_a_moldura, "receita": "receita", "canal": "canal"}
    for cru, esperado, colapsou in COLAPSO_MEDIDO:
        entregue = rotulos.relabel(cru, labels)
        assert entregue == esperado, (
            f"`relabel({cru!r})` entregou {entregue!r} e o medido e {esperado!r}"
        )
        # E O COLAPSO E OBSERVADO PELA DIFERENCA ENTRE AS DUAS ETAPAS de `relabel`, e nao por
        # reimplementar a regex. Reimplementa-la aqui seria comparar duas escritas da MESMA regra --
        # a classe de defeito que o cabecalho deste arquivo descreve. A primeira etapa e a
        # substituicao de nome por rotulo (com a minusculizacao no meio da frase); a segunda e o
        # colapso. Se a segunda nao fizer nada, as duas coincidem.
        substituido = cru.replace("receita_media", rotulo_que_repete_a_moldura[0].lower()
                                  + rotulo_que_repete_a_moldura[1:])
        assert (entregue != substituido) == colapsou, (
            f"a cena {cru!r} deixou de alcancar o ramo do colapso (ou passou a alcanca-lo): depois "
            f"so da substituicao de nome o texto e {substituido!r} e `relabel` entregou {entregue!r}"
        )


# O QUE A MOLDURA PORTUGUESA DO SITIO PRODUZ COM ROTULO INGLES DENTRO, MEDIDO e nao suposto.
#
# E ESTE O MOTIVO DE O CAMINHO `en-US` DESTA PR SER SO DE TESTE, e nao a regex: a moldura
# (`f"Média de {right['nome']} por faixa de {left['nome']}"`) e literal em portugues NO SITIO, e quem a
# migra e o passo D. Com um rotulo ingles dentro dela, o texto entregue sai MISTO -- e a minusculizacao
# de meio de frase de `relabel`, que e regra do portugues, ainda se aplica a ele.
#
# O par abaixo e pinado por igualdade nos DOIS idiomas, com a mesma moldura e a mesma funcao do
# produto. A linha de `en-US` muda no dia em que o passo D migrar a moldura, e e exatamente ai que
# alguem tem de olhar para esta declaracao de novo.
TEXTO_MISTO_MEDIDO = {
    "pt-BR": "Média de total do pedido por faixa de canal",
    "en-US": "Média de order total por faixa de canal",
}
MOLDURA_DO_SITIO = "Média de order_total por faixa de canal"


def test_a_moldura_portuguesa_do_sitio_com_rotulo_ingles_entrega_texto_misto():
    """A CONSEQUENCIA NO TEXTO ENTREGUE, medida rodando a funcao do produto sobre a forma do sitio.

    Motivo esperado, se falhar: a moldura do sitio foi migrada (passo D) ou a gramatica inglesa mudou.
    No primeiro caso esta declaracao perdeu o objeto e a gaveta da regex muda de condicao de saida; no
    segundo, o rotulo ingles mudou de forma e o misto tambem.

    A cena e sintetica, em memoria, e usa a MESMA `relabel` que `service._readable` chama.
    """
    for idioma, esperado in sorted(TEXTO_MISTO_MEDIDO.items()):
        rotulo = rotulos.friendly_name("order_total", idioma=idioma)
        entregue = rotulos.relabel(MOLDURA_DO_SITIO, {"order_total": rotulo, "canal": "canal"})
        assert entregue == esperado, (
            f"[{idioma}] rotulo {rotulo!r} na moldura do sitio entregou {entregue!r} e o medido e "
            f"{esperado!r}"
        )
    # E O MISTO E MISTO MESMO: a moldura fica em portugues e o rotulo em ingles, no mesmo texto.
    assert TEXTO_MISTO_MEDIDO["en-US"].startswith("Média de "), (
        "a moldura deixou de ser portuguesa nesta medida; se o passo D a migrou, esta declaracao "
        "precisa ser reescrita em vez de atualizada"
    )
    assert "order total" in TEXTO_MISTO_MEDIDO["en-US"], "o rotulo deixou de ser ingles nesta medida"


# A REGEX DO COLAPSO, LIDA DO SITIO. Ela e reescrita aqui de proposito, e so para PROCURAR: o caso
# acima prova o comportamento sem reimplementar nada, e este procura a forma em rotulo nenhum. As duas
# nao se substituem.
COLAPSO_NO_SITIO = re.compile(r"\b(Mediana|Média|mediana|média) de (média|Média) de ")

# AS COLUNAS CUJO ROTULO EM `en-US` ESTA PR MONTA SOZINHA, por duas definicoes distintas e as duas
# DERIVADAS. Os dois numeros sao pinados por igualdade: zero deixaria as provas de ingles verdes a
# vazio, que e a regra 2 do mecanismo C2.
#
#   - `_colunas_do_caminho_english` pergunta ao modulo se `_english` monta o nome (e a porta que lê a
#     CHAVE de `ENGLISH`). E o conjunto que a prova de vazamento de valor precisa, porque so nele o
#     valor portugues da tabela poderia aparecer.
#   - `_colunas_sem_catalogo` pergunta ao PRODUTO, corrompendo o dominio `rotulos.*` em memoria e
#     vendo qual rotulo NAO muda. Ele inclui sigla, token desconhecido e nome que nenhuma tabela
#     traduz, e e o conjunto certo para a condicao de saida da gaveta da regex: afirmar sobre ele e
#     afirmar sobre tudo que esta PR entrega sem depender da PR C.
#
# OS DOIS NAO SE CONTEM, e dizer que o segundo e superconjunto do primeiro era FALSO -- achado da
# auditoria. A testemunha e `id`: ele esta nas 16 do caminho `_english` e FORA das 48 sem catalogo,
# porque `_english` com `id` como unico token nao tem substantivo para qualificar e escreve o valor de
# `rotulos.moldura.codigo`, que E catalogo. Montar o nome e ler o texto sao duas coisas, e e exatamente
# nessa coluna que elas se separam.
#
# NENHUMA ASSERCAO DEPENDE DA CONTINENCIA, e por isso o conserto e da frase e nao do codigo: os dois
# numeros sao pinos por IGUALDADE INDEPENDENTES, cada um usado pela prova que precisa daquele conjunto.
# Inventar aqui uma asercao de continencia para a frase ficar verdadeira seria escrever prova para
# salvar texto, que e o avesso do que esta serie faz.
# 16 COLUNAS, e a composicao esta escrita porque o numero sozinho nao diz de que ele e feito: sao as
# treze plantadas cujo nome inteiro e montado por `_english` (as dez `*_total` de nucleo masculino e
# feminino, `qty`, `quantity` e o par `store_city`/`store_city_id` -- que sao catorze, menos
# `store_city` e `store_city_id` contados uma vez cada), mais `status` e `id` da amostra derivada. A
# unidade e COLUNA, nao rotulo: duas colunas podem produzir o mesmo rotulo em ingles, e o par plantado
# da colisao e exatamente isso.
COLUNAS_DO_CAMINHO_ENGLISH = 16
# 48 COLUNAS: tudo da amostra e dos plantados cujo rotulo em `en-US` nao muda quando o dominio
# `rotulos.*` e corrompido. Ele e maior que o de cima porque inclui o que NENHUMA tabela traduz (nome
# de coluna que sai como esta), as siglas de `UPPER` e o nome ja em ingles na propria base -- nenhum
# desses passa pelo catalogo, e por isso nenhum depende da PR C.
COLUNAS_SEM_CATALOGO = 48


def _colunas_do_caminho_english(colunas) -> set[str]:
    """As colunas cujo nome em `en-US` e montado por `_english`.

    DERIVADA, e nao lista: a pertinencia e perguntada ao proprio modulo (`name not in PHRASES` e
    `_english(tokens) is not None`), que sao as duas portas que o produto consulta nessa ordem.
    """
    achadas = set()
    for coluna in colunas:
        if coluna in rotulos.PHRASES:
            continue
        tokens = [token for token in coluna.lower().split("_") if token]
        if rotulos._english(tokens, INGLES) is not None:
            achadas.add(coluna)
    return achadas


def _colunas_sem_catalogo(colunas) -> set[str]:
    """As colunas cujo rotulo em `en-US` NAO depende do catalogo, medido pelo proprio produto.

    A CENA E A MESMA DO CANARIO -- o dominio `rotulos.*` corrompido em memoria --, e e isso que
    torna esta definicao uma MEDIDA e nao uma leitura do corpo das funcoes: rotulo que nao muda com o
    catalogo corrompido nao saiu do catalogo.
    """
    # A CORRUPCAO TEM DE ALCANCAR O IDIOMA MEDIDO, E ISSO E CONSERTO DE UM DEFEITO DESTE INSTRUMENTO.
    #
    # Ate a PR C a cena corrompia SO o `pt-BR`, e funcionava por acidente: `en-US` nao tinha catalogo,
    # `t()` caia no portugues, e corromper o portugues alcancava o rotulo ingles. No dia em que o
    # `en-US.json` entrou na arvore a queda acabou, a corrupcao deixou de alcancar o que a cena mede, e
    # TODA coluna passou a parecer independente de catalogo -- o conjunto saltou de 48 para 63 sem
    # nada no produto ter mudado. Quem pegou foi o pino por igualdade de `COLUNAS_SEM_CATALOGO`; sem
    # ele, a condicao de saida da gaveta teria ficado verde medindo coisa nenhuma.
    #
    # Agora a cena corrompe O IDIOMA MEDIDO **e** o padrao: os dois, porque `t()` pode cair de um para
    # o outro, e "nao mudou" so significa "nao veio de catalogo" se nenhum dos dois caminhos restar.
    def _corromper(catalogo):
        return catalogo._replace(mensagens={
            chave: (f"{texto} CORROMPIDO" if chave.startswith(PREFIXO_DOS_ROTULOS) else texto)
            for chave, texto in catalogo.mensagens.items()})

    alvos = {mensagens.IDIOMA_PADRAO, INGLES} & set(mensagens.CATALOGOS)
    originais = {idioma: mensagens.CATALOGOS[idioma] for idioma in alvos}
    antes = {coluna: rotulos.friendly_name(coluna, idioma=INGLES) for coluna in colunas}
    for idioma, catalogo in originais.items():
        mensagens.CATALOGOS[idioma] = _corromper(catalogo)
    try:
        return {coluna for coluna in colunas
                if rotulos.friendly_name(coluna, idioma=INGLES) == antes[coluna]}
    finally:
        mensagens.CATALOGOS.update(originais)


def test_a_regex_do_colapso_nao_casa_rotulo_ingles_que_esta_pr_produz(amostra_derivada):
    """A CONDICAO DE SAIDA DA GAVETA, medida sobre o que a PROPRIA B produz -- e so isso.

    O ESCOPO E ESTREITO DE PROPOSITO (decisao do Mestre, 16/12): a prova roda sobre os rotulos que o
    caminho `_english` monta, que e o unico ingles que esta PR entrega sem depender de catalogo. O
    texto catalogado em `en-US` e da PR C, e quem guarda ESSA metade nao e prosa: e o invariante de
    `test_idioma_disponivel_implica_catalogo_de_rotulos_completo`, que fica vermelho no dia em que
    `en-US` entrar em `IDIOMAS_DISPONIVEIS` com o catalogo pela metade.

    Motivo esperado, se falhar: a gramatica inglesa passou a produzir rotulo com a forma "Média de
    média de" dentro -- e ai a regex literal em portugues passaria a mexer em texto ingles.
    """
    sem_catalogo = sorted(_colunas_sem_catalogo(tuple(amostra_derivada))
                          | _colunas_sem_catalogo(tuple(PORTUGUES_DOS_PLANTADOS)))
    assert len(sem_catalogo) == COLUNAS_SEM_CATALOGO, (
        f"{len(sem_catalogo)} coluna(s) tem rotulo em `en-US` que nao depende do catalogo e esta "
        f"declarado {COLUNAS_SEM_CATALOGO}. Contagem zero deixaria esta prova verde a vazio."
    )
    casados = {coluna: rotulos.friendly_name(coluna, idioma=INGLES) for coluna in sem_catalogo
               if COLAPSO_NO_SITIO.search(rotulos.friendly_name(coluna, idioma=INGLES))}
    assert not casados, (
        f"a regex do colapso casou rotulo(s) em `en-US`: {casados}. A gaveta que a declara 'fora, "
        "com condicao de saida' deixou de valer."
    )
    # E O CONTROLE POSITIVO: a mesma regex, no mesmo lugar, CASA a forma portuguesa. Sem isto, "nao
    # casou nenhum" nao distinguiria "nao ha o que casar" de "a regex parou de casar".
    assert COLAPSO_NO_SITIO.search("Média de média de receita"), (
        "a regex do colapso parou de casar a propria forma portuguesa que ela existe para colapsar"
    )


# ================================================================================================
# O RAMO DE FONTES: os quatro sitios que so existem quando a analise tem APELIDO DE FONTE
# ================================================================================================
#
# POR QUE ESTA GRADE EXISTE, e a medida vem da auditoria desta PR. Instrumentando os 31 casos rodaveis
# no head anterior: `friendly_name` foi chamada 2571 vezes, ZERO com `sources` nao vazio; `labels_for`
# duas vezes, ZERO com `sources`; `_tudo_minusculo`, ZERO. As cinco bases daquele head eram todas de
# arquivo unico -- `doc["fonte"]` delas nao tem `tabelas` --, entao nenhum dos 26 entregaveis passava
# por aqui, e na suite inteira as unicas chamadas com fonte eram quatro linhas de
# `tests/test_perguntas.py`, todas em `pt-BR`.
#
# NA ARVORE DE HOJE O RAMO JA ENTREGA BYTES. A base de cruzamento declara quatro fontes com apelido, e
# os quatro goldens dela CONTEM a saida deste ramo: "Registros (cadastro)", "Registros (escola)",
# "Registros (saude)", "Registros (transporte)", "Gasto (saude)", "Espera (transporte)". A moldura
# "Quantidade de registros de <fonte>" NAO aparece neles: DOIS dos quatro sitios estao exercitados pelo
# golden, dois nao.
#
# E ESTE E O RAIO, dito sem arredondar: o ramo esta coberto por IDENTIDADE DE SAIDA -- quatro arquivos
# congelados, comparados byte a byte --, e NAO por testemunha que diga QUAL REGRA produziu aqueles
# bytes. Golden que bate prova que os bytes nao mudaram; ele nao distingue "o corte de prefixo por
# apelido funcionou" de "o rotulo veio inteiro por outro caminho e por acaso deu o mesmo texto". Por
# isso os dois sitios que o golden ja exercita entram AQUI TAMBEM, nomeados, e nao so la.
#
# O PORTUGUES ABAIXO FOI MEDIDO EM `585786d` -- o `rotulos.py` daquele commit, carregado do blob --, e
# bate com o desta arvore nos oito casos. E a prova de que o ramo de fontes nao mudou de portugues
# quando o texto migrou para o catalogo.

APELIDOS_DA_BASE_DE_CRUZAMENTO = ("cadastro", "escola", "saude", "transporte")

# (sitio, colunas, apelidos, portugues, ingles)
GRADE_DO_RAMO_DE_FONTES = (
    ("corte de prefixo por apelido",
     ["escola_nota"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"escola_nota": "Nota"},
     {"escola_nota": "Nota"}),
    ("corte de prefixo: o apelido MAIS LONGO vence, e e por isso que a ordem e por tamanho",
     ["escola_nota", "cadastro_nome_municipio"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"escola_nota": "Nota", "cadastro_nome_municipio": "Nome município"},
     # `Nome municipality` RECONGELADO na PR C: `municipio` esta em `rotulos.palavra.*` e o catalogo
     # ingles o traduz; `nome` nao esta em tabela nenhuma e fica como o cliente escreveu. A forma
     # mista e o furo (iii-b) declarado, e nao um defeito desta grade.
     {"escola_nota": "Nota", "cadastro_nome_municipio": "Nome municipality"}),
    ("moldura de registros NA FORMA COM FONTE -- o ramo `sim` do `select`",
     ["escola_qtd_registros"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"escola_qtd_registros": "Quantidade de registros de escola"},
     # RECONGELADO na PR C: a moldura vem do catalogo ingles. O apelido mantem a CAIXA porque
     # `_tudo_minusculo` so age onde a gramatica tem `minuscula_no_meio`, que e o portugues -- e e por
     # isso que o portugues escreve `escola` e o ingles `Escola`.
     {"escola_qtd_registros": "Number of records from Escola"}),
    ("moldura de registros na forma SEM fonte -- o ramo `other`, o controle do de cima",
     ["qtd_registros"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"qtd_registros": "Quantidade de registros"},
     # RECONGELADO na PR C, e o par com a linha de cima e que da o sentido: `sim` escreve
     # "Number of records from Escola" e `other` escreve "Number of records". Os dois ramos do
     # `select` da moldura, em ingles, lado a lado.
     {"qtd_registros": "Number of records"}),
    ("desempate `(fonte)` de labels_for -- o sitio que os goldens da sexta base ja imprimem",
     ["escola_nota", "saude_nota"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"escola_nota": "Nota (escola)", "saude_nota": "Nota (saude)"},
     {"escola_nota": "Nota (Escola)", "saude_nota": "Nota (Saude)"}),
    # `_tudo_minusculo` TEM CASO PROPRIO, e com SIGLA, porque e so com ela que a regra aparece: ela
    # minusculiza o rotulo INTEIRO, entao em portugues a sigla PERDE A CAIXA ("Nota (uf)"), e em
    # ingles, onde a regra nao se aplica, ela a mantem ("Nota (UF)"). Sem sigla as duas saidas
    # coincidiriam e o caso nao distinguiria regra nenhuma.
    ("`_tudo_minusculo`: em portugues a sigla do apelido perde a caixa; em ingles, nao",
     ["uf_nota", "saude_nota"], ("uf", "saude"),
     {"uf_nota": "Nota (uf)", "saude_nota": "Nota (saude)"},
     {"uf_nota": "Nota (UF)", "saude_nota": "Nota (Saude)"}),
    ("desempate SEM apelido cai no nome tecnico, e nao no apelido -- o controle do desempate",
     ["nota", "outro_nota"], (),
     {"nota": "Nota", "outro_nota": "Outro nota"},
     {"nota": "Nota", "outro_nota": "Outro nota"}),
    ("a moldura de media com o prefixo ja cortado, que e a forma que a sexta base imprime",
     ["escola_nota_media", "saude_gasto_media"], APELIDOS_DA_BASE_DE_CRUZAMENTO,
     {"escola_nota_media": "Média de nota", "saude_gasto_media": "Média de gasto"},
     # RECONGELADO na PR C: a moldura `Média de` -> `Average of` vem do catalogo ingles, e `Nota` e
     # `Gasto` ficam como o cliente nomeou a coluna -- o furo (iii-b) declarado, na forma que os
     # goldens da sexta base de fato imprimem. A caixa ja era da B (`minuscula_no_meio`).
     {"escola_nota_media": "Average of Nota", "saude_gasto_media": "Average of Gasto"}),
)

# Os quatro sitios, nomeados, e o trecho do titulo do caso que cobre cada um. Sitio sem caso reprova.
SITIOS_DO_RAMO_DE_FONTES = {
    "corte de prefixo por apelido": "corte de prefixo",
    "moldura de registros na forma com fonte": "moldura de registros NA FORMA COM FONTE",
    "desempate (fonte) de labels_for": "desempate `(fonte)` de labels_for",
    "_tudo_minusculo": "`_tudo_minusculo`:",
}

# Quantas vezes a grade inteira chega a `_tudo_minusculo`, medido. A unidade e CHAMADA, nao caso: um
# desempate com duas colunas o chama duas vezes, uma por coluna.
CHAMADAS_DE_TUDO_MINUSCULO = 5


def test_o_ramo_de_fontes_entrega_o_portugues_de_585786d_nos_quatro_sitios():
    """OS QUATRO SITIOS DO RAMO DE FONTES, um a um, com o portugues congelado e o ingles ao lado.

    Motivo esperado, se falhar: uma das quatro regras mudou. As duas que o golden da sexta base ja
    imprime ficariam vermelhas la tambem; as outras duas -- a moldura de registros com fonte e,
    dependendo do apelido, `_tudo_minusculo` -- so ficam vermelhas AQUI, porque nenhum entregavel do
    golden as alcanca.
    """
    for sitio, colunas, apelidos, em_portugues, em_ingles in GRADE_DO_RAMO_DE_FONTES:
        medido = rotulos.labels_for(list(colunas), apelidos, None)
        assert medido == em_portugues, f"[{sitio}] pt-BR: " + _diferenca(medido, em_portugues)
        medido = rotulos.labels_for(list(colunas), apelidos, None, idioma=INGLES)
        assert medido == em_ingles, f"[{sitio}] en-US: " + _diferenca(medido, em_ingles)


def test_cada_sitio_do_ramo_de_fontes_tem_caso_nomeado_na_grade():
    """A COMPLETUDE DOS QUATRO: sitio sem caso e sitio que so o golden cobre, e golden nao mede regra.

    Motivo esperado, se falhar: alguem acrescentou um sitio que so existe com apelido de fonte e nao
    escreveu caso para ele, ou renomeou um caso e a referencia envelheceu.
    """
    assert len(SITIOS_DO_RAMO_DE_FONTES) == 4, "sao quatro sitios; o corpo da PR cita este numero"
    titulos = [sitio for sitio, *_resto in GRADE_DO_RAMO_DE_FONTES]
    for sitio, trecho in sorted(SITIOS_DO_RAMO_DE_FONTES.items()):
        assert any(trecho in titulo for titulo in titulos), (
            f"o sitio {sitio!r} nao tem caso na grade (procurei por {trecho!r})"
        )
    # E A GRADE CHAMA `_tudo_minusculo` DE VERDADE, contado: sem isto, o caso dele poderia estar verde
    # por o apelido nunca chegar la -- que e exatamente o defeito que esta grade existe para fechar, e
    # a forma que a gaveta do inventario declarava antes (um caso que nao o chamava nenhuma vez).
    chamadas = []
    original = rotulos._tudo_minusculo

    def contado(texto, idioma):
        chamadas.append((texto, idioma))
        return original(texto, idioma)

    rotulos._tudo_minusculo = contado
    try:
        for _sitio, colunas, apelidos, *_resto in GRADE_DO_RAMO_DE_FONTES:
            rotulos.labels_for(list(colunas), apelidos, None)
    finally:
        rotulos._tudo_minusculo = original
    assert len(chamadas) == CHAMADAS_DE_TUDO_MINUSCULO, (
        f"a grade chamou `_tudo_minusculo` {len(chamadas)} vez(es) e esta declarado "
        f"{CHAMADAS_DE_TUDO_MINUSCULO}. Zero significaria que o sitio dele nao e alcancado e que o "
        "caso acima esta verde a vazio."
    )


# ================================================================================================
# O INVENTARIO DE `rotulos.py`: TRES GAVETAS, UNIDADE E INSTRUMENTO EM CADA NUMERO
# ================================================================================================
#
# POR QUE ELE EXISTE. O plano do passo 7 modelava `rotulos.py` como "token -> palavra" e endereçava
# duas tabelas. Medido, o modulo tem SEIS tabelas de texto e uma MAQUINA DE CONCORDANCIA espalhada
# por cinco sitios, e o resto nao e vocabulario: e gramatica. Migrar so as duas deixaria quatro
# tabelas e cinco sitios fora de toda prova, e "o texto de `rotulos.py` esta no catalogo" seria uma
# frase.
#
# AS TRES GAVETAS, e cada item cai em exatamente uma:
#
#   TRADUZIDO         -- entra no catalogo, com a chave.
#   NEUTRO            -- fica como esta, com o motivo escrito; a saida e a MESMA nos dois idiomas, e
#                        isso e provado por caso, nao prometido.
#   FORA COM CONDICAO -- o que falta, e o que faz reprovar quando alguem mexer nisso depois.
#   DE SAIDA
#
# NUMERO DECLARADO TEM DE TER INSTRUMENTO QUE O REMECA. Foi o achado 4 da reconferencia da PR A1 --
# os "9 padroes em vigor" sem unidade dita -- e ele nao se repete aqui: cada entrada carrega a UNIDADE
# do seu numero e o NOME do caso que o re-mede, e o nome e conferido contra os casos deste modulo.


class Gaveta(NamedTuple):
    """Um item do inventario de `rotulos.py`, na gaveta dele, com a medida e quem a re-mede."""

    gaveta: str          # TRADUZIDO | NEUTRO | FORA
    quantos: int         # o numero MEDIDO nesta PR
    unidade: str         # de QUE o numero e contagem -- sem isto, numero nao e medida
    motivo: str
    instrumento: str     # o(s) caso(s) deste modulo que RE-MEDEM o numero
    saida: str = ""      # so a gaveta FORA tem condicao de saida


TRADUZIDO, NEUTRO, FORA = "TRADUZIDO", "NEUTRO", "FORA"

INVENTARIO: dict[str, Gaveta] = {
    # ---- AS DUAS QUE O PLANO JA ENDERECAVA, REMEDIDAS NESTA PR (nao copiadas de `81b789b`) ----
    "PHRASES": Gaveta(
        TRADUZIDO, 50, "entradas da tabela (nome tecnico de coluna -> nome inteiro em portugues)",
        "nome de coluna conhecido e TEXTO inteiro, sem gramatica nenhuma por cima: vai para "
        "`rotulos.coluna.<nome>`. A tabela FICA no modulo guardando a PERTINENCIA -- quais nomes o "
        "produto reconhece --, e o catalogo guarda o texto; e o mesmo desenho de `ENUMS` <-> `enum.*`.",
        "test_cada_entrada_de_phrases_sai_inteira_de_friendly_name e "
        "test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo"),
    "PORTUGUESE": Gaveta(
        TRADUZIDO, 30, "entradas da tabela (token sem acento -> palavra acentuada em portugues)",
        "a palavra acentuada e TEXTO: vai para `rotulos.palavra.<token>`. Em `en-US` a mesma chave "
        "carrega a palavra inglesa do mesmo token, e quem a escreve e a PR C -- ate la ela cai no "
        "`pt-BR`, e quem guarda essa divida e o invariante do catalogo completo.",
        "test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo"),
    # ---- OS SETE ITENS QUE O PLANO NAO ENDERECAVA ----
    "ENGLISH": Gaveta(
        NEUTRO, 46, "entradas da tabela (token em ingles -> palavra em portugues)",
        "a tabela INVERTE DE PAPEL entre os dois idiomas, e e por isso que ela nao tem o que "
        "traduzir. Em `pt-BR` quem sai e o VALOR (a palavra portuguesa); em `en-US` quem sai e a "
        "CHAVE -- que ja esta em ingles -- e o valor nunca e lido. Uma chave de catalogo aqui "
        "guardaria, no catalogo ingles, a palavra inglesa que a propria chave ja e.",
        "test_em_ingles_nenhum_valor_de_english_aparece_em_rotulo"),
    "UPPER": Gaveta(
        NEUTRO, 11, "siglas do conjunto",
        "sigla nao se traduz: sai em caixa alta nos dois idiomas. Oito sao brasileiras (`uf`, `cep`, "
        "`cpf`, `cnpj`, `pib`, `icms`, `ipca`, `nf`) e duas universais (`id`, `sku`), e nenhuma muda "
        "de forma por mudar de lingua; `m2` sai como `m²`, que e glifo WinAnsi e por isso atravessa "
        "o extrator de texto do golden em vez de virar indice de glifo de fonte embutida.",
        "test_cada_sigla_de_upper_sai_igual_nos_dois_idiomas"),
    "MASCULINE": Gaveta(
        NEUTRO, 8, "palavras do conjunto (genero gramatical do portugues)",
        "genero e do PORTUGUES: as duas tabelas existem so para `_english` escolher a preposicao. "
        "Numa gramatica sem genero elas NAO SAO CONSULTADAS -- a neutralidade e por AUSENCIA, e nao "
        "por a saida coincidir, e a diferenca importa: tabela consultada que por acaso devolvesse o "
        "mesmo passaria numa prova escrita de outro jeito. A cena esvazia as duas.",
        "test_as_quatorze_palavras_de_genero_nao_alteram_a_saida_em_ingles"),
    "FEMININE": Gaveta(
        NEUTRO, 6, "palavras do conjunto (genero gramatical do portugues)",
        "o mesmo motivo de `MASCULINE`, e as duas sao medidas juntas: catorze palavras, nenhuma "
        "consultada pela gramatica inglesa. Esta e a tabela cuja cena de corrupcao casava ZERO "
        "folhas na primeira versao do arquivo de teste, e as colunas de nucleo feminino existem por "
        "causa dessa medida.",
        "test_as_quatorze_palavras_de_genero_nao_alteram_a_saida_em_ingles"),
    "preposicao de _english": Gaveta(
        TRADUZIDO, 3, "preposicoes (`do`, `da`, `de`) que eram literal no corpo de `_english`",
        "a preposicao que o genero escolhe e PALAVRA, e por isso vai para `rotulos.preposicao.*`. O "
        "plano listava so as tres molduras e nao viu esta -- divergencia declarada no corpo da PR. "
        "Deixa-la literal faria a gaveta de `MASCULINE`/`FEMININE` ser uma frase: nao adianta "
        "declarar o genero neutro por ausencia se a palavra que ele escolhe continua em portugues "
        "dentro do codigo.",
        "test_as_chaves_de_rotulos_do_catalogo_tem_contagem_exata_por_familia"),
    "molduras de friendly_name e labels_for": Gaveta(
        TRADUZIDO, 4, "chaves `rotulos.moldura.*` (media_de, registros_de, item_principal, codigo)",
        "as tres molduras do plano -- `Média de {rotulo}`, `Quantidade de registros de {fonte}` com "
        "as duas formas num `select`, e `(item principal)` -- mais uma QUARTA que o plano nao viu: o "
        "`Código` que `_english` escreve quando o unico token e `id`. A regra de CAIXA que acompanha "
        "as molduras e por idioma e mora em `GRAMATICAS`, nao no catalogo: caixa e comportamento. E "
        "sao DUAS regras de caixa distintas, nao uma -- a inicial minuscula da moldura de media e o "
        "rotulo inteiro em minuscula dos outros dois sitios --, e junta-las mudaria portugues. OS "
        "INSTRUMENTOS SAO DOIS E COBREM COISAS DIFERENTES: o literal congelado alcanca a moldura de "
        "media, a de item principal e a de codigo, e NAO alcanca `_tudo_minusculo`, porque nenhuma "
        "coluna plantada tem apelido de fonte -- quem o alcanca e a grade do ramo de fontes, que conta "
        "as chamadas a ele. A versao anterior desta gaveta citava so o literal congelado, e isso era "
        "instrumento declarado que nao alcanca o que diz medir. OS GOLDENS DA SEXTA BASE TAMBEM "
        "imprimem dois dos quatro sitios, mas eles nao entram como instrumento de REGRA: golden e "
        "IDENTIDADE DE SAIDA -- ele diz que os bytes nao mudaram, nao diz qual regra os produziu --, e "
        "essa distincao e a que esta PR precisa manter de pe.",
        "test_o_portugues_dos_casos_plantados_bate_com_o_literal_congelado e "
        "test_o_ramo_de_fontes_entrega_o_portugues_de_585786d_nos_quatro_sitios e "
        "test_cada_sitio_do_ramo_de_fontes_tem_caso_nomeado_na_grade e "
        "test_as_chaves_de_rotulos_do_catalogo_tem_contagem_exata_por_familia"),
    "regras de portugues em relabel": Gaveta(
        FORA, 2, "regras de portugues no corpo de `relabel` (a minusculizacao no meio da frase e o "
                 "colapso de `(Mediana|Média|mediana|média) de (média|Média) de`)",
        "`relabel` opera sobre TEXTO GRAVADO -- titulo de painel, titulo de foco, conclusao -- e "
        "recebe o dicionario de rotulos JA no idioma, entao ele nao ganha `idioma`. As duas regras "
        "sao literais em portugues e ficam: migra-las exigiria que a MOLDURA que compoe esse texto "
        "tambem fosse por idioma, e essa moldura e do passo D.",
        "test_o_colapso_de_mediana_de_media_de_dispara_em_portugues e "
        "test_a_regex_do_colapso_nao_casa_rotulo_ingles_que_esta_pr_produz e "
        "test_a_moldura_portuguesa_do_sitio_com_rotulo_ingles_entrega_texto_misto",
        saida="o dia em que `relabel` receber texto RENDERIZADO EM INGLES. Enquanto a moldura dos "
              "sitios de titulo for literal em portugues (passo D), o texto que chega a `relabel` e "
              "portugues e as duas regras sao as certas. MEDIDO nesta PR, e no corpo dela: com "
              "rotulo ingles dentro da moldura portuguesa do sitio, o colapso nao dispara e o texto "
              "entregue sai MISTO -- e e esse texto misto, e nao a regex, o motivo de o caminho "
              "`en-US` desta PR ser so de teste."),
}


def test_toda_gaveta_do_inventario_tem_unidade_motivo_e_instrumento():
    """ACHADO 4 DA RECONFERENCIA DA A1: numero declarado sem instrumento que o remeça.

    La foram os "9 padroes em vigor" sem unidade dita. Aqui cada item carrega de QUE o numero e
    contagem e o NOME do caso que o re-mede, e o nome e conferido contra os casos deste modulo --
    instrumento citado que nao existe seria a mesma declaracao sem lastro, com aparencia melhor.

    Motivo esperado, se falhar: alguem acrescentou item ao inventario sem unidade, sem motivo, sem
    instrumento, ou citando um caso que foi renomeado.
    """
    daqui = {nome for nome in globals() if nome.startswith("test_")}
    for item, gaveta in sorted(INVENTARIO.items()):
        assert gaveta.gaveta in (TRADUZIDO, NEUTRO, FORA), f"{item}: gaveta desconhecida"
        assert gaveta.quantos > 0, f"{item}: numero sem medida"
        assert len(gaveta.unidade) > 15, f"{item}: numero sem UNIDADE dita"
        assert len(gaveta.motivo) > 80, f"{item}: motivo curto demais"
        citados = [parte.strip() for parte in gaveta.instrumento.replace(" e ", "\n").split("\n")
                   if parte.strip().startswith("test_")]
        assert citados, f"{item}: nenhum instrumento citado"
        faltando = [nome for nome in citados if nome not in daqui]
        assert not faltando, (
            f"{item}: cita instrumento que nao existe neste modulo: {faltando}. Instrumento citado e "
            "inexistente e declaracao sem lastro com aparencia de medida."
        )
        if gaveta.gaveta == FORA:
            assert len(gaveta.saida) > 100, f"{item}: gaveta FORA sem condicao de saida escrita"
        else:
            assert not gaveta.saida, f"{item}: so a gaveta FORA tem condicao de saida"


def test_o_inventario_cobre_toda_tabela_de_texto_do_modulo():
    """A COMPLETUDE E DERIVADA, nunca uma lista um nivel acima.

    As tabelas saem de `vars(rotulos)`. Tabela nova sem gaveta reprova NOMEANDO -- que e a diferenca
    entre um inventario e uma lista que envelhece.

    Motivo esperado, se falhar: `rotulos.py` ganhou (ou perdeu) uma tabela de modulo e ninguem disse
    em que gaveta ela cai.
    """
    tabelas = {nome for nome, valor in vars(rotulos).items()
               if nome.isupper() and isinstance(valor, (dict, set, frozenset))
               and nome not in TABELAS_QUE_NAO_SAO_TEXTO}
    sem_gaveta = sorted(tabelas - set(INVENTARIO))
    assert not sem_gaveta, (
        f"tabela(s) de `rotulos.py` fora de toda gaveta do inventario: {sem_gaveta}. "
        "Ou ela entra numa gaveta com medida, unidade, motivo e instrumento, ou ela sai do modulo."
    )
    fantasmas = sorted(nome for nome in INVENTARIO if nome.isupper() and nome not in tabelas)
    assert not fantasmas, f"gaveta(s) para tabela que nao existe mais: {fantasmas}"
    # E a MEDIDA de cada tabela bate com o tamanho dela: numero de gaveta que divergisse do objeto
    # seria a propria classe de defeito que este inventario existe para fechar.
    erradas = {nome: (len(getattr(rotulos, nome)), INVENTARIO[nome].quantos)
               for nome in sorted(tabelas)
               if len(getattr(rotulos, nome)) != INVENTARIO[nome].quantos}
    assert not erradas, (
        "tabela(s) cujo tamanho nao bate com a medida declarada na gaveta (medido, declarado): "
        f"{erradas}"
    )


# ================================================================================================
# O DOMINIO `rotulos.*` DO CATALOGO
# ================================================================================================

PREFIXO_DOS_ROTULOS = "rotulos."
# As chaves que esta PR acrescenta, por familia e por total. MEDIDO na PR, nao copiado do plano -- que
# listava `rotulos.coluna.*`, `rotulos.palavra.*` e tres molduras, e nao as preposicoes nem a quarta
# moldura.
CHAVES_DE_ROTULOS = {"rotulos.coluna.": 50, "rotulos.palavra.": 30, "rotulos.moldura.": 4,
                     "rotulos.preposicao.": 3}
TOTAL_DE_CHAVES_DE_ROTULOS = 87


def test_as_chaves_de_rotulos_do_catalogo_tem_contagem_exata_por_familia():
    """O TAMANHO DO DOMINIO `rotulos.*`, por familia e por total, pinado por IGUALDADE.

    POR FAMILIA E NAO SO POR TOTAL, pelo mesmo motivo do pino de `CHAVES_POR_PREFIXO`: um total fecha
    por acidente quando uma chave sai de uma familia e outra entra em outra.

    Motivo esperado, se falhar: entrou ou saiu chave de rotulo. Atualize os numeros no mesmo commit e
    diga no corpo da PR qual familia mudou -- o mesmo contrato do marcador do README.
    """
    medido: dict[str, int] = {prefixo: 0 for prefixo in CHAVES_DE_ROTULOS}
    sem_familia = []
    for chave in mensagens.chaves(mensagens.IDIOMA_PADRAO):
        if not chave.startswith(PREFIXO_DOS_ROTULOS):
            continue
        for prefixo in CHAVES_DE_ROTULOS:
            if chave.startswith(prefixo):
                medido[prefixo] += 1
                break
        else:
            sem_familia.append(chave)
    assert not sem_familia, f"chave(s) de rotulo fora de toda familia declarada: {sorted(sem_familia)}"
    assert medido == CHAVES_DE_ROTULOS, (
        f"o dominio `rotulos.*` mudou de tamanho: medido {medido}, declarado {CHAVES_DE_ROTULOS}"
    )
    assert sum(medido.values()) == TOTAL_DE_CHAVES_DE_ROTULOS


def test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo():
    """AS DUAS FONTES DO MESMO TEXTO, conferidas NOS DOIS SENTIDOS -- o desenho de `ENUMS` <-> `enum.*`.

    `PHRASES` e `PORTUGUESE` continuam no modulo guardando a PERTINENCIA, e o catalogo guarda o
    TEXTO. Duas fontes para o mesmo texto e risco, e por isso ele e medido em vez de prometido.

    Motivo esperado, se falhar: alguem editou a redacao de um nome de coluna ou de uma palavra num
    dos dois lugares.
    """
    do_catalogo = {chave[len(rotulos.PREFIXO_DA_COLUNA):]: texto
                   for chave, texto in CATALOGO.mensagens.items()
                   if chave.startswith(rotulos.PREFIXO_DA_COLUNA)}
    assert do_catalogo == rotulos.PHRASES, (
        "o catalogo e `PHRASES` divergiram.\n"
        f"  so no catalogo: {sorted(set(do_catalogo) - set(rotulos.PHRASES))}\n"
        f"  so na tabela: {sorted(set(rotulos.PHRASES) - set(do_catalogo))}\n"
        "  texto diferente: "
        f"{sorted(k for k in set(do_catalogo) & set(rotulos.PHRASES) if do_catalogo[k] != rotulos.PHRASES[k])}"
    )
    do_catalogo = {chave[len(rotulos.PREFIXO_DA_PALAVRA):]: texto
                   for chave, texto in CATALOGO.mensagens.items()
                   if chave.startswith(rotulos.PREFIXO_DA_PALAVRA)}
    assert do_catalogo == rotulos.PORTUGUESE, (
        "o catalogo e `PORTUGUESE` divergiram.\n"
        f"  so no catalogo: {sorted(set(do_catalogo) - set(rotulos.PORTUGUESE))}\n"
        f"  so na tabela: {sorted(set(rotulos.PORTUGUESE) - set(do_catalogo))}\n"
        "  texto diferente: "
        f"{sorted(k for k in set(do_catalogo) & set(rotulos.PORTUGUESE) if do_catalogo[k] != rotulos.PORTUGUESE[k])}"
    )
    # E AS CHAVES AVULSAS EXISTEM, UMA A UMA, pelas CONSTANTES do modulo: chave citada no codigo e
    # ausente do catalogo estouraria `KeyError` so no ramo que a usa -- e ha ramo aqui que so roda
    # com nome de coluna que nenhuma base do golden tem.
    avulsas = {nome: getattr(rotulos, nome) for nome in dir(rotulos)
               if nome.startswith("CHAVE_") and isinstance(getattr(rotulos, nome), str)}
    assert len(avulsas) == 7, f"as constantes de chave avulsa mudaram de quantidade: {sorted(avulsas)}"
    faltando = {nome: chave for nome, chave in sorted(avulsas.items())
                if chave not in CATALOGO.mensagens}
    assert not faltando, f"constante(s) de chave que o catalogo nao tem: {faltando}"


# ------------------------------------------------------------------------------------------------
# O INVARIANTE QUE SUBSTITUI A DECLARACAO EM PROSA (decisao do Mestre, 16/12)
# ------------------------------------------------------------------------------------------------
#
# IDIOMA DISPONIVEL IMPLICA CATALOGO DE ROTULOS COMPLETO PARA ELE. Nao e prosa dizendo "o `en-US`
# depende da PR C": e um invariante que fica VERMELHO exatamente no estado perigoso -- alguem poe
# `en-US` em `IDIOMAS_DISPONIVEIS` antes de o catalogo dele estar completo. Hoje vale por so haver o
# `pt-BR`, que e a propria referencia; depois da PR C vale pelo `en-US.json` completo, que e condicao
# de mescla dela. A PR C HERDA ESTE INSTRUMENTO em vez de inventar outro.


def _rotulos_faltando(idioma: str) -> list[str]:
    """As chaves `rotulos.*` que o catalogo de um idioma NAO tem, contra a referencia do `pt-BR`."""
    referencia = {chave for chave in mensagens.chaves(mensagens.IDIOMA_PADRAO)
                  if chave.startswith(PREFIXO_DOS_ROTULOS)}
    dele = {chave for chave in mensagens.chaves(idioma) if chave.startswith(PREFIXO_DOS_ROTULOS)}
    return sorted(referencia - dele)


def _idiomas_incompletos() -> dict[str, list[str]]:
    """Os idiomas DISPONIVEIS a que falta chave de rotulo. Dicionario vazio e o invariante valendo."""
    return {idioma: _rotulos_faltando(idioma) for idioma in mensagens.IDIOMAS_DISPONIVEIS
            if _rotulos_faltando(idioma)}


def test_idioma_disponivel_implica_catalogo_de_rotulos_completo():
    """O INVARIANTE: todo idioma que a API aceita tem o dominio `rotulos.*` inteiro.

    Motivo esperado, se falhar: um idioma entrou em `IDIOMAS_DISPONIVEIS` com o catalogo de rotulos
    pela metade. O cliente que o pedisse receberia o resumo com parte dos rotulos de coluna caindo no
    portugues, e a queda de `mensagens.t` NAO estoura: ela sai no documento com cara de certa.
    """
    assert mensagens.IDIOMAS_DISPONIVEIS, "nenhum idioma disponivel: o invariante nao mede nada"
    incompletos = _idiomas_incompletos()
    assert not incompletos, (
        "idioma(s) disponivel(eis) com o catalogo de rotulos incompleto: "
        + "; ".join(f"{idioma} (faltam {len(faltando)}: {faltando[:8]})"
                    for idioma, faltando in sorted(incompletos.items()))
    )


def test_o_invariante_do_catalogo_completo_fica_vermelho_com_idioma_sem_rotulos(monkeypatch):
    """CONTROLE POSITIVO OBRIGATORIO: invariante que nao pode disparar e pior que ausencia.

    A cena poe um `en-US` EM MEMORIA, com o catalogo sem nenhuma chave `rotulos.*` -- que e
    exatamente o estado perigoso --, e afirma que o invariante o acusa NOMEANDO o idioma e as chaves
    ausentes, com contagem. Sem esta metade, "o invariante esta verde" nao distinguiria "nenhum
    idioma incompleto" de "o invariante nao enxerga idioma nenhum".

    A cena e sintetica e vive so na memoria do processo: nenhum arquivo de catalogo e escrito.
    """
    monkeypatch.setitem(mensagens.CATALOGOS, INGLES, mensagens.Catalogo(
        INGLES,
        {chave: texto for chave, texto in CATALOGO.mensagens.items()
         if not chave.startswith(PREFIXO_DOS_ROTULOS)},
        {mensagens.SUPERFICIE_DO_RESUMO: []},
    ))
    monkeypatch.setattr(mensagens, "IDIOMAS_DISPONIVEIS",
                        tuple(sorted({*mensagens.IDIOMAS_DISPONIVEIS, INGLES})))
    faltando = _rotulos_faltando(INGLES)
    assert len(faltando) == TOTAL_DE_CHAVES_DE_ROTULOS, (
        f"a cena deveria acusar as {TOTAL_DE_CHAVES_DE_ROTULOS} chaves de rotulo e acusou "
        f"{len(faltando)}. Contagem zero significaria que o invariante nao enxerga idioma nenhum."
    )
    with pytest.raises(AssertionError) as erro:
        test_idioma_disponivel_implica_catalogo_de_rotulos_completo()
    assert INGLES in str(erro.value), "o invariante disparou sem nomear o idioma incompleto"
    assert str(TOTAL_DE_CHAVES_DE_ROTULOS) in str(erro.value), (
        "o invariante disparou sem dizer QUANTAS chaves faltam"
    )


def test_o_conjunto_de_idiomas_com_gramatica_e_pinado_por_igualdade():
    """A QUEDA DE `gramatica()` E SILENCIOSA, entao o conjunto dela e pinado (precisao do Mestre).

    Sem o pino, um idioma de VERDADE acrescentado ao produto sem gramatica cairia no portugues
    CALADO -- a classe de defeito que esta serie acabou de pagar caro. Com o pino, idioma real sem
    gramatica fica vermelho aqui; o pseudo-idioma dos testes continua caindo por DESENHO, porque ele
    nao e idioma do produto e nao entra em `IDIOMAS_DISPONIVEIS`. A queda fica permitida onde e
    desenho e proibida onde seria furo.

    Motivo esperado, se falhar: `GRAMATICAS` ganhou ou perdeu idioma, ou um idioma entrou em
    `IDIOMAS_DISPONIVEIS` sem gramatica declarada.
    """
    assert rotulos.IDIOMAS_COM_GRAMATICA == frozenset({mensagens.IDIOMA_PADRAO, INGLES}), (
        f"os idiomas com gramatica mudaram: {sorted(rotulos.IDIOMAS_COM_GRAMATICA)}"
    )
    assert rotulos.IDIOMAS_COM_GRAMATICA == frozenset(rotulos.GRAMATICAS)
    sem_gramatica = sorted(set(mensagens.IDIOMAS_DISPONIVEIS) - rotulos.IDIOMAS_COM_GRAMATICA)
    assert not sem_gramatica, (
        f"idioma(s) disponivel(eis) sem gramatica declarada: {sem_gramatica}. Eles cairiam na "
        "gramatica portuguesa em silencio, e o rotulo sairia montado pela regra errada."
    )
    # E A QUEDA CONTINUA VALENDO para quem nao e idioma do produto: e dela que o pseudo-idioma vive,
    # e sem este caso alguem poderia "consertar" a queda e deixar `(P1)` vermelha sem entender por que.
    assert rotulos.gramatica("xx") == rotulos.GRAMATICAS[mensagens.IDIOMA_PADRAO]
    assert rotulos.gramatica() == rotulos.GRAMATICAS[mensagens.IDIOMA_PADRAO]
    assert rotulos.gramatica(INGLES) != rotulos.GRAMATICAS[mensagens.IDIOMA_PADRAO]


def _diferenca(medido: dict, congelado: dict) -> str:
    """A mensagem de falha das igualdades de texto: so o que divergiu, nomeado."""
    linhas = [f"  {chave!r}: produto {medido[chave]!r}, congelado {congelado[chave]!r}"
              for chave in sorted(set(medido) & set(congelado))
              if medido[chave] != congelado[chave]]
    faltando = sorted(set(congelado) ^ set(medido))
    return ("rotulo(s) que mudaram de texto desde a medida desta PR:\n" + "\n".join(linhas)
            + (f"\n  so num dos lados: {faltando}" if faltando else "")
            + "\n\nEsta PR promete portugues identico. Diferenca em `pt-BR` e portugues entregue "
              "mudando; diferenca em `en-US` e a gramatica inglesa mudando.")
