"""Compacta as malhas do IBGE (estados e municipios) para o mapa do programa.

Uso:  .venv\\Scripts\\python.exe scripts\\preparar_malhas.py [pasta das malhas] [csv de populacao do IBGE]

Os dois argumentos sao PASTAS LOCAIS de quem roda, e por isso nao aparecem escritas aqui: a
primeira e a pasta das malhas do IBGE (API de malhas v3, qualidade minima) e a segunda e o csv da
tabela de populacao do IBGE, de onde saem os nomes dos municipios. Sem argumento, as duas saem de
`SAFE_ANALYTICS_DADOS` (ver `scripts/pastas_locais.py`); sem a variavel, o script PARA com a
mensagem dizendo o que passar. Caminho absoluto de maquina nao entra num repositorio que vai a
publico, e estas linhas carregavam dois desde a 0.18.0.
As coordenadas ficam com 3 casas decimais (cerca de 100 m), em inteiros com diferenca entre pontos
seguidos, e o arquivo vai comprimido. O programa le o resultado sem nenhuma chamada externa.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

from pastas_locais import PastaNaoInformada, dentro_da_raiz

ROOT = Path(__file__).resolve().parents[1]
SCALE = 1000
TARGET = ROOT / "src/safe_analytics/malhas/malhas.json.gz"
CODES_JS = ROOT / "frontend/src/municipios.js"


def ring(points: list) -> list[int]:
    """Anel como inteiros: o primeiro ponto inteiro e os demais como diferenca do anterior. Pontos repetidos saem."""
    out, last = [], None
    for lon, lat in points:
        point = (round(lon * SCALE), round(lat * SCALE))
        if point == last:
            continue
        out += [point[0], point[1]] if last is None else [point[0] - last[0], point[1] - last[1]]
        last = point
    return out


def compact(path: Path) -> dict[str, list]:
    data = json.loads(path.read_text(encoding="utf-8"))
    areas = {}
    for feature in data["features"]:
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        # Cada area: lista de poligonos; cada poligono: lista de aneis (o primeiro e o contorno, os demais sao buracos).
        areas[str(feature["properties"]["codarea"])] = [[ring(r) for r in polygon if len(r) >= 4] for polygon in polygons]
    return areas


def names(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["codigo_ibge"]: f"{row['municipio']} - {row['uf']}" for row in csv.DictReader(handle, delimiter=";")}


# As duas pastas que este script le, por nome, DENTRO da raiz dos dados locais. O nome da pasta e
# descritivo e nao e caminho de maquina; a raiz vem de argumento ou da variavel de ambiente.
PASTA_DAS_MALHAS = "13_Malhas_Territoriais__IBGE"
PASTA_DA_POPULACAO = "11_Populacao_Municipios__IBGE"
CSV_DA_POPULACAO = "populacao_municipios.csv"


def main() -> int:
    try:
        folder = dentro_da_raiz(PASTA_DAS_MALHAS, sys.argv[1] if len(sys.argv) > 1 else None)
        population = (Path(sys.argv[2]) if len(sys.argv) > 2
                      else dentro_da_raiz(PASTA_DA_POPULACAO) / CSV_DA_POPULACAO)
    except PastaNaoInformada as erro:
        print(f"preparar_malhas: {erro}", file=sys.stderr)
        print("Uso:  preparar_malhas.py [pasta das malhas] [csv de populacao do IBGE]", file=sys.stderr)
        return 2
    result = {"escala": SCALE, "fonte": "IBGE, API de malhas v3, qualidade minima", "uf": compact(folder / "brasil_UF.json"),
              "municipio": compact(folder / "brasil_municipio.json")}
    known = names(population)
    result["nomes"] = {code: known[code] for code in result["municipio"] if code in known}
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(result, separators=(",", ":")).encode("utf-8")
    TARGET.write_bytes(gzip.compress(raw, 9, mtime=0))
    # A tela reconhece os mesmos codigos que o servidor, sem carregar a malha inteira.
    codes = ",".join(sorted(result["municipio"]))
    CODES_JS.write_text("/* Codigos IBGE dos municipios, gerado por scripts/preparar_malhas.py. Nao edite a mao. */\n"
                        f'export const MUNICIPIOS = "{codes}".split(",");\n', encoding="utf-8")
    print(f"estados: {len(result['uf'])} | municipios: {len(result['municipio'])} | nomes: {len(result['nomes'])} | {TARGET.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
