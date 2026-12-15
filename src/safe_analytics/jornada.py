"""Apoio ao analista em cada etapa: previa da fonte, conferencia antes da entrega, historico e SQL exportavel.

Tudo por regras fixas. A previa e a conferencia so mostram contagens e nomes de colunas na trilha
de auditoria; os valores da previa aparecem apenas na tela local, com dados pessoais mascarados.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from . import formato
from .acompanhamento import value_of
from .analysis import run_panel
from .connectors import ALL_SHEETS, VIEW_NAME
from .privacy import detect_personal, personal_columns
from .report import small_groups

PREVIEW_ROWS = 20
MAX_DUPLICATE_CHECK = 5_000_000
MAX_HISTORY = 30
AUTO_HEADER = re.compile(r"^(column|col|unnamed|campo|f)_?\d+$", re.IGNORECASE)


def _cell(value):
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return str(value)[:120]


def preview(source, path: str | None = None, sheet: str | None = None) -> dict:
    """Colunas, primeiras linhas e repeticoes, antes de qualquer protecao ou limpeza."""
    cursor = source.con.execute(f"SELECT * FROM {VIEW_NAME} LIMIT {PREVIEW_ROWS}")
    columns = [item[0] for item in cursor.description]
    rows = cursor.fetchall()
    total = source.con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    duplicates = None
    if total <= MAX_DUPLICATE_CHECK:
        duplicates = total - source.con.execute(f"SELECT count(*) FROM (SELECT DISTINCT * FROM {VIEW_NAME})").fetchone()[0]
    personal = {item["coluna"]: item["categoria"] for item in detect_personal(source) if item.get("categoria")}
    # Dados pessoais aparecem mascarados ja na previa: a decisao de mostrar e da etapa seguinte.
    masked = [[("•••" if columns[index] in personal and value is not None else _cell(value)) for index, value in enumerate(row)] for row in rows]
    warnings = []
    if columns and sum(1 for name in columns if AUTO_HEADER.match(str(name)) or not str(name).strip()) > len(columns) / 2:
        warnings.append("Os nomes das colunas parecem automáticos. O cabeçalho pode não estar na primeira linha: ajuste Linhas antes do cabeçalho.")
    if duplicates and sheet == ALL_SHEETS:
        warnings.append(f"{duplicates} linhas se repetem, provavelmente porque as abas se sobrepõem num período. "
                        "Ligue Remover linhas totalmente duplicadas na etapa 3 para não contar essas vendas duas vezes.")
    elif duplicates:
        warnings.append(f"{duplicates} linhas são cópias exatas de outras. Avalie ligar Remover linhas totalmente duplicadas na etapa 3.")
    if total == 0:
        warnings.append("A fonte não tem nenhuma linha.")
    sheets = []
    if path and re.search(r"\.xls[xm]$", str(path), re.IGNORECASE) and Path(path).is_file():
        try:
            from openpyxl import load_workbook
            book = load_workbook(path, read_only=True)
            sheets = list(book.sheetnames)
            book.close()
        except Exception:  # Arquivo protegido ou corrompido: a abertura normal mostrara o erro.
            sheets = []
        if len(sheets) > 1 and sheet != ALL_SHEETS:
            warnings.append(f"Este Excel tem {len(sheets)} abas e a análise usa só uma ({sheets[0]}, se nenhuma for escolhida). "
                            "Se cada aba é um período ou uma parte da mesma tabela, escolha Todas as abas para empilhar.")
    from .capacidade import notice
    size = notice(total, len(columns), _text_file(path))
    return {"colunas": columns, "linhas": masked, "total": total, "duplicadas": duplicates, "pessoais": personal, "abas": sheets, "avisos": warnings, "tamanho": size}


def _item(key: str, text: str, state: str, detail: str = "") -> dict:
    return {"id": key, "texto": text, "situacao": state, "detalhe": detail}


def checklist(doc: dict, manual: list[dict] | None = None) -> list[dict]:
    """Conferencia antes de entregar. Situacao: ok, atencao ou critico."""
    result = doc.get("resultado") or {}
    panels = result.get("paineis") or {}
    business = doc.get("negocio") or {}
    items = []
    if business.get("papeis"):
        items.append(_item("colunas", "Significado das colunas confirmado", "ok" if doc.get("papeis_conferidos") else "atencao",
                           "" if doc.get("papeis_conferidos") else "Confirme valor, data, cliente e pedido: todos os indicadores dependem disso."))
    critical = [w["texto"] for w in business.get("avisos_papeis") or [] if w["severidade"] == "critico"]
    if critical:
        items.append(_item("avisos_colunas", "Avisos graves sobre as colunas", "critico", critical[0]))
    period = business.get("periodo") or {}
    if period.get("meses_excluidos"):
        items.append(_item("periodo", f"Período analisado: {period['rotulo']}", "atencao",
                           f"{len(period['meses_excluidos'])} meses ficaram fora. Confira se o período é o que o cliente espera."))
    elif period:
        items.append(_item("periodo", f"Período analisado: {period['rotulo']}", "ok"))
    errors = [panel["titulo"] for panel in doc.get("paineis") or [] if (panels.get(panel["id"]) or {}).get("erro")]
    items.append(_item("erros", "Painéis sem erro", "critico" if errors else "ok", f"Com erro: {', '.join(errors[:3])}." if errors else ""))
    small = [panel["titulo"] for panel in doc.get("paineis") or [] if panels.get(panel["id"]) and small_groups(panels[panel["id"]], panel)]
    items.append(_item("grupos", "Grupos com registros suficientes", "atencao" if small else "ok",
                       f"Grupos com menos de 30 registros em: {', '.join(small[:3])}." if small else ""))
    columns = [c["nome"] for c in (result.get("perfil") or {}).get("detalhe_colunas", []) if c["classe"] != "protegida" and not c.get("pseudonimizada")]
    kept = personal_columns(columns)
    items.append(_item("pessoais", "Dados pessoais protegidos", "critico" if kept else "ok",
                       f"Colunas sem máscara que podem ser pessoais: {', '.join(kept[:4])}." if kept else ""))
    current = result.get("fonte_hash")
    stale = [item for item in doc.get("investigacoes") or [] if item.get("no_relatorio", True) and item.get("fonte_hash") != current]
    items.append(_item("perguntas", "Respostas do relatório atualizadas", "atencao" if stale else "ok",
                       f"{len(stale)} respostas foram calculadas com dados antigos." if stale else ""))
    items.append(_item("objetivo", "Pergunta do negócio registrada", "ok" if doc.get("objetivo") else "atencao",
                       "" if doc.get("objetivo") else "Registre o que o cliente precisa responder. Ela abre o relatório."))
    if manual:
        items.append(_item("manuais", "Painéis alterados ou criados à mão", "atencao", f"{len(manual)} painéis não vêm das regras automáticas. Revise a consulta de cada um."))
    return items


def snapshot(doc: dict, panels: dict) -> dict:
    """Valores dos indicadores nesta versao dos dados, para mostrar o que mudou depois."""
    values = {panel["id"]: value_of(panels.get(panel["id"])) for panel in doc.get("paineis") or [] if panel["tipo"] == "indicador"}
    return {"versao": (doc.get("resultado") or {}).get("versao"), "atualizado_em": (doc.get("resultado") or {}).get("atualizado_em"),
            "valores": {key: value for key, value in values.items() if value is not None}}


def remember(doc: dict) -> None:
    entry = snapshot(doc, (doc.get("resultado") or {}).get("paineis") or {})
    history = [item for item in doc.get("historico") or [] if item["versao"] != entry["versao"]]
    doc["historico"] = [entry, *history][:MAX_HISTORY]


def differences(doc: dict, version: int | None = None) -> dict:
    """Indicador a indicador, a versao atual contra outra versao guardada."""
    history = doc.get("historico") or []
    if len(history) < 2:
        return {"versoes": [item["versao"] for item in history], "linhas": []}
    current = history[0]
    other = next((item for item in history if item["versao"] == version), history[1]) if version else history[1]
    titles = {panel["id"]: panel for panel in doc.get("paineis") or []}
    rows = []
    for key, after in current["valores"].items():
        before = other["valores"].get(key)
        if key not in titles or before is None:
            continue
        percent = (titles[key].get("visual") or {}).get("sufixo") == "%"
        change = after - before if percent else (None if before == 0 else (after - before) / abs(before) * 100)
        rows.append({"painel": key, "titulo": titles[key]["titulo"], "antes": before, "depois": after, "variacao": change, "pontos": percent,
                     "visual": titles[key].get("visual") or {}})
    return {"versoes": [item["versao"] for item in history], "atual": current["versao"], "comparada": other["versao"],
            "comparada_em": other["atualizado_em"], "linhas": rows}


def compare_cuts(doc: dict, results_a: dict, results_b: dict) -> list[dict]:
    rows = []
    for panel in doc.get("paineis") or []:
        if panel["tipo"] != "indicador":
            continue
        a, b = value_of(results_a.get(panel["id"])), value_of(results_b.get(panel["id"]))
        if a is None and b is None:
            continue
        percent = (panel.get("visual") or {}).get("sufixo") == "%"
        change = None if a is None or b is None else (b - a if percent else (None if a == 0 else (b - a) / abs(a) * 100))
        rows.append({"painel": panel["id"], "titulo": panel["titulo"], "a": a, "b": b, "diferenca": change, "pontos": percent, "visual": panel.get("visual") or {}})
    return rows


def sql_bundle(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Todas as consultas num script DuckDB, com o periodo como parametro editavel.

    `idioma` chega por parametro e so alcanca a data do cabecalho neste passo: o resto e TEXTO PARA O
    ANALISTA, declarado fora do recorte do passo 6.
    """
    period = (doc.get("negocio") or {}).get("periodo") or {}
    lines = [f"-- Safe Analytics: consultas da análise \"{doc['nome']}\"",
             f"-- Gerado em {formato.data_hora(datetime.now(), idioma=idioma)}. Cada consulta lê a tabela ou visão \"{VIEW_NAME}\", já protegida e higienizada.",
             "-- Para repetir em outro período, mude as duas variáveis abaixo e execute no DuckDB.", ""]
    start, end = period.get("inicio"), period.get("fim")
    if start and end:
        lines += ["-- inicio: primeiro dia do período. fim: primeiro dia depois do período.",
                  f"SET VARIABLE inicio = DATE '{start}';", f"SET VARIABLE fim = DATE '{end}';", ""]
    for panel in doc.get("paineis") or []:
        sql = panel["sql"]
        if start and end:
            sql = sql.replace(f"DATE '{start}'", "getvariable('inicio')").replace(f"DATE '{end}'", "getvariable('fim')")
        lines += [f"-- {panel['titulo']} ({panel['id']})", sql.rstrip(";") + ";", ""]
    return "\n".join(lines)


def run_cut(source, doc: dict) -> dict:
    return {panel["id"]: run_panel(source, panel) for panel in doc.get("paineis") or [] if panel["tipo"] == "indicador"}


TEXT_FORMATS = (".csv", ".txt", ".tsv", ".json", ".jsonl", ".xlsx", ".xlsm", ".xls")


def _text_file(path: str | None) -> bool:
    """CSV, texto e Excel precisam ser lidos e convertidos por inteiro; Parquet e banco nao.
    So nos primeiros o teste de carga mediu bases que nao terminam com pouca memoria."""
    if not path:
        return False
    target = Path(path)
    if target.is_dir():
        return any(item.suffix.lower() in TEXT_FORMATS for item in list(target.iterdir())[:200])
    return target.suffix.lower() in TEXT_FORMATS
