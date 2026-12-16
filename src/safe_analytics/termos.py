"""Temas nos comentarios: o analista escolhe as palavras e a busca tolera erros de digitacao.

Sem IA. Cada palavra informada e comparada com as palavras dos comentarios pela distancia de
Levenshtein (quantas letras trocar, incluir ou apagar), depois de tirar acentos e maiusculas.
Palavras de ate 3 letras exigem igualdade, de 4 a 7 aceitam 1 diferenca e de 8 ou mais aceitam 2.
A primeira letra precisa ser igual: erros de digitacao raramente estao nela, e assim perfeito nao
vira defeito. Um asterisco no fim busca o comeco da palavra: atras* encontra atraso, atrasou e atrasado.
Varias palavras na mesma linha formam uma expressao: elas precisam aparecer juntas e nessa ordem.
"""

from __future__ import annotations

import re
import unicodedata

from .connectors import VIEW_NAME

MAX_THEMES = 20
MAX_WORDS = 30
MIN_WORD = 2
SHOWN_VARIANTS = 8
WORD = re.compile(r"^[a-z0-9]+\*?$")
CAPTION = "Comentários que citam cada tema. A busca ignora acentos e aceita pequenos erros de digitação."
VARIANTS_CAPTION = "Grafias encontradas para cada tema. Confira se nenhuma palavra foi incluída por engano."


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9* ]+", " ", plain)).strip()


def tolerance(size: int) -> int:
    return 0 if size <= 3 else 1 if size <= 7 else 2


def clean_terms(raw) -> list[dict]:
    """Valida os temas. Cada tema tem um nome e uma lista de palavras ou expressoes."""
    if not isinstance(raw, list):
        raise ValueError("Envie uma lista de temas.")
    if len(raw) > MAX_THEMES:
        raise ValueError(f"Use no máximo {MAX_THEMES} temas.")
    themes, names = [], set()
    for item in raw:
        name = str((item or {}).get("tema") or "").strip()[:60]
        words: list[str] = []
        for entry in (item or {}).get("palavras") or []:
            phrase = normalize(entry)
            parts = phrase.split()
            if not parts:
                continue
            if any(not WORD.match(part) or len(part.rstrip("*")) < MIN_WORD for part in parts):
                raise ValueError("Use palavras com 2 letras ou mais. O * só pode ficar no fim da palavra.")
            if phrase not in words:
                words.append(phrase)
        if not name or not words:
            raise ValueError("Cada tema precisa de um nome e de ao menos uma palavra.")
        if name.casefold() in names:
            raise ValueError("Há dois temas com o mesmo nome.")
        names.add(name.casefold())
        themes.append({"tema": name, "palavras": words[:MAX_WORDS]})
    return themes


def _lit(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _ctes(column: str, where: str, themes: list[dict], score: str | None) -> str:
    rows = []
    for theme in themes:
        for phrase_index, phrase in enumerate(theme["palavras"]):
            parts = phrase.split()
            for position, part in enumerate(parts):
                word = part.rstrip("*")
                rows.append(f"({_lit(theme['tema'])}, {phrase_index}, {position}, {_lit(word)}, {str(part.endswith('*')).upper()}, "
                            f"{tolerance(len(word))}, {len(parts)})")
    note = f", {score}::DOUBLE AS nota" if score else ""
    text = f"{column}::VARCHAR"
    return (f"c AS (SELECT row_number() OVER () AS rid, lower(strip_accents({text})) AS txt{note} FROM {VIEW_NAME} "
            f"WHERE {where} AND {column} IS NOT NULL AND length(trim({text})) > 0), "
            "s AS (SELECT rid, regexp_split_to_array(txt, '[^a-z0-9]+') AS arr FROM c), "
            "t AS (SELECT rid, unnest(arr) AS tok, generate_subscripts(arr, 1) AS idx FROM s), "
            f"w AS (SELECT * FROM (VALUES {', '.join(rows)}) v(tema, frase, pos, palavra, prefixo, limite, tamanho)), "
            f"d AS (SELECT DISTINCT tok FROM t WHERE length(tok) >= {MIN_WORD}), "
            # Compara cada palavra distinta uma vez so, e nao cada ocorrencia: fica rapido em bases grandes.
            "m AS (SELECT d.tok, w.tema, w.frase, w.pos, w.tamanho FROM d, w WHERE left(d.tok, 1) = left(w.palavra, 1) AND CASE WHEN w.prefixo "
            "THEN length(d.tok) >= length(w.palavra) AND levenshtein(left(d.tok, length(w.palavra)), w.palavra) <= w.limite "
            "ELSE abs(length(d.tok) - length(w.palavra)) <= w.limite AND levenshtein(d.tok, w.palavra) <= w.limite END), "
            # Numa expressao, cada palavra ocupa a posicao seguinte a anterior: o inicio (idx - pos) e o mesmo.
            "h AS (SELECT DISTINCT t.rid, t.idx - m.pos AS inicio, m.tema, m.frase, m.pos, m.tamanho, m.tok FROM t JOIN m ON t.tok = m.tok), "
            "f AS (SELECT rid, tema, frase, inicio, string_agg(tok, ' ' ORDER BY pos) AS achado FROM h GROUP BY 1, 2, 3, 4 HAVING count(DISTINCT pos) = max(tamanho)), "
            "r AS (SELECT DISTINCT rid, tema FROM f)")


def summary_sql(column: str, where: str, themes: list[dict], score: str | None = None) -> str | None:
    if not themes:
        return None
    average = ", round(avg(c.nota), 2) AS nota_media" if score else ""
    return (f"WITH {_ctes(column, where, themes, score)} "
            f"SELECT k.tema AS categoria, count(c.rid) AS registros, round(100.0 * count(c.rid) / nullif((SELECT count(*) FROM c), 0), 1) AS percentual{average} "
            "FROM (SELECT DISTINCT tema FROM w) k LEFT JOIN r ON r.tema = k.tema LEFT JOIN c ON c.rid = r.rid GROUP BY 1 ORDER BY 2 DESC, 1")


def variants_sql(column: str, where: str, themes: list[dict]) -> str | None:
    if not themes:
        return None
    return (f"WITH {_ctes(column, where, themes, None)}, "
            "v AS (SELECT tema, achado AS tok, count(DISTINCT rid) AS n FROM f GROUP BY 1, 2) "
            "SELECT tema, tok AS palavra_encontrada, n AS comentarios FROM "
            f"(SELECT *, row_number() OVER (PARTITION BY tema ORDER BY n DESC, tok) AS o FROM v) WHERE o <= {SHOWN_VARIANTS} ORDER BY tema, n DESC, tok")

# AS DUAS FORMAS DE CADA LEGENDA DE PAINEL, desde a PR D do passo 7: a constante continua
# congelada em portugues (ela e o texto GRAVADO de quem nao regenerar) e a CHAVE e de onde a
# renderizacao por idioma a tira. As duas sao conferidas uma contra a outra por igualdade em
# `tests/test_catalogo_do_resumo.py`.
CHAVE_DA_LEGENDA = "painel.termos.legenda"
CHAVE_DA_LEGENDA_DE_VARIANTES = "painel.termos_variantes.legenda"
