"""Exporta o painel para encaminhar junto com o relatorio: HTML autocontido e pacote para Power BI.

O HTML leva so os resultados agregados dos paineis, com o visualizador embutido no proprio arquivo:
abre sem servidor, sem internet e sem chamadas externas. O pacote para Power BI leva a base
higienizada, o carregamento em Power Query e as medidas em DAX equivalentes aos indicadores.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import formato, mapas, mensagens
from .acompanhamento import value_of
from .analysis import chart_series, compatible_charts

VIEWER = Path(__file__).parent / "web_painel" / "painel.html"
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
TABLE = "base"

# A FAMILIA DO CROMO DO PAINEL HTML, e o RECORTE do catalogo que o arquivo embute.
#
# POR QUE UMA FAMILIA SO, E POR QUE ELA E O RECORTE INTEIRO. O painel exportado embute o catalogo junto
# do dado porque ele e autocontido -- ele nao faz chamada externa nenhuma --, e catalogo embutido e
# peso no arquivo que o cliente abre. Entao o que entra e so o que o `painel.jsx` LE, e o que ele le e
# so o cromo: titulo de painel, legenda, conclusoes e limites chegam ao payload JA RENDERIZADOS, no
# idioma da analise, pelo irmao `{chave, args}` que o cofre guarda (veja `service._readable`).
#
# O RECORTE E DERIVADO, e a derivacao e por PREFIXO sobre o catalogo -- nunca uma lista de chaves aqui.
# Chave nova na familia entra sozinha; chave que sai, sai sozinha. O produto nao tem como parsear JSX em
# tempo de execucao, entao a OUTRA metade da prova e de teste:
# `tests/test_painel_html_por_idioma.py` deriva do `painel.jsx` -- pelo mesmo parser que COMPILA a tela
# -- o conjunto de chaves que o painel cita, e exige IGUALDADE com este recorte nos dois sentidos.
# Chave que o painel le e nao esta no recorte reprova nomeando; chave no recorte que o painel nao le
# reprova tambem, porque recorte que cresce sozinho vira o catalogo inteiro com outro nome.
FAMILIA_DO_CROMO = "painel_html."


def catalogo_do_painel(idioma: str = formato.IDIOMA_PADRAO) -> dict:
    """O recorte do catalogo que o painel embute: so a familia do cromo, so neste idioma.

    A QUEDA PARA O PORTUGUES E POR CHAVE, e ela e a divida DECLARADA desta superficie, nao um acidente:
    chave da familia que o idioma pedido ainda nao tem sai em portugues, e o conjunto das que caem e
    exatamente `pendentes.painel` daquele catalogo -- afirmado por igualdade em
    `tests/test_painel_html_por_idioma.py`. Sem a queda, o painel em ingles estouraria na primeira
    chave; com ela, ele sai como a E2a entrega: conteudo no idioma da analise e cromo ainda em
    portugues ate o dono revisar a traducao. E por isso que `IDIOMAS_DISPONIVEIS` nao muda: o portao le
    `pendentes.resumo`, e so ele.
    """
    padrao = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
    escolhido = mensagens.CATALOGOS.get(idioma, padrao)
    return {"mensagens": {chave: escolhido.mensagens.get(chave, texto)
                          for chave, texto in padrao.mensagens.items()
                          if chave.startswith(FAMILIA_DO_CROMO)}}


def payload(doc: dict) -> dict:
    """O que o painel exportado mostra. Sem SQL, sem base e sem chave de pseudonimo."""
    result = doc["resultado"]
    identity = doc.get("identificacao") or {}
    business = doc.get("negocio") or {}
    panels = [{key: panel[key] for key in ("id", "titulo", "tipo", "visual", "secao", "comentario") if key in panel} for panel in doc["paineis"]]
    results = {panel["id"]: {key: value for key, value in (result["paineis"].get(panel["id"]) or {}).items() if key in ("colunas", "linhas", "erro")}
               for panel in doc["paineis"]}
    return {
        "malhas": meshes(doc),
        "nome": doc["nome"], "objetivo": doc.get("objetivo") or "",
        "identificacao": {key: identity.get(key) for key in ("empresa", "analista", "cargo", "logo")},
        "linhas": result["perfil"]["linhas"], "atualizado_em": result["atualizado_em"], "versao": result["versao"], "fonte_hash": result["fonte_hash"],
        "exportado_em": datetime.now(timezone.utc).isoformat(),
        "negocio": {key: business.get(key) for key in ("periodo", "conclusoes", "limites")},
        "paineis": panels, "resultados": results, "metas": doc.get("metas") or {},
    }


def meshes(doc: dict) -> dict:
    """So a parte da malha do IBGE que os paineis em mapa usam, para o arquivo continuar abrindo sem internet."""
    states: dict[str, set[str]] = {}
    for panel in doc["paineis"]:
        result = doc["resultado"]["paineis"].get(panel["id"]) or {}
        if panel.get("tipo") != "mapa" or result.get("erro") or "mapa" not in compatible_charts(panel, result):
            continue
        labels = chart_series(panel, result, apply_limit=False)["rotulos"]
        level = mapas.map_level(labels, chart_series(panel, result, apply_limit=False)["x"])
        states.setdefault(level, set()).update(mapas.states_of(level, labels))
    return {level: mapas.subset(level, codes) for level, codes in states.items()}


def _inline(text: str) -> str:
    # Evita que o conteudo feche a tag <script> antes da hora.
    return text.replace("</script", "<\\/script").replace("<!--", "<\\!--")


def dashboard_html(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """O painel HTML autocontido.

    `idioma` chega por parametro, entra no payload e governa TRES coisas desde a E2a do plano do
    pos-passo 7: o recorte do catalogo que o arquivo embute (veja `catalogo_do_painel`), o idioma em
    que `painel.jsx` renderiza o cromo, e o `lang` do `<html>`.

    O `lang` NAO E DETALHE, e por isso ele sai do mesmo valor e nao de uma segunda fonte: e por ele que
    o leitor de tela escolhe a voz e o navegador escolhe a hifenizacao. Ate `84b2dd1` ele era `pt-BR`
    fixo no molde, e um painel em ingles era lido em voz portuguesa.

    O TEXTO DO CONTEUDO ja chegava no idioma da analise antes desta PR -- titulo, legenda, conclusoes e
    limites sao renderizados pelo irmao `{chave, args}` em `service._readable`, com a porta de tras de
    la para o que foi gravado sem irmao. O que faltava era o CROMO, e e ele que o recorte traz.
    """
    if not VIEWER.exists():
        raise ValueError("O visualizador do painel não foi compilado.")
    page = VIEWER.read_text(encoding="utf-8")
    folder = VIEWER.parent
    script = re.search(r'<script type="module" crossorigin src="\./(assets/[^"]+\.js)"></script>', page)
    style = re.search(r'<link rel="stylesheet" crossorigin href="\./(assets/[^"]+\.css)">', page)
    lang = re.search(r'<html lang="([^"]*)">', page)
    if not script or not style or not lang:
        raise ValueError("O visualizador do painel está incompleto.")
    code = (folder / script.group(1)).read_text(encoding="utf-8")
    css = (folder / style.group(1)).read_text(encoding="utf-8")
    data = json.dumps({**payload(doc), "idioma": idioma, "catalogo": catalogo_do_painel(idioma)},
                      ensure_ascii=False, default=str).replace("</", "<\\/").replace("<!--", "<\\!--")
    # SO O VALOR DO ATRIBUTO E TROCADO, pela POSICAO que o grupo casou -- e nao por uma tag remontada
    # com f-string. Remontar a tag poria `<html lang="` como literal do produto, e literal de MARCACAO
    # escrito em pedaco nao cai em forma tecnica nenhuma do inventario: ele entraria na gaveta FORA e
    # faria o painel parecer dever uma frase que ninguem le. Alargar a regra da gaveta para aceita-lo
    # seria pior -- veja `tests/inventario_de_texto.py::FORMAS_TECNICAS`.
    inicio, fim = lang.span(1)
    page = page[:inicio] + idioma + page[fim:]
    title = re.sub(r"[<>&\"]", "", doc["nome"])[:120]
    head = (f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n    <title>{title} · Safe Analytics</title>\n'
            f"    <style>{css}</style>")
    page = page.replace(script.group(0), "").replace(style.group(0), "").replace("<title>Painel</title>", head)
    body = f'<script id="dados" type="application/json">{data}</script>\n    <script type="module">{_inline(code)}</script>\n  </body>'
    return page.replace("</body>", body, 1)


# Power BI
def _col(name: str) -> str:
    return f"{TABLE}[{name.replace(']', ']]')}]"


def _date(iso: str) -> str:
    year, month, day = (int(part) for part in iso[:10].split("-"))
    return f"DATE({year}, {month}, {day})"


def _text(value: str) -> str:
    return '"' + str(value).replace('"', '""') + '"'


def dax_measures(business: dict) -> list[tuple[str, str, str]]:
    """Medidas com o mesmo periodo e as mesmas exclusoes dos indicadores do Safe Analytics."""
    roles = business.get("papeis") or {}
    period = business.get("periodo") or {}
    conditions = []
    if roles.get("data_evento") and period.get("inicio"):
        d = _col(roles["data_evento"])
        conditions.append(f"{d} >= {_date(period['inicio'])} && {d} < {_date(period['fim'])}")
    if roles.get("status") and business.get("perdidos"):
        conditions.append(f"NOT ({_col(roles['status'])} IN {{ {', '.join(_text(item) for item in business['perdidos'])} }})")
    if roles.get("valor"):
        conditions.append(f"NOT ISBLANK({_col(roles['valor'])})")
    rule = " && ".join(conditions) or "TRUE()"
    valid = f"FILTER({TABLE}, {rule})"
    measures: list[tuple[str, str, str]] = []
    order = f"DISTINCTCOUNTNOBLANK({_col(roles['pedido'])})" if roles.get("pedido") else f"COUNTROWS({TABLE})"
    measures.append(("Pedidos efetivos", f"CALCULATE({order}, {valid})", "n_pedidos"))
    if roles.get("valor"):
        value = _col(roles["valor"])
        measures.append(("Faturamento", f"CALCULATE(SUM({value}), {valid})", "n_vendas"))
        measures.append(("Ticket médio", "DIVIDE([Faturamento], [Pedidos efetivos])", "n_ticket"))
        if roles.get("frete"):
            measures.append(("Frete sobre o faturamento (%)", f"DIVIDE(CALCULATE(SUM({_col(roles['frete'])}), {valid}), [Faturamento]) * 100", "n_frete_pct"))
    if roles.get("cliente"):
        client = _col(roles["cliente"])
        measures.append(("Clientes", f"CALCULATE(DISTINCTCOUNTNOBLANK({client}), {valid})", "n_clientes"))
        if roles.get("pedido"):
            measures.append(("Recompra (%)", (
                f"VAR pares = SUMMARIZE({valid}, {client}, {_col(roles['pedido'])})\n"
                f"VAR porCliente = GROUPBY(pares, {client}, \"pedidos\", COUNTX(CURRENTGROUP(), 1))\n"
                f"VAR validos = FILTER(porCliente, NOT ISBLANK({client}))\n"
                "RETURN DIVIDE(COUNTROWS(FILTER(validos, [pedidos] >= 2)), COUNTROWS(validos)) * 100"), "n_recompra"))
    if roles.get("data_entrega") and roles.get("data_evento"):
        delivered, sold = _col(roles["data_entrega"]), _col(roles["data_evento"])
        measures.append(("Prazo de entrega mediano (dias)", f"MEDIANX(FILTER({TABLE}, {rule} && NOT ISBLANK({delivered})), DATEDIFF({sold}, {delivered}, DAY))", "n_prazo"))
        if roles.get("data_prometida"):
            promised = _col(roles["data_prometida"])
            done = f"{rule} && NOT ISBLANK({delivered})"
            measures.append(("Entregas com atraso (%)", (f"DIVIDE(COUNTROWS(FILTER({TABLE}, {done} && NOT ISBLANK({promised}) && TRUNC({delivered}) > TRUNC({promised}))), "
                                                         f"COUNTROWS(FILTER({TABLE}, {done}))) * 100"), "n_atraso"))
    if roles.get("nota"):
        measures.append(("Nota média", f"CALCULATE(AVERAGE({_col(roles['nota'])}), {valid})", "n_nota"))
    return measures


# O COMENTARIO DA CONSULTA, POR CHAVE -- e a marca de comentario fica NO SITIO.
#
# `// ` nao e texto: e a sintaxe de comentario da linguagem M, e uma traducao que a perdesse quebraria
# a consulta na mao do cliente em vez de sair errada em prosa. Ela tambem nao tem letra nenhuma, entao
# nao entra no universo do inventario -- dito aqui para a contagem nao parecer incompleta.
MARCA_DE_COMENTARIO = "// "

# As duas linhas do comentario, por sufixo de chave e NA ORDEM EM QUE SAEM. Mesma divisao do LEIA-ME:
# o texto mora no catalogo e a montagem mora aqui.
LINHAS_DO_COMENTARIO = ("cole", "caminho")

# O CORPO DA CONSULTA, sem o comentario. Nao ha o que traduzir nele: `let`, `in` e `Parquet.Document`
# sao a linguagem, e o caminho que ele carrega e o de EXEMPLO que a segunda linha do comentario manda
# trocar pela pasta de quem abriu o pacote -- ele nao nomeia maquina nenhuma. O corpo sai IGUAL em
# todo idioma, e e por isso que `power_query` concatena em vez de interpolar.
POWER_QUERY_CODIGO = """let
    Pasta = "C:\\Pasta\\do\\pacote\\",
    Fonte = Parquet.Document(File.Contents(Pasta & "base.parquet"))
in
    Fonte
"""


def power_query(idioma: str = formato.IDIOMA_PADRAO) -> str:
    """A consulta entregue em `carregar.pq`: comentario no idioma da analise, corpo igual em todos.

    A QUEDA PARA O PORTUGUES E A MESMA DE `catalogo_do_painel`, por chave e dentro de `mensagens.t`:
    enquanto o idioma pedido nao tiver as duas chaves, o comentario sai em portugues e o conjunto das
    que caem e exatamente a parte de `pendentes.painel` com este prefixo.
    """
    linhas = [MARCA_DE_COMENTARIO + mensagens.t(f"exportacao.power_query.{sufixo}", idioma)
              for sufixo in LINHAS_DO_COMENTARIO]
    return "\n".join(linhas) + "\n" + POWER_QUERY_CODIGO


# O LEIA-ME DO PACOTE, LINHA POR LINHA, POR SUFIXO DE CHAVE -- e a ORDEM das linhas mora aqui.
#
# POR QUE A ORDEM MORA NO PRODUTO E O TEXTO NO CATALOGO. O catalogo e um mapa de chave para frase e
# nao tem ordem; derivar a ordem das linhas da ordem das chaves no arquivo faria o LEIA-ME entregue
# mudar de forma por causa de uma reorganizacao do JSON. Entao o texto sai do catalogo, no idioma da
# analise, e a montagem -- quais linhas, em que ordem, com que linha em branco entre os blocos -- e do
# sitio, como ja e no resumo e no dossie.
#
# `""` E A LINHA EM BRANCO, e ela NAO e chave: linha vazia nao tem o que traduzir, e po-la no catalogo
# criaria uma chave cujo valor certo e o vazio -- exatamente o tipo de chave que a pagina de revisao do
# dono nao tem como revisar.
#
# A ULTIMA LINHA E A UNICA NOVA DESTA PR (`nomes_de_medida`), e ela e requisito e nao enfeite: sem
# ela o pacote em ingles pareceria MEIO PRONTO -- medidas em portugues no meio de um pacote em
# ingles -- em vez de deliberadamente estavel. Veja a decisao 4 do dono em `tests/pinos_painel.py`.
LINHAS_DO_README = (
    "capa", "gerado", "",
    "conteudo", "item_base", "item_dicionario", "item_consulta", "item_medidas",
    "item_referencia", "item_painel", "",
    "como_montar", "passo_extrair", "passo_consulta", "passo_consulta_continuacao",
    "passo_medidas", "passo_conferir", "",
    "periodo", "filtros", "total_de_medidas", "nomes_de_medida",
)


def _readme(doc: dict, measures: list, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """O LEIA-ME do pacote, no idioma da analise: uma chave de catalogo por linha.

    A PORTA DE TRAS E DUPLA AQUI, e as duas metades sao diferentes:

      1. CHAVE QUE O IDIOMA AINDA NAO TEM cai para o portugues dentro de `mensagens.t`, e o conjunto
         das que caem e exatamente a parte de `pendentes.painel` com estes prefixos -- afirmado por
         igualdade em `tests/test_pacote_do_power_bi_por_idioma.py`. Sem a queda, o pacote em ingles
         estouraria na primeira chave.
      2. O QUE VEM GRAVADO SAI COMO ESTA. O nome da analise e dado AUTORAL, e o rotulo do periodo o
         cofre guarda como texto pronto em `negocio.periodo.rotulo`, sem irmao `{chave, args}`: um
         pacote gerado de analise gravada antes desta PR continua escrevendo aquele rotulo em
         portugues, e e assim que tem de ser.
    """
    period = (doc.get("negocio") or {}).get("periodo") or {}
    # `.get` COM PADRAO, e nao `or`: o comportamento de `b7b0df1` cai para `base inteira` quando a
    # CHAVE falta, e entrega o vazio quando ela existe vazia. Trocar por `or` mudaria o LEIA-ME de uma
    # analise sem rotulo gravado, que e portugues entregue.
    janela = period.get("rotulo", mensagens.t("exportacao.readme.periodo_inteiro", idioma))
    argumentos: dict[str, dict] = {
        "capa": {"dado_nome": doc["nome"]},
        "gerado": {"dado_momento": formato.data_hora(datetime.now(), idioma=idioma)},
        "periodo": {"dado_janela": janela},
        # O NUMERO PASSA POR `formato`, e nao por `str()`. Em portugues as duas escrevem o mesmo texto
        # (o conjunto de medidas e fechado: nove no maximo, e nenhuma convencao agrupa um digito), e a
        # diferenca e de divida: `str()` poria mais um argumento vivo no furo que
        # `tests/test_catalogo_do_resumo.py` conta, e `milhar=False` deixa a convencao do idioma com a
        # ultima palavra, que e o conserto e nao a divida.
        "total_de_medidas": {
            "num_total": formato.numero(len(measures), 0, milhar=False, idioma=idioma)},
    }
    linhas = ["" if not sufixo
              else mensagens.t(f"exportacao.readme.{sufixo}", idioma, **argumentos.get(sufixo, {}))
              for sufixo in LINHAS_DO_README]
    return "\n".join(linhas) + "\n"


def powerbi_package(doc: dict, base_file: Path, dictionary_file: Path, html: str,
                    idioma: str = formato.IDIOMA_PADRAO) -> bytes:
    """Monta o .zip em memoria. A base ja vem exportada pela rotina de exportacao da base."""
    business = doc.get("negocio") or {}
    measures = dax_measures(business)
    results = doc["resultado"]["paineis"]
    titles = {panel["id"]: panel for panel in doc["paineis"]}
    dax = ["// Medidas do Safe Analytics. Em Modelagem > Nova medida, cole uma de cada vez.", ""]
    dax += [f"{name} =\n{expression}\n" for name, expression, _panel in measures]
    reference = io.StringIO()
    # As tres escolhas do CSV entregue (separador, decimal e BOM) saem do dialeto, e nao de
    # literais espalhados: o passo 2 unificou a convencao e o passo 5 passa a nomea-la num lugar so.
    dialeto = formato.dialeto_csv(idioma)
    writer = csv.writer(reference, delimiter=dialeto.separador)
    writer.writerow(["medida", "valor_safe_analytics", "unidade"])
    for name, _expression, panel_id in measures:
        value = value_of(results.get(panel_id))
        visual = (titles.get(panel_id) or {}).get("visual") or {}
        unit = (visual.get("prefixo") or visual.get("sufixo") or "").strip()
        text = "" if value is None else str(int(value)) if float(value).is_integer() else str(value).replace(".", dialeto.decimal)
        writer.writerow([name, text, unit])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.write(base_file, "base.parquet")
        package.write(dictionary_file, "base_dicionario.csv")
        package.writestr("carregar.pq", power_query(idioma))
        package.writestr("medidas.dax", "\n".join(dax))
        package.writestr("indicadores_referencia.csv", ("\ufeff" if dialeto.bom else "") + reference.getvalue())
        package.writestr("painel.html", html)
        package.writestr("LEIA-ME.txt", _readme(doc, measures, idioma))
    return buffer.getvalue()
