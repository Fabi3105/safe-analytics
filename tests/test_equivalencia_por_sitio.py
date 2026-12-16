"""Equivalencia POR SITIO contra a forma antiga DAQUELE sitio, e nao contra a forma da chamada nova.

POR QUE ESTE ARQUIVO EXISTE, e e a causa raiz que a auditoria da PR #11 nomeou.

A versao anterior da prova mapeava "forma fora do alcance do golden" para "caso unitario direto" por
`COBERTURA_DIRETA`, uma tabela de chaves `(casas, milhar, minimo)` lidas da CHAMADA NOVA. Um sitio
que em `27d43df` NAO agrupava milhar, mas cuja chamada nova agrupa, caia em `(casas, True, None)` e
era dado como coberto por um teste que prova equivalencia com `f"{v:,.Nf}"` -- isto e, com a forma que
AGRUPA. A tabela pinada de `formato_sitios.py` entao registrava `milhar='sim'` naquele sitio,
congelando o comportamento NOVO como se fosse o antigo.

O instrumento construido para pegar essa classe de mudanca registrou a mudanca como intencional. Tres
sitios mudaram o portugues entregue por baixo dele, dois reproduzidos no `.docx` E no PDF:

    report._change_cell          +14878,1%  ->  +14.878,1%   ("Faturamento no periodo", "Ticket medio")
    report._evidence_line        3719,733   ->  3.719,733    (tamanho de efeito da investigacao)
    acompanhamento.build_alerts  +14900,0%  ->  +14.900,0%   (alerta de variacao, para na tela)

A CORRECAO DE DESENHO: a unidade da prova deixa de ser a FORMA e passa a ser o SITIO. Para cada sitio
convertido, a expressao exata de `27d43df` fica ao lado, e as duas rodam sobre a mesma grade.

A PARTICAO, medida: 35 sitios derivados = 25 com caso + 10 declarados sem caso (4 cobertos pelo golden,
4 pelo teste de convencao de CSV byte a byte, 2 SEM COBERTURA por pararem antes do artefato). A bateria
de mutacao por destino -- fora do repositorio, descrita no relatorio -- mediu 33 dos 35 pegos e os 2
sobrevivendo exatamente como declarado.

E CINCO DESTES CASOS NASCERAM DA PROPRIA BATERIA, depois de ela medir que a declaracao anterior deles
nao se sustentava: `report._credit_lines` (o `atual` reimplementava a chamada em vez de invocar o
produto -- o defeito deste arquivo, dentro dele), `exportacao._readme` e `jornada.sql_bundle` (a classe
`CASO_IRMAO`, que prova a expressao e nao o valor, e que por isso foi REMOVIDA), `evidence._result` (a
ressalva de amostra nao aparece em nenhum entregavel, entao "coberto pelo golden" era falso) e
`audit_checks.robustness` (o golden cobre o ramo de GRUPO; o de CORRELACAO nao aparece em entregavel
nenhum).

E `atual` INVOCA O PRODUTO DE VERDADE, nao uma reimplementacao da chamada nova. Essa escolha e o que
faz o caso pegar as duas classes de mudanca de uma vez:

  - mudanca de FORMA (ligar agrupamento, trocar casas)  -> o texto diverge da forma antiga;
  - mudanca de VALOR (`+ 1` no argumento, `* 1000`)     -> o texto tambem diverge.

A auditoria mediu que, com a prova por forma, mudar o VALOR que o cliente le sobrevivia em 14 de 21
sitios mutados. Reimplementar a chamada nova aqui reproduziria esse furo: as duas reimplementacoes
andariam juntas e a mutacao passaria. Invocar o produto fecha o furo.

PISO DE CEGUEIRA DA GRADE, e ele e especifico desta classe de defeito. As divergencias de milhar so
comecam em `|v| >= 999,95`, porque abaixo disso o agrupamento nem aparece -- `f"{999.94:.1f}"` e
`999,9` nas duas formas. Grade que so exercita valor pequeno concorda com tudo. Entao, para todo
sitio cuja forma antiga NAO agrupava, o teste exige que a grade contenha ao menos um valor em que
ligar o agrupamento MUDARIA o texto. Isso e sensibilidade medida, nao valor grande por coincidencia.

DOIS SITIOS DIVERGEM DE PROPOSITO, e estao declarados como tal com o antes e o depois: em
`evidence.DIVERGENCE_CAUSES['corte']` e em `ficha.multiplicity_note`, a forma antiga trocava a
pontuacao da ORACAO INTEIRA (um `.replace(".", ",")` e um `.replace(",", ".")` sem contagem), e o
texto novo e o certo. Reverter seria reintroduzir frase quebrada no dossie. Divergencia intencional
que nao estivesse declarada aqui seria indistinguivel de regressao.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, NamedTuple

import pytest

from safe_analytics import (acompanhamento, audit_checks, audit_report, capacidade, evidence,
                            exportacao, ficha,
                            formato, insights, jornada, mensagens, negocio, nivel, perguntas, report)
from safe_analytics.analysis import MAX_ROWS

# ------------------------------------------------------------------------------------------------
# A GRADE. Os valores que importam para esta classe de defeito, e nao uma lista bonita.
#
# `999.94` e `999.95` sao o par que define o limiar: o segundo arredonda para `1000,0` com uma casa, e
# e ai que o agrupamento aparece. `14878.1` e `3719.732925030531` sao os numeros que a auditoria
# reproduziu no relatorio entregue. `-0.0` esta aqui porque o sinal e montado a mao em dois sitios.
# ------------------------------------------------------------------------------------------------
GRADE = (0.0, -0.0, 0.5, 1.5, 42.3, 99.99, 999.94, 999.95, 1000.0, 1234.56, 3719.732925030531,
         14878.1, -14878.1, 14900.0, 1e6, -1e6, 0.004, 0.125, 100.0, 2.0)
GRADE_INTEIRA = (0, 1, 999, 1000, 6000, 97905, 14878, -14878, 1000000, 42, 100, 999999)
GRADE_DE_DATA = (datetime(2026, 12, 31, 23, 45, 7), datetime(2026, 1, 2, 3, 4, 5),
                 datetime(2025, 7, 15, 12, 0, 0))

ARTEFATO = "chega ao artefato entregue"
PARA_ANTES = "para antes do artefato"


class Sitio(NamedTuple):
    """Um sitio convertido, com a forma de `27d43df` ao lado da chamada do produto de hoje."""

    antigo: Callable
    atual: Callable
    grade: tuple
    destino: str
    nota: str
    # Quando a divergencia e INTENCIONAL, o motivo e o antes/depois ficam aqui e o caso afirma que ela
    # existe, em vez de exigir igualdade. Divergencia intencional calada e indistinguivel de regressao.
    diverge_de_proposito: str = ""
    # E quando o caso afirma DIVERGENCIA, ele deixa de pegar mudanca de VALOR: somar 1 ao numero mantem
    # a divergencia e o caso continua verde. MEDIDO pela bateria por destino, que viu
    # `ficha.multiplicity_note` sobreviver. Nesses sitios, quem pina o valor e o teste nomeado aqui, e a
    # particao exige o nome -- "o caso cobre" seria afirmacao que a propria medicao desmente.
    pino_de_valor: str = ""


# ------------------------------------------------------------------------------------------------
# AS FORMAS ANTIGAS, lidas de `27d43df`. Cada uma e a expressao exata daquele sitio, nao uma forma
# generica -- e e essa diferenca que a auditoria cobrou.
# ------------------------------------------------------------------------------------------------

def _tres_trocas(valor, casas):
    """`f"{v:,.Nf}"` mais o malabarismo de tres trocas. A forma das sete auxiliares."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _em_linha(valor, casas):
    """`f"{v:.Nf}"` sem agrupamento, mais a troca do decimal. A forma dos sitios em linha."""
    return f"{valor:.{casas}f}".replace(".", ",")


def _milhar(valor):
    """`f"{v:,}"` mais a troca do separador de milhar. A forma do inteiro."""
    return f"{valor:,}".replace(",", ".")


# ------------------------------------------------------------------------------------------------
# OS SITIOS. Chave = (arquivo, funcao que contem a chamada), igual a do inventario derivado.
# ------------------------------------------------------------------------------------------------

# As derivacoes que o produto faz ANTES de formatar. A referencia tem de aplicar as mesmas, senao ela
# compara a forma antiga de um numero com a forma nova de OUTRO numero -- e foi assim que a primeira
# versao destes tres casos acusou divergencia que nao existia (o sitio nunca ve -0.0, porque
# `change()` devolve +0.0; e `number_text` escolhe as casas pelo valor, nao pela grade).
def _movido(movido: float) -> float:
    """`acompanhamento.change(antes, depois, percent=False)` com antes=1, refeito em aritmetica pura."""
    antes, depois = 1.0, 1.0 + movido / 100
    return (depois - antes) / abs(antes) * 100


def _antigo_number_text(valor: float) -> str:
    """A forma de `27d43df` de `number_text`, com a regra de casas CALCULADA que ela tinha."""
    casas = 0 if float(valor).is_integer() and abs(valor) >= 100 else 2
    return _tres_trocas(valor, casas)


def _com_relogio(modulo, momento, chamar):
    """Invoca o produto com o `datetime` daquele modulo preso em `momento`.

    Os sitios de data chamam `formato.data_hora(datetime.now())`. Sem prender o relogio nao da para
    invocar o produto e comparar com a forma antiga sobre uma grade -- e foi por falta deste ajudante
    que o caso de `report._credit_lines` nasceu REIMPLEMENTANDO a chamada, que e exatamente o defeito
    que este arquivo existe para fechar. A bateria por destino o pegou.
    """
    from datetime import datetime as _datetime

    class _Preso(_datetime):
        @classmethod
        def now(cls, tz=None):
            return momento.replace(tzinfo=tz) if tz is not None else momento

    original = modulo.datetime
    modulo.datetime = _Preso
    try:
        return chamar()
    finally:
        modulo.datetime = original


def _conexao():
    import duckdb

    return duckdb.connect()


def _metades(coeficiente: float):
    """As duas correlacoes por metade, lidas do proprio DuckDB, como `_half_effect` as le."""
    from safe_analytics.audit_checks import _half_effect

    fonte = _correlacao_nas_metades(_conexao(), coeficiente)
    achado = {"id": "i", "tipo": "correlacao", "titulo": "t", "colunas": ["x", "y"]}
    return (_half_effect(fonte.con, achado, 0)[0], _half_effect(fonte.con, achado, 1)[0])


class _FonteMinima:
    """O que `audit_checks.robustness` precisa de uma `Source`: uma conexao com a visao `dados`.

    Montar isto e barato e fecha o unico sitio que a bateria por destino deixou descoberto: o ramo de
    CORRELACAO de `robustness`. Medido: esse ramo nao aparece em nenhum dos catorze entregaveis (os
    goldens so tem "Ordem dos grupos nas duas metades", do ramo de grupo), entao dizer que o golden o
    cobria era afirmar mais do que o medido.
    """

    def __init__(self, con):
        self.con = con


def _correlacao_nas_metades(con, coeficiente: float):
    """Uma base de duas colunas cuja correlacao por metade sai do proprio motor."""
    con.execute("CREATE OR REPLACE TABLE dados AS SELECT * FROM (VALUES " + ", ".join(
        f"({i}, {i * coeficiente + (1 if i % 2 else -1) * 0.001})" for i in range(1, 81)
    ) + ") AS t(x, y)")
    return _FonteMinima(con)


def _resultado_de_indicador(movido: float) -> dict:
    """Um resultado de painel cujo `change(anterior, recente)` da exatamente `movido` por cento."""
    return {"colunas": ["valor", "anterior", "recente"], "linhas": [[1.0, 1.0, 1.0 + movido / 100]]}


def _painel_de_alerta(movido: float):
    return ([{"id": "p", "tipo": "indicador", "titulo": "Receita", "visual": {}}],
            {"p": {"colunas": ["valor"], "linhas": [[1.0]]}},
            {"p": {"colunas": ["valor"], "linhas": [[1.0 + movido / 100]]}})


def _perfil_de_qualidade(taxa: float) -> dict:
    return {"detalhe_colunas": [{"nome": "c", "classe": "numero", "taxa_nulos": taxa, "problemas": []}]}


def _perfil_de_aptidao(completude: float) -> dict:
    return {"linhas": 1000, "linhas_duplicadas": None,
            "detalhe_colunas": [{"nome": "c", "classe": "numero", "taxa_nulos": 1 - completude,
                                 "problemas": []}]}


SITIOS: dict[tuple[str, str], Sitio] = {
    # ---- report.py
    ("src/safe_analytics/report.py", "_change_cell"): Sitio(
        # 27d43df: `amount = f"{moved:+.1f}".replace(".", ",") + ("%" ...)`
        antigo=lambda v: (lambda m: f"{m:+.1f}".replace(".", ",") + "%, "
                          + ("estável" if abs(m) < 0.05 else "melhorou" if m > 0 else "piorou")
                          + " (out a dez)")(_movido(v)),
        atual=lambda v: report._change_cell(_resultado_de_indicador(v),
                                            {"comparacao": "out a dez", "melhor": "maior"}),
        grade=GRADE, destino=ARTEFATO,
        nota="coluna 'Meses recentes' da tabela de indicadores do relatorio, nos dois formatos. O A1 "
             "da auditoria: reproduzido no .docx e no PDF pelo caminho padrao de uma base de vendas"),
    ("src/safe_analytics/report.py", "_evidence_line"): Sitio(
        # 27d43df: `f"{nome} {efeito:.3f}".replace(".", ",")` e o valor-p com a mesma forma.
        antigo=lambda v: ("Método: t · valor-p " + f"{0.082:.3f}".replace(".", ",")
                          + " · variação (%) " + f"{v:.3f}".replace(".", ",") + " · n = 960"),
        atual=lambda v: report._evidence_line(
            {"evidencia": {"teste": "t", "valor_p": 0.082, "efeito": v,
                           "efeito_nome": "variação (%)", "n": 960}}),
        grade=GRADE, destino=ARTEFATO,
        nota="linha de metodo e efeito abaixo de cada investigacao no relatorio. O A2: o efeito nao "
             "tem teto em seis tipos de pergunta (variacao em %, distancia da media geral em reais)"),
    ("src/safe_analytics/report.py", "_quality_rows"): Sitio(
        antigo=lambda v: f"{v * 100:.1f}%".replace(".", ","),
        atual=lambda v: report._quality_rows(_perfil_de_qualidade(v))[1][2],
        grade=tuple(v for v in GRADE if 0 <= v <= 1) + (0.1234, 0.9999),
        destino=ARTEFATO, nota="taxa de nulos da tabela de qualidade do relatorio"),
    ("src/safe_analytics/report.py", "_compact"): Sitio(
        antigo=lambda v: (f"{v / 1e9:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " bi") if abs(v) >= 1e9
        else (f"{v / 1e6:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " mi") if abs(v) >= 1e6
        else (f"{v / 1e3:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " mil") if abs(v) >= 1e3
        else f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ","),
        atual=lambda v: report._compact(v), grade=GRADE + (1e12, -1e12), destino=ARTEFATO,
        nota="numero compacto do eixo do grafico e do texto do relatorio. A grade ganha 1e12 porque "
             "`_compact` DIVIDE antes de formatar (por mil, milhao ou bilhao), entao o numero que chega "
             "ao formato e menor que mil ate `|v| >= 1e12` -- so a partir dai o agrupamento aparece "
             "('1000 bi' contra '1.000 bi'). Sem esse valor, a mutacao de forma passava neste sitio, e "
             "foi o proprio caso de mutacao que mediu isso"),
    ("src/safe_analytics/report.py", "_fmt"): Sitio(
        antigo=lambda v: _milhar(v) if isinstance(v, int) else _tres_trocas(v, 2),
        atual=lambda v: report._fmt(v), grade=GRADE + GRADE_INTEIRA, destino=ARTEFATO,
        nota="o formatador geral do relatorio: inteiro agrupado, float com duas casas"),
    ("src/safe_analytics/report.py", "fatia_da_rosca"): Sitio(
        antigo=lambda v: ("%1.1f%%" % v).replace(".", ","),
        atual=lambda v: report.fatia_da_rosca(v),
        grade=tuple(v for v in GRADE if 0 <= v <= 100), destino=ARTEFATO,
        nota="percentual dentro da fatia da rosca. Desenhado no PNG: nenhum extrator de texto o le, "
             "entao este caso e a unica rede dele"),
    ("src/safe_analytics/report.py", "_credit_lines"): Sitio(
        antigo=lambda m: f"Emitido em: {m:%d/%m/%Y %H:%M}",
        # INVOCA o produto, com o relogio preso no valor da grade. A primeira versao reimplementava a
        # chamada, e a bateria por destino a viu SOBREVIVER a mutacao de valor: mutar `report.py` nao
        # mexia em nada que o caso olhasse.
        atual=lambda m: _com_relogio(report, m, lambda: report._credit_lines({})[-1]),
        grade=GRADE_DE_DATA, destino=ARTEFATO, nota="data de emissao impressa no relatorio"),

    # ---- acompanhamento.py
    ("src/safe_analytics/acompanhamento.py", "_change_cell_gemeo"): None,  # removido abaixo
}
del SITIOS[("src/safe_analytics/acompanhamento.py", "_change_cell_gemeo")]

SITIOS.update({
    ("src/safe_analytics/acompanhamento.py", "build_alerts"): Sitio(
        antigo=lambda v: (lambda m: f"Receita mudou {f'{m:+.1f}'.replace('.', ',')}% desde a "
                          f"atualização anterior: de {_antigo_number_text(1.0)} para "
                          f"{_antigo_number_text(1.0 + v / 100)}.")(_movido(v)),
        atual=lambda v: acompanhamento.build_alerts(*_painel_de_alerta(v), None, 1)[0]["texto"],
        grade=tuple(v for v in GRADE if abs(v) >= 10), destino=PARA_ANTES,
        nota="alerta de variacao. O N2: `service.py:1360-1362` grava em `doc['alertas']` e o unico "
             "consumidor e a tela (`frontend/src/App.jsx:2013`). Nenhuma linha de `report.py` nem de "
             "`audit_report.py` imprime alerta -- rastreado, nao suposto"),
    ("src/safe_analytics/acompanhamento.py", "number_text"): Sitio(
        antigo=lambda v: _tres_trocas(v, 0 if float(v).is_integer() and abs(v) >= 100 else 2),
        atual=lambda v: acompanhamento.number_text(v, {}), grade=GRADE, destino=ARTEFATO,
        nota="valor de meta e de indicador; as casas sao CALCULADAS dentro da funcao, nao recebidas"),

    # ---- audit_report.py
    ("src/safe_analytics/exportacao.py", "_readme"): Sitio(
        antigo=lambda m: f"Gerado pelo Safe Analytics em {m:%d/%m/%Y %H:%M}. Documento confidencial.",
        atual=lambda m: _com_relogio(exportacao, m,
                                     lambda: exportacao._readme({"nome": "X"}, []).split("\n")[1]),
        grade=GRADE_DE_DATA, destino=ARTEFATO,
        nota="data de emissao no LEIA-ME do pacote do Power BI. Virou caso de verdade depois de a "
             "bateria por destino mostrar que `CASO_IRMAO` nao pega mudanca de valor -- o caso do irmao "
             "prova que a EXPRESSAO e equivalente, nao que o numero deste sitio esta certo"),
    ("src/safe_analytics/jornada.py", "sql_bundle"): Sitio(
        antigo=lambda m: f"-- Gerado em {m:%d/%m/%Y %H:%M}. Cada consulta lê a tabela ou visão "
                         f'"dados", já protegida e higienizada.',
        atual=lambda m: _com_relogio(jornada, m,
                                     lambda: jornada.sql_bundle({"nome": "X", "paineis": []}).split("\n")[1]),
        grade=GRADE_DE_DATA, destino=ARTEFATO,
        nota="data de emissao no cabecalho do SQL entregue. Mesmo motivo do LEIA-ME"),
    ("src/safe_analytics/evidence.py", "_result"): Sitio(
        antigo=lambda n: f"Teste feito em amostra determinística de {_milhar(n)} de "
                         f"{_milhar(n * 10)} registros.",
        atual=lambda n: evidence._result({"id": "i", "tipo": "t", "tipo_nome": "T", "titulo": "x",
                                          "por_que": "p", "colunas": []}, "m", "h", n, n * 10, None,
                                         None, {}, None, "l", [])["ressalvas"][-1],
        grade=tuple(v for v in GRADE_INTEIRA if v > 0), destino=ARTEFATO,
        nota="ressalva de amostra deterministica do dossie. MEDIDO: ela nao aparece em NENHUM dos "
             "catorze entregaveis, porque nenhuma base sintetica amostra -- entao a declaracao anterior "
             "de 'coberto pelo golden' era falsa, e era texto meu e nao medicao da auditoria"),
    ("src/safe_analytics/audit_checks.py", "robustness"): Sitio(
        # A forma antiga daquele ramo: `f"r = {first:.2f} e {second:.2f} nas duas metades"` com a troca
        # do decimal sobre a frase inteira (que aqui nao tem outro ponto).
        antigo=lambda c: (lambda par: f"r = {par[0]:.2f} e {par[1]:.2f} nas duas metades"
                          .replace(".", ","))(_metades(c)),
        atual=lambda c: audit_checks.robustness(
            _correlacao_nas_metades(_conexao(), c),
            [{"id": "i", "tipo": "correlacao", "titulo": "t", "colunas": ["x", "y"]}])[0]["detalhe"],
        grade=(1.0, -1.0, 0.5, 2.0), destino=ARTEFATO,
        nota="o ramo de CORRELACAO da replicacao em duas metades, impresso na secao de robustez do "
             "dossie. Entrou como caso depois de a bateria por destino mostrar que o golden cobre so o "
             "ramo de GRUPO: medido, nenhum dos catorze entregaveis tem o texto 'r = ' do ramo de "
             "correlacao, so 'Ordem dos grupos nas duas metades'"),
    ("src/safe_analytics/audit_report.py", "num"): Sitio(
        antigo=lambda v: _milhar(v) if isinstance(v, int) else _tres_trocas(v, 2),
        atual=lambda v: audit_report.num(v), grade=GRADE + GRADE_INTEIRA, destino=ARTEFATO,
        nota="o formatador geral do dossie. Medido pela auditoria: roda com casas 1, 2 e 3 porque os "
             "chamadores passam `digits` explicito, entao a grade cobre as tres"),

    # ---- evidence.py
    ("src/safe_analytics/evidence.py", "_br"): Sitio(
        antigo=lambda v: _tres_trocas(v, 2), atual=lambda v: evidence._br(v), grade=GRADE,
        destino=ARTEFATO, nota="numero do dossie com duas casas"),
    ("src/safe_analytics/evidence.py", "fitness"): Sitio(
        antigo=lambda v: (lambda c: f"Em média, {c * 100:.1f}% das células analisadas estão "
                          f"preenchidas.".replace(".", ",", 1))(1 - (1 - v)),
        atual=lambda v: evidence.fitness(_perfil_de_aptidao(v), {}, [])["dimensoes"][0]["leitura"],
        grade=tuple(v for v in GRADE if 0 <= v <= 1) + (0.1234, 0.9999), destino=ARTEFATO,
        nota="leitura da dimensao de completude, na aptidao dos dados do dossie"),
    ("src/safe_analytics/evidence.py", "-"): Sitio(
        antigo=lambda _: f"O painel devolve mais de {MAX_ROWS:,} linhas e só as primeiras "
                         f"{MAX_ROWS:,} são guardadas. Sem uma ordenação completa, as linhas "
                         f"guardadas mudam a cada execução.".replace(",", "."),
        atual=lambda _: evidence.DIVERGENCE_CAUSES["corte"]["explicacao"], grade=(0,),
        destino=ARTEFATO,
        nota="causa 'corte' da reprodutibilidade, impressa no dossie por `audit_report.py:262`",
        diverge_de_proposito=
        "O `.replace(\",\", \".\")` antigo trocava TODA virgula da frase, inclusive a da oracao:\n"
        "  27d43df: ...ordenação completa. as linhas guardadas mudam...  (ponto no meio da oracao)\n"
        "  8458fd3: ...ordenação completa, as linhas guardadas mudam...  (a frase certa)\n"
        "Reverter reintroduziria frase quebrada no dossie que o auditor le. A mudanca de texto esta "
        "declarada no corpo da PR, e as tres causas ganharam asserção de frase inteira em "
        "tests/test_frases_entregues.py.",
        pino_de_valor="test_a_frase_do_corte_tem_a_virgula_da_oracao_e_o_numero_agrupado"),

    # ---- ficha.py
    ("src/safe_analytics/ficha.py", "multiplicity_note"): Sitio(
        antigo=lambda n: (f"Esta é a {n}ª pergunta sobre esta versão dos dados. Com 5% de "
                          f"significância, cerca de {n * 0.05:.1f}".replace(".", ",")
                          + " resultado(s) \"confirmado(s)\" podem ser só acaso. Trate achados novos "
                            "como hipóteses e confirme os importantes em outro período ou em dados novos."),
        atual=lambda n: ficha.multiplicity_note(n), grade=(10, 11, 30, 100, 1000),
        destino=ARTEFATO,
        nota="aviso de multiplicidade, impresso como 'Cuidado:' no relatorio "
             "(`service.py:926` -> `report.py:848` no PDF e `:1063` no .docx)",
        diverge_de_proposito=
        "O `.replace(\".\", \",\")` antigo trocava TODO ponto da frase, inclusive o final da primeira:\n"
        "  27d43df: ...desta versão dos dados, Com 5% de significância...  (virgula e maiuscula)\n"
        "  8458fd3: ...desta versão dos dados. Com 5% de significância...  (a frase certa)\n"
        "Mesma classe do sitio acima, e mesmo motivo para nao reverter. Tem asserção de frase inteira "
        "em tests/test_frases_entregues.py.",
        pino_de_valor="test_o_aviso_de_multiplicidade_diz_exatamente_isto"),

    # ---- as auxiliares de uma linha, cada uma com a forma antiga daquele sitio
    ("src/safe_analytics/capacidade.py", "_br"): Sitio(
        antigo=lambda v: _em_linha(v, 1), atual=lambda v: capacidade._br(v), grade=GRADE,
        destino=ARTEFATO, nota="numero do aviso de capacidade, que o relatorio imprime"),
    ("src/safe_analytics/insights.py", "_num"): Sitio(
        antigo=lambda v: _tres_trocas(v, 0), atual=lambda v: insights._num(v), grade=GRADE,
        destino=ARTEFATO, nota="numero do texto de sugestao de painel"),
    ("src/safe_analytics/insights.py", "_pct"): Sitio(
        antigo=lambda v: _tres_trocas(v * 100, 1) + "%", atual=lambda v: insights._pct(v),
        grade=tuple(v for v in GRADE if abs(v) <= 1000), destino=ARTEFATO,
        nota="percentual do texto de sugestao; recebe FRACAO e multiplica por cem na chamada"),
    # ---- negocio.py e mensagens.py: A MIGRACAO DE CAMADA DO PASSO 7.
    #
    # Ate `81b789b`, `negocio._num` e `negocio._pct` devolviam TEXTO e tinham caso aqui. Agora eles
    # devolvem ESPECIFICACAO, e quem escreve o numero e `mensagens._render_numero`, na leitura, com o
    # idioma da analise. Os dois casos abaixo sao os mesmos dois de antes, movidos para onde a
    # formatacao foi: o `atual` atravessa o CAMINHO INTEIRO (a especificacao que `negocio` grava mais
    # a renderizacao que `mensagens` faz), que e o que o cliente recebe.
    ("src/safe_analytics/negocio.py", "_num_texto"): Sitio(
        antigo=lambda v: _tres_trocas(v, 0), atual=lambda v: negocio._num_texto(v), grade=GRADE,
        destino=ARTEFATO, nota="numero dos DOIS campos gravados de negocio que nao passam por "
                               "mensagem: o sufixo do painel de nota e o aviso de papel. A forma e a "
                               "de `negocio._num` ate 81b789b, com o mesmo padrao de 0 casas"),
    ("src/safe_analytics/mensagens.py", "_render_numero"): Sitio(
        antigo=lambda v: _tres_trocas(v, 0),
        atual=lambda v: mensagens.render(negocio._num(v), mensagens.IDIOMA_PADRAO), grade=GRADE,
        destino=ARTEFATO,
        nota="o numero das conclusoes de negocio, pelo caminho inteiro: `negocio._num` grava a "
             "especificacao e `mensagens._render_numero` a escreve. A forma de `percentual` do mesmo "
             "sitio tem prova por valor em tests/test_catalogo_do_resumo.py::"
             "test_a_especificacao_de_numero_honra_casas_milhar_e_minimo"),
    ("src/safe_analytics/perguntas.py", "_num"): Sitio(
        antigo=lambda v: _tres_trocas(float(v), 2), atual=lambda v: perguntas._num(v), grade=GRADE,
        destino=ARTEFATO, nota="numero das respostas de pergunta. O padrao de 2 casas esta MORTO: "
                               "os 82 sitios de chamada passam `digits` explicito"),
    # ---- `nivel._comma` SAIU DAQUI NA PR A2, e a propriedade nao foi embora com ele.
    #
    # Ate `0def2ee` ele devolvia TEXTO e tinha caso aqui, com `antigo` reimplementando
    # `str(round(float(v), 2)).replace(".", ",")`. Agora ele devolve ESPECIFICACAO, entao ele deixou
    # de chamar `formato` e saiu do inventario derivado -- e a particao abaixo reprovaria o caso como
    # FANTASMA. E a mesma saida que `negocio._num`/`_pct` tiveram na PR #18.
    #
    # QUEM PRENDE A PROPRIEDADE AGORA, e por isso ela nao se perdeu:
    #   - `tests/test_frases_do_nivel.py::test_o_coeficiente_e_o_mesmo_de_0def2ee`, com DEZ valores
    #     congelados como LITERAL (inclusive `-0,0`, `1,0` e `0,99`, que e o arredondamento, e tres
    #     acima do limiar de agrupamento) -- prova mais forte que esta, porque o lado antigo nao e
    #     reimplementado em tempo de execucao;
    #   - `("src/safe_analytics/mensagens.py", "_render_numero")`, logo acima, que atravessa o caminho
    #     inteiro da especificacao ate o texto;
    #   - `tests/test_catalogo_do_resumo.py::test_a_especificacao_de_numero_honra_casas_milhar_e_minimo`,
    #     que mede `milhar` e `minimo` por valor.
    # Tirar o caso daqui SEM este endereco escrito seria apagar a unica testemunha de uma propriedade
    # por contagem de cobertura, e e exatamente isso que este bloco existe para impedir.

    # ---- mensagens.py (sitio NOVO do passo 6)
    ("src/safe_analytics/mensagens.py", "_render"): Sitio(
        # Nao ha forma de 27d43df aqui: o sitio nasceu no passo 6. A forma ANTIGA contra a qual ele e
        # medido e a do INTEIRO do repositorio (`f"{v:,}".replace(",", ".")`), porque e isso que o `#`
        # de um ramo de plural tem de escrever -- um `#` que escrevesse `str(n)` poria numero sem
        # agrupamento no meio de uma frase traduzida, e nenhuma varredura de formato olha para dentro
        # do catalogo.
        antigo=_milhar,
        atual=lambda v: mensagens.renderizar("{n_itens, plural, one{#} other{#}}", n_itens=v),
        grade=GRADE_INTEIRA, destino=PARA_ANTES,
        nota="o `#` de um ramo de plural. PARA ANTES DO ARTEFATO porque nenhuma mensagem do "
             "`pt-BR.json` usa `#` hoje (medido): o plural do catalogo aparece em "
             "`resumo.grupos_pequenos.aviso`, que passa a contagem como `{num_quantidade}` para "
             "preservar o `str(count)` da forma de 5754e46. O caminho existe, esta provado pelos "
             "vetores nos dois runtimes, e nao chega a entregavel nenhum neste passo"),
})

# ------------------------------------------------------------------------------------------------
# OS SITIOS SEM CASO, com motivo E com o alcance do golden dito por sitio.
#
# Nenhum destes e "deixa passar": cada um diz por que nao da para invoca-lo barato e o que cobre o
# sitio no lugar. A particao abaixo exige que todo sitio derivado esteja aqui ou na tabela acima.
# ------------------------------------------------------------------------------------------------
# Como um sitio sem caso de equivalencia esta coberto. ENUM, e nao farejada de substring na prosa: a
# primeira versao deste arquivo conferia a cobertura procurando as palavras "GOLDEN", "caso" ou
# "byte a byte" dentro do motivo -- isto e, uma lista a mao escondida dentro da guarda que existe para
# acabar com lista a mao. Com enum, declaracao sem cobertura tem de se nomear em voz alta, e ai o
# teste de destino a cobra.
GOLDEN = "o golden dos doze entregaveis compara o texto deste sitio"
BYTE_A_BYTE = "o teste de convencao compara o arquivo entregue byte a byte"
SEM_COBERTURA = "nada cobre o valor deste sitio"
# `CASO_IRMAO` existia aqui e FOI REMOVIDA: a bateria por destino mediu que um caso de outro
# sitio nao pega mudanca de valor neste -- ele prova que a expressao e equivalente, e nada mais.
# Os dois sitios que a usavam viraram caso de verdade.
COBERTURAS = (GOLDEN, BYTE_A_BYTE, SEM_COBERTURA)


class SemCaso(NamedTuple):
    """Um sitio sem caso de equivalencia: por que nao da para invoca-lo, e o que o cobre no lugar."""

    cobertura: str
    destino: str
    motivo: str


SEM_CASO: dict[tuple[str, str], SemCaso] = {
    ("src/safe_analytics/audit_checks.py", "build_checklist"): SemCaso(
        GOLDEN, ARTEFATO,
        "precisa de um dossie inteiro (conciliacao, integridade, reprodutibilidade, parecer, linhagem, "
        "robustez). O checklist e a secao 5 do dossie, impressa nos doze entregaveis, e a nota de "
        "aptidao aparece no texto comparado."),
    ("src/safe_analytics/evidence.py", "_relevance_of_analysis"): SemCaso(
        GOLDEN, ARTEFATO,
        "precisa de seis estruturas (perfil, periodo, aptidao, achados, resumo, cruzamentos). Os "
        "criterios de relevancia sao impressos na secao de parecer do dossie."),
    ("src/safe_analytics/audit_report.py", "build_audit_pdf"): SemCaso(
        GOLDEN, ARTEFATO,
        "a formatacao e `formato.data_hora(datetime.now())`, identica a de `report._credit_lines`, que "
        "tem caso. Invocar o construtor inteiro do PDF para medir a mesma expressao seria medir o "
        "reportlab, nao o formato. O 'Emitido em' esta no texto comparado dos seis dossies."),
    ("src/safe_analytics/audit_report.py", "build_audit_docx"): SemCaso(
        GOLDEN, ARTEFATO,
        "a mesma expressao de data, no construtor do .docx do dossie, com a mesma cobertura do "
        "construtor do PDF."),
    ("src/safe_analytics/cleaning.py", "_csv_query"): SemCaso(
        BYTE_A_BYTE, ARTEFATO,
        "dialeto de CSV (o decimal dentro do SQL do COPY), nao formatacao de numero. A prova e "
        "`test_exportacao.py::test_todo_csv_entregue_sai_na_mesma_convencao`, e a auditoria conferiu os "
        "arquivos entregues byte a byte entre as duas arvores (identicos)."),
    ("src/safe_analytics/cleaning.py", "_to_csv"): SemCaso(
        BYTE_A_BYTE, ARTEFATO,
        "dialeto de CSV (separador e BOM do arquivo entregue). Mesma prova de `_csv_query`: convencao "
        "conferida byte a byte no arquivo que o cliente recebe."),
    ("src/safe_analytics/cleaning.py", "export_clean"): SemCaso(
        BYTE_A_BYTE, ARTEFATO,
        "dialeto de CSV do dicionario de dados entregue ao lado da base. Mesma prova dos outros dois "
        "sitios de `cleaning`, no mesmo teste de convencao."),
    ("src/safe_analytics/exportacao.py", "powerbi_package"): SemCaso(
        BYTE_A_BYTE, ARTEFATO,
        "dialeto de CSV do indicadores_referencia.csv dentro do zip do Power BI. Mesma prova dos tres de "
        "`cleaning`; a auditoria nao pode medir o zip por falta do painel compilado, e disse isso."),
    ("src/safe_analytics/joins.py", "preview_join"): SemCaso(
        SEM_COBERTURA, PARA_ANTES,
        "precisa de arquivos de verdade no disco e de um cruzamento que caia abaixo de `LOW_MATCH`. A "
        "auditoria mediu que o ramo de aviso nunca dispara na suite. O destino e a PREVIA da tela (o "
        "`avisos` do cruzamento), nao o documento: quem chama e `service.preview_join`, que a tela "
        "consome antes de criar a analise."),
    ("src/safe_analytics/nivel.py", "preview_level"): SemCaso(
        SEM_COBERTURA, PARA_ANTES,
        "mesmo motivo de `joins.preview_join`: ramo de aviso (`taxa < MIN_COVERAGE`) que nunca dispara, "
        "com destino na previa da tela do cruzamento por nivel."),
}


# ------------------------------------------------------------------------------------------------
# A PARTICAO: todo sitio derivado tem caso ou esta declarado sem caso, e nos DOIS sentidos.
# ------------------------------------------------------------------------------------------------

def _sitios_derivados() -> set[tuple[str, str]]:
    from formato_sitios import FORMAS_DECLARADAS

    return {(arquivo, dono) for arquivo, dono, *_resto in FORMAS_DECLARADAS}


def test_a_particao_do_inventario_derivado_e_total():
    """Todo sitio derivado por `ast` tem caso de equivalencia ou esta declarado sem caso.

    NOS DOIS SENTIDOS, e e isso que impede a tabela de virar lista de desculpas: sitio novo que
    ninguem declarou reprova, e entrada declarada para sitio que sumiu reprova tambem.

    A completude NAO e uma lista escrita a mao: o universo sai do inventario que `formato_sitios.py`
    deriva do fonte com `ast`. Lista a mao um nivel acima seria o mesmo defeito mudado de lugar.
    """
    derivados = _sitios_derivados()
    cobertos = set(SITIOS) | set(SEM_CASO)

    sem_declaracao = sorted(derivados - cobertos)
    assert not sem_declaracao, (
        "sitio(s) do inventario derivado sem caso de equivalencia e sem declaracao:\n"
        + "".join(f"  {a}:{d}\n" for a, d in sem_declaracao)
        + "Ou ele ganha caso em SITIOS, ou entra em SEM_CASO com o motivo e o que o cobre no lugar."
    )
    fantasmas = sorted(cobertos - derivados)
    assert not fantasmas, (
        "declaracao(oes) para sitio que nao existe mais no inventario derivado:\n"
        + "".join(f"  {a}:{d}\n" for a, d in fantasmas)
        + "O sitio foi apagado, renomeado ou deixou de chamar o modulo de formato."
    )
    assert not (set(SITIOS) & set(SEM_CASO)), "sitio ao mesmo tempo com caso e declarado sem caso"
    # Os numeros que o corpo da PR e o relatorio citam.
    # 35 -> 36 no passo 6, com UM sitio novo medido: `mensagens._render` escreve o `#` de um ramo de
    # plural por `formato.inteiro`. Ele tem caso proprio acima.
    # 36 -> 35 na PR A2: `nivel._comma` deixou de chamar `formato` (ele devolve especificacao), entao
    # ele saiu do inventario derivado e o caso dele saiu daqui junto -- com o endereco de quem passou a
    # prender a propriedade escrito no lugar, logo acima de `mensagens._render_numero`.
    assert len(derivados) == 35, f"{len(derivados)} sitios derivados; o relatorio cita este numero"
    # 25 -> 26 no passo 6; 25 de novo na PR A2, pelo mesmo motivo.
    assert len(SITIOS) == 25, f"{len(SITIOS)} sitios com caso; o relatorio cita este numero"
    assert len(SEM_CASO) == 10, f"{len(SEM_CASO)} sitios sem caso; o relatorio cita este numero"


def test_o_atual_de_cada_caso_invoca_o_produto_e_nao_uma_reimplementacao():
    """A promessa central deste arquivo, conferida em vez de escrita.

    O cabecalho diz que `atual` INVOCA o produto, e e isso que faz o caso pegar mudanca de VALOR e nao
    so de forma. Era prosa: a bateria por destino mediu que o caso de `report._credit_lines`
    reimplementava a chamada (`f"Emitido em: {formato.data_hora(m)}"`), entao mutar `report.py` nao
    mexia em nada que ele olhasse -- o defeito que este arquivo existe para fechar, dentro dele mesmo.

    A conferencia e estrutural: o fonte do `atual` daquele sitio tem de mencionar o modulo DAQUELE
    arquivo (`report.`, `evidence.`, `audit_checks.`...). Mencionar so `formato.` nao basta, porque e
    exatamente isso que uma reimplementacao faz.
    """
    import inspect

    faltando = []
    for (arquivo, dono), sitio in sorted(SITIOS.items()):
        modulo = Path(arquivo).stem + "."
        if modulo not in inspect.getsource(sitio.atual):
            faltando.append(f"{arquivo}:{dono} -- o `atual` nao menciona `{modulo}`")
    assert not faltando, (
        "caso(s) cujo `atual` nao invoca o produto daquele arquivo:\n"
        + "".join(f"  {x}\n" for x in faltando)
        + "Reimplementar a chamada nova faz o caso comparar duas reimplementacoes, que andam juntas: a "
          "mutacao de valor passa no meio. O `atual` tem de chamar a funcao do produto."
    )


def test_todo_sitio_que_diverge_de_proposito_nomeia_quem_pina_o_valor():
    """Caso que afirma DIVERGENCIA nao pega mudanca de valor, e isso foi medido.

    Nos dois sitios de conserto de frase, o caso exige que a divergencia exista -- e somar 1 ao numero
    mantem a divergencia, entao o caso continua verde. A bateria por destino viu
    `ficha.multiplicity_note` sobreviver exatamente assim. Quem pina o valor deles e o teste de frase
    inteira, e o nome dele fica aqui, conferido: apontamento para teste que nao existe parece cobertura
    e nao e nenhuma.
    """
    import test_frases_entregues

    for (arquivo, dono), sitio in sorted(SITIOS.items()):
        if not sitio.diverge_de_proposito:
            assert not sitio.pino_de_valor, f"{arquivo}:{dono}: pino de valor sem divergencia declarada"
            continue
        assert sitio.pino_de_valor, (
            f"{arquivo}:{dono} diverge de proposito, entao o caso nao pega mudanca de valor. Nomeie em "
            "`pino_de_valor` o teste de frase que pina o numero."
        )
        assert hasattr(test_frases_entregues, sitio.pino_de_valor), (
            f"{arquivo}:{dono} aponta para tests/test_frases_entregues.py::{sitio.pino_de_valor}, que "
            "nao existe."
        )


def test_todo_sitio_sem_caso_declara_cobertura_e_destino():
    """Declaracao sem cobertura e "deixa passar" com outro nome, e aqui ela tem de se nomear.

    A cobertura e ENUM, nao palavra solta na prosa: a primeira versao deste teste procurava "GOLDEN" ou
    "byte a byte" dentro do motivo, que e uma lista a mao escondida dentro da guarda contra lista a
    mao. Com enum, quem nao tem cobertura escreve SEM_COBERTURA, e o teste seguinte cobra o destino.
    """
    for (arquivo, dono), item in sorted(SEM_CASO.items()):
        assert item.cobertura in COBERTURAS, f"{arquivo}:{dono}: cobertura {item.cobertura!r} fora do enum"
        assert item.destino in (ARTEFATO, PARA_ANTES), f"{arquivo}:{dono}: destino fora do enum"
        assert len(item.motivo) > 60, f"{arquivo}:{dono}: motivo curto demais"


def test_nenhum_sitio_que_chega_ao_artefato_fica_sem_cobertura():
    """O aceite por DESTINO: texto que chega ao cliente nao pode ficar sem nada que o prenda.

    E a propriedade que a auditoria cobrou em voz alta, "sem excecao". Sitio cujo texto chega ao
    artefato entregue tem de ter caso de equivalencia (que invoca o produto e pega forma E valor) ou
    cobertura declarada; sitio SEM_COBERTURA so pode existir se ele PARA ANTES do artefato -- e parar
    antes e afirmacao sobre o codigo, rastreada no motivo, nao suposta.
    """
    descobertos = sorted((arquivo, dono) for (arquivo, dono), item in SEM_CASO.items()
                         if item.cobertura == SEM_COBERTURA and item.destino == ARTEFATO)
    assert not descobertos, (
        "sitio(s) que chegam ao artefato entregue e nao tem cobertura nenhuma:\n"
        + "".join(f"  {a}:{d}\n" for a, d in descobertos)
        + "Ou ele ganha caso de equivalencia, ou o destino dele esta errado e precisa ser rastreado."
    )
    # Controle positivo: os dois sitios sem cobertura existem e param antes, por propriedade medida.
    sem_cobertura = {(a, d) for (a, d), item in SEM_CASO.items() if item.cobertura == SEM_COBERTURA}
    assert sem_cobertura == {("src/safe_analytics/joins.py", "preview_join"),
                             ("src/safe_analytics/nivel.py", "preview_level")}, (
        f"o conjunto de sitios sem cobertura mudou: {sorted(sem_cobertura)}. Se um sitio entrou aqui, "
        "ele precisa de destino rastreado; se saiu, ele ganhou cobertura e a entrada tem de sumir."
    )


# ------------------------------------------------------------------------------------------------
# A EQUIVALENCIA, sitio por sitio.
# ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("chave", sorted(SITIOS), ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_o_sitio_escreve_o_mesmo_que_em_27d43df(chave):
    """A forma de `27d43df` daquele sitio contra o PRODUTO de hoje, sobre a mesma grade.

    Motivo esperado, se falhar: o texto que o cliente le naquele sitio mudou -- por forma (agrupamento,
    casas) ou por valor. As duas classes caem aqui porque `atual` invoca o produto de verdade.
    """
    sitio = SITIOS[chave]
    divergem = []
    for valor in sitio.grade:
        esperado, obtido = sitio.antigo(valor), sitio.atual(valor)
        if esperado != obtido:
            divergem.append((valor, esperado, obtido))

    if sitio.diverge_de_proposito:
        assert divergem, (
            f"{chave[0]}:{chave[1]} esta declarado como divergindo DE PROPOSITO e passou a concordar "
            f"com a forma de 27d43df. Se o conserto de frase foi revertido, o dossie voltou a sair com "
            f"a pontuacao quebrada.\n\n{sitio.diverge_de_proposito}"
        )
        return

    assert not divergem, (
        f"{chave[0]}:{chave[1]} escreve texto diferente do de 27d43df ({sitio.destino}).\n"
        + "".join(f"  v={v!r}\n    27d43df: {a!r}\n    agora:   {b!r}\n" for v, a, b in divergem[:6])
        + f"\n{sitio.nota}\n\n"
        "Se a mudanca for intencional, ela nao pode entrar calada: declare `diverge_de_proposito` "
        "com o antes e o depois, e diga no corpo da PR."
    )


# ------------------------------------------------------------------------------------------------
# O PISO DE CEGUEIRA DA GRADE, especifico desta classe de defeito.
# ------------------------------------------------------------------------------------------------

# Os sitios cuja forma antiga NAO agrupava milhar, separados em duas classes MEDIDAS -- e a separacao
# importa porque exigir a mesma coisa das duas esconde uma delas.
#
#   SENSIVEL: o valor do sitio pode passar de 999,95, entao ligar o agrupamento MUDA o texto. A grade
#     tem de conter um valor nesse regime, e o teste mede a sensibilidade chamando as duas formas do
#     modulo -- nao basta "ter valor grande".
#
#   DOMINIO LIMITADO: o valor nao passa de 100 por construcao (percentual, fracao vezes cem). Ai
#     nenhuma grade alcanca o regime do agrupamento, e exigir sensibilidade seria exigir o impossivel.
#     O que se afirma no lugar e o TETO: no topo do dominio daquele sitio, a escolha de agrupamento
#     nao consegue mudar o texto. Isso e uma propriedade do sitio, conferida, e nao uma desculpa.
#
# A primeira versao desta secao pos os cinco na mesma lista e tres falharam -- o teste estava certo e
# a classificacao e que faltava.
PISO_DE_AGRUPAMENTO = {
    ("src/safe_analytics/report.py", "_change_cell"): 1,
    ("src/safe_analytics/report.py", "_evidence_line"): 3,
    ("src/safe_analytics/report.py", "_compact"): 2,
    ("src/safe_analytics/acompanhamento.py", "build_alerts"): 1,
    ("src/safe_analytics/capacidade.py", "_br"): 1,
    ("src/safe_analytics/ficha.py", "multiplicity_note"): 1,
}

DOMINIO_LIMITADO = {
    ("src/safe_analytics/report.py", "_quality_rows"): (
        100.0, 1, "taxa de nulos: `taxa_nulos` esta em [0,1] por construcao e a chamada multiplica por "
                  "cem, entao o maior valor possivel e 100,0"),
    ("src/safe_analytics/report.py", "fatia_da_rosca"): (
        100.0, 1, "percentual da fatia da rosca: o `autopct` do matplotlib entrega a parte em 0..100"),
    ("src/safe_analytics/evidence.py", "fitness"): (
        100.0, 1, "completude: a fracao de celulas preenchidas esta em [0,1] e a chamada multiplica por "
                  "cem"),
    ("src/safe_analytics/audit_checks.py", "robustness"): (
        1.0, 2, "coeficiente de correlacao: `corr()` do DuckDB devolve valor em [-1,1] por definicao, "
                "entao o agrupamento de milhar nunca aparece neste sitio"),
}

# A TERCEIRA CLASSE, do passo 7: O AGRUPAMENTO NAO ESTA NO FONTE.
#
# `mensagens._render_numero` passa `milhar=milhar`, e `milhar` vem da ESPECIFICACAO gravada no cofre.
# A varredura de `formato_sitios.py` so sabe ler LITERAL: argumento que nao e `True` escrito vira
# `nao`, e por isso este sitio aparece como "sem agrupamento" sem nunca ter decidido nada. Isso e
# limite da CONFIGURACAO DO INSTRUMENTO -- a coluna `milhar` de `_sitio`, que le constante e nada mais
# -- e nao propriedade do sitio.
#
# Nem piso nem teto descrevem o caso: o sitio escreve o numero com agrupamento ou sem ele conforme o
# que foi gravado, e as duas saidas sao corretas. O que prende o comportamento e prova POR VALOR,
# nomeada abaixo, e a classificacao aqui so existe para a particao continuar total e para a leitura
# errada da coluna ficar escrita em voz alta.
AGRUPAMENTO_DINAMICO = {
    ("src/safe_analytics/mensagens.py", "_render_numero"):
        "o agrupamento vem de `spec.get(\"milhar\", True)`, isto e, da especificacao gravada -- nao do "
        "fonte. A coluna `milhar` da varredura le `nao` porque o argumento nao e constante. O "
        "comportamento esta preso por valor em tests/test_catalogo_do_resumo.py::"
        "test_a_especificacao_de_numero_honra_casas_milhar_e_minimo, nas duas direcoes",
}


@pytest.mark.parametrize("chave", sorted(AGRUPAMENTO_DINAMICO),
                         ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_o_sitio_de_agrupamento_dinamico_nao_tem_o_argumento_no_fonte(chave):
    """A classificacao e DERIVADA, e nao aceita pela palavra: o argumento tem de ser nao-constante.

    Sem isto, "o agrupamento vem da especificacao" seria uma desculpa que qualquer sitio poderia dar
    para sair do piso de cegueira da grade. Aqui o fonte e lido por `ast`: se alguem escrever
    `milhar=False` literal neste sitio, a declaracao deixa de valer e este caso reprova.
    """
    import ast

    arquivo, dono = chave
    raiz = Path(__file__).resolve().parents[1]
    arvore = ast.parse((raiz / arquivo).read_text(encoding="utf-8"), filename=arquivo)
    alvos = [no for no in ast.walk(arvore)
             if isinstance(no, ast.FunctionDef) and no.name == dono]
    assert alvos, f"{arquivo}:{dono} nao existe mais no fonte"
    constantes = [no.lineno for alvo in alvos for no in ast.walk(alvo)
                  if isinstance(no, ast.Call)
                  for palavra in no.keywords
                  if palavra.arg == "milhar" and isinstance(palavra.value, ast.Constant)]
    assert not constantes, (
        f"{arquivo}:{dono} passou a escrever `milhar` CONSTANTE nas linhas {constantes}. A "
        "classificacao de agrupamento dinamico deixou de descrever o sitio: ou ele volta a ser "
        "dinamico, ou entra em PISO_DE_AGRUPAMENTO/DOMINIO_LIMITADO."
    )
    assert len(AGRUPAMENTO_DINAMICO[chave]) > 60, f"{chave}: motivo curto demais"


@pytest.mark.parametrize("chave", sorted(PISO_DE_AGRUPAMENTO),
                         ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_a_grade_do_sitio_alcanca_o_regime_em_que_o_agrupamento_aparece(chave):
    """Grade que so exercita valor pequeno concorda com tudo.

    Este e o piso de cegueira desta classe: para todo sitio sensivel ao agrupamento, a grade tem de
    conter ao menos um valor em que agrupar MUDARIA o texto. O teste mede a sensibilidade chamando as
    duas formas do modulo, em vez de confiar que um valor grande esteja la.

    Motivo esperado, se falhar: alguem encolheu a grade daquele sitio e o caso virou decorativo -- ele
    passaria mesmo com o agrupamento ligado por engano, que e a mudanca que esta PR reverteu.
    """
    sitio = SITIOS[chave]
    casas = PISO_DE_AGRUPAMENTO[chave]
    sensiveis = [v for v in sitio.grade
                 if formato.numero(float(v), casas) != formato.numero(float(v), casas, milhar=False)]
    assert sensiveis, (
        f"{chave[0]}:{chave[1]}: nenhum dos {len(sitio.grade)} valores da grade alcanca o regime em que "
        f"o agrupamento aparece com {casas} casa(s), isto e |v| >= 999,95."
    )
    assert max(abs(float(v)) for v in sensiveis) >= 999.95


@pytest.mark.parametrize("chave", sorted(DOMINIO_LIMITADO),
                         ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_o_sitio_de_dominio_limitado_nao_alcanca_o_agrupamento(chave):
    """Sitio cujo valor nao passa de cem nao pode ser afetado pela escolha de agrupamento.

    Afirmar isso e melhor do que exigir dele uma sensibilidade que o dominio impede: sem este caso, a
    classificacao "dominio limitado" seria palavra, e no dia em que o teto subir (um percentual que
    passe de mil, por exemplo) ninguem ficaria sabendo.
    """
    teto, casas, motivo = DOMINIO_LIMITADO[chave]
    assert len(motivo) > 40, f"{chave}: motivo curto demais"
    assert formato.numero(teto, casas) == formato.numero(teto, casas, milhar=False), (
        f"{chave[0]}:{chave[1]}: no teto declarado ({teto}) o agrupamento JA muda o texto, entao o "
        f"dominio deixou de ser limitado e o sitio precisa de piso de sensibilidade."
    )
    assert teto < 999.95, f"{chave}: o teto declarado alcanca o regime do agrupamento"


def test_todo_sitio_sem_agrupamento_esta_numa_das_duas_classes():
    """A classificacao e conferida contra o FONTE: sitio com `milhar=False` cai numa das duas.

    Sem isto, as duas listas seriam mais tabelas a mao a se desatualizar em silencio, e um sitio sem
    agrupamento fora delas ficaria sem piso de cegueira nenhum.
    """
    from formato_sitios import FORMAS_DECLARADAS

    com_milhar_desligado = {(arquivo, dono) for arquivo, dono, _funcao, _casas, milhar, _minimo
                            in FORMAS_DECLARADAS if milhar == "nao"}
    classificados = set(PISO_DE_AGRUPAMENTO) | set(DOMINIO_LIMITADO) | set(AGRUPAMENTO_DINAMICO)
    faltando = sorted(com_milhar_desligado - classificados - set(SEM_CASO))
    assert not faltando, (
        f"sitio(s) com `milhar=False` no fonte e sem piso de cegueira de grade: {faltando}. Ou ele e "
        "sensivel ao agrupamento (PISO_DE_AGRUPAMENTO), ou o dominio dele e limitado (DOMINIO_LIMITADO)."
    )
    sobrando = sorted(classificados - com_milhar_desligado)
    assert not sobrando, (
        f"sitio(s) classificados como sem agrupamento que nao tem mais `milhar=False`: {sobrando}. Se o "
        "agrupamento foi ligado de proposito, isso e mudanca de comportamento e precisa de decisao."
    )
    assert not (set(PISO_DE_AGRUPAMENTO) & set(DOMINIO_LIMITADO)), "sitio nas duas classes"
    assert not (set(AGRUPAMENTO_DINAMICO) & (set(PISO_DE_AGRUPAMENTO) | set(DOMINIO_LIMITADO))), (
        "sitio classificado como dinamico E com piso ou teto"
    )


# ------------------------------------------------------------------------------------------------
# A PROPRIEDADE DO INSTRUMENTO: mude o comportamento de um sitio e o caso dele fica VERMELHO.
#
# Esta e a escolha do item 4, dita em voz alta: o CASO POR SITIO passa a ser a prova de equivalencia, e
# `FORMAS_DECLARADAS` deixa de se-lo. A tabela pinada continua existindo e continua util -- ela pega
# mudanca da FORMA ESCRITA da chamada, e foi ela que nomeou os tres sitios quando eu os reverti --,
# mas ela nunca mais e apresentada como prova de que o texto nao mudou. Ela nao pode: ela so sabe o que
# a chamada nova diz, e o defeito era exatamente esse.
#
# Os dois casos abaixo mutam o PRODUTO em memoria e exigem que o caso por sitio reprove. Eles cobrem as
# duas classes que a auditoria separou:
#
#   FORMA  -- ligar o agrupamento que a forma antiga nao tinha (o A1, o A2 e o N2);
#   VALOR  -- somar 1 ao numero impresso (as 14 mutacoes que sobreviveram a suite inteira).
#
# Mutar em memoria, e nao em arquivo, e de proposito: o caso roda dentro da propria suite, sem worktree
# descartavel, entao a propriedade fica presa no CI e nao num roteiro que alguem lembra de rodar.
MUTAVEIS = tuple(chave for chave in sorted(PISO_DE_AGRUPAMENTO)
                 if not SITIOS[chave].diverge_de_proposito)


@pytest.mark.parametrize("chave", MUTAVEIS, ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_ligar_o_agrupamento_num_sitio_deixa_o_caso_vermelho(chave, monkeypatch):
    """MUTACAO DE FORMA: `milhar=False` passa a ser ignorado, e o caso daquele sitio tem de reprovar.

    E a regressao exata do A1 e do A2 -- o agrupamento ligado onde a forma antiga nao agrupava --
    aplicada de propriedade, e nao de novo a mao. Se este caso passar, o instrumento voltou a poder ser
    satisfeito por um sitio cujo comportamento mudou, que e o defeito que esta rodada fecha.
    """
    original = formato.numero

    def sempre_agrupa(valor, casas=2, *, milhar=True, minimo=None, idioma=formato.IDIOMA_PADRAO):
        return original(valor, casas, milhar=True, minimo=minimo, idioma=idioma)

    monkeypatch.setattr(formato, "numero", sempre_agrupa)
    sitio = SITIOS[chave]
    divergem = [v for v in sitio.grade if sitio.antigo(v) != sitio.atual(v)]
    assert divergem, (
        f"{chave[0]}:{chave[1]}: com o agrupamento ligado a forca, o caso CONTINUOU concordando com a "
        "forma de 27d43df. Ou a grade nao alcanca o regime do agrupamento (veja o piso de cegueira), ou "
        "o caso parou de invocar o produto e passou a comparar duas reimplementacoes -- que foi "
        "exatamente como a prova anterior deixou tres sitios mudarem o portugues entregue."
    )


@pytest.mark.parametrize("chave", MUTAVEIS, ids=lambda c: f"{c[0].split('/')[-1]}:{c[1]}")
def test_somar_um_ao_numero_de_um_sitio_deixa_o_caso_vermelho(chave, monkeypatch):
    """MUTACAO DE VALOR: o numero impresso muda, e o caso daquele sitio tem de reprovar.

    A auditoria mediu que mudar o valor que o cliente le sobrevivia em 14 de 21 sitios -- em tres deles
    deixando 434, 404 e 359 testes verdes. A causa era a prova comparar FORMA com FORMA: as duas
    reimplementacoes andavam juntas e a mutacao passava no meio. Como `atual` invoca o produto, somar 1
    la dentro desloca so um dos lados.
    """
    original = formato.numero

    def soma_um(valor, casas=2, *, milhar=True, minimo=None, idioma=formato.IDIOMA_PADRAO):
        return original(valor + 1, casas, milhar=milhar, minimo=minimo, idioma=idioma)

    monkeypatch.setattr(formato, "numero", soma_um)
    sitio = SITIOS[chave]
    divergem = [v for v in sitio.grade if sitio.antigo(v) != sitio.atual(v)]
    assert divergem, (
        f"{chave[0]}:{chave[1]}: somar 1 ao numero que o sitio imprime NAO deixou o caso vermelho. O "
        "caso deixou de invocar o produto, e com isso parou de medir o valor entregue."
    )
