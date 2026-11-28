"""Cruza fontes de origens diferentes por um campo comum, como o municipio.

Cada fonte e levada ao nivel do campo comum antes de juntar: somas para o que se soma, medias para
notas e taxas, contagem de registros. Assim nenhuma linha e multiplicada, mesmo quando nenhuma fonte tem
uma linha por municipio. As chaves podem ter formatos diferentes (IBGE com 6 ou 7 digitos, nome com ou sem
acento) e uma fonte pode ser ligada pela "traducao" de outra, como o TSE pelo nome e UF usando a ANEEL,
que traz codigo e nome.
"""

from __future__ import annotations

import re
import shutil

from . import progresso
from .analysis import is_additive
from .cleaning import snake_case
from .connectors import VIEW_NAME, Source
from .joins import ID_NAME, _columns, _normalize_tables, _open_relations, _q, _text_profile
from .profiler import CALENDAR_PART, CAMEL_ID, CODE_NAME, CODE_PREFIX, MEASURE_WORD, METRIC_NAME, NUMBER_PREFIX


def is_code(column: str) -> bool:
    """Numero que e codigo (subclasse, tipo, UF, ano): somar ou tirar media nao faz sentido."""
    name = snake_case(column)
    if ID_NAME.search(name) or CAMEL_ID.search(column) or CALENDAR_PART.search(name) or re.search(r"(^|_)(sem|cod\w*)($|_)", name):
        return True
    if CODE_NAME.search(name) or CODE_PREFIX.search(name):
        return not MEASURE_WORD.search(name)
    return bool(NUMBER_PREFIX.search(name)) and not MEASURE_WORD.search(name)

NORMALIZERS = {
    "texto": "Texto (ignora maiúsculas e espaços)",
    "digitos": "Só números (códigos, CNPJ)",
    "ibge6": "Código IBGE (6 ou 7 dígitos viram o mesmo)",
    "nome": "Nome (ignora acentos, maiúsculas e pontuação)",
}
MAX_CATEGORIES = 12
# Indicador 0/1 pelo nome: IN_TREINEIRO, indicadoraprendiz. TP_LINGUA (0 ingles, 1 espanhol) e codigo, nao indicador.
FLAG_NAME = re.compile(r"^(in|ic|fl|st|is|tem|possui)_|^(indicador|ind_|flag)", re.IGNORECASE)
# Medidas que costumam responder a pergunta do analista: renda, nota, saldo, potencia, votos.
PRIORITY_WORD = re.compile(r"(salario|renda|remunera|valor|preco|receita|nota|saldo|potencia|energia|votos|taxa|indice|imc)", re.IGNORECASE)
PROFILE_SAMPLE = 50000
MIN_COVERAGE = 0.5
SIZE_NOTE = ("Totais por {nivel} crescem com o tamanho do lugar: cidades grandes têm mais empregos, mais votos e mais casos ao mesmo tempo. "
             "Para comparar lugares, use as médias, os percentuais ou as colunas divididas pelo denominador escolhido.")


def part_sql(alias: str, column: str, normalizer: str) -> str:
    """Uma parte da chave, comparavel entre fontes. Vazio nunca casa."""
    value = f"{alias}.{_q(column)}::VARCHAR"
    if normalizer == "digitos":
        return f"nullif(ltrim(regexp_replace({value}, '[^0-9]', '', 'g'), '0'), '')"
    if normalizer == "ibge6":
        # O 7o digito do IBGE e verificador: 3550308 e 355030 sao o mesmo municipio.
        return f"nullif(left(regexp_replace({value}, '[^0-9]', '', 'g'), 6), '')"
    if normalizer == "nome":
        return f"nullif(trim(regexp_replace(lower(strip_accents({value})), '[^a-z0-9]+', ' ', 'g')), '')"
    return f"nullif(lower(trim({value})), '')"


def key_sql(alias: str, columns: list[str], normalizer: str) -> str:
    """Chave de uma ou mais colunas (como nome e UF). Se uma parte falta, a chave toda falta."""
    parts = [part_sql(alias, column, normalizer) for column in columns]
    if len(parts) == 1:
        return parts[0]
    return f"CASE WHEN {' AND '.join(f'({part}) IS NOT NULL' for part in parts)} THEN concat_ws('|', {', '.join(parts)}) END"


def _clean_config(nivel: dict, tables: list[dict]) -> dict:
    name = snake_case(str(nivel.get("nome") or "chave"))[:30] or "chave"
    by_name = {table["apelido"]: index for index, table in enumerate(tables)}
    sources = []
    for item in nivel.get("fontes") or []:
        alias = snake_case(item.get("apelido") or "")[:30]
        if alias not in by_name:
            raise ValueError("Fonte do campo comum não encontrada.")
        columns = [str(c) for c in item.get("colunas") or [] if c]
        if not 1 <= len(columns) <= 3 or item.get("normalizacao", "texto") not in NORMALIZERS:
            raise ValueError("Escolha de 1 a 3 colunas e uma forma de comparar para cada fonte.")
        translation = item.get("traducao") or None
        if translation:
            bridge = snake_case(translation.get("fonte") or "")[:30]
            if bridge not in by_name or bridge == alias or not translation.get("colunas") or not translation.get("para"):
                raise ValueError("Tradução inválida.")
            translation = {"fonte": bridge, "colunas": [str(c) for c in translation["colunas"]], "para": [str(c) for c in (translation["para"] if isinstance(translation["para"], list) else [translation["para"]])],
                           "normalizacao_para": translation.get("normalizacao_para") or "texto"}
            if translation["normalizacao_para"] not in NORMALIZERS:
                raise ValueError("Tradução inválida.")
        filtro = item.get("filtro") or None
        if filtro and (not filtro.get("coluna") or filtro.get("valor") in (None, "")):
            filtro = None
        abrir = item.get("abrir") or None
        if abrir and (not abrir.get("coluna") or not abrir.get("medida")):
            abrir = None
        sources.append({"apelido": alias, "indice": by_name[alias], "colunas": columns, "normalizacao": item.get("normalizacao", "texto"),
                        "traducao": translation, "filtro": filtro, "abrir": abrir,
                        "medidas": [str(c) for c in item.get("medidas") or []] or None, "rotulos": dict(item.get("rotulos") or {})})
    if len(sources) != len(tables):
        raise ValueError("Defina o campo comum em cada fonte.")
    denominator = nivel.get("denominador") or None
    if denominator and (snake_case(denominator.get("fonte") or "") not in by_name or not denominator.get("coluna")):
        denominator = None
    return {"nome": name, "fontes": sources, "denominador": denominator}


def _keyed(con, source: dict, tables: list[dict]) -> str:
    """Relacao da fonte com a chave comum em _k (ja traduzida, se for o caso) e o filtro aplicado."""
    index = source["indice"]
    for column in source["colunas"] + ([source["filtro"]["coluna"]] if source["filtro"] else []):
        if column not in _columns(con, index):
            raise ValueError(f"Coluna não encontrada em {source['apelido']}.")
    own = key_sql("x", source["colunas"], source["normalizacao"])
    where = f"WHERE x.{_q(source['filtro']['coluna'])}::VARCHAR = '{str(source['filtro']['valor']).replace(chr(39), chr(39) * 2)}'" if source["filtro"] else ""
    name = f"_k{index}"
    translation = source["traducao"]
    if translation:
        bridge = next(i for i, table in enumerate(tables) if table["apelido"] == translation["fonte"])
        for column in translation["colunas"] + translation["para"]:
            if column not in _columns(con, bridge):
                raise ValueError(f"Coluna não encontrada em {translation['fonte']}.")
        de = key_sql("b", translation["colunas"], source["normalizacao"])
        para = key_sql("b", translation["para"], translation["normalizacao_para"])
        # Nome que aponta para dois codigos (homonimos na mesma UF) fica de fora: nao ha como escolher.
        con.execute(f"""CREATE TEMP TABLE _map{index} AS SELECT de, any_value(para) AS para FROM
                        (SELECT DISTINCT {de} AS de, {para} AS para FROM t{bridge} b WHERE ({de}) IS NOT NULL AND ({para}) IS NOT NULL)
                        GROUP BY de HAVING count(*) = 1""")
        con.execute(f"CREATE TEMP VIEW {name} AS SELECT m.para AS _k, x.* FROM t{index} x LEFT JOIN _map{index} m ON ({own}) = m.de {where}")
    else:
        con.execute(f"CREATE TEMP VIEW {name} AS SELECT {own} AS _k, x.* FROM t{index} x {where}")
    return name


def _coverage(con, relation: str) -> dict:
    rows, with_key, keys = con.execute(f"SELECT count(*), count(_k), count(DISTINCT _k) FROM {relation}").fetchone()
    return {"linhas": rows, "com_chave": with_key, "chaves": keys, "taxa": with_key / rows if rows else 0.0}


def _aggregate(con, relation: str, source: dict, columns: list[str]) -> tuple[str, list[str]]:
    """Leva a fonte ao nivel da chave. Somas, medias, contagem, categorias abertas e rotulos."""
    alias = source["apelido"]
    skip = set(source["colunas"]) | ({source["filtro"]["coluna"]} if source["filtro"] else set())
    chosen = [c for c in (source["medidas"] or columns) if c in columns and c not in skip and c not in source["rotulos"].values()]
    sample = f"(SELECT * FROM {relation} LIMIT {PROFILE_SAMPLE})"
    selected, names = [], []
    for column in chosen:
        if ID_NAME.search(snake_case(column)) or CAMEL_ID.search(column):
            continue
        profile = _text_profile(con, sample, column)
        if profile["tipo"] != "numero":
            continue
        value = profile["expressao"].replace(_q(column), f"x.{_q(column)}")
        base = f"{alias}_{snake_case(column)}"
        sample_value = profile["expressao"]
        distinct, low, high, whole = con.execute(f"SELECT count(DISTINCT {sample_value}), min({sample_value}), max({sample_value}), "
                                                 f"bool_and({sample_value} = floor({sample_value})) FROM {sample}").fetchone()
        if not distinct or distinct < 2:
            continue  # um valor so (cargo unico, campo marcado so quando positivo): nao compara lugares
        if distinct == 2 and low == 0 and high == 1 and (FLAG_NAME.search(snake_case(column)) or not is_code(column)):
            # Indicador 0/1 (trabalho intermitente, aprendiz): no lugar vira o percentual de "sim".
            selected.append(f"round(100.0 * avg({value}::DOUBLE), 2) AS {_q(base + '_pct_sim')}")
            names.append(base + "_pct_sim")
            continue
        if is_code(column):
            continue
        if whole and distinct and distinct <= 12 and low is not None and low >= 0 and not (MEASURE_WORD.search(snake_case(column)) or METRIC_NAME.search(snake_case(column))):
            continue  # poucos valores inteiros sem nome de medida: e codigo de categoria, como faixa de tamanho
        if is_additive(snake_case(column)):
            # Soma (total do lugar) e media (por registro, como o salario medio): o analista usa a que fizer sentido.
            selected += [f"sum({value})::DOUBLE AS {_q(base)}", f"avg({value}::DOUBLE) AS {_q(base + '_media')}"]
            names += [base, base + "_media"]
        else:
            selected.append(f"avg({value}::DOUBLE) AS {_q(base + '_media')}")
            names.append(base + "_media")
    abrir = source["abrir"]
    if abrir and abrir["coluna"] in columns and abrir["medida"] in columns:
        measure_profile = _text_profile(con, sample, abrir["medida"])
        measure = measure_profile["expressao"].replace(_q(abrir["medida"]), f"x.{_q(abrir['medida'])}") if measure_profile["tipo"] == "numero" else "1"
        top = [row[0] for row in con.execute(f"SELECT x.{_q(abrir['coluna'])}::VARCHAR, sum({measure}) FROM {relation} x WHERE x.{_q(abrir['coluna'])} IS NOT NULL "
                                             f"GROUP BY 1 ORDER BY 2 DESC LIMIT {MAX_CATEGORIES}").fetchall()]
        total = f"nullif(sum({measure}), 0)"
        for category in top:
            literal = "'" + category.replace("'", "''") + "'"
            # Percentual dentro do lugar: nao depende do tamanho, ao contrario do total.
            column = f"{alias}_{snake_case(abrir['medida'])}_pct_{snake_case(category)[:40] or 'vazio'}"
            selected.append(f"round(100.0 * sum({measure}) FILTER (WHERE x.{_q(abrir['coluna'])}::VARCHAR = {literal}) / {total}, 2) AS {_q(column)}")
            names.append(column)
    for label, column in source["rotulos"].items():
        if column in columns:
            name = f"_rotulo_{snake_case(label)}"
            selected.append(f"mode(x.{_q(column)}::VARCHAR) AS {_q(name + '_' + alias)}")
    count = f"{alias}_registros"
    selected.append(f"count(*) AS {_q(count)}")
    names.append(count)
    target = f"_g{source['indice']}"
    con.execute(f"CREATE TEMP TABLE {target} AS SELECT _k, {', '.join(selected)} FROM {relation} x WHERE _k IS NOT NULL GROUP BY 1")
    return target, names


def preview_level(tabelas: list[dict], nivel: dict) -> dict:
    """Mede a cobertura de cada fonte no campo comum, sem expor valores."""
    tables = _normalize_tables(tabelas)
    config = _clean_config(nivel, tables)
    con, temp_dir, _digest = _open_relations(tables)
    try:
        report, keyed = [], []
        for number, source in enumerate(config["fontes"]):
            progresso.part(10, 80, number, len(config["fontes"]), f"Conferindo {source['apelido']} ({number + 1} de {len(config['fontes'])})")
            relation = _keyed(con, source, tables)
            keyed.append(relation)
            report.append({"fonte": source["apelido"], **_coverage(con, relation), "traduzida": bool(source["traducao"])})
        union = " UNION ".join(f"SELECT _k FROM {relation} WHERE _k IS NOT NULL" for relation in keyed)
        total = con.execute(f"SELECT count(*) FROM ({union})").fetchone()[0]
        everywhere = con.execute(" INTERSECT ".join(f"SELECT DISTINCT _k FROM {relation} WHERE _k IS NOT NULL" for relation in keyed)).fetchall()
        warnings = []
        for item in report:
            if not item["com_chave"]:
                warnings.append({"severidade": "critico", "texto": f"Nenhuma linha de {item['fonte']} tem o campo comum. Revise a coluna ou a forma de comparar."})
            elif item["taxa"] < MIN_COVERAGE:
                warnings.append({"severidade": "atencao", "texto": f"Só {item['taxa'] * 100:.1f}% das linhas de {item['fonte']} têm o campo comum. Confira a forma de comparar ou a tradução.".replace(".", ",", 1)})
        return {
            "nivel": config["nome"], "fontes": report, "chaves": total, "chaves_em_todas": len(everywhere),
            "sem_correspondencia": any(not item["com_chave"] for item in report), "avisos": warnings, "multiplica": False, "regras": [],
            # Mesmo formato das ligacoes por chave, para o dossie mostrar a cobertura de cada fonte.
            "ligacoes": [{"esquerda": item["fonte"], "direita": config["nome"], "linhas_esquerda": item["linhas"], "com_chave": item["com_chave"],
                          "com_correspondencia": item["com_chave"], "taxa": item["taxa"], "chaves_repetidas_direita": 0, "multiplica": False, "agregada": True} for item in report],
            "linhas_resultado": total,
        }
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)


def open_level(tabelas: list[dict], nivel: dict, memory_limit: str | None = None) -> Source:
    """Materializa uma linha por valor do campo comum, com as medidas de todas as fontes."""
    tables = _normalize_tables(tabelas)
    config = _clean_config(nivel, tables)
    con, temp_dir, digest = _open_relations(tables, memory_limit)
    try:
        grouped, measures, labels = [], {}, {}
        for number, source in enumerate(config["fontes"]):
            progresso.part(10, 85, number, len(config["fontes"]), f"Somando {source['apelido']} por {config['nome']} ({number + 1} de {len(config['fontes'])})")
            relation = _keyed(con, source, tables)
            target, names = _aggregate(con, relation, source, _columns(con, source["indice"]))
            grouped.append(target)
            measures[target] = names
            for label in source["rotulos"]:
                labels.setdefault(snake_case(label), []).append(f"{target}.{_q('_rotulo_' + snake_case(label) + '_' + source['apelido'])}")
        union = " UNION ".join(f"SELECT _k FROM {target}" for target in grouped)
        con.execute(f"CREATE TEMP TABLE _hub AS SELECT DISTINCT _k FROM ({union})")
        selected = [f"_hub._k AS {_q(config['nome'])}"]
        for label, parts in labels.items():
            selected.append(f"coalesce({', '.join(parts)}) AS {_q(config['nome'] + '_' + label)}")
        for target in grouped:
            selected += [f"{target}.{_q(name)}" for name in measures[target]]
        joins = " ".join(f"LEFT JOIN {target} USING (_k)" for target in grouped)
        con.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT {', '.join(selected)} FROM _hub {joins}")
        denominator = config["denominador"]
        if denominator:
            # Totais divididos por um denominador comum (como eleitores), para comparar lugares de tamanhos diferentes.
            base = f"{snake_case(denominator['fonte'])}_{snake_case(denominator['coluna'])}"
            columns = [row[0] for row in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
            if base in columns:
                totals = [c for target in grouped for c in measures[target] if not c.endswith("_media") and "_pct_" not in c and c != base]
                for column in totals:
                    con.execute(f"ALTER TABLE {VIEW_NAME} ADD COLUMN {_q(column + '_por_mil')} DOUBLE")
                    con.execute(f"UPDATE {VIEW_NAME} SET {_q(column + '_por_mil')} = round(1000.0 * {_q(column)} / nullif({_q(base)}, 0), 3)")
        # Libera a memoria: so a base no nivel comum continua no motor.
        kinds = {row[0]: row[1] for row in con.execute("SELECT table_name, table_type FROM information_schema.tables").fetchall()}
        for name, kind in kinds.items():
            if name != VIEW_NAME:
                con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} IF EXISTS {_q(name)}")
        return Source(None, digest, con, temp_dir)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def size_note(nivel: dict) -> str:
    return SIZE_NOTE.format(nivel=str(nivel.get("nome") or "lugar"))


def is_level(fonte: dict) -> bool:
    return fonte.get("tipo") == "cruzamento" and bool(fonte.get("nivel"))



# Leitura da base no nivel comum -------------------------------------------------------------------

MEASURES_PER_SOURCE = 3
MAX_LEVEL_MEASURES = 15
MIN_RANK_RECORDS = 30
LEVEL_CAVEAT = ("Correlação entre lugares não descreve pessoas: um município com nota maior e certo voto não significa que "
                "as mesmas pessoas tiraram a nota e votaram assim. Outros fatores, como renda e tamanho, podem explicar as duas medidas.")


def _lit(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def level_labels(columns: list[str], nivel: dict, labels: dict[str, str]) -> dict[str, str]:
    """Rotulos que dizem de qual fonte vem cada coluna: Media de nota de matematica (enem)."""
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    name = snake_case(str(nivel.get("nome") or "chave"))
    denominator = nivel.get("denominador") or {}
    out = dict(labels)
    for column in columns:
        source = next((s for s in sorted(sources, key=len, reverse=True) if column.startswith(f"{s}_")), None)
        if column == name:
            out[column] = name.replace("_", " ").capitalize()
        elif column == f"{name}_uf":
            out[column] = "UF"
        elif column == f"{name}_nome":
            out[column] = f"Nome do {name.replace('_', ' ')}"
        elif column.startswith(f"{name}_") and not source:
            out[column] = f"{name.replace('_', ' ').capitalize()}: {column[len(name) + 1:].replace('_', ' ')}"
        if not source:
            continue
        rest = column[len(source) + 1:]
        per_thousand = rest.endswith("_por_mil")
        rest = rest[:-8] if per_thousand else rest
        if "_pct_" in rest:
            measure, category = rest.split("_pct_", 1)
            text = f"% de {measure.replace('_', ' ')}: {category.replace('_', ' ')}"
        elif rest == "registros":
            text = "Registros"
        else:
            text = labels.get(column[:-8] if per_thousand else column, rest.replace("_", " "))
            text = re.sub(r"\s*\([^)]*\)$", "", text)
        if per_thousand:
            text += f" por mil de {str(denominator.get('coluna') or 'denominador').lower()}"
        out[column] = f"{text} ({source})"
    return out


def choose_measures(profile: dict, nivel: dict) -> list[tuple[str, str]]:
    """Ate 3 medidas por fonte que nao dependem do tamanho do lugar: percentual da categoria aberta, medias e "por mil".

    Prefere renda, nota, saldo e potencia; deixa por ultimo os indicadores 0/1. Coluna constante nao entra, e a
    fonte do denominador nao ganha "por mil" de si mesma."""
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    denominator = snake_case((nivel.get("denominador") or {}).get("fonte") or "")
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] == "metrica" and c["distintos"] > 2
               and not any(p["codigo"] == "coluna_constante" for p in c["problemas"])]

    def rank(column: str, source: str) -> int:
        rest = column[len(source) + 1:]
        if rest.endswith("_por_mil") and source == denominator:
            return 9
        if "_pct_" in rest and not rest.endswith("_pct_sim"):
            return 0  # categoria aberta pelo analista, como o candidato
        if rest == "registros_por_mil":
            return 2  # casos por mil habitantes ou eleitores
        if rest.endswith(("_media", "_por_mil")):
            return 1 if PRIORITY_WORD.search(rest) else 3
        if rest.endswith("_pct_sim"):
            return 4
        return 9

    chosen: list[tuple[str, str]] = []
    for source in sources:
        own = [c["nome"] for c in columns if c["nome"].startswith(f"{source}_")]
        picked, bases, opened = [], set(), False
        for column in sorted(own, key=lambda c: (rank(c, source), own.index(c))):
            level = rank(column, source)
            base = re.sub(r"(_media|_por_mil|_pct_.*)$", "", column)
            family = base.rsplit("_", 1)[0] if base.count("_") >= 2 else base  # nu_nota_cn e nu_nota_ch: mesma familia
            # So uma categoria aberta: com dois candidatos, o % de um espelha o do outro.
            if level == 9 or base in bases or family in bases or (level == 0 and opened):
                continue
            opened = opened or level == 0
            picked.append(column)
            bases |= {base, family}
            if len(picked) == MEASURES_PER_SOURCE:
                break
        chosen += [(column, source) for column in picked]
    return chosen[:MAX_LEVEL_MEASURES]


def _cross_sql(measures: list[tuple[str, str]]) -> str | None:
    """Correlacao de Spearman so entre medidas de fontes diferentes: dentro da mesma fonte a relacao e esperada."""
    from .correlacao import _finish, _pair
    if len({source for _c, source in measures}) < 2:
        return None
    columns = ", ".join(f"{_q(column)}::DOUBLE AS m{index}" for index, (column, _s) in enumerate(measures))
    base = f"SELECT {columns} FROM {VIEW_NAME}"
    parts = [_pair(i, j, f"{measures[i][0]} × {measures[j][0]}") for i in range(len(measures)) for j in range(i + 1, len(measures)) if measures[i][1] != measures[j][1]]
    return _finish(parts, base)


def level_panels(profile: dict, nivel: dict) -> list[dict]:
    """Painel inicial da base por campo comum: cobertura, relacoes entre fontes, ranking e UF."""
    name = snake_case(str(nivel.get("nome") or "chave"))
    words = name.replace("_", " ")
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    columns = {c["nome"] for c in profile["detalhe_colunas"]}
    measures = choose_measures(profile, nivel)
    panels = [{"id": "v_total", "titulo": f"Total de {words}", "tipo": "indicador", "sql": f"SELECT count(*) AS valor FROM {VIEW_NAME}",
               "visual": {"legenda": "Valores do campo comum encontrados em pelo menos uma fonte."}}]
    coverage = " UNION ALL ".join(f"SELECT {_lit(source)} AS fonte, count({_q(source + '_registros')}) AS lugares, "
                                  f"round(100.0 * count({_q(source + '_registros')}) / count(*), 1) AS percentual FROM {VIEW_NAME}"
                                  for source in sources if f"{source}_registros" in columns)
    if coverage:
        panels.append({"id": "v_cobertura", "titulo": f"Cobertura de cada fonte (% dos valores de {words})", "tipo": "barra", "sql": coverage,
                       "visual": {"y": "percentual", "rotulos": True, "sufixo": "%",
                                  "legenda": "Uma fonte que não cobre um lugar deixa as colunas dela vazias nesse lugar. As relações usam só os lugares que as duas fontes cobrem."}})
    cross = _cross_sql(measures)
    if cross:
        panels.append({"id": "v_correlacao", "titulo": f"O que anda junto entre as fontes: correlação de Spearman por {words} (-1 a 1)", "tipo": "barra", "sql": cross,
                       "visual": {"y": "correlacao", "rotulos": True, "legenda": LEVEL_CAVEAT}})
    label = f"{name}_nome" if f"{name}_nome" in columns else name
    uf = f"{name}_uf" if f"{name}_uf" in columns else None
    if measures:
        first, origin = measures[0]
        shown = [label, *([uf] if uf else []), *[c for c, _s in measures[:4]]]
        # Medias arredondadas: refazer a base soma em outra ordem e muda so a ultima casa, o que o dossie veria como divergencia.
        shown_sql = [_q(c) if c in (label, uf) else f"round({_q(c)}::DOUBLE, 4) AS {_q(c)}" for c in shown]
        count = f"{origin}_registros"
        # Media de um lugar com 2 registros vai ao extremo por acaso: o ranking pede um minimo.
        minimum = f" AND {_q(count)} >= {MIN_RANK_RECORDS}" if count in columns and not first.endswith("_por_mil") else ""
        panels.append({"id": "v_ranking", "titulo": f"Maiores valores de {first}" + (f" (lugares com {MIN_RANK_RECORDS} registros ou mais)" if minimum else ""), "tipo": "tabela",
                       "sql": f"SELECT {', '.join(shown_sql)} FROM {VIEW_NAME} WHERE {_q(first)} IS NOT NULL{minimum} ORDER BY {_q(first)} DESC, {_q(name)} LIMIT 15"})
        if uf:
            for index, (column, _s) in enumerate(measures[:2]):
                panels.append({"id": f"v_uf_{index}", "titulo": f"Mediana de {column} por {uf}", "tipo": "barra",
                               "sql": f"SELECT {_q(uf)}::VARCHAR AS categoria, round(median({_q(column)}), 2) AS mediana, count({_q(column)}) AS lugares FROM {VIEW_NAME} "
                                      f"WHERE {_q(uf)} IS NOT NULL AND {_q(column)} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 30"})
    return panels


def level_reading(con, profile: dict, nivel: dict) -> tuple[list[dict], list[dict]]:
    """Focos e conclusoes a partir das relacoes entre fontes. Compara lugares, nunca pessoas."""
    from .correlacao import strength
    from .insights import _group_difference, _item
    measures = choose_measures(profile, nivel)
    cross = _cross_sql(measures)
    rows = con.execute(cross).fetchall() if cross else []
    words = snake_case(str(nivel.get("nome") or "chave")).replace("_", " ")
    origin = dict(measures)
    focus, conclusions, per_pair = [], [], {}
    for pair, rho, _word, count in rows:
        left, right = pair.split(" × ")
        if abs(rho) < 0.2:
            continue
        # Tres notas contra o mesmo voto contam uma historia so: um achado por par de fontes.
        sources = tuple(sorted((origin.get(left, left), origin.get(right, right))))
        per_pair[sources] = per_pair.get(sources, 0) + 1
        if per_pair[sources] > 2:
            continue
        number = str(round(rho, 2)).replace(".", ",")
        sense = "sobem juntas" if rho > 0 else "andam em sentidos opostos"
        why = f"Em {count} lugares cobertos pelas duas fontes, {left} e {right} {sense}: correlação {strength(rho)} de {number}. {LEVEL_CAVEAT}"
        sql = (f"WITH a AS (SELECT {_q(left)}::DOUBLE x, {_q(right)}::DOUBLE y FROM {VIEW_NAME} WHERE {_q(left)} IS NOT NULL AND {_q(right)} IS NOT NULL), "
               "f AS (SELECT x, y, ntile(10) OVER (ORDER BY x) AS d FROM a) SELECT round(avg(x), 2) AS faixa, round(avg(y), 2) AS media FROM f GROUP BY d ORDER BY d")
        focus.append(_item("correlacao", [left, right], f"{left} e {right} {sense}", why, min(100, abs(rho) * 110),
                           [{"titulo": f"Média de {right} por faixa de {left}", "tipo": "linha", "sql": sql}]))
        if len(conclusions) < 3 and abs(rho) >= 0.3 and per_pair[sources] == 1:
            conclusions.append({
                "id": f"nivel_{len(conclusions)}", "titulo": f"{left} e {right} {sense}",
                "o_que": f"Nos {count} lugares que as duas fontes cobrem, a correlação de Spearman é {strength(rho)} ({number}).",
                "por_que": f"As duas medidas vêm de fontes diferentes e só aparecem juntas porque foram cruzadas por {words}. Mostra onde vale investigar primeiro.",
                "acao": "Abrir os lugares dos extremos no ranking e testar se renda, tamanho ou região explicam a relação antes de concluir.",
                "impacto": round(min(100, abs(rho) * 100)), "painel": "v_correlacao", "limite": LEVEL_CAVEAT})
    uf_name = f"{snake_case(str(nivel.get('nome') or 'chave'))}_uf"
    uf = next((c for c in profile["detalhe_colunas"] if c["nome"] == uf_name), None)
    metrics = {c["nome"]: c for c in profile["detalhe_colunas"]}
    if uf:
        for column, _s in measures[:4]:
            try:
                item = _group_difference(con, uf, metrics[column])
            except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
                item = None
            if item:
                focus.append(item)
    focus.sort(key=lambda item: (-item["relevancia"], item["id"]))
    return focus[:12], conclusions

__all__ = ["NORMALIZERS", "choose_measures", "is_level", "key_sql", "level_labels", "level_panels", "level_reading", "open_level", "preview_level", "size_note"]
