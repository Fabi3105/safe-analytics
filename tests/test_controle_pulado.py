"""Controle positivo, temporario: prova que o CI reprova quando um teste pula.

Este arquivo existe por um commit so. O passo "Reprovar se algum teste pulou" do
workflow precisa ser demonstrado vermelho antes de valer como trava; o commit
seguinte apaga este arquivo.
"""

from __future__ import annotations

import pytest


@pytest.mark.skip(reason="controle positivo da trava de teste pulado no CI")
def test_controle_pulado() -> None:
    assert True
