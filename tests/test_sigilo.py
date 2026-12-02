"""Prova de sigilo: a jornada inteira roda com a rede bloqueada e nada tenta sair do computador.

Qualquer tentativa de conexao fora do proprio computador (127.0.0.1) faz o teste falhar e mostra o destino.
Cobre analise, perguntas, relatorios, resumo, dossie, exportacoes e o cruzamento por campo comum.
"""

import re
import socket
from pathlib import Path

import pytest

from safe_analytics.service import Service
from safe_analytics.vault import Vault
from test_aprofundamento import COLUNAS, vendas
from test_negocio import grava
from test_nivel import _modelo, fontes  # noqa: F401  (fontes e fixture)

LOCAL = {"127.0.0.1", "::1", "localhost", "0.0.0.0"}


@pytest.fixture
def sem_rede(monkeypatch):
    """Bloqueia toda conexao que nao seja local e registra quem tentou."""
    tentativas = []

    def destino(address):
        return address[0] if isinstance(address, tuple) else str(address)

    def recusa(host):
        tentativas.append(host)
        raise OSError(f"Rede bloqueada no teste de sigilo: {host}")

    original_connect, original_connect_ex = socket.socket.connect, socket.socket.connect_ex
    original_getaddrinfo = socket.getaddrinfo

    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and destino(address) not in LOCAL:
            recusa(destino(address))
        return original_connect(self, address)

    def connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and destino(address) not in LOCAL:
            recusa(destino(address))
        return original_connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if host not in LOCAL and host is not None:
            recusa(host)
        return original_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    yield tentativas
    assert tentativas == [], f"o programa tentou sair do computador: {tentativas}"


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.vault = Vault.create(service.workspace, "frase-de-teste-123")
    service.save_identity({"analista": "Analista", "empresa": "Empresa"})
    yield service
    service.shutdown()


def test_bloqueio_funciona(sem_rede):
    """Garante que o bloqueio pega uma conexao de verdade, para o teste abaixo nao passar por engano."""
    with pytest.raises(OSError):
        socket.create_connection(("example.invalid", 80), timeout=1)
    assert sem_rede == ["example.invalid"]
    sem_rede.clear()


def test_jornada_completa_sem_rede(tmp_path, servico, sem_rede):
    saida = tmp_path / "saida"
    saida.mkdir()
    caminho = grava(tmp_path / "v.csv", COLUNAS, vendas())
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {"customer_unique_id": "pseudonimizar"}, objetivo="Por que a nota caiu?")
    perguntas = servico.questions(doc["id"])
    if perguntas.get("sugestoes"):
        servico.ask(doc["id"], perguntas["sugestoes"][0]["spec"])
    arquivos = []
    for formato in ("pdf", "docx"):
        arquivos.append(servico.build_report(doc["id"], formato, str(saida), f"rel_{formato}", confirmado=True))
        arquivos.append(servico.build_report(doc["id"], formato, str(saida), f"resumo_{formato}", confirmado=True, resumo=True))
    servico.generate_dossier(doc["id"])
    arquivos.append(servico.export_dossier(doc["id"], "pdf", str(saida), "dossie", confirmado=True))
    arquivos.append(servico.export_base(doc["id"], "parquet", str(saida), "base", confirmado=True))
    arquivos.append(servico.export_dashboard(doc["id"], "html", str(saida), "painel", confirmado=True))
    arquivos.append(servico.export_dashboard(doc["id"], "powerbi", str(saida), "powerbi", confirmado=True))
    servico.refresh(doc["id"])
    assert len(list(saida.iterdir())) >= len(arquivos)


def test_cruzamento_por_campo_comum_sem_rede(servico, fontes, sem_rede):  # noqa: F811
    tabelas, nivel = _modelo(fontes)
    servico.level_preview(tabelas, nivel)
    doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
    servico.generate_dossier(doc["id"])


# Enderecos que so aparecem como nome de padrao (namespace) dentro das bibliotecas, nunca como destino.
NAMESPACES = re.compile(r"https?://(www\.w3\.org|ns\.adobe\.com|purl\.org|schemas\.(openxmlformats|microsoft)\.com|xmlns\.com|www\.inkscape\.org)[^\s\"'<>)]*")


def _externos(texto: str) -> set[str]:
    """Pedidos que o navegador faria para fora: script, estilo, imagem, fonte, fetch ou import."""
    achados = set()
    for padrao in (r"""<(?:script|link|img|iframe|source|video|audio)[^>]+(?:src|href)\s*=\s*["']?(https?:)?//""",
                   r"""@import\s+(?:url\()?["']?(?:https?:)?//""", r"""url\(\s*["']?(?:https?:)?//""",
                   r"""fetch\(\s*["'`]https?://""", r"""new\s+WebSocket\(\s*["'`]wss?://""", r"""navigator\.sendBeacon"""):
        for achado in re.finditer(padrao, texto, re.IGNORECASE):
            achados.add(texto[achado.start(): achado.end() + 60])
    return achados


def test_interface_e_painel_exportado_nao_carregam_nada_de_fora(tmp_path, servico):
    raiz = Path(__file__).resolve().parents[1] / "src" / "safe_analytics"
    arquivos = [p for pasta in ("web", "web_painel") for p in (raiz / pasta).rglob("*") if p.suffix in {".html", ".js", ".css"}]
    assert arquivos, "compile a interface antes (npm run build)"
    problemas = {str(p.name): _externos(p.read_text(encoding="utf-8", errors="ignore")) for p in arquivos}
    assert not {k: v for k, v in problemas.items() if v}, problemas
    # O painel exportado tambem e autocontido.
    caminho = grava(tmp_path / "v.csv", COLUNAS, vendas(meses=6, por_mes=40))
    doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {})
    saida = tmp_path / "saida"
    saida.mkdir()
    servico.export_dashboard(doc["id"], "html", str(saida), "painel", confirmado=True)
    html = next(saida.glob("*.html")).read_text(encoding="utf-8")
    assert not _externos(html)
    assert "default-src 'none'" in html, "a politica do painel exportado proibe conexoes"
