"""O recorte de uma estrutura que carrega a afirmacao "nenhum valor da base sobrou aqui".

POR QUE ESTE MODULO EXISTE. `tests/test_correcoes.py` afirmava
`assert "1001" not in str(log)` sobre o registro de correcoes inteiro. A afirmacao que o caso
QUER fazer e "o valor `1001` da coluna `pedido` nao sobrou no registro depois da correcao". O que
ela fazia era outra coisa: `str(log)` carrega tambem o `id` de cada regra, que `correcoes.clean`
sorteia com `uuid.uuid4().hex[:10]` -- dez caracteres do alfabeto hexadecimal minusculo. `1001` e
hexadecimal, entao de tempos em tempos o sorteio entrega um id que CONTEM a agulha e o caso reprova
sem que nada do produto tenha mudado. Medido no gerador de verdade: 117422593/1099511627776 por id
(~1 em 9364) e, com as quatro regras do caso, ~1 em 2341 execucoes.

E O SORTEIO NAO E O UNICO CAMPO QUE VARIA. A forma do defeito e "afirmacao de substring sobre texto
que carrega campo que muda a cada execucao", e o sorteio e so uma das causas: o CARIMBO DE TEMPO e
outra, com a mesma forma. `tests/test_grupos_pequenos.py` afirma `"25000" not in html` sobre o
painel exportado, e o painel carrega `atualizado_em` e `exportado_em` em ISO-8601 com microssegundo.
Medido por enumeracao exata do campo que varia, com o formatador do produto: 20 microssegundos em
1.000.000 produzem um carimbo que contem `25000`. Causa diferente, forma identica -- e por isso este
modulo nao fala de "identificador", e sim de CAMPO QUE VARIA.

AS TRES CORRECOES QUE ESTE MODULO FAZ, e que fatia de texto a mao nao faria:

1. QUAIS CAMPOS VARIAM SAI DA ESTRUTURA, NAO DE UMA LISTA DE NOMES. `valores_que_variam` recebe
   DUAS OBSERVACOES da mesma operacao e devolve os valores das folhas que diferem entre elas.
   Nenhum nome de campo e escrito em lugar nenhum: a estrutura declara o que nela varia por ser
   observada duas vezes. Lista de nomes a mao envelheceria no primeiro campo novo, e lista a mao
   apresentada como enumeracao completa e a classe de defeito mais repetida desta serie.

2. O RECORTE E DERIVADO DA ESTRUTURA. `recorte` percorre o dicionario folha a folha -- chaves
   inclusive -- e tira de cada folha as ocorrencias dos valores que variam. Nao ha indice, nem
   fatia de texto, nem expressao regular adivinhando o que parece id ou o que parece data.

3. A TROCA E CONTADA. `recorte` devolve quantas ocorrencias tirou, e quem chama compara esse numero
   com o esperado. Sem isso o recorte poderia nao casar com nada -- par de observacoes errado, campo
   que mudou de nome -- e a conferencia passaria sobre o texto inteiro de novo, verde e cega, que e
   exatamente o estado de onde ela veio. A contagem tambem fecha o lado oposto: ela denuncia recorte
   LARGO DEMAIS. Se um campo curto (`versao`, que vai de 1 para 2) entrasse no conjunto, tirar as
   ocorrencias de `1` e de `2` de um documento grande daria contagem na casa dos milhares, e o caso
   reprovaria em vez de cegar a agulha -- um recorte que apagasse o digito `2` acharia `5000` onde
   estava `25000` e absolveria o vazamento.

POR QUE TIRAR O CAMPO NAO ESCONDE VAZAMENTO DE VERDADE. So sai do recorte o texto EXATO do valor que
varia. Um valor da base que vaze aparece como folha propria (`1001`) ou dentro de uma frase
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

# A marca que ocupa o lugar do campo que varia. Carrega espaco e acento de proposito: nenhuma agulha
# hexadecimal nem de carimbo de tempo pode casar com ela, e quem ler a mensagem de falha ve que ali
# havia um campo que muda a cada execucao.
MARCA = "«campo que varia»"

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


def _pares(a, b, caminho: tuple = ()) -> Iterator[tuple[tuple, str, str]]:
    """Percorre DUAS estruturas em paralelo, por caminho, e devolve (caminho, texto_a, texto_b).

    Folha a folha, e nao por `str()` das duas: comparar os dois textos inteiros diria APENAS que algo
    mudou, sem dizer o que, e o que o recorte precisa saber e exatamente qual valor tirar.

    Forma diferente tambem e nao-determinismo, e nao erro de uso: chave que aparece so de um lado, ou
    lista de tamanho diferente, significa que a estrutura nao se repete igual. Nesse caso o lado que
    existe entra como folha sem par, comparado contra a ausencia.
    """
    if isinstance(a, dict) and isinstance(b, dict):
        for chave in {*a, *b}:
            marca = (*caminho, chave)
            if chave in a and chave in b:
                yield from _pares(a[chave], b[chave], marca)
            else:
                presente = a.get(chave, b.get(chave))
                for folha in _folhas(presente):
                    yield (marca, folha, "")
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        for indice in range(max(len(a), len(b))):
            marca = (*caminho, indice)
            if indice < len(a) and indice < len(b):
                yield from _pares(a[indice], b[indice], marca)
            else:
                presente = a[indice] if indice < len(a) else b[indice]
                for folha in _folhas(presente):
                    yield (marca, folha, "")
        return
    if isinstance(a, (set, frozenset)) and isinstance(b, (set, frozenset)):
        for item in a ^ b:
            for folha in _folhas(item):
                yield ((*caminho, "conjunto"), folha, "")
        return
    yield (caminho, str(a), str(b))


def valores_que_variam(a, b) -> set[str]:
    """Os valores das folhas que DIFEREM entre duas observacoes da mesma operacao.

    Esta e a parte derivada: nenhum nome de campo entra aqui. Quem chama entrega duas observacoes
    equivalentes -- a mesma correcao aplicada duas vezes, a mesma analise exportada duas vezes -- e o
    que volta e o conjunto de valores que nao se repetiram. Os DOIS lados entram no conjunto, porque
    quem chama vai recortar uma das duas observacoes e precisa do valor que esta nela.

    Duas observacoes IGUAIS devolvem conjunto vazio, e isso e uma medida e nao uma falha: quer dizer
    que nada naquela superficie varia entre execucoes, e a asercao de quem chama registra o zero.
    """
    variam: set[str] = set()
    for _caminho, texto_a, texto_b in _pares(a, b):
        if texto_a != texto_b:
            variam.update(valor for valor in (texto_a, texto_b) if valor)
    return variam


def recorte(estrutura, variaveis: Iterable[str]) -> tuple[str, int]:
    """O texto da estrutura sem os campos que variam, e QUANTAS ocorrencias sairam.

    `variaveis` e o conjunto devolvido por `valores_que_variam` -- derivado de duas observacoes do
    proprio produto, nunca uma expressao regular sobre o texto. Devolver a contagem e metade do
    instrumento: o chamador precisa dela para provar que o recorte casou com alguma coisa, e para
    pegar o recorte que casou com coisa demais.

    A troca e por OCORRENCIA, e nao por folha inteira: um campo que varia pode estar sozinho numa
    folha (o `id` de uma regra no registro) ou dentro de um texto maior (o carimbo de tempo no meio
    de uma pagina exportada), e as duas posicoes tem de sair. Os valores mais longos saem primeiro,
    para que um que seja prefixo de outro nao parta o maior pelo meio.
    """
    opacos = sorted({str(item) for item in variaveis if str(item)}, key=len, reverse=True)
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


def valores_que_sobraram(estrutura, variaveis: Iterable[str], proibidos: Iterable[str]) -> tuple[list[str], int]:
    """Quais dos valores proibidos sobraram no recorte, e quantas ocorrencias foram tiradas.

    Devolve os dois juntos de proposito: a asercao de quem chama compara o PAR, entao recorte que
    nao casou com nada -- ou que casou com coisa demais -- reprova mesmo quando nenhum valor sobrou.
    """
    texto, acertos = recorte(estrutura, variaveis)
    return [valor for valor in proibidos if valor in texto], acertos
