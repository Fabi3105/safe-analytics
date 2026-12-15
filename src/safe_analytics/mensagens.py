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

  - NAO FORMATA NUMERO NEM DATA. Todo valor numerico ou de data entra JA FORMATADO por `formato`,
    como string. O parser REJEITA `{x, number}` e `{x, date}`, e a rejeicao tem vetor proprio: duas
    fontes de convencao foi o defeito que o passo 5 existiu para matar, e um `number` aqui dentro a
    reabriria dentro do catalogo, onde nenhuma varredura de `tests/test_formato_unico.py` olha.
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

import json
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
    """Um catalogo lido do disco: as mensagens e o que ainda falta, por superficie."""

    idioma: str
    mensagens: dict[str, str]
    pendentes: dict[str, list[str]]


def _carregar() -> dict[str, Catalogo]:
    """Os catalogos de `catalogo/*.json`, por idioma. Arquivo local, nenhuma rede."""
    achados: dict[str, Catalogo] = {}
    for arquivo in sorted(PASTA_DOS_CATALOGOS.glob("*.json")):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        idioma = dados["idioma"]
        if idioma != arquivo.stem:
            raise ValueError(f"Catálogo {arquivo.name} declara o idioma {idioma!r}.")
        achados[idioma] = Catalogo(idioma, dict(dados["mensagens"]), dict(dados["pendentes"]))
    return achados


CATALOGOS = _carregar()

# DERIVADO dos arquivos, nunca escrito a mao: idioma cujo catalogo nao tem pendencia na superficie do
# resumo. Hoje isso da `("pt-BR",)`, e `en-US` entra sozinho quando o passo 7 o declarar completo.
IDIOMAS_DISPONIVEIS = tuple(
    sorted(idioma for idioma, catalogo in CATALOGOS.items()
           if not catalogo.pendentes.get(SUPERFICIE_DO_RESUMO, ["nao declarado"]))
)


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
            f"plural em pt-BR tem só 'one' e 'other' (a regra do projeto, não a do CLDR): {texto!r}"
        )
    return (_Plural(nome, ramos) if palavra == "plural" else _Selecao(nome, ramos)), pos


def analisar(texto: str) -> list:
    """A arvore de uma mensagem. Estoura `ErroDeGramatica` em qualquer forma fora das quatro."""
    nos, pos = _analisar(texto)
    if pos != len(texto):
        raise ErroDeGramatica(f"sobrou texto depois do corpo em {texto!r}")
    return nos


def _plural_pt_br(valor) -> str:
    """A regra do PROJETO, nao a do CLDR: `one` so quando o valor e exatamente 1.

    O CLDR trata `0` e `1` como `one` em pt-BR. O produto de hoje escreve "0 itens" e "1 item", e
    esta PR nao muda portugues: a regra aqui reproduz o `if n == 1` que o repositorio ja tinha.
    """
    return "one" if valor == 1 else "other"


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
            ramo = _plural_pt_br(bruto)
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


def render(spec, idioma: str = IDIOMA_PADRAO) -> str:
    """O texto de uma especificacao: mensagem, juncao de mensagens, ou folha ja em texto."""
    if isinstance(spec, str):
        return spec
    if isinstance(spec, dict) and "itens" in spec:
        partes = [render(item, idioma) for item in spec["itens"]]
        if not partes:
            return ""
        separador = t(spec["separador"], idioma)
        if spec.get("ultima") and len(partes) > 1:
            return separador.join(partes[:-1]) + t(spec["ultima"], idioma) + partes[-1]
        return separador.join(partes)
    if isinstance(spec, dict) and "chave" in spec:
        args = {nome: render(valor, idioma) if isinstance(valor, dict) else valor
                for nome, valor in (spec.get("args") or {}).items()}
        return t(spec["chave"], idioma, **args)
    raise ValueError(f"Especificação de mensagem desconhecida: {spec!r}")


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
    """Todo par (nome do argumento, valor) que NAO e outra mensagem. O universo de (P4)."""
    folhas: list[tuple[str, object]] = []
    if isinstance(spec, dict) and "itens" in spec:
        for item in spec["itens"]:
            folhas += folhas_da_especificacao(item)
    elif isinstance(spec, dict) and "chave" in spec:
        for nome, valor in (spec.get("args") or {}).items():
            if isinstance(valor, dict):
                folhas += folhas_da_especificacao(valor)
            else:
                folhas.append((nome, valor))
    return folhas
