"""PINOS DA SUPERFICIE DO RELATORIO COMPLETO (entrega E4 do plano do pos-passo 7).

POR QUE UM ARQUIVO POR SUPERFICIE, e o motivo e operacional e medido: antes desta PR, os unicos
arquivos de pino do repositorio eram `tests/test_catalogo_do_resumo.py` e
`tests/test_resumo_em_pseudo_idioma.py`, e os dois eram COMPARTILHADOS -- duas PRs de superficies
diferentes se tocavam neles por construcao, e a segunda a mesclar reconciliava numero a numero. Com um
arquivo por superficie, a PR do relatorio completo edita ESTE arquivo e mais nenhum pino, e a do
dossie edita o dela. A interseccao entre os dois conjuntos e MEDIDA e pinada em
`tests/test_inventario_de_texto.py`: se ela crescer, o paralelo que a E1 autoriza deixa de valer, e
isso aparece como teste vermelho e nao como conflito de merge.

O QUE CADA NUMERO AQUI SIGNIFICA: quantos literais daquele arquivo caem na gaveta FORA do inventario
-- isto e, texto de leitor que ainda esta em portugues no fonte, depois de tirar catalogo, autoral,
dado de referencia e todas as formas tecnicas. O numero e pinado POR IGUALDADE, nunca como piso: ele
tem de CAIR quando a migracao andar, e tem de reprovar quando alguem acrescentar prosa nova.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "relatorio"
ENTREGA = "E4"

# Os artefatos de teste que a PR desta superficie EDITA. A interseccao entre dois conjuntos destes
# tem de ser VAZIA -- e isso que autoriza duas superficies a correrem em paralelo. O que as duas
# LEEM sem editar esta em `inventario_de_texto.INSTRUMENTOS_COMPARTILHADOS`, pinado a parte.
INSTRUMENTOS = ("tests/pinos_relatorio.py",)
# O prefixo que esta superficie possui dentro de `tests/golden/`. Prefixos nao se cruzam.
PREFIXO_DO_GOLDEN = "relatorio"

SAIDA = ("E4 do plano do pos-passo 7: quatro PRs de mecanismo em serie e depois o ingles, com o par "
         "{chave, args} gravado ao lado do texto (decisao 1 do dono, 17/12)")

GRAVADO = ("texto GRAVADO no cofre sem irmao {chave, args}: migra-lo e o que a decisao 1 do dono "
           "autorizou em 17/12 -- o par gravado ao lado, renderizado na leitura, porque regenerar "
           "exigiria rodar a consulta de novo sobre uma fonte que pode ter mudado, e o texto gravado "
           "e prova do que foi respondido naquele dia. " + SAIDA)

VOCABULARIO = ("vocabulario do RELATORIO COMPLETO: o ramo que o imprime so roda com `resumo=False`, "
               "e por isso nada dele chega ao resumo executivo que o passo 7 ja entrega. " + SAIDA)

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "o relatório completo"
ORDEM_PUBLICA = 1

# A E2a DO POS-PASSO 7 BAIXOU UM NUMERO DESTE ARQUIVO SEM MIGRAR NADA DAQUI. A declaracao e
# PROVISORIA, e a condicao de saida esta no fim deste bloco.
#
# O MECANISMO. A gaveta CATALOGO do inventario aceita COINCIDENCIA com um VALOR do catalogo (o nome
# dela diz: "chave, valor ou coincidencia"). A chave nova `painel_html.estavel` tem como valor INTEIRO
# a palavra `estavel`, e essa palavra sozinha e literal deste arquivo cinco vezes -- entao os cinco
# mudaram de gaveta sem mudar de lugar, de forma ou de idioma.
#
# MEDIDO, SITIO POR SITIO, e nao por semelhanca de forma: `perguntas.py` cai de 581 para 576. Os cinco
# sao o mesmo valor de uma variavel de direcao -- `direction = "estavel" if p_value >= 0.05 ...` na
# linha 634 e quatro COMPARACOES com ela (636, 663, 666, 673). Quatro dos cinco nem imprimem: comparam.
# Nenhum dos cinco e leitura de catalogo: conferido por `ast`, nenhum e primeiro argumento de `t`,
# `_m`, `especificacao` ou `renderizar`.
#
# E NENHUMA TESTEMUNHA ACUSA ESSES CINCO HOJE, o que foi medido e nao suposto. O oraculo de artefato
# desta superficie (o relatorio das seis bases em pseudo-idioma) nao alcanca aquele sitio: `estavel`
# aparece ZERO vezes nos doze entregaveis, com ou sem envelope. A causa e de ALCANCE e nao de
# classificacao -- nenhuma base do golden faz pergunta do tipo `tendencia`, entao a linha 634 nao
# executa. (Os dois `em alta` que aparecem no golden do relatorio vem de `negocio.tendencia.titulo`,
# que E do catalogo, e nao dali.) O alcance do oraculo sobre os 19 intents e questao da E4.
#
# A VARREDURA DE VAZAMENTO ja enxergava a palavra, e isso NAO e merito desta PR: `estavel` ja era
# SEGMENTO do catalogo, dentro do ramo `estavel{estavel}` de `resumo.variacao.celula`. O que esta PR
# acrescentou foi torna-la VALOR INTEIRO de uma chave, e e so isso que dispara a terceira metade.
#
# O QUE NAO FOI FEITO, de proposito: estreitar a gaveta CATALOGO para "coincidencia com valor de chave
# que ESTA superficie cita". Regra de gaveta nao se estreita nem se alarga para um numero bater -- e,
# medido, aquele estreitamento seria ERRADO para parte dos casos: `rotulos_auditoria.py` tem 60
# literais na mesma situacao e ali a coincidencia E a resposta certa, porque
# `test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria` existe para manter os
# dois lados iguais de proposito.
#
# A ESCALA, medida em `84b2dd1` ANTES desta PR: dos 882 literais na gaveta CATALOGO, 585 estao la SO
# por coincidencia com um valor, e 519 deles vivem em arquivos COM pino de superficie, em 33 arquivos.
# Os cinco desta PR sao acrescimo sobre isso, nao a origem disso.
#
# CONDICAO DE SAIDA, e ela e a PR de instrumento que esta decisao abriu: a terceira metade da gaveta
# CATALOGO passa a DECLARAR de que lado cada literal esta, com contagem por lado -- `gemeo congelado`,
# nomeando o teste que mantem os dois lados iguais, ou `homonimo`, que CONTINUA CONTADO COMO DIVIDA da
# superficie onde o literal vive. E a mesma medicina que a gaveta tecnica ja toma por forma, pelo mesmo
# motivo escrito la: gaveta com um numero so fecha a particao e nao mede nada. Quando ela entrar, estes
# cinco voltam para esta conta e este bloco sai.

ARQUIVOS: dict[str, Pendencia] = {
    # ESTE NUMERO CAIU POR CAUSA DE UMA PR DE OUTRA SUPERFICIE, e a causa e estrutural: a gaveta
    # CATALOGO de `inventario_de_texto.gaveta` aceita COINCIDENCIA COM UM VALOR do catalogo, e ela
    # e resolvida ANTES de FORA pelo arquivo. Entao toda chave nova de valor curto reclassifica,
    # sozinha, literais escritos a mao que vivem em outras superficies.
    #
    # A INTERSECCAO VAZIA ENTRE SUPERFICIES VALE PARA ARQUIVO E NAO PARA CONTAGEM: nenhuma PR de
    # superficie edita o arquivo de produto de outra, mas a que acrescenta valor ao catalogo move o
    # pino da outra. O conserto e uma PR propria de instrumento (a gaveta passa a dizer se o
    # literal e gemeo congelado ou homonimo, e homonimo continua contando como divida); ate la, o
    # numero cai e a medida fica escrita aqui.
    #
    # MEDIDO NA E3a, por sitio: 581 -> 580, UMA ocorrencia -- a ressalva `Correlação não prova causa.`
    # de `_relation`, que e a MESMA frase que o dossie escreve e que virou
    # `dossie.metodo.correlacao.causa`. ELA CONTINUA ESCRITA A MAO: conferido no sitio, e um literal
    # dentro da lista de cuidados e nao uma chamada de mensagem.
    "perguntas.py": Pendencia(
        575, "os dezenove INTENTS do aprofundamento: a pergunta reescrita, a resposta, os detalhes, a "
             "leitura da evidencia e os cuidados. E o maior sitio de texto do produto, e " + GRAVADO,
        SAIDA),
    "ciencia.py": Pendencia(
        326, "os oito metodos estatisticos com a evidencia textual de cada um (hipotese, leitura, "
             "ressalvas). " + GRAVADO, SAIDA),
    "ficha.py": Pendencia(
        122, "a ficha tecnica do aprofundamento -- o que o metodo supoe, o que ele nao prova -- mais "
             "o ROTULO PORTUGUES que o script de reproducao imprime. O codigo do script em si NAO "
             "esta nestes 122: ele e a forma tecnica `codigo gerado`, que so aceita literal sem "
             "acento, justamente para nao engolir estes rotulos. " + GRAVADO, SAIDA),
    "insights.py": Pendencia(
        97, "os sete KINDS de insight, com titulo e por_que. " + GRAVADO, SAIDA),
    # MEDIDO NA E3a, por sitio: 86 -> 84, DUAS ocorrencias -- o titulo da secao `Resultados` do
    # relatorio completo, escrito uma vez em `build_pdf` e uma em `build_docx`, que virou tambem o
    # valor de `dossie.checklist.area.resultados`. AS DUAS CONTINUAM ESCRITAS A MAO: conferido nos dois
    # sitios, sao titulos de secao passados ao montador de documento e nao chamadas de mensagem. Veja a
    # nota de causa em `perguntas.py`, logo acima.
    "report.py": Pendencia(
        84, "o que sobra de `report.py` depois do recorte do passo 6: os titulos de secao do relatorio "
            "completo, o anexo de verificacao, a tabela de qualidade por coluna e O TEXTO DESENHADO "
            "DENTRO DO PNG pelos oito sitios de grafico. ESTE ULTIMO E A UNICA JUNCAO CONHECIDA ENTRE "
            "DUAS SUPERFICIES deste inventario, e ela esta aqui declarada em vez de escondida: o "
            "texto de eixo e de serie nao e alcancavel por extrator de texto nenhum (declarado assim "
            "desde o passo 5) e so sai com o instrumento de SVG da E6; ele e contado AQUI porque o "
            "arquivo tem um dono so, e arquivo com dois donos seria o pino compartilhado que estes "
            "arquivos existem para evitar. " + VOCABULARIO, SAIDA),
    "amostra.py": Pendencia(
        71, "a calculadora de amostra e o teste A/B: o aviso de sorteio, a leitura do intervalo e o "
            "alerta de parada antecipada. " + VOCABULARIO, SAIDA),
    "acompanhamento.py": Pendencia(
        16, "o texto de META por indicador (`Na meta`, `Perto da meta`, `Fora da meta`, o sentido "
            "`Quanto maior, melhor`) e as mensagens de erro de meta. Medido nas bases do golden: "
            "nenhuma tem meta, entao este texto nao chega a entregavel nenhum do golden -- a rede "
            "dele e a grade de frases, nao o golden. " + VOCABULARIO, SAIDA),
    "carteira.py": Pendencia(
        6, "os rotulos de faixa RFM (`1. Fieis ativos`, `2. Fieis sumidos`...) escritos pelo SQL da "
           "carteira e lidos de volta como dado da consulta. E a mesma classe de `Classe A`/`Classe "
           "C` do painel ABC: identidade por ROTULO, porque a faixa ainda nao tem codigo. " + SAIDA,
        SAIDA),
    "repeticoes.py": Pendencia(
        5, "as frases que explicam por que um painel repete outro (`usa a mesma consulta`, `tem "
           "exatamente o mesmo resultado`). " + VOCABULARIO, SAIDA),
    "pesos.py": Pendencia(
        1, "a nota de desenho amostral, uma frase so, que a ficha tecnica imprime quando a analise usa "
           "pesos. " + VOCABULARIO, SAIDA),
}
