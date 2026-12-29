"""Trilha de auditoria encadeada por hash. Nunca registra valores dos dados."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from . import mensagens
from .identidade import mensagem_da_trilha, texto_da_trilha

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

# AS CHAVES DE CATALOGO DO TEXTO DA TRILHA. Os dois mapas acima continuam onde estao, e isso e
# escolha: eles sao a PORTA DE TRAS. O texto do evento e do detalhe e GRAVADO dentro do dossie
# (`trilha.eventos[]`), dentro dos bytes que o `sha256` cobre, e dossie gravado antes desta versao
# nao tem o irmao `mensagens` ao lado -- `audit_report` renderiza do irmao quando ele existe e usa o
# texto gravado quando nao existe. Trocar os mapas por chave fecharia a porta de tras: a secao 11 de
# um dossie antigo abriria sem nome de evento nenhum.
#
# E O TEXTO GRAVADO CONTINUA EM PORTUGUES BYTE A BYTE, renderizado DESTAS chaves em `pt-BR`. E a
# mesma receita das conclusoes do passo 6 e dos paineis da PR D.
# Os campos de contagem do detalhe, na ORDEM em que `_describe` os escreve, com o sufixo da chave e
# o nome do argumento. A ordem e parte do texto entregue -- ela decide a ordem dos pedacos dentro da
# celula "Detalhe" da secao 11 --, entao ela mora numa tabela e nao em seis `if` copiados: dois
# lugares que decidem a mesma ordem divergem, e aqui a divergencia sairia impressa no documento.
CONTAGENS_DO_DETALHE = (
    ("linhas", "linhas", "num_linhas"),
    ("colunas", "colunas", "num_colunas"),
    ("versao_dados", "versao", "num_versao"),
)
# E os dois que vem DEPOIS do formato e do destino, pela mesma tabela e pelo mesmo motivo.
CONTAGENS_FINAIS_DO_DETALHE = (
    ("pontos", "pontos", "num_pontos"),
    ("quantidade", "paineis", "num_quantidade"),
)


def _numero_do_detalhe(valor):
    """A especificacao numerica de um campo de contagem do detalhe, ou `None` se nao for numero.

    SEM AGRUPAMENTO DE MILHAR, e isso e o que `_describe` sempre fez: o detalhe interpolava o valor
    por f-string, que escreve `1200` e nao `1.200`. Trocar por `formato.inteiro` aqui mudaria o
    portugues entregue na secao 11 de todo dossie, que e justamente o que esta PR nao faz.
    """
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return mensagens.numero(valor, 0, milhar=False)


def _mensagem_do_evento(codigo):
    """A especificacao do nome de um evento, ou o codigo cru quando nenhuma chave o nomeia.

    O CODIGO CRU E FOLHA DE TEXTO, de proposito: `events_for` ja caia no codigo quando `EVENT_NAMES`
    nao o conhecia, e `mensagens.render` devolve string intacta. Inventar chave para codigo
    desconhecido faria o dossie estourar `KeyError` num evento que hoje ele imprime.
    """
    if isinstance(codigo, str) and codigo in EVENT_NAMES:
        return mensagens.especificacao(f"dossie.trilha.evento.{codigo}")
    return codigo


def _mensagem_do_destino(tipo):
    """A especificacao do destino de uma exportacao, ou o valor gravado cru. Mesmo motivo acima."""
    if isinstance(tipo, str) and tipo in DESTINATIONS:
        return mensagens.especificacao(f"dossie.trilha.destino.{tipo}")
    return tipo


def _contagens(details: dict, tabela) -> list:
    """Os pedacos de contagem presentes neste detalhe, na ordem da tabela.

    VALOR QUE NAO E NUMERO vira FOLHA JA RENDERIZADA, e nao especificacao: o prefixo `num_` de um
    `args` gravado so aceita especificacao numerica (a regra (P4) existe para que numero formatado
    nao congele a convencao de quem gravou dentro do cofre), e um detalhe com valor de outro tipo
    nao tem numero para especificar. Renderizar a chave AQUI mantem o portugues byte a byte de
    `d5180c8` para esse caso sem pendurar uma string num prefixo que nao a admite.
    """
    partes: list = []
    for campo, sufixo, argumento in tabela:
        if campo not in details:
            continue
        numero = _numero_do_detalhe(details[campo])
        # A CHAVE E ESCRITA DENTRO DA CHAMADA, com o prefixo literal, e nao numa variavel acima.
        # `tests/inventario_de_texto.chaves_por_modulo` deriva por `ast` as chaves que o modulo cita e
        # so entende f-string com o primeiro pedaco constante NO ARGUMENTO da chamada; com a chave
        # vindo de uma variavel, estes cinco sufixos ficavam invisiveis -- medido: a superficie citava
        # 38 chaves de trilha e o catalogo tem 43, e as cinco que faltavam eram exatamente estas.
        if numero is None:
            partes.append(mensagens.t(f"dossie.trilha.detalhe.{sufixo}", mensagens.IDIOMA_PADRAO,
                                      **{argumento: str(details[campo])}))
        else:
            partes.append(mensagens.especificacao(f"dossie.trilha.detalhe.{sufixo}",
                                                  **{argumento: numero}))
    return partes


def _pedacos_do_detalhe(details: dict) -> list:
    """Os pedacos do detalhe de um evento como ESPECIFICACAO, na ordem em que a frase os escreve."""
    partes = _contagens(details, CONTAGENS_DO_DETALHE)
    if "formato" in details:
        # O formato e DADO (`PDF`, `DOCX`): sigla de arquivo nao se traduz, e entra como folha.
        partes.append(str(details["formato"]).upper())
    if "destino_tipo" in details:
        partes.append(mensagens.especificacao("dossie.trilha.detalhe.destino",
                                              msg_destino=_mensagem_do_destino(details["destino_tipo"])))
    partes += _contagens(details, CONTAGENS_FINAIS_DO_DETALHE)
    # Identidade de enum PASSA PELA IDENTIDADE, tambem aqui. Este detalhe vai para a secao 11 do
    # PDF e do DOCX entregues (`audit_report`, tabela da trilha), entao `str()` do rotulo gravado
    # era o documento imprimindo texto de enum que nenhuma guarda havia olhado -- o nono sitio.
    identidade = mensagem_da_trilha(details)
    if identidade is not None:
        partes.append(identidade)
    return partes


def _mensagem_do_detalhe(details: dict) -> dict:
    """O detalhe inteiro como especificacao: os pedacos juntados POR CHAVE, nunca por `", ".join`.

    O TRAVESSAO DO DETALHE VAZIO E CHAVE, e nao um `or "-"` no sitio: ele e o texto que o documento
    imprime na coluna "Detalhe" da secao 11, e texto escrito no sitio e texto que idioma nenhum
    alcanca.
    """
    partes = _pedacos_do_detalhe(details)
    if not partes:
        return mensagens.especificacao("dossie.trilha.detalhe.vazio")
    return mensagens.juncao(partes)


def _describe(details: dict) -> str:
    """O detalhe de um evento EM PORTUGUES, renderizado do irmao -- o mesmo texto que o cofre grava."""
    return mensagens.render(_mensagem_do_detalhe(details), mensagens.IDIOMA_PADRAO)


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
            # O PAR (chave, args) AO LADO DO TEXTO. Os dois campos de texto continuam gravados em
            # portugues byte a byte -- eles sao a porta de tras de quem le um dossie sem irmao --, e
            # `mensagens` carrega a chave que os produz, para `audit_report` renderizar no idioma.
            irmao = {"evento": _mensagem_do_evento(entry["evento"]),
                     "detalhe": _mensagem_do_detalhe(details)}
            out.append({"seq": entry["seq"], "quando": entry["quando"],
                        "evento": mensagens.render(irmao["evento"], mensagens.IDIOMA_PADRAO),
                        "detalhe": mensagens.render(irmao["detalhe"], mensagens.IDIOMA_PADRAO),
                        "hash": entry["hash"], "mensagens": irmao})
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
