"""Nenhum rotulo de enum de auditoria escrito fora do mapa, e o que escapa esta inventariado.

O passo 4 do roteiro de i18n move a identidade do texto para o codigo. Isso so continua verdadeiro
se ninguem puder escrever `"Divergente"` de novo num `if` e o CI ficar verde. Esta varredura e a
guarda disso: ela le os literais de string de `src/safe_analytics` e `frontend/src` e reprova
quando um rotulo do mapa aparece fora do proprio mapa.

VARREDURA ESCRITA A MAO COMPRA CONFIANCA, e por isso ela vem com bateria de falsificacao na mesma
PR: tabela de casos sinteticos em que o resultado esperado e o MOTIVO, nao um booleano. Teste que
reprova pelo motivo errado conta como teste que nao reprova -- se um caso passar a reprovar por
cegueira em vez de por rotulo achado, a bateria tem de ficar vermelha, porque deixou de medir o que
dizia medir.

O QUE ESTA GUARDA NAO E, dito aqui para ninguem contar com o que nao existe. Ela e rede contra
ACIDENTE: alguem volta a escrever rotulo num `if` sem perceber. Ela NAO e barreira contra quem
queira passar por ela de proposito, e as cenas que escapam estao na bateria com motivo esperado
PASSA, uma por uma, em vez de uma frase dizendo que esta coberto. Varredura de Python e de
JavaScript em cem linhas nao tokeniza nenhuma das duas linguagens; cada sinal novo so adia a
familia seguinte, e o que fecharia de verdade sao dois tokenizadores de verdade, que nao se
justificam aqui.

AS TRES CATEGORIAS DE EXCECAO, e nenhuma e "deixa passar". Cada uma tem arquivo, linha,
justificativa e CONTAGEM, em `PERMITIDOS`. Uma ocorrencia a mais do que a contagem reprova nomeando
arquivo e linha, e quem escreveu tem de vir aqui classificar o uso novo:

  1. HOMONIMO: "Media", "Alta" e "Baixa" tambem sao media estatistica, cabecalho de coluna e
     relevancia de coluna no painel. Texto igual, coisa diferente. Sao nove ocorrencias.
  2. CHAVE GRAVADA: as chaves de `reprodutibilidade.contagem` e de `parecer.checklist` dentro do
     cofre. Nao sao rotulo: sao formato de arquivo, congelado porque o `sha256` do dossie prende a
     revisao do auditor.
  3. OUTRO ENUM: o `status` da conciliacao tem valores proprios e um deles se escreve igual a um
     rotulo de reproducao. Nao e enum do passo 4; e dos rotulos legados que o passo 6 converte.

MANUTENCAO: as linhas em `PERMITIDOS` sao conferidas uma a uma, e e de proposito que mexer nos
arquivos obrigue a atualizar a lista no mesmo commit. Lista desatualizada reprova, e e para reprovar
mesmo: e o que diferencia divida inventariada de divida escondida.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

from safe_analytics.rotulos_auditoria import RELEVANCIA, REPRODUCAO, ROTULOS, SEVERIDADE, SITUACAO

RAIZ = Path(__file__).resolve().parents[1]

# As duas raizes do produto.
RAIZES = ("src/safe_analytics", "frontend/src")

# O FURO DECLARADO, com contagem medida, e nao uma frase dizendo que as raizes cobrem tudo.
#
# Afirmacao mais larga que o medido e o defeito que ja bloqueou a PR #9 duas vezes, entao aqui vai o
# que esta FORA do alcance desta varredura, arquivo por arquivo, com quantos sao e se vao para o
# cliente. `test_o_furo_declarado_esta_medido` confere a contagem e confere que nenhum deles tem
# rotulo hoje -- o dia em que um tiver, o teste fica vermelho e a decisao e tomada na hora.
#
# Nenhuma destas linhas e "deixa passar": e divida com endereco. O caminho que sobra para pegar
# rotulo escrito nelas e a revisao de codigo.
FURO_DECLARADO = (
    ("launcher/*.cs", 2, "VAI PARA O CLIENTE (vira o SafeAnalytics.exe). Fora das raizes porque e C#, "
                         "e a varredura le Python e JavaScript. Hoje sem nenhum rotulo."),
    ("frontend/public/tutorial.html", 1, "VAI PARA O CLIENTE (tutorial aberto no navegador). HTML nao "
                                        "esta nas raizes. Hoje sem nenhum rotulo."),
    ("scripts/*.py", 10, "nao e entregue: ferramenta de desenvolvimento e de verificacao. Hoje sem "
                         "nenhum rotulo, e a busca adversarial mediu que rotulo escrito aqui escapa."),
    ("frontend/e2e/jornada.mjs", 1, "tem guarda propria, mais forte, em tests/test_e2e_sem_rotulo.py: "
                                    "la nenhum rotulo e permitido, nem um."),
)

# Os sufixos que a varredura LE, e a linguagem de cada um. Achado da busca adversarial: com a lista
# de padroes antiga (so .py, .js e .jsx), bastava escrever o rotulo num .ts ou num .mjs dentro de
# frontend/src para a varredura nem abrir o arquivo. Agora todo arquivo das raizes tem de cair numa
# das duas listas, e tipo novo reprova pedindo decisao -- nao passa calado.
SUFIXOS_LIDOS = {".py": "python", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
                 ".ts": "js", ".tsx": "js", ".json": "js"}
# Sufixos sem literal de string a ler. Declarados um por um, para tipo novo nao entrar por aqui.
SUFIXOS_SEM_LITERAL = {".css", ".html", ".svg", ".png", ".jpg", ".ico", ".gz", ".woff", ".woff2", ".ttf", ".map", ".md"}
# Saidas de compilacao que moram dentro de src/safe_analytics e nao sao fonte deste repositorio.
PASTAS_FORA = ("src/safe_analytics/web/", "src/safe_analytics/web_painel/", "/node_modules/", "__pycache__/")

# O unico arquivo onde rotulo PODE morar. Nao entra na varredura porque varrer o mapa de rotulos
# procurando rotulo reprovaria por definicao.
MAPA = "src/safe_analytics/rotulos_auditoria.py"

# Canarios: literais que a varredura TEM DE achar de verdade nos arquivos de verdade.
#
# Existem para quebrar. A leitura de literal e feita a mao, e uma construcao desconhecida com aspa
# dentro inverte a paridade dali em diante: os literais depois do ponto de quebra somem, e uma
# guarda que so procura rotulo fica VERDE justamente porque parou de enxergar. Os canarios somem
# junto, e e isso que denuncia. Escolhidos em arquivos diferentes e em regioes diferentes, porque a
# quebra pode comecar em qualquer ponto e so os canarios DEPOIS dela desaparecem.
# Dois por arquivo, um perto do topo e um na cauda, em quatro arquivos: a cauda e a janela
# silenciosa, porque so os canarios DEPOIS do ponto de quebra desaparecem. O ultimo da lista e, de
# proposito, o caso que mais confunde varredura ingenua: template literal com aspas duplas dentro.
CANARIOS = (
    ("src/safe_analytics/evidence.py", "epsilon2"),
    ("src/safe_analytics/evidence.py", "checklist_codigo"),
    ("src/safe_analytics/audit_checks.py", "Conformidade próxima"),
    ("src/safe_analytics/audit_checks.py", "Conciliado"),
    ("frontend/src/AuditPage.jsx", "./api.js"),
    ("frontend/src/AuditPage.jsx", "card empty"),
    ("frontend/src/App.jsx", "./LogoEditor.jsx"),
    ("frontend/src/App.jsx", "identidade"),
    ("frontend/src/AuditPage.jsx", "${(value * 100).toLocaleString(\"pt-BR\", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%"),
    # `.js` era o sufixo desprotegido: os oito canarios acima moram em `.py` e em `.jsx`, e o piso
    # de arquivos era sustentado pelos 51 `.py`. Com isso, declarar `.js` como sem literal apagava
    # cinco arquivos de producao da varredura e uma violacao gravada em `api.js` passava calada.
    ("frontend/src/api.js", "same-origin"),
    ("frontend/src/api.js", "/api/progresso/${token}"),
)
# Pisos folgados de proposito (os arquivos tem bem mais): medem colapso da leitura, nao variacao.
MINIMO_DE_ARQUIVOS = 40
MINIMO_DE_LITERAIS = 3000

# PISO POR SUFIXO, e e isto que fecha a porta que o Auditor mediu.
#
# O defeito: os nove canarios acima moram todos em `.py` e `.jsx`, e o piso de 40 arquivos e
# sustentado pelos 51 `.py`. Entao declarar `.js` em SUFIXOS_SEM_LITERAL apagava 5 arquivos de
# producao da varredura -- api.js, chartRules.js, malha.js, mapas.js, municipios.js -- e uma
# violacao gravada em `frontend/src/api.js` passava EM SILENCIO: `guarda_reprova` devolvia PASSA e o
# teste de classificacao ficava verde, porque o sufixo ESTAVA classificado. `.py` e `.jsx` estavam
# protegidos por acidente, nao por desenho.
#
# A regra agora: todo sufixo de SUFIXOS_LIDOS que exista nas raizes tem canario proprio e piso
# proprio. Sufixo lido que apareca em SUFIXOS_SEM_LITERAL reprova nomeando os arquivos que sairiam
# da varredura. Sufixo lido sem arquivo nenhum hoje (`.ts`, `.tsx`, `.mjs`, `.cjs`, `.json`) nao
# precisa de canario: ele nao apaga nada, e no dia em que ganhar arquivo o teste cobra o canario.
PISO_POR_SUFIXO = {".py": 2000, ".jsx": 400, ".js": 60}


class Ocorrencia(NamedTuple):
    arquivo: str
    linha: int
    rotulo: str


class Permitido(NamedTuple):
    """Uma excecao inventariada: arquivo, rotulo, as linhas exatas, a categoria e o porque."""

    arquivo: str
    rotulo: str
    linhas: tuple[int, ...]
    contagem: int
    categoria: str
    justificativa: str


HOMONIMO, CHAVE_GRAVADA, OUTRO_ENUM = "homonimo", "chave gravada", "outro enum"

# O inventario, e por que o texto esta escrito a mao aqui em vez de vir do mapa.
#
# Cada entrada descreve um TEXTO que existe num arquivo, e nao um rotulo. Os nove homonimos sao
# nome de funcao de agregacao, cabecalho de coluna e relevancia de coluna; as oito chaves gravadas
# sao formato de arquivo do cofre; os tres ultimos sao valor de outro enum. Nenhum dos vinte e
# rotulo de exibicao -- eles so se escrevem IGUAL a um rotulo, e e exatamente por isso que a
# varredura os encontra e eles precisam de justificativa.
#
# Se viessem do mapa, renomear um rotulo moveria em silencio o que o inventario cobre: a chave
# gravada no cofre continuaria "Divergente" no disco enquanto a entrada passaria a falar de outro
# texto. Escrito a mao, cada entrada continua falando do que esta no arquivo, e renomear rotulo nao
# mexe nela -- que e o comportamento certo, porque renomear rotulo nao mexe em nenhum dos vinte.
PERMITIDOS = (
    # 1. HOMONIMOS: nove ocorrencias, medidas, nao estimadas.
    Permitido("src/safe_analytics/analysis.py", "Média", (83,), 1, HOMONIMO,
              "homonimo: nome da funcao de agregacao do painel, nao severidade"),
    Permitido("src/safe_analytics/audit_report.py", "Média", (218,), 1, HOMONIMO,
              "homonimo: cabecalho da coluna da tabela descritiva do PDF"),
    Permitido("src/safe_analytics/evidence.py", "Média", (384,), 1, HOMONIMO,
              "homonimo: medida recomendada (Media ou Mediana), enum de outra coisa, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Média", (2149,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Alta", (2149,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Baixa", (2149,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/AuditPage.jsx", "Média", (232, 234), 2, HOMONIMO,
              "homonimo: cabecalho da coluna de media estatistica nas duas tabelas"),
    Permitido("frontend/src/Perguntas.jsx", "Média", (8,), 1, HOMONIMO,
              "homonimo: nome da funcao de agregacao oferecida na pergunta"),
    # 2. CHAVES GRAVADAS NO COFRE: duas linhas, oito literais, formato de arquivo congelado.
    Permitido("src/safe_analytics/evidence.py", "Reproduzido", (35,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Divergente", (35,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Fonte alterada", (35,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Com erro", (35,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Conforme", (36,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Atenção", (36,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Não conforme", (36,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Não aplicável", (36,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    # 3. OUTRO ENUM: o status da conciliacao, que o passo 6 converte junto com os rotulos legados.
    Permitido("src/safe_analytics/audit_checks.py", "Divergente", (147, 159, 163), 3, OUTRO_ENUM,
              "status da conciliacao: enum proprio, com valores Conciliado / Explicado por ... / Divergente"),
)

# Os tres mecanismos de reprovacao, e o quarto estado, passar. Rotulo curto e estavel porque a
# bateria compara por ele; a frase fica no detalhe, so para a mensagem de erro.
CEGA = "cega"
ROTULO = "rotulo"
HOMONIMO_ESTOURADO = "homonimo estourado"
PASSA = ""


class Varredura(NamedTuple):
    """Literais lidos, se a leitura terminou num estado impossivel, e quantos arquivos foram lidos."""

    literais: list[tuple[str, int, str]]
    cega: bool
    arquivos: int


class Veredito(NamedTuple):
    """Por qual mecanismo a varredura reprova (ou PASSA), e a frase que explica."""

    motivo: str
    detalhe: str


def _literais_de_python(texto: str) -> tuple[list[tuple[int, str]], bool]:
    """Literais de string do Python, fora de comentario e fora de docstring.

    Docstring e bloco com tres aspas contam como DOCUMENTACAO e nao sao lidos: rotulo citado em
    comentario ou em docstring e explicacao, nao decisao. O preco disso esta na bateria: rotulo
    escrito dentro de um bloco de tres aspas usado como DADO tambem escapa, e isso e lacuna
    declarada, nao cobertura.
    """
    achados: list[tuple[int, str]] = []
    cega = False
    i, linha, fim = 0, 1, len(texto)
    while i < fim:
        atual = texto[i]
        if atual == "\n":
            linha, i = linha + 1, i + 1
        elif atual == "#":
            while i < fim and texto[i] != "\n":
                i += 1
        elif texto[i:i + 3] in ('"""', "'''"):
            aspas = texto[i:i + 3]
            termino = texto.find(aspas, i + 3)
            if termino < 0:
                return achados, True
            linha += texto.count("\n", i, termino + 3)
            i = termino + 3
        elif atual in "\"'":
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
            if not fechou or "\n" in conteudo:
                cega = True
            i += 1
        else:
            i += 1
    return achados, cega


def _literais_de_js(texto: str) -> tuple[list[tuple[int, str]], bool]:
    """Literais de string do JavaScript, fora de comentario de linha e de bloco.

    Template literal E lido, e nao e documentacao: `` `Situacao: Divergente` `` decide tanto quanto
    uma aspa dupla. O que esta varredura nao faz e reconhecer expressao regular, e o preco disso
    tambem esta na bateria.
    """
    achados: list[tuple[int, str]] = []
    cega = False
    i, linha, fim = 0, 1, len(texto)
    while i < fim:
        atual, segue = texto[i], texto[i + 1:i + 2]
        if atual == "\n":
            linha, i = linha + 1, i + 1
        elif atual == "/" and segue == "/":
            while i < fim and texto[i] != "\n":
                i += 1
        elif atual == "/" and segue == "*":
            termino = texto.find("*/", i + 2)
            if termino < 0:
                # Comentario de bloco que nunca fecha engole o resto do arquivo sem deixar rastro:
                # os literais seguintes simplesmente nao existem e a guarda ficaria verde por nao
                # ter olhado. Achado da busca adversarial (cena A6), fechado aqui.
                return achados, True
            linha += texto.count("\n", i, termino + 2)
            i = termino + 2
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
    return achados, cega


def varrer(arquivos: dict[str, str]) -> Varredura:
    """Le os literais de cada arquivo, pela linguagem da extensao, e diz se perdeu o fio em algum."""
    literais: list[tuple[str, int, str]] = []
    cega = False
    for nome, texto in arquivos.items():
        leitor = _literais_de_python if SUFIXOS_LIDOS.get(Path(nome).suffix, "js") == "python" else _literais_de_js
        achados, perdeu = leitor(texto)
        literais += [(nome, linha, conteudo) for linha, conteudo in achados]
        cega = cega or perdeu
    return Varredura(literais, cega, len(arquivos))


def _literal_inteiro(rotulo: str, conteudo: str) -> bool:
    """O literal TODO e o rotulo, byte a byte: `"Divergente"` conta, `"Divergente ou pior"` nao.

    POR QUE INTEIRO, e nao rotulo em qualquer lugar dentro do literal: medido no repositorio, a
    regra mais larga acerta prosa, nao identidade. Procurando o rotulo como palavra dentro do
    literal, estes sete usos legitimos reprovavam -- `amostra.py:189` ("Atencao antes de ler o
    resultado: ..."), `audit_checks.py:260,269` ("Nao aplicavel: os valores nao cobrem...") e
    `App.jsx:707,722,1457,1626` ("Atencao:" como prefixo de aviso de outro enum de severidade).
    Guarda que grita em sete frases legitimas vira ruido e acaba desligada, e guarda desligada nao
    protege nada.

    O preco esta medido e declarado na bateria: rotulo DENTRO de um literal maior escapa. As cenas
    de identidade de verdade sao literal inteiro -- `== "Divergente"`, `{"Divergente": 0}`,
    `filter(p => p.status === "Divergente")` --, e e essas que esta guarda pega.
    """
    return conteudo == rotulo


def guarda_reprova(arquivos: dict[str, str], *, canarios=CANARIOS, piso_arquivos: int = MINIMO_DE_ARQUIVOS,
                   piso_literais: int = MINIMO_DE_LITERAIS, rotulos=ROTULOS, permitidos=PERMITIDOS) -> Veredito:
    """Diz QUAL dos tres mecanismos pega os arquivos, e nao so que algum pegou.

    A ORDEM e a da guarda de verdade, e importa: varredura que nao olhou nada (ou que perdeu o fio)
    nao pode garantir coisa nenhuma sobre os arquivos, nem que o rotulo que ela achou seja o unico
    que estava la. Depois vem rotulo fora do mapa, que e a razao de a guarda existir. Por ultimo vem
    o inventario de homonimos, que so tem sentido depois de se saber quais rotulos estao presentes.

    Esta funcao e a MESMA que o teste dos arquivos de verdade chama. Se a bateria decidisse com
    ordem propria, ela estaria provando o comportamento de uma funcao que nao existe em producao.
    """
    if not arquivos:
        return Veredito(CEGA, "a varredura nao recebeu arquivo nenhum para ler")
    varredura = varrer(arquivos)
    if varredura.cega:
        return Veredito(CEGA, "a leitura parou num estado impossivel para a linguagem do arquivo")
    if varredura.arquivos < piso_arquivos:
        return Veredito(CEGA, f"so {varredura.arquivos} arquivo(s) varrido(s), piso {piso_arquivos}")
    if len(varredura.literais) < piso_literais:
        return Veredito(CEGA, f"so {len(varredura.literais)} literal(is) lido(s), piso {piso_literais}")
    presentes = {(nome, conteudo) for nome, _, conteudo in varredura.literais}
    sumidos = [(nome, alvo) for nome, alvo in canarios if (nome, alvo) not in presentes]
    if sumidos:
        return Veredito(CEGA, f"canario(s) que a varredura devia achar e nao achou: {sumidos}")

    ocorrencias = [Ocorrencia(nome, linha, rotulo)
                   for nome, linha, conteudo in varredura.literais
                   for rotulo in sorted(rotulos) if _literal_inteiro(rotulo, conteudo)]
    inventario = {(item.arquivo, item.rotulo): item for item in permitidos}
    fora = [item for item in ocorrencias if (item.arquivo, item.rotulo) not in inventario]
    if fora:
        lista = "; ".join(f"{item.arquivo}:{item.linha} {item.rotulo!r}" for item in sorted(fora)[:10])
        return Veredito(ROTULO, f"rotulo de enum escrito fora do mapa: {lista}")

    # Toda ocorrencia tem de estar DENTRO do que a entrada declara. Uma linha a mais, ou a mesma
    # ocorrencia em outra linha porque o arquivo cresceu, reprova nomeando arquivo e linha.
    #
    # O contrario -- entrada que nao acha nada -- NAO reprova, e e de proposito: entrada sem uso
    # cobre zero ocorrencia, entao ela nao abre porta nenhuma. A falha so pode acontecer na direcao
    # segura, que e a ocorrencia descoberta. Se fosse igualdade exata, renomear um rotulo de
    # exibicao deixaria vermelho um inventario que fala de texto que nao e rotulo (chave gravada no
    # cofre, valor de outro enum) -- reprovaria o certo.
    estourados = []
    for chave, item in inventario.items():
        declaradas = set(item.linhas)
        achadas = sorted(o.linha for o in ocorrencias if (o.arquivo, o.rotulo) == chave)
        alem = sorted(set(achadas) - declaradas)
        if alem:
            estourados.append(f"{item.arquivo}:{','.join(str(n) for n in alem)} {item.rotulo!r}: declarado nas linhas "
                              f"{sorted(declaradas)} ({item.contagem} ocorrencia(s), {item.categoria}: {item.justificativa})")
        if len(achadas) > item.contagem:
            estourados.append(f"{item.arquivo} {item.rotulo!r}: {len(achadas)} ocorrencia(s) achada(s) e {item.contagem} declarada(s)")
    if estourados:
        return Veredito(HOMONIMO_ESTOURADO, "inventario de excecao fora da contagem: " + "; ".join(estourados))
    return Veredito(PASSA, "")


def _nas_raizes() -> list[str]:
    """Todo arquivo das raizes varridas, fora saida de compilacao, por caminho relativo."""
    nomes = []
    for pasta in RAIZES:
        for caminho in sorted((RAIZ / pasta).rglob("*")):
            if not caminho.is_file():
                continue
            nome = caminho.relative_to(RAIZ).as_posix()
            if not any(fora.strip("/") in nome for fora in PASTAS_FORA):
                nomes.append(nome)
    return nomes


def fontes_do_produto() -> dict[str, str]:
    """Os arquivos de verdade que a guarda le, por caminho relativo e em ordem estavel."""
    arquivos: dict[str, str] = {}
    for nome in _nas_raizes():
        if nome != MAPA and Path(nome).suffix in SUFIXOS_LIDOS:
            arquivos[nome] = (RAIZ / nome).read_text(encoding="utf-8")
    return arquivos


# Bateria de falsificacao: entrada sintetica e o MOTIVO que a guarda tem de dar.
#
# Nenhum rotulo esta escrito a mao nesta tabela: todos vem do mapa, interpolados. Assim este proprio
# arquivo nao tem rotulo literal dentro, e a bateria continua valendo quando um rotulo for renomeado.
#
# A terceira coluna e o mecanismo esperado, e nao um booleano, porque teste que reprova pelo motivo
# errado conta como teste que nao reprova.
DIVERGENTE = REPRODUCAO["divergente"]
NAO_APTA = SITUACAO["nao_apta"]
ALTA = RELEVANCIA["alta"]
BAIXA = RELEVANCIA["baixa"]
MEDIA = SEVERIDADE["media"]

# Um conjunto de arquivos sintetico que PASSA, usado como fundo dos casos: assim cada caso mede a
# cena que ele acrescenta, e nao a falta de arquivos.
def _fundo(extra: dict[str, str] | None = None) -> dict[str, str]:
    arquivos = {f"enchimento_{i:03d}.py": "\n".join(f'x = "literal {i}-{n}"' for n in range(80)) for i in range(50)}
    arquivos["canario.py"] = 'a = "canario"\n'
    arquivos.update(extra or {})
    return arquivos


FUNDO_CANARIOS = (("canario.py", "canario"),)
BATERIA = (
    (
        # Caso 1 do aceite, em tres formas: a falha mais provavel desta classe e a mais silenciosa.
        "nenhum arquivo: lista vazia",
        {},
        CEGA,
    ),
    (
        "nenhum arquivo: glob que nao casa nada (dicionario vazio depois de filtrar)",
        {},
        CEGA,
    ),
    (
        "poucos arquivos: caminho renomeado deixa a varredura com um arquivo so",
        {"sozinho.py": 'x = "nada"\n'},
        CEGA,
    ),
    (
        # Caso 2 do aceite: canario projetado. O piso de arquivos passa, o de literais passa, e o que
        # falha e o canario -- a varredura leu, mas nao esta lendo o que deveria.
        "canario ausente: a varredura le bastante, mas perdeu o arquivo que importa",
        {**{f"enchimento_{i:03d}.py": "\n".join(f'x = "literal {i}-{n}"' for n in range(80)) for i in range(50)}},
        CEGA,
    ),
    (
        "rotulo so em comentario de linha, em Python e em JavaScript: documentacao, nao decisao",
        _fundo({"doc.py": f"# a API devolve {DIVERGENTE} aqui\nx = 1\n",
                "doc.jsx": f"// trata o caso {NAO_APTA}\nconst t = 1;\n"}),
        PASSA,
    ),
    (
        "rotulo so em comentario de bloco e em docstring: documentacao, nao decisao",
        _fundo({"doc2.py": f'"""Explica o {DIVERGENTE} e o {NAO_APTA}."""\nx = 1\n',
                "doc2.jsx": f"/* trata o caso {NAO_APTA} */\nconst t = 1;\n"}),
        PASSA,
    ),
    (
        # Caso 4 do aceite: o prefixo `f` nao transforma literal em documentacao.
        "rotulo em f-string de Python",
        _fundo({"fstring.py": f'x = f"{DIVERGENTE}"\n'}),
        ROTULO,
    ),
    (
        "rotulo em template literal de JavaScript",
        _fundo({"template.jsx": f"const t = `{DIVERGENTE}`;\n"}),
        ROTULO,
    ),
    (
        # LACUNA DECLARADA, e o preco de comparar literal inteiro.
        # Rotulo dentro de um literal maior escapa. Fica assim porque a regra mais larga foi medida
        # no repositorio e acerta prosa, nao identidade: sete frases legitimas reprovavam (ver
        # _literal_inteiro). As cenas de identidade de verdade sao literal inteiro, e essas sao
        # pegas. Se um dia a varredura passar a pegar esta cena, este caso fica vermelho e quem
        # mudou atualiza aqui de proposito, sabendo que ganhou prosa junto.
        "rotulo dentro de um literal maior: lacuna conhecida, NAO e detectado",
        _fundo({"frase.py": f'x = f"situacao: {DIVERGENTE}"\ny = "{DIVERGENTE}, confira o painel"\n'}),
        PASSA,
    ),
    (
        "rotulo como chave de dicionario",
        _fundo({"chave.py": f'x = {{"{DIVERGENTE}": 0}}\n'}),
        ROTULO,
    ),
    (
        "rotulo como valor",
        _fundo({"valor.py": f'x = "{DIVERGENTE}"\n'}),
        ROTULO,
    ),
    (
        # Caso 6 do aceite: esta na tabela justamente para provar que PASSA.
        "rotulo como pedaco de palavra maior",
        _fundo({"pedaco.py": f'x = "{ALTA}mente"\ny = "{BAIXA}da"\nz = "{MEDIA}s"\n'}),
        PASSA,
    ),
    (
        # Caso 7 do aceite: LACUNA DECLARADA, com as cinco variacoes que a busca adversarial mediu.
        # A comparacao e exata, byte a byte: caixa diferente, acento retirado, espaco a mais, espaco
        # em volta e acento composto (NFD em vez de precomposto) escapam todos. Fica assim de
        # proposito: normalizar caixa e acento faria a guarda acertar tambem palavra comum de prosa
        # ("alta", "media", "baixa" aparecem em frase a toda hora, e ja ha sete frases legitimas
        # medidas em _literal_inteiro), e guarda que grita no legitimo acaba desligada. Se um dia a
        # varredura passar a pegar estas cenas, este caso fica vermelho e quem mudou atualiza aqui
        # de proposito, sabendo que ganhou prosa junto.
        "caixa, acento, espaco e acento composto: lacuna conhecida, NAO e detectado",
        _fundo({"caixa.py": f'a = "{NAO_APTA.upper()}"\nb = "Nao apta"\nc = "Nao  apta"\nd = " {DIVERGENTE} "\n'
                            'e = "Atenc\u0327a\u0303o"\n'}),
        PASSA,
    ),
    (
        # LACUNA DECLARADA, familia B/C da busca adversarial: o rotulo nunca existe como literal.
        # Bloco de tres aspas usado como DADO (e nao docstring), concatenacao implicita, escape
        # hexadecimal ou unicode no meio da palavra, juncao de lista, fatia de literal maior e
        # chr() de ponto de codigo. Fechar qualquer uma exigiria AVALIAR expressao, e quem monta um
        # rotulo em pedacos para passar pela guarda nao errou, burlou -- e burla se resolve em
        # revisao de codigo, nao em varredura.
        "rotulo montado em pedacos ou escapado: lacuna conhecida, NAO e detectado",
        _fundo({"montado.py": f'a = """{DIVERGENTE}"""\n'
                              'b = "Diver" "gente"\n'
                              'c = "Diver" + "gente"\n'
                              'd = "Diver\\x67ente"\n'
                              'e = "\\u0044ivergente"\n'
                              'f = "".join(["Diver", "gente"])\n'
                              'g = chr(68) + "ivergente"\n'}),
        PASSA,
    ),
    (
        # Achado da busca adversarial (cena A6), e FECHADO: comentario de bloco que nunca fecha
        # engolia o resto do arquivo sem deixar rastro nenhum. Num arquivo novo nao ha canario para
        # sumir, entao a guarda ficava verde por nao ter olhado -- a pior falha possivel. Agora a
        # leitura acusa cegueira. Este caso e o que impede a volta.
        "comentario de bloco que nunca fecha: a varredura acusa cegueira",
        _fundo({"aberto.jsx": f'/* abre e nao fecha\nconst t = "{DIVERGENTE}";\n'}),
        CEGA,
    ),
    (
        # Caso 8 do aceite, primeira metade: homonimo na contagem exata.
        "homonimo na contagem e na linha exatas",
        None,  # preenchido abaixo com os arquivos de verdade
        PASSA,
    ),
    (
        # Caso 8 do aceite, segunda metade: uma ocorrencia a mais, no mesmo arquivo declarado.
        "homonimo com uma ocorrencia alem da contagem declarada",
        None,  # preenchido abaixo com os arquivos de verdade, mais uma linha
        HOMONIMO_ESTOURADO,
    ),
    (
        # LACUNA DECLARADA, irma da do test_e2e_sem_rotulo: a cena que atravessa os dois sinais.
        # A expressao regular tem aspas em paridade PAR e ressincroniza dentro da propria linha: as
        # janelas deslocadas abrem e fecham ali mesmo, entao nao sobra string aberta para `cega` ver
        # e nada se propaga para os canarios sumirem. O rotulo no meio cai fora de qualquer literal.
        "expressao regular com aspas em paridade par: lacuna conhecida, NAO e detectado",
        _fundo({"regex.jsx": f'const s = x.replace(/["]/g, "{DIVERGENTE}").replace(/["]/g, "");\n'}),
        PASSA,
    ),
    (
        # Esta cena ESCAPA e por isso esta aqui: expressao regular com aspa impar antes do rotulo
        # inverte a paridade, o rotulo deixa de ser lido... mas a string aberta chega ao fim do
        # arquivo e `cega` nota. Entao o motivo e CEGA, nao ROTULO: a varredura nao garante nada
        # sobre o arquivo, e dizer "passou" ali seria mentira.
        "expressao regular com aspa impar antes do rotulo: a varredura acusa cegueira",
        _fundo({"impar.jsx": f'const s = x.replace(/["]/g, "");\nconst t = "{DIVERGENTE}";\n'}),
        CEGA,
    ),
    (
        "quebra de linha crua dentro de string de aspa simples: estado impossivel, acusa cegueira",
        _fundo({"crua.py": 'x = "comeca aqui\ne continua\n'}),
        CEGA,
    ),
)


def _bateria() -> tuple[tuple[str, dict, str, bool], ...]:
    """A tabela, com os dois casos de homonimo preenchidos com os arquivos DE VERDADE.

    A quarta coluna diz se o caso roda contra o produto real -- e so nesses dois que valem os
    canarios e o inventario de verdade. Os casos sinteticos rodam com inventario vazio, senao eles
    reprovariam por homonimo ausente em vez de medirem a cena que acrescentam.
    """
    reais = fontes_do_produto()
    alem = dict(reais)
    alvo = "frontend/src/Perguntas.jsx"
    alem[alvo] = alem[alvo] + f'\nconst extra = "{MEDIA}";\n'
    casos = []
    for nome, arquivos, esperado in BATERIA:
        real = arquivos is None
        if real:
            arquivos = alem if esperado == HOMONIMO_ESTOURADO else reais
        casos.append((nome, arquivos, esperado, real))
    return tuple(casos)


def test_bateria_de_falsificacao_da_varredura():
    """Cada cena tem de reprovar pelo mecanismo certo, e o que e legitimo tem de continuar passando."""
    nomes = {CEGA: "cega", ROTULO: "rotulo fora do mapa", HOMONIMO_ESTOURADO: "homonimo estourado", PASSA: "passa"}
    erros = []
    casos = _bateria()
    for nome, arquivos, esperado, real in casos:
        extras = {} if real else {"canarios": FUNDO_CANARIOS, "permitidos": ()}
        veredito = guarda_reprova(arquivos, **extras)
        if veredito.motivo != esperado:
            erros.append(f"{nome}: esperado {nomes[esperado]}, veio {nomes[veredito.motivo]}"
                         f"{f' ({veredito.detalhe[:200]})' if veredito.detalhe else ''}")
    assert not erros, (
        "a bateria mede o MECANISMO, nao so o vermelho: reprovar pelo motivo errado conta como nao "
        "reprovar. Respostas fora do esperado:\n" + "\n".join(erros)
    )
    medidos = {esperado for _, _, esperado, _ in casos}
    assert {CEGA, ROTULO, HOMONIMO_ESTOURADO, PASSA} == medidos, f"a bateria deixou de exercitar algum mecanismo: {medidos}"
    assert len(casos) >= 11, f"a bateria encolheu para {len(casos)} casos"


def test_nenhum_rotulo_de_enum_escrito_fora_do_mapa():
    """A guarda de verdade, sobre os arquivos de verdade."""
    arquivos = fontes_do_produto()
    veredito = guarda_reprova(arquivos)
    assert veredito.motivo == PASSA, (
        f"a varredura de rotulo reprovou por {veredito.motivo!r}: {veredito.detalhe}\n"
        "Identidade de auditoria e codigo. Se o uso novo for homonimo, chave gravada no cofre ou "
        "rotulo de outro enum, declare em PERMITIDOS com arquivo, linha, justificativa e contagem, "
        "no mesmo commit."
    )


def test_o_mapa_de_rotulos_fica_fora_da_varredura_e_so_ele():
    """O unico arquivo excluido e o mapa, e ele existe: exclusao que nao se mede alarga sozinha."""
    assert (RAIZ / MAPA).is_file(), f"{MAPA} nao existe e a exclusao ficaria sem sentido"
    arquivos = fontes_do_produto()
    assert MAPA not in arquivos
    assert len(arquivos) >= MINIMO_DE_ARQUIVOS, f"so {len(arquivos)} arquivo(s) na varredura"
    # E o mapa tem de ser onde os rotulos de verdade estao, senao a exclusao estaria escondendo nada.
    fonte = (RAIZ / MAPA).read_text(encoding="utf-8")
    fora = sorted(rotulo for rotulo in ROTULOS if f'"{rotulo}"' not in fonte)
    assert not fora, f"rotulos que nao estao no mapa: {fora}"

    # A exclusao so e segura enquanto o arquivo excluido for DADO. Se ele ganhar logica, passa a
    # haver um lugar no produto onde decisao por rotulo nao e varrida por ninguem -- e o mapa viraria
    # justamente o esconderijo que ele existe para acabar. Entao: nada de funcao, classe ou desvio.
    arvore = ast.parse(fonte)
    logica = [type(no).__name__ for no in ast.walk(arvore)
              if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.If, ast.For, ast.While, ast.IfExp, ast.Compare))]
    assert not logica, (
        f"{MAPA} ganhou logica ({sorted(set(logica))}), e ele e o unico arquivo que a varredura nao le. "
        "Mapa e so dado: quem precisa decidir decide no modulo que compara, nunca aqui."
    )


def _arquivos_por_sufixo() -> dict[str, list[str]]:
    por_sufixo: dict[str, list[str]] = {}
    for nome in _nas_raizes():
        por_sufixo.setdefault(Path(nome).suffix, []).append(nome)
    return por_sufixo


def test_todo_sufixo_lido_com_arquivo_nas_raizes_tem_canario_e_piso():
    """Canario por sufixo: sufixo sem canario proprio e porta aberta, e ela foi medida.

    Sem isto, declarar `.js` em SUFIXOS_SEM_LITERAL apagava 5 arquivos de producao da varredura e a
    violacao plantada passava calada, porque os canarios moravam todos em `.py` e `.jsx` e o piso de
    arquivos era sustentado pelos `.py`.
    """
    por_sufixo = _arquivos_por_sufixo()
    canario_por_sufixo: dict[str, int] = {}
    for nome, _ in CANARIOS:
        canario_por_sufixo[Path(nome).suffix] = canario_por_sufixo.get(Path(nome).suffix, 0) + 1

    sem_canario = sorted(sufixo for sufixo in SUFIXOS_LIDOS
                         if por_sufixo.get(sufixo) and not canario_por_sufixo.get(sufixo))
    assert not sem_canario, (
        f"sufixo lido com arquivo nas raizes e sem canario proprio: {sem_canario}. "
        f"Arquivos que sairiam da varredura sem ninguem notar: "
        f"{ {s: por_sufixo[s] for s in sem_canario} }. Acrescente um canario em CANARIOS para cada um."
    )
    sem_piso = sorted(sufixo for sufixo in SUFIXOS_LIDOS if por_sufixo.get(sufixo) and sufixo not in PISO_POR_SUFIXO)
    assert not sem_piso, f"sufixo lido com arquivo nas raizes e sem piso proprio: {sem_piso}"
    # E os pisos declarados tem de corresponder a sufixo que existe: piso orfao nao mede nada.
    orfaos = sorted(sufixo for sufixo in PISO_POR_SUFIXO if not por_sufixo.get(sufixo))
    assert not orfaos, f"piso declarado para sufixo que nao existe nas raizes: {orfaos}"


def test_as_duas_listas_de_sufixo_sao_coerentes_e_o_canario_protege_cada_uma():
    """A porta de escape fechada, e fechada pelo canario -- nao por contar aspas.

    O defeito media-se assim: `.js` declarado em `SUFIXOS_SEM_LITERAL` apagava cinco arquivos de
    producao da varredura e a violacao gravada em `frontend/src/api.js` passava em SILENCIO, porque
    o sufixo ESTAVA classificado e nenhum canario morava num `.js`.

    O que fecha nao e uma regra sobre "carregar literal" (CSS tem aspas e nao decide nada): e o
    canario. Com canario em `.js`, mover o sufixo para a lista errada tira o arquivo do canario da
    varredura, o canario some e `guarda_reprova` responde CEGA em vez de PASSA. Este teste prende a
    coerencia que faz isso funcionar; o caso 21 da bateria mede o resultado.
    """
    # Nenhum sufixo nas duas listas: a classificacao tem de ser uma decisao, nao duas.
    nas_duas = sorted(set(SUFIXOS_LIDOS) & SUFIXOS_SEM_LITERAL)
    assert not nas_duas, f"sufixo declarado nas duas listas: {nas_duas}"
    # Todo canario mora em sufixo LIDO: canario em sufixo nao lido nunca seria achado.
    fora = sorted({Path(nome).suffix for nome, _ in CANARIOS} - set(SUFIXOS_LIDOS))
    assert not fora, f"canario em sufixo que a varredura nao le: {fora}"
    # E todo sufixo com canario tem de ter arquivo de verdade nas raizes.
    por_sufixo = _arquivos_por_sufixo()
    vazios = sorted({Path(nome).suffix for nome, _ in CANARIOS} - set(por_sufixo))
    assert not vazios, f"canario em sufixo sem arquivo nas raizes: {vazios}"


def test_o_furo_declarado_esta_medido():
    """O alcance declarado e o alcance medido: cada furo com contagem, e nenhum com rotulo hoje."""
    assert FURO_DECLARADO, "o furo declarado nao pode ficar vazio sem revisar este teste"
    for padrao, quantos, motivo in FURO_DECLARADO:
        achados = sorted(c for c in RAIZ.glob(padrao) if c.is_file())
        assert len(achados) == quantos, (
            f"{padrao}: declarei {quantos} arquivo(s) e achei {len(achados)} "
            f"({[c.name for c in achados]}). Contagem de furo que nao fecha e afirmacao mais larga "
            "que o medido, que e o defeito que esta serie ja pagou duas vezes."
        )
        assert len(motivo) > 40, f"{padrao}: motivo curto demais"
        # E nenhum deles pode ter rotulo hoje. O dia em que tiver, a decisao vem na hora.
        for caminho in achados:
            try:
                texto = caminho.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            presentes = sorted(r for r in ROTULOS if f'"{r}"' in texto or f"'{r}'" in texto)
            assert not presentes, (
                f"{caminho.relative_to(RAIZ).as_posix()} esta no furo declarado e passou a ter "
                f"rotulo: {presentes}. O furo era 'hoje sem nenhum rotulo'; deixou de ser."
            )


def test_todo_tipo_de_arquivo_das_raizes_esta_classificado():
    """Tipo novo dentro das raizes nao pode passar sem ser lido nem sem ser declarado.

    Achado da busca adversarial: com a lista de padroes antiga bastava escrever o rotulo num `.ts`
    ou num `.mjs` dentro de `frontend/src` e a varredura nem abria o arquivo -- silencio, que e o
    pior resultado. Agora, sufixo que nao esteja em nenhuma das duas listas reprova aqui, e quem
    acrescentou o tipo decide se ele e lido ou se nao carrega literal.
    """
    nomes = _nas_raizes()
    assert len(nomes) >= MINIMO_DE_ARQUIVOS, f"so {len(nomes)} arquivo(s) nas raizes; a listagem pode estar cega"
    desconhecidos = sorted({Path(nome).suffix: nome for nome in nomes
                            if Path(nome).suffix not in SUFIXOS_LIDOS and Path(nome).suffix not in SUFIXOS_SEM_LITERAL}.items())
    assert not desconhecidos, (
        f"tipo de arquivo nao classificado dentro das raizes varridas: {desconhecidos}. Se o arquivo "
        "pode conter rotulo, acrescente o sufixo a SUFIXOS_LIDOS; se nao pode, a SUFIXOS_SEM_LITERAL. "
        "Deixar de fora e abrir uma porta em silencio."
    )
    lidos = fontes_do_produto()
    assert set(lidos) == {nome for nome in nomes if nome != MAPA and Path(nome).suffix in SUFIXOS_LIDOS}


def test_o_inventario_de_excecao_e_exato_e_justificado():
    """Excecao sem contagem e sem motivo e porta aberta; com os dois, e divida declarada."""
    assert len(PERMITIDOS) == 17, f"o inventario mudou de tamanho: {len(PERMITIDOS)} entradas"
    por_categoria = {}
    for item in PERMITIDOS:
        assert item.contagem == len(item.linhas), f"{item.arquivo} {item.rotulo!r}: contagem {item.contagem} e {len(item.linhas)} linha(s)"
        assert len(item.justificativa) > 20, f"{item.arquivo} {item.rotulo!r}: justificativa curta demais"
        por_categoria[item.categoria] = por_categoria.get(item.categoria, 0) + item.contagem
    assert por_categoria == {HOMONIMO: 9, CHAVE_GRAVADA: 8, OUTRO_ENUM: 3}, (
        f"as categorias do inventario mudaram de tamanho: {por_categoria}. Os nove homonimos de "
        "Media, Alta e Baixa foram medidos um por um; mudar o numero exige medir de novo."
    )
    chaves = [(item.arquivo, item.rotulo) for item in PERMITIDOS]
    assert len(chaves) == len(set(chaves)), f"entrada repetida no inventario: {chaves}"


def test_a_mensagem_de_falha_do_e2e_nao_mostra_nome_de_usuario():
    """Achado lateral do Auditor na PR #9: `scripts/e2e.py` imprimia caminho absoluto de maquina.

    Mesma classe que a saida do produto nao admite -- o terminal mostra contagem, nunca o caminho de
    quem rodou. A pasta de trabalho do e2e nasce dentro da pasta temporaria do sistema, e no Windows
    ela fica debaixo do perfil do usuario, entao o caminho absoluto levava o nome junto.
    """
    import tempfile

    from e2e import caminho_curto

    temporaria = Path(tempfile.gettempdir()).resolve()
    dentro = temporaria / "e2e-abc123" / "e2e-falha.png"
    assert caminho_curto(dentro) == "e2e-abc123/e2e-falha.png"
    assert str(temporaria) not in caminho_curto(dentro)
    # Fora da pasta temporaria sobra so o nome: nunca o caminho inteiro. O caminho de fora e montado
    # a partir da RAIZ do sistema, e nao do checkout: este proprio repositorio pode estar dentro da
    # pasta temporaria (e num worktree de prova ele esta), e nesse caso um caminho do checkout seria
    # "dentro" e o teste mediria o ramo errado.
    fora = Path(temporaria.anchor) / "fora-da-pasta-temporaria" / "e2e-falha.png"
    assert caminho_curto(fora) == "e2e-falha.png"
    # E a linha que imprime continua passando pelo encurtador, e nao pelo caminho cru.
    fonte = (RAIZ / "scripts" / "e2e.py").read_text(encoding="utf-8")
    impressoes = [linha.strip() for linha in fonte.splitlines() if "e2e-falha.png" in linha and "print(" in linha]
    assert impressoes and all("caminho_curto(" in linha for linha in impressoes), impressoes


def test_declarar_sufixo_de_producao_como_sem_literal_reprova():
    """Caso 21 da bateria: a porta de escape que o Auditor mediu, agora fechada e medida.

    Entrada: `.js` movido de `SUFIXOS_LIDOS` para `SUFIXOS_SEM_LITERAL`, e uma violacao gravada num
    arquivo `.js` de producao -- a cena exata do achado, em que `guarda_reprova` devolvia PASSA e o
    teste de classificacao ficava verde, porque o sufixo estava classificado.

    Motivo esperado: CEGA. Nao "rotulo": a varredura deixou de LER cinco arquivos de producao, e
    quando ela para de olhar a resposta honesta e "nao posso garantir nada", nunca "passou". E o
    canario em `.js` que produz esse motivo, e e por isso que ele existe.
    """
    reais = fontes_do_produto()
    alvo = "frontend/src/api.js"
    assert alvo in reais, "o arquivo do canario de .js saiu das raizes; conserte o canario"

    com_violacao = dict(reais)
    com_violacao[alvo] = reais[alvo] + f'\nexport const bloqueia = (p) => p.status === "{DIVERGENTE}";\n'
    assert guarda_reprova(com_violacao).motivo == ROTULO, "a violacao plantada em .js tem de ser pega"

    # Agora a porta: `.js` declarado como sem literal apaga os cinco arquivos da varredura.
    sem_js = {nome: texto for nome, texto in com_violacao.items() if not nome.endswith(".js")}
    apagados = sorted(set(com_violacao) - set(sem_js))
    assert len(apagados) == 5, f"esperava apagar 5 arquivos .js de producao, apaguei {apagados}"
    veredito = guarda_reprova(sem_js)
    assert veredito.motivo == CEGA, (
        f"declarar .js como sem literal deu motivo {veredito.motivo!r} em vez de cegueira. "
        f"Era isso que passava em silencio: {veredito.detalhe}"
    )
    assert "api.js" in veredito.detalhe, f"a cegueira tem de nomear o canario que sumiu: {veredito.detalhe}"


def test_mutacao_da_guarda_do_canario_por_sufixo():
    """Mutacao DA GUARDA: sem o canario em `.js`, a porta reabre -- e o teste do canario acusa.

    Guarda nova desta rodada vem com a mutacao que a derruba. Aqui a mutacao e tirar o canario de
    `.js` da lista: a guarda de canario-por-sufixo tem de ficar vermelha nomeando o sufixo, e a
    varredura tem de voltar a responder PASSA para a cena do achado -- que e a prova de que o
    canario e quem fecha a porta, e nao outra coisa.
    """
    reais = fontes_do_produto()
    alvo = "frontend/src/api.js"
    com_violacao = dict(reais)
    com_violacao[alvo] = reais[alvo] + f'\nexport const bloqueia = (p) => p.status === "{DIVERGENTE}";\n'
    sem_js = {nome: texto for nome, texto in com_violacao.items() if not nome.endswith(".js")}

    sem_canario_de_js = tuple(c for c in CANARIOS if not c[0].endswith(".js"))
    assert len(sem_canario_de_js) == len(CANARIOS) - 2, "a lista de canarios de .js mudou de tamanho"
    veredito = guarda_reprova(sem_js, canarios=sem_canario_de_js)
    assert veredito.motivo == PASSA, (
        "sem o canario de .js a varredura DEVERIA voltar a passar em silencio, e nao passou: "
        f"{veredito.motivo!r}. Se outro sinal passou a pegar a cena, otimo -- mas entao este teste "
        "precisa ser reescrito para medir o sinal novo, senao ele deixou de medir o canario."
    )
    # E a guarda que cobra canario por sufixo tem de apontar o dedo para `.js`.
    por_sufixo = _arquivos_por_sufixo()
    canario_por_sufixo = {Path(nome).suffix for nome, _ in sem_canario_de_js}
    sem_canario = sorted(s for s in SUFIXOS_LIDOS if por_sufixo.get(s) and s not in canario_por_sufixo)
    assert sem_canario == [".js"], f"a guarda de canario-por-sufixo deixou de nomear o sufixo: {sem_canario}"
