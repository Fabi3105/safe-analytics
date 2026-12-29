"""Procedimentos de auditoria de dados: linhagem, conciliacao, integridade, robustez e checklist.

Inspirado nos conceitos de evidencia (ISA 500), procedimentos analiticos (ISA 520) e amostragem
(ISA 530). O programa aplica testes objetivos e nao substitui nem certifica um trabalho de auditoria.
"""

from __future__ import annotations

import hashlib
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import numpy as np
from scipy import stats

from . import formato
from . import mensagens
from .analysis import default_panels, is_additive
from .cleaning import numeric_text_sql
from .connectors import VIEW_NAME, Source, file_sha256, resolve_selection
from .databases import config_de, registro_do_canal
from .negocio import STRAY_SHARE, complete_period
from .identidade import conta_como, para_documento
from .rotulos_auditoria import CHECKLIST, SEVERIDADE

# ------------------------------------------------------------------------------------------------
# AS CHAVES DE CATALOGO DO TEXTO QUE O CHECKLIST GRAVA.
#
# O MESMO MECANISMO DE `evidence.py`: cada campo de texto que este modulo grava no dossie ganha um
# irmao `{chave, args}` sob `mensagens`, e o texto gravado continua em portugues byte a byte.
#
# O QUE FICA DE FORA, E ESTA E A DECISAO DO DONO DE 17/12 ESCRITA EM CODIGO: a `evidencia` de um item
# de checklist NAO ganha chave. Ela e montada A PARTIR DA BASE -- contagens, nomes de coluna, meses
# ausentes, nomes de painel -- e nao tem conjunto finito de chaves, entao ela e DADO, e dado nao se
# traduz. Ela esta declarada na gaveta `dado` do inventario da E1, com o caso que afirma que nenhum
# literal de catalogo aparece nela.
#
# MEDIDO E REPORTADO, porque e divergencia e nao ajuste: DOIS dos vinte e dois itens tem `evidencia`
# que e CONSTANTE PURA, sem nenhum dado interpolado (o item "Os dados foram lidos sem alterar a
# fonte?" e o item de metodo). Pelo criterio do dono -- "montada a partir da base", "sem conjunto
# finito de chaves" -- esses dois nao se encaixam, e para eles a gaveta `dado` significa portugues
# que nenhum idioma alcanca. O criterio e DERIVADO por `ast` em
# `tests/test_frases_do_dossie.py::test_a_evidencia_de_item_de_checklist_e_dado_por_derivacao`, que
# conta os dois lados e REPROVA se o numero mudar. A decisao de traduzi-los e do dono e nao desta PR.
# ------------------------------------------------------------------------------------------------
# O PREFIXO LIDO DE VOLTA, e a unica constante de chave que sobra neste modulo.
#
# As chaves sao MONTADAS com o prefixo LITERAL dentro da f-string (`f"dossie.criterio.{codigo}..."`),
# e nao a partir desta constante, e isso e exigencia do instrumento e nao estilo:
# `tests/inventario_de_texto.chaves_por_modulo` deriva por `ast` as chaves que cada modulo cita, e de
# uma f-string ela so entende o caso em que o PRIMEIRO pedaco e constante. Com o prefixo vindo de uma
# variavel, as chaves desta superficie ficariam invisiveis para a derivacao -- e `pendentes.dossie` do
# catalogo traduzido sairia VAZIO, fazendo `pendentes.dossie == []` da E3b ser verdade a vazio.
#
# Esta constante existe para o caminho CONTRARIO: recortar o codigo de dentro da chave gravada. Que
# ela continua de acordo com o prefixo que os sitios escrevem e afirmado por comportamento, e nao por
# leitura de fonte, em `tests/test_frases_do_dossie.py`.
CHAVE_DA_AREA = "dossie.checklist.area."

# Atalho local, o mesmo nome que `negocio.py`, `nivel.py` e `evidence.py` usam.
_m = mensagens.especificacao

MATERIALITY = 0.005
MAX_HASH_BYTES = 5 * 1024**3
MAX_EXACT_ROWS = 5_000_000
SAMPLE_KEY_ITEMS = 5
SAMPLE_RANDOM = 20
BENFORD_MIN = 1000
BENFORD_MIN_RANGE = 100
BENFORD_LIMITS = ((0.006, "Conformidade próxima"), (0.012, "Conformidade aceitável"), (0.015, "Conformidade marginal"))
NUMERIC = ("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT", "FLOAT", "DOUBLE", "DECIMAL")


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _is_numeric(kind: str | None) -> bool:
    return bool(kind) and kind.startswith(NUMERIC)


def _visible(profile: dict) -> list[dict]:
    return [c for c in profile["detalhe_colunas"] if c["classe"] != "protegida"]


# Linhagem
def _file_entry(item: Path, budget: list[int]) -> dict:
    info = item.stat()
    digest = None
    if budget[0] >= info.st_size:
        budget[0] -= info.st_size
        digest = file_sha256(item)
    return {"arquivo": item.name, "bytes": info.st_size, "modificado_em": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()[:19], "sha256": digest}


def _fonte_de_arquivos() -> dict:
    """O rotulo `Arquivos` de uma fonte de arquivo, com o irmao ao lado. UM lugar, nao dois.

    O SQL DA CONSULTA NAO ENTRA NO IRMAO, e isso e proposital: fonte de arquivo nao tem consulta, e
    fonte de banco com `sql` gravado guarda o SQL DO ANALISTA -- texto autoral, que sai byte a byte.
    """
    return mensagens.com_irmao({"tipo": _m("dossie.linhagem.arquivos")})


def lineage(fonte: dict) -> list[dict]:
    """Inventario das fontes, com hash por arquivo. Mostra o nome, sem expor o caminho completo."""
    budget = [MAX_HASH_BYTES]
    if fonte["tipo"] == "banco":
        conexao = fonte.get("conexao", {})
        # O CANAL entra no dossie pelo mesmo motivo que o SQL executado ja entra: o dossie e a
        # testemunha que sobrevive a falha de lista. E entra em TODA conexao, inclusive nas
        # verificadas -- registro que so aparece no caso ruim e sinalizador, nao e registro.
        # Forma e nunca valor: postura e se conferiu, nada de endereco nem de caminho de arquivo.
        # UMA CHAVE SO PARA O ROTULO DO BANCO, e a segunda nao existe porque o ramo dela NAO E
        # ALCANCAVEL. Ate `d5180c8` o rotulo era `f"Banco {conexao.get('tipo','')}".strip()`, e o
        # `strip` so tinha efeito com o tipo VAZIO -- cena que esta linha nunca ve: o proprio literal
        # de dicionario abaixo chama `registro_do_canal(config_de(conexao))`, que le `CANAL[cfg.tipo]`,
        # e tipo vazio nao e chave de `CANAL`. Fonte de banco sem tipo estoura ANTES de o rotulo
        # importar. Medido em `tests/test_frases_do_dossie.py`, que monta a cena e afirma o estouro.
        #
        # Uma chave `Banco` sem tipo seria FORMA SEM CONSUMIDOR, e forma sem consumidor e porta de
        # tras: bastaria declara-la para um rotulo entrar por ela sem nenhum sitio pedindo.
        irmao = {"tipo": _m("dossie.linhagem.banco_com_tipo",
                            dado_tipo=str(conexao.get("tipo", "") or "")),
                 "consulta": fonte["sql"] if fonte.get("sql")
                 else _m("dossie.linhagem.tabela", dado_tabela=str(fonte.get("tabela")))}
        textos = mensagens.com_irmao(irmao)
        return [{"fonte": fonte.get("tabela") or "consulta", "tipo": textos["tipo"],
                 "consulta": textos["consulta"], "arquivos": [],
                 "canal": registro_do_canal(config_de(conexao)),
                 mensagens.CAMPO_DO_IRMAO: textos[mensagens.CAMPO_DO_IRMAO]}]
    if fonte["tipo"] == "cruzamento":
        out = []
        for table in fonte["tabelas"]:
            _root, files = resolve_selection(table.get("arquivos") or table["caminho"], table.get("padrao"))
            out.append({"fonte": table["apelido"], **_fonte_de_arquivos(),
                        "arquivos": [_file_entry(item, budget) for item in files]})
        return out
    _root, files = resolve_selection(fonte.get("arquivos") or fonte["caminho"], fonte.get("padrao"))
    return [{"fonte": "principal", **_fonte_de_arquivos(),
             "arquivos": [_file_entry(item, budget) for item in files]}]


# Conciliacao
def source_controls(raw: Source, log: dict) -> dict:
    """Totais de controle lidos antes de qualquer tratamento, por um caminho independente."""
    con = raw.con
    names, parts = [], []
    for item in log.get("colunas", []):
        name = item["original"]
        if name is None:  # coluna calculada pela higienizacao, sem equivalente na fonte
            continue
        col = _q(name)
        expression = None
        if _is_numeric(item.get("tipo_final")):
            if _is_numeric(item.get("tipo_original")):
                expression = f"sum({col}::DOUBLE)"
            else:
                # Moeda e percentual (R$ 1.234,56, 12,5%) saem antes da conversao, como na higienizacao.
                text = numeric_text_sql(col) if item.get("simbolos") else f"trim({col})"
                if "brasileiro" in (item.get("observacao") or ""):
                    expression = f"sum(try_cast(replace(replace({text}, '.', ''), ',', '.') AS DOUBLE))"
                else:
                    expression = f"sum(try_cast({text} AS DOUBLE))"
        names.append(name)
        parts += [f"count({col})", expression or "NULL"]
    # Uma unica leitura da fonte bruta para todas as colunas: consultar coluna por coluna relia o arquivo a cada vez.
    row = con.execute(f"SELECT count(*){''.join(', ' + part for part in parts)} FROM {VIEW_NAME}").fetchone()
    columns = {}
    for index, name in enumerate(names):
        filled, total = row[1 + 2 * index], row[2 + 2 * index]
        columns[name] = {"nao_nulos": filled, "soma": float(total) if total is not None else None}
    return {"linhas": row[0], "colunas": columns}


# As quatro situacoes de uma linha de conciliacao, POR CODIGO. Este `status` NAO e um enum do passo
# 4 -- o backend ainda o entrega como texto solto, e quem o converte em codigo e a migracao dos
# rotulos legados da tela, nao esta PR. O que esta PR faz e o que faz com todo texto gravado desta
# superficie: o rotulo passa a vir do catalogo e o par {chave, args} vai ao lado.
SITUACOES_DA_CONCILIACAO = ("conciliado", "explicado_por_correcao", "explicado_por_duplicatas",
                            "divergente")
# A situacao que CONTA como divergencia. Ela e nomeada porque o numero que sai dela decide dois itens
# criticos do checklist; comparar o codigo escrito no lugar seria a mesma linha com outra aparencia.
SITUACAO_DIVERGENTE = "divergente"
# O prefixo LIDO DE VOLTA desta familia. Veja a nota de `CHAVE_DA_AREA`: a chave e montada com o
# prefixo literal dentro da f-string, e esta constante existe so para o caminho contrario.
CHAVE_DA_SITUACAO = "dossie.conciliacao.status."


def _situacao(row: dict, codigo: str) -> None:
    """Escreve `status` e o irmao `mensagens.status` de uma linha de conciliacao, pelo codigo."""
    textos = mensagens.com_irmao({"status": _m(f"dossie.conciliacao.status.{codigo}")})
    row["status"] = textos["status"]
    row[mensagens.CAMPO_DO_IRMAO] = textos[mensagens.CAMPO_DO_IRMAO]


def codigo_da_situacao(row: dict) -> str:
    """A identidade da situacao de uma linha de conciliacao, LIDA DA CHAVE do irmao.

    O TERCEIRO SITIO DE DECISAO POR ROTULO, e ele NAO estava no plano desta PR: ele foi achado pela
    propria varredura de `tests/test_frases_do_dossie.py`, que pergunta se alguma decisao do produto
    compara contra uma frase que o catalogo passou a resolver. Ate `d5180c8`, o contador de colunas
    divergentes era `sum(1 for r in rows if r["status"] == "Divergente")` -- e esse numero decide
    DOIS itens criticos do checklist e entra no parecer. No dia em que a conciliacao sair em ingles,
    a comparacao daria falso para toda linha e o dossie afirmaria zero divergencia num cliente que
    tem divergencia.

    Linha sem irmao devolve vazio, que nao e igual a codigo nenhum. Nao ha nenhuma: `_situacao` e a
    unica porta por onde `status` e escrito, e ela escreve os dois sempre.
    """
    chave = ((row.get(mensagens.CAMPO_DO_IRMAO) or {}).get("status") or {}).get("chave", "")
    return chave[len(CHAVE_DA_SITUACAO):] if chave.startswith(CHAVE_DA_SITUACAO) else ""


def reconcile(controls: dict, source: Source, log: dict, decisions: dict, metrics: set | None = None) -> dict:
    con = source.con
    final_rows = con.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    # A preparacao do analista tambem tira linhas (duplicatas por regra) e anula textos que nao viram o tipo escolhido.
    prepared = log.get("preparo") or {}
    # Linhas retiradas pela limpeza: duplicatas, linhas totalmente vazias e cabecalhos repetidos no meio dos dados.
    duplicates = log.get("duplicatas_removidas", 0) + ((prepared.get("duplicatas") or {}).get("removidas") or 0)
    empty, headers = log.get("linhas_vazias_removidas", 0), log.get("cabecalhos_repetidos_removidos", 0)
    # Correcoes do analista: registros excluidos por regra e colunas com valores trocados de proposito.
    corrections = log.get("correcoes") or {}
    excluded = corrections.get("linhas_excluidas", 0)
    corrected = set(corrections.get("colunas") or [])
    removed = duplicates + empty + headers + excluded
    failed = {item["coluna"]: item["falhas"] for item in prepared.get("tipos") or []}
    rows = []
    for item in log.get("colunas", []):
        origin = controls["colunas"].get(item["original"])
        final = item.get("final")
        if not origin or not final:
            continue
        col = _q(final)
        protected = decisions.get(item["original"], "manter") != "manter"
        # Somar identificadores nao tem significado, mesmo quando sao numericos.
        numeric = origin["soma"] is not None and not protected and (metrics is None or final in metrics)
        filled, total = con.execute(f"SELECT count({col}), {f'sum({col}::DOUBLE)' if numeric else 'NULL'} FROM {VIEW_NAME}").fetchone()
        rows.append({"coluna": final, "origem_preenchidos": origin["nao_nulos"], "final_preenchidos": filled, "anulados": item.get("anulados", 0) + failed.get(final, 0),
                     "soma_origem": origin["soma"] if numeric else None, "soma_final": float(total) if total is not None and numeric else None})
    additive = [r for r in rows if r["soma_origem"] is not None and is_additive(r["coluna"])]
    principal = max(additive, key=lambda r: abs(r["soma_origem"]), default=None)
    materiality = abs(principal["soma_origem"]) * MATERIALITY if principal else None
    # OUTRO ENUM, e nao o da reproducao: o `status` da conciliacao tem valores proprios
    # (Conciliado, Explicado por correcao, Explicado por duplicatas, Divergente) e por coincidencia
    # um deles se escreve igual a um rotulo de reproducao. Nao e enum do passo 4: o backend ainda o
    # entrega como texto solto e quem o converte em codigo e o passo 6, junto com os outros rotulos
    # legados da tela. Inventariado em tests/test_sem_rotulo_literal.py com arquivo, linha e motivo,
    # para a excecao ser divida declarada e nao porta aberta.
    for row in rows:
        unexplained = row["origem_preenchidos"] - row["anulados"] - row["final_preenchidos"]
        row["diferenca_preenchidos"] = unexplained
        if row["soma_origem"] is None:
            row["diferenca"] = None
            _situacao(row, "conciliado" if unexplained == 0 or removed
                      else "explicado_por_correcao" if row["coluna"] in corrected else "divergente")
            continue
        difference = (row["soma_final"] or 0) - row["soma_origem"]
        tolerance = max(abs(row["soma_origem"]) * 1e-9, 1e-6)
        row["diferenca"] = 0.0 if abs(difference) <= tolerance else difference
        if abs(difference) <= tolerance and (unexplained == 0 or removed):
            _situacao(row, "conciliado")
        elif row["coluna"] in corrected:
            _situacao(row, "explicado_por_correcao")
        elif removed:
            _situacao(row, "explicado_por_duplicatas")
        else:
            _situacao(row, "divergente")
    return {"linhas_origem": controls["linhas"], "linhas_final": final_rows, "duplicatas_removidas": duplicates, "linhas_vazias_removidas": empty,
            "cabecalhos_repetidos_removidos": headers, "linhas_excluidas_correcao": excluded, "linhas_retiradas": removed, "linhas_diferenca": controls["linhas"] - removed - final_rows,
            "colunas": rows, "materialidade": materiality, "materialidade_pct": MATERIALITY, "base_materialidade": principal["coluna"] if principal else None,
            # POR CODIGO, nunca pelo rotulo: veja `codigo_da_situacao` para o defeito que esta linha
            # era. Este numero decide dois itens CRITICOS do checklist e entra no parecer.
            "divergentes": sum(1 for r in rows if codigo_da_situacao(r) == SITUACAO_DIVERGENTE), "linhas_defeituosas": log.get("linhas_defeituosas", 0)}


# Integridade
def _keys(con, profile: dict) -> list[dict]:
    out = []
    for col in [c for c in _visible(profile) if c["classe"] == "identificador"][:6]:
        q = _q(col["nome"])
        filled, distinct = con.execute(f"SELECT count({q}), count(DISTINCT {q}) FROM {VIEW_NAME}").fetchone()
        out.append({"coluna": col["nome"], "preenchidos": filled, "distintos": distinct, "repetidos": filled - distinct, "vazios": col["nulos"],
                    "leitura": "Candidata a chave única" if filled == distinct and not col["nulos"] else "Código de referência" if distinct < filled * 0.5 else "Chave com repetição"})
    return out


def _business_duplicates(con, profile: dict) -> dict | None:
    if profile["linhas"] > MAX_EXACT_ROWS:
        return None
    ids = {c["nome"] for c in profile["detalhe_colunas"] if c["classe"] == "identificador" and c["distintos"] >= profile["linhas"] * 0.99}
    columns = [c["nome"] for c in profile["detalhe_colunas"] if c["nome"] not in ids]
    if not ids or not columns:
        return None
    listed = ", ".join(_q(name) for name in columns)
    distinct = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {listed} FROM {VIEW_NAME})").fetchone()[0]
    return {"ignorando": sorted(ids), "linhas": profile["linhas"] - distinct, "taxa": (profile["linhas"] - distinct) / max(profile["linhas"], 1)}


def _time_gaps(con, profile: dict) -> dict | None:
    times = [c for c in _visible(profile) if c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["distintos"] > 1]
    if not times:
        return None
    col = _q(times[0]["nome"])
    rows = con.execute(f"SELECT strftime(date_trunc('month', {col}), '%Y-%m'), count(*) FROM {VIEW_NAME} WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 1").fetchall()
    if not rows:
        return None
    # As lacunas sao medidas no periodo principal. Datas soltas muito longe dele (um registro em 2009
    # numa base de 2024) sao contadas a parte, e nao viram centenas de meses ausentes.
    main = complete_period(con, times[0]["nome"])
    first, last = (main["inicio"][:7], (date.fromisoformat(main["fim"]) - timedelta(days=1)).strftime("%Y-%m")) if main else (rows[0][0], rows[-1][0])
    stray = [row for row in rows if (row[0] < first or row[0] > last) and row[1] < max(r[1] for r in rows) * STRAY_SHARE]
    rows = [row for row in rows if row not in stray]
    start_y, start_m = map(int, rows[0][0].split("-"))
    end_y, end_m = map(int, rows[-1][0].split("-"))
    expected = [f"{start_y + (start_m - 1 + i) // 12}-{(start_m - 1 + i) % 12 + 1:02d}" for i in range((end_y - start_y) * 12 + end_m - start_m + 1)]
    present = {row[0]: row[1] for row in rows}
    median = float(np.median(list(present.values())))
    interior = expected[1:-1]
    low = [month for month in interior if month in present and present[month] < median * 0.5]
    future = times[0]["estatisticas"].get("futuras", 0) or 0
    return {"coluna": times[0]["nome"], "meses_esperados": len(expected), "meses_ausentes": [m for m in expected if m not in present], "meses_com_queda": low, "datas_futuras": future,
            "datas_soltas": sum(row[1] for row in stray), "meses_soltos": [row[0] for row in stray]}


def _negatives(profile: dict) -> list[dict]:
    out = []
    for col in _visible(profile):
        negatives = col["estatisticas"].get("negativos") or 0
        if col["classe"] == "metrica" and negatives:
            filled = max(profile["linhas"] - col["nulos"], 1)
            out.append({"coluna": col["nome"], "negativos": negatives, "taxa": negatives / filled})
    return out


def _missing_pattern(con, profile: dict) -> list[dict]:
    """Testa se os vazios se concentram em algum grupo, o que pode enviesar a analise."""
    visible = _visible(profile)
    groups = [c for c in visible if c["classe"] == "dimensao" and 2 <= c["distintos"] <= 50 and c["taxa_nulos"] == 0]
    times = [c for c in visible if c["classe"] == "temporal" and c["tipo"].startswith(("DATE", "TIMESTAMP")) and c["taxa_nulos"] < 0.05]
    if times:
        group = f"strftime(date_trunc('month', {_q(times[0]['nome'])}), '%Y-%m')"
        label = f"mês de {times[0]['nome']}"
    elif groups:
        group, label = f"{_q(groups[0]['nome'])}::VARCHAR", groups[0]["nome"]
    else:
        return []
    out = []
    candidates = sorted((c for c in visible if 0.01 <= c["taxa_nulos"] <= 0.95), key=lambda c: -c["taxa_nulos"])[:6]
    for col in candidates:
        q = _q(col["nome"])
        rows = con.execute(f"SELECT {group}, count(*) FILTER ({q} IS NULL), count({q}) FROM {VIEW_NAME} WHERE {group} IS NOT NULL GROUP BY 1").fetchall()
        table = np.array([[row[1], row[2]] for row in rows], dtype=float)
        table = table[table.sum(axis=1) > 0]
        if table.shape[0] < 2 or (table.sum(axis=0) == 0).any():
            continue
        chi, p, _dof, _expected = stats.chi2_contingency(table)
        v = math.sqrt(chi / table.sum())
        out.append({"coluna": col["nome"], "taxa_vazios": col["taxa_nulos"], "agrupado_por": label, "qui2": float(chi), "p": float(p), "v_cramer": v,
                    "leitura": "Vazios concentrados em alguns grupos" if p < 0.05 and v >= 0.1 else "Sem concentração relevante"})
    return out


def _benford(con, profile: dict) -> list[dict]:
    """Primeiro digito. Desvio e indicio para investigar, nunca prova de erro ou fraude."""
    out = []
    expected = np.log10(1 + 1 / np.arange(1, 10))
    for col in [c for c in _visible(profile) if c["classe"] == "metrica" and is_additive(c["nome"])][:4]:
        q = _q(col["nome"])
        low, high = col["estatisticas"].get("p05"), col["estatisticas"].get("p95")
        if not low or not high or low <= 0 or high / low < BENFORD_MIN_RANGE:
            out.append({"coluna": col["nome"], "aplicavel": False, "leitura": "Não aplicável: os valores não cobrem ao menos duas ordens de grandeza."})
            continue
        rows = con.execute(f"SELECT left(printf('%e', abs({q}::DOUBLE)), 1), count(*) FROM {VIEW_NAME} WHERE {q} IS NOT NULL AND {q} <> 0 AND isfinite({q}::DOUBLE) GROUP BY 1").fetchall()
        counts = np.zeros(9)
        for digit, count in rows:
            if digit.isdigit() and digit != "0":
                counts[int(digit) - 1] = count
        n = int(counts.sum())
        if n < BENFORD_MIN:
            out.append({"coluna": col["nome"], "aplicavel": False, "leitura": f"Não aplicável: menos de {BENFORD_MIN} valores."})
            continue
        observed = counts / n
        mad = float(np.abs(observed - expected).mean())
        chi, p = stats.chisquare(counts, expected * n)
        reading = next((name for limit, name in BENFORD_LIMITS if mad < limit), "Não conformidade")
        out.append({"coluna": col["nome"], "aplicavel": True, "n": n, "mad": mad, "qui2": float(chi), "p": float(p), "leitura": reading,
                    "digitos": [{"digito": i + 1, "observado": float(observed[i]), "esperado": float(expected[i])} for i in range(9)]})
    return out


def integrity(source: Source, profile: dict, joins: list[dict]) -> dict:
    con = source.con
    orphans = [{"ligacao": f"{j['esquerda']} → {j['direita']}", "sem_correspondencia": j["linhas_esquerda"] - j["com_correspondencia"], "taxa": 1 - j["taxa"], "chaves_repetidas": j["chaves_repetidas_direita"]} for j in joins]
    return {"chaves": _keys(con, profile), "duplicadas_exatas": profile["linhas_duplicadas"], "duplicadas_negocio": _business_duplicates(con, profile), "periodo": _time_gaps(con, profile),
            "negativos": _negatives(profile), "vazios": _missing_pattern(con, profile), "benford": _benford(con, profile), "orfaos": orphans}


# Robustez
def _half_effect(con, finding: dict, half: int):
    left, right = finding["colunas"][:2]
    a, b = _q(left), _q(right)
    where = f"{a} IS NOT NULL AND {b} IS NOT NULL AND hash({a}, {b}, 7) % 2 = {half}"
    if finding["tipo"] == "correlacao":
        value = con.execute(f"SELECT corr({a}::DOUBLE, {b}::DOUBLE) FROM {VIEW_NAME} WHERE {where} AND isfinite({a}::DOUBLE) AND isfinite({b}::DOUBLE)").fetchone()[0]
        return value, None
    rows = con.execute(f"SELECT {a}::VARCHAR, median({b}::DOUBLE) m, count(*) n FROM {VIEW_NAME} WHERE {where} AND isfinite({b}::DOUBLE) GROUP BY 1 HAVING count(*) >= 15").fetchall()
    return None, {row[0]: row[1] for row in rows}


def robustness(source: Source, findings: list[dict]) -> list[dict]:
    """Divide a base em duas metades e verifica se o achado se repete nas duas."""
    out = []
    for finding in findings:
        if finding["tipo"] not in {"diferenca", "correlacao"} or finding.get("nao_avaliado"):
            continue
        try:
            first, first_groups = _half_effect(source.con, finding, 0)
            second, second_groups = _half_effect(source.con, finding, 1)
        except duckdb.Error:
            continue
        if finding["tipo"] == "correlacao":
            if first is None or second is None:
                continue
            stable = first * second > 0 and abs(first - second) < 0.1
            detail = f"r = {formato.numero(first, 2, milhar=False)} e {formato.numero(second, 2, milhar=False)} nas duas metades"
        else:
            common = sorted(set(first_groups) & set(second_groups))
            if len(common) < 2:
                continue
            a, b = np.array([first_groups[g] for g in common]), np.array([second_groups[g] for g in common])
            rho = float(stats.spearmanr(a, b).statistic) if len(common) >= 3 and a.std() and b.std() else (1.0 if (a[0] - a[1]) * (b[0] - b[1]) > 0 else -1.0)
            stable = (not math.isnan(rho)) and rho >= 0.7
            detail = f"Ordem dos grupos nas duas metades: correlação de {formato.numero(rho, 2, milhar=False)}"
        out.append({"id": finding["id"], "titulo": finding["titulo"], "teste": "Replicação em duas metades", "estavel": bool(stable), "detalhe": detail})
    return out


def sensitivity(source: Source, profile: dict) -> list[dict]:
    """Quanto os totais e medias mudam ao retirar valores extremos."""
    out = []
    for col in [c for c in _visible(profile) if c["classe"] == "metrica"][:8]:
        q1, q3 = col["estatisticas"].get("p25"), col["estatisticas"].get("p75")
        if q1 is None or q3 is None or q3 <= q1:
            continue
        high, low = q3 + 3 * (q3 - q1), q1 - 3 * (q3 - q1)
        v = _q(col["nome"])
        n, mean, trimmed, extremes = source.con.execute(
            f"SELECT count(*), avg({v}::DOUBLE), avg({v}::DOUBLE) FILTER ({v}::DOUBLE BETWEEN {low!r} AND {high!r}), count(*) FILTER ({v}::DOUBLE NOT BETWEEN {low!r} AND {high!r}) "
            f"FROM {VIEW_NAME} WHERE {v} IS NOT NULL AND isfinite({v}::DOUBLE)"
        ).fetchone()
        if not n or mean is None or trimmed is None or not mean:
            continue
        change = trimmed / mean - 1
        out.append({"coluna": col["nome"], "extremos": extremes, "media": mean, "media_sem_extremos": trimmed, "variacao": change,
                    "leitura": "Sensível a extremos" if abs(change) >= 0.05 else "Estável"})
    return out


def test_sample(source: Source, profile: dict) -> dict:
    """Amostra reproduzivel para o auditor rastrear registros ate o documento de origem."""
    con = source.con
    ids = sorted((c for c in _visible(profile) if c["classe"] == "identificador" and not c["nulos"]), key=lambda c: -c["distintos"])
    metrics = [c for c in _visible(profile) if c["classe"] == "metrica" and is_additive(c["nome"])]
    if not ids or not metrics:
        return {"disponivel": False, "motivo": "A base não tem identificador sem máscara e medida somável para rastrear registros.", "itens": []}
    key, metric = ids[0]["nome"], max(metrics, key=lambda c: abs(c["estatisticas"].get("max") or 0))["nome"]
    k, v = _q(key), _q(metric)
    top = con.execute(f"SELECT {k}::VARCHAR, {v}::DOUBLE FROM {VIEW_NAME} WHERE {v} IS NOT NULL ORDER BY abs({v}::DOUBLE) DESC, 1 LIMIT {SAMPLE_KEY_ITEMS}").fetchall()
    excluded = {row[0] for row in top}
    pool = con.execute(f"SELECT {k}::VARCHAR, {v}::DOUBLE FROM {VIEW_NAME} WHERE {v} IS NOT NULL ORDER BY hash({k}::VARCHAR, 2026), 1 LIMIT {SAMPLE_RANDOM + SAMPLE_KEY_ITEMS}").fetchall()
    chosen = [row for row in pool if row[0] not in excluded][:SAMPLE_RANDOM]
    items = [{"registro": row[0], "valor": row[1], "motivo": "Item-chave: maior valor"} for row in top] + [{"registro": row[0], "valor": row[1], "motivo": "Seleção por hash"} for row in chosen]
    return {"disponivel": True, "coluna_chave": key, "coluna_valor": metric, "metodo": f"{len(top)} maiores valores e {len(chosen)} registros por hash com semente fixa.", "itens": items}


def manual_changes(doc: dict) -> list[dict]:
    # O painel padrao escreve nomes legiveis na correlacao, entao vale o SQL com ou sem esses nomes.
    standard: dict[str, set[str]] = {}
    for labels in (doc.get("rotulos"), None):
        for panel in default_panels(doc["resultado"]["perfil"], doc.get("periodo_padrao"), labels):
            standard.setdefault(panel["id"], set()).add(panel["sql"])
    for item in doc.get("focos") or []:
        for panel in item["paineis"]:
            standard.setdefault(panel["id"], set()).add(panel["sql"])
    rules = doc.get("sql_regras") or {}
    out = []
    for panel in doc["paineis"]:
        if panel["id"] in rules and hashlib.sha256(panel["sql"].encode("utf-8")).hexdigest() == rules[panel["id"]]:
            continue  # indicador de negocio exatamente como a regra gerou
        reference = standard.get(panel["id"]) or ({"regra"} if panel["id"] in rules else None)
        if not reference or panel["sql"] not in reference:
            out.append({"id": panel["id"], "titulo": panel["titulo"], "origem": "Alterado" if reference else "Criado pelo analista", "sql": panel["sql"]})
    return out


# Checklist
def codigo_da_area(item: dict) -> str:
    """A identidade da area de um item de checklist, LIDA DA CHAVE do irmao -- nunca do rotulo.

    `evidence.build_dossier` decide por ela qual item critico NAO vira motivo de parecer (o da
    reproducao, que ja entra com o nome do painel). Ate `d5180c8` essa decisao comparava o TEXTO EM
    PORTUGUES `"Reprodução"`: no dia em que a area sair em ingles, a comparacao daria verdadeiro para
    todo item e o parecer ganharia a linha repetida -- em silencio, e so no idioma traduzido.

    Item sem irmao (nao ha nenhum; `_item` sempre o grava) devolve vazio, que nao e igual a codigo
    nenhum -- o lado conservador, que e o comportamento de `d5180c8` para area desconhecida.
    """
    chave = ((item.get(mensagens.CAMPO_DO_IRMAO) or {}).get("area") or {}).get("chave", "")
    return chave[len(CHAVE_DA_AREA):] if chave.startswith(CHAVE_DA_AREA) else ""


def _item(area: str, codigo_do_item: str, codigo: str, evidence: str, section: str, critical: bool = False,
          com_risco: bool = True, recomendacao=None) -> dict:
    """`codigo` e a identidade do item; `status` e o texto que o auditor le, vindo do mapa.

    O QUE MUDOU DA ASSINATURA DE `d5180c8`: `question`, `risk` e `action` eram TRES LITERAIS EM
    PORTUGUES passados por cada um dos vinte e dois sitios; agora o sitio passa o CODIGO do item e as
    tres frases saem de `dossie.checklist.<codigo>.{pergunta,risco,recomendacao}`. A `area` passa a
    ser o codigo da area, e o rotulo dela sai de `dossie.checklist.area.<codigo>`.

    `com_risco` substitui os dois parametros de texto opcionais: ate `d5180c8`, item sem risco e sem
    recomendacao recebia `""` nos dois, e e o vazio que o documento imprime. Com chave, "nao tem
    risco escrito" nao pode virar "tem uma chave vazia": chave vazia no catalogo e peso morto que a
    prova de completude teria de declarar, e peso morto e porta de tras.

    `recomendacao` so e passada pelo UNICO item cuja recomendacao nao e uma frase so: a da
    reproducao, que junta a correcao de cada divergencia encontrada. Veja o sitio dela.
    """
    campos = {"area": mensagens.especificacao(f"dossie.checklist.area.{area}"),
              "pergunta": mensagens.especificacao(f"dossie.checklist.{codigo_do_item}.pergunta")}
    if com_risco:
        campos["risco"] = mensagens.especificacao(f"dossie.checklist.{codigo_do_item}.risco")
        campos["recomendacao"] = (recomendacao if recomendacao is not None
                                  else mensagens.especificacao(f"dossie.checklist.{codigo_do_item}.recomendacao"))
    textos = mensagens.com_irmao(campos)
    return {"area": textos["area"], "pergunta": textos["pergunta"], "status": CHECKLIST[codigo], "codigo": codigo,
            "evidencia": evidence, "secao": section, "critico": critical,
            "risco": textos.get("risco", ""), "recomendacao": textos.get("recomendacao", ""),
            "mensagens": textos["mensagens"]}


def _consertos_dos_divergentes(diverged: list[dict]) -> list:
    """As especificacoes de `correcao` dos paineis divergentes, SEM REPETIR, na ordem de chegada.

    A ESPECIFICACAO VEM DO PROPRIO DIAGNOSTICO, e nao de uma chave remontada aqui: `evidence._diagnose`
    ja grava o irmao `mensagens` de cada causa, e este modulo nao pode importar `evidence` (e
    `evidence` que importa este). Ler o irmao do objeto citado tambem fecha a porta de divergir dele:
    a recomendacao do item cita literalmente a correcao que a secao 9 imprime.

    A deduplicacao e pelo TEXTO, como o `dict.fromkeys` sobre as strings de `d5180c8`, e o vazio sai
    fora, como o `if f` do `join` fazia.
    """
    vistos: set[str] = set()
    saida: list = []
    for painel in diverged:
        spec = ((painel.get("diagnostico") or {}).get(mensagens.CAMPO_DO_IRMAO) or {}).get("correcao")
        if spec is None:
            continue
        texto = mensagens.em_portugues(spec)
        if not texto or texto in vistos:
            continue
        vistos.add(texto)
        saida.append(spec)
    return saida


def build_checklist(dossier: dict) -> list[dict]:
    rec, integ, repro, opinion = dossier["conciliacao"], dossier["integridade"], dossier["reprodutibilidade"], dossier["parecer"]
    findings = dossier["resultados"]
    selected = [f for f in findings if f["escolhido"]] or findings
    linhagem = dossier["linhagem"]
    files = [entry for source in linhagem for entry in source["arquivos"]]
    unhashed = sum(1 for entry in files if not entry["sha256"])
    business = integ["duplicadas_negocio"]
    period = integ["periodo"]
    robust = dossier["robustez"]
    unstable = [r for r in robust if not r["estavel"]]
    benford = [b for b in integ["benford"] if b.get("aplicavel")]
    off = [b["coluna"] for b in benford if b["leitura"] == "Não conformidade"]
    missing = [m["coluna"] for m in integ["vazios"] if m["leitura"].startswith("Vazios")]
    orphan = [o for o in integ["orfaos"] if o["taxa"] > 0.05]
    sensitive = [s["coluna"] for s in dossier["sensibilidade"] if s["leitura"] != "Estável"]
    manual = dossier["alteracoes_manuais"]
    fit = dossier["aptidao"]
    not_supported = [f for f in selected if f["codigo"] == "nao_sustentada"]
    protected = dossier["tratamento"]["protecao"]
    rows: list[dict] = []
    scope_period = dossier["escopo"].get("periodo")
    rows.append(_item("escopo", "periodo", "nao_aplicavel" if not scope_period else "conforme" if scope_period["meses"] >= 24 else "atencao",
                      f"{scope_period['meses']} {'mês' if scope_period['meses'] == 1 else 'meses'}, de {scope_period['inicio']} a {scope_period['fim']}." if scope_period else "A base não tem coluna de data.", "3"))
    rows.append(_item("origem", "fontes", "conforme" if files and not unhashed or not files else "atencao",
                      f"{len(linhagem)} fonte(s), {len(files)} arquivo(s), {len(files) - unhashed} com SHA-256.", "4"))
    rows.append(_item("origem", "leitura", "conforme", "Leitura em motor isolado, somente leitura, sem acesso à rede.", "4", com_risco=False))
    rows.append(_item("conciliacao", "linhas", "conforme" if rec["linhas_diferenca"] == 0 else "nao_conforme",
                      f"Origem {rec['linhas_origem']}, retiradas pela limpeza e pelas correções {rec.get('linhas_retiradas', rec['duplicatas_removidas'])}, final {rec['linhas_final']}.", "4", True))
    rows.append(_item("conciliacao", "totais", "conforme" if not rec["divergentes"] else "nao_conforme",
                      f"{len(rec['colunas']) - rec['divergentes']} de {len(rec['colunas'])} colunas conciliadas.", "4", True))
    rows.append(_item("integridade", "chave", "conforme" if any(k["repetidos"] == 0 and not k["vazios"] for k in integ["chaves"]) else "atencao",
                      "; ".join(f"{k['coluna']}: {k['repetidos']} repetidos" for k in integ["chaves"]) or "Nenhum identificador sem máscara.", "5"))
    duplicates = integ["duplicadas_exatas"]
    rows.append(_item("integridade", "duplicatas", "nao_aplicavel" if duplicates is None else "conforme" if not duplicates and not (business and business["linhas"]) else "atencao",
                      "Não calculado em base grande." if duplicates is None else f"{duplicates} duplicatas exatas" + (f" e {business['linhas']} iguais exceto pelo identificador." if business else "."), "5"))
    if integ["orfaos"]:
        rows.append(_item("integridade", "ligacoes", "atencao" if orphan else "conforme", "; ".join(f"{o['ligacao']}: {o['sem_correspondencia']} sem par" for o in integ["orfaos"]), "5"))
    if period:
        gaps = period["meses_ausentes"] + period["meses_com_queda"]
        loose = period.get("datas_soltas") or 0
        rows.append(_item("completude", "serie", "atencao" if gaps or period["datas_futuras"] or loose else "conforme",
                          f"{period['meses_esperados']} meses esperados, {len(period['meses_ausentes'])} ausentes, {len(period['meses_com_queda'])} com queda acima de 50%, {period['datas_futuras']} datas futuras."
                          + (f" {loose} registro(s) com data isolada, longe do período principal ({', '.join(period['meses_soltos'][:5])}): provável erro de digitação." if loose else ""), "5"))
    rows.append(_item("completude", "vazios", "atencao" if missing else "conforme", f"Concentrados em: {', '.join(missing)}." if missing else "Sem concentração relevante nas colunas testadas.", "5"))
    rows.append(_item("qualidade", "aptidao", "conforme" if fit["nota"] >= 75 else "atencao" if fit["nota"] >= 60 else "nao_conforme", f"Nota {formato.numero(fit['nota'], 1, milhar=False)} de 100 ({para_documento(fit, 'faixa')}).", "5", True))
    if benford:
        rows.append(_item("risco", "benford", "atencao" if off else "conforme", f"Desvio em: {', '.join(off)}." if off else f"{len(benford)} coluna(s) sem não conformidade.", "5"))
    rows.append(_item("tratamento", "transformacoes", "conforme", f"{dossier['tratamento']['higienizacao'].get('valores_ajustados', 0)} valores ajustados, registrados por coluna.", "6", com_risco=False))
    rows.append(_item("privacidade", "pessoais", "conforme" if protected or not dossier["pessoais_sem_mascara"] else "atencao",
                      f"{len(protected)} coluna(s) protegida(s), {len(dossier['pessoais_sem_mascara'])} possível(is) sem máscara.", "6"))
    rows.append(_item("metodo", "testes", "conforme", "Testes não paramétricos quando cabível, correção de Benjamini-Hochberg e tamanho de efeito.", "7", com_risco=False))
    rows.append(_item("resultados", "sustentacao", "atencao" if not_supported else "conforme", f"{opinion['achados_relevantes']} de {opinion['achados_total']} com relevância alta ou moderada; {len(not_supported)} não sustentados.", "7"))
    rows.append(_item("resultados", "replicacao", "nao_aplicavel" if not robust else "atencao" if unstable else "conforme", f"{len(robust) - len(unstable)} de {len(robust)} estáveis." if robust else "Sem achados replicáveis por este teste.", "8"))
    rows.append(_item("resultados", "extremos", "atencao" if sensitive else "conforme", f"Sensíveis: {', '.join(sensitive)}." if sensitive else "Médias variam menos de 5% sem extremos.", "8"))
    count = repro["contagem_codigo"]
    # `conta_como`, e nao subscrito nu: aqui o campo sempre existe porque a geracao acabou de
    # escreve-lo, mas e a mesma linha de codigo esperando o mesmo dado, e ela nao pode ser a que
    # volta a deixar desconhecido passar calado.
    diverged = [p for p in repro["paineis"] if conta_como(p, "reproducao", "divergente")]
    evidence = f"{count['reproduzido']} de {repro['total']} reproduzidos; {count['divergente']} divergentes; {count['fonte_alterada']} com fonte alterada."
    if diverged:
        evidence += " " + " ".join(f"“{p['titulo']}”: {(p.get('diagnostico') or {}).get('causa', 'divergente').lower()}." for p in diverged)
    # A RECOMENDACAO DESTE ITEM E COMPOSTA, e e o unico dos vinte e dois que nao tem uma frase so:
    # ela junta a `correcao` de cada diagnostico de divergencia, e cai numa frase padrao quando nao
    # ha nenhuma. Entao o irmao dela e uma JUNCAO das especificacoes de correcao -- juntadas por
    # `lista.espaco`, a chave do separador que `" ".join` era --, e nao uma chave so.
    conserto = _consertos_dos_divergentes(diverged)
    rows.append(_item("reproducao", "reproducao", "nao_conforme" if count["divergente"] else "conforme" if count["reproduzido"] == repro["total"] else "atencao",
                      evidence, "9", True,
                      recomendacao=mensagens.juncao(conserto, separador="lista.espaco") if conserto
                      else _m("dossie.checklist.reproducao.recomendacao")))
    rows.append(_item("governanca", "manuais", "atencao" if manual else "conforme", f"{len(manual)} painel(éis) criados ou alterados manualmente.", "9"))
    rows.append(_item("governanca", "trilha", "conforme" if dossier["trilha"]["integra"] else "nao_conforme", f"{dossier['trilha']['eventos_totais']} eventos na cadeia de hash.", "11", True))
    rows.append(_item("teste", "amostra", "conforme" if dossier["amostra"]["disponivel"] else "atencao", dossier["amostra"].get("metodo") or dossier["amostra"].get("motivo"), "10"))
    return rows


def audit_points(checklist: list[dict]) -> list[dict]:
    """Um ponto por item fora de conformidade. `codigo` e a severidade; `severidade` e o texto."""
    ordem = tuple(SEVERIDADE)  # a ordem de declaracao do enum e a ordem canonica da severidade
    points = []
    for item in checklist:
        if item["codigo"] not in {"nao_conforme", "atencao"}:
            continue
        codigo = "alta" if item["codigo"] == "nao_conforme" else "media"
        # O IRMAO ACOMPANHA O PONTO, campo a campo e com os nomes DELE: o ponto chama de `ponto` o
        # que o item chama de `pergunta`, e renomear so no texto gravado faria `audit_report`
        # renderizar o ponto pela chave errada -- ou por nenhuma.
        do_item = item.get(mensagens.CAMPO_DO_IRMAO) or {}
        irmao = {chave: do_item[origem]
                 for chave, origem in (("area", "area"), ("ponto", "pergunta"),
                                       ("risco", "risco"), ("recomendacao", "recomendacao"))
                 if origem in do_item}
        points.append({"severidade": SEVERIDADE[codigo], "codigo": codigo, "area": item["area"], "ponto": item["pergunta"],
                       "evidencia": item["evidencia"], "risco": item["risco"], "recomendacao": item["recomendacao"], "secao": item["secao"],
                       mensagens.CAMPO_DO_IRMAO: irmao})
    return sorted(points, key=lambda p: ordem.index(p["codigo"]))
