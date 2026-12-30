"""O PACOTE DO POWER BI NO IDIOMA DA ANALISE: a testemunha de SAIDA, lida do ZIP ENTREGUE.

POR QUE A TESTEMUNHA E DE SAIDA, E POR QUE ELA LE O ZIP E NAO AS FUNCOES. O pacote do Power BI tem
tres arquivos com texto -- `LEIA-ME.txt`, `carregar.pq` e `medidas.dax` -- e as provas que ja existiam
param antes de todos os tres:

  - `tests/test_inventario_de_texto.py` le o FONTE e diz quanto texto `exportacao.py` ainda deve.
    Fonte sem artefato passa verde com o artefato errado: um literal que migre para o catalogo e
    mesmo assim nao chegue ao pacote sai da conta do inventario e nao aparece em lugar nenhum.
  - `tests/pseudo_idioma.py::_produzir_painel` chama `exportacao._readme` DIRETO, com a `view` em
    memoria. Isso mede o texto, e nao o arquivo: a montagem do zip (`powerbi_package`) fica fora, e e
    ela que decide qual conteudo vai para `carregar.pq` e para `medidas.dax`.
  - `tests/test_exportacao.py` abre o zip, mas com UMA base e em UM idioma, por substring.

ENTAO AQUI O INSTRUMENTO E O PRODUTO INTEIRO: `service.export_dashboard(..., "powerbi", ...)` para
cada base do golden, nos DOIS idiomas, e o que se le sao os bytes de dentro do zip -- os mesmos que o
cliente recebe. E caro (uma analise e um pacote por base e por idioma, com a base exportada em
parquet), e por isso a geracao e `scope="module"`.

O QUE ELA NAO ALCANCA, e a fronteira esta escrita porque e menor do que parece: ela nao abre o
`base.parquet` nem o `base_dicionario.csv`. Os dois sao DADO -- a base higienizada do cliente e o
dicionario de colunas dela --, nao texto do produto, e quem mede a convencao deles e
`tests/test_exportacao.py::test_todo_csv_entregue_sai_na_mesma_convencao`.

A DECISAO DO DONO QUE ESTE ARQUIVO MEDE (decisao 4, 17/12): os NOVE NOMES DE MEDIDA ficam em
portugues, porque em Power BI o nome da medida E o identificador -- nao ha camada de nome de
exibicao, e `DIVIDE([Faturamento], [Pedidos efetivos])` referencia por nome. A pergunta que se cobra
aqui NAO e "toda referencia e nome de medida do pacote nos dois idiomas", e sim **"o conjunto de
nomes de medida e IDENTICO nos dois idiomas"**, por igualdade, base a base. No dia em que alguem
traduzir um nome, isto fica vermelho NOMEANDO o nome.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import golden_documentos as golden
import inventario_de_texto as inv
import pytest
from safe_analytics import exportacao, mensagens

RAIZ = Path(__file__).resolve().parents[1]

# A ANCORA DESTA PR: o commit da `main` em que ela nasceu. Os seis goldens de LEIA-ME foram gravados
# no commit 1 a partir do pacote que ESTE commit entrega, com a arvore limpa -- nunca de uma captura
# feita depois da mudanca de produto.
ANCORA = "b7b0df1"

# OS TRES ARQUIVOS DE TEXTO DO PACOTE, pelo nome que eles tem dentro do zip.
LEIA_ME = "LEIA-ME.txt"
CONSULTA = "carregar.pq"
MEDIDAS = "medidas.dax"

# O PISO DE LINHAS e o PISO DE MEDIDAS: abaixo deles a leitura REPROVA em vez de devolver vazio.
#
# Os dois sao UM de proposito, e nao uma estimativa do tamanho do artefato: o que eles respondem e
# "o leitor achou alguma coisa?". O tamanho de verdade e pinado por igualdade pelo golden (o LEIA-ME)
# e pela conferencia cruzada com a linha de contagem do proprio LEIA-ME (as medidas). Piso maior seria
# um segundo pino, desta vez sem medida por tras.
PISO_DE_LINHAS = 1
PISO_DE_MEDIDAS = 1

# A LINHA DE UM NOME DE MEDIDA dentro de `medidas.dax`: o nome sozinho, seguido de ` =`, e a expressao
# nas linhas de baixo. As linhas de dentro da expressao nao casam -- `VAR pares = SUMMARIZE(...)` tem
# valor DEPOIS do sinal --, e a contagem do que casa e conferida contra a linha `Medidas incluidas:`
# do LEIA-ME, que e outro arquivo do mesmo zip.
NOME_DE_MEDIDA = re.compile(r"^(.+) =$")

# A LINHA DO LEIA-ME QUE DIZ QUANTAS MEDIDAS O PACOTE TEM. Ela e a ponte entre os dois arquivos.
TOTAL_DE_MEDIDAS = re.compile(r"^Medidas inclu[ií]das: (\d+)\.$")


class PacoteSemTexto(AssertionError):
    """O canario desta superficie: o pacote saiu e nao tem texto nenhum para ler."""


# ================================================================================================
# A LEITURA DO PACOTE
# ================================================================================================

def linhas_do_readme(texto: str) -> list[str]:
    """As linhas do LEIA-ME, sem a ultima (vazia, do `\\n` final). ABORTA quando nao ha nenhuma.

    O ABORTO E AQUI E NAO EM CADA CASO, pelo mesmo motivo do motor do pseudo-idioma: leitor que
    devolve lista vazia faz toda prova que depende dele comparar vazio com vazio, e vazio e igual a
    vazio em qualquer comparacao.
    """
    linhas = texto.split("\n")
    if linhas and linhas[-1] == "":
        linhas = linhas[:-1]
    # COM CONTEUDO, e nao so contadas: o LEIA-ME tem linhas em branco entre os blocos, e um arquivo
    # feito so delas tem linha e nao tem texto. Contar linha crua deixaria `"\n"` passar pelo piso.
    if len([linha for linha in linhas if linha.strip()]) < PISO_DE_LINHAS:
        raise PacoteSemTexto(
            f"o {LEIA_ME} do pacote nao tem linha nenhuma com texto. O arquivo e o que o cliente abre "
            f"primeiro; um pacote com ele vazio passaria por qualquer comparacao que nao seja por "
            f"igualdade.")
    return linhas


def nomes_de_medida(dax: str) -> tuple[str, ...]:
    """Os nomes de medida do `medidas.dax` ENTREGUE, na ordem. ABORTA quando nao ha nenhum.

    E a leitura que responde a pergunta da decisao 4 -- e ela le o ARQUIVO, nao `dax_measures`:
    comparar a funcao consigo mesma nos dois idiomas seria a guarda que mede a si mesma, porque ela
    nem recebe idioma. O que tem de ser igual nos dois idiomas e o que o cliente carrega no modelo.
    """
    achados = tuple(casado.group(1) for linha in dax.split("\n")
                    if (casado := NOME_DE_MEDIDA.match(linha)))
    if len(achados) < PISO_DE_MEDIDAS:
        raise PacoteSemTexto(
            f"o {MEDIDAS} do pacote nao declara medida nenhuma. Conjunto vazio contra conjunto vazio "
            f"e igual nos dois idiomas, e passaria por prova de igualdade sem medir nada.")
    return achados


def total_declarado_no_readme(linhas: list[str]) -> int:
    """Quantas medidas o LEIA-ME diz que o pacote tem. ABORTA quando ele nao diz.

    A PONTE ENTRE OS DOIS ARQUIVOS DO MESMO ZIP, e e ela que impede a leitura de medidas de virar
    regra solta: se `NOME_DE_MEDIDA` passar a casar uma linha de dentro de uma expressao, a contagem
    diverge desta e reprova nomeando as duas.
    """
    for linha in linhas:
        casado = TOTAL_DE_MEDIDAS.match(linha)
        if casado:
            return int(casado.group(1))
    raise PacoteSemTexto(
        f"o {LEIA_ME} nao diz quantas medidas o pacote tem: a conferencia cruzada entre {LEIA_ME} e "
        f"{MEDIDAS} perdeu o lado dela, e a leitura de medidas ficaria sem nada que a confronte.")


def _do_pacote(caminho: str) -> dict:
    """Os tres arquivos de texto do zip entregue, decodificados, mais o que se le deles."""
    with zipfile.ZipFile(caminho) as pacote:
        dentro = set(pacote.namelist())
        faltando = sorted({LEIA_ME, CONSULTA, MEDIDAS} - dentro)
        if faltando:
            raise PacoteSemTexto(f"o pacote entregue nao tem {faltando}: {sorted(dentro)}")
        readme = pacote.read(LEIA_ME).decode("utf-8")
        consulta = pacote.read(CONSULTA).decode("utf-8")
        dax = pacote.read(MEDIDAS).decode("utf-8")
    linhas = linhas_do_readme(readme)
    return {"readme": readme, "linhas": linhas, "consulta": consulta, "dax": dax,
            "nomes": nomes_de_medida(dax), "total_declarado": total_declarado_no_readme(linhas)}


def _gerar(tmp_path_factory, idioma: str) -> dict:
    """Um pacote por base do golden, no idioma pedido. Devolve `{base: {...}}`.

    O IDIOMA ENTRA PELA API, e nao por baixo dela: `en-US` esta em `IDIOMAS_DISPONIVEIS` desde a PR C,
    entao `service.create(..., idioma=...)` o aceita e o caminho medido e o do produto inteiro.

    `confirmado=True` porque algumas bases do golden carregam coluna de dado pessoal e o produto exige
    confirmacao antes de empacotar -- e exigir e o certo: a confirmacao e do analista, e quem a mede e
    `tests/test_exportacao.py::test_pacote_avisa_dados_pessoais`.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    raiz = tmp_path_factory.mktemp(f"pacote-{idioma}")
    pedido = "" if idioma == mensagens.IDIOMA_PADRAO else idioma
    achados: dict[str, dict] = {}
    try:
        for base in golden.BASES:
            service, analise, pasta = golden.construir_analise(raiz / base.nome, base, pedido)
            destino = pasta / "saida"
            destino.mkdir(exist_ok=True)
            saida = service.export_dashboard(analise, "powerbi", str(destino), "pacote",
                                             confirmado=True)
            achados[base.nome] = _do_pacote(saida["caminho"])
            service.shutdown()
    finally:
        patch.undo()
    return achados


@pytest.fixture(scope="module")
def em_portugues(tmp_path_factory):
    """Os seis pacotes em `pt-BR`. Caro: uma analise e um pacote por base, uma vez por modulo."""
    return _gerar(tmp_path_factory, mensagens.IDIOMA_PADRAO)


@pytest.fixture(scope="module")
def em_ingles(tmp_path_factory):
    """Os seis pacotes em `en-US`, pelo mesmo caminho de produto."""
    return _gerar(tmp_path_factory, "en-US")


# ================================================================================================
# A ANCORA
# ================================================================================================

def test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio():
    """O sha de nascimento existe e e ancestral do HEAD. Golden sem origem e numero sem procedencia.

    Motivo esperado, se falhar: o historico foi reescrito, ou o clone e raso -- e o CI baixa o
    historico inteiro justamente por isto (veja `fetch-depth: 0` no fluxo de trabalho).
    """
    import subprocess

    existe = subprocess.run(["git", "cat-file", "-e", f"{ANCORA}^{{commit}}"],
                            cwd=RAIZ, capture_output=True)
    assert existe.returncode == 0, f"a ancora {ANCORA} nao existe neste repositorio"
    ancestral = subprocess.run(["git", "merge-base", "--is-ancestor", ANCORA, "HEAD"],
                               cwd=RAIZ, capture_output=True)
    assert ancestral.returncode == 0, f"a ancora {ANCORA} nao e ancestral do HEAD"


# ================================================================================================
# O CANARIO: leitura muda REPROVA, e ela nao dispara no pacote de verdade
# ================================================================================================

def test_a_leitura_do_leia_me_aborta_em_zero_linhas():
    """CENA QUE TEM DE REPROVAR: LEIA-ME vazio aborta, e nao devolve lista vazia.

    POR QUE ISTO E CASO E NAO CONFIANCA NO CODIGO: "verde a vazio" e a forma de defeito que esta serie
    ja pagou mais de uma vez, e ela e silenciosa por natureza -- todo numero vira zero de zero, e zero
    de zero passa em qualquer comparacao que nao seja por igualdade.
    """
    with pytest.raises(PacoteSemTexto) as erro:
        linhas_do_readme("")
    assert LEIA_ME in str(erro.value)
    with pytest.raises(PacoteSemTexto):
        linhas_do_readme("\n")


def test_a_leitura_de_medidas_aborta_em_zero_medidas():
    """CENA QUE TEM DE REPROVAR: `medidas.dax` sem nenhuma medida aborta.

    E A CENA QUE SALVA A PROVA DE IGUALDADE DOS NOMES: conjunto vazio E igual a conjunto vazio, entao
    um pacote sem medida nenhuma passaria naquela prova sem nada ser medido.
    """
    so_comentario = "// Medidas do Safe Analytics.\n\n"
    with pytest.raises(PacoteSemTexto) as erro:
        nomes_de_medida(so_comentario)
    assert MEDIDAS in str(erro.value)


def test_a_ponte_entre_os_dois_arquivos_aborta_quando_o_leia_me_nao_conta_medidas():
    """CENA QUE TEM DE REPROVAR: LEIA-ME sem a linha de contagem aborta.

    Sem o aborto, a leitura de nomes de medida ficaria sem nada que a confronte, e um padrao largo
    demais passaria a contar linha de dentro de expressao sem ninguem ver.
    """
    with pytest.raises(PacoteSemTexto) as erro:
        total_declarado_no_readme(["Pacote para Power BI", "Conteudo"])
    assert MEDIDAS in str(erro.value)


def test_o_canario_nao_dispara_nos_pacotes_de_verdade(em_portugues, em_ingles):
    """A outra ponta: com os doze pacotes de verdade, nenhuma das tres leituras aborta.

    Sem este par, os casos de cima mediriam apenas que `PacoteSemTexto` existe -- um canario que
    dispara sempre tambem passaria la.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        assert sorted(achados) == sorted(base.nome for base in golden.BASES), idioma
        for base, achado in sorted(achados.items()):
            assert len(achado["linhas"]) >= PISO_DE_LINHAS, f"{idioma}/{base}"
            assert len(achado["nomes"]) >= PISO_DE_MEDIDAS, f"{idioma}/{base}"


def test_a_contagem_de_medidas_bate_entre_o_leia_me_e_o_dax(em_portugues, em_ingles):
    """A PONTE EXERCIDA: o numero que o LEIA-ME declara e o numero de medidas que o DAX traz.

    DOIS ARQUIVOS DO MESMO ZIP, escritos por caminhos diferentes (`_readme` conta `measures`; o DAX e
    montado linha a linha em `powerbi_package`). Um padrao de leitura largo demais, ou uma medida que
    o LEIA-ME conte e o DAX nao escreva, reprova aqui.

    Motivo esperado, se falhar: `NOME_DE_MEDIDA` passou a casar linha de dentro de uma expressao, ou
    o pacote passou a contar medida que nao escreve.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            assert len(achado["nomes"]) == achado["total_declarado"], (
                f"{idioma}/{base}: o {MEDIDAS} traz {len(achado['nomes'])} medida(s) e o {LEIA_ME} "
                f"declara {achado['total_declarado']}")


# ================================================================================================
# A DECISAO 4: O CONJUNTO DE NOMES DE MEDIDA E IDENTICO NOS DOIS IDIOMAS
# ================================================================================================

def divergencia_de_nomes(em_pt: set[str], em_en: set[str]) -> dict[str, list[str]]:
    """O que cada lado tem e o outro nao. Vazio quando os dois conjuntos sao iguais.

    SEPARADA EM FUNCAO para a cena de controle poder exerce-la com um nome plantado: uma comparacao
    escrita dentro do caso so e vista concordando, e guarda que nunca foi vista reprovando e promessa.
    """
    achados = {"so em pt-BR": sorted(em_pt - em_en), "so em en-US": sorted(em_en - em_pt)}
    return {lado: nomes for lado, nomes in achados.items() if nomes}


def test_o_conjunto_de_nomes_de_medida_e_identico_nos_dois_idiomas(em_portugues, em_ingles):
    """A AFIRMACAO DA DECISAO 4, por IGUALDADE e base a base, sobre o arquivo ENTREGUE.

    EM POWER BI O NOME DA MEDIDA E O IDENTIFICADOR: nao ha camada de nome de exibicao, e
    `DIVIDE([Faturamento], [Pedidos efetivos])` referencia por nome. Traduzir um nome quebraria o
    relatorio que o cliente tenha construido sobre o pacote -- e por isso os nove ficam em portugues,
    por decisao do dono de 17/12, e por isso a pergunta desta prova e de IGUALDADE e nao de
    pertinencia.

    POR BASE, E NAO SO NA UNIAO: bases diferentes tem papeis de coluna diferentes e por isso geram
    conjuntos diferentes de medida. Comparar so a uniao deixaria uma base traduzir um nome e outra
    nao, e a uniao continuaria igual.

    Motivo esperado, se falhar: alguem pos um nome de medida no catalogo e o fez sair por idioma. Se
    foi de proposito, a decisao 4 mudou, e ela e do dono -- veja o cabecalho de `tests/pinos_painel.py`.
    """
    for base in sorted(em_portugues):
        divergindo = divergencia_de_nomes(set(em_portugues[base]["nomes"]),
                                          set(em_ingles[base]["nomes"]))
        assert not divergindo, (
            f"o conjunto de nomes de medida da base {base!r} difere entre os idiomas: {divergindo}. "
            f"Em Power BI o nome da medida E o identificador: renomear quebra o relatorio que o "
            f"cliente ja construiu sobre o pacote.")


def test_a_comparacao_de_nomes_de_medida_e_vista_acusando():
    """CONTROLE POSITIVO: com um nome traduzido, a comparacao ACUSA -- nomeando os dois lados.

    POR QUE ELE E OBRIGATORIO AQUI: o caso de cima compara dois conjuntos que hoje sao iguais, e
    `a == b` passa tambem quando os dois sao vazios, quando a leitura devolve sempre o mesmo objeto,
    ou quando o padrao de leitura parou de casar. A cena planta a traducao que a decisao 4 proibe e
    exige que ela apareca.
    """
    divergindo = divergencia_de_nomes({"Faturamento", "Clientes"}, {"Revenue", "Clientes"})
    assert divergindo == {"so em pt-BR": ["Faturamento"], "so em en-US": ["Revenue"]}, divergindo
    assert not divergencia_de_nomes({"Faturamento"}, {"Faturamento"})


# TODOS OS PAPEIS DE COLUNA PREENCHIDOS: e assim que o produto gera as NOVE medidas. O negocio e
# sintetico -- nome de coluna inventado, periodo de calendario, uma situacao perdida --, e o que ele
# serve e so para o gerador percorrer todos os ramos.
NEGOCIO_COM_TODOS_OS_PAPEIS = {
    "papeis": {"pedido": "pedido", "valor": "valor", "frete": "frete", "cliente": "cliente",
               "data_evento": "data_evento", "data_entrega": "data_entrega",
               "data_prometida": "data_prometida", "nota": "nota", "status": "status"},
    "periodo": {"inicio": "2024-01-01", "fim": "2025-01-01"},
    "perdidos": ["cancelado"],
}
MEDIDAS_COM_TODOS_OS_PAPEIS = 9

# OS TRES NOMES DE MEDIDA QUE COINCIDEM COM UM VALOR DO CATALOGO, e com qual chave. MEDIDO, nao
# previsto: sao TITULOS DE PAINEL do mesmo indicador (`painel.*`), e a coincidencia e natural -- o
# painel e a medida descrevem a mesma coisa, entao a frase e a mesma.
#
# E E ISSO QUE OS TORNA HOMONIMOS E NAO GEMEOS: nenhum caso mantem os dois lados iguais de proposito,
# e `dax_measures` nao le o catalogo em lugar nenhum -- o nome dele e literal escrito a mao, que por
# acaso casa com um valor. Eles contam como DIVIDA desta superficie, e e por isso que estao em
# `pinos_painel.HOMONIMOS` em vez de absolvidos. O pino aqui e por IGUALDADE: o dia em que um destes
# titulos de painel mudar de texto, a tabela se move e alguem le por que ela existe.
NOMES_QUE_COINCIDEM_COM_VALOR = {
    "Faturamento": "painel.medida.faturamento",
    "Clientes": "painel.clientes.titulo",
    "Nota média": "painel.nota.titulo",
}

# As chamadas que buscam texto no catalogo. O mesmo conjunto de `inventario_de_texto`, lido de la e
# nao copiado: duas listas que discordassem deixariam esta varredura cega para uma delas.
CHAMADAS_DE_MENSAGEM = inv.CHAMADAS_DE_MENSAGEM


def test_nenhum_nome_de_medida_e_chave_de_catalogo_e_o_gerador_nao_le_o_catalogo():
    """A OUTRA METADE DA DECISAO 4, na FONTE: o nome da medida nao pode VIR do catalogo.

    POR QUE A PROVA DE IGUALDADE ENTRE OS IDIOMAS NAO BASTA SOZINHA: ela passaria tambem num mundo em
    que os nove nomes ja saissem do catalogo e o `en-US` ainda nao os tivesse traduzido -- a queda de
    `t()` para o portugues entrega os mesmos nomes nos dois lados, e a prova ficaria verde ate o dia
    da traducao, que e exatamente o dia em que o modelo do cliente quebra. Entao a decisao se afirma
    tambem aqui: nenhum nome e chave, e o gerador nao chama o catalogo.

    AS DUAS COBRANCAS, e uma sozinha deixa um furo: sem a primeira, bastaria por `Faturamento` como
    chave para o nome virar texto traduzivel; sem a segunda, uma chave de OUTRO nome (um `exportacao.
    medida.*`, por exemplo) traria o mesmo efeito sem o literal aparecer.

    OS NOVE SAO DERIVADOS do produto -- nunca uma lista escrita aqui, que continuaria com nove no dia
    em que o produto tivesse dez.

    Motivo esperado, se falhar: um nome de medida virou chave de catalogo, ou `dax_measures` passou a
    chamar `t`. Nos dois casos a decisao 4 mudou, e ela e do dono -- veja `tests/pinos_painel.py`.
    """
    import ast

    nomes = [nome for nome, _expressao, _painel
             in exportacao.dax_measures(NEGOCIO_COM_TODOS_OS_PAPEIS)]
    assert len(nomes) == MEDIDAS_COM_TODOS_OS_PAPEIS, (
        f"o produto gera {len(nomes)} medida(s) com todos os papeis: {nomes}")
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        como_chave = sorted(nome for nome in nomes if nome in catalogo.mensagens)
        assert not como_chave, (
            f"{idioma}: nome de medida usado como CHAVE de catalogo: {como_chave}. Em Power BI o nome "
            f"da medida E o identificador; po-lo no catalogo e o primeiro passo para traduzi-lo.")
    arvore = ast.parse((inv.PACOTE / "exportacao.py").read_text(encoding="utf-8"))
    gerador = next(no for no in arvore.body
                   if isinstance(no, ast.FunctionDef) and no.name == "dax_measures")
    chamadas = sorted({
        no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
        for no in ast.walk(gerador) if isinstance(no, ast.Call)})
    de_mensagem = sorted(set(chamadas) & set(CHAMADAS_DE_MENSAGEM))
    assert not de_mensagem, (
        f"`dax_measures` passou a chamar o catalogo ({de_mensagem}): o nome da medida deixou de ser "
        f"identificador fixo e passou a depender do idioma.")


def test_a_coincidencia_dos_tres_nomes_com_valor_do_catalogo_e_a_declarada():
    """A COINCIDENCIA MEDIDA, por IGUALDADE nos dois sentidos -- e ela NAO absolve nada.

    TRES dos nove nomes coincidem com um VALOR do catalogo, e os tres sao titulo de painel do mesmo
    indicador. A coincidencia e real e nao se conserta: ela e a mesma frase para a mesma coisa. O que
    ela NAO pode virar e absolvicao -- e por isso os tres contam como homonimo em
    `pinos_painel.HOMONIMOS`, e nao como gemeo congelado: nenhum caso mantem os dois lados iguais, e
    `dax_measures` nao le o catalogo (o caso acima).

    NOS DOIS SENTIDOS: nome novo que passe a coincidir reprova (alguem escreveu no catalogo uma frase
    igual a um identificador de medida), e nome declarado que deixe de coincidir reprova tambem
    (o titulo de painel mudou de texto, e a tabela ficou apontando para o nada).

    Motivo esperado, se falhar: um titulo de painel mudou de texto, ou um nome de medida mudou.
    """
    nomes = [nome for nome, _expressao, _painel
             in exportacao.dax_measures(NEGOCIO_COM_TODOS_OS_PAPEIS)]
    por_valor = {}
    for chave, texto in mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens.items():
        if texto in nomes:
            por_valor.setdefault(texto, []).append(chave)
    medido = {nome: chaves[0] for nome, chaves in por_valor.items()}
    assert medido == NOMES_QUE_COINCIDEM_COM_VALOR, f"coincidencias medidas: {medido}"
    for nome, chaves in sorted(por_valor.items()):
        assert len(chaves) == 1, f"{nome!r} coincide com mais de uma chave: {chaves}"


# ================================================================================================
# O GOLDEN DO PORTUGUES: o LEIA-ME do sha de nascimento, linha a linha
# ================================================================================================

# AS LINHAS QUE ESTA PR ACRESCENTA AO LEIA-ME, por chave -- e esta tabela e o que mantem a afirmacao
# "o portugues sai identico" verificavel depois de o LEIA-ME ganhar uma linha.
#
# E A MESMA FORMA DO GOLDEN DO DOSSIE (`sem_as_linhas_de_hash`): o golden guarda o lado antigo
# INTEIRO, e a comparacao e feita sobre o artefato de hoje MENOS o que esta PR declarou acrescentar.
# Assim nenhuma linha some da comparacao por acidente: linha nova que nao esteja aqui reprova, e
# linha declarada aqui que nao exista no artefato reprova tambem.
#
# VAZIA NO COMMIT 1, de proposito: o commit de testes nasce sobre `b7b0df1`, onde o LEIA-ME ainda nao
# tem a linha nova, e ali a comparacao e direta. No commit que conserta ela tem UMA entrada -- a unica
# linha que esta PR acrescenta ao portugues entregue --, e e por isso que a afirmacao "o portugues sai
# identico" continua tendo o que a sustente: ela passa a valer sobre o LEIA-ME MENOS esta linha, e nao
# sobre uma comparacao afrouxada.
LINHAS_NOVAS_DO_README: tuple[str, ...] = ("exportacao.readme.nomes_de_medida",)


def _sem_as_linhas_novas(linhas: list[str]) -> list[str]:
    """O LEIA-ME sem as linhas que esta PR declarou acrescentar. ABORTA se alguma nao estiver la.

    O ABORTO E A METADE QUE IMPEDE A TABELA DE VIRAR DESCONTO: declarar uma linha que o artefato nao
    tem apagaria da comparacao uma linha que mudou por outro motivo.
    """
    texto_das_novas = [mensagens.t(chave) for chave in LINHAS_NOVAS_DO_README]
    faltando = [texto for texto in texto_das_novas if texto not in linhas]
    if faltando:
        raise PacoteSemTexto(
            f"linha(s) declarada(s) como nova(s) e ausente(s) do {LEIA_ME}: {faltando}. Declaracao de "
            f"linha que nao existe apaga da comparacao uma linha que mudou por outro motivo.")
    return [linha for linha in linhas if linha not in texto_das_novas]


def _nome_do_golden(base: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O nome do golden deste LEIA-ME. Montado por `golden.nome_do_entregavel`, nunca por f-string.

    `painel` E O PREFIXO porque esta superficie se chama "o painel exportado e o pacote para Power BI"
    (veja `pinos_painel.NOME_PUBLICO`): ela tem DOIS artefatos e UM prefixo de golden, declarado em
    `pinos_painel.PREFIXO_DO_GOLDEN`, e o segundo pedaco do nome diz qual dos dois e.
    """
    return golden.nome_do_entregavel(base, "painel", "readme", idioma)


@pytest.mark.parametrize("base", [b.nome for b in golden.BASES])
def test_o_leia_me_em_portugues_e_identico_ao_do_sha_de_nascimento(base, em_portugues):
    """O LEIA-ME em portugues, LINHA A LINHA, contra os bytes que a ancora entrega.

    E A AFIRMACAO CENTRAL DESTA PR: o portugues nao muda. O lado antigo nao e uma captura feita depois
    da mudanca -- os seis arquivos foram gravados no commit 1, a partir do pacote gerado em
    `b7b0df1`, com a arvore limpa. Se o portugues mudar um byte, isso e defeito desta PR e nao
    melhoria.

    Motivo esperado, se falhar: uma linha do LEIA-ME mudou de texto, de ordem ou de quebra; ou o
    pacote passou a escrever uma linha a mais (ou a menos) sem declara-la em `LINHAS_NOVAS_DO_README`.
    """
    esperado = golden.ler(_nome_do_golden(base))
    medido = [f"readme\t{linha}" for linha in _sem_as_linhas_novas(em_portugues[base]["linhas"])]
    assert medido == esperado, (
        f"o {LEIA_ME} em portugues da base {base!r} mudou em relacao a {ANCORA}: "
        f"{len(medido)} linha(s) medidas contra {len(esperado)} gravadas")


def test_o_golden_do_leia_me_nao_e_vazio_nem_cego(em_portugues):
    """OS PISOS do golden: ele tem linhas, e tem as ancoras de cada BLOCO do LEIA-ME.

    COMPARACAO CEGA CONCORDA COM TUDO -- e a licao que o golden dos documentos ja pagou cinco vezes.
    Uma leitura que deixasse de trazer o bloco "Como montar" devolveria uma lista mais curta que
    continuaria sendo igual a si mesma no dia em que o golden fosse regravado. Entao a comparacao vem
    com ancora por BLOCO: capa, conteudo, montagem e o rodape das medidas.

    Motivo esperado, se falhar: a leitura parou de descer em algum bloco do LEIA-ME.
    """
    for base, achado in sorted(em_portugues.items()):
        texto = achado["readme"]
        assert len(achado["linhas"]) >= 20, f"{base}: so {len(achado['linhas'])} linha(s)"
        assert "Pacote para Power BI · " in texto, f"{base}: sem a capa"
        assert "Documento confidencial." in texto, f"{base}: sem a linha de emissao"
        assert "\nConteúdo\n" in texto, f"{base}: sem o bloco de conteudo"
        assert "\nComo montar\n" in texto, f"{base}: sem o bloco de montagem"
        assert "Período das medidas: " in texto, f"{base}: sem o rodape das medidas"


def test_a_queda_para_base_inteira_e_exercida_por_alguma_base(em_portugues):
    """A QUEDA DO ROTULO DE PERIODO e exercida de verdade por pelo menos uma base do golden.

    POR QUE ISTO E CASO: `base inteira` e o que o LEIA-ME escreve quando a analise nao tem periodo
    gravado, e ela e a unica linha do arquivo que nao sai sempre. Sem uma base que a exercite, ela
    seria texto que nenhuma prova desta superficie alcanca -- e, depois desta PR, uma chave de
    catalogo sem consumidor medido.

    Motivo esperado, se falhar: toda base do golden passou a ter periodo gravado. Nesse caso a queda
    precisa de base sintetica dirigida, e esta linha e onde isso se diz.
    """
    com_queda = sorted(base for base, achado in em_portugues.items()
                       if "Período das medidas: base inteira." in achado["readme"])
    com_rotulo = sorted(set(em_portugues) - set(com_queda))
    assert com_queda, (
        "nenhuma base do golden exercita a queda para `base inteira`: aquela linha deixou de ter "
        "testemunha nesta superficie")
    assert com_rotulo, (
        "TODA base do golden cai para `base inteira`: entao o ramo com rotulo gravado e que ficou sem "
        "testemunha, e a comparacao nao distingue mais os dois")


# ================================================================================================
# O QUE ESTA PR MUDA, com a CARACTERIZACAO INVERTIDA
#
# Os quatro casos abaixo nasceram no commit 1 afirmando o comportamento de `b7b0df1` -- LEIA-ME montado
# por literal no sitio, comentario do Power Query dentro da constante, nenhuma chave `exportacao.*` no
# catalogo e nenhuma linha sobre os nomes de medida. Aqui eles estao INVERTIDOS: a mesma pergunta, a
# asercao oposta, no mesmo arquivo, para o diff do commit mostrar o antes e o depois lado a lado.
# Nunca `xfail`, nunca apagados.
# ================================================================================================

# AS FAMILIAS DO PACOTE, escritas aqui para o caso poder nomea-las. Elas NAO sao a fonte da derivacao:
# quem monta a chave e `exportacao._readme`/`exportacao.power_query`, por f-string, e o que estes casos
# conferem e que o fonte CITA o prefixo e que o catalogo TEM a familia.
FAMILIA_DO_README = "exportacao.readme."
FAMILIA_DO_POWER_QUERY = "exportacao.power_query."

# Quantas chaves cada familia tem. A contagem tambem esta em `tests/test_catalogo_do_resumo.py`, que e
# quem a cobra contra o arquivo de catalogo; aqui ela existe para o caso dizer o numero ao reprovar.
CHAVES_DO_README = 20
CHAVES_DO_POWER_QUERY = 2


def test_o_leia_me_sai_por_chave_de_catalogo():
    """CONSERTO (era: o LEIA-ME nasce de literais em portugues dentro de `exportacao.py`).

    O QUE ISSO CONSERTA: ate `b7b0df1` o pacote em ingles saia com o LEIA-ME inteiro em portugues, e
    nenhuma varredura de catalogo via aquelas frases -- elas nao eram chave de nada. Agora elas sao, e
    por isso a falta delas no traduzido aparece em `pendentes.painel`, derivada.

    A DERIVACAO E A DE `chaves_por_modulo`, e nao uma leitura propria: e dela que `pendentes` sai, e
    duas leituras do mesmo fonte divergiriam em silencio.

    Motivo esperado, se falhar: alguem voltou a escrever a linha no sitio, ou o prefixo deixou de ser
    literal na chamada -- e ai `ast` nao o ve, as chaves ficam sem superficie dona e a pendencia delas
    cai na lista do RESUMO, que e a lista do portao.
    """
    citadas = inv.chaves_por_modulo()["exportacao.py"]
    assert f"{FAMILIA_DO_README}*" in citadas, (
        f"`exportacao.py` nao cita o prefixo {FAMILIA_DO_README!r} como primeiro pedaco de f-string: "
        f"{sorted(citadas)}")
    assert f"{FAMILIA_DO_POWER_QUERY}*" in citadas, (
        f"`exportacao.py` nao cita o prefixo {FAMILIA_DO_POWER_QUERY!r}: {sorted(citadas)}")
    # E NENHUMA LINHA FICOU PARA TRAS: a montagem percorre `LINHAS_DO_README`, e toda entrada com
    # letra tem de ser chave de verdade. Entrada que nao fosse cairia no `KeyError` de `t`, mas so na
    # base que a imprimisse -- e aqui ela reprova antes, nomeando o sufixo.
    padrao = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
    faltando = sorted(sufixo for sufixo in exportacao.LINHAS_DO_README
                      if sufixo and f"{FAMILIA_DO_README}{sufixo}" not in padrao)
    assert not faltando, f"sufixo(s) de linha do LEIA-ME sem chave no catalogo: {faltando}"


def test_a_consulta_do_power_query_sai_com_o_comentario_por_chave():
    """CONSERTO (era: o comentario de `carregar.pq` vive dentro do literal `POWER_QUERY`).

    DUAS METADES, e uma sozinha nao vale: o comentario sai por chave E a marca `// ` fica no SITIO. Se
    ela fosse para o catalogo, uma traducao que a perdesse quebraria a consulta na mao do cliente --
    o Power BI leria a frase como codigo -- em vez de sair errada em prosa.

    Motivo esperado, se falhar: a constante antiga voltou, ou a marca de comentario foi para o
    catalogo.
    """
    assert not hasattr(exportacao, "POWER_QUERY"), (
        "a constante antiga voltou: ela carrega o comentario em portugues dentro do literal, e o "
        "pacote em ingles volta a entregar `carregar.pq` em portugues")
    assert callable(exportacao.power_query)
    corpo = exportacao.POWER_QUERY_CODIGO
    assert "Cole no Power BI" not in corpo and "Troque o caminho" not in corpo, (
        "o corpo da consulta ainda carrega o comentario")
    padrao = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
    for sufixo in exportacao.LINHAS_DO_COMENTARIO:
        assert f"{FAMILIA_DO_POWER_QUERY}{sufixo}" in padrao, f"sufixo {sufixo!r} sem chave"
    assert exportacao.MARCA_DE_COMENTARIO not in set(padrao.values()), (
        f"a marca de comentario {exportacao.MARCA_DE_COMENTARIO!r} virou valor de catalogo: traducao "
        f"que a perdesse quebraria a consulta na mao do cliente")


def test_o_catalogo_tem_a_familia_do_pacote_e_a_pendencia_do_traduzido_e_a_derivada():
    """CONSERTO (era: nenhuma chave `exportacao.*` no catalogo, em idioma nenhum).

    AS DUAS COISAS, e as duas por igualdade: o `pt-BR` TEM as 22 chaves, e o traduzido NAO TEM
    NENHUMA delas -- elas estao todas declaradas em `pendentes.painel`. Zero traducao entrou nesta PR:
    o ingles do pacote e rodada propria, revisada pelo dono frase a frase pela pagina de
    `scripts/revisao_do_catalogo.py`.

    O QUE ESTE CASO IMPEDE e a divida virar esconderijo: uma chave que entrasse no `en-US` sem revisao
    sairia desta conta em silencio, dentro de um pacote com cara de pronto.

    Motivo esperado, se falhar: a familia mudou de tamanho, ou alguem escreveu o ingles sem revisao --
    e ai `tests/test_portao_de_idioma.py` tambem reprova, pela derivacao de `pendentes`.
    """
    padrao = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    do_readme = {c for c in padrao.mensagens if c.startswith(FAMILIA_DO_README)}
    do_power_query = {c for c in padrao.mensagens if c.startswith(FAMILIA_DO_POWER_QUERY)}
    assert len(do_readme) == CHAVES_DO_README, f"{len(do_readme)} chave(s) de LEIA-ME"
    assert len(do_power_query) == CHAVES_DO_POWER_QUERY, f"{len(do_power_query)} do Power Query"
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        if idioma == mensagens.IDIOMA_PADRAO:
            continue
        traduzidas = sorted((do_readme | do_power_query) & set(catalogo.mensagens))
        assert not traduzidas, (
            f"{idioma}: {len(traduzidas)} chave(s) do pacote ja traduzida(s) -- {traduzidas[:3]}. Esta "
            f"PR nao escreve ingles nenhum; se ele entrou, foi sem a revisao do dono.")
        pendentes = set(catalogo.pendentes.get("painel", []))
        faltando = sorted((do_readme | do_power_query) - pendentes)
        assert not faltando, (
            f"{idioma}: chave(s) do pacote so em portugues e NAO declarada(s) em `pendentes.painel`: "
            f"{faltando}. Divida nao declarada e divida que some.")


def test_o_leia_me_explica_por_que_os_nomes_de_medida_ficam_em_portugues(em_portugues):
    """CONSERTO (era: o LEIA-ME nao diz nada sobre os nomes de medida).

    O QUE ISSO CONSERTA, e e a razao de a linha existir: sem ela o pacote em ingles pareceria MEIO
    PRONTO -- nove medidas em portugues no meio de um pacote em ingles -- em vez de deliberadamente
    estavel. Ela e a UNICA linha que esta PR acrescenta ao portugues entregue, e ela esta declarada em
    `LINHAS_NOVAS_DO_README`, que e o que mantem o golden medindo o resto byte a byte.

    O TEXTO VEM DO CATALOGO e nao esta escrito aqui: um literal repetido nesta prova concordaria com
    ele mesmo no dia em que a chave mudasse de texto, e essa e a guarda que mede a si mesma.

    Motivo esperado, se falhar: a linha saiu do LEIA-ME, ou mudou de posicao.
    """
    esperado = mensagens.t("exportacao.readme.nomes_de_medida")
    for base, achado in sorted(em_portugues.items()):
        assert achado["linhas"][-1] == esperado, (
            f"{base}: a ultima linha do LEIA-ME nao e a dos nomes de medida: "
            f"{achado['linhas'][-1]!r}")
        assert "Power BI" in esperado and "identificador" in esperado, (
            "a linha deixou de dizer POR QUE os nomes ficam em portugues; sem o motivo ela vira "
            "aviso sem razao, e a decisao 4 do dono some do artefato")
