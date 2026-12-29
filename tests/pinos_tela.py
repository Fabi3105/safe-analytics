"""PINOS DA SUPERFICIE DA TELA E DA RESPOSTA DE API (entrega E5 do plano do pos-passo 7).

O motivo de o arquivo ser proprio esta em `tests/pinos_relatorio.py` e vale igual aqui.

ESTA SUPERFICIE TEM DUAS METADES, e elas se encontram num ponto so. A metade de cima e a INTERFACE: os
arquivos de JSX, onde o texto nao e nem string -- a maior parte dele e texto ENTRE TAGS, que so um
parser de JSX enxerga. A metade de baixo e a RESPOSTA DE API: as mensagens de `raise` que o servidor
repassa ao navegador (medido: `detail=` aparece zero vezes em `server.py` -- o que chega a tela e a
mensagem da propria excecao). As duas sao a mesma superficie porque o leitor delas e o mesmo, e porque
a decisao 3 do dono -- idioma do cromo por preferencia do usuario ou pelo idioma da analise -- vale
para as duas de uma vez. Essa decisao esta EM ABERTO e e ela que trava a E5.

O QUE O INVENTARIO NAO ALCANCA AQUI, dito porque e fronteira e nao furo: `styles.css` nao e parseado
(veja `inventario_de_texto.SEM_PARSER`), e a tela RENDERIZADA nao e medida por pytest -- o oraculo de
tela e o e2e rodam fora da suite, de proposito, porque dirigem um navegador de verdade. O que esta
pinado aqui e o FONTE. A rede do artefato e `frontend/prova/oraculo_da_tela.mjs` e
`frontend/e2e/jornada.mjs`, rodados a mao antes de cada versao.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "tela"
ENTREGA = "E5"

INSTRUMENTOS = ("tests/pinos_tela.py",)
PREFIXO_DO_GOLDEN = "tela"

SAIDA = ("E5 do plano do pos-passo 7: depende da decisao 3 do dono (cromo por preferencia do usuario "
         "ou pelo idioma da analise), e vem depois da E4 porque a PR de erro por codigo muda a forma "
         "da resposta de erro da API e o e2e junto")

# As ~150 mensagens de `raise` que o servidor repassa ao navegador. O plano do passo 6 ja as declarava
# fora do recorte com esta frase: elas nao sao texto de ENTREGAVEL, sao resposta de API, e a
# superficie delas e a da interface. A E5b as troca por CODIGO, e ai o texto passa a ser escolhido na
# tela -- e e por isso que esta metade nao da para traduzir antes da decisao 3.
ERRO_DE_API = ("mensagem de erro que o servidor repassa ao navegador. Nao e texto de entregavel, e "
               "resposta de API: a E5b a troca por CODIGO, e o texto passa a ser escolhido na tela. "
               + SAIDA)

CROMO = ("cromo da interface: rotulo de campo, titulo de secao, texto de botao e ajuda de tela. A "
         "maior parte nao e nem string no fonte -- e texto ENTRE TAGS, que so o parser de JSX "
         "enxerga. " + SAIDA)

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "a interface do programa"
ORDEM_PUBLICA = 3

# A E2a DO POS-PASSO 7 BAIXOU UM NUMERO DESTE ARQUIVO SEM MIGRAR NADA DAQUI, E AQUI ISSO E DEFEITO E
# NAO ARRUMACAO. A declaracao e PROVISORIA, e a condicao de saida esta no fim deste bloco.
#
# O MECANISMO. A gaveta CATALOGO do inventario aceita COINCIDENCIA com um VALOR do catalogo (o nome
# dela diz: "chave, valor ou coincidencia"). A familia nova do cromo do painel (`painel_html.*`) trouxe
# valores CURTOS que sao homonimos de literais daqui, e por isso treze literais deste arquivo mudaram
# de gaveta. Eles continuam escritos A MAO, em portugues, na mesma linha.
#
# MEDIDO, literal por literal, e NAO por semelhanca de forma: `App.jsx` cai de 1087 para 1074 --
# `Erro` (o cartao de indicador da tela, `result?.erro ? "Erro" : ...`), `Tema`, `Sistema`, `Claro` e
# `Escuro` (a linha do seletor de tema) e o aviso de atencao, oito vezes. Treze. `meta` e `p.p.`
# tambem viraram homonimos nesta PR, mas NAO entram nesta conta: os dois sao chave de verbete do
# glossario e ja estavam na gaveta TECNICA pela forma `identificador`, entao trocaram de gaveta tecnica
# para catalogo sem passar por aqui.
#
# E NENHUM DOS TREZE E LEITURA DE CATALOGO. Medido nos treze sitios, um a um: zero leem do catalogo, e
# do lado da tela isso e estrutural -- nenhum arquivo de `frontend/src` importa `mensagens.js`, com a
# unica excecao do `painel.jsx`, que passou a importar NESTA PR. Nao ha caminho de leitura aqui.
#
# E POR QUE ESSA QUEDA IMPORTA, que e a parte que nao pode faltar: a tela NAO TEM GERADOR DE ARTEFATO.
# Quem diz isso com a medida e `pseudo_idioma.SEM_GERADOR["tela"]`, e ele diz tambem quem segura a
# superficie no lugar -- "o pino de FONTE em `tests/pinos_tela.py`", isto e, ESTE NUMERO. Entao a
# coincidencia nao baixou um numero ao lado de outra testemunha: ela baixou a UNICA testemunha que
# contava aqueles treze literais. Medido: nenhuma testemunha acusa nenhum deles hoje. Numero que cai
# sozinho e informacao; numero que cai levando embora a unica testemunha e defeito, e e por isso que
# esta nota existe em vez de o numero apenas mudar.
#
# O QUE NAO FOI FEITO, de proposito: estreitar a gaveta CATALOGO para "coincidencia com valor de chave
# que ESTA superficie cita". Regra de gaveta nao se estreita nem se alarga para um numero bater -- e,
# medido, aquele estreitamento seria ERRADO para parte dos casos: `rotulos_auditoria.py` tem 60
# literais na mesma situacao e ali a coincidencia E a resposta certa, porque
# `test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria` existe para manter os
# dois lados iguais de proposito.
#
# A ESCALA, medida em `84b2dd1` ANTES desta PR, porque ela diz que o buraco nao e desta entrega: dos
# 882 literais na gaveta CATALOGO, 585 estao la SO por coincidencia com um valor -- nao sao chave de
# nada --, e 519 deles vivem em arquivos COM pino de superficie, espalhados por 33 arquivos. Os treze
# desta PR sao acrescimo sobre isso, nao a origem disso.
#
# CONDICAO DE SAIDA, e ela e a PR de instrumento que esta decisao abriu: a terceira metade da gaveta
# CATALOGO passa a DECLARAR de que lado cada literal esta, com contagem por lado -- `gemeo congelado`,
# nomeando o teste que mantem os dois lados iguais, ou `homonimo`, que CONTINUA CONTADO COMO DIVIDA da
# superficie onde o literal vive. E a mesma medicina que a gaveta tecnica ja toma por forma, pelo mesmo
# motivo escrito la: gaveta com um numero so fecha a particao e nao mede nada. Quando ela entrar, estes
# treze voltam para esta conta e este bloco sai.

ARQUIVOS: dict[str, Pendencia] = {
    # ---- A metade de cima: a interface.
    "App.jsx": Pendencia(
        1074, "a tela principal inteira: identidade, fonte, cruzamento, higienizacao, privacidade, "
              "papeis de coluna, periodo, foco, paineis, exportacao e ajustes -- mais o GLOSSARIO "
              "(as dezessete verbetes de `Help`, que sao paragrafo de explicacao, nao rotulo). E o "
              "maior sitio de texto do repositorio inteiro, e a razao de a E5 ser quatro PRs. "
              + CROMO, SAIDA),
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
    # MEDIDO NA E3a, por sitio: 285 -> 273, DOZE ocorrencias. Sao os titulos de secao e os rotulos de
    # coluna que esta tela escreve por conta propria (`Integridade`, `Resultados`, `Reproducao`,
    # `Origem`, `Risco`, `Tratamento`, `Metodo`, `Aptidao dos dados` duas vezes, o motivo de fonte
    # alterada) mais dois membros dos conjuntos de rotulo legado (`Conciliado`, `Nao avaliado`). AS
    # DOZE CONTINUAM ESCRITAS A MAO: conferido sitio a sitio, nenhuma delas le o valor do catalogo
    # naquele ponto -- este arquivo nao tem UMA chamada a `t(`, porque a tela so entra no catalogo na
    # E5. A divida delas continua existindo; o que mudou foi a gaveta em que a contagem a coloca.
    "AuditPage.jsx": Pendencia(
        273, "a tela de auditoria: as nove secoes do dossie na tela, o registro do parecer do revisor "
             "e o texto de divergencia de painel. Ela LE o dossie, que e a superficie E3 -- mas o "
             "texto daqui e dela, e por isso esta neste pino e nao no do dossie. " + CROMO, SAIDA),
    # MEDIDO NA E3a, por sitio: 115 -> 114, UMA ocorrencia -- o rotulo `Metodo` da ficha tecnica, que
    # virou tambem o valor de `dossie.checklist.area.metodo`. ELA CONTINUA ESCRITA A MAO: conferido no
    # sitio, e um item de lista de rotulo de linha e nao uma chamada de mensagem. Veja a nota de causa
    # em `AuditPage.jsx`, logo acima.
    "Perguntas.jsx": Pendencia(
        114, "a tela de aprofundamento: a montagem da pergunta, a ficha tecnica na tela e os scripts "
             "de reproducao. Ela LE o relatorio completo, que e a superficie E4; o texto daqui e "
             "dela. " + CROMO, SAIDA),
    "mensagens.js": Pendencia(
        29, "o renderizador de mensagem do lado da tela -- as mensagens de ERRO DE GRAMATICA que ele "
            "levanta quando o catalogo esta malformado. Elas sao para quem desenvolve, nao para quem "
            "usa, e a condicao de saida delas e diferente: elas saem se e quando alguem decidir que "
            "erro de desenvolvedor tambem e texto de produto. " + SAIDA, SAIDA),
    "LogoEditor.jsx": Pendencia(
        11, "o editor de logo: recortar, girar, ampliar e os avisos de formato. " + CROMO, SAIDA),
    "api.js": Pendencia(
        3, "tres frases: a etapa `Processando` do acompanhamento e os dois erros de rede e de cofre "
           "bloqueado que a tela mostra quando a chamada nao volta. " + CROMO, SAIDA),

    # ---- A metade de baixo: a resposta de API, por modulo.
    "service.py": Pendencia(
        150, "o orquestrador: as etapas de progresso que a tela mostra (`Abrindo os dados`, "
             "`Executando o cruzamento`, `Protegendo dados pessoais`) e a cauda de mensagens de erro "
             "de todo o fluxo. " + ERRO_DE_API, SAIDA),
    "databases.py": Pendencia(
        46, "os rotulos de POSTURA DE CONEXAO que a tela mostra ao escolher um banco (`Exigir conexao "
            "criptografada e conferir o certificado`, `Conexao sem criptografia`) e os erros de "
            "conexao. " + ERRO_DE_API, SAIDA),
    "mensagens.py": Pendencia(
        42, "as mensagens de erro do PROPRIO renderizador de catalogo -- gramatica invalida, chave "
            "inexistente, argumento ausente, idioma indisponivel. Mesma condicao de saida de "
            "`mensagens.js`: e texto para quem desenvolve. " + ERRO_DE_API, SAIDA),
    "cleaning.py": Pendencia(
        42, "o que a higienizacao RELATA por coluna (`convertida para inteiro`, `mantida como texto: "
            "ponto ambiguo entre milhar e decimal`, `valor(es) com acentos corrigidos`), que a tela "
            "mostra na lista de ajustes, mais os erros de exportacao. " + ERRO_DE_API, SAIDA),
    "preparo.py": Pendencia(
        38, "os formatos de data que a tela OFERECE por extenso (`dd/mm/aaaa hh:mm`) e os erros de "
            "preparo da base. " + ERRO_DE_API, SAIDA),
    "sqlguard.py": Pendencia(
        37, "os nomes das operacoes de escrita que a guarda de leitura RECUSA (`Insert`, `Update`, "
            "`Delete`, `Drop`) e a mensagem de recusa. O nome da operacao e vocabulario de SQL "
            "capitalizado, e por isso nenhuma forma tecnica o aceita. " + ERRO_DE_API, SAIDA),
    "joins.py": Pendencia(
        35, "os tipos de juncao que a tela oferece e os diagnosticos de cruzamento sem "
            "correspondencia. " + ERRO_DE_API, SAIDA),
    "connectors.py": Pendencia(
        32, "os erros de leitura de arquivo e de pasta: padrao de nome invalido, nenhum arquivo "
            "compativel, cabecalho ausente. " + ERRO_DE_API, SAIDA),
    # MEDIDO NA E3a, por sitio: 31 -> 30, UMA ocorrencia -- o passo `Significado das colunas
    # confirmado` do checklist da jornada, que virou tambem o valor de
    # `dossie.trilha.evento.papeis_confirmados`. ELA CONTINUA ESCRITA A MAO: conferido no sitio
    # (`jornada.checklist`), e uma string de lista e nao uma chamada de mensagem. Veja a nota de causa
    # em `AuditPage.jsx`.
    "jornada.py": Pendencia(
        30, "os avisos da jornada guiada (`Os nomes das colunas parecem automaticos`, `A fonte nao "
            "tem nenhuma linha`) e o comentario em portugues do SQL exportado. " + ERRO_DE_API,
        SAIDA),
    "correcoes.py": Pendencia(
        26, "a descricao das correcoes que o analista aplica (`Excluir registros quando `, `Trocar `) "
            "e os erros de correcao. " + ERRO_DE_API, SAIDA),
    "cli.py": Pendencia(
        23, "a linha de comando. O leitor dela e o mesmo da tela e a decisao 3 vale igual, mas a "
            "regra do projeto limita o que ela imprime a CONTAGEM, nunca valor -- entao o texto dela "
            "e moldura, e e pouco. " + ERRO_DE_API, SAIDA),
    "delivery.py": Pendencia(
        22, "os tipos de destino (`Disco deste computador`, `Drive removivel`, `Pasta sincronizada "
            "com a nuvem`) e os AVISOS DE RISCO de cada um, que a tela mostra antes de gravar. "
            + ERRO_DE_API, SAIDA),
    "capacidade.py": Pendencia(
        20, "a estimativa de tempo que a tela mostra antes da primeira analise (`menos de 2 minutos`, "
            "` milhoes de linhas e `). " + ERRO_DE_API, SAIDA),
    "privacy.py": Pendencia(
        17, "os nomes das classes de dado pessoal que a tela lista (`Documento`, `E-mail`, `Codigo de "
            "pessoa`, `Dado sensivel`) e os erros de acao de privacidade. " + ERRO_DE_API, SAIDA),
    "backup.py": Pendencia(
        15, "os erros de backup e de restauracao do cofre. " + ERRO_DE_API, SAIDA),
    "server.py": Pendencia(
        15, "os nomes de cabecalho de resposta que nao casam com a forma hifenizada e os erros de "
            "rota. " + ERRO_DE_API, SAIDA),
    "analysis.py": Pendencia(
        12, "os rotulos de agregacao (`Soma`, `Total de registros`) e os fragmentos de janela de data "
            "que nenhuma forma tecnica aceita. " + ERRO_DE_API, SAIDA),
    "seletor.py": Pendencia(
        10, "o titulo da janela de escolha de pasta e o aviso de que ela so existe no Windows. "
            + ERRO_DE_API, SAIDA),
    "dicionario.py": Pendencia(
        7, "os erros de leitura do dicionario de colunas que o analista envia. " + ERRO_DE_API, SAIDA),
    "vault.py": Pendencia(
        7, "os erros do cofre: ja existe, nome invalido, senha curta. " + ERRO_DE_API, SAIDA),
    "termos.py": Pendencia(
        6, "os erros de montagem da lista de temas. " + ERRO_DE_API, SAIDA),
    "app.py": Pendencia(
        4, "o endereco local que o programa imprime ao subir e os nomes de variavel de ambiente que "
           "nenhuma forma tecnica aceita por terem parenteses e maiuscula misturados. " + ERRO_DE_API,
        SAIDA),
    "formato.py": Pendencia(
        4, "as duas mensagens de erro de convencao de formato desconhecida, com a cauda que lista as "
           "conhecidas. " + ERRO_DE_API, SAIDA),
    "indicadores.py": Pendencia(
        3, "tres fragmentos de subconsulta com alias de uma letra (`) a, (`, `) r, (`, `) p`) que a "
           "gramatica de SQL nao reconhece por nao conterem token nenhum. Eles NAO sao texto de "
           "leitor, e estao aqui em vez de na gaveta tecnica porque alargar a gramatica para aceitar "
           "`parentese mais letra` aceitaria tambem pedaco de prosa -- e regra larga na gaveta "
           "tecnica e o defeito que a contagem por forma existe para pegar. Prosa a mais na contagem "
           "e o lado conservador.",
        "junto com a E2, que ja mexe nos indicadores: ou a gramatica ganha o alias nomeado, ou os "
        "tres fragmentos viram um literal so com token dentro"),
    "profiler.py": Pendencia(
        3, "o marcador de ausencia (`sem informacao`) e a etapa `Analisando colunas` que a tela "
           "mostra. " + ERRO_DE_API, SAIDA),
    "progresso.py": Pendencia(
        3, "as tres etapas genericas de progresso: `Iniciando`, `Aguardando`, `Concluido`. "
           + ERRO_DE_API, SAIDA),
    "valores.py": Pendencia(
        2, "dois erros de edicao de valor: coluna invalida e valores demais. " + ERRO_DE_API, SAIDA),
}
