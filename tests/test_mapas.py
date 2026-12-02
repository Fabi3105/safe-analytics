"""Mapa por estado ou municipio com a malha do IBGE embutida, sem nenhuma chamada externa."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from safe_analytics import mapas
from safe_analytics.analysis import compatible_charts
from safe_analytics.exportacao import meshes
from safe_analytics.server import create_app
from safe_analytics.service import Service

ROOT = Path(__file__).resolve().parents[1]
SOMA = "SELECT a, sum(v) FROM dados GROUP BY 1"
ROTULOS = {
    "siglas": ["SP", "rj", " MG ", "BA", "RS"],
    "nomes": ["São Paulo", "PARANÁ", "goias", "Pará", "Distrito  Federal"],
    "repetidos": ["SP", "SP", "RJ", "RJ", "MG"],
    "misturados": ["SP", "RJ", "MG", "BA", 3550308],
    "municipios": [3550308, 3304557, 3106200, 4106902, 5300108],
    "seis_digitos": ["355030", "330455", "310620", "410690", "530010"],
    "inexistentes": [1000001, 1000002, 1000003, 1000004, 1000005],
    "vazios": ["SP", "RJ", "MG", "BA", None, ""],
    "booleanos": [True, False, True, False, True],
    "com_exterior": ["SP", "RJ", "MG", "BA", "RS", "PR", "SC", "GO", "DF", "ZZ"],
    "exterior_demais": ["SP", "RJ", "MG", "BA", "RS", "ZZ"],
}


def test_malha_completa_e_codigos():
    malha = mapas.mesh()
    assert len(malha["uf"]) == 27 and len(malha["municipio"]) == 5570 and len(malha["nomes"]) == 5570
    assert set(malha["uf"]) == set(mapas.UF_CODES.values())
    assert mapas.municipality_code("355030") == "3550308"
    assert mapas.subset("municipio", {"53"})["nomes"] == {"5300108": "Brasília - DF"}


def test_nivel_do_mapa():
    esperado = {"siglas": "uf", "nomes": "uf", "repetidos": None, "misturados": None, "municipios": "municipio",
                "seis_digitos": "municipio", "inexistentes": None, "vazios": None, "booleanos": None,
                "com_exterior": "uf", "exterior_demais": None}
    assert {nome: mapas.map_level(rotulos) for nome, rotulos in ROTULOS.items()} == esperado


def test_contornos_decodificados_ficam_no_brasil():
    contornos = mapas.shapes("uf", set())
    pontos = [ponto for area in contornos.values() for poligono in area for anel in poligono for ponto in anel]
    assert all(-74.1 <= lon <= -28.8 and -33.8 <= lat <= 5.3 for lon, lat in pontos)
    so_sp = mapas.shapes("municipio", {"35"})
    assert len(so_sp) == 645 and all(codigo.startswith("35") for codigo in so_sp)


def test_mapa_e_oferecido_so_quando_cabe():
    def opcoes(rotulos):
        return compatible_charts({"tipo": "barra", "sql": SOMA}, {"colunas": ["area", "t"], "linhas": [[r, i + 1] for i, r in enumerate(rotulos)]})
    assert opcoes(ROTULOS["siglas"])[-2:] == ["mapa", "tabela"]
    assert opcoes(ROTULOS["municipios"]) == ["barra", "coluna", "mapa", "tabela"], "codigo de municipio nao e faixa numerica"
    assert "mapa" not in opcoes(ROTULOS["siglas"][:4])
    assert "mapa" not in opcoes(ROTULOS["inexistentes"])
    assert mapas.outside(ROTULOS["com_exterior"], "uf") == 1
    codigos = [{"colunas": [nome, "t"], "linhas": [[c, 1] for c in (35, 33, 31, 29, 43)]} for nome in ("sg_uf", "idade")]
    assert "mapa" in compatible_charts({"tipo": "barra", "sql": SOMA}, codigos[0]), "codigo numerico de UF com nome de UF"
    assert "mapa" not in compatible_charts({"tipo": "barra", "sql": SOMA}, codigos[1]), "idades de 11 a 53 nao viram estados"


@pytest.mark.skipif(shutil.which("node") is None, reason="node indisponivel")
def test_tela_reconhece_igual_ao_servidor(tmp_path):
    modulo = (ROOT / "frontend/src/mapas.js").as_uri()
    script = tmp_path / "m.mjs"
    script.write_text(f'import {{ mapLevel, areaCode }} from "{modulo}";\nconst c = JSON.parse(process.argv[2]);\n'
                      'console.log(JSON.stringify(Object.fromEntries(Object.entries(c).map(([k, r]) => { const n = mapLevel(r); '
                      'return [k, [n, n ? r.map((x) => areaCode(x, n)) : null]]; }))));', encoding="utf-8")
    saida = json.loads(subprocess.run(["node", str(script), json.dumps(ROTULOS)], capture_output=True, text=True, check=True).stdout)
    esperado = {}
    for nome, rotulos in ROTULOS.items():
        nivel = mapas.map_level(rotulos)
        esperado[nome] = [nivel, [mapas.area_code(r, nivel) for r in rotulos] if nivel else None]
    assert saida == esperado


def test_lista_de_municipios_da_tela_bate_com_a_malha():
    texto = (ROOT / "frontend/src/municipios.js").read_text(encoding="utf-8")
    codigos = texto.split('"')[1].split(",")
    assert codigos == sorted(mapas.mesh()["municipio"])


def test_servidor_entrega_so_a_parte_pedida(tmp_path):
    service = Service(tmp_path / "workspace")
    cliente = TestClient(create_app(service, "token", 1), headers={"origin": "http://testserver"})
    assert cliente.get("/api/malha?nivel=uf").status_code == 401, "exige a sessao como o resto da API"
    cliente.get("/entrar?t=token", follow_redirects=False)
    estados = cliente.get("/api/malha?nivel=uf").json()
    assert estados["nivel"] == "uf" and len(estados["areas"]) == 27 and estados["nomes"]["35"] == "SP"
    rio = cliente.get("/api/malha?nivel=municipio&ufs=33,xx").json()
    assert len(rio["areas"]) == 92 and rio["nomes"]["3304557"] == "Rio de Janeiro - RJ"
    assert cliente.get("/api/malha?nivel=municipio").status_code == 400
    assert cliente.get("/api/malha?nivel=pais").status_code == 400
    service.shutdown()


def test_painel_exportado_leva_so_a_malha_dos_mapas():
    linhas = [[c, i + 1] for i, c in enumerate([3304557, 3301702, 3303302, 3303500, 3300456])]
    doc = {"paineis": [{"id": "a", "tipo": "mapa", "sql": SOMA}, {"id": "b", "tipo": "barra", "sql": SOMA}],
           "resultado": {"paineis": {"a": {"colunas": ["municipio", "t"], "linhas": linhas}, "b": {"colunas": ["uf", "t"], "linhas": [[u, 1] for u in ROTULOS["siglas"]]}}}}
    malhas = meshes(doc)
    assert list(malhas) == ["municipio"] and {c[:2] for c in malhas["municipio"]["areas"]} == {"33"}
    doc["paineis"][0]["tipo"] = "barra"
    assert meshes(doc) == {}
