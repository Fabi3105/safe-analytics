"""O sentinela que mantem src/safe_analytics/web no checkout limpo.

O force-include do pyproject.toml exige essa pasta, que e saida do build do frontend. Sem o
.gitkeep rastreado, o pip install -e do README quebra em quem clona o repositorio.
"""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SENTINELA = "src/safe_analytics/web/.gitkeep"


def test_sentinela_da_interface_compilada():
    if not (ROOT / ".git").exists():
        pytest.skip("fora de um checkout git: nao da para conferir o rastreamento do .gitkeep")
    assert (ROOT / SENTINELA).exists(), "o npm run build limpa a pasta; o plugin do vite.config.js recria o .gitkeep"
    rastreado = subprocess.run(["git", "ls-files", "--error-unmatch", SENTINELA], cwd=ROOT, capture_output=True)
    assert rastreado.returncode == 0, "sem o .gitkeep comitado o pip install -e quebra em quem clona o repositorio"
