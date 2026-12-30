"""(AV1) e (AV2): o resumo em ingles sem portugues dentro, com CONTROLE POSITIVO.

O ARQUIVO TEM DUAS METADES, e elas nasceram em commits diferentes de proposito. A PRIMEIRA e o
INSTRUMENTO mais os controles positivos sobre o portugues -- prova de que a busca ENXERGA --, e ela
veio antes porque era tudo o que dava para provar enquanto o ingles nao existia: um teste que
varresse o ingles antes dele ou ficaria pulado (e `scripts/trava_ci.py` reprova pulado) ou passaria
sobre conjunto vazio, que e a vacuidade que esta serie ja pagou caro. A SEGUNDA, no fim do arquivo,
e a varredura do ingles propriamente dita, que entrou com o `catalogo/en-US.json`.

Prova de deteccao vem antes de prova de ausencia; sem ela, "zero segmentos em ingles" e
indistinguivel de "o instrumento nao le nada". E e por isso que as duas metades continuam aqui: a
segunda so significa alguma coisa porque a primeira mede.

ESTE PARAGRAFO FOI CORRIGIDO NA RODADA 1 DA AUDITORIA. Ate ela, ele dizia que o lado ingles "entra
junto com o catalogo, e NAO AQUI" -- e o lado ingles ja estava aqui, no mesmo arquivo, no mesmo
head. Frase que descreve um arquivo que mudou embaixo dela e a mesma classe de defeito que o item 4
da auditoria achou no gerador da pagina de revisao, e foi varrida nos dois.

POR QUE DOIS INSTRUMENTOS, e nao so um. Dos 397 valores do `pt-BR.json`, uma parte grande nao tem
marcador nenhum de portugues -- "Indicador", "Valor", "Meta", "jan", "Registros analisados:
{num_quantidade}". Uma lista de marcadores com controle positivo "acusa o golden PT" passaria verde
com dezenas de chaves ainda em portugues no `en-US`. Entao:

  (AV1) POR IDENTIDADE DE SEGMENTO, derivado do catalogo. O conjunto dos segmentos literais do
        `pt-BR.json` (os mesmos nos `_Literal` que o pseudo-idioma de (P1) envolve) e procurado
        dentro do texto extraido do entregavel. Pega chave sem marcador.

  (AV2) POR MARCADOR, para o que NAO vem do catalogo: texto de painel, tema, assinatura, nota de
        sigilo, moeda, token de coluna desconhecido. AV1 nao ve nada disso, porque nada disso tem
        segmento no catalogo para comparar.

A ANCORA DO LADO PT DE TODA TESTEMUNHA DESTA PR e `d7c797c` -- a arvore da `main` em que ela nasce,
com a PR D mesclada. Os 30 goldens PT dessa arvore sao o lado antigo, e eles nao sao regravados em
commit nenhum. O lado EN nao tem antigo: ele nao existia antes desta PR.

O QUE CADA NUMERO DESTE ARQUIVO E. Todo numero aqui e CONTAGEM MEDIDA nesta arvore, com o nome do
caso que o re-mede ao lado. Nenhum deles e soma de numero de PR anterior.
"""

from __future__ import annotations

import re
from functools import lru_cache
import tempfile
from pathlib import Path

import pytest

import test_resumo_em_pseudo_idioma as pseudo
from safe_analytics import mensagens, rotulos

RAIZ = Path(__file__).resolve().parents[1]

# A arvore de onde o lado PT de toda testemunha desta PR foi medido. Escrito aqui porque numero sem
# procedencia envelhece calado: quem ler depois precisa saber de que arvore saiu cada contagem.
ANCORA_DO_LADO_PT = "d7c797c"

# ================================================================================================
# (AV1) O INSTRUMENTO: segmentos literais do catalogo portugues
# ================================================================================================

# A REGRA DE EXCLUSAO, e ela e REGRA e nao lista: segmento com menos de tres letras nao distingue
# idioma. " e ", ", ", " · ", "%" e "/" aparecem nos dois idiomas por construcao, e uma lista que os
# nomeasse um a um se tornaria o lugar onde alguem acrescenta "Faturamento" num dia apertado.
MINIMO_DE_LETRAS = 3


def segmentos_do_catalogo(idioma: str = mensagens.IDIOMA_PADRAO) -> set[str]:
    """Os segmentos literais de um catalogo, DENTRO de cada ramo de `plural` e de `select`.

    Sao os mesmos nos que `tests/test_resumo_em_pseudo_idioma._serializar` envolve em `[xx: ... ]`.
    Derivar daqui, e nao de uma lista, e o que faz uma chave nova entrar na varredura sozinha.
    """
    achados: set[str] = set()

    def andar(nos: list) -> None:
        for no in nos:
            if isinstance(no, mensagens._Literal):
                achados.add(no.texto)
            elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
                for corpo in no.ramos.values():
                    andar(corpo)

    for texto in mensagens.CATALOGOS[idioma].mensagens.values():
        andar(mensagens.analisar(texto))
    return {segmento for segmento in achados
            if sum(letra.isalpha() for letra in segmento) >= MINIMO_DE_LETRAS}


def normalizar(texto: str) -> str:
    """Espaco em branco colapsado. O PDF quebra a linha no meio da frase, e a quebra nao e idioma."""
    return " ".join(texto.split())


def expressao_do_segmento(segmento: str) -> re.Pattern:
    """O segmento como expressao TOLERANTE A QUEBRA DE LINHA e PRESA A FRONTEIRA DE PALAVRA.

    QUEBRA DE LINHA: `report.build_pdf` quebra a linha no meio da frase, e uma frase do catalogo
    vira tres ou quatro itens na sequencia extraida -- procurar a string literal nao acharia
    nenhuma delas. Cada corrida de espaco vira uma classe de espaco, e espaco na borda tambem.
    Sem isto, AV1 ficaria verde sobre um PDF inteiro em portugues, que e a forma mais cara de
    cegueira, porque o PDF e o que o cliente mais abre.

    FRONTEIRA DE PALAVRA, e ela e MEDIDA e nao precaucao -- veja
    `test_a_fronteira_de_palavra_tira_o_que_esta_declarado`, que REMEDE o numero e EXERCE cada
    exemplo. Sem ela, a varredura sobre os doze entregaveis INGLESES acusa SETE segmentos distintos,
    e QUATRO deles sao o segmento portugues aparecendo DENTRO de uma palavra inglesa legitima. Com a
    fronteira sobram TRES, e os tres tem explicacao DERIVADA -- veja `homografos_do_ingles` e
    `rotulos_humanizados`.

    OS QUATRO, com o lugar EXATO em que cada um casava, medido sobre o golden e nao lembrado:

      `mar`        dentro de "sum<mar>y", em "Executive summary"
      `out`        dentro de "with<out>", em "even without a straight line"
      `set`        dentro de "Data<set>", em "Dataset analyzed"
      `Categoria`  dentro de "Categorias", que e o NOME DA ANALISE -- dado autoral, nem texto do
                   produto nem rotulo de coluna

    DOIS DESSES EXEMPLOS ESTAVAM ERRADOS ate a rodada 1 da auditoria: diziam `mar` em "margin" e
    `out` em "about". Nenhuma das duas palavras aparece no lugar onde o segmento de fato casa, e nada
    remedia exemplo escrito em docstring -- por isso o caso abaixo passou a exercer os quatro.

    Acusar substring dentro de palavra faz a guarda reprovar o ingles CORRETO, e guarda que
    reprova o certo acaba desligada em vez de consertada.
    """
    corpo = r"\s+".join(re.escape(parte) for parte in segmento.split())
    if segmento[:1].isspace():
        corpo = r"\s" + corpo
    elif segmento[:1].isalnum():
        corpo = r"\b" + corpo
    if segmento[-1:].isspace():
        corpo = corpo + r"\s"
    elif segmento[-1:].isalnum():
        corpo = corpo + r"\b"
    return re.compile(corpo)


SEGMENTOS_PT = segmentos_do_catalogo()

INGLES = "en-US"

# Quantos entregaveis de resumo o golden prende POR IDIOMA, derivado de bases x formatos.
RESUMOS_NO_GOLDEN_EM_INGLES = 12

# Os dois conjuntos de exclusao, pinados por TAMANHO. Eles sao derivados (veja as funcoes), e o pino
# existe porque exclusao que cresce esconde vazamento: pequena e derivada ela e honesta, grande ela
# vira carta branca.
# 5 -> 6 na E3a, e o sexto NAO E TEXTO: ele e `acima`, que entrou em `SEGMENTOS_PT` como valor de
# `dossie.metodo.atipico.acima` e que casa dentro do catalogo ingles no RAMO DE UM `select` --
# `{cod_relacao, select, bem_acima{...} acima{...} other{...}}` de `negocio.rfm.o_que`. Nome de ramo
# de `select` e CODIGO, nao frase: ele nunca chega ao documento. A derivacao le o texto CRU da
# mensagem, e por isso ela enxerga nome de ramo -- propriedade medida e nao suposta, declarada aqui
# porque o numero subiu por ela e nao por homografia de verdade.
HOMOGRAFOS_DO_INGLES = 6
ROTULOS_HUMANIZADOS = 6


def segmentos_do_texto(texto: str) -> set[str]:
    """Os segmentos literais de UMA mensagem, pela mesma regra de `segmentos_do_catalogo`."""
    achados: set[str] = set()

    def andar(nos: list) -> None:
        for no in nos:
            if isinstance(no, mensagens._Literal):
                achados.add(no.texto)
            elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
                for corpo in no.ramos.values():
                    andar(corpo)

    andar(mensagens.analisar(texto))
    return {segmento for segmento in achados
            if sum(letra.isalpha() for letra in segmento) >= MINIMO_DE_LETRAS}


def partes_do_nome_do_golden(nome: str) -> tuple[str, str]:
    """`(documento, idioma)` de um nome de entregavel, pela regra de `golden`."""
    import golden_documentos as golden

    miolo = nome.rsplit(".", 1)[0]
    for idioma in golden.IDIOMAS_DO_GOLDEN:
        sufixo = golden.sufixo_do_idioma(idioma)
        if sufixo and miolo.endswith(sufixo):
            return miolo[: -len(sufixo)].split("-", 1)[1], idioma
    return miolo.split("-", 1)[1], mensagens.IDIOMA_PADRAO

# O ENVELOPE do pseudo-idioma, lido de volta: o conteudo de cada `[xx: ... ]` e EXATAMENTE um
# segmento do catalogo que chegou ao artefato. E essa a derivacao INDEPENDENTE contra a qual o
# controle positivo de AV1 se compara -- uma renderizacao diferente (em `xx`) do mesmo documento.
CONTEUDO_DO_ENVELOPE = re.compile(
    re.escape(pseudo.ABRE) + r"(.*?)" + re.escape(pseudo.FECHA), re.DOTALL
)


def texto_do_entregavel(geracao, formato_: str) -> str:
    """O texto do entregavel, SEM o nome da parte que a sequencia do golden prefixa.

    O prefixo e `word/document.xml\\t` no Word e `pdf\\t` no PDF. Deixa-lo dentro poe a palavra
    `pdf` no meio do texto medido -- medido: com o prefixo, 20 dos 82 segmentos do pseudo-idioma de
    uma base deixavam de casar, e o instrumento parecia cego por defeito DELE.
    """
    return "\n".join(linha.split("\t", 1)[1] for linha in geracao.nos[formato_])


def segmentos_pt_achados(texto: str) -> set[str]:
    """Os segmentos portugueses que aparecem neste texto. O coracao de AV1, nas duas direcoes."""
    return {normalizar(segmento) for segmento in SEGMENTOS_PT
            if expressao_do_segmento(segmento).search(texto)}


def classe_i_do_pseudo(texto: str) -> set[str]:
    """Os segmentos de catalogo que o artefato em `xx` carrega, lidos pelos envelopes."""
    achados = {normalizar(conteudo) for conteudo in CONTEUDO_DO_ENVELOPE.findall(texto)}
    return {segmento for segmento in achados
            if sum(letra.isalpha() for letra in segmento) >= MINIMO_DE_LETRAS}


# ------------------------------------------------------------------------------------------------
# As geracoes. Caras (uma passada por base, em dois formatos), entao uma vez por modulo.
# ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def em_portugues(tmp_path_factory):
    """Os resumos em `pt-BR`, pelo caminho do produto. O alvo do controle positivo."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    try:
        yield pseudo._gerar(patch, tmp_path_factory.mktemp("av-pt"), mensagens.IDIOMA_PADRAO)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def em_pseudo(tmp_path_factory):
    """Os mesmos resumos em `xx`. A derivacao independente do que veio do catalogo."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    pseudo._registrar_pseudo(patch)
    try:
        yield pseudo._gerar(patch, tmp_path_factory.mktemp("av-xx"), pseudo.PSEUDO)
    finally:
        patch.undo()


def entregaveis() -> tuple[str, ...]:
    """Os entregaveis de resumo que AV1 e AV2 medem, DERIVADOS de bases x formatos.

    Nunca uma lista de nomes: lista alcanca o que quem a escreveu lembrou, e uma base nova ficaria
    de fora em silencio -- exatamente como o resumo executivo ficou fora do golden por dois passos.
    """
    return tuple(f"{base.nome}-{formato_}"
                 for base in pseudo.bases_do_pseudo_idioma()
                 for formato_ in ("docx", "pdf"))


# O TAMANHO DA CLASSE (i) POR ENTREGAVEL, pinado por IGUALDADE e medido em `d7c797c`. Ele existe
# para o controle positivo nao poder ficar vacuo: "nenhum segmento faltou" e verdade trivial quando
# o conjunto derivado esta vazio, e conjunto vazio e exatamente o que um envelope quebrado produz.
# Re-medido por `test_o_tamanho_da_classe_i_por_entregavel_e_pinado_por_igualdade`.
#
# O PDF tem SEMPRE um segmento a mais que o Word na mesma base, nas seis: e o rodape de pagina
# (`resumo.rodape.pagina`, "Página {num_numero}"), que no PDF e desenhado por `on_page` e no Word
# vive em `word/footer1.xml` com o numero resolvido pelo campo do proprio Word.
CLASSE_I_POR_ENTREGAVEL = {
    "categorias-docx": 76, "categorias-pdf": 77,
    "negocio-docx": 66, "negocio-pdf": 67,
    "nivel-docx": 38, "nivel-pdf": 39,
    "pequena-docx": 34, "pequena-pdf": 35,
    "qualidade-docx": 58, "qualidade-pdf": 59,
    "vendas-docx": 56, "vendas-pdf": 57,
}


def test_o_conjunto_de_segmentos_do_catalogo_nao_e_vazio_nem_lista_a_mao():
    """PISO DE CEGUEIRA do proprio instrumento, antes de ele medir qualquer documento.

    Motivo esperado, se falhar: a derivacao parou de andar nos ramos de `plural`/`select`, ou a
    regra das tres letras comeu o catalogo inteiro. Nos dois casos AV1 ficaria verde sobre um
    ingles cheio de portugues, e o caso que pega isso e este.
    """
    assert len(SEGMENTOS_PT) > 300, (
        f"so {len(SEGMENTOS_PT)} segmento(s) derivado(s) do catalogo portugues; com tao poucos, "
        "a varredura nao mede"
    )
    # E a derivacao alcanca DENTRO dos ramos: estes dois so existem como corpo de `select`.
    for dentro_do_ramo in ("das vendas", "dos registros"):
        assert dentro_do_ramo in SEGMENTOS_PT, (
            f"{dentro_do_ramo!r} e corpo de ramo de `select` e sumiu da derivacao: a varredura "
            "parou de descer nos ramos, e e dentro deles que metade das frases mora"
        )
    # E a regra das tres letras tira o que nao distingue idioma, e so isso.
    for comum_aos_dois in (", ", " e ", " · ", "%"):
        assert comum_aos_dois not in SEGMENTOS_PT


def test_o_instrumento_acha_portugues_e_recusa_o_que_nao_esta_la(em_portugues):
    """A CENA PLANTADA: o instrumento tem de acusar o que foi posto e so o que foi posto.

    Sem a segunda metade, "achou" seria indistinguivel de "acha qualquer coisa": uma expressao
    larga demais casaria com o ingles inteiro e AV1 reprovaria o ingles correto, que e a falha que
    faz a pessoa seguinte afrouxar o instrumento em vez de consertar o produto.

    Motivo esperado, se falhar: `expressao_do_segmento` deixou de tolerar quebra de linha (primeira
    metade) ou passou a casar substring de palavra (segunda metade).
    """
    frase = "Registros analisados: "
    assert normalizar(frase) in segmentos_pt_achados(f"x {frase} y")
    # ATRAVESSANDO QUEBRA DE LINHA, que e como o PDF entrega a frase.
    quebrado = "Registros\nanalisados: 1.234"
    assert normalizar(frase) in segmentos_pt_achados(quebrado), (
        "o instrumento nao atravessa quebra de linha: no PDF a frase vira tres ou quatro itens, e "
        "sem isto AV1 ficaria verde sobre um PDF inteiro em portugues"
    )
    # E NAO ACHA O QUE NAO ESTA LA: texto em ingles de verdade, do mesmo documento.
    so_ingles = "Records analyzed: 1,234 Columns: 7 Duplicate rows: 0"
    assert segmentos_pt_achados(so_ingles) == set(), (
        f"o instrumento acusou portugues em texto que nao tem: {segmentos_pt_achados(so_ingles)}"
    )


def test_o_tamanho_da_classe_i_por_entregavel_e_pinado_por_igualdade(em_pseudo):
    """A derivacao independente nao pode encolher em silencio, e o pino e por IGUALDADE.

    Piso ("ao menos um segmento") deixaria passar o caso que importa: o envelope quebrado, que
    devolve conjunto quase vazio e faz o controle positivo abaixo concordar com tudo.

    Motivo esperado, se falhar: uma chave entrou ou saiu do caminho do resumo, ou o envelope do
    pseudo-idioma mudou de forma. Numero novo se escreve depois de medir, nunca somando ao antigo.
    """
    medido = {nome: len(classe_i_do_pseudo(texto_do_entregavel(em_pseudo[nome.rsplit("-", 1)[0]],
                                                               nome.rsplit("-", 1)[1])))
              for nome in entregaveis()}
    assert medido == CLASSE_I_POR_ENTREGAVEL, (
        "o tamanho da classe (i) por entregavel mudou (medido x declarado): "
        + ", ".join(f"{nome}: medido {medido[nome]}, declarado {CLASSE_I_POR_ENTREGAVEL.get(nome)}"
                    for nome in sorted(medido)
                    if medido[nome] != CLASSE_I_POR_ENTREGAVEL.get(nome))
    )
    # E a declaracao nao tem entrada orfa: nome declarado que nao e entregavel de hoje.
    assert set(CLASSE_I_POR_ENTREGAVEL) == set(entregaveis())


def test_o_controle_positivo_de_av1_acha_todo_segmento_que_chegou_ao_artefato(em_portugues, em_pseudo):
    """CONTROLE POSITIVO (a): rodado contra o PORTUGUES, o instrumento acha tudo o que esta la.

    A comparacao e de CONTEUDO e entre duas derivacoes independentes: de um lado, os segmentos que
    `segmentos_pt_achados` encontra no resumo em portugues; do outro, os segmentos que o
    pseudo-idioma marcou com envelope no MESMO documento renderizado em `xx`. A diferenca tem de
    ser vazia no sentido que importa -- nenhum segmento marcado pode escapar da busca.

    O SENTIDO CONTRARIO NAO E EXIGIDO, e isso e medida e nao concessao: a busca por substring acha
    tambem segmento que o documento imprime por outro caminho (o rotulo humanizado de uma coluna
    que o cliente nomeou `categoria`, classe (iii-b) de (P1)) e pedaco que atravessa a fronteira
    entre dois segmentos vizinhos (` das vendas.` e o fim de um segmento colado ao comeco do
    seguinte). Generosidade nessa direcao so torna a varredura do ingles MAIS exigente, nunca
    menos; cegueira na outra direcao e que seria furo, e e ela que este caso fecha.

    Motivo esperado, se falhar: `expressao_do_segmento` deixou de casar alguma forma que o
    documento imprime -- e ai AV1 nao enxerga aquela familia de frase em idioma nenhum.
    """
    escaparam: dict[str, list[str]] = {}
    vazios: list[str] = []
    for nome in entregaveis():
        base, formato_ = nome.rsplit("-", 1)
        marcados = classe_i_do_pseudo(texto_do_entregavel(em_pseudo[base], formato_))
        achados = segmentos_pt_achados(texto_do_entregavel(em_portugues[base], formato_))
        # A NAO-VACUIDADE DO PROPRIO CONTROLE, entregavel por entregavel e sem numero novo: o
        # conjunto comparado e o mesmo que o caso de cima pina por igualdade. Sem esta linha,
        # envelope quebrado deixaria `marcados` vazio e "nada escapou" viraria verdade trivial.
        if len(marcados) != CLASSE_I_POR_ENTREGAVEL[nome]:
            vazios.append(f"{nome}: comparou {len(marcados)} segmento(s), declarado "
                          f"{CLASSE_I_POR_ENTREGAVEL[nome]}")
        if marcados - achados:
            escaparam[nome] = sorted(marcados - achados)
    assert not vazios, (
        "o controle positivo comparou um conjunto diferente do declarado, e por isso ele nao prova "
        "o que diz: " + "; ".join(vazios)
    )
    assert not escaparam, (
        "segmento(s) que o artefato imprime e a busca NAO acha, por entregavel: "
        + "; ".join(f"{nome}: {itens}" for nome, itens in sorted(escaparam.items()))
        + ". Com eles fora do alcance, AV1 ficaria verde com essas frases em portugues dentro do "
          "resumo em ingles."
    )


# ================================================================================================
# (AV2) POR MARCADOR, para o texto que nao vem do catalogo
# ================================================================================================

# OS MARCADORES. Letra acentuada do portugues e palavra curta delimitada por espaco.
#
# A LISTA FOI MEDIDA, E NAO COPIADA DO PLANO, e a medida achou duas coisas (as duas viram achado no
# corpo da PR):
#
#   - ` as ` e ` do ` tambem sao PALAVRAS INGLESAS ("treated as lost", "those who do come back").
#     Marcador ambiguo acusaria o ingles CORRETO, e teste que reprova o certo acaba afrouxado. Eles
#     ficam na lista -- o controle positivo abaixo vale para eles --, e a particao que decide quais
#     entram na varredura do ingles e DERIVADA do catalogo ingles revisado, nao escrita a mao. Essa
#     particao nasce no commit que traz o `en-US.json`, porque antes dele nao ha o que derivar.
#   - `â` e `ô` nao acusam NENHUM dos doze resumos portugueses de hoje: nenhum dos 397 valores do
#     catalogo e nenhum dado das bases sinteticas os contem. Pela regra do plano eles seriam lista
#     morta e reprovariam; aqui eles ficam DECLARADOS em `MARCADORES_SEM_ACUSACAO`, com a contagem
#     pinada, porque sao letras que so o portugues escreve e custam nada na varredura do ingles.
MARCADORES_PT = (
    "ã", "õ", "ç", "á", "é", "í", "ó", "ú", "â", "ê", "ô",
    " não ", " é ", " dos ", " das ", " com ", " para ", " de ", " do ", " da ", " em ",
    " uma ", " os ", " as ", "ção",
)

# Os marcadores que NENHUM resumo portugues de hoje acusa, com o motivo medido. Pinado por
# igualdade: marcador que passe a acusar sai daqui, e marcador novo que nao acuse entra com motivo.
MARCADORES_SEM_ACUSACAO = {
    "â": "nenhum dos 397 valores do `pt-BR.json` e nenhum valor das seis bases sinteticas tem `â`; "
         "as palavras do catalogo que o teriam em outro texto ('câmbio', 'ângulo') nao aparecem no "
         "recorte do resumo. Fica na lista porque so o portugues escreve esta letra.",
    "ô": "mesmo motivo de `â`: 'ônus', 'môvel' e afins nao estao no recorte do resumo. Condicao de "
         "saida: uma frase nova do catalogo com estas letras tira a entrada daqui sozinha, pelo "
         "caso que pina a particao.",
}

# Quantos marcadores cada resumo portugues acusa, pinado por IGUALDADE e medido em `d7c797c`.
# Contagem, e nao piso: o PDF de `negocio` acusa um a menos que o Word da mesma base, e um piso
# esconderia a queda de 22 para 1. Re-medido por
# `test_a_contagem_de_marcadores_por_resumo_pt_e_pinada_por_igualdade`.
MARCADORES_POR_RESUMO_PT = {
    "categorias-docx": 23, "categorias-pdf": 23,
    "negocio-docx": 22, "negocio-pdf": 21,
    "nivel-docx": 20, "nivel-pdf": 19,
    "pequena-docx": 20, "pequena-pdf": 20,
    "qualidade-docx": 22, "qualidade-pdf": 22,
    "vendas-docx": 22, "vendas-pdf": 22,
}


def _marcadores_achados(texto: str) -> list[str]:
    return [marcador for marcador in MARCADORES_PT if marcador in texto]


def test_cada_marcador_de_av2_acusa_um_resumo_portugues_ou_esta_declarado(em_portugues):
    """CONTROLE POSITIVO de AV2: marcador que nao acusa nada e lista morta.

    Lista morta e o jeito de AV2 ficar verde sem medir: um marcador escrito errado (`çao` por
    `ção`) nunca acusaria ingles nenhum, e ninguem notaria. Entao cada marcador tem de acusar ao
    menos um dos doze resumos portugueses, ou estar declarado com o motivo medido.

    Motivo esperado, se falhar: marcador novo entrou sem passar pela medida, ou um dos declarados
    passou a aparecer (e ai ele sai da declaracao e entra no controle).
    """
    acusacoes = {marcador: 0 for marcador in MARCADORES_PT}
    for nome in entregaveis():
        base, formato_ = nome.rsplit("-", 1)
        for marcador in _marcadores_achados(texto_do_entregavel(em_portugues[base], formato_)):
            acusacoes[marcador] += 1
    mudos = sorted(marcador for marcador, quantos in acusacoes.items() if not quantos)
    assert mudos == sorted(MARCADORES_SEM_ACUSACAO), (
        f"marcador(es) que nao acusam nenhum resumo portugues: {mudos}; declarado(s): "
        f"{sorted(MARCADORES_SEM_ACUSACAO)}. Marcador que nao acusa nada nunca acusaria o ingles."
    )
    for marcador, motivo in MARCADORES_SEM_ACUSACAO.items():
        assert marcador in MARCADORES_PT, f"{marcador!r} declarado e fora da lista"
        assert len(motivo) > 120, f"{marcador!r}: motivo de nao acusar curto demais"


def test_a_contagem_de_marcadores_por_resumo_pt_e_pinada_por_igualdade(em_portugues):
    """O tamanho da acusacao por entregavel, por IGUALDADE -- a nao-vacuidade de AV2.

    Motivo esperado, se falhar: o texto entregue em portugues mudou de vocabulario, ou a extracao
    perdeu uma parte do documento. Os dois sao noticia, e nenhum deles se conserta mexendo aqui.
    """
    medido = {nome: len(_marcadores_achados(
        texto_do_entregavel(em_portugues[nome.rsplit("-", 1)[0]], nome.rsplit("-", 1)[1])))
        for nome in entregaveis()}
    assert medido == MARCADORES_POR_RESUMO_PT, (
        "a contagem de marcadores por resumo portugues mudou (medido x declarado): "
        + ", ".join(f"{nome}: medido {medido[nome]}, declarado {MARCADORES_POR_RESUMO_PT.get(nome)}"
                    for nome in sorted(medido)
                    if medido[nome] != MARCADORES_POR_RESUMO_PT.get(nome))
    )
    assert set(MARCADORES_POR_RESUMO_PT) == set(entregaveis())


# ================================================================================================
# A LISTA DE PENDENTES E DERIVADA, e e ela que decide se um idioma entra em `IDIOMAS_DISPONIVEIS`
# ================================================================================================

@lru_cache(maxsize=1)
def _chaves_do_recorte() -> frozenset[str]:
    """As chaves de catalogo que o RECORTE DO RESUMO cita. O universo do portao, derivado.

    DERIVADA DOS LITERAIS DO RECORTE, que e o mesmo instrumento com que
    `tests/test_catalogo_do_resumo.py` classifica cada literal do resumo (a classe `chave de
    catalogo`). Nenhuma chave e escrita aqui: o que decide e se o literal esta DENTRO do recorte.

    O PREFIXO DE F-STRING CONTA PELA FAMILIA INTEIRA, pela mesma razao de
    `inventario_de_texto.chaves_da_superficie`: `f"periodo.mes.{nn}"` deixa no fonte o literal
    `periodo.mes.`, e cita doze chaves -- contar uma so faria onze chaves do resumo ficarem sem portao.
    """
    import recorte_do_resumo as rec

    do_catalogo = set(mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens)
    achadas: set[str] = set()
    for literal in rec.literais_do_recorte():
        texto = literal.texto
        if texto in do_catalogo:
            achadas.add(texto)
        elif texto.endswith("."):
            achadas |= {chave for chave in do_catalogo if chave.startswith(texto)}
    return frozenset(achadas)


def _chaves_faltando(idioma: str) -> list[str]:
    """As chaves DO RESUMO que este catalogo NAO tem. A derivacao do PORTAO, por idioma.

    O RECORTE E O DO RESUMO, e nao o catalogo inteiro -- e esta e a DECISAO DO DONO de 17/12 (opcao
    (a)) escrita em codigo. A frase dela esta em `mensagens.idiomas_sem_pendencia`: o portao le
    `pendentes.resumo` e mais nada, "para que uma superficie nova declarar pendencia NAO tire o idioma
    da oferta de carona -- o resumo, que o dono leu frase a frase e aprovou por digesto, nao some da
    API por causa de uma superficie que ninguem prometeu ainda".

    O QUE ESTAVA ERRADO, e e ACHADO da E3a e nao ajuste de conveniencia. A derivacao comparava o
    catalogo INTEIRO: `chaves(pt-BR) - chaves(traduzido)`. Enquanto nenhuma PR acrescentava chave fora
    do resumo os dois recortes coincidiam, e a divergencia nao aparecia. Na PRIMEIRA PR de mecanismo de
    outra superficie (a E3a, com 223 chaves de `dossie.*`), ela passa a exigir que `pendentes.resumo`
    liste as 223 -- e `pendentes.resumo` nao vazio TIRA `en-US` de `IDIOMAS_DISPONIVEIS`, derrubando os
    doze entregaveis traduzidos do golden. Ou seja: a derivacao larga, aplicada ao primeiro caso que
    ela existia para cobrir, produz exatamente o efeito que a decisao do dono existia para impedir.

    O RECORTE SAI DE `recorte_do_resumo.chaves_referenciadas`, o mesmo instrumento que
    `tests/test_catalogo_do_resumo.py` usa para dizer quais chaves sao do resumo. Ele e DERIVADO do
    fonte dos modulos do recorte, nunca uma lista. As chaves das OUTRAS superficies tem derivacao
    propria, por superficie, em `inventario_de_texto.pendentes_derivados`, e sao conferidas por
    `tests/test_portao_de_idioma.py` -- entao nenhuma chave fica sem quem a cobre.
    """
    referencia = _chaves_do_recorte()
    assert referencia, (
        "o recorte do resumo nao referencia chave nenhuma: a derivacao do portao quebrou, e lista "
        "declarada vazia passaria a valer como prova de catalogo completo")
    return sorted(referencia - set(mensagens.CATALOGOS[idioma].mensagens))


def test_a_lista_de_pendentes_de_cada_catalogo_e_igual_a_derivada_do_portugues():
    """`pendentes.resumo` DECLARADO tem de ser igual ao CALCULADO. Lista vazia com chave faltando reprova.

    E a diferenca entre "o ingles esta completo" e "alguem escreveu que esta". `IDIOMAS_DISPONIVEIS`
    sai de `pendentes.resumo == []`; sem este caso, um `en-US.json` com trinta chaves a menos e a
    lista vazia entraria na API e entregaria resumo meio traduzido ao cliente -- a queda silenciosa
    de `t()` para o portugues, dentro de um documento em ingles.

    Motivo esperado, se falhar: um catalogo ganhou chave que outro nao tem, ou a lista declarada
    ficou desatualizada em relacao a diferenca real.
    """
    assert mensagens.CATALOGOS, "nenhum catalogo em disco: o invariante nao mede nada"
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        declarada = catalogo.pendentes.get(mensagens.SUPERFICIE_DO_RESUMO)
        calculada = _chaves_faltando(idioma)
        assert declarada == calculada, (
            f"{idioma}: `pendentes.resumo` declarado {declarada} e o calculado "
            f"(chaves do pt-BR que faltam) e {calculada}"
        )


def test_a_derivacao_de_pendentes_reprova_a_cena_de_chave_faltando(monkeypatch):
    """A NAO-VACUIDADE do caso acima: hoje ele compara `[] == []` e precisa provar que mede.

    A cena e sintetica -- um catalogo em memoria com uma chave a menos e a lista declarada vazia --,
    e o que ela afirma e que a derivacao ACUSA, nomeando a chave. Sem ela, o caso de cima ficaria
    verde para sempre do dia em que a derivacao devolvesse lista vazia por engano.

    Motivo esperado, se falhar: `_chaves_faltando` parou de olhar o conjunto de chaves.
    """
    completo = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
    alvo = "resumo.secao.resumo_executivo"
    assert alvo in completo
    furado = {chave: valor for chave, valor in completo.items() if chave != alvo}
    monkeypatch.setitem(mensagens.CATALOGOS, "zz",
                        mensagens.Catalogo("zz", furado, {mensagens.SUPERFICIE_DO_RESUMO: []}))
    assert _chaves_faltando("zz") == [alvo], (
        "a derivacao nao acusou a chave retirada: com ela cega, lista declarada vazia passaria a "
        "valer como prova de catalogo completo"
    )
    # E a cena REPRODUZ a reprovacao do caso de cima, em vez de so afirmar a derivacao.
    with pytest.raises(AssertionError, match="resumo_executivo"):
        test_a_lista_de_pendentes_de_cada_catalogo_e_igual_a_derivada_do_portugues()


def test_os_rotulos_de_coluna_tem_texto_em_todo_idioma_disponivel():
    """Idioma disponivel sem `rotulos.coluna.*` entregaria nome de coluna em portugues.

    Isto e a mesma guarda de `IDIOMAS_COM_GRAMATICA` em `tests/test_rotulos_por_idioma.py`, do
    outro lado: la o pino cobre a GRAMATICA, aqui ele cobre o TEXTO. A queda de `t()` para o
    portugues e silenciosa por desenho (o pseudo-idioma vive dela), e o que a torna segura e haver
    um caso que proibe a queda onde ela seria furo.

    Motivo esperado, se falhar: um idioma entrou em `IDIOMAS_DISPONIVEIS` sem as chaves de rotulo.
    """
    assert mensagens.IDIOMAS_DISPONIVEIS, "nenhum idioma disponivel: o invariante nao mede nada"
    for idioma in mensagens.IDIOMAS_DISPONIVEIS:
        faltando = sorted(coluna for coluna in rotulos.PHRASES
                          if f"{rotulos.PREFIXO_DA_COLUNA}{coluna}"
                          not in mensagens.CATALOGOS[idioma].mensagens)
        assert not faltando, f"{idioma}: sem texto para {len(faltando)} coluna(s): {faltando[:5]}"


# ================================================================================================
# (f-EN) A VARREDURA DO INGLES: zero segmento portugues nos doze entregaveis que esta PR acrescenta
#
# E a afirmacao central sobre o que esta PR entrega. Ate aqui o arquivo trazia o INSTRUMENTO e os
# controles positivos sobre o portugues -- prova de que a busca ENXERGA --, e isso era tudo o que dava
# para provar antes de o ingles existir. Agora o ingles existe, sao doze arquivos comparados byte a
# byte dentro de um repositorio publico, e "nenhum portugues vazou neles" precisa de testemunha.
#
# A VARREDURA RODA SOBRE OS ENTREGAVEIS, NAO SOBRE O CATALOGO. Catalogo e a FONTE; artefato e o que o
# cliente abre. Um catalogo inteiramente ingles ainda entrega portugues se um sitio do produto imprime
# literal, se uma chave cai para o `pt-BR` por estar ausente, ou se um texto GRAVADO no cofre nunca
# passou pelo catalogo -- e nada disso aparece lendo o `en-US.json`.
#
# O LADO LIDO E O GOLDEN COMMITADO, e nao uma geracao nova: sao os mesmos bytes que o cliente
# receberia, congelados na arvore, e a igualdade entre eles e o que o produto gera hoje e prendida por
# `test_o_texto_do_entregavel_e_o_mesmo_do_golden_gravado`. Ler o golden faz esta varredura custar
# zero segundo de geracao; a falsificacao abaixo, que PRECISA de geracao, a paga uma vez.
# ================================================================================================


def entregaveis_em_ingles() -> tuple[str, ...]:
    """Os entregaveis em idioma nao-padrao, DERIVADOS da enumeracao do golden.

    Nunca uma lista de nomes: base nova, formato novo ou IDIOMA novo entram nesta varredura sozinhos.
    """
    import golden_documentos as golden

    return tuple(nome for nome in golden.entregaveis_do_golden()
                 if golden.sufixo_do_idioma(INGLES) in nome.rsplit(".", 1)[0])


def texto_do_golden(nome: str) -> str:
    """O texto de um entregavel, lido do golden commitado e sem o prefixo de parte."""
    import golden_documentos as golden

    return "\n".join(linha.split("\t", 1)[1] for linha in golden.ler(nome))


def homografos_do_ingles() -> set[str]:
    """Segmentos portugueses que o PROPRIO INGLES APROVADO contem como palavra. DERIVADO.

    E o ponto cego honesto da varredura por identidade de segmento: `data` e palavra portuguesa (dia do
    calendario) E palavra inglesa (dado), e `UTC` e a mesma sigla nos dois idiomas. Achar um deles no
    artefato ingles NAO e evidencia de vazamento -- o ingles que o dono aprovou escreve essas mesmas
    letras, e a varredura nao tem como distinguir a origem.
    #
    A LISTA E DERIVADA DO CATALOGO INGLES, nao escrita a mao, e a diferenca importa: uma lista a mao
    seria o lugar onde alguem acrescenta `Faturamento` num dia apertado. Derivando, so entra aqui o que
    o texto APROVADO PELO DONO de fato contem -- e se uma frase inglesa mudar, a lista muda junto.
    """
    return {normalizar(segmento) for segmento in SEGMENTOS_PT
            if expressao_do_segmento(segmento).search(_ingles_aprovado())}


def _ingles_aprovado() -> str:
    """O catalogo ingles COMO ESTA NO DISCO, e nao como esta em `mensagens.CATALOGOS`.

    A DIFERENCA E O ACHADO QUE A FALSIFICACAO PEGOU, e ela pegou contra mim. A primeira versao destas
    exclusoes lia `mensagens.CATALOGOS[INGLES]`, que a cena de falsificacao CORROMPE de proposito: com
    isso, o portugues plantado entrava na lista de permitidos e a varredura engolia exatamente o que a
    cena punha para ela achar. Os quatro segmentos plantados eram encontrados e os quatro eram
    excluidos -- verde perfeito, medindo nada.

    Lendo do disco, a exclusao fala do texto que o DONO APROVOU, que e o unico ingles que tem o direito
    de absolver um segmento. Nenhum `monkeypatch` alcanca este caminho, e e esse o ponto.
    """
    import json

    arquivo = mensagens.PASTA_DOS_CATALOGOS / f"{INGLES}.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    return "\n".join(dados["mensagens"].values())


def rotulos_humanizados(geracoes) -> set[str]:
    """Segmentos que o PRODUTO escreve ao humanizar nome de coluna, em ingles. DERIVADO, chamando-o.

    E a classe (iii-b) de (P1), ja declarada como furo desde o passo 6: nome de coluna que o cliente
    escreveu em portugues e que nenhuma tabela conhece sai como esta -- `Valor venda`, `Nota`, `Gasto`.
    A varredura acharia `Valor` ali e chamaria de vazamento, e nao e: e o nome que o cliente deu a
    coluna dele, pela mesma razao pela qual o nome da ANALISE tambem nao e traduzido.

    A exclusao e por REGRA e nao por lista: ela pergunta ao produto (`rotulos.friendly_name` sobre as
    colunas do perfil, em `en-US`) quais rotulos ele monta, e exclui o que couber dentro de um deles.
    """
    rotulos_do_produto: set[str] = set()
    for geracao in geracoes.values():
        rotulos_do_produto |= set(geracao.colunas)
        rotulos_do_produto |= {rotulos.friendly_name(coluna, idioma=INGLES)
                               for coluna in geracao.colunas}
    return {normalizar(segmento) for segmento in SEGMENTOS_PT
            if any(expressao_do_segmento(segmento).search(rotulo)
                   for rotulo in rotulos_do_produto)}
    # NOTA DE USO, e ela e consequencia do mesmo achado: esta funcao chama o PRODUTO
    # (`rotulos.friendly_name`), entao ela so diz a verdade com o catalogo APROVADO instalado. Quem a
    # chamar de dentro de uma cena que corrompe o catalogo recebe os rotulos da cena, e nao os do
    # produto -- veja `_ingles_aprovado`. A falsificacao abaixo a chama DEPOIS de desfazer a cena.


def nomes_de_analise(geracoes) -> set[str]:
    """Segmentos que cabem dentro do NOME DA ANALISE. DERIVADO, perguntando a propria geracao.

    A TERCEIRA EXCLUSAO, e ela entrou na E3a por MEDIDA e nao por precaucao. O nome da analise e DADO
    AUTORAL -- quem o escolhe e o usuario -- e ele sai byte a byte em qualquer idioma: `Vendas Q4
    Nordeste` tem de sair assim no relatorio em ingles, e `golden_documentos.construir_analise` diz
    isso com todas as letras. Ate `84b2dd1` nenhum nome de base coincidia com segmento do catalogo, e
    por isso a exclusao nao precisava existir. A E3a acrescentou `dossie.checklist.area.qualidade`, com
    o valor `Qualidade`, e a terceira base do golden se chama `Qualidade` -- entao a varredura passou a
    acusar como vazamento o NOME que o proprio teste deu a analise.

    A exclusao e por REGRA e nao por lista, como as outras duas: ela pergunta a geracao qual e o nome
    da analise (`doc["nome"]`) e exclui o que couber dentro dele.
    """
    nomes = {str((geracao.doc or {}).get("nome", "")) for geracao in geracoes.values()}
    nomes = {nome for nome in nomes if nome}
    assert nomes, "nenhuma geracao tem nome de analise: a derivacao desta exclusao quebrou"
    return {normalizar(segmento) for segmento in SEGMENTOS_PT
            if any(expressao_do_segmento(segmento).search(nome) for nome in nomes)}


# QUANTOS SEGMENTOS A VARREDURA EXAMINA, pinado por IGUALDADE -- o eixo de NAO-VACUIDADE.
#
# "Zero segmento portugues achado" e verdade trivial quando o conjunto examinado esta vazio, e conjunto
# vazio e exatamente o que uma derivacao quebrada produz. Este numero e `len(SEGMENTOS_PT)` x
# `len(entregaveis_em_ingles())`, remedido pelo caso, e ele cai a zero no instante em que a derivacao
# do catalogo ou a enumeracao dos entregaveis parar de medir.
# 5.436 -> 8.280 na E3a: `SEGMENTOS_PT` sobe de 453 para 690 com as 223 chaves de `dossie.*`, e o
# numero e o produto por doze entregaveis. O conjunto EXAMINADO crescer e bom -- a varredura passa a
# procurar tambem o portugues do dossie dentro dos entregaveis ingleses --, e o que ele mede continua
# sendo nao-vacuidade.
# Quantos segmentos cabem dentro do NOME DA ANALISE das bases do golden. Um: `Qualidade`.
NOMES_DE_ANALISE = 1

# 8.280 -> 8.532 na E2a: `SEGMENTOS_PT` sobe de 690 para 711 com as 31 chaves de `painel_html.*`
# (vinte e um segmentos distintos; os outros dez coincidem com segmento que ja existia), e o numero e o
# produto por doze entregaveis. REMEDIDO sobre a arvore rebaseada, nao somado: o universo desta
# varredura e o catalogo PORTUGUES inteiro, e as duas entregas o fizeram crescer.
# 8.532 -> 8.820 na E2b, pelo mesmo mecanismo: `SEGMENTOS_PT` sobe de 711 para 735 com as 22 chaves
# de `exportacao.*` (vinte e quatro segmentos distintos entram; as linhas interpoladas quebram em
# mais de um segmento, e parte deles coincide com segmento que ja existia), e o numero e o produto
# por doze entregaveis. O conjunto EXAMINADO crescer e bom: a varredura passa a procurar tambem o
# portugues do pacote do Power BI dentro dos entregaveis ingleses.
SEGMENTOS_EXAMINADOS_NO_INGLES = 8820

# O CONTROLE POSITIVO DA MESMA VARREDURA, do outro lado: quantos segmentos ela acha nos doze resumos
# PORTUGUESES. Sem ele, "zero no ingles" nao distinguiria "o ingles esta limpo" de "a busca parou de
# achar qualquer coisa". Medido nesta arvore, pinado por igualdade.
# 808 -> 834 na E3a, pelo mesmo motivo: ha 26 ocorrencias a mais porque ha segmento novo a procurar.
# O numero sobe junto com o universo, e e por isso que os dois sao pinados lado a lado.
# 834 -> 864 na E2a, pelo mesmo motivo do numero de cima: ha trinta ocorrencias a mais porque ha
# segmento novo a procurar, e os que casam sao os do cromo que o resumo portugues TAMBEM imprime
# (`Analista:`, ` registros`, ` meses`). O controle positivo ficou mais forte, nao mais fraco.
SEGMENTOS_ACHADOS_NO_PORTUGUES = 864


def test_a_varredura_do_ingles_alcanca_os_entregaveis_e_a_conta_e_pinada():
    """EIXO 2 -- NAO-VACUIDADE: quantos segmentos a varredura examina, por IGUALDADE.

    Motivo esperado, se falhar: o catalogo portugues ganhou ou perdeu frase (muda `SEGMENTOS_PT`), ou
    a enumeracao dos entregaveis ingleses encolheu. O segundo e o perigoso: com ela vazia, o caso
    abaixo passaria sem abrir um arquivo.
    """
    arquivos = entregaveis_em_ingles()
    assert len(arquivos) == RESUMOS_NO_GOLDEN_EM_INGLES, (
        f"a varredura alcanca {len(arquivos)} entregavel(is) em ingles e o declarado e "
        f"{RESUMOS_NO_GOLDEN_EM_INGLES}: {sorted(arquivos)}"
    )
    examinados = len(SEGMENTOS_PT) * len(arquivos)
    assert examinados == SEGMENTOS_EXAMINADOS_NO_INGLES, (
        f"a varredura examina {len(SEGMENTOS_PT)} segmento(s) em {len(arquivos)} entregavel(is) = "
        f"{examinados}, e o declarado e {SEGMENTOS_EXAMINADOS_NO_INGLES}"
    )
    # E OS ARQUIVOS EXISTEM E TEM TEXTO: enumeracao que aponta para arquivo vazio nao varre nada.
    for nome in arquivos:
        texto = texto_do_golden(nome)
        assert len(texto) > 500, f"{nome}: o golden tem {len(texto)} caracteres"


def test_nenhum_segmento_portugues_nos_entregaveis_em_ingles():
    """(f-EN) A AFIRMACAO CENTRAL: zero segmento portugues nos doze entregaveis ingleses.

    As duas exclusoes sao DERIVADAS e nao listas -- `homografos_do_ingles` pergunta ao catalogo que o
    dono aprovou, `rotulos_humanizados` pergunta ao produto. Cada achado que sobrar depois delas e
    portugues que vazou, e o vermelho nomeia o entregavel e o segmento.

    Motivo esperado, se falhar: uma chave do `en-US.json` caiu para o portugues (ausente, e `t()` cai
    no padrao por desenho), um sitio do produto imprimiu literal portugues, ou um texto GRAVADO no
    cofre chegou ao documento sem passar pelo catalogo.
    """
    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo

    import tempfile

    patch = MonkeyPatch()
    try:
        geracoes = pseudo._gerar(patch, Path(tempfile.mkdtemp(prefix="av-en-")), INGLES)
    finally:
        patch.undo()

    permitidos = homografos_do_ingles() | rotulos_humanizados(geracoes) | nomes_de_analise(geracoes)
    vazamentos: dict[str, list[str]] = {}
    for nome in entregaveis_em_ingles():
        achados = segmentos_pt_achados(texto_do_golden(nome)) - permitidos
        if achados:
            vazamentos[nome] = sorted(achados)
    assert not vazamentos, (
        "segmento(s) PORTUGUES dentro de entregavel em ingles: "
        + "; ".join(f"{nome}: {itens}" for nome, itens in sorted(vazamentos.items()))
        + ". Cada um e texto que o cliente leria em portugues num documento que ele pediu em ingles."
    )
    # E AS EXCLUSOES NAO SAO CARTA BRANCA: elas sao pequenas, derivadas e nao-vazias. Conjunto vazio
    # faria a subtracao acima nao tirar nada (bom), mas conjunto GRANDE esconderia vazamento de
    # verdade -- entao o tamanho dos dois e pinado.
    assert len(homografos_do_ingles()) == HOMOGRAFOS_DO_INGLES, (
        f"os homografos derivados do ingles aprovado sao {sorted(homografos_do_ingles())}, "
        f"{len(homografos_do_ingles())} e nao {HOMOGRAFOS_DO_INGLES}"
    )
    assert len(rotulos_humanizados(geracoes)) == ROTULOS_HUMANIZADOS, (
        f"os segmentos vindos de rotulo humanizado sao {sorted(rotulos_humanizados(geracoes))}, "
        f"{len(rotulos_humanizados(geracoes))} e nao {ROTULOS_HUMANIZADOS}"
    )
    assert len(nomes_de_analise(geracoes)) == NOMES_DE_ANALISE, (
        f"os segmentos vindos do nome da analise sao {sorted(nomes_de_analise(geracoes))}, "
        f"{len(nomes_de_analise(geracoes))} e nao {NOMES_DE_ANALISE}"
    )


def test_a_mesma_varredura_acha_portugues_nos_resumos_em_portugues():
    """CONTROLE POSITIVO da varredura do ingles: ela nao e uma busca que nao acha nada.

    O caso acima diz "zero no ingles". Sozinho, ele nao distingue "o ingles esta limpo" de "a busca
    parou de funcionar" -- e os dois dao zero. Este roda A MESMA FUNCAO nos doze resumos PORTUGUESES
    e exige a contagem medida.

    Motivo esperado, se falhar: a expressao do segmento parou de casar (e ai o caso de cima ficou
    verde a vazio), ou o portugues entregue mudou de vocabulario.
    """
    import golden_documentos as golden

    em_portugues = [nome for nome in golden.entregaveis_do_golden()
                    if partes_do_nome_do_golden(nome) == ("resumo", mensagens.IDIOMA_PADRAO)]
    assert len(em_portugues) == RESUMOS_NO_GOLDEN_EM_INGLES, (
        f"{len(em_portugues)} resumo(s) em portugues; o controle compara um por entregavel ingles"
    )
    achados = sum(len(segmentos_pt_achados(texto_do_golden(nome))) for nome in em_portugues)
    assert achados == SEGMENTOS_ACHADOS_NO_PORTUGUES, (
        f"a varredura achou {achados} segmento(s) nos resumos portugueses e o declarado e "
        f"{SEGMENTOS_ACHADOS_NO_PORTUGUES}. Com zero, o caso do ingles seria verde a vazio."
    )


def test_segmento_portugues_plantado_no_catalogo_ingles_deixa_a_varredura_vermelha():
    """EIXO 1 -- FALSIFICACAO: a varredura PRECISA reprovar quando o portugues esta la.

    A cena planta o texto PORTUGUES numa chave do `en-US` EM MEMORIA, REGERA os seis resumos ingleses
    pelo caminho do produto, e exige que a varredura fique vermelha NOMEANDO a chave e o entregavel.
    Sem esta metade, "zero segmento achado" nao distingue "o ingles esta limpo" de "a varredura nao
    roda" -- e este arquivo ja viu um canario parar de medir por caminho parecido.

    A CHAVE ESCOLHIDA E A DO AVISO DE TAMANHO DO NIVEL, por uma razao medida: o portugues dela tem
    frase longa e marcadores de sobra, entao a cena nao depende de nenhuma sutileza da expressao -- se
    a varredura nao pegar ISTO, ela nao pega nada.

    Motivo esperado, se falhar: a varredura parou de ler os entregaveis, ou a regeneracao parou de
    usar o catalogo que a cena corrompeu.
    """
    from _pytest.monkeypatch import MonkeyPatch

    import test_resumo_em_pseudo_idioma as pseudo

    import tempfile

    chave = "nivel.aviso_tamanho"
    em_portugues = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens[chave]
    catalogo = mensagens.CATALOGOS[INGLES]
    plantado = catalogo._replace(mensagens={**catalogo.mensagens, chave: em_portugues})

    patch = MonkeyPatch()
    patch.setitem(mensagens.CATALOGOS, INGLES, plantado)
    try:
        geracoes = pseudo._gerar(patch, Path(tempfile.mkdtemp(prefix="av-planta-")), INGLES)
        # O TEXTO E COLHIDO DENTRO DA CENA; as EXCLUSOES sao calculadas FORA dela, logo abaixo. Com as
        # exclusoes calculadas aqui dentro, elas falariam do catalogo corrompido e absolveriam
        # justamente o portugues que a cena plantou -- medido, e foi assim na primeira versao deste
        # caso: os quatro segmentos plantados eram achados e os quatro eram excluidos.
        textos = {nome: texto_do_entregavel(geracao, "docx")
                  for nome, geracao in geracoes.items()}
    finally:
        patch.undo()

    permitidos = homografos_do_ingles() | rotulos_humanizados(geracoes) | nomes_de_analise(geracoes)
    acusados: dict[str, list[str]] = {}
    for nome, texto in textos.items():
        achados = segmentos_pt_achados(texto) - permitidos
        if achados:
            acusados[nome] = sorted(achados)

    # A CENA SO VALE SE A BASE QUE IMPRIME A CHAVE FOR ACUSADA: `nivel.aviso_tamanho` so sai na base
    # de cruzamento, e exigir acusacao nas seis seria exigir o que o produto nao faz.
    assert "nivel" in acusados, (
        f"a varredura NAO acusou o portugues plantado em {chave!r}. Entregaveis acusados: "
        f"{sorted(acusados)}. Com ela cega, 'zero segmento no ingles' nao significa nada."
    )
    # E O VERMELHO NOMEIA O SEGMENTO, nao so o arquivo: sem o segmento, quem le o vermelho nao sabe
    # por onde comecar.
    do_portugues = segmentos_pt_achados(em_portugues)
    assert set(acusados["nivel"]) & do_portugues, (
        f"a varredura acusou a base `nivel` mas nenhum segmento de {chave!r}: {acusados['nivel']}"
    )
    # E AS OUTRAS CINCO BASES CONTINUAM LIMPAS: a cena planta UMA chave, e acusacao em base que nao a
    # imprime seria a varredura reagindo a outra coisa.
    assert set(acusados) == {"nivel"}, (
        f"a cena plantou uma chave que so a base de cruzamento imprime, e foram acusadas {sorted(acusados)}"
    )


# ================================================================================================
# O QUE ESTA VARREDURA NAO PEGA, COM CONTAGEM
#
# Instrumento que nao diz o proprio ponto cego afirma mais do que mede. Os numeros abaixo sao medidos
# sobre esta arvore e re-medidos pelo caso: eles dizem de QUANTAS chaves a varredura por identidade de
# segmento nao tem como falar, e por que.
#
# A PARTICAO, sobre as 397 chaves do catalogo:
#
#   365  DISTINGUIVEIS -- tem ao menos um segmento literal de 3+ letras QUE O INGLES NAO CONTEM.
#    32  CEGAS PARA (AV1) -- a varredura por segmento nao tem o que comparar nelas.
#     1  dessas 32 ainda e alcancada por (AV2), o instrumento de marcador: `nivel.rotulo.percentual_de`
#        tem ` de ` no portugues e ` of ` no ingles.
#    31  RESIDUO -- nem (AV1) nem (AV2) alcancam. E este o ponto cego, e ele se parte em TRES:
#          20  sao IDENTICAS nos dois idiomas, e por isso NAO HA O QUE DETECTAR: o valor delas e
#              argumento e pontuacao (`{dado_categoria}`, `, `, `{num_valor} {msg_unidade}`). Chave
#              identica nos dois catalogos nao pode vazar portugues -- ela nao tem portugues.
#           8  DIFEREM e sao CURTAS DEMAIS para a regra das tres letras (`CEGAS_POR_SEREM_CURTAS`).
#           3  DIFEREM e sao ABSOLVIDAS PELO HOMOGRAFO: tem segmento de 3+ letras, mas o unico
#              segmento delas e palavra que o ingles aprovado tambem escreve (`CEGAS_POR_HOMOGRAFO`).
#
#        AS ONZE -- 8 + 3 -- SAO O PONTO CEGO DE VERDADE.
#
# O CRITERIO DOS DISTINGUIVEIS MUDOU NA RODADA 1 DA AUDITORIA, e a mudanca e o item que mais importa
# dela. Ele media "tem segmento de 3+ letras" e o nome dele prometia "tem segmento que o ingles nao
# contem" -- as duas coisas diferem em TRES chaves, cujo unico segmento a exclusao de homografo
# absolve. O numero dizia 368 distinguiveis e 8 de ponto cego; medido pelo que o nome promete, sao
# 365 e 11. PONTO CEGO SUBDECLARADO E PIOR QUE PONTO CEGO NENHUM, porque convida a confiar na
# diferenca -- e o ponto cego foi justamente a parte desta PR que se elogiou.
#
# CONDICAO DE SAIDA, para as oito: elas sairiam do ponto cego se a regra das tres letras caisse -- e
# ela nao cai, porque segmento de uma ou duas letras casa dentro de palavra inglesa legitima e a
# guarda passaria a reprovar o certo (medido: `mar`, `out`, `set`). O caminho que as alcanca e outro
# instrumento, por CHAVE e nao por segmento: comparar, chave a chave, o texto renderizado nos dois
# idiomas e exigir que difira onde o catalogo difere. Isso e trabalho proprio e nao entra nesta PR.
# ================================================================================================

# AS CHAVES QUE A VARREDURA NAO ENXERGA, por DOIS motivos diferentes. Antes havia um so, e por isso o
# ponto cego estava SUBDECLARADO -- veja o bloco acima.

# (i) CURTAS DEMAIS: nao produzem segmento de 3+ letras nenhum.
CEGAS_POR_SEREM_CURTAS = {
    "lista.e": "` e ` contra ` and `: uma letra",
    "nivel.rotulo.uf": "`UF` contra `State (UF)`: duas letras, e o ingles contem a sigla",
    "painel.unidade.escala": "`de ` contra `of `: duas letras",
    "periodo.janela": "` a ` contra ` to `: uma letra",
    "resumo.variacao.pontos_percentuais": "`p.p.` contra `pp`: duas letras",
    "rotulos.preposicao.da": "`da` contra `of`: duas letras",
    "rotulos.preposicao.de": "`de` contra `of`: duas letras",
    "rotulos.preposicao.do": "`do` contra `of`: duas letras",
}

# (ii) ABSOLVIDAS PELO HOMOGRAFO: produzem segmento de 3+ letras, e o UNICO segmento delas e palavra
# que o ingles aprovado tambem escreve -- entao a exclusao de homografo o perdoa e a chave fica
# invisivel. Estas TRES eram contadas como distinguiveis ate a auditoria: o numero media "tem
# segmento", e o nome dele prometia "tem segmento que o ingles nao contem".
#
# E O PRECO DA EXCLUSAO DE HOMOGRAFO, dito onde ele aparece: ela existe para a varredura nao reprovar
# o ingles correto (`data` e palavra nos dois idiomas), e o troco e nao conseguir falar destas tres.
# O troco e menor que o custo de nao ter a exclusao -- guarda que reprova o certo acaba desligada --,
# mas ele e um troco e nao um zero.
CEGAS_POR_HOMOGRAFO = {
    "periodo.mes.10": "`out` contra `Oct`: `out` e palavra inglesa (a preposicao), e o ingles "
                      "aprovado a escreve -- entao a exclusao de homografo absolve o unico segmento "
                      "desta chave",
    "rotulos.palavra.dt": "`data` contra `date`: `data` e palavra portuguesa (dia) E inglesa (dado), "
                          "e o ingles aprovado escreve `data version` -- mesma absolvicao",
    "painel.unidade.pedidos": "`pedidos` contra `orders`: `pedidos` e NOME DE RAMO de `select` dentro "
                              "do texto ingles (`cod_unidade, select, pedidos{...}`), entao ele "
                              "aparece no catalogo ingles e a exclusao o absolve",
}

PARTICAO_DA_CEGUEIRA = {
    "distinguiveis": 365,
    "cegas_para_av1": 32,
    "alcancadas_por_av2": 1,
    "residuo": 31,
    "residuo_identico_nos_dois_idiomas": 20,
    "residuo_curto_demais": 8,
    "residuo_absolvido_por_homografo": 3,
    # A COLUNA DA E3a: as 223 chaves de `dossie.*` que so o portugues tem. A varredura do ingles nao
    # fala delas porque nao ha ingles para comparar -- elas estao em `pendentes.dossie`, e quem as
    # cobre e `tests/test_portao_de_idioma.py`. Ela cai a zero quando a E3b entrar, e e assim que se
    # saberá que entrou.
    #
    # 223 -> 254 na E2a: mais as 31 chaves de `painel_html.*`, que so existem em portugues pelo mesmo
    # motivo -- o dono revisa o ingles antes de ele entrar. A coluna e UMA e serve as duas superficies;
    # ela so volta a zero quando as duas traducoes estiverem dentro.
    #
    # 254 -> 276 na E2b: mais as 22 de `exportacao.*` (o LEIA-ME e o comentario do Power Query do
    # pacote), pelo mesmo motivo das outras duas superficies. A coluna continua sendo UMA e agora
    # serve a TRES, e ela so volta a zero quando as tres traducoes estiverem dentro -- cada uma pela
    # pagina de revisao do dono.
    "pendente_no_traduzido": 276,
}


# O QUE A FRONTEIRA DE PALAVRA TIRA, por segmento distinto na uniao dos doze entregaveis ingleses.
#
# O NUMERO DIZ QUANTO A FRONTEIRA TRABALHA. Se ele cair a zero, a fronteira deixou de servir para
# alguma coisa e vale perguntar por que ela continua la; se ele crescer, o ingles ganhou palavra nova
# que contem segmento portugues dentro. Nos dois casos e noticia, e por isso ele e pinado.
#
# A UNIDADE E "SEGMENTO DISTINTO NA UNIAO DOS DOZE", e ela esta escrita porque o numero MUDA COM A
# UNIDADE -- medido: por soma por arquivo da 64 contra 28 (tira 36), e com a regra das tres letras
# afrouxada para uma ou duas letras a fronteira tira SEIS em vez de quatro. O numero abaixo e o da
# unidade que a varredura de fato usa.
# 7 -> 8 na E3a: `Qualidade` entrou em `SEGMENTOS_PT` (valor de `dossie.checklist.area.qualidade`) e,
# sem a fronteira, ele casa dentro de `Qualidade` do nome da analise. Com a fronteira ele CONTINUA
# casando (e nome exato), e por isso ele nao entra em `TIRADOS_PELA_FRONTEIRA` -- quem o tira e a
# exclusao do nome da analise, que e outra coisa e tem pino proprio.
FRONTEIRA_SEM = 8
FRONTEIRA_COM = 4

# Os quatro que a fronteira tira, com a palavra inglesa DENTRO DA QUAL cada um casava. O caso exerce
# cada par: o segmento tem de casar sem fronteira e NAO casar com ela, dentro daquela palavra.
TIRADOS_PELA_FRONTEIRA = {
    "mar": "summary",
    "out": "without",
    "set": "Dataset",
    "Categoria": "Categorias",
}


def _expressao_sem_fronteira(segmento: str) -> re.Pattern:
    """A expressao do segmento SEM a fronteira de palavra. So o caso abaixo a usa."""
    corpo = r"\s+".join(re.escape(parte) for parte in segmento.split())
    if segmento[:1].isspace():
        corpo = r"\s" + corpo
    if segmento[-1:].isspace():
        corpo = corpo + r"\s"
    return re.compile(corpo)


def test_a_fronteira_de_palavra_tira_o_que_esta_declarado():
    """O numero da fronteira REMEDIDO, e cada exemplo EXERCIDO -- nao lembrado.

    O docstring de `expressao_do_segmento` cita quatro exemplos. Ate a rodada 1 da auditoria eles
    eram so prosa, e DOIS ESTAVAM ERRADOS: diziam `mar` em "margin" e `out` em "about", e o segmento
    casa em "summary" e em "without". Exemplo em docstring nao tem quem o remeca; este caso tem.

    Motivo esperado, se falhar: o texto ingles mudou e um dos quatro deixou de casar (o numero cai),
    ou ganhou palavra nova que contem segmento portugues dentro (o numero sobe). Os dois sao noticia.
    """
    sem_fronteira: set[str] = set()
    com_fronteira: set[str] = set()
    for nome in entregaveis_em_ingles():
        texto = texto_do_golden(nome)
        sem_fronteira |= {normalizar(segmento) for segmento in SEGMENTOS_PT
                          if _expressao_sem_fronteira(segmento).search(texto)}
        com_fronteira |= {normalizar(segmento) for segmento in SEGMENTOS_PT
                          if expressao_do_segmento(segmento).search(texto)}
    assert len(sem_fronteira) == FRONTEIRA_SEM, (
        f"sem a fronteira a varredura acusa {len(sem_fronteira)} segmento(s) distinto(s) "
        f"({sorted(sem_fronteira)}) e o declarado e {FRONTEIRA_SEM}"
    )
    assert len(com_fronteira) == FRONTEIRA_COM, (
        f"com a fronteira a varredura acusa {len(com_fronteira)} segmento(s) distinto(s) "
        f"({sorted(com_fronteira)}) e o declarado e {FRONTEIRA_COM}"
    )
    # E O CONJUNTO TIRADO E O DECLARADO, por CONTEUDO e nao so por tamanho.
    assert sorted(sem_fronteira - com_fronteira) == sorted(TIRADOS_PELA_FRONTEIRA), (
        f"a fronteira tira {sorted(sem_fronteira - com_fronteira)} e o declarado e "
        f"{sorted(TIRADOS_PELA_FRONTEIRA)}"
    )
    # E CADA EXEMPLO E EXERCIDO: o segmento casa dentro daquela palavra SEM a fronteira, e nao casa
    # COM ela. E isto que impede o exemplo de envelhecer errado dentro do docstring.
    for segmento, palavra in TIRADOS_PELA_FRONTEIRA.items():
        assert _expressao_sem_fronteira(segmento).search(palavra), (
            f"o exemplo diz que {segmento!r} casa dentro de {palavra!r} e ele NAO casa"
        )
        assert not expressao_do_segmento(segmento).search(palavra), (
            f"o exemplo diz que a fronteira impede {segmento!r} dentro de {palavra!r}, e ela nao impede"
        )
        # E a palavra do exemplo esta MESMO no texto ingles entregue, em algum dos doze.
        assert any(palavra in texto_do_golden(nome) for nome in entregaveis_em_ingles()), (
            f"a palavra {palavra!r} do exemplo nao aparece em entregavel ingles nenhum"
        )


def test_o_ponto_cego_da_varredura_e_medido_e_declarado():
    """O instrumento DIZ do que ele nao fala, com contagem -- e a particao fecha por aritmetica.

    Sem isto, "zero segmento portugues no ingles" seria lido como "nada em portugues no ingles", que e
    mais do que a medida sustenta: 29 das 397 chaves nao produzem segmento nenhum para comparar.

    Motivo esperado, se falhar: o catalogo mudou de forma -- chave nova so com argumento entra nas
    cegas, frase que encurtou entra no residuo. Os numeros se remedem aqui, no mesmo commit.
    """
    portugues = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
    ingles = mensagens.CATALOGOS[INGLES].mensagens
    homografos = homografos_do_ingles()
    medido = {"distinguiveis": 0, "cegas_para_av1": 0, "alcancadas_por_av2": 0, "residuo": 0,
              "residuo_identico_nos_dois_idiomas": 0, "residuo_curto_demais": 0,
              "residuo_absolvido_por_homografo": 0, "pendente_no_traduzido": 0}
    curtas, absolvidas = [], []
    for chave, texto in portugues.items():
        # A COLUNA QUE A E3a ACRESCENTOU, e ela vem PRIMEIRO porque e a unica que nao depende do
        # texto: chave que o catalogo traduzido ainda NAO TEM nao pode ser comparada com ele. Ate
        # `84b2dd1` os dois catalogos tinham o mesmo conjunto de chaves e `ingles[chave]` nunca
        # faltava; a primeira PR de mecanismo de outra superficie (223 chaves de `dossie.*` so no
        # portugues) fazia este laco estourar `KeyError` -- o instrumento parava de medir em vez de
        # dizer que nao media aquela chave. Pendencia e UMA COLUNA da particao, e nao um `.get()`.
        if chave not in ingles:
            medido["pendente_no_traduzido"] += 1
            continue
        segmentos = segmentos_do_texto(texto)
        # O CRITERIO E "TEM SEGMENTO QUE O INGLES NAO CONTEM", e nao "tem segmento". A diferenca e o
        # achado A2 da auditoria: contar so a existencia do segmento punha TRES chaves na coluna de
        # distinguiveis cujo unico segmento a exclusao de homografo absolve -- a varredura nao fala
        # delas, e o numero dizia que falava.
        distinguiveis = {normalizar(segmento) for segmento in segmentos} - homografos
        if distinguiveis:
            medido["distinguiveis"] += 1
            continue
        medido["cegas_para_av1"] += 1
        if any(marcador in texto and marcador not in ingles[chave]
               for marcador in MARCADORES_PT):
            medido["alcancadas_por_av2"] += 1
            continue
        medido["residuo"] += 1
        if texto == ingles[chave]:
            medido["residuo_identico_nos_dois_idiomas"] += 1
        elif segmentos:
            medido["residuo_absolvido_por_homografo"] += 1
            absolvidas.append(chave)
        else:
            medido["residuo_curto_demais"] += 1
            curtas.append(chave)
    assert medido == PARTICAO_DA_CEGUEIRA, (
        "a particao da cegueira mudou (medido x declarado): "
        + ", ".join(f"{chave}: medido {medido[chave]}, declarado {PARTICAO_DA_CEGUEIRA[chave]}"
                    for chave in sorted(medido) if medido[chave] != PARTICAO_DA_CEGUEIRA[chave])
    )
    # A PARTICAO FECHA POR ARITMETICA, e nao por promessa.
    assert (medido["distinguiveis"] + medido["cegas_para_av1"]
            + medido["pendente_no_traduzido"] == len(portugues))
    # E A COLUNA DAS PENDENTES E EXATAMENTE A PENDENCIA DECLARADA, por igualdade de conjunto. E
    # acrescimo da E2a sobre a coluna que a E3a criou, e ele fecha o unico caminho que a coluna abria:
    # sem isto, uma chave sem ingles poderia ficar nela sem NINGUEM ter declarado a divida, e a
    # particao continuaria fechando por aritmetica.
    declaradas = {chave for lista in mensagens.CATALOGOS[INGLES].pendentes.values()
                  for chave in lista}
    assert sorted(set(portugues) - set(ingles)) == sorted(declaradas), (
        "as chaves sem ingles nao sao as declaradas em `pendentes`: medido "
        f"{sorted(set(portugues) - set(ingles))}, declarado {sorted(declaradas)}")
    assert medido["pendente_no_traduzido"] == len(declaradas)
    assert medido["alcancadas_por_av2"] + medido["residuo"] == medido["cegas_para_av1"]
    assert (medido["residuo_identico_nos_dois_idiomas"] + medido["residuo_curto_demais"]
            + medido["residuo_absolvido_por_homografo"] == medido["residuo"])
    # E AS ONZE SAO NOMEADAS, nao so contadas, cada uma na gaveta do SEU motivo: numero sem nome nao
    # diz de que ele e feito, e gaveta sem motivo nao diz por que a varredura nao fala daquela chave.
    assert sorted(curtas) == sorted(CEGAS_POR_SEREM_CURTAS), (
        f"as chaves curtas medidas sao {sorted(curtas)} e as declaradas sao "
        f"{sorted(CEGAS_POR_SEREM_CURTAS)}"
    )
    assert sorted(absolvidas) == sorted(CEGAS_POR_HOMOGRAFO), (
        f"as chaves absolvidas pelo homografo medidas sao {sorted(absolvidas)} e as declaradas sao "
        f"{sorted(CEGAS_POR_HOMOGRAFO)}"
    )
    for gaveta in (CEGAS_POR_SEREM_CURTAS, CEGAS_POR_HOMOGRAFO):
        for chave, motivo in gaveta.items():
            assert chave in portugues, f"{chave} declarada e fora do catalogo"
            assert len(motivo) > 20, f"{chave}: motivo curto demais"
    # E AS DUAS GAVETAS NAO SE CRUZAM: chave em ambas seria contada duas vezes e a soma fecharia
    # errado sem ninguem ver.
    assert not set(CEGAS_POR_SEREM_CURTAS) & set(CEGAS_POR_HOMOGRAFO)
    # O PONTO CEGO INTEIRO, numa conta so: as chaves de que a varredura nao fala E que DIFEREM entre
    # os idiomas. E este o numero que o relatorio cita, e ele e a soma das duas gavetas.
    assert (len(CEGAS_POR_SEREM_CURTAS) + len(CEGAS_POR_HOMOGRAFO)
            == medido["residuo_curto_demais"] + medido["residuo_absolvido_por_homografo"])
