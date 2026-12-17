"""(AV1) e (AV2): o resumo em ingles sem portugues dentro, com CONTROLE POSITIVO.

ESTE COMMIT SO TRAZ O INSTRUMENTO E OS CONTROLES. O lado ingles -- a varredura dos resumos
`en-US` -- entra junto com `catalogo/en-US.json`, e nao aqui: um teste que varresse o ingles antes
de o ingles existir ou ficaria pulado (e `scripts/trava_ci.py` reprova pulado) ou passaria sobre
conjunto vazio, que e a vacuidade que esta serie ja pagou caro. O que da para provar HOJE, e o que
este arquivo prova, e que o instrumento ENXERGA PORTUGUES ONDE ELE ESTA. Prova de deteccao vem
antes de prova de ausencia; sem ela, "zero segmentos em ingles" e indistinguivel de "o instrumento
nao le nada".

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
    """O segmento como expressao TOLERANTE A QUEBRA DE LINHA, e por que ela precisa existir.

    `report.build_pdf` quebra a linha no meio da frase: uma frase do catalogo vira tres ou quatro
    itens na sequencia extraida, e procurar a string literal nao acharia nenhuma delas. Entao cada
    corrida de espaco do segmento vira `\\s+`, e espaco na borda vira `\\s`. Sem isto, AV1 ficaria
    verde sobre um PDF inteiro em portugues -- a forma mais cara de cegueira, porque o PDF e o que o
    cliente mais abre.
    """
    corpo = r"\s+".join(re.escape(parte) for parte in segmento.split())
    if segmento[:1].isspace():
        corpo = r"\s" + corpo
    if segmento[-1:].isspace():
        corpo = corpo + r"\s"
    return re.compile(corpo)


SEGMENTOS_PT = segmentos_do_catalogo()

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

def _chaves_faltando(idioma: str) -> list[str]:
    """As chaves do portugues que este catalogo NAO tem. A derivacao, por idioma."""
    referencia = set(mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens)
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
