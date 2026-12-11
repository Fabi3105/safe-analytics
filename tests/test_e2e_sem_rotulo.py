"""O teste de tela nao pode guardar conhecimento de redacao em portugues.

Depois que o e2e passou a ser ancorado em `data-testid`, achar elemento ficou independente da
redacao. Afirmar valor nao ficou: enquanto a API devolver o rotulo em portugues como identidade
(`evidence.py:524,531,532`, e o ajuste em `evidence.py:596-603`), comparar a tela com a API e
comparar duas strings em portugues. A regra que resta, e que este arquivo guarda, e que o e2e nao
tenha um lado proprio dessa comparacao: todo valor esperado vem bruto da API ou do proprio DOM. Mapa
de rotulo dentro do e2e esconderia a troca de rotulo por codigo do passo 4 em vez de deixa-la
reprovar, e esconder e o defeito.

Fronteira medida, nao suposta: o e2e pega transformacao de RENDERIZACAO (a tela mostrando diferente
do que a API devolveu) e e cego a renomeacao de IDENTIDADE (trocar o rotulo dentro da API move os
dois lados da comparacao juntos). Quem pega renomeacao e a guarda 1 deste arquivo, a de premissa.

Comentario nao e guarda: o cabecalho do jornada.mjs descreve a regra, e este arquivo e o que a torna
executavel. O mesmo vale para a varredura aqui dentro, e por isso ela tem canario e bateria.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from rotulos_0_22 import ROTULOS_0_22

RAIZ = Path(__file__).resolve().parents[1]
JORNADA = RAIZ / "frontend" / "e2e" / "jornada.mjs"
FONTES = ("evidence.py", "audit_checks.py", "service.py")

# O unico rotulo que o e2e ainda escreve.
#
# Por que: hoje `checklist[].status` chega da API ja como o rotulo de exibicao, e a etapa
# `auditoria-ler` precisa contar quantos itens estao conformes para conferir o cartao da tela contra
# a API. Nao ha identidade estavel para contar por ela, entao o rotulo entra escrito, uma vez so.
#
# Condicao de saida: o passo 4 do roteiro de i18n acrescenta `codigo` aos enums; quando a tela expuser
# `data-status` e o dossie trouxer `parecer.checklist_codigo`, a contagem passa a ser por codigo e
# esta excecao sai junto com a linha. Qualquer segundo rotulo nao entra aqui sem decisao do dono.
PERMITIDO = "Conforme"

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
    quebra de linha crua dentro. Qualquer aspa perdida (numa regex, num caractere novo que ninguem
    previu) cai num dos dois. O que `cega` NAO cobre: quebra que mantenha a paridade par e nao
    atravesse linha. Essa fica para os canarios, que e por isso que eles sao a guarda primaria e
    `cega` e so o segundo sinal.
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


def guarda_reprova(texto: str, rotulos=ROTULOS_0_22) -> str:
    """Motivo de o texto nao passar na guarda, ou string vazia se passa.

    Reune os dois jeitos de reprovar, porque e assim que a guarda de verdade decide: ou a varredura
    perdeu o fio (e entao ela nao pode garantir nada), ou achou rotulo escrito no codigo.
    """
    varredura = varrer(texto)
    if varredura.cega:
        return "varredura cega"
    achados = sorted({r for _, conteudo in varredura.literais for r in rotulos if _palavra_inteira(r, conteudo)})
    return f"rotulo no codigo: {achados}" if achados else ""


# Bateria de falsificacao: entrada sintetica e o que a guarda tem de responder.
#
# A cena da primeira linha e a que o Auditor demonstrou passando verde com violacao presente: a aspa
# dentro da regex abre uma pseudo-string, a paridade do resto do arquivo inverte e o rotulo solto
# depois dela some da varredura. Ela entra aqui nas duas ordens, porque a ordem muda qual mecanismo
# pega: com a regex antes, quem pega e a desincronizacao; com a regex depois, o rotulo ainda e lido
# direto. Os casos que DEVEM passar estao na tabela de proposito - bateria sem caso-que-passa so
# mede que a guarda sabe dizer nao.
LABEL = "Não apta"
BATERIA = (
    (
        "regex com aspa antes do rotulo (cena do Auditor)",
        'const s = x.replace(/["]/g, "");\nconst t = "Não apta";\n',
        True,
    ),
    (
        "regex com aspa depois do rotulo (mesma cena, ordem trocada)",
        'const t = "Não apta";\nconst s = x.replace(/["]/g, "");\n',
        True,
    ),
    (
        "regex com barra escapada dentro",
        'const s = x.replace(/\\/["]/g, "");\nconst t = "Não apta";\n',
        True,
    ),
    (
        "template com aspas dentro da interpolacao, e rotulo depois",
        'const a = `a ${x ? "y" : \'z\'} b`;\nconst t = "Não apta";\n',
        True,
    ),
    (
        "aspa escapada dentro da string, com o rotulo entre elas",
        'const t = "diz \\"Apta\\" aqui";\n',
        True,
    ),
    (
        "divisao que parece inicio de regex, e rotulo depois",
        'const a = b / c;\nconst s = "Não apta";\n',
        True,
    ),
    (
        "rotulo so em comentario de linha: documentacao, nao conhecimento do teste",
        '// a API devolve Não apta aqui\nconst t = "ok";\n',
        False,
    ),
    (
        "rotulo so em comentario de bloco",
        '/* trata o caso Não apta */\nconst t = "ok";\n',
        False,
    ),
    (
        # LACUNA DECLARADA, irma do PERMITIDO: inventariada, nao escondida.
        # Rotulo partido em concatenacao escapa da guarda. Fica assim de proposito: fechar isso
        # exigiria avaliar expressao, e quem parte um rotulo ao meio para passar pela guarda nao
        # errou, burlou - e burla se resolve em revisao, nao em regex. Classificado como
        # corrige-depois pelo dono junto com o rename parcial.
        "rotulo partido em concatenacao: lacuna conhecida, NAO e detectado",
        'const t = "Não " + "apta";\n',
        False,
    ),
)


def test_varredura_de_literais_nao_fica_cega():
    """A varredura tem de reprovar as cenas que a cegavam, e continuar deixando passar o que e legitimo."""
    erros = []
    for nome, fonte, deve_reprovar in BATERIA:
        motivo = guarda_reprova(fonte)
        if bool(motivo) != deve_reprovar:
            esperado = "reprovar" if deve_reprovar else "passar"
            erros.append(f"{nome}: esperado {esperado}, veio {motivo or 'passou'} | fonte={fonte!r}")
    assert not erros, "a varredura respondeu errado a:\n" + "\n".join(erros)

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

    # 1. Premissa do conjunto congelado: ele tem de descrever os rotulos que o produto usa hoje.
    #    Sem isto, a guarda 2 ficaria verde por vacuidade. E esta a guarda que pega renomeacao de
    #    identidade, que o e2e, por construcao, nao pega.
    fontes = {nome: (RAIZ / "src" / "safe_analytics" / nome).read_text(encoding="utf-8") for nome in FONTES}
    ausentes = sorted(r for r in ROTULOS_0_22
                      if not any(f'"{r}"' in t or f"'{r}'" in t for t in fontes.values()))
    assert not ausentes, (
        "rotulos de ROTULOS_0_22 que nao existem mais como literal em "
        + ", ".join(FONTES)
        + f": {ausentes}. Se foram renomeados de proposito, atualize tests/rotulos_0_22.py no mesmo commit."
    )

    # 2. Nenhum rotulo de exibicao escrito dentro do e2e, exceto o permitido.
    intrusos = [
        f"{JORNADA.name}:{linha}: {rotulo!r} em {conteudo[:80]!r}"
        for linha, conteudo in varredura.literais
        for rotulo in sorted(ROTULOS_0_22)
        if rotulo != PERMITIDO and _palavra_inteira(rotulo, conteudo)
    ]
    assert not intrusos, (
        "o e2e passou a guardar rotulo de tela; o valor esperado tem de vir da API ou do DOM:\n"
        + "\n".join(intrusos)
    )

    # 3. A excecao e exatamente uma, numa linha so: divida inventariada, nao porta aberta.
    ocorrencias = [linha for linha, conteudo in varredura.literais if _palavra_inteira(PERMITIDO, conteudo)]
    assert len(ocorrencias) == 1, (
        f"{PERMITIDO!r} e a unica excecao e vale por uma ocorrencia so; achei {len(ocorrencias)} "
        f"nas linhas {sorted(set(ocorrencias))}. Precisando de outra, decida com o dono antes."
    )
