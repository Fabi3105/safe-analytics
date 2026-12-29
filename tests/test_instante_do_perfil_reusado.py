"""O instante do perfil REUSADO do cache: a contradicao da PR #32, agora ENTRE execucoes.

DE ONDE ISTO VEM. A PR #32 fechou um documento que CARIMBAVA um instante e MEDIA contra outro: a
checagem de data futura do `profiler` lia `now()` dentro do SQL, o relogio da parede, enquanto o
dossie imprimia outra hora como a sua. Hoje todo instante do produto sai de `relogio.agora()`, lido
UMA vez por analise em `service._execute`, e o `profiler` recebe esse instante como parametro da
consulta. `src/safe_analytics/relogio.py` e `tests/test_relogio_do_produto.py` sao a explicacao
inteira daquele defeito e da regra que nasceu dele.

A JANELA QUE SOBROU, e que estes casos medem. Quando fonte e preparacao nao mudaram, `_execute`
reaproveita o perfil INTEIRO do cache -- `futuras` incluida, calculada contra o instante da execucao
ANTERIOR. Se no mesmo passe o fingerprint dos paineis mudar (o analista editou o SQL de um painel e
o resultado dele mudou), o documento e REGRAVADO com esse perfil velho ao lado de um `atualizado_em`
NOVO. O instante impresso avanca; a contagem que o cliente le nao. E a mesma contradicao da #32,
entre execucoes em vez de dentro de uma, e ela chega ao cliente em dois lugares: o `escopo.dados_de`
do dossie e a linha "Datas futuras: N" do relatorio de auditoria
(`audit_checks._period`, `audit_report`), que saem do MESMO `resultado`.

MEDIDO NESTA ARVORE, antes de qualquer conserto, sobre a `main` nomeada em `ANCORA_DA_MAIN` abaixo:
primeira execucao com o instante carimbado 40 dias ANTES da ancora -- `atualizado_em` daquele dia e
`futuras` = 8, coerentes. Depois so o painel muda, com o instante carimbado 25 dias DEPOIS da ancora
(ou seja, depois da ultima data da base): `atualizado_em` avanca para esse dia e `futuras` continua
8, quando a resposta contra o instante impresso e 0. Oito datas futuras numa base cuja data maxima e
anterior a hora que o proprio documento declara ter sido produzido.

O QUE DECIDE "DEPENDE DO INSTANTE" NAO E LISTA A MAO. `_dependentes_do_instante` DERIVA os campos
perfilando a MESMA base em instantes diferentes e comparando os dois perfis campo a campo: o que
diverge E funcao do instante, por medida e nao por afirmacao. A lista abaixo
(`CAMPOS_DO_INSTANTE`) nao e a prova de completude -- ela e so o motivo escrito de cada campo que a
derivacao achou, no mesmo molde do `DECLARADAS` da #32. A completude vem da comparacao: perfil
reusado e perfil fresco no MESMO instante tem de ser iguais, e campo novo que dependa do instante e
nao seja recalculado aparece ali como divergencia, NOMEADO.

Base sintetica, gerada pelo proprio teste, em pasta descartavel. Nenhum dado real.
"""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from safe_analytics import relogio
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.profiler import profile_source, reaplicar_instante
from safe_analytics.service import Service
from safe_analytics.vault import Vault
from test_negocio import grava

RAIZ = Path(__file__).resolve().parents[1]
FRASE = "frase-de-teste-123"

# O SHA DA `main` EM QUE ESTA PR NASCE. E o endereco dos numeros do cabecalho: eles dizem o que a
# arvore respondia ANTES do conserto, e sem endereco a afirmacao nao tem onde ser conferida.
#
# A ANCORA MUDOU NO REBASE, de `98b95a5` para `d5180c8`, e a troca NAO foi no palpite. Conferido por
# igualdade de BLOB: `src/safe_analytics/profiler.py` e `src/safe_analytics/service.py` -- os dois
# modulos onde a janela vive e os unicos que este conserto toca -- tem o mesmo objeto nos dois shas
# (`f6ae773` e `da83973`), entao a medida do cabecalho vale igual nas duas arvores. A PR que entrou no
# meio nao toca o produto. `test_a_ancora_desta_pr_ainda_e_a_arvore_de_antes_do_conserto` abaixo
# refaz essa conferencia a cada execucao, no molde de `tests/test_inventario_de_texto.py`.
ANCORA_DA_MAIN = "d5180c84197ded38f25e7f887a1357e003847066"
# Os modulos cuja forma na ancora o cabecalho descreve. Nao e "o produto inteiro" de proposito: o que
# a ancora precisa enderecar e a arvore em que a JANELA foi medida, e ela vive nestes dois.
MODULOS_DA_JANELA = ("src/safe_analytics/profiler.py", "src/safe_analytics/service.py")

# A ancora, no mesmo molde de `tests/test_relogio_do_produto.py`: uma data ESCOLHIDA, longe de
# qualquer relogio real, que nao e "hoje" e nao deriva de "hoje". Foi assim que o golden envelheceu
# -- base cuja data maxima o relogio da parede alcancou --, e nenhum caso daqui pode envelhecer do
# mesmo jeito.
ANCORA = date(2030, 6, 15)
DIAS_DA_BASE = (-30, -20, -10, -3, 0, 3, 10, 20)
# A escada de instantes carimbados da derivacao: dois lados da base e dois pontos dentro dela. Um
# par so de instantes mediria um corte so, e campo que vire funcao do instante noutra faixa passaria
# despercebido.
ESCADA = (-40, -25, -5, 0, 5, 25)


def _instante(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 12, 0, 0, tzinfo=timezone.utc)


def _carimbo(deslocamento: int) -> datetime:
    return _instante(ANCORA + timedelta(days=deslocamento))


def _futuras_esperadas(carimbo: datetime) -> int:
    """A resposta certa contra um instante, por ARITMETICA e nao pelo produto.

    Derivar a esperada do proprio `profile_source` faria o caso concordar com qualquer coisa que o
    produto responda. As datas da base sao conhecidas (`DIAS_DA_BASE`) e o instante carimbado cai ao
    meio-dia, entao uma data do MESMO dia nao e futura: a hora dela na base e 00:00 ou 08:30.
    """
    return sum(1 for dias in DIAS_DA_BASE if ANCORA + timedelta(days=dias) > carimbo.date())


def _base_no_disco(tmp_path, nome: str = "base.csv") -> str:
    """Oito linhas com DUAS colunas temporais: uma DATE e uma TIMESTAMP, em volta da ancora.

    As duas de proposito. Uma coluna so deixaria passar uma varredura que alcanca a primeira coluna
    temporal e para -- e e exatamente esse o erro que um recalculo apressado comete.
    """
    linhas = [
        [i + 1, f"{100 + i}.00", ANCORA + timedelta(days=dias), f"{ANCORA + timedelta(days=dias)} 08:30:00"]
        for i, dias in enumerate(DIAS_DA_BASE)
    ]
    return grava(tmp_path / nome, ["pedido_id", "valor", "data_evento", "momento_evento"], linhas)


@pytest.fixture
def caminho(tmp_path):
    return _base_no_disco(tmp_path)


@pytest.fixture
def fonte(caminho):
    """A base ja higienizada, como o produto a entrega ao `profiler`."""
    aberta = open_source(caminho, all_text=True)
    clean_source(aberta)
    yield aberta
    aberta.close()


@pytest.fixture
def perfil_velho(fonte):
    """O perfil como ele sai do cache: calculado contra o instante da execucao ANTERIOR.

    40 dias ANTES da ancora de proposito -- nesse instante as oito datas da base sao futuras, entao o
    perfil carrega a contagem cheia e o apontamento DENTRO dele. E a condicao de partida da janela: e
    deste perfil que o recalculo tem de tirar o que ficou velho.
    """
    return profile_source(fonte, momento=_carimbo(-40))


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


# ---------------------------------------------------------------------------------------------
# A ANCORA: o endereco dos numeros do cabecalho, conferido em vez de escrito.
# ---------------------------------------------------------------------------------------------

def _git(*argumentos: str):
    import subprocess
    return subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True, text=True)


def test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio():
    """O sha declarado EXISTE e e ancestral do head.

    POR QUE E CASO E NAO SO COMENTARIO. Sha escrito a mao em prosa nao e conferido por nada, e esta
    serie ja achou um catalogo apontando para um commit que so existiu numa branch local antes de um
    rebase. Molde herdado de `tests/test_inventario_de_texto.py`.

    Motivo esperado, se falhar: a ancora foi copiada errada, ou aponta para um commit nunca publicado
    (artefato de rebase).
    """
    tipo = _git("cat-file", "-t", ANCORA_DA_MAIN)
    assert tipo.returncode == 0 and tipo.stdout.strip() == "commit", (
        f"a ancora {ANCORA_DA_MAIN[:7]} nao e um commit alcancavel neste repositorio: {tipo.stderr.strip()}")
    ancestral = _git("merge-base", "--is-ancestor", ANCORA_DA_MAIN, "HEAD")
    assert ancestral.returncode == 0, (
        f"a ancora {ANCORA_DA_MAIN[:7]} nao e ancestral do head: os numeros do cabecalho foram medidos numa "
        "arvore que esta branch nao contem")


def test_a_ancora_desta_pr_ainda_e_a_arvore_de_antes_do_conserto():
    """A CONFERENCIA: na arvore que a ancora nomeia, o perfil reusado volta do cache SEM recalculo.

    O cabecalho diz o que o produto respondia antes do conserto. Reancorar quando a PR rebaseia e
    correto; reancorar sem conferir e o mesmo que nao ter ancora, porque a partir dai o endereco pode
    apontar para uma arvore com outro comportamento. Entao a conferencia e prova, e ela e lida DO BLOB
    da ancora: no `service` de la o perfil sai do cache e nada mais acontece com ele, e no `profiler`
    de la nao existe funcao nenhuma de recalculo.

    Isto separa "o numero mudou porque o produto mudou" de "o numero mudou porque a ancora aponta para
    outro lugar" -- os dois reprovariam igual sem este caso, e nenhum diria qual foi.

    Motivo esperado, se falhar: a ancora foi apontada para uma arvore que JA tem o conserto, e ai os
    numeros do cabecalho deixaram de descrever o que ela contem.
    """
    for caminho in MODULOS_DA_JANELA:
        blob = _git("show", f"{ANCORA_DA_MAIN}:{caminho}")
        assert blob.returncode == 0, f"nao consegui ler {caminho} na ancora {ANCORA_DA_MAIN[:7]}"
        assert "reaplicar_instante" not in blob.stdout, (
            f"{caminho} na ancora {ANCORA_DA_MAIN[:7]} ja conhece o recalculo do instante: a ancora aponta "
            "para uma arvore DEPOIS do conserto, e o cabecalho descreve a de antes"
        )
    servico = _git("show", f"{ANCORA_DA_MAIN}:src/safe_analytics/service.py").stdout
    assert 'profile = copy.deepcopy(previous["perfil"])' in servico, (
        f"o reuso do perfil mudou de forma na ancora {ANCORA_DA_MAIN[:7]}: a cena que o cabecalho descreve "
        "nao esta mais la, e os numeros dele precisam ser remedidos"
    )


# ---------------------------------------------------------------------------------------------
# A DERIVACAO: quais campos do perfil sao funcao do instante carimbado, perguntada ao produto.
# ---------------------------------------------------------------------------------------------

def _divergencias(a, b, prefixo: str = "") -> list[str]:
    """Os CAMINHOS em que dois perfis discordam, com indice de lista normalizado para `[*]`.

    Normalizado de proposito: o caminho tem de ser a FORMA do campo, nao a posicao da coluna. Preso
    a posicao, o inventario reprovaria por qualquer coluna acrescentada a base do teste -- o mesmo
    motivo pelo qual as gavetas da #32 sao chaveadas por (modulo, forma) e nunca por numero de linha.
    """
    if isinstance(a, dict) and isinstance(b, dict):
        saida: list[str] = []
        for chave in sorted(set(a) | set(b)):
            adiante = f"{prefixo}.{chave}" if prefixo else str(chave)
            saida += _divergencias(a.get(chave), b.get(chave), adiante)
        return saida
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [prefixo]
        saida = []
        for item_a, item_b in zip(a, b):
            saida += _divergencias(item_a, item_b, f"{prefixo}[*]")
        return saida
    return [] if a == b else [prefixo]


def _dependentes_do_instante(aberta, escada=ESCADA) -> set[str]:
    """Os campos que sao FUNCAO do instante carimbado, derivados perfilando a mesma base varias vezes.

    Esta e a varredura, e ela nao sabe quais campos "tem relogio": ela pergunta ao produto. Cada par
    consecutivo da escada e um corte diferente da base, e a uniao dos cortes e o inventario.
    """
    perfis = [profile_source(aberta, momento=_carimbo(deslocamento)) for deslocamento in escada]
    achados: set[str] = set()
    for antes, depois in zip(perfis, perfis[1:]):
        achados.update(_divergencias(antes, depois))
    return achados


# O MOTIVO ESCRITO de cada campo que a derivacao acha. Isto NAO e a prova de completude -- a prova e
# a comparacao entre perfil reusado e perfil fresco no mesmo instante, que nomeia o que ficou para
# tras. Esta tabela existe para que campo novo nao entre calado: ela e comparada por IGUALDADE com o
# que a derivacao achar, entao campo novo reprova ate alguem escrever aqui por que ele depende do
# instante -- e, no mesmo commit, recalcula-lo no reuso.
CAMPOS_DO_INSTANTE = {
    "detalhe_colunas[*].estatisticas.futuras":
        "a contagem de linhas cuja data passa do instante carimbado. E a unica estatistica que o "
        "`profiler` calcula CONTRA um instante, e ela chega ao cliente em dois lugares: a linha "
        "'Datas futuras' do relatorio de auditoria e o item de completude do checklist.",
    "detalhe_colunas[*].problemas":
        "o apontamento `datas_futuras` entra e sai desta lista conforme a contagem acima seja maior "
        "que zero. Nao basta recalcular a estatistica: o apontamento e o que o leitor ve, e um "
        "apontamento que sobra contradiz a hora que o documento declara.",
    "detalhe_colunas[*].problemas[*].ocorrencias":
        "o numero IMPRESSO dentro do apontamento, quando ele existe nos dois instantes comparados. "
        "Quem achou este campo foi a escada de instantes, e nao a leitura do fonte: comparando so os "
        "dois extremos, o apontamento some de um lado, a lista muda de tamanho e a comparacao para em "
        "`problemas` sem nunca descer ate aqui. E a razao de a derivacao varrer varios cortes.",
    "total_problemas":
        "a soma dos apontamentos de todas as colunas, que o relatorio imprime como quantidade de "
        "problemas de qualidade. Ela anda junto com a entrada e a saida do apontamento acima.",
}


def test_a_derivacao_acha_exatamente_os_campos_com_motivo_escrito(fonte):
    """A PARTICAO: todo campo que a derivacao acha tem motivo escrito, e todo motivo tem campo vivo.

    Nos dois sentidos de proposito. Campo novo sem motivo e campo que ninguem reparou que depende do
    instante -- foi uma leitura de relogio que ninguem reparou que fez o dossie se contradizer. E
    motivo sem campo vivo e deposito: o campo saiu do perfil e a prosa dele continua aqui,
    descrevendo um produto que nao existe mais e absolvendo um campo futuro de mesmo nome.
    """
    achados = _dependentes_do_instante(fonte)
    sem_motivo = sorted(achados - set(CAMPOS_DO_INSTANTE))
    assert not sem_motivo, (
        f"campo(s) do perfil que dependem do instante carimbado e nao tem motivo escrito: {sem_motivo}. "
        "Escreva em CAMPOS_DO_INSTANTE por que o campo e funcao do instante e, no MESMO commit, "
        "garanta que o reuso do perfil o recalcula -- senao ele volta velho ao lado de um "
        "`atualizado_em` novo, que e o defeito que esta testemunha existe para prender."
    )
    mortos = sorted(set(CAMPOS_DO_INSTANTE) - achados)
    assert not mortos, (
        f"motivo(s) escrito(s) sem campo correspondente no perfil: {mortos}. O campo saiu do produto; "
        "tire a entrada no mesmo commit."
    )


def test_a_derivacao_nao_acha_nada_onde_o_instante_nao_entra(tmp_path):
    """CONTROLE NEGATIVO: sem coluna temporal, a derivacao tem de vir VAZIA.

    Sem este caso, "a derivacao acha tres campos" nao distingue medida de ruido: um perfil com
    qualquer parcela nao deterministica responderia campos diferentes a cada execucao, e a lista
    acima estaria descrevendo instabilidade em vez de dependencia de instante.
    """
    caminho = grava(tmp_path / "sem_data.csv", ["pedido_id", "valor", "rotulo"],
                    [[i + 1, f"{100 + i}.00", f"grupo_{i % 3}"] for i in range(8)])
    aberta = open_source(caminho, all_text=True)
    clean_source(aberta)
    try:
        assert _dependentes_do_instante(aberta) == set(), (
            "a derivacao achou campo dependente do instante numa base SEM coluna temporal: o que ela "
            "esta medindo nao e o instante, e sim variacao entre execucoes do proprio perfil"
        )
    finally:
        aberta.close()


def test_a_derivacao_alcanca_TODA_coluna_temporal_e_nao_so_a_primeira(fonte):
    """A varredura alcanca o que diz alcancar: as DUAS colunas temporais, por nome.

    `_divergencias` normaliza indice de lista para `[*]`, e essa normalizacao e exatamente o lugar
    onde "a segunda coluna temporal tambem mudou" poderia ficar invisivel -- um caminho so apareceria
    igual vindo de uma coluna ou de duas. Aqui as duas sao conferidas pelo NOME, fora da
    normalizacao, para que um recalculo que para na primeira coluna temporal nao passe.
    """
    cedo = profile_source(fonte, momento=_carimbo(-40))
    tarde = profile_source(fonte, momento=_carimbo(25))
    mexeram = {
        coluna_cedo["nome"]
        for coluna_cedo, coluna_tarde in zip(cedo["detalhe_colunas"], tarde["detalhe_colunas"])
        if coluna_cedo["estatisticas"].get("futuras") != coluna_tarde["estatisticas"].get("futuras")
    }
    assert mexeram == {"data_evento", "momento_evento"}, (
        f"as colunas cuja contagem segue o instante carimbado sao {sorted(mexeram)}, e a base tem "
        "uma DATE e uma TIMESTAMP -- as duas tem de seguir o instante, senao a base do teste deixou "
        "de cobrir a segunda forma temporal"
    )


def test_o_comparador_reprova_campo_deixado_para_tras(fonte):
    """CONTROLE POSITIVO do comparador: ele consegue, de fato, NOMEAR um campo velho.

    O caso central desta testemunha afirma que dois perfis sao iguais. Afirmacao de igualdade passa
    verde tambem quando o comparador nao compara nada -- foi assim que uma guarda derivada desta
    serie ficou verde medindo a si mesma. Aqui um campo e deixado para tras DE PROPOSITO, um por vez,
    e o comparador tem de acusar aquele campo e so ele.
    """
    cedo = profile_source(fonte, momento=_carimbo(-40))
    tarde = profile_source(fonte, momento=_carimbo(25))
    assert not _divergencias(tarde, copy.deepcopy(tarde)), "o comparador acusou diferenca entre um perfil e ele mesmo"

    plantado = copy.deepcopy(tarde)
    plantado["detalhe_colunas"][2]["estatisticas"]["futuras"] = cedo["detalhe_colunas"][2]["estatisticas"]["futuras"]
    assert _divergencias(tarde, plantado) == ["detalhe_colunas[*].estatisticas.futuras"], (
        "o comparador nao nomeou a estatistica deixada no instante anterior"
    )

    plantado = copy.deepcopy(tarde)
    plantado["total_problemas"] = cedo["total_problemas"]
    assert _divergencias(tarde, plantado) == ["total_problemas"], (
        "o comparador nao nomeou o total de apontamentos deixado no instante anterior"
    )


# ---------------------------------------------------------------------------------------------
# O APONTAMENTO CONTRA O INSTANTE QUE O DOCUMENTO IMPRIME.
# ---------------------------------------------------------------------------------------------

def _coluna(perfil: dict, nome: str = "data_evento") -> dict:
    return next(col for col in perfil["detalhe_colunas"] if col["nome"] == nome)


def _contagem_e_apontamento(perfil: dict, nome: str = "data_evento") -> tuple[int | None, bool]:
    col = _coluna(perfil, nome)
    return col["estatisticas"].get("futuras"), any(p["codigo"] == "datas_futuras" for p in col["problemas"])


def _confere_com_o_carimbo(resultado: dict) -> None:
    """O apontamento conferido contra o `atualizado_em` que o documento IMPRIME nesta regravacao.

    E este o par que o cliente ve junto: `escopo.dados_de` do dossie (ou o carimbo do relatorio) de
    um lado, "Datas futuras: N" do outro. Os dois tem de contar a mesma historia.
    """
    carimbo = datetime.fromisoformat(resultado["atualizado_em"])
    esperada = _futuras_esperadas(carimbo)
    for nome in ("data_evento", "momento_evento"):
        contagem, apontou = _contagem_e_apontamento(resultado["perfil"], nome)
        assert contagem == esperada, (
            f"o documento imprime {resultado['atualizado_em']} como a hora em que foi produzido e "
            f"aponta {contagem} data(s) futura(s) em {nome}, quando contra esse instante ha "
            f"{esperada}: o instante impresso e a contagem medida discordam"
        )
        assert apontou == bool(esperada), (
            f"contra {resultado['atualizado_em']} ha {esperada} data(s) futura(s) em {nome} e o "
            f"apontamento {'nao saiu' if esperada else 'saiu assim mesmo'}"
        )


def _muda_um_painel(servico, analise: str, sql: str) -> dict:
    """Edita o SQL de um painel de modo que o RESULTADO dele mude -- e so isso.

    O fingerprint de `_execute` e feito do sha256 do RESULTADO de cada painel, e nao do SQL: medido,
    mexer so no espaco em branco do SQL nao regrava nada. Fonte e preparacao ficam intocadas, que e a
    condicao em que o perfil vem do cache.
    """
    paineis = [dict(painel) for painel in servico._load(analise)["paineis"]]
    alvo = next(painel for painel in paineis if painel["id"] == "n_pedidos")
    alvo["sql"] = sql
    servico.update_panels(analise, paineis)
    return servico.get(analise)["resultado"]


@pytest.fixture
def analise(servico, caminho, monkeypatch):
    """Uma analise ja executada com o instante carimbado 40 dias ANTES da ancora.

    Nesse instante as oito datas da base sao futuras, entao o apontamento esta la com a contagem
    cheia -- que e a condicao de partida da janela: perfil velho com apontamento DENTRO dele.
    """
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(-40))
    doc = servico.create("Reuso", {"tipo": "arquivo", "caminho": caminho}, {})
    return doc["id"]


def test_a_primeira_execucao_ja_confere_e_o_perfil_gravado_e_o_perfil_fresco(servico, analise, fonte):
    """A PREMISSA das comparacoes abaixo, medida em vez de suposta.

    Duas coisas de uma vez. A primeira: na execucao FRESCA o apontamento ja confere com o instante
    impresso -- e o que a #32 entregou, e sem isto nao daria para dizer que a janela e das execucoes
    seguintes. A segunda, e e dela que os casos adiante dependem: nesta cena o perfil GRAVADO e
    identico ao que `profile_source` responde no mesmo instante, ou seja os filtros que
    `_mark_protected`, `_refine_quality` e `_expected_gaps` aplicam depois nao tiram nada daqui.
    Sem essa igualdade, comparar o gravado com um perfil fresco mediria os filtros, e nao o instante.
    """
    resultado = servico.get(analise)["resultado"]
    assert resultado["atualizado_em"] == _carimbo(-40).isoformat()
    _confere_com_o_carimbo(resultado)
    fresco = profile_source(fonte, momento=_carimbo(-40))
    assert not _divergencias(resultado["perfil"], fresco), (
        "o perfil gravado na primeira execucao ja difere do perfil fresco no mesmo instante: a cena "
        "do teste nao isola o instante, e as comparacoes seguintes estariam medindo outra coisa"
    )


@pytest.mark.parametrize("deslocamento", [-25, -5, 0, 5, 25])
def test_a_execucao_fresca_segue_o_instante_carimbado(servico, caminho, monkeypatch, deslocamento):
    """A faixa inteira pelo caminho FRESCO: o instante impresso e a contagem andam juntos.

    Parametrizado nos dois lados da fronteira de proposito, no mesmo molde da #32: um caso em que a
    contagem e zero prova que a emissao sabe se calar, e os outros provam que ela sabe falar. Este e
    o comportamento que a regravacao so de painel tem de preservar, e e por isso que ele e medido
    aqui antes -- para que o caso da regravacao nao possa ficar verde por o produto ter parado de
    apontar em qualquer instante.
    """
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(deslocamento))
    doc = servico.create(f"Fresca {deslocamento}", {"tipo": "arquivo", "caminho": caminho}, {})
    resultado = servico.get(doc["id"])["resultado"]
    assert resultado["atualizado_em"] == _carimbo(deslocamento).isoformat()
    _confere_com_o_carimbo(resultado)


@pytest.mark.parametrize("deslocamento", [-25, -5, 0, 5, 25])
def test_a_regravacao_so_de_painel_recalcula_o_que_depende_do_instante(servico, analise, monkeypatch, fonte, deslocamento):
    """A JANELA FECHADA: perfil vindo do cache, no instante que o documento IMPRIME naquela regravacao.

    A cena: fonte e preparacao intocadas (entao o perfil vem do cache inteiro), so o resultado de um
    painel muda, e o instante carimbado anda. O documento e regravado com `atualizado_em` novo, e o
    perfil regravado tem de ser, campo a campo, o perfil que o produto calcularia DO ZERO naquele
    instante. Nao um campo escolhido a mao: `_divergencias` desce o perfil inteiro, entao campo que o
    reuso deixar para tras aparece aqui com o nome dele.

    MEDIDO ANTES DO CONSERTO, nesta mesma cena com `deslocamento=25`: `atualizado_em` avancava para
    25 dias depois da ancora -- depois da ultima data da base -- e `futuras` continuava 8, a contagem
    de 40 dias ANTES da ancora. Oito datas futuras numa base cuja data maxima e anterior a hora que o
    proprio documento declara ter sido produzido. Os campos que discordavam eram exatamente tres dos
    quatro de `CAMPOS_DO_INSTANTE` (o quarto, `problemas[*].ocorrencias`, nao aparece quando o
    apontamento some de um dos lados).

    Parametrizado na faixa inteira, e nao so no caso que doia: o deslocamento 25 e o unico em que a
    contagem vai a ZERO, e um conserto que simplesmente parasse de apontar passaria nele. Os outros
    quatro exigem a contagem certa, diferente de zero, contra o instante impresso.
    """
    antes = servico.get(analise)["resultado"]
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(deslocamento))
    depois = _muda_um_painel(servico, analise, 'SELECT count(*) AS valor FROM dados WHERE "valor" IS NOT NULL')

    # A cena e mesmo a do perfil reusado, e o documento FOI mesmo regravado com instante novo.
    assert depois["versao"] == antes["versao"] + 1, "o painel mudou e o resultado nao foi regravado"
    assert depois["atualizado_em"] == _carimbo(deslocamento).isoformat(), "o instante impresso nao avancou"
    assert depois["fonte_hash"] == antes["fonte_hash"], "a fonte mudou: esta nao e a cena do perfil reusado"
    assert depois["preparo"] == antes["preparo"], "a preparacao mudou: esta nao e a cena do perfil reusado"

    fresco = profile_source(fonte, momento=_carimbo(deslocamento))
    sobraram = sorted(set(_divergencias(depois["perfil"], fresco)))
    assert not sobraram, (
        f"o perfil regravado discorda do perfil fresco no instante que o documento imprime, em: "
        f"{sobraram}. Campo que e funcao do instante carimbado tem de ser recalculado quando o perfil "
        "vem do cache -- veja `profiler._estatisticas_do_instante`, que e o unico lugar onde esse "
        "calculo pode morar, e `profiler.reaplicar_instante`, que o aplica ao perfil reusado."
    )


@pytest.mark.parametrize("deslocamento", [-25, -5, 0, 5, 25])
def test_o_apontamento_regravado_confere_com_o_atualizado_em_impresso(servico, analise, monkeypatch, deslocamento):
    """A mesma janela dita na lingua do CLIENTE: os dois numeros que ele le juntos contam uma historia so.

    O caso acima mede a forma; este mede a CONSEQUENCIA, que e a unica coisa que o leitor do documento
    percebe -- de um lado o `escopo.dados_de` do dossie (ou o carimbo do relatorio), do outro a linha
    "Datas futuras: N" do relatorio de auditoria. Antes do conserto, a chamada abaixo levantava
    `AssertionError` dizendo que o instante impresso e a contagem medida discordam.
    """
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(deslocamento))
    depois = _muda_um_painel(servico, analise, 'SELECT count(*) AS valor FROM dados WHERE "valor" IS NOT NULL')
    _confere_com_o_carimbo(depois)


def test_o_perfil_reusado_no_mesmo_instante_nao_muda_nada(servico, analise, monkeypatch, fonte):
    """O reuso nao pode mexer no que NAO depende do instante: regravar no mesmo instante nao altera nada.

    A outra metade do conserto, e ela e tao necessaria quanto a primeira. "Recalcular o que depende do
    instante" se cumpre tambem recalculando o perfil inteiro, e isso desligaria o cache -- a varredura
    da base voltaria a cada edicao de painel. Aqui a regravacao acontece com o instante carimbado
    exatamente onde ele ja estava, e o perfil gravado tem de sair identico ao anterior, campo a campo.
    """
    antes = servico.get(analise)["resultado"]
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(-40))
    depois = _muda_um_painel(servico, analise, 'SELECT count(*) AS valor FROM dados WHERE "valor" IS NOT NULL')
    assert depois["versao"] == antes["versao"] + 1, "o painel mudou e o resultado nao foi regravado"
    assert not _divergencias(depois["perfil"], antes["perfil"]), (
        "o perfil regravado mudou com o instante carimbado parado no mesmo lugar: o reuso esta "
        "mexendo em campo que nao e funcao do instante"
    )


# ---------------------------------------------------------------------------------------------
# O RECALCULO SOZINHO: o instante como PARAMETRO, no molde da #32.
# ---------------------------------------------------------------------------------------------

def test_mexer_no_relogio_da_parede_nao_muda_o_perfil_reusado(fonte, perfil_velho, monkeypatch):
    """O CASO QUE MEDE O VAZAMENTO: so o instante carimbado decide, e o relogio ambiente nao entra.

    No molde de `tests/test_relogio_do_produto.py`. No `service` o instante carimbado SAI de
    `relogio.agora`, entao la nao da para mover um sem mover o outro; aqui da, porque `momento` e
    parametro. Os dois extremos caem em lados OPOSTOS das datas da base de proposito: com ambos do
    mesmo lado, um resto de leitura de relogio ambiente ainda passaria despercebido.
    """
    carimbado = _carimbo(0)
    respostas = []
    for ambiente in (datetime(2000, 1, 1, tzinfo=timezone.utc), datetime(2099, 1, 1, tzinfo=timezone.utc)):
        monkeypatch.setattr(relogio, "agora", lambda ambiente=ambiente: ambiente)
        reusado = reaplicar_instante(copy.deepcopy(perfil_velho), fonte, carimbado)
        respostas.append(_contagem_e_apontamento(reusado))
    assert respostas[0] == respostas[1] == (3, True), (
        f"a contagem mudou com o relogio ambiente ({respostas}) enquanto o instante carimbado ficou "
        "parado: sobrou leitura de relogio da parede no caminho do recalculo"
    )


@pytest.mark.parametrize("deslocamento, esperada", [(-40, 8), (-25, 7), (-5, 5), (0, 3), (5, 2), (25, 0)])
def test_mover_o_instante_carimbado_move_a_contagem_do_perfil_reusado(fonte, perfil_velho, deslocamento, esperada):
    """A outra metade do par: movendo o instante carimbado, a contagem muda -- e muda para a certa.

    Sem isto, "nada muda com o relogio ambiente" casaria com um recalculo que responde sempre o mesmo
    numero. A faixa cobre os dois lados da fronteira: o caso de contagem zero prova que o recalculo
    sabe TIRAR o apontamento, e os outros provam que ele sabe pô-lo de volta com o numero certo.
    """
    reusado = reaplicar_instante(copy.deepcopy(perfil_velho), fonte, _carimbo(deslocamento))
    assert _futuras_esperadas(_carimbo(deslocamento)) == esperada, "a cena da parametrizacao nao fecha"
    for nome in ("data_evento", "momento_evento"):
        assert _contagem_e_apontamento(reusado, nome) == (esperada, bool(esperada)), (
            f"o perfil reusado nao respondeu {esperada} data(s) futura(s) em {nome} contra o instante "
            f"de {deslocamento:+d} dias da ancora"
        )


def test_o_recalculo_do_reuso_chega_ao_perfil_fresco_campo_a_campo(fonte, perfil_velho):
    """A IGUALDADE TOTAL, sem passar pelo `service`: reuso recalculado == perfil fresco.

    O caso do `service` mede a mesma coisa pela porta de fora, e este mede pela de dentro -- o que
    muda e o que cada um reprova. Este aqui nomeia `reaplicar_instante` quando ela deixa campo para
    tras, sem precisar montar cofre, analise e painel; e e ele que um recalculo acrescentado junto
    com um campo novo vai encontrar primeiro.
    """
    for deslocamento in ESCADA:
        reusado = reaplicar_instante(copy.deepcopy(perfil_velho), fonte, _carimbo(deslocamento))
        fresco = profile_source(fonte, momento=_carimbo(deslocamento))
        sobraram = sorted(set(_divergencias(reusado, fresco)))
        assert not sobraram, (
            f"com o instante em {deslocamento:+d} dias da ancora, o perfil reusado discorda do fresco "
            f"em: {sobraram}"
        )


def test_duas_regravacoes_no_MESMO_instante_carimbado_respondem_a_mesma_contagem(servico, analise, monkeypatch):
    """O instante carimbado parado: nada mais mexe na contagem entre duas regravacoes.

    A metade estavel do par. Se algum resto de relogio de parede entrasse no caminho da regravacao, a
    contagem poderia andar entre duas execucoes com o instante carimbado no mesmo lugar -- e e por
    isso que este caso e separado do que move o instante: ele vale ANTES e DEPOIS do conserto, e
    reprovaria um conserto que recalculasse contra qualquer coisa que nao o instante carimbado.
    """
    monkeypatch.setattr(relogio, "agora", lambda: _carimbo(-5))
    primeira = _muda_um_painel(servico, analise, 'SELECT count(*) AS valor FROM dados WHERE "valor" IS NOT NULL')
    segunda = _muda_um_painel(servico, analise, 'SELECT count(*) AS valor FROM dados WHERE "pedido_id" > 2')
    assert primeira["atualizado_em"] == segunda["atualizado_em"] == _carimbo(-5).isoformat()
    assert _contagem_e_apontamento(primeira["perfil"]) == _contagem_e_apontamento(segunda["perfil"]), (
        "a contagem mudou entre duas regravacoes com o instante carimbado parado: sobrou leitura de "
        "relogio da parede no caminho"
    )


def test_a_forma_antiga_da_consulta_responde_outro_numero_nesta_base(fonte):
    """CONTROLE POSITIVO do caso acima: ele consegue discriminar relogio de parede.

    Herdado da #32 e refeito sobre a base DESTA testemunha, porque e esta base que os casos de reuso
    usam. "A contagem nao muda com o instante parado" passaria verde tambem numa base em que o
    relogio da parede responde o mesmo que o instante carimbado. Aqui a forma ANTIGA -- `now()` do
    SQL -- roda na mesma base e discorda. Se um dia elas concordarem, este controle reprova e avisa
    que a ancora alcancou o relogio real.
    """
    carimbado = _carimbo(0)
    pela_parede = fonte.con.execute(
        'SELECT count(*) FILTER ("data_evento"::TIMESTAMP > now()::TIMESTAMP) FROM dados'
    ).fetchone()[0]
    pelo_carimbo = fonte.con.execute(
        'SELECT count(*) FILTER ("data_evento"::TIMESTAMP > ?::TIMESTAMP) FROM dados',
        [carimbado.replace(tzinfo=None)],
    ).fetchone()[0]
    assert pela_parede != pelo_carimbo, (
        f"a forma antiga e a nova responderam o mesmo numero ({pela_parede}): os casos de relogio "
        "desta testemunha deixaram de discriminar, e a ancora provavelmente alcancou o relogio real"
    )
    assert pelo_carimbo == _futuras_esperadas(carimbado) == 3
