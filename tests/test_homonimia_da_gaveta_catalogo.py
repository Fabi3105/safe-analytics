"""A GAVETA CATALOGO ABSOLVE DIVIDA POR HOMONIMIA. Esta e a testemunha do DEFEITO.

A ANCORA DESTA PR E `26cc72a`, o sha da `main` em que ela nasceu, e TODO numero daqui foi medido nesta
arvore. Nenhum veio de plano, de corpo de PR anterior nem de nota de pino: os numeros que a E2a e a E3a
escreveram (882 na gaveta, 585 por coincidencia, 519 em arquivo com pino) foram medidos em `84b2dd1` e
em arvores anteriores, e estao RE-MEDIDOS aqui sobre `26cc72a`.

ESTE ARQUIVO NASCE VERDE NA `main` DE NASCIMENTO, de proposito: ele AFIRMA o defeito em vez de pedir o
conserto. O commit que conserta INVERTE a caracterizacao -- veja `A_GAVETA_DECLARA_O_LADO` logo abaixo.
Caracterizacao que nasce vermelha nao prova que o defeito existe: prova so que alguem escreveu uma
asercao que nao passa.

O DEFEITO, em uma frase. `inventario_de_texto.gaveta` resolve a gaveta CATALOGO ANTES de FORA, e a
gaveta CATALOGO aceita TRES coisas: o literal E uma chave, o literal comeca por um prefixo de chave
citada, ou o literal COINCIDE com um VALOR do catalogo. A terceira mente por conta propria: um literal
ESCRITO A MAO, em portugues, que nao le o catalogo em lugar nenhum, entra na gaveta so porque o seu
valor coincide com um texto que o catalogo tambem tem -- e sair da gaveta FORA ABSOLVE a divida de
traducao da superficie onde ele vive.

E A ABSOLVICAO E PIOR DO QUE UM NUMERO ERRADO em pelo menos uma superficie. `pseudo_idioma.SEM_GERADOR`
diz, com a medida, que a tela NAO TEM GERADOR DE ARTEFATO, e que quem a segura no lugar e o pino de
FONTE de `tests/pinos_tela.py`. Entao, na tela, a reclassificacao nao baixa um numero ao lado de outra
testemunha: ela baixa a UNICA testemunha daqueles literais. Numero que cai sozinho e informacao; numero
que cai levando embora a unica testemunha e defeito.

O QUE O CONSERTO NAO VAI FAZER, e a escolha e medida e nao protocolar: ele NAO estreita a regra da
gaveta. Ha gemeo DELIBERADAMENTE congelado no produto -- `rotulos_auditoria.py` tem 60 literais em que
a coincidencia E a classificacao certa, porque um caso da suite existe para manter os dois lados iguais
de proposito --, e estreitar transformaria 60 acertos em 60 falsos positivos. O que muda e que a gaveta
passa a DIZER de que lado cada literal esta, com CONTAGEM POR LADO: a mesma medicina que a gaveta
tecnica ja toma por forma, pelo mesmo motivo escrito la -- gaveta com um numero so fecha a particao e
nao mede nada.

AS QUATRO CAMADAS DESTE ARQUIVO, e a ordem importa:

  1. NENHUMA REGRA MUDOU, nem vai mudar. Bloco a bloco contra os BLOBS de `26cc72a`, byte a byte. Esta
     camada vem primeiro porque, sem ela, qualquer numero das outras tres pode ter saido de uma regra
     alargada em vez de uma declaracao de lado.
  2. O LADO, por sitio e DERIVADO. A testemunha que separa gemeo de homonimo se acha por VARREDURA da
     suite (`tests/testemunhas_do_gemeo.py`), nunca por lista -- e sitio que nao cai em nenhum dos dois
     lados REPROVA nomeando o arquivo e o literal.
  3. A DIVIDA ABSOLVIDA. 414 literais de 31 arquivos devem traducao e NENHUM pino os conta. E a
     caracterizacao que o conserto inverte.
  4. O CONTROLE DE NAO-VACUIDADE, em TRES estados na mesma execucao: como esta, com a declaracao de
     gemeos ESVAZIADA, e a VOLTA ao estado inicial. A volta nao e cerimonia: `lru_cache` atravessando a
     cena mediria o mesmo estado duas vezes e passaria verde sobre nada.
"""

from __future__ import annotations

import ast
import subprocess

import pytest

import inventario_de_texto as inv
import testemunhas_do_gemeo as testemunhas

sem_tela = pytest.mark.skipif(bool(inv.tela_parseavel()), reason=inv.tela_parseavel() or "")

# A CARACTERIZACAO, e e ela que o commit do conserto inverte. Em `26cc72a` a gaveta CATALOGO tem UM
# numero so: ela nao diz de que lado cada literal esta, e por isso nao ha como um pino cobrar o
# homonimo. Com o conserto, `inventario_de_texto` ganha `lado_do_catalogo` e os pinos ganham
# `HOMONIMOS`, e este valor vira `True`.
A_GAVETA_DECLARA_O_LADO = False

# O sha da `main` em que esta PR ESTA. Os blocos de regra sao lidos DOS BLOBS deste commit.
#
# A ANCORA MUDOU NO REBASE, de `c7f8352` para `26cc72a`, e a troca NAO foi no palpite -- ancora que muda
# de sha sem conferencia e como nao ter ancora. O que entrou na `main` debaixo desta PR foi o item 70,
# que nao toca linha de PRODUTO nenhuma e nao toca nem `tests/inventario_de_texto.py` nem arquivo de
# pino nenhum: os sete blocos de regra sao os MESMOS blobs nos dois commits, e
# `test_os_blocos_de_regra_de_gaveta_sao_byte_a_byte_os_da_ancora` le os da ancora nova. Toda contagem
# deste arquivo foi RE-MEDIDA sobre a arvore rebaseada, nunca somada ao numero velho: medido, os
# 20.609 literais do universo, os 1.043 da gaveta e a particao 336/33/260/414 nao se moveram um digito,
# o que e exatamente o que "aquele item nao toca o produto" tem de significar.
ANCORA = "26cc72a5101071cf2e046ee33aebd2cc942d9b73"

ARQUIVO_DO_INVENTARIO = "tests/inventario_de_texto.py"

# OS BLOCOS DE REGRA QUE NAO PODEM MUDAR UMA LETRA. Nao e lista de conveniencia: e a lista de tudo que
# decide EM QUE GAVETA um literal cai. Se qualquer um destes mudar, todo numero desta PR passa a poder
# ser consequencia de regra alargada em vez de declaracao de lado -- e ai a PR nao prova nada.
BLOCOS_DE_REGRA = (
    "gaveta",
    "_identificador",
    "FORMAS_TECNICAS",
    "CAMPOS_AUTORAIS",
    "SITIOS_DE_DADO",
    "TOKENS_SQL",
    "prosa_por_arquivo",
)


def _git(*argumentos: str) -> bytes:
    """`git` com o checkout em `cwd=`, nunca em `-C <caminho>`: caminho nao entra em `argv`.

    O repositorio e PUBLICO e nenhuma mensagem daqui imprime caminho de checkout, nome de maquina nem
    nome de pasta de trabalho -- a regra do projeto e descrever a FORMA e nunca o valor.
    """
    lido = subprocess.run(["git", *argumentos], cwd=inv.RAIZ, capture_output=True)
    assert lido.returncode == 0, (
        f"`git {argumentos[0]}` falhou ao ler {ANCORA[:7]}. A causa mais provavel e CLONE RASO: no CI, "
        "`fetch-depth: 0` ausente no passo de checkout; localmente, um clone com `--depth`. O caminho "
        "do checkout NAO entra nesta mensagem, de proposito."
    )
    return lido.stdout


def _sem_fim_de_linha(fonte: str) -> str:
    """O fonte com o fim de linha normalizado, e so ele.

    POR QUE ESTA LINHA EXISTE, e ela e medida e nao cautela: este repositorio NAO normaliza fim de
    linha (o `.gitattributes` so fixa `eol=lf` para o golden dos entregaveis), entao os blobs estao
    gravados com CRLF, enquanto `read_text` devolve LF pela traducao universal de fim de linha do
    Python. Sem esta normalizacao, os sete blocos divergiriam TODOS -- e por fim de linha, que nao e
    criterio de gaveta nenhum. O que este arquivo compara byte a byte e o CODIGO.
    """
    return fonte.replace("\r\n", "\n")


def _blocos(fonte: str, nomes: tuple[str, ...]) -> dict[str, str]:
    """O SEGMENTO DE FONTE de cada nome pedido, recortado por `ast` -- byte a byte, sem reformatar."""
    fonte = _sem_fim_de_linha(fonte)
    arvore = ast.parse(fonte)
    achados: dict[str, str] = {}
    for no in arvore.body:
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name in nomes:
            achados[no.name] = ast.get_source_segment(fonte, no, padded=True) or ""
        elif isinstance(no, ast.Assign):
            for alvo in no.targets:
                if isinstance(alvo, ast.Name) and alvo.id in nomes:
                    achados[alvo.id] = ast.get_source_segment(fonte, no, padded=True) or ""
        elif isinstance(no, ast.AnnAssign) and isinstance(no.target, ast.Name) \
                and no.target.id in nomes:
            achados[no.target.id] = ast.get_source_segment(fonte, no, padded=True) or ""
    return achados


def _fonte_da_ancora() -> str:
    return _git("show", f"{ANCORA}:{ARQUIVO_DO_INVENTARIO}").decode("utf-8")


# ================================================================================================
# A MEDIDA DO LADO, enquanto o inventario nao a tem
#
# POR QUE ELA MORA AQUI NO COMMIT DA CARACTERIZACAO: o commit 1 nao pode mexer no instrumento -- se
# mexesse, ele seria o conserto e nao haveria o que inverter. Entao a classificacao e feita aqui, com as
# MESMAS tres perguntas que o conserto vai mover para `inventario_de_texto.lado_do_catalogo`, e o
# commit do conserto apaga estas funcoes e passa a ler o instrumento. O que os dois tem de dizer e o
# mesmo numero, e e por isso que os numeros pinados abaixo nao mudam de um commit para o outro.
# ================================================================================================

LADO_GEMEO = "gemeo congelado"
LADO_HOMONIMO = "homonimo"
METADE_CHAVE = "chave"
METADE_PREFIXO = "prefixo de chave citada"
METADE_VALOR = "coincidencia com valor"


def _metade(texto: str) -> str:
    """QUAL das tres metades da gaveta aceita este texto. Vazio quando nenhuma.

    A ORDEM E CHAVE, PREFIXO, VALOR. O `or` do instrumento nao tem ordem -- disjuncao nao tem --, entao
    nenhuma ordem e "a de antes"; esta vai do mais forte para o mais fraco. Literal que comeca por um
    prefixo de chave citada e PEDACO DE CHAVE montada por f-string, e chamar isso de coincidencia de
    valor jogaria pedaco de chave na conta de divida de traducao.
    """
    chaves, valores, prefixos = inv._do_catalogo()
    if texto in chaves:
        return METADE_CHAVE
    if any(texto.startswith(prefixo) for prefixo in prefixos):
        return METADE_PREFIXO
    if texto in valores:
        return METADE_VALOR
    return ""


def _superficie_por_arquivo() -> dict[str, str]:
    """Arquivo -> a superficie DONA dele, por pino de divida ou por declaracao de migrado."""
    return {**{arquivo: onde for arquivo, (onde, _) in inv.fora_declarado().items()},
            **{arquivo: onde for arquivo, (onde, _) in inv.arquivos_migrados().items()}}


def _lado(literal) -> tuple[str, str]:
    """A metade da gaveta e, na de coincidencia, o LADO -- com criterio POSITIVO para cada lado.

      `(LADO_GEMEO, <caso>)` -- existe, PARA AQUELE SITIO, um caso da suite que mantem o texto igual ao
      do catalogo. Achado por varredura, e o caso vem NOMEADO.

      `(LADO_HOMONIMO, <superficie>)` -- nenhum caso mantem os dois lados iguais E existe superficie
      DONA do arquivo, que e quem passa a dever o literal. A superficie e parte do criterio e nao
      enfeite: homonimo conta como divida da superficie onde o literal vive, e sem dona nao ha a quem
      cobrar.

      `(METADE_VALOR, "")` -- nao caiu em nenhum dos dois, e ISSO REPROVA nomeando arquivo e literal.
      Escolher o lado homonimo por omissao poria divida no colo de ninguem; escolher o de gemeo
      absolveria sem testemunha. As duas saidas caladas sao o defeito.
    """
    metade = _metade(literal.texto)
    if metade != METADE_VALOR:
        return (metade, "") if metade else ("", "")
    casos = testemunhas.casos_que_mantem(literal.arquivo, literal.texto)
    if casos:
        return LADO_GEMEO, casos[0]
    dona = _superficie_por_arquivo().get(literal.arquivo)
    if dona is not None:
        return LADO_HOMONIMO, dona
    return METADE_VALOR, ""


def _por_lado(literais) -> dict[str, dict[str, int]]:
    achados: dict[str, dict[str, int]] = {}
    for literal in literais:
        if inv.gaveta(literal)[0] != inv.CATALOGO:
            continue
        lado, quem = _lado(literal)
        por_quem = achados.setdefault(lado, {})
        por_quem[quem or "-"] = por_quem.get(quem or "-", 0) + 1
    return achados


def _sem_lado(literais) -> list:
    return sorted((lit for lit in literais
                   if inv.gaveta(lit)[0] == inv.CATALOGO and _lado(lit) == (METADE_VALOR, "")),
                  key=lambda lit: (lit.arquivo, lit.linha, lit.texto))


def _homonimos_por_arquivo(literais) -> dict[str, int]:
    achados: dict[str, int] = {}
    for literal in literais:
        if inv.gaveta(literal)[0] == inv.CATALOGO and _lado(literal)[0] == LADO_HOMONIMO:
            achados[literal.arquivo] = achados.get(literal.arquivo, 0) + 1
    return achados


# ================================================================================================
# CAMADA 1 -- NENHUMA REGRA DE CLASSIFICACAO FOI ESTREITADA NEM ALARGADA
# ================================================================================================

def test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio():
    """A ancora declarada no cabecalho EXISTE e e ancestral do head.

    Motivo esperado, se falhar: o sha foi escrito a mao e nao confere com o repositorio, ou o clone e
    raso. Sha de ancora que nao resolve e como nao ter ancora: os blocos de regra seriam comparados
    contra nada.
    """
    tipo = _git("cat-file", "-t", ANCORA).decode("utf-8").strip()
    assert tipo == "commit", f"{ANCORA[:7]} e {tipo!r}, e nao um commit"
    alcancavel = subprocess.run(["git", "merge-base", "--is-ancestor", ANCORA, "HEAD"],
                                cwd=inv.RAIZ, capture_output=True)
    assert alcancavel.returncode == 0, (
        f"{ANCORA[:7]} nao e ancestral do head: esta PR nao nasceu dele")


def test_os_blocos_de_regra_de_gaveta_sao_byte_a_byte_os_da_ancora():
    """As sete regras que decidem a gaveta de um literal, comparadas com os BLOBS de `26cc72a`.

    POR BLOCO E NAO PELO ARQUIVO INTEIRO, e a diferenca e o que torna o caso util: o arquivo MUDA no
    commit do conserto (e tem de mudar -- e nele que a gaveta passa a declarar o lado), e comparar o
    arquivo daria vermelho sem dizer nada. Comparado bloco a bloco, o caso afirma exatamente o que a PR
    promete: o que muda e a DECLARACAO, e nenhuma das regras de entrada.

    O LADO ANTIGO E LIDO DO BLOB, nunca redigitado: sete blocos redigitados a mao erram um byte em
    algum, e o byte errado vira "a regra antiga" contra a qual tudo e conferido.

    Motivo esperado, se falhar: alguem estreitou (ou alargou) uma regra de gaveta no caminho. Quando
    isso for intencional, o numero da gaveta ou da forma se move e o caso que o prende reprova junto --
    e a mudanca vai para o corpo da PR com a medida, nunca sozinha.
    """
    da_ancora = _blocos(_fonte_da_ancora(), BLOCOS_DE_REGRA)
    de_hoje = _blocos((inv.RAIZ / ARQUIVO_DO_INVENTARIO).read_text(encoding="utf-8"), BLOCOS_DE_REGRA)
    faltando = sorted(set(BLOCOS_DE_REGRA) - set(da_ancora))
    assert not faltando, f"bloco(s) que nao existem em {ANCORA[:7]}: {faltando}"
    sumidos = sorted(set(BLOCOS_DE_REGRA) - set(de_hoje))
    assert not sumidos, f"bloco(s) de regra que sumiram nesta PR: {sumidos}"
    diferentes = sorted(nome for nome in BLOCOS_DE_REGRA if da_ancora[nome] != de_hoje[nome])
    assert not diferentes, (
        f"bloco(s) de regra que mudaram em relacao a {ANCORA[:7]}: {diferentes}. Esta PR nao pode "
        "estreitar nem alargar criterio de gaveta -- o que ela muda e a DECLARACAO do lado.")


@sem_tela
def test_o_criterio_de_entrada_da_gaveta_catalogo_e_o_da_ancora():
    """A metade que aceita cada literal e EXATAMENTE a que a ancora aceitava, literal a literal.

    A VERSAO DA ANCORA E EXECUTADA, nao redigitada nem relida: o segmento de fonte daquele commit e
    compilado e chamado, com o MESMO catalogo que a arvore de hoje le. Comparar as duas por inspecao
    seria comparar uma copia com ela mesma; comparar por descricao seria acreditar nesta docstring.

    E A COMPARACAO E SOBRE O UNIVERSO INTEIRO, e nao sobre uma amostra: o que o caso afirma e que o
    CONJUNTO que entra na gaveta e identico, e conjunto so se compara inteiro.

    Motivo esperado, se falhar: alguem mexeu no `or` das tres metades. Acrescentar metade ALARGA a
    gaveta (e absolve mais divida em silencio); tirar metade a ESTREITA (e manda 60 gemeos congelados
    de `rotulos_auditoria.py` para a conta de divida de alguma superficie).
    """
    segmento = _blocos(_fonte_da_ancora(), ("_do_catalogo_tem",)).get("_do_catalogo_tem")
    assert segmento, f"`_do_catalogo_tem` nao existe em {ANCORA[:7]}"
    espaco: dict = {"_do_catalogo": inv._do_catalogo}
    exec(compile(segmento, f"<{ANCORA[:7]}:_do_catalogo_tem>", "exec"), espaco)
    da_ancora = espaco["_do_catalogo_tem"]
    # A PROVA DE QUE SAO DUAS FUNCOES, e nao uma lida duas vezes: sem isto, o caso compararia a arvore
    # de hoje com ela mesma e passaria a vazio.
    assert da_ancora is not inv._do_catalogo_tem, "a versao da ancora e a de hoje sao a MESMA funcao"
    divergentes = [literal for literal in inv.literais_do_universo()
                   if bool(da_ancora(literal.texto)) != bool(_metade(literal.texto))]
    assert not divergentes, (
        f"{len(divergentes)} literal(is) em que o criterio de entrada divergiu da ancora, o primeiro "
        f"em {divergentes[0].arquivo}:{divergentes[0].linha}")
    # E AS DUAS CENAS QUE TEM DE DIVERGIR: sem elas, a igualdade acima passaria igual com as duas
    # funcoes devolvendo sempre a mesma coisa.
    chaves, _valores, _prefixos = inv._do_catalogo()
    uma_chave = sorted(chaves)[0]
    assert da_ancora(uma_chave) and _metade(uma_chave), (
        "nem a ancora nem a medida daqui aceitam uma chave do catalogo: a comparacao mediria nada")
    inventado = "\x00 nenhum catalogo tem este texto \x00"
    assert not da_ancora(inventado) and not _metade(inventado), (
        "as duas aceitam um texto inventado: a comparacao mediria nada")


# ================================================================================================
# CAMADA 2 -- O LADO DE CADA LITERAL, POR SITIO E DERIVADO
# ================================================================================================
#
# MEDIDO EM `26cc72a`, e os quatro numeros somam a gaveta inteira. Os dois primeiros sao as duas
# primeiras metades (o literal E chave, ou e PEDACO de chave montada por f-string) e nao tem lado: nao
# ha dois lados quando o literal e a propria chave.
#
# A ESCALA QUE A E2a MEDIU EM `84b2dd1` ERA 882 NA GAVETA E 585 POR COINCIDENCIA, com 519 em arquivo
# com pino. RE-MEDIDA AQUI, sobre `26cc72a`, ela e 1.043 e 674, com 569 em arquivo com pino -- e a
# diferenca nao e correcao do numero daquela PR: entre as duas arvores entraram a E3a (que poe 223
# frases do dossie no catalogo) e a propria E2a (que poe as 31 do cromo do painel). Numero medido em
# outra arvore nao entra em declaracao nenhuma aqui.
METADES_DA_GAVETA = {
    METADE_CHAVE: 336,
    METADE_PREFIXO: 33,
    LADO_GEMEO: 260,
    LADO_HOMONIMO: 414,
}
LITERAIS_DA_GAVETA_CATALOGO = 1043
POR_COINCIDENCIA_DE_VALOR = 674
POR_COINCIDENCIA_EM_ARQUIVO_COM_PINO = 569

# OS GEMEOS CONGELADOS, POR CASO QUE OS MANTEM IGUAIS. Esta tabela nao e a declaracao: a declaracao e a
# varredura, e esta e a MEDIDA dela, pinada por igualdade. A diferenca importa -- se a varredura deixar
# de achar uma testemunha, este caso reprova NOMEANDO o caso que sumiu, em vez de o literal escorregar
# calado para o lado homonimo (ou, pior, para o lado nenhum).
#
# E SAO OITO CASOS, de QUATRO arquivos de teste diferentes, e isso e o que mostra que a varredura nao
# foi escrita em volta de um exemplo so: ela acha as DUAS formas de testemunha que esta arvore tem --
# igualdade direta com o catalogo e igualdade com o lado antigo ancorado.
GEMEOS_POR_CASO = {
    # As 93 frases das tabelas de rotulo de coluna: `rotulos.PHRASES` (50), `rotulos.PORTUGUESE` (31),
    # `rotulos.ENGLISH` (11) e `rotulos.FEMININE` (1). O caso compara as tabelas do modulo com a
    # familia `rotulos.coluna.*` do catalogo, nos dois sentidos.
    "test_rotulos_por_idioma.py::test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo": 93,
    # OS 60 DE `rotulos_auditoria.py`, que sao o caso que proibe estreitar a regra. O caso compara a
    # familia `enum.*` com `rotulos_auditoria.ENUMS`; os 60 literais moram nas NOVE tabelas de que
    # `ENUMS` e montado, e em `GRAVADOS_0_22`, que e o mapa inverso delas.
    "test_catalogo_do_resumo.py::test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria": 60,
    # Os 56 de `negocio.ROLES` -- os nomes dos papeis de coluna --, contra `negocio.papel.*`.
    "test_catalogo_do_resumo.py::test_os_rotulos_de_papel_do_catalogo_sao_exatamente_os_de_negocio_roles": 56,
    # Os 31 nomes de evento da trilha, de `audit.EVENT_NAMES`. ESTA E A SEGUNDA FORMA DE TESTEMUNHA: o
    # caso compara o que o pacote da ANCORA produz (o literal escrito a mao naquele commit) com o que a
    # arvore de hoje produz (renderizado do catalogo, por `_mensagem_do_evento`). Sem esta segunda
    # forma, os 31 ficariam sem lado -- e eles sao gemeo com testemunha, nao homonimo.
    "test_frases_do_dossie.py::test_os_nomes_de_evento_da_trilha_saem_identicos_a_ancora": 31,
    # As 10 legendas de painel congeladas, que a testemunha alcanca por uma TABELA de pares
    # `(modulo, constante, chave)` percorrida com `getattr`. A varredura segue o par por LINHA da
    # tabela: sem isso, cinco modulos vezes dez constantes dariam cinquenta sitios, e quarenta nao
    # existem.
    "test_catalogo_do_resumo.py::test_cada_legenda_de_painel_congelada_bate_com_a_chave_do_catalogo": 10,
    # As quatro palavras de forca de correlacao, escritas DENTRO de `correlacao.strength`. O caso
    # compara, parametrizado em `rho`, o texto que o catalogo da para aquela forca com a palavra que a
    # funcao devolve.
    "test_catalogo_do_resumo.py::test_toda_palavra_de_strength_tem_codigo_e_o_codigo_tem_chave": 4,
    "test_frases_do_dossie.py::test_o_checklist_sai_identico_a_ancora": 3,
    "test_catalogo_do_resumo.py::test_as_palavras_de_entidade_do_catalogo_sao_as_de_entity_words": 3,
}


@sem_tela
def test_a_terceira_metade_da_gaveta_catalogo_tem_a_escala_medida_nesta_arvore():
    """Quantos literais estao na gaveta SO por coincidencia de valor, e quantos em arquivo com pino.

    POR QUE OS DOIS NUMEROS, e nao um: 674 diz o tamanho da terceira metade, e 569 diz quanto dela cai
    em arquivo que alguma superficie DECLARA -- isto e, quanta divida declarada esta subestimada. O
    segundo e o que torna o defeito consequencia e nao curiosidade.

    Motivo esperado, se falhar: o catalogo ganhou (ou perdeu) valor que coincide com literal do fonte.
    Valor CURTO novo e o que move este numero mais depressa: `Erro`, `Tema`, `estavel`, `meta`.
    """
    da_gaveta = [lit for lit in inv.literais_do_universo() if inv.gaveta(lit)[0] == inv.CATALOGO]
    assert len(da_gaveta) == LITERAIS_DA_GAVETA_CATALOGO, f"{len(da_gaveta)} na gaveta CATALOGO"
    coincidencia = [lit for lit in da_gaveta if _metade(lit.texto) == METADE_VALOR]
    assert len(coincidencia) == POR_COINCIDENCIA_DE_VALOR, (
        f"{len(coincidencia)} literal(is) na gaveta so por coincidencia com um valor")
    com_pino = [lit for lit in coincidencia if lit.arquivo in inv.fora_declarado()]
    assert len(com_pino) == POR_COINCIDENCIA_EM_ARQUIVO_COM_PINO, (
        f"{len(com_pino)} deles em arquivo COM pino de superficie")


@sem_tela
def test_cada_literal_da_terceira_metade_cai_em_um_dos_dois_lados_e_a_soma_fecha_a_gaveta():
    """As quatro metades/lados com contagem exata, e a SOMA fechando a gaveta inteira.

    A SOMA E A PARTE QUE IMPORTA, pelo mesmo motivo de `test_a_particao_por_gaveta_e_exata_e_soma_o
    _universo`: contagem por lado sem a soma deixaria um literal cair em dois lados (ou em nenhum) sem
    nada reprovar. Com a soma, a declaracao e verificada como PARTICAO e nao como coletanea de numeros.

    Motivo esperado, se falhar: um literal mudou de lado. Se foi porque uma testemunha nasceu ou
    morreu, `GEMEOS_POR_CASO` reprova junto e diz qual; se foi porque o produto ganhou prosa nova
    homonima de um valor, o pino daquela superficie reprova junto e diz onde.
    """
    medido = {lado: sum(quem.values()) for lado, quem in _por_lado(inv.literais_do_universo()).items()}
    assert medido == METADES_DA_GAVETA, f"a gaveta CATALOGO por lado: {medido}"
    assert sum(METADES_DA_GAVETA.values()) == LITERAIS_DA_GAVETA_CATALOGO


@sem_tela
def test_nenhum_literal_da_gaveta_catalogo_fica_sem_lado():
    """Literal na metade de coincidencia que nao cai em NENHUM dos dois lados REPROVA, nomeando.

    POR QUE ISTO E CASO SEPARADO da soma acima: a soma fecharia igual com um lado "indeciso" entre as
    chaves do dicionario. Aqui o que se afirma e que o lado indeciso esta VAZIO -- e a mensagem nomeia
    arquivo e literal, que e o que permite decidir o caso em vez de adivinhar.

    Motivo esperado, se falhar: nasceu um literal que coincide com um valor do catalogo, num arquivo
    que NENHUMA superficie declara (nem em `ARQUIVOS`, nem em `ARQUIVOS_MIGRADOS`) e que nenhuma
    testemunha alcanca. A resposta certa NAO e escolher um lado: e dizer de quem e aquele arquivo, ou
    escrever a testemunha que mantem os dois lados iguais.
    """
    sobrando = _sem_lado(inv.literais_do_universo())
    assert not sobrando, (
        f"{len(sobrando)} literal(is) da gaveta CATALOGO sem lado nenhum:\n"
        + "\n".join(f"  {lit.arquivo}:{lit.linha} ::{lit.dono}" for lit in sobrando[:20]))


@sem_tela
def test_cada_gemeo_congelado_tem_caso_que_o_mantem_igual_e_o_caso_existe():
    """Cada gemeo vem com o NOME do caso que o sustenta, e o caso existe de verdade na suite.

    DUAS COBRANCAS, e a segunda e a que impede a declaracao de envelhecer: contagem por caso (alargar a
    varredura move um numero e reprova nomeando o caso) e EXISTENCIA do caso (nome que aponta para caso
    renomeado e absolvicao assinada por quem nao existe mais).

    Motivo esperado, se falhar: uma testemunha foi renomeada ou removida, ou a varredura passou a achar
    mais (ou menos) sitios.
    """
    medido = _por_lado(inv.literais_do_universo())[LADO_GEMEO]
    assert medido == GEMEOS_POR_CASO, f"gemeos por caso: {medido}"
    for identificador in sorted(GEMEOS_POR_CASO):
        arquivo, caso = identificador.split("::")
        fonte = (inv.PASTA_DOS_PINOS / arquivo).read_text(encoding="utf-8")
        nomes = {no.name for no in ast.walk(ast.parse(fonte, filename=arquivo))
                 if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))}
        assert caso in nomes, f"{identificador}: o caso nao existe mais em {arquivo}"


def test_a_varredura_de_testemunhas_sai_do_disco_e_nao_de_lista():
    """As testemunhas sao descobertas pelo GLOB da pasta de testes, e nenhuma lista as enumera.

    POR QUE ISTO E CASO. "Lista a mao apresentada como enumeracao completa" e a classe de defeito mais
    repetida desta serie -- a tabela do cofre, `CAMPOS_DE_IDENTIDADE`, `SUFIXOS_LIDOS`,
    `FURO_DECLARADO`, o alcance do oraculo, e seria a SEXTA aqui. O caso afirma que a varredura alcanca
    a suite inteira, e nao um recorte dela.

    Motivo esperado, se falhar: alguem pos uma lista de arquivos de teste dentro do varredor, ou o glob
    deixou de alcancar a pasta.
    """
    do_disco = {caminho.name for caminho in inv.PASTA_DOS_PINOS.glob("*.py")}
    varridos = {caminho.name for caminho in testemunhas._arquivos_de_teste()}
    assert varridos == do_disco, (
        f"a varredura nao alcanca a pasta inteira: so no disco {sorted(do_disco - varridos)}, "
        f"so na varredura {sorted(varridos - do_disco)}")
    assert len(varridos) > 80, f"a varredura achou {len(varridos)} arquivo(s): leitura suspeita"
    achadas = testemunhas.testemunhas()
    de_quantos = len({identificador.split("::")[0] for identificador in achadas})
    assert de_quantos >= 4, (
        f"as testemunhas achadas vem de {de_quantos} arquivo(s) de teste. Varredura que so acha "
        "testemunha num arquivo foi escrita em volta de um exemplo.")


# ================================================================================================
# CAMADA 3 -- A DIVIDA ABSOLVIDA. E ESTA E A CARACTERIZACAO QUE O CONSERTO INVERTE
# ================================================================================================
#
# MEDIDO EM `26cc72a`, por arquivo e por superficie. Cada um destes literais e prosa em portugues,
# escrita a mao, que alguma superficie DEVE traduzir -- e que nenhuma conta hoje.
HOMONIMOS_POR_SUPERFICIE = {
    "relatorio": 165,
    "tela": 125,
    "dossie": 73,
    "painel": 40,
    "graficos": 11,
    # ZERO, e o zero e declaracao e nao ausencia: `pinos_rotulo.py` declara `rotulos.py`, que tem 93
    # gemeos congelados e NENHUM homonimo -- as tabelas de rotulo de coluna sao espelhadas pelo
    # catalogo de proposito, e e o caso de `test_rotulos_por_idioma.py` que as mantem iguais.
    "rotulo": 0,
}
HOMONIMOS_MEDIDOS = 414
ARQUIVOS_COM_HOMONIMO = 31


@sem_tela
def test_o_homonimo_de_cada_superficie_e_exato_e_a_soma_fecha_o_lado():
    """Quanto cada superficie DEVE por homonimia, por igualdade, e a soma fechando o lado.

    Motivo esperado, se falhar: a divida de homonimia de uma superficie mudou de tamanho. Numero que
    SOBE e prosa nova homonima de um valor; numero que DESCE e ou migracao de verdade (e ai o pino de
    prosa desce junto) ou absolvicao -- e absolvicao e o defeito.
    """
    medido: dict[str, int] = {superficie: 0 for superficie in inv.pinos_por_superficie()}
    for arquivo, quantos in _homonimos_por_arquivo(inv.literais_do_universo()).items():
        medido[_superficie_por_arquivo()[arquivo]] += quantos
    assert medido == HOMONIMOS_POR_SUPERFICIE, f"homonimo por superficie: {medido}"
    assert sum(HOMONIMOS_POR_SUPERFICIE.values()) == HOMONIMOS_MEDIDOS


@sem_tela
def test_a_divida_de_homonimia_nao_e_contada_por_pino_nenhum():
    """A CARACTERIZACAO: 414 literais de 31 arquivos devem traducao, e nenhum pino os conta.

    AS TRES AFIRMACOES, e as tres caem juntas no commit do conserto:
      - a gaveta CATALOGO nao declara lado nenhum -- ela tem um numero so;
      - nenhum pino tem onde declarar homonimo (`HOMONIMOS` nao existe em nenhum dos seis);
      - e o que cada pino declara (`Pendencia.prosa`) e exatamente a gaveta FORA, sem os homonimos.

    A TERCEIRA E A QUE MEDE O TAMANHO DO BURACO: para cada um dos 31 arquivos, o que o pino diz e
    MENOR que a divida de verdade, e a diferenca e o numero de homonimos daquele arquivo.

    Motivo esperado, se falhar: o conserto entrou. Entao `A_GAVETA_DECLARA_O_LADO` vira `True`, estas
    tres asercoes invertem, e o que passa a ser cobrado e a igualdade entre o declarado e o medido.
    """
    assert A_GAVETA_DECLARA_O_LADO is False, (
        "a caracterizacao diz que a gaveta nao declara lado, e ela ja declara: inverta este caso")
    assert not hasattr(inv, "lado_do_catalogo"), (
        "`inventario_de_texto` ja tem `lado_do_catalogo`: o conserto entrou e esta caracterizacao "
        "tem de ser invertida no mesmo commit")
    sem_onde_declarar = sorted(
        superficie for superficie, modulo in inv.pinos_por_superficie().items()
        if not hasattr(modulo, "HOMONIMOS"))
    assert len(sem_onde_declarar) == len(inv.pinos_por_superficie()), (
        f"pino(s) que ja declaram homonimo: "
        f"{sorted(set(inv.pinos_por_superficie()) - set(sem_onde_declarar))}")
    literais = inv.literais_do_universo()
    prosa = inv.prosa_por_arquivo(literais)
    homonimos = _homonimos_por_arquivo(literais)
    assert len(homonimos) == ARQUIVOS_COM_HOMONIMO, f"{len(homonimos)} arquivo(s) com homonimo"
    assert sum(homonimos.values()) == HOMONIMOS_MEDIDOS
    declarado = {arquivo: pendencia.prosa
                 for arquivo, (_, pendencia) in inv.fora_declarado().items()}
    absolvido: dict[str, int] = {}
    for arquivo, quantos in sorted(homonimos.items()):
        divida = prosa.get(arquivo, 0) + quantos
        assert declarado.get(arquivo, 0) == prosa.get(arquivo, 0), (
            f"{arquivo}: o pino declara {declarado.get(arquivo, 0)} e a gaveta FORA mede "
            f"{prosa.get(arquivo, 0)}")
        assert declarado.get(arquivo, 0) < divida, (
            f"{arquivo}: o pino ja cobre a divida inteira ({divida}); nao ha o que absolver aqui")
        absolvido[arquivo] = quantos
    assert sum(absolvido.values()) == HOMONIMOS_MEDIDOS


# ================================================================================================
# CAMADA 4 -- O CONTROLE DE NAO-VACUIDADE, EM TRES ESTADOS NA MESMA EXECUCAO
# ================================================================================================
#
# MEDIDO EM `26cc72a`. Com a declaracao de gemeos ESVAZIADA, os 260 gemeos se partem em dois, e e por
# isso que o controle tem dois numeros e nao um:
#
#   194 CAEM NO LADO HOMONIMO, porque o arquivo deles tem superficie dona, e a divida de homonimia sobe
#   exatamente 194 -- nem "mudou", nem "subiu": o numero exato.
#
#   66 FICAM SEM LADO NENHUM, e eles nomeiam os tres arquivos que NENHUMA superficie declara:
#   `rotulos_auditoria.py` (60), `correlacao.py` (4) e `projecao.py` (2). Isto e o controle mostrando a
#   guarda do lado nenhum REPROVANDO de verdade -- guarda que nunca foi vista reprovando e promessa.
GEMEOS_QUE_VIRAM_HOMONIMO_SEM_A_DECLARACAO = 194
GEMEOS_SEM_SUPERFICIE_DONA = 66
ARQUIVOS_SEM_SUPERFICIE_DONA = {"rotulos_auditoria.py": 60, "correlacao.py": 4, "projecao.py": 2}


@sem_tela
def test_o_controle_de_nao_vacuidade_mede_os_tres_estados_e_volta_ao_inicial(monkeypatch):
    """Com a declaracao como esta, com ela ESVAZIADA, e a VOLTA -- os tres na mesma execucao.

    POR QUE A VOLTA NAO E CERIMONIA, e e a licao que esta serie ja pagou: `lru_cache` atravessando a
    cena faria o terceiro estado medir o SEGUNDO de novo, e a cena passaria verde sobre nada. A volta
    afirma que a declaracao foi mesmo desligada e religada, e que o instrumento responde aos dois.

    E A DIFERENCA E COMPARADA COM O NUMERO EXATO, nunca com "mudou": "a divida subiu" passaria verde
    com um literal a mais, e o que esta declaracao vale sao 260.

    Motivo esperado, se falhar: a declaracao de gemeos deixou de ser consultada por quem declara o
    lado (e ai o lado gemeo seria constante, e a PR nao mediria nada), ou um cache nao foi atravessado.
    """
    literais = inv.literais_do_universo()

    antes = _por_lado(literais)
    homonimo_antes = sum(_homonimos_por_arquivo(literais).values())
    assert sum(antes[LADO_GEMEO].values()) == sum(GEMEOS_POR_CASO.values())
    assert not _sem_lado(literais)

    monkeypatch.setattr(testemunhas, "textos_mantidos_iguais", dict)
    vazio = _por_lado(literais)
    sobrando = _sem_lado(literais)
    assert LADO_GEMEO not in vazio, (
        "com a declaracao esvaziada ainda sobrou gemeo congelado: o lado nao sai da varredura")
    subida = sum(_homonimos_por_arquivo(literais).values()) - homonimo_antes
    assert subida == GEMEOS_QUE_VIRAM_HOMONIMO_SEM_A_DECLARACAO, (
        f"a divida de homonimia subiu {subida} com a declaracao esvaziada, e a declaracao vale "
        f"{GEMEOS_QUE_VIRAM_HOMONIMO_SEM_A_DECLARACAO} nos arquivos que tem superficie dona")
    assert len(sobrando) == GEMEOS_SEM_SUPERFICIE_DONA, f"{len(sobrando)} literal(is) sem lado"
    por_arquivo: dict[str, int] = {}
    for literal in sobrando:
        por_arquivo[literal.arquivo] = por_arquivo.get(literal.arquivo, 0) + 1
    assert por_arquivo == ARQUIVOS_SEM_SUPERFICIE_DONA, f"sem lado, por arquivo: {por_arquivo}"
    assert (GEMEOS_QUE_VIRAM_HOMONIMO_SEM_A_DECLARACAO + GEMEOS_SEM_SUPERFICIE_DONA
            == sum(GEMEOS_POR_CASO.values())), "os dois pedacos nao somam a declaracao inteira"

    monkeypatch.undo()
    depois = _por_lado(literais)
    assert depois == antes, (
        "o terceiro estado nao voltou ao primeiro: algum cache atravessou a cena e os dois primeiros "
        "estados mediram a mesma coisa")
    assert not _sem_lado(literais)
    assert sum(_homonimos_por_arquivo(literais).values()) == homonimo_antes


# ================================================================================================
# AS CENAS QUE TEM DE REPROVAR -- guarda que nunca foi vista reprovando e promessa
# ================================================================================================

@sem_tela
def test_frase_homonima_plantada_em_arquivo_sem_dona_fica_sem_lado():
    """Uma frase que COINCIDE com um valor, plantada onde ninguem a reivindica, nao escolhe lado.

    A CENA E SINTETICA e nao toca o produto: ela monta um literal e o passa ao instrumento, exatamente
    como `test_frase_plantada_em_arquivo_novo_nao_tem_gaveta` faz com as gavetas.

    Motivo esperado, se falhar: o lado homonimo passou a ser escolhido por OMISSAO -- isto e, a
    pergunta "de quem e este arquivo?" deixou de ser feita --, e ai divida iria para o colo de ninguem.
    """
    _chaves, valores, _prefixos = inv._do_catalogo()
    plantado = inv.Literal("um_arquivo_que_ninguem_declarou.py", "plantado", 1, sorted(valores)[0], "")
    assert inv.gaveta(plantado)[0] == inv.CATALOGO, (
        "a cena nao entrou na gaveta CATALOGO: ela nao mede o que promete")
    assert _lado(plantado) == (METADE_VALOR, ""), f"a cena plantada escolheu um lado: {_lado(plantado)}"
    assert _sem_lado((plantado,)) == [plantado]


@sem_tela
def test_a_mesma_frase_em_arquivo_com_dona_cai_em_homonimo_e_vira_divida():
    """A MESMA frase, num arquivo que uma superficie declara, conta como divida DAQUELA superficie.

    O PAR COM A CENA ACIMA e o que mostra que o criterio e o DONO do arquivo, e nao o texto: o literal e
    o mesmo byte a byte, e so o endereco muda.

    Motivo esperado, se falhar: a divida de homonimia parou de ser cobrada de quem possui o arquivo.
    """
    _chaves, valores, _prefixos = inv._do_catalogo()
    arquivo, (superficie, _pendencia) = sorted(inv.fora_declarado().items())[0]
    plantado = inv.Literal(arquivo, "plantado", 1, sorted(valores)[0], "")
    assert _lado(plantado) == (LADO_HOMONIMO, superficie)
    assert _homonimos_por_arquivo((plantado,)) == {arquivo: 1}


@sem_tela
def test_literal_que_e_chave_nao_tem_lado_e_nao_vira_divida():
    """A primeira metade da gaveta nao tem dois lados: o literal E a chave, e chave nao e prosa.

    Motivo esperado, se falhar: a declaracao de lado passou a alcancar a metade de chave, e ai toda
    chave citada pelo fonte viraria divida de traducao da superficie que a cita -- o oposto do que
    citar uma chave significa.
    """
    chaves, _valores, _prefixos = inv._do_catalogo()
    arquivo = sorted(inv.fora_declarado())[0]
    plantado = inv.Literal(arquivo, "plantado", 1, sorted(chaves)[0], "")
    assert _lado(plantado) == (METADE_CHAVE, "")
    assert _homonimos_por_arquivo((plantado,)) == {}
    assert not _sem_lado((plantado,))
