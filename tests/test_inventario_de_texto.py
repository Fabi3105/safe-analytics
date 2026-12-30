"""(P3) A PARTICAO TOTAL DO PRODUTO E DA TELA, e a prova de que a varredura ALCANCA o que diz alcancar.

ESTA E A TESTEMUNHA DO INSTRUMENTO DE UNIVERSO, e a ancora dela e `9f49bdc` -- o sha da `main` em que
esta PR nasceu. Todo numero pinado aqui foi medido naquela arvore, com a arvore conferida limpa antes.

O QUE ELA AFIRMA, em tres camadas, e a ordem importa:

  1. ALCANCE. O universo sai do DISCO, nao de lista: `rglob("*.py")` sobre o pacote e `rglob("*")`
     sobre os fontes da tela. Arquivo novo entra sozinho; arquivo da tela sem parser tem de estar
     declarado com motivo. Esta camada vem primeiro porque sem ela as outras duas sao contagem certa
     sobre o conjunto errado, que e a forma que a lista a mao assume depois de fechada -- e e a classe
     de defeito mais repetida desta serie.
  2. PARTICAO. Todo literal cai em exatamente uma gaveta. Literal sem gaveta reprova NOMEANDO arquivo,
     linha e texto.
  3. PINO. Cada contagem e pinada POR IGUALDADE, nunca como piso, e a gaveta tecnica e pinada POR
     FORMA -- porque uma gaveta tecnica com um numero so fecha a particao sem medir nada.

E UMA QUARTA, QUE NAO E CAMADA E SIM CONTROLE: as cenas que TEM de reprovar. Frase portuguesa plantada
num sitio qualquer nao pode cair em gaveta nenhuma; arquivo novo nao declarado nao pode passar; regra
tecnica alargada tem de mover um numero. Guarda que nunca foi vista reprovando e promessa, nao prova.
"""

from __future__ import annotations

import ast

import pytest

import inventario_de_texto as inv
import recorte_do_resumo as rec
import test_catalogo_do_resumo as cat

sem_tela = pytest.mark.skipif(bool(inv.tela_parseavel()), reason=inv.tela_parseavel() or "")

# O SHA DA `main` SOBRE A QUAL ESTA PR ESTA. Toda testemunha daqui se ancora nele, e nenhum numero foi
# copiado de plano nenhum: todos sao medidos nesta arvore.
#
# A ANCORA MUDOU NO REBASE, de `9f49bdc` para `98b95a5`, e a troca NAO foi no palpite -- ancora que
# muda de sha sem conferencia e como nao ter ancora. O que a conferiu esta logo abaixo, em
# `test_o_universo_do_produto_na_ancora_e_o_numero_que_esta_prosa_diz`: os literais do produto sao
# lidos DOS BLOBS da ancora, por `git show`, e conferidos contra `LITERAIS_DO_PRODUTO_NA_ANCORA`.
# Medido na troca: 55 modulos e 16.400 literais.
#
# ATE A PR DO PERFIL REUSADO aquele caso comparava a ancora com a ARVORE DE TRABALHO, e nao com um
# numero proprio. A troca esta explicada la e em `LITERAIS_DO_PRODUTO_NA_ANCORA`, com a medida: a
# comparacao de dois lados vivos nao distingue "a ancora mudou" de "o produto mudou", e reprova sem
# saida qualquer PR que toque literal de produto.
ANCORA = "98b95a5258d84e19b08f382b97aa9e328facbe3a"


# ================================================================================================
# CAMADA 1 -- O ALCANCE
# ================================================================================================

# 54 -> 55 com `relogio.py`, que a PR do INSTANTE CARIMBADO trouxe. Ele entra no universo pelo `rglob`
# e NAO entra em gaveta nenhuma, porque nao tem literal nenhum para classificar: medido, as duas unicas
# constantes de string dele sao docstring (a do modulo e a de `agora`), e docstring sai antes da
# particao. E a resposta certa do instrumento a um modulo novo -- ele conta no universo e some da
# particao, sem ninguem precisar declarar nada.
MODULOS_MEDIDOS = 55
ARQUIVOS_DA_TELA_MEDIDOS = 15
ARQUIVOS_DA_TELA_COM_PARSER = 14


def test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio():
    """A ancora declarada no cabecalho EXISTE, e e ancestral do head.

    POR QUE ISTO E CASO E NAO SO UM COMENTARIO. A regra do projeto manda ancorar cada testemunha no sha
    da `main` em que a PR nasce, e sha escrito a mao em prosa nao e conferido por nada -- o achado da
    rodada 1 da auditoria da PR C foi exatamente esse: um catalogo declarava `origem` apontando para um
    commit que so existiu numa branch local antes de um rebase, e nada validava o campo. Aqui a ancora
    e o que diz EM QUE ARVORE os numeros abaixo foram medidos; se ela nao existe, a afirmacao nao tem
    endereco.

    Motivo esperado, se falhar: a ancora foi copiada errada, ou aponta para um commit que so existiu
    numa branch local (artefato de rebase, nunca publicado).
    """
    import subprocess

    tipo = subprocess.run(["git", "cat-file", "-t", ANCORA], cwd=inv.RAIZ,
                          capture_output=True, text=True)
    assert tipo.returncode == 0 and tipo.stdout.strip() == "commit", (
        f"a ancora {ANCORA[:7]} nao e um commit alcancavel neste repositorio: {tipo.stderr.strip()}")
    ancestral = subprocess.run(["git", "merge-base", "--is-ancestor", ANCORA, "HEAD"], cwd=inv.RAIZ,
                               capture_output=True, text=True)
    assert ancestral.returncode == 0, (
        f"a ancora {ANCORA[:7]} nao e ancestral do head. QUEM ESTA ERRADO E A ANCORA, nao a arvore: "
        f"esta branch nao contem o commit que `ANCORA` nomeia, entao `LITERAIS_DO_PRODUTO_NA_ANCORA` "
        f"foi medido num lugar que ninguem aqui consegue reler. Reaponte `ANCORA` para a `main` em que "
        f"esta PR esta e remeda o numero da ancora -- os pinos da arvore de trabalho nao se mexem por "
        f"causa disto")


def _literais_do_produto_na_revisao(revisao: str) -> tuple[int, int]:
    """(modulos, literais) do pacote NUMA REVISAO DO GIT, lidos dos blobs. Nunca da arvore de trabalho.

    O mesmo filtro de docstring e de letra do instrumento, aplicado a fonte que `git show` devolve.
    Parametrizado pela revisao de proposito: e o que permite provar que a leitura LE -- apontada para
    duas revisoes diferentes, ela tem de responder dois numeros diferentes.

    LEITURA VAZIA REPROVA AQUI, com mensagem propria, em vez de virar um zero que a comparacao de
    numero rejeita por acidente de aritmetica. Clone raso, caminho renomeado ou filtro que parou de
    casar sao todos "a leitura quebrou", e no dia em que isso acontecer o numero pareceria apenas
    desatualizado -- que e a leitura errada do vermelho, e a cara.
    """
    import subprocess

    arvore_do_git = subprocess.run(["git", "ls-tree", "-r", "--name-only", revisao, "src/safe_analytics/"],
                                   cwd=inv.RAIZ, capture_output=True, text=True)
    assert arvore_do_git.returncode == 0, (
        f"nao consegui listar `src/safe_analytics/` em {revisao[:7]}: {arvore_do_git.stderr.strip()}. "
        f"A LEITURA QUEBROU -- isto nao e numero desatualizado")
    modulos = [nome for nome in arvore_do_git.stdout.split() if nome.endswith(".py")]
    assert modulos, (
        f"a leitura de {revisao[:7]} devolveu ZERO modulo em `src/safe_analytics/`. A LEITURA "
        f"QUEBROU, e nao o numero: clone raso (sem o objeto da revisao), pasta do pacote renomeada, "
        f"ou a revisao nao tem o pacote. Sem isto, a contagem sairia 0 e o vermelho pareceria so "
        f"'numero desatualizado'")
    total = 0
    for caminho in modulos:
        blob = subprocess.run(["git", "show", f"{revisao}:{caminho}"], cwd=inv.RAIZ, capture_output=True)
        assert blob.returncode == 0, (
            f"nao consegui ler o blob de {caminho} em {revisao[:7]}: {blob.stderr.decode().strip()}. "
            f"A LEITURA QUEBROU")
        fonte = blob.stdout.decode("utf-8")
        assert fonte.strip(), f"o blob de {caminho} em {revisao[:7]} veio VAZIO: a leitura quebrou"
        arvore = ast.parse(fonte, filename=caminho)
        pular = inv._ids_de_docstring(arvore)
        total += sum(1 for no in ast.walk(arvore)
                     if isinstance(no, ast.Constant) and isinstance(no.value, str)
                     and id(no) not in pular and inv.tem_letra(no.value))
    assert total, (
        f"a leitura de {revisao[:7]} achou {len(modulos)} modulo(s) e NENHUM literal. A LEITURA "
        f"QUEBROU: o filtro de docstring ou o de letra parou de casar, e o pino pareceria so velho")
    return len(modulos), total


def test_o_universo_do_produto_na_ancora_e_o_numero_que_esta_prosa_diz():
    """A CONFERENCIA DA ANCORA: a arvore que `ANCORA` nomeia tem o universo que `..._NA_ANCORA` diz.

    AS DUAS MEDIDAS SAO DE DUAS ARVORES, e esta e a regra inteira:

      - `LITERAIS_DO_PRODUTO_NA_ANCORA` e medido DOS BLOBS de `ANCORA`, por `git show`. Ele so se move
        quando a ANCORA se move.
      - `LITERAIS_DO_PRODUTO` e medido da ARVORE DE TRABALHO, de `src/safe_analytics/` no disco, e tem
        caso proprio em `test_o_tamanho_do_universo_e_exato_dos_dois_lados`. Ele so se move quando o
        PRODUTO muda.
      - Os dois nunca se movem pela mesma razao, e e por isso que cada vermelho diz qual das duas
        coisas aconteceu.

    POR QUE SAO DOIS, e isto e ACHADO da PR do perfil reusado, nao ajuste de conveniencia. Ate ali este
    caso comparava a contagem da ancora com a da ARVORE DE TRABALHO -- um numero so carregando duas
    afirmacoes diferentes ("a ancora e a arvore certa" e "o produto nao mudou"), e so a primeira era a
    que esta prosa prometia medir. Enquanto o produto estava congelado os dois lados se moviam juntos e
    o caso nao distinguia nada; e no primeiro commit que tocasse o produto ele reprovava SEM SAIDA. A
    saida que esta prosa oferecia, reancorar, NAO EXISTE para uma PR que toca o produto: nao ha
    ancestral do head cuja arvore ja contenha o literal que a PR esta introduzindo, e o unico commit
    que o teria e o proprio commit ainda nao escrito. Medido la: o conserto do perfil reusado
    acrescenta 11 literais de produto (as nove chaves do perfil que `profiler.reaplicar_instante`
    acessa, duas delas duas vezes; zero removidos).

    A LEITURA E PROVADA, nao suposta. Pino que substitui uma comparacao herda a obrigacao de provar que
    ainda LE o que diz ler: `_literais_do_produto_na_revisao` reprova com mensagem propria se a listagem
    vier vazia, se um blob nao abrir, se um blob vier vazio ou se o filtro nao achar literal nenhum --
    e `test_a_leitura_dos_blobs_le_mesmo_a_revisao_que_recebe` a aponta para duas revisoes e exige dois
    numeros diferentes.

    Motivo esperado, se falhar: a ancora foi reapontada sem remedir o numero DELA. Isso e decisao, e
    passa por aqui. Se o que mudou foi o produto, quem reprova e o caso do pino da arvore de trabalho.
    """
    modulos, total = _literais_do_produto_na_revisao(ANCORA)
    assert modulos == MODULOS_MEDIDOS, (
        f"a arvore da ancora {ANCORA[:7]} tem {modulos} modulo(s) e esta prosa diz {MODULOS_MEDIDOS}")
    assert total == LITERAIS_DO_PRODUTO_NA_ANCORA, (
        f"a arvore da ancora {ANCORA[:7]} tem {total} literal(is) de produto e "
        f"`LITERAIS_DO_PRODUTO_NA_ANCORA` diz {LITERAIS_DO_PRODUTO_NA_ANCORA}: a ancora foi reapontada "
        f"sem remedir o numero dela. O pino da ARVORE DE TRABALHO e outro "
        f"(`LITERAIS_DO_PRODUTO` = {LITERAIS_DO_PRODUTO}) e nao se move por causa disto")


def test_a_leitura_dos_blobs_reprova_quando_nao_tem_o_que_ler():
    """CONTROLE DE NAO-VACUIDADE do pino da ancora: a leitura CONSULTA o git, e a porta vazia FECHA.

    POR QUE ESTE CASO EXISTE. Enquanto os dois lados eram medidos ao vivo, uma leitura quebrada
    aparecia na hora -- os numeros deixavam de bater. Com o lado da ancora PINADO, uma leitura que
    passasse a responder sempre a mesma coisa continuaria batendo com o pino para sempre, e o caso
    acima viraria `16400 == 16400` sem abrir arvore nenhuma. Entao as duas metades sao medidas aqui:

      - apontada para uma revisao que NAO EXISTE, a leitura reprova -- logo ela consulta mesmo o git,
        em vez de devolver constante;
      - apontada para uma revisao que existe mas NAO TEM o pacote, ela reprova com a mensagem de
        leitura quebrada -- que e a porta que o numero sozinho esconderia, porque contagem zero contra
        pino 16.400 reprova por aritmetica e a mensagem falaria de numero desatualizado quando o que
        houve foi clone raso ou pasta renomeada.

    A segunda metade usa uma revisao SINTETICA: a arvore vazia do git (`4b825dc`, um objeto que existe
    em todo repositorio por definicao e nao precisa ser escrito). Ela existe, e lida sem erro, e nao
    tem `src/safe_analytics/` -- que e exatamente a forma do clone raso e da pasta renomeada.

    Nenhuma das duas metades pula, e nenhuma escreve objeto no `.git`: a trava do CI reprova pulado, e
    teste que grava no repositorio compartilhado seria efeito colateral em toda worktree.
    """
    # Revisao inexistente: `git ls-tree` falha, e a leitura tem de dizer que QUEBROU.
    with pytest.raises(AssertionError, match="A LEITURA QUEBROU"):
        _literais_do_produto_na_revisao("0" * 40)
    # Revisao que existe e nao tem o pacote: a arvore vazia, o objeto que todo repositorio git tem.
    with pytest.raises(AssertionError, match="ZERO modulo"):
        _literais_do_produto_na_revisao("4b825dc642cb6eb9a060e54bf8d69288fbee4904")


def test_o_universo_do_produto_e_derivado_do_disco():
    """Os modulos saem de `rglob`, e a contagem e pinada POR IGUALDADE.

    Motivo esperado, se falhar: entrou ou saiu modulo do pacote. Isso e decisao, nao acidente, e quem
    a tomar passa por aqui e remede os pinos de baixo -- que e exatamente o ponto: uma lista escrita
    continuaria citando o modulo apagado, ou ignorando o acrescentado, sem nada ficar vermelho.
    """
    modulos = inv.modulos_do_produto()
    assert len(modulos) == MODULOS_MEDIDOS, f"modulos no disco: {len(modulos)}"
    # Nenhum nome escrito aqui: o que se afirma e que o conjunto E o do disco, parseavel por `ast`.
    assert all(nome.endswith(".py") for nome in modulos)
    for nome in modulos:
        ast.parse((inv.PACOTE / nome).read_text(encoding="utf-8"), filename=nome)


def test_todo_arquivo_da_tela_tem_parser_ou_esta_declarado_sem_um():
    """PARTICAO TOTAL sobre a pasta de fontes da tela: ou tem parser, ou diz por que nao tem.

    Motivo esperado, se falhar: entrou um arquivo na pasta da interface e ninguem disse como ele e
    lido. Sem isto, um `.ts` novo -- ou uma pasta nova inteira -- ficaria fora do universo em
    silencio, e a frase "todo literal da tela esta numa gaveta" passaria a valer sobre um conjunto
    menor do que ela promete.
    """
    arquivos = inv.arquivos_da_tela()
    assert len(arquivos) == ARQUIVOS_DA_TELA_MEDIDOS, f"arquivos na pasta da tela: {len(arquivos)}"
    com_parser = set(inv.arquivos_da_tela_com_parser())
    declarados = set(inv.SEM_PARSER)
    orfaos = sorted(declarados - set(arquivos))
    assert not orfaos, f"declaracao de arquivo sem parser que nao existe mais: {orfaos}"
    sem_classificacao = sorted(set(arquivos) - com_parser - declarados)
    assert not sem_classificacao, (
        f"arquivo(s) da tela sem parser e sem declaracao: {sem_classificacao}. Diga a extensao em "
        f"`PARSER_POR_EXTENSAO` ou declare o arquivo em `SEM_PARSER`, com motivo e com quem o cobre.")
    assert len(com_parser) == ARQUIVOS_DA_TELA_COM_PARSER
    for nome, sem in sorted(inv.SEM_PARSER.items()):
        assert len(sem.motivo) > 150, f"{nome}: motivo curto demais"
        assert len(sem.coberto_por) > 40, f"{nome}: sem dizer quem o cobre no lugar"


def test_o_universo_contem_todo_literal_do_recorte_do_passo_6():
    """A PROVA DE QUE A VARREDURA ALCANCA: o universo CONTEM o recorte, literal por literal.

    POR QUE ESTA E A PROVA MAIS FORTE DE ALCANCE QUE EXISTE AQUI. `rglob` devolver 54 modulos nao
    garante que a EXTRACAO dentro de cada um ache tudo: um erro no filtro de docstring, no criterio de
    letra ou no caminhamento da arvore deixaria literais de fora e a contagem continuaria parecendo
    plausivel. O recorte do passo 6 e um conjunto JA MEDIDO por outro instrumento, escrito por outra
    pessoa, com outro criterio de dono -- se o universo o contem inteiro, posicao por posicao, entao a
    extracao nova nao perde o que a antiga achava.

    Motivo esperado, se falhar: a extracao do universo parou de ver alguma forma de literal que o
    recorte ve -- f-string, constante de modulo, corpo de funcao aninhada.
    """
    do_universo = {(lit.arquivo, lit.linha, lit.texto) for lit in inv.literais_do_produto()}
    faltando = sorted({(lit.modulo, lit.linha, lit.texto) for lit in rec.literais_do_recorte()}
                      - do_universo)
    assert not faltando, (
        f"{len(faltando)} literal(is) que o recorte do passo 6 ve e o universo NAO ve. Os tres "
        f"primeiros: {faltando[:3]}")
    # E o universo e ESTRITAMENTE maior: ele le os 54 modulos inteiros, o recorte le 97 nomes de 7.
    assert len(do_universo) > len({(lit.modulo, lit.linha, lit.texto)
                                  for lit in rec.literais_do_recorte()})


# ================================================================================================
# CAMADA 2 -- A PARTICAO
# ================================================================================================

def test_todo_literal_do_produto_esta_numa_gaveta():
    """Nenhum literal do pacote fica sem gaveta. Reprova NOMEANDO arquivo, linha e texto.

    Motivo esperado, se falhar: alguem acrescentou prosa em portugues num modulo e nao disse em que
    superficie ela sai. O conserto nao e alargar regra tecnica -- e declarar a prosa no pino da
    superficie dela, com contagem e passo de saida.
    """
    orfaos = inv.sem_gaveta(inv.literais_do_produto())
    assert not orfaos, _mensagem_de_orfaos(orfaos)


@sem_tela
def test_todo_literal_da_tela_esta_numa_gaveta():
    """O mesmo do outro lado, pelo parser que COMPILA a tela.

    Motivo esperado, se falhar: entrou texto novo na interface sem passar por `pinos_tela.py` (ou
    `pinos_graficos.py`, para os arquivos de grafico).
    """
    orfaos = inv.sem_gaveta(inv.literais_da_tela())
    assert not orfaos, _mensagem_de_orfaos(orfaos)


def _mensagem_de_orfaos(orfaos: list[inv.Literal]) -> str:
    linhas = [f"  {lit.arquivo}:{lit.linha} [{lit.dono}] {lit.texto!r}" for lit in orfaos[:20]]
    resto = f"\n  ... e mais {len(orfaos) - 20}" if len(orfaos) > 20 else ""
    return f"{len(orfaos)} literal(is) sem gaveta:\n" + "\n".join(linhas) + resto


def test_a_gaveta_de_cada_literal_e_unica_e_a_primeira_que_aceita():
    """A particao e por GAVETA UNICA: `gaveta()` devolve uma so, e a ordem e a escrita.

    Motivo esperado, se falhar: alguem mexeu na ordem de `gaveta()`. Mexer na ordem reclassifica em
    massa sem mover nenhum nome -- e por isso a ordem e afirmada aqui, e nao so comentada.
    """
    assert inv.GAVETAS == (inv.CATALOGO, inv.AUTORAL, inv.DADO, inv.TECNICO, inv.FORA)
    nomes = [forma.nome for forma in inv.FORMAS_TECNICAS]
    assert nomes[:3] == ["estilo", "especificador de import", "atributo tecnico da tela"], (
        "as tres primeiras formas tecnicas sao as ESTRUTURAIS, e elas vem antes das textuais porque "
        "onde o literal esta e evidencia mais forte que como ele e escrito")
    assert len(nomes) == len(set(nomes)), "forma tecnica com nome repetido"


# ================================================================================================
# CAMADA 3 -- OS PINOS
# ================================================================================================

# Medidos em `9f49bdc` com a arvore limpa. POR IGUALDADE, nunca piso.
# 16.401 -> 16.400, e o literal que SUMIU tem nome: era o pedaco de f-string
# `"::TIMESTAMP > now()::TIMESTAMP"` do `profiler`, que a PR do instante carimbado tirou junto com a
# leitura de `now()` dentro do SQL. Ele caia na forma `fragmento de SQL`, e e por isso que aquela forma
# cai um e so ela. Nenhum outro numero desta particao se moveu com a main nova.
#
# 16.400 -> 16.411 na PR DO PERFIL REUSADO, e os ONZE que entraram tem nome: sao as chaves do perfil
# que `profiler.reaplicar_instante` acessa para recalcular o que depende do instante carimbado --
# `detalhe_colunas` e `problemas` duas vezes cada, `linhas`, `nulos`, `nome`, `tipo`, `estatisticas`,
# `total_problemas` e `linhas_duplicadas` uma vez. Medido por DIFERENCA DE CONJUNTO entre o blob da
# ancora e a arvore de trabalho, nos dois modulos que aquela PR toca: 11 acrescentados, ZERO removidos
# -- o que mudou de lugar (o `futuras` e o SQL da contagem, que sairam de `profile_source` para
# `_estatisticas_do_instante`) nao entra nesta conta porque sai e volta. As onze caem todas em
# `identificador`, e e por isso que so aquela forma se move; `fragmento de SQL` fica parado, porque o
# SQL mudou de funcao e nao de texto.
#
# 16.411 -> 16.478 na E3a (MECANISMO DO DOSSIE), e os SESSENTA E SETE que entraram tem forma: sao as
# CHAVES DE CATALOGO que os sitios do dossie passaram a citar. Cada chave escrita por inteiro
# (`"dossie.parecer.criterio"`) e um literal, e cada f-string com prefixo literal
# (`f"dossie.criterio.{codigo}.{campo}"`) contribui com o pedaco constante dela. As 223 frases em
# portugues que viraram valor de catalogo NAO saem desta conta por subtracao -- elas saem do fonte do
# produto e vao para o `pt-BR.json`, que nao e modulo do produto e nunca entrou aqui. A conta liquida
# e +67, e as 67 caem TODAS em `identificador`: nenhuma regra de gaveta foi alargada, e a forma
# `identificador` (minuscula, sem acento, com ponto) e a mesma de `98b95a5`.
# MEDIDO DA ARVORE DE TRABALHO: `src/safe_analytics/*.py` no DISCO, por `rglob`. Ele so se move quando
# o PRODUTO muda, e quem o cobra e `test_o_tamanho_do_universo_e_exato_dos_dois_lados`.
# 16.478 -> 16.482 na E2a (painel HTML em ingles), e os QUATRO tem nome: `exportacao.py` ganhou
# `painel_html.` (o prefixo da familia do cromo), `mensagens` e `catalogo` (as duas chaves do recorte
# embutido) e o padrao `<html lang="([^"]*)">`, que casa a tag do molde para o `lang` sair do idioma da
# analise. Tres caem em `identificador` e um em `marcacao`. NENHUMA regra de gaveta foi alargada -- e
# veja em `exportacao.dashboard_html` por que a tag NAO e remontada por f-string: remontada, ela poria
# `<html lang="` como literal de produto, que nao cai em forma tecnica nenhuma.
#
# E A TELA CAIU DE 4.129 PARA 4.127: o `painel.jsx` perdeu dois literais na migracao do cromo. A linha
# de cabecalho era QUATRO literais soltos no JSX e virou uma juncao de quatro mensagens com o separador
# fora -- e o separador nao tem letra, entao ele nao entra neste universo.
#
# OS DOIS NUMEROS FORAM REMEDIDOS sobre a arvore REBASEADA, e nao somados: a E3a entrou na `main`
# debaixo desta PR e tambem mexeu em literal de produto.
#
# 16.482 -> 16.493 na E2b (o pacote do Power BI por chave), e o SALDO de +11 e feito de tres
# movimentos que se cruzam, todos medidos por diferenca sobre `b7b0df1`:
#   - SAEM 22 literais de prosa de `exportacao.py`: as 21 frases que o `_readme` escrevia (as quatro
#     linhas interpoladas sao mais de um pedaco cada) e o literal inteiro de `POWER_QUERY`, que
#     carregava as duas linhas de comentario dentro. As frases viraram VALOR do `pt-BR.json`, que nao
#     e modulo do produto e nunca entrou nesta conta.
#   - ENTRAM 32 literais de CODIGO: os 22 sufixos de linha de `LINHAS_DO_README` e
#     `LINHAS_DO_COMENTARIO`, os quatro nomes de argumento (`dado_nome`, `dado_momento`,
#     `dado_janela`, `num_total`), os quatro sufixos que indexam `argumentos`, os dois prefixos de
#     chave montada (`exportacao.readme.`, `exportacao.power_query.`) e a chave escrita por inteiro
#     (`exportacao.readme.periodo_inteiro`). Menos um: `MARCA_DE_COMENTARIO` (`"// "`) NAO entra,
#     porque nao tem letra -- e `tem_letra` e o criterio de entrada no universo.
#   - ENTRA 1 literal novo de corpo: `POWER_QUERY_CODIGO`, a consulta sem o comentario.
# NENHUMA REGRA DE GAVETA FOI ALARGADA: `tests/inventario_de_texto.py` nao foi tocado nesta PR, e
# `test_homonimia_da_gaveta_catalogo.py` o afirma bloco a bloco contra os blobs de `26cc72a`.
LITERAIS_DO_PRODUTO = 16493
LITERAIS_DA_TELA = 4127

# MEDIDO DOS BLOBS DE `ANCORA`, por `git show` -- nunca do disco. Ele so se move quando a ANCORA se
# move, e quem o cobra e `test_o_universo_do_produto_na_ancora_e_o_numero_que_esta_prosa_diz`.
#
# POR QUE SAO DOIS, e nao um. Um numero so carregava duas afirmacoes diferentes -- "a ancora e a arvore
# certa" e "o produto nao mudou" -- e so a primeira era a que a prosa daquele caso prometia medir.
# Enquanto o produto esta congelado os dois numeros coincidem (e e assim que este entrou, igual ao de
# cima antes do conserto do perfil reusado); separados, cada vermelho diz QUAL das duas coisas
# aconteceu. A regra, e nao ha outra: o numero da ancora so se move quando a ancora se move; o numero
# da arvore so se move quando o produto muda; os dois juntos nunca se movem pela mesma razao.
LITERAIS_DO_PRODUTO_NA_ANCORA = 16400

# REMEDIDA NA E3a, e o movimento tem DUAS causas distintas -- a segunda e ACHADO:
#
#   1. O QUE A PR MIGROU: 258 literais de prosa do dossie sairam de FORA. 67 deles voltaram como chave
#      citada no fonte (TECNICA/`identificador`, narrado acima), e as 223 frases viraram valor do
#      catalogo. 114 literais do PROPRIO dossie passaram a casar como valor de catalogo (CATALOGO
#      sobe), porque a frase que o sitio ainda escreve ao lado da chave e agora valor dela.
#
#   2. A COINCIDENCIA DE VALOR ENTRE SUPERFICIES: `gaveta()` resolve CATALOGO pelo VALOR e ANTES de
#      FORA pelo arquivo -- a gaveta se chama `catalogo (chave, valor ou coincidencia)` por isso.
#      Entao 17 literais de OUTRAS superficies, iguais por coincidencia a um valor novo de `dossie.*`,
#      mudaram de gaveta sem ninguem tocar neles: 14 da tela (`Origem`, `Metodo`, `Integridade`,
#      `Reproducao`, `Resultados`, `Risco`, `Tratamento`, `Aptidao dos dados`, `Conciliado`,
#      `Nao avaliado`, o motivo de fonte alterada, e `Significado das colunas confirmado`) e 3 do
#      relatorio (`Resultados` duas vezes e `Correlacao nao prova causa.`). Mais quatro que sairam de
#      AUTORAL pela mesma porta (`acima`, `abaixo`).
#
#      ISSO E O ACHADO: a interseccao vazia entre superficies -- que e o que autoriza duas PRs a
#      correrem ao mesmo tempo -- vale para ARQUIVO e NAO para CONTAGEM. Nenhuma PR de superficie
#      edita o arquivo de produto de outra, mas a que acrescenta valor ao catalogo MOVE o pino da
#      outra. Os pinos de `pinos_tela.py` e `pinos_relatorio.py` se moveram junto, com a nota em cada
#      entrada, e a E3a reportou isso em vez de somar os numeros em silencio.
POR_GAVETA = {
    # 996 -> 1.043 na E2a: os 32 literais de chave que o `painel.jsx` passou a citar (31 chaves da
    # familia nova, uma delas duas vezes) mais os 15 literais de OUTROS arquivos que viraram HOMONIMOS
    # de um valor novo do catalogo. Os 15 NAO migraram: a gaveta aceita COINCIDENCIA com valor, e os
    # valores novos do cromo sao curtos (`Erro`, `Tema`, `meta`, `estavel`). Quem registra isso arquivo
    # por arquivo sao `tests/pinos_tela.py` e `tests/pinos_relatorio.py` -- e a E3a fez o MESMO
    # movimento, pelo mesmo mecanismo, na mesma semana.
    #
    # ESTE NUMERO CONTINUA SENDO UM NUMERO SO, e agora isso NAO fecha mais a particao sem medir
    # nada: a PR do item 69 quebrou a gaveta POR LADO, e a quebra e cobrada por igualdade em
    # `tests/test_homonimia_da_gaveta_catalogo.py`. Medido em `26cc72a`, os 1.043 sao 336 de chave,
    # 33 de pedaco de chave montada por f-string, 260 de gemeo congelado (coincidencia CERTA, com
    # caso que mantem os dois lados iguais) e 414 de homonimo (prosa portuguesa que ainda deve
    # traducao, e que agora os pinos cobram em `HOMONIMOS`). A contagem por lado mora LA e nao aqui
    # pelo mesmo motivo que a contagem por forma tecnica mora aqui: cada numero fica onde o caso
    # que o reprova pode nomear quem o moveu.
    # 1.043 -> 1.046 na E2b, e os TRES tem nome e metade: `exportacao.readme.periodo_inteiro` entra
    # pela metade CHAVE (ela e escrita por inteiro no sitio da queda do rotulo de periodo), e
    # `exportacao.readme.` e `exportacao.power_query.` entram pela metade PREFIXO DE CHAVE CITADA --
    # eles sao o pedaco constante das duas f-strings que montam a chave. Nenhum e coincidencia de
    # valor: os dois lados de coincidencia (gemeo 260 e homonimo 414) ficam PARADOS nesta PR, e e isso
    # que diz que ela nao absolveu nem criou divida alheia. Veja
    # `tests/test_homonimia_da_gaveta_catalogo.py`.
    inv.CATALOGO: 1046,
    # PARADO, e isso e conserto medido e nao sorte: a primeira escrita de `LINHAS_DO_README` chamava a
    # linha de capa de `"titulo"`, e `titulo` E um dos nomes de `CAMPOS_AUTORAIS` -- o campo de texto
    # que o analista edita. A gaveta AUTORAL classifica POR TEXTO, entao os dois literais daquele
    # sufixo caiam nela e a contagem subia para 305, declarando como "campo do analista" dois pedacos
    # de codigo que nao tem nada com ele. O sufixo virou `capa` e a gaveta voltou a 303.
    inv.AUTORAL: 303,
    inv.DADO: 28,
    # 14.840 -> 14.851 com as onze chaves de perfil da PR do perfil reusado, narradas acima;
    # 14.851 -> 15.083 com as 232 da E3a (as 67 chaves novas mais os pedacos de f-string). Gaveta
    # tecnica so sobe com forma nomeada, e a forma esta logo abaixo.
    # 15.083 -> 15.084 na E2a: o saldo das formas, com o detalhe por forma logo abaixo.
    # 15.084 -> 15.114 na E2b: +29 em `identificador` e +1 em `expressao regular`, os dois com a
    # medida por forma logo abaixo. Nenhuma regra alargada -- o instrumento nao foi tocado.
    inv.TECNICO: 15114,
    # 4.197 -> 4.151 na E2a: -28 do `painel.jsx`, que terminou de migrar, -13 do `App.jsx` e -5 de
    # `perguntas.py`, estes dois por HOMONIMIA e nao por migracao (veja a nota de `inv.CATALOGO`).
    # 4.151 -> 4.129 na E2b: -22, TODOS de `exportacao.py` e TODOS por MIGRACAO -- nenhum por
    # homonimia, e nenhuma outra superficie se moveu. E a diferenca que a E2a existiu para separar:
    # numero que cai por migracao desce junto com o texto indo para o catalogo; numero que cai por
    # reclassificacao desce sozinho, levando a testemunha embora. Este cai do primeiro jeito, e o
    # golden do LEIA-ME e a prova disso -- as 18 linhas saem byte a byte iguais as de `b7b0df1`.
    inv.FORA: 4129,
}

# A GAVETA TECNICA, FORMA POR FORMA -- e este e o numero que responde ao risco declarado no plano.
#
# O plano avisa que o instrumento bruto SUPERESTIMA texto (SQL com espaco, nome de estilo, marcacao) e
# que a gaveta tecnica existe para isso. O risco do conserto e simetrico e maior: a gaveta tecnica
# virar o deposito onde se joga tudo que incomoda, fechando a particao sem medir nada. Com a contagem
# POR FORMA, alargar uma regra move um numero e reprova nomeando a forma -- e quem alargar tem de
# dizer, aqui, quantos literais a mais a regra nova pegou.
POR_FORMA_TECNICA = {
    # 11.022 -> 11.033: as onze chaves de perfil que `profiler.reaplicar_instante` acessa (PR do
    # perfil reusado). Nenhuma regra desta gaveta foi alargada -- o que entrou foi CODIGO novo que usa
    # a forma que ja existia, e e por isso que so este numero se move.
    # 11.033 -> 11.265 na E3a: as chaves de catalogo que os sitios do dossie citam. Mesma regra, mesmo
    # motivo -- codigo novo usando a forma que ja existia. NENHUMA regra desta gaveta foi alargada
    # nesta PR, e e por isso que so este numero se move dentro dela.
    # 11.265 -> 11.266 na E2a, e e SALDO e nao soma: entraram tres literais de `exportacao.py`
    # (`painel_html.`, `mensagens`, `catalogo`) e saiu o que virou homonimo de valor do catalogo
    # (`meta` tres vezes, `p.p.` uma), mais o que o `painel.jsx` perdeu na reescrita. Nenhuma regra
    # mudou: `_identificador` continua exigindo sem espaco, sem acento e sem maiuscula inicial.
    # 11.266 -> 11.295 na E2b, e os 29 sao CODIGO e nao prosa. MEDIDOS por diferenca de conjunto entre
    # o blob de `b7b0df1` e esta arvore, nunca somados: 19 sufixos com letra de `LINHAS_DO_README`
    # (sao 22 entradas, e tres sao a linha em branco, que nao tem letra e nao entra no universo), 2 de
    # `LINHAS_DO_COMENTARIO`, 4 nomes de argumento (`dado_nome`, `dado_momento`, `dado_janela`,
    # `num_total`) e 4 sufixos que indexam `argumentos` -- estes quatro sao OCORRENCIA a mais dos
    # mesmos textos (`capa`, `gerado`, `periodo`, `total_de_medidas` aparecem duas vezes cada), e o
    # universo conta ocorrencia e nao texto distinto.
    # A chave escrita por inteiro e os dois prefixos de chave montada NAO estao aqui: eles caem na
    # gaveta CATALOGO, e e por isso que esta forma sobe 29 e `exportacao.py` ganha 33 literais. A regra
    # nao mudou uma letra.
    "identificador": 11295,
    "fragmento de SQL": 1943,
    "atributo tecnico da tela": 1242,
    "caixa alta": 200,
    # 144 -> 143: o `painel.jsx` ganhou o import de `./mensagens.js` e perdeu... nada. O que caiu foi
    # medido por diferenca e esta no corpo da PR; a REGRA (literal de `import_module`/`find_spec` ou
    # caminho de import da tela) nao mudou uma letra.
    "especificador de import": 143,
    "codigo gerado": 120,
    "estilo": 96,
    # 37 -> 38 na E2b, e o literal que entrou tem nome e a classificacao dele e ACHADO desta PR:
    # `POWER_QUERY_CODIGO`, o corpo da consulta do Power Query depois de o comentario sair para o
    # catalogo. Ate `b7b0df1` o comentario morava DENTRO do mesmo literal e ele tinha acento, entao ele
    # caia na gaveta FORA; sem o comentario ele fica sem acento e a primeira forma que o aceita e
    # `expressao regular` -- e o motivo e de GRAFIA e nao de conteudo: o caminho de EXEMPLO que ele
    # carrega tem uma pasta cujo nome comeca por `d`, e a contrabarra que a separa forma com ela a
    # sequencia que `EXPRESSAO_REGULAR` le como metacaractere de classe.
    #
    # DITO EM VOZ ALTA PORQUE A CLASSIFICACAO ESTA CERTA PELO MOTIVO ERRADO: aquele literal e
    # declaracao em linguagem M, nao expressao regular, e a forma que o pegou o pegou por acidente de
    # grafia. Ele NAO e prosa (nao ha o que traduzir nele -- `let`, `in` e `Parquet.Document` sao a
    # linguagem), entao a gaveta esta certa; o que esta errado e a FORMA, e consertar isso exigiria uma
    # forma nova em `tests/inventario_de_texto.py`, que esta fechado para esta PR. Fica registrado com
    # a medida, e nao mascarado por um numero que so subiu.
    "expressao regular": 38,
    "padrao de data": 15,
    "nome hifenizado": 9,
    # 8 -> 9: o padrao `<html lang="([^"]*)">` de `exportacao.dashboard_html` e uma TAG inteira, e a
    # regra de `marcacao` e "o literal inteiro e uma tag". Ela nao foi alargada para aceita-lo.
    "marcacao": 9,
    "nome de arquivo ou caminho": 4,
}

# REMEDIDA NA E3a. `dossie` cai de 711 para 453 -- e a ENTREGA desta PR --, e `tela` e `relatorio`
# caem 14 e 3 pela coincidencia de valor explicada em POR_GAVETA, sem ninguem ter tocado neles. As
# outras tres nao se movem.
PROSA_POR_SUPERFICIE = {
    # tela 2168 -> 2155 e relatorio 1308 -> 1303 SEM NENHUMA PR DAQUELAS SUPERFICIES: homonimia com
    # os valores curtos da familia nova do painel. Esta registrado no pino de cada uma, com os literais
    # nomeados e com a medida sitio por sitio, porque "o numero caiu" e "o texto migrou" sao coisas
    # diferentes -- e no pino da tela esta tambem por que aquela queda e defeito: la o pino de fonte
    # era a UNICA testemunha daqueles literais.
    "tela": 2155,
    "relatorio": 1303,
    "dossie": 453,
    # 177 -> 149: os 28 do `painel.jsx`, que terminou de migrar e saiu do pino para
    # `pinos_painel.ARQUIVOS_MIGRADOS`. O que resta na superficie e `negocio.py` (57), `exportacao.py`
    # (47) e `nivel.py` (45) -- nenhum deles e o painel HTML, e os tres sao a E2b e o passo seguinte.
    # 149 -> 127 na E2b: os 22 de `exportacao.py`, que cai de 47 para 25. A ENTREGA desta PR medida no
    # fonte, e e migracao de verdade -- o golden do LEIA-ME afirma que as 18 linhas saem byte a byte
    # iguais as de `b7b0df1`. `negocio.py` (57) e `nivel.py` (45) ficam PARADOS, e os 25 que restam em
    # `exportacao.py` estao listados item por item no pino.
    "painel": 127,
    "graficos": 70,
    "rotulo": 6,
}
TRANSVERSAIS_MEDIDOS = 15


def test_o_tamanho_do_universo_e_exato_dos_dois_lados():
    """O total de literais, por igualdade, em cada metade.

    Motivo esperado, se falhar: o produto ganhou ou perdeu literal. O numero nao e meta -- ele e o
    retrato da arvore de ancora, e ele DEVE mudar quando o produto muda. O que ele impede e mudar sem
    ninguem notar.
    """
    assert len(inv.literais_do_produto()) == LITERAIS_DO_PRODUTO


@sem_tela
def test_o_tamanho_do_universo_da_tela_e_exato():
    """O mesmo, do lado da tela."""
    assert len(inv.literais_da_tela()) == LITERAIS_DA_TELA


@sem_tela
def test_a_particao_por_gaveta_e_exata_e_soma_o_universo():
    """Cada gaveta com contagem exata, e a SOMA fechando o universo inteiro.

    A soma e a parte que importa: contagem por gaveta sem a soma deixaria um literal cair em duas (ou
    em nenhuma) sem nada reprovar. Com a soma, a particao e verificada como particao, e nao como
    coletanea de numeros.
    """
    medido = {gaveta: sum(formas.values())
              for gaveta, formas in inv.particao(inv.literais_do_universo()).items()}
    assert medido == POR_GAVETA, f"particao medida: {medido}"
    assert sum(POR_GAVETA.values()) == LITERAIS_DO_PRODUTO + LITERAIS_DA_TELA


@sem_tela
def test_cada_forma_tecnica_tem_regra_contagem_e_uso_proprios():
    """A GAVETA TECNICA, FORMA POR FORMA: regra escrita, contagem exata, e nenhuma forma morta.

    TRES COBRANCAS NUMA SO, e cada uma fecha um jeito diferente de a gaveta mentir:
      - regra escrita: forma sem prosa que a descreva e "tecnico porque sim";
      - contagem exata: alargar a regra move o numero, e o numero reprova nomeando;
      - nenhuma forma morta: forma que nao pega literal nenhum e regra que ninguem exercita, e regra
        nao exercitada e exatamente onde um alargamento futuro passa sem ser visto.

    Motivo esperado, se falhar: alguem alargou (ou estreitou) uma regra tecnica, ou acrescentou uma
    forma sem literal de verdade atras dela.
    """
    tecnico = inv.particao(inv.literais_do_universo())[inv.TECNICO]
    assert tecnico == POR_FORMA_TECNICA, f"por forma tecnica: {tecnico}"
    for forma in inv.FORMAS_TECNICAS:
        assert len(forma.regra) > 40, f"{forma.nome}: regra curta demais"
        assert tecnico.get(forma.nome, 0) > 0, (
            f"a forma {forma.nome!r} nao pega literal nenhum: ou ela sobra, ou o sitio que a "
            f"justificava saiu do produto")
    assert set(tecnico) == {forma.nome for forma in inv.FORMAS_TECNICAS}


@sem_tela
def test_a_prosa_por_superficie_e_exata_e_a_soma_fecha_a_gaveta_fora():
    """Quanto texto de leitor cada superficie ainda deve, por igualdade.

    SAO ESTES OS NUMEROS QUE A E1 ENTREGA AS OUTRAS ENTREGAS. Numero que sobe sem explicacao e prosa
    nova em portugues num produto que esta saindo do portugues.

    ATE A E2a ESTA PROSA DIZIA "cada PR de superficie derruba o numero dela e nao toca nos outros", E
    ISSO ERA FALSO -- nao so para aquela entrega, mas ESTRUTURALMENTE. A razao e a terceira metade da
    gaveta CATALOGO, que aceita COINCIDENCIA com um VALOR do catalogo: VALOR CURTO NOVO NO CATALOGO
    RECLASSIFICA HOMONIMO DE OUTRA SUPERFICIE, sem ninguem tocar no arquivo dela. A E2a mediu o
    tamanho disso na arvore de `84b2dd1`, ANTES de acrescentar qualquer chave: dos 882 literais da
    gaveta CATALOGO, 585 estao la SO por coincidencia com um valor -- nao sao chave de nada --, e 519
    deles vivem em arquivos COM pino de superficie, espalhados por 33 arquivos. Entao a afirmacao
    antiga nao estava "quase certa": ela ja era falsa 519 vezes quando foi escrita.

    O QUE VALE NO LUGAR DELA: cada PR de superficie derruba o numero DELA por migracao, e pode mover o
    numero de OUTRA por homonimia. Quando isso acontece, a queda alheia e remedida e ANOTADA no pino
    daquela superficie, com os literais nomeados e a medida sitio por sitio -- veja
    `tests/pinos_tela.py` e `tests/pinos_relatorio.py`, onde a E2a deixou as duas primeiras anotacoes.
    A anotacao nao e formalidade: na tela, o pino de fonte e a UNICA testemunha daqueles literais
    (`pseudo_idioma.SEM_GERADOR["tela"]` diz, com a medida, que a tela nao tem gerador de artefato),
    entao a reclassificacao ABSOLVE divida de traducao em silencio. Numero que cai sozinho e
    informacao; numero que cai levando embora a unica testemunha e defeito.

    A CONDICAO DE SAIDA ERA UMA PR DE INSTRUMENTO PROPRIA, no molde da E1, E ELA ENTROU (item 69): a
    terceira metade passa a DECLARAR de que lado cada literal esta, com contagem por lado -- `gemeo
    congelado`, nomeando o caso que mantem os dois lados iguais, ou `homonimo`, que CONTINUA CONTADO
    COMO DIVIDA da superficie onde o literal vive. Ela NAO foi estreitamento da regra: estreitar seria
    errado para parte dos casos, e isso tambem esta medido (`rotulos_auditoria.py` tem 60 literais e
    `rotulos.py` tem 93 em que a coincidencia E a resposta certa, porque um caso existe para manter os
    dois lados iguais de proposito).

    E ESTE CASO CONTINUA MEDINDO SO A GAVETA FORA, de proposito, e e por isso que nenhum numero dele se
    moveu com aquela PR: `prosa_por_arquivo` segue byte a byte igual a `26cc72a`, e a soma acima e
    contra a gaveta FORA. A divida de uma superficie passou a ter DUAS parcelas, cada uma medida na
    gaveta dela -- a prosa daqui e os homonimos de `HOMONIMOS` --, e quem as soma e cobra por igualdade
    e `tests/test_homonimia_da_gaveta_catalogo.py`. Medido em `26cc72a`: 4.136 de prosa de superficie
    mais 414 de homonimia, 4.550 ao todo.
    """
    medido = inv.particao(inv.literais_do_universo())[inv.FORA]
    esperado = dict(PROSA_POR_SUPERFICIE)
    esperado[inv.NOME_PROPRIO] = TRANSVERSAIS_MEDIDOS
    assert medido == esperado, f"prosa por superficie: {medido}"
    assert sum(esperado.values()) == POR_GAVETA[inv.FORA]


# ================================================================================================
# OS PINOS POR SUPERFICIE -- o contrato dos arquivos `pinos_*.py`
# ================================================================================================

SUPERFICIES_MEDIDAS = 6


def test_os_arquivos_de_pinos_sao_descobertos_por_glob_e_cada_um_cumpre_o_contrato():
    """Os pinos saem do disco, e cada um declara superficie, arquivos, instrumentos, prefixo e homonimo.

    A QUINTA COISA ENTROU NA PR DA GAVETA CATALOGO (item 69), e ela e cobrada por EXISTENCIA e nao por
    tamanho: `HOMONIMOS` pode ser vazio (o do rotulo e, porque os 93 literais de `rotulos.py` na gaveta
    CATALOGO sao todos gemeo congelado), mas nao pode FALTAR. "Nao declarei" e indistinguivel de "nao
    medi", e e por essa indistincao que 414 literais de prosa portuguesa ficaram fora de toda conta ate
    aquela PR.

    Motivo esperado, se falhar: nasceu (ou morreu) um arquivo de pinos, ou um deles deixou de
    declarar uma das cinco coisas. A descoberta e por GLOB de proposito: uma lista escrita aqui
    continuaria citando um pino apagado, ou ignorando um acrescentado.
    """
    modulos = inv.modulos_de_pinos()
    assert len(modulos) == SUPERFICIES_MEDIDAS, f"arquivos de pinos no disco: {list(modulos)}"
    por_superficie = inv.pinos_por_superficie()
    assert len(por_superficie) == len(modulos), "dois arquivos de pinos declaram a mesma superficie"
    for superficie, modulo in sorted(por_superficie.items()):
        assert modulo.SUPERFICIE == superficie
        assert modulo.ARQUIVOS, f"{superficie}: pino sem arquivo nenhum"
        assert modulo.INSTRUMENTOS, f"{superficie}: pino sem instrumento declarado"
        assert f"tests/{modulo.__name__}.py" in modulo.INSTRUMENTOS, (
            f"{superficie}: o proprio arquivo de pinos tem de estar nos instrumentos dele")
        assert modulo.PREFIXO_DO_GOLDEN, f"{superficie}: sem prefixo de golden"
        assert len(modulo.ENTREGA) >= 2, f"{superficie}: sem a entrega do plano"
        assert hasattr(modulo, "HOMONIMOS"), (
            f"{superficie}: pino sem `HOMONIMOS`. A tabela pode ser VAZIA -- e a do rotulo e --, mas "
            f"nao pode faltar: pino que nao diz quanto deve por homonimia volta a absolver em silencio")
        assert isinstance(modulo.HOMONIMOS, dict), f"{superficie}: `HOMONIMOS` nao e tabela"


@sem_tela
def test_todo_arquivo_com_prosa_esta_em_exatamente_um_pino_e_com_a_contagem_exata():
    """O pino de cada arquivo bate com a MEDIDA, por igualdade, e nenhum arquivo esta em dois pinos.

    AS TRES METADES DESTA PROVA -- e sim, sao tres, porque cada uma sozinha deixa um furo:
      - todo arquivo com prosa esta declarado: senao a prosa dele some da conta;
      - toda declaracao corresponde a prosa de verdade: senao sobra carta branca guardada para o
        proximo literal daquele arquivo;
      - nenhum arquivo esta em dois pinos: e ISTO que autoriza duas superficies a correrem em
        paralelo -- com um arquivo em dois pinos, duas PRs editariam o mesmo numero.

    Motivo esperado, se falhar: a prosa de um arquivo mudou de tamanho (migrou, ou cresceu), ou um
    arquivo foi declarado em duas superficies.
    """
    duplicados = inv.arquivos_declarados_mais_de_uma_vez()
    assert not duplicados, f"arquivo(s) declarado(s) em mais de um pino: {duplicados}"
    medido = inv.prosa_por_arquivo(inv.literais_do_universo())
    declarado = {arquivo: pendencia.prosa
                 for arquivo, (_, pendencia) in inv.fora_declarado().items()}
    sem_declaracao = sorted(set(medido) - set(declarado))
    assert not sem_declaracao, f"arquivo(s) com prosa e sem pino: {sem_declaracao}"
    orfaos = sorted(set(declarado) - set(medido))
    assert not orfaos, (
        f"pino(s) para arquivo que nao tem prosa nenhuma: {orfaos}. Declaracao de prosa que nao "
        f"existe mais e carta branca guardada para o proximo literal com o mesmo endereco.")
    diferentes = {arquivo: (declarado[arquivo], medido[arquivo])
                  for arquivo in sorted(medido) if declarado[arquivo] != medido[arquivo]}
    assert not diferentes, f"pino (declarado, medido) divergente: {diferentes}"


@sem_tela
def test_todo_arquivo_declarado_como_migrado_tem_prosa_zero_e_motivo_escrito():
    """O ARQUIVO QUE TERMINOU DE MIGRAR: prosa ZERO, motivo escrito, e dono de uma superficie so.

    AS TRES COBRANCAS, e cada uma fecha um jeito diferente de a tabela mentir:
      - prosa zero: arquivo com prosa declarado como migrado seria um pino escondido, sem contagem;
      - motivo escrito: "migrou" sem dizer PARA ONDE nao permite conferir nada;
      - nunca nos dois lados: arquivo em `ARQUIVOS` e em `ARQUIVOS_MIGRADOS` seria divida e quitacao
        ao mesmo tempo, e a prosa dele entraria na conta de uma superficie e sairia da outra.

    POR QUE A TABELA EXISTE: veja `inventario_de_texto.arquivos_migrados`. Em uma frase -- pino e
    DIVIDA e tem de sair quando chega a zero; a superficie continua DONA do arquivo, e e dessa posse
    que a pendencia de catalogo dela e derivada.

    Motivo esperado, se falhar: um arquivo voltou a ter prosa depois de declarado migrado (e ai ele
    volta para o pino, com contagem), ou duas superficies reivindicaram o mesmo arquivo migrado.
    """
    migrados = inv.arquivos_migrados()
    prosa = inv.prosa_por_arquivo(inv.literais_do_universo())
    universo = set(inv.arquivos_do_universo())
    for arquivo, (superficie, motivo) in sorted(migrados.items()):
        assert arquivo in universo, f"{arquivo}: declarado migrado e fora do universo"
        assert prosa.get(arquivo, 0) == 0, (
            f"{arquivo} ({superficie}) esta declarado como migrado e tem {prosa[arquivo]} literal(is) "
            f"de prosa. Arquivo com prosa volta para o pino, com contagem.")
        assert len(motivo) > 150, f"{arquivo} ({superficie}): motivo curto demais"
        assert arquivo not in inv.fora_declarado(), (
            f"{arquivo} esta em `ARQUIVOS` e em `ARQUIVOS_MIGRADOS` ao mesmo tempo")
    # E a tabela NAO esta vazia: com ela vazia, as tres cobrancas acima nao mediriam nada, e o furo
    # que ela fecha (a chave do arquivo migrado caindo na lista do portao) voltaria calado.
    assert migrados, (
        "nenhum arquivo declarado como migrado. A E2a declarou o `painel.jsx`; se ele saiu daqui, a "
        "posse dele saiu junto e as chaves do cromo nao pertencem a superficie nenhuma.")


def test_toda_pendencia_tem_motivo_e_condicao_de_saida_escritos():
    """Nenhum pino e "deixa passar": cada um e divida com endereco.

    Motivo esperado, se falhar: alguem declarou prosa sem dizer por que ela ainda esta em portugues,
    ou sem dizer em que passo ela sai.
    """
    for arquivo, (superficie, pendencia) in sorted(inv.fora_declarado().items()):
        assert pendencia.prosa > 0, f"{arquivo}: pendencia de tamanho zero"
        assert len(pendencia.motivo) > 150, f"{arquivo} ({superficie}): motivo curto demais"
        assert len(pendencia.saida) > 40, f"{arquivo} ({superficie}): sem condicao de saida escrita"
    for texto, pendencia in sorted(inv.LITERAIS_TRANSVERSAIS.items()):
        assert pendencia.prosa > 0
        assert len(pendencia.motivo) > 40, f"{texto!r}: motivo curto demais"
        assert pendencia.saida.startswith("nunca"), (
            f"{texto!r}: declaracao transversal com prazo. O que mora fora das superficies e o que "
            f"nao sai nunca; o que sai um dia pertence a uma superficie e vai no pino dela.")


@sem_tela
def test_cada_literal_transversal_tem_contagem_exata_e_nenhum_sobra():
    """O nome proprio do produto, por texto exato e por contagem.

    Motivo esperado, se falhar: o nome do produto passou a aparecer em mais (ou menos) um sitio. Vale
    o mesmo de `LITERAIS_DECLARADOS` do passo 6: quem escrever uma frase igual a uma destas tem de vir
    aqui dizer por que.
    """
    medido: dict[str, int] = {}
    for literal in inv.literais_do_universo():
        if literal.texto in inv.LITERAIS_TRANSVERSAIS:
            medido[literal.texto] = medido.get(literal.texto, 0) + 1
    declarado = {texto: p.prosa for texto, p in inv.LITERAIS_TRANSVERSAIS.items()}
    assert medido == declarado, f"transversais (medido): {medido}"
    assert sum(medido.values()) == TRANSVERSAIS_MEDIDOS


# ================================================================================================
# A INTERSECCAO ENTRE INSTRUMENTOS DE DUAS SUPERFICIES -- o que autoriza o paralelo
# ================================================================================================

def test_a_interseccao_entre_instrumentos_de_duas_superficies_e_vazia():
    """Duas superficies nao EDITAM nenhum arquivo de teste em comum.

    E ISTO QUE A E1 ENTREGA AO §4 DO PLANO. Antes desta PR, qualquer duas PRs de superficie se tocavam
    em `test_catalogo_do_resumo.py` e em `test_resumo_em_pseudo_idioma.py` -- medido, eram os unicos
    arquivos de pino, e eram compartilhados. Agora cada superficie edita o pino dela.

    Motivo esperado, se falhar: alguem pos o mesmo arquivo de teste nos instrumentos de duas
    superficies. Quando isso acontecer de verdade, a resposta certa nao e tirar da lista: e serializar
    aquelas duas PRs, porque a condicao que autorizava o paralelo deixou de valer.
    """
    por_superficie = {superficie: set(modulo.INSTRUMENTOS)
                      for superficie, modulo in inv.pinos_por_superficie().items()}
    nomes = sorted(por_superficie)
    for i, uma in enumerate(nomes):
        for outra in nomes[i + 1:]:
            comum = sorted(por_superficie[uma] & por_superficie[outra])
            assert not comum, f"{uma} e {outra} editam os mesmos arquivos de teste: {comum}"
    prefixos = [modulo.PREFIXO_DO_GOLDEN for modulo in inv.pinos_por_superficie().values()]
    assert len(prefixos) == len(set(prefixos)), f"prefixo de golden repetido: {sorted(prefixos)}"


def test_os_instrumentos_compartilhados_sao_pinados_e_nenhuma_superficie_os_edita():
    """O que todas as superficies LEEM esta pinado por igualdade, e nenhuma o declara como seu.

    O PLANO PREVIA TRES ITENS AQUI E A MEDIDA DEU CINCO -- a divergencia esta no corpo da PR, com os
    dois nomes a mais e o motivo: o modulo de universo e o motor do pseudo-idioma nasceram
    compartilhados porque e isso que eles sao, UMA medida para todas as superficies. Dois universos ou
    dois motores divergiriam em silencio.

    O SEXTO ENTROU NA PR DA GAVETA CATALOGO (item 69): `tests/testemunhas_do_gemeo.py`, a varredura que
    acha a testemunha de cada gemeo congelado. Ele e compartilhado pelo mesmo motivo dos outros cinco,
    e nao por conveniencia: dois varredores divergiriam em silencio, e a divergencia apareceria como
    pino de uma superficie absolvendo o literal que o pino da outra cobra. Nenhuma superficie o
    reivindica -- a cobranca logo abaixo e a mesma de sempre.

    Motivo esperado, se falhar: a lista compartilhada mudou de tamanho, ou uma superficie reivindicou
    como seu um arquivo que todas leem -- e ai ela passaria a poder edita-lo sozinha.
    """
    compartilhados = set(inv.INSTRUMENTOS_COMPARTILHADOS)
    assert len(compartilhados) == 6, f"compartilhados: {sorted(compartilhados)}"
    for caminho in sorted(compartilhados):
        assert (inv.RAIZ / caminho).exists(), f"instrumento compartilhado inexistente: {caminho}"
    for superficie, modulo in sorted(inv.pinos_por_superficie().items()):
        invadido = sorted(set(modulo.INSTRUMENTOS) & compartilhados)
        assert not invadido, (
            f"{superficie} declara como instrumento proprio arquivo(s) que todas as superficies "
            f"leem: {invadido}")


# ================================================================================================
# AS GUARDAS DE PREMISSA DAS GAVETAS DECLARADAS
# ================================================================================================

def test_todo_campo_autoral_declarado_e_usado_pelo_produto():
    """Nome de campo autoral que nao aparece no fonte e declaracao morta.

    Motivo esperado, se falhar: um campo de texto do analista foi renomeado e a declaracao ficou
    apontando para o nome velho -- e ai o nome novo passaria a ser classificado como identificador
    generico, sem ninguem ler por que ele nao e traduzivel.
    """
    medido: dict[str, int] = {}
    for literal in inv.literais_do_produto():
        if literal.texto in inv.CAMPOS_AUTORAIS:
            medido[literal.texto] = medido.get(literal.texto, 0) + 1
    mortos = sorted(set(inv.CAMPOS_AUTORAIS) - set(medido))
    assert not mortos, f"campo(s) autoral(is) declarado(s) e nao usado(s) no produto: {mortos}"
    for campo, motivo in sorted(inv.CAMPOS_AUTORAIS.items()):
        assert len(motivo) > 30, f"{campo}: motivo curto demais"


def test_todo_sitio_declarado_existe_no_modulo_que_ele_nomeia():
    """GUARDA DE PREMISSA das gavetas por SITIO: dado de referencia e codigo gerado.

    Nome que sumiu num rename vira um sitio vazio, e sitio vazio e lido pela particao como "zero
    literais, tudo certo". E a licao que `recorte_do_resumo` ja escreve no cabecalho dele.

    Motivo esperado, se falhar: uma funcao ou constante declarada aqui mudou de nome ou saiu.
    """
    por_arquivo: dict[str, set[str]] = {}
    for literal in inv.literais_do_produto():
        por_arquivo.setdefault(literal.arquivo, set()).add(literal.dono)
    for tabela, rotulo in ((inv.SITIOS_DE_DADO, "dado de referencia"),
                           (inv.SITIOS_DE_CODIGO_GERADO, "codigo gerado")):
        for (arquivo, dono) in sorted(tabela):
            assert arquivo in inv.modulos_do_produto(), f"{rotulo}: modulo {arquivo} nao existe"
            assert dono in por_arquivo.get(arquivo, set()), (
                f"{rotulo}: {arquivo}:{dono} nao tem literal nenhum -- ou o nome mudou, ou o sitio "
                f"saiu, e a declaracao virou um sitio vazio que a particao le como 'tudo certo'")


def test_a_gaveta_de_codigo_gerado_nao_engole_o_portugues_que_o_script_imprime():
    """A SEGUNDA METADE DA REGRA, medida: dentro do sitio de codigo gerado ainda sobra prosa.

    POR QUE ISTO E CASO E NAO COMENTARIO: `ficha.py` escreve um programa, e declarar o sitio inteiro
    como tecnico seria a forma mais limpa de a gaveta tecnica virar deposito -- o rotulo portugues que
    cada `print` imprime sairia da conta junto com o `import duckdb`. A regra tem duas metades (sitio
    declarado E literal sem acento), e este caso mede que a segunda esta mordendo: se ela parar de
    morder, a prosa do script gerado some da contagem da superficie sem nada ficar vermelho.

    Motivo esperado, se falhar: alguem tirou a exigencia de ausencia de acento, ou o script gerado
    deixou de ter rotulo em portugues.
    """
    sitios = set(inv.SITIOS_DE_CODIGO_GERADO)
    de_dentro = [lit for lit in inv.literais_do_produto() if (lit.arquivo, lit.dono) in sitios]
    assert de_dentro, "nenhum literal nos sitios de codigo gerado"
    tecnicos = [lit for lit in de_dentro if inv.gaveta(lit)[1] == "codigo gerado"]
    prosa = [lit for lit in de_dentro if inv.gaveta(lit)[0] == inv.FORA]
    assert tecnicos, "a forma `codigo gerado` nao pega nada dentro dos sitios declarados"
    assert prosa, (
        "nenhum literal dos sitios de codigo gerado ficou como prosa. Ou o script gerado deixou de "
        "imprimir rotulo em portugues, ou a regra perdeu a metade que exige ausencia de acento -- e "
        "nesse caso a gaveta tecnica passou a engolir prosa em silencio.")


# ================================================================================================
# AS CENAS QUE TEM DE REPROVAR
# ================================================================================================

CENAS_QUE_TEM_DE_REPROVAR = (
    ("frase com acento", "A conclusão do período não cabe na página."),
    ("frase sem acento", "A base nao tem nenhuma linha util para a leitura."),
    ("titulo curto", "Resumo da operacao"),
    ("frase com numero", "Foram 3 meses de queda seguida."),
)


@pytest.mark.parametrize("nome,texto", CENAS_QUE_TEM_DE_REPROVAR)
def test_frase_plantada_em_arquivo_novo_nao_tem_gaveta(nome, texto):
    """CONTROLE POSITIVO: prosa plantada num arquivo que ninguem declarou fica SEM GAVETA.

    DUAS COISAS NUMA, e e de proposito: a cena planta prosa E a planta num arquivo que nao esta em
    pino nenhum. Assim ela mede as duas pontas da promessa -- que a classificacao nao inventa gaveta
    para prosa, e que arquivo novo nao herda a gaveta de ninguem.

    Motivo esperado, se falhar: alguma regra tecnica ficou larga o bastante para aceitar prosa, ou a
    busca de pino passou a cair num padrao em vez de exigir declaracao.
    """
    plantado = inv.Literal("modulo_que_nao_existe.py", "plantado", 1, texto, "")
    assert inv.gaveta(plantado) == ("", ""), f"{nome}: a cena plantada ganhou gaveta"


def test_a_mesma_frase_num_arquivo_declarado_cai_em_fora_e_nao_em_outra_gaveta():
    """A outra ponta da cena: declarado o arquivo, a MESMA frase cai em FORA -- nunca em tecnico.

    Sem este par, o caso de cima mediria apenas que arquivo desconhecido reprova, e nao que a prosa e
    reconhecida COMO prosa.
    """
    arquivo = sorted(inv.pinos_por_superficie()["tela"].ARQUIVOS)[0]
    for _, texto in CENAS_QUE_TEM_DE_REPROVAR:
        plantado = inv.Literal(arquivo, "plantado", 1, texto, "")
        assert inv.gaveta(plantado) == (inv.FORA, "tela"), f"{texto!r} nao caiu em FORA"


def test_nenhuma_regra_tecnica_aceita_prosa_com_acento():
    """Texto com acento nunca e tecnico, forma por forma -- menos onde a estrutura manda.

    A EXCECAO E NOMEADA, e e so uma: as formas ESTRUTURAIS (`estilo`, `especificador de import`,
    `atributo tecnico da tela`) olham ONDE o literal esta, e nao o que ele diz -- e uma delas aceitaria
    um valor acentuado se ele estivesse num atributo tecnico. Isso e correto por construcao e por isso
    elas ficam de fora desta varredura, nomeadas.

    Motivo esperado, se falhar: uma regra TEXTUAL perdeu a guarda de acento. A partir dai ela passaria
    a engolir prosa portuguesa, que e exatamente o conteudo que este repositorio esta tirando do
    fonte.
    """
    estruturais = {"estilo", "especificador de import", "atributo tecnico da tela"}
    acentuadas = ("A conclusão não cabe.", "período", "ÁRVORE", "Média de correção")
    for forma in inv.FORMAS_TECNICAS:
        if forma.nome in estruturais:
            continue
        for texto in acentuadas:
            plantado = inv.Literal("negocio.py", "plantado", 1, texto, "")
            assert not forma.aceita(plantado), f"{forma.nome} aceitou {texto!r}"


def test_a_classe_tecnica_nao_engole_prosa_sem_acento_nem_a_caixa_alta_engole_frase():
    """As duas regras mais largas, exercidas contra o que elas NAO podem aceitar.

    `identificador` e `caixa alta` sao as de maior alcance (11.022 e 200 literais). A primeira e
    segurada pela ausencia de espaco; a segunda, pela ausencia de espaco e pela caixa. Uma frase em
    caixa alta COM espaco tem de ficar de fora das duas -- e e essa a cena.
    """
    frase_em_caixa_alta = inv.Literal("negocio.py", "plantado", 1, "ATENCAO: A BASE ESTA VAZIA", "")
    assert inv.gaveta(frase_em_caixa_alta)[0] != inv.TECNICO
    frase_sem_acento = inv.Literal("negocio.py", "plantado", 1, "a base nao tem linha", "")
    assert inv.gaveta(frase_sem_acento)[0] != inv.TECNICO


def test_o_atributo_de_texto_de_leitor_nao_e_tecnico():
    """`title`, `aria-label`, `placeholder`, `alt` e `label` NAO entram na gaveta tecnica.

    POR QUE E CASO: a lista de atributos tecnicos e a tentacao mais barata desta PR. Acrescentar
    `title` a ela faria 43 literais de prosa sumirem da contagem da tela de uma vez, com a aparencia
    de arrumacao. Estes cinco sao texto que alguem LE -- em leitor de tela, em dica de ferramenta, em
    campo vazio ou quando a imagem nao carrega -- e por isso a exclusao deles e afirmada, e nao
    comentada.

    Motivo esperado, se falhar: um deles entrou em `ATRIBUTOS_TECNICOS_DA_TELA`.
    """
    invadidos = sorted(inv.ATRIBUTOS_DE_TEXTO_DE_LEITOR & inv.ATRIBUTOS_TECNICOS_DA_TELA)
    assert not invadidos, f"atributo de texto de leitor na gaveta tecnica: {invadidos}"
    for atributo in sorted(inv.ATRIBUTOS_DE_TEXTO_DE_LEITOR):
        plantado = inv.Literal("App.jsx", "plantado", 1, "Baixar o relatorio completo",
                               f"{inv.ATRIBUTO}{atributo}")
        assert inv.gaveta(plantado)[0] == inv.FORA, f"{atributo}: virou tecnico"


# ================================================================================================
# A CONTINUIDADE COM O INSTRUMENTO DO PASSO 6
# ================================================================================================

def test_a_gramatica_de_sql_contem_a_do_recorte():
    """A gramatica de SQL deste inventario CONTEM a do recorte, token por token.

    Motivo esperado, se falhar: alguem tirou um token da gramatica do passo 6 ao escrever a deste
    passo. Duas gramaticas que discordam deixam um dos dois instrumentos classificando SQL como prosa
    -- ou prosa como SQL -- e as duas contagens passam a falar de coisas diferentes com o mesmo nome.
    """
    faltando = sorted(set(cat.TOKENS_SQL) - set(inv.TOKENS_SQL))
    assert not faltando, f"token(s) do recorte ausente(s) na gramatica do universo: {faltando}"


def test_a_regra_de_estilo_estende_a_do_recorte():
    """O mapa de chamadas de estilo CONTEM o do recorte, com a mesma posicao de argumento.

    A POSICAO IMPORTA tanto quanto o nome: em `stringWidth` o argumento 0 e o TEXTO e o 1 e a fonte.
    Copiar o nome e errar a posicao faria o nome do produto passar por nome de fonte -- classificacao
    certa pelo motivo errado, que e o mesmo que classificacao errada.
    """
    for nome, desde in sorted(rec.CHAMADAS_DE_ESTILO.items()):
        assert inv.CHAMADAS_DE_ESTILO.get(nome) == desde, (
            f"{nome}: o recorte conta a partir do argumento {desde} e o universo, de "
            f"{inv.CHAMADAS_DE_ESTILO.get(nome)}")
    assert rec.ATRIBUTOS_DE_ESTILO <= inv.ATRIBUTOS_DE_ESTILO


def test_o_criterio_de_tecnico_por_identificador_e_o_mesmo_do_recorte():
    """A regra estreita do passo 6, palavra por palavra, exercida contra o instrumento novo.

    Motivo esperado, se falhar: a regra foi reescrita num dos dois lados. Ela e deliberadamente
    estreita -- sem espaco, sem acento, sem maiuscula inicial -- e cada afrouxamento dela move milhares
    de literais de uma vez.
    """
    for texto in ("tendencia", "n_atraso_nota", "col_a", "Titulo", "a b", "tendência", "Resumo",
                  "sem informacao", "SELECT", "x"):
        assert inv._identificador(texto) == cat._tecnico(texto), texto
