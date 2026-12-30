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
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

import pytest

# Um par nome="valor" dentro de uma tag, nas duas formas de aspa.
_PAR_DE_ATRIBUTO = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")

from safe_analytics import mensagens
from safe_analytics.rotulos_auditoria import RELEVANCIA, REPRODUCAO, ROTULOS, SEVERIDADE, SITUACAO

RAIZ = Path(__file__).resolve().parents[1]

# As duas raizes do produto.
# As duas portas por onde texto de um HTML chega aos olhos de quem usa o programa. Cada uma e
# exercitada por caso proprio na bateria, e cada canario declara de qual porta ele e: porta sem
# canario e sem caso fica aberta com a guarda verde, que e o defeito desta serie.
PORTA_DE_NO = "texto de no"
PORTA_DE_ATRIBUTO = "atributo exibido"
PORTAS_DO_HTML = (PORTA_DE_NO, PORTA_DE_ATRIBUTO)

# Atributos que o NAVEGADOR EXIBE ao usuario.
#
# LISTA A MAO, E DECLARADA COMO TAL. O HTML nao da como enumerar "o que o navegador mostra": nao ha
# universo de onde derivar isso, diferente dos sufixos (que saem do `git ls-files`) e dos enums (que
# saem do mapa). Entao esta lista NAO e completa e nao e apresentada como completa -- enumeracao
# apresentada como completa sem pino e exatamente o defeito que esta rodada fecha, e fechar numa
# camada para reabrir na de baixo nao vale.
#
# O que existe no lugar do pino: um caso de bateria por atributo desta lista, e
# `test_atributo_exibido_fora_da_lista_e_lacuna_declarada`, que MEDE a lacuna afirmando que um
# atributo exibido fora da lista (o `label` de <option>, que o navegador mostra) NAO e detectado
# hoje. Lacuna medida e divida com endereco; lista sem pino apresentada como completa e silencio.
ATRIBUTOS_EXIBIDOS = ("placeholder", "alt", "title", "aria-label", "value")

RAIZES = ("src/safe_analytics", "frontend/src")

# Arquivos varridos que ficam FORA das raizes, um por um. Os dois HTML de montagem vao para a tela
# do cliente -- sao copiados verbatim para `src/safe_analytics/web/` no empacotamento --, estao fora
# de `frontend/src` e nao estavam em lugar nenhum: nem varridos, nem no furo declarado. Rotulo num
# `<title>` deles chega a aba do navegador do cliente.
ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES = ("frontend/index.html", "frontend/painel.html")

# O FURO DECLARADO, com contagem medida, e nao uma frase dizendo que as raizes cobrem tudo.
#
# Afirmacao mais larga que o medido e o defeito que ja bloqueou a PR #9 duas vezes, entao aqui vai o
# que esta FORA do alcance desta varredura, arquivo por arquivo, com quantos sao e se vao para o
# cliente. `test_o_furo_declarado_esta_medido` confere a contagem e confere que nenhum deles tem
# rotulo hoje -- o dia em que um tiver, o teste fica vermelho e a decisao e tomada na hora.
#
# Nenhuma destas linhas e "deixa passar": e divida com endereco. O caminho que sobra para pegar
# rotulo escrito nelas e a revisao de codigo.
# O FURO DECLARADO. Cada entrada tem padrao, CONTAGEM, justificativa e CONDICAO DE SAIDA -- o passo
# que tira aquela linha daqui. Furo sem condicao de saida e divida escondida, e esta lista ja foi
# apresentada como "o que esta fora, arquivo por arquivo" sem nada que a mantivesse completa. A
# completude agora e verificada pela particao, abaixo, e nao prometida aqui.
FURO_DECLARADO = (
    ("launcher/*.cs", 2,
     "VAI PARA O CLIENTE (vira o SafeAnalytics.exe). Fora do alcance porque e C#, e a varredura le "
     "Python, JavaScript e HTML. Hoje sem nenhum rotulo.",
     "passo 6: quando o catalogo existir, o texto do launcher sai do fonte e a varredura passa a "
     "ler o catalogo em vez do .cs"),
    ("frontend/public/tutorial.html", 1,
     "VAI PARA O CLIENTE (tutorial aberto no navegador), e a varredura JA SABE ler HTML desde esta "
     "rodada. Fica no furo por decisao de escopo, nao por limite tecnico: o tutorial e "
     "deliberadamente so em portugues nesta rodada, com 13 imagens de tela em portugues, e varre-lo "
     "exigiria decidir agora o que fazer com o tutorial traduzido.",
     "passo 7: quando a traducao da interface entrar, o tutorial e traduzido junto e entra varrido"),
    ("scripts/*.py", 13,
     "nao e entregue ao cliente: ferramenta de desenvolvimento e de verificacao. Hoje sem nenhum "
     "rotulo, e a busca adversarial mediu que rotulo escrito aqui escapa. O 11o entrou na rodada 7: "
     "`pastas_locais.py`, que resolve pasta local por argumento ou variavel de ambiente para nenhum "
     "caminho de maquina morar em arquivo versionado. O 12o entrou na PR C: `revisao_do_catalogo.py`, "
     "que e FEITO de rotulo e de frase -- ele existe para pôr o texto dos dois catalogos lado a lado "
     "na tela do dono, e varre-lo acusaria exatamente o material que ele tem de mostrar. O 13o entrou "
     "na PR do instrumento de universo: `secao_de_idiomas.py`, que monta a secao do README sobre o que "
     "sai em ingles e por isso carrega o NOME PUBLICO de cada superficie.",
     "sem previsao: scripts nao vao para o cliente, e o caminho que cobre isto e a revisao de codigo"),
    ("frontend/e2e/jornada.mjs", 1,
     "tem guarda propria, MAIS FORTE, em tests/test_e2e_sem_rotulo.py: la nenhum rotulo e permitido, "
     "nem um, e a guarda de premissa pega rename nao declarado.",
     "nao sai: a guarda propria e mais forte do que esta varredura seria"),
    ("frontend/prova/*.mjs", 2,
     "o roteiro do ORACULO DE SAIDA da tela de auditoria. Ele nao vai para o cliente e nao escreve "
     "rotulo nenhum: o que ele faz e RENDERIZAR a tela e perguntar o que ela imprime -- e justamente a "
     "prova de que a tela nao imprime rotulo gravado. Varre-lo procurando rotulo entre aspas acusaria "
     "a sentinela sintetica dele, que existe para NAO poder aparecer. O SEGUNDO entrou na E2a do "
     "pos-passo 7: `oraculo_do_painel.mjs`, que faz pelo painel exportado o que o da tela faz pela "
     "tela de auditoria -- compila o `painel.jsx` com esbuild e o renderiza com react-dom/server para "
     "ler o texto que o painel IMPRIME, sem navegador (o CI exclui o e2e de proposito). Pelo mesmo "
     "motivo do primeiro, ele nao escreve rotulo nenhum.",
     "nao sai: o oraculo precisa nomear a sentinela que ele proibe"),
    ("tests/*.py", 91,
     "a propria suite: rotulo aqui e material de teste, e tests/rotulos_0_22.py e o conjunto "
     "congelado, que existe para SER uma lista de rotulos. Nao vai para o cliente. O 61o entrou na PR "
     "da analise por nivel: tests/test_frases_do_nivel.py, a grade verbatim dela -- ela e feita de "
     "frase congelada, que e exatamente o material que esta guarda nao pode varrer. O 62o entrou na PR "
     "do rotulo de coluna por idioma: tests/test_rotulos_por_idioma.py, que congela o portugues e o "
     "ingles de cada rotulo num literal -- ele e feito de rotulo, que e o motivo da familia estar aqui. O "
     "63o entrou na PR D: tests/test_texto_de_painel_por_idioma.py, que congela o titulo e a legenda de "
     "cada painel -- e titulo de painel carrega rotulo de coluna dentro, pelo mesmo motivo. O 64o "
     "entrou na PR do ANO: tests/test_ano_nao_agrupa.py, e ele fica aqui pela regra de familia -- o "
     "que ele congela e numero (as duas formas do ano), e nao rotulo nenhum. O 65o entrou no commit 1 "
     "da PR C: tests/test_vazamento_de_portugues.py, que e feito dos SEGMENTOS do catalogo portugues "
     "-- rotulo de coluna incluido -- porque e isso que ele procura dentro do ingles. O 66o entrou na "
     "mesma PR: tests/test_revisao_do_catalogo.py, que carrega rotulo de mes dos dois catalogos "
     "porque e deles que a varredura do ano tira os tokens. O 67o entrou na PR da postura de canal: "
     "tests/test_canal_do_banco.py, que fica aqui pela regra de familia -- o que ele congela e "
     "postura de canal e campo de contexto TLS, e nao rotulo de enum nenhum. Dois entraram na PR do "
     "INSTANTE CARIMBADO, os dois pela regra de familia e nenhum por rotulo: "
     "tests/test_relogio_do_produto.py congela codigo de apontamento (`datas_futuras`) e nome de "
     "forma de leitura de relogio, e tests/test_dependencia_do_entregavel.py congela nome de "
     "distribuicao e chave do dicionario de ambiente -- nenhum dos dois e rotulo de coluna nem de "
     "enum. Os DOZE da PR do instrumento de universo sao o caso mais forte desta familia: os seis "
     "`pinos_*.py` sao FEITOS de trecho de prosa em portugues -- eles declaram, literal por literal, o "
     "texto que cada superficie ainda deve --, e varre-los procurando rotulo entre aspas acusaria "
     "exatamente o inventario que eles existem para publicar. `inventario_de_texto.py` carrega as cenas "
     "plantadas da propria particao pelo mesmo motivo. O 82o entrou na PR do PERFIL REUSADO: "
     "tests/test_instante_do_perfil_reusado.py, que fica aqui pela regra de familia e congela o codigo "
     "de apontamento `datas_futuras` e nomes de CAMPO do perfil -- nenhum dos dois e rotulo de coluna "
     "nem de enum, e o arquivo nao vai para o cliente. Os TRES da E3a (mecanismo do dossie) entram pela mesma regra de familia: tests/ancora_do_dossie.py monta o pacote do sha de nascimento a partir dos blobs e nao escreve literal nenhum; tests/cenas_do_dossie.py e feito de ESTRUTURA sintetica de dossie, com rotulo de enum dentro (`Divergente`, `Conforme`) porque e assim que o cofre os grava; e tests/test_frases_do_dossie.py congela, por comparacao com a ancora, cada frase que o dossie grava -- ele e feito de frase, que e exatamente o material que esta guarda nao pode varrer. Nenhum dos tres vai para o cliente. O 86o entrou na E2a: "
     "tests/test_painel_html_por_idioma.py, a testemunha de SAIDA do painel exportado -- ela "
     "congela o cromo do painel em literal (`registros`, `dados de`, a frase da fotografia) "
     "para afirmar que o portugues nao mudou, e varre-la procurando rotulo acusaria exatamente "
     "esse material. Ela fica aqui pela mesma regra de familia dos outros oitenta e cinco. Os DOIS do ITEM 70 entram pela mesma regra de familia e nenhum por rotulo: "
     "tests/recorte_sem_campo_variavel.py so percorre estrutura, compara duas observacoes dela e "
     "troca ocorrencia de campo que varia por uma marca, sem literal de superficie nenhum; e "
     "tests/test_substring_sobre_campo_variavel.py carrega nome de FORMA de sorteio e de leitura de "
     "relogio do Python (`uuid.uuid4`, `secrets.token_hex`, `datetime.now`) e as cenas sinteticas da "
     "propria bateria de falsificacao escritas dentro -- nenhum dos dois e rotulo de coluna nem de "
     "enum, e nenhum vai para o cliente. Os DOIS do ITEM 69 (a gaveta CATALOGO e a homonimia) entram "
     "pela mesma regra e tambem nenhum por rotulo: tests/testemunhas_do_gemeo.py LE a propria suite "
     "com `ast` para achar quem mantem o catalogo e uma tabela do produto iguais -- ele nao escreve "
     "literal de superficie nenhum, e o que ele carrega sao nomes de no de `ast` e nomes de marca de "
     "varredura; e tests/test_homonimia_da_gaveta_catalogo.py carrega os NOMES dos casos que sustentam "
     "cada gemeo congelado e as contagens por lado, nunca o texto dos literais que ele classifica -- a "
     "cena plantada dele tira o texto do proprio catalogo em tempo de execucao, de proposito, para nao "
     "haver frase em portugues escrita aqui dentro. Nenhum dos dois vai para o cliente. O 91o entrou "
     "na E2b: tests/test_pacote_do_power_bi_por_idioma.py, a testemunha de SAIDA do pacote do Power "
     "BI -- ela congela as ancoras de bloco do LEIA-ME em portugues (`Conteudo`, `Como montar`, "
     "`Periodo das medidas: `) para afirmar que a leitura desce em cada bloco, e carrega os NOMES DE "
     "MEDIDA que a decisao 4 do dono mantem em portugues (`Faturamento`, `Clientes`, `Nota media`) "
     "porque e sobre eles que ela cobra a igualdade entre os dois idiomas. Varre-la procurando rotulo "
     "entre aspas acusaria exatamente esse material, e ela nao vai para o cliente.",
     "nao sai: o conjunto congelado tem de continuar existindo, e ele e feito de rotulo"),
    ("tests/*.cjs", 1,
     "o EXTRATOR DE LITERAIS DA TELA da PR do instrumento de universo. Ele nao vai para o cliente e "
     "nao escreve rotulo nenhum: o que ele faz e LER a arvore de JavaScript pelo `@babel/parser` -- o "
     "mesmo que compila a tela -- e imprimir cada literal com a linha e o papel estrutural. Varre-lo "
     "procurando rotulo acusaria os nomes de tipo de no do parser, que sao gramatica de terceiro.",
     "nao sai: instrumento de prova nao e entregue, e o caminho que cobre isto e a revisao de codigo"),
    ("tests/golden/*.txt", 54,
     "o golden dos QUARENTA E DOIS entregaveis (catorze ate a rodada 1 da auditoria da PR #13, quando "
     "os dez resumos executivos e os dois entregaveis da quinta base entraram; mais os quatro da sexta "
     "base; mais os doze resumos em `en-US` da PR C): e TEXTO DE DOCUMENTO, nao codigo, e nao vai para "
     "o cliente "
     "-- o que vai e o documento de que ele e copia. MEDIDO: ele nao carrega rotulo ENTRE ASPAS, que e "
     "a forma que esta guarda procura; o veredito aparece no texto corrido do dossie, sem aspa em "
     "volta. Os SEIS novos sao o golden do PAINEL HTML da E2a, um por base: eles nao sao texto de documento e sim o TEXTO DO DOM do painel renderizado, gravado do sha de nascimento, e entram nesta mesma familia porque sao copia do que o entregavel imprime -- nao codigo, e nao vao para o cliente. Os SEIS ultimos sao o golden do LEIA-ME do pacote do Power BI da E2b, um por base: eles sao copia byte a byte do arquivo de texto que o cliente abre dentro do zip, gravados do pacote que o sha de nascimento entrega, e MEDIDO -- eles tambem nao carregam rotulo entre aspas.",
     "nao sai: o golden e feito do texto que ele existe para prender"),
    (".gitattributes", 1,
     "fim de linha fixo para o golden do passo 5, para um CR solto vindo do documento nao virar quebra "
     "de linha no arquivo gravado. Nao e texto para leitor nenhum.",
     "nao sai: nao e texto para leitor nenhum"),
    ("tests/fixtures/*.json", 3,
     "o dossie congelado da 0.22 e a revisao congelada (DADO gravado, e os rotulos dentro deles sao o "
     "formato de arquivo que tests/test_cofre_dossie.py prende de proposito) mais os vetores da "
     "gramatica do catalogo de mensagens, que sao cena sintetica de teste -- medido: nenhum rotulo de "
     "enum dentro deles.",
     "nao sai: a fixture vale por ser byte a byte o que a 0.22 gravou, e o vetor por ser a cena"),
    ("*.md", 5,
     "documentacao do repositorio (README, CLAUDE, SECURITY, VALIDACAO, HASHES). Nao vai para o "
     "cliente. Medido: nenhum dos cinco tem rotulo entre aspas hoje; VALIDACAO.md tem a palavra "
     "'Alta' em prosa, que nao e literal e nao decide nada.",
     "nao sai: documentacao cita rotulo para explicar, e e isso que se quer dela"),
    ("brand/*.md", 1,
     "guia de marca: documentacao de design, nao vai para o cliente.",
     "nao sai: mesmo motivo da documentacao do repositorio"),
    ("brand/*.svg", 2,
     "os dois logotipos. SVG pode carregar <text>, e estes nao carregam: sao caminhos vetoriais.",
     "passo 7: se o logotipo ganhar texto, ele entra varrido junto com a traducao da interface"),
    ("frontend/src/styles.css", 1,
     "folha de estilo: `content:` de CSS pode mostrar texto, e esta nao usa nenhum. Fica no furo "
     "porque a varredura nao le CSS.",
     "passo 7: se a interface traduzida precisar de texto em CSS, o leitor de CSS entra com ela"),
    ("frontend/package.json", 1,
     "manifesto de dependencias do npm: nome de pacote e script, nunca texto de tela.",
     "nao sai: manifesto nao carrega texto para o leitor"),
    ("frontend/package-lock.json", 1,
     "travamento de versoes gerado pelo npm: nao e escrito a mao e nao carrega texto de tela.",
     "nao sai: arquivo gerado"),
    (".github/workflows/testes.yml", 1,
     "configuracao do CI: nome de passo, nunca texto de tela.",
     "nao sai: configuracao de CI nao vai para o cliente"),
    ("pyproject.toml", 1,
     "metadados do pacote: nome, versao e dependencias.",
     "nao sai: metadados nao carregam texto de tela"),
    ("scripts/teste_sandbox.ps1", 1,
     "roteiro de PowerShell do teste em Windows Sandbox: nao e entregue.",
     "sem previsao: mesmo motivo dos outros scripts"),
    (".gitignore", 1,
     "padroes de arquivo que o git ignora: nao e texto para leitor nenhum e nao vai para o cliente.",
     "nao sai: nao e texto para leitor nenhum"),
    (".githooks/pre-commit", 1,
     "gancho de commit: duas linhas de shell que chamam o guarda de commit. Nao vai para o cliente.",
     "nao sai: nao vai para o cliente"),
    ("LICENSE", 1,
     "a licenca MIT, em ingles, texto juridico que nao e texto de tela do programa.",
     "nao sai: licenca nao se traduz nem se varre por rotulo de enum"),
    # Os tres abaixo foram NOMEADOS pela particao quando ela entrou: eles nao estavam varridos nem
    # declarados, e ninguem sabia. E o mecanismo funcionando -- a lista a mao nao os teria achado.
    ("frontend/vite.config.js", 1,
     "configuracao de compilacao da interface: decide entrada, saida e plugins, e nada dela chega a "
     "tela. Esta fora de frontend/src de proposito.",
     "nao sai: configuracao de compilacao nao carrega texto para o leitor"),
    ("frontend/vite.painel.config.js", 1,
     "a mesma configuracao de compilacao, para o painel exportado: entrada, saida e plugins.",
     "nao sai: mesmo motivo"),
    ("src/safe_analytics/rotulos_auditoria.py", 1,
     "o MAPA de rotulos: uma das duas casas onde rotulo PODE morar, e varre-lo procurando rotulo reprovaria por "
     "definicao. A exclusao tem guarda propria -- test_o_mapa_de_rotulos_fica_fora_da_varredura_e_so_ele "
     "exige que ele contenha todos os 23 rotulos e que nao ganhe funcao, classe nem desvio.",
     "nao sai: o mapa continua sendo a tabela de IDENTIDADE, e as guardas de premissa do passo 4 "
     "dependem dela; o que o passo 6 moveu foi o TEXTO, para o catalogo"),
    ("src/safe_analytics/catalogo/*.json", 2,
     "o CATALOGO DE MENSAGENS: desde o passo 6 ele e a casa do TEXTO de exibicao, e varre-lo procurando "
     "rotulo reprovaria por definicao, como no mapa. A exclusao tem a mesma guarda propria, que exige "
     "que ele contenha os 23 rotulos, que continue sendo JSON valido e que o mapa e ele concordem -- "
     "esta ultima cobrada nos DOIS SENTIDOS em tests/test_catalogo_do_resumo.py.",
     "CONDICAO CUMPRIDA NA PR C: `en-US.json` entrou, a casa continuou sendo esta, e a guarda passou "
     "a valer por idioma -- o TEXTO portugues cobrado no catalogo portugues e a CHAVE cobrada em "
     "todos. Sai quando o texto de exibicao deixar de morar em catalogo, que nao esta previsto."),
)

# Os sufixos que a varredura LE, e a linguagem de cada um. Achado da busca adversarial: com a lista
# de padroes antiga (so .py, .js e .jsx), bastava escrever o rotulo num .ts ou num .mjs dentro de
# frontend/src para a varredura nem abrir o arquivo. Agora todo arquivo das raizes tem de cair numa
# das duas listas, e tipo novo reprova pedindo decisao -- nao passa calado.
SUFIXOS_LIDOS = {".py": "python", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
                 ".ts": "js", ".tsx": "js", ".json": "js", ".html": "html"}
# Sufixos que a varredura NAO le. Declarados um por um, para tipo novo nao entrar por aqui.
# `.html` saiu desta lista nesta rodada: ele passou a ser lido, pelas duas portas.
SUFIXOS_SEM_LITERAL = {".css", ".svg", ".png", ".jpg", ".ico", ".gz", ".woff", ".woff2", ".ttf", ".map", ".md",
                       ".yml", ".toml", ".ps1", ".cs", ".gitignore", ".txt", ""}

# Sufixos que NAO PODEM carregar literal visivel: formato binario, onde nao existe texto para um
# leitor achar. Declarados E CONTADOS, porque e esta lista que define o universo da particao: tudo o
# mais que o `git ls-files` enumera tem de estar varrido ou no furo declarado.
SUFIXOS_BINARIOS = {".png": 14, ".gz": 1}
# Saidas de compilacao que moram dentro de src/safe_analytics e nao sao fonte deste repositorio.
PASTAS_FORA = ("src/safe_analytics/web/", "src/safe_analytics/web_painel/", "/node_modules/", "__pycache__/")

# Os arquivos onde rotulo PODE morar. Nao entram na varredura porque varrer o mapa de rotulos
# procurando rotulo reprovaria por definicao.
MAPA = "src/safe_analytics/rotulos_auditoria.py"

# O SEGUNDO, desde o passo 6: o catalogo de mensagens. Ele nao e excecao nem homonimo -- ele e a nova
# CASA do texto de exibicao. `rotulos_auditoria.ENUMS` continua sendo a tabela congelada de IDENTIDADE
# (as guardas de premissa do passo 4 e o `GRAVADOS_0_22` dependem dela) e o TEXTO que o documento
# imprime passa a vir de `enum.<enum>.<codigo>`.
#
# DUAS CASAS E RISCO, e por isso ele e MEDIDO e nao prometido:
# `tests/test_catalogo_do_resumo.py::test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria`
# afirma a igualdade NOS DOIS SENTIDOS -- chave so no catalogo, chave so no mapa e texto diferente,
# as tres reprovam nomeando a chave. Se as duas divergirem, o passo 4 reprova pela premissa e o 6 pela
# igualdade. Isso e mais forte do que esta varredura: ela acharia o texto, a igualdade compara o
# conteudo.
#
# E ele continua sendo SO DADO, como o mapa: `test_o_mapa_de_rotulos_fica_fora_da_varredura_e_so_ele`
# cobra que nenhum dos dois ganhe logica.
# OS CATALOGOS, DERIVADOS DA PASTA E NAO ESCRITOS A MAO, e isso e conserto de um defeito que a
# chegada do `en-US` expos. Ate a PR C esta linha era `CATALOGO = ".../pt-BR.json"`, um nome so: no
# dia em que o segundo catalogo entrou na arvore, ele ficou FORA da exclusao e, com isso, dentro da
# varredura -- e a varredura procura rotulo entre aspas, que e exatamente o que um catalogo de texto
# contem por definicao. Quem pegou foi o caso de canario por sufixo, que acusou `.json` sem canario
# nomeando o arquivo novo; nenhuma lista a mao teria avisado.
#
# A pasta e a mesma que o produto le (`mensagens.PASTA_DOS_CATALOGOS`), entao catalogo de idioma novo
# entra na exclusao sozinho, e a guarda abaixo passa a cobra-lo tambem.
CATALOGOS = tuple(sorted(
    str(arquivo.relative_to(RAIZ)).replace("\\", "/")
    for arquivo in mensagens.PASTA_DOS_CATALOGOS.glob("*.json")))
FORA_DA_VARREDURA_DE_ROTULO = (MAPA, *CATALOGOS)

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
    # O canario da CAUDA de `audit_checks.py` trocou na E3a: `Conciliado` era rotulo de enum escrito
    # no sitio, e a E3a o trocou pela chave `dossie.conciliacao.status.conciliado`. O canario precisa
    # de um literal que EXISTA no arquivo, e na cauda dele -- a cauda e a janela silenciosa da
    # paridade de aspas --, entao ele passou a ser a evidencia do item de replicacao, que e DADO e
    # fica em portugues por decisao do dono (17/12).
    ("src/safe_analytics/audit_checks.py", "Sem achados replicáveis por este teste."),
    ("frontend/src/AuditPage.jsx", "./api.js"),
    ("frontend/src/AuditPage.jsx", "card empty"),
    ("frontend/src/App.jsx", "./LogoEditor.jsx"),
    ("frontend/src/App.jsx", "identidade"),
    ("frontend/src/AuditPage.jsx", "${AVISO_NAO_RECONHECIDO}: ${codigo ?? \"campo ausente\"}"),
    # `.js` era o sufixo desprotegido: os oito canarios acima moram em `.py` e em `.jsx`, e o piso
    # de arquivos era sustentado pelos 51 `.py`. Com isso, declarar `.js` como sem literal apagava
    # cinco arquivos de producao da varredura e uma violacao gravada em `api.js` passava calada.
    ("frontend/src/api.js", "same-origin"),
    ("frontend/src/api.js", "/api/progresso/${token}"),
)
# Canarios dos HTML varridos, COM A PORTA declarada. Porta sem canario e porta aberta com a guarda
# verde, entao a porta faz parte do canario -- nao basta "um canario neste arquivo".
#
# A porta 2 (atributo exibido) nao tem canario aqui porque nao ha o que ancorar: medido, os dois
# arquivos nao tem nenhum atributo exibido hoje. Isso NAO esta escrito como dado em lugar nenhum --
# `canarios_faltando` mede o arquivo no momento do teste e exige canario para toda porta que renda
# literal. No dia em que alguem escrever um `alt` ou um `title` nesses arquivos, a exigencia aparece
# sozinha e a guarda fica vermelha ate alguem escrever o canario.
CANARIOS_DE_HTML = (
    ("frontend/index.html", PORTA_DE_NO, "Safe Analytics"),
    ("frontend/painel.html", PORTA_DE_NO, "Painel"),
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
PISO_POR_SUFIXO = {".py": 2000, ".jsx": 400, ".js": 60, ".html": 2}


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
    Permitido("src/safe_analytics/audit_report.py", "Média", (304,), 1, HOMONIMO,
              "homonimo: cabecalho da coluna da tabela descritiva do PDF"),
    Permitido("src/safe_analytics/evidence.py", "Média", (480,), 1, HOMONIMO,
              "homonimo: medida recomendada (Media ou Mediana), enum de outra coisa, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Média", (2213,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Alta", (2213,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/App.jsx", "Baixa", (2213,), 1, HOMONIMO,
              "homonimo: relevancia de coluna por nota, enum so do frontend, catalogo do passo 6"),
    Permitido("frontend/src/AuditPage.jsx", "Média", (266, 268), 2, HOMONIMO,
              "homonimo: cabecalho da coluna de media estatistica nas duas tabelas"),
    Permitido("frontend/src/Perguntas.jsx", "Média", (8,), 1, HOMONIMO,
              "homonimo: nome da funcao de agregacao oferecida na pergunta"),
    # 2. CHAVES GRAVADAS NO COFRE: duas linhas, oito literais, formato de arquivo congelado.
    Permitido("src/safe_analytics/evidence.py", "Reproduzido", (37,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Divergente", (37,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Fonte alterada", (37,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Com erro", (37,), 1, CHAVE_GRAVADA,
              "chave de reprodutibilidade.contagem no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Conforme", (38,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Atenção", (38,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Não conforme", (38,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    Permitido("src/safe_analytics/evidence.py", "Não aplicável", (38,), 1, CHAVE_GRAVADA,
              "chave de parecer.checklist no cofre, congelada em 0.22"),
    # 3. OUTRO ENUM: NENHUM, desde a E3a -- e a ausencia e a noticia desta PR nesta tabela.
    #
    # Ate `84b2dd1` havia uma entrada aqui: as tres ocorrencias de `Divergente` em `audit_checks.py`,
    # que eram o status da conciliacao escrito no sitio. A E3a as trocou por
    # `dossie.conciliacao.status.*`, e com elas saiu tambem a comparacao `r["status"] == "Divergente"`
    # que CONTAVA as colunas divergentes -- um numero que decide dois itens criticos do checklist e que
    # passou a sair de `audit_checks.codigo_da_situacao`, por codigo.
    #
    # A CATEGORIA FICA DECLARADA mesmo vazia: ela e o terceiro motivo pelo qual um rotulo de enum pode
    # estar escrito no fonte, e apagar a categoria junto com a ultima entrada dela faria o proximo
    # rotulo de outro enum entrar sem nada para declarar.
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



def _literais_de_html(texto: str, portas=PORTAS_DO_HTML) -> tuple[list[tuple[int, str]], bool]:
    """O texto de um HTML que chega aos olhos do cliente, pelas duas portas.

    PORTA 1, texto de no: o que esta ENTRE tags -- incluindo o conteudo de `<title>` e de
    `<noscript>`, que nao e atributo e nao esta entre aspas. Era por aqui que o achado 6 entrava:
    rotulo escrito num `<title>` chega a aba do navegador do cliente, e um leitor que so olhasse
    valor entre aspas deixaria estes arquivos DENTRO do alcance e FORA da cena que motivou o achado.

    PORTA 2, atributo exibido: o valor de `placeholder`, `alt`, `title`, `aria-label` e `value`, que
    o navegador mostra. Atributo que o navegador NAO mostra (`href`, `src`, `content`, `id`, `type`)
    nao e lido: ele nao e texto para o leitor, e inclui-lo faria a guarda gritar em URL e em nome de
    arquivo -- guarda que grita no legitimo acaba desligada.

    LIMITE, e nao cobertura: o leitor nao e um parser de HTML. Comentario e documentacao e nao e
    lido; conteudo de `<script>` e de `<style>` entra como texto de no, o que da literal a mais e
    nunca a menos. `cega` nota tag que nunca fecha e aspas de atributo que nunca fecham.
    """
    achados: list[tuple[int, str]] = []
    cega = False
    i, linha, fim = 0, 1, len(texto)
    while i < fim:
        if texto.startswith("<!--", i):
            termino = texto.find("-->", i + 4)
            if termino < 0:
                return achados, True
            linha += texto.count("\n", i, termino + 3)
            i = termino + 3
        elif texto[i] == "<":
            termino = texto.find(">", i + 1)
            if termino < 0:
                return achados, True
            if PORTA_DE_ATRIBUTO in portas:
                dentro = texto[i + 1:termino]
                for nome, valor in _atributos(dentro):
                    if nome.lower() in ATRIBUTOS_EXIBIDOS:
                        achados.append((linha, valor))
            aspas_abertas = (texto.count('"', i, termino) % 2) or (texto.count("'", i, termino) % 2)
            cega = cega or bool(aspas_abertas)
            linha += texto.count("\n", i, termino + 1)
            i = termino + 1
        else:
            termino = texto.find("<", i)
            termino = fim if termino < 0 else termino
            bruto = texto[i:termino]
            if PORTA_DE_NO in portas and bruto.strip():
                achados.append((linha, bruto.strip()))
            linha += bruto.count("\n")
            i = termino
    return achados, cega


def _atributos(dentro: str) -> list[tuple[str, str]]:
    """Os pares nome-valor de uma tag, sem tentar ser um parser de HTML."""
    pares = []
    for nome, aspas_duplas, aspas_simples in _PAR_DE_ATRIBUTO.findall(dentro):
        pares.append((nome, aspas_duplas or aspas_simples))
    return pares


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
        leitor = {"python": _literais_de_python, "html": _literais_de_html}.get(
        SUFIXOS_LIDOS.get(Path(nome).suffix, "js"), _literais_de_js)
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
    # Canario de HTML tem porta, e ele e conferido NA PORTA: achar o literal pela outra porta nao
    # prova que esta porta esta lendo.
    for nome, porta, alvo in CANARIOS_DE_HTML:
        if nome not in arquivos:
            continue
        achados, _ = _literais_de_html(arquivos[nome], portas=(porta,))
        if alvo not in [conteudo for _, conteudo in achados]:
            sumidos.append((nome, f"{alvo} (porta {porta})"))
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
        if nome not in FORA_DA_VARREDURA_DE_ROTULO and Path(nome).suffix in SUFIXOS_LIDOS:
            arquivos[nome] = (RAIZ / nome).read_text(encoding="utf-8")
    for nome in ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES:
        arquivos[nome] = (RAIZ / nome).read_text(encoding="utf-8")
    return arquivos


def _universo() -> list[str]:
    """Todo arquivo VERSIONADO, enumerado pelo proprio git.

    O universo nao pode ser outra lista a mao um nivel acima -- seria mudar o defeito de lugar. Ele
    sai de `git ls-files`, que se enumera sozinho e cresce com o repositorio: arquivo novo entra no
    universo sem ninguem lembrar de acrescenta-lo, e a particao passa a cobra-lo no mesmo instante.
    """
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True)
    return sorted(nome for nome in saida.stdout.decode("utf-8").split("\0") if nome)


def _arquivos_do_furo() -> dict[str, str]:
    """Os arquivos que cada padrao do furo declarado cobre, por caminho relativo."""
    cobertos: dict[str, str] = {}
    for padrao, _, _, _ in FURO_DECLARADO:
        for caminho in RAIZ.glob(padrao):
            if caminho.is_file():
                cobertos[caminho.relative_to(RAIZ).as_posix()] = padrao
    return cobertos


def canarios_faltando(arquivos: dict[str, str], canarios=CANARIOS_DE_HTML) -> list[str]:
    """Para cada HTML varrido e cada porta, exige canario SE aquela porta rende literal.

    O ramo e MEDIDO aqui, a partir do arquivo, e nao decidido por uma linha escrita em tabela: a
    varredura le o arquivo com so aquela porta ligada e pergunta se saiu algo. Dado escrito por
    arquivo ("este nao tem atributo exibido") voltaria a ser lista a mao, e continuaria dizendo que
    nao tem no dia em que alguem escrevesse o atributo.

    E a MESMA funcao que o teste dos arquivos de verdade e a bateria chamam, com conjuntos
    diferentes: bateria com regra propria prova o comportamento de uma guarda que nao existe.
    """
    declarados = {(arquivo, porta) for arquivo, porta, _ in canarios}
    faltando = []
    for nome, texto in sorted(arquivos.items()):
        if Path(nome).suffix != ".html":
            continue
        for porta in PORTAS_DO_HTML:
            achados, _ = _literais_de_html(texto, portas=(porta,))
            if achados and (nome, porta) not in declarados:
                faltando.append(f"{nome}: a porta {porta!r} rende {len(achados)} literal(is) e nao tem canario")
    return faltando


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
    """Os DOIS arquivos excluidos existem, carregam os rotulos de verdade e sao SO DADO.

    Exclusao que nao se mede alarga sozinha. Desde o passo 6 sao dois: o mapa de identidade
    (`rotulos_auditoria.py`) e o catalogo de mensagens, que e a casa do TEXTO. Os dois sao conferidos
    aqui pelos mesmos tres eixos -- existe, tem os rotulos, nao tem logica --, e a igualdade entre
    eles e cobrada em `tests/test_catalogo_do_resumo.py`, nos dois sentidos.
    """
    for nome in FORA_DA_VARREDURA_DE_ROTULO:
        assert (RAIZ / nome).is_file(), f"{nome} nao existe e a exclusao ficaria sem sentido"
    arquivos = fontes_do_produto()
    for nome in FORA_DA_VARREDURA_DE_ROTULO:
        assert nome not in arquivos
    assert len(arquivos) >= MINIMO_DE_ARQUIVOS, f"so {len(arquivos)} arquivo(s) na varredura"
    # E os dois tem de ser onde os rotulos de verdade estao, senao a exclusao estaria escondendo nada.
    fonte = (RAIZ / MAPA).read_text(encoding="utf-8")
    fora = sorted(rotulo for rotulo in ROTULOS if f'"{rotulo}"' not in fonte)
    assert not fora, f"rotulos que nao estao no mapa: {fora}"
    # A GUARDA PASSA A VALER POR IDIOMA, que e a condicao de saida que a PR B escreveu nesta mesma
    # entrada -- e ela se parte em duas metades, porque as duas medem coisas diferentes:
    #
    #   - O TEXTO portugues dos rotulos esta no catalogo PORTUGUES, e so la. Cobrar o texto portugues
    #     do `en-US.json` seria exigir que a traducao nao traduzisse, que e o avesso do que esta PR
    #     faz; o ingles dos mesmos rotulos e cobrado contra `rotulos_auditoria.ENUMS` nos dois
    #     sentidos em `tests/test_catalogo_do_resumo.py`, que e onde essa prova mora.
    #   - A CHAVE esta em TODOS, e e ela que torna a exclusao honesta: catalogo excluido da varredura
    #     precisa mesmo ser onde rotulo mora. Um `en-US.json` sem as chaves de rotulo estaria fora da
    #     varredura sem ter o que esconder, e a exclusao viraria carta branca.
    assert CATALOGOS, "nenhum catalogo na pasta: a exclusao ficaria sem sentido"
    conteudo_dos_catalogos = {nome: (RAIZ / nome).read_text(encoding="utf-8") for nome in CATALOGOS}
    do_padrao = f"{mensagens.PASTA_DOS_CATALOGOS.name}/{mensagens.IDIOMA_PADRAO}.json"
    portugues = [nome for nome in CATALOGOS if nome.endswith(do_padrao)]
    assert len(portugues) == 1, f"nao achei o catalogo padrao entre {CATALOGOS}"
    fora = sorted(rotulo for rotulo in ROTULOS
                  if f'"{rotulo}"' not in conteudo_dos_catalogos[portugues[0]])
    assert not fora, f"rotulos que nao estao em {portugues[0]}: {fora}"
    chaves_de_rotulo = sorted(
        chave for chave in mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
        if chave.startswith("enum."))
    assert chaves_de_rotulo, "nenhuma chave `enum.*` no catalogo: a cobranca abaixo nao mede nada"
    for nome, conteudo in conteudo_dos_catalogos.items():
        sem_chave = sorted(chave for chave in chaves_de_rotulo if f'"{chave}"' not in conteudo)
        assert not sem_chave, (
            f"{nome} nao tem {len(sem_chave)} chave(s) de rotulo ({sem_chave[:3]}...): ele esta "
            "excluido da varredura sem ser onde rotulo mora")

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
    # O catalogo e JSON: ele nao TEM como ganhar logica, e e por isso que ele pode ficar de fora. O
    # que se confere nele e que ele continua sendo JSON -- um `.py` com o mesmo nome passaria a ser um
    # arquivo de produto nao varrido por ninguem.
    import json as _json

    for nome, conteudo in conteudo_dos_catalogos.items():
        assert nome.endswith(".json"), f"{nome} deixou de ser dado"
        _json.loads(conteudo)


def _arquivos_por_sufixo() -> dict[str, list[str]]:
    """Os arquivos do CONJUNTO VARRIDO por sufixo -- raizes mais os arquivos soltos.

    Nao so as raizes: os dois HTML de montagem sao varridos e moram fora delas, e a regra de canario
    e piso por sufixo tem de alcanca-los. Contar so as raizes deixaria `.html` como piso orfao e a
    porta aberta de novo, agora um nivel acima.

    E os arquivos EXCLUIDOS nao entram, porque a regra de canario e sobre o que a varredura LE. Com
    eles dentro, o catalogo de mensagens (`.json`, nas raizes, excluido) exigiria um canario que so
    poderia morar nele -- e canario dentro do arquivo excluido nunca seria achado, entao a exigencia
    seria impossivel de cumprir. Guarda que nao da para satisfazer acaba desligada.
    """
    por_sufixo: dict[str, list[str]] = {}
    for nome in _nas_raizes():
        if nome in FORA_DA_VARREDURA_DE_ROTULO:
            continue
        por_sufixo.setdefault(Path(nome).suffix, []).append(nome)
    for nome in ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES:
        por_sufixo.setdefault(Path(nome).suffix, []).append(nome)
    return por_sufixo


def test_todo_sufixo_lido_com_arquivo_nas_raizes_tem_canario_e_piso():
    """Canario por sufixo: sufixo sem canario proprio e porta aberta, e ela foi medida.

    Sem isto, declarar `.js` em SUFIXOS_SEM_LITERAL apagava 5 arquivos de producao da varredura e a
    violacao plantada passava calada, porque os canarios moravam todos em `.py` e `.jsx` e o piso de
    arquivos era sustentado pelos `.py`.
    """
    por_sufixo = _arquivos_por_sufixo()
    # As duas tabelas: `CANARIOS` para os leitores de Python e de JavaScript, `CANARIOS_DE_HTML`
    # para o de HTML, que declara tambem a PORTA. Contar so a primeira deixaria `.html` parecendo
    # sufixo sem canario -- e a porta aberta de novo, um nivel acima.
    canario_por_sufixo: dict[str, int] = {}
    for nome in [n for n, _ in CANARIOS] + [n for n, _, _ in CANARIOS_DE_HTML]:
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
    das_raizes = {nome for nome in nomes if nome not in FORA_DA_VARREDURA_DE_ROTULO and Path(nome).suffix in SUFIXOS_LIDOS}
    assert set(lidos) == das_raizes | set(ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES), (
        "o conjunto varrido deixou de ser as raizes mais os arquivos soltos declarados"
    )


def test_o_inventario_de_excecao_e_exato_e_justificado():
    """Excecao sem contagem e sem motivo e porta aberta; com os dois, e divida declarada."""
    # 17 -> 16 na E3a: a unica entrada da categoria OUTRO_ENUM saiu, porque as tres ocorrencias de
    # `Divergente` em `audit_checks.py` viraram chave de catalogo. Entrada que sai e divida que acaba,
    # e o numero cai -- e so por igualdade ele diz isso.
    assert len(PERMITIDOS) == 16, f"o inventario mudou de tamanho: {len(PERMITIDOS)} entradas"
    por_categoria = {}
    for item in PERMITIDOS:
        assert item.contagem == len(item.linhas), f"{item.arquivo} {item.rotulo!r}: contagem {item.contagem} e {len(item.linhas)} linha(s)"
        assert len(item.justificativa) > 20, f"{item.arquivo} {item.rotulo!r}: justificativa curta demais"
        por_categoria[item.categoria] = por_categoria.get(item.categoria, 0) + item.contagem
    # `OUTRO_ENUM` SAIU da conta na E3a (3 -> 0), e por isso ele nao aparece mais aqui: as tres
    # ocorrencias de `Divergente` em `audit_checks.py` viraram chave de catalogo. A CATEGORIA continua
    # declarada no topo, vazia, porque ela e um dos tres motivos pelos quais um rotulo de enum pode
    # estar escrito no fonte -- e o proximo que aparecer precisa de onde ser declarado.
    assert por_categoria == {HOMONIMO: 9, CHAVE_GRAVADA: 8}, (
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

    Motivo esperado: CEGA. Nao "rotulo": a varredura deixou de LER seis arquivos de producao, e
    quando ela para de olhar a resposta honesta e "nao posso garantir nada", nunca "passou". E o
    canario em `.js` que produz esse motivo, e e por isso que ele existe.
    """
    reais = fontes_do_produto()
    alvo = "frontend/src/api.js"
    assert alvo in reais, "o arquivo do canario de .js saiu das raizes; conserte o canario"

    com_violacao = dict(reais)
    com_violacao[alvo] = reais[alvo] + f'\nexport const bloqueia = (p) => p.status === "{DIVERGENTE}";\n'
    assert guarda_reprova(com_violacao).motivo == ROTULO, "a violacao plantada em .js tem de ser pega"

    # Agora a porta: `.js` declarado como sem literal apaga os SEIS arquivos da varredura. Eram cinco
    # ate o passo 5; `frontend/src/formato.js` entrou com ele, e entrou VARRIDO -- o modulo de formato
    # fica fora da varredura de CONVENCAO, nao da de rotulo.
    sem_js = {nome: texto for nome, texto in com_violacao.items() if not nome.endswith(".js")}
    apagados = sorted(set(com_violacao) - set(sem_js))
    assert len(apagados) == 7, f"esperava apagar 7 arquivos .js de producao, apaguei {apagados}"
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
    # `canario_por_sufixo` aqui conta so `CANARIOS`, que e a tabela mutada; `.html` tem canario na
    # outra tabela e nao faz parte desta cena. O que importa e que `.js` seja NOMEADO.
    sem_canario = sorted(s for s in SUFIXOS_LIDOS if por_sufixo.get(s) and s not in canario_por_sufixo)
    assert ".js" in sem_canario, f"a guarda de canario-por-sufixo deixou de nomear o sufixo: {sem_canario}"


# =============================================================================================
# ACHADO 6: a particao e TOTAL, e a totalidade e verificada -- nao prometida
# =============================================================================================
#
# O furo declarado tinha contagem exata por padrao e um teste que conferia cada contagem. Nada
# conferia que a LISTA estivesse completa, e o comentario dela dizia "aqui vai o que esta fora do
# alcance desta varredura, arquivo por arquivo". `frontend/index.html` e `frontend/painel.html` vao
# para a tela do cliente, estavam fora das raizes e nao estavam declarados: rotulo num `<title>`
# deles chegava a aba do navegador e escapava da varredura E do inventario.
#
# Esta e a quinta vez nesta serie que a forma "lista escrita a mao apresentada como enumeracao
# completa" produz um achado -- antes foram a tabela do cofre, `CAMPOS_DE_IDENTIDADE` com dois nomes
# de campo, `SUFIXOS_LIDOS` e agora `FURO_DECLARADO`. Por isso a completude aqui NAO e outra lista um
# nivel acima: ela sai do universo que se enumera sozinho, `git ls-files`.


# A PARTICAO MEDIDA, exata e num lugar so. Nao e piso.
#
# ACHADO desta rodada: `assert len(FURO_DECLARADO) >= 18` e PISO, entao 21 entradas passavam e a
# prosa podia dizer 18 sem nada ficar vermelho -- e dizia: o corpo da PR afirmava "18 entradas" e o
# relatorio "18 entradas e 78 arquivos", contra 21 e 81 medidos. Mesma classe do marcador do README:
# numero apresentado como EXATO sem nada que o sustente.
#
# Entao os quatro numeros da particao ficam aqui, com igualdade exata, e cada um reprova nomeando o
# medido E o escrito. Eles sao os numeros que a prosa narra; arquivo novo no repositorio muda um
# deles, e atualizar a linha e o passo que mantem a prosa e o medido no mesmo lugar.
PARTICAO_MEDIDA = {
    # 196 antes da rodada 1 da auditoria da PR #13; os treze a mais eram os doze arquivos novos de
    # golden e o roteiro do oraculo de saida da tela. 211 na PR #18
    # (tests/test_regeneracao_do_resumo.py). Os CINCO da PR da analise por nivel sao os quatro goldens
    # da sexta base (a analise por campo comum) mais tests/test_frases_do_nivel.py, a grade verbatim
    # dela. O 217o entrou na PR do rotulo de coluna por idioma: tests/test_rotulos_por_idioma.py. Os
    # numeros abaixo NAO sao a soma de 216 com um -- eles saem da enumeracao derivada que o caso
    # compara, refeita sobre esta arvore.
    # O 218o entrou na PR D: tests/test_texto_de_painel_por_idioma.py, a grade congelada do texto de
    # painel. O 219o entrou na PR do ANO: tests/test_ano_nao_agrupa.py, a testemunha de documento do
    # ano. Os DOIS da PR C sao tests/test_vazamento_de_portugues.py (o anti-vazamento de portugues no
    # ingles, commit 1), scripts/revisao_do_catalogo.py (a pagina que o dono abre para revisar o
    # catalogo ingles frase a frase) e tests/test_revisao_do_catalogo.py (a guarda dessa pagina). Os numeros abaixo NAO sao a soma de 219 com tres -- eles saem da
    # enumeracao derivada que o caso compara, refeita sobre esta arvore.
    # O 236o entrou na PR da POSTURA DE CANAL: `tests/test_canal_do_banco.py`.
    # Os TRES da PR do INSTANTE CARIMBADO: `src/safe_analytics/relogio.py` (a unica fonte de relogio
    # do produto), `tests/test_relogio_do_produto.py` (o inventario derivado de quem le relogio) e
    # `tests/test_dependencia_do_entregavel.py` (o pino das versoes que o dossie imprime). So o
    # primeiro e fonte do produto, e e por isso que `varridos` subiu um e `furo` subiu dois.
    # Os 14 da PR DO INSTRUMENTO DE UNIVERSO (E1 do pos-passo 7) sao doze arquivos de teste, um
    # extrator de JavaScript (`tests/inventario_da_tela.cjs`, que estreia a extensao `.cjs` nesta
    # particao e por isso ganhou entrada propria) e um script (`scripts/secao_de_idiomas.py`). Nenhum
    # e codigo de produto -- aquela PR nao toca o produto --, e por isso `varridos` fica no que o
    # instante carimbado deixou. Os numeros abaixo NAO sao a soma de 239 com catorze: eles saem da
    # enumeracao derivada que o caso compara, refeita sobre esta arvore DEPOIS do rebase, e o rebase e
    # justamente onde somar daria errado.
    # O 254o entrou na PR do PERFIL REUSADO: `tests/test_instante_do_perfil_reusado.py`, a testemunha
    # de que o perfil vindo do cache recalcula o que depende do instante carimbado. E teste, entao so
    # `furo` sobe -- `varridos` nao, porque a varredura so abre fonte do produto. E, pelo mesmo motivo
    # da nota acima, o numero NAO e a soma de 253 com um: esta PR nasceu sobre uma `main` que andou
    # debaixo dela e foi rebaseada, entao a enumeracao derivada foi REFEITA sobre esta arvore depois
    # do `git add` -- sem ele, `git ls-files` nao enxerga o arquivo novo.
    # Os 257 da E3a: tres arquivos de teste novos (`tests/ancora_do_dossie.py`,
    # `tests/cenas_do_dossie.py`, `tests/test_frases_do_dossie.py`), nenhum deles fonte do
    # produto -- entao `furo` sobe tres e `varridos` fica parado, porque a varredura so abre
    # fonte do produto. E, pelo mesmo motivo das notas acima, o numero NAO e a soma de 254 com
    # tres: esta PR nasceu sobre uma `main` que andou debaixo dela, foi rebaseada, e a enumeracao
    # derivada foi REFEITA sobre esta arvore depois do `git add` -- sem ele, `git ls-files` nao
    # enxerga arquivo novo.
    # Os OITO da E2a (painel HTML em ingles): o roteiro do oraculo do painel, os seis goldens de
    # painel e o modulo de testemunha -- nenhum deles fonte do produto, entao so `furo` sobe. E ELE
    # NAO E A SOMA DE 257 COM OITO: as duas entregas acrescentam arquivo e nasceram de shas
    # diferentes, entao a enumeracao foi REFEITA sobre a arvore rebaseada.
    # Os DOIS do ITEM 70 (a conferencia que reprovava por sorteio e o irmao dela, o carimbo de
    # tempo): `tests/recorte_sem_campo_variavel.py` (o recorte que deriva, de DUAS observacoes da
    # mesma operacao, quais campos variam, tira as ocorrencias deles e CONTA quantas tirou) e
    # `tests/test_substring_sobre_campo_variavel.py` (a varredura derivada que proibe a forma nas
    # duas pontas, produto e suite, nos dois eixos -- sorteio e relogio). Nenhum dos dois e fonte do
    # produto -- aquele item nao toca o produto, e nao toca de proposito: campo previsivel no produto
    # para fazer teste passar era justamente o que nao se podia fazer --, entao so `furo` sobe e
    # `varridos` fica parado. E, pelo mesmo motivo das notas acima, o numero NAO e a soma de
    # 265 com dois: esta PR nasceu em `3cac9cb`, a `main` andou duas vezes debaixo dela, e a
    # enumeracao derivada foi REFEITA sobre esta arvore rebaseada depois do `git add` -- sem ele,
    # `git ls-files` nao enxerga arquivo novo, e e no rebase que somar daria errado.
    # Os DOIS do ITEM 69 (a gaveta CATALOGO e a absolvicao por homonimia):
    # `tests/testemunhas_do_gemeo.py`, a varredura que acha, por leitura da propria suite, a testemunha
    # de cada gemeo congelado, e `tests/test_homonimia_da_gaveta_catalogo.py`, a testemunha dela.
    # Nenhum dos dois e fonte do produto -- aquele item tambem nao toca o produto --, entao so `furo`
    # sobe e `varridos` fica parado. E, pela mesma razao das notas acima, o numero NAO e a soma de 267
    # com dois: este item nasceu em `c7f8352` e foi rebaseado em `26cc72a`, a `main` andou debaixo dele com o item 70, e a
    # enumeracao derivada foi REFEITA sobre esta arvore rebaseada depois do `git add`.
    # Os SETE da E2b (o pacote do Power BI por chave): `tests/test_pacote_do_power_bi_por_idioma.py`,
    # a testemunha de SAIDA lida do zip entregue, mais os seis goldens do LEIA-ME -- um por base,
    # gravados do pacote que `b7b0df1` entrega. Nenhum e fonte do produto, entao `furo` sobe sete e
    # `varridos` fica parado, porque a varredura so abre fonte do produto. E, pelo mesmo motivo das
    # notas acima, o numero NAO e a soma de 269 com sete: a enumeracao derivada foi REFEITA sobre esta
    # arvore depois do `git add` -- sem ele, `git ls-files` nao enxerga arquivo novo.
    "universo": 276,   # git ls-files, tudo que esta versionado
    "varridos": 70,    # o que a varredura abre e le: fonte do produto, agora com relogio.py
    # 169 -> 172 na E3a: os tres arquivos de teste novos, que entram pela familia `tests/*.py`.
    # 172 -> 180 na E2a: o oraculo, os seis goldens e o modulo de testemunha.
    # 180 -> 182 no item 70: os dois arquivos de teste novos, pela familia `tests/*.py`.
    # 182 -> 184 no item 69: os dois arquivos de teste novos, pela mesma familia.
    # 184 -> 191 na E2b: um arquivo de teste e os seis goldens do LEIA-ME do pacote.
    "furo": 191,       # declarado em FURO_DECLARADO, arquivo por arquivo
    "binarios": 15,    # .png 14 + .gz 1, o que define o universo
}
ENTRADAS_DO_FURO = 26  # padroes em FURO_DECLARADO, nao arquivos


def test_os_numeros_da_particao_sao_exatos_e_nao_piso():
    """EIXO 7: numero narrado que divergiu do medido reprova nomeando os dois.

    Motivo esperado, se falhar: o repositorio ganhou ou perdeu arquivo e a prosa que cita estes
    numeros (corpo da PR, relatorio) ficou mais larga ou mais estreita que o medido -- o defeito que
    ja travou a PR #9 duas vezes, e que aqui passou porque a asercao era `>= 18`.
    """
    from pathlib import Path as _Path

    universo = _universo()
    medido = {
        "universo": len(universo),
        "varridos": len(set(fontes_do_produto())),
        "furo": len(set(_arquivos_do_furo())),
        "binarios": len([n for n in universo if _Path(n).suffix in SUFIXOS_BINARIOS]),
    }
    erradas = {chave: (medido[chave], PARTICAO_MEDIDA[chave]) for chave in PARTICAO_MEDIDA
               if medido[chave] != PARTICAO_MEDIDA[chave]}
    assert not erradas, (
        "numero da particao que nao fecha (medido, escrito): "
        + ", ".join(f"{chave}: medido {m}, escrito {e}" for chave, (m, e) in sorted(erradas.items()))
        + ". Igualdade exata, nao piso: numero apresentado como exato sem nada que o sustente e a "
          "mesma classe do marcador do README."
    )
    assert len(FURO_DECLARADO) == ENTRADAS_DO_FURO, (
        f"o furo tem {len(FURO_DECLARADO)} entrada(s) e esta escrito {ENTRADAS_DO_FURO}. "
        "O corpo da PR e o relatorio citam este numero."
    )
    # E a soma das contagens declaradas entrada por entrada tem de dar o total de arquivos do furo.
    soma = sum(quantos for _, quantos, _, _ in FURO_DECLARADO)
    assert soma == PARTICAO_MEDIDA["furo"], (
        f"as contagens das {len(FURO_DECLARADO)} entradas somam {soma} e o furo tem "
        f"{PARTICAO_MEDIDA['furo']} arquivos"
    )
    # E a particao FECHA: varridos + furo + binarios == universo, aritmetica e nao promessa.
    assert medido["varridos"] + medido["furo"] + medido["binarios"] == medido["universo"], (
        f"{medido['varridos']} + {medido['furo']} + {medido['binarios']} != {medido['universo']}"
    )


def test_a_particao_do_repositorio_e_total():
    """EIXO 1 e 6: todo arquivo versionado esta varrido ou no furo, e nada esta nos dois.

    Motivo esperado, se falhar: arquivo versionado que pode carregar literal visivel e que ninguem
    varre nem declarou -- exatamente a posicao em que os dois HTML estavam.
    """
    universo = _universo()
    assert len(universo) >= 150, f"so {len(universo)} arquivo(s) versionado(s); a enumeracao pode estar cega"

    varridos = set(fontes_do_produto())
    no_furo = set(_arquivos_do_furo())
    binarios = {nome for nome in universo if Path(nome).suffix in SUFIXOS_BINARIOS}

    # EIXO 6: nada pode estar nos dois conjuntos. Arquivo varrido E declarado como fora e uma
    # contradicao que deixaria o furo parecer maior do que e.
    nos_dois = sorted(varridos & no_furo)
    assert not nos_dois, (
        f"arquivo(s) ao mesmo tempo varrido(s) e no furo declarado: {nos_dois}. "
        "A particao e exclusiva: ou a varredura le, ou o furo declara."
    )

    # EIXO 1: nada pode estar em nenhum dos dois.
    fora = sorted(set(universo) - varridos - no_furo - binarios)
    assert not fora, (
        "arquivo(s) versionado(s) que ninguem varre e ninguem declarou:\n"
        + "\n".join(f"  {nome}" for nome in fora)
        + "\n\nOu ele entra varrido (se chega a tela do cliente), ou entra em FURO_DECLARADO com "
          "contagem, justificativa e condicao de saida. Afirmacao de alcance mais larga que o medido "
          "e o defeito que esta serie ja pagou tres vezes."
    )
    # E a particao tem de cobrir o universo inteiro, sem sobra escondida em arredondamento.
    assert len(varridos | no_furo | binarios) == len(universo), (
        f"a particao cobre {len(varridos | no_furo | binarios)} de {len(universo)} arquivos"
    )


def test_todo_sufixo_do_repositorio_esta_classificado():
    """EIXO 2: sufixo novo no repositorio reprova nomeando o sufixo.

    Sem este pino, o filtro de "pode carregar literal visivel" seria so a lista a mao mudada de
    lugar: bastaria um tipo de arquivo novo para o universo encolher calado.
    """
    universo = _universo()
    sufixos = {Path(nome).suffix for nome in universo}
    conhecidos = set(SUFIXOS_LIDOS) | SUFIXOS_SEM_LITERAL | set(SUFIXOS_BINARIOS)
    desconhecidos = sorted(sufixos - conhecidos)
    assert not desconhecidos, (
        f"sufixo(s) no repositorio que ninguem classificou: {desconhecidos}. "
        f"Arquivos: { {s: [n for n in universo if Path(n).suffix == s][:3] for s in desconhecidos} }. "
        "Ou o sufixo e lido (SUFIXOS_LIDOS), ou e texto que a varredura nao le (SUFIXOS_SEM_LITERAL), "
        "ou e binario e fica fora do universo (SUFIXOS_BINARIOS)."
    )
    # A lista de binarios define o universo, entao a contagem dela e conferida uma por uma.
    for sufixo, quantos in SUFIXOS_BINARIOS.items():
        achados = [nome for nome in universo if Path(nome).suffix == sufixo]
        assert len(achados) == quantos, (
            f"{sufixo}: declarei {quantos} arquivo(s) binario(s) e achei {len(achados)}. "
            "A contagem do binario define o universo da particao; errada, ela encolhe o universo."
        )
    assert not (set(SUFIXOS_LIDOS) & set(SUFIXOS_BINARIOS)), "sufixo lido e binario ao mesmo tempo"


# Entradas do furo que CARREGAM rotulo de proposito, e por que. Declarado aqui em vez de virar
# lista de pulos dentro do teste: lista de pulos que cresce e a forma que esta rodada fecha.
#
# A declaracao e conferida NOS DOIS SENTIDOS: quem diz carregar tem de carregar, e quem nao diz nao
# pode carregar. Assim a marca nao serve para calar uma surpresa.
FURO_QUE_CARREGA_ROTULO = {
    "tests/*.py": "a suite e feita de material de teste, e tests/rotulos_0_22.py e o conjunto "
                  "congelado, que existe para SER uma lista dos 23 rotulos",
    "tests/fixtures/*.json": "dado gravado pela 0.22: os rotulos dentro dele sao o formato de "
                             "arquivo que tests/test_cofre_dossie.py prende de proposito",
    "src/safe_analytics/rotulos_auditoria.py": "o mapa de identidade: e uma das duas casas onde o "
                                               "rotulo de exibicao pode morar",
    "src/safe_analytics/catalogo/*.json": "o catalogo de mensagens: desde o passo 6 ele e a casa do "
                                          "TEXTO de exibicao, e a igualdade dele com o mapa e cobrada "
                                          "nos dois sentidos em tests/test_catalogo_do_resumo.py",
}


def test_o_furo_declarado_tem_contagem_justificativa_e_condicao_de_saida():
    """EIXO 3: entrada do furo cuja contagem mudou reprova nomeando o padrao.

    E cada entrada tem CONDICAO DE SAIDA -- o passo que a tira de la. Furo sem condicao de saida e
    divida escondida: o leitor nao tem como saber se aquilo e temporario ou permanente.
    """
    assert len(FURO_DECLARADO) == ENTRADAS_DO_FURO, (
        f"o furo tem {len(FURO_DECLARADO)} entrada(s) e esta escrito {ENTRADAS_DO_FURO}. "
        "Igualdade exata, nao piso: com piso, 21 entradas passavam enquanto a prosa dizia 18."
    )
    orfaos = sorted(set(FURO_QUE_CARREGA_ROTULO) - {p for p, _, _, _ in FURO_DECLARADO})
    assert not orfaos, f"declaracao de 'carrega rotulo' para padrao que nao esta no furo: {orfaos}"
    vistos = set()
    for padrao, quantos, motivo, saida in FURO_DECLARADO:
        achados = sorted(c for c in RAIZ.glob(padrao) if c.is_file())
        assert len(achados) == quantos, (
            f"{padrao}: declarei {quantos} arquivo(s) e achei {len(achados)} "
            f"({[c.name for c in achados]}). Contagem de furo que nao fecha e afirmacao mais larga "
            "que o medido."
        )
        assert len(motivo) > 40, f"{padrao}: motivo curto demais"
        assert len(saida) > 20, f"{padrao}: sem condicao de saida escrita"
        assert padrao not in vistos, f"{padrao}: padrao repetido no furo"
        vistos.add(padrao)
        if padrao in FURO_QUE_CARREGA_ROTULO:
            assert len(FURO_QUE_CARREGA_ROTULO[padrao]) > 40, f"{padrao}: motivo de carregar rotulo curto demais"
        # Rotulo no furo: conferido conforme a propria entrada declara, e nos dois sentidos.
        carrega_de_proposito = padrao in FURO_QUE_CARREGA_ROTULO
        com_rotulo = []
        for caminho in achados:
            try:
                texto = caminho.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if any(f'"{r}"' in texto or f"'{r}'" in texto for r in ROTULOS):
                com_rotulo.append(caminho.relative_to(RAIZ).as_posix())
        if carrega_de_proposito:
            assert com_rotulo, (
                f"{padrao} esta declarado como carregando rotulo de proposito "
                f"({FURO_QUE_CARREGA_ROTULO[padrao]}) e nao carrega nenhum. A declaracao deixou de "
                "descrever o repositorio, e marca que nao descreve nada serve para calar surpresa."
            )
        else:
            assert not com_rotulo, (
                f"{padrao} esta no furo declarado e passou a ter rotulo: {com_rotulo}. O furo dizia "
                "'hoje sem nenhum rotulo'; deixou de dizer. Decida agora: ou o arquivo entra "
                "varrido, ou a entrada passa a declarar que carrega rotulo, com o motivo."
            )


def test_as_duas_raizes_e_os_arquivos_soltos_estao_no_conjunto_varrido():
    """EIXO 4: raiz tirada da varredura reprova nomeando a raiz.

    Sem isto, encolher `RAIZES` apagaria dezenas de arquivos do alcance e a particao continuaria
    fechando -- porque eles cairiam em "nem varrido nem declarado" so se alguem olhasse.
    """
    varridos = fontes_do_produto()
    por_raiz = {raiz: [n for n in varridos if n.startswith(f"{raiz}/")] for raiz in RAIZES}
    vazias = sorted(raiz for raiz, nomes in por_raiz.items() if not nomes)
    assert not vazias, f"raiz sem nenhum arquivo varrido: {vazias}"
    assert len(por_raiz["src/safe_analytics"]) >= 45, f"src/safe_analytics com so {len(por_raiz['src/safe_analytics'])} arquivos"
    assert len(por_raiz["frontend/src"]) >= 10, f"frontend/src com so {len(por_raiz['frontend/src'])} arquivos"
    for nome in ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES:
        assert nome in varridos, f"{nome} saiu do conjunto varrido"
        assert (RAIZ / nome).is_file(), f"{nome} nao existe"


def test_canario_por_porta_nos_html_varridos():
    """EIXO 5: canario tirado de um dos HTML reprova nomeando o arquivo e a porta.

    O ramo e MEDIDO: a porta que rende literal exige canario, a que nao rende nao exige. Hoje a
    porta de atributo exibido nao rende nada nos dois arquivos -- medido, nao declarado --, e no dia
    em que alguem escrever um `alt` a exigencia aparece sozinha.
    """
    arquivos = fontes_do_produto()
    assert not canarios_faltando(arquivos), canarios_faltando(arquivos)

    # O ramo de cada porta, medido e reportado, para ficar conferivel em vez de descrito.
    medido = {}
    for nome in ARQUIVOS_VARRIDOS_FORA_DAS_RAIZES:
        for porta in PORTAS_DO_HTML:
            achados, _ = _literais_de_html(arquivos[nome], portas=(porta,))
            medido[(nome, porta)] = len(achados)
    assert medido[("frontend/index.html", PORTA_DE_NO)] >= 1
    assert medido[("frontend/painel.html", PORTA_DE_NO)] >= 1

    # Tirar o canario de um arquivo reprova nomeando aquele arquivo e aquela porta.
    for nome, porta, _ in CANARIOS_DE_HTML:
        sem_ele = tuple(c for c in CANARIOS_DE_HTML if c[0] != nome)
        faltando = canarios_faltando(arquivos, canarios=sem_ele)
        assert any(nome in f and porta in f for f in faltando), (
            f"tirar o canario de {nome} na porta {porta!r} nao reprovou nomeando os dois: {faltando}"
        )


def test_html_com_atributo_exibido_e_sem_canario_reprova():
    """O ramo vira EXIGENCIA quando o fato muda, e nao so na descricao dele.

    Mutacao pedida pelo dono: HTML sintetico com atributo exibido e sem canario tem de reprovar
    nomeando o arquivo e a porta. E a prova de que o segundo ramo da regra -- "nao ha o que ancorar"
    -- e medido do arquivo, e nao um dado escrito que continuaria valendo depois do fato mudar.
    """
    com_atributo = {"frontend/novo.html": '<html><body><img alt="Cuidado" src="x.png"></body></html>'}
    faltando = canarios_faltando(com_atributo, canarios=())
    assert any("frontend/novo.html" in f and PORTA_DE_ATRIBUTO in f for f in faltando), (
        f"HTML com atributo exibido e sem canario nao reprovou nomeando a porta: {faltando}"
    )
    # E um HTML que so tem texto de no exige canario da porta 1, nao da porta 2.
    so_texto = {"frontend/outro.html": "<html><head><title>Oi</title></head><body></body></html>"}
    faltando = canarios_faltando(so_texto, canarios=())
    assert any(PORTA_DE_NO in f for f in faltando), faltando
    assert not any(PORTA_DE_ATRIBUTO in f for f in faltando), (
        f"exigiu canario de porta 2 num arquivo que nao tem atributo exibido: {faltando}"
    )


def test_a_lista_de_atributos_exibidos_nao_e_vazia_e_cada_entrada_tem_caso():
    """Mutacao pedida pelo dono: esvaziar a lista joga tudo no ramo do "nao ha o que ancorar".

    Com a lista vazia, a porta de atributo nunca rende literal, nenhum arquivo exige canario dela, e
    a regra fica verde por vacuidade. Entao a lista nao pode ser vazia, e cada entrada dela tem de
    estar exercitada pela bateria por atributo.
    """
    assert ATRIBUTOS_EXIBIDOS, "a lista de atributos exibidos ficou vazia; a porta 2 nao le mais nada"
    medidos = {atributo for atributo, _, _ in BATERIA_DE_ATRIBUTOS}
    assert medidos == set(ATRIBUTOS_EXIBIDOS), (
        f"a bateria por atributo cobre {sorted(medidos)} e a lista declara {sorted(ATRIBUTOS_EXIBIDOS)}. "
        "Atributo sem caso e atributo sem medida."
    )


# Um caso por atributo da lista, e o que cada um tem de render. A lista e a mao, entao cada entrada
# dela e exercitada: entrada sem caso seria enumeracao sem medida.
BATERIA_DE_ATRIBUTOS = tuple(
    (atributo, f'<input {atributo}="{SITUACAO["nao_apta"]}">', SITUACAO["nao_apta"])
    for atributo in ("placeholder", "alt", "title", "aria-label", "value")
)


@pytest.mark.parametrize("atributo,html,esperado", BATERIA_DE_ATRIBUTOS, ids=[a for a, _, _ in BATERIA_DE_ATRIBUTOS])
def test_a_porta_de_atributo_le_cada_atributo_da_lista(atributo, html, esperado):
    """Porta 2, um caso por atributo: o valor exibido tem de ser lido."""
    achados, cega = _literais_de_html(html, portas=(PORTA_DE_ATRIBUTO,))
    assert not cega
    assert esperado in [conteudo for _, conteudo in achados], (
        f"{atributo}: a porta de atributo nao leu o valor exibido. Achados: {achados}"
    )
    # E a porta de no NAO le atributo: as duas portas sao distintas, nao uma com dois nomes.
    de_no, _ = _literais_de_html(html, portas=(PORTA_DE_NO,))
    assert esperado not in [conteudo for _, conteudo in de_no], (
        f"{atributo}: a porta de texto de no leu valor de atributo; as portas se confundiram"
    )


def test_a_porta_de_no_le_title_e_noscript():
    """Porta 1: o conteudo de <title> e de <noscript> nao e atributo e nao esta entre aspas.

    Era por esta porta que o achado 6 entrava: um leitor que so olhasse valor entre aspas deixaria
    os dois HTML DENTRO do alcance e FORA da cena que motivou o achado.
    """
    alvo = SITUACAO["nao_apta"]
    for html in (f"<html><head><title>{alvo}</title></head></html>",
                 f"<html><body><noscript>{alvo}</noscript></body></html>",
                 f"<html><body><p>{alvo}</p></body></html>"):
        achados, cega = _literais_de_html(html, portas=(PORTA_DE_NO,))
        assert not cega
        assert alvo in [conteudo for _, conteudo in achados], f"a porta de no nao leu: {html}"
    # E a porta de atributo nao le texto de no.
    achados, _ = _literais_de_html(f"<html><head><title>{alvo}</title></head></html>", portas=(PORTA_DE_ATRIBUTO,))
    assert alvo not in [conteudo for _, conteudo in achados]


def test_atributo_exibido_fora_da_lista_e_lacuna_declarada():
    """LACUNA DECLARADA E MEDIDA: atributo exibido fora da lista NAO e detectado hoje.

    O HTML nao da como enumerar "o que o navegador mostra", entao `ATRIBUTOS_EXIBIDOS` e lista a mao
    e nao e apresentada como completa. O `label` de um `<option>` e exibido pelo navegador e nao esta
    na lista: este caso afirma que ele passa, para a lacuna ficar MEDIDA em vez de descrita. Se um
    dia a lista crescer e passar a peg a-lo, este caso fica vermelho e quem mudou atualiza aqui de
    proposito, sabendo o que ganhou.
    """
    alvo = SITUACAO["nao_apta"]
    html = f'<select><option label="{alvo}" value="x">Outro</option></select>'
    achados, _ = _literais_de_html(html)
    assert alvo not in [conteudo for _, conteudo in achados], (
        "o `label` de <option> passou a ser detectado; atualize ATRIBUTOS_EXIBIDOS e este caso"
    )
    assert "label" not in ATRIBUTOS_EXIBIDOS
