"""PINOS DA SUPERFICIE DE GRAFICOS (entrega E6 do plano do pos-passo 7, por ultimo e condicionada).

O motivo de o arquivo ser proprio esta em `tests/pinos_relatorio.py` e vale igual aqui.

E ESTA SUPERFICIE E A UNICA QUE NAO TEM INSTRUMENTO, e a frase nao e desculpa: ela e medida e esta
declarada assim desde o passo 5. O texto de eixo, de serie e de rotulo de area dos oito sitios de
grafico do Python e DESENHADO DENTRO DO PNG pelo matplotlib, e NENHUM extrator de texto o alcanca --
nem o do golden, nem o do pseudo-idioma. Por isso a decisao 5 do dono (17/12) poe graficos por ultimo
e CONDICIONADA ao instrumento: SVG com `svg.fonttype="none"` expoe os textos, e so com isso na mao a
superficie passa a ter o que medir.

A JUNCAO COM O RELATORIO, dita aqui tambem para quem chegar por este lado: o lado PYTHON desta
superficie vive DENTRO de `report.py`, e `report.py` esta pinado em `tests/pinos_relatorio.py`, nao
aqui. Isso e deliberado: um arquivo tem um dono so neste inventario, porque arquivo com dois donos
seria o pino compartilhado que estes arquivos existem para evitar. A consequencia -- a unica juncao
conhecida entre duas superficies -- esta escrita nos dois pinos e no corpo da PR, com a contagem ao
lado. O que esta AQUI e o lado da TELA: os graficos que a interface desenha em SVG, que sao
alcancaveis e que por isso tem contagem propria.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "graficos"
ENTREGA = "E6"

INSTRUMENTOS = ("tests/pinos_graficos.py",)
PREFIXO_DO_GOLDEN = "graficos"

SAIDA = ("E6 do plano do pos-passo 7: por ultimo e CONDICIONADA ao instrumento de SVG (decisao 5 do "
         "dono, 17/12). Sem o instrumento, a superficie nao entra: prova que nao alcanca o artefato "
         "passa verde com o artefato errado")

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "o texto dentro dos gráficos"
ORDEM_PUBLICA = 5

ARQUIVOS: dict[str, Pendencia] = {
    "Chart.jsx": Pendencia(
        39, "o componente de grafico da tela: nome de tipo de grafico mostrado ao usuario, rotulo de "
            "eixo, legenda e o texto de 'sem dados'. Ao contrario do lado Python, este texto E "
            "alcancavel -- a tela desenha em SVG e o no de texto existe no DOM --, e por isso ele e o "
            "que a E6 consegue medir primeiro. " + SAIDA, SAIDA),
    "chartRules.js": Pendencia(
        20, "as regras que escolhem o tipo de grafico por formato de dado, com o motivo em portugues "
            "que a tela mostra ao lado da escolha. " + SAIDA, SAIDA),
    "mapas.js": Pendencia(
        10, "o texto do mapa por municipio e por estado na tela: titulo da escala, aviso de area sem "
            "dado e o rotulo de agregacao. " + SAIDA, SAIDA),
    "malha.js": Pendencia(
        1, "uma frase so: o aviso de que a malha do IBGE nao esta disponivel. Ela e do mapa, e o mapa "
           "e grafico; ela esta aqui e nao em `pinos_tela.py` para o arquivo ter um dono so. " + SAIDA,
        SAIDA),
}

# A DIVIDA DE HOMONIMIA DESTA SUPERFICIE, por arquivo, que a PR da gaveta CATALOGO (item 69) trouxe.
# MEDIDA em `26cc72a` pelo inventario. E a SEGUNDA PARCELA da divida: `prosa` mede a gaveta FORA e isto
# mede a CATALOGO -- para os graficos, 70 de prosa mais 11 de homonimia, 81 ao todo.
HOMONIMOS: dict[str, int] = {
    "Chart.jsx": 8,
    "chartRules.js": 3,
}
