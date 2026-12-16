"""Bloqueia commits com arquivos de dados, arquivos grandes ou credenciais."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

MAX_BYTES = 1024 * 1024
BLOCKED_EXT = {
    ".csv", ".tsv", ".parquet", ".feather", ".arrow", ".avro", ".orc", ".jsonl", ".ndjson",
    ".xlsx", ".xlsm", ".xls", ".ods", ".db", ".sqlite", ".sqlite3", ".duckdb", ".bak", ".dump",
    ".pdf", ".docx", ".pptx", ".pem", ".key", ".p12", ".pfx",
}
BLOCKED_DIRS = {"workspace", "data", "dados", "outputs", "reports", "relatorios"}
SECRET_PATTERNS = {
    "chave privada": re.compile(rb"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}"),
    "token GitHub": re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "chave AWS": re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    "URL com senha": re.compile(rb"\b[a-z][a-z0-9+]*://[^\s:/@]+:[^\s@/{}<]+@"),
    "senha fixa": re.compile(rb"(?i)\b(password|passwd|senha|api_key|secret)\b\s*[=:]\s*[\"'][^\"']{6,}[\"']"),
    # Caminho de maquina: nome de pasta de workspace, caminho de usuario e nome de maquina.
    #
    # ACHADO MEDIDO: este portao deixou entrar, num arquivo versionado, uma linha que derivava o
    # caminho relativo do repositorio CORTANDO TEXTO no nome da pasta de worktree da maquina de quem
    # construiu -- e este repositorio vai a publico. Nao era vazamento de dado, era pior de outra
    # forma: em qualquer checkout com outro nome de pasta aquela linha devolvia o caminho ABSOLUTO
    # inteiro, entao era codigo morto que mentia. O portao nao tinha padrao para isso.
    #
    # `.venv` fica FORA de proposito: `.venv\\Scripts\\python.exe` e caminho relativo e e como as
    # linhas de uso dos scripts deste repositorio invocam o interpretador. Padrao que grita no
    # legitimo acaba desligado.
    #
    # O mesmo padrao e cobrado sobre a arvore inteira em
    # `tests/test_identidade_auditoria.py::test_nenhum_caminho_de_maquina_nos_testes_nem_no_produto`,
    # e os dois sao conferidos um contra o outro: padrao em dois lugares que discordam deixa uma das
    # duas portas aberta.
    "caminho de maquina": re.compile(
        rb"[A-Za-z]:[\\/]+Users[\\/]|/home/[a-z]|/Users/[A-Za-z]|"
        rb"orca[\\/]+workspaces",
        re.I),
    # Caminho absoluto de UNIDADE e caminho de REDE (UNC). A quarta classe, e a que ja vazou.
    #
    # ACHADO MEDIDO: o padrao de cima so casa caminho de unidade QUE PASSE POR `Users`. Uma unidade
    # nua -- letra de unidade, barra, e uma pasta qualquer que nao seja a do perfil -- e um
    # caminho de rede, no formato de duas barras mais servidor mais compartilhamento, passavam
    # pelas duas portas sem ninguem notar, e foi exatamente essa a forma dos dois incidentes desta
    # serie. A prosa do padrao de cima promete "nome de pasta de workspace, caminho de usuario e
    # nome de maquina", e as tres estao cobertas; o que nao estava era justamente a forma vazada.
    #
    # POR QUE E UM ROTULO SEPARADO, e nao mais uma alternativa no padrao de cima: os permitidos sao
    # DIFERENTES. As ocorrencias legitimas desta forma -- uma entrada por arquivo em
    # `CAMINHO_ABSOLUTO_PERMITIDO`, com a contagem de linhas de cada uma na coluna de
    # `tests/test_identidade_auditoria.py::CAMINHO_ABSOLUTO_LEGITIMO` -- nao tem motivo nenhum para
    # tambem ficarem cegas as tres formas que o padrao de cima pega. Juntar os dois rotulos num so
    # faria cada permitido desta lista REABRIR as formas vazadas naquele arquivo -- e permitido largo
    # demais e falha aberta, que e pior que guarda ausente. Separados, um arquivo permitido aqui
    # continua sendo varrido pelo padrao de cima nas entradas que NAO estao tambem em
    # `CAMINHO_DE_MAQUINA_PERMITIDO`, e
    # `tests/test_identidade_auditoria.py::test_o_permitido_do_caminho_absoluto_nao_reabre_a_forma_vazada`
    # mede isso entrada por entrada.
    #
    # O NUMERO DELAS NAO MORA MAIS NESTA PROSA, e a ausencia e deliberada: e a QUARTA vez que um
    # numero desta familia envelhece neste arquivo. Comentario nao compoe -- comentario nao e codigo
    # --, entao aqui fica a ESTRUTURA ("as que nao estao tambem na outra lista") e o nome do caso que
    # mede. O digito fica onde ha quem o reprove: o corpo daquele caso conta quantas entradas MEDIU e
    # quantas PULOU e afirma as duas contagens contra as proprias listas, com a soma fechando o total.
    #
    # AS DA INTERSECAO DAS DUAS LISTAS: `scripts/teste_sandbox.ps1`, `tests/test_entregas.py` e
    # `tests/test_identidade_auditoria.py` estao NAS DUAS, entao sao cegas aos DOIS rotulos
    # congelados aqui -- caminho de perfil de usuario plantado dentro delas passa calado no portao.
    # Isto e ESCOPO DE AFIRMACAO, e nao buraco aberto, porque o que segura essas tres nao e o portao:
    #   - os rotulos DERIVADOS (nome de maquina, pasta de trabalho) nao tem permitido NENHUM, em
    #     arquivo nenhum, e reprovam nas tres;
    #   - a contagem EXATA por arquivo morde em DOIS inventarios independentes -- o deste rotulo
    #     (`CAMINHO_ABSOLUTO_LEGITIMO`) e o do rotulo de cima (`CAMINHO_DE_MAQUINA_DECLARADO`) --,
    #     os dois varridos sobre a arvore inteira sem permitido nenhum e os dois fechando no head.
    #     Linha nova em qualquer uma das tres muda uma contagem e reprova NOMEANDO o arquivo.
    # HISTORIA DO DEFEITO, e nao contagem de hoje: uma rodada anterior generalizou esta afirmacao para
    # TODAS as entradas quando ela valia so para as de fora da intersecao, e a diferenca estava
    # escrita como cobertura. Promessa escrita apresentada como cobertura e a classe que esta serie ja
    # pagou varias vezes. A contagem de hoje nao esta nesta frase nem em frase nenhuma: ela e composta
    # das duas listas no caso nomeado acima.
    #
    # DUAS CHAVES DE DESENHO, as duas medidas sobre a arvore inteira antes de serem escritas:
    #
    #   - `{2,}` depois da corrida NAO e enfeite. Sem ele o padrao casa `class C:` seguido de barra
    #     dentro de um fonte sintetico e casa o proprio padrao de URL acima -- isto e, o portao
    #     reprovaria o proprio portao, e um portao que precisa de permissao para si mesmo e o que
    #     esta serie ja tirou daqui.
    #   - a negativa antes do UNC exclui barra invertida e caractere de caminho. Sem ela o padrao casa
    #     barra de escape dobrada -- 17 das 19 ocorrencias da arvore eram escape, nao caminho de rede.
    #     Padrao que grita no legitimo acaba desligado.
    #
    # Caminho relativo nao e afetado: `.venv` com barra e nome de pasta nao tem letra de unidade.
    #
    # A expressao e igual byte a byte a `SONDA_DE_CAMINHO_ABSOLUTO` da suite, e os dois sao
    # conferidos um contra o outro: la ela prende o INVENTARIO (quantas linhas em cada arquivo), aqui
    # ela prende o COMMIT (quais arquivos podem carregar a forma).
    #
    # A PARTICAO DAS CORRIDAS DE SEPARADOR, ditada como PROPRIEDADE e nao como expressao, e e ela
    # que esta rodada devolveu. Duas alternativas de unidade, e a particao entre elas e TOTAL e
    # DISJUNTA:
    #
    #   - corrida que CONTEM pelo menos uma barra invertida (pura ou MISTA): SEM ancora de palavra.
    #     Barra invertida nao aparece em URL nao escapada, e e dai que vinha o custo quase zero.
    #   - corrida PURA de barra normal: COM ancora, que e o que impede esquema de URL de acender.
    #
    # O ARGUMENTO, e nao so a tabela: toda corrida de separadores ou tem pelo menos uma barra
    # invertida, ou nao tem nenhuma e portanto e pura de barra normal. Nao ha terceiro caso, e os dois
    # casos se excluem. Logo toda corrida que a alternativa unica do padrao da base casava cai hoje
    # num dos dois lados, e em exatamente um. Isso esta MEDIDO e nao so argumentado: a conferencia
    # percorre toda corrida possivel ate comprimento 5 sobre os dois bytes e nao acha corrida casada
    # pela alternativa antiga que fique fora do par novo, nem corrida casada pelos dois lados.
    #
    # O DEFEITO QUE ESTA RODADA CONSERTA: a rodada anterior trocou a corrida que aceitava as duas
    # barras MISTURADAS na mesma corrida por duas alternativas de corrida PURA, e com isso a classe de
    # corrida MISTA saiu da cobertura do portao INTEIRO -- letra de unidade seguida de uma corrida com
    # as duas barras deixou de casar o rotulo. A perda e do PORTAO INTEIRO e nao do rotulo: o rotulo
    # de cima continua usando corrida mista e ainda pega as mistas que atravessam `Users`, entao o que
    # ficou descoberto e exatamente a UNIDADE NUA com separador misto -- que e a classe que este
    # rotulo existe para cobrir e a forma dos dois incidentes desta serie. Nao era vazamento presente:
    # nas duas arvores o conjunto de linhas do padrao antigo menos o do novo dava ZERO linha. Era
    # cobertura do instrumento, e e por isso que bloqueou antes de mesclar.
    #
    # A CONTENCAO E MEDIDA POR CONJUNTO, nunca por total: total maior convive com perder uma e ganhar
    # duas. Conferido nas duas arvores, por conjunto de LINHAS e por conjunto de FORMAS -- nenhuma
    # linha e nenhuma forma do padrao antigo ficou de fora do novo, e a unica forma nova e a da
    # corrida mista de comprimento 4.
    #
    # A ANCORA DE PALAVRA SAIU DA ALTERNATIVA QUE CONTEM BARRA INVERTIDA, e a medida e que decidiu.
    #
    # ACHADO: fronteira de palavra antes da letra de unidade exige que o byte anterior nao seja de
    # palavra, entao caminho de unidade COLADO -- alfanumerico grudado na letra de unidade, sem nada
    # entre os dois -- escapava das duas portas em arquivo versionado. Nao e forma teorica: e a
    # corrupcao que a auditoria dirigida mediu na saida de OCR, e a mesma forma passa calada num
    # arquivo de texto comum. A forma vai descrita e nao escrita: escreve-la aqui faria o portao
    # reprovar o proprio portao. As cenas executaveis ficam na bateria, no arquivo que tem permitido e
    # contagem exata para carrega-las, e la elas sao montadas de `chr()` -- alfabeto de medicao
    # escrito como literal atravessa shell, arquivo e captura e chega adulterado.
    #
    # O UNIVERSO DA MEDIDA, dito e nao implicito, porque medida sem universo declarado nao da para
    # conferir: as duas arvores -- a da BASE desta branch e a do HEAD desta rodada -- tem 210 arquivos
    # rastreados cada uma, e a varredura percorreu os 195 DE TEXTO. Os 15 de fora sao 14 `.png` e
    # 1 `.gz`, e essa divisao nao e lista deste comentario: ela e a particao que o repositorio ja
    # declara em `tests/test_sem_rotulo_literal.SUFIXOS_BINARIOS`, a mesma de que
    # `_universo_de_texto()` sai. `.svg` ENTRA no universo, por essa particao -- a primeira versao
    # desta medida o excluia, por uma lista de sufixos escrita a mao no script de medicao em vez de
    # derivada, e por isso contava 193 arquivos e uma linha nova a menos.
    #
    #   - tirar a ancora das DUAS alternativas de unidade (V1) faz o padrao pegar 155 LINHAS NOVAS,
    #     em 24 arquivos, medido no head final contra o padrao NOVO -- e a referencia mudou nesta
    #     rodada, entao o numero foi remedido e nao herdado. Dessas 155, 154 sao esquema de URL (a
    #     ultima letra do esquema ocupa o lugar da letra de unidade, e as duas barras depois dos
    #     dois-pontos sao a corrida), com 128 delas so no manifesto do npm. A 155a NAO e URL: e a
    #     propria cena da lacuna declarada da suite, isto e, a unica linha que V1 fecharia de verdade.
    #     Guarda que grita no legitimo acaba desligada, e e o principio que ja mantem `.venv` fora do
    #     padrao de cima.
    #   - devolver a classe MISTA (o conserto desta rodada) custa UMA linha nova, nas duas arvores, e
    #     essa linha custou UMA entrada no permitido. ISTO SUBSTITUI A FRASE QUE DIZIA QUE O APERTO
    #     ERA GRATUITO: ela afirmava que tirar a ancora so de uma das alternativas custava ZERO linha
    #     e que as 35 legitimas continuavam as mesmas 35 nos mesmos 10 arquivos, e com a corrida mista
    #     de volta isso ficou FALSO. O aperto deixou de ser gratuito: ele custa uma entrada
    #     ADJUDICADA, e o custo e de URL ESCAPADA e nao de URL -- dentro de um literal de regex do
    #     JavaScript, e pela mesma convencao em JSON, cada barra normal se escreve escapada e a
    #     corrida sai MISTA. Os numeros das tres arvores ficam nas colunas e no texto da lacuna, que
    #     os compoe; aqui fica o fato de que o custo existe.
    # Entao: corrida que contem barra invertida sem ancora (pega o colado e a mista), corrida pura de
    # barra normal COM ancora (protege a URL).
    #
    # O `{2,}` e a negativa antes do UNC continuam intactos, e as formas que eles existem para deixar
    # passar continuam passando -- `class C:`, classe de regex com escape dobrado, `.venv` e `..` com
    # barra dobrada, e as 12 formas legitimas que a auditoria dirigida cobrou. Das 24 cenas da
    # bateria, as 19 que ja existiam mantiveram o veredito byte a byte; as 5 que entraram sao as
    # cenas de corrida MISTA desta rodada -- as duas ordens sem cola, as duas ordens com cola, e a
    # corrida de comprimento 4 produzida por convencao de escape.
    #
    # O FURO QUE SOBRA, declarado POR CLASSE e com os dois eixos ditos, em vez de contado por
    # representante. EIXO DA COLA: a alternativa que contem barra invertida nao tem retrovisor nenhum,
    # entao para ela o byte anterior e irrelevante; quem parte esse eixo e a ancora da outra
    # alternativa, e a particao TOTAL dos 256 bytes mede onde -- os 63 bytes de palavra passam e os
    # outros 193 reprovam. Os 63 sao UMA classe indistinguivel ao veredito, e nao 63 casos. EIXO DO
    # SEPARADOR: cruzado com a cola ha TRES classes de corrida, e antes deste conserto DUAS escapavam
    # -- a pura de barra normal, que estava declarada, e a MISTA, que nao estava. Depois dele sobra
    # UMA: colado com corrida PURA de barra normal. Cena, motivo e condicao de saida em
    # `tests/test_identidade_auditoria.py::FORMAS_QUE_O_CAMINHO_ABSOLUTO_NAO_VE`, onde esta escrito
    # tambem por que a corrida mista NAO podia herdar a condicao de saida da vizinha.
    "caminho absoluto de unidade": re.compile(
        rb"[A-Za-z]:[\\/]*\\[\\/]*[A-Za-z0-9_.-]{2,}|"
        rb"\b[A-Za-z]:/+[A-Za-z0-9_.-]{2,}|"
        rb"(?<![\\A-Za-z0-9_.:-])\\{2,4}[A-Za-z0-9][A-Za-z0-9._-]{1,62}\\{1,2}[A-Za-z0-9]",
        re.I),
}

# ------------------------------------------------------------------------------------------------
# A PARTE DERIVADA, que o padrao congelado nao podia ter
# ------------------------------------------------------------------------------------------------
#
# O padrao acima prometia, nas duas portas, "nome de pasta de workspace, caminho de usuario E NOME DE
# MAQUINA". Nome de maquina nao estava nele: o nome desta maquina entrava em qualquer arquivo
# versionado e as duas portas passavam caladas, com a prosa afirmando o contrario. Promessa escrita
# apresentada como cobertura, sem pino -- a quinta repeticao dessa classe nesta serie, e desta vez
# dentro da guarda que existe exatamente para fecha-la.
#
# POR QUE DERIVADO, e nao acrescentado ao padrao congelado: escrever o nome da maquina (ou da pasta)
# num padrao seria COMETER o vazamento dentro da guarda que o proibe, e num repositorio que vai a
# publico. Entao o nome nunca e escrito em lugar nenhum -- ele e derivado de quem roda, a cada
# execucao, e so existe em memoria.
#
# O literal de nome de pasta saiu daqui pelo mesmo motivo: ele era o nome de uma pasta de
# workspace de uma maquina, escrito dentro do padrao que existe para manter esses nomes fora --
# e citar o literal, ainda que para explicar que saiu, e escreve-lo de novo. `orca[\/]+workspaces` fica,
# porque e generico e pega o caminho inteiro. O que o literal cobria sozinho -- nome NU de pasta --
# passa a ser coberto pela derivacao da pasta de trabalho, e o que sobra e furo declarado e medido em
# `tests/test_identidade_auditoria.py`.

# Nome curto ou comum faz a busca acusar o repositorio inteiro: uma maquina chamada `test` acharia
# `test` em toda parte. Entao nome generico demais NAO e procurado, e a verificacao se declara
# INAPLICAVEL naquela maquina nomeando o motivo -- em vez de acusar.
#
# A escolha entre "inaplicavel" e "acusa" e deliberada e esta presa por caso executavel: guarda que
# grita no legitimo acaba desligada, e esse e o principio que este repositorio ja aplicou ao deixar
# `.venv` fora do padrao congelado.
GENERICOS_DEMAIS = frozenset({
    "test", "tests", "dev", "pc", "localhost", "local", "user", "users", "home", "build", "runner",
    "server", "win", "windows", "mac", "macos", "linux", "node", "ci", "app", "data", "src", "main",
    "temp", "tmp", "admin", "desktop", "laptop", "work", "repo", "git", "python", "code", "sandbox",
})
MINIMO_DO_NOME = 6


def _primeiro_rotulo(valor: str | None) -> str:
    """O primeiro rotulo de um nome, sem dominio, em minusculas."""
    return (valor or "").split(".")[0].strip().lower()


def _procuravel(nome: str) -> tuple[str | None, str]:
    """O nome, se ele pode ser procurado na arvore sem acusar o legitimo. Senao (None, motivo)."""
    if not nome:
        return None, "nao foi possivel derivar o nome de quem roda a verificacao"
    if len(nome) < MINIMO_DO_NOME:
        return None, f"o nome derivado tem {len(nome)} caracteres, menos que o minimo de {MINIMO_DO_NOME}"
    if nome in GENERICOS_DEMAIS:
        return None, "o nome derivado esta na lista de nomes genericos demais para serem procurados"
    if not nome.replace("-", "").replace("_", "").isalnum():
        return None, "o nome derivado tem caractere que nao e letra, digito, hifen nem sublinhado"
    return nome, ""


def nome_da_maquina() -> tuple[str | None, str]:
    """O nome da maquina que roda a verificacao, derivado -- nunca listado. (nome, motivo)."""
    import platform
    import socket

    try:
        bruto = platform.node() or socket.gethostname()
    except OSError:
        return None, "o sistema nao devolveu o nome da maquina"
    return _procuravel(_primeiro_rotulo(bruto))


def nome_da_pasta_de_trabalho(raiz: Path) -> tuple[str | None, str]:
    """O nome da pasta onde o repositorio esta, derivado. (nome, motivo).

    INAPLICAVEL quando a pasta tem o nome do proprio repositorio, que e o caso do clone normal e da
    corrida do CI: ali o nome aparece LEGITIMAMENTE no README, no manifesto do npm e na URL do badge,
    e procura-lo acusaria o repositorio inteiro. Esse ramo e medido, nao suposto.
    """
    nome, motivo = _procuravel(_primeiro_rotulo(raiz.name))
    if nome is None:
        return None, motivo
    do_repositorio = _primeiro_rotulo(_nome_do_repositorio(raiz))
    if not do_repositorio:
        # Sem remoto nao ha com que comparar, e procurar o nome da pasta as cegas pode acusar o
        # repositorio inteiro (e o caso do clone cuja pasta tem o nome do projeto). Nao procurar e o
        # lado seguro: guarda que grita no legitimo acaba desligada.
        return None, "nao foi possivel derivar o nome do repositorio para comparar com o da pasta"
    if nome == do_repositorio:
        return None, "a pasta tem o nome do proprio repositorio, que aparece legitimamente em README, manifesto e URL"
    return nome, ""


def _nome_do_repositorio(raiz: Path) -> str:
    """O nome do repositorio, do remoto. Vazio quando nao ha remoto (clone local, worktree solta)."""
    try:
        saida = subprocess.run(["git", "remote", "get-url", "origin"], cwd=raiz,
                               capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return saida.stdout.strip().rstrip("/").removesuffix(".git").rpartition("/")[2] if saida.returncode == 0 else ""


def padroes_derivados(raiz: Path) -> dict[str, "re.Pattern[bytes]"]:
    r"""Os padroes derivados de quem roda, por rotulo. So os aplicaveis entram.

    Fronteira de palavra dos dois lados: sem ela, um nome de seis letras acharia qualquer palavra que
    o contivesse. A pasta de trabalho e procurada como SEGMENTO DE CAMINHO ou palavra isolada, que e
    a forma em que ela vaza (`...\pasta\...`, `pasta/`).
    """
    padroes: dict[str, re.Pattern[bytes]] = {}
    maquina, _ = nome_da_maquina()
    if maquina:
        padroes["nome de maquina"] = re.compile(rb"(?i)\b" + re.escape(maquina.encode("utf-8")) + rb"\b")
    pasta, _ = nome_da_pasta_de_trabalho(raiz)
    if pasta:
        padroes["pasta de workspace"] = re.compile(rb"(?i)\b" + re.escape(pasta.encode("utf-8")) + rb"\b")
    return padroes


def motivos_de_inaplicavel(raiz: Path) -> dict[str, str]:
    """Por rotulo derivado que NAO entrou, o motivo. Vazio quando todos entraram."""
    motivos = {}
    maquina, motivo_maquina = nome_da_maquina()
    if maquina is None:
        motivos["nome de maquina"] = motivo_maquina
    pasta, motivo_pasta = nome_da_pasta_de_trabalho(raiz)
    if pasta is None:
        motivos["pasta de workspace"] = motivo_pasta
    return motivos


# Os arquivos que podem carregar o padrao de caminho de maquina, e por que. Sem isto o padrao nao
# poderia ser escrito em lugar nenhum -- o portao reprovaria o proprio portao, que foi o que
# aconteceu ao tentar comitar esta regra.
#
# A mesma lista, com a CONTAGEM EXATA de linhas de cada arquivo, vive em
# `tests/test_identidade_auditoria.py::CAMINHO_DE_MAQUINA_DECLARADO`, e as duas sao conferidas uma
# contra a outra: aqui o portao diz QUAIS arquivos, la a suite diz QUANTAS linhas em cada um. Lista
# so aqui deixaria a contagem sem quem a prendesse; lista so la deixaria o commit impossivel.
CAMINHO_DE_MAQUINA_PERMITIDO = {
    # o definidor que MEDE as duas pontas do padrao (o que reprova e o que passa): varre-lo
    # procurando o que ele define reprovaria por definicao.
    #
    # Este arquivo saiu da lista nesta rodada: a unica linha dele que casava o padrao era o literal
    # de nome de pasta, que foi embora. O padrao congelado nao casa o proprio fonte -- `[A-Za-z]:`
    # e `orca[\/]+workspaces` escritos como regex nao sao caminhos --, entao o portao passou a se
    # varrer de verdade, sem permissao nenhuma.
    "tests/test_identidade_auditoria.py",
    # caminhos sinteticos do classificador de destino: o usuario "A" nao existe em maquina nenhuma,
    # e a tabela existe para medir que OneDrive, Dropbox e Box contam como nuvem e Toolbox nao.
    "tests/test_entregas.py",
    # o caminho da area de trabalho DENTRO do Windows Sandbox: a conta que o Sandbox cria sozinho em
    # qualquer maquina, nao usuario desta. O roteiro precisa do caminho literal para copiar o pacote.
    "scripts/teste_sandbox.ps1",
}

# Os arquivos que podem carregar CAMINHO ABSOLUTO DE UNIDADE ou CAMINHO DE REDE, e por que.
#
# PERMITIDO E POR ARQUIVO E NAO POR LINHA, e isto fica escrito e nao subentendido. Com a entrada,
# aquele arquivo INTEIRO deixa de ser varrido por este rotulo -- nao so a linha que motivou a
# entrada. O que segura a cobertura dentro dele e o PINO DE CONTAGEM da suite, e so ele: uma segunda
# ocorrencia naquele arquivo fica VERMELHA NOMEANDO O ARQUIVO, e e isso que sobra de guarda ali.
# Quem adjudica uma entrada nova esta aceitando exatamente essa troca, e a contagem presa e o que a
# torna aceitavel.
#
# Lista SEPARADA de proposito, e a separacao e o que impede que um permitido daqui reabra a forma
# vazada: um arquivo desta lista continua sendo varrido pelo padrao `caminho de maquina` nas entradas
# que NAO estao tambem em `CAMINHO_DE_MAQUINA_PERMITIDO`, e nessas as tres formas do padrao de cima
# continuam reprovando dentro dele. Nas da INTERSECAO nao: `scripts/teste_sandbox.ps1`,
# `tests/test_entregas.py` e `tests/test_identidade_auditoria.py` tambem estao em
# `CAMINHO_DE_MAQUINA_PERMITIDO`, e portanto sao cegas aos dois rotulos congelados. O que as prende
# esta no comentario do padrao, la em cima: os rotulos derivados, que nao tem permitido nenhum, e a
# contagem exata em dois inventarios.
#
# QUANTAS SAO DE CADA LADO NAO FICA ESCRITO AQUI. O numero e composto das duas listas no corpo de
# `tests/test_identidade_auditoria.py::test_o_permitido_do_caminho_absoluto_nao_reabre_a_forma_vazada`,
# que conta quantas entradas MEDIU e quantas PULOU e afirma as duas contra a particao das listas.
# Escrito aqui ele ja envelheceu quatro vezes.
#
# CADA ENTRADA FOI MEDIDA ANTES DE SER ESCRITA, rodando o padrao sobre a arvore inteira do head:
# todas adjudicadas uma a uma, nenhuma delas estrutura local de quem desenvolve.
#
# A CONTAGEM NAO MORA NESTE COMENTARIO, e a ausencia dela e deliberada. Ela vivia aqui como numero
# digitado e saiu errada TRES vezes seguidas, sempre com a coluna certa do lado. Na segunda falha da
# mesma correcao o que se revisa e o desenho: comentario de portao nao carrega contagem que vive
# medida em outro lugar. Quem quiser o numero le a coluna de
# `tests/test_identidade_auditoria.py::CAMINHO_ABSOLUTO_LEGITIMO`, que e quem o prende por arquivo, e
# o texto de `FURO_DO_NOME_NU_DE_PASTA`, logo abaixo dela, compoe o total DA PROPRIA coluna em vez de
# o repetir.
#
# A mesma lista, com a CONTAGEM EXATA de linhas de cada arquivo e o motivo de cada uma, vive em
# `tests/test_identidade_auditoria.py::CAMINHO_ABSOLUTO_LEGITIMO`, e as duas sao conferidas uma
# contra a outra -- aqui o portao diz QUAIS arquivos, la a suite diz QUANTAS linhas. Linha nova
# em qualquer um deles muda uma contagem e reprova nomeando o arquivo, que e o pino que torna um
# permitido por arquivo aceitavel.
CAMINHO_ABSOLUTO_PERMITIDO = {
    # a URL de LOOPBACK que o roteiro de ponta a ponta espera na saida do servidor, escrita
    # dentro de um literal de expressao regular do JavaScript: ali a convencao da linguagem manda
    # escapar cada barra normal, entao o esquema de URL chega ao padrao como letra colada mais
    # dois-pontos mais uma corrida MISTA de separadores. Nao e caminho de maquina nenhuma, e o
    # rotulo de cima nao a ve: ela nao passa por `Users` nem por `home`. Contagem presa em 1 na
    # coluna da suite.
    "frontend/e2e/jornada.mjs",
    "frontend/public/tutorial.html",
    "frontend/src/App.jsx",
    "scripts/build_portable.py",
    "scripts/teste_pacote_limpo.py",
    "scripts/teste_sandbox.ps1",
    "src/safe_analytics/exportacao.py",
    "tests/test_entregas.py",
    "tests/test_exportacao.py",
    "tests/test_identidade_auditoria.py",
    "tests/test_plataforma.py",
}

# Por rotulo de padrao, os arquivos que podem carrega-lo. Rotulo que nao esta aqui nao tem permitido
# nenhum, e e assim que a parte derivada e os padroes de segredo continuam valendo em todo arquivo.
PERMITIDOS_POR_PADRAO = {
    "caminho de maquina": CAMINHO_DE_MAQUINA_PERMITIDO,
    "caminho absoluto de unidade": CAMINHO_ABSOLUTO_PERMITIDO,
}


def check_path(path: str) -> str | None:
    pure = PurePosixPath(path)
    if pure.name == ".env" or pure.name.startswith(".env."):
        return "arquivo de credenciais"
    if pure.suffix.lower() in BLOCKED_EXT:
        return "formato de dados ou credencial"
    if any(part.lower() in BLOCKED_DIRS for part in pure.parts[:-1]):
        return "pasta de dados"
    return None


def check_content(content: bytes, path: str = "", raiz: Path | None = None) -> str | None:
    if len(content) > MAX_BYTES:
        return "arquivo maior que 1 MB"
    for label, pattern in SECRET_PATTERNS.items():
        if path in PERMITIDOS_POR_PADRAO.get(label, frozenset()):
            continue  # declarado acima, com motivo, e com a contagem presa pela suite
        if pattern.search(content):
            return label
    # E a parte DERIVADA, que nao cabe num padrao congelado porque escrever o nome seria cometer o
    # vazamento. Ela roda nas duas portas: aqui, por arquivo preparado, antes de o commit existir; e
    # sobre a arvore inteira na suite. Nenhum arquivo e permitido aqui: o nome da maquina e da pasta
    # de trabalho nao tem uso legitimo em arquivo versionado nenhum, nem nos definidores do padrao.
    for label, pattern in padroes_derivados(raiz or Path.cwd()).items():
        if pattern.search(content):
            return label
    return None


def main() -> int:
    names = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8").split("\0")
    problems = []
    for name in filter(None, names):
        reason = check_path(name)
        if reason is None:
            blob = subprocess.run(["git", "show", f":{name}"], check=True, capture_output=True).stdout
            reason = check_content(blob, name)
        if reason:
            problems.append((name, reason))
    if problems:
        print("Commit bloqueado para proteger dados sigilosos:", file=sys.stderr)
        for name, reason in problems:
            print(f"  {name}: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
