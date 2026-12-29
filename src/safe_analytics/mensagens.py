"""Catalogo de mensagens e idioma por analise. O unico lugar onde texto do resumo nasce.

O PASSO 6 DO ROTEIRO DE I18N. O passo 5 juntou a formatacao de numero e de data num modulo so; este
junta o TEXTO. Antes desta PR, toda frase do resumo executivo era literal em portugues dentro de
`report.py` e de `negocio.py`, e o produto nao tinha como falar outra lingua sem reescrever os dois.

ESTA PR NAO TRADUZ NADA. `pt-BR.json` carrega o texto de hoje BYTE A BYTE, inclusive o que da vontade
de consertar (`regra(s) ativa(s)`, `coluna(s)`, `grupo tem`/`grupos tem`). O aceite e o golden dos
catorze entregaveis identico sem regravar, e o pino de era de `tests/test_golden_documentos.py` verde
sem tocar na tabela. `en-US` nao existe aqui: ele e o passo 7.

O IDIOMA MORA NA ANALISE (`doc["idioma"]`, `pt-BR` quando ausente) e CHEGA POR PARAMETRO a cada
gerador -- nunca por variavel global, `contextvars` ou atributo do servico. Os dois sao medidos:
`tests/test_idioma_por_analise.py` varre o fonte por leitura do campo fora de `idioma_da_analise` e
por `contextvars`, e rastreia os onze pontos de entrada com um pseudo-idioma para afirmar que o
parametro chega em TODOS.

O QUE ESTE MODULO NAO FAZ, dito aqui para ninguem contar com o que nao existe:

  - NAO FORMATA NUMERO NEM DATA DENTRO DA MENSAGEM. O parser REJEITA `{x, number}` e `{x, date}`, e
    a rejeicao tem vetor proprio: duas fontes de convencao foi o defeito que o passo 5 existiu para
    matar, e um `number` aqui dentro a reabriria dentro do catalogo, onde nenhuma varredura de
    `tests/test_formato_unico.py` olha. A MENSAGEM recebe texto, sempre.

    O QUE MUDOU NO PASSO 7, e a distincao e entre `t` e `render`. `t(chave, idioma, **args)` recebe
    args em TEXTO: e a API de quem renderiza na hora, e o sitio ja formatou pelo idioma. `render(spec,
    idioma)` recebe ESPECIFICACAO -- e e ela que o cofre guarda --, e ali uma folha `num_*` e o par
    (valor, casas), sem convencao nenhuma dentro; quem escreve o numero e `formato`, no idioma da
    renderizacao, uma camada ANTES da mensagem. Antes do passo 7 o numero gravado era string formatada
    em portugues, e por isso nenhum idioma de saida o alcancava. Veja `FORMAS_DE_NUMERO`.
  - NAO e idioma de INTERFACE. A tela segue em portugues neste passo, e isso e declaracao, nao
    esquecimento: nao ha preferencia nova nem tela nova. `doc["idioma"]` e o idioma do CONTEUDO da
    analise, e por isso um dossie de analise em ingles mostraria veredito em ingles numa tela em
    portugues. E o desenho de dois eixos do roteiro.
  - NAO decide chave de maquina, alias de SQL nem id de painel. Esses ficam em portugues como
    IDENTIFICADORES, e renomear qualquer um invalidaria analise gravada.
  - NAO deduplica mensagem por VALOR. A "Media" de severidade e a "Media" de medida recomendada sao
    textos iguais e coisas diferentes; cada uma tem chave propria, e a traducao divergindo e a prova
    de que a regra esta certa.

A GRAMATICA E A MESMA de `frontend/src/mensagens.js`, e os vetores de
`tests/fixtures/mensagens_vetores.json` rodam nos dois runtimes -- em Python e no `node` --, inclusive
os vetores que TEM de falhar o parse. Gramatica "igual" conferida a olho nao e gramatica igual.
"""

from __future__ import annotations

import hashlib
import json
import operator
import re
from pathlib import Path
from typing import NamedTuple

from . import formato

IDIOMA_PADRAO = formato.IDIOMA_PADRAO

# A superficie que este passo migrou. Um idioma so entra em `IDIOMAS_DISPONIVEIS` quando a lista de
# pendentes DELA esta vazia: catalogo incompleto que a API aceitasse entregaria resumo meio traduzido.
SUPERFICIE_DO_RESUMO = "resumo"

PASTA_DOS_CATALOGOS = Path(__file__).resolve().parent / "catalogo"

# O campo da analise. Escrito UMA vez, lido UMA vez (`idioma_da_analise`), e a varredura de
# `tests/test_idioma_por_analise.py` reprova leitura fora daqui.
CAMPO_DO_IDIOMA = "idioma"


class Catalogo(NamedTuple):
    """Um catalogo lido do disco: as mensagens, o que ainda falta e o carimbo da revisao humana."""

    idioma: str
    mensagens: dict[str, str]
    pendentes: dict[str, list[str]]
    # O CARIMBO DA REVISAO HUMANA, e ele e VAZIO para quem nao precisa de uma. O `pt-BR` nasceu com o
    # produto e nao e traducao: nao ha o que um revisor aprovar nele. O `en-US` e traducao, e o dono
    # leu frase a frase antes de ela virar entregavel -- veja `CHAVE_DA_REVISAO`.
    revisao: dict = {}


# ------------------------------------------------------------------------------------------------
# O CARIMBO DA REVISAO HUMANA, e por que ele e um DIGESTO e nao um "sim".
#
# A traducao do resumo executivo nao pode ser aceita por "parece certo": frase certa de gramatica e
# torta de estatistica passa em todo teste que este repositorio tem. Entao o dono le frase a frase, e
# o que fica registrado nao e a aprovacao -- e A FORMA EXATA que ele aprovou, por `sha256` do bloco de
# mensagens serializado canonicamente.
#
# E ISSO E O QUE RESPONDE A CONDICAO QUE ELE POS ("conforme o uso podemos voltar e alterar algo se
# necessario"): qualquer edicao posterior numa frase muda o digesto, o caso de aprovacao fica VERMELHO
# e a revisao REABRE sozinha. Ninguem precisa lembrar de reabrir; nao da para "corrigir uma virgula
# depois do OK" sem que apareca.
#
# A SERIALIZACAO E CANONICA e mora AQUI, e nao no teste nem no construtor: duas definicoes de
# "canonico" divergiriam em silencio e o digesto deixaria de significar o que promete. Chaves
# ordenadas, sem espaco, sem escapar nao-ASCII -- as tres escolhas importam, porque qualquer uma
# delas mudada muda o digesto de um catalogo que nao mudou de texto.
# ------------------------------------------------------------------------------------------------

CHAVE_DA_REVISAO = "revisao"
APROVADO = "aprovado"
EM_REVISAO = "em_revisao"


def digesto_das_mensagens(mensagens_do_catalogo: dict[str, str]) -> str:
    """O `sha256` do bloco de mensagens, serializado canonicamente. A FONTE UNICA da forma."""
    canonico = json.dumps(mensagens_do_catalogo, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _carregar() -> dict[str, Catalogo]:
    """Os catalogos de `catalogo/*.json`, por idioma. Arquivo local, nenhuma rede."""
    achados: dict[str, Catalogo] = {}
    for arquivo in sorted(PASTA_DOS_CATALOGOS.glob("*.json")):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        idioma = dados["idioma"]
        if idioma != arquivo.stem:
            raise ValueError(f"Catálogo {arquivo.name} declara o idioma {idioma!r}.")
        achados[idioma] = Catalogo(idioma, dict(dados["mensagens"]), dict(dados["pendentes"]),
                                   dict(dados.get(CHAVE_DA_REVISAO) or {}))
    return achados


CATALOGOS = _carregar()


def idiomas_sem_pendencia(catalogos: dict[str, Catalogo]) -> tuple[str, ...]:
    """Os idiomas oferecidos: os que nao tem pendencia NA SUPERFICIE DO RESUMO, e so nela.

    POR QUE ISTO E FUNCAO E NAO SO UMA EXPRESSAO DENTRO DA CONSTANTE. A regra e decisao do dono de
    17/12 (opcao (a)): o portao le `pendentes.resumo` e mais nada, para que uma superficie nova
    declarar pendencia NAO tire o idioma da oferta de carona -- o resumo, que o dono leu frase a frase
    e aprovou por digesto, nao some da API por causa de uma superficie que ninguem prometeu ainda.
    Regra desse peso precisa de um nome que um caso possa chamar com catalogo sintetico; escrita
    dentro da constante, ela so podia ser conferida por uma COPIA dela no teste -- e copia concorda
    consigo mesma. Veja `tests/test_portao_de_idioma.py`.

    A AUSENCIA NAO VALE POR VAZIO: catalogo que nao declara a superficie do resumo fica FORA da oferta.
    "Nao disse nada" e diferente de "declarou que nao falta nada", e ler a ausencia como lista vazia
    poria um catalogo novo na API entregando documento meio traduzido.
    """
    return tuple(sorted(idioma for idioma, catalogo in catalogos.items()
                        if not catalogo.pendentes.get(SUPERFICIE_DO_RESUMO, ["nao declarado"])))


# DERIVADO dos arquivos, nunca escrito a mao: idioma cujo catalogo nao tem pendencia na superficie do
# resumo. As outras superficies declaram a pendencia DELAS no mesmo campo e nao entram nesta conta.
IDIOMAS_DISPONIVEIS = idiomas_sem_pendencia(CATALOGOS)


def idioma_da_analise(doc) -> str:
    """O idioma de uma analise. O UNICO lugar do produto que le `doc["idioma"]`.

    Leitura unica e o que torna a regra mensuravel: com a leitura espalhada, "o idioma mora na
    analise" seria uma frase, e cada sitio poderia cair num padrao diferente sem nada ficar vermelho.
    Valor ausente, vazio ou que nao e texto cai no padrao -- analise gravada antes deste passo nao
    tem o campo, e ela e portuguesa.
    """
    if not isinstance(doc, dict):
        return IDIOMA_PADRAO
    valor = doc.get(CAMPO_DO_IDIOMA)
    return valor if isinstance(valor, str) and valor in CATALOGOS else IDIOMA_PADRAO


def idioma_aceito(valor) -> str:
    """O idioma pedido na criacao da analise. Desconhecido ESTOURA em vez de cair no padrao.

    Cair no padrao esconderia o erro, pelo mesmo motivo de `formato.convencao`: quem pediu `de-DE`
    receberia um resumo em portugues com aparencia plausivel.
    """
    if valor is None or valor == "":
        return IDIOMA_PADRAO
    if not isinstance(valor, str) or valor not in IDIOMAS_DISPONIVEIS:
        disponiveis = ", ".join(IDIOMAS_DISPONIVEIS)
        raise ValueError(f"Idioma indisponível: {valor!r}. Disponíveis: {disponiveis}.")
    return valor


# ------------------------------------------------------------------------------------------------
# A GRAMATICA. Quatro formas, e nada alem delas.
#
#   {nome}                                   -- o argumento, como string
#   {n, plural, one{...} other{...}}         -- `#` dentro do ramo = formato.inteiro(n, idioma)
#   {x, select, a{...} b{...} other{...}}    -- escolha por codigo
#   '{'                                      -- chave literal
#
# `{x, number}` e `{x, date}` sao REJEITADOS: formatacao mora em `formato`, e so la.
# ------------------------------------------------------------------------------------------------

ARGUMENTOS_DE_FORMATO = ("number", "date", "time", "ordinal", "duration", "currency")

_NOME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class ErroDeGramatica(ValueError):
    """Mensagem que nao obedece a gramatica. Estoura em teste; no produto nao chega a existir."""


class _Literal(NamedTuple):
    texto: str


class _Argumento(NamedTuple):
    nome: str


class _Plural(NamedTuple):
    nome: str
    ramos: dict[str, list]


class _Selecao(NamedTuple):
    nome: str
    ramos: dict[str, list]


class _Contagem(NamedTuple):
    """O `#` de dentro de um ramo de plural."""

    nome: str


def _analisar(texto: str, pos: int = 0, fim_em_chave: bool = False, plural: str = "") -> tuple[list, int]:
    """O corpo da mensagem como arvore. Devolve (nos, posicao depois do corpo)."""
    nos: list = []
    buffer: list[str] = []

    def despejar() -> None:
        if buffer:
            nos.append(_Literal("".join(buffer)))
            buffer.clear()

    while pos < len(texto):
        ch = texto[pos]
        if ch == "'":
            # Escape de uma chave so: `'{'` e `'}'`. Aspa simples sozinha e aspa simples.
            if pos + 2 < len(texto) and texto[pos + 1] in "{}" and texto[pos + 2] == "'":
                buffer.append(texto[pos + 1])
                pos += 3
                continue
            buffer.append(ch)
            pos += 1
            continue
        if ch == "#" and plural:
            despejar()
            nos.append(_Contagem(plural))
            pos += 1
            continue
        if ch == "}":
            if fim_em_chave:
                despejar()
                return nos, pos
            raise ErroDeGramatica(f"'}}' sem '{{' em {texto!r} (posição {pos})")
        if ch != "{":
            buffer.append(ch)
            pos += 1
            continue
        despejar()
        no, pos = _analisar_chave(texto, pos)
        nos.append(no)
    if fim_em_chave:
        raise ErroDeGramatica(f"'{{' sem '}}' em {texto!r}")
    despejar()
    return nos, pos


def _analisar_chave(texto: str, pos: int) -> tuple[object, int]:
    casado = _NOME.match(texto, pos + 1)
    if not casado:
        raise ErroDeGramatica(f"nome de argumento inválido em {texto!r} (posição {pos})")
    nome, pos = casado.group(0), casado.end()
    if pos < len(texto) and texto[pos] == "}":
        return _Argumento(nome), pos + 1
    if pos >= len(texto) or texto[pos] != ",":
        raise ErroDeGramatica(f"esperava ',' ou '}}' depois de {nome!r} em {texto!r}")
    pos += 1
    while pos < len(texto) and texto[pos] == " ":
        pos += 1
    tipo = _NOME.match(texto, pos)
    if not tipo:
        raise ErroDeGramatica(f"tipo de argumento ausente depois de {nome!r} em {texto!r}")
    palavra, pos = tipo.group(0), tipo.end()
    if palavra in ARGUMENTOS_DE_FORMATO:
        raise ErroDeGramatica(
            f"{palavra!r} não existe nesta gramática: número e data entram já formatados por "
            f"`formato`, como string. Mensagem: {texto!r}"
        )
    if palavra not in ("plural", "select"):
        raise ErroDeGramatica(f"tipo de argumento desconhecido: {palavra!r} em {texto!r}")
    ramos: dict[str, list] = {}
    while True:
        while pos < len(texto) and texto[pos] in " ,":
            pos += 1
        if pos < len(texto) and texto[pos] == "}":
            pos += 1
            break
        rotulo = _NOME.match(texto, pos)
        if not rotulo:
            raise ErroDeGramatica(f"ramo inválido em {texto!r} (posição {pos})")
        chave, pos = rotulo.group(0), rotulo.end()
        if pos >= len(texto) or texto[pos] != "{":
            raise ErroDeGramatica(f"ramo {chave!r} sem corpo em {texto!r}")
        corpo, pos = _analisar(texto, pos + 1, fim_em_chave=True,
                               plural=nome if palavra == "plural" else "")
        if texto[pos] != "}":
            raise ErroDeGramatica(f"ramo {chave!r} não fechou em {texto!r}")
        pos += 1
        if chave in ramos:
            raise ErroDeGramatica(f"ramo {chave!r} repetido em {texto!r}")
        ramos[chave] = corpo
    if "other" not in ramos:
        raise ErroDeGramatica(f"falta o ramo 'other' em {texto!r}")
    if palavra == "plural" and set(ramos) - {"one", "other"}:
        raise ErroDeGramatica(
            f"plural neste projeto tem só 'one' e 'other' (a regra do projeto, não a do CLDR): "
            f"{texto!r}. Idioma que precise de 'few', 'many' ou 'zero' reprova AQUI, na leitura do "
            "catálogo, e não na escolha do ramo -- veja `REGRAS_DE_PLURAL`."
        )
    return (_Plural(nome, ramos) if palavra == "plural" else _Selecao(nome, ramos)), pos


def analisar(texto: str) -> list:
    """A arvore de uma mensagem. Estoura `ErroDeGramatica` em qualquer forma fora das quatro."""
    nos, pos = _analisar(texto)
    if pos != len(texto):
        raise ErroDeGramatica(f"sobrou texto depois do corpo em {texto!r}")
    return nos


class RegraDePlural(NamedTuple):
    """Quais valores caem no ramo `one`. COMPORTAMENTO, nunca texto -- como `rotulos.Gramatica`."""

    # O conjunto e DADO e nao codigo de proposito: a diferenca entre as regras que cabem nos dois
    # ramos que o parser aceita e exatamente QUAIS valores sao `one`. `fr-FR`, por exemplo, poe `0`
    # e `1` no `one`; `pt-BR` e `en-US` poem so `1`.
    valores_de_one: frozenset


# A REGRA DE PLURAL, POR IDIOMA. Tabela de modulo, como `formato.CONVENCOES` e `rotulos.GRAMATICAS`.
#
# POR QUE ELA EXISTE, ja que as duas entradas sao IGUAIS. A regra do projeto (`one` so quando o valor
# e exatamente 1) COINCIDE com a do ingles, entao nenhuma frase muda e nenhum golden se regrava --
# medido, e e por isso que `en-US` entra aqui com o mesmo conjunto. O que esta tabela conserta nao e
# comportamento, e SILENCIO: ate ela, o ramo de plural era escolhido por uma funcao chamada
# `_plural_pt_br` que `_render` chamava INCONDICIONALMENTE, ignorando o `idioma` que ela ja recebia
# e usava dois ramos acima para `formato.inteiro(..., idioma=idioma)`. Nada dizia que o ramo de
# plural nao depende do idioma, e o proximo idioma cuja regra fosse diferente receberia ramificacao
# portuguesa CALADO -- a classe de defeito que esta serie acabou de pagar caro em `rotulos.py`.
#
# O QUE FICA LOUD E O QUE FICARIA CALADO, medido nos dois runtimes:
#
#   - idioma que precisa de MAIS ramos (`ru`, `pl`, `ar`, com `few`/`many`/`zero`) nao chega aqui: o
#     parser RECUSA o ramo na leitura do catalogo, nos dois runtimes, e a recusa tem canario proprio
#     nos vetores ("plural com ramo few"). Esse caso ja era alto antes desta tabela.
#   - idioma com os MESMOS dois ramos e FRONTEIRA diferente (`fr-FR`, que escreve `one` para `0` e
#     para `1`) e o unico que ficaria em silencio, porque o parser aceita o catalogo inteiro e so a
#     escolha do ramo erra. E ele que esta tabela pega, e o pino de `IDIOMAS_COM_REGRA_DE_PLURAL`
#     contra `IDIOMAS_DISPONIVEIS` e quem o pega.
REGRAS_DE_PLURAL = {
    "pt-BR": RegraDePlural(valores_de_one=frozenset({1})),
    "en-US": RegraDePlural(valores_de_one=frozenset({1})),
}

# OS IDIOMAS COM REGRA DE PLURAL, PINADOS POR IGUALDADE no inventario. Mesma forma de
# `rotulos.IDIOMAS_COM_GRAMATICA`, e pelo mesmo motivo: a queda de `regra_de_plural()` e SILENCIOSA
# de proposito (o pseudo-idioma `xx` dos testes vive dela), entao o conjunto e pinado para que idioma
# de VERDADE sem regra fique vermelho enquanto o pseudo-idioma continua caindo por desenho.
IDIOMAS_COM_REGRA_DE_PLURAL = frozenset(REGRAS_DE_PLURAL)


def regra_de_plural(idioma: str = IDIOMA_PADRAO) -> RegraDePlural:
    """A regra de plural de um idioma. Idioma sem regra cai no portugues -- e isso e declarado.

    A queda existe para o PSEUDO-IDIOMA dos testes, que mede TEXTO e nao gramatica: sem ela, `xx`
    tomaria um caminho de escolha de ramo que nenhum idioma do produto toma. Para idioma de VERDADE
    a queda e proibida, e quem a proibe e o pino de `IDIOMAS_COM_REGRA_DE_PLURAL` contra
    `IDIOMAS_DISPONIVEIS`.
    """
    return REGRAS_DE_PLURAL.get(idioma, REGRAS_DE_PLURAL[IDIOMA_PADRAO])


def _ramo_de_plural(valor, idioma: str) -> str:
    """O ramo de plural de um valor NESTE idioma. Antes desta funcao, o idioma nao era consultado."""
    return "one" if valor in regra_de_plural(idioma).valores_de_one else "other"


def _render(nos: list, args: dict, idioma: str, chave: str) -> str:
    partes: list[str] = []
    for no in nos:
        if isinstance(no, _Literal):
            partes.append(no.texto)
        elif isinstance(no, _Argumento):
            partes.append(_valor(no.nome, args, chave))
        elif isinstance(no, _Contagem):
            partes.append(formato.inteiro(int(args[no.nome]), idioma=idioma))
        elif isinstance(no, _Plural):
            bruto = args.get(no.nome)
            if not isinstance(bruto, (int, float)) or isinstance(bruto, bool):
                raise ValueError(f"{chave}: o argumento {no.nome!r} de plural tem de ser número")
            ramo = _ramo_de_plural(bruto, idioma)
            partes.append(_render(no.ramos.get(ramo) or no.ramos["other"], args, idioma, chave))
        elif isinstance(no, _Selecao):
            codigo = str(_valor(no.nome, args, chave))
            partes.append(_render(no.ramos.get(codigo) or no.ramos["other"], args, idioma, chave))
    return "".join(partes)


def _valor(nome: str, args: dict, chave: str) -> str:
    if nome not in args:
        raise ValueError(f"{chave}: falta o argumento {nome!r}")
    valor = args[nome]
    if isinstance(valor, bool) or isinstance(valor, (int, float)):
        # Numero cru num argumento de texto seria convencao de locale escrita FORA de `formato`,
        # dentro do catalogo, onde nenhuma varredura olha. Entao ele estoura em vez de virar `str()`.
        raise ValueError(
            f"{chave}: o argumento {nome!r} chegou como número. Todo número entra já formatado "
            "por `formato`, como string."
        )
    if isinstance(valor, dict):
        # Especificacao que chegou ate aqui SEM ser resolvida: `t()` recebe TEXTO, e quem resolve
        # especificacao e `render`. Sem este estouro, um `{'numero': 1234.5, 'casas': 1}` viraria
        # `str(dict)` e o documento do cliente imprimiria a chave e o valor entre chaves.
        raise ValueError(
            f"{chave}: o argumento {nome!r} chegou como especificação e não como texto. "
            "Especificação se resolve por `render`, nunca por `t`."
        )
    return str(valor)


def t(chave: str, idioma: str = IDIOMA_PADRAO, **args) -> str:
    """O texto de uma chave no idioma pedido. Chave ausente CAI no padrao -- e isso e visivel.

    A queda nao vai para log nenhum: ela aparece no artefato, porque `tests/test_catalogo_do_resumo.py`
    gera o resumo com um pseudo-idioma que envolve cada segmento e um no que NAO vem envolvido
    reprova nomeando o entregavel. Log de queda seria a forma de a queda nunca ser vista.
    """
    catalogo = CATALOGOS.get(idioma) or CATALOGOS[IDIOMA_PADRAO]
    texto = catalogo.mensagens.get(chave)
    if texto is None:
        texto = CATALOGOS[IDIOMA_PADRAO].mensagens.get(chave)
    if texto is None:
        raise KeyError(f"Chave de mensagem inexistente: {chave!r}")
    return _render(analisar(texto), args, idioma, chave)


def renderizar(texto: str, idioma: str = IDIOMA_PADRAO, **args) -> str:
    """Uma mensagem AVULSA, sem passar pelo catalogo. So para prova, e e por isso que ela existe.

    Os vetores de gramatica de `tests/fixtures/mensagens_vetores.json` rodam nos dois runtimes sobre
    texto de mensagem, e nao sobre chave: a gramatica e o que tem de ser igual nos dois lados, e
    pendurar cada vetor numa chave do catalogo misturaria a prova da gramatica com a do catalogo.

    O produto NAO chama isto: toda mensagem que chega ao cliente vem por chave, e
    `tests/test_catalogo_do_resumo.py` reprova chamada a `renderizar` em `src/safe_analytics`.
    """
    return _render(analisar(texto), args, idioma, texto)


def chaves(idioma: str = IDIOMA_PADRAO) -> frozenset[str]:
    """As chaves de um catalogo, para a prova de igualdade nos dois sentidos."""
    return frozenset(CATALOGOS[idioma].mensagens)


# ------------------------------------------------------------------------------------------------
# COMPOSICAO: a frase que se monta de outras frases, SEM nenhuma prosa no sitio de chamada.
#
# POR QUE ISTO EXISTE, e nao um argumento de texto livre. Varias frases do resumo juntam pedacos --
# "As maiores taxas de atraso estao em Norte (46,7%), Leste (20,0%)", "Em seguida vem a e b" --, e a
# saida facil seria o sitio montar esse pedaco com `", ".join(...)` e passar a string pronta. Isso
# reabriria no catalogo exatamente o buraco que o passo 6 existe para fechar: prosa em portugues
# escrita FORA do catalogo, invisivel a toda prova de completude, porque do lado de dentro ela chega
# como "um argumento" e do lado de fora como "um argumento que o catalogo preenche".
#
# Entao o valor de um argumento pode ser OUTRA especificacao de mensagem, ou uma LISTA delas, e a
# juncao tambem e chave de catalogo. Assim toda folha e numero formatado, codigo, data ISO ou dado do
# cliente -- que e exatamente a particao que `tests/test_catalogo_do_resumo.py` cobra, por regra, em
# cada `args` gravado no cofre.
# ------------------------------------------------------------------------------------------------

CHAVE_DO_SEPARADOR = "lista.separador"


def especificacao(chave: str, **args) -> dict:
    """Uma mensagem por chave, com os argumentos que ela interpola. E isto que o cofre guarda."""
    return {"chave": chave, "args": args}


def juncao(itens: list, separador: str = CHAVE_DO_SEPARADOR, ultima: str = "") -> dict:
    """Uma lista de mensagens juntada por chave de catalogo, nunca por literal no sitio."""
    item = {"itens": itens, "separador": separador}
    if ultima:
        item["ultima"] = ultima
    return item


# ------------------------------------------------------------------------------------------------
# O IRMAO `mensagens` DE UM CAMPO GRAVADO, e por que as duas funcoes abaixo moram AQUI.
#
# A receita e a mesma desde o passo 6 (`negocio._finding`), a PR A2 (`nivel`) e a PR D (painel): o
# cofre guarda o TEXTO em portugues -- ele e a porta de tras de quem le um registro gravado antes da
# chave existir -- e guarda ao lado o par `{chave, args}` que o produz, sob a chave `mensagens`.
# Quem le renderiza do irmao, no idioma da analise, e cai no texto gravado quando nao ha irmao.
#
# ELAS SAO DUAS E MORAM NO CATALOGO, e nao copiadas em cada modulo que grava: `evidence` importa
# `audit_checks`, entao um utilitario em qualquer um dos dois obrigaria o outro a ter o seu -- e duas
# copias da mesma receita divergem. A terceira copia seria a que grava o campo sem renderizar o
# portugues, e ai o dossie gravado passaria a ter irmao sem texto: dossie novo legivel, dossie lido
# por versao antiga do programa, mudo.
# ------------------------------------------------------------------------------------------------

# O nome do campo irmao, UM so em todo o produto. `negocio`, `nivel` e os paineis ja usam este nome.
CAMPO_DO_IRMAO = "mensagens"


def em_portugues(spec):
    """O texto de uma especificacao (ou de uma LISTA delas) no idioma padrao. O que o cofre grava.

    A lista entra porque campo gravado de lista existe -- `ressalvas` de um achado, `motivos` de um
    parecer -- e ela se renderiza item a item, nunca juntada: a juncao desses dois e feita por quem
    imprime (um marcador por linha), e junta-los aqui mudaria o documento entregue.
    """
    if isinstance(spec, list):
        return [em_portugues(item) for item in spec]
    return render(spec, IDIOMA_PADRAO)


def com_irmao(irmao: dict) -> dict:
    """Os campos de um registro gravado: cada um em portugues, mais o irmao `mensagens` ao lado.

    A ORDEM DAS CHAVES E A DO IRMAO, e ela importa em um sentido so: `hash_do_dossie` serializa com
    `sort_keys=True`, entao o selo nao depende dela -- mas o JSON gravado fica legivel na ordem em
    que o sitio escreveu os campos, e e isso que um auditor abre.
    """
    saida = {campo: em_portugues(spec) for campo, spec in irmao.items()}
    saida[CAMPO_DO_IRMAO] = irmao
    return saida


# ------------------------------------------------------------------------------------------------
# NUMERO NUM `args` GRAVADO: ESPECIFICACAO, e nunca texto ja formatado.
#
# POR QUE ISTO EXISTE, e o defeito e medido e nao imaginado. Ate `81b789b`, `negocio._num`/`_pct`
# chamavam `formato.numero(value, digits)` SEM idioma e gravavam a STRING PRONTA (`"2.214,4"`,
# `"75,7%"`) dentro de `mensagens[campo].args.num_*`, no cofre. `render` so interpolava. Entao o
# numero de uma conclusao era portugues GRAVADO, e nenhum idioma de saida o alcancava: uma analise
# criada em `en-US` imprimiria "2.214,4" no meio de frase inglesa, e REGERAR nao consertaria, porque
# `_update_business` gravava do mesmo jeito. Medido pelo pseudo-idioma com convencao propria, o
# defeito chegava as CINCO bases do golden, nos dois formatos.
#
# ENTAO O QUE SE GRAVA E O VALOR MAIS A FORMA DE ARREDONDAR, sem convencao nenhuma dentro, e quem
# escolhe a convencao passa a ser a RENDERIZACAO -- `formato`, no idioma da analise, na hora de ler.
# O catalogo continua NAO formatando numero: o parser continua rejeitando `{x, number}` e `{x, date}`,
# a mensagem continua recebendo texto, e quem escreve o numero e `formato` -- aqui, uma camada antes
# da mensagem, e nao dentro dela.
#
# DUAS FORMAS, E SO DUAS, e a lista e medida: `numero` e `percentual`. `inteiro` NAO entra porque
# nenhum sitio precisa dele -- os dois sitios que gravavam `str(n)` (a contagem de categorias e os
# registros do limite de meses incompletos) precisam de numero SEM agrupamento, que e
# `numero(n, 0, milhar=False)`, e `formato.inteiro` sempre agrupa. Forma sem consumidor e peso morto,
# e peso morto e porta de tras: bastaria declarar uma forma a mais para um numero entrar por ela sem
# nenhum sitio pedindo.
FORMAS_DE_NUMERO = ("numero", "percentual")


def _numero_puro(valor):
    """O valor como numero do PYTHON, e nao do motor de calculo. `bool` e texto estouram.

    POR QUE A CONVERSAO EXISTE, pelo mecanismo MEDIDO -- a primeira versao deste docstring narrava
    outro, e a auditoria da PR #18 o corrigiu. Ela dizia que `numpy.int64` "estouraria na gravacao,
    calado ate a primeira analise com aquele ramo". NAO estouraria: `vault.write_json` serializa com
    `json.dumps(..., default=str)`, entao um `numpy.int64` seria gravado CALADO COMO STRING
    (`{"numero": "1400"}`), e o estouro so viria na LEITURA, em `_render_numero`, que recusa valor que
    nao e numero. O passo errado do caminho estava escrito; a conversao continua necessaria e correta,
    e agora pelo motivo certo: ela e o que impede uma analise de ser gravada num estado que so quebra
    quando alguem for abrir o documento.

    `numpy.float64` nao tem esse problema -- e subclasse de `float` e o `json` o escreve como numero --,
    e e o tipo que de fato chega de `scipy`/`statistics`.

    `bool` estoura porque `True` e `1` para toda aritmetica do Python, e um indicador que virasse
    `True` por acidente imprimiria `1` com cara de numero certo. Texto estoura porque `float("12")`
    funciona: aceitar string transformaria "numero entra como numero" numa frase.

    LACUNA DECLARADA, com a condicao de saida: a guarda de booleano conhece o `bool` DO PYTHON e mais
    nada. `numpy.bool_` nao e subclasse dele e atravessa, virando `1.0`. Isso e propriedade da
    CONFIGURACAO desta guarda (`isinstance(valor, (bool, str, bytes))`), e nao do objeto: nenhum
    caminho do produto entrega booleano aqui hoje.

    O TAMANHO DESSE "NENHUM" NAO MORA AQUI, e isso e conserto da rodada 2 da auditoria da PR #18.
    Este docstring citava dois numeros como medidos -- os sitios construtores e as chamadas na geracao
    do golden --, e nenhum dos dois tinha instrumento que o re-medisse; um deles ainda divergia da
    tabela do teste por descrever outro conjunto. Numero escrito a mao apresentado como medido, em
    fonte de repositorio publico, envelhece calado: e a classe que ja custou caro aqui (a contagem do
    README, as capturas do tutorial, as chaves do catalogo).

    Quem guarda o tamanho e quem o re-mede:
    `tests/test_catalogo_do_resumo.py::test_a_guarda_de_booleano_so_conhece_o_bool_do_python`, com os
    dois conjuntos pinados lado a lado e cada um com a sua unidade -- as chamadas a auxiliar de numero
    e, dentro delas, as que de fato CONSTROEM especificacao. E a condicao de saida ACENDE la: no dia em
    que um sitio construtor passar expressao booleana, o caso reprova nomeando o sitio e a decisao.
    """
    if isinstance(valor, (bool, str, bytes)):
        raise ValueError(f"Especificação de número com valor que não é número: {valor!r}")
    try:
        return operator.index(valor)
    except TypeError:
        return float(valor)


def _milhar_gravado(milhar) -> dict:
    """O `milhar` como ele entra no JSON do cofre: ausente quando e o padrao, escrito quando nao e.

    A COMPARACAO E `is True` E NAO A VERDADE DO VALOR, e isso e o defeito que o terceiro estado abriria
    se fosse escrito de boa-fe. A forma anterior era `{} if milhar else {"milhar": False}`: ela
    pergunta se o valor e VERDADEIRO, e `NUNCA` e um texto nao vazio, logo verdadeiro -- entao a
    especificacao do ano sairia do cofre SEM `milhar` nenhum, cairia no padrao `True` na leitura e o
    ano agruparia nos DOIS idiomas. Seria o mesmo defeito do passo 7, pior, e com o conserto aplicado.

    Por isso ela e funcao com nome, chamada pelas duas formas, e tem caso proprio que a mede por
    VALOR (`tests/test_catalogo_do_resumo.py::test_o_terceiro_estado_e_mesmo_gravado_e_nao_cai_no_padrao`)
    em vez de ficar repetida em duas linhas de dicionario que ninguem le duas vezes.
    """
    formato.confere_milhar(milhar)  # recusa valor fora dos tres estados, na GRAVACAO e nao so na leitura
    return {} if milhar is True else {"milhar": milhar}


def numero(valor: float, casas: int = 2, *, milhar: bool | str = True, minimo: int | None = None) -> dict:
    """A ESPECIFICACAO de um numero: o valor e como arredonda-lo, sem convencao de idioma nenhuma.

    Os parametros sao os de `formato.numero`, nome por nome, de proposito: especificacao com
    vocabulario proprio precisaria de uma tabela de traducao, e tabela de traducao e onde uma
    divergencia se esconde. `milhar` e `minimo` so entram no dicionario quando NAO sao o padrao --
    o que e gravado fica o menor possivel, porque ele entra no JSON do cofre.

    `milhar` TEM TRES ESTADOS, e o terceiro (`formato.NUNCA`) e o do ano: veja o bloco de `NUNCA` em
    `formato.py`. A recusa de valor fora dos tres acontece AQUI, na gravacao, e nao so na leitura:
    especificacao invalida gravada no cofre so estouraria quando alguem abrisse a analise.
    """
    return {"numero": _numero_puro(valor), "casas": casas,
            **_milhar_gravado(milhar),
            **({} if minimo is None else {"minimo": minimo})}


def percentual(valor: float, casas: int = 1, *, milhar: bool | str = True, minimo: int | None = None) -> dict:
    """A especificacao de um percentual JA EM PONTOS PERCENTUAIS. Veja `numero` e `formato.percentual`."""
    return {"percentual": _numero_puro(valor), "casas": casas,
            **_milhar_gravado(milhar),
            **({} if minimo is None else {"minimo": minimo})}


def e_numero(spec) -> bool:
    """Esta folha e especificacao de numero? Exatamente UMA forma, e nem mensagem nem juncao."""
    if not isinstance(spec, dict) or "chave" in spec or "itens" in spec:
        return False
    return sum(1 for forma in FORMAS_DE_NUMERO if forma in spec) == 1


def _render_numero(spec: dict, idioma: str) -> str:
    """A especificacao de numero virando texto, pelo modulo de formato, no idioma da renderizacao.

    AS DUAS CHAMADAS SAO ESCRITAS, e nao escolhidas numa variavel, e isso e medida e nao estilo: o
    inventario de `tests/formato_sitios.py` acha sitio de formatacao procurando `formato.<funcao>(...)`
    por `ast`, e `escrever = formato.numero if ... else formato.percentual` seguido de `escrever(...)`
    some do inventario inteiro -- a formatacao passaria a acontecer num sitio que nenhuma varredura
    enxerga, que e exatamente a classe de defeito que o passo 5 existiu para fechar.
    """
    # O `milhar` GRAVADO PASSA DIRETO, e e por isso que o terceiro estado atravessa o cofre sem nenhuma
    # traducao: `formato.numero` recebe os tres estados e `agrupamento` recusa qualquer outro. Uma
    # tabela de conversao aqui seria a segunda fonte da mesma escolha -- e analise gravada ate
    # `d7c797c` carrega `False` no ano, que e lido com o sentido que `False` tem, e nao com o do ano.
    # Quem a conserta e a regeneracao por `BUSINESS_VERSION`, com caso proprio em
    # `tests/test_ano_nao_agrupa.py`.
    forma = next(forma for forma in FORMAS_DE_NUMERO if forma in spec)
    valor = spec[forma]
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"Especificação de número com valor que não é número: {spec!r}")
    if "casas" not in spec:
        # O padrao mora na assinatura de `formato`, e repeti-lo aqui seriam DUAS fontes para a mesma
        # escolha -- o defeito que o passo 5 existiu para matar. Quem constroi a especificacao sempre
        # escreve `casas`; especificacao sem ele e defeito, e defeito estoura.
        raise ValueError(f"Especificação de número sem `casas`: {spec!r}")
    casas, milhar, minimo = spec["casas"], spec.get("milhar", True), spec.get("minimo")
    if forma == "numero":
        return formato.numero(valor, casas, milhar=milhar, minimo=minimo, idioma=idioma)
    return formato.percentual(valor, casas, milhar=milhar, minimo=minimo, idioma=idioma)


# O PREFIXO DO ARGUMENTO QUE CARREGA NOME DE COLUNA, e ele e a entrada da PR D do passo 7 na regra
# (P4). O VALOR de um `col_*` e o NOME CRU da coluna (`valor_venda`), nunca o rotulo humanizado: o
# rotulo depende do idioma e de `rotulos_personalizados`, e gravar o rotulo no cofre congelaria o
# portugues de quem gravou dentro do `args` -- o mesmo defeito que o numero formatado tinha ate
# `0def2ee`.
#
# QUEM RESOLVE E `render`, com o dicionario de rotulos JA NO IDIOMA (`service._labels`). Quando
# nenhum dicionario chega, o nome cru e o proprio texto: e assim que `nivel.level_reading` grava o
# titulo do painel inline, que `relabel` resolve depois na leitura.
PREFIXO_DE_COLUNA = "col_"

# A FORMA DE UM NOME DE COLUNA DESTE PRODUTO: minuscula, digito e `_`, e nada mais. `cleaning.snake_case`
# normaliza toda coluna para esta forma antes de a analise existir, entao texto do cliente -- que traz
# espaco, acento ou maiuscula -- nao casa com ela.
#
# POR QUE ELA MORA AQUI, e nao so no teste de (P4): `service._irmao_de_painel` precisa dela para recusar
# `col_*` que chega pela API com texto de cliente dentro, e a regra de (P4)
# (`tests/test_frases_do_resumo._args_fora_da_regra`) precisa da mesma. Duas copias da mesma forma e onde
# uma divergencia se esconde, e o teste la importa esta.
NOME_DE_COLUNA = re.compile(r"[a-z0-9_]+")


def e_nome_de_coluna(valor) -> bool:
    """O valor tem a FORMA de um nome de coluna deste produto? Veja `NOME_DE_COLUNA`."""
    return isinstance(valor, str) and bool(NOME_DE_COLUNA.fullmatch(valor))


def rotulo_de_coluna(coluna, rotulos: dict | None, idioma: str = IDIOMA_PADRAO) -> str:
    """O rotulo de UMA coluna, no idioma, ja com a caixa do meio da frase.

    A REGRA DE CAIXA VEM DE `rotulos.inicial_minuscula`, e nao de uma copia aqui: ela e GRAMATICA
    (varia por idioma, e o ingles nao minusculiza) e mora na tabela por idioma daquele modulo. O
    import e LOCAL porque `rotulos` importa este modulo no topo; o padrao e o mesmo de
    `nivel.level_reading` importando `negocio._forca`.
    """
    from .rotulos import inicial_minuscula

    nome = str(coluna)
    return inicial_minuscula((rotulos or {}).get(nome, nome), idioma)


def render(spec, idioma: str = IDIOMA_PADRAO, *, rotulos: dict | None = None) -> str:
    """O texto de uma especificacao: mensagem, juncao, numero, ou folha ja em texto.

    FOLHA JA EM TEXTO E A PORTA DE TRAS, e ela e obrigatoria: analise gravada antes desta PR tem o
    numero como string formatada em portugues dentro de `args`, e recusa-la deixaria a conclusao
    daquela analise sem o numero. Com string, vale o que esta gravado; com especificacao, `formato`
    escreve no idioma da renderizacao. `tests/test_regeneracao_do_resumo.py` prova que a analise
    antiga REGERADA da o mesmo resumo byte a byte, e o golden prova o portugues de hoje.

    `rotulos` e o dicionario de rotulos de coluna JA NO IDIOMA, usado so para resolver os argumentos
    `col_*`. Ele e opcional porque nem todo sitio tem rotulo na mao -- veja `PREFIXO_DE_COLUNA`.
    """
    if isinstance(spec, str):
        return spec
    if e_numero(spec):
        return _render_numero(spec, idioma)
    if isinstance(spec, dict) and "itens" in spec:
        partes = [render(item, idioma, rotulos=rotulos) for item in spec["itens"]]
        if not partes:
            return ""
        separador = t(spec["separador"], idioma)
        if spec.get("ultima") and len(partes) > 1:
            return separador.join(partes[:-1]) + t(spec["ultima"], idioma) + partes[-1]
        return separador.join(partes)
    if isinstance(spec, dict) and "chave" in spec:
        args = {nome: _argumento_renderizado(nome, valor, idioma, rotulos)
                for nome, valor in (spec.get("args") or {}).items()}
        return t(spec["chave"], idioma, **args)
    raise ValueError(f"Especificação de mensagem desconhecida: {spec!r}")


def _argumento_renderizado(nome: str, valor, idioma: str, rotulos: dict | None):
    """Um argumento pronto para `t`: `col_*` vira rotulo de coluna, especificacao vira texto."""
    if nome.startswith(PREFIXO_DE_COLUNA):
        return rotulo_de_coluna(valor, rotulos, idioma)
    return render(valor, idioma, rotulos=rotulos) if isinstance(valor, dict) else valor


def chaves_da_especificacao(spec) -> set[str]:
    """Toda chave que uma especificacao referencia, para a prova de existencia nos dois sentidos."""
    achadas: set[str] = set()
    if isinstance(spec, dict) and "itens" in spec:
        achadas.add(spec["separador"])
        if spec.get("ultima"):
            achadas.add(spec["ultima"])
        for item in spec["itens"]:
            achadas |= chaves_da_especificacao(item)
    elif isinstance(spec, dict) and "chave" in spec:
        achadas.add(spec["chave"])
        for valor in (spec.get("args") or {}).values():
            achadas |= chaves_da_especificacao(valor)
    return achadas


def folhas_da_especificacao(spec) -> list[tuple[str, object]]:
    """Todo par (nome do argumento, valor) que NAO e outra mensagem. O universo de (P4).

    ESPECIFICACAO DE NUMERO E FOLHA, e nao no intermediario: ela nao referencia chave nenhuma e nao
    tem argumento dentro -- descer nela devolveria `("numero", 1234.5)` e `("casas", 1)` como se
    fossem argumentos de mensagem, e (P4) passaria a cobrar prefixo de nome onde nao ha nome de
    argumento nenhum. O que (P4) precisa ver dela e o valor INTEIRO, para dizer se ele e
    especificacao ou string.
    """
    folhas: list[tuple[str, object]] = []
    if isinstance(spec, dict) and "itens" in spec:
        for item in spec["itens"]:
            folhas += folhas_da_especificacao(item)
    elif isinstance(spec, dict) and "chave" in spec:
        for nome, valor in (spec.get("args") or {}).items():
            if isinstance(valor, dict) and not e_numero(valor):
                folhas += folhas_da_especificacao(valor)
            else:
                folhas.append((nome, valor))
    return folhas
