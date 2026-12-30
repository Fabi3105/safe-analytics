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

INSTRUMENTOS = ("tests/pinos_painel.py", "tests/test_painel_html_por_idioma.py",
                "frontend/prova/oraculo_do_painel.mjs",
                # O QUARTO ENTROU NA E2b: a superficie tem DOIS artefatos, e o segundo e o pacote do
                # Power BI. `tests/test_pacote_do_power_bi_por_idioma.py` le o ZIP ENTREGUE -- LEIA-ME,
                # `carregar.pq` e `medidas.dax` --, nos dois idiomas e para cada base do golden, e e
                # dele que sai a prova de igualdade do conjunto de nomes de medida.
                "tests/test_pacote_do_power_bi_por_idioma.py")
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
HOMONIMOS: dict[str, int] = {
    "negocio.py": 27,
    "exportacao.py": 8,
    "nivel.py": 4,
    "painel.jsx": 1,
}
