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
# O QUE ESTA PR MUDA, com a CARACTERIZACAO INVERTIDA
#
# Os tres casos abaixo nasceram no commit 1 afirmando o comportamento de `84b2dd1` -- `lang` fixo,
# payload sem catalogo, nenhum arquivo da tela citando chave. Aqui eles estao INVERTIDOS: a mesma
# pergunta, a asercao oposta, no mesmo arquivo, para o diff do commit mostrar o antes e o depois lado
# a lado. Nunca `xfail`, nunca apagados.
# ================================================================================================

@sem_node
def test_o_lang_do_html_sai_do_idioma_da_analise(em_portugues, em_ingles):
    """CONSERTO (era: `lang` fixo em `pt-BR`): o `<html lang>` e o idioma da analise.

    O QUE ISSO CONSERTA: `lang` e o que o leitor de tela usa para escolher a voz e o que o navegador
    usa para hifenizar. Ate `84b2dd1` um painel em ingles se declarava portugues e era lido em voz
    portuguesa.

    Motivo esperado, se falhar: o molde do visualizador mudou de forma e `exportacao.dashboard_html`
    deixou de achar a tag -- e ai ele ESTOURA, que e o desenho; ou alguem voltou a escrever o idioma
    a mao.
    """
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            achado_lang = LANG.search(achado["html"])
            assert achado_lang is not None, f"{idioma}/{base}: o HTML nao declara `lang`"
            assert achado_lang.group(1) == idioma, (
                f"{idioma}/{base}: `lang` e {achado_lang.group(1)!r}")


@sem_node
def test_o_painel_embute_o_recorte_do_catalogo_no_idioma_da_analise(em_portugues, em_ingles):
    """CONSERTO (era: payload sem catalogo): o recorte chega, e ele e SO a familia do cromo.

    DUAS COISAS, as duas por igualdade: o payload LEVA o catalogo, e o conjunto de chaves dele e
    exatamente a familia do cromo do `pt-BR` -- nem uma chave a mais. Recorte que cresce sozinho vira
    o catalogo inteiro com outro nome, e o painel e o arquivo que o cliente abre: cada chave a mais e
    peso nele.

    Motivo esperado, se falhar: o recorte deixou de ser derivado por familia, ou a familia mudou de
    tamanho (e ai `tests/test_catalogo_do_resumo.py` tambem reprova, pela contagem).
    """
    do_portugues = {chave for chave in mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens
                    if chave.startswith(exportacao.FAMILIA_DO_CROMO)}
    assert do_portugues, "a familia do cromo esta vazia: o recorte nao mede nada"
    for idioma, achados in (("pt-BR", em_portugues), ("en-US", em_ingles)):
        for base, achado in sorted(achados.items()):
            payload = json.loads(achado["payload"])
            assert "catalogo" in payload, f"{idioma}/{base}: o payload nao leva catalogo"
            assert set(payload["catalogo"]) == {"mensagens"}, (
                f"{idioma}/{base}: o catalogo embutido tem mais do que as mensagens: "
                f"{sorted(payload['catalogo'])}")
            assert set(payload["catalogo"]["mensagens"]) == do_portugues, (
                f"{idioma}/{base}: o recorte nao e a familia do cromo")


@sem_tela
def test_o_recorte_embutido_e_exatamente_o_que_o_painel_le(em_portugues):
    """CONSERTO (era: nenhum arquivo da tela cita chave): os DOIS SENTIDOS, por igualdade.

    E A COBRANCA CENTRAL DO RECORTE, e ela e nos dois sentidos de proposito:

      - chave que o `painel.jsx` LE e nao esta no recorte: o painel estouraria na mao do cliente, com
        `Chave de mensagem inexistente`, depois de o arquivo ja ter sido entregue;
      - chave no recorte que o painel NAO le: peso morto dentro do arquivo que o cliente abre, e o
        comeco de o recorte virar o catalogo inteiro com outro nome.

    A DERIVACAO NAO E LISTA A MAO DE NENHUM DOS DOIS LADOS: o produto deriva por PREFIXO sobre o
    catalogo (`exportacao.catalogo_do_painel`), e este caso deriva do PROPRIO JSX, pelo
    `@babel/parser` -- o mesmo parser que COMPILA a tela. As duas derivacoes sao independentes e tem
    de concordar.

    Motivo esperado, se falhar: alguem escreveu `t(data.catalogo, "chave")` com chave de fora da
    familia, ou pos chave na familia sem consumidor no painel.
    """
    citadas = inv.chaves_por_arquivo_da_tela()["painel.jsx"]
    assert citadas, "o `painel.jsx` nao cita chave nenhuma: a derivacao da tela parou de medir"
    embutido = set(json.loads(next(iter(em_portugues.values()))["payload"])["catalogo"]["mensagens"])
    faltando = sorted(citadas - embutido)
    assert not faltando, (
        f"chave(s) que o painel LE e que o recorte NAO embute: {faltando}. O painel estouraria na mao "
        f"do cliente, com o arquivo ja entregue.")
    sobrando = sorted(embutido - citadas)
    assert not sobrando, (
        f"chave(s) no recorte que o painel NAO le: {sobrando}. Peso morto dentro do arquivo que o "
        f"cliente abre, e o comeco de o recorte virar o catalogo inteiro com outro nome.")
    # E NENHUM OUTRO ARQUIVO DA TELA cita chave: a regra larga da derivacao da tela (igualdade com
    # chave de catalogo, e nao posicao de argumento) so e segura enquanto nao ha homonimo.
    outros = {arquivo: sorted(chaves)
              for arquivo, chaves in sorted(inv.chaves_por_arquivo_da_tela().items())
              if chaves and arquivo != "painel.jsx"}
    assert outros == {}, (
        f"outro(s) arquivo(s) da tela citando chave de catalogo: {outros}. Se nao for citacao de "
        f"verdade, e homonimo -- e ai a derivacao de `chaves_por_arquivo_da_tela` precisa da regra "
        f"estreita (posicao de argumento de chamada), que e mudanca no extrator `.cjs`.")


# ================================================================================================
# A DIVIDA DECLARADA: o cromo em ingles ainda nao existe, e e assim que tem de ser
# ================================================================================================

def test_a_queda_para_o_portugues_e_exatamente_a_pendencia_declarada_do_painel():
    """As chaves do cromo que o recorte entrega EM PORTUGUES sao as declaradas em `pendentes.painel`.

    POR QUE A QUEDA EXISTE E POR QUE ELA E MEDIDA. Esta PR poe as chaves em `pt-BR.json` e NAO escreve
    uma palavra de ingles: o texto ingles e revisado pelo dono, frase a frase, pela pagina da PR C
    (`scripts/revisao_do_catalogo.py`), e ate la a familia do cromo so existe em portugues. Sem a
    queda, o painel em ingles estouraria na primeira chave; com ela, ele sai com o conteudo em ingles
    e o cromo em portugues -- que e a entrega da E2a, declarada.

    O QUE ESTE CASO IMPEDE e a queda virar esconderijo: se ela cobrisse chave que NAO esta declarada
    como pendente, uma traducao faltando passaria calada dentro de um painel com cara de pronto.

    Motivo esperado, se falhar: o `en-US.json` ganhou (ou perdeu) chave do cromo e a lista de
    pendentes nao acompanhou -- e ai `tests/test_portao_de_idioma.py` tambem reprova, pela derivacao.
    """
    padrao = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        recorte = exportacao.catalogo_do_painel(idioma)["mensagens"]
        caindo = sorted(chave for chave, texto in recorte.items()
                        if texto == padrao.mensagens[chave] and chave not in catalogo.mensagens)
        declarada = sorted(chave for chave in catalogo.pendentes.get("painel", [])
                           if chave.startswith(exportacao.FAMILIA_DO_CROMO))
        assert caindo == declarada, (
            f"{idioma}: o recorte cai para o portugues em {caindo} e a pendencia declarada do painel "
            f"e {declarada}")


def test_o_portao_de_idioma_nao_muda_por_causa_da_familia_nova():
    """`IDIOMAS_DISPONIVEIS` continua oferecendo os dois idiomas, com o cromo pendente.

    E A AFIRMACAO QUE O DONO COBRA NOMEADAMENTE, e ela nao e livre: `pendentes.resumo` e definido como
    as chaves que faltam MENOS as que outra superficie reivindica (veja
    `tests/test_vazamento_de_portugues.py::_reivindicadas_por_outra_superficie`). Antes desse
    conserto, a familia nova so em portugues poria 31 chaves na lista do PORTAO e tiraria `en-US` da
    API inteira.

    Motivo esperado, se falhar: o portao voltou a ler mais de uma superficie, ou a pendencia do painel
    vazou para a lista do resumo.
    """
    assert mensagens.IDIOMAS_DISPONIVEIS == ("en-US", "pt-BR"), (
        f"a oferta de idiomas mudou: {mensagens.IDIOMAS_DISPONIVEIS}")
    assert mensagens.CATALOGOS["en-US"].pendentes[mensagens.SUPERFICIE_DO_RESUMO] == [], (
        "a pendencia do painel vazou para a lista do resumo, que e a lista do portao")
    assert mensagens.CATALOGOS["en-US"].pendentes["painel"], (
        "a pendencia do painel esta vazia: ou alguem escreveu o ingles sem revisao do dono, ou a "
        "declaracao sumiu")


# ================================================================================================
# (P1) DO PAINEL NO DOM, EM PSEUDO-IDIOMA: quanto do painel RENDERIZADO vem do catalogo
#
# E a medida que a E1 pinou no PAYLOAD, agora no ARTEFATO -- e e esta, e nao aquela, que mede a divida
# do painel depois desta PR (veja a nota de `PARTIDA` em `tests/test_superficies_em_pseudo_idioma.py`,
# onde o numero do payload passou a contar tambem o catalogo embutido).
# ================================================================================================

# MEDIDO POR IGUALDADE, somando as seis bases: quantos nos de texto o painel renderizado tem em `xx`, e
# quantos PEDACOS sobram depois de tirar os envelopes `[xx: ... ]`.
#
# 339 / 337 em `84b2dd1`: o cromo inteiro era literal no JSX, e o conteudo que ja vinha do irmao chega
# interpolado com dado, entao quase todo no deixava pedaco. 339 / 282 agora -- o numero de NOS nao
# muda, que e o portugues identico que o golden afirma byte a byte, e o que cai sao 55 pedacos de
# cromo que passaram a vir do catalogo.
#
# O QUE SOBRA NAO E DIVIDA DESTA SUPERFICIE: dos 282, nenhum e frase que o produto escreve em
# portugues dentro do `painel.jsx`. Sao numero, data, dado do cliente, identificador e texto GRAVADO
# sem irmao -- e o residuo COM LETRA esta classificado item por item logo abaixo.
PARTIDA_DO_DOM = {"nos": 339, "fora_do_catalogo": 282}

# AS CLASSES DO RESIDUO, cada uma com o motivo de aquilo NAO ser texto de catalogo.
#
# A CLASSE DE CADA ITEM E DERIVADA DO PAYLOAD, nunca escrita ao lado do texto: `_classe_do_residuo`
# procura o pedaco nos lugares do proprio artefato (identificacao, hash, resultado, titulo de painel)
# e devolve o primeiro que o contem. O que a tabela abaixo pina e o CONJUNTO (texto -> classe), por
# igualdade, e o que o caso confere e que a derivacao concorda com ele item por item. Escrever a classe
# a mao ao lado do texto seria a guarda que mede a si mesma.
# O RESIDUO, item por item, com a CLASSE DE CADA UM. Pinado por IGUALDADE.
#
# MEDIDO nesta arvore sobre as seis bases: 62 pedacos DISTINTOS com letra. Eram 85 em `84b2dd1`,
# e os 23 que sairam sao exatamente o cromo que esta PR migrou.
#
# A DIVISAO POR CLASSE, que e a leitura que importa -- NENHUMA das dez e frase que o produto
# escreve em portugues dentro do `painel.jsx`:
#   18 titulo, secao ou legenda de painel; 9 cabecalho de resultado; 8 valor de resultado; 6 apelido ou coluna da fonte cruzada; 6 hash da fonte; 6 nome da analise; 5 rotulo de periodo gravado; 2 identificacao do analista; 1 nome proprio do produto; 1 unidade do indicador.
#
# A CLASSE NAO ESTA ESCRITA AO LADO DO TEXTO POR ESCOLHA DE QUEM ESCREVEU: ela e DERIVADA do
# payload por `_classe_do_residuo`, e o caso RECALCULA as 62 e exige que batam com esta tabela.
# Escrever a classe a mao seria a guarda que mede a si mesma. O que a tabela prende e o CONJUNTO:
# um pedaco novo de prosa portuguesa no painel aparece aqui como item novo, e nao se esconde
# dentro de um total que nao mudou.
RESIDUO_DO_DOM: dict[str, str] = {
    '(% do total)': 'titulo, secao ou legenda de painel',
    '07c9de344f9c45e2': 'hash da fonte',
    '19fc15a4c760d34f': 'hash da fonte',
    '1c26b814f3ba680e': 'hash da fonte',
    '9535355f07927b60': 'hash da fonte',
    'CATALFA': 'valor de resultado',
    'CATBETA': 'valor de resultado',
    'CATGAMA': 'valor de resultado',
    'Categorias': 'nome da analise',
    'Classe A': 'valor de resultado',
    'Concentração de receita por': 'titulo, secao ou legenda de painel',
    'Distribuição de indice': 'titulo, secao ou legenda de painel',
    'EMPRESA_SINTETICA_Y': 'identificacao do analista',
    'Extremo é o valor acima de 2,47, além de 3 intervalos interquartis da mediana. Se a segunda barra é muito maior que a primeira, poucos registros concentram o total.': 'titulo, secao ou legenda de painel',
    'Mediana de custo por canal': 'titulo, secao ou legenda de painel',
    'Meses atípicos de valor venda': 'titulo, secao ou legenda de painel',
    'Média de indice': 'titulo, secao ou legenda de painel',
    'Média de indice por itens': 'titulo, secao ou legenda de painel',
    'Média de indice por mês': 'titulo, secao ou legenda de painel',
    'Média de indice por setor': 'titulo, secao ou legenda de painel',
    'Negocio': 'nome da analise',
    'Nivel': 'nome da analise',
    'PESSOA_SINTETICA_Z · CARGO_SINTETICO_X': 'identificacao do analista',
    'Pequena': 'nome da analise',
    'Qualidade': 'nome da analise',
    'R$': 'unidade do indicador',
    'Receita × Custo': 'valor de resultado',
    'Receita × Desconto': 'valor de resultado',
    'Registros por mês (dia)': 'titulo, secao ou legenda de painel',
    'Safe Analytics': 'nome proprio do produto',
    'Soma de custo': 'titulo, secao ou legenda de painel',
    'Soma de desconto': 'titulo, secao ou legenda de painel',
    'Soma de entrega': 'titulo, secao ou legenda de painel',
    'Soma de receita': 'titulo, secao ou legenda de painel',
    'Total de registros': 'titulo, secao ou legenda de painel',
    'Valores extremos de valor venda: % dos registros e % do total': 'titulo, secao ou legenda de painel',
    'Vendas': 'nome da analise',
    'b46acf9f87eafb71': 'hash da fonte',
    'categoria': 'cabecalho de resultado',
    'cf53058bbbf97e7e': 'hash da fonte',
    'correlacao': 'cabecalho de resultado',
    'escola': 'apelido ou coluna da fonte cruzada',
    'espera': 'apelido ou coluna da fonte cruzada',
    'faturamento': 'cabecalho de resultado',
    'forca': 'cabecalho de resultado',
    'forte': 'valor de resultado',
    'gasto': 'apelido ou coluna da fonte cruzada',
    'itens': 'cabecalho de resultado',
    'itens_pct': 'cabecalho de resultado',
    'jan/2023 a dez/2024': 'rotulo de periodo gravado',
    'jan/2024 a jun/2025': 'rotulo de periodo gravado',
    'jan/2025 a dez/2025': 'rotulo de periodo gravado',
    'jan/2025 a dez/2026': 'rotulo de periodo gravado',
    'jul/2025 a dez/2026': 'rotulo de periodo gravado',
    'municipio': 'valor de resultado',
    'nota': 'apelido ou coluna da fonte cruzada',
    'par': 'cabecalho de resultado',
    'percentual': 'cabecalho de resultado',
    'registros': 'cabecalho de resultado',
    'saude': 'apelido ou coluna da fonte cruzada',
    'transporte': 'apelido ou coluna da fonte cruzada',
    'valor venda': 'titulo, secao ou legenda de painel',
}

CLASSES_DO_RESIDUO = {
    "nome proprio do produto": (
        "o nome do produto, declarado em `inventario_de_texto.LITERAIS_TRANSVERSAIS` como o que nao "
        "sai nunca: nome proprio nao se traduz."),
    "hash da fonte": (
        "os dezesseis primeiros digitos do `sha256` da base, impressos no rodape para o leitor poder "
        "conferir de que dado aquele painel saiu. E digito, nao texto."),
    "nome da analise": (
        "o nome que o analista deu a analise. Gaveta AUTORAL: traduzi-lo seria defeito -- `Vendas Q4 "
        "Nordeste` tem de sair assim no painel em ingles."),
    "identificacao do analista": (
        "o nome, o cargo e a empresa, como quem os escreveu os escreveu. Gaveta AUTORAL, pelo mesmo "
        "motivo do nome da analise."),
    "rotulo de periodo gravado": (
        "o rotulo do periodo (`jan/2023 a dez/2024`), que o cofre guarda como STRING PRONTA em "
        "`negocio.periodo.rotulo` e que nenhum irmao `{chave, args}` acompanha. As chaves existem "
        "(`periodo.janela` e as doze de `periodo.mes.*`), e por isso ele e DIVIDA DE MECANISMO e nao "
        "de catalogo: quem o conserta e a PR que gravar o irmao do periodo, e esta nao o faz porque "
        "isso mudaria texto GRAVADO de analise existente -- o lado do cofre, nao o do painel."),
    "cabecalho de resultado": (
        "o nome CRU da coluna que a consulta devolveu (`par`, `correlacao`, `forca`). E identificador "
        "de resultado, e o rotulo humanizado dele tem instrumento proprio -- veja "
        "`tests/pinos_rotulo.py`."),
    "valor de resultado": (
        "um valor que veio da base do cliente (nome de categoria, de regiao, de faixa). Dado nao se "
        "traduz: traduzi-lo quebraria o casamento com a propria base."),
    "apelido ou coluna da fonte cruzada": (
        "o apelido que o analista deu a uma fonte do cruzamento e o nome de coluna dela. "
        "Identificador escolhido por quem montou o cruzamento, sobre a propria base."),
    "unidade do indicador": (
        "o prefixo ou o sufixo do indicador -- o simbolo da MOEDA que o analista escolheu numa lista "
        "da tela. Moeda e simbolo, nao texto: e por isso que `service._texto_do_painel` deixa "
        "`prefixo` intocado ao renderizar o irmao, desde a PR D."),
    "titulo, secao ou legenda de painel": (
        "titulo, secao ou legenda GRAVADOS sem irmao `{chave, args}`. E a porta de tras da PR D: "
        "painel gravado por uma versao que nao gravava irmao sai como esta, e e assim que tem de ser. "
        "Tambem e divida de MECANISMO e nao desta superficie -- os paineis que o `negocio.py` monta "
        "com irmao JA saem no idioma da analise, e os que aparecem aqui sao os que o perfil e os "
        "indicadores derivados montam, que a E2b e o passo seguinte alcancam."),
}


def _lugares_do_artefato(achado: dict) -> dict:
    """Os lugares do PROPRIO artefato onde um pedaco de residuo pode ter nascido.

    Tudo sai do payload que o produto gravou, mais a fonte sintetica da base. Nada e escrito a mao:
    e isto que torna a classe de cada item derivada, e nao declarada ao lado dela.
    """
    payload = json.loads(achado["payload"])
    identificacao = {str(valor) for valor in (payload.get("identificacao") or {}).values() if valor}
    colunas: set[str] = set()
    valores: set[str] = set(achado["valores"]) | set(achado["colunas"])
    textos: set[str] = set()
    unidades: set[str] = set()
    for resultado in (payload.get("resultados") or {}).values():
        colunas |= {str(coluna) for coluna in (resultado.get("colunas") or [])}
        for linha in resultado.get("linhas") or []:
            valores |= {str(celula) for celula in linha if isinstance(celula, str)}
    for painel in payload.get("paineis") or []:
        visual = painel.get("visual") or {}
        unidades |= {str(visual[campo]) for campo in ("prefixo", "sufixo") if visual.get(campo)}
        textos |= {str(painel[campo]) for campo in ("titulo", "secao") if painel.get(campo)}
        textos |= {str(visual[campo]) for campo in ("legenda", "comparacao") if visual.get(campo)}
    return {"nome": payload.get("nome"), "hash": str(payload.get("fonte_hash") or ""),
            "identificacao": identificacao, "colunas": colunas, "valores": valores,
            "unidades": unidades, "textos": textos, "fonte": set(achado["fonte"]),
            "periodo": ((payload.get("negocio") or {}).get("periodo") or {}).get("rotulo")}


def _classe_do_residuo(pedaco: str, lugares: dict) -> str:
    """A classe de um pedaco de residuo, pela PRIMEIRA que o aceita. Vazio quando nenhuma aceita.

    A ORDEM VAI DO MAIS ESPECIFICO PARA O MAIS LARGO, e ela importa: `titulo, secao ou legenda de
    painel` casa por CONTINENCIA (o pedaco dentro do texto) e engoliria quase tudo se viesse antes.
    """
    if pedaco in inv.LITERAIS_TRANSVERSAIS:
        return "nome proprio do produto"
    if len(pedaco) >= 16 and lugares["hash"].startswith(pedaco):
        return "hash da fonte"
    if pedaco == lugares["nome"]:
        return "nome da analise"
    if all(parte in lugares["identificacao"] for parte in pedaco.split(" · ")):
        return "identificacao do analista"
    if pedaco == lugares["periodo"]:
        return "rotulo de periodo gravado"
    if pedaco in lugares["colunas"]:
        return "cabecalho de resultado"
    if pedaco in lugares["valores"]:
        return "valor de resultado"
    if pedaco in lugares["fonte"]:
        return "apelido ou coluna da fonte cruzada"
    if pedaco in lugares["unidades"]:
        return "unidade do indicador"
    if any(pedaco in texto for texto in lugares["textos"]):
        return "titulo, secao ou legenda de painel"
    return ""


@sem_node
def test_o_pino_de_partida_do_painel_no_dom_e_exato_e_o_residuo_e_o_declarado(tmp_path_factory,
                                                                              monkeypatch):
    """Quanto do painel RENDERIZADO vem do catalogo, e o que sobra, nos dois por igualdade.

    TRES COBRANCAS NUMA SO, e cada uma fecha um jeito diferente de a medida mentir:
      - o PINO: quantos nos e quantos pedacos fora do catalogo, somando as seis bases;
      - o RESIDUO POR ITEM: o conjunto (texto -> classe) por igualdade, para um pedaco novo de prosa
        portuguesa nao se esconder dentro de um total que nao mudou;
      - a CLASSE DERIVADA: a classe de cada item e recalculada do payload e tem de bater com a
        declarada, e nenhuma classe pode ficar sem item.

    Motivo esperado, se falhar: cromo migrou (e ai `fora_do_catalogo` CAI), prosa nova entrou no
    `painel.jsx` (e ai ele SOBE e o item novo aparece sem classe), ou uma base do golden mudou de
    dado.
    """
    pseudo.registrar(monkeypatch)
    achados = _gerar(tmp_path_factory, pseudo.PSEUDO, por_baixo=True)
    nos = sum(len(achado["nos"]) for achado in achados.values())
    fora = sum(len(pseudo.sobras(achado["nos"])) for achado in achados.values())
    assert {"nos": nos, "fora_do_catalogo": fora} == PARTIDA_DO_DOM, (
        f"pino de partida do DOM medido: {{'nos': {nos}, 'fora_do_catalogo': {fora}}}")
    medido: dict[str, str] = {}
    sem_classe: list[str] = []
    for base, achado in sorted(achados.items()):
        lugares = _lugares_do_artefato(achado)
        for pedaco in pseudo.sobras(achado["nos"]):
            if not inv.tem_letra(pedaco):
                continue
            classe = _classe_do_residuo(pedaco, lugares)
            if not classe:
                sem_classe.append(f"{base}: {pedaco!r}")
                continue
            medido[pedaco] = classe
    assert not sem_classe, (
        "pedaco(s) de residuo sem classe nenhuma -- se for prosa portuguesa do painel, ela tem de ir "
        "para o catalogo; se nao for, a classe dela tem de ser escrita:\n"
        + "\n".join(f"  {item}" for item in sorted(sem_classe)))
    assert medido == RESIDUO_DO_DOM, (
        "o residuo do painel em pseudo-idioma mudou. Medido:\n"
        + "".join(f"    {texto!r}: {classe!r},\n" for texto, classe in sorted(medido.items())))
    usadas = set(medido.values())
    assert usadas <= set(CLASSES_DO_RESIDUO), (
        f"classe(s) usada(s) e nao declarada(s): {sorted(usadas - set(CLASSES_DO_RESIDUO))}")
    mortas = sorted(set(CLASSES_DO_RESIDUO) - usadas)
    assert not mortas, (
        f"classe(s) declarada(s) sem nenhum item: {mortas}. Classe que nao pega nada e regra que "
        f"ninguem exercita, e regra nao exercitada e onde um alargamento futuro passa sem ser visto.")
    for classe, motivo in sorted(CLASSES_DO_RESIDUO.items()):
        assert len(motivo) > 80, f"{classe}: motivo curto demais"
