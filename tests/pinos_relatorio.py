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

# A ANOTACAO PROVISORIA DE HOMONIMIA SAIU AQUI, e esta e a PR que era a condicao de saida dela.
#
# O QUE ELA DIZIA, em uma frase: a gaveta CATALOGO do inventario aceita COINCIDENCIA com um VALOR do
# catalogo, e por isso toda chave nova de valor curto reclassifica, sozinha, literais escritos a mao
# que vivem em outras superficies -- `estavel` tirou cinco de `perguntas.py` na E2a, e `Resultados` e
# `Correlacao nao prova causa.` tiraram tres na E3a, sem ninguem tocar neste arquivo. A anotacao
# prometia que, quando a gaveta passasse a DECLARAR o lado, "estes cinco voltam para esta conta e este
# bloco sai". Os cinco voltaram: eles estao dentro dos 95 de `perguntas.py` em `HOMONIMOS`, logo abaixo.
#
# O QUE MUDOU NO INSTRUMENTO, e e o que torna a volta conferivel em vez de prometida: `_do_catalogo_tem`
# passou a dizer QUAL das tres metades aceitou o literal, e `inventario_de_texto.lado_do_catalogo`
# passou a dizer, na terceira, de que LADO o literal esta -- `gemeo congelado`, nomeando o caso que
# mantem os dois lados iguais, ou `homonimo`, que conta como divida DESTA superficie. NENHUMA regra de
# classificacao foi estreitada nem alargada: os sete blocos que decidem a gaveta de um literal sao
# comparados byte a byte com os blobs de `26cc72a` em
# `tests/test_homonimia_da_gaveta_catalogo.py::test_os_blocos_de_regra_de_gaveta_sao_byte_a_byte_os_da_ancora`.
#
# E O ESTREITAMENTO CONTINUA SENDO A SAIDA ERRADA, pela mesma medida que a anotacao citava:
# `rotulos_auditoria.py` tem 60 literais em que a coincidencia E a resposta certa, porque
# `test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria` existe para manter os
# dois lados iguais de proposito.

# A DIVIDA DE HOMONIMIA DESTA SUPERFICIE, por arquivo. MEDIDA em `26cc72a` pelo inventario, nunca
# ajustada a mao, e pinada por igualdade em
# `test_homonimia_da_gaveta_catalogo.py::test_todo_homonimo_esta_declarado_em_exatamente_um_pino_e_com_a_contagem_exata`.
#
# E A SEGUNDA PARCELA DA DIVIDA, e nao um numero que substitui `Pendencia.prosa`: `prosa` continua
# medindo a gaveta FORA (e segue somada contra ela em
# `test_a_prosa_por_superficie_e_exata_e_a_soma_fecha_a_gaveta_fora`), e isto mede a gaveta CATALOGO.
# A divida de um arquivo e a SOMA das duas, cada uma medida na gaveta dela. Para o relatorio completo:
# 1.303 de prosa mais 165 de homonimia, 1.468 ao todo.
#
# OS 95 DE `perguntas.py` SAO O MAIOR SITIO desta superficie tambem aqui, e dentro deles estao os cinco
# `estavel` da E2a e o `Correlacao nao prova causa.` da E3a -- os unicos dessa conta que alguma PR
# anterior chegou a medir. Os outros 89 nunca foram contados por ninguem: eles ja estavam absolvidos
# quando os pinos desta superficie nasceram.
HOMONIMOS: dict[str, int] = {
    "perguntas.py": 95,
    "ciencia.py": 29,
    "insights.py": 11,
    "acompanhamento.py": 10,
    "report.py": 8,
    "ficha.py": 7,
    "amostra.py": 5,
}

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
    # O CONSERTO ENTROU, e a linha abaixo e a medida dele, ao lado da acima e nao no lugar dela:
    # a gaveta passou a declarar o lado, e o literal que esta nota mediu voltou a contar -- em
    # `HOMONIMOS`, no alto deste arquivo, que e a SEGUNDA parcela da divida. `prosa` continua
    # sendo exatamente a gaveta FORA, e e por isso que o numero desta entrada NAO muda.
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
