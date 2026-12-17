"""Formatacao de numero e de data por idioma. O unico lugar do produto em Python.

O PASSO 5 DO ROTEIRO DE I18N. Antes desta PR, a convencao de pt-BR estava escrita em vinte e tantos
lugares, cada um a mao: sete funcoes auxiliares com o mesmo corpo e mais de uma dezena de trocas em
linha, no meio da frase que o documento imprime. O produto nao tinha como falar outra lingua sem
achar todos, e nao tinha como ACHAR todos -- a lista escrita a mao do plano tinha quatro modulos e
oito linhas de `report.py` a menos do que o repositorio. Agora a convencao mora aqui, e a varredura de
`tests/test_formato_unico.py` mantem a lista derivada e medida.

ESTA PR NAO TRADUZ NADA. `pt-BR` e o padrao de todas as funcoes e o comportamento em portugues e
identico ao de `27d43df`, provado pelo golden dos doze entregaveis
(`tests/test_golden_documentos.py`), pela tabela de equivalencia com cada forma antiga
(`tests/test_formato.py`) e pela tabela de casas decimais por sitio, derivada do fonte em
`tests/formato_sitios.py`. `en-US` existe definido e testado, e nada no produto o usa ainda.

A API E A MESMA do `frontend/src/formato.js`, nome por nome: `numero`, `inteiro`, `percentual`,
`data`, `data_hora`, `carimbo_utc` e `dialeto_csv`. Os nomes em JavaScript ficam em `snake_case` e nao
em `camelCase` de proposito -- API "igual" conferida por tradutor de nome nao e API igual, e
`tests/test_formato.py` compara os dois lados por ASSINATURA (nome, parametros e padroes), e nao so
por nome: `percentual` tinha `milhar` em Python e nao tinha em JavaScript, e a comparacao por nome
achou os dois iguais durante dois passos. O passo 6 fecha isso nos dois sentidos -- `milhar` entra no
JavaScript e `carimbo_utc` nasce nos DOIS runtimes.

O QUE ESTE MODULO NAO FAZ, dito aqui para ninguem contar com o que nao existe:

  - NAO le numero nem data. Formato de LEITURA e contrato de dados, nao convencao de exibicao:
    `cleaning.DATE_FORMATS` detecta data no arquivo do cliente, `preparo.DATE_FORMATS` nomeia o que o
    usuario escolhe, e `acompanhamento.clean_targets`, `perguntas._condition` e o `parseNumber` de
    `frontend/src/App.jsx` leem o numero que o usuario digitou. Trocar qualquer um deles muda o que o programa ENTENDE de um
    CSV ou de um campo de meta. Nenhum se localiza, e cada um esta declarado com motivo na varredura.
  - NAO ordena. `frontend/src/chartRules.js` usa `localeCompare` com `numeric: true` para ORDENAR
    rotulo de categoria, nao para formatar. Colacao e eixo do passo 6 ou 7; unifica-la aqui mudaria a
    ordem das categorias no grafico, que e comportamento visivel e nao e o que esta PR faz.
  - NAO decide chave de maquina. O `strftime(..., '%Y-%m')` dentro do SQL produz a CHAVE do periodo,
    que vira rotulo do eixo e criterio de agrupamento, e o `%Y%m%d_%H%M%S` de
    `service._suggested_name` e o `%Y-%m-%d_%H%M` de `backup` compoem NOME DE ARQUIVO. Localizar qualquer um mudaria agrupamento ou nome de
    arquivo, nao a aparencia de uma data.
  - NAO formata texto de grafico. Eixo e rotulo de grafico sao DESENHADOS dentro do PNG pelo
    matplotlib (`report._chart` e `report.fatia_da_rosca`) e pelo ECharts na tela. Os dois continuam com a
    formatacao de hoje; o PNG nem e alcancavel por extrator de texto, e isso esta declarado no golden.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple


class Convencao(NamedTuple):
    """Como um idioma escreve numero, data e CSV, e quando ele agrupa o milhar."""

    milhar: str
    decimal: str
    data: str
    data_hora: str
    # O CARIMBO TECNICO, que nao e `data_hora`. O resumo imprime "Ultima atualizacao da analise:
    # 2026-12-31 23:45:07 UTC", e `data_hora` em pt-BR daria "31/12/2026 23:45" -- outra ordem, sem
    # segundo. Passar o carimbo por `data_hora` MUDARIA o portugues entregue, e esta PR nao muda
    # portugues; entao ele e convencao propria, com a forma de hoje.
    carimbo: str
    csv_separador: str
    csv_decimal: str
    csv_bom: bool
    # O AGRUPAMENTO DE MILHAR COMO CONVENCAO DE IDIOMA. Decisao do dono, 2026-12-15.
    #
    # Os sitios do produto que passam `milhar=False` existem porque a forma antiga DELES nunca
    # agrupava, e ligar o agrupamento em qualquer um mudaria numero no relatorio em portugues -- cada
    # um tem caso de equivalencia proprio em `tests/test_equivalencia_por_sitio.py`. Em ingles isso
    # entrega `1234.5` dentro de frase inglesa, que em `en-US` se le como erro de digitacao.
    #
    # A saida NAO e toca-los um a um: e uma porta so. `agrupa_sempre` e TRUE em `en-US` e FALSE em
    # `pt-BR`, e quem a honra e `agrupamento`, chamada de dentro de `numero`. Nenhum sitio de
    # GRANDEZA muda, o portugues fica identico, e o ingles agrupa em toda parte. `percentual` herda
    # por chamar `numero`, e `inteiro` ja agrupava sempre nos dois idiomas.
    #
    # ELA NAO ALCANCA O QUE NAO E GRANDEZA, e essa e a correcao do passo 7 que `NUNCA` carrega: o ano
    # nao agrupa em idioma nenhum, e a porta por aqui o agrupava. Veja `NUNCA`.
    #
    # QUANTOS SITIOS SAO DE CADA SENTIDO NAO SE ESCREVE AQUI, de proposito -- a contagem e derivada do
    # fonte e pinada por igualdade em `tests/test_formato_unico.py`. Numero escrito em
    # comentario envelhece calado: ate `d7c797c` estas linhas diziam "vinte e um sitios" e a derivacao
    # por `ast` mediu outro numero, porque a PR do catalogo de mensagens migrou dois sitios de camada.
    #
    # SEM PADRAO, de proposito: idioma novo tem de dizer o que faz. Com padrao, ele herdaria o
    # agrupamento do portugues calado, e a pergunta nunca seria feita.
    agrupa_sempre: bool


# As convencoes, uma por idioma. `pt-BR` reproduz, caractere por caractere, o que o produto ja fazia.
#
# `en-US` com relogio de 24 horas de proposito: `%I:%M %p` imprimiria "PM", que e TEXTO DE INTERFACE
# em ingles, e esta PR nao traduz nada. So a ORDEM da data muda aqui. O relogio de 12 horas entra com
# o catalogo de mensagens, no passo 6, e esta declarado como furo na varredura.
#
# `carimbo` E IGUAL NOS DOIS IDIOMAS, E ISSO E DECISAO DO DONO, de 2026-12-15 -- nao e mais o valor
# provisorio que este comentario declarava ate `81b789b`. A pergunta era "o carimbo UTC se localiza em
# en-US?", e a resposta e NAO: ele e CARIMBO TECNICO, nao data de leitura, e o `UTC` escrito ao lado ja
# diz que nao e hora local. Localiza-lo daria `12/31/2026 23:45:07` em ingles -- outra ordem, sem ganho
# nenhum para quem le, e um instante que deixa de ser ordenavel como texto.
#
# E NAO-MUDANCA DELIBERADA: nenhuma linha do produto muda por causa dela, e e por isso que ela tem caso
# executavel (`tests/test_formato.py::test_o_carimbo_utc_e_iso_nos_dois_idiomas_por_decisao`). Decisao
# guardada so na memoria de quem decidiu e exatamente o que a proxima pessoa desfaz de boa-fe, achando
# que esta consertando um descuido.
CONVENCOES = {
    "pt-BR": Convencao(milhar=".", decimal=",", data="%d/%m/%Y", data_hora="%d/%m/%Y %H:%M",
                       carimbo="%Y-%m-%d %H:%M:%S",
                       csv_separador=";", csv_decimal=",", csv_bom=True,
                       agrupa_sempre=False),
    "en-US": Convencao(milhar=",", decimal=".", data="%m/%d/%Y", data_hora="%m/%d/%Y %H:%M",
                       carimbo="%Y-%m-%d %H:%M:%S",
                       csv_separador=",", csv_decimal=".", csv_bom=True,
                       # Agrupa INCLUSIVE onde o portugues nao agrupa. Veja `Convencao.agrupa_sempre`.
                       agrupa_sempre=True),
}

IDIOMA_PADRAO = "pt-BR"

# ------------------------------------------------------------------------------------------------
# O TERCEIRO ESTADO DE `milhar`: O SITIO QUE NAO ESCREVE GRANDEZA.
#
# O DEFEITO QUE ELE CONSERTA, medido na PR C do passo 7 e nao imaginado: com o catalogo `en-US` no
# lugar, o ano saia `Jan/2,025` nos documentos entregues. A razao esta escrita em TRES sitios do
# produto desde antes desta PR -- "`2.024` nao e ano em lingua nenhuma" -- e o caminho ingles nao a
# honrava. Nao havia escolha de produto a fazer: havia regra escrita que o codigo nao cumpria.
#
# O MECANISMO DO DEFEITO: `milhar=False` COLAPSOU DUAS INTENCOES, e `milhar or modo.agrupa_sempre`
# tratava as duas como a primeira.
#
#   (1) "A FORMA ANTIGA DESTE SITIO NAO AGRUPAVA." Grandeza de verdade -- variacao, contagem,
#       valor-p, taxa -- que a forma de `27d43df` escrevia sem separador. A decisao do dono de
#       2026-12-15 sobrepoe isto DE PROPOSITO em `en-US`, e e dela que sai o `+14,774.7%` do aceite
#       (h). CONTINUA `False`, e nenhum desses sitios muda nesta PR.
#   (2) "AGRUPAR ISTO ESTARIA ERRADO EM QUALQUER IDIOMA." O ano. Nao e grandeza: e designacao escrita
#       com digitos, e separador de milhar dentro dela nao e convencao de lingua nenhuma. Passa a ser
#       `NUNCA`.
#
# POR QUE UM TERCEIRO ESTADO DO MESMO PARAMETRO, e nao um parametro novo ao lado. `milhar` responde
# UMA pergunta -- "este sitio agrupa?" -- e ela tem exatamente tres respostas. Dois booleanos
# (`milhar` mais um `agrupavel`) admitiriam a combinacao contraditoria "nao e agrupavel mas agrupa
# sempre", que teria de ser policiada ou resolvida em silencio; tres estados de um parametro so nao
# tem combinacao contraditoria nenhuma. E `True`/`False` ficam com o significado EXATO de hoje, entao
# os sitios do sentido (1) nao sao tocados: o controle do aceite (h) e provado por codigo que esta
# PR nao escreveu.
#
# POR QUE TEXTO E NAO `enum`. A especificacao de numero de `mensagens.numero` vai para o JSON do
# cofre. Um `Enum` precisaria de serializador na ida e de parser na volta -- uma tabela de traducao,
# que e o que o cabecalho deste modulo nomeia como "onde uma divergencia se esconde". O texto E a
# propria serializacao, igual dos dois lados e dentro do cofre.
#
# E ELE NAO PODE SER ENGOLIDO POR ENGANO: `agrupamento` recusa qualquer valor que nao seja um dos
# tres, do mesmo jeito que `convencao` recusa idioma desconhecido. Sem a recusa, `milhar="nuncaa"` e
# verdadeiro em Python e agruparia SEMPRE, calado -- defeito pior do que o consertado aqui.
NUNCA = "nunca"

# Os tres estados, para quem precisar enumera-los sem repetir a lista.
MILHAR = (True, False, NUNCA)


def confere_milhar(milhar) -> None:
    """Recusa `milhar` fora dos tres estados. UMA fonte, chamada na leitura E na gravacao.

    Ela existe separada de `agrupamento` porque quem GRAVA especificacao (`mensagens.numero`) precisa
    recusar sem ter convencao de idioma nenhuma na mao: validar com a convencao do portugues so para
    ter um objeto seria dizer que a recusa depende do idioma, e ela nao depende.

    A ORDEM DAS PERGUNTAS IMPORTA: `is True` e `is False` vem antes da comparacao com `NUNCA` para que
    `1` e `0` caiam na recusa em vez de passar por booleano. E a comparacao com `NUNCA` e por `==` e
    nao por `is`: o valor chega do JSON do cofre por `json.loads`, que devolve um `str` novo, e `is` o
    reprovaria no legitimo.

    ELA NAO TEM GEMEA EM JAVASCRIPT, e isso e assimetria DECLARADA e nao esquecimento: o lado da tela
    nao grava especificacao em cofre nenhum, entao nao ha segundo chamador la -- a recusa dele mora
    dentro de `agrupamento`, que e o unico caminho que ele tem. O dia em que a tela gravar
    especificacao, esta funcao nasce la tambem.
    """
    if milhar is True or milhar is False or milhar == NUNCA:
        return
    raise ValueError(f"Agrupamento de milhar desconhecido: {milhar!r}. Conhecidos: True, False, {NUNCA!r}.")


def agrupamento(milhar, modo: Convencao) -> bool:
    """Este numero agrupa o milhar? A PORTA UNICA, e o unico lugar que le `Convencao.agrupa_sempre`.

    `True`   -- agrupa sempre, em todo idioma.
    `False`  -- o SITIO nao agrupa, e a convencao do idioma tem a ultima palavra. Sentido (1).
    `NUNCA`  -- nao agrupa em idioma nenhum, e nenhuma convencao sobrepoe. Sentido (2).

    Veja o bloco de `NUNCA` para o que cada sentido e e por que eles precisavam ficar distinguiveis.
    """
    confere_milhar(milhar)
    if milhar is True:
        return True
    if milhar is False:
        return modo.agrupa_sempre
    return False


class DialetoCsv(NamedTuple):
    """As tres escolhas do CSV entregue, cada uma com teste proprio.

    O passo 2 unificou a saida em `;`, decimal com virgula e BOM, e isso E o dialeto `pt-BR`.

    O BOM NAO MUDA COM O IDIOMA, e isso e decisao, nao esquecimento: o BOM diz ao Excel que o arquivo
    e UTF-8, e sem ele o Excel de QUALQUER idioma abre acento quebrado. Ele e marca de CODIFICACAO,
    nao convencao de locale -- as duas escolhas que mudam sao o separador e o decimal.
    """

    separador: str
    decimal: str
    bom: bool


def convencao(idioma: str = IDIOMA_PADRAO) -> Convencao:
    """A convencao do idioma. Idioma desconhecido estoura em vez de cair no padrao.

    Cair no padrao esconderia o erro: a tela pediria `de-DE` e receberia numero em portugues, com
    aparencia plausivel. Um idioma que o produto nao sabe escrever tem de ser dito em voz alta.
    """
    try:
        return CONVENCOES[idioma]
    except KeyError:
        conhecidos = ", ".join(sorted(CONVENCOES))
        raise ValueError(f"Idioma sem convenção de formato: {idioma!r}. Conhecidos: {conhecidos}.") from None


def _separadores(texto: str, modo: Convencao) -> str:
    """Troca milhar e decimal de uma vez so.

    Python formata sempre em `en-US` (`1,234.56`), entao a troca e uma tabela de traducao SIMULTANEA.
    O codigo antigo fazia isso em tres passos, com um `X` de passagem no meio -- `,`->`X`, `.`->`,`,
    `X`->`.` -- porque troca sequencial desfaz a anterior. `str.translate` nao precisa do `X`, e o
    `X` era um caractere real no texto entre o segundo e o terceiro passo.
    """
    return texto.translate({ord(","): modo.milhar, ord("."): modo.decimal})


def _sem_zero_a_direita(texto: str, minimo: int) -> str:
    """Tira zero a direita do decimal, parando em `minimo` casas. Opera na forma com ponto."""
    if "." not in texto:
        return texto
    inteira, _, fracao = texto.partition(".")
    cortada = fracao.rstrip("0")
    if len(cortada) < minimo:
        cortada = fracao[:minimo]
    return f"{inteira}.{cortada}" if cortada else inteira


def numero(valor: float, casas: int = 2, *, milhar: bool | str = True, minimo: int | None = None,
           idioma: str = IDIOMA_PADRAO) -> str:
    """Numero com casas fixas e separador de milhar: `1.234,56` em pt-BR, `1,234.56` em en-US.

    `casas` e quantas casas decimais arredondar. `minimo` e quantas sobram DEPOIS de tirar zero a
    direita, e por padrao e `casas` -- isto e, nao tira nenhum.

    Os dois parametros existem porque o repositorio tinha TRES politicas de arredondamento medidas, e
    juntar as tres numa so mudaria numero no relatorio:

      - `numero(v, 2)`              -> `1.234,56` e `2,00`: a forma das sete auxiliares antigas.
      - `numero(v, 2, minimo=1)`    -> `1,5` e `2,0`: a forma de `str(round(v, 2))` de `nivel.py`,
                                       que sempre deixa uma casa, mesmo quando ela e zero.
      - `numero(v, 2, minimo=0)`    -> `1,5` e `2`: a forma de `report._compact`, que tira a casa
                                       inteira quando ela e zero.

    `milhar` TEM TRES ESTADOS, e eles separam duas intencoes que `False` colapsava -- veja o bloco de
    `NUNCA`, que conta o defeito medido e por que a forma e esta:

      - `True`  -> agrupa sempre, em todo idioma.
      - `False` -> AQUELE SITIO nao agrupa (`str(round(...))` nao agrupava), e a convencao do idioma
                   tem a ultima palavra: em `pt-BR` ela e falsa e o sitio manda, caractere por
                   caractere como em `27d43df`; em `en-US` ela e verdadeira e o numero agrupa mesmo
                   assim. E a porta da decisao do dono de 2026-12-15, e e dela que sai o `+14,774.7%`.
      - `NUNCA` -> nao agrupa em idioma NENHUM, e nenhuma convencao sobrepoe. E o ano.

    Quem decide e `agrupamento`, e ela e o unico lugar do modulo que le `Convencao.agrupa_sempre`. O
    inventario dos sitios, por sentido e por modulo, e derivado do fonte e pinado por igualdade em
    `tests/test_formato_unico.py`; a testemunha de documento do ano esta em
    `tests/test_ano_nao_agrupa.py`.
    """
    modo = convencao(idioma)
    agrupa = agrupamento(milhar, modo)
    bruto = f"{valor:,.{casas}f}" if agrupa else f"{valor:.{casas}f}"
    if minimo is not None and minimo < casas:
        bruto = _sem_zero_a_direita(bruto, minimo)
    return _separadores(bruto, modo)


def inteiro(valor: int, *, idioma: str = IDIOMA_PADRAO) -> str:
    """Inteiro com separador de milhar e nenhuma casa decimal: `97.905` em pt-BR."""
    return _separadores(f"{valor:,}", convencao(idioma))


def percentual(valor: float, casas: int = 1, *, milhar: bool | str = True, minimo: int | None = None,
               idioma: str = IDIOMA_PADRAO) -> str:
    """Percentual JA EM PONTOS PERCENTUAIS, com o sinal de porcento: `42,0%`.

    Recebe 42.0 e nao 0.42, de proposito. Metade dos sitios antigos guardava o valor ja multiplicado
    (`negocio._pct`, `perguntas._value`) e a outra metade multiplicava na hora (`insights._pct`).
    Uma funcao que multiplicasse por dentro erraria por cem em metade das chamadas, calada, e numero
    cem vezes maior num relatorio tem a mesma cara de numero certo.

    `milhar` esta aqui pelo mesmo motivo que em `numero`: as duas auxiliares de porcento SEMPRE
    agrupavam (`f"{x:,.1f}"`) e os sitios em linha NUNCA agrupavam (`f"{x:.1f}%"`). Uniformizar
    mudaria `1234,5%` para `1.234,5%` num dos dois lados.
    """
    return numero(valor, casas, milhar=milhar, minimo=minimo, idioma=idioma) + "%"


def data(momento: date | datetime, *, idioma: str = IDIOMA_PADRAO) -> str:
    """So a data: `31/12/2026` em pt-BR, `12/31/2026` em en-US."""
    return format(momento, convencao(idioma).data)


def data_hora(momento: datetime, *, idioma: str = IDIOMA_PADRAO) -> str:
    """Data e hora: `31/12/2026 23:45` em pt-BR, `12/31/2026 23:45` em en-US."""
    return format(momento, convencao(idioma).data_hora)


def carimbo_utc(momento: str | datetime, *, idioma: str = IDIOMA_PADRAO) -> str:
    """O carimbo tecnico de um instante UTC: `2026-12-31 23:45:07` em pt-BR.

    O SETIMO NOME DO MODULO, e ele entra como SITIO INVENTARIADO, nao como sitio convertido. Quatro
    linhas do produto escreviam `valor[:19].replace("T", " ")` em cima de um ISO-8601 -- uma no resumo
    (`report._summary_lines`) e tres no dossie (`audit_report`) --, e a particao do passo 5 nao as via:
    ela so enxerga CHAMADA ao modulo de formato, e ali nao havia chamada nenhuma. Agora a forma
    `[:19].replace("T", " ")` esta em `FORMAS` da varredura de `tests/test_formato_unico.py`, com
    canario e contagem exata, e as tres do dossie ficam declaradas ate o passo 8.

    A CONVENCAO DE `pt-BR` E A FORMA ANTIGA, byte a byte. Passar o carimbo por `data_hora` imprimiria
    `31/12/2026 23:45 UTC` -- outra ordem e sem segundo -- e mudaria o portugues entregue. O caso de
    equivalencia contra `[:19].replace("T", " ")` esta em `tests/test_equivalencia_por_sitio.py`.

    Aceita o texto ISO (como o cofre o grava) ou um `datetime`. Texto que nao e ISO sai como chegou,
    sem os 19 primeiros caracteres: cortar as a cegas era o que a forma antiga fazia, e um campo
    gravado fora do formato viraria um carimbo plausivel e errado.
    """
    padrao = convencao(idioma).carimbo
    if isinstance(momento, datetime):
        return format(momento, padrao)
    texto = str(momento)
    try:
        lido = datetime.fromisoformat(texto[:19])
    except ValueError:
        return texto
    return format(lido, padrao)


def dialeto_csv(idioma: str = IDIOMA_PADRAO) -> DialetoCsv:
    """As tres escolhas do CSV entregue ao cliente, no idioma pedido."""
    modo = convencao(idioma)
    return DialetoCsv(separador=modo.csv_separador, decimal=modo.csv_decimal, bom=modo.csv_bom)
