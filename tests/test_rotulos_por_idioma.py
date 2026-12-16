"""(B) O nome legivel de uma coluna por IDIOMA: a caracterizacao de hoje e a guarda do portugues.

ESTE ARQUIVO E O PRIMEIRO COMMIT DA PR E FICA VERDE NA `main` DE HOJE, com zero pulados e sem
`xfail` -- `scripts/trava_ci.py` le `<skipped>` como suite que encolheu e reprova o job. O commit que
conserta INVERTE a caracterizacao de assinatura, no mesmo PR.

O QUE ESTE ARQUIVO PRENDE, e sao tres propriedades DISTINTAS. A distincao esta escrita porque, sem
ela, uma contagem de cobertura vira argumento para apagar a unica testemunha de uma delas:

  1. UMA ERA: `friendly_name`, `labels_for`, `_base` e `_english` NAO recebem idioma em `0def2ee`.
     E afirmacao sobre a FORMA do modulo, por `inspect.signature`, e e ela que o commit 2 inverte.
     Prende "nada mudou nesta assinatura desde `0def2ee`" -- nao prende origem de texto nenhum.
  2. UMA ORIGEM: o portugues que cada entrada de `PHRASES` entrega HOJE, e o que a amostra derivada
     das bases do golden entrega hoje, byte a byte, contra LITERAL CONGELADO NESTE ARQUIVO. Prende
     "o texto saiu da tabela do produto e bate com o que estava escrito quando isto foi medido".
  3. UM RAMO DE GRAMATICA: o colapso de `(Mediana|Média) de (média|Média) de` em `relabel`, que e
     literal em portugues. Prende "este ramo EXISTE e dispara", medido, e nao suposto -- e e sobre
     essa medida que a gaveta "fora com condicao de saida" do inventario se apoia.

`level_labels` NAO ESTA AQUI, de proposito e por decisao do Mestre (16/12). Quem lhe da `idioma` e a
PR A2, e caracterizacao de assinatura se atribui a UMA PR so: com as duas em paralelo, uma afirmacao
daqui sobre `level_labels` nasceria vermelha na `main` se a A2 mesclasse primeiro, por motivo que nao
e defeito. Nao a cite como caracterizada aqui.

## O MECANISMO QUE TODA PROVA DE CARACTERIZACAO DESTE ARQUIVO CARREGA (C2, ditado pelo Mestre)

Na PR A1 uma testemunha deste tipo passou A VAZIO: o lado "antigo" era sintetizado chamando o mesmo
`render` que o teste exercitava, entao a prova comparava dois caminhos de leitura do MESMO head --
verde, provando nada. Custou auditoria dirigida, reconferencia externa e duas rodadas. As quatro
regras que saem dali valem em cada caso abaixo:

  1. O LADO ANTIGO VEM DE FORA DO CODIGO SOB TESTE. Aqui ele e literal congelado neste arquivo
     (`PORTUGUES_DE_PHRASES`, `PORTUGUES_DA_AMOSTRA`, `PORTUGUES_DOS_PLANTADOS`), nunca produzido
     por chamada ao produto. Uma tabela gerada por `{c: friendly_name(c) for c in ...}` compararia o
     produto consigo mesmo.
  2. CANARIO DE CORRUPCAO COM CONTAGEM DE ACERTOS. Cada testemunha aplica a cena que DEVERIA
     quebra-la e conta quantas folhas a cena casou. Cena que casa ZERO deixaria a prova verde, e
     esse verde seria lido como cobertura: entao contagem zero ABORTA, nomeando a cena.
  3. O CANARIO E ESCRITO NA FORMA QUE O PRODUTO USA DE VERDADE, resolvida LENDO O SITIO. Na A1 a
     cena foi escrita sobre a forma percentual enquanto o sitio usava a forma numero: casou zero
     folhas, passou, e quase virou "ausencia de cobertura" por engano. Cada cena abaixo cita a linha
     do sitio que ela corrompe.
  4. AS CONTAGENS SAO PINADAS POR IGUALDADE, nunca por piso. `>= 1` deixaria a cena encolher sem
     nada ficar vermelho, que e a classe do marcador do README.

MEDIDO EM `0def2ee`, e por isso a cena de `FEMININE` existe: com a amostra derivada e os plantados da
primeira versao deste arquivo, esvaziar `FEMININE` casava ZERO folhas -- a tabela nao era alcancada
por coluna nenhuma da amostra, e a testemunha dela teria nascido vazia. As colunas `*_total` com
nucleo feminino (`review_total`, `city_total`, ...) entraram por causa dessa medida, nao por gosto.

NENHUMA CENA TOCA ARQUIVO DO REPOSITORIO. As bases do golden sao escritas em diretorio temporario do
pytest, com trinta linhas, e so o CABECALHO delas e lido: o que esta amostra precisa e o nome das
colunas, nao o conteudo.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

import golden_documentos as golden
import test_frases_do_resumo as frases
from safe_analytics import rotulos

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


def _colunas_do_golden(raiz: Path) -> set[str]:
    """As colunas de cada base do golden, lidas do cabecalho que o proprio construtor escreve."""
    achadas: set[str] = set()
    for base in golden.BASES:
        arquivo = raiz / f"{base.nome}.csv"
        base.construir(arquivo, LINHAS_DA_AMOSTRA)
        achadas.update(arquivo.read_text(encoding="utf-8").splitlines()[0].split(";"))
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


# A particao da amostra, medida em `0def2ee`, por IGUALDADE. Ela existe para a amostra nao encolher em
# silencio: uma base do golden que perdesse colunas deixaria a comparacao concordar com menos.
TAMANHO_DA_AMOSTRA = {"golden": 18, "grade": 15, "uniao": 27}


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
# LITERAL, e nao `{c: friendly_name(c) for c in amostra}`. Medido em `0def2ee`. Este e o lado "antigo"
# da regra 1 do mecanismo C2: ele nao vem de chamada nenhuma ao produto, e por isso a igualdade abaixo
# nao e dois caminhos de leitura do mesmo head.
PORTUGUES_DA_AMOSTRA = {
    "canal": "Canal",
    "categoria": "Categoria",
    "cliente_id": "Cliente ID",
    "comentario": "Comentario",
    "custo": "Custo",
    "data_entrega": "Data entrega",
    "data_prometida": "Data prometida",
    "data_venda": "Data venda",
    "desconto": "Desconto",
    "dia": "Dia",
    "dias": "Dias",
    "entrega": "Entrega",
    "frete_valor": "Frete valor",
    "id": "Código",
    "indice": "Indice",
    "itens": "Itens",
    "nome_cliente": "Nome cliente",
    "nota": "Nota",
    "pedido_id": "Pedido ID",
    "produto": "Produto",
    "produto_id": "Produto ID",
    "receita": "Receita",
    "regiao": "Região",
    "setor": "Setor",
    "status": "Situação",
    "valor_venda": "Valor venda",
    "vendedor_id": "Vendedor ID",
}

# OS PLANTADOS, e cada grupo existe por uma medida. A amostra derivada das bases do golden NAO alcanca
# `PHRASES` (cena medida: corromper os 50 valores muda ZERO rotulo dela), nao alcanca as molduras, e
# nao alcanca `MASCULINE`/`FEMININE`. Sem estes, as testemunhas daquelas tabelas nasceriam vazias --
# que e exatamente o que a regra 2 do mecanismo C2 proibe.
PORTUGUES_DOS_PLANTADOS = {
    # As tres molduras de `friendly_name` (`rotulos.py:86`, `:89`, `:92`).
    "qtd_registros": "Quantidade de registros",
    "receita_media": "Média de receita",
    "valor_venda_media": "Média de valor venda",
    "produto_principal": "Produto",
    # A excecao de SIGLA da moldura de media (`rotulos.py:92`): `base[:2].isupper()` mantem a caixa.
    "uf_media": "Média de UF",
    "pib_media": "Média de PIB",
    # `UPPER` (`rotulos.py:38`), inclusive o glifo WinAnsi de `m2`.
    "cep": "CEP",
    "pib": "PIB",
    "m2": "M²",
    # `PHRASES` (`rotulos.py:7`), inclusive as duas entradas com `m²` dentro.
    "area_m2": "Área (m²)",
    "preco_m2": "Preço por m²",
    "seller_state": "Estado do vendedor",
    "customer_id": "Código do cliente no pedido",
    "order_id": "Pedido",
    # `ENGLISH` (`rotulos.py:24`) com nucleo MASCULINO (`do`) e com nucleo FEMININO (`da`).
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
    # `PORTUGUESE` (`rotulos.py:32`) e o token que NENHUMA tabela conhece: sai como esta.
    "qty": "Quantidade",
    "quantity": "Quantidade",
    "coluna_desconhecida": "Coluna desconhecida",
    # A COLISAO SO EM INGLES, plantada aqui ja no portugues: os dois nomes sao DISTINTOS em `pt-BR`
    # e passam a coincidir quando o rotulo sai em ingles (`Average of receita` dos dois lados). O
    # caso em `en-US` entra no commit 2, quando `labels_for` tiver `idioma`; aqui fica congelado o
    # lado portugues dele, que e o que esta PR promete nao mudar.
    "average_of_receita": "Average of receita",
}


def test_o_portugues_da_amostra_derivada_bate_com_o_literal_congelado(amostra_derivada):
    """(ii) A GUARDA DE PREMISSA: o rotulo de cada coluna da amostra e o de `0def2ee`, byte a byte.

    Motivo esperado, se falhar: a humanizacao de nome de coluna mudou. Esta PR promete portugues
    identico; qualquer diferenca aqui e mudanca de portugues entregue, e nao refatoracao.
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


# ================================================================================================
# (i) AS CINQUENTA ENTRADAS DE `PHRASES`, uma a uma
# ================================================================================================
#
# POR QUE SEPARADO DA AMOSTRA, e a razao e medida: a amostra derivada das bases do golden e da grade
# de frases nao toca `PHRASES` em coluna nenhuma (cena medida mais abaixo: corromper os 50 valores
# muda zero rotulo da amostra). Entao a cobertura de `PHRASES` sai daqui, e a contagem e exata.
#
# O lado antigo continua vindo de FORA: a comparacao e contra `PHRASES[nome]`, a TABELA, e nao contra
# `friendly_name` -- o que se afirma e que a primeira porta de `_base` (`rotulos.py:67-68`) devolve a
# entrada da tabela sem tocar nela. Quando o texto migrar para o catalogo, no commit 2, esta mesma
# igualdade passa a ser a prova de que o catalogo e a tabela nao divergiram, nos dois sentidos -- o
# mesmo desenho de `ENUMS` <-> `enum.*`.
ENTRADAS_DE_PHRASES = 50


def test_cada_entrada_de_phrases_sai_inteira_de_friendly_name():
    """(i) `friendly_name(nome) == PHRASES[nome]` para as cinquenta entradas, e sao cinquenta.

    Motivo esperado, se falhar: alguem editou a redacao de um nome de coluna, ou acrescentou (ou
    tirou) uma entrada. Os dois mudam portugues entregue.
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
# (iii) A CARACTERIZACAO DE ASSINATURA -- a afirmacao que o commit 2 INVERTE
# ================================================================================================
#
# ESCOPO FECHADO POR DECISAO DO MESTRE (16/12): quatro funcoes, e `level_labels` fora.
FUNCOES_CARACTERIZADAS = ("friendly_name", "labels_for", "_base", "_english")
PARAMETRO = "idioma"


def _com_parametro_de_idioma() -> list[str]:
    """As funcoes caracterizadas cuja assinatura TEM `idioma`, por `inspect.signature`.

    Lista vazia e a afirmacao deste commit. O commit 2 inverte: a lista passa a ser as quatro.
    """
    achadas = []
    for nome in FUNCOES_CARACTERIZADAS:
        funcao = getattr(rotulos, nome)
        if PARAMETRO in inspect.signature(funcao).parameters:
            achadas.append(nome)
    return achadas


def test_hoje_nenhuma_das_quatro_funcoes_de_rotulo_recebe_idioma():
    """(iii) A CARACTERIZACAO: em `0def2ee`, nenhuma das quatro tem `idioma`. O commit 2 inverte.

    Motivo esperado, se falhar na `main`: alguem ja deu idioma a uma delas, e entao esta PR nao e a
    primeira a fazer isso -- pare e remeça antes de seguir.

    O CANARIO VEM JUNTO, e com contagem: sem ele, esta prova ficaria verde tambem se
    `inspect.signature` parasse de ver parametro nenhum (nome errado em `FUNCOES_CARACTERIZADAS`,
    `functools.wraps` por cima, um decorador que apagasse a assinatura). Verde por cegueira seria
    lido como "a assinatura esta caracterizada".
    """
    assert len(FUNCOES_CARACTERIZADAS) == 4, "o escopo da caracterizacao e de quatro funcoes"
    assert _com_parametro_de_idioma() == [], (
        f"ja ha funcao de rotulo com {PARAMETRO!r} na assinatura: {_com_parametro_de_idioma()}. "
        "Esta caracterizacao afirma a assinatura de hoje; se ela ja mudou, remeça a PR inteira."
    )
    # E as quatro EXISTEM e tem assinatura legivel: nome que sumiu num rename reprova aqui, e nao
    # vira um `getattr` que o teste nunca alcanca.
    for nome in FUNCOES_CARACTERIZADAS:
        funcao = getattr(rotulos, nome, None)
        assert callable(funcao), f"`rotulos.{nome}` nao existe mais; a caracterizacao perdeu o alvo"
        assert inspect.signature(funcao).parameters, f"`rotulos.{nome}` ficou sem parametro nenhum"


def test_o_canario_da_caracterizacao_de_assinatura_casa_as_quatro(monkeypatch):
    """O CANARIO COM CONTAGEM: a cena que deveria quebrar a caracterizacao casa as QUATRO funcoes.

    A CENA, NA FORMA QUE O COMMIT 2 VAI USAR DE VERDADE, lida do sitio: cada uma das quatro ganha um
    parametro NOMEADO `idioma` com o padrao `mensagens.IDIOMA_PADRAO` -- e exatamente a forma que o
    conserto introduz, e nao "uma funcao qualquer com um parametro a mais".

    Motivo esperado, se falhar: a cena deixou de casar. Contagem ZERO significaria que a
    caracterizacao nao enxerga a mudanca que ela existe para enxergar, e nesse caso o verde do caso
    acima seria lido como cobertura de uma propriedade que ninguem prende.
    """
    def _dublo(*_args, idioma: str = "pt-BR", **_kwargs):
        return ""

    for nome in FUNCOES_CARACTERIZADAS:
        monkeypatch.setattr(rotulos, nome, _dublo)
    acertos = _com_parametro_de_idioma()
    assert len(acertos) == len(FUNCOES_CARACTERIZADAS), (
        f"a cena de corrupcao casou {len(acertos)} de {len(FUNCOES_CARACTERIZADAS)} funcao(oes) "
        f"({acertos}). Cena que casa zero deixa a caracterizacao verde a vazio."
    )


# ================================================================================================
# OS CANARIOS DAS TESTEMUNHAS DE TEXTO, COM CONTAGEM DE ACERTOS POR CENA
# ================================================================================================
#
# Cada cena corrompe UMA tabela do modulo, NA FORMA EM QUE O SITIO A CONSULTA, e a contagem diz
# quantas folhas de cada conjunto a cena casou. As contagens sao pinadas por IGUALDADE e medidas em
# `0def2ee`. Zero em todas as colunas de uma cena aborta: a cena nao alcanca folha nenhuma, e as
# testemunhas daquela tabela estariam verdes a vazio.
#
# A FORMA DE CADA CENA FOI RESOLVIDA LENDO O SITIO, e nao escrita como "parece certo":
#
#   - `PHRASES` e consultada por `name in PHRASES` e `PHRASES[name]` (`rotulos.py:67-68`): corromper
#     o VALOR muda o rotulo; corromper a CHAVE mudaria a pertinencia, que e outra coisa.
#   - `PORTUGUESE` e consultada por `PORTUGUESE.get(token, token)` (`rotulos.py:48`), DEPOIS de
#     `UPPER` e do padrao `[a-z]+\d+`: por isso `pedido_id` nao aparece nesta cena, e sim na de
#     `UPPER`.
#   - `ENGLISH` e lida por VALOR (`ENGLISH[token]`, `rotulos.py:56` e `:58`) e por PERTINENCIA
#     (`token in ENGLISH`, `:53`): a cena corrompe o valor, que e o que chega ao rotulo.
#   - `UPPER` e consultada por pertinencia (`rotulos.py:44`); esvazia-la derruba a sigla E o glifo de
#     `m2`, e faz `id` cair no caminho de `[a-z]+\d+` dentro de `pedido_id`.
#   - `MASCULINE`/`FEMININE` sao consultadas so por `_english` (`rotulos.py:62`) e so escolhem
#     `do`/`da`/`de`: esvazia-las troca a preposicao, e nada mais.
CENAS_DO_CANARIO = {
    "PHRASES com o valor corrompido": {"amostra": 0, "plantados": 5, "phrases": 50},
    "PORTUGUESE com o valor corrompido": {"amostra": 1, "plantados": 0, "phrases": 0},
    "ENGLISH com o valor corrompido": {"amostra": 1, "plantados": 12, "phrases": 0},
    "UPPER esvaziada": {"amostra": 4, "plantados": 5, "phrases": 0},
    "MASCULINE esvaziada": {"amostra": 0, "plantados": 4, "phrases": 0},
    "FEMININE esvaziada": {"amostra": 0, "plantados": 6, "phrases": 0},
}


def _aplicar_cena(monkeypatch, cena: str) -> None:
    """A cena de corrupcao, na forma em que o sitio consulta a tabela."""
    if cena.startswith("PHRASES"):
        monkeypatch.setattr(rotulos, "PHRASES",
                            {k: f"{v} CORROMPIDO" for k, v in rotulos.PHRASES.items()})
    elif cena.startswith("PORTUGUESE"):
        monkeypatch.setattr(rotulos, "PORTUGUESE",
                            {k: f"{v}corrompido" for k, v in rotulos.PORTUGUESE.items()})
    elif cena.startswith("ENGLISH"):
        monkeypatch.setattr(rotulos, "ENGLISH",
                            {k: f"{v}corrompido" for k, v in rotulos.ENGLISH.items()})
    elif cena.startswith("UPPER"):
        monkeypatch.setattr(rotulos, "UPPER", set())
    elif cena.startswith("MASCULINE"):
        monkeypatch.setattr(rotulos, "MASCULINE", set())
    elif cena.startswith("FEMININE"):
        monkeypatch.setattr(rotulos, "FEMININE", set())
    else:  # pragma: no cover - cena desconhecida e defeito de escrita, nao estado do produto
        raise AssertionError(f"cena sem receita: {cena!r}")


@pytest.mark.parametrize("cena", sorted(CENAS_DO_CANARIO))
def test_cada_cena_de_corrupcao_casa_a_contagem_declarada(cena, monkeypatch, amostra_derivada):
    """A REGRA 2 DO MECANISMO C2: cena aplicada, acertos contados, zero ABORTA.

    Motivo esperado, se falhar: a cena passou a casar outra quantidade de folhas. Se subiu, a
    testemunha cobre mais e a linha sobe junto; se caiu para zero em todas as colunas, a tabela
    deixou de ser alcancada e a testemunha dela esta verde A VAZIO -- que e o defeito que custou duas
    rodadas na PR A1.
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
        "testemunha daquela tabela verde a vazio, e esse verde seria lido como cobertura."
    )
    assert medido == CENAS_DO_CANARIO[cena], (
        f"a cena {cena!r} mudou de alcance: medido {medido}, declarado {CENAS_DO_CANARIO[cena]}"
    )


def test_nenhuma_cena_do_canario_fica_sem_tabela_e_nenhuma_tabela_fica_sem_cena():
    """A COMPLETUDE DAS CENAS, derivada do modulo e nao de lista: tabela nova exige cena nova.

    Motivo esperado, se falhar: `rotulos.py` ganhou (ou perdeu) uma tabela de modulo em caixa alta.
    Tabela sem cena de corrupcao e tabela cuja testemunha ninguem mediu.
    """
    do_modulo = {nome for nome in vars(rotulos)
                 if nome.isupper() and isinstance(getattr(rotulos, nome), (dict, set, frozenset))}
    das_cenas = {cena.split()[0] for cena in CENAS_DO_CANARIO}
    assert do_modulo == das_cenas, (
        "as tabelas de `rotulos.py` e as cenas do canario divergiram:\n"
        f"  tabela sem cena: {sorted(do_modulo - das_cenas)}\n"
        f"  cena sem tabela: {sorted(das_cenas - do_modulo)}"
    )


# ================================================================================================
# (iii) O RAMO DE GRAMATICA DE `relabel`: o colapso de "Mediana de média de"
# ================================================================================================
#
# A REGEX (`rotulos.py:136`) e LITERAL EM PORTUGUES. A gaveta do inventario que a declara "fora, com
# condicao de saida" so vale se o ramo EXISTIR e DISPARAR -- ramo que ninguem alcanca nao precisa de
# gaveta, precisa de remocao. Entao aqui ele e alcancado, MEDIDO, e nao suposto.
#
# A FORMA DO TITULO FOI LIDA DO SITIO, e nao inventada: `insights.py:267` monta
# `f"Média de {right['nome']} por faixa de {left['nome']}"` com o NOME TECNICO da coluna dentro, e
# `service._readable` (`service.py:697`) passa esse titulo por `relabel` com os rotulos do idioma. E
# essa composicao -- moldura em portugues no sitio + rotulo que tambem comeca com "Média de" -- que
# produz "Média de média de" e faz o colapso disparar.
TITULO_DO_SITIO = "Média de {direita} por faixa de {esquerda}"

# Medido em `0def2ee`, rodando `rotulos.relabel` (a funcao do produto) sobre a cena sintetica.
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
            f"`relabel({cru!r})` entregou {entregue!r} e o medido em `0def2ee` e {esperado!r}"
        )
        # E O COLAPSO E OBSERVADO PELA DIFERENCA ENTRE AS DUAS ETAPAS de `relabel`, e nao por
        # reimplementar a regex. Reimplementa-la aqui seria comparar duas escritas da MESMA regra --
        # a classe de defeito que o cabecalho deste arquivo descreve. A primeira etapa e a
        # substituicao de nome por rotulo (`rotulos.py:125-135`, com a minusculizacao no meio da
        # frase); a segunda e o colapso (`:136`). Se a segunda nao fizer nada, as duas coincidem.
        substituido = cru.replace("receita_media", rotulo_que_repete_a_moldura[0].lower()
                                  + rotulo_que_repete_a_moldura[1:])
        assert (entregue != substituido) == colapsou, (
            f"a cena {cru!r} deixou de alcancar o ramo do colapso (ou passou a alcanca-lo): depois "
            f"so da substituicao de nome o texto e {substituido!r} e `relabel` entregou {entregue!r}"
        )


def _diferenca(medido: dict, congelado: dict) -> str:
    """A mensagem de falha das igualdades de texto: so o que divergiu, nomeado."""
    linhas = [f"  {chave!r}: produto {medido[chave]!r}, congelado {congelado[chave]!r}"
              for chave in sorted(set(medido) & set(congelado))
              if medido[chave] != congelado[chave]]
    return ("rotulo(s) que mudaram de texto desde a medida de `0def2ee`:\n" + "\n".join(linhas)
            + "\n\nEsta PR promete portugues identico. Diferenca aqui e portugues entregue mudando.")
