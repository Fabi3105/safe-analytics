"""PINOS DA SUPERFICIE DO PAINEL E DO PACOTE DO POWER BI (entrega E2 do plano do pos-passo 7).

O motivo de o arquivo ser proprio esta em `tests/pinos_relatorio.py` e vale igual aqui.

E A MENOR PRIMEIRA ENTREGA, por decisao do dono de 17/12 (E1 + E2): e a unica superficie cujo
mecanismo ja existe dos dois lados -- `exportacao.dashboard_html(doc, idioma)` ja recebe o idioma e o
poe no payload, e `mensagens.js` ja exporta `t(catalogo, chave, idioma, args)` com o catalogo POR
ARGUMENTO, desenhado para um painel autocontido.

UMA DECISAO DO DONO FICA REGISTRADA AQUI PORQUE ELA MUDA O QUE CONTA COMO DIVIDA (decisao 4, 17/12):
os NOVE NOMES DE MEDIDA do pacote do Power BI ficam em portugues. Em Power BI o nome da medida E o
identificador -- nao ha camada de nome de exibicao --, e `DIVIDE([Faturamento], [Pedidos efetivos])`
referencia por nome: renomear quebraria o relatorio que o cliente tenha construido sobre o pacote.
Eles estao dentro da contagem de `exportacao.py` abaixo, e a E2b os separa da prosa de verdade; conta-
los como prosa agora e o lado conservador do erro.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "painel"
ENTREGA = "E2"

INSTRUMENTOS = ("tests/pinos_painel.py",)
PREFIXO_DO_GOLDEN = "painel"

SAIDA = ("E2 do plano do pos-passo 7: duas PRs -- o painel HTML com o catalogo recortado no payload, "
         "e o pacote do Power BI com o README por chave")

PAINEL = ("texto de PAINEL, que o cofre guarda com irmao `mensagens` desde a PR D do passo 7 para "
          "titulo e legenda; o que esta aqui e o que ainda nao tem irmao. " + SAIDA)

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "o painel exportado e o pacote para Power BI"
ORDEM_PUBLICA = 4

ARQUIVOS: dict[str, Pendencia] = {
    "negocio.py": Pendencia(
        57, "o que sobra de `negocio.py` depois do recorte do passo 6: os vinte nomes de MOEDA "
            "(`Real (R$)`, `Dolar americano (US$)`...), os nomes de medida derivada (`Prazo de "
            "entrega (dias)`, `Dias alem do prazo`) e as mensagens de erro de papel de coluna e de "
            "periodo. As moedas sao escolha do analista numa lista da tela; as medidas derivadas "
            "nomeiam coluna de painel. " + PAINEL, SAIDA),
    "exportacao.py": Pendencia(
        47, "as treze linhas do README do pacote do Power BI, o comentario do Power Query, o cromo do "
            "HTML exportado (titulo e erro de visualizador) e os pedacos de DAX. Os nove NOMES DE "
            "MEDIDA estao entre eles e FICAM EM PORTUGUES por decisao do dono (veja o cabecalho): a "
            "E2b os tira desta contagem para a gaveta tecnica de identificador, com o motivo escrito "
            "no pino. " + SAIDA, SAIDA),
    "nivel.py": Pendencia(
        45, "o que sobra de `nivel.py` depois da PR A2: os quatro modos de casamento de campo comum "
            "(`Texto (ignora maiusculas e espacos)`, `Codigo IBGE...`) e as mensagens de erro da "
            "analise por nivel. Os modos aparecem na tela E no rotulo de coluna do painel. " + PAINEL,
        SAIDA),
    "painel.jsx": Pendencia(
        28, "o cromo do painel exportado: `registros`, `dados de`, `versao`, `periodo`, `Erro`, a "
            "unidade e a margem. E a familia nova `painel_html.*` que a E2a cria, e e pequena de "
            "proposito -- o conteudo do painel ja vem do payload. " + PAINEL, SAIDA),
}
