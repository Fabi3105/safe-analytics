"""O wheel leva a interface compilada sem caminho duplicado.

O force-include fazia src/safe_analytics/web entrar duas vezes quando havia arquivo rastreado
dentro da pasta, e o pip abortava com 'A second file is being added to the wheel archive at the
same path'. A opcao artifacts inclui cada arquivo uma vez e nao exige que a pasta exista no
checkout limpo.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_wheel_inclui_a_interface_sem_duplicar():
    with (ROOT / "pyproject.toml").open("rb") as handle:
        wheel = tomllib.load(handle)["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert "force-include" not in wheel, "o force-include duplica a interface no wheel; use artifacts"
    assert "src/safe_analytics/web/**" in wheel["artifacts"]
    assert wheel["packages"] == ["src/safe_analytics"]
