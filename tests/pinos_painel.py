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

E A E2b NAO CONSEGUIU SEPARA-LOS DA PROSA, E ISSO E ACHADO MEDIDO -- a frase anterior deste cabecalho
prometia que ela os tiraria da contagem para "a gaveta tecnica de identificador". Medido sobre
`b7b0df1`, os nove JA tem gaveta, e sao DUAS:

  - SEIS na gaveta FORA, contados como prosa de `exportacao.py` logo abaixo: `Pedidos efetivos`,
    `Ticket medio`, `Frete sobre o faturamento (%)`, `Recompra (%)`, `Prazo de entrega mediano
    (dias)` e `Entregas com atraso (%)`.
  - TRES na gaveta CATALOGO, lado HOMONIMO, contados em `HOMONIMOS` logo abaixo: `Faturamento`,
    `Clientes` e `Nota media`, cada um coincidindo com um TITULO DE PAINEL do mesmo indicador
    (`painel.medida.faturamento`, `painel.clientes.titulo`, `painel.nota.titulo`). A coincidencia e
    natural -- o painel e a medida descrevem a mesma coisa -- e esta pinada nos dois sentidos em
    `tests/test_pacote_do_power_bi_por_idioma.py`.

POR QUE A GAVETA TECNICA NAO OS ACEITA, e e isso que torna a promessa impossivel de cumprir nesta PR:
a forma `identificador` exige minuscula inicial, e os nove comecam com maiuscula; a forma `codigo
gerado` exige sitio declarado em `SITIOS_DE_CODIGO_GERADO` **e** ausencia de acento, e `Ticket medio`
e `Nota media` tem acento. Po-los la exigiria FORMA NOVA em `tests/inventario_de_texto.py`, que e
instrumento COMPARTILHADO -- nenhuma PR de superficie o edita -- e cujos blocos de regra estao pinados
byte a byte contra `26cc72a` por `test_homonimia_da_gaveta_catalogo.py`. Entao os nove ficam onde a
medida os poe, e a decisao 4 se afirma de outro jeito, mais forte do que uma gaveta: por IGUALDADE do
conjunto de nomes entre os dois idiomas, lida do ZIP ENTREGUE, e por `dax_measures` NAO chamar o
catalogo em lugar nenhum (derivado por `ast`). Contar seis como prosa continua sendo o lado
conservador do erro: erro para cima nao apaga testemunha.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "painel"
ENTREGA = "E2"

INSTRUMENTOS = ("tests/pinos_painel.py", "tests/test_painel_html_por_idioma.py",
                "frontend/prova/oraculo_do_painel.mjs",
                # O QUARTO ENTROU NA E2b: a superficie tem DOIS artefatos, e o segundo e o pacote do
                # Power BI. `tests/test_pacote_do_power_bi_por_idioma.py` le o ZIP ENTREGUE -- LEIA-ME,
                # `carregar.pq` e `medidas.dax` --, nos dois idiomas e para cada base do golden, e e
                # dele que sai a prova de igualdade do conjunto de nomes de medida.
                "tests/test_pacote_do_power_bi_por_idioma.py")
PREFIXO_DO_GOLDEN = "painel"

SAIDA = ("E2 do plano do pos-passo 7: duas PRs -- o painel HTML com o catalogo recortado no payload, "
         "e o pacote do Power BI com o README por chave. As duas ENTRARAM; o que sobra desta "
         "superficie e o passo seguinte dela, e o ingles das duas e rodada propria, revisada pelo dono "
         "pela pagina de `scripts/revisao_do_catalogo.py`")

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
        25, "o que sobra depois da E2b, MEDIDO item por item: os SEIS nomes de medida que ficam em "
            "portugues por decisao do dono (veja o cabecalho); os dez pedacos de expressao DAX "
            "(`NOT (`, ` IN { `, `)), DATEDIFF(`...), que sao a linguagem e nao texto; a politica de "
            "seguranca do painel e os cinco pedacos de molde do HTML exportado, que sao marcacao "
            "escrita em pedaco e por isso nao caem em forma tecnica nenhuma; as DUAS mensagens de erro "
            "do visualizador (`O visualizador do painel nao foi compilado.`), que sao texto de leitor "
            "de verdade e so aparecem quando o pacote da interface nao foi compilado -- defeito de "
            "instalacao, nao de analise; e o comentario de cabecalho do `medidas.dax`. "
            "AS 21 FRASES DO LEIA-ME E O COMENTARIO DO POWER QUERY SAIRAM NESTA PR, para "
            "`exportacao.readme.*` e `exportacao.power_query.*`. " + SAIDA,
        "o comentario do `medidas.dax` e UM literal e custaria UMA chave: ele ficou FORA desta PR "
        "porque o despacho da E2b enumera o que entra (o LEIA-ME e o comentario do Power Query) e ele "
        "nao esta la -- reportado, nao alargado. As duas mensagens de erro do visualizador e o molde "
        "do HTML sao da mesma superficie e saem com o passo seguinte dela. " + SAIDA),
    "nivel.py": Pendencia(
        45, "o que sobra de `nivel.py` depois da PR A2: os quatro modos de casamento de campo comum "
            "(`Texto (ignora maiusculas e espacos)`, `Codigo IBGE...`) e as mensagens de erro da "
            "analise por nivel. Os modos aparecem na tela E no rotulo de coluna do painel. " + PAINEL,
        SAIDA),
}


# OS ARQUIVOS QUE TERMINARAM DE MIGRAR, e por que eles nao sao pino de tamanho zero.
#
# `painel.jsx` devia 28 literais ate `84b2dd1` e hoje deve ZERO: o cromo inteiro saiu para a familia
# `painel_html.*` e o `painel.jsx` o renderiza por `t(data.catalogo, ...)`. Pino de tamanho zero esta
# proibido (`test_todo_arquivo_com_prosa_esta_em_exatamente_um_pino_e_com_a_contagem_exata` chama de
# carta branca guardada para o proximo literal com o mesmo endereco), mas a superficie CONTINUA dona do
# arquivo -- e so agora que ele cita chave, e e dessa citacao que `pendentes.painel` e derivado. Veja
# `inventario_de_texto.arquivos_migrados`.
#
# O PINO DIZIA 28 E O OWNER CONTOU 7 ("registros", "dados de", "versao", "periodo", "Erro", unidade e
# margem). A medida e a do inventario, e ela esta registrada aqui: alem desses, o cromo tinha o seletor
# de tema e a impressao, o aviso de fotografia, o cabecalho do resumo executivo, os tres rotulos de
# conclusao, o resumo de grupos pequenos, o rodape e a mensagem de malha ausente. "Unidade" e "margem",
# por outro lado, NAO sao texto: a unidade e o simbolo de moeda escolhido pelo analista e a margem e o
# sinal `±` -- nenhum dos dois tem letra, e nenhum dos dois entrou no catalogo.
#
# E `exportacao.py` NAO ENTRA AQUI depois da E2b, apesar de ela ter tirado 22 literais dele: o arquivo
# continua devendo 25 de prosa e 8 de homonimia. Migrado e quem chegou a ZERO, e declarar "migrado"
# um arquivo que ainda deve seria pino escondido sem contagem -- veja
# `test_todo_arquivo_declarado_como_migrado_tem_prosa_zero_e_motivo_escrito`.
ARQUIVOS_MIGRADOS: dict[str, str] = {
    "painel.jsx": (
        "E2a: os 28 literais de cromo viraram a familia `painel_html.*` (31 chaves -- sete frases do "
        "arquivo eram DUAS mensagens cada, como o aviso de fotografia e a linha de cabecalho, que "
        "virou juncao de quatro). O portugues saiu IDENTICO, afirmado no DOM byte a byte contra "
        "`84b2dd1` pelos seis goldens de `tests/test_painel_html_por_idioma.py`."),
}

# A DIVIDA DE HOMONIMIA DESTA SUPERFICIE, por arquivo, que a PR da gaveta CATALOGO (item 69) trouxe.
# MEDIDA em `26cc72a` pelo inventario, nunca ajustada a mao. E a SEGUNDA PARCELA da divida: `prosa` mede
# a gaveta FORA e isto mede a CATALOGO -- para o painel, 149 de prosa mais 40 de homonimia, 189 ao todo.
#
# E `painel.jsx` ESTA AQUI COM A PROSA EM ZERO, pelo mesmo motivo que `audit.py` esta no pino do dossie:
# ele terminou de migrar na E2a e saiu para `ARQUIVOS_MIGRADOS`, e mesmo assim UM literal dele continuava
# absolvido por coincidencia de valor. Um so -- o que e a medida de quanto aquela migracao foi completa --,
# mas um arquivo declarado quitado que ainda deve um literal e exatamente a forma de absolvicao que esta
# PR existe para fechar.
#
# E O UNICO, MEDIDO NO SITIO, e o nome do campo `valor` dentro do componente de indicador: ele e CODIGO e
# nao frase, e esta aqui porque o lado homonimo e o lado CONSERVADOR -- sem caso que o mantenha igual ao
# catalogo, ele conta como divida. Contar um codigo a mais e erro para cima; absolver uma frase e erro
# para baixo, e e so o segundo que apaga testemunha.
#
# OS QUATRO NUMEROS FICAM PARADOS NA E2b, e isso e afirmacao e nao omissao: a PR poe 22 valores NOVOS no
# `pt-BR.json`, e valor novo e justamente o que reclassifica homonimo de outra superficie (foi o que a
# E2a mediu e a E3a repetiu). RE-MEDIDO sobre esta arvore, nenhum arquivo -- desta superficie ou de
# qualquer outra -- mudou de contagem: as 22 frases do LEIA-ME sao longas e especificas demais para
# coincidir com literal nenhum do fonte. Os 8 de `exportacao.py` continuam sendo os quatro `valor`, o
# `unidade` e os TRES nomes de medida que coincidem com titulo de painel (veja o cabecalho).
HOMONIMOS: dict[str, int] = {
    "negocio.py": 27,
    "exportacao.py": 8,
    "nivel.py": 4,
    "painel.jsx": 1,
}
