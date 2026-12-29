"""O recorte de uma estrutura que carrega a afirmacao "nenhum valor da base sobrou aqui".

POR QUE ESTE MODULO EXISTE. `tests/test_correcoes.py` afirmava
`assert "1001" not in str(log)` sobre o registro de correcoes inteiro. A afirmacao que o caso
QUER fazer e "o valor `1001` da coluna `pedido` nao sobrou no registro depois da correcao". O que
ela fazia era outra coisa: `str(log)` carrega tambem o `id` de cada regra, que `correcoes.clean`
sorteia com `uuid.uuid4().hex[:10]` -- dez caracteres do alfabeto hexadecimal minusculo. `1001` e
hexadecimal, entao de tempos em tempos o sorteio entrega um id que CONTEM a agulha e o caso reprova
sem que nada do produto tenha mudado. Medido no gerador de verdade: 117422593/1099511627776 por id
(~1 em 9364) e, com as quatro regras do caso, ~1 em 2341 execucoes.

AS DUAS CORRECOES QUE ESTE MODULO FAZ, e que fatia de texto a mao nao faria:

1. O RECORTE E DERIVADO DA ESTRUTURA. `recorte` percorre o dicionario folha a folha -- chaves
   inclusive -- e tira de cada folha as ocorrencias dos identificadores sorteados que o chamador
   obteve DO PRODUTO. Nao ha indice, nem fatia de texto, nem expressao regular adivinhando o que
   parece id: o que sai do recorte e o que a estrutura tem, menos exatamente os identificadores que
   o proprio produto sorteou.

2. A TROCA E CONTADA. `recorte` devolve quantas ocorrencias tirou, e quem chama compara esse numero
   com o esperado. Sem isso o recorte poderia nao casar com nada -- conjunto de identificadores
   errado, campo que mudou de nome -- e a conferencia passaria sobre o texto inteiro de novo, verde
   e cega, que e exatamente o estado de onde ela veio. A contagem tambem serve ao contrario: em
   superficie onde hoje nao ha identificador nenhum, `acertos == 0` e a MEDIDA disso, e o dia em que
   um id chegar ali o numero muda e o caso para para alguem olhar.

POR QUE TIRAR O IDENTIFICADOR NAO ESCONDE VAZAMENTO DE VERDADE. So sai do recorte o texto EXATO do
identificador. Um valor da base que vaze aparece como folha propria (`1001`) ou dentro de uma frase
(`... de Loja Ctr para ...`), e tirar `ab1001cdef` de um texto nao tira um `1001` que esteja em
outro lugar dele: as duas formas continuam no recorte e continuam sendo acusadas. A cena dirigida
que mede isso esta em `tests/test_correcoes.py`, e ela planta o vazamento em cinco posicoes
diferentes da estrutura, inclusive com o mesmo texto da agulha que o id tambem carregava.

E o recorte junta as folhas com um SEPARADOR que nao aparece em nenhum valor, entao agulha nenhuma
pode casar a cavalo de duas folhas -- `str(dicionario)` permitia isso, e uma conferencia que acusa
pelo encontro de dois campos vizinhos tambem nao e a afirmacao que o caso quer fazer.
"""

from __future__ import annotations

from typing import Iterable, Iterator

# A marca que ocupa o lugar da folha opaca. Carrega espaco e acento de proposito: nenhuma agulha
# hexadecimal pode casar com ela, e quem ler a mensagem de falha ve que ali havia um id.
MARCA = "«id sorteado»"

# O separador entre folhas. `\x00` nao aparece em texto de registro, de documento nem de trilha.
SEPARADOR = "\x00"


def _folhas(estrutura) -> Iterator[str]:
    """Toda folha de texto da estrutura, na ordem em que ela aparece. Chave de dicionario tambem.

    A chave entra porque valor da base pode virar chave: uma contagem por valor de coluna grava o
    valor no lugar da chave, e um recorte que so olhasse os valores passaria por cima disso.
    """
    if isinstance(estrutura, dict):
        for chave, valor in estrutura.items():
            yield from _folhas(chave)
            yield from _folhas(valor)
    elif isinstance(estrutura, (list, tuple, set, frozenset)):
        for item in estrutura:
            yield from _folhas(item)
    else:
        yield str(estrutura)


def recorte(estrutura, identificadores: Iterable[str]) -> tuple[str, int]:
    """O texto da estrutura sem os identificadores sorteados, e QUANTAS ocorrencias sairam.

    `identificadores` e o conjunto de identificadores sorteados que o chamador obteve DO PRODUTO --
    nunca uma expressao regular sobre o texto. Devolver a contagem e metade do instrumento: o
    chamador precisa dela para provar que o recorte casou com alguma coisa.

    A troca e por OCORRENCIA, e nao por folha inteira: um identificador pode estar sozinho numa folha
    (o `id` de uma regra no registro) ou dentro de um texto maior (o id de uma analise no meio de uma
    pagina exportada), e as duas posicoes tem de sair. Os identificadores mais longos saem primeiro,
    para que um que seja prefixo de outro nao parta o maior pelo meio.
    """
    opacos = sorted({str(item) for item in identificadores if str(item)}, key=len, reverse=True)
    acertos = 0
    partes = []
    for folha in _folhas(estrutura):
        for opaco in opacos:
            quantas = folha.count(opaco)
            if quantas:
                acertos += quantas
                folha = folha.replace(opaco, MARCA)
        partes.append(folha)
    return SEPARADOR.join(partes), acertos


def valores_que_sobraram(estrutura, identificadores: Iterable[str], proibidos: Iterable[str]) -> tuple[list[str], int]:
    """Quais dos valores proibidos sobraram no recorte, e quantas folhas opacas foram trocadas.

    Devolve os dois juntos de proposito: a asercao de quem chama compara o PAR, entao recorte que
    nao casou com nada reprova mesmo quando nenhum valor sobrou.
    """
    texto, acertos = recorte(estrutura, identificadores)
    return [valor for valor in proibidos if valor in texto], acertos


def identificadores_das_regras(regras) -> set[str]:
    """Os ids que o produto sorteou para estas regras, lidos das regras guardadas.

    A fonte e `doc["correcoes"]`, que e onde `correcoes.clean` deixou o id de cada regra. Derivar
    daqui, e nao do texto do registro, e o que impede o conjunto de virar outra lista a mao.
    """
    return {str(regra["id"]) for regra in regras or [] if regra.get("id")}
