"""(P1) POR SUPERFICIE: o PINO DE PARTIDA de cada artefato gerado em pseudo-idioma.

O QUE ESTE ARQUIVO ACRESCENTA AO INVENTARIO, e por que os dois sao necessarios.
`tests/test_inventario_de_texto.py` le o FONTE e diz quanto texto cada superficie ainda deve. Isso nao
basta: um literal que ESTEJA no catalogo e mesmo assim nao chegue ao artefato -- porque o sitio imprime
outra coisa, ou porque o texto vem de um campo gravado que ninguem migrou -- passa pelo inventario
inteiro. Esta serie ja pagou essa conta: prova que nao toca o artefato passa verde com o artefato
errado. Entao aqui o instrumento e O PRODUTO: gera-se o artefato em `xx` e conta-se quanto dele veio
do catalogo.

O QUE ELE *NAO* AFIRMA, e a fronteira esta escrita porque e maior do que o plano supunha: ele nao
classifica no a no. Para o resumo isso ja existe, com particao total e cinco classes, em
`tests/test_resumo_em_pseudo_idioma.py`. Para as superficies novas o estado de hoje e "quase tudo
fora do catalogo" -- e, como o plano do pos-passo 7 escreve, ESSE NUMERO E O PINO DE PARTIDA, e a E1 o
grava. Cada PR de superficie derruba o numero dela e, quando ele chegar perto de zero, e ai que vale a
pena pagar a particao no a no daquela superficie.

O CANARIO VEM ANTES DE QUALQUER NUMERO, e ele mora no motor: gerador que nao acha folha de texto
nenhuma ABORTA (`pseudo_idioma.ArtefatoSemTexto`) em vez de devolver vazio. Sem ele, um gerador
quebrado -- caminho errado, artefato nao escrito, extrator mudo -- faria todo numero daqui ser zero de
zero, e zero de zero passa em qualquer comparacao que nao seja por igualdade. `test_o_canario_aborta_
em_zero_folhas` exercita a cena.
"""

from __future__ import annotations

import pytest

import inventario_de_texto as inv
import pseudo_idioma as pseudo
from safe_analytics import mensagens

# As superficies que ESTE arquivo gera. O resumo fica de fora de proposito: ele ja tem (P1) proprio,
# com particao total no a no, e gera-lo de novo aqui custaria vinte segundos para medir o que ja esta
# medido melhor em outro lugar. A continuidade entre os dois e afirmada em
# `test_a_particao_das_superficies_entre_gerador_e_ausencia_declarada_e_total`.
GERADAS_AQUI = ("relatorio", "dossie", "painel")


@pytest.fixture(scope="module")
def em_pseudo(tmp_path_factory):
    """Os artefatos das superficies novas em `xx`. Caro: uma vez por modulo, uma analise por base."""
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    pseudo.registrar(patch)
    try:
        yield pseudo.gerar(patch, tmp_path_factory.mktemp("superficies"), pseudo.PSEUDO, GERADAS_AQUI)
    finally:
        patch.undo()


# ================================================================================================
# A PARTICAO DAS SUPERFICIES
# ================================================================================================

def test_a_particao_das_superficies_entre_gerador_e_ausencia_declarada_e_total():
    """Toda superficie do inventario tem gerador, ou diz POR QUE nao tem e QUEM a segura no lugar.

    O CONJUNTO DE SUPERFICIES E DERIVADO dos arquivos de pinos, e nao escrito aqui: uma lista escrita
    continuaria ignorando a superficie que alguem acrescentasse. Superficie nova entra sozinha nesta
    conta e reprova ate alguem dizer em qual das duas metades ela cai.

    Motivo esperado, se falhar: nasceu um arquivo de pinos e ninguem disse se aquela superficie tem
    como ser gerada em pseudo-idioma.
    """
    do_inventario = set(inv.pinos_por_superficie()) | {mensagens.SUPERFICIE_DO_RESUMO}
    # A gramatica de rotulo nao e superficie de ARTEFATO: ela e o vocabulario que todas as outras
    # imprimem, e o artefato dela e o artefato delas. Ela esta declarada na ausencia, com esse motivo.
    com_gerador = set(pseudo.GERADORES)
    sem_gerador = set(pseudo.SEM_GERADOR)
    sobrando = sorted((com_gerador | sem_gerador) - do_inventario)
    assert not sobrando, f"superficie declarada aqui e sem pino nenhum: {sobrando}"
    faltando = sorted(do_inventario - com_gerador - sem_gerador)
    assert not faltando, (
        f"superficie(s) sem gerador e sem ausencia declarada: {faltando}. Diga como gerar o artefato "
        f"dela em `pseudo_idioma.GERADORES`, ou declare a ausencia em `pseudo_idioma.SEM_GERADOR` "
        f"com o impedimento MEDIDO e com quem a segura no lugar.")
    nos_dois = sorted(com_gerador & sem_gerador)
    assert not nos_dois, f"superficie com gerador E ausencia declarada: {nos_dois}"
    for nome, (impedimento, rede) in sorted(pseudo.SEM_GERADOR.items()):
        assert len(impedimento) > 200, f"{nome}: impedimento curto demais -- diga a MEDIDA"
        assert len(rede) > 60, f"{nome}: sem dizer quem segura a superficie no lugar"


def test_cada_gerador_declara_o_artefato_que_produz():
    """O gerador diz o que ele produz, e e essa frase que o canario imprime quando ele nao produz.

    Motivo esperado, se falhar: entrou gerador sem dizer qual artefato ele le. Sem a frase, o canario
    reprovaria com "nao achou texto" e ninguem saberia onde procurar.
    """
    for nome, gerador in sorted(pseudo.GERADORES.items()):
        assert gerador.superficie == nome
        assert len(gerador.artefato) > 20, f"{nome}: artefato nao descrito"
        assert callable(gerador.produzir)


# ================================================================================================
# O CANARIO
# ================================================================================================

def test_o_canario_aborta_em_zero_folhas(tmp_path, monkeypatch):
    """CENA QUE TEM DE REPROVAR: gerador mudo aborta, e nao devolve vazio.

    A CENA E SINTETICA E DIRETA: um gerador que devolve zero no, posto no lugar de um de verdade. O
    motor tem de abortar com `ArtefatoSemTexto` NOMEANDO a superficie, antes de qualquer teste ver o
    resultado.

    POR QUE ISTO E CASO E NAO CONFIANCA NO CODIGO: "verde a vazio" e a forma de defeito que esta serie
    ja pagou mais de uma vez, e ela e silenciosa por natureza -- todo numero vira zero de zero, e zero
    de zero passa em qualquer comparacao que nao seja por igualdade. Guarda que nunca foi vista
    reprovando e promessa; esta foi.

    Motivo esperado, se falhar: alguem tirou a conferencia de folhas de dentro de `gerar`, ou a baixou
    para "avisa e segue".
    """
    mudo = pseudo.Gerador("relatorio", "um artefato que nao escreve nada",
                          lambda service, analise, destino: {"docx": [], "pdf": []})
    monkeypatch.setitem(pseudo.GERADORES, "relatorio", mudo)
    pseudo.registrar(monkeypatch)
    with pytest.raises(pseudo.ArtefatoSemTexto) as erro:
        pseudo.gerar(monkeypatch, tmp_path, pseudo.PSEUDO, ("relatorio",))
    assert "relatorio" in str(erro.value)
    assert mudo.artefato in str(erro.value), "o canario tem de dizer QUAL artefato ficou vazio"


def test_o_canario_nao_dispara_no_gerador_de_verdade(em_pseudo):
    """A outra ponta: com os geradores de verdade, o canario NAO dispara.

    Sem este par, o caso de cima mediria apenas que `ArtefatoSemTexto` existe -- um canario que
    dispara sempre tambem passaria la.
    """
    assert set(em_pseudo) == set(GERADAS_AQUI)
    for superficie, por_base in sorted(em_pseudo.items()):
        assert por_base, f"{superficie}: nenhuma base gerada"
        for base, geracao in sorted(por_base.items()):
            folhas = sum(len(sequencia) for sequencia in geracao.nos.values())
            assert folhas >= pseudo.PISO_DE_FOLHAS, f"{superficie}/{base}: {folhas} folha(s)"


# ================================================================================================
# O PINO DE PARTIDA DE CADA SUPERFICIE
# ================================================================================================

# Medido em `9f49bdc` com a arvore limpa, POR IGUALDADE. Para cada superficie: quantos NOS de texto o
# artefato tem em `xx`, e quantos PEDACOS sobram depois de tirar os envelopes `[xx: ... ]` -- isto e,
# quanto do artefato NAO veio do catalogo.
#
# COMO LER ESTE NUMERO, e e esta leitura que a E1 entrega as outras entregas: o segundo numero e a
# divida da superficie MEDIDA NO ARTEFATO, e nao no fonte. Ele e grande de proposito hoje -- o plano do
# pos-passo 7 ja previa que o relatorio completo e o dossie dariam "quase tudo fora do catalogo" --, e
# cada PR de superficie o derruba. Ele inclui numero, data e dado do cliente, que nunca vao ao
# catalogo: separar isso e trabalho da particao no a no, que cada superficie paga quando chegar a vez
# dela (o resumo ja pagou: veja `tests/test_resumo_em_pseudo_idioma.py`).
PARTIDA = {
    # 2.125 nos, 1.783 fora do catalogo (84%). O resumo ja migrado esta DENTRO deste relatorio -- e
    # por isso ele nao da 100%: os 342 nos com envelope sao a parte que o passo 6 e o 7 entregaram.
    "relatorio": {"nos": 2125, "fora_do_catalogo": 1783},
    # 3.839 nos, 3.071 fora (80%). ERA 3.765 e 3.503 (93%) ate `84b2dd1`, e esta linha e a ENTREGA da
    # E3a medida no ARTEFATO: 432 nos a menos fora do catalogo, que sao o texto que o dossie GRAVA
    # (criterios, checklist, achados, aptidao, parecer, divergencia, linhagem, conciliacao e trilha)
    # passando a sair por chave.
    #
    # O TOTAL DE NOS SOBE 74, e isso nao e prosa nova: no pseudo-idioma cada segmento que vem do
    # catalogo ganha o envelope `[xx: ... ]`, e uma frase que era UM no de texto corrido pode virar
    # varios quando partes dela passam a ser mensagens distintas juntadas por chave. O que mede
    # traducao e o SEGUNDO numero, e ele caiu.
    #
    # OS 3.071 QUE SOBRAM nao sao todos divida: o dossie imprime numero, data, hash, nome de coluna e
    # nome de painel -- dado que nunca vai ao catalogo em idioma nenhum -- alem do que `audit_report`
    # escreve na hora de imprimir (titulo de secao, cabecalho de tabela), que a E3b leva.
    "dossie": {"nos": 3839, "fora_do_catalogo": 3071},
    # 1.356 nos, 1.236 fora (91%). Aqui o numero alto nao mede so traducao: o payload do painel e
    # majoritariamente DADO do cliente (nome de categoria, de regiao, valor), que nunca vai ao
    # catalogo em idioma nenhum. Dito em voz alta porque e a leitura errada mais facil desta tabela.
    #
    # 1.170 -> 1.356 NA E2a, E O QUE CRESCEU FOI O INSTRUMENTO OLHANDO PARA SI MESMO. O painel passou
    # a embutir o RECORTE do catalogo dentro do payload (31 chaves x 6 bases = 186 nos), e este gerador
    # le o payload inteiro, folha por folha -- entao o texto do proprio catalogo entra na conta como se
    # fosse texto do artefato. Os 78 que entraram em `fora_do_catalogo` sao os GABARITOS de argumento
    # (`{dado_linhas}`, `{dado_rotulo}`) que sobram quando o envelope `[xx: ... ]` sai de cada mensagem
    # embutida: 13 por base.
    #
    # ENTAO ESTE NUMERO DEIXOU DE SER A DIVIDA DO PAINEL, e a divida mudou de instrumento: quem a mede
    # agora e `tests/test_painel_html_por_idioma.py::PARTIDA_DO_DOM`, que renderiza o `painel.jsx` e
    # conta o texto que ele IMPRIME. Este continua valendo pelo que ele sempre mediu -- que o payload
    # nao ganhou prosa nova em portugues --, e e por isso que ele nao sai.
    #
    # 1.356 -> 1.362 E 1.236 -> 1.151 NA E2b, e os dois numeros se movem por motivos DIFERENTES. Este
    # gerador le o payload MAIS o LEIA-ME do pacote (veja `pseudo_idioma._produzir_painel`), e e a
    # segunda metade que mudou:
    #   - `fora_do_catalogo` CAI 85, e essa e a ENTREGA desta PR medida no artefato: as 18 linhas do
    #     LEIA-ME passaram a sair do catalogo e por isso vem envelopadas em `[xx: ... ]` nas seis
    #     bases. Nao sao 18 x 6 = 108 porque quatro linhas INTERPOLAM valor (nome, instante, janela,
    #     contagem) e o pedaco interpolado continua nu -- ele e dado, nao texto.
    #   - `nos` SOBE 6, um por base, e nao e prosa nova: a linha sobre os nomes de medida entrou no
    #     LEIA-ME, e ela e uma linha a mais em cada um dos seis pacotes.
    "painel": {"nos": 1362, "fora_do_catalogo": 1151},
}

# Quais (base, superficie) foram gerados. DERIVADO de `golden_documentos.Base.documentos` -- a base
# declara quais entregaveis entram no golden dela, com motivo escrito, e o motor respeita isso. O
# conjunto e pinado aqui para a ausencia ficar MEDIDA e nao escondida.
BASES_POR_SUPERFICIE: dict[str, tuple[str, ...]] = {
    "relatorio": ("categorias", "negocio", "nivel", "pequena", "qualidade", "vendas"),
    # TRES BASES, e nao seis: `negocio`, `categorias` e `nivel` recortam o dossie no golden, cada uma
    # com motivo escrito la (empate de ordenacao que da diagnostico de reprodutibilidade diferente a
    # cada execucao, por motivo alheio a formatacao). O caso abaixo confere o motivo, base por base.
    "dossie": ("pequena", "qualidade", "vendas"),
    "painel": ("categorias", "negocio", "nivel", "pequena", "qualidade", "vendas"),
}


def test_o_pino_de_partida_de_cada_superficie_e_exato(em_pseudo):
    """Quantos nos cada artefato tem em `xx`, e quanto deles NAO veio do catalogo. Por igualdade.

    Motivo esperado, se falhar: o artefato mudou de tamanho, ou texto migrou para o catalogo (e ai o
    segundo numero CAI, que e o movimento que as entregas E2 a E4 fazem), ou prosa nova entrou (e ai
    ele SOBE, num produto que esta saindo do portugues).
    """
    medido = {}
    for superficie, por_base in sorted(em_pseudo.items()):
        nos = sum(len(sequencia) for geracao in por_base.values()
                  for sequencia in geracao.nos.values())
        fora = sum(len(pseudo.sobras(sequencia)) for geracao in por_base.values()
                   for sequencia in geracao.nos.values())
        medido[superficie] = {"nos": nos, "fora_do_catalogo": fora}
    assert medido == PARTIDA, f"pino de partida medido: {medido}"


def test_o_conjunto_de_bases_por_superficie_e_o_declarado_pelo_golden(em_pseudo):
    """Qual base rendeu qual superficie, por igualdade -- e a ausencia tem motivo no golden.

    POR QUE ISTO E CASO: o motor pula a superficie que a base declarou fora do golden dela
    (`Base.documentos`, com `motivo_do_recorte`). Sem este pino, bastaria um recorte novo no golden
    para uma superficie inteira deixar de ser gerada em alguma base e os numeros de cima cairem, com
    aparencia de progresso.
    """
    medido = {superficie: tuple(sorted(por_base)) for superficie, por_base in em_pseudo.items()}
    assert medido == BASES_POR_SUPERFICIE, f"bases por superficie: {medido}"
    import golden_documentos as golden

    todas = {base.nome for base in pseudo.bases_do_pseudo_idioma()}
    for superficie in GERADAS_AQUI:
        if superficie not in pseudo.DOCUMENTOS_GOVERNADOS_PELA_BASE:
            assert set(medido[superficie]) == todas, (
                f"{superficie} nao e governada por `Base.documentos` e por isso tem de ser gerada "
                f"para TODA base")
            continue
        for base in golden.BASES:
            if superficie in base.documentos:
                continue
            assert base.nome not in medido[superficie]
            assert len(base.motivo_do_recorte) > 60, (
                f"a base {base.nome} recorta {superficie} sem motivo escrito no golden")
