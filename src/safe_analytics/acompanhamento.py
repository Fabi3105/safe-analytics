"""Metas com semaforo e alertas da atualizacao. Regras fixas, iguais na tela e no relatorio."""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone

from . import formato

STATUS = {"verde": "Na meta", "amarelo": "Perto da meta", "vermelho": "Fora da meta"}
ORDER = {"verde": 0, "amarelo": 1, "vermelho": 2}
DIRECTIONS = {"maior": "Quanto maior, melhor", "menor": "Quanto menor, melhor"}
DEFAULT_TOLERANCE = 5.0
CHANGE_ALERT = 10.0  # variacao relativa, em %, entre duas versoes dos dados
POINTS_ALERT = 2.0  # variacao em pontos percentuais, para indicadores em %
MAX_ALERTS = 50


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def value_of(result: dict | None, column: str = "valor") -> float | None:
    """Valor de um indicador pelo nome da coluna, com a primeira coluna como reserva."""
    if not result or result.get("erro") or not result.get("linhas"):
        return None
    columns = result.get("colunas") or []
    index = columns.index(column) if column in columns else (0 if column == "valor" else None)
    return None if index is None else _number(result["linhas"][0][index])


def clean_targets(raw, panels: list[dict]) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Envie as metas por indicador.")
    indicators = {panel["id"] for panel in panels if panel["tipo"] == "indicador"}
    clean = {}
    for panel_id, item in raw.items():
        if panel_id not in indicators:
            raise ValueError("Meta para um indicador inexistente.")
        if item in (None, "") or (isinstance(item, dict) and item.get("valor") in (None, "")):
            continue
        try:
            goal = float(str(item.get("valor")).replace(",", "."))
            tolerance = float(str(item.get("tolerancia", DEFAULT_TOLERANCE)).replace(",", "."))
        except (TypeError, ValueError) as error:
            raise ValueError("Informe a meta como número.") from error
        if not math.isfinite(goal) or not 0 <= tolerance <= 50:
            raise ValueError("A tolerância deve ficar entre 0 e 50%.")
        direction = item.get("sentido") if item.get("sentido") in DIRECTIONS else "maior"
        clean[panel_id] = {"valor": goal, "sentido": direction, "tolerancia": tolerance}
    return clean


def target_status(value: float | None, target: dict | None) -> dict | None:
    """Verde quando cumpre a meta, amarelo dentro da tolerancia e vermelho fora dela."""
    if value is None or not target:
        return None
    goal, margin = target["valor"], abs(target["valor"]) * target.get("tolerancia", DEFAULT_TOLERANCE) / 100
    if target["sentido"] == "maior":
        state = "verde" if value >= goal else "amarelo" if value >= goal - margin else "vermelho"
    else:
        state = "verde" if value <= goal else "amarelo" if value <= goal + margin else "vermelho"
    return {"situacao": state, "texto": STATUS[state]}


def number_text(value: float, visual: dict | None = None) -> str:
    visual = visual or {}
    digits = 0 if float(value).is_integer() and abs(value) >= 100 else 2
    text = formato.numero(value, digits)
    suffix = visual.get("sufixo") or ""
    prefix = f"{visual['prefixo']} " if visual.get("prefixo") else ""
    return f"{prefix}{text}{'%' if suffix == '%' else f' {suffix}' if suffix else ''}"


def target_text(target: dict, visual: dict | None = None) -> str:
    sign = "≥" if target["sentido"] == "maior" else "≤"
    return f"meta {sign} {number_text(target['valor'], visual)}"


def change(before: float | None, after: float | None, percent: bool) -> float | None:
    """Pontos percentuais para indicadores em %, variacao relativa para os demais."""
    if before is None or after is None:
        return None
    if percent:
        return after - before
    return None if before == 0 else (after - before) / abs(before) * 100


def build_alerts(panels: list[dict], before: dict, after: dict, targets: dict | None, version: int) -> list[dict]:
    """Alertas de uma atualizacao: indicador que saiu ou voltou para a meta e variacao forte."""
    now = datetime.now(timezone.utc).isoformat()
    found = []
    for panel in panels:
        if panel["tipo"] != "indicador":
            continue
        visual = panel.get("visual") or {}
        old, new = value_of(before.get(panel["id"])), value_of(after.get(panel["id"]))
        if new is None:
            continue
        better = (targets or {}).get(panel["id"], {}).get("sentido") or visual.get("melhor") or "maior"
        target = (targets or {}).get(panel["id"])

        def add(kind: str, severity: str, text: str) -> None:
            found.append({"id": uuid.uuid4().hex[:12], "criado_em": now, "versao": version, "painel": panel["id"],
                          "tipo": kind, "severidade": severity, "texto": text, "lido": False})

        if target:
            was, now_state = target_status(old, target), target_status(new, target)
            if now_state and (was is None or ORDER[now_state["situacao"]] > ORDER[was["situacao"]]) and now_state["situacao"] != "verde":
                add("meta", "critico" if now_state["situacao"] == "vermelho" else "atencao",
                    f"{panel['titulo']}: {now_state['texto'].lower()}. Agora {number_text(new, visual)} ({target_text(target, visual)}).")
            elif was and now_state and was["situacao"] != "verde" and now_state["situacao"] == "verde":
                add("meta", "bom", f"{panel['titulo']} voltou à meta: {number_text(new, visual)} ({target_text(target, visual)}).")
        percent = visual.get("sufixo") == "%"
        moved = change(old, new, percent)
        if moved is not None and abs(moved) >= (POINTS_ALERT if percent else CHANGE_ALERT):
            worse = (moved < 0) if better == "maior" else (moved > 0)
            # `milhar=False` pelo mesmo motivo de `report._change_cell`: a forma de 27d43df era
            # `f"{moved:+.1f}"`, sem agrupamento, e `moved` e variacao relativa em % sem teto.
            #
            # O sinal vem do texto ja formatado: `moved` pode ser -0.0, e `+` escrito a mao
            # produziria "+-0,0" -- a forma antiga nunca produzia isso.
            movimento = formato.numero(moved, 1, milhar=False)
            amount = (movimento if movimento.startswith("-") else f"+{movimento}") + (" p.p." if percent else "%")
            add("variacao", "atencao" if worse else "bom",
                f"{panel['titulo']} mudou {amount} desde a atualização anterior: de {number_text(old, visual)} para {number_text(new, visual)}.")
    return found
