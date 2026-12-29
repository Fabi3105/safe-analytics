"""(F-dossie): cada frase GRAVADA pelo dossie, com a forma de `d5180c8` ao lado da chamada de hoje.

ESTE ARQUIVO E O PRIMEIRO COMMIT DA PR E3a e fica VERDE NA `main` DE NASCIMENTO: antes da migracao, o
lado "antigo" e o lado "atual" sao o mesmo codigo e a igualdade e trivial. E assim que a ordem fica
provada, como no passo 4, em `tests/test_frases_do_resumo.py` e em `tests/test_frases_do_nivel.py`.

CONTRA O QUE A EQUIVALENCIA E PROVADA, e aqui esta grade se afasta do molde da PR F de proposito. No
molde, o lado antigo e LITERAL CONGELADO escrito no proprio arquivo de teste. Isso fecha a armadilha
da A1 (sintetizar o lado antigo chamando o render de HOJE, que compara dois caminhos de leitura do
MESMO head e passa a vazio) e deixa outra aberta: esta superficie tem 224 chaves, e quem redigita 224
frases erra um byte em alguma -- e o byte errado passa a SER a "frase antiga" contra a qual tudo e
conferido. A grade ficaria verde sobre o proprio erro.

Entao o lado antigo aqui e O CODIGO DA ANCORA, EXECUTADO: o fonte de `d5180c8` lido dos blobs daquele
commit, montado como um pacote proprio (`tests/ancora_do_dossie.py`) e importado ao lado do pacote de
hoje, lendo o `pt-BR.json` DAQUELE commit -- sem nenhuma das chaves que esta PR acrescenta. Ele nao e
o render de hoje; ele e o produto de antes da mudanca. Que os dois pacotes sao mesmo DOIS esta
afirmado dentro do carregador e tem caso proprio aqui.

QUAL PROPRIEDADE CADA TESTEMUNHA PRENDE, porque sao DUAS e elas nao se substituem:

  - ESTA GRADE prende a FRASE DE CADA SITIO, inclusive a dos ramos que nenhuma base do golden alcanca
    (cobertura de cruzamento, orfaos, Benford, tendencia sem sazonalidade, mes atipico abaixo do
    esperado, correlacao com medida repetida). Ela chama a funcao do produto nos dois heads e compara.
  - O GOLDEN DOS SEIS DOSSIES prende o ARTEFATO INTEIRO das tres bases que tem dossie, byte a byte,
    mas so dos ramos que elas alcancam. Ele prende uma ERA.

  O alcance de cada uma e MEDIDO aqui, e nao estimado: `test_o_alcance_dos_sitios_e_derivado_e_total`
  cruza a varredura dos sitios no fonte com o que as bases do golden de fato produzem (lido dos
  arquivos de golden COMMITADOS, nao de uma nova geracao), e reprova NOMEANDO o sitio que nao estiver
  em nenhuma das duas colunas.

AS CARACTERIZACOES QUE ESTE COMMIT AFIRMA E O COMMIT SEGUINTE INVERTE, cada uma com o nome do que
afirma -- nunca `xfail`:

  - `IRMAO_NO_DOSSIE = False`: hoje nenhum campo gravado do dossie tem o irmao `{chave, args}` ao
    lado. Quem o poe e esta PR.
  - `DECISAO_POR_ROTULO = True`: hoje DUAS decisoes do produto comparam texto em portugues
    (`item["criterio"] != "Reprodutibilidade"` e `item["area"] != "Reprodução"`). Depois da migracao
    elas comparam CODIGO. O canario as descobre LENDO O SITIO e pelo VALOR, nunca pelo nome.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pytest

import ancora_do_dossie as ancora
import cenas_do_dossie as cenas
import golden_documentos as golden
from safe_analytics import audit, audit_checks, evidence, mensagens

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "safe_analytics"

# A FAMILIA QUE ESTA PR ACRESCENTA. Tudo que a grade mede cai aqui dentro.
PREFIXO = "dossie."

# O nome do campo irmao, por UM alias de modulo. O alias existe porque este arquivo roda nos DOIS
# estados: no commit 1 `mensagens` ainda nao tem a constante (ela nasce com o mecanismo), e uma
# referencia direta faria a grade reprovar por `AttributeError` em vez de medir. Com o alias, o commit
# 1 escreve o literal e o commit que conserta aponta para a constante -- uma linha, e um lugar so.
CAMPO_DO_IRMAO = mensagens.CAMPO_DO_IRMAO

# ================================================================================================
# AS DUAS CARACTERIZACOES, invertidas no commit que conserta.
# ================================================================================================

# Em `d5180c8`: nenhum campo gravado do dossie tem irmao `mensagens`. Depois da migracao: tem.
IRMAO_NO_DOSSIE = True

# Em `d5180c8`: duas decisoes do produto comparam ROTULO em portugues. Depois: codigo.
DECISAO_POR_ROTULO = False


def test_os_dois_pacotes_sao_dois_e_a_ancora_nao_tem_chave_desta_pr():
    """O CONTROLE DO INSTRUMENTO: se a ancora fosse o head, a grade inteira passaria a vazio.

    Motivo esperado, se falhar: CLONE RASO (no CI, `fetch-depth: 0` ausente; localmente, `--depth`),
    historico reescrito, ou o carregador passou a devolver o pacote de hoje.
    """
    velho = ancora.modulo("evidence")
    assert velho is not evidence, "o pacote da ancora e o de hoje sao o mesmo modulo"
    assert Path(velho.__file__).parent != PACOTE, "a ancora foi lida da arvore de trabalho"
    da_ancora = {chave for chave in ancora.catalogo_da_ancora() if chave.startswith(PREFIXO)}
    assert not da_ancora, (
        f"o catalogo de {ancora.ANCORA} ja tem {len(da_ancora)} chave(s) `{PREFIXO}*`: ou a ancora "
        "esta errada, ou esta PR nao e a que acrescenta a familia"
    )
    de_hoje = {chave for chave in mensagens.chaves() if chave.startswith(PREFIXO)}
    assert de_hoje, "a arvore de trabalho nao tem chave `dossie.*`: nao ha o que medir"


def test_a_ancora_do_dossie_vale_tambem_para_a_main_em_que_a_pr_nasce():
    """A ANCORA E `d5180c8` E A PR NASCE EM OUTRO SHA: a igualdade entre os dois e MEDIDA, nao suposta.

    POR QUE OS DOIS SHAS SAO DIFERENTES. Esta PR foi aberta sobre `d5180c8` e rebaseada quando a `main`
    andou debaixo dela. A grade toda compara com `d5180c8`, e um leitor tem o direito de perguntar se o
    texto do dossie mudou no meio -- se mudou, o "lado antigo" da grade nao e mais o lado de antes.

    A RESPOSTA E DO `git`, e nao desta prosa: os arquivos que produzem o texto do dossie e os catalogos
    sao comparados BLOB A BLOB entre a ancora e a base da branch, e a diferenca tem de ser vazia. As
    PRs que entraram no meio tocam `profiler.py` e `service.py`, e nenhuma delas escreve texto de
    dossie.

    Motivo esperado, se falhar: a `main` mudou o texto do dossie depois de `d5180c8`. Nesse caso a
    ancora tem de ser reapontada E a grade remedida -- nao basta trocar o sha, porque o lado antigo
    passaria a ser outro texto.
    """
    # A BASE DA BRANCH, DERIVADA e sem nomear `main`: e o PAI do commit que acrescentou este arquivo
    # de grade. Nomear `origin/main` aqui faria a prova depender de um ref que o checkout do CI pode
    # nao ter localmente, e um nome de branch escrito a mao envelhece.
    nascimento = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%H", "--", "tests/ancora_do_dossie.py"],
        cwd=RAIZ, capture_output=True, text=True)
    assert nascimento.returncode == 0 and nascimento.stdout.split(), (
        "nao achei o commit que acrescentou a grade do dossie. A causa mais provavel e CLONE RASO: "
        "no CI, `fetch-depth: 0` ausente no passo de checkout. O caminho do checkout NAO entra nesta "
        "mensagem, de proposito.")
    base = nascimento.stdout.split()[-1] + "^"
    alvos = [f"{ancora.PASTA_NO_REPOSITORIO}/{nome}" for nome in
             ("evidence.py", "audit_checks.py", "audit.py", "audit_report.py", "identidade.py",
              "mensagens.py", "brand.py")]
    alvos.append(f"{ancora.PASTA_NO_REPOSITORIO}/catalogo")
    diferenca = subprocess.run(["git", "diff", "--name-only", ancora.ANCORA, base, "--", *alvos],
                               cwd=RAIZ, capture_output=True, text=True)
    assert diferenca.returncode == 0, "a comparacao entre a ancora e a base da branch nao rodou"
    mudados = sorted(linha for linha in diferenca.stdout.split() if linha)
    assert mudados == [], (
        f"entre {ancora.ANCORA} e a base desta branch, mudou o texto do dossie: {mudados}. A grade "
        "compara com a ancora, entao o lado antigo dela deixou de ser o lado de antes.")
    # E A COMPARACAO OLHOU MESMO: entre os dois commits mudou ALGUMA coisa (as PRs que entraram no
    # meio), so nao os arquivos do dossie. Com os dois iguais, a asercao acima nao mediria nada.
    todos = subprocess.run(["git", "diff", "--name-only", ancora.ANCORA, base],
                           cwd=RAIZ, capture_output=True, text=True)
    assert todos.returncode == 0, "a comparacao de controle nao rodou"
    assert todos.stdout.split(), (
        f"entre {ancora.ANCORA} e a base desta branch nao mudou arquivo NENHUM. Se os dois sao o "
        "mesmo commit, a asercao acima e verdadeira a vazio e este caso precisa ser relido.")


# ================================================================================================
# A GRADE (F): o mesmo cenario nos dois heads, campo a campo.
# ================================================================================================

CAMPOS_DO_CRITERIO = ("criterio", "resultado", "avaliacao", "codigo", "porque")
CAMPOS_DO_ITEM = ("area", "pergunta", "status", "codigo", "evidencia", "secao", "critico",
                  "risco", "recomendacao")
CAMPOS_DO_ACHADO = ("metodo", "hipotese", "leitura", "ressalvas")
CAMPOS_DA_DIMENSAO = ("nome", "nota", "leitura")
CAMPOS_DO_PARECER = ("situacao", "codigo", "motivos")
CAMPOS_DA_FONTE = ("fonte", "tipo", "consulta")
CAMPOS_DA_CAUSA = ("causa", "explicacao", "correcao")


def _modulos(lado: str):
    """Os tres modulos do lado pedido. `"hoje"` e a arvore de trabalho; `"ancora"` e `d5180c8`."""
    if lado == "hoje":
        return evidence, audit_checks, audit
    return ancora.modulo("evidence"), ancora.modulo("audit_checks"), ancora.modulo("audit")


def _criterios(lado: str, **cena) -> list[dict]:
    ev, _ac, _au = _modulos(lado)
    return ev._relevance_of_analysis(
        cenas.perfil(cena.get("linhas", 1200)), cena.get("periodo"),
        cenas.aptidao(cena.get("nota", 82.0), cena.get("codigo_da_faixa", "adequada"),
                      cena.get("faixa", "Adequada")),
        cenas.achados(), cenas.reproducao(**cena.get("repro", {})), cena.get("joins", []))


# AS CENAS DE CRITERIO. Cada uma diz QUAL ramo ela existe para alcancar; nota curta e ramo que
# ninguem sabe por que esta ali.
CENAS_DE_CRITERIO = {
    "completa": ({"periodo": cenas.periodo(24), "joins": [{"taxa": 0.8}]},
                 "os seis sitios de uma vez, com o criterio de cobertura do cruzamento que NENHUMA "
                 "base do golden alcanca (as tres com dossie sao todas `tipo: arquivo`)"),
    "sem_data": ({"periodo": None},
                 "o outro ramo do resultado de abrangencia temporal: `Sem coluna de data`, que e "
                 "chave propria e nao o plural com zero"),
    "um_mes": ({"periodo": cenas.periodo(1)},
               "o ramo SINGULAR do plural de meses (`1 mês`), que ate `d5180c8` era um ternario "
               "entre duas palavras escritas no sitio"),
    "mil_meses": ({"periodo": cenas.periodo(1032)},
                  "a contagem de meses acima de mil: ela e interpolada CRUA (`1032 meses`), e nao "
                  "agrupada -- `plural` com `#` chamaria `formato.inteiro` e escreveria `1.032`"),
    "tudo_ruim": ({"periodo": cenas.periodo(3), "linhas": 40, "nota": 41.0,
                   "codigo_da_faixa": "insuficiente", "faixa": "Insuficiente",
                   "repro": {"reproduzidos": 0, "divergentes": 2}, "joins": [{"taxa": 0.3}]},
                  "os codigos `atencao` e `insuficiente` em cada criterio, que escolhem a avaliacao e "
                  "alimentam os motivos do parecer"),
    "faixa_estranha": ({"codigo_da_faixa": "faixa_que_ninguem_conhece", "faixa": "Mais ou menos",
                        "periodo": cenas.periodo(24)},
                       "o rotulo de faixa que NENHUMA tabela reconhece dentro do resultado da "
                       "aptidao: o irmao tem de produzir o MESMO aviso que `para_documento` imprime"),
}


@pytest.mark.parametrize("cena", sorted(CENAS_DE_CRITERIO))
def test_os_criterios_saem_identicos_a_ancora(cena):
    """Os seis sitios de `_criterion`, campo a campo, contra o codigo de `d5180c8`.

    Motivo esperado, se falhar: uma chave de `dossie.criterio.*` foi redigida com um byte diferente
    do que o sitio escrevia, ou o argumento numerico mudou de forma (agrupamento, casas).
    """
    parametros, _nota = CENAS_DE_CRITERIO[cena]
    antigo, novo = _criterios("ancora", **parametros), _criterios("hoje", **parametros)
    assert len(antigo) == len(novo), f"{cena}: {len(antigo)} criterio(s) antes e {len(novo)} agora"
    assert antigo, f"{cena}: nenhum criterio -- a cena nao exercita nada"
    for indice, (a, b) in enumerate(zip(antigo, novo)):
        for campo in CAMPOS_DO_CRITERIO:
            assert a[campo] == b[campo], (
                f"{cena}: criterio {indice}, campo {campo!r}\n  {ancora.ANCORA}: {a[campo]!r}\n"
                f"  agora:    {b[campo]!r}")


def _dossie_do_lado(lado: str, **cena) -> dict:
    """A cena de dossie com as causas de divergencia DO LADO pedido, para o painel divergente."""
    ev, _ac, _au = _modulos(lado)
    paineis = ()
    if cena.pop("com_divergencia", False):
        paineis = (cenas.painel_divergente(causa=cena.pop("causa", "instavel"),
                                           causas=ev.DIVERGENCE_CAUSES),)
        cena["divergentes"] = 1
    return cenas.dossie(paineis=paineis, **cena)


CENAS_DE_CHECKLIST = {
    "completa": ({"com_divergencia": True},
                 "os vinte e dois sitios de uma vez: com orfaos, com periodo e com Benford ligados, "
                 "que sao os TRES itens condicionais -- dois deles (orfaos e Benford) nenhuma base "
                 "do golden alcanca"),
    "minima": ({"com_orfaos": False, "com_periodo": False, "com_benford": False,
                "com_manuais": False, "com_amostra": False, "duplicadas_exatas": None,
                "protegidas": ()},
               "os dezenove itens incondicionais, com os ramos de evidencia vazia: base grande sem "
               "duplicata calculada, sem amostra e sem coluna protegida"),
    "trilha_alterada": ({"trilha_integra": False, "nota": 44.0},
                        "o item critico de governanca em `nao_conforme`, que e o que faz um item do "
                        "checklist virar motivo de parecer"),
    "divergente_por_corte": ({"com_divergencia": True, "causa": "corte"},
                             "a causa `corte`, cuja explicacao interpola o limite de linhas "
                             "guardadas -- o unico numero do catalogo desta superficie que vem de "
                             "uma constante do produto"),
    "divergente_desatualizado": ({"com_divergencia": True, "causa": "desatualizado"},
                                 "a terceira causa, que e tambem o PADRAO de quem nao tem "
                                 "diagnostico nenhum"),
}


@pytest.mark.parametrize("cena", sorted(CENAS_DE_CHECKLIST))
def test_o_checklist_sai_identico_a_ancora(cena):
    """Os vinte e dois sitios de `_item`, campo a campo, contra o codigo de `d5180c8`.

    A `evidencia` ENTRA na comparacao, e isso nao contradiz ela ser DADO: o que a gaveta `dado` diz e
    que ela nao vira chave de catalogo, nao que ela possa mudar. Ela e montada a partir da base nos
    dois heads e tem de sair igual.
    """
    parametros, _nota = CENAS_DE_CHECKLIST[cena]
    _ev, ac_novo, _au = _modulos("hoje")
    _ev2, ac_velho, _au2 = _modulos("ancora")
    antigo = ac_velho.build_checklist(_dossie_do_lado("ancora", **dict(parametros)))
    novo = ac_novo.build_checklist(_dossie_do_lado("hoje", **dict(parametros)))
    assert len(antigo) == len(novo), f"{cena}: {len(antigo)} item(ns) antes e {len(novo)} agora"
    assert antigo, f"{cena}: checklist vazio -- a cena nao exercita nada"
    for indice, (a, b) in enumerate(zip(antigo, novo)):
        for campo in CAMPOS_DO_ITEM:
            assert a[campo] == b[campo], (
                f"{cena}: item {indice} ({a['pergunta']!r}), campo {campo!r}\n"
                f"  {ancora.ANCORA}: {a[campo]!r}\n  agora:    {b[campo]!r}")


@pytest.mark.parametrize("cena", sorted(CENAS_DE_CHECKLIST))
def test_os_pontos_de_auditoria_saem_identicos_a_ancora(cena):
    """`audit_points` copia quatro campos de texto do item e renomeia um deles. Os dois lados iguais."""
    parametros, _nota = CENAS_DE_CHECKLIST[cena]
    _ev, ac_novo, _au = _modulos("hoje")
    _ev2, ac_velho, _au2 = _modulos("ancora")
    antigo = ac_velho.audit_points(ac_velho.build_checklist(_dossie_do_lado("ancora", **dict(parametros))))
    novo = ac_novo.audit_points(ac_novo.build_checklist(_dossie_do_lado("hoje", **dict(parametros))))
    assert len(antigo) == len(novo), f"{cena}: {len(antigo)} ponto(s) antes e {len(novo)} agora"
    for indice, (a, b) in enumerate(zip(antigo, novo)):
        for campo in ("severidade", "codigo", "area", "ponto", "evidencia", "risco", "recomendacao", "secao"):
            assert a[campo] == b[campo], (
                f"{cena}: ponto {indice}, campo {campo!r}\n  {ancora.ANCORA}: {a[campo]!r}\n"
                f"  agora:    {b[campo]!r}")


# OS NOVE SITIOS DE `_result`, um ponto de foco por sitio, mais os ramos de ressalva.
PONTOS_DOS_ACHADOS = (
    (cenas.ponto("diferenca", ["canal", "receita"]), (),
     "`_groups`: Kruskal-Wallis com Mann-Whitney, mais a ressalva de amostra deterministica (a base "
     "tem um terceiro canal abaixo do grupo minimo, entao o teste usa menos observacoes que o total)"),
    (cenas.ponto("diferenca", ["canal", "cadastro_receita"], "f_diferenca_repetida"), ("cadastro",),
     "o MESMO sitio com medida vinda de fonte secundaria: a terceira ressalva, que so sai quando a "
     "medida se repete nas linhas cruzadas, e que o teste usa so os valores distintos"),
    (cenas.ponto("concentracao", ["canal", "registros"], "f_conc_conta"), (),
     "`_concentration` no ramo de CONTAGEM: qui-quadrado de aderencia, com a leitura do HHI"),
    (cenas.ponto("concentracao", ["canal", "receita"], "f_conc_valor"), (),
     "`_concentration` no ramo de VALOR: indice HHI por bootstrap, com a mesma leitura e outra ressalva"),
    (cenas.ponto("tendencia", ["data_venda", "receita"]), (),
     "`_trend`: Mann-Kendall, com as ressalvas de futuro, de autocorrelacao e de sazonalidade"),
    (cenas.ponto("atipico", ["data_venda", "receita"], periodo="2025-06"), (),
     "`_atypical`: o mes distante do padrao, com a direcao (`acima`/`abaixo`) e a base da comparacao"),
    (cenas.ponto("correlacao", ["receita", "custo"]), (),
     "`_correlation`: Pearson conferido por Spearman, com a ressalva de causa"),
    (cenas.ponto("correlacao", ["receita", "cadastro_receita"], "f_correlacao_repetida"), ("cadastro",),
     "o MESMO sitio com medida repetida: a ressalva de observacoes nao independentes"),
    (cenas.ponto("extremos", ["receita"]), (),
     "`_extremes`: cercas de Tukey, com a leitura de peso dos extremos"),
    (cenas.ponto("cuidado", ["receita"]), (),
     "`_caution`: a regra de completude do perfil, cuja leitura tem a forma `coluna(s)`"),
    (cenas.ponto("diferenca", ["coluna_que_nao_existe", "receita"], "f_nao_avaliado"), (),
     "o FALLBACK de `evaluate_findings`: ponto que o metodo nao consegue avaliar"),
)


# OS SITIOS QUE SO A BASE CURTA ALCANCA. Sao os mesmos sitios de `_result`, em OUTRO RAMO: com menos
# de 24 meses nem `trend_reading` nem `expected_months` confirmam sazonalidade, e ai a tendencia sai
# pelo Mann-Kendall de Yue-Wang, a ressalva de "menos de 24 meses" aparece, e o mes atipico e
# comparado so com a vizinhanca. Sem esta base, cinco chaves ficariam sem cena.
PONTOS_DA_BASE_CURTA = (
    (cenas.ponto("tendencia", ["data_venda", "receita"], "f_tendencia_curta"), (),
     "`_trend` SEM sazonalidade: o outro metodo, a ressalva de menos de 24 meses e a de "
     "autocorrelacao JA CORRIGIDA por Yue e Wang -- tres chaves que a base longa nao alcanca"),
    (cenas.ponto("atipico", ["data_venda", "receita"], "f_atipico_curto"), (),
     "`_atypical` SEM ajuste: a base da comparacao e so a vizinhanca, e o mes escolhido ficou ABAIXO "
     "do esperado -- as duas chaves que a base longa, que sobe, nao alcanca"),
    (cenas.ponto("correlacao", ["receita", "nao_linear"], "f_correlacao_curva"), (),
     "`_correlation` com relacao CURVA: Pearson e Spearman divergem por mais de 0,15, que e a "
     "terceira ressalva deste sitio"),
)


@pytest.fixture(scope="module")
def achados_da_base_curta():
    """Os ramos sem sazonalidade, avaliados nos dois heads sobre a base curta."""
    escolhidos = [ponto["id"] for ponto, _s, _n in PONTOS_DA_BASE_CURTA]
    saida = {}
    for lado in ("ancora", "hoje"):
        ev, _ac, _au = _modulos(lado)
        achados = {}
        for ponto, secundarias, _nota in PONTOS_DA_BASE_CURTA:
            fonte = cenas.base_curta()
            achados[ponto["id"]] = ev.evaluate_findings(
                fonte, cenas.perfil_dos_achados(), [ponto], escolhidos, secundarias)[0]
        saida[lado] = achados
    return saida


@pytest.mark.parametrize("identificador", [ponto["id"] for ponto, _s, _n in PONTOS_DA_BASE_CURTA])
def test_os_achados_da_base_curta_saem_identicos_a_ancora(achados_da_base_curta, identificador):
    """Os ramos sem sazonalidade dos mesmos nove sitios, contra o codigo de `d5180c8`."""
    a = achados_da_base_curta["ancora"][identificador]
    b = achados_da_base_curta["hoje"][identificador]
    for campo in CAMPOS_DO_ACHADO:
        assert a[campo] == b[campo], (
            f"{identificador}, campo {campo!r}"
            f"\n  {ancora.ANCORA}: {a[campo]!r}\n  agora:    {b[campo]!r}")
    assert not a.get("nao_avaliado"), (
        f"{identificador}: a cena nao foi avaliada -- ela nao exercita o sitio que existe para "
        "exercitar, e a comparacao estaria passando sobre o texto do fallback")


@pytest.fixture(scope="module")
def achados_dos_dois_lados():
    """Os nove sitios de `_result` avaliados nos dois heads, sobre a MESMA base sintetica.

    Uma base por lado, e nao uma compartilhada: `evaluate_findings` recebe a conexao e le a view
    `dados`, e as duas bases nascem da mesma semente -- compartilhar a conexao faria um lado ver o
    efeito do outro se algum dia um deles escrevesse.
    """
    pontos = [ponto for ponto, _secundarias, _nota in PONTOS_DOS_ACHADOS]
    escolhidos = [ponto["id"] for ponto in pontos]
    saida = {}
    for lado in ("ancora", "hoje"):
        ev, _ac, _au = _modulos(lado)
        achados = {}
        for ponto, secundarias, _nota in PONTOS_DOS_ACHADOS:
            fonte = cenas.base_de_achados()
            resultado = ev.evaluate_findings(fonte, cenas.perfil_dos_achados(), [ponto],
                                             escolhidos, secundarias)
            achados[ponto["id"]] = resultado[0]
        saida[lado] = achados
    return saida


@pytest.mark.parametrize("identificador", [ponto["id"] for ponto, _s, _n in PONTOS_DOS_ACHADOS])
def test_os_achados_saem_identicos_a_ancora(achados_dos_dois_lados, identificador):
    """Os nove sitios de `_result`, campo a campo, contra o codigo de `d5180c8`.

    Motivo esperado, se falhar: um `metodo`, uma `hipotese`, uma `leitura` ou uma `ressalva` mudou de
    byte -- quase sempre por um numero que trocou de forma (agrupamento de milhar, casas decimais) ou
    por um nome de coluna que passou a resolver pelo rotulo humanizado em vez de sair cru.
    """
    a = achados_dos_dois_lados["ancora"][identificador]
    b = achados_dos_dois_lados["hoje"][identificador]
    for campo in CAMPOS_DO_ACHADO:
        assert a[campo] == b[campo], (
            f"{identificador}, campo {campo!r}\n  {ancora.ANCORA}: {a[campo]!r}\n  agora:    {b[campo]!r}")


CENAS_DE_APTIDAO = {
    "completa": ({"joins": [{"taxa": 0.62}], "duplicadas": 7, "anulados": 19},
                 "as CINCO dimensoes de uma vez, inclusive a de cobertura do cruzamento, que so sai "
                 "com cruzamento e que nenhuma base do golden com dossie tem"),
    "sem_cruzamento": ({"joins": [], "duplicadas": 0, "anulados": 0},
                       "as quatro dimensoes incondicionais, com zero em cada contagem"),
    "base_grande": ({"joins": [], "duplicadas": None, "anulados": 3},
                    "o ramo sem UNICIDADE: base grande nao calcula duplicata, e a dimensao some"),
}


@pytest.mark.parametrize("cena", sorted(CENAS_DE_APTIDAO))
def test_as_dimensoes_da_aptidao_saem_identicas_a_ancora(cena):
    """As cinco dimensoes de `fitness`, nome e leitura, contra o codigo de `d5180c8`."""
    parametros, _nota = CENAS_DE_APTIDAO[cena]
    perfil = cenas.perfil(900, cenas.COLUNAS_PADRAO)
    perfil["linhas_duplicadas"] = parametros["duplicadas"]
    limpeza = {"valores_anulados": parametros["anulados"]}
    antigo = _modulos("ancora")[0].fitness(perfil, limpeza, parametros["joins"])
    novo = _modulos("hoje")[0].fitness(perfil, limpeza, parametros["joins"])
    assert len(antigo["dimensoes"]) == len(novo["dimensoes"]), (
        f"{cena}: {len(antigo['dimensoes'])} dimensao(oes) antes e {len(novo['dimensoes'])} agora")
    assert antigo["dimensoes"], f"{cena}: nenhuma dimensao -- a cena nao exercita nada"
    for a, b in zip(antigo["dimensoes"], novo["dimensoes"]):
        for campo in CAMPOS_DA_DIMENSAO:
            assert a[campo] == b[campo], (
                f"{cena}: dimensao {a['nome']!r}, campo {campo!r}\n"
                f"  {ancora.ANCORA}: {a[campo]!r}\n  agora:    {b[campo]!r}")
    assert antigo["nota"] == novo["nota"] and antigo["codigo"] == novo["codigo"]


CENAS_DE_PARECER = {
    "apta": ({"periodo": cenas.periodo(24)}, {}, True,
             "o parecer limpo: `Todos os critérios objetivos foram atendidos.`"),
    "trilha_alterada": ({"periodo": cenas.periodo(24)}, {}, False,
                        "o motivo de trilha, que e o primeiro da lista e nao depende de criterio"),
    "criterio_insuficiente": ({"periodo": cenas.periodo(24), "linhas": 40}, {}, True,
                              "o motivo montado a partir do PAR (criterio, resultado) do proprio "
                              "criterio insuficiente"),
    "criterio_em_atencao": ({"periodo": cenas.periodo(3)}, {}, True,
                            "o mesmo par, no ramo de ressalva: criterio em atencao"),
    "fonte_mudou": ({"periodo": cenas.periodo(24)}, {"inalterada": False}, True,
                    "a ressalva de fonte alterada desde a ultima atualizacao"),
    "paineis_com_erro": ({"periodo": cenas.periodo(24)}, {"com_erro": 2}, True,
                         "a ressalva de painel com erro de execucao, cuja frase tem a forma "
                         "`painel(éis)` que o dono decidiu manter"),
}


@pytest.mark.parametrize("cena", sorted(CENAS_DE_PARECER))
def test_o_parecer_sai_identico_a_ancora(cena):
    """Os motivos do parecer, um a um, contra o codigo de `d5180c8`.

    A divergencia de reproducao entra pelo caso proprio logo abaixo: a frase dela cita o titulo do
    painel e a correcao da causa, e ela tem ramos que este caso nao monta.
    """
    parametros, repro, trilha_ok, _nota = CENAS_DE_PARECER[cena]
    saida = {}
    for lado in ("ancora", "hoje"):
        ev = _modulos(lado)[0]
        criterios = _criterios(lado, **parametros)
        saida[lado] = ev._opinion(criterios, trilha_ok, cenas.reproducao(**repro))
    antigo, novo = saida["ancora"], saida["hoje"]
    for campo in CAMPOS_DO_PARECER:
        assert antigo[campo] == novo[campo], (
            f"{cena}, campo {campo!r}\n  {ancora.ANCORA}: {antigo[campo]!r}\n  agora:    {novo[campo]!r}")
    assert novo["motivos"], f"{cena}: parecer sem motivo nenhum -- a cena nao exercita nada"


@pytest.mark.parametrize("causa", ["instavel", "corte", "desatualizado", "sem_diagnostico",
                                   "causa_que_ninguem_conhece"])
def test_a_frase_de_divergencia_sai_identica_a_ancora(causa):
    """A frase curta da sintese, nas tres causas, no padrao e no codigo desconhecido.

    `sem_diagnostico` e `causa_que_ninguem_conhece` sao o MESMO ramo por dois caminhos: os dois caem
    em `desatualizado`. Ate `d5180c8` o segundo estourava `KeyError` dentro do `**` do diagnostico;
    aqui ele e construido com o diagnostico ja gravado, que e como o cofre o entrega.
    """
    saida = {}
    for lado in ("ancora", "hoje"):
        ev = _modulos(lado)[0]
        if causa == "sem_diagnostico":
            linha = {"titulo": "Painel sintetico", "codigo": "divergente"}
        elif causa == "causa_que_ninguem_conhece":
            linha = {"titulo": "Painel sintetico", "codigo": "divergente",
                     "diagnostico": {"codigo": causa, **ev.DIVERGENCE_CAUSES["desatualizado"]}}
        else:
            linha = cenas.painel_divergente(causa=causa, causas=ev.DIVERGENCE_CAUSES)
        saida[lado] = ev.divergence_text(linha)
    assert saida["ancora"] == saida["hoje"], (
        f"{causa}\n  {ancora.ANCORA}: {saida['ancora']!r}\n  agora:    {saida['hoje']!r}")
    assert saida["hoje"], f"{causa}: frase vazia -- a cena nao exercita nada"


@pytest.mark.parametrize("causa", ["instavel", "corte", "desatualizado"])
def test_as_causas_de_divergencia_saem_identicas_a_ancora(causa):
    """Os tres campos de cada causa, que o dossie GRAVA no diagnostico do painel."""
    antigo = _modulos("ancora")[0].DIVERGENCE_CAUSES[causa]
    novo = _modulos("hoje")[0].DIVERGENCE_CAUSES[causa]
    for campo in CAMPOS_DA_CAUSA:
        assert antigo[campo] == novo[campo], (
            f"{causa}, campo {campo!r}\n  {ancora.ANCORA}: {antigo[campo]!r}\n  agora:    {novo[campo]!r}")


FONTES_DA_LINHAGEM = {
    "arquivo": ({"tipo": "arquivo", "caminho": None},
                "a fonte de arquivo: o rotulo `Arquivos`, o unico texto que ela tem"),
    "cruzamento": ({"tipo": "cruzamento", "tabelas": []},
                   "a fonte de cruzamento: o mesmo rotulo, uma vez por tabela"),
    "banco_com_tipo": ({"tipo": "banco", "tabela": "vendas", "conexao": {"tipo": "postgresql"}},
                       "o rotulo `Banco <tipo>` e a consulta `Tabela <nome>`, que sao os dois textos "
                       "que uma fonte de banco tem"),
    "banco_sem_tabela": ({"tipo": "banco", "conexao": {"tipo": "mysql"}},
                         "a consulta `Tabela None`: sem `sql` e sem `tabela`, `d5180c8` interpolava "
                         "o `None` dentro da frase, e o irmao tem de interpolar o mesmo"),
    "banco_com_sql": ({"tipo": "banco", "sql": "SELECT 1", "conexao": {"tipo": "mysql"}},
                      "o SQL do analista no lugar da consulta: texto AUTORAL, que sai byte a byte"),
}


@pytest.mark.parametrize("cena", sorted(FONTES_DA_LINHAGEM))
def test_a_linhagem_sai_identica_a_ancora(cena, tmp_path):
    """O inventario das fontes, campo a campo, contra o codigo de `d5180c8`."""
    fonte, _nota = FONTES_DA_LINHAGEM[cena]
    fonte = dict(fonte)
    if fonte["tipo"] == "arquivo":
        alvo = tmp_path / "base.csv"
        alvo.write_text("a;b\n1;2\n", encoding="utf-8")
        fonte["caminho"] = str(alvo)
    antigo = _modulos("ancora")[1].lineage(fonte)
    novo = _modulos("hoje")[1].lineage(fonte)
    assert len(antigo) == len(novo), f"{cena}: {len(antigo)} fonte(s) antes e {len(novo)} agora"
    for a, b in zip(antigo, novo):
        for campo in CAMPOS_DA_FONTE:
            assert a.get(campo) == b.get(campo), (
                f"{cena}, campo {campo!r}\n  {ancora.ANCORA}: {a.get(campo)!r}\n  agora:    {b.get(campo)!r}")


CENAS_DA_TRILHA = {
    "contagens": ({"analise": "a", "linhas": 1200, "colunas": 6, "versao_dados": 1},
                  "os tres primeiros pedacos do detalhe, com numero CRU (sem agrupamento de milhar)"),
    "exportacao": ({"analise": "a", "formato": "pdf", "destino_tipo": "padrao", "versao_dados": 2},
                   "o formato (que e DADO: sigla de arquivo nao se traduz) e o destino por codigo"),
    "destino_desconhecido": ({"analise": "a", "destino_tipo": "um_destino_qualquer"},
                             "destino que `DESTINATIONS` nao conhece: o valor gravado sai cru, como "
                             "saia em `d5180c8`, em vez de estourar chave inexistente"),
    "foco": ({"analise": "a", "pontos": 3},
             "o pedaco de pontos de foco, que vem DEPOIS do formato e do destino na ordem da frase"),
    "paineis": ({"analise": "a", "quantidade": 7},
                "o pedaco de quantidade de paineis, o ultimo dos cinco campos de contagem"),
    "situacao_por_codigo": ({"analise": "a", "situacao_codigo": "apta"},
                            "a identidade de enum no detalhe, resolvida pelo codigo"),
    "decisao_por_codigo": ({"analise": "a", "decisao_codigo": "reprovado"},
                           "o OUTRO enum da trilha, sob a chave que diz de qual enum se trata"),
    "rotulo_antigo": ({"analise": "a", "situacao": "Apta com ressalvas"},
                      "entrada ANTIGA da trilha, que guarda o rotulo e nao o codigo -- a trilha e "
                      "append-only e essa leitura tem de continuar correta"),
    "rotulo_estranho": ({"analise": "a", "situacao": "UM VEREDITO QUALQUER"},
                        "rotulo gravado que nenhuma tabela reconhece: o aviso tem de sair igual"),
    "vazio": ({"analise": "a"}, "o detalhe sem pedaco nenhum, que imprime o travessao"),
    "nao_numerico": ({"analise": "a", "linhas": "muitas"},
                     "contagem que nao e numero: o prefixo `num_` de um `args` gravado so aceita "
                     "especificacao numerica, entao este ramo sai como folha ja renderizada"),
}


@pytest.mark.parametrize("cena", sorted(CENAS_DA_TRILHA))
def test_o_detalhe_da_trilha_sai_identico_a_ancora(cena):
    """O detalhe de um evento da trilha, contra o codigo de `d5180c8`."""
    detalhes, _nota = CENAS_DA_TRILHA[cena]
    antigo = _modulos("ancora")[2]._describe(dict(detalhes))
    novo = _modulos("hoje")[2]._describe(dict(detalhes))
    assert antigo == novo, f"{cena}\n  {ancora.ANCORA}: {antigo!r}\n  agora:    {novo!r}"
    assert novo, f"{cena}: detalhe vazio -- `_describe` nunca devolve vazio"


def test_os_nomes_de_evento_da_trilha_saem_identicos_a_ancora(tmp_path):
    """Os trinta e um nomes de evento, um por um, pelo caminho que o dossie usa (`events_for`)."""
    velho, novo = _modulos("ancora")[2], _modulos("hoje")[2]
    assert set(velho.EVENT_NAMES) == set(novo.EVENT_NAMES), "o conjunto de eventos mudou"
    assert len(novo.EVENT_NAMES) == 31, f"{len(novo.EVENT_NAMES)} eventos: a tabela mudou de tamanho"
    for lado, modulo in (("ancora", velho), ("hoje", novo)):
        caminho = tmp_path / f"trilha_{lado}.jsonl"
        log = modulo.AuditLog(caminho)
        for codigo in modulo.EVENT_NAMES:
            log.append(codigo, analise="a")
        log.append("um_evento_que_ninguem_declarou", analise="a")
        globals()[f"_eventos_{lado}"] = modulo.AuditLog(caminho).events_for("a")
    antigo, agora = globals()["_eventos_ancora"], globals()["_eventos_hoje"]
    assert len(antigo) == len(agora) == 32, f"{len(antigo)} e {len(agora)} evento(s) lidos"
    for a, b in zip(antigo, agora):
        assert a["evento"] == b["evento"], (
            f"evento\n  {ancora.ANCORA}: {a['evento']!r}\n  agora:    {b['evento']!r}")
        assert a["detalhe"] == b["detalhe"]
    # O ULTIMO e o codigo que nenhuma chave nomeia: ele sai CRU, como saia, e nao estoura.
    assert agora[-1]["evento"] == "um_evento_que_ninguem_declarou"


def test_toda_cena_da_grade_tem_nota_e_nenhuma_le_dado_de_disco():
    """Cada ramo diz o que exercita, e nenhuma cena vem de arquivo.

    Nota curta e ramo que ninguem sabe por que esta ali; base de arquivo seria dado fora do controle
    do teste, e a regra do projeto e dado sintetico gerado pelos proprios testes.
    """
    tabelas = {"criterio": CENAS_DE_CRITERIO, "checklist": CENAS_DE_CHECKLIST,
               "aptidao": CENAS_DE_APTIDAO, "parecer": CENAS_DE_PARECER,
               "linhagem": FONTES_DA_LINHAGEM, "trilha": CENAS_DA_TRILHA}
    for nome, tabela in sorted(tabelas.items()):
        assert tabela, f"{nome}: tabela de cenas vazia"
        for chave, valor in sorted(tabela.items()):
            assert len(valor[-1]) > 30, f"{nome}/{chave}: nota curta demais"
    for _ponto, _secundarias, nota in (*PONTOS_DOS_ACHADOS, *PONTOS_DA_BASE_CURTA):
        assert len(nota) > 30, "ponto de achado com nota curta demais"
    fonte = (RAIZ / "tests" / "cenas_do_dossie.py").read_text(encoding="utf-8")
    for forma in ("open(", "read_text", "read_bytes", "read_csv", "read_parquet", "read_json"):
        assert forma not in fonte, f"as cenas leem dado de disco por {forma!r}"


# ================================================================================================
# A COMPLETUDE DA GRADE, DERIVADA: toda chave `dossie.*` tem de ser renderizada por alguma cena.
#
# POR QUE ISTO E O INSTRUMENTO E NAO UMA LISTA DE RAMOS. "A grade cobre todos os ramos" escrito em
# prosa e a classe de afirmacao que esta serie ja viu cair cinco vezes -- a ultima dentro de um
# instrumento de teste que avisava, em comentario, que estava incompleto. Aqui o conjunto de chaves
# EXERCITADAS sai de percorrer os irmaos que as cenas produzem, e o conjunto de chaves EXISTENTES sai
# do catalogo. A diferenca e nomeada, chave por chave, e chave nova sem cena REPROVA dizendo o nome.
# ================================================================================================


def _chaves_do_irmao(valor, achadas: set) -> None:
    """Toda chave de catalogo referenciada por qualquer irmao `mensagens` dentro da estrutura."""
    if isinstance(valor, dict):
        irmao = valor.get(CAMPO_DO_IRMAO)
        if isinstance(irmao, dict):
            for spec in irmao.values():
                for item in (spec if isinstance(spec, list) else [spec]):
                    achadas |= mensagens.chaves_da_especificacao(item)
        for item in valor.values():
            _chaves_do_irmao(item, achadas)
    elif isinstance(valor, list):
        for item in valor:
            _chaves_do_irmao(item, achadas)


@pytest.fixture(scope="module")
def chaves_exercitadas(achados_dos_dois_lados, achados_da_base_curta,
                       tmp_path_factory) -> frozenset[str]:
    """As chaves `dossie.*` que as cenas desta grade de fato renderizam.

    DERIVADO, e nao declarado: a coleta percorre a estrutura que cada cena produz e le a chave de
    dentro de cada irmao. Nenhuma linha aqui NOMEIA uma chave.
    """
    achadas: set[str] = set()
    for cena, (parametros, _nota) in CENAS_DE_CRITERIO.items():
        _chaves_do_irmao(_criterios("hoje", **parametros), achadas)
    for cena, (parametros, _nota) in CENAS_DE_CHECKLIST.items():
        dossie = _dossie_do_lado("hoje", **dict(parametros))
        checklist = audit_checks.build_checklist(dossie)
        _chaves_do_irmao(checklist, achadas)
        _chaves_do_irmao(audit_checks.audit_points(checklist), achadas)
        _chaves_do_irmao(dossie["reprodutibilidade"], achadas)
    for cena, (parametros, _nota) in CENAS_DE_APTIDAO.items():
        perfil = cenas.perfil(900, cenas.COLUNAS_PADRAO)
        perfil["linhas_duplicadas"] = parametros["duplicadas"]
        _chaves_do_irmao(evidence.fitness(perfil, {"valores_anulados": parametros["anulados"]},
                                          parametros["joins"]), achadas)
    for cena, (parametros, repro, trilha_ok, _nota) in CENAS_DE_PARECER.items():
        _chaves_do_irmao(evidence._opinion(_criterios("hoje", **parametros), trilha_ok,
                                           cenas.reproducao(**repro)), achadas)
    for causa in ("instavel", "corte", "desatualizado"):
        linha = cenas.painel_divergente(causa=causa, causas=evidence.DIVERGENCE_CAUSES)
        _chaves_do_irmao(linha, achadas)
        achadas |= mensagens.chaves_da_especificacao(evidence.mensagem_de_divergencia(linha))
    pasta = tmp_path_factory.mktemp("linhagem")
    alvo = pasta / "base.csv"
    alvo.write_text("a;b\n1;2\n", encoding="utf-8")
    for cena, (fonte, _nota) in FONTES_DA_LINHAGEM.items():
        fonte = dict(fonte)
        if fonte["tipo"] == "arquivo":
            fonte["caminho"] = str(alvo)
        _chaves_do_irmao(audit_checks.lineage(fonte), achadas)
    for cena, (detalhes, _nota) in CENAS_DA_TRILHA.items():
        achadas |= mensagens.chaves_da_especificacao(audit._mensagem_do_detalhe(dict(detalhes)))
    for codigo in audit.EVENT_NAMES:
        achadas |= mensagens.chaves_da_especificacao(audit._mensagem_do_evento(codigo))
    for tipo in audit.DESTINATIONS:
        achadas |= mensagens.chaves_da_especificacao(audit._mensagem_do_destino(tipo))
    for achado in achados_dos_dois_lados["hoje"].values():
        _chaves_do_irmao(achado, achadas)
    for achado in achados_da_base_curta["hoje"].values():
        _chaves_do_irmao(achado, achadas)
    # A CONCILIACAO entra por `_situacao`, que e a unica porta das quatro situacoes de linha.
    for codigo in audit_checks.SITUACOES_DA_CONCILIACAO:
        linha: dict = {}
        audit_checks._situacao(linha, codigo)
        _chaves_do_irmao(linha, achadas)
    return frozenset(chave for chave in achadas if chave.startswith(PREFIXO))


# As chaves que NENHUMA cena desta grade renderiza, com o motivo por entrada. Vazio e o alvo.
#
# AS DUAS QUE ESTAO AQUI nascem dentro de `build_dossier`, depois do checklist pronto, e nao em
# nenhuma funcao que a grade possa chamar com cena sintetica: `build_dossier` precisa de uma `Source`
# de verdade, de `run_panel`, da conciliacao e dos cinco procedimentos de auditoria -- e isso e a
# geracao inteira, que o golden ja faz. Elas tem prova PROPRIA, por geracao dirigida, no caso
# `test_os_dois_motivos_de_parecer_que_so_build_dossier_monta`, logo abaixo: declarar sem medir seria
# carta branca, e medir aqui seria montar a geracao inteira duas vezes.
CHAVES_SEM_CENA_NA_GRADE = {
    "dossie.parecer.item_bloqueante":
        "so e montada em `build_dossier`, depois do checklist: ela cita a pergunta de um item CRITICO "
        "em nao conformidade e a evidencia dele. A grade nao monta `build_dossier` (ele exige a fonte "
        "de verdade, `run_panel` e os cinco procedimentos); a prova dela e por GERACAO DIRIGIDA, em "
        "`test_o_motivo_de_item_bloqueante_sai_pela_geracao_dirigida`, com a trilha adulterada",
    "dossie.parecer.checklist_em_atencao":
        "mesmo sitio e mesmo motivo: ela so sai quando o parecer ja era `apta` e o checklist tem item "
        "em atencao, o que e decidido depois do checklist pronto dentro de `build_dossier`. A prova "
        "dela e por GERACAO DIRIGIDA, em "
        "`test_o_motivo_de_checklist_em_atencao_sai_pela_geracao_dirigida`, com base de linhas "
        "duplicadas que poe o item de duplicatas em atencao sem derrubar nenhum criterio",
}


def test_a_grade_cobre_toda_chave_da_familia_do_dossie(chaves_exercitadas):
    """A PARTICAO E TOTAL: cada chave `dossie.*` e exercitada pela grade, ou declarada com motivo.

    Motivo esperado, se falhar: nasceu chave nova e nenhuma cena a alcanca (reprova pelo nome dela),
    ou uma chave declarada aqui passou a ser alcancavel -- e ai a declaracao sobra e tem de sair,
    porque declaracao que nao e mais verdade absolve a proxima chave com o mesmo nome.
    """
    do_catalogo = frozenset(chave for chave in mensagens.chaves() if chave.startswith(PREFIXO))
    assert do_catalogo, "o catalogo nao tem chave `dossie.*`"
    sem_cena = sorted(do_catalogo - chaves_exercitadas - set(CHAVES_SEM_CENA_NA_GRADE))
    assert not sem_cena, (
        f"{len(sem_cena)} chave(s) de `{PREFIXO}*` que nenhuma cena da grade renderiza: {sem_cena}.\n"
        "Ou escreva a cena que alcanca o ramo, ou declare em CHAVES_SEM_CENA_NA_GRADE com o motivo."
    )
    # O OUTRO SENTIDO: cena que renderiza chave que o catalogo nao tem seria chave inexistente
    # chegando ao documento do cliente como `KeyError`.
    fantasma = sorted(chaves_exercitadas - do_catalogo)
    assert not fantasma, f"a grade renderiza chave(s) fora do catalogo: {fantasma}"
    # E a declaracao nao e MORTA: chave declarada que a grade alcanca nao precisa de declaracao.
    absolvida = sorted(set(CHAVES_SEM_CENA_NA_GRADE) & chaves_exercitadas)
    assert not absolvida, (
        f"chave(s) declarada(s) sem cena que a grade AFINAL alcanca: {absolvida}. Tire a declaracao.")
    orfas = sorted(set(CHAVES_SEM_CENA_NA_GRADE) - do_catalogo)
    assert not orfas, f"declaracao(oes) para chave que nao existe no catalogo: {orfas}"
    for chave, motivo in sorted(CHAVES_SEM_CENA_NA_GRADE.items()):
        assert len(motivo) > 120, f"{chave}: motivo de ficar fora curto demais"


# ================================================================================================
# O ALCANCE DOS SITIOS, DERIVADO: quais dos seis `_criterion` e dos vinte e dois `_item` as bases do
# golden de fato exercitam.
#
# COMO A DERIVACAO E FEITA, e por que ela nao regera nada. O lado "sitios que existem" sai de `ast`
# sobre o fonte de hoje: toda chamada a `_criterio(...)` dentro de `_relevance_of_analysis` e toda
# chamada a `_item(...)` dentro de `build_checklist`, com o CODIGO que cada uma passa. O lado "o que
# as bases produzem" sai dos arquivos de golden COMMITADOS -- os seis dossies das tres bases que tem
# dossie --, procurando neles a frase que aquele codigo produz (o rotulo do criterio, a pergunta do
# item), lida do catalogo. Nenhuma geracao de documento roda aqui: o golden JA E o que as bases
# produzem, e regera-lo para responder isso custaria minutos e mediria a mesma coisa.
#
# E A LISTA NUNCA E ESCRITA A MAO. "Lista a mao apresentada como enumeracao completa" e a classe mais
# repetida desta serie; aqui o conjunto dos sitios vem do FONTE e o dos alcancados vem do ARTEFATO, e
# sitio novo que nao caia em nenhuma das duas colunas REPROVA dizendo o nome dele.
# ================================================================================================

def _goldens_de_dossie() -> list[str]:
    """Os entregaveis do golden que sao dossie, derivados do proprio golden."""
    achados = [nome for nome in golden.entregaveis_do_golden() if "-dossie" in nome]
    assert len(achados) == 6, (
        f"{len(achados)} golden(s) de dossie: eram 6 (tres bases x dois formatos). Base nova com "
        "dossie, ou base que perdeu o dossie, muda o alcance medido abaixo."
    )
    return sorted(achados)


@lru_cache(maxsize=1)
def _texto_dos_goldens_de_dossie() -> frozenset[str]:
    """Todo item de texto dos seis dossies do golden, sem o prefixo de parte."""
    achados: set[str] = set()
    for nome in _goldens_de_dossie():
        for linha in golden.ler(nome):
            achados.add(linha.partition("\t")[2])
    assert len(achados) > 500, f"so {len(achados)} item(ns) de texto nos seis dossies: leitura suspeita"
    return frozenset(achados)


def _codigos_dos_sitios(caminho: Path, funcao_dona: str, chamada: str, posicao: int,
                        campo: str = "") -> list[str]:
    """Os codigos passados a `chamada` dentro de `funcao_dona`, na ordem do fonte. Derivado por `ast`.

    `posicao` e o indice do argumento que carrega o codigo. O argumento tem de ser LITERAL: codigo
    montado em tempo de execucao sairia da derivacao em silencio, e e por isso que a asercao abaixo
    reprova em vez de ignorar.
    """
    arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
    donas = [no for no in ast.walk(arvore)
             if isinstance(no, ast.FunctionDef) and no.name == funcao_dona]
    assert len(donas) == 1, f"{caminho.name}: {len(donas)} funcao(oes) chamada(s) {funcao_dona!r}"
    codigos = []
    for no in ast.walk(donas[0]):
        if not (isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id == chamada):
            continue
        if campo:
            # Um SITIO, e nao uma chave: so a chamada que monta o campo identificador conta.
            seguinte = no.args[posicao + 1] if len(no.args) > posicao + 1 else None
            if not (isinstance(seguinte, ast.Constant) and seguinte.value == campo):
                continue
        argumento = no.args[posicao] if len(no.args) > posicao else None
        assert isinstance(argumento, ast.Constant) and isinstance(argumento.value, str), (
            f"{caminho.name}:{no.lineno}: o argumento {posicao} de `{chamada}` nao e literal. "
            "Codigo montado em tempo de execucao sai da derivacao de alcance em silencio."
        )
        codigos.append(argumento.value)
    assert codigos, (
        f"{caminho.name}: nenhuma chamada a `{chamada}` dentro de `{funcao_dona}`. O CANARIO: "
        "varredura que nao acha sitio nenhum compararia conjunto vazio com conjunto vazio e passaria "
        "verde sobre nada."
    )
    return codigos


# O CAMPO que identifica um SITIO de criterio. Cada criterio monta tres chaves (`criterio`,
# `resultado`, `porque`) e uma delas tem de ser a contada: contar as tres daria dezenove "sitios"
# para seis criterios, e o alcance passaria a medir chaves e nao sitios.
CAMPO_QUE_IDENTIFICA_O_CRITERIO = "criterio"


def sitios_de_criterio() -> list[str]:
    return _codigos_dos_sitios(PACOTE / "evidence.py", "_relevance_of_analysis", "_criterio", 0,
                               campo=CAMPO_QUE_IDENTIFICA_O_CRITERIO)


def sitios_de_item() -> list[str]:
    return _codigos_dos_sitios(PACOTE / "audit_checks.py", "build_checklist", "_item", 1)


# OS SITIOS QUE AS BASES DO GOLDEN NAO ALCANCAM, com o motivo medido por entrada e com COMO eles estao
# cobertos. Cada um e alcancado pela grade, por cena sintetica dirigida, e e isso que o fim de cada
# motivo diz: entrada sem cena seria divida sem endereco.
SITIOS_FORA_DO_GOLDEN = {
    "criterio:cobertura":
        "o criterio de cobertura do cruzamento so sai quando a analise TEM cruzamento, e as tres "
        "bases do golden que tem dossie sao todas `tipo: arquivo`. A unica base `tipo: cruzamento` do "
        "golden (a sexta) nao gera dossie, por sobreposicao declarada em `golden_documentos.BASES`. "
        "Coberto pela cena `completa` de CENAS_DE_CRITERIO, que passa `joins`",
    "item:ligacoes":
        "o item de ligacoes entre fontes so entra quando `integridade.orfaos` nao esta vazio, e isso "
        "exige cruzamento -- pelo mesmo motivo do criterio de cobertura, nenhuma base do golden com "
        "dossie tem. Coberto pela cena `completa` de CENAS_DE_CHECKLIST, com `com_orfaos` ligado",
    "item:benford":
        "o item de Benford so entra quando ha coluna monetaria com pelo menos mil valores em mais de "
        "duas ordens de grandeza; medido nas tres bases com dossie, nenhuma coluna delas e aplicavel. "
        "Coberto pela cena `completa` de CENAS_DE_CHECKLIST, com `com_benford` ligado",
}

# O ALCANCE MEDIDO, por igualdade. Sem o numero, a particao fecharia igual com uma coluna vazia.
ALCANCE_NO_GOLDEN = {"criterio": 5, "item": 20}


def test_o_alcance_dos_sitios_e_derivado_e_total():
    """Cada sitio esta no golden OU declarado fora, com motivo. Sitio novo reprova dizendo o nome.

    O QUE ESTE CASO RESPONDE, e nenhum outro responde: dos seis sitios de criterio e dos vinte e dois
    de item, QUAIS tem um entregavel comparado byte a byte por tras. Os que nao tem estao cobertos
    pela grade, que e cena dirigida -- as duas coisas juntas e que fecham, e nenhuma delas sozinha.

    Motivo esperado, se falhar: nasceu sitio novo (reprova pelo codigo dele), ou um sitio declarado
    fora passou a aparecer no golden -- e ai a declaracao sobra e tem de sair.
    """
    textos = _texto_dos_goldens_de_dossie()
    medido = {"criterio": {}, "item": {}}
    for familia, codigos, molde in (("criterio", sitios_de_criterio(), "dossie.criterio.{}.criterio"),
                                    ("item", sitios_de_item(), "dossie.checklist.{}.pergunta")):
        for codigo in codigos:
            medido[familia][codigo] = mensagens.t(molde.format(codigo)) in textos
    assert len(medido["criterio"]) == 6, f"sitios de criterio: {sorted(medido['criterio'])}"
    assert len(medido["item"]) == 22, f"sitios de item: {sorted(medido['item'])}"
    fora = sorted(f"{familia}:{codigo}" for familia, achados in medido.items()
                  for codigo, no_golden in achados.items() if not no_golden)
    assert fora == sorted(SITIOS_FORA_DO_GOLDEN), (
        "o alcance das bases do golden mudou.\n"
        f"  medido fora do golden: {fora}\n"
        f"  declarado fora:        {sorted(SITIOS_FORA_DO_GOLDEN)}\n"
        "Sitio que saiu do golden precisa de motivo escrito; sitio que entrou nele nao precisa mais "
        "da declaracao, e declaracao que nao e mais verdade absolve o proximo sitio."
    )
    for chave, motivo in sorted(SITIOS_FORA_DO_GOLDEN.items()):
        assert len(motivo) > 150, f"{chave}: motivo curto demais"
    alcancados = {familia: sum(1 for valor in achados.values() if valor)
                  for familia, achados in medido.items()}
    assert alcancados == ALCANCE_NO_GOLDEN, (
        f"o alcance medido e {alcancados} e o declarado e {ALCANCE_NO_GOLDEN}")


def test_a_derivacao_de_alcance_acha_o_sitio_que_sumiu_do_golden():
    """CONTROLE POSITIVO: com a frase fora do universo, a derivacao tem de ACUSAR o sitio.

    Sem este caso, o de cima poderia estar verde por a derivacao achar tudo (ou nada): comparar dois
    conjuntos vazios passa com uma varredura quebrada, com uma que devolve sempre vazio e ate com uma
    que nao le nada.
    """
    textos = _texto_dos_goldens_de_dossie()
    alcancados = [c for c in sitios_de_item()
                  if mensagens.t(f"dossie.checklist.{c}.pergunta") in textos]
    assert alcancados, "nenhum item do checklist aparece nos seis dossies: a leitura nao esta lendo"
    frase = mensagens.t(f"dossie.checklist.{alcancados[0]}.pergunta")
    furado = frozenset(texto for texto in textos if texto != frase)
    assert frase not in furado and len(furado) == len(textos) - 1, (
        "a cena sintetica nao removeu exatamente uma frase do universo")
    # E o controle do outro lado: a frase de um sitio DECLARADO fora nao esta mesmo no golden.
    for chave in SITIOS_FORA_DO_GOLDEN:
        familia, _, fora = chave.partition(":")
        molde = ("dossie.criterio.{}.criterio" if familia == "criterio"
                 else "dossie.checklist.{}.pergunta")
        assert mensagens.t(molde.format(fora)) not in textos, (
            f"{chave} esta declarado fora do golden e a frase dele APARECE nos seis dossies")


def test_o_coletor_de_chaves_reprova_quando_nao_acha_folha(chaves_exercitadas):
    """O CANARIO DO COLETOR: estrutura sem irmao nenhum devolve VAZIO, e vazio nao passa por coberto.

    Gerador de cena que nao acha folha tem de ABORTAR ALTO, nunca passar vazio. Aqui o "abortar alto"
    e a asercao de cobertura reprovar nomeando TODAS as chaves -- e e isso que este caso mede, com uma
    estrutura que imita a de um dossie ANTIGO (os mesmos campos, sem o irmao `mensagens`).
    """
    sem_irmao = {"criterios_analise": [{"criterio": "Volume de dados", "resultado": "1.200 registros",
                                        "porque": "Porque sim.", "avaliacao": "Adequado",
                                        "codigo": "adequado"}],
                 "checklist": [{"area": "Escopo", "pergunta": "Pergunta?", "evidencia": "Evidencia.",
                                "risco": "", "recomendacao": "", "status": "Conforme",
                                "codigo": "conforme", "secao": "3"}]}
    achadas: set[str] = set()
    _chaves_do_irmao(sem_irmao, achadas)
    assert achadas == set(), (
        f"o coletor achou chave numa estrutura SEM irmao nenhum: {sorted(achadas)}. Ele estaria "
        "derivando a chave de outro lugar que nao o irmao, e a cobertura mediria o proprio coletor."
    )
    # E O CONTROLE DO OUTRO LADO, para "nao achou nada" nao ser o comportamento normal dele.
    assert len(chaves_exercitadas) > 200, (
        f"o coletor achou so {len(chaves_exercitadas)} chave(s) na arvore de hoje: ou os irmaos nao "
        "estao sendo gravados, ou o coletor parou de descer na estrutura"
    )


# ================================================================================================
# AS DUAS CARACTERIZACOES, MEDIDAS -- e cada uma com o controle que prova que a medida enxerga.
# ================================================================================================

# Os operadores que fazem de uma comparacao uma DECISAO. `in` e `not in` entram porque decidir por
# pertencimento a um conjunto de rotulos e a mesma porta com outra aparencia.
OPERADORES_DE_DECISAO = (ast.Eq, ast.NotEq, ast.In, ast.NotIn)

ARQUIVOS_QUE_DECIDEM = ("evidence.py", "audit_checks.py", "audit.py")


def _decisoes_por_rotulo(fonte: str, arquivo: str, rotulos: frozenset[str]) -> list[str]:
    """Toda comparacao com um literal que E TEXTO DE CATALOGO desta superficie, com arquivo e linha.

    PELO VALOR E NAO PELO NOME, e essa e a exigencia: uma varredura que procurasse a palavra
    `"Reprodutibilidade"` escrita no teste seria uma copia do defeito dentro da guarda, e nao acharia
    o TERCEIRO sitio no dia em que ele aparecer com outra frase. Aqui o conjunto de rotulos vem do
    CATALOGO -- toda frase que esta superficie passou a resolver por chave --, e a varredura pergunta
    se alguma DECISAO do produto ainda compara contra uma dessas frases.
    """
    arvore = ast.parse(fonte, filename=arquivo)
    achados = []
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Compare):
            continue
        if not any(isinstance(operador, OPERADORES_DE_DECISAO) for operador in no.ops):
            continue
        for lado in (no.left, *no.comparators):
            if isinstance(lado, ast.Constant) and lado.value in rotulos:
                achados.append(f"{arquivo}:{no.lineno} compara com {lado.value!r}")
    return sorted(achados)


# Onde a ancora escreve ROTULO DE EXIBICAO (nunca codigo), por funcao e por posicao do argumento.
# Area de item, criterio de relevancia e situacao de linha de conciliacao: os tres sao texto que o
# documento imprime, e os tres eram comparados por alguma decisao do produto.
ROTULOS_NA_ANCORA = (
    ("audit_checks.py", "_item", 0),
    ("evidence.py", "_criterion", 0),
)
# E o quarto: as situacoes da conciliacao, que a ancora escreve direto em `row["status"]`, sem
# funcao construtora. Elas sao lidas pelo mesmo criterio -- literal de dentro de `reconcile` que
# comeca em maiuscula --, e nao por lista.
FUNCAO_DA_CONCILIACAO = ("audit_checks.py", "reconcile")


@lru_cache(maxsize=1)
def _rotulos_da_familia() -> frozenset[str]:
    """Os ROTULOS DE EXIBICAO que esta PR tirou do sitio, LIDOS DO FONTE DA ANCORA.

    DO FONTE DA ANCORA E NAO DO CATALOGO DE HOJE, e a escolha tem motivo: este arquivo e o PRIMEIRO
    COMMIT da PR e tem de medir nos DOIS estados. Antes da migracao o catalogo nao tem a familia
    `dossie.*`, e derivar o universo dela faria a varredura ficar VAZIA justamente no commit em que
    ela precisa achar as decisoes por rotulo -- `[] == []`, verde sobre nada. O fonte da ancora tem as
    frases nos dois estados, porque ele e o mesmo fonte nos dois.

    E SO ROTULO, NUNCA CODIGO: o que entra sao os argumentos de POSICAO DE ROTULO das construtoras
    (a area de um item, o criterio de relevancia) e os literais em maiuscula de `reconcile`. Codigo
    (`conforme`, `adequado`) fica de fora de proposito -- decidir por codigo e o que esta PR faz, e
    uma varredura que o acusasse estaria proibindo o conserto.
    """
    achados: set[str] = set()
    for arquivo, funcao, posicao in ROTULOS_NA_ANCORA:
        arvore = ast.parse(ancora.blob(f"{ancora.PASTA_NO_REPOSITORIO}/{arquivo}").decode("utf-8"))
        for no in ast.walk(arvore):
            if not (isinstance(no, ast.Call) and isinstance(no.func, ast.Name)
                    and no.func.id == funcao and len(no.args) > posicao):
                continue
            alvo = no.args[posicao]
            if isinstance(alvo, ast.Constant) and isinstance(alvo.value, str):
                achados.add(alvo.value)
    arquivo, funcao = FUNCAO_DA_CONCILIACAO
    arvore = ast.parse(ancora.blob(f"{ancora.PASTA_NO_REPOSITORIO}/{arquivo}").decode("utf-8"))
    dona = next(no for no in ast.walk(arvore)
                if isinstance(no, ast.FunctionDef) and no.name == funcao)
    achados |= {no.value for no in ast.walk(dona)
                if isinstance(no, ast.Constant) and isinstance(no.value, str)
                and no.value[:1].isupper() and " " not in no.value[:1]}
    assert len(achados) > 15, (
        f"a leitura do fonte da ancora achou {len(achados)} rotulo(s): ela QUEBROU, e a varredura "
        "abaixo compararia conjunto vazio com conjunto vazio")
    return frozenset(achados)


def test_nenhuma_decisao_do_produto_compara_rotulo_em_portugues():
    """A CARACTERIZACAO INVERTIDA: as decisoes passaram a comparar CODIGO, e nao texto.

    EM `d5180c8` ERAM DUAS, e este caso as mede nos dois heads: na ancora a varredura TEM de achar as
    duas (e esse e o controle positivo, sem o qual "nao achei nada" seria tambem o resultado de uma
    varredura quebrada), e na arvore de hoje TEM de achar zero.

    Motivo esperado, se falhar: alguem voltou a decidir por rotulo -- e no dia em que a superficie
    sair em ingles, aquela comparacao muda de resultado sem nada ficar vermelho, so no idioma
    traduzido.
    """
    rotulos = _rotulos_da_familia()
    da_ancora = []
    for arquivo in ARQUIVOS_QUE_DECIDEM:
        fonte = ancora.blob(f"{ancora.PASTA_NO_REPOSITORIO}/{arquivo}").decode("utf-8")
        da_ancora += _decisoes_por_rotulo(fonte, arquivo, rotulos)
    assert len(da_ancora) == DECISOES_POR_ROTULO_NA_ANCORA, (
        f"em {ancora.ANCORA} a varredura achou {len(da_ancora)} decisao(oes) por rotulo e estao "
        f"declaradas {DECISOES_POR_ROTULO_NA_ANCORA}: {da_ancora}"
    )
    de_hoje = []
    for arquivo in ARQUIVOS_QUE_DECIDEM:
        de_hoje += _decisoes_por_rotulo((PACOTE / arquivo).read_text(encoding="utf-8"),
                                        arquivo, rotulos)
    assert de_hoje == [], (
        "decisao do produto comparando texto que o catalogo resolve:\n  " + "\n  ".join(de_hoje)
        + "\n\nCompare o CODIGO. Veja `evidence._codigo_do_criterio` e `audit_checks.codigo_da_area`."
    )
    assert DECISAO_POR_ROTULO is False, (
        "a caracterizacao ainda diz que o produto decide por rotulo, e a varredura mediu que nao")


# Quantas decisoes por rotulo `d5180c8` tinha. TRES, MEDIDAS -- e o plano desta PR previa duas.
#
# A TERCEIRA FOI ACHADA POR ESTA PROPRIA VARREDURA, e e a mais cara das tres: `reconcile` contava as
# colunas divergentes com `r["status"] == "Divergente"`, e esse numero decide DOIS itens criticos do
# checklist ("Os totais de controle fecham?" e, por tabela, o parecer). As outras duas (o criterio de
# reprodutibilidade em `_opinion` e a area de reproducao em `build_dossier`) estavam no plano.
#
# Numero previsto que nao reproduz vira numero medido: tres, com o endereco de cada uma na mensagem
# de falha.
DECISOES_POR_ROTULO_NA_ANCORA = 3


def test_o_codigo_lido_de_volta_da_chave_bate_com_o_que_o_sitio_escreve():
    """As duas leituras ao contrario (`codigo_da_area`, `_codigo_do_criterio`) por COMPORTAMENTO.

    POR QUE ESTE CASO EXISTE. As chaves sao montadas com o prefixo LITERAL dentro da f-string (o unico
    jeito de a derivacao por `ast` do inventario as enxergar) e sao RECORTADAS usando uma constante de
    modulo. Sao dois lugares que precisam concordar sobre o mesmo prefixo, e aqui a concordancia e
    afirmada pelo que o produto faz -- nunca por comparar as duas strings, que seria a mesma copia
    conferida contra ela mesma.
    """
    itens = audit_checks.build_checklist(_dossie_do_lado("hoje"))
    areas = [audit_checks.codigo_da_area(item) for item in itens]
    assert "" not in areas, (
        f"item(ns) de checklist cuja area nao resolve para codigo nenhum: {areas}. O prefixo que "
        "`codigo_da_area` recorta deixou de bater com o que `_item` escreve.")
    assert set(areas) == set(_codigos_dos_sitios(PACOTE / "audit_checks.py", "build_checklist",
                                                 "_item", 0)), (
        "as areas lidas de volta nao sao as mesmas que o fonte escreve")
    criterios = _criterios("hoje", periodo=cenas.periodo(24), joins=[{"taxa": 0.9}])
    codigos = [evidence._codigo_do_criterio(criterio) for criterio in criterios]
    assert codigos == sitios_de_criterio(), (
        f"os codigos de criterio lidos de volta ({codigos}) nao sao os do fonte ({sitios_de_criterio()})")


def test_todo_campo_de_texto_gravado_tem_irmao_e_a_ancora_nao_tem_nenhum():
    """A CARACTERIZACAO INVERTIDA: o dossie passou a gravar o par `{chave, args}` ao lado do texto.

    Os DOIS lados sao medidos pela MESMA varredura: a estrutura da ancora nao pode ter irmao nenhum (e
    por isso a porta de tras de `audit_report` tem de existir), e a de hoje tem de ter em todo sitio
    que esta PR nomeia.
    """
    def irmaos(valor, achados: list) -> None:
        if isinstance(valor, dict):
            if CAMPO_DO_IRMAO in valor:
                achados.append(sorted(valor[CAMPO_DO_IRMAO]))
            for item in valor.values():
                irmaos(item, achados)
        elif isinstance(valor, list):
            for item in valor:
                irmaos(item, achados)

    for lado, esperado in (("ancora", False), ("hoje", True)):
        ev, ac, _au = _modulos(lado)
        estrutura = {
            "criterios_analise": _criterios(lado, periodo=cenas.periodo(24), joins=[{"taxa": 0.9}]),
            "checklist": ac.build_checklist(_dossie_do_lado(lado)),
            "aptidao": ev.fitness(cenas.perfil(900, cenas.COLUNAS_PADRAO), {"valores_anulados": 3}, []),
        }
        achados: list = []
        irmaos(estrutura, achados)
        if esperado:
            assert achados, "a arvore de hoje nao grava irmao nenhum"
            assert IRMAO_NO_DOSSIE is True, "a caracterizacao ainda diz que nao ha irmao"
        else:
            assert achados == [], (
                f"{ancora.ANCORA} ja grava irmao: {achados}. Ou a ancora esta errada, ou esta PR nao "
                "e a que poe o irmao -- e a porta de tras de `audit_report` nao teria por que existir")


# ================================================================================================
# O SELO: dossie gravado em `d5180c8` continua verificando, e NAO e regerado.
#
# ESTE E O EIXO PROPRIO DA PR, e ele e sobre o que NAO acontece. `hash_do_dossie` cobre os bytes
# GRAVADOS, antes da normalizacao; os irmaos entram DENTRO desses bytes, entao o selo de um dossie
# NOVO muda de forma. Dossie ANTIGO nao e tocado: nenhum caminho do produto reescreve o arquivo dele
# para lhe dar o irmao, porque gerar dossie novo e ATO DO AUDITOR e nao efeito de subir de versao.
# ================================================================================================


@pytest.fixture(scope="module")
def dossie_da_ancora(tmp_path_factory):
    """Uma analise com dossie GERADA PELO CODIGO DE `d5180c8`, com o cofre no disco.

    Gerada pelo caminho do produto daquele commit -- `Service.create` mais `generate_dossier` --, e
    nao montada a mao: o que esta PR precisa provar e sobre o arquivo que um cliente TEM no cofre, e
    arquivo montado a mao nao e esse arquivo.
    """
    ancora.pacote()
    import importlib

    servico_antigo = importlib.import_module(f"{ancora.PACOTE}.service")
    cofre_antigo = importlib.import_module(f"{ancora.PACOTE}.vault")
    pasta = tmp_path_factory.mktemp("dossie-da-ancora")
    base = pasta / "base.csv"
    base.write_text(cenas.csv_de_vendas(), encoding="utf-8")
    service = servico_antigo.Service(pasta / "drive" / "workspace")
    service.vault = cofre_antigo.Vault.create(service.workspace, "frase-de-teste-123")
    doc = service.create("Dossie da ancora", {"tipo": "arquivo", "caminho": str(base)}, {})
    service.generate_dossier(doc["id"])
    # O COFRE E CIFRADO: o dossie vive em `cifrado/auditorias/<id>.bin`, e nao em JSON aberto. O teste
    # le o CONTEUDO por `Vault.read_json` (o caminho do produto) e os BYTES pelo arquivo, porque as
    # duas perguntas sao diferentes -- "o selo confere?" e sobre o conteudo, "foi reescrito?" e sobre
    # o arquivo.
    caminho = service.workspace / "cifrado" / "auditorias" / f"{doc['id']}.bin"
    assert caminho.is_file(), "o cofre da ancora nao gravou o dossie onde o teste o procura"
    return {"analise": doc["id"], "workspace": service.workspace, "arquivo": caminho,
            "gravado": service.vault.read_json(f"auditorias/{doc['id']}")}


def test_o_selo_de_um_dossie_da_ancora_continua_verificando(dossie_da_ancora):
    """O ACEITE DO SELO: o `sha256` gravado em `d5180c8` confere com o recalculado pelo codigo de hoje.

    Se esta asercao cair, toda revisao de auditor ja assinada deixou de verificar -- e e por isso que
    ela e um caso e nao uma frase no corpo da PR.
    """
    bruto = dossie_da_ancora["gravado"]
    gravado = bruto.get("sha256")
    assert gravado and len(gravado) == 64, f"o dossie da ancora saiu sem selo: {gravado!r}"
    assert evidence.hash_do_dossie(bruto) == gravado, (
        "o selo de um dossie gravado em " + ancora.ANCORA + " NAO confere mais pelo codigo de hoje. "
        "Alguma mudanca desta PR entrou no payload que o `sha256` cobre para dossie ANTIGO -- e ai "
        "toda revisao ja assinada deixou de verificar."
    )
    # E ele NAO TEM IRMAO NENHUM: e exatamente por isso que a porta de tras precisa existir.
    assert CAMPO_DO_IRMAO not in json.dumps(bruto, ensure_ascii=False), (
        "o dossie da ancora tem irmao `mensagens` dentro: a cena nao mede o que ela existe para medir")


def test_o_dossie_da_ancora_nao_e_regerado_ao_ser_lido(dossie_da_ancora):
    """GERAR DOSSIE NOVO E ATO DO AUDITOR: ler um dossie antigo nao reescreve um byte dele.

    Medido pelos BYTES do arquivo no cofre, antes e depois de `get_dossier` -- e nao por um campo
    escolhido a dedo: o que a PR promete e que o arquivo nao e tocado, e um campo so provaria sobre
    aquele campo. O `sha256` do ARQUIVO e o instrumento mais barato que cobre o arquivo inteiro.
    """
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    antes = hashlib.sha256(dossie_da_ancora["arquivo"].read_bytes()).hexdigest()
    service = Service(dossie_da_ancora["workspace"])
    service.vault = Vault.unlock(service.workspace, "frase-de-teste-123")
    lido = service.get_dossier(dossie_da_ancora["analise"])
    assert lido, "o codigo de hoje nao conseguiu ler o dossie da ancora"
    depois = hashlib.sha256(dossie_da_ancora["arquivo"].read_bytes()).hexdigest()
    assert antes == depois, (
        "ler um dossie gravado em " + ancora.ANCORA + " REESCREVEU o arquivo dele. Gerar dossie novo "
        "e ato do auditor, nunca efeito de leitura nem de upgrade de versao: o selo da revisao "
        "assinada se prende ao byte gravado."
    )
    # E o selo que o programa de hoje entrega e o MESMO que estava gravado: nada foi recalculado.
    assert lido["sha256"] == dossie_da_ancora["gravado"]["sha256"]


def test_o_documento_de_um_dossie_da_ancora_sai_pela_porta_de_tras(dossie_da_ancora, tmp_path):
    """A PORTA DE TRAS, medida no ARTEFATO: o dossie sem irmao ainda imprime o texto gravado.

    Sem ela, o auditor que abrisse um dossie antigo receberia um documento com os campos de texto
    VAZIOS -- as nove secoes montadas e sem uma frase dentro.
    """
    from safe_analytics.audit_report import blocks

    bruto = json.loads(json.dumps(dossie_da_ancora["gravado"], ensure_ascii=False))
    bruto.setdefault("parecer", {}).setdefault("checklist_codigo", {})
    saida = blocks(bruto)
    textos = [str(bloco[1]) for bloco in saida if bloco[0] in {"p", "verdict"}]
    assert textos, "o documento saiu sem paragrafo nenhum"
    # As frases GRAVADAS tem de estar la, e elas vieram do cofre e nao do catalogo.
    criterio = bruto["criterios_analise"][0]
    tabelas = [bloco[1] for bloco in saida if bloco[0] == "table"]
    celulas = {str(celula) for tabela in tabelas for linha in tabela for celula in linha}
    assert criterio["criterio"] in celulas and criterio["porque"] in celulas, (
        "o documento de um dossie SEM irmao perdeu o texto gravado do criterio: a porta de tras de "
        "`audit_report._texto` nao esta funcionando")
    item = bruto["checklist"][0]
    assert item["pergunta"] in celulas and item["evidencia"] in celulas, (
        "o documento de um dossie SEM irmao perdeu a pergunta ou a evidencia do checklist")


# ================================================================================================
# A EVIDENCIA DO ITEM DE CHECKLIST E DADO, E ISSO E DERIVADO -- nao e uma frase no corpo da PR.
#
# A DECISAO DO DONO (17/12): a `evidencia` de um item nao ganha chave, porque ela e montada A PARTIR
# DA BASE e nao tem conjunto finito de chaves. O criterio e esse, e e por `ast` que ele se mede: um
# argumento de `evidence` que INTERPOLA qualquer coisa (f-string, concatenacao, ternario, `join`) e
# montado a partir do dado; um que e CONSTANTE PURA nao e.
#
# E O QUE A MEDIDA DIZ, reportado e nao ajustado: DOIS dos vinte e dois itens tem evidencia que e
# constante pura, sem nenhum dado interpolado. Pelo criterio do proprio dono esses dois nao se
# encaixam em "montada a partir da base", e para eles a gaveta `dado` significa portugues que idioma
# nenhum alcanca. Esta PR NAO os traduz -- a instrucao foi "declare com o mesmo criterio, nao
# traduza" --, e o numero fica aqui, por igualdade, para a decisao ser do dono e nao do silencio.
# ================================================================================================

# Quantos dos vinte e dois itens tem `evidencia` CONSTANTE PURA. Medido, nao previsto.
ITENS_COM_EVIDENCIA_CONSTANTE = 2


def _argumentos_de_evidencia() -> list[tuple[int, object]]:
    """O no da arvore que cada sitio de `_item` passa como `evidence`, com a linha. Derivado por `ast`."""
    caminho = PACOTE / "audit_checks.py"
    arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
    dona = next(no for no in ast.walk(arvore)
                if isinstance(no, ast.FunctionDef) and no.name == "build_checklist")
    achados = []
    for no in ast.walk(dona):
        if isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id == "_item":
            assert len(no.args) > 3, f"audit_checks.py:{no.lineno}: `_item` sem o argumento de evidencia"
            achados.append((no.lineno, no.args[3]))
    assert achados, (
        "nenhuma chamada a `_item` com evidencia: o CANARIO. Varredura que nao acha sitio nenhum "
        "compararia zero com zero e passaria verde sobre nada."
    )
    return achados


def test_a_evidencia_de_item_de_checklist_e_dado_por_derivacao():
    """A PARTICAO DA EVIDENCIA, derivada: quantas sao montadas do dado e quantas sao constante pura.

    Motivo esperado, se falhar: nasceu item com evidencia constante (e ai o numero sobe e alguem tem
    de decidir se ele e dado mesmo), ou uma evidencia constante passou a interpolar dado.
    """
    argumentos = _argumentos_de_evidencia()
    assert len(argumentos) == 22, f"{len(argumentos)} sitio(s) de `_item`: eram 22"
    constantes = [linha for linha, no in argumentos
                  if isinstance(no, ast.Constant) and isinstance(no.value, str)]
    assert len(constantes) == ITENS_COM_EVIDENCIA_CONSTANTE, (
        f"{len(constantes)} item(ns) com evidencia CONSTANTE PURA (linhas {constantes}) e esta "
        f"declarado {ITENS_COM_EVIDENCIA_CONSTANTE}.\n"
        "Evidencia constante nao se encaixa no criterio do dono para a gaveta `dado` (`montada a "
        "partir da base`, `sem conjunto finito de chaves`): ela e prosa de catalogo que a gaveta "
        "`dado` deixa em portugues para sempre. O numero esta aqui para a decisao ser do dono."
    )
    # E O OUTRO LADO: as demais INTERPOLAM mesmo -- nenhuma e constante disfarcada de expressao.
    montadas = [(linha, no) for linha, no in argumentos
                if not (isinstance(no, ast.Constant) and isinstance(no.value, str))]
    assert len(montadas) == 22 - ITENS_COM_EVIDENCIA_CONSTANTE
    for linha, no in montadas:
        nomes = [filho for filho in ast.walk(no)
                 if isinstance(filho, (ast.Name, ast.Subscript, ast.Call, ast.Attribute))]
        assert nomes, (
            f"audit_checks.py:{linha}: a evidencia nao e constante e tambem nao le nada do dossie. "
            "Ou ela e constante escrita de outro jeito, ou a derivacao parou de descer na arvore.")


def test_nenhuma_evidencia_gravada_e_rotulo_que_a_pr_levou_ao_catalogo():
    """A OUTRA METADE: nenhuma evidencia GRAVADA coincide com um rotulo que esta PR levou ao catalogo.

    O que a gaveta `dado` promete e que aquele campo nao carrega prosa de catalogo. Se uma evidencia
    saisse igual a um valor de `dossie.*`, o inventario a classificaria como CATALOGO e a divida dela
    sumiria da conta da superficie -- sem ninguem decidir nada.
    """
    rotulos = _rotulos_da_familia()
    achados = []
    for cena, (parametros, _nota) in sorted(CENAS_DE_CHECKLIST.items()):
        for item in audit_checks.build_checklist(_dossie_do_lado("hoje", **dict(parametros))):
            if item["evidencia"] in rotulos:
                achados.append(f"{cena}: {item['pergunta']!r} -> {item['evidencia']!r}")
    assert not achados, (
        "evidencia gravada que e texto do catalogo do dossie:\n  " + "\n  ".join(achados))


# ================================================================================================
# OS DOIS MOTIVOS DE PARECER QUE SO `build_dossier` MONTA.
#
# Eles nao tem cena na grade (veja `CHAVES_SEM_CENA_NA_GRADE`) porque nascem DEPOIS do checklist,
# dentro de `build_dossier` -- que exige a fonte de verdade, `run_panel`, a conciliacao e os cinco
# procedimentos de auditoria. Entao a prova deles e por GERACAO DIRIGIDA: uma analise sintetica
# pequena, pelo caminho do produto, com a cena montada para o motivo sair.
# ================================================================================================


def _analise_com_dossie(pasta: Path, csv: str, nome: str = "Cena dirigida"):
    """Uma analise com dossie, pelo caminho do produto de HOJE. Devolve `(service, id)`."""
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    base = pasta / "base.csv"
    base.write_text(csv, encoding="utf-8")
    service = Service(pasta / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    doc = service.create(nome, {"tipo": "arquivo", "caminho": str(base)}, {})
    service.generate_dossier(doc["id"])
    return service, doc["id"]


def test_o_motivo_de_item_bloqueante_sai_pela_geracao_dirigida(tmp_path):
    """`dossie.parecer.item_bloqueante`, provada no caminho que a monta.

    A CENA: a trilha de auditoria e ADULTERADA depois da primeira geracao, entao `verify()` devolve
    falso e o item critico de governanca fica `nao_conforme` -- que e a condicao exata do motivo
    bloqueante. A frase dele cita a pergunta do item (por chave) e a evidencia (que e DADO).
    """
    service, analise = _analise_com_dossie(tmp_path, cenas.csv_de_vendas())
    caminho = Path(service.audit.path)
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    assert len(linhas) > 1, "a trilha sintetica saiu sem evento nenhum"
    adulterada = json.loads(linhas[0])
    adulterada["detalhes"] = {**adulterada.get("detalhes", {}), "adulterado": True}
    caminho.write_text("\n".join([json.dumps(adulterada, ensure_ascii=False), *linhas[1:]]) + "\n",
                       encoding="utf-8")
    assert service.audit.verify()[0] is False, "a adulteracao nao quebrou a cadeia de hash"
    dossie = service.generate_dossier(analise)
    parecer = dossie["parecer"]
    assert parecer["codigo"] == "nao_apta", f"o parecer saiu {parecer['codigo']!r}, e a cena pede nao apta"
    chaves = set()
    for spec in (parecer.get(CAMPO_DO_IRMAO) or {}).get("motivos", []):
        chaves |= mensagens.chaves_da_especificacao(spec)
    assert "dossie.parecer.item_bloqueante" in chaves, (
        f"a cena nao produziu o motivo bloqueante. Chaves no parecer: {sorted(chaves)}")
    # E o texto GRAVADO e o renderizado do irmao, byte a byte -- a porta de tras e o irmao concordam.
    for texto, spec in zip(parecer["motivos"], parecer[CAMPO_DO_IRMAO]["motivos"]):
        assert texto == mensagens.render(spec, mensagens.IDIOMA_PADRAO)


def test_o_motivo_de_checklist_em_atencao_sai_pela_geracao_dirigida(tmp_path):
    """`dossie.parecer.checklist_em_atencao`, provada no caminho que a monta.

    A CENA: uma base com LINHAS DUPLICADAS exatas e sem nenhum criterio em atencao -- o item de
    duplicatas do checklist fica em `atencao`, o parecer continua `apta` ate ali, e e exatamente essa
    combinacao que troca o parecer por `apta_com_ressalvas` citando a contagem de itens em atencao.
    """
    service, analise = _analise_com_dossie(tmp_path, cenas.csv_com_duplicatas())
    dossie = service.generate_dossier(analise)
    parecer = dossie["parecer"]
    chaves = set()
    for spec in (parecer.get(CAMPO_DO_IRMAO) or {}).get("motivos", []):
        chaves |= mensagens.chaves_da_especificacao(spec)
    assert "dossie.parecer.checklist_em_atencao" in chaves, (
        f"a cena nao produziu o motivo de checklist em atencao. Parecer {parecer['codigo']!r}, "
        f"motivos {parecer['motivos']}, chaves {sorted(chaves)}")
    for texto, spec in zip(parecer["motivos"], parecer[CAMPO_DO_IRMAO]["motivos"]):
        assert texto == mensagens.render(spec, mensagens.IDIOMA_PADRAO)
# ================================================================================================
# O BURACO QUE A E3a ABRIU NA DERIVACAO POR SUPERFICIE, E QUE A E2a FECHOU
#
# O ACHADO, medido pela E3a: `inventario_de_texto.chaves_da_superficie` descobria quais chaves
# pertencem a uma superficie lendo os ARQUIVOS DECLARADOS no pino dela -- e o pino e a tabela da PROSA
# PENDENTE. Um modulo que TERMINA a migracao fica com prosa zero, e ai ele nao pode continuar na
# tabela: o instrumento reprova pino de tamanho zero (`prosa > 0`) e reprova pino para arquivo sem
# prosa (`orfaos`). Ele SAI da tabela -- e, com ele, as chaves dele saiam da superficie.
#
# FOI EXATAMENTE O QUE ACONTECEU COM `audit.py`: a E3a migrou os trinta e um nomes de evento, os cinco
# destinos e os sete pedacos de detalhe, o modulo ficou com prosa ZERO, a entrada dele saiu de
# `pinos_dossie.ARQUIVOS`, e as 43 chaves de `dossie.trilha.*` deixaram de ser derivadas para a
# superficie do dossie. A consequencia era concreta: `pendentes.dossie` do `en-US` declarava 180 onde
# faltavam 223, e as 43 nao caiam em superficie nenhuma -- divida existente que ninguem declarava.
#
# O FURO FECHOU NA E2a (painel HTML em ingles), e nao por previsao: ela precisou da MESMA coisa para o
# `painel.jsx`, que chegou a prosa zero na mesma semana, e nasceu com a tabela que separa as duas
# perguntas -- `ARQUIVOS` e DIVIDA e sai quando chega a zero; `ARQUIVOS_MIGRADOS` e POSSE e passa a
# importar justamente quando a divida acaba, porque e so entao que o arquivo CITA chave. Veja
# `inventario_de_texto.arquivos_migrados`.
#
# O CASO MUDOU DE FORMA JUNTO COM O FATO, e e por isso que ele continua aqui. Ele afirmava "as 43
# existem e estao FORA da derivacao"; agora afirma "as 43 existem, TEM POSSE, e contam como divida".
# As duas pontas que ele sempre teve continuam: elas existem no `pt-BR` e faltam no traduzido. O que
# saiu foi so a afirmacao do furo, no mesmo commit em que o furo deixou de existir.
# ================================================================================================

# O prefixo da familia da trilha, e quantas chaves ela tem. Medido, nao previsto.
PREFIXO_DA_TRILHA = "dossie.trilha."
CHAVES_DA_TRILHA = 43


def test_as_chaves_da_trilha_existem_tem_posse_e_contam_como_divida():
    """As 43 chaves de `dossie.trilha.*`: presentes, pendentes no traduzido, e DENTRO da derivacao.

    Motivo esperado, se falhar: a posse do `audit.py` saiu de `pinos_dossie.ARQUIVOS_MIGRADOS` (e ai
    as 43 voltam a ser divida invisivel), ou `audit.py` voltou a ter prosa pendente (e ai ele volta
    para `ARQUIVOS` e a posse vem de la), ou a E3b entrou e traduziu a familia (e ai o segundo trecho
    reprova, dizendo que sobra).
    """
    import inventario_de_texto as inv

    do_catalogo = sorted(chave for chave in mensagens.chaves()
                         if chave.startswith(PREFIXO_DA_TRILHA))
    assert len(do_catalogo) == CHAVES_DA_TRILHA, (
        f"{len(do_catalogo)} chave(s) de `{PREFIXO_DA_TRILHA}*` e estao declaradas "
        f"{CHAVES_DA_TRILHA}")
    # ELAS EXISTEM E SAO USADAS: a grade as exercita, uma por uma (veja a cobertura da familia).
    traduzido = next(idioma for idioma in mensagens.CATALOGOS if idioma != mensagens.IDIOMA_PADRAO)
    sem_traducao = [chave for chave in do_catalogo
                    if chave not in mensagens.CATALOGOS[traduzido].mensagens]
    assert sem_traducao == do_catalogo, (
        f"{traduzido} ja traduziu parte da familia da trilha: "
        f"{sorted(set(do_catalogo) - set(sem_traducao))}. Se a E3b entrou, este trecho sobra.")
    # E ELAS ESTAO DENTRO DA DERIVACAO -- que e o furo fechado.
    derivadas = inv.chaves_da_superficie("dossie")
    fora = sorted(chave for chave in do_catalogo if chave not in derivadas)
    assert fora == [], (
        f"as chaves da trilha SAIRAM da derivacao da superficie: {fora}. Elas voltaram a ser divida "
        f"que ninguem declara -- confira a posse do `audit.py` em `pinos_dossie.ARQUIVOS_MIGRADOS`.")
    # E A POSSE E NOMEADA: o modulo que as cita nao deve prosa, e por isso ela vem da tabela de posse.
    assert "audit.py" not in inv.fora_declarado(), (
        "`audit.py` voltou a ter prosa pendente. Se voltou, a posse vem de `ARQUIVOS` e esta nota "
        "precisa mudar de lugar.")
    assert inv.arquivos_migrados().get("audit.py", ("", ""))[0] == "dossie", (
        "`audit.py` nao esta declarado como migrado pela superficie do dossie: sem a posse, as 43 "
        "chaves saem da derivacao e a pendencia declarada volta a mentir.")
    # E A PENDENCIA DECLARADA AS INCLUI, derivada e nunca escrita a mao.
    pendentes = mensagens.CATALOGOS[traduzido].pendentes["dossie"]
    faltando = sorted(set(do_catalogo) - set(pendentes))
    assert faltando == [], (
        f"chave(s) da trilha fora de `pendentes.dossie`: {faltando}. A pendencia declarada estaria "
        f"menor do que a divida real, que e numero falso dentro do entregavel.")


def test_a_posse_por_arquivo_migrado_e_lida_de_verdade(monkeypatch):
    """NAO-VACUIDADE DA TABELA DE POSSE: com ela VAZIA, as 43 caem fora e a pendencia encolhe.

    POR QUE ESTE CASO EXISTE, e ele nao e zelo: "instrumento que absolve o que deveria acusar" e
    classe de defeito desta serie, e uma tabela de posse que NAO fosse lida produziria exatamente o
    mesmo verde do caso acima -- as 43 pareceriam dentro da derivacao por outro motivo qualquer, e
    ninguem saberia. Entao a tabela e medida NOS DOIS ESTADOS, na mesma execucao.

    A CENA E SINTETICA E MINIMA: `ARQUIVOS_MIGRADOS` do pino do dossie esvaziada em memoria. Nada do
    produto e tocado, e o `lru_cache` das duas derivacoes e limpo nos dois sentidos para a medida nao
    vir de resultado guardado.

    Motivo esperado, se falhar: `chaves_da_superficie` parou de somar os arquivos migrados, ou alguem
    passou a atribuir aquelas chaves por outro caminho -- e nos dois casos a tabela deixou de ser o
    que decide.
    """
    import inventario_de_texto as inv
    import pinos_dossie

    def medir() -> tuple[int, int]:
        # So `arquivos_migrados` guarda resultado; `chaves_da_superficie` recalcula a cada chamada, e
        # e por isso que esvaziar uma cache so basta. O caso confere isso pela volta ao estado inicial.
        inv.arquivos_migrados.cache_clear()
        derivadas = inv.chaves_da_superficie("dossie")
        da_trilha = sum(1 for chave in derivadas if chave.startswith(PREFIXO_DA_TRILHA))
        return len(derivadas), da_trilha

    com_posse = medir()
    monkeypatch.setattr(pinos_dossie, "ARQUIVOS_MIGRADOS", {})
    sem_posse = medir()
    monkeypatch.undo()
    inv.arquivos_migrados.cache_clear()
    de_volta = medir()

    assert com_posse[1] == CHAVES_DA_TRILHA, (
        f"com a posse declarada, so {com_posse[1]} das {CHAVES_DA_TRILHA} chaves da trilha entram na "
        f"derivacao")
    assert sem_posse[1] == 0, (
        f"com `ARQUIVOS_MIGRADOS` VAZIA, {sem_posse[1]} chave(s) da trilha continuaram na derivacao. "
        f"A tabela nao esta sendo lida: o verde do caso acima nao vem dela.")
    assert sem_posse[0] == com_posse[0] - CHAVES_DA_TRILHA, (
        f"a derivacao encolheu {com_posse[0] - sem_posse[0]} chave(s) com a tabela vazia, e as chaves "
        f"da trilha sao {CHAVES_DA_TRILHA}: ou sobra atribuicao por outro caminho, ou falta.")
    assert de_volta == com_posse, (
        "a medida nao voltou ao estado inicial depois de desfazer a cena: ha resultado guardado "
        "atravessando a cena, e ai os dois estados nao foram medidos de verdade")
