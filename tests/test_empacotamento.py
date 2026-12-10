"""O wheel leva a interface compilada sem caminho duplicado.

O force-include fazia src/safe_analytics/web entrar duas vezes quando havia arquivo rastreado
dentro da pasta, e o pip abortava com 'A second file is being added to the wheel archive at the
same path'. A opcao artifacts inclui cada arquivo uma vez e nao exige que a pasta exista no
checkout limpo.

Sao duas pastas geradas pelo npm run build: web, a tela, e web_painel, o visualizador que
exportacao.py embute no painel HTML. As duas precisam entrar; faltando web_painel, o wheel
instalado estoura FileNotFoundError ao exportar o painel.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_wheel_inclui_a_interface_sem_duplicar():
    with (ROOT / "pyproject.toml").open("rb") as handle:
        wheel = tomllib.load(handle)["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert "force-include" not in wheel, "o force-include duplica a interface no wheel; use artifacts"
    assert "src/safe_analytics/web/**" in wheel["artifacts"]
    assert "src/safe_analytics/web_painel/**" in wheel["artifacts"], "sem o painel compilado, exportar painel HTML quebra no wheel"
    assert wheel["packages"] == ["src/safe_analytics"]
