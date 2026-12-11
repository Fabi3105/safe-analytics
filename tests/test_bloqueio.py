"""Cofre que fecha sozinho por inatividade, bloqueio manual e espera depois de senhas erradas."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from safe_analytics.server import create_app
from safe_analytics.service import Service
from safe_analytics.vault import WrongPassword

FRASE = "frase-de-teste-123"


class RelogioDePasso:
    """Relogio monotonico de teste: cada leitura avanca um passo conhecido.

    time.monotonic() no Windows vem do GetTickCount64, de resolucao ~15,6 ms: duas
    leituras no mesmo tique devolvem o mesmo numero. Um teste que compara dois instantes
    gravados pelo programa reprovaria por isso, sem haver defeito. Com o passo garantido,
    o que o teste mede e so a regra: pedido de fundo nao conta como uso, pedido do
    analista conta. A trava protege o passo porque o agendador le o relogio noutra linha
    de execucao.
    """

    def __init__(self, passo: float = 0.5, inicio: float = 1000.0):
        self.passo = passo
        self._agora = inicio
        self._trava = threading.Lock()

    def __call__(self) -> float:
        with self._trava:
            self._agora += self.passo
            return self._agora


@pytest.fixture
def servico(tmp_path):
    service = Service(tmp_path / "workspace")
    service.unlock(FRASE)
    yield service
    service.shutdown()


def test_cofre_fecha_por_inatividade(servico):
    servico.save_identity({"analista": "Analista", "empresa": "Empresa"})
    assert servico.preferences()["bloqueio_minutos"] == 30
    assert not servico.lock_if_idle(time.monotonic() + 29 * 60)
    assert servico.lock_if_idle(time.monotonic() + 31 * 60)
    assert servico.vault is None and servico.locked_idle
    with pytest.raises(PermissionError):
        servico.identity()
    eventos = [e["evento"] for e in servico.audit._entries()]
    assert eventos[-1] == "cofre_bloqueado"
    servico.unlock(FRASE)
    assert not servico.locked_idle and servico.identity()["empresa"] == "Empresa"


def test_tempo_de_bloqueio_escolhido(servico):
    assert servico.save_preferences({"bloqueio_minutos": 5})["bloqueio_minutos"] == 5
    assert servico.preferences()["nivel"] == "analista", "mudar o tempo nao muda o nivel"
    assert servico.lock_if_idle(time.monotonic() + 6 * 60)
    with pytest.raises(PermissionError):
        servico.save_preferences({"bloqueio_minutos": 1})
    servico.unlock(FRASE)
    with pytest.raises(ValueError):
        servico.save_preferences({"bloqueio_minutos": 0})
    assert servico._lock_minutes == 5, "o tempo salvo volta ao abrir o cofre"


def test_espera_depois_de_senhas_erradas(servico):
    servico.lock_vault()
    for _ in range(5):
        with pytest.raises(WrongPassword):
            servico.unlock("senha-errada-qualquer")
    # A partir da 5a errada ha espera, ate para a senha certa.
    with pytest.raises(PermissionError, match="Aguarde"):
        servico.unlock(FRASE)
    servico._wait_until = 0.0
    with pytest.raises(WrongPassword):
        servico.unlock("senha-errada-qualquer")
    assert servico._wait_until - time.monotonic() > 25, "a espera dobra a cada nova tentativa errada"
    servico._wait_until = 0.0
    servico.unlock(FRASE)
    assert servico._failures == 0


def test_tela_volta_para_a_senha(tmp_path):
    service = Service(tmp_path / "pendrive" / "workspace", clock=RelogioDePasso())
    app = create_app(service, "token-unico", 1)
    cliente = TestClient(app, headers={"origin": "http://testserver"})
    try:
        cliente.get("/entrar", params={"t": "token-unico"})
        assert cliente.post("/api/desbloquear", json={"senha": FRASE}).status_code == 200
        antes = service._activity
        cliente.get("/api/presenca")
        cliente.get("/api/estado")
        assert service._activity == antes, "pedidos automaticos de fundo nao contam como uso"
        cliente.get("/api/preferencias")
        assert service._activity > antes, "pedido do analista conta como uso"
        assert cliente.post("/api/bloquear").status_code == 200
        estado = cliente.get("/api/estado").json()
        assert not estado["desbloqueado"] and not estado["bloqueado_por_inatividade"]
        assert cliente.get("/api/identificacao").status_code == 403
    finally:
        service.shutdown()
