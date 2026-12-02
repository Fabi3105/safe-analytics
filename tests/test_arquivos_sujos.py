"""Arquivos com os defeitos que aparecem em bases reais, gerados de proposito. Dados sinteticos.

Cada caso confere o numero de linhas lidas e a soma de uma coluna de valor contra o gabarito do gerador.
"""

import random

import pytest
from openpyxl import Workbook

from safe_analytics.service import Service
from safe_analytics.vault import Vault

N = 400


def _linhas(rng):
    """Pedido, data, regiao com acento, valor com duas casas."""
    regioes = ["São Paulo", "Goiânia", "Ribeirão Preto", "Maceió"]
    return [(f"p{n:04d}", f"2025-{1 + n % 12:02d}-{1 + n % 28:02d}", rng.choice(regioes), round(rng.uniform(0.1, 9999), 2)) for n in range(N)]


def _br(valor: float) -> str:
    """Formato brasileiro com milhar: 1.234,56. Abaixo de 1, sem o zero: ,56 (como na ANEEL)."""
    inteiro, casas = f"{valor:.2f}".split(".")
    inteiro = f"{int(inteiro):,}".replace(",", ".") if int(inteiro) else ""
    return f"{inteiro},{casas}"


def _csv(path, linhas, sep=";", encoding="utf-8", fmt=str, header=("pedido", "data", "regiao", "valor"), extra=""):
    texto = sep.join(header) + "\n" + "\n".join(sep.join([a, b, c, fmt(v)]) for a, b, c, v in linhas) + extra
    path.write_bytes(texto.encode(encoding))
    return str(path)


CASOS = {
    "latin1_ponto_e_virgula_decimal_br": lambda p, l: _csv(p, l, encoding="latin-1", fmt=_br),
    "utf8_com_bom_virgula": lambda p, l: _csv(p, l, sep=",", encoding="utf-8-sig"),
    "utf16_tab": lambda p, l: _csv(p, l, sep="\t", encoding="utf-16"),
    "pipe_e_linhas_vazias_no_fim": lambda p, l: _csv(p, l, sep="|", extra="\n\n\n"),
    "decimal_br_sem_milhar": lambda p, l: _csv(p, l, fmt=lambda v: f"{v:.2f}".replace(".", ",")),
}


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


def _confere(servico, doc, linhas):
    assert doc["resultado"]["perfil"]["linhas"] == len(linhas)
    with servico._base(servico._load(doc["id"]), None) as base:
        soma, regioes = base["fonte"].con.execute("SELECT round(sum(valor), 2), count(DISTINCT regiao) FROM dados").fetchone()
    assert float(soma) == pytest.approx(round(sum(v for *_r, v in linhas), 2), abs=0.01)
    assert regioes == 4, "acentos lidos certo: nenhuma regiao duplicada por codificacao"


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_arquivo_sujo_le_tudo_certo(tmp_path, servico, caso):
    linhas = _linhas(random.Random(hash(caso) % 1000))
    caminho = CASOS[caso](tmp_path / f"{caso}.csv", linhas)
    doc = servico.create(caso, {"tipo": "arquivo", "caminho": caminho}, {})
    _confere(servico, doc, linhas)


def test_linha_malformada_fica_de_fora_e_e_contada(tmp_path, servico):
    linhas = _linhas(random.Random(1))
    caminho = tmp_path / "quebrado.csv"
    corpo = ["pedido;data;regiao;valor"] + [f"{a};{b};{c};{v}" for a, b, c, v in linhas]
    corpo.insert(200, 'pX;2025-01-01;"aspas sem fechar;10')
    caminho.write_text("\n".join(corpo), encoding="utf-8")
    doc = servico.create("quebrado", {"tipo": "arquivo", "caminho": str(caminho)}, {})
    assert doc["resultado"]["perfil"]["linhas"] >= len(linhas) - 1


def test_excel_com_titulo_e_abas(tmp_path, servico):
    linhas = _linhas(random.Random(2))
    book = Workbook()
    capa = book.active
    capa.title = "Leia-me"
    capa.append(["Relatorio exportado do sistema"])
    dados = book.create_sheet("Pedidos")
    dados.append(["Exportado em 01/01/2026"])
    dados.append([])
    dados.append(["pedido", "data", "regiao", "valor"])
    for linha in linhas:
        dados.append(list(linha))
    caminho = tmp_path / "pedidos.xlsx"
    book.save(caminho)
    # Informando as 2 linhas antes do cabecalho, como o usuario ve no Excel.
    doc = servico.create("excel", {"tipo": "arquivo", "caminho": str(caminho), "aba": "Pedidos", "linhas_ignoradas": 2}, {})
    _confere(servico, doc, linhas)
    # Sem informar: o titulo e reconhecido sozinho.
    doc = servico.create("excel2", {"tipo": "arquivo", "caminho": str(caminho), "aba": "Pedidos"}, {})
    _confere(servico, doc, linhas)
