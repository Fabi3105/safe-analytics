"""Mapas do Brasil por estado ou municipio, com a malha do IBGE embutida no pacote.

A malha vem de scripts/preparar_malhas.py e fica em malhas/malhas.json.gz. Nada e baixado durante o uso.
O reconhecimento e espelhado em frontend/src/chartRules.js (mapLevel), e tests/test_mapas.py confere os dois.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

MESH_FILE = Path(__file__).parent / "malhas" / "malhas.json.gz"
MIN_AREAS = 5
MIN_SHARE = 0.9
UF_CODES = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17", "MA": "21", "PI": "22", "CE": "23", "RN": "24",
    "PB": "25", "PE": "26", "AL": "27", "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41", "SC": "42",
    "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}
UF_NAMES = {
    "rondonia": "11", "acre": "12", "amazonas": "13", "roraima": "14", "para": "15", "amapa": "16", "tocantins": "17", "maranhao": "21",
    "piaui": "22", "ceara": "23", "rio grande do norte": "24", "paraiba": "25", "pernambuco": "26", "alagoas": "27", "sergipe": "28",
    "bahia": "29", "minas gerais": "31", "espirito santo": "32", "rio de janeiro": "33", "sao paulo": "35", "parana": "41",
    "santa catarina": "42", "rio grande do sul": "43", "mato grosso do sul": "50", "mato grosso": "51", "goias": "52", "distrito federal": "53",
}
UF_SIGLAS = {code: sigla for sigla, code in UF_CODES.items()}
CODE_PATTERN = re.compile(r"^\d{6,7}$")
# Codigo numerico de UF (11 a 53) so vale quando o nome da coluna diz que e UF: 11 a 53 tambem podem ser idades.
UF_COLUMN = re.compile(r"(^|_)(uf|estado|cod_?uf|co_?uf|sg_?uf|sigla_?uf|unidade_?federativa)(_|$)", re.IGNORECASE)


def _plain(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().split())


@lru_cache(maxsize=1)
def mesh() -> dict:
    return json.loads(gzip.decompress(MESH_FILE.read_bytes()))


@lru_cache(maxsize=1)
def municipality_codes() -> dict[str, str]:
    """Codigo de 7 digitos e o de 6 (sem o digito verificador) apontam para o mesmo municipio."""
    codes = {}
    for code in mesh()["municipio"]:
        codes[code] = code
        codes[code[:6]] = code
    return codes


def uf_code(label, numeric: bool = False) -> str | None:
    if numeric and not isinstance(label, bool) and isinstance(label, (int, float, str)):
        text = str(label).strip()
        text = text[:-2] if text.endswith(".0") else text
        if text in UF_SIGLAS:
            return text
    if not isinstance(label, str):
        return None
    text = label.strip()
    return UF_CODES.get(text.upper()) or UF_NAMES.get(_plain(text))


def municipality_code(label) -> str | None:
    if isinstance(label, bool) or not isinstance(label, (int, str)):
        return None
    text = str(label).strip()
    return municipality_codes().get(text) if CODE_PATTERN.match(text) else None


def map_level(labels: list, name: str | None = None) -> str | None:
    """Estado ou municipio: ao menos 5 areas diferentes e 90% dos rotulos reconhecidos (o resto fica fora do mapa, como o exterior)."""
    values = [label for label in labels if label is not None and label != ""]
    numeric = bool(name and UF_COLUMN.search(str(name)))
    for level, recognize in (("uf", lambda label: uf_code(label, numeric)), ("municipio", municipality_code)):
        codes = [code for code in map(recognize, values) if code]
        if len(set(codes)) >= MIN_AREAS and len(codes) >= MIN_SHARE * len(values):
            return level
    return None


def outside(labels: list, level: str) -> int:
    """Quantos rotulos nao entram no mapa."""
    return sum(1 for label in labels if not area_code(label, level))


def area_code(label, level: str) -> str | None:
    # Com o nivel ja decidido, o codigo numerico de UF pode ser lido sem ambiguidade.
    return uf_code(label, True) if level == "uf" else municipality_code(label)


def rings(encoded: list[int], scale: int) -> list[tuple[float, float]]:
    points, x, y = [], 0, 0
    for index in range(0, len(encoded), 2):
        if index == 0:
            x, y = encoded[0], encoded[1]
        else:
            x, y = x + encoded[index], y + encoded[index + 1]
        points.append((x / scale, y / scale))
    return points


def states_of(level: str, labels: list) -> set[str]:
    """Estados que aparecem nos dados (para municipios, os dois primeiros digitos do codigo)."""
    if level == "uf":
        return set(UF_SIGLAS)
    return {code[:2] for code in (municipality_code(label) for label in labels) if code}


def subset(level: str, states: set[str]) -> dict:
    """Parte da malha que o mapa precisa, ainda compacta: todos os estados ou os municipios dos estados pedidos."""
    data = mesh()
    if level == "uf":
        areas = data["uf"]
        names = {code: UF_SIGLAS.get(code, code) for code in areas}
    else:
        areas = {code: area for code, area in data["municipio"].items() if code[:2] in states}
        names = {code: data.get("nomes", {}).get(code, code) for code in areas}
    return {"escala": data["escala"], "nivel": level, "areas": areas, "nomes": names}


def shapes(level: str, states: set[str]) -> dict[str, list[list[list[tuple[float, float]]]]]:
    """Contornos das areas a desenhar. Municipios: so os estados que aparecem nos dados, para o mapa enquadrar a regiao."""
    part = subset(level, states)
    return {code: [[rings(ring, part["escala"]) for ring in polygon] for polygon in area] for code, area in part["areas"].items()}
