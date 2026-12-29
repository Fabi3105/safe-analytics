"""Regras da aplicacao: analises, atualizacao a cada 15 minutos e relatorios."""

from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import json
import re
import secrets
import shutil
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import __version__, progresso, relogio
from .acompanhamento import MAX_ALERTS, build_alerts, clean_targets
from .analysis import CHART_TYPES, RULE_KEYS, TYPES, clean_visual, compatible_charts, default_panels, run_panel
from .audit import AuditLog
from . import exportacao, jornada
from .audit_checks import lineage, manual_changes, source_controls
from .audit_report import build_audit_docx, build_audit_pdf
from .cleaning import FORMATS, clean_source, export_clean, normalize_options, snake_case
from .connectors import open_source
from .databases import (AVISO_DE_POSTURA, CAMPOS_SECRETOS, CANAL, DATABASES, POSTURA_PADRAO,
                        ROTULO_DE_POSTURA, DatabaseConfig, config_de, list_tables, open_database,
                        posturas_de)
from .delivery import create_folder, deliver, inspect_folder, safe_filename
from .evidence import REGRA_DO_HASH, _canonical, build_dossier, hash_do_dossie
from .insights import suggest_focus
from .joins import describe_table, open_join, preview_join, suggest_model
from .nivel import suggest_level
from . import backup, correcoes, dicionario, preparo
from . import ficha
from . import mensagens
from . import sigilo
from .nivel import aviso_de_tamanho, is_level, level_labels, level_panels, level_reading, limite_de_pessoas, open_level, preview_level, size_note
from .negocio import BUSINESS_VERSION, CURRENCIES, DEFAULT_CURRENCY, ROLES, build_business, clean_roles, complete_period, detect_roles
from .perguntas import FUNCTION_NAMES, OPERATORS, TYPES as QUESTION_TYPES, answer_question, build_crossing, describe, interpret, suggest_questions
from . import valores
from .repeticoes import find_repeats, group_sections
from .rotulos import labels_for, relabel
from .identidade import (
    CAMPO_DE_DIVERGENCIA,
    CAMPO_GRAVADO,
    CODIGO_NAO_RECONHECIDO,
    codigo_de,
    codigo_de_rotulo as _codigo_de_rotulo,
    contar_por_codigo,
    para_documento,
    derivar as _derivar,
    divergencia_do_par,
)
from .rotulos_auditoria import DECISAO
from .termos import clean_terms
from .privacy import ACTIONS, apply_privacy, detect_personal, personal_columns
from .profiler import profile_source, reaplicar_instante
from .report import DEFAULT_THEME, build_docx, build_pdf, palette_from_image, readable_on_white, texto_do_tema
from .sqlguard import validate_select
from .vault import Vault, WrongPassword

REFRESH_MINUTES = 15
MAX_UPLOAD = 8 * 1024 * 1024
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
IDENTITY_FIELDS = {"analista": 120, "cargo": 120, "contato": 160, "empresa": 160}
MAX_QUESTIONS = 100
# Atualizacao guiada: refaz as perguntas salvas mais recentes, para nao levar muito tempo.
GUIDED_QUESTIONS = 40
MAX_NOTES = 200
MAX_REMOVED = 50  # paineis removidos guardados para restaurar
# Textos que o analista pode reescrever, com o tamanho maximo de cada um.
TEXT_FIELDS = {
    "painel": {"titulo": 120, "legenda": 600, "secao": 60, "comentario": 1000},
    "conclusao": {"titulo": 160, "o_que": 1200, "por_que": 1200, "acao": 800, "limite": 600},
}
LEVELS = {"guiado", "analista", "avancado"}
MODEL_PANEL = re.compile(r"^(c_|q_|p_\d)")
IDLE_MINUTES = 10
# Cofre fecha sozinho depois deste tempo sem uso da tela (o analista pode escolher outro).
LOCK_OPTIONS = (5, 15, 30, 60, 120)
LOCK_DEFAULT = 30
# Senha errada: depois de 5 tentativas, espera crescente (15 s, 30 s, 60 s... ate 5 min).
FREE_ATTEMPTS = 5
BACKUP_REMINDER_DAYS = 30
MAX_WAIT_SECONDS = 300


def _same_rows(before: list | None, after: list) -> bool:
    """Mesmo resultado, com a mesma regra de comparacao do dossie."""
    return before is not None and _canonical(before) == _canonical(after)


def _now() -> datetime:
    """O relogio do servico, delegado a `relogio.agora` -- a unica leitura de relogio do produto."""
    return relogio.agora()


def _canal_para_tela(tipo: str) -> dict:
    """A postura do canal como a TELA precisa dela: opcoes, aviso de cada uma e motivo de ausencia.

    O que a tela mostra sai DAQUI, e nao de texto repetido no `App.jsx`: a caixa de hoje prometia
    mais do que o produto cumpria, e dois textos sobre a mesma coisa divergem no primeiro conserto.
    """
    entry = CANAL[tipo]
    return {
        "aplica": bool(entry["aplica"]),
        "porque": entry["porque"],
        # O PADRAO VIAJA, em vez de a tela escreve-lo a mao: eram dois literais la, sem ligacao com
        # esta constante, e o dia em que o padrao mudasse a tela nao mudaria junto.
        "padrao": POSTURA_PADRAO,
        "opcoes": [{"codigo": postura, "rotulo": ROTULO_DE_POSTURA[postura],
                    "aviso": AVISO_DE_POSTURA.get(postura, ""), "faz": entry["posturas"][postura]}
                   for postura in posturas_de(tipo)],
        "indisponivel": [{"codigo": postura, "rotulo": ROTULO_DE_POSTURA[postura], "porque": motivo}
                         for postura, motivo in entry["indisponivel"].items()],
    }


def _business_kpis(panels: list[dict]) -> bool:
    """Indicadores de vendas ocupam o lugar do painel padrao. Graficos de apoio sozinhos nao ocupam."""
    return any(panel["id"].startswith("n_") and panel["tipo"] == "indicador" for panel in panels)


class LevelCache:
    """Base do cruzamento por campo comum guardada cifrada no cofre, ligada a uma analise.

    A previa (so contagens) e compartilhada; a base resumida pertence a analise e sai junto com ela.
    """

    PREVIEWS = 30

    def __init__(self, vault: Vault, analysis: str | None = None):
        self.vault, self.analysis = vault, analysis

    def get(self, key: str) -> bytes | None:
        return self.vault.read_bytes(f"nivel/{self.analysis}_{key}") if self.analysis else None

    def put(self, key: str, body: bytes) -> None:
        if not self.analysis:
            return
        # So a versao atual da analise fica guardada.
        for name in self.vault.list("nivel"):
            if name.startswith(f"nivel/{self.analysis}_"):
                self.vault.delete(name)
        self.vault.write_bytes(f"nivel/{self.analysis}_{key}", body)

    def get_json(self, key: str):
        return self.vault.read_json(f"nivel_previa/{key}")

    def put_json(self, key: str, value) -> None:
        names = self.vault.list("nivel_previa")
        if len(names) >= self.PREVIEWS:
            oldest = sorted(names, key=lambda name: self.vault._path(name).stat().st_mtime)
            for name in oldest[: len(names) - self.PREVIEWS + 1]:
                self.vault.delete(name)
        self.vault.write_json(f"nivel_previa/{key}", value)

    @staticmethod
    def forget(vault: Vault, analysis: str) -> None:
        for name in vault.list("nivel"):
            if name.startswith(f"nivel/{analysis}_"):
                vault.delete(name)


# O UNICO mapa inverso rotulo -> codigo do backend. Em todo o resto, o caminho e codigo -> rotulo:
# rotulo que volta a virar identidade e exatamente o defeito que o passo 4 fecha.
#
# Ele existe por dois motivos de transicao, e nenhum outro:
#   1. dossie gravado ANTES do passo 4 nao tem campo `codigo`. Ele e lido como esta no cofre e
#      ganha os campos derivados em MEMORIA (`_normalizar_dossie`), sem nenhum byte reescrito e sem
#      recalcular o sha256 -- se o hash mudasse, a revisao do auditor presa a ele seria desligada.
#   2. uma revisao pode chegar com o rotulo em vez do codigo, de cliente que nao foi atualizado.
#
# Dossie gerado a partir do passo 4 nao passa por aqui para nada: ele ja nasce com codigo.
# A tabela e CONGELADA (rotulos como a 0.22 os gravou), e nao a inversa do mapa vivo: invertendo o
# mapa, renomear um rotulo de exibicao fazia o dossie ja gravado parar de ser entendido -- a
# contagem de painel divergente caia para zero e o diagnostico sumia do PDF, em silencio. Ver a
# secao congelada de rotulos_auditoria.py.
#
# A FUNCAO MORA EM `identidade.py` desde a rodada 3, e aqui fica so o nome importado. Ela saiu
# daqui porque passou a ter um segundo chamador: quem CONFERE o par (rotulo, codigo) tem de usar
# a mesma tabela inversa de quem o DERIVA, e duas tabelas inversas -- ainda que iguais no dia em
# que sao escritas -- e a forma do defeito que esta serie ja pagou.


def _divergencia(campo: str, gravado, derivado) -> list[dict]:
    """Uma linha de divergencia quando o campo GRAVADO discorda do recalculado. Vazio se concordam.

    Campo ausente no dossie gravado nao e divergencia: dossie de antes do passo 4 simplesmente nao
    tinha o campo, e derivar e o que o normalizador existe para fazer. Divergencia e o gravado
    EXISTIR e dizer outra coisa.

    AUSENTE E PRESENTE DE OUTRO TIPO NAO SAO A MESMA COISA, e juntar os dois num ramo so era um
    defeito medido: `if not isinstance(gravado, dict)` fazia `contagem_codigo` gravada como TEXTO,
    LISTA ou NUMERO ser descartada em silencio e substituida pelo recalculado. O campo existe, diz
    outra coisa, e a tela e o documento mostravam um numero que nao e o que esta dentro dos bytes a
    que a revisao do auditor se prende -- que e literalmente o dano que este normalizador existe
    para fechar. So `None` e chave ausente sao ausencia; qualquer outra forma e nomeada, COM O TIPO,
    porque o leitor nao tem como distinguir "veio vazio" de "veio errado" olhando o valor.
    """
    if gravado is None:
        return []
    if not isinstance(gravado, dict):
        return [{"campo": campo, "gravado": gravado, "derivado": derivado,
                 "tipo_inesperado": type(gravado).__name__}]
    if gravado == derivado:
        return []
    return [{"campo": campo, "gravado": gravado, "derivado": derivado}]


def _sitios_de_identidade(dossie: dict):
    """Cada `(caminho, item, enum)` de identidade do dossie. UMA lista, e os dois mecanismos a usam.

    Derivar o codigo e conferir o par (rotulo, codigo) percorrem exatamente os mesmos sitios. Duas
    listas, ainda que iguais no dia em que sao escritas, deixariam um sitio derivado e nao conferido
    -- ou o contrario -- sem nada ficar vermelho. O `caminho` e o que o documento imprime quando
    nomeia a divergencia, entao ele e o endereco do campo no dossie, com indice.
    """
    yield "parecer", dossie.get("parecer") or {}, "situacao"
    for posicao, item in enumerate(dossie.get("checklist") or []):
        yield f"checklist[{posicao}]", item, "checklist"
    for posicao, ponto in enumerate(dossie.get("pontos") or []):
        yield f"pontos[{posicao}]", ponto, "severidade"
    for posicao, criterio in enumerate(dossie.get("criterios_analise") or []):
        yield f"criterios_analise[{posicao}]", criterio, "avaliacao"
    for posicao, achado in enumerate(dossie.get("resultados") or []):
        yield f"resultados[{posicao}]", achado, "relevancia"
    yield "aptidao", dossie.get("aptidao"), "faixa"
    for posicao, painel in enumerate((dossie.get("reprodutibilidade") or {}).get("paineis") or []):
        yield f"reprodutibilidade.paineis[{posicao}]", painel, "reproducao"
    for chave in ("revisao", "revisao_anterior"):
        yield chave, dossie.get(chave), "decisao"


def _normalizar_dossie(dossie: dict | None, idioma: str = mensagens.IDIOMA_PADRAO) -> dict | None:
    """Acrescenta os campos de identidade derivados EM MEMORIA, sem tocar no que esta gravado.

    Dossie novo ja chega completo e nada aqui o altera. Dossie antigo ganha `codigo` em cada item de
    enum e os irmaos `contagem_codigo` e `checklist_codigo`, para o resto do programa nunca ter de
    comparar texto. Os dicionarios gravados (`contagem`, `parecer.checklist`) ficam como estao: eles
    sao o formato do arquivo, e re-chavea-los desligaria toda revisao ja registrada.

    ESTE E O UNICO LUGAR DE ONDE VEM A GARANTIA DE PRESENCA dos campos de identidade, e por isso
    todo dossie que sai do `Service` passa por aqui: `get_dossier`, `audit_overview` e tambem
    `generate_dossier`, que normaliza DEPOIS de gravar para nao mexer no byte gravado. O inventario
    dos leitores desses campos, com a garantia de cada um, esta em
    `tests/test_identidade_total.py`.

    Totalidade, e nao "preenche se der": valor gravado que nenhuma tabela reconhece recebe a marca
    `CODIGO_NAO_RECONHECIDO`. Chave ausente faria o documento estourar e a tela calar.
    """
    if not dossie:
        return dossie
    parecer = dossie.get("parecer") or {}
    reproducao = dossie.get("reprodutibilidade") or {}
    for _, item, enum in _sitios_de_identidade(dossie):
        _derivar(item, enum)
    # Contagem derivada: a soma BATE com o numero de itens, sempre, porque valor nao reconhecido
    # entra como chave propria em vez de nao ser contado por ninguem.
    #
    # `contagem_codigo` e `parecer.checklist_codigo` sao campos GRAVADOS, dentro dos bytes que o
    # sha256 cobre e a que a revisao do auditor se prende. Recalcular sempre e correto -- o derivado
    # tem de ser total e coerente com os itens --, mas DESCARTAR o gravado em silencio nao e: onde os
    # dois discordam, a tela e o documento mostrariam um numero que nao e o que foi assinado. Entao
    # recalcula e NOMEIA a divergencia; o documento a imprime.
    divergencias = []
    if reproducao.get("paineis") is not None:
        divergencias += _divergencia("reprodutibilidade.contagem_codigo", reproducao.get("contagem_codigo"),
                                     contar_por_codigo(reproducao["paineis"], "reproducao"))
        reproducao["contagem_codigo"] = contar_por_codigo(reproducao["paineis"], "reproducao")
    if dossie.get("checklist") is not None:
        divergencias += _divergencia("parecer.checklist_codigo", parecer.get("checklist_codigo"),
                                     contar_por_codigo(dossie["checklist"], "checklist"))
        parecer["checklist_codigo"] = contar_por_codigo(dossie["checklist"], "checklist")
    # E o par (rotulo, codigo) de cada sitio, pela MESMA lista que derivou: com o codigo valido o
    # rotulo gravado nunca era consultado, entao rotulo que nenhuma tabela conhece saia LIMPO no
    # documento. Agora a apresentacao vem do codigo e a discordancia e nomeada aqui.
    for caminho, item, enum in _sitios_de_identidade(dossie):
        divergencias += divergencia_do_par(caminho, item, enum)
    dossie[CAMPO_DE_DIVERGENCIA] = divergencias
    # O IDIOMA VEM DA ANALISE, e nao do dossie: o dossie nao tem o campo -- ele e conteudo da
    # analise, nao a analise. Ler o campo DELE daria sempre o padrao, e a tela de uma analise em
    # outra lingua mostraria o veredito em portugues enquanto o documento o mostraria traduzido. Os
    # dois voltariam a poder divergir, que e exatamente o que esta mudanca fecha.
    _acrescentar_texto(dossie, idioma)
    return dossie


# O sufixo do irmao de TEXTO de um campo de enum. `situacao` -> `situacao_texto`.
SUFIXO_DO_TEXTO = "_texto"


def _acrescentar_texto(dossie: dict, idioma: str) -> None:
    """A DIVIDA DO PASSO 4, paga: a tela passa a imprimir o que o documento imprime.

    O DEFEITO, medido: `AuditPage.jsx` imprimia `{o.situacao}` -- o ROTULO GRAVADO -- e `audit_report`
    imprimia `para_documento(...)`, que resolve o rotulo pelo CODIGO. Com rotulo gravado diferente do
    codigo (o caso que a bateria do passo 4 planta), os dois afirmavam vereditos DIFERENTES: tela
    "Apta", PDF "Nao apta". E e o auditor que assina a revisao olhando a tela.

    O CONSERTO E UMA FUNCAO SO, e por isso ela mora aqui: cada sitio de identidade ganha um irmao
    `*_texto` igual ao que `para_documento` escreve no documento, pela MESMA lista
    (`_sitios_de_identidade`) que deriva o codigo e confere o par. Tres listas diferentes -- uma para
    derivar, uma para conferir, uma para o texto -- deixariam um sitio fora de uma delas sem nada
    ficar vermelho.

    EM MEMORIA, NUNCA GRAVADO, e o selo do dossie vigia isso: o `sha256` e calculado sobre os bytes
    gravados ANTES da normalizacao (`generate_dossier`), e `get_dossier` so normaliza na leitura. Se
    alguem puser `*_texto` dentro de `build_dossier`, o campo entra no payload do selo, o hash muda e
    o golden dos seis dossies fica vermelho sozinho.
    """
    for _caminho, item, enum in _sitios_de_identidade(dossie):
        if isinstance(item, dict):
            campo_do_rotulo, _campo_do_codigo = CAMPO_GRAVADO[enum]
            item[campo_do_rotulo + SUFIXO_DO_TEXTO] = para_documento(item, enum, idioma)


# Os campos do irmao `mensagens` de um painel, na ordem em que `negocio._panel` os grava.
CAMPOS_DO_IRMAO_DO_PAINEL = ("titulo", "legenda", "comparacao", "sufixo")


def _como_o_gravado(renderizado: str, gravado: str) -> str:
    """O texto renderizado cortado NO MESMO PONTO em que o gravado foi cortado -- e so nesse caso.

    POR QUE ISTO EXISTE, e o defeito foi MEDIDO no CI e nao imaginado. `analysis.clean_visual` TRUNCA
    cada campo de `visual` no limite de `UNIT_KEYS` (a legenda, em 200 caracteres), e uma legenda do
    catalogo passa desse limite: `painel.projecao.legenda_sazonal` tem 234. Para um painel cujo gravado
    foi truncado, renderizar o irmao inteiro faria o documento imprimir MAIS texto do que `62c7703`
    imprimia -- mudanca de portugues entrando por uma porta que nenhuma grade de titulo olharia.

    E POR QUE O CORTE E CONDICIONAL, que e a parte que custou uma rodada de CI: a primeira versao
    cortava SEMPRE no limite de `analysis.UNIT_KEYS`. Medido no CI, isso quebrou o INSTRUMENTO: no
    pseudo-idioma o texto renderizado e mais LONGO que o portugues (cada segmento ganha o envelope
    `[xx: ... ]`), entao o corte caia no meio de um envelope, o `]` sumia, e a remocao do envelope
    passava a engolir o texto seguinte -- cinco pedacos a menos por base em (P1), nas duas bases com
    indicador. O corte agora so acontece quando o gravado e DE FATO um prefixo mais curto do
    renderizado, que e a assinatura de "este campo foi truncado". Em qualquer outro idioma o texto
    renderizado nao e prefixo do portugues, e nada e cortado.
    """
    if len(gravado) < len(renderizado) and renderizado.startswith(gravado):
        return renderizado[:len(gravado)]
    # FORA DESSE CASO, NADA E CORTADO, e a ausencia e deliberada. O limite de `UNIT_KEYS` e contrato do
    # valor GRAVADO -- e `clean_visual` quem o aplica, no que entra no cofre --, e nao da copia de
    # exibicao, que e efemera. Cortar aqui "por garantia" e exatamente o que quebrou o instrumento de
    # (P1).
    return renderizado


def _irmao_de_painel(irmao) -> dict:
    """O irmao `mensagens` de um painel, saneado por RENDERIZABILIDADE -- nunca por existencia de chave.

    POR QUE ELE PRECISA DE SANEAMENTO. `_validated_panels` roda sobre DUAS origens: o painel que o
    produto construiu (`negocio.build_panels`, `nivel.level_panels`) e o painel que chega pela API --
    `create` com `paineis` e `update_panels`, que `PUT /api/analises/{id}/paineis` expoe. Deixar o irmao
    passar cru da API poria no cofre uma especificacao que ninguem do produto escreveu, e a leitura a
    renderizaria; descarta-lo sempre apagava o irmao de TODO painel de analise com foco escolhido,
    porque `choose_focus` reconstroi o painel por aqui.

    E POR QUE A CONFERENCIA E DE RENDERIZABILIDADE, que e o conserto da auditoria da PR #21. A primeira
    versao conferia so se as CHAVES EXISTIAM no catalogo, e isso fechava a porta pela metade -- com a
    metade aberta GRAVANDO. Medido ponta a ponta pelo caminho da API: especificacao com chave existente
    e `args` INCOMPLETOS passava pelo saneamento, era GRAVADA no cofre, e o `ValueError` de argumento
    faltando so estourava DEPOIS do `_save`; dali em diante TODA LEITURA daquela analise estourava o
    mesmo erro, e a recuperacao exigia outro `update_panels` com lista limpa -- que a tela nao alcanca,
    porque ela nao consegue carregar a analise para montar a lista. A regressao era inerte em `62c7703`
    (o `_validated_panels` de la montava o item sem `mensagens`, entao a entrada era descartada por
    construcao); foi a propria funcao de conserto que abriu a superficie.

    ENTAO ESPECIFICACAO QUE NAO RENDERIZA VAI PARA O MESMO DESTINO DA CHAVE INEXISTENTE: e descartada,
    e o painel cai na porta de tras (sem irmao, vale o texto gravado). Renderizar tambem PROVA que toda
    chave existe -- chave ausente estoura `KeyError` --, entao a conferencia de existencia nao sumiu:
    ela virou caso particular desta.

    E A CONFERENCIA ACONTECE ANTES DO `_save`, por construcao e nao por ordem feliz: `_validated_panels`
    e chamado FORA do bloco que carrega e grava o documento, em `update_panels` e em `create`. Estado
    invalido nao chega ao cofre por caminho nenhum.

    O VALOR DE `col_*` TAMBEM E CONFERIDO, pela FORMA de nome de coluna (`mensagens.e_nome_de_coluna`).
    Sem isso, `col_*` vindo da API carregaria QUALQUER texto e `_argumento_renderizado` o resolveria
    para dentro do titulo renderizado.

    O QUE A FORMA ACEITA, dito pelo que a medida sustenta e nao pelo que seria conveniente: ela aceita
    `[a-z0-9_]+`, e isso inclui DIGITO PURO (`123456789`) e `snake_case` qualquer (`cpf_12345678900`,
    `nome_da_pessoa_zz`) -- formas que PODEM carregar dado de pessoa. A versao anterior desta
    declaracao dizia que o que passa "nao e texto de cliente"; isso esta ERRADO, e foi medido na
    reconferencia da PR #21: os tres exemplos acima passam o saneamento e chegam ao titulo renderizado.
    A forma so recusa o que tem espaco, acento ou maiuscula.

    ENTAO O QUE PROTEGE NAO E A FORMA SER INOCENTE, E SIM QUEM CHAMA JA CONTROLAR O CAMPO. Quem manda
    `col_*` pela API e quem ja manda `titulo` pela mesma chamada: ele pode escrever o que quiser no
    titulo DIRETAMENTE, sem irmao nenhum. A capacidade que o `col_*` acrescenta e, portanto, ZERO -- ele
    nao abre caminho que o chamador nao tivesse. O papel da forma e outro e mais modesto: ela mantem o
    `args` gravado dentro da classe que (P4) cobra (nome tecnico, nunca prosa), para o cofre nao
    guardar portugues fora do catalogo.

    LACUNA DECLARADA, com motivo e condicao de saida: um valor com a FORMA de nome de coluna e que nao
    exista no perfil daquela analise PASSA por aqui. A conferencia contra o perfil nao cabe neste ponto
    porque `_validated_panels` roda tambem em `create`, antes de existir perfil. Quem cobra a existencia
    no perfil e
    `tests/test_texto_de_painel_por_idioma.py::test_o_col_so_carrega_nome_de_coluna_que_existe_no_perfil`,
    sobre o painel do PRODUTO. A condicao de saida: no dia em que o saneamento receber o documento (e
    portanto o perfil), a conferencia de existencia entra aqui e a lacuna fecha.
    """
    if not isinstance(irmao, dict):
        return {}
    limpo: dict[str, dict] = {}
    for campo in CAMPOS_DO_IRMAO_DO_PAINEL:
        spec = irmao.get(campo)
        if not isinstance(spec, dict):
            continue
        if any(not mensagens.e_nome_de_coluna(valor)
               for nome, valor in mensagens.folhas_da_especificacao(spec)
               if nome.startswith(mensagens.PREFIXO_DE_COLUNA)):
            continue
        try:
            mensagens.render(spec, mensagens.IDIOMA_PADRAO)
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        limpo[campo] = spec
    return limpo


class Service:
    # Leitura do relogio monotonico, trocavel so para o teste fixar o avanco entre duas
    # leituras: no Windows a resolucao de time.monotonic() e de ~15,6 ms, e duas leituras
    # no mesmo tique devolvem o mesmo instante.
    def __init__(self, workspace: str | Path, clock: Callable[[], float] = time.monotonic):
        self.workspace = Path(workspace).resolve()
        self._clock = clock
        self.vault: Vault | None = None
        self.identified = False
        self.last_destination: str | None = None
        self.audit = AuditLog(self.workspace / "auditoria.jsonl")
        self.lock = threading.RLock()
        # Senhas de banco ficam so na memoria e somem ao encerrar.
        self._db_passwords: dict[str, dict] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Uma base aberta, protegida e higienizada por vez. Paineis, foco, filtros, cruzamentos
        # e perguntas reaproveitam essa base em vez de ler e higienizar tudo de novo.
        self._ready: dict | None = None
        # Bloqueio por inatividade e espera depois de senhas erradas.
        self.locked_idle = False
        self._activity = self._clock()
        self._lock_minutes = LOCK_DEFAULT
        self._failures = 0
        self._wait_until = 0.0

    # Cofre
    def has_vault(self) -> bool:
        return Vault.exists(self.workspace)

    def _guarded_password(self, action):
        """Tentativa de senha com espera crescente depois de erros, para nao permitir adivinhar."""
        now = self._clock()
        if now < self._wait_until:
            raise PermissionError(f"Muitas tentativas com senha errada. Aguarde {int(self._wait_until - now) + 1} segundos.")
        try:
            return action()
        except WrongPassword:
            self._failures += 1
            if self._failures >= FREE_ATTEMPTS:
                wait = min(MAX_WAIT_SECONDS, 15 * 2 ** (self._failures - FREE_ATTEMPTS))
                self._wait_until = self._clock() + wait
                self.audit.append("senha_bloqueada", tentativas=self._failures, espera_segundos=wait)
            raise

    def unlock(self, password: str) -> None:
        self.vault = self._guarded_password(lambda: Vault.unlock(self.workspace, password) if self.has_vault() else Vault.create(self.workspace, password))
        self._opened()

    def _opened(self) -> None:
        self._failures, self._wait_until = 0, 0.0
        self.identified = False
        self.locked_idle = False
        self.touch()
        self._lock_minutes = self._saved_lock_minutes()
        self.audit.append("cofre_aberto", versao=__version__)
        self.start_scheduler()

    # Backup do cofre e migracao entre versoes
    def backup_status(self) -> dict:
        state = self.require_vault().read_json("backup_estado", {}) or {}
        last = state.get("ultimo")
        days = (_now() - datetime.fromisoformat(last)).days if last else None
        count = len(self.vault.list("analises"))
        return {"ultimo": last, "dias": days, "analises": count, "lembrar": bool(count) and (days is None or days >= BACKUP_REMINDER_DAYS),
                "dias_lembrete": BACKUP_REMINDER_DAYS}

    def create_backup(self, pasta: str) -> dict:
        vault = self.require_vault()
        with self.lock:
            result = backup.create(self.workspace, vault, Path(pasta))
            vault.write_json("backup_estado", {"ultimo": _now().isoformat(), "sha256": result["sha256"]})
        # A trilha guarda contagens e o hash, nunca o caminho, que pode revelar o cliente.
        self.audit.append("backup_criado", arquivos=result["arquivos"], analises=result["analises"], sha256=result["sha256"])
        return result

    @staticmethod
    def list_backups(pasta: str) -> list[dict]:
        return backup.list_backups(Path(pasta))

    def restore_backup(self, caminho: str, senha: str) -> dict:
        if self.has_vault():
            raise FileExistsError("Já existe um cofre neste programa. A restauração só funciona num programa sem cofre, para nada ser sobrescrito.")
        info = self._guarded_password(lambda: backup.restore(Path(caminho), self.workspace, senha))
        self.audit.append("backup_restaurado", analises=info["analises"], arquivos=info["arquivos"], versao_backup=info["programa"])
        self.unlock(senha)
        return info

    def import_previous(self, pasta: str, senha: str) -> dict:
        if self.has_vault():
            raise FileExistsError("Já existe um cofre neste programa. A importação só funciona num programa sem cofre, para nada ser sobrescrito.")
        info = self._guarded_password(lambda: backup.import_previous(Path(pasta), self.workspace, senha))
        self.audit.append("cofre_importado", analises=info["analises"], arquivos=info["arquivos"])
        self.unlock(senha)
        return info

    def touch(self) -> None:
        """Uso da tela pelo analista (pedidos automaticos de fundo nao contam)."""
        self._activity = self._clock()

    def lock_vault(self, reason: str = "manual") -> None:
        """Fecha o cofre: a chave e as senhas de banco saem da memoria, e a base aberta e descartada."""
        with self.lock:
            if self.vault is None:
                return
            self._close_ready()
            self._db_passwords.clear()
            self.identified = False
            self.vault = None
            self.locked_idle = reason == "inatividade"
        self.audit.append("cofre_bloqueado", motivo=reason)

    def lock_if_idle(self, now: float | None = None) -> bool:
        if self.vault is None or not self._lock_minutes:
            return False
        if (now if now is not None else self._clock()) - self._activity > self._lock_minutes * 60:
            self.lock_vault("inatividade")
            return True
        return False

    def _saved_lock_minutes(self) -> int:
        saved = (self.require_vault().read_json("preferencias", {}) or {}).get("bloqueio_minutos")
        return saved if saved in LOCK_OPTIONS else LOCK_DEFAULT

    def require_vault(self) -> Vault:
        if self.vault is None:
            raise PermissionError("Cofre bloqueado.")
        return self.vault

    def shutdown(self) -> None:
        self._stop.set()
        with self.lock:
            self._close_ready()
        self._db_passwords.clear()
        self.identified = False
        self.vault = None

    # Identificacao do analista e do cliente
    def identity(self) -> dict:
        return self.require_vault().read_json("identificacao", {}) or {}

    def _merge_identity(self, current: dict, changes: dict) -> dict:
        merged = {key: str(changes.get(key, current.get(key, "")) or "").strip()[:limit] for key, limit in IDENTITY_FIELDS.items()}
        if not merged["analista"] or not merged["empresa"]:
            raise ValueError("Informe o analista e a empresa.")
        merged["logo"] = current.get("logo")
        if changes.get("remover_logo"):
            merged["logo"] = None
        if changes.get("logo"):
            try:
                merged["logo"] = base64.b64encode(self._as_png(self._decode(changes["logo"]))).decode()
            except (OSError, SyntaxError) as error:
                raise ValueError("Imagem inválida. Use PNG, JPG ou WEBP.") from error
        return merged

    def save_identity(self, changes: dict) -> dict:
        current = self.identity()
        merged = self._merge_identity(current, changes)
        if current.get("empresa") and current["empresa"].casefold() != merged["empresa"].casefold():
            # Cores e modelo Word de um cliente nao podem aparecer no relatorio de outro.
            theme = self.theme()
            theme.update(cor_primaria=DEFAULT_THEME["cor_primaria"], cor_secundaria=DEFAULT_THEME["cor_secundaria"], modelo_docx=None)
            self.require_vault().write_json("tema", theme)
            self.last_destination = None  # a pasta do cliente anterior nao pode ser sugerida ao proximo
        self.require_vault().write_json("identificacao", merged)
        self.identified = True
        return merged

    def update_analysis_identity(self, analysis_id: str, changes: dict) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            doc["identificacao"] = self._merge_identity(doc.get("identificacao") or {}, changes)
            self._save(doc)
            self.audit.append("identificacao_alterada", analise=analysis_id)
        return self.get(analysis_id)

    # Fontes
    def _config(self, fonte: dict, secret: dict | None = None) -> DatabaseConfig:
        # A lista de campos aceitos sai DERIVADA da dataclass (`CAMPOS_DE_CONEXAO`), e nao escrita
        # aqui: a lista a mao descartava em silencio todo campo novo, e e exatamente por ela que o
        # campo de certificado (`ca`) nao chegaria ao driver.
        return config_de(fonte.get("conexao", {}), secret)

    @staticmethod
    def split_secret(fonte: dict) -> tuple[dict, dict]:
        clean = {**fonte, "conexao": dict(fonte.get("conexao", {}))}
        secret = {key: clean["conexao"].pop(key) for key in CAMPOS_SECRETOS if clean["conexao"].get(key)}
        return clean, secret

    def join_columns(self, tabela: dict) -> dict:
        self.require_vault()
        return describe_table(tabela)

    def join_preview(self, tabelas: list[dict], ligacoes: list[dict]) -> dict:
        self.require_vault()
        return preview_join(tabelas, ligacoes)

    def level_preview(self, tabelas: list[dict], nivel: dict) -> dict:
        """Cobertura de cada fonte no campo comum, como o municipio, antes de executar."""
        self.require_vault()
        return preview_level(tabelas, nivel, cache=LevelCache(self.vault))

    def level_suggestion(self, tabelas: list[dict]) -> dict:
        """Campo comum reconhecido pelo formato dos valores (codigo IBGE, nome com UF, CNPJ)."""
        self.require_vault()
        return suggest_level(tabelas)

    # Modelos de cruzamento: a configuracao (fontes, colunas, traducao, filtros) para refazer com arquivos novos.
    TEMPLATE_TABLE_FIELDS = ("apelido", "caminho", "arquivos", "padrao", "linhas_ignoradas", "aba")

    def crossing_templates(self) -> list[dict]:
        vault = self.require_vault()
        items = [vault.read_json(name) for name in vault.list("modelos_cruzamento")]
        return sorted(({"id": t["id"], "nome": t["nome"], "modo": t["modo"], "fontes": [x["apelido"] for x in t["tabelas"]], "criado_em": t["criado_em"]}
                       for t in items if t), key=lambda t: t["criado_em"], reverse=True)

    def crossing_template(self, template_id: str) -> dict:
        if not re.fullmatch(r"[0-9a-f]{12}", template_id or ""):
            raise ValueError("Modelo inválido.")
        item = self.require_vault().read_json(f"modelos_cruzamento/{template_id}")
        if not item:
            raise KeyError("Modelo não encontrado.")
        return item

    def save_crossing_template(self, nome: str, modo: str, tabelas: list[dict], nivel: dict | None = None, ligacoes: list[dict] | None = None) -> dict:
        vault = self.require_vault()
        nome = str(nome or "").strip()[:80]
        if not nome:
            raise ValueError("Dê um nome ao modelo.")
        if modo not in {"nivel", "chave"} or not 2 <= len(tabelas or []) <= 16:
            raise ValueError("Modelo inválido.")
        if modo == "nivel" and not (nivel or {}).get("fontes"):
            raise ValueError("Defina o campo comum antes de salvar.")
        if modo == "chave" and len(ligacoes or []) != len(tabelas) - 1:
            raise ValueError("Defina as ligações antes de salvar.")
        item = {"id": uuid.uuid4().hex[:12], "nome": nome, "modo": modo, "criado_em": _now().isoformat(),
                "tabelas": [{key: table.get(key) for key in self.TEMPLATE_TABLE_FIELDS} for table in tabelas],
                "nivel": nivel if modo == "nivel" else None, "ligacoes": ligacoes if modo == "chave" else None}
        vault.write_json(f"modelos_cruzamento/{item['id']}", item)
        self.audit.append("modelo_cruzamento_salvo", modelo=item["id"], fontes=len(tabelas))
        return item

    def delete_crossing_template(self, template_id: str) -> None:
        self.crossing_template(template_id)
        self.require_vault().delete(f"modelos_cruzamento/{template_id}")
        self.audit.append("modelo_cruzamento_excluido", modelo=template_id)

    def check_template_files(self, template_id: str, tabelas: list[dict]) -> dict:
        """Confere se os arquivos novos tem as colunas que o modelo usa. So nomes de colunas."""
        template = self.crossing_template(template_id)
        needed: dict[str, set] = {}
        def need(alias, *columns):
            needed.setdefault(alias, set()).update(c for c in columns if c)
        for item in (template.get("nivel") or {}).get("fontes") or []:
            need(item["apelido"], *item.get("colunas") or [], *(item.get("rotulos") or {}).values(), (item.get("filtro") or {}).get("coluna"),
                 (item.get("abrir") or {}).get("coluna"), (item.get("abrir") or {}).get("medida"))
            if item.get("traducao"):
                para = item["traducao"]["para"]
                need(item["traducao"]["fonte"], *item["traducao"].get("colunas") or [], *(para if isinstance(para, list) else [para]))
        for link in template.get("ligacoes") or []:
            need(link["esquerda"], link.get("coluna_esquerda"), *[item.get("esquerda") for item in link.get("colunas_extras") or []])
            need(link["direita"], link.get("coluna_direita"), *[item.get("direita") for item in link.get("colunas_extras") or []])
        missing = {}
        for table in tabelas:
            columns = set(self.join_columns(table)["colunas"])
            lost = sorted(needed.get(table["apelido"], set()) - columns)
            if lost:
                missing[table["apelido"]] = lost
        return {"faltando": missing, "ok": not missing}

    def join_suggestion(self, arquivos: list[str]) -> dict:
        self.require_vault()
        return suggest_model(arquivos)

    def _open(self, fonte: dict, secret: dict | None, analysis: str | None = None):
        if is_level(fonte):
            return open_level(fonte["tabelas"], fonte["nivel"], cache=LevelCache(self.vault, analysis) if self.vault else None)
        if fonte["tipo"] == "cruzamento":
            return open_join(fonte["tabelas"], fonte["ligacoes"])
        if fonte["tipo"] == "arquivo":
            return open_source(
                fonte.get("arquivos") or fonte["caminho"], sheet=fonte.get("aba"), all_text=True,
                pattern=fonte.get("padrao") or None, skip_lines=int(fonte.get("linhas_ignoradas") or 0),
            )
        return open_database(self._config(fonte, secret), table=fonte.get("tabela"), schema=fonte.get("esquema"), sql=fonte.get("sql"))

    def database_types(self) -> list[dict]:
        return [{"tipo": key, "nome": v["nome"], "porta": v["porta"], "arquivo": key in {"sqlite", "duckdb"},
                 "leitura_no_banco": v["leitura_no_banco"], "canal": _canal_para_tela(key)} for key, v in DATABASES.items()]

    def tables(self, conexao: dict) -> list[dict]:
        self.require_vault()
        clean, secret = self.split_secret({"conexao": conexao})
        return list_tables(self._config(clean, secret))

    def preview_source(self, fonte: dict) -> dict:
        """Primeiras linhas, colunas e repeticoes, antes de proteger e higienizar."""
        self.require_vault()
        clean, secret = self.split_secret(fonte)
        if clean.get("tipo") == "cruzamento":
            raise ValueError("No cruzamento, use Verificar cruzamento.")
        with self._open(clean, secret) as source:
            path = clean.get("caminho") if clean.get("tipo") == "arquivo" else None
            return jornada.preview(source, path, clean.get("aba"))

    # Preferencias do usuario
    def preferences(self) -> dict:
        saved = self.require_vault().read_json("preferencias", {}) or {}
        return {"nivel": saved.get("nivel") if saved.get("nivel") in LEVELS else "analista",
                "bloqueio_minutos": saved.get("bloqueio_minutos") if saved.get("bloqueio_minutos") in LOCK_OPTIONS else LOCK_DEFAULT,
                "opcoes_bloqueio": list(LOCK_OPTIONS)}

    def save_preferences(self, changes: dict) -> dict:
        changes = changes or {}
        current = self.preferences()
        level = changes.get("nivel", current["nivel"])
        minutes = changes.get("bloqueio_minutos", current["bloqueio_minutos"])
        if level not in LEVELS:
            raise ValueError("Nível inválido.")
        if minutes not in LOCK_OPTIONS:
            raise ValueError("Tempo de bloqueio inválido.")
        self.require_vault().write_json("preferencias", {"nivel": level, "bloqueio_minutos": minutes})
        self._lock_minutes = minutes
        return self.preferences()

    def _note(self, doc: dict, action: str, target: str, text: str | None) -> None:
        """Justificativa do analista. O texto fica no cofre; a trilha guarda so a acao."""
        text = str(text or "").strip()[:500]
        if not text:
            return
        doc["justificativas"] = [{"quando": _now().isoformat(), "acao": action, "alvo": str(target)[:120], "texto": text}, *(doc.get("justificativas") or [])][:MAX_NOTES]
        self.audit.append("justificativa_registrada", analise=doc["id"], acao=action)

    def suggest_privacy(self, fonte: dict) -> list[dict]:
        self.require_vault()
        clean, secret = self.split_secret(fonte)
        with self._open(clean, secret) as source:
            return detect_personal(source)

    # Analises
    def _load(self, analysis_id: str) -> dict:
        if not re.fullmatch(r"[a-f0-9]{32}", analysis_id):
            raise KeyError(analysis_id)
        doc = self.require_vault().read_json(f"analises/{analysis_id}")
        if doc is None:
            raise KeyError(analysis_id)
        return doc

    def _save(self, doc: dict) -> None:
        self.require_vault().write_json(f"analises/{doc['id']}", doc)

    @staticmethod
    def public(doc: dict) -> dict:
        return {key: value for key, value in doc.items() if key != "chave_pseudonimo"}

    def list_analyses(self) -> list[dict]:
        vault = self.require_vault()
        items = []
        for name in vault.list("analises"):
            doc = vault.read_json(name)
            result = doc.get("resultado") or {}
            items.append({
                "id": doc["id"], "nome": doc["nome"], "fonte": doc["fonte"].get("tipo"),
                "atualizado_em": result.get("atualizado_em"), "versao": result.get("versao", 0),
                "linhas": (result.get("perfil") or {}).get("linhas"),
                "precisa_senha": self._needs_secret(doc),
            })
        return sorted(items, key=lambda item: item["atualizado_em"] or "", reverse=True)

    def _needs_secret(self, doc: dict) -> bool:
        fonte = doc["fonte"]
        if fonte["tipo"] != "banco" or fonte["conexao"].get("tipo") in {"sqlite", "duckdb"}:
            return False
        return doc["id"] not in self._db_passwords

    def get(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        return {**self.public(self._readable(doc)), "precisa_senha": self._needs_secret(doc)}

    # Nomes legiveis
    @staticmethod
    def _labels(doc: dict) -> dict[str, str]:
        columns = [c["nome"] for c in ((doc.get("resultado") or {}).get("perfil") or {}).get("detalhe_colunas", [])]
        sources = [table["apelido"] for table in doc["fonte"].get("tabelas") or []]
        labels = labels_for(columns, sources, None, mensagens.idioma_da_analise(doc))
        if is_level(doc["fonte"]):
            # O IDIOMA CHEGA POR PARAMETRO, lido UMA vez de `doc["idioma"]`: o rotulo da analise por
            # nivel e montado na LEITURA (ele nao e campo gravado), entao ele acompanha o idioma de
            # quem le. Veja `nivel.level_labels`.
            labels = level_labels(columns, doc["fonte"]["nivel"], labels,
                                  mensagens.idioma_da_analise(doc))
        # Descricoes do dicionario de dados da base, depois os nomes do analista.
        labels = dicionario.apply(labels, doc.get("dicionario") or {}, [snake_case(s) for s in sources])
        # Nomes escolhidos pelo analista valem por ultimo.
        return {**labels, **{key: str(value).strip()[:80] for key, value in (doc.get("rotulos_personalizados") or {}).items() if key in labels and str(value or "").strip()}}

    @classmethod
    def _readable(cls, doc: dict) -> dict:
        """Copia para exibicao. SQL, chaves e nomes usados nas consultas continuam tecnicos."""
        labels = cls._labels(doc)
        view = {**doc, "rotulos": labels, "rotulos_personalizados": doc.get("rotulos_personalizados") or {}}
        texts = doc.get("textos") or {}
        version = (doc.get("resultado") or {}).get("versao")
        idioma_do_painel = mensagens.idioma_da_analise(doc)
        view["paineis"] = [cls._painel_lido(panel, labels, idioma_do_painel, texts, version)
                           for panel in doc["paineis"]]
        view["paineis"] = group_sections(view["paineis"])
        names = valores.merged(doc.get("rotulos_valores"))
        if names and doc.get("resultado"):
            # Nomes legiveis dos valores so na exibicao: o resultado guardado e o hash continuam os originais.
            result = doc["resultado"]
            sqls = {panel["id"]: panel["sql"] for panel in doc["paineis"]}
            view["resultado"] = {**result, "paineis": {key: valores.apply_result(item, valores.for_panel(doc["rotulos_valores"], sqls.get(key)))
                                                      for key, item in (result.get("paineis") or {}).items()}}
            if view.get("negocio"):
                view["negocio"] = {**view["negocio"], "conclusoes": [{**item, **{key: valores.apply_text(item.get(key), names) for key in ("titulo", "o_que", "por_que", "acao", "limite")}}
                                                                    for item in view["negocio"].get("conclusoes") or []]}
        if doc.get("resultado"):
            view["repeticoes"] = find_repeats(view["paineis"], view["resultado"].get("paineis") or {})
        if doc.get("paineis_removidos"):
            view["paineis_removidos"] = [{**panel, "titulo": relabel(panel["titulo"], labels)} for panel in doc["paineis_removidos"]]
        if doc.get("focos"):
            view["focos"] = [{**item, "titulo": relabel(item["titulo"], labels), "por_que": relabel(item["por_que"], labels),
                              "paineis": [{**panel, "titulo": relabel(panel["titulo"], labels)} for panel in item["paineis"]]} for item in doc["focos"]]
        if doc.get("negocio"):
            # Conclusoes retiradas pelo analista somem do painel, do relatorio e do painel exportado.
            hidden = set(doc.get("conclusoes_ocultas") or [])
            idioma = mensagens.idioma_da_analise(doc)
            items = [cls._own_conclusion_text({**item, **{key: relabel(cls._texto_da_conclusao(item, key, idioma), labels) for key in ("titulo", "o_que", "por_que", "acao", "limite")}}, (texts.get("conclusao") or {}).get(item["id"]), version)
                     for item in doc["negocio"].get("conclusoes") or []]
            view["negocio"] = {**doc["negocio"], "conclusoes": [item for item in items if item["id"] not in hidden],
                               "limites": cls._limites_da_analise(doc["negocio"], idioma)}
            view["conclusoes_retiradas"] = [{"id": item["id"], "titulo": item["titulo"], "painel": item.get("painel")} for item in items if item["id"] in hidden]
        return view

    @classmethod
    def _painel_lido(cls, panel: dict, labels: dict[str, str], idioma: str, texts: dict,
                     version) -> dict:
        """O painel COMO A TELA O RECEBE: renderizado do irmao e com o texto do analista por cima.

        E METODO, e nao duas linhas repetidas em cada sitio, porque a ATUALIZACAO precisa da MESMA
        leitura: `update_panels` e `update_visual` comparam o que a tela devolveu com o que a tela
        recebeu, para distinguir ECO de edicao de verdade (veja `_sem_eco_do_irmao`). Duas montagens
        da mesma leitura, ainda que iguais no dia em que sao escritas, fariam a comparacao medir contra
        um texto que a tela nunca viu.
        """
        return cls._own_panel_text(cls._texto_do_painel(panel, labels, idioma),
                                   ((texts or {}).get("painel") or {}).get(panel["id"]), version)

    @classmethod
    def _sem_eco_do_irmao(cls, recebido: dict, gravado: dict, labels: dict[str, str], idioma: str,
                          texts: dict, version, campos: tuple[str, ...] | None = None) -> dict:
        """O painel que a tela devolveu, com os campos DO IRMAO repostos do que esta GRAVADO.

        O DEFEITO QUE ISTO FECHA, medido ponta a ponta na auditoria da PR #21. A tela recebe o painel
        JA RENDERIZADO (`_painel_lido`) e devolve a mesma lista; `_validated_panels` gravava o que
        recebeu. Com isso:

          - o TEXTO GRAVADO virava o texto RENDERIZADO. Medido na base `negocio`, ida-e-volta real:
            em `pt-BR`, 0 de 11 titulos mudaram (renderizado e gravado coincidem); em idioma NAO
            portugues, 11 de 11. "O gravado nao muda de valor" -- a promessa central da PR D -- era
            verdadeira so por haver um idioma so, e a premissa cairia na PR que ligasse o segundo.
          - o IRMAO SUMIA, porque a tela nao o manda de volta. Medido na mesma ida-e-volta, em
            QUALQUER idioma: 11 paineis com irmao antes, 0 depois. O painel voltava ao portugues
            congelado ate a proxima regeneracao, calado.

        A REGRA, e ela vale em qualquer idioma: o campo que o irmao possui nao se grava do que o
        cliente mandou. Ele e REPOSTO do gravado quando o que chegou e o ECO da leitura -- isto e,
        quando o cliente devolveu exatamente o que recebeu. Quando o cliente mandou OUTRA COISA, isso e
        edicao de verdade: o valor novo vale, e o irmao daquele campo SAI, porque o texto deixou de ser
        derivado do catalogo e passou a ser autoral.

        EM PORTUGUES NADA MUDA, e isso e o que torna a regra segura: a leitura e o gravado coincidem,
        entao repor o gravado devolve o valor identico, e uma renomeacao continua diferindo da leitura
        e continua sendo aceita. Quem afirma isso sao o golden dos trinta entregaveis e a grade
        congelada; quem afirma o idioma nao portugues e
        `tests/test_texto_de_painel_por_idioma.py::test_a_ida_e_volta_pela_tela_nao_reescreve_o_gravado`.

        ================================================================================================
        AS DUAS PREMISSAS DESTE CORTE, escritas porque elas sao CONSEQUENCIA CONHECIDA e nao surpresa
        ================================================================================================

        O corte compara o que chegou com a leitura RECALCULADA AGORA. Se algo que entra nessa leitura
        mudar entre a tela ler e a tela devolver, a comparacao nao reconhece o eco, trata o valor como
        edicao e SOLTA o irmao daquele campo. As duas formas disso acontecer foram MEDIDAS na
        reconferencia da PR #21:

          1. O IDIOMA DA ANALISE TROCADO NO INTERVALO. A leitura sai num idioma e volta comparada com
             outro: NENHUM campo e reconhecido, e todo painel com irmao perde o irmao -- quantos sao
             esta pinado em
             `tests/test_texto_de_painel_por_idioma.py::PAINEIS_COM_IRMAO_NA_IDA_E_VOLTA`, e nao
             repetido aqui. INALCANCAVEL HOJE, e isto e medido e nao suposto:
             `mensagens.CAMPO_DO_IDIOMA` so e escrito
             em `create` (um unico sitio no modulo) e NAO HA endpoint que o troque -- `/api/idiomas` so
             lista. O dia em que houver seletor de idioma, esta premissa cai, e o conserto natural e o
             mesmo de sempre: a comparacao passa a ser contra a leitura NO IDIOMA EM QUE A TELA LEU, e
             nao no idioma de agora.
          2. O ROTULO DE COLUNA RENOMEADO NO INTERVALO (`update_labels`). So o campo que cita aquele
             rotulo deixa de ser reconhecido -- os outros continuam sendo eco, porque a leitura deles
             nao mudou. ALCANCAVEL HOJE, sem mudanca de texto entregue, e ele se cura sozinho: a proxima
             regeneracao devolve o irmao, porque `_update_business` reconstroi os paineis `n_*`.

        O DANO DAS DUAS E MINUSCULO e o segundo se cura sozinho -- o mecanismo NAO muda por causa
        delas. O que elas nao podiam continuar sendo e CALADAS: foi exatamente essa classe -- afirmacao
        verdadeira so enquanto uma premissa vale, com a premissa nao escrita -- que bloqueou esta PR.

        ================================================================================================
        O QUE ESTE CORTE CUSTOU, declarado: a analise JA ENVENENADA perdeu o caminho de volta
        ================================================================================================

        Esta funcao RENDERIZA o irmao gravado para montar a leitura. Entao, se o cofre ja tiver um irmao
        malformado, `update_panels` estoura junto com a leitura -- e era justamente por `update_panels`
        que, no head anterior ao conserto de `_irmao_de_painel`, uma analise envenenada se recuperava.
        Medido na reconferencia, com o cofre envenenado A MAO: `get` estoura, `update_panels` com lista
        limpa estoura tambem, e o irmao malformado continua la.

        RAIO DE POPULACAO: ZERO, e e por isso que nada foi consertado aqui. Depois do conserto de
        `_irmao_de_painel`, NENHUM caminho de escrita admite irmao malformado -- o saneamento o descarta
        antes do `_save`, e ele roda nos tres caminhos que gravam painel (`create`, `update_panels` e
        `choose_focus`). O estado que perdeu a recuperacao so existe se alguem escrever no cofre por
        fora do produto.

        CONDICAO DE SAIDA, e ela e a razao de esta declaracao existir: no dia em que QUALQUER caminho de
        escrita voltar a admitir irmao malformado -- um saneamento afrouxado, um sitio novo que grave
        painel sem passar por `_validated_panels`, uma migracao de cofre --, a recuperacao por
        `update_panels` tem de voltar junto. Armadilha latente sem condicao de saida escrita e a forma
        que "declarado" assume quando ninguem vai reler.
        """
        irmao = gravado.get("mensagens") or {}
        if not irmao:
            return recebido
        # OS CAMPOS ARBITRADOS, e por que eles sao parametro. `update_panels` recebe o painel INTEIRO
        # da tela e arbitra os quatro; `update_visual` recebe so `visual`, e o `titulo` que chega com
        # ele e o GRAVADO (a tela nao o mandou) -- arbitrar o titulo ali o trataria como edicao e
        # soltaria o irmao dele a cada troca de tipo de grafico. Quem sabe o que a tela mandou e o
        # sitio, entao o sitio diz.
        arbitrados = CAMPOS_DO_IRMAO_DO_PAINEL if campos is None else campos
        lido = cls._painel_lido(gravado, labels, idioma, texts, version)
        saida = dict(recebido)
        mantido: dict[str, dict] = {campo: spec for campo, spec in irmao.items()
                                    if campo not in arbitrados}
        if "titulo" in irmao and "titulo" in arbitrados:
            if recebido.get("titulo") == lido.get("titulo"):
                saida["titulo"] = gravado["titulo"]
                mantido["titulo"] = irmao["titulo"]
        visual_recebido = dict(saida.get("visual") or {})
        visual_gravado = gravado.get("visual") or {}
        visual_lido = lido.get("visual") or {}
        for campo in CAMPOS_DO_IRMAO_DO_PAINEL[1:]:
            if campo not in irmao or campo not in arbitrados:
                continue
            if visual_recebido.get(campo) == visual_lido.get(campo):
                if campo in visual_gravado:
                    visual_recebido[campo] = visual_gravado[campo]
                else:
                    visual_recebido.pop(campo, None)
                mantido[campo] = irmao[campo]
        if visual_recebido:
            saida["visual"] = visual_recebido
        elif "visual" in saida:
            saida.pop("visual")
        if mantido:
            saida["mensagens"] = mantido
        return saida

    @staticmethod
    def _texto_do_painel(panel: dict, labels: dict[str, str], idioma: str) -> dict:
        """O painel como o leitor o ve: o irmao `mensagens` renderizado no idioma da analise.

        ESTA E A PORTA DE TRAS DA PR D, e ela e obrigatoria pelo mesmo motivo da das conclusoes:
        painel gravado antes desta versao nao tem o irmao, e renderizar so do irmao deixaria o titulo
        vazio -- a tabela de indicadores abriria sem o nome dos indicadores. Entao: com irmao, o texto
        vem do catalogo, no idioma da analise; sem irmao, vale o portugues que esta gravado.

        A ORDEM E A DITADA: `col_*` resolve PRIMEIRO, dentro de `mensagens.render`, com o dicionario
        de rotulos JA no idioma; so entao `relabel` passa sobre o titulo. Resolvido antes, `relabel`
        nao tem nome tecnico para procurar -- e por isso ele nao precisa saber idioma nenhum. O que
        ele ainda faz, e que importa, e o colapso de "Mediana de média de" e a caixa da primeira
        letra, que sao regras sobre a FRASE e nao sobre o rotulo.

        `prefixo` fica intocado: ele e a MOEDA, e moeda e simbolo, nao texto.
        """
        irmao = panel.get("mensagens") or {}
        titulo = (mensagens.render(irmao["titulo"], idioma, rotulos=labels) if irmao.get("titulo")
                  else panel["titulo"])
        lido = {**panel, "titulo": relabel(titulo, labels)}
        visual = panel.get("visual") or {}
        renderizados = {campo: _como_o_gravado(mensagens.render(irmao[campo], idioma, rotulos=labels),
                                               visual[campo])
                        for campo in ("legenda", "comparacao", "sufixo")
                        if irmao.get(campo) and visual.get(campo)}
        if renderizados:
            lido["visual"] = {**visual, **renderizados}
        return lido

    @staticmethod
    def _texto_da_conclusao(item: dict, campo: str, idioma: str):
        """O texto de um campo da conclusao: do irmao `mensagens` quando ele existe, do cofre quando nao.

        ESTA E A PORTA DE TRAS DO PASSO 6, e ela e obrigatoria. As conclusoes sao texto GRAVADO no
        cofre, e analise criada antes desta versao nao tem o par (chave, args) ao lado. Renderizar
        so do irmao deixaria essas analises com conclusao vazia -- o relatorio abriria sem o que o
        gestor le primeiro. Entao: com irmao, o texto vem do catalogo, no idioma da analise; sem
        irmao, vale o portugues que esta gravado.

        `BUSINESS_VERSION` subiu nesta PR, entao a proxima atualizacao de uma analise antiga
        regenera `negocio` e ela ganha o irmao sozinha, pelo fluxo que ja existe.
        """
        spec = (item.get("mensagens") or {}).get(campo)
        if spec is None:
            return item.get(campo)
        return mensagens.render(spec, idioma)

    @staticmethod
    def _limites_da_analise(business: dict, idioma: str) -> list[str]:
        """Os limites da leitura, pela mesma regra das conclusoes: irmao quando existe, cofre quando nao."""
        especificacoes = business.get("limites_mensagens")
        if not especificacoes:
            return business.get("limites") or []
        return [mensagens.render(spec, idioma) for spec in especificacoes]

    @staticmethod
    def _keep_rule_caption(panel: dict, stored: dict) -> dict:
        visual = {key: value for key, value in (panel.get("visual") or {}).items() if key != "legenda"}
        if (stored.get("visual") or {}).get("legenda"):
            visual["legenda"] = stored["visual"]["legenda"]
        panel["visual"] = visual
        if not visual:
            panel.pop("visual")
        return panel

    @staticmethod
    def _own_panel_text(panel: dict, own: dict | None, version) -> dict:
        """Titulo e legenda escritos pelo analista valem sobre os da regra, mesmo depois de atualizar os dados."""
        if not own:
            return panel
        # A marca de texto editado vale para o que o leitor le: titulo, explicacao e comentario. Secao so agrupa.
        panel = {**panel, "texto_editado": any(key in own for key in ("titulo", "legenda", "comentario")), "texto_desatualizado": own.get("versao") != version}
        if own.get("titulo"):
            panel["titulo"] = own["titulo"]
        if "legenda" in own:
            panel["visual"] = {**(panel.get("visual") or {}), "legenda": own["legenda"]}
        for key in ("secao", "comentario"):
            if own.get(key):
                panel[key] = own[key]
        # So secao e comentario nao citam numeros: nao pedem conferencia quando os dados mudam.
        if not any(own.get(key) for key in ("titulo", "legenda", "comentario")):
            panel["texto_desatualizado"] = False
        return panel

    @staticmethod
    def _own_conclusion_text(item: dict, own: dict | None, version) -> dict:
        if not own:
            return item
        # Texto escrito com outra versao dos dados pode citar numeros que ja mudaram.
        return {**item, **{key: value for key, value in own.items() if key in TEXT_FIELDS["conclusao"]},
                "texto_editado": True, "texto_desatualizado": own.get("versao") != version}

    def update_texts(self, analysis_id: str, alvo: str, item_id: str, campos: dict | None) -> dict:
        """O analista reescreve titulos, legendas e conclusoes. `campos` vazio volta ao texto automatico.

        Nao reexecuta a analise: muda so o que e apresentado no painel, nos relatorios e no painel exportado.
        """
        if alvo not in TEXT_FIELDS:
            raise ValueError("Texto inválido.")
        limits = TEXT_FIELDS[alvo]
        with self.lock:
            doc = self._load(analysis_id)
            known = {p["id"] for p in doc["paineis"]} if alvo == "painel" else {c["id"] for c in (doc.get("negocio") or {}).get("conclusoes") or []}
            if item_id not in known:
                raise KeyError(item_id)
            texts = doc.setdefault("textos", {}).setdefault(alvo, {})
            # Texto automatico de cada campo: o que nao mudou continua seguindo a regra.
            automatic = self._readable({**doc, "textos": {}})
            if alvo == "painel":
                base = next(p for p in automatic["paineis"] if p["id"] == item_id)
                auto = {"titulo": base["titulo"], "legenda": (base.get("visual") or {}).get("legenda") or ""}
            else:
                auto = next((c for c in (automatic.get("negocio") or {}).get("conclusoes") or [] if c["id"] == item_id), {})
            clean = {}
            for key, value in (campos or {}).items():
                if key not in limits or value is None:
                    continue
                text = str(value).strip()
                if len(text) > limits[key]:
                    raise ValueError(f"Texto longo demais (máximo de {limits[key]} caracteres).")
                if text == str(auto.get(key) or "").strip():
                    continue
                # Legenda vazia e escolha do analista; titulo, secao e comentario vazios voltam ao automatico.
                if text or key == "legenda":
                    clean[key] = text
            if clean:
                texts[item_id] = {**clean, "versao": (doc.get("resultado") or {}).get("versao"), "editado_em": _now().isoformat()}
            else:
                texts.pop(item_id, None)
            self.audit.append("textos_editados", analise=analysis_id, alvo=alvo, campos=sorted(clean), restaurado=not clean)
            self._save(doc)
        return self.get(analysis_id)

    def update_labels(self, analysis_id: str, rotulos: dict) -> dict:
        """O analista pode renomear colunas para a apresentacao, sem alterar os dados."""
        with self.lock:
            doc = self._load(analysis_id)
            columns = {c["nome"] for c in ((doc.get("resultado") or {}).get("perfil") or {}).get("detalhe_colunas", [])}
            if set(rotulos) - columns:
                raise ValueError("Coluna inválida.")
            doc["rotulos_personalizados"] = {key: str(value).strip()[:80] for key, value in rotulos.items() if str(value or "").strip()}
            self._save(doc)
            self.audit.append("rotulos_alterados", analise=analysis_id, quantidade=len(doc["rotulos_personalizados"]))
        return self.get(analysis_id)

    def apply_dictionary(self, analysis_id: str, caminho: str) -> dict:
        """Le o dicionario oficial da base e usa as descricoes como nomes das colunas na apresentacao."""
        with self.lock:
            doc = self._load(analysis_id)
            columns = [c["nome"] for c in ((doc.get("resultado") or {}).get("perfil") or {}).get("detalhe_colunas", [])]
            sources = [snake_case(t["apelido"]) for t in doc["fonte"].get("tabelas") or []]
            cores = dicionario.source_columns(columns, sources)
            found = dicionario.read_dictionary(caminho, [*cores.values(), *columns])
            if not found:
                raise ValueError("Nenhuma coluna desta análise foi encontrada no dicionário.")
            doc["dicionario"] = {**(doc.get("dicionario") or {}), **found}
            described = sum(1 for column, core in cores.items() if core in doc["dicionario"] or column in doc["dicionario"])
            self._save(doc)
            self.audit.append("dicionario_aplicado", analise=analysis_id, descricoes=len(found))
        return {"descricoes": len(found), "colunas_descritas": described, "colunas": len(columns), "analise": self.get(analysis_id)}

    def clear_dictionary(self, analysis_id: str) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            doc.pop("dicionario", None)
            self._save(doc)
            self.audit.append("dicionario_aplicado", analise=analysis_id, descricoes=0)
        return self.get(analysis_id)

    def _value_columns(self, doc: dict) -> dict[str, dict]:
        """Colunas de categoria que podem ter os valores renomeados: nunca dados protegidos ou codigos."""
        columns = ((doc.get("resultado") or {}).get("perfil") or {}).get("detalhe_colunas", [])
        return {c["nome"]: c for c in columns if c["classe"] in {"dimensao", "booleano"} and 2 <= (c.get("distintos") or 0) <= valores.MAX_VALUES}

    def list_values(self, analysis_id: str, coluna: str) -> dict:
        """Valores de uma categoria, com a contagem e a sugestao de nome legivel."""
        with self.lock:
            doc = self._load(analysis_id)
            if coluna not in self._value_columns(doc):
                raise ValueError("Coluna inválida.")
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            column = '"' + coluna.replace('"', '""') + '"'
            with self._base(doc, self._db_passwords.get(analysis_id)) as base:
                rows = base["fonte"].con.execute(
                    f"SELECT {column}::VARCHAR, count(*) FROM dados WHERE {column} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT {valores.MAX_VALUES}").fetchall()
            current = (doc.get("rotulos_valores") or {}).get(coluna, {})
            return {"coluna": coluna, "valores": [{"valor": value, "registros": count, "rotulo": current.get(value, ""), "sugestao": valores.suggestion(value)} for value, count in rows]}

    def update_value_labels(self, analysis_id: str, coluna: str, rotulos: dict) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            doc["rotulos_valores"] = valores.clean(doc.get("rotulos_valores"), coluna, rotulos, set(self._value_columns(doc)))
            self._save(doc)
            self.audit.append("rotulos_valores_alterados", analise=analysis_id, quantidade=sum(len(item) for item in doc["rotulos_valores"].values()))
        return self.get(analysis_id)

    # Base preparada em memoria
    def _close_ready(self, analysis_id: str | None = None) -> None:
        if self._ready and (analysis_id is None or self._ready["analise"] == analysis_id):
            self._ready["fonte"].close()
            self._ready = None

    @staticmethod
    def _prep_key(doc: dict) -> str:
        """Muda quando muda o que a preparacao usa: fonte, protecao, higienizacao ou versao do programa."""
        parts = [doc["id"], doc["fonte"], doc["decisoes"], doc.get("higienizacao"), doc["chave_pseudonimo"], __version__]
        if not preparo.is_empty(doc.get("preparo")):
            parts.append(doc["preparo"])
        if not correcoes.is_empty(doc.get("correcoes")):
            parts.append({"correcoes": doc["correcoes"]})
        return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode("utf-8")).hexdigest()

    @contextmanager
    def _base(self, doc: dict, secret: dict | None, fresh: bool = False, keep: bool = True):
        """Base protegida e higienizada. Sem `fresh`, reaproveita a que ja esta aberta.

        `fresh` le a fonte de novo, para a atualizacao perceber dados novos. `keep` guarda a base
        para as proximas acoes. Uma falha no meio descarta a base, que pode ter ficado incompleta.
        """
        key = self._prep_key(doc)
        if not fresh and self._ready and self._ready["chave"] == key:
            self._ready["usado"] = _now()
            entry = self._ready
            try:
                yield {**entry, "reaproveitada": True}
            except Exception:
                self._close_ready()
                raise
            return
        progresso.step(2, "Abrindo os dados")
        source = self._open(doc["fonte"], secret, doc["id"])
        try:
            summary, cleaning = self._prepare(source, doc)
        except Exception:
            source.close()
            raise
        keep = keep or bool(self._ready and self._ready["analise"] == doc["id"])
        entry = {"analise": doc["id"], "chave": key, "fonte": source, "resumo": summary, "registro": cleaning, "usado": _now()}
        if keep:
            self._close_ready()
            self._ready = entry
        try:
            yield {**entry, "reaproveitada": False}
        except Exception:
            if keep:
                self._close_ready()
            raise
        finally:
            if not keep:
                source.close()

    # Perguntas aos dados

    @staticmethod
    def _question_roles(doc: dict) -> dict:
        return (doc.get("negocio") or {}).get("papeis") or {}

    def questions(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        if not doc.get("resultado"):
            raise ValueError("A análise ainda não tem resultado.")
        labels = self._labels(doc)
        profile = doc["resultado"]["perfil"]
        suggestions = [{**item, "titulo": describe(item["spec"], labels)} for item in doc.get("perguntas_sugeridas") or []] or suggest_questions(profile, self._question_roles(doc), labels)
        columns = [{"nome": c["nome"], "rotulo": labels.get(c["nome"], c["nome"]), "classe": c["classe"], "distintos": c["distintos"], "numerica": c["estatisticas"].get("media") is not None and c["classe"] != "identificador",
                    "data": c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP"))} for c in profile["detalhe_colunas"] if c["classe"] != "protegida" and c["distintos"] > 0]
        current = doc["resultado"]["fonte_hash"]
        history = [{**item, "desatualizada": item.get("fonte_hash") != current} for item in doc.get("investigacoes") or []]
        return {"tipos": QUESTION_TYPES, "funcoes": FUNCTION_NAMES, "operadores": sorted(OPERATORS), "colunas": columns, "sugestoes": suggestions, "historico": history, "precisa_senha": self._needs_secret(doc)}

    def interpret_question(self, analysis_id: str, texto: str) -> dict:
        doc = self._load(analysis_id)
        if not doc.get("resultado"):
            raise ValueError("A análise ainda não tem resultado.")
        return interpret(texto, doc["resultado"]["perfil"], self._question_roles(doc), self._labels(doc))

    def ask(self, analysis_id: str, spec: dict) -> dict:
        """Responde com a base local e guarda a resposta no cofre da analise."""
        with self.lock:
            doc = self._load(analysis_id)
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            with progresso.scope(0, 60), self._base(doc, self._db_passwords.get(analysis_id)) as base:
                progresso.step(100, "Calculando a resposta")
                answer = answer_question(base["fonte"], doc["resultado"]["perfil"], spec, self._question_roles(doc), self._labels(doc), doc.get("periodo_manual"))
            # Muitas perguntas na mesma versao dos dados: algum "confirmado" acaba saindo por acaso.
            current = doc["resultado"]["fonte_hash"]
            number = 1 + sum(1 for entry in doc.get("investigacoes") or [] if entry.get("fonte_hash") == current)
            sheet = answer.get("ficha") or {}
            sheet.update(numero_pergunta=number, versao_dados=doc["resultado"]["versao"], fonte_hash=current)
            warning = ficha.multiplicity_note(number)
            if warning and (answer.get("evidencia") or {}).get("valor_p") is not None:
                answer["cuidados"] = [*answer["cuidados"], warning]
            item = {"id": uuid.uuid4().hex[:12], "criado_em": _now().isoformat(), "fonte_hash": doc["resultado"]["fonte_hash"], "versao_dados": doc["resultado"]["versao"], "no_relatorio": True, **answer}
            doc["investigacoes"] = [item, *(doc.get("investigacoes") or [])][:MAX_QUESTIONS]
            self._save(doc)
            # A trilha guarda o tipo e o hash. O texto da resposta pode citar valores e fica so no cofre.
            self.audit.append("pergunta_respondida", analise=analysis_id, tipo=answer["spec"]["tipo"], sha256=(answer.get("resultado") or {}).get("sha256"), versao_dados=doc["resultado"]["versao"])
            return {**item, "desatualizada": False}

    def question_script(self, analysis_id: str, question_id: str, formato: str = "python") -> dict:
        """Script Python (com o teste) ou SQL do DuckDB que refaz a resposta fora do programa, sobre a base exportada em Parquet."""
        if formato not in {"python", "sql"}:
            raise ValueError("Formato de script inválido.")
        doc = self._load(analysis_id)
        item = next((entry for entry in doc.get("investigacoes") or [] if entry["id"] == question_id), None)
        if item is None:
            raise KeyError(question_id)
        self.audit.append("script_exportado", analise=analysis_id, tipo=item["spec"]["tipo"], formato=formato)
        base = f"{ficha.clean_name(self._suggested_name(doc, 'script'))}_{question_id}"
        if formato == "sql":
            return {"nome": base + ".sql", "texto": ficha.sql_script(item, doc["nome"], mensagens.idioma_da_analise(doc))}
        return {"nome": base + ".py", "texto": ficha.script(item, doc["nome"], mensagens.idioma_da_analise(doc))}

    def update_question(self, analysis_id: str, question_id: str, no_relatorio: bool) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            item = next((entry for entry in doc.get("investigacoes") or [] if entry["id"] == question_id), None)
            if item is None:
                raise KeyError(question_id)
            item["no_relatorio"] = bool(no_relatorio)
            self._save(doc)
        return {"id": question_id, "no_relatorio": item["no_relatorio"]}

    def delete_question(self, analysis_id: str, question_id: str) -> None:
        with self.lock:
            doc = self._load(analysis_id)
            kept = [entry for entry in doc.get("investigacoes") or [] if entry["id"] != question_id]
            if len(kept) == len(doc.get("investigacoes") or []):
                raise KeyError(question_id)
            doc["investigacoes"] = kept
            self._save(doc)
            self.audit.append("pergunta_excluida", analise=analysis_id)

    def add_crossing(self, analysis_id: str, spec: dict) -> dict:
        """Cruzamento pedido pelo analista. Entra como painel proprio e fica no painel final."""
        with self.lock:
            doc = self._load(analysis_id)
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            with progresso.scope(0, 60), self._base(doc, self._db_passwords.get(analysis_id)) as base:
                panel = build_crossing(spec, doc["resultado"]["perfil"], self._question_roles(doc), self._labels(doc), base["fonte"].con, doc.get("periodo_manual"))
        progresso.step(65, "Executando o cruzamento")
        return self.update_panels(analysis_id, [*doc["paineis"], {"id": f"c_{uuid.uuid4().hex[:10]}", **panel}])

    def question_to_panel(self, analysis_id: str, question_id: str) -> dict:
        doc = self._load(analysis_id)
        item = next((entry for entry in doc.get("investigacoes") or [] if entry["id"] == question_id), None)
        if item is None:
            raise KeyError(question_id)
        if not (item.get("painel") or {}).get("sql"):
            raise ValueError("Esta resposta não pode virar painel, pois não vem de uma consulta SQL.")
        panel_id = f"q_{question_id}"
        if any(panel["id"] == panel_id for panel in doc["paineis"]):
            return self.get(analysis_id)
        return self.update_panels(analysis_id, [*doc["paineis"], {"id": panel_id, **item["painel"]}])

    def version(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        result = doc.get("resultado") or {}
        return {"versao": result.get("versao", 0), "atualizado_em": result.get("atualizado_em"), "verificado_em": doc.get("verificado_em"), "proxima": doc.get("proxima"), "erro": doc.get("erro_atualizacao")}

    @staticmethod
    def _prepare(source, doc: dict) -> tuple[dict, dict]:
        """Ordem fixa: primeiro protege os dados pessoais, depois higieniza."""
        progresso.step(12, "Protegendo dados pessoais")
        summary = apply_privacy(source, doc["decisoes"], doc["chave_pseudonimo"])
        cleaning = clean_source(source, doc.get("higienizacao"), (15, 35))
        if not preparo.is_empty(doc.get("preparo")):
            # Depois da protecao e da higienizacao: tipos corrigidos, duplicatas por regra e colunas calculadas.
            progresso.step(34, "Aplicando a preparação do analista")
            cleaning["preparo"] = preparo.apply(source.con, doc["preparo"])
        if not correcoes.is_empty(doc.get("correcoes")):
            # Por ultimo: as correcoes do analista valem sobre a base ja limpa e preparada.
            progresso.step(35, "Aplicando as correções do analista")
            cleaning["correcoes"] = correcoes.apply(source.con, doc["correcoes"], Service._protected_columns(doc, cleaning))
        return summary, cleaning

    @staticmethod
    def _protected_columns(doc: dict, cleaning: dict) -> set[str]:
        """Colunas com dado pessoal tratado, pelo nome que tem depois da limpeza. Nao podem ser corrigidas."""
        decisions = doc.get("decisoes") or {}
        return {item["final"] for item in cleaning.get("colunas", []) if item.get("final") and decisions.get(item["original"], "manter") != "manter"}

    # Dossie de auditoria
    def audit_overview(self) -> dict:
        vault = self.require_vault()
        ok, total, bad = self.audit.verify()
        items = []
        for name in vault.list("analises"):
            doc = vault.read_json(name)
            saved = _normalizar_dossie(vault.read_json(f"auditorias/{doc['id']}"), mensagens.idioma_da_analise(doc))
            current = (doc.get("resultado") or {}).get("versao")
            items.append({
                "id": doc["id"], "nome": doc["nome"], "empresa": (doc.get("identificacao") or {}).get("empresa", ""), "versao_dados": current,
                # `situacao` e o rotulo GRAVADO e continua no payload (apagar campo sem contar leitores
                # e a classe de defeito desta serie); `situacao_texto` e o que a tela imprime, e ele
                # sai do CODIGO pela mesma funcao que o documento usa -- `_normalizar_dossie` ja o
                # acrescentou ao `parecer` acima.
                "situacao": saved["parecer"]["situacao"] if saved else None,
                "situacao_texto": saved["parecer"].get("situacao_texto") if saved else None,
                "situacao_codigo": saved["parecer"].get("codigo") if saved else None,
                "gerado_em": saved["gerado_em"] if saved else None,
                "desatualizado": bool(saved) and saved["versao_dados"] != current, "precisa_senha": self._needs_secret(doc),
            })
        return {"integra": ok, "eventos": total, "primeiro_invalido": bad, "analises": items}

    def get_dossier(self, analysis_id: str) -> dict | None:
        doc = self._load(analysis_id)
        dossier = self.require_vault().read_json(f"auditorias/{analysis_id}")
        if dossier:
            review = self.require_vault().read_json(f"revisoes/{analysis_id}")
            # O parecer vale so para o dossie exato que o revisor leu. O hash nao e recalculado:
            # compara-se o que a revisao guardou com o campo gravado no dossie.
            dossier["revisao"] = review if review and review["dossie_sha256"] == dossier["sha256"] else None
            dossier["revisao_anterior"] = review if review and review["dossie_sha256"] != dossier["sha256"] else None
            # As opcoes de decisao sao vocabulario de tela, nao dado do dossie: entram na leitura,
            # em memoria, para o JSX nunca precisar escrever rotulo nenhum.
            dossier["revisao_opcoes"] = [{"codigo": codigo, "rotulo": rotulo} for codigo, rotulo in DECISAO.items()]
        return _normalizar_dossie(dossier, mensagens.idioma_da_analise(doc))

    def save_review(self, analysis_id: str, revisor: str, decisao: str, comentario: str = "") -> dict:
        dossier = self.get_dossier(analysis_id)
        if not dossier:
            raise ValueError("Gere o dossiê antes de registrar a revisão.")
        # Aceita o codigo (como a tela manda) ou o rotulo antigo (cliente nao atualizado).
        codigo = _codigo_de_rotulo("decisao", decisao)
        if not codigo:
            raise ValueError("Decisão inválida.")
        name, note = str(revisor or "").strip()[:120], str(comentario or "").strip()[:4000]
        if not name:
            raise ValueError("Informe o nome do revisor.")
        if codigo != "aprovado" and not note:
            raise ValueError("Justifique a decisão no comentário.")
        # Grava os dois: `decisao` continua sendo o rotulo, porque nenhum campo gravado muda de
        # valor, e `decisao_codigo` e a identidade por onde o programa decide.
        review = {"revisor": name, "decisao": DECISAO[codigo], "decisao_codigo": codigo, "comentario": note,
                  "registrado_em": _now().isoformat(), "dossie_sha256": dossier["sha256"]}
        self.require_vault().write_json(f"revisoes/{analysis_id}", review)
        # A trilha guarda a decisao e o hash. O comentario fica so no cofre.
        self.audit.append("revisao_registrada", analise=analysis_id, decisao_codigo=codigo, sha256=dossier["sha256"])
        return self.get_dossier(analysis_id)

    def generate_dossier(self, analysis_id: str) -> dict:
        """Recalcula tudo a partir da fonte. Nada e copiado do resultado sem conferencia."""
        with self.lock:
            doc = self._load(analysis_id)
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            fonte = doc["fonte"]
            with progresso.scope(0, 25):
                joins = (preview_level(fonte["tabelas"], fonte["nivel"], cache=LevelCache(self.vault)) if is_level(fonte) else preview_join(fonte["tabelas"], fonte["ligacoes"]))["ligacoes"] if fonte["tipo"] == "cruzamento" else []
            progresso.step(25, "Calculando arquivos e hashes")
            inventory = lineage(fonte)
            # Totais de controle vem da fonte bruta, antes de qualquer protecao ou limpeza.
            progresso.step(32, "Conciliando com a fonte original")
            with progresso.scope(32, 45), self._open(fonte, self._db_passwords.get(analysis_id), analysis_id) as raw:
                controls = source_controls(raw, doc.get("higienizacao_registro") or {})
            with self._open(fonte, self._db_passwords.get(analysis_id), analysis_id) as source:
                with progresso.scope(45, 65):
                    self._prepare(source, doc)
                progresso.step(68, "Testando resultados e reprodução")
                dossier = build_dossier(self._readable(doc), source, self.audit.events_for(analysis_id), self.audit.verify(), joins, controls, inventory)
            # O selo sai da forma CANONICA do dossie (`evidence.hash_do_dossie`): o mesmo dossie,
            # calculado de novo, tem de dar o mesmo hash, e em precisao total ele nao dava -- o
            # qui-quadrado de `integridade.vazios` vem de soma paralela e os ultimos digitos mudam
            # conforme a ordem da soma. O hash e impresso no documento entregue e a revisao do
            # auditor se prende a ele; selo que nao se reproduz nao e selo.
            digest = hash_do_dossie(dossier)
            dossier["sha256"] = digest
            # QUAL regra produziu o selo, FORA do payload que ele cobre (veja `FORA_DO_HASH`).
            # Dossie gravado antes desta versao nao tem o campo, e e assim que se sabe que o hash
            # dele foi calculado pela regra de precisao total.
            dossier["regra_do_hash"] = REGRA_DO_HASH
            self.require_vault().write_json(f"auditorias/{analysis_id}", dossier)
            # A trilha grava o CODIGO, nunca o rotulo: o rotulo logado era congelado no instante do
            # evento e a secao 11 do documento o imprimia cru, sem identidade e sem traducao.
            self.audit.append("dossie_gerado", analise=analysis_id, sha256=digest, situacao_codigo=codigo_de(dossier["parecer"], "situacao"), versao_dados=dossier["versao_dados"], versao=__version__)
            # Normaliza DEPOIS de gravar e de calcular o hash: o byte gravado nao muda, e quem
            # recebe o dossie recebe a mesma garantia de presenca que `get_dossier` da.
            return _normalizar_dossie(dossier, mensagens.idioma_da_analise(doc))

    def export_dossier(self, analysis_id: str, formato: str, destino: str | None = None, nome: str | None = None,
                       confirmado: bool = False, sobrescrever: bool = False) -> dict:
        doc = self._load(analysis_id)
        dossier = self.get_dossier(analysis_id)
        if not dossier:
            raise ValueError("Gere o dossiê antes de exportar.")
        if formato not in {"pdf", "docx"}:
            raise ValueError("Formato inválido.")
        target, kind = self._export_target(analysis_id, doc, "auditoria", formato, destino, nome, confirmado, sobrescrever)
        work = Path(tempfile.mkdtemp(prefix="safe-analytics-saida-"))
        try:
            draft = work / f"dossie.{formato}"
            logo = (doc.get("identificacao") or {}).get("logo")
            # O RODAPE PASSA PELO TEMA, e nao cru: `texto_do_tema` resolve o padrao pelo idioma da
            # analise e deixa o editado pelo dono sair byte a byte. Ate `d5180c8` esta linha lia
            # `theme["rodape"]` direto, entao o rodape do dossie de uma analise traduzida sairia em
            # portugues enquanto o do relatorio da mesma analise ja sai no idioma dela.
            idioma = mensagens.idioma_da_analise(doc)
            (build_audit_pdf if formato == "pdf" else build_audit_docx)(dossier, draft, logo, texto_do_tema(self.theme(), "rodape", idioma), idioma)
            digest = deliver(draft, target, sobrescrever)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if destino is not None:
            self.last_destination = str(target.parent)
        self.audit.append("dossie_exportado", analise=analysis_id, formato=formato, sha256=digest, versao_dados=dossier["versao_dados"], destino_tipo=kind)
        return {"caminho": str(target), "sha256": digest}

    # Destino das exportacoes
    def default_destination(self) -> dict:
        self.require_vault()
        if self.last_destination and Path(self.last_destination).is_dir():
            return {"pasta": self.last_destination}
        folder = self.workspace.parent / "exportados"
        folder.mkdir(parents=True, exist_ok=True)
        return {"pasta": str(folder)}

    def new_folder(self, pai: str, nome: str) -> dict:
        self.require_vault()
        return {"pasta": create_folder(pai, nome)}

    @staticmethod
    def _suggested_name(doc: dict, tipo: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", doc["nome"]).strip("_")[:50] or "analise"
        middle = {"base": "_base_higienizada", "auditoria": "_dossie_auditoria", "painel": "_painel", "powerbi": "_powerbi", "resumo": "_resumo_executivo"}.get(tipo, "")
        return f"{safe}{middle}_{datetime.now():%Y%m%d_%H%M%S}"

    def destination_check(self, analysis_id: str, pasta: str, tipo: str, formato: str, nome: str | None = None) -> dict:
        """Avisa sobre o destino e sobre dados pessoais antes de gravar qualquer arquivo."""
        doc = self._load(analysis_id)
        allowed = {"base": FORMATS, "painel": {"html"}, "powerbi": {"zip"}}.get(tipo, {"pdf", "docx"})
        if tipo not in {"base", "relatorio", "resumo", "auditoria", "painel", "powerbi"} or formato not in allowed:
            raise ValueError("Formato inválido.")
        info = inspect_folder(pasta, self.workspace)
        name = safe_filename(nome or self._suggested_name(doc, tipo), formato)
        target = Path(info["pasta"]) / name
        exists = target.exists() or (tipo == "base" and target.with_name(f"{target.stem}_dicionario.csv").exists())
        columns = (doc.get("resultado") or {}).get("perfil", {}).get("detalhe_colunas", [])
        open_columns = [col["nome"] for col in columns if col["classe"] != "protegida" and not col.get("pseudonimizada")]
        # Pelo nome da coluna e pelo que a deteccao viu no conteudo e o analista decidiu manter sem mascara.
        chosen = {name for name, action in (doc.get("decisoes") or {}).items() if action == "manter"}
        kept = list(dict.fromkeys([*personal_columns(open_columns), *[name for name in open_columns if name in chosen or snake_case(name) in {snake_case(c) for c in chosen}]]))
        results = (doc.get("resultado") or {}).get("paineis") or {}
        tiny = sum(1 for result in results.values() for size in (result or {}).get("tamanhos") or [] if size is not None and 0 < size < 3)
        if tiny and not doc.get("minimo_celula") and tipo in {"relatorio", "resumo", "painel"}:
            info["avisos"].append({"severidade": "atencao", "texto": f"{tiny} {'grupo tem' if tiny == 1 else 'grupos têm'} menos de 3 registros e pode identificar pessoas. "
                                   "Considere ativar a proteção de grupos pequenos antes de entregar."})
        if kept:
            shown = ", ".join(kept[:4]) + (f" e mais {len(kept) - 4}" if len(kept) > 4 else "")
            if tipo in {"base", "powerbi"}:
                info["avisos"].append({"severidade": "critico", "texto": f"A base contém possíveis dados pessoais sem máscara: {shown}."})
            else:
                document = {"auditoria": "O dossiê", "painel": "O painel"}.get(tipo, "O relatório")
                info["avisos"].append({"severidade": "atencao", "texto": f"{document} pode exibir dados de colunas sem máscara: {shown}."})
        info.update(nome=name, existe=exists, exige_confirmacao=any(item["severidade"] == "critico" for item in info["avisos"]))
        return info

    def _export_target(self, analysis_id: str, doc: dict, tipo: str, formato: str, destino: str | None, nome: str | None,
                       confirmado: bool, sobrescrever: bool) -> tuple[Path, str]:
        if destino is None:
            folder = self.workspace.parent / "exportados"
            folder.mkdir(parents=True, exist_ok=True)
            return folder / safe_filename(nome or self._suggested_name(doc, tipo), formato), "padrao"
        check = self.destination_check(analysis_id, destino, tipo, formato, nome)
        if not check["gravavel"]:
            raise ValueError("Sem permissão para gravar nesta pasta.")
        if check["exige_confirmacao"] and not confirmado:
            raise ValueError("Confirme os avisos de segurança para salvar.")
        if check["existe"] and not sobrescrever:
            raise FileExistsError("Já existe um arquivo com este nome.")
        return Path(check["pasta"]) / check["nome"], check["tipo"]

    def export_base(self, analysis_id: str, formato: str, destino: str | None = None, nome: str | None = None,
                    confirmado: bool = False, sobrescrever: bool = False) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            if formato not in FORMATS:
                raise ValueError("Formato inválido.")
            target, kind = self._export_target(analysis_id, doc, "base", formato, destino, nome, confirmado, sobrescrever)
            with self._base(doc, self._db_passwords.get(analysis_id)) as ready:
                progresso.step(40, "Gravando a base higienizada")
                result = export_clean(ready["fonte"], target.parent, target.stem, formato, ready["registro"], doc["decisoes"], sobrescrever, mensagens.idioma_da_analise(doc))
            if destino is not None:
                self.last_destination = str(target.parent)
            # A auditoria registra o tipo de destino, e nao o caminho, que pode revelar o cliente.
            self.audit.append("base_exportada", analise=analysis_id, formato=formato, sha256=result["sha256"], linhas=result["linhas"], privacidade=doc.get("privacidade_resumo"), destino_tipo=kind)
            return result

    def export_dashboard(self, analysis_id: str, formato: str, destino: str | None = None, nome: str | None = None,
                         confirmado: bool = False, sobrescrever: bool = False) -> dict:
        """Painel em HTML para encaminhar, ou pacote para Power BI com base, Power Query e medidas DAX."""
        if formato not in {"html", "powerbi"}:
            raise ValueError("Formato inválido.")
        with self.lock:
            doc = self._load(analysis_id)
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            if formato == "powerbi" and self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            kind_name = "painel" if formato == "html" else "powerbi"
            extension = "html" if formato == "html" else "zip"
            target, kind = self._export_target(analysis_id, doc, kind_name, extension, destino, nome, confirmado, sobrescrever)
            idioma = mensagens.idioma_da_analise(doc)
            view = sigilo.protect_view(self._readable(doc), doc.get("minimo_celula", 0), idioma)
            work = Path(tempfile.mkdtemp(prefix="safe-analytics-saida-"))
            try:
                progresso.step(20, "Montando o painel")
                html = exportacao.dashboard_html(view, idioma)
                draft = work / f"saida.{extension}"
                if formato == "html":
                    draft.write_text(html, encoding="utf-8")
                else:
                    with self._base(doc, self._db_passwords.get(analysis_id)) as ready:
                        progresso.step(45, "Gravando a base para o Power BI")
                        exported = export_clean(ready["fonte"], work / "base", "base", "parquet", ready["registro"], doc["decisoes"], True, idioma)
                    progresso.step(85, "Montando o pacote")
                    draft.write_bytes(exportacao.powerbi_package(view, Path(exported["caminho"]), Path(exported["dicionario"]), html, idioma))
                digest = deliver(draft, target, sobrescrever)
            finally:
                shutil.rmtree(work, ignore_errors=True)
            if destino is not None:
                self.last_destination = str(target.parent)
            self.audit.append("painel_exportado", analise=analysis_id, formato=formato, sha256=digest, versao_dados=doc["resultado"]["versao"], destino_tipo=kind)
            return {"caminho": str(target), "sha256": digest}

    def create(self, nome: str, fonte: dict, decisoes: dict[str, str], higienizacao: dict | None = None, paineis: list[dict] | None = None,
               objetivo: str | None = None, modelo: str | None = None, idioma: str | None = None) -> dict:
        self.require_vault()
        if not nome.strip():
            raise ValueError("Informe um nome para a análise.")
        # O idioma do CONTEUDO da analise, gravado na criacao. Desconhecido estoura em vez de cair no
        # padrao; ausente e `pt-BR`. NAO e editavel depois da criacao neste passo (decisao do dono):
        # o `PUT` entra no passo 7, junto com `en-US`.
        idioma_da_analise = mensagens.idioma_aceito(idioma)
        if set(decisoes.values()) - ACTIONS:
            raise ValueError("Ação de privacidade inválida.")
        clean, secret = self.split_secret(fonte)
        if clean["tipo"] == "cruzamento":
            with progresso.scope(0, 20):
                check = preview_level(clean["tabelas"], clean["nivel"], cache=LevelCache(self.vault)) if is_level(clean) else preview_join(clean["tabelas"], clean["ligacoes"])
            if check["sem_correspondencia"]:
                raise ValueError("Há uma ligação sem nenhuma chave em comum.")
            if check["multiplica"] and not clean.get("aceitar_multiplicacao"):
                raise ValueError("O cruzamento multiplica linhas. Confirme para continuar.")
            clean["regras_modelo"] = check["regras"]
        analysis_id = uuid.uuid4().hex
        doc = {
            "id": analysis_id, "nome": nome.strip()[:120], "fonte": clean, "decisoes": decisoes,
            "higienizacao": normalize_options(higienizacao),
            # Copia por analise: trocar de cliente nao altera relatorios de analises anteriores.
            "identificacao": self.identity(),
            "chave_pseudonimo": secrets.token_hex(32), "paineis": self._validated_panels(paineis) if paineis else [], "resultado": None,
            "atualizacao": {"ativa": True, "minutos": REFRESH_MINUTES}, "criado_em": _now().isoformat(),
            "objetivo": str(objetivo or "").strip()[:500], mensagens.CAMPO_DO_IDIOMA: idioma_da_analise,
        }
        if modelo:
            self._apply_model(doc, self._load(modelo))
        if secret:
            self._db_passwords[analysis_id] = secret
        with self.lock:
            with progresso.scope(20 if clean["tipo"] == "cruzamento" else 0, 100):
                self._execute(doc, secret, fresh=True)
            self._save(doc)
        return self.get(analysis_id)

    @staticmethod
    def _apply_model(doc: dict, model: dict) -> None:
        """Reaproveita as escolhas de outra analise. Colunas que nao existirem na nova fonte sao ignoradas depois."""
        for key in ("papeis_confirmados", "termos", "metas", "moeda", "rotulos_personalizados", "negocio_removidos"):
            if model.get(key):
                doc[key] = copy.deepcopy(model[key])
        if not doc.get("objetivo") and model.get("objetivo"):
            doc["objetivo"] = model["objetivo"]
        own = [copy.deepcopy(panel) for panel in model.get("paineis") or [] if MODEL_PANEL.match(panel["id"])]
        if own:
            doc["paineis_modelo"] = own
        doc["modelo"] = {"id": model["id"], "nome": model["nome"]}

    def _execute(self, doc: dict, secret: dict | None, fresh: bool = False, keep: bool = True, force: bool = False) -> bool:
        """Executa a analise. Sem `fresh`, usa a base ja higienizada e o perfil ja calculado."""
        # O INSTANTE DA ANALISE, lido UMA vez. Ele vai para o `atualizado_em` que o documento imprime
        # e, pelo `momento` do perfil, decide o que conta como data futura. Duas leituras seriam dois
        # instantes, e e dessa divergencia que nasceu a contradicao consertada nesta PR: o dossie
        # declarava uma hora de producao e media "futuro" contra o relogio da parede do SQL.
        momento = _now()
        with self._base(doc, secret, fresh=fresh, keep=keep) as base:
            source, summary, cleaning = base["fonte"], base["resumo"], base["registro"]
            source_hash = source.sha256
            previous = doc.get("resultado") or {}
            prep_key = base["chave"]
            same = previous.get("fonte_hash") == source_hash and previous.get("preparo") == prep_key and bool(previous.get("perfil"))
            if same:
                # Mesmos dados e mesma preparacao: o perfil salvo continua valido.
                progresso.step(58, "Reaproveitando a base já higienizada")
                profile = copy.deepcopy(previous["perfil"])
                # MENOS O QUE DEPENDE DO INSTANTE. O perfil salvo foi calculado contra o instante da
                # execucao ANTERIOR, e esta execucao pode regravar o documento -- basta o resultado de
                # um painel mudar. Regravar perfil velho ao lado de um `atualizado_em` novo repete a
                # contradicao da `9f49bdc` entre execucoes: o documento declara uma hora e aponta
                # "datas futuras" medidas contra outra. O cache continua: so a contagem por coluna
                # temporal e refeita, e nao a varredura da base.
                reaplicar_instante(profile, source, momento)
            else:
                profile = profile_source(source, progress=(35, 58), momento=momento)
            self._mark_protected(profile, cleaning, doc["decisoes"])
            labels = self._labels({**doc, "resultado": {"perfil": profile}})
            level = is_level(doc["fonte"])
            outdated = (doc.get("negocio") or {}).get("versao") != BUSINESS_VERSION
            if "negocio" not in doc or previous.get("fonte_hash") != source_hash or outdated:
                progresso.step(60, "Calculando indicadores e correlações")
                if level:
                    self._update_level(doc, source, profile)
                else:
                    self._update_business(doc, source, profile, labels)
                progresso.step(68, "Preparando perguntas sugeridas")
                doc["perguntas_sugeridas"] = suggest_questions(profile, doc["negocio"]["papeis"], labels, source.con)
            self._refine_quality(profile, cleaning, (doc.get("negocio") or {}).get("papeis") or {})
            if level:
                self._expected_gaps(profile, doc["fonte"]["nivel"])
            # Sem indicadores de vendas, o painel padrao entra antes dos graficos que sustentam as conclusoes.
            own = [panel for panel in doc["paineis"] if not panel["id"].startswith("n_")]
            if not own and not doc.get("padrao_criado") and not _business_kpis(doc["paineis"]):
                standard = (level_panels(profile, doc["fonte"]["nivel"], labels, mensagens.idioma_da_analise(doc))
                            if level else default_panels(profile, doc.get("periodo_padrao"), labels))
                doc["paineis"] = standard + doc["paineis"]
                doc["padrao_criado"] = True
            if doc.get("paineis_modelo"):
                # Paineis proprios do modelo entram depois dos automaticos. Os que falharem aparecem com erro para revisao.
                ids = {panel["id"] for panel in doc["paineis"]}
                doc["paineis"] += [panel for panel in doc.pop("paineis_modelo") if panel["id"] not in ids]
            panels = {}
            for number, panel in enumerate(doc["paineis"]):
                progresso.part(72, 84, number, len(doc["paineis"]), f"Executando painéis ({number + 1} de {len(doc['paineis'])})")
                panels[panel["id"]] = run_panel(source, panel)
            filters = previous["filtros"] if same and "filtros" in previous else self._filter_options(source, profile)
            # Recalcula os pontos relevantes so quando os dados mudam, pois varre a base inteira.
            if "focos" not in doc or previous.get("fonte_hash") != source_hash:
                progresso.step(86, "Procurando os pontos mais relevantes")
                doc["focos"] = doc.pop("_focos_nivel", None) if level and "_focos_nivel" in doc else suggest_focus(source, profile)
            doc.pop("_focos_nivel", None)
            progresso.step(97, "Salvando a análise")
        # Listas, e nao tuplas, para comparar igual depois de voltar do JSON.
        fingerprint = [source_hash, [[key, panels[key]["sha256"]] for key in sorted(panels)]]
        stored_same = all(_same_rows((previous.get("paineis") or {}).get(key, {}).get("linhas"), panels[key]["linhas"]) for key in panels) if force else True
        changed = previous.get("impressao") != fingerprint or not stored_same
        now = momento.isoformat()
        doc["privacidade_resumo"] = summary
        # Base no nivel de um campo comum: totais crescem com o tamanho do lugar, e o aviso acompanha a analise.
        doc["aviso_nivel"] = size_note(doc["fonte"]["nivel"]) if is_level(doc["fonte"]) else None
        doc["higienizacao_registro"] = cleaning
        doc["verificado_em"] = now
        doc["erro_atualizacao"] = None
        doc["proxima"] = (momento + timedelta(minutes=REFRESH_MINUTES)).isoformat()
        if changed and previous.get("paineis") and previous.get("fonte_hash") != source_hash:
            # So mudanca nos dados gera alerta. Editar paineis ou papeis nao conta como novidade.
            alerts = build_alerts(doc["paineis"], previous["paineis"], panels, doc.get("metas"), previous.get("versao", 0) + 1)
            if alerts:
                doc["alertas"] = [*alerts, *(doc.get("alertas") or [])][:MAX_ALERTS]
                self.audit.append("alertas_gerados", analise=doc["id"], quantidade=len(alerts), versao_dados=previous.get("versao", 0) + 1)
        if changed:
            doc["resultado"] = {
                "versao": previous.get("versao", 0) + 1, "atualizado_em": now, "fonte_hash": source_hash,
                "impressao": fingerprint, "perfil": profile, "paineis": panels, "filtros": filters,
            }
            self.audit.append(
                "analise_executada", analise=doc["id"], versao_dados=doc["resultado"]["versao"],
                fonte_hash=source_hash, linhas=profile["linhas"], colunas=profile["colunas"],
                privacidade=summary, paineis={k: v["sha256"] for k, v in panels.items()}, versao=__version__,
            )
        doc["resultado"]["preparo"] = prep_key
        if not changed:
            # Mesmo resultado: so completa o tamanho dos grupos, que versoes antigas nao guardavam.
            for key, result in panels.items():
                stored = doc["resultado"]["paineis"].get(key)
                if stored is not None and "tamanhos" in result:
                    stored["tamanhos"] = result["tamanhos"]
        if changed:
            jornada.remember(doc)
        # Meta de um indicador que nao existe mais (outra fonte ou modelo) e descartada.
        if doc.get("metas"):
            indicators = {panel["id"] for panel in doc["paineis"] if panel["tipo"] == "indicador"}
            doc["metas"] = {key: value for key, value in doc["metas"].items() if key in indicators}
        return changed

    @staticmethod
    def _update_level(doc: dict, source, profile: dict) -> None:
        """Base por campo comum: as conclusoes vem das relacoes entre fontes, e nao de regras de vendas."""
        nivel = doc["fonte"]["nivel"]
        focus, conclusions = level_reading(source.con, profile, nivel)
        doc["_focos_nivel"] = focus
        # OS DOIS LIMITES DA LEITURA POR NIVEL, cada um nas DUAS formas: a especificacao (chave mais
        # argumentos), em `limites_mensagens`, e o texto em portugues ao lado, em `limites`. E o mesmo
        # desenho de `negocio.build_business`, e pelo mesmo motivo: `service._limites_da_analise` le o
        # irmao quando ele existe e cai no texto gravado quando nao existe, para analise criada antes
        # desta versao nao abrir sem limite nenhum.
        especificacoes = [aviso_de_tamanho(nivel), limite_de_pessoas()]
        doc["negocio"] = {"versao": BUSINESS_VERSION, "avisos_papeis": [], "perdidos": [], "moeda": doc.get("moeda", DEFAULT_CURRENCY), "moedas": CURRENCIES,
                          "papeis": {}, "rotulos_papeis": ROLES, "periodo": None, "conclusoes": conclusions,
                          "limites": [mensagens.render(spec, mensagens.IDIOMA_PADRAO) for spec in especificacoes],
                          "limites_mensagens": especificacoes, "indicadores": []}
        doc["sql_regras"] = {}

    @staticmethod
    def _expected_gaps(profile: dict, nivel: dict) -> None:
        """Lugar que uma fonte nao cobre deixa as colunas dela vazias: e cobertura da fonte, nao defeito."""
        sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
        removed = 0
        for column in profile["detalhe_colunas"]:
            if any(column["nome"].startswith(f"{source}_") for source in sources):
                kept = [item for item in column["problemas"] if item["codigo"] != "muitos_nulos"]
                removed += len(column["problemas"]) - len(kept)
                column["problemas"] = kept
        profile["total_problemas"] -= removed

    @staticmethod
    def _update_business(doc: dict, source, profile: dict, labels: dict | None = None) -> None:
        """Recalcula a leitura de negocio e seus paineis, preservando escolhas do usuario."""
        try:
            roles = clean_roles(profile, doc["papeis_confirmados"]) if doc.get("papeis_confirmados") else detect_roles(profile)
        except ValueError:  # a estrutura mudou e a escolha anterior nao vale mais
            roles = detect_roles(profile)
        business, panels = build_business(source.con, profile, roles, labels, doc.get("moeda", DEFAULT_CURRENCY), doc.get("termos"), doc.get("periodo_manual"))
        doc["negocio"] = business
        times = [c for c in profile["detalhe_colunas"] if c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["distintos"] > 1]
        period = complete_period(source.con, times[0]["nome"]) if times else None
        doc["periodo_padrao"] = {**period, "coluna": times[0]["nome"]} if period else None
        entity = any(roles.get(role) for role in ("pedido", "cliente", "vendedor", "produto"))
        if not (roles.get("valor") and roles.get("data_evento") and entity):
            # Sem vendas, os indicadores de negocio nao entram. Ficam os temas, pedidos pelo analista, e os
            # graficos que sustentam as conclusoes: uma conclusao no resumo nunca fica sem a evidencia.
            support = {item.get("painel") for item in business.get("conclusoes") or []} | {item.get("painel_correlacao") for item in business.get("conclusoes") or []}
            panels = [panel for panel in panels if panel["id"].startswith("n_termos") or (panel["id"] in support and panel["tipo"] != "indicador")]
            if not panels:
                doc["paineis"] = [panel for panel in doc["paineis"] if not panel["id"].startswith("n_")]
                return
        removed = set(doc.get("negocio_removidos") or [])
        current = {panel["id"]: panel for panel in doc["paineis"]}
        fresh = []
        for panel in panels:
            if panel["id"] in removed:
                continue
            previous = current.get(panel["id"])
            if previous and previous.get("visual"):
                # A unidade e a legenda vem da regra atual. Tipo, ordem e rotulos sao escolhas do usuario.
                units = {key: value for key, value in (panel.get("visual") or {}).items() if key in RULE_KEYS}
                kept = {key: value for key, value in previous["visual"].items() if key not in RULE_KEYS}
                fresh.append({**panel, "tipo": previous["tipo"], "visual": {**kept, **units}})
            else:
                fresh.append(panel)
        fresh = [{key: value for key, value in panel.items() if key != "visual" or value} for panel in fresh]
        # Impressao do SQL gerado pelas regras: o dossie e a conferencia sabem o que e automatico.
        doc["sql_regras"] = {panel["id"]: hashlib.sha256(panel["sql"].encode("utf-8")).hexdigest() for panel in panels}
        doc["paineis"] = fresh + [panel for panel in doc["paineis"] if not panel["id"].startswith("n_")]

    @staticmethod
    def _refine_quality(profile: dict, cleaning: dict, roles: dict) -> None:
        """Nao aponta como defeito o que e esperado: CEP com zero a esquerda e cliente que recompra."""
        codes = {c["final"] for c in cleaning["colunas"] if c.get("final") and "zeros à esquerda" in (c.get("observacao") or "")}
        references = {roles[role] for role in ("cliente", "vendedor", "produto") if roles.get(role)}
        removed = 0
        for column in profile["detalhe_colunas"]:
            kept = [item for item in column["problemas"]
                    if not (item["codigo"] == "numero_armazenado_como_texto" and column["nome"] in codes)
                    and not (item["codigo"] == "identificador_com_duplicatas" and column["nome"] in references)]
            removed += len(column["problemas"]) - len(kept)
            column["problemas"] = kept
        profile["total_problemas"] -= removed

    def update_roles(self, analysis_id: str, papeis: dict) -> dict:
        """O analista confirma ou corrige o significado das colunas."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            papeis = dict(papeis or {})
            reason = papeis.pop("_justificativa", None)
            papeis.pop("_conferido", None)
            currency = papeis.pop("_moeda", None)
            if currency is not None:
                if currency not in CURRENCIES:
                    raise ValueError("Moeda inválida.")
                doc["moeda"] = currency
            before = (doc.get("negocio") or {}).get("papeis") or {}
            doc["papeis_confirmados"] = clean_roles(doc["resultado"]["perfil"], papeis)
            changed = sorted(role for role in set(before) | set(doc["papeis_confirmados"]) if before.get(role) != doc["papeis_confirmados"].get(role))
            doc["papeis_conferidos"] = True
            if changed:
                self._note(doc, "colunas", ", ".join(changed), reason)
            doc.pop("negocio", None)
            self.audit.append("papeis_confirmados", analise=analysis_id, papeis=sorted(doc["papeis_confirmados"]))
            self._execute(doc, self._db_passwords.get(analysis_id))
            self._save(doc)
        return self.get(analysis_id)

    @staticmethod
    def _answer_state(item: dict) -> dict:
        evidence = item.get("evidencia") or {}
        p_value = evidence.get("valor_p")
        return {"resposta": item.get("resposta"), "sha256": (item.get("resultado") or {}).get("sha256"), "valor_p": p_value,
                "confirmado": None if p_value is None else p_value < 0.05, "efeito": evidence.get("efeito"), "efeito_nome": evidence.get("efeito_nome"), "n": evidence.get("n")}

    def check_new_source(self, analysis_id: str, fonte: dict) -> dict:
        """Confere se o arquivo do novo periodo tem as colunas que a analise usa. So nomes e contagens."""
        doc = self._load(analysis_id)
        if doc["fonte"]["tipo"] != "arquivo" or (fonte or {}).get("tipo") != "arquivo":
            raise ValueError("A troca de arquivo vale para análises de arquivo. Bancos e pastas já leem os dados novos ao atualizar.")
        clean, _secret = self.split_secret(fonte)
        with self._open(clean, None) as source:
            raw = [row[0] for row in source.con.execute("DESCRIBE dados").fetchall()]
            rows = source.con.execute("SELECT count(*) FROM dados").fetchone()[0]
        before = {item["original"] for item in (doc.get("higienizacao_registro") or {}).get("colunas") or [] if item.get("original")}
        new = set(raw)
        return {"linhas": rows, "colunas": len(raw), "faltando": sorted(before - new), "novas": sorted(new - before)[:50]}

    def guided_update(self, analysis_id: str, fonte: dict | None = None, confirmado: bool = False) -> dict:
        """Atualizacao do mes: rele a fonte (ou troca pelo arquivo novo), refaz as perguntas salvas e compara."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            previous = copy.deepcopy(doc)
            before_rows, before_version = doc["resultado"]["perfil"]["linhas"], doc["resultado"]["versao"]
            if fonte:
                check = self.check_new_source(analysis_id, fonte)
                if check["faltando"] and not confirmado:
                    raise ValueError(f"O arquivo novo não tem {len(check['faltando'])} coluna(s) da análise. Confira e confirme para continuar.")
                clean, _secret = self.split_secret(fonte)
                doc["fonte"] = {**doc["fonte"], **{key: clean.get(key) for key in ("caminho", "arquivos", "aba", "padrao", "linhas_ignoradas")}}
            try:
                with progresso.scope(0, 60):
                    self._execute(doc, self._db_passwords.get(analysis_id), fresh=True, force=True)
                questions = list(doc.get("investigacoes") or [])[:GUIDED_QUESTIONS]
                compared, refreshed = [], {}
                with progresso.scope(60, 98), self._base(doc, self._db_passwords.get(analysis_id)) as base:
                    for number, item in enumerate(questions):
                        progresso.part(0, 100, number, len(questions), f"Refazendo as perguntas salvas ({number + 1} de {len(questions)})")
                        old = self._answer_state(item)
                        try:
                            answer = answer_question(base["fonte"], doc["resultado"]["perfil"], item["spec"], self._question_roles(doc), self._labels(doc), doc.get("periodo_manual"))
                        except ValueError as error:
                            compared.append({"id": item["id"], "pergunta": item["pergunta"], "situacao": "falhou", "motivo": str(error)[:120], "antes": old, "depois": None})
                            continue
                        new = self._answer_state(answer)
                        flipped = old["confirmado"] is not None and new["confirmado"] is not None and old["confirmado"] != new["confirmado"]
                        state = "virou" if flipped else "mudou" if new["sha256"] != old["sha256"] or new["resposta"] != old["resposta"] else "igual"
                        compared.append({"id": item["id"], "pergunta": item["pergunta"], "situacao": state, "antes": old, "depois": new})
                        sheet = answer.get("ficha") or {}
                        sheet.update(versao_dados=doc["resultado"]["versao"], fonte_hash=doc["resultado"]["fonte_hash"], numero_pergunta=sheet.get("numero_pergunta") or 1)
                        refreshed[item["id"]] = {**item, **answer, "criado_em": _now().isoformat(), "fonte_hash": doc["resultado"]["fonte_hash"], "versao_dados": doc["resultado"]["versao"]}
            except Exception:
                self._close_ready(analysis_id)
                doc = previous
                raise
            doc["investigacoes"] = [refreshed.get(item["id"], item) for item in doc.get("investigacoes") or []]
            order = {"virou": 0, "mudou": 1, "falhou": 2, "igual": 3}
            compared.sort(key=lambda entry: order[entry["situacao"]])
            doc["atualizacao_guiada"] = {
                "quando": _now().isoformat(), "versao_antes": before_version, "versao_depois": doc["resultado"]["versao"],
                "linhas_antes": before_rows, "linhas_depois": doc["resultado"]["perfil"]["linhas"], "trocou_arquivo": bool(fonte),
                "perguntas": compared, "resumo": {key: sum(1 for entry in compared if entry["situacao"] == key) for key in order},
                "correcoes": self._corrections_warning(doc),
                "alertas": len([item for item in doc.get("alertas") or [] if not item.get("lido")]),
            }
            self._save(doc)
            self.audit.append("atualizacao_guiada", analise=analysis_id, versao_dados=doc["resultado"]["versao"], trocou_arquivo=bool(fonte),
                              perguntas=len(compared), **{f"perguntas_{key}": value for key, value in doc["atualizacao_guiada"]["resumo"].items()})
        return self.get(analysis_id)

    def update_preparation(self, analysis_id: str, dados: dict | None, justificativa: str | None = None) -> dict:
        """Tipos, duplicatas por regra e colunas calculadas. Se algo falhar, a preparacao anterior continua."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            previous = copy.deepcopy(doc)
            doc["preparo"] = preparo.clean(dados)
            # Colunas novas ou de outro tipo: indicadores, perguntas sugeridas e focos sao refeitos.
            for key in ("negocio", "focos", "perguntas_sugeridas"):
                doc.pop(key, None)
            try:
                with progresso.scope(0, 100):
                    self._execute(doc, self._db_passwords.get(analysis_id), fresh=True)
            except Exception:
                self._close_ready(analysis_id)
                doc = previous
                raise
            self._note(doc, "preparo", "preparação", justificativa)
            self._save(doc)
            log = (doc.get("higienizacao_registro") or {}).get("preparo") or {}
            self.audit.append("preparo_alterado", analise=analysis_id, tipos=len(log.get("tipos") or []), calculadas=len(log.get("calculadas") or []),
                              duplicatas_removidas=(log.get("duplicatas") or {}).get("removidas", 0))
        return self.get(analysis_id)

    # Correcoes do analista
    @staticmethod
    def _corrections_warning(doc: dict) -> dict | None:
        log = (doc.get("higienizacao_registro") or {}).get("correcoes")
        if not log:
            return None
        return {"regras": len([r for r in log["regras"] if r["ativa"]]), "sem_efeito": [r["descricao"] for r in log["regras"] if r["ativa"] and not r["afetados"] and not r.get("erro")],
                "com_erro": [f"{r['descricao']}: {r['erro']}" for r in log["regras"] if r.get("erro")]}

    def update_corrections(self, analysis_id: str, regras: list | None, justificativa: str | None = None) -> dict:
        """Regras de correcao. Uma regra que nao pode ser aplicada desfaz a mudanca e volta com o motivo."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            rules = correcoes.clean(regras)
            previous = copy.deepcopy(doc)
            doc["correcoes"] = rules
            try:
                with progresso.scope(0, 100):
                    self._execute(doc, self._db_passwords.get(analysis_id), fresh=True)
                log = (doc.get("higienizacao_registro") or {}).get("correcoes") or {}
                failed = next((r for r in log.get("regras", []) if r.get("erro")), None)
                if failed:
                    raise correcoes.RuleError(f"{failed['descricao']}: {failed['erro']}")
            except Exception:
                self._close_ready(analysis_id)
                doc = previous
                raise
            self._note(doc, "correcoes", "correções", justificativa)
            self._save(doc)
            self.audit.append("correcoes_alteradas", analise=analysis_id, regras=len(rules), ativas=sum(1 for r in rules if r["ativa"]),
                              valores_alterados=log.get("valores_alterados", 0), linhas_excluidas=log.get("linhas_excluidas", 0), sem_efeito=log.get("sem_efeito", 0))
        return self.get(analysis_id)

    def _browse_doc(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        if not doc.get("resultado"):
            raise ValueError("A análise ainda não tem resultado.")
        if self._needs_secret(doc):
            raise PermissionError("Informe a senha do banco.")
        return doc

    def browse(self, analysis_id: str, filtros: list | None = None, ordem: dict | None = None, pagina: int = 0) -> dict:
        """Registros da base ja tratada, 100 por pagina, para o analista achar o que corrigir. Nada sai do programa."""
        with self.lock:
            doc = self._browse_doc(analysis_id)
            conditions = correcoes.conditions(filtros)
            with self._base(doc, self._db_passwords.get(analysis_id)) as base:
                con = base["fonte"].con
                types = correcoes.column_types(con)
                where, params = correcoes.where_sql(con, conditions, types) if conditions else ("TRUE", [])
                order = ""
                if ordem and ordem.get("coluna") in types:
                    order = f"ORDER BY {correcoes.quote(ordem['coluna'])} {'DESC' if ordem.get('desc') else 'ASC'} NULLS LAST"
                page = max(0, min(int(pagina or 0), 100_000))
                total = con.execute(f"SELECT count(*) FROM dados WHERE {where}", params).fetchone()[0]
                listed = ", ".join(f"{correcoes.quote(name)}::VARCHAR" for name in types)
                rows = con.execute(f"SELECT {listed} FROM dados WHERE {where} {order} LIMIT {correcoes.PAGE} OFFSET {page * correcoes.PAGE}", params).fetchall()
                protected = self._protected_columns(doc, base["registro"])
            profile = doc["resultado"]["perfil"]
            keys = [c["nome"] for c in profile["detalhe_colunas"] if c["nome"] in types and c["nome"] not in protected
                    and c.get("distintos") == profile["linhas"] and not c.get("nulos")]
            return {"colunas": [{"nome": name, "tipo": correcoes.kind_name(dtype), "protegida": name in protected} for name, dtype in types.items()],
                    "linhas": [list(row) for row in rows], "total": total, "pagina": page, "por_pagina": correcoes.PAGE, "chaves": keys}

    def column_values(self, analysis_id: str, coluna: str, busca: str | None = None) -> dict:
        """Valores distintos de uma coluna com a contagem, para montar uma troca de valores."""
        with self.lock:
            doc = self._browse_doc(analysis_id)
            with self._base(doc, self._db_passwords.get(analysis_id)) as base:
                con = base["fonte"].con
                if coluna not in correcoes.column_types(con):
                    raise ValueError("Coluna inválida.")
                col = correcoes.quote(coluna)
                where, params = (f"WHERE contains(lower({col}::VARCHAR), lower(?))", [str(busca)[:100]]) if busca else ("", [])
                rows = con.execute(f"SELECT {col}::VARCHAR, count(*) FROM dados {where} GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {correcoes.MAX_VALUES}", params).fetchall()
                distinct = con.execute(f"SELECT count(DISTINCT {col}) FROM dados {where}", params).fetchone()[0]
            return {"coluna": coluna, "valores": [{"valor": value, "registros": count} for value, count in rows], "distintos": distinct}

    def set_objective(self, analysis_id: str, objetivo: str) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            doc["objetivo"] = str(objetivo or "").strip()[:500]
            self._save(doc)
            self.audit.append("objetivo_definido", analise=analysis_id, preenchido=bool(doc["objetivo"]))
        return self.get(analysis_id)

    def set_period(self, analysis_id: str, periodo: dict | None, justificativa: str | None = None) -> dict:
        """Periodo escolhido a mao. Sem periodo, volta aos meses completos encontrados pelo programa."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            roles = (doc.get("negocio") or {}).get("papeis") or {}
            if periodo and not roles.get("data_evento"):
                raise ValueError("Indique a data da venda antes de escolher o período.")
            doc["periodo_manual"] = {"inicio": str(periodo.get("inicio")), "fim": str(periodo.get("fim"))} if periodo else None
            doc.pop("negocio", None)
            self._note(doc, "periodo", f"{periodo.get('inicio')} a {periodo.get('fim')}" if periodo else "automático", justificativa)
            self.audit.append("periodo_definido", analise=analysis_id, manual=bool(periodo))
            try:
                self._execute(doc, self._db_passwords.get(analysis_id))
            except ValueError:
                raise
            self._save(doc)
        return self.get(analysis_id)

    def checklist(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        if not doc.get("resultado"):
            raise ValueError("A análise ainda não tem resultado.")
        view = self._readable(doc)
        items = jornada.checklist(doc, manual_changes(view))
        repeats = view.get("repeticoes") or {}
        if repeats:
            titles = {panel["id"]: panel["titulo"] for panel in view["paineis"]}
            names = [f"{titles[key]} (repete {item['titulo']})" for key, item in repeats.items() if key in titles]
            items.append({"id": "repeticoes", "texto": "Painéis sem repetição", "situacao": "atencao",
                          "detalhe": f"{len(names)} {'painel parece repetir' if len(names) == 1 else 'painéis parecem repetir'} outro: {'; '.join(names[:3])}{' e outros' if len(names) > 3 else ''}. Remova o que sobrar antes de apresentar."})
        stale = [item["titulo"] for item in [*view["paineis"], *((view.get("negocio") or {}).get("conclusoes") or [])] if item.get("texto_desatualizado")]
        if stale:
            # Texto escrito a mao nao se atualiza sozinho: os numeros citados podem ser de outra versao dos dados.
            items.append({"id": "textos", "texto": "Textos editados conferidos com os dados atuais", "situacao": "atencao",
                          "detalhe": f"Os dados mudaram depois da edição de: {', '.join(stale[:3])}{' e outros' if len(stale) > 3 else ''}. Confira os números citados."})
        return {"itens": items, "pendentes": sum(1 for item in items if item["situacao"] != "ok"),
                "criticos": sum(1 for item in items if item["situacao"] == "critico")}

    def sql_bundle(self, analysis_id: str) -> dict:
        doc = self._load(analysis_id)
        self.audit.append("sql_exportado", analise=analysis_id, paineis=len(doc["paineis"]))
        return {"nome": f"{self._suggested_name(doc, 'sql')}.sql", "texto": jornada.sql_bundle(self._readable(doc), mensagens.idioma_da_analise(doc))}

    def differences(self, analysis_id: str, versao: int | None = None) -> dict:
        return jornada.differences(self._readable(self._load(analysis_id)), versao)

    def compare_cuts(self, analysis_id: str, coluna: str, a: str, b: str) -> dict:
        """Os mesmos indicadores em dois recortes, como duas regioes, lado a lado."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            option = next((item for item in (doc.get("resultado") or {}).get("filtros", []) if item["coluna"] == coluna), None)
            if option is None or a not in option["valores"] or b not in option["valores"] or a == b:
                raise ValueError("Escolha dois valores diferentes da mesma coluna.")
            with self._base(doc, self._db_passwords.get(analysis_id)) as base:
                first = self._cut(base["fonte"], doc, {coluna: a}, lambda source: jornada.run_cut(source, doc))
                second = self._cut(base["fonte"], doc, {coluna: b}, lambda source: jornada.run_cut(source, doc))
            view = self._readable(doc)
            return {"coluna": coluna, "a": a, "b": b, "linhas": jornada.compare_cuts(view, first, second)}

    def update_targets(self, analysis_id: str, metas: dict) -> dict:
        """Metas por indicador. Mudam so o semaforo: a consulta e o resultado continuam iguais."""
        with self.lock:
            doc = self._load(analysis_id)
            doc["metas"] = clean_targets(metas, doc["paineis"])
            self._save(doc)
            self.audit.append("metas_definidas", analise=analysis_id, quantidade=len(doc["metas"]))
        return self.get(analysis_id)

    def update_terms(self, analysis_id: str, temas: list) -> dict:
        """Temas e palavras que o analista quer procurar nos comentarios."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            if not doc.get("resultado"):
                raise ValueError("A análise ainda não tem resultado.")
            doc["termos"] = clean_terms(temas)
            # Quem define temas quer ver os paineis, mesmo que antes os tenha retirado.
            doc["negocio_removidos"] = [item for item in doc.get("negocio_removidos") or [] if not item.startswith("n_termos")]
            doc.pop("negocio", None)
            self.audit.append("temas_definidos", analise=analysis_id, temas=len(doc["termos"]), palavras=sum(len(item["palavras"]) for item in doc["termos"]))
            self._execute(doc, self._db_passwords.get(analysis_id))
            self._save(doc)
        return self.get(analysis_id)

    def read_alerts(self, analysis_id: str) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            for item in doc.get("alertas") or []:
                item["lido"] = True
            self._save(doc)
        return self.get(analysis_id)

    @staticmethod
    def _mark_protected(profile: dict, cleaning: dict, decisions: dict[str, str]) -> None:
        """Coluna mascarada nao vira categoria, filtro nem alerta de qualidade."""
        protected = {c["final"] for c in cleaning["colunas"] if c["final"] and decisions.get(c["original"], "manter") not in {"manter", "pseudonimizar"}}
        # Pseudonimo preserva a contagem de pessoas distintas: o codigo do cliente continua servindo
        # para clientes, recompra e RFM, sem mostrar valores frequentes.
        pseudonyms = {c["final"] for c in cleaning["colunas"] if c["final"] and decisions.get(c["original"]) == "pseudonimizar"}
        removed = 0
        for col in profile["detalhe_colunas"]:
            if col["nome"] in protected:
                removed += len(col["problemas"])
                col.update(classe="protegida", problemas=[], mais_frequentes=[])
            elif col["nome"] in pseudonyms:
                removed += len(col["problemas"])
                col.update(classe="identificador", problemas=[], mais_frequentes=[], pseudonimizada=True)
        profile["total_problemas"] -= removed
        classes: dict[str, int] = {}
        for col in profile["detalhe_colunas"]:
            classes[col["classe"]] = classes.get(col["classe"], 0) + 1
        profile["classes"] = classes

    @staticmethod
    def _filter_options(source, profile: dict) -> list[dict]:
        options = []
        for col in profile["detalhe_colunas"]:
            if col["classe"] != "dimensao" or not 2 <= col["distintos"] <= 50:
                continue
            quoted = '"' + col["nome"].replace('"', '""') + '"'
            values = source.con.execute(f"SELECT DISTINCT {quoted}::VARCHAR FROM dados WHERE {quoted} IS NOT NULL ORDER BY 1").fetchall()
            options.append({"coluna": col["nome"], "valores": [row[0] for row in values]})
            if len(options) == 6:
                break
        return options

    def filtered(self, analysis_id: str, filtros: dict[str, str]) -> dict:
        """Recalcula os paineis para um recorte, sem alterar o resultado salvo."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            allowed = {o["coluna"] for o in (doc.get("resultado") or {}).get("filtros", [])}
            active = {k: v for k, v in filtros.items() if v not in (None, "")}
            if set(active) - allowed:
                raise ValueError("Filtro inválido.")
            with self._base(doc, self._db_passwords.get(analysis_id)) as base:
                return self._cut(base["fonte"], doc, active, lambda source: {panel["id"]: run_panel(source, panel) for panel in doc["paineis"]})

    @staticmethod
    def _cut(source, doc: dict, active: dict, action):
        """Executa `action` num recorte da base. A base guardada volta intacta no fim."""
        if not active:
            return action(source)
        where = " AND ".join('"' + k.replace('"', '""') + '"::VARCHAR = ?' for k in active)
        kind = "VIEW" if source.con.execute("SELECT table_type FROM information_schema.tables WHERE table_name = 'dados'").fetchone()[0] == "VIEW" else "TABLE"
        source.con.execute(f"CREATE TABLE _recorte AS SELECT * FROM dados WHERE {where}", list(active.values()))
        source.con.execute(f"ALTER {kind} dados RENAME TO _base_completa")
        try:
            source.con.execute("ALTER TABLE _recorte RENAME TO dados")
            return action(source)
        finally:
            source.con.execute("DROP TABLE IF EXISTS dados")
            source.con.execute("DROP TABLE IF EXISTS _recorte")
            source.con.execute(f"ALTER {kind} _base_completa RENAME TO dados")

    def refresh(self, analysis_id: str, senha: str | None = None) -> dict:
        with self.lock:
            doc = self._load(analysis_id)
            if senha:
                self._db_passwords[analysis_id] = {"senha": senha}
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            # Pedido explicito do analista: o resultado guardado e sempre regravado, mesmo que a
            # impressao dos paineis nao tenha mudado. E assim que uma divergencia do dossie se resolve.
            self._execute(doc, self._db_passwords.get(analysis_id), fresh=True, force=True)
            self._save(doc)
        return self.get(analysis_id)

    @staticmethod
    def _validated_panels(paineis: list[dict]) -> list[dict]:
        """Painel saneado para o cofre. Veja `_irmao_de_painel` para o irmao `mensagens`."""
        clean = []
        seen = set()
        for panel in paineis:
            if panel.get("tipo") not in TYPES:
                raise ValueError("Tipo de painel inválido.")
            panel_id = str(panel.get("id") or f"p_{uuid.uuid4().hex[:10]}")
            if panel_id in seen:
                raise ValueError("Painel duplicado.")
            seen.add(panel_id)
            validate_select(str(panel.get("sql", "")), "duckdb", {"dados"})
            item = {"id": panel_id, "titulo": str(panel.get("titulo") or "Sem título")[:120], "tipo": panel["tipo"], "sql": str(panel["sql"])}
            if panel.get("visual"):
                item["visual"] = clean_visual(panel["visual"])
            irmao = _irmao_de_painel(panel.get("mensagens"))
            if irmao:
                item["mensagens"] = irmao
            clean.append(item)
        if not clean:
            raise ValueError("Mantenha ao menos um painel.")
        return clean

    def set_small_groups(self, analysis_id: str, minimo: int) -> dict:
        """Minimo de registros por grupo nas entregas (0 desliga). A tela do analista continua completa."""
        minimo = int(minimo)
        if minimo not in sigilo.OPTIONS:
            raise ValueError("Mínimo inválido.")
        with self.lock:
            doc = self._load(analysis_id)
            doc["minimo_celula"] = minimo
            results = (doc.get("resultado") or {}).get("paineis") or {}
            # Resultado de versao antiga nao tem o tamanho dos grupos: executa de novo para poder proteger.
            if minimo and any(r and not r.get("erro") and "tamanhos" not in r and sigilo.with_group_size(p["sql"]) for p in doc["paineis"] for r in [results.get(p["id"])]):
                if self._needs_secret(doc):
                    raise PermissionError("Informe a senha do banco.")
                self._execute(doc, self._db_passwords.get(analysis_id), force=True)
            self._save(doc)
            self.audit.append("sigilo_definido", analise=analysis_id, minimo=minimo)
        return self.get(analysis_id)

    def update_panels(self, analysis_id: str, paineis: list[dict], justificativa: str | None = None) -> dict:
        clean = self._validated_panels(paineis)
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            kept = {panel["id"] for panel in clean}
            own = (doc.get("textos") or {}).get("painel") or {}
            stored = {panel["id"]: panel for panel in doc["paineis"]}
            # O ECO DA TELA NAO GRAVA. A lista que chega aqui e a que a tela RECEBEU renderizada, e
            # grava-la reescreveria o campo gravado com o texto do idioma da analise -- e apagaria o
            # irmao, que a tela nao devolve. `_sem_eco_do_irmao` repoe os dois. Isto vem ANTES de
            # `own`, de `edited` e de qualquer outro uso de `panel["titulo"]`: o sincronismo do titulo
            # do analista copia esse mesmo valor, e copiar o eco levaria o texto renderizado para
            # dentro do texto AUTORAL.
            labels_do_painel = self._labels(doc)
            idioma_do_painel = mensagens.idioma_da_analise(doc)
            textos_do_painel = doc.get("textos") or {}
            versao_do_painel = (doc.get("resultado") or {}).get("versao")
            # O TITULO QUE A TELA MANDOU, guardado ANTES da reposicao, e e ele que o sincronismo do
            # texto do analista usa -- nunca o reposto. Medido: com o reposto, uma ida-e-volta sem
            # edicao nenhuma sobrescrevia o titulo AUTORAL com o texto da regra, porque a reposicao
            # devolve o gravado e o sincronismo copiava esse valor para dentro de `textos.painel`.
            recebidos = {panel["id"]: panel.get("titulo") for panel in clean}
            # O `else panel` E A PORTA EM QUE GRAVADO E ESPECIFICACAO PODEM DEIXAR DE CORRESPONDER, e
            # ela esta declarada aqui porque a reconferencia da PR #21 procurou essa divergencia na
            # porta ERRADA. Ela nao esta em `update_visual` -- medido: ele nao tem parametro `titulo` e
            # `clean_visual` descarta a chave --, e sim no painel NOVO e no painel SEM IRMAO GRAVADO:
            # sem contraparte no cofre, nao ha o que repor, entao o `titulo` e o irmao que chegam valem
            # os dois, e nada exige que um renderize o outro.
            #
            # MEDIDO: painel novo com titulo proprio e irmao de outra chave grava os dois, e a LEITURA
            # mostra o do irmao -- o campo gravado fica com o texto do cliente e o leitor ve outra coisa.
            #
            # NADA A CONSERTAR, e o motivo e que a divergencia e AUTOINFLIGIDA: quem a produz e o mesmo
            # chamador que ja escolhe o titulo, e ele a faz consigo mesmo. O painel do PRODUTO nao cai
            # nela, porque `negocio._panel` e `nivel._painel_de_nivel` derivam o texto gravado da
            # propria especificacao -- e e isso que
            # `tests/test_texto_de_painel_por_idioma.py::test_todo_painel_das_superficies_migradas_tem_irmao_mensagens`
            # afirma folha por folha. A condicao de saida: se um dia o painel da API passar a ser lido
            # como se fosse do produto (por exemplo, entrando na grade), a correspondencia tem de ser
            # exigida aqui.
            clean = [self._sem_eco_do_irmao(panel, stored[panel["id"]], labels_do_painel,
                                            idioma_do_painel, textos_do_painel, versao_do_painel)
                     if panel["id"] in stored else panel for panel in clean]
            for panel in clean:
                # O editor de SQL tambem muda o titulo: se ha um titulo proprio, ele acompanha a mudanca.
                if own.get(panel["id"], {}).get("titulo"):
                    own[panel["id"]]["titulo"] = recebidos[panel["id"]]
                # A legenda propria vem da tela; a guardada no painel continua a da regra.
                if "legenda" in own.get(panel["id"], {}) and panel["id"] in stored:
                    self._keep_rule_caption(panel, stored[panel["id"]])
            removed = [panel["titulo"] for panel in doc["paineis"] if panel["id"] not in kept]
            edited = [panel["titulo"] for panel in clean if any(old["id"] == panel["id"] and old["sql"] != panel["sql"] for old in doc["paineis"])]
            if removed or edited:
                self._note(doc, "painel_removido" if removed else "painel_alterado", ", ".join(removed or edited), justificativa)
            gone = {panel["id"] for panel in doc["paineis"] if panel["id"].startswith("n_") and panel["id"] not in kept}
            # Um indicador retirado pelo usuario nao volta sozinho quando os dados mudam.
            doc["negocio_removidos"] = sorted((set(doc.get("negocio_removidos") or []) | gone) - kept)
            # Os removidos ficam guardados para o analista restaurar. Restaurar e so devolver o painel a lista.
            now = _now().isoformat()
            old_trash = doc.get("paineis_removidos") or []
            restored = [item["id"] for item in old_trash if item["id"] in kept]
            if restored:
                self.audit.append("paineis_restaurados", analise=analysis_id, quantidade=len(restored))
            trash = [item for item in old_trash if item["id"] not in kept]
            for position, panel in enumerate(doc["paineis"]):
                if panel["id"] not in kept:
                    trash = [item for item in trash if item["id"] != panel["id"]]
                    before = doc["paineis"][position - 1]["id"] if position else None
                    trash.insert(0, {**panel, "removido_em": now, "posicao": position, "depois_de": before, "motivo": str(justificativa or "").strip()[:500] or None})
            doc["paineis_removidos"] = trash[:MAX_REMOVED]
            doc["paineis"] = clean
            self.audit.append("paineis_alterados", analise=analysis_id, quantidade=len(clean))
            self._execute(doc, self._db_passwords.get(analysis_id))
            self._save(doc)
        return self.get(analysis_id)

    def reorder_panels(self, analysis_id: str, ids: list[str]) -> dict:
        """Muda so a ordem de apresentacao. Nao reexecuta nada e nao muda o resultado."""
        with self.lock:
            doc = self._load(analysis_id)
            current = {panel["id"]: panel for panel in doc["paineis"]}
            if sorted(ids or []) != sorted(current):
                raise ValueError("A ordem precisa ter todos os painéis.")
            doc["paineis"] = [current[key] for key in ids]
            self.audit.append("paineis_reordenados", analise=analysis_id, quantidade=len(ids))
            self._save(doc)
        return self.get(analysis_id)

    def hide_conclusions(self, analysis_id: str, ocultas: list[str], justificativa: str | None = None) -> dict:
        """O analista retira conclusoes do resumo. Nao reexecuta nada: so muda o que e apresentado."""
        with self.lock:
            doc = self._load(analysis_id)
            known = {item["id"]: item["titulo"] for item in (doc.get("negocio") or {}).get("conclusoes") or []}
            wanted = [str(item) for item in ocultas or []]
            if any(item not in known for item in wanted):
                raise ValueError("Conclusão não encontrada.")
            before = set(doc.get("conclusoes_ocultas") or [])
            # Ocultas que sumiram da leitura atual continuam guardadas: voltam a valer se a conclusao voltar.
            kept = sorted({item for item in before if item not in known} | set(wanted))
            added = [known[item] for item in wanted if item not in before]
            if added:
                self._note(doc, "conclusao_retirada", ", ".join(added), justificativa)
            doc["conclusoes_ocultas"] = kept
            self.audit.append("conclusoes_retiradas", analise=analysis_id, quantidade=len([item for item in kept if item in known]))
            self._save(doc)
        return self.get(analysis_id)

    def update_visual(self, analysis_id: str, panel_id: str, tipo: str, visual: dict) -> dict:
        """Troca so a forma de exibir. Nao reexecuta a consulta nem altera o hash do resultado."""
        if tipo not in CHART_TYPES:
            raise ValueError("Tipo de gráfico inválido.")
        with self.lock:
            doc = self._load(analysis_id)
            panel = next((item for item in doc["paineis"] if item["id"] == panel_id), None)
            if panel is None:
                raise KeyError(panel_id)
            if panel["tipo"] == "indicador":
                raise ValueError("Indicadores não têm tipo de gráfico.")
            cleaned = clean_visual(visual)
            # O ECO DA TELA NAO GRAVA, pelo mesmo motivo de `update_panels`: `visual` chega com a
            # legenda, a janela e a unidade JA RENDERIZADAS, e grava-las trocaria o campo gravado pelo
            # texto do idioma da analise. A reposicao e a mesma funcao, para nao haver duas regras.
            sem_eco = self._sem_eco_do_irmao({**panel, "visual": cleaned}, panel, self._labels(doc),
                                             mensagens.idioma_da_analise(doc),
                                             doc.get("textos") or {},
                                             (doc.get("resultado") or {}).get("versao"),
                                             campos=CAMPOS_DO_IRMAO_DO_PAINEL[1:])
            cleaned = sem_eco.get("visual") or {}
            irmao_do_painel = sem_eco.get("mensagens") or {}
            # A forma especial vem da analise que gerou o painel. A tela nao a troca.
            cleaned.pop("forma", None)
            if (panel.get("visual") or {}).get("forma"):
                cleaned["forma"] = panel["visual"]["forma"]
            if "legenda" in ((doc.get("textos") or {}).get("painel") or {}).get(panel_id, {}):
                cleaned = self._keep_rule_caption({"visual": cleaned}, panel).get("visual", {})
            result = (doc.get("resultado") or {}).get("paineis", {}).get(panel_id)
            if result and not result.get("erro") and tipo not in compatible_charts({**panel, "visual": cleaned}, result):
                raise ValueError("Este tipo de gráfico não é compatível com os dados do painel.")
            panel["tipo"] = tipo
            panel["visual"] = cleaned
            # O IRMAO ACOMPANHA: campo de `visual` que a tela EDITOU (nao ecoou) perde o irmao, senao o
            # gravado e o irmao passariam a discordar e a leitura imprimiria o do catalogo por cima do
            # que o analista escreveu.
            if irmao_do_painel:
                panel["mensagens"] = irmao_do_painel
            else:
                panel.pop("mensagens", None)
            self._save(doc)
            shown = self._own_panel_text(panel, ((doc.get("textos") or {}).get("painel") or {}).get(panel_id), None)
        return {"id": panel_id, "tipo": tipo, "visual": shown.get("visual") or {}}

    def choose_focus(self, analysis_id: str, ids: list[str]) -> dict:
        """Monta o painel com os pontos escolhidos. Lista vazia volta ao painel padrao."""
        with self.lock:
            doc = self._load(analysis_id)
            if self._needs_secret(doc):
                raise PermissionError("Informe a senha do banco.")
            available = {item["id"]: item for item in doc.get("focos", [])}
            if set(ids) - set(available):
                raise ValueError("Ponto de foco inválido.")
            standard = (level_panels(doc["resultado"]["perfil"], doc["fonte"]["nivel"], self._labels(doc),
                                     mensagens.idioma_da_analise(doc)) if is_level(doc["fonte"])
                        else default_panels(doc["resultado"]["perfil"], doc.get("periodo_padrao"), self._labels(doc)))
            standard_ids = {panel["id"] for panel in standard}
            if _business_kpis(doc["paineis"]):
                standard = []  # os indicadores de negocio ja ocupam o lugar do painel padrao
            custom = [p for p in doc["paineis"] if p["id"] not in standard_ids and not p["id"].startswith("f_")]
            if ids:
                chosen = [panel for item in doc["focos"] if item["id"] in ids for panel in item["paineis"]]
                panels = [p for p in standard if p["tipo"] == "indicador"] + chosen + custom
            else:
                panels = standard + custom
            # Mantem o tipo de grafico que o usuario ja escolheu para o mesmo painel.
            current = {panel["id"]: panel for panel in doc["paineis"]}
            panels = [{**panel, "tipo": current[panel["id"]]["tipo"], "visual": current[panel["id"]].get("visual")} if panel["id"] in current else panel for panel in panels]
            doc["paineis"] = self._validated_panels(panels)
            doc["focos_escolhidos"] = [item["id"] for item in doc["focos"] if item["id"] in ids]
            self.audit.append("foco_definido", analise=analysis_id, pontos=len(ids), tipos=sorted({available[i]["tipo"] for i in ids}))
            self._execute(doc, self._db_passwords.get(analysis_id))
            self._save(doc)
        return self.get(analysis_id)

    def delete(self, analysis_id: str) -> None:
        self._load(analysis_id)
        with self.lock:
            self._close_ready(analysis_id)
            self.require_vault().delete(f"analises/{analysis_id}")
            LevelCache.forget(self.vault, analysis_id)
            self._db_passwords.pop(analysis_id, None)
            self.audit.append("analise_excluida", analise=analysis_id)

    # Atualizacao automatica
    def start_scheduler(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="atualizador")
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(30):
            if self.lock_if_idle():
                continue
            self.run_due()

    def run_due(self, now: datetime | None = None) -> int:
        vault = self.vault
        if vault is None:
            return 0
        moment = now or _now()
        count = 0
        with self.lock:
            # Nao mantem a base em memoria depois que o analista para de perguntar.
            if self._ready and _now() - self._ready["usado"] > timedelta(minutes=IDLE_MINUTES):
                self._close_ready()
        for name in vault.list("analises"):
            if self._stop.is_set():
                break
            with self.lock:
                doc = vault.read_json(name)
                if not doc or not doc["atualizacao"]["ativa"] or self._needs_secret(doc) or not doc.get("proxima"):
                    continue
                if datetime.fromisoformat(doc["proxima"]) > moment:
                    continue
                try:
                    # Atualizacao le a fonte de novo. So guarda a base se ela ja estava em uso.
                    self._execute(doc, self._db_passwords.get(doc["id"]), fresh=True, keep=False)
                    count += 1
                except Exception as error:
                    doc["erro_atualizacao"] = f"Falha na atualização ({type(error).__name__})."
                    doc["proxima"] = (_now() + timedelta(minutes=REFRESH_MINUTES)).isoformat()
                self._save(doc)
        return count

    # Tema e relatorios
    def theme(self) -> dict:
        return {**DEFAULT_THEME, **(self.require_vault().read_json("tema", {}) or {})}

    def public_theme(self) -> dict:
        theme = self.theme()
        return {**theme, "modelo_docx": bool(theme.get("modelo_docx"))}

    def save_theme(self, changes: dict) -> dict:
        theme = self.theme()
        for key in ("empresa", "titulo", "autor", "rodape"):
            if key in changes:
                theme[key] = str(changes[key] or "")[:200]
        for key in ("cor_primaria", "cor_secundaria"):
            if key in changes:
                if not COLOR.match(str(changes[key])):
                    raise ValueError("Cor inválida.")
                theme[key] = readable_on_white(changes[key].lower())
        if "referencia" in changes and changes["referencia"]:
            raw = self._decode(changes["referencia"])
            try:
                theme.update(palette_from_image(raw))
            except (OSError, SyntaxError, ValueError) as error:
                raise ValueError("Imagem inválida. Use PNG, JPG ou WEBP.") from error
        # O logo do cliente fica na identificacao de cada analise, nunca no tema global.
        theme["logo"] = None
        if "modelo_docx" in changes:
            if changes["modelo_docx"]:
                raw = self._decode(changes["modelo_docx"])
                if not raw.startswith(b"PK"):
                    raise ValueError("O modelo precisa ser um arquivo .docx.")
                theme["modelo_docx"] = base64.b64encode(raw).decode()
            else:
                theme["modelo_docx"] = None
        self.require_vault().write_json("tema", theme)
        return self.public_theme()

    @staticmethod
    def _as_png(raw: bytes) -> bytes:
        import io
        from PIL import Image
        image = Image.open(io.BytesIO(raw)).convert("RGBA")
        image.thumbnail((900, 900))
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        return buffer.getvalue()

    @staticmethod
    def _decode(value: str) -> bytes:
        try:
            raw = base64.b64decode(value.split(",", 1)[-1], validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("Arquivo inválido.") from error
        if len(raw) > MAX_UPLOAD:
            raise ValueError("Arquivo acima de 8 MB.")
        return raw

    def build_report(self, analysis_id: str, formato: str, destino: str | None = None, nome: str | None = None,
                     confirmado: bool = False, sobrescrever: bool = False, resumo: bool = False) -> dict:
        """Relatorio completo ou, com `resumo`, so o resumo executivo para encaminhar ao gestor."""
        doc = self._load(analysis_id)
        if not doc.get("resultado"):
            raise ValueError("A análise ainda não tem resultado.")
        if formato not in {"pdf", "docx"}:
            raise ValueError("Formato inválido.")
        if resumo and not (doc.get("negocio") or {}).get("conclusoes"):
            raise ValueError("Esta análise não tem resumo executivo.")
        target, kind = self._export_target(analysis_id, doc, "resumo" if resumo else "relatorio", formato, destino, nome, confirmado, sobrescrever)
        identity = doc.get("identificacao") or {}
        theme = {
            **self.theme(), "autor": identity.get("analista", ""), "cargo": identity.get("cargo", ""),
            "contato": identity.get("contato", ""), "empresa": identity.get("empresa", ""), "logo": identity.get("logo"),
        }
        work = Path(tempfile.mkdtemp(prefix="safe-analytics-saida-"))
        try:
            draft = work / f"relatorio.{formato}"
            progresso.step(15, "Montando gráficos e textos")
            idioma = mensagens.idioma_da_analise(doc)
            (build_pdf if formato == "pdf" else build_docx)(sigilo.protect_view(self._readable(doc), doc.get("minimo_celula", 0), idioma), theme, draft, resumo=resumo, idioma=idioma)
            progresso.step(92, "Salvando o arquivo")
            digest = deliver(draft, target, sobrescrever)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if destino is not None:
            self.last_destination = str(target.parent)
        self.audit.append("resumo_gerado" if resumo else "relatorio_gerado", analise=analysis_id, formato=formato, sha256=digest, versao_dados=doc["resultado"]["versao"], destino_tipo=kind)
        with self.lock:
            saved = self._load(analysis_id)
            saved["entregas"] = int(saved.get("entregas") or 0) + 1
            self._save(saved)
        return {"caminho": str(target), "sha256": digest}
