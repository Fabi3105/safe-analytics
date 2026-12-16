"""Cruza fontes de origens diferentes por um campo comum, como o municipio.

Cada fonte e levada ao nivel do campo comum antes de juntar: somas para o que se soma, medias para
notas e taxas, contagem de registros. Assim nenhuma linha e multiplicada, mesmo quando nenhuma fonte tem
uma linha por municipio. As chaves podem ter formatos diferentes (IBGE com 6 ou 7 digitos, nome com ou sem
acento) e uma fonte pode ser ligada pela "traducao" de outra, como o TSE pelo nome e UF usando a ANEEL,
que traz codigo e nome.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil

from . import estatistica as est
from . import formato
from . import mensagens
from . import progresso
from .mensagens import t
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
# O TEXTO DA ANALISE POR NIVEL MORA NO CATALOGO desde o passo 7 (dominio `nivel.*` de
# `catalogo/pt-BR.json`). Ate `0def2ee` este modulo tinha DUAS CONSTANTES DE PROSA (`SIZE_NOTE` e
# `LEVEL_CAVEAT`) e montava as cinco frases da conclusao por f-string: a analise por nivel entregava
# conclusao, limites e rotulo de coluna em portugues escrito AQUI, e nenhum idioma de saida os
# alcancava. As constantes sairam. O que este modulo constroi agora e ESPECIFICACAO (chave mais
# argumentos), e quem escreve a frase e `mensagens`, no idioma de quem le.
#
# O PORTUGUES E O MESMO, BYTE A BYTE, e sao duas as provas, cada uma de uma propriedade:
#   - `tests/test_frases_do_nivel.py` prende a ORIGEM, ramo a ramo, contra o literal medido em
#     `0def2ee` e congelado dentro do proprio arquivo de teste;
#   - o golden da base `nivel` (`tests/golden/nivel-*.txt`) prende uma ERA: ele foi gravado no commit
#     anterior, ANTES desta mudanca, e compara o artefato inteiro.
#
# AS CHAVES FICAM EM CONSTANTE quando o sitio as usa mais de uma vez ou quando outro modulo precisa
# delas; o resto entra escrito na chamada, como em `negocio.py`.
CHAVE_DO_AVISO_DE_TAMANHO = "nivel.aviso_tamanho"
CHAVE_DO_LIMITE_DE_PESSOAS = "nivel.limite_pessoas"
# O separador " " das sentencas opcionais do `o_que`. Ele e CHAVE DE CATALOGO e nao literal no sitio
# pelo mesmo motivo de `lista.separador`: pontuacao escrita no sitio e prosa fora do catalogo, e ela
# so apareceria no idioma seguinte, numa frase que nao junta como a vizinha.
CHAVE_DO_ESPACO = "lista.espaco"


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
            pairs = translation.get("equivalencias") or {}
            if not isinstance(pairs, dict) or len(pairs) > MAX_EQUIVALENCES:
                raise ValueError("Equivalências inválidas.")
            translation = {"fonte": bridge, "colunas": [str(c) for c in translation["colunas"]], "para": [str(c) for c in (translation["para"] if isinstance(translation["para"], list) else [translation["para"]])],
                           "normalizacao_para": translation.get("normalizacao_para") or "texto",
                           # Grafias diferentes aceitas pelo analista: "paraizo|rj" equivale a "paraiso|rj" do cadastro.
                           "equivalencias": {str(k)[:200]: str(v)[:200] for k, v in pairs.items() if str(k).strip() and str(v).strip()}}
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
        if translation.get("equivalencias"):
            values = ", ".join(f"({_lit(k)}, {_lit(v)})" for k, v in translation["equivalencias"].items())
            con.execute(f"CREATE TEMP TABLE _eq{index} AS SELECT * FROM (VALUES {values}) AS e(origem, destino)")
            con.execute(f"""CREATE TEMP VIEW {name} AS SELECT m.para AS _k, x.* FROM t{index} x LEFT JOIN _eq{index} e ON ({own}) = e.origem
                            LEFT JOIN _map{index} m ON coalesce(e.destino, ({own})) = m.de {where}""")
        else:
            con.execute(f"CREATE TEMP VIEW {name} AS SELECT m.para AS _k, x.* FROM t{index} x LEFT JOIN _map{index} m ON ({own}) = m.de {where}")
    else:
        con.execute(f"CREATE TEMP VIEW {name} AS SELECT {own} AS _k, x.* FROM t{index} x {where}")
    return name


MAX_EQUIVALENCES = 2000
SIMILAR_MIN = 0.88
MAX_SUGGESTIONS = 60


def translation_gaps(con, source: dict, relation: str) -> dict:
    """Nomes que nao acharam o cadastro e o mais parecido dele, na mesma UF. So para o analista decidir.

    A comparacao e pela semelhanca de Jaro-Winkler entre nomes ja sem acento e em minusculas. Nada e
    ligado sozinho: so as equivalencias aceitas entram na traducao."""
    index = source["indice"]
    own = key_sql("x", source["colunas"], source["normalizacao"])
    where = f"AND x.{_q(source['filtro']['coluna'])}::VARCHAR = {_lit(source['filtro']['valor'])}" if source["filtro"] else ""
    con.execute(f"""CREATE OR REPLACE TEMP TABLE _faltam{index} AS SELECT ({own}) AS origem, count(*) AS linhas
                              FROM t{index} x WHERE ({own}) IS NOT NULL {where} AND ({own}) NOT IN (SELECT de FROM _map{index})
                              AND ({own}) NOT IN (SELECT origem FROM {'_eq' + str(index) if source['traducao'].get('equivalencias') else '(SELECT NULL::VARCHAR AS origem WHERE FALSE)'})
                              GROUP BY 1""")
    keys, rows = con.execute(f"SELECT count(*), coalesce(sum(linhas), 0) FROM _faltam{index}").fetchone()
    group = "split_part(f.origem, '|', 2) = split_part(m.de, '|', 2) AND" if len(source["colunas"]) > 1 else ""
    found = con.execute(f"""SELECT origem, destino, similaridade, linhas FROM (
            SELECT f.origem, m.de AS destino, round(jaro_winkler_similarity(split_part(f.origem, '|', 1), split_part(m.de, '|', 1)), 3) AS similaridade, f.linhas,
                   row_number() OVER (PARTITION BY f.origem ORDER BY jaro_winkler_similarity(split_part(f.origem, '|', 1), split_part(m.de, '|', 1)) DESC, m.de) AS ordem
            FROM (SELECT * FROM _faltam{index} ORDER BY linhas DESC, origem LIMIT 400) f JOIN _map{index} m ON {group} TRUE)
        WHERE ordem = 1 AND similaridade >= {SIMILAR_MIN} ORDER BY linhas DESC, origem LIMIT {MAX_SUGGESTIONS}""").fetchall()
    return {"chaves": keys, "linhas": int(rows), "sugestoes": [{"origem": o, "destino": d, "similaridade": float(sim), "linhas": int(n)} for o, d, sim, n in found]}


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


def preview_level(tabelas: list[dict], nivel: dict, cache=None) -> dict:
    """Mede a cobertura de cada fonte no campo comum, sem expor valores. Com `cache`, a mesma previa
    (mesmos arquivos e configuracao) volta do cofre em vez de ler as fontes de novo."""
    tables = _normalize_tables(tabelas)
    config = _clean_config(nivel, tables)
    con, temp_dir, digest = _open_relations(tables)
    key = "p" + level_cache_key(digest, config)[:40] if cache is not None else None
    if key:
        try:
            known = cache.get_json(key)
        except Exception:
            known = None
        if known:
            con.close()
            shutil.rmtree(temp_dir, ignore_errors=True)
            return known
    try:
        report, keyed = [], []
        for number, source in enumerate(config["fontes"]):
            progresso.part(10, 80, number, len(config["fontes"]), f"Conferindo {source['apelido']} ({number + 1} de {len(config['fontes'])})")
            relation = _keyed(con, source, tables)
            keyed.append(relation)
            item = {"fonte": source["apelido"], **_coverage(con, relation), "traduzida": bool(source["traducao"])}
            if source["traducao"]:
                item["sem_traducao"] = translation_gaps(con, source, relation)
            report.append(item)
        union = " UNION ".join(f"SELECT _k FROM {relation} WHERE _k IS NOT NULL" for relation in keyed)
        total = con.execute(f"SELECT count(*) FROM ({union})").fetchone()[0]
        everywhere = con.execute(" INTERSECT ".join(f"SELECT DISTINCT _k FROM {relation} WHERE _k IS NOT NULL" for relation in keyed)).fetchall()
        warnings = []
        for item in report:
            if not item["com_chave"]:
                warnings.append({"severidade": "critico", "texto": f"Nenhuma linha de {item['fonte']} tem o campo comum. Revise a coluna ou a forma de comparar."})
            elif item["taxa"] < MIN_COVERAGE:
                warnings.append({"severidade": "atencao", "texto": f"Só {formato.percentual(item['taxa'] * 100, 1, milhar=False)} das linhas de {item['fonte']} têm o campo comum. Confira a forma de comparar ou a tradução."})
        result = {
            "nivel": config["nome"], "fontes": report, "chaves": total, "chaves_em_todas": len(everywhere),
            "sem_correspondencia": any(not item["com_chave"] for item in report), "avisos": warnings, "multiplica": False, "regras": [],
            # Mesmo formato das ligacoes por chave, para o dossie mostrar a cobertura de cada fonte.
            "ligacoes": [{"esquerda": item["fonte"], "direita": config["nome"], "linhas_esquerda": item["linhas"], "com_chave": item["com_chave"],
                          "com_correspondencia": item["com_chave"], "taxa": item["taxa"], "chaves_repetidas_direita": 0, "multiplica": False, "agregada": True} for item in report],
            "linhas_resultado": total,
        }
        if key:
            try:
                cache.put_json(key, result)
            except Exception:
                pass
        return result
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)


# Sugestao automatica do campo comum ----------------------------------------------------------------

UF_CODES = ("11", "12", "13", "14", "15", "16", "17", "21", "22", "23", "24", "25", "26", "27", "28", "29",
            "31", "32", "33", "35", "41", "42", "43", "50", "51", "52", "53")
UF_LETTERS = ("AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI",
              "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO")
PLACE_HINT = re.compile(r"(mun|ibge|cidade|localidade)", re.IGNORECASE)
NAME_HINT = re.compile(r"(^|_)(nm|no|nom|nome|name)(_|$)|nome|^nom[A-Z]|^Nom", re.IGNORECASE)
SUGGEST_SAMPLE = 20000


def _shares(con, relation: str, column: str) -> dict:
    """Formato dos valores de uma coluna, so em proporcoes. Nenhum valor sai daqui."""
    v = f"trim({_q(column)}::VARCHAR)"
    ufs = ", ".join(_lit(code) for code in UF_CODES)
    letters = ", ".join(_lit(code) for code in UF_LETTERS)
    filled, ibge, uf, cnpj, words, distinct = con.execute(f"""
        SELECT count({v}),
          count(*) FILTER (regexp_matches({v}, '^[0-9]{{6,7}}$') AND left({v}, 2) IN ({ufs})),
          count(*) FILTER (upper({v}) IN ({letters})),
          count(*) FILTER (length(regexp_replace({v}, '[^0-9]', '', 'g')) = 14 AND regexp_matches({v}, '^[0-9./ -]+$')),
          count(*) FILTER (regexp_matches({v}, '[A-Za-zÀ-ÿ]{{3,}}')),
          count(DISTINCT {v})
        FROM {relation}""").fetchone()
    if not filled:
        return {"preenchidos": 0}
    return {"preenchidos": filled, "ibge": ibge / filled, "uf": uf / filled, "cnpj": cnpj / filled, "texto": words / filled, "distintos": distinct}


def suggest_level(tabelas: list[dict]) -> dict:
    """Propoe o campo comum olhando o formato dos valores: codigo IBGE, nome com UF ou CNPJ.

    So proporcoes e nomes de colunas sao usados; nenhum valor aparece na resposta."""
    tables = _normalize_tables(tabelas)
    con, temp_dir, _digest = _open_relations(tables, hash_files=False)
    try:
        found = []
        for index, table in enumerate(tables):
            progresso.part(10, 90, index, len(tables), f"Reconhecendo colunas de {table['apelido']}")
            info = {"apelido": table["apelido"], "ibge": [], "uf": None, "nome": None, "cnpj": []}
            # Uma leitura so por fonte: cada coluna consulta a amostra ja na memoria.
            con.execute(f"CREATE TEMP TABLE _amostra{index} AS SELECT * FROM t{index} LIMIT {SUGGEST_SAMPLE}")
            for column in _columns(con, index):
                shares = _shares(con, f"_amostra{index}", column)
                if not shares["preenchidos"] or shares["distintos"] < 2:
                    continue
                hint = bool(PLACE_HINT.search(column))
                if shares["ibge"] >= 0.95 and hint:
                    # So com nome de lugar: a ocupacao (CBO) tambem tem 6 digitos. Vale a primeira do arquivo
                    # (notificacao antes de residencia); as outras aparecem como alternativa.
                    info["ibge"].append((len(info["ibge"]), column))
                elif shares["uf"] >= 0.95 and info["uf"] is None:
                    info["uf"] = column
                elif shares["cnpj"] >= 0.95:
                    info["cnpj"].append(column)
                elif hint and shares["texto"] >= 0.9 and shares["distintos"] >= 2 and info["nome"] is None:
                    info["nome"] = column
            info["ibge"] = [column for _rank, column in sorted(info["ibge"], key=lambda item: item[0])]
            found.append(info)
    finally:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)

    with_code = [item for item in found if item["ibge"]]
    by_cnpj = [item for item in found if item["cnpj"]]
    explain, sources = [], []
    if len(with_code) >= max(1, len(found) // 2) or (with_code and all(item["ibge"] or (item["nome"] and item["uf"]) for item in found)):
        bridge = next((item for item in with_code if item["nome"] and item["uf"]), None)
        for item in found:
            if item["ibge"]:
                entry = {"apelido": item["apelido"], "colunas": [item["ibge"][0]], "normalizacao": "ibge6"}
                if item is bridge:
                    entry["rotulos"] = {"nome": item["nome"], "uf": item["uf"]}
                text = f"{item['apelido']}: código IBGE em {item['ibge'][0]}"
                if len(item["ibge"]) > 1:
                    text += f" (também há {', '.join(item['ibge'][1:3])}; confira qual faz sentido)"
            elif item["nome"] and item["uf"] and bridge:
                entry = {"apelido": item["apelido"], "colunas": [item["nome"], item["uf"]], "normalizacao": "nome",
                         "traducao": {"fonte": bridge["apelido"], "colunas": [bridge["nome"], bridge["uf"]], "para": bridge["ibge"][0], "normalizacao_para": "ibge6"}}
                text = f"{item['apelido']}: sem código; nome ({item['nome']}) e UF ({item['uf']}) traduzidos pelo cadastro de {bridge['apelido']}"
            else:
                entry, text = None, f"{item['apelido']}: nenhuma coluna de município reconhecida. Escolha manualmente."
            explain.append(text)
            if entry:
                sources.append(entry)
        return {"nivel": {"nome": "municipio", "fontes": sources, "denominador": None}, "explicacao": explain, "completa": len(sources) == len(found)}
    if len(by_cnpj) >= 2:
        for item in found:
            if item["cnpj"]:
                sources.append({"apelido": item["apelido"], "colunas": [item["cnpj"][0]], "normalizacao": "digitos"})
                explain.append(f"{item['apelido']}: CNPJ em {item['cnpj'][0]}")
            else:
                explain.append(f"{item['apelido']}: nenhuma coluna de CNPJ reconhecida. Escolha manualmente.")
        return {"nivel": {"nome": "cnpj", "fontes": sources, "denominador": None}, "explicacao": explain, "completa": len(sources) == len(found)}
    return {"nivel": None, "explicacao": ["Não reconhecemos um campo comum (município ou CNPJ) nas fontes. Escolha as colunas manualmente."], "completa": False}


# Muda quando a forma de resumir as fontes muda: a base guardada de uma versao antiga e refeita.
LEVEL_FORMAT = 2


def level_cache_key(digest: str, config: dict) -> str:
    """Mesmos arquivos (pelo hash do conteudo) e mesma configuracao: a base resumida e a mesma."""
    from . import __version__
    body = json.dumps({"arquivos": digest, "config": config, "formato": LEVEL_FORMAT, "versao": __version__}, sort_keys=True, default=str)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _restore(con, body: bytes) -> None:
    """Carrega a base guardada direto da memoria: o parquet decifrado nunca vai ao disco."""
    import pyarrow.parquet as pq
    table = pq.read_table(io.BytesIO(body))
    con.register("_guardada", table)
    con.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT * FROM _guardada")
    con.unregister("_guardada")


def _snapshot(con) -> bytes:
    import pyarrow.parquet as pq
    buffer = io.BytesIO()
    pq.write_table(con.execute(f"SELECT * FROM {VIEW_NAME}").to_arrow_table(), buffer, compression="zstd")
    return buffer.getvalue()


def open_level(tabelas: list[dict], nivel: dict, memory_limit: str | None = None, cache=None) -> Source:
    """Materializa uma linha por valor do campo comum, com as medidas de todas as fontes.

    `cache` (opcional) guarda a base resumida cifrada no cofre: reabrir a analise, gerar o dossie ou
    trocar um painel nao refaz o cruzamento, que em bases de milhoes de linhas leva dezenas de minutos.
    Os arquivos sao sempre conferidos pelo hash do conteudo; qualquer mudanca refaz tudo."""
    tables = _normalize_tables(tabelas)
    config = _clean_config(nivel, tables)
    con, temp_dir, digest = _open_relations(tables, memory_limit)
    key = level_cache_key(digest, config) if cache is not None else None
    if key:
        try:
            body = cache.get(key)
        except Exception:  # Bloco corrompido ou de outra senha: refaz como se nao existisse.
            body = None
        if body:
            try:
                progresso.step(80, "Reaproveitando o cruzamento guardado no cofre")
                for name, kind in con.execute("SELECT table_name, table_type FROM information_schema.tables").fetchall():
                    con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} IF EXISTS {_q(name)}")
                _restore(con, body)
                return Source(None, digest, con, temp_dir)
            except Exception:
                con.close()
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise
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
        if key:
            try:
                cache.put(key, _snapshot(con))
            except Exception:  # Sem espaco no cofre, por exemplo: a analise segue, so nao fica guardada.
                pass
        return Source(None, digest, con, temp_dir)
    except Exception:
        con.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def aviso_de_tamanho(nivel: dict) -> dict:
    """A ESPECIFICACAO do aviso de tamanho: o aviso que acompanha toda analise por campo comum.

    O NOME DO CAMPO ENTRA POR COMPOSICAO, e nao como argumento de texto, porque esta especificacao e
    GRAVADA (`negocio["limites_mensagens"]`) e especificacao gravada nao pode carregar idioma nenhum
    dentro. Quando a analise tem nome de campo, ele e DADO (`nivel.campo.proprio`); quando nao tem, a
    palavra padrao e TEXTO DO PRODUTO (`nivel.campo.padrao`), que precisa de traducao como qualquer
    outra. Passar a palavra padrao como `dado_` gravaria "lugar" em portugues dentro do cofre.

    AUSENTE e VAZIO caem no mesmo ramo, e isso e a forma de 5754e46 (`nivel.get("nome") or "lugar"`).
    Em `report._summary_items` os dois NAO sao iguais, e o comentario de la diz por que -- os dois
    sitios ficam diferentes de proposito, e `tests/test_frases_do_nivel.py` prende os tres casos.
    """
    nome = str(nivel.get("nome") or "")
    return mensagens.especificacao(
        CHAVE_DO_AVISO_DE_TAMANHO,
        msg_nivel=(mensagens.especificacao("nivel.campo.proprio", dado_nivel=nome) if nome
                   else mensagens.especificacao("nivel.campo.padrao")))


def size_note(nivel: dict) -> str:
    """O aviso de tamanho JA EM TEXTO, em portugues, para o campo GRAVADO `doc["aviso_nivel"]`.

    Duas funcoes e nao uma com dois comportamentos, pelo mesmo motivo de `negocio._num`/`_num_texto`:
    uma funcao que devolvesse texto ou especificacao conforme o chamador seria a porta de tras desta
    migracao.
    """
    return mensagens.render(aviso_de_tamanho(nivel), mensagens.IDIOMA_PADRAO)


def is_level(fonte: dict) -> bool:
    return fonte.get("tipo") == "cruzamento" and bool(fonte.get("nivel"))



# Leitura da base no nivel comum -------------------------------------------------------------------

MEASURES_PER_SOURCE = 3
MAX_LEVEL_MEASURES = 15
MIN_RANK_RECORDS = 30


def limite_de_pessoas() -> dict:
    """A ESPECIFICACAO do limite da leitura por nivel: correlacao entre lugares nao descreve pessoas.

    Sem argumento nenhum: a frase e fixa. Ela chega ao campo `limite` de cada conclusao, aos limites
    da leitura e a legenda do painel de correlacao.
    """
    return mensagens.especificacao(CHAVE_DO_LIMITE_DE_PESSOAS)


def _comma(value: float) -> dict:
    """A ESPECIFICACAO do coeficiente: duas casas e UMA casa no minimo -- 0,31, e tambem 1,0 e 0,0.

    `minimo=1` reproduz `str(round(value, 2))`, que nunca deixa o decimal cair -- `str(round(2.0, 2))`
    e "2.0", nao "2". Todos os valores que chegam aqui sao `float` (vem de `corr()` em DOUBLE e de
    `estatistica.spearman_ci`, que devolve `math.tanh`). Com um `int`, as duas formas DIVERGEM, e o
    caso que mede isso esta em `tests/test_formato.py`.

    DEVOLVE ESPECIFICACAO desde o passo 7, e nao mais texto: ate `0def2ee` o coeficiente era escrito
    por `formato.numero` AQUI, sem idioma, e a string pronta ia para dentro do `args` gravado -- o
    mesmo defeito que `negocio._num` carregava, medido e consertado na PR #18. Agora o que vai para o
    cofre e o valor mais as casas, e quem escreve o numero e `formato`, no idioma da renderizacao.
    """
    return mensagens.numero(float(value), 2, milhar=False, minimo=1)


def _lit(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def por_mil(column: str) -> dict:
    """A ESPECIFICACAO de "por mil habitantes"/"por mil votos"/"por mil eleitores"/"por mil de X".

    A regra de ESCOLHA fica aqui (ela e sobre o nome da coluna, que e dado); o TEXTO de cada ramo
    mora no catalogo, em `nivel.por_mil.*`.
    """
    name = snake_case(column)
    if re.search(r"popula|habitant|residente", name):
        return mensagens.especificacao("nivel.por_mil.habitantes")
    if re.search(r"(^|_)(votos|eleitores|eleitorado)($|_)", name):
        return mensagens.especificacao("nivel.por_mil.votos" if "voto" in name
                                       else "nivel.por_mil.eleitores")
    return mensagens.especificacao("nivel.por_mil.generico", dado_nome=name.replace("_", " "))


def per_thousand_words(column: str) -> str:
    """A mesma palavra JA EM TEXTO, em portugues. Veja `por_mil`, que e a especificacao dela.

    SEM PARAMETRO DE IDIOMA, e isso e decisao e nao esquecimento: quem monta rotulo no idioma de quem
    le e `level_labels`, e ela compoe a especificacao de `por_mil` direto. Um `idioma` aqui seria
    parametro sem consumidor, que e porta de tras. `tests/test_frases_do_nivel.py` afirma a ausencia.
    """
    return mensagens.render(por_mil(column), mensagens.IDIOMA_PADRAO)


def level_labels(columns: list[str], nivel: dict, labels: dict[str, str],
                 idioma: str = mensagens.IDIOMA_PADRAO) -> dict[str, str]:
    """Rotulos que dizem de qual fonte vem cada coluna: Media de nota de matematica (enem).

    `idioma` CHEGA POR PARAMETRO desde o passo 7, como em todo o caminho migrado: quem o sabe e o
    servico, que o le UMA vez de `doc["idioma"]` (`service._labels`). O rotulo NAO e campo gravado --
    ele e montado na leitura, sobre a copia de exibicao --, entao nao ha forma antiga no cofre para
    preservar: o portugues dele e o de `0def2ee`, byte a byte, e quem afirma isso e a grade de
    `tests/test_frases_do_nivel.py` mais o golden da base `nivel`.
    """
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    name = snake_case(str(nivel.get("nome") or "chave"))
    denominator = nivel.get("denominador") or {}
    out = dict(labels)
    for column in columns:
        source = next((s for s in sorted(sources, key=len, reverse=True) if column.startswith(f"{s}_")), None)
        if column == name:
            # O nome do campo comum, como o analista o escreveu: DADO, e nao texto do produto.
            out[column] = name.replace("_", " ").capitalize()
        elif column == f"{name}_uf":
            out[column] = t("nivel.rotulo.uf", idioma)
        elif column == f"{name}_nome":
            out[column] = t("nivel.rotulo.nome_do", idioma, dado_campo=name.replace("_", " "))
        elif column.startswith(f"{name}_") and not source:
            out[column] = t("nivel.rotulo.prefixo", idioma,
                            dado_campo=name.replace("_", " ").capitalize(),
                            dado_resto=column[len(name) + 1:].replace("_", " "))
        if not source:
            continue
        rest = column[len(source) + 1:]
        per_thousand = rest.endswith("_por_mil")
        rest = rest[:-8] if per_thousand else rest
        if "_pct_" in rest:
            measure, category = rest.split("_pct_", 1)
            text = t("nivel.rotulo.percentual_de", idioma, dado_medida=measure.replace("_", " "),
                     dado_categoria=category.replace("_", " "))
        elif rest == "registros":
            text = t("nivel.rotulo.registros", idioma)
        else:
            text = labels.get(column[:-8] if per_thousand else column, rest.replace("_", " "))
            text = re.sub(r"\s*\([^)]*\)$", "", text)
        if per_thousand:
            # O " " entre o rotulo e a palavra de "por mil" sai do catalogo (`lista.espaco`), e nao
            # do sitio: separador escrito aqui e pontuacao do produto fora do catalogo.
            text = mensagens.render(mensagens.juncao(
                [text, por_mil(str(denominator.get("coluna") or "denominador"))],
                separador=CHAVE_DO_ESPACO), idioma)
        out[column] = t("nivel.rotulo.com_fonte", idioma, dado_texto=text, dado_fonte=source)
    return out


def choose_measures(profile: dict, nivel: dict) -> list[tuple[str, str]]:
    """Ate 3 medidas por fonte que nao dependem do tamanho do lugar: percentual da categoria aberta, medias e "por mil".

    Prefere renda, nota, saldo e potencia; deixa por ultimo os indicadores 0/1. Coluna constante nao entra, a
    fonte do denominador nao ganha "por mil" de si mesma, e o proprio denominador (populacao) nao vira medida."""
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    denominator = snake_case((nivel.get("denominador") or {}).get("fonte") or "")
    columns = [c for c in profile["detalhe_colunas"] if c["classe"] == "metrica" and c["distintos"] > 2
               and not any(p["codigo"] == "coluna_constante" for p in c["problemas"])]

    size = snake_case((nivel.get("denominador") or {}).get("coluna") or "")
    opened_sources = {snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or [] if item.get("abrir")}

    def rank(column: str, source: str) -> int:
        rest = column[len(source) + 1:]
        if rest.endswith("_por_mil") and source == denominator:
            return 9
        if source == denominator and size and re.sub(r"(_media|_por_mil)$", "", rest) == size:
            return 9  # o denominador e a regua do tamanho: comparar com ele so mostra o tamanho do lugar
        if rest == "registros_por_mil" and source in opened_sources:
            return 9  # fonte aberta por categoria: cada linha e um pedaco da contagem (secao x candidato), nao um evento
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


def _cross_sql(measures: list[tuple[str, str]], names: dict[str, str] | None = None) -> str | None:
    """Correlacao de Spearman so entre medidas de fontes diferentes: dentro da mesma fonte a relacao e esperada."""
    from .correlacao import _finish, _pair
    if len({source for _c, source in measures}) < 2:
        return None
    columns = ", ".join(f"{_q(column)}::DOUBLE AS m{index}" for index, (column, _s) in enumerate(measures))
    base = f"SELECT {columns} FROM {VIEW_NAME}"
    # `names` deixa o grafico legivel; a leitura usa os nomes das colunas para montar as consultas.
    name = lambda column: (names or {}).get(column, column)  # noqa: E731
    parts = [_pair(i, j, f"{name(measures[i][0])} × {name(measures[j][0])}") for i in range(len(measures)) for j in range(i + 1, len(measures)) if measures[i][1] != measures[j][1]]
    return _finish(parts, base)


MIN_PER_GROUP = 5
WITHIN_PAIRS = 10


def _within_pair(left: str, right: str, uf: str, label: str) -> str:
    """Correlacao geral e dentro da mesma UF: cada lugar e ordenado so contra os do proprio estado.

    Se a relacao some dentro da UF, ela vinha da diferenca entre estados (regiao, renda media do estado).
    Se continua, nao e so regiao."""
    x, y = f"{_q(left)}::DOUBLE", f"{_q(right)}::DOUBLE"
    return (f"SELECT {_lit(label)} AS par, round(corr(r1, r2), 2) AS geral, round(corr(w1, w2) FILTER (WHERE n >= {MIN_PER_GROUP}), 2) AS dentro_da_uf, count(*) AS lugares FROM "
            f"(SELECT rank() OVER (ORDER BY {x}) AS r1, rank() OVER (ORDER BY {y}) AS r2, "
            f"percent_rank() OVER (PARTITION BY {_q(uf)} ORDER BY {x}) AS w1, percent_rank() OVER (PARTITION BY {_q(uf)} ORDER BY {y}) AS w2, "
            f"count(*) OVER (PARTITION BY {_q(uf)}) AS n FROM {VIEW_NAME} WHERE {_q(left)} IS NOT NULL AND {_q(right)} IS NOT NULL AND {_q(uf)} IS NOT NULL)")


def _within_sql(measures: list[tuple[str, str]], uf: str, names: dict[str, str]) -> str | None:
    pairs = [(measures[i][0], measures[j][0]) for i in range(len(measures)) for j in range(i + 1, len(measures)) if measures[i][1] != measures[j][1]]
    if not pairs:
        return None
    parts = " UNION ALL ".join(_within_pair(a, b, uf, f"{names.get(a, a)} × {names.get(b, b)}") for a, b in pairs)
    return f"SELECT * FROM ({parts}) WHERE geral IS NOT NULL AND isfinite(geral) ORDER BY abs(geral) DESC, par LIMIT {WITHIN_PAIRS}"


def dentro_da_uf(rho: float, within: float | None) -> dict:
    """A ESPECIFICACAO da frase que compara a relacao geral com a de dentro da UF.

    Quatro ramos, um por chave: sem lugares suficientes, a relacao praticamente some, ela enfraquece
    ou ela continua. A regra de escolha e estatistica e fica aqui; o texto mora no catalogo.
    """
    if within is None:
        return mensagens.especificacao("nivel.o_que.dentro_da_uf.sem_lugares")
    if abs(within) < 0.15 or (within * rho < 0 and abs(within) < 0.3):
        chave = "nivel.o_que.dentro_da_uf.some"
    elif abs(within) < abs(rho) * 0.6:
        chave = "nivel.o_que.dentro_da_uf.enfraquece"
    else:
        chave = "nivel.o_que.dentro_da_uf.continua"
    return mensagens.especificacao(chave, num_dentro=_comma(within))


def within_reading(rho: float, within: float | None) -> str:
    """A mesma frase JA EM TEXTO, em portugues. Veja `dentro_da_uf`, que e a especificacao dela.

    SEM PARAMETRO DE IDIOMA, pelo mesmo motivo de `per_thousand_words`: quem precisa da frase no
    idioma de quem le e `level_reading`, e ela compoe a especificacao direto.
    """
    return mensagens.render(dentro_da_uf(rho, within), mensagens.IDIOMA_PADRAO)


# Atalho local, como em `negocio`: `_m("chave", arg=...)` e a especificacao de uma mensagem.
_m = mensagens.especificacao


def _painel_de_nivel(painel_id: str, tipo: str, sql: str, *, titulo: dict,
                     legenda: dict | None = None, visual: dict | None = None) -> dict:
    """Um painel da analise por nivel, nas DUAS formas: o texto GRAVADO e o irmao `mensagens`.

    O TEXTO GRAVADO E SEMPRE PORTUGUES, renderizado da propria especificacao -- o mesmo desenho de
    `negocio._panel` e de `negocio._finding`. `rotulos` NAO entra: veja `level_panels`.

    A ORDEM DAS CHAVES e a de `62c7703` (`id`, `titulo`, `tipo`, `sql`, `visual`), com `mensagens` por
    ultimo e, dentro de `visual`, a legenda DEPOIS das chaves de eixo. Ela entra no JSON do cofre.
    """
    painel = {"id": painel_id, "titulo": mensagens.render(titulo, mensagens.IDIOMA_PADRAO),
              "tipo": tipo, "sql": sql}
    irmao = {"titulo": titulo}
    chaves = dict(visual or {})
    if legenda is not None:
        chaves["legenda"] = mensagens.render(legenda, mensagens.IDIOMA_PADRAO)
        irmao["legenda"] = legenda
    if chaves:
        painel["visual"] = chaves
    painel["mensagens"] = irmao
    return painel


def _painel_inline_de_nivel(titulo: dict, tipo: str, sql: str) -> dict:
    """O painel de apoio que `level_reading` poe DENTRO de uma conclusao de correlacao.

    Ele nao tem `id` aqui: quem o numera e `insights._item`, que o prefixa com `f_<digesto>_<n>`. Por
    isso ele nao passa por `_painel_de_nivel`, que monta o `id`.

    A ORDEM DAS CHAVES e a de `62c7703` (`titulo`, `tipo`, `sql`), com `mensagens` por ultimo.
    """
    return {"titulo": mensagens.render(titulo, mensagens.IDIOMA_PADRAO), "tipo": tipo, "sql": sql,
            "mensagens": {"titulo": titulo}}


def level_panels(profile: dict, nivel: dict, labels: dict[str, str] | None = None,
                 idioma: str = mensagens.IDIOMA_PADRAO) -> list[dict]:
    """Painel inicial da base por campo comum: cobertura, relacoes entre fontes, ranking e UF.

    O `idioma` ENTROU NA PR D DO PASSO 7, e ele e desta PR e nao de uma anterior: a PR A2 deu idioma a
    `level_labels`, nao a esta. O CONSUMIDOR DELE E UM SO, e esta dito para ninguem procurar outro:
    as DUAS chamadas a `level_labels` daqui -- a do SQL de cruzamento e a do de controle por UF --, que
    montam o nome legivel das colunas que viram ALIAS da consulta. A contagem e re-medida por
    `tests/test_texto_de_painel_por_idioma.py::test_level_panels_recebe_idioma`, que deriva as chamadas
    por `ast` e afirma que TODAS passam o idioma. Ate `62c7703` essas chamadas nao passavam idioma e
    caiam no portugues CALADO -- a mesma classe de defeito que o pino de `rotulos.IDIOMAS_COM_GRAMATICA`
    existe para fechar.

    O TEXTO GRAVADO DO PAINEL NAO DEPENDE DELE, e isso e a receita e nao um esquecimento: gravado e
    sempre portugues (`IDIOMA_PADRAO`), e quem renderiza por idioma e `service._readable`, na leitura.

    E O `col_*` DAQUI NAO RESOLVE ROTULO, de proposito: os titulos desta superficie carregam o NOME
    TECNICO da coluna (`escola_nota_media`), e quem o troca pelo rotulo e `relabel`, na leitura. Entao
    a renderizacao daqui NAO passa `rotulos`, e `col_*` cai no nome cru -- exatamente o que `62c7703`
    gravava.
    """
    name = snake_case(str(nivel.get("nome") or "chave"))
    words = name.replace("_", " ")
    sources = [snake_case(item.get("apelido") or "") for item in nivel.get("fontes") or []]
    columns = {c["nome"] for c in profile["detalhe_colunas"]}
    measures = choose_measures(profile, nivel)
    panels = [_painel_de_nivel("v_total", "indicador", f"SELECT count(*) AS valor FROM {VIEW_NAME}",
                               titulo=_m("painel.nivel.total.titulo", dado_campo=words),
                               legenda=_m("painel.nivel.total.legenda"))]
    coverage = " UNION ALL ".join(f"SELECT {_lit(source)} AS fonte, count({_q(source + '_registros')}) AS lugares, "
                                  f"round(100.0 * count({_q(source + '_registros')}) / count(*), 1) AS percentual FROM {VIEW_NAME}"
                                  for source in sources if f"{source}_registros" in columns)
    if coverage:
        panels.append(_painel_de_nivel(
            "v_cobertura", "barra", coverage,
            titulo=_m("painel.nivel.cobertura.titulo", dado_campo=words),
            legenda=_m("painel.nivel.cobertura.legenda"),
            visual={"y": "percentual", "rotulos": True, "sufixo": "%"}))
    cross = _cross_sql(measures, level_labels([c["nome"] for c in profile["detalhe_colunas"]], nivel,
                                              labels or {}, idioma))
    if cross:
        panels.append(_painel_de_nivel(
            "v_correlacao", "barra", cross,
            titulo=_m("painel.nivel.correlacao.titulo", dado_campo=words),
            # A LEGENDA E O LIMITE DA LEITURA, a mesma chave que a conclusao cita: duas chaves para a
            # mesma frase seriam duas traducoes a divergir.
            legenda=limite_de_pessoas(),
            visual={"y": "correlacao", "rotulos": True}))
    label = f"{name}_nome" if f"{name}_nome" in columns else name
    uf = f"{name}_uf" if f"{name}_uf" in columns else None
    within = _within_sql(measures, uf, level_labels([c["nome"] for c in profile["detalhe_colunas"]],
                                                    nivel, labels or {}, idioma)) if uf and cross else None
    if within:
        panels.append(_painel_de_nivel(
            "v_controle_uf", "tabela", within,
            titulo=_m("painel.nivel.controle_uf.titulo"),
            legenda=_m("painel.nivel.controle_uf.legenda")))
    if measures:
        first, origin = measures[0]
        shown = [label, *([uf] if uf else []), *[c for c, _s in measures[:4]]]
        # Medias arredondadas: refazer a base soma em outra ordem e muda so a ultima casa, o que o dossie veria como divergencia.
        shown_sql = [_q(c) if c in (label, uf) else f"round({_q(c)}::DOUBLE, 4) AS {_q(c)}" for c in shown]
        count = f"{origin}_registros"
        # Media de um lugar com 2 registros vai ao extremo por acaso: o ranking pede um minimo.
        minimum = f" AND {_q(count)} >= {MIN_RANK_RECORDS}" if count in columns and not first.endswith("_por_mil") else ""
        panels.append(_painel_de_nivel(
            "v_ranking", "tabela",
            f"SELECT {', '.join(shown_sql)} FROM {VIEW_NAME} WHERE {_q(first)} IS NOT NULL{minimum} ORDER BY {_q(first)} DESC, {_q(name)} LIMIT 15",
            titulo=_m("painel.nivel.ranking.titulo", cod_minimo="com" if minimum else "sem",
                      col_medida=first,
                      num_minimo=mensagens.numero(MIN_RANK_RECORDS, 0, milhar=False))))
        if uf:
            for index, (column, _s) in enumerate(measures[:2]):
                panels.append(_painel_de_nivel(
                    f"v_uf_{index}", "barra",
                    f"SELECT {_q(uf)}::VARCHAR AS categoria, round(median({_q(column)}), 2) AS mediana, count({_q(column)}) AS lugares FROM {VIEW_NAME} "
                    f"WHERE {_q(uf)} IS NOT NULL AND {_q(column)} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 30",
                    titulo=_m("painel.nivel.uf.titulo", col_medida=column, col_uf=uf)))
    return panels


def level_reading(con, profile: dict, nivel: dict) -> tuple[list[dict], list[dict]]:
    """Focos e conclusoes a partir das relacoes entre fontes. Compara lugares, nunca pessoas."""
    from .correlacao import strength
    from .insights import _group_difference, _item
    # A FORCA DA CORRELACAO JA TEM CHAVE: `negocio.forca.*`, com a tabela palavra -> codigo pinada nos
    # dois sentidos por `tests/test_catalogo_do_resumo.py`. Importar `_forca` e usar UMA fonte; montar
    # a chave aqui de novo seriam duas tabelas para a mesma escolha. O import e LOCAL, como os dois
    # acima: `negocio` nao importa `nivel`, e manter o import dentro do corpo mantem assim.
    from .negocio import _forca
    measures = choose_measures(profile, nivel)
    cross = _cross_sql(measures)
    rows = con.execute(cross).fetchall() if cross else []
    words = snake_case(str(nivel.get("nome") or "chave")).replace("_", " ")
    origin = dict(measures)
    uf_column = f"{snake_case(str(nivel.get('nome') or 'chave'))}_uf"
    uf_column = uf_column if any(c["nome"] == uf_column for c in profile["detalhe_colunas"]) else None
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
        number = _comma(rho)
        sentido = "juntas" if rho > 0 else "opostos"
        forca = _forca(strength(rho))
        lugares = mensagens.numero(count, 0, milhar=False)
        titulo = mensagens.especificacao("nivel.conclusao.titulo", dado_esquerda=left,
                                        dado_direita=right, cod_sentido=sentido)
        # O TEXTO DO FOCO CONTINUA GRAVADO EM PORTUGUES, sem irmao `mensagens`: o foco e do RELATORIO
        # COMPLETO (ele nao chega ao resumo -- medido no plano do passo 7) e a superficie dele esta
        # declarada fora deste passo. A chave existe mesmo assim porque a frase CITA o limite da
        # leitura, que deixou de ser constante de modulo; sem ela, a prosa voltaria para o sitio.
        why = mensagens.render(mensagens.especificacao(
            "nivel.foco.correlacao", num_lugares=lugares, dado_esquerda=left, dado_direita=right,
            cod_sentido=sentido, msg_forca=forca, num_rho=number,
            msg_limite=limite_de_pessoas()), mensagens.IDIOMA_PADRAO)
        sql = (f"WITH a AS (SELECT {_q(left)}::DOUBLE x, {_q(right)}::DOUBLE y FROM {VIEW_NAME} WHERE {_q(left)} IS NOT NULL AND {_q(right)} IS NOT NULL), "
               "f AS (SELECT x, y, ntile(10) OVER (ORDER BY x) AS d FROM a) SELECT round(avg(x), 2) AS faixa, round(avg(y), 2) AS media FROM f GROUP BY d ORDER BY d")
        focus.append(_item("correlacao", [left, right],
                           mensagens.render(titulo, mensagens.IDIOMA_PADRAO), why,
                           min(100, abs(rho) * 110),
                           [_painel_inline_de_nivel(
                               _m("painel.nivel.media_por_faixa.titulo", col_direita=right,
                                  col_esquerda=left), "linha", sql)]))
        if len(conclusions) < 3 and abs(rho) >= 0.3 and per_pair[sources] == 1:
            # AS SENTENCAS DO `o_que`, EM LISTA, juntadas por `lista.espaco`. Ate `0def2ee` elas eram
            # concatenadas com " " escrito no sitio, em tres pontos diferentes do corpo; a ORDEM
            # entregue era base, intervalo, dentro da UF, robustez, e e essa a ordem desta lista.
            partes = [mensagens.especificacao("nivel.o_que.base", num_lugares=lugares,
                                              msg_forca=forca, num_rho=number)]
            dentro = None
            if uf_column:
                try:
                    within = con.execute(_within_pair(left, right, uf_column, "")).fetchone()[2]
                except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
                    within = None
                dentro = dentro_da_uf(rho, within)
            interval = est.spearman_ci(rho, count)
            if interval:
                partes.append(mensagens.especificacao("nivel.o_que.intervalo",
                                                      num_de=_comma(interval[0]),
                                                      num_ate=_comma(interval[1])))
            if dentro is not None:
                partes.append(dentro)
            # Robustez: lugares com poucos registros tem medias e taxas instaveis, que podem criar ou esconder a relacao.
            names = {c["nome"] for c in profile["detalhe_colunas"]}
            counts = [f"{origin.get(side, '')}_registros" for side in (left, right)]
            counts = [c for c in counts if c in names]
            if counts:
                keep = " AND ".join(f"{_q(c)} >= {MIN_RANK_RECORDS}" for c in dict.fromkeys(counts))
                ranks = lambda column: f"rank() OVER (ORDER BY {column}) + (count(*) OVER (PARTITION BY {column}) - 1) / 2.0"
                try:
                    solid, places = con.execute(f"SELECT corr(r1, r2), count(*) FROM (SELECT {ranks('x')} AS r1, {ranks('y')} AS r2 FROM "
                                                f"(SELECT {_q(left)}::DOUBLE x, {_q(right)}::DOUBLE y FROM {VIEW_NAME} WHERE {_q(left)} IS NOT NULL AND {_q(right)} IS NOT NULL AND {keep}))").fetchone()
                except Exception:  # A mensagem do motor pode citar valores e nao e repassada.
                    solid, places = None, 0
                if solid is not None and places >= 30 and places < count:
                    partes.append(mensagens.especificacao(
                        "nivel.o_que.robustez",
                        num_lugares=mensagens.numero(places, 0, milhar=False),
                        num_minimo=mensagens.numero(MIN_RANK_RECORDS, 0, milhar=False),
                        num_solido=_comma(solid),
                        msg_veredito=mensagens.especificacao(
                            "nivel.robustez.mantem"
                            if abs(solid) >= abs(rho) * 0.6 and solid * rho > 0
                            else "nivel.robustez.enfraquece")))
            # O PAR (chave, args) DE CADA CAMPO, gravado como irmao `mensagens`, e o texto em
            # portugues ao lado -- o mesmo desenho de `negocio._finding`. O texto continua gravado de
            # proposito: analise criada antes desta versao nao tem o irmao, e `service._readable`
            # renderiza do irmao quando ele existe e usa o gravado quando nao existe.
            textos = {
                "titulo": titulo,
                "o_que": mensagens.juncao(partes, separador=CHAVE_DO_ESPACO),
                "por_que": mensagens.especificacao("nivel.conclusao.por_que", dado_campo=words),
                "acao": mensagens.especificacao("nivel.conclusao.acao"),
                "limite": limite_de_pessoas(),
            }
            # A ordem das chaves e a de `0def2ee` (`id`, os cinco campos, `impacto`, `painel`), com
            # `mensagens` por ultimo como em `negocio._finding`: ela entra no JSON gravado e no
            # `sha256` do dossie.
            conclusions.append({
                "id": f"nivel_{len(conclusions)}",
                "titulo": mensagens.render(textos["titulo"], mensagens.IDIOMA_PADRAO),
                "o_que": mensagens.render(textos["o_que"], mensagens.IDIOMA_PADRAO),
                "por_que": mensagens.render(textos["por_que"], mensagens.IDIOMA_PADRAO),
                "acao": mensagens.render(textos["acao"], mensagens.IDIOMA_PADRAO),
                "impacto": round(min(100, abs(rho) * 100)), "painel": "v_correlacao",
                "limite": mensagens.render(textos["limite"], mensagens.IDIOMA_PADRAO),
                "mensagens": textos})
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

__all__ = ["NORMALIZERS", "aviso_de_tamanho", "choose_measures", "is_level", "key_sql", "level_labels",
           "level_panels", "level_reading", "limite_de_pessoas", "open_level", "preview_level",
           "size_note"]
