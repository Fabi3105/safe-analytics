"""O relogio do produto: UMA leitura, UM lugar.

POR QUE ESTE MODULO EXISTE, e a medida que o justifica. Ate `9f49bdc` o programa CARIMBAVA um
instante no documento e CONSULTAVA outro para decidir. O dossie dizia "Ultima atualizacao da analise:
2026-12-31 23:45:07 UTC" e, na mesma pagina, apontava "datas futuras" numa coluna cuja data maxima e
2026-12-28 -- porque a checagem de data futura do `profiler` nao lia o instante carimbado, lia
`now()` DENTRO do SQL do DuckDB, que e o relogio da parede da maquina. Documento que declara a hora
em que foi produzido e mede "futuro" contra outra hora se contradiz por dentro.

O efeito pratico foi um vermelho de CALENDARIO, e nao de codigo: as bases sinteticas do golden geram
data ate dia 28 do mes do relogio congelado, entao enquanto a parede estava atras do dia 28 havia
linha "futura" e o apontamento saia; no dia 28 a parede alcancou a data maxima, a contagem foi a zero
e seis entregaveis ficaram vermelhos sem ninguem ter tocado na arvore. Medido: 7 linhas futuras
contra 25/12, 5 contra 26/12, 3 contra 27/12 e 0 a partir de 28/12.

A REGRA, e e so esta: todo instante que o produto carimba ou compara sai de `agora()`. Quem precisa
do mesmo instante em dois lugares LE UMA VEZ e passa o valor adiante -- nao chama `agora()` duas
vezes. Duas chamadas sao dois instantes, e foi exatamente disso que a contradicao acima nasceu.

O QUE ESTE MODULO NAO FAZ: ele nao congela nada e nao guarda estado. Em producao `agora()` e o
relogio real, entao para o cliente nada muda -- o instante carimbado e o instante comparado sempre
coincidiram la fora, e e por isso que o defeito so aparecia sob relogio congelado. O que o modulo da
e um PONTO UNICO para congelar: o teste prende `agora()` e, a partir dai, carimbo e comparacao
andam juntos por construcao, em vez de andarem juntos por sorte.

A lista de quem le relogio NAO e mantida a mao. `tests/test_relogio_do_produto.py` deriva a varredura
do fonte e exige que cada leitura esteja numa das duas gavetas -- passa por `agora()`, ou esta
declarada com motivo. A lista anterior era de sete modulos escritos a mao e nao tinha o oitavo, que
era justamente o que vazava.
"""

from __future__ import annotations

from datetime import datetime, timezone


def agora() -> datetime:
    """O instante do produto, sempre em UTC e sempre consciente do fuso.

    EM UTC DE PROPOSITO. O `now()` do SQL que esta funcao substitui no `profiler` era convertido para
    o fuso da MAQUINA (`now()::TIMESTAMP` devolve hora local), entao a comparacao de data futura
    dependia de onde o programa rodava -- a mesma base, o mesmo instante e dois fusos davam contagens
    diferentes perto da virada do dia. Fuso da maquina dentro do entregavel e a mesma classe de
    defeito que a versao de pacote dentro do entregavel. O instante que o documento ja imprime como
    "Ultima atualizacao da analise" tambem e UTC, entao comparar em UTC alinha o que se mede com o
    que se declara.
    """
    return datetime.now(timezone.utc)
