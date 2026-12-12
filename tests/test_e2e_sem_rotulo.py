"""O teste de tela nao pode guardar conhecimento de redacao em portugues.

Depois que o e2e passou a ser ancorado em `data-testid`, achar elemento ficou independente da
redacao. Afirmar valor ficou independente no passo 4 do roteiro de i18n, quando a identidade passou
a ser codigo: a tela expoe `data-situacao`, `data-status` e `data-decisao`, e o dossie traz `codigo`
em cada campo de enum. A regra que este arquivo guarda e que o e2e nao tenha um lado proprio da
comparacao: todo valor esperado vem bruto da API ou do proprio DOM. Mapa de rotulo dentro do e2e
esconderia a troca de rotulo por codigo em vez de deixa-la reprovar, e esconder e o defeito.

A divida inventariada do `"Conforme"` saiu daqui no mesmo commit que cumpriu a condicao de saida
escrita no codigo: `data-status` na tela e `parecer.checklist_codigo` no dossie. Agora a conta da
etapa `auditoria-ler` e feita por codigo e nao sobrou rotulo nenhum no e2e -- a lista de permitidos
foi fechada em vez de alargada.

Fronteira medida, nao suposta: o e2e pega transformacao de RENDERIZACAO (a tela mostrando diferente
do que a API devolveu) e e cego a renomeacao de IDENTIDADE (trocar o rotulo dentro da API move os
dois lados da comparacao juntos). Quem pega renomeacao e a guarda 1 deste arquivo, a de premissa.

Comentario nao e guarda: o cabecalho do jornada.mjs descreve a regra, e este arquivo e o que a torna
executavel. O mesmo vale para a varredura aqui dentro, e por isso ela tem canario e bateria.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from safe_analytics.rotulos_auditoria import ROTULOS
from rotulos_0_22 import ROTULOS_0_22

RAIZ = Path(__file__).resolve().parents[1]
JORNADA = RAIZ / "frontend" / "e2e" / "jornada.mjs"

# A unica fonte dos rotulos, desde o passo 4: o mapa. Antes eram tres modulos de logica, porque o
# rotulo vivia espalhado por eles; agora ele mora num lugar so, e acrescentar outro arquivo aqui
# apenas alargaria onde um rotulo pode "existir" sem deixar a guarda mais forte.
FONTES = ("rotulos_auditoria.py",)

# Canarios: literais que a varredura TEM DE achar no jornada.mjs de verdade.
#
# Existem para quebrar. A varredura le JavaScript com quatro regras simples, e JavaScript nao se
# parseia com quarenta linhas: basta uma construcao que ela nao conhece (uma regex com aspa dentro, por
# exemplo) para a paridade de aspas inverter e o resto do arquivo virar lixo, sem nenhum erro. Quando
# isso acontece, os literais depois do ponto de quebra somem, e uma guarda que so procura rotulo fica
# verde justamente porque parou de enxergar. Os canarios somem junto, e e isso que denuncia.
#
# Escolhidos espalhados do topo ate a cauda, porque a quebra pode comecar em qualquer ponto e so os
# canarios DEPOIS dela desaparecem. O ultimo esta nas ultimas 20 linhas, que e a janela silenciosa de
# hoje. Dois deles sao, de proposito, os casos que mais confundem varredura ingenua: `//` dentro de
# string e aspas de um tipo dentro do outro.
#
# O QUE OS CANARIOS NAO PEGAM, dito aqui para ninguem contar com o que nao existe: eles so acusam
# quebra que se PROPAGA ate eles. Uma regex com aspas em paridade par resincroniza dentro da propria
# linha - as janelas deslocadas abrem e fecham ali mesmo, a paridade volta ao normal e o resto do
# arquivo e lido certo -, entao os canarios continuam todos presentes e o piso nem se mexe. Um rotulo
# escrito NAQUELA linha fica invisivel e a guarda passa verde. Esta medido, nao e hipotese: a cena
# esta na bateria, com motivo esperado PASSA.
#
# MANUTENCAO: se algum destes literais sair do jornada.mjs, troque-o aqui no mesmo commit, por outro
# da mesma regiao do arquivo. Lista desatualizada reprova, e e para reprovar mesmo.
CANARIOS = (
    "node:child_process",        # primeiro import, topo do arquivo
    "http://127.0.0.1",          # `//` dentro de string
    '[data-testid="resposta"]',  # aspas duplas dentro de aspas simples
    "e2e-falha.png",             # ultimas 20 linhas
)

# Piso de literais lidos. Sinal secundario: desincronizacao as vezes funde literais e derruba a
# contagem. Folgado de proposito (o arquivo tem bem mais), para medir colapso, nao variacao normal.
MINIMO_DE_LITERAIS = 250


class Varredura(NamedTuple):
    """Literais lidos e se a leitura terminou num estado que JavaScript nao permite."""

    literais: list[tuple[int, str]]
    cega: bool


def varrer(texto: str) -> Varredura:
    """Le os literais de string do texto, fora de comentario, e diz se perdeu o fio.

    Varredura por caractere, e nao por regex, porque o arquivo tem `"http://127.0.0.1"` dentro de
    string e `'[data-testid="resposta"]'` com aspas de um tipo dentro do outro: regex ingenua
    confunde os dois casos.

    `cega` e o detector de desincronizacao, e ele nao tenta reconhecer regex nem nenhuma outra
    familia de token. Ele so nota que a leitura parou num estado impossivel em JavaScript valido:
    uma string que nunca fechou ate o fim do arquivo, ou uma string de aspa simples ou dupla com
    quebra de linha crua dentro.

    LIMITE, e nao cobertura: ha quebra que nao deixa nenhum dos dois rastros. Regex com aspas em
    paridade PAR resincroniza dentro da propria linha, entao nao sobra string aberta nem quebra de
    linha crua para `cega` notar, e nada se propaga para os canarios acusarem. Um rotulo escrito
    naquela linha passa. Isso nao e remendavel com um terceiro sinal: varredura de JavaScript em
    quarenta linhas de Python nao tokeniza a linguagem, e cada sinal novo so adia a familia seguinte.
    O que fecharia de verdade e um tokenizador de JavaScript, que nao se justifica aqui.

    Entao e isto que esta guarda e, e nada alem: rede contra ACIDENTE - alguem escreve um rotulo no
    e2e sem perceber -, nao barreira contra quem queira passar por ela de proposito. A cena que
    escapa esta inventariada na bateria com motivo esperado PASSA, para o limite ficar medido e nao
    descrito.
    """
    achados: list[tuple[int, str]] = []
    cega = False
    i, linha, fim = 0, 1, len(texto)
    while i < fim:
        atual = texto[i]
        se_segue = texto[i + 1:i + 2]
        if atual == "\n":
            linha += 1
            i += 1
        elif atual == "/" and se_segue == "/":
            while i < fim and texto[i] != "\n":
                i += 1
        elif atual == "/" and se_segue == "*":
            termino = texto.find("*/", i + 2)
            termino = fim if termino < 0 else termino + 2
            linha += texto.count("\n", i, termino)
            i = termino
        elif atual in "\"'`":
            aspas, abriu, comeco = atual, linha, i + 1
            i += 1
            fechou = False
            while i < fim:
                if texto[i] == "\\":
                    i += 2
                    continue
                if texto[i] == aspas:
                    fechou = True
                    break
                if texto[i] == "\n":
                    linha += 1
                i += 1
            conteudo = texto[comeco:min(i, fim)]
            achados.append((abriu, conteudo))
            if not fechou or (aspas != "`" and "\n" in conteudo):
                cega = True
            i += 1
        else:
            i += 1
    return Varredura(achados, cega)


def _palavra_inteira(rotulo: str, conteudo: str) -> bool:
    """`Alta` dentro de `Altamente` nao conta; `Alta` dentro de `Situacao: Alta` conta."""
    inicio = 0
    while True:
        posicao = conteudo.find(rotulo, inicio)
        if posicao < 0:
            return False
        antes = conteudo[posicao - 1] if posicao else ""
        depois = conteudo[posicao + len(rotulo):posicao + len(rotulo) + 1]
        if not (antes.isalnum() or antes == "_") and not (depois.isalnum() or depois == "_"):
            return True
        inicio = posicao + 1


# Os dois mecanismos pelos quais um texto reprova, e o terceiro estado, passar. Rotulo curto e
# estavel porque a bateria compara por ele; a frase fica no detalhe, so para a mensagem de erro.
CEGA = "cega"
ROTULO = "rotulo"
PASSA = ""


class Veredito(NamedTuple):
    """Por qual mecanismo o texto reprova (ou PASSA), e a frase que explica."""

    motivo: str
    detalhe: str


def guarda_reprova(texto: str, rotulos=ROTULOS_0_22) -> Veredito:
    """Diz QUAL dos dois mecanismos pega o texto, e nao so que algum pegou.

    Cegueira vem antes de rotulo achado, na MESMA ordem da guarda do arquivo de verdade, e e por
    isso que a ordem importa: varredura que perdeu o fio nao pode garantir nada sobre o texto, nem
    que o rotulo que ela achou seja o unico que estava la. Se este auxiliar decidisse com ordem
    propria, ele seria uma segunda implementacao da decisao, e a bateria passaria a provar o
    comportamento de uma funcao que nao existe em producao.
    """
    varredura = varrer(texto)
    if varredura.cega:
        return Veredito(CEGA, "a varredura parou num estado impossivel para JavaScript valido")
    achados = sorted({r for _, conteudo in varredura.literais for r in rotulos if _palavra_inteira(r, conteudo)})
    if achados:
        return Veredito(ROTULO, f"rotulo escrito no codigo: {achados}")
    return Veredito(PASSA, "")


# Bateria de falsificacao: entrada sintetica e o MOTIVO que a guarda tem de dar.
#
# A terceira coluna e o mecanismo esperado, e nao um booleano, porque teste que reprova pelo motivo
# errado conta como teste que nao reprova. A cena da primeira linha e a que o Auditor demonstrou
# passando verde com violacao presente: a aspa dentro da regex abre uma pseudo-string, a paridade do
# resto do arquivo inverte e o rotulo solto depois dela some da varredura. Guardado como booleano,
# bastava alguem mexer em varrer() e um caso passar a reprovar por outro mecanismo para a
# desincronizacao deixar de ser medida sem a tabela notar. Com o motivo escrito, isso fica vermelho.
#
# O veredito segue a ordem da guarda real: cegueira antes de rotulo achado. Entao as duas ordens da
# cena do Auditor dao CEGA, por motivos diferentes - numa o rotulo nem chega a ser lido, na outra e
# lido e mesmo assim nao vale, porque varredura sem fio nao garante que era o unico. Quem afirma
# ROTULO sao os casos que nao cegam.
#
# Os casos que DEVEM passar estao na tabela de proposito - bateria sem caso-que-passa so mede que a
# guarda sabe dizer nao.
LABEL = "Não apta"
BATERIA = (
    (
        "regex com aspa antes do rotulo (cena do Auditor)",
        'const s = x.replace(/["]/g, "");\nconst t = "Não apta";\n',
        CEGA,
    ),
    (
        # O rotulo TAMBEM e legivel aqui, porque vem antes da dessincronizacao. O veredito ser
        # cegueira e de proposito: a varredura perdeu o fio, e dai em diante ela nao pode afirmar
        # que aquele era o unico rotulo do texto. Nao e descuido na tabela.
        "regex com aspa depois do rotulo (mesma cena, ordem trocada)",
        'const t = "Não apta";\nconst s = x.replace(/["]/g, "");\n',
        CEGA,
    ),
    (
        "regex com barra escapada dentro",
        'const s = x.replace(/\\/["]/g, "");\nconst t = "Não apta";\n',
        CEGA,
    ),
    (
        "template com aspas dentro da interpolacao, e rotulo depois",
        'const a = `a ${x ? "y" : \'z\'} b`;\nconst t = "Não apta";\n',
        ROTULO,
    ),
    (
        "aspa escapada dentro da string, com o rotulo entre elas",
        'const t = "diz \\"Apta\\" aqui";\n',
        ROTULO,
    ),
    (
        "divisao que parece inicio de regex, e rotulo depois",
        'const a = b / c;\nconst s = "Não apta";\n',
        ROTULO,
    ),
    (
        "rotulo so em comentario de linha: documentacao, nao conhecimento do teste",
        '// a API devolve Não apta aqui\nconst t = "ok";\n',
        PASSA,
    ),
    (
        "rotulo so em comentario de bloco",
        '/* trata o caso Não apta */\nconst t = "ok";\n',
        PASSA,
    ),
    (
        # LACUNA DECLARADA: a cena que atravessa os dois sinais.
        # A regex tem aspas em paridade PAR e resincroniza dentro da propria linha: as janelas
        # deslocadas abrem e fecham ali mesmo, entao nao sobra string aberta para `cega` ver e nada
        # se propaga para os canarios sumirem. O rotulo no meio cai fora de qualquer literal e some.
        # Fica como PASSA de proposito, para o limite ser medido em vez de descrito: fechar isso
        # exigiria um tokenizador de JavaScript de verdade, e esta guarda e rede contra acidente, nao
        # contra adversario. Se um dia a varredura passar a pegar esta cena, este caso fica vermelho
        # e quem mudou atualiza aqui de proposito, sabendo o que ganhou.
        "regex com aspas em paridade par, resincronizando na linha: lacuna conhecida, NAO e detectado",
        'const s = x.replace(/["]/g, "Não apta").replace(/["]/g, "");\n',
        PASSA,
    ),
    (
        # LACUNA DECLARADA: inventariada, nao escondida.
        # Rotulo partido em concatenacao escapa da guarda. Fica assim de proposito: fechar isso
        # exigiria avaliar expressao, e quem parte um rotulo ao meio para passar pela guarda nao
        # errou, burlou - e burla se resolve em revisao, nao em regex. Classificado como
        # corrige-depois pelo dono junto com o rename parcial.
        "rotulo partido em concatenacao: lacuna conhecida, NAO e detectado",
        'const t = "Não " + "apta";\n',
        PASSA,
    ),
)


def test_varredura_de_literais_nao_fica_cega():
    """Cada cena tem de reprovar pelo mecanismo certo, e o que e legitimo tem de continuar passando."""
    nome_do_motivo = {CEGA: "cega", ROTULO: "rotulo", PASSA: "passa"}
    erros = []
    for nome, fonte, esperado in BATERIA:
        veredito = guarda_reprova(fonte)
        if veredito.motivo != esperado:
            erros.append(
                f"{nome}: esperado {nome_do_motivo[esperado]}, veio {nome_do_motivo[veredito.motivo]}"
                f"{f' ({veredito.detalhe})' if veredito.detalhe else ''} | fonte={fonte!r}"
            )
    assert not erros, (
        "a bateria mede o mecanismo, nao so o vermelho: reprovar pelo motivo errado conta como nao "
        "reprovar. Respostas fora do esperado:\n" + "\n".join(erros)
    )

    # Os dois mecanismos tem de estar exercitados, senao a tabela mediria um so.
    medidos = {esperado for _, _, esperado in BATERIA}
    assert {CEGA, ROTULO, PASSA} <= medidos, f"a bateria deixou de exercitar algum mecanismo: {medidos}"

    # O rotulo usado na bateria tem de ser um rotulo de verdade, senao os casos acima nao medem nada.
    assert LABEL in ROTULOS_0_22, f"{LABEL!r} saiu de ROTULOS_0_22 e a bateria ficou sem alvo"


def test_e2e_nao_guarda_rotulo_de_tela():
    # Caminho relativo na mensagem: caminho absoluto de maquina nao entra em saida de teste.
    assert JORNADA.is_file(), f"{JORNADA.relative_to(RAIZ).as_posix()} nao existe"
    texto = JORNADA.read_text(encoding="utf-8")
    varredura = varrer(texto)
    conteudos = [conteudo for _, conteudo in varredura.literais]

    # 0. CANARIO, antes de tudo: a varredura esta enxergando o arquivo inteiro?
    #    Esta guarda vem primeiro porque as tres seguintes dependem dela. Se a varredura perdeu o fio,
    #    elas ficam verdes por cegueira, que e o pior resultado possivel: silencio com violacao dentro.
    sumidos = [c for c in CANARIOS if c not in conteudos]
    assert not (varredura.cega or sumidos or len(conteudos) < MINIMO_DE_LITERAIS), (
        "A VARREDURA DESSINCRONIZOU: ela perdeu o fio do arquivo e as guardas abaixo podem estar CEGAS, "
        "ou seja, verdes sem terem olhado. Isto nao e 'literal nao encontrado': e a guarda inteira sem "
        "valor ate ser consertada.\n"
        f"  terminou em estado impossivel: {varredura.cega}\n"
        f"  canarios que sumiram: {sumidos}\n"
        f"  literais lidos: {len(conteudos)} (piso {MINIMO_DE_LITERAIS})\n"
        "Causa tipica: construcao nova no jornada.mjs que a varredura nao conhece, com aspa dentro "
        "(regex, por exemplo), invertendo a paridade de aspas dali em diante. Se o literal apenas saiu "
        "do e2e de proposito, troque o canario em CANARIOS no mesmo commit."
    )

    # 1. Premissa do conjunto congelado: cada entrada tem de ser VALOR DO MAPA de rotulos.
    #    Sem isto, a guarda 2 ficaria verde por vacuidade. E esta a guarda que pega renomeacao de
    #    identidade, que o e2e, por construcao, nao pega: renomear um rotulo no mapa move os dois
    #    lados da comparacao do e2e juntos, e so aqui a mudanca aparece.
    assert ROTULOS_0_22 == ROTULOS, (
        "o conjunto congelado e o mapa de rotulos divergiram.\n"
        f"  congelados que nao sao valor do mapa: {sorted(ROTULOS_0_22 - ROTULOS)}\n"
        f"  valores do mapa que nao estao congelados: {sorted(ROTULOS - ROTULOS_0_22)}\n"
        "Se um rotulo foi renomeado ou acrescentado de proposito, atualize tests/rotulos_0_22.py no "
        "mesmo commit, decidindo em vez de ver o teste ficar verde sozinho."
    )
    # E os rotulos tem de morar no modulo do mapa, como literal: e o que faz dele o unico lugar.
    fonte_do_mapa = (RAIZ / "src" / "safe_analytics" / FONTES[0]).read_text(encoding="utf-8")
    fora = sorted(r for r in ROTULOS_0_22 if f'"{r}"' not in fonte_do_mapa and f"'{r}'" not in fonte_do_mapa)
    assert not fora, f"rotulos que nao aparecem como literal em {FONTES[0]}: {fora}"

    # 2. Nenhum rotulo de exibicao escrito dentro do e2e. Sem excecao: a unica que havia saiu
    #    quando a tela passou a expor `data-status` e o dossie a trazer `parecer.checklist_codigo`,
    #    e a etapa `auditoria-ler` passou a contar por codigo.
    intrusos = [
        f"{JORNADA.name}:{linha}: {rotulo!r} em {conteudo[:80]!r}"
        for linha, conteudo in varredura.literais
        for rotulo in sorted(ROTULOS_0_22)
        if _palavra_inteira(rotulo, conteudo)
    ]
    assert not intrusos, (
        "o e2e passou a guardar rotulo de tela; o valor esperado tem de vir da API ou do DOM, e "
        "identidade se afirma por codigo (data-situacao, data-status, data-decisao):\n"
        + "\n".join(intrusos)
    )
