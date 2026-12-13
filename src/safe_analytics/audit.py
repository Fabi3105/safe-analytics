"""Trilha de auditoria encadeada por hash. Nunca registra valores dos dados."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .identidade import texto_da_trilha

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {key: value for key, value in entry.items() if key != "hash"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


EVENT_NAMES = {
    "analise_executada": "Análise executada", "paineis_alterados": "Painéis alterados", "paineis_restaurados": "Painéis restaurados", "conclusoes_retiradas": "Conclusões retiradas do resumo", "resumo_gerado": "Resumo executivo gerado", "textos_editados": "Textos editados pelo analista", "rotulos_valores_alterados": "Nomes de valores alterados", "paineis_reordenados": "Ordem dos painéis alterada", "foco_definido": "Foco definido",
    "relatorio_gerado": "Relatório gerado", "base_exportada": "Base exportada", "identificacao_alterada": "Identificação alterada",
    "analise_excluida": "Análise excluída", "dossie_gerado": "Dossiê de auditoria gerado", "dossie_exportado": "Dossiê de auditoria exportado",
    "revisao_registrada": "Revisão do auditor registrada", "painel_exportado": "Painel exportado", "sql_exportado": "Consultas SQL exportadas",
    "justificativa_registrada": "Justificativa do analista registrada", "objetivo_definido": "Pergunta do negócio definida",
    "periodo_definido": "Período definido", "papeis_confirmados": "Significado das colunas confirmado", "metas_definidas": "Metas definidas",
    "temas_definidos": "Temas dos comentários definidos", "alertas_gerados": "Alertas gerados na atualização",
    "modelo_cruzamento_salvo": "Modelo de cruzamento salvo", "dicionario_aplicado": "Dicionário de dados aplicado", "sigilo_definido": "Proteção de grupos pequenos definida", "cofre_bloqueado": "Cofre bloqueado", "senha_bloqueada": "Espera após senhas erradas", "modelo_cruzamento_excluido": "Modelo de cruzamento excluído",
}
DESTINATIONS = {"padrao": "pasta padrão", "local": "disco local", "removivel": "drive removível", "rede": "rede", "nuvem": "pasta na nuvem"}


def _describe(details: dict) -> str:
    parts = []
    if "linhas" in details:
        parts.append(f"{details['linhas']} linhas")
    if "colunas" in details:
        parts.append(f"{details['colunas']} colunas")
    if "versao_dados" in details:
        parts.append(f"dados v{details['versao_dados']}")
    if "formato" in details:
        parts.append(str(details["formato"]).upper())
    if "destino_tipo" in details:
        parts.append(f"destino: {DESTINATIONS.get(details['destino_tipo'], details['destino_tipo'])}")
    if "pontos" in details:
        parts.append(f"{details['pontos']} pontos de foco")
    if "quantidade" in details:
        parts.append(f"{details['quantidade']} painéis")
    # Identidade de enum PASSA PELA IDENTIDADE, tambem aqui. Este detalhe vai para a secao 11 do
    # PDF e do DOCX entregues (`audit_report`, tabela da trilha), entao `str()` do rotulo gravado
    # era o documento imprimindo texto de enum que nenhuma guarda havia olhado -- o nono sitio.
    identidade = texto_da_trilha(details)
    if identidade:
        parts.append(identidade)
    return ", ".join(parts) or "–"


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def append(self, event: str, **details) -> dict:
        entries = self._entries()
        entry = {
            "seq": len(entries) + 1,
            "quando": datetime.now(timezone.utc).isoformat(),
            "evento": event,
            "detalhes": details,
            "anterior": entries[-1]["hash"] if entries else GENESIS,
        }
        entry["hash"] = _digest(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def events_for(self, analysis_id: str) -> list[dict]:
        """Eventos de uma analise, em linguagem de auditoria e sem valores dos dados."""
        try:
            entries = self._entries()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return []
        out = []
        for entry in entries:
            details = entry.get("detalhes", {})
            if details.get("analise") != analysis_id:
                continue
            out.append({"seq": entry["seq"], "quando": entry["quando"], "evento": EVENT_NAMES.get(entry["evento"], entry["evento"]), "detalhe": _describe(details), "hash": entry["hash"]})
        return out

    def verify(self) -> tuple[bool, int, int | None]:
        """Retorna (integro, total de eventos, primeira sequencia invalida)."""
        try:
            entries = self._entries()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return False, 0, None
        previous = GENESIS
        for position, entry in enumerate(entries, start=1):
            valid = (
                entry.get("seq") == position
                and entry.get("anterior") == previous
                and entry.get("hash") == _digest(entry)
            )
            if not valid:
                return False, len(entries), position
            previous = entry["hash"]
        return True, len(entries), None
