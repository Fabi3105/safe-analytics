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

ARQUIVOS: dict[str, Pendencia] = {
    "perguntas.py": Pendencia(
        581, "os dezenove INTENTS do aprofundamento: a pergunta reescrita, a resposta, os detalhes, a "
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
    "report.py": Pendencia(
        86, "o que sobra de `report.py` depois do recorte do passo 6: os titulos de secao do relatorio "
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
