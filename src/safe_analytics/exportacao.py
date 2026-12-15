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

from . import formato, mapas
from .acompanhamento import value_of
from .analysis import chart_series, compatible_charts

VIEWER = Path(__file__).parent / "web_painel" / "painel.html"
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
TABLE = "base"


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

    `idioma` chega por parametro e entra no `payload` para o `painel.jsx` poder le-lo. O TEXTO do
    painel continua em portugues neste passo: a superficie de painel esta declarada FORA do recorte
    do passo 6 (`painel.jsx`, o README do Power BI e os titulos de painel gravados), com condicao de
    saida no passo 8 ou 9. O parametro chega agora para nao existir um segundo caminho no dia em que
    o painel for migrado.
    """
    if not VIEWER.exists():
        raise ValueError("O visualizador do painel não foi compilado.")
    page = VIEWER.read_text(encoding="utf-8")
    folder = VIEWER.parent
    script = re.search(r'<script type="module" crossorigin src="\./(assets/[^"]+\.js)"></script>', page)
    style = re.search(r'<link rel="stylesheet" crossorigin href="\./(assets/[^"]+\.css)">', page)
    if not script or not style:
        raise ValueError("O visualizador do painel está incompleto.")
    code = (folder / script.group(1)).read_text(encoding="utf-8")
    css = (folder / style.group(1)).read_text(encoding="utf-8")
    data = json.dumps({**payload(doc), "idioma": idioma}, ensure_ascii=False, default=str).replace("</", "<\\/").replace("<!--", "<\\!--")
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


POWER_QUERY = """// Cole no Power BI: Página Inicial > Obter dados > Consulta em branco > Editor avançado.
// Troque o caminho abaixo pela pasta onde você extraiu este pacote e chame a consulta de "base".
let
    Pasta = "C:\\Pasta\\do\\pacote\\",
    Fonte = Parquet.Document(File.Contents(Pasta & "base.parquet"))
in
    Fonte
"""


def _readme(doc: dict, measures: list, idioma: str = formato.IDIOMA_PADRAO) -> str:
    period = (doc.get("negocio") or {}).get("periodo") or {}
    return "\n".join([
        f"Pacote para Power BI · {doc['nome']}",
        f"Gerado pelo Safe Analytics em {formato.data_hora(datetime.now(), idioma=idioma)}. Documento confidencial.",
        "",
        "Conteúdo",
        "- base.parquet: base protegida e higienizada, a mesma usada na análise.",
        "- base_dicionario.csv: o que cada coluna significa e o que foi ajustado.",
        "- carregar.pq: consulta do Power Query que lê a base.",
        "- medidas.dax: os indicadores da análise, com o mesmo período e as mesmas exclusões.",
        "- indicadores_referencia.csv: os valores calculados pelo Safe Analytics, para conferir.",
        "- painel.html: o painel da análise, para abrir no navegador.",
        "",
        "Como montar",
        "1. Extraia o pacote numa pasta.",
        "2. No Power BI Desktop: Página Inicial > Obter dados > Consulta em branco > Editor avançado. Cole o conteúdo de carregar.pq,",
        "   troque o caminho da pasta e renomeie a consulta para base. Clique em Fechar e aplicar.",
        "3. Em Modelagem > Nova medida, cole cada medida de medidas.dax, uma de cada vez.",
        "4. Monte um cartão com cada medida e confira com indicadores_referencia.csv. Os valores devem coincidir.",
        "",
        f"Período das medidas: {period.get('rotulo', 'base inteira')}. Para outro período, altere as datas dentro das medidas.",
        "Os filtros e segmentações do Power BI se aplicam às medidas normalmente.",
        f"Medidas incluídas: {len(measures)}.",
    ]) + "\n"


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
        package.writestr("carregar.pq", POWER_QUERY)
        package.writestr("medidas.dax", "\n".join(dax))
        package.writestr("indicadores_referencia.csv", ("\ufeff" if dialeto.bom else "") + reference.getvalue())
        package.writestr("painel.html", html)
        package.writestr("LEIA-ME.txt", _readme(doc, measures, idioma))
    return buffer.getvalue()
