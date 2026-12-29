"""O PAINEL HTML NO IDIOMA DA ANALISE: a testemunha de SAIDA, lida do DOM renderizado.

POR QUE ESTA TESTEMUNHA E DE SAIDA E NAO DE FONTE, e por que ela nao podia faltar. O painel exportado
e o unico entregavel do produto que so existe RENDERIZADO: o arquivo que o cliente abre leva o dado
num `<script type="application/json">` e o texto nasce quando o `painel.jsx` roda. As duas provas que
ja existiam param antes dele:

  - `tests/test_inventario_de_texto.py` le o FONTE e diz quanto texto o `painel.jsx` ainda deve. Fonte
    sem artefato passa verde com o artefato errado -- um literal que migre para o catalogo e mesmo
    assim nao chegue ao painel sai da conta do inventario e nao aparece em lugar nenhum.
  - `tests/pseudo_idioma.py::_produzir_painel` le o PAYLOAD, e esta escrito la que o cromo fica fora
    do alcance dela: titulo, legenda e conclusoes chegam ao payload ja renderizados pelo irmao
    `mensagens`, mas "registros", "dados de", "versao", a frase da fotografia e o rodape o componente
    desenha em tempo de execucao.

ENTAO AQUI O INSTRUMENTO E O COMPONENTE: `frontend/prova/oraculo_do_painel.mjs` transforma o JSX com
`esbuild` e o renderiza com `react-dom/server`, as duas ja dependencias do projeto. SEM NAVEGADOR, e a
escolha e medida e nao preferencia: o plano do pos-passo 7 previa o Playwright de
`frontend/e2e/jornada.mjs`, e a E1 mediu que o CI NAO roda o e2e de proposito (o fluxo de trabalho diz
que ele dirige o Edge numa tela de verdade e que no runner reprovaria por ambiente), enquanto a trava
do CI reprova qualquer teste pulado. Uma testemunha de DOM presa a navegador seria vermelha ou pulada
la, e as duas sao proibidas.

O QUE ELA NAO ALCANCA, e a fronteira esta escrita porque e maior do que parece:

  1. EFEITO NAO RODA. `renderToStaticMarkup` nao executa `useEffect`, entao o grafico sai como a caixa
     vazia que o `Chart.jsx` monta antes de o echarts desenhar. O texto de eixo, de serie e de fatia
     continua inalcancavel -- ele ja estava, por ser desenhado dentro do canvas, e esta declarado
     assim desde o passo 5 (veja `tests/pinos_graficos.py`).
  2. ATRIBUTO NAO E TEXTO. So o texto entre tags entra. `aria-label`, `alt` e `title` SAO texto de
     leitor e NAO aparecem nesta medida; quem os cobre e o pino de fonte de `tests/pinos_painel.py`.
  3. INTERACAO NAO ACONTECE. So o estado inicial: trocar o tema e imprimir sao clique, e clique
     precisa de navegador.

O FUSO HORARIO E CONGELADO, E ISSO E CONSERTO DO PROPRIO INSTRUMENTO, nao formalidade. `api.fmtDate`
chama `toLocaleString`, que escreve a hora no fuso LOCAL: com o relogio do produto congelado em
`23:45 UTC`, esta maquina imprimiria `20:45` e o runner do CI imprimiria `23:45`, e o golden seria
vermelho por geografia. `test_o_golden_do_painel_depende_do_fuso_congelado` roda o oraculo em dois
fusos e exige que a saida DIFIRA -- sem esse par, "congelar o fuso" seria uma linha de codigo que
ninguem sabe se faz alguma coisa.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import golden_documentos as golden
import inventario_de_texto as inv
import pseudo_idioma as pseudo
import pytest
from safe_analytics import exportacao, mensagens, sigilo
from test_sigilo import _externos

RAIZ = Path(__file__).resolve().parents[1]
ORACULO = RAIZ / "frontend" / "prova" / "oraculo_do_painel.mjs"
PAINEL_JSX = RAIZ / "frontend" / "src" / "painel.jsx"

# A ANCORA DESTA PR: o commit da `main` em que ela nasceu. Os seis goldens de painel foram gravados
# a partir do DOM gerado NESTE commit, antes de qualquer mudanca de produto -- nunca de uma captura
# feita depois. Veja `test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio`.
ANCORA = "84b2dd1"

# O bloco de dado que o produto grava no HTML. O MESMO padrao de `pseudo_idioma.DADOS_DO_PAINEL`, e a
# igualdade entre os dois e afirmada em `test_o_bloco_de_dados_e_o_mesmo_que_o_pseudo_idioma_le`.
DADOS_DO_PAINEL = re.compile(r'<script id="dados" type="application/json">(.*?)</script>', re.DOTALL)

# O ATRIBUTO `lang` DO `<html>`, lido do HTML entregue.
LANG = re.compile(r"<html\s+lang=\"([^\"]*)\"")

# A POLITICA DE SEGURANCA CONGELADA, literal, do sha de nascimento. Ela e o LADO ANTIGO e por isso ela
# mora aqui e nao sai de `exportacao.CSP`: comparar a constante do produto consigo mesma seria a guarda
# que mede a si mesma. O painel e o unico entregavel que RODA CODIGO na maquina de quem o abre, e
# afrouxar esta linha e a unica forma de ele passar a falar com a rede.
CSP_DO_NASCIMENTO = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
    "font-src data:; base-uri 'none'; form-action 'none'"
)

# O FUSO CONGELADO do oraculo. UTC porque e o fuso do relogio congelado do golden (`golden.MOMENTO` e
# interpretado em UTC) e porque e o fuso do runner do CI: assim a maquina de quem desenvolve e a que
# publica escrevem a mesma hora.
FUSO_CONGELADO = "UTC"
OUTRO_FUSO = "Etc/GMT+5"

# A LINHA DE MONTAGEM DO PAINEL, congelada aqui tambem. O oraculo a remove de uma COPIA em memoria
# para poder renderizar o componente; esta copia do literal existe para a cena do canario poder
# afirmar que o molde sintetico dela percorre o MESMO caminho. As duas tem de casar com o fonte, e as
# duas reprovam alto quando ele muda -- veja `test_o_oraculo_reprova_quando_o_painel_nao_tem_texto`.
MONTAGEM_DO_PAINEL = 'createRoot(document.getElementById("raiz")).render(<Viewer />);'

sem_tela = pytest.mark.skipif(bool(inv.tela_parseavel()), reason=inv.tela_parseavel() or "")
sem_node = pytest.mark.skipif(shutil.which("node") is None, reason="node indisponivel")


# ================================================================================================
# O ORACULO
# ================================================================================================

class PainelSemTexto(AssertionError):
    """O canario desta superficie: o oraculo rodou e nao achou no de texto nenhum."""


def _rodar_oraculo(payload: str, tmp_path: Path, fuso: str = FUSO_CONGELADO) -> list[str]:
    """Os nos de texto do painel renderizado, na ordem, como `painel<tab>texto`.

    O payload vai por ARQUIVO e nao por `stdin`: ele carrega a malha do IBGE recortada e passa de
    centenas de milhares de bytes em base com mapa, e `stdin` de processo no Windows nao e caminho
    para isso.
    """
    arquivo = tmp_path / "payload.json"
    arquivo.write_text(payload, encoding="utf-8")
    ambiente = {**os.environ, "TZ": fuso}
    acabou = subprocess.run(
        ["node", str(ORACULO), str(PAINEL_JSX), str(arquivo)],
        capture_output=True, text=True, encoding="utf-8", env=ambiente)
    if acabou.returncode != 0:
        raise PainelSemTexto(f"o oraculo do painel reprovou (fuso {fuso}):\n{acabou.stderr}")
    return json.loads(acabou.stdout)["nos"]


def _html_do_painel(service, analise: str) -> str:
    """O painel HTML como o produto o entrega, pelo caminho do produto."""
    doc = service._load(analise)
    idioma = mensagens.idioma_da_analise(doc)
    view = sigilo.protect_view(service._readable(doc), doc.get("minimo_celula", 0), idioma)
    return exportacao.dashboard_html(view, idioma)


def _payload_do_html(html: str) -> str:
    achado = DADOS_DO_PAINEL.search(html)
    if achado is None:
        raise PainelSemTexto("o painel exportado nao tem o bloco de dados")
    return achado.group(1).replace("<\\/", "</").replace("<\\!--", "<!--")


def _gerar(tmp_path_factory, idioma: str, *, por_baixo: bool = False) -> dict:
    """Um painel por base do golden, no idioma pedido. Devolve {base: {html, payload, nos}}.

    `por_baixo` grava o idioma no cofre DEPOIS da criacao, por baixo da validacao da API. E o que o
    pseudo-idioma exige e o motivo e o mesmo de `pseudo_idioma.gerar`: `xx` nao esta em
    `IDIOMAS_DISPONIVEIS`, e nem deve estar -- ele e instrumento, nao idioma do produto.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    golden.congelar(patch)
    raiz = tmp_path_factory.mktemp(f"painel-{idioma}")
    pedido = "" if por_baixo or idioma == mensagens.IDIOMA_PADRAO else idioma
    achados: dict[str, dict] = {}
    try:
        for base in golden.BASES:
            service, analise, _pasta = golden.construir_analise(raiz / base.nome, base, pedido)
            if por_baixo:
                interno = service._load(analise)
                interno[mensagens.CAMPO_DO_IDIOMA] = idioma
                service._save(interno)
            html = _html_do_painel(service, analise)
            payload = _payload_do_html(html)
            interno = service._load(analise)
            achados[base.nome] = {
                "html": html, "payload": payload,
                "nos": _rodar_oraculo(payload, raiz / base.nome),
                "colunas": [c["nome"] for c in interno["resultado"]["perfil"]["detalhe_colunas"]],
                "valores": _valores_da_fonte(interno),
                "fonte": _identificadores_da_fonte(interno)}
    finally:
        patch.undo()
    return achados


def _identificadores_da_fonte(doc: dict) -> set[str]:
    """Apelido e nome de coluna das fontes cruzadas: identificador que o ANALISTA escolheu.

    Eles chegam ao painel da analise por nivel -- o painel de cobertura nomeia cada fonte, e o rotulo
    de coluna carrega o nome dela. Nao sao texto do produto em idioma nenhum: quem os escreveu foi
    quem montou o cruzamento, sobre a propria base.
    """
    fonte = doc["fonte"]
    if fonte["tipo"] != "cruzamento":
        return set()
    achados: set[str] = set()
    for tabela in fonte.get("tabelas") or []:
        achados.add(str(tabela.get("apelido") or ""))
        cabecalho = Path(tabela["caminho"]).read_text(encoding="utf-8").splitlines()[:1]
        achados.update(parte for linha in cabecalho for parte in linha.split(";") if parte)
    return achados - {""}


def _valores_da_fonte(doc: dict) -> set[str]:
    """Todo valor de TODO arquivo da fonte sintetica, para a classe DADO do residuo.

    DE TODO ARQUIVO e nao de um: a base de cruzamento tem quatro CSVs, e ler so o primeiro deixaria o
    nome do lugar e a UF fora da classe de dado cru -- onde eles reprovariam como texto sem classe. E o
    mesmo recorte de `pseudo_idioma.gerar`, pelo mesmo motivo medido la.
    """
    fonte = doc["fonte"]
    caminhos = ([Path(tabela["caminho"]) for tabela in fonte.get("tabelas") or []]
                if fonte["tipo"] == "cruzamento" else [Path(fonte["caminho"])])
    valores: set[str] = set()
    for caminho in caminhos:
        for linha in caminho.read_text(encoding="utf-8").splitlines()[1:]:
            valores.update(parte for parte in linha.split(";") if parte)
    return valores


@pytest.fixture(scope="module")
def em_portugues(tmp_path_factory):
    """Os seis paineis em `pt-BR`. Caro: uma analise por base, uma vez por modulo."""
    return _gerar(tmp_path_factory, mensagens.IDIOMA_PADRAO)


@pytest.fixture(scope="module")
def em_ingles(tmp_path_factory):
    """Os seis paineis em `en-US`, pelo mesmo caminho de produto."""
    return _gerar(tmp_path_factory, "en-US")


# ================================================================================================
# A ANCORA, e a prova de que ela existe neste repositorio
# ================================================================================================

def test_a_ancora_desta_pr_e_commit_alcancavel_neste_repositorio():
    """O sha de nascimento existe e e ancestral do HEAD. Golden sem origem e numero sem procedencia.

    Motivo esperado, se falhar: o historico foi reescrito, ou o clone e raso -- e o CI baixa o
    historico inteiro justamente por isto (veja `fetch-depth: 0` no fluxo de trabalho).
    """
    existe = subprocess.run(["git", "cat-file", "-e", f"{ANCORA}^{{commit}}"],
                            cwd=RAIZ, capture_output=True)
    assert existe.returncode == 0, f"a ancora {ANCORA} nao existe neste repositorio"
    ancestral = subprocess.run(["git", "merge-base", "--is-ancestor", ANCORA, "HEAD"],
                               cwd=RAIZ, capture_output=True)
    assert ancestral.returncode == 0, f"a ancora {ANCORA} nao e ancestral do HEAD"


def test_o_bloco_de_dados_e_o_mesmo_que_o_pseudo_idioma_le():
    """Os dois instrumentos leem o MESMO bloco, por igualdade de padrao.

    Dois padroes para o mesmo bloco divergiriam em silencio no dia em que o produto mudasse o id ou o
    tipo do `<script>`: um dos dois passaria a ler vazio, e vazio passa em qualquer comparacao que nao
    seja por igualdade.

    Motivo esperado, se falhar: alguem mudou um dos dois padroes sem mudar o outro.
    """
    assert DADOS_DO_PAINEL.pattern == pseudo.DADOS_DO_PAINEL.pattern


# ================================================================================================
# O CANARIO: oraculo mudo REPROVA, e ele nao dispara no painel de verdade
# ================================================================================================

# O MOLDE DA CENA MUDA: um painel sintetico que nao desenha nada. O molde e CONFERIDO contra o do
# produto -- ele tem de ter a MESMA linha de montagem --, porque e dela que o oraculo depende para
# extrair o componente. Sem a conferencia, a cena passaria a medir um molde que o oraculo nem leria.
PAINEL_MUDO = """import React from "react";
import { createRoot } from "react-dom/client";
const data = JSON.parse(document.getElementById("dados").textContent);
function Viewer() {
  return data ? null : null;
}
createRoot(document.getElementById("raiz")).render(<Viewer />);
"""


@sem_node
def test_o_oraculo_reprova_quando_o_painel_nao_tem_texto(tmp_path):
    """CENA QUE TEM DE REPROVAR: painel que renderiza sem texto nenhum aborta, e nao devolve vazio.

    POR QUE ISTO E CASO E NAO CONFIANCA NO CODIGO: "verde a vazio" e a forma de defeito que esta serie
    ja pagou mais de uma vez. Oraculo que devolvesse lista vazia faria o golden comparar vazio com
    vazio, e vazio e igual a vazio em qualquer comparacao.

    POR QUE A CENA E UM MOLDE SINTETICO, E NAO UM PAYLOAD VAZIO -- e isto foi MEDIDO, nao suposto:
    com payload vazio o painel de verdade AINDA renderiza texto, porque o seletor de tema, o botao de
    impressao, o aviso de fotografia e o rodape nao dependem de dado nenhum. A primeira versao deste
    caso usava payload vazio e NAO reprovava: ela afirmava o canario sem o exercer. Com um molde que
    renderiza `null`, o piso e exercido de verdade.

    Motivo esperado, se falhar: alguem tirou o piso de nos de dentro do oraculo, ou o baixou para
    "avisa e segue".
    """
    assert MONTAGEM_DO_PAINEL in PAINEL_MUDO, (
        "o molde mudo perdeu a linha de montagem do painel de verdade: a cena deixaria de medir o "
        "caminho que o oraculo percorre")
    assert MONTAGEM_DO_PAINEL in PAINEL_JSX.read_text(encoding="utf-8"), (
        "o painel de verdade mudou de linha de montagem, e a cena ficou medindo outra coisa")
    mudo = tmp_path / "painel_mudo.jsx"
    mudo.write_text(PAINEL_MUDO, encoding="utf-8")
    arquivo = tmp_path / "payload.json"
    arquivo.write_text(json.dumps({"nome": "x"}), encoding="utf-8")
    acabou = subprocess.run(
        ["node", str(ORACULO), str(mudo), str(arquivo)],
        capture_output=True, text=True, encoding="utf-8", env={**os.environ, "TZ": FUSO_CONGELADO})
    assert acabou.returncode != 0, (
        "o oraculo devolveu zero no de texto SEM reprovar. Veja `PISO_DE_NOS` no roteiro.")
    assert "no de texto nenhum" in acabou.stderr, (
        "o canario tem de dizer que nao achou texto, e nao estourar por outro motivo: "
        + acabou.stderr)


@sem_node
def test_o_canario_nao_dispara_no_painel_de_verdade(em_portugues):
    """A outra ponta: com os seis paineis de verdade, o oraculo acha texto em todos.

    Sem este par, o caso de cima mediria apenas que `PainelSemTexto` existe -- um canario que dispara
    sempre tambem passaria la.
    """
    assert sorted(em_portugues) == sorted(base.nome for base in golden.BASES)
    for base, achado in sorted(em_portugues.items()):
        assert achado["nos"], f"{base}: o painel renderizou sem no de texto nenhum"


# ================================================================================================
# O GOLDEN DO PORTUGUES: o DOM do sha de nascimento, byte a byte
# ================================================================================================

def _nome_do_golden(base: str, idioma: str = mensagens.IDIOMA_PADRAO) -> str:
    """O nome do golden deste painel. Montado por `golden.nome_do_entregavel`, nunca por f-string.

    A funcao e a mesma dos trinta entregaveis de documento de proposito: a regra do sufixo de idioma
    mora num lugar so, e um sitio que a escrevesse a mao compararia o painel ingles com o arquivo
    portugues no dia em que o ingles entrasse.
    """
    return golden.nome_do_entregavel(base, "painel", "html", idioma)


@sem_node
@pytest.mark.parametrize("base", [b.nome for b in golden.BASES])
def test_o_painel_em_portugues_e_identico_ao_do_sha_de_nascimento(base, em_portugues):
    """O TEXTO DO DOM do painel em portugues, item por item, contra o gravado na ancora.

    E A AFIRMACAO CENTRAL DESTA PR: o portugues nao muda. O lado antigo nao e uma captura feita depois
    da mudanca -- os seis arquivos foram gravados no commit 1, a partir do DOM gerado em `84b2dd1`,
    com a arvore limpa. Se o portugues mudar um byte, isso e defeito desta PR e nao melhoria.

    Motivo esperado, se falhar: o cromo do painel mudou de texto, de ordem ou de quebra; ou o produto
    passou a renderizar um no a mais (ou a menos) na mesma frase.
    """
    esperado = golden.ler(_nome_do_golden(base))
    medido = em_portugues[base]["nos"]
    assert medido == esperado, (
        f"o painel em portugues da base {base!r} mudou em relacao a {ANCORA}: "
        f"{len(medido)} no(s) medidos contra {len(esperado)} gravados")


@sem_node
def test_o_golden_do_painel_nao_e_vazio_nem_cego(em_portugues):
    """OS PISOS do golden do painel: ele tem nos, e tem o cromo que a PR existe para migrar.

    COMPARACAO CEGA CONCORDA COM TUDO -- e a licao que o golden dos documentos ja pagou cinco vezes.
    Um oraculo que deixasse de renderizar o cabecalho devolveria uma lista mais curta que continuaria
    sendo igual a si mesma no dia em que o golden fosse regravado. Entao a comparacao vem com ancora
    por REGIAO do painel: cabecalho, indicador, resumo executivo e rodape.

    Motivo esperado, se falhar: o oraculo parou de descer em alguma regiao do painel.
    """
    for base, achado in sorted(em_portugues.items()):
        texto = "\n".join(achado["nos"])
        assert len(achado["nos"]) >= 20, f"{base}: so {len(achado['nos'])} no(s)"
        assert " registros · dados de " in texto, f"{base}: sem a linha de cabecalho"
        assert "Fotografia do painel em " in texto, f"{base}: sem o aviso de fotografia"
        assert "Documento confidencial · fonte SHA-256 " in texto, f"{base}: sem o rodape"


@sem_node
def test_o_golden_do_painel_depende_do_fuso_congelado(em_portugues, tmp_path):
    """A NAO-VACUIDADE DO FUSO: em outro fuso, a saida DIFERE -- entao congela-lo mede alguma coisa.

    Sem este caso, `TZ=UTC` seria uma linha de codigo que ninguem sabe se faz diferenca, e o golden
    passaria a ser vermelho por geografia no dia em que alguem a tirasse. O que a cena prova e que a
    hora do cabecalho VEM do fuso do processo: `api.fmtDate` chama `toLocaleString`, que escreve no
    fuso local.

    Motivo esperado, se falhar: o painel deixou de imprimir hora, ou `fmtDate` passou a escrever em
    UTC por conta propria -- e ai o congelamento vira desnecessario, e este caso e onde isso se diz.
    """
    base = sorted(em_portugues)[0]
    noutro = _rodar_oraculo(em_portugues[base]["payload"], tmp_path, OUTRO_FUSO)
    assert noutro != em_portugues[base]["nos"], (
        f"o painel saiu igual em {FUSO_CONGELADO} e em {OUTRO_FUSO}: ou o oraculo ignorou o fuso, ou "
        f"o painel deixou de imprimir hora. Nos dois casos esta testemunha parou de medir o que diz.")


# ================================================================================================
# SEM REDE, E A POLITICA NAO AFROUXA
# ================================================================================================

@sem_node
def test_o_painel_exportado_nao_pede_nada_de_fora_e_a_politica_e_a_do_nascimento(em_portugues,
                                                                                 em_ingles):
    """Nenhum pedido externo no HTML, nos dois idiomas, e a CSP identica a da ancora.

    POR QUE ISTO NAO E FORMALIDADE: o painel e um arquivo que o cliente abre FORA do programa, e e o
    unico entregavel que roda codigo na maquina de quem le. Embutir catalogo e dado no mesmo arquivo
    e o que o mantem autocontido; um `fetch` ou uma politica mais larga trocariam isso por uma
    chamada externa que ninguem pediu.

    A VARREDURA E A DE `tests/test_sigilo.py`, importada e nao copiada: duas varreduras de pedido
    externo divergiriam em silencio, e a de la e a que ja mede a interface compilada.

    Motivo esperado, se falhar: entrou `http`, `fetch` ou `WebSocket` no painel, ou a CSP mudou.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            fora = _externos(achado["html"])
            assert not fora, f"{idioma}/{base}: o painel pede coisa de fora: {fora}"
            assert f'content="{CSP_DO_NASCIMENTO}"' in achado["html"], (
                f"{idioma}/{base}: a politica de seguranca do painel nao e a de {ANCORA}")


# ================================================================================================
# A CARACTERIZACAO: o que esta PR muda, afirmado no estado de HOJE
#
# Os tres casos abaixo afirmam o comportamento do sha de nascimento. Eles sao INVERTIDOS no commit que
# conserta -- nunca `xfail`, nunca apagados: o que muda e a asercao, no mesmo arquivo, e o diff do
# commit mostra o antes e o depois lado a lado.
# ================================================================================================

@sem_node
def test_o_lang_do_html_e_fixo_e_nao_segue_o_idioma_da_analise(em_portugues, em_ingles):
    """CARACTERIZACAO (a inverter): hoje o `<html lang>` e `pt-BR` ate na analise em ingles.

    O QUE ISSO CUSTA, dito porque e o motivo de a PR mexer nisso: `lang` e o que o leitor de tela usa
    para escolher a voz e o que o navegador usa para hifenizar. Um painel em ingles declarado como
    portugues e lido em voz portuguesa.

    Motivo esperado, se falhar: o `lang` passou a sair do payload -- que e o conserto, e ai esta
    asercao vira a oposta.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            achado_lang = LANG.search(achado["html"])
            assert achado_lang is not None, f"{idioma}/{base}: o HTML nao declara `lang`"
            assert achado_lang.group(1) == mensagens.IDIOMA_PADRAO, (
                f"{idioma}/{base}: `lang` e {achado_lang.group(1)!r}")


@sem_node
def test_o_painel_nao_embute_catalogo_nenhum(em_portugues, em_ingles):
    """CARACTERIZACAO (a inverter): hoje o payload nao leva catalogo, em idioma nenhum.

    E por isso que o cromo do painel nao tem como ser escrito em outra lingua: `mensagens.js` ja
    exporta `t(catalogo, chave, idioma, args)` com o catalogo POR ARGUMENTO -- desenhado exatamente
    para um artefato autocontido --, e nao ha catalogo nenhum chegando.

    Motivo esperado, se falhar: o recorte entrou no payload -- que e o conserto.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            payload = json.loads(achado["payload"])
            assert "catalogo" not in payload, f"{idioma}/{base}: o payload ja leva catalogo"


@sem_tela
def test_o_painel_nao_cita_chave_de_catalogo_nenhuma():
    """CARACTERIZACAO (a inverter): hoje nenhum arquivo da tela cita chave de catalogo.

    A DERIVACAO E A MESMA DO LADO PYTHON, com a diferenca escrita: la a regra e CHAMADA (`t(...)` por
    `ast`), aqui ela e IGUALDADE com uma chave do catalogo. O extrator da tela devolve literal, linha e
    papel estrutural, e nao posicao de argumento de chamada -- entao a regra possivel e a mais larga
    das duas. Ela e segura hoje porque o conjunto medido e VAZIO: nenhum literal da tela coincide com
    chave de catalogo, e e isto que este caso prende.

    Motivo esperado, se falhar: o `painel.jsx` passou a renderizar pelo catalogo -- que e o conserto --,
    ou algum literal da tela virou homonimo de uma chave por acidente, e ai a derivacao precisa de
    regra mais estreita.
    """
    medido = {arquivo: sorted(chaves)
              for arquivo, chaves in sorted(inv.chaves_por_arquivo_da_tela().items()) if chaves}
    assert medido == {}, f"arquivo(s) da tela citando chave de catalogo: {medido}"


# ================================================================================================
# (P1) DO PAINEL NO DOM, EM PSEUDO-IDIOMA: quanto do painel RENDERIZADO vem do catalogo
#
# E a medida que a E1 pinou no PAYLOAD, agora no ARTEFATO. O numero cai a cada PR que migra cromo, e o
# residuo -- o que nunca vem do catalogo em idioma nenhum -- e pinado por igualdade com o motivo de
# cada item ao lado.
# ================================================================================================

# Medido em `84b2dd1`, com a arvore limpa, POR IGUALDADE: quantos nos de texto o painel renderizado
# tem em `xx`, e quantos PEDACOS sobram depois de tirar os envelopes `[xx: ... ]`.
#
# COMO LER: o segundo numero e o texto do painel que NAO veio do catalogo. Hoje ele inclui o CROMO
# inteiro -- que e o que esta PR migra --, mais numero, data e dado do cliente, que nunca vao ao
# catalogo em idioma nenhum.
PARTIDA_DO_DOM = {"nos": 339, "fora_do_catalogo": 337}


@sem_node
def test_o_pino_de_partida_do_painel_no_dom_e_exato(tmp_path_factory, monkeypatch):
    """Quanto do painel RENDERIZADO vem do catalogo, por igualdade, somando as seis bases.

    Motivo esperado, se falhar: cromo migrou para o catalogo (e ai o segundo numero CAI, que e o
    movimento desta PR), ou prosa nova entrou no `painel.jsx` (e ai ele SOBE).
    """
    pseudo.registrar(monkeypatch)
    achados = _gerar(tmp_path_factory, pseudo.PSEUDO, por_baixo=True)
    nos = sum(len(achado["nos"]) for achado in achados.values())
    fora = sum(len(pseudo.sobras(achado["nos"])) for achado in achados.values())
    assert {"nos": nos, "fora_do_catalogo": fora} == PARTIDA_DO_DOM, (
        f"pino de partida do DOM medido: {{'nos': {nos}, 'fora_do_catalogo': {fora}}}")
