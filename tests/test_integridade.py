"""Integridade do pacote: o inicializador compilado detecta arquivo alterado, ausente, a mais e manifesto trocado.

Compila o SafeAnalytics.exe de verdade sobre um pacote falso, com o compilador C# do Windows.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
build_portable = pytest.importorskip("build_portable")

pytestmark = pytest.mark.skipif(not build_portable.CSC.exists(), reason="compilador C# do Windows ausente")


@pytest.fixture
def pacote(tmp_path):
    raiz = tmp_path / "Pacote com espaço"
    arquivos = {"python/pythonw.exe": b"exe falso", "python/python312._pth": b"python312.zip\n.\n..\\lib\n..\\app\n",
                "app/safe_analytics/app.py": b"print('ok')\n", "lib/duckdb/__init__.py": b"x = 1\n", "lib/duckdb/núcleo.pyd": b"\x00" * 64}
    for nome, conteudo in arquivos.items():
        caminho = raiz / "runtime" / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(conteudo)
    sha = build_portable.write_manifest(raiz / "runtime")
    build_portable.build_exe(raiz / "SafeAnalytics.exe", sha)
    return raiz


def _roda(raiz, *modo):
    return subprocess.run([str(raiz / "SafeAnalytics.exe"), *modo, "--silencioso"], timeout=60).returncode


def test_pacote_integro(pacote):
    assert _roda(pacote, "--conferir") == 0
    assert _roda(pacote, "--verificar") == 0


def test_programa_alterado(pacote):
    (pacote / "runtime/app/safe_analytics/app.py").write_bytes(b"print('xx')\n")  # mesmo tamanho
    assert _roda(pacote, "--conferir") == 5, "o codigo do programa e conferido pelo hash a cada abertura"


def test_biblioteca_com_mesmo_tamanho_so_na_verificacao_completa(pacote):
    (pacote / "runtime/lib/duckdb/__init__.py").write_bytes(b"x = 2\n")
    assert _roda(pacote, "--conferir") == 0, "nas bibliotecas a abertura confere so o tamanho"
    assert _roda(pacote, "--verificar") == 5


def test_arquivo_a_mais_ou_ausente(pacote):
    (pacote / "runtime/lib/sitecustomize.py").write_bytes(b"import os\n")
    assert _roda(pacote, "--conferir") == 5, "arquivo acrescentado e como se injeta codigo em Python"
    (pacote / "runtime/lib/sitecustomize.py").unlink()
    (pacote / "runtime/lib/duckdb/núcleo.pyd").unlink()
    assert _roda(pacote, "--conferir") == 5


def test_sentinela_da_interface_compilada():
    """O force-include do pyproject.toml exige src/safe_analytics/web no checkout limpo."""
    if not (ROOT / ".git").exists():
        pytest.skip("fora de um checkout git: nao da para conferir o rastreamento do .gitkeep")
    sentinela = "src/safe_analytics/web/.gitkeep"
    assert (ROOT / sentinela).exists(), "o npm run build limpa a pasta; o plugin do vite.config.js recria o .gitkeep"
    rastreado = subprocess.run(["git", "ls-files", "--error-unmatch", sentinela], cwd=ROOT, capture_output=True)
    assert rastreado.returncode == 0, "sem o .gitkeep comitado o pip install -e quebra em quem clona o repositorio"


def test_manifesto_trocado(pacote):
    manifesto = pacote / "runtime/manifesto.txt"
    manifesto.write_bytes(manifesto.read_bytes() + b"0" * 64 + b" 1 lib/extra.py\n")
    assert _roda(pacote, "--conferir") == 5, "o hash do manifesto esta gravado no exe"
