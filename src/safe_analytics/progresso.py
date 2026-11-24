"""Progresso das tarefas longas, para a tela mostrar que o programa continua trabalhando.

Guarda so percentual e nome da etapa. Nunca guarda nomes de colunas nem valores.
"""

from __future__ import annotations

import contextlib
import contextvars
import re
import threading
import time

TOKEN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
KEEP_SECONDS = 120
_current: contextvars.ContextVar[str | None] = contextvars.ContextVar("progresso", default=None)
_range: contextvars.ContextVar[tuple[float, float]] = contextvars.ContextVar("faixa", default=(0.0, 100.0))
_states: dict[str, dict] = {}
_lock = threading.Lock()


def begin(token: str | None) -> contextvars.Token | None:
    if not token or not TOKEN.match(token):
        return None
    with _lock:
        _clean()
        _states[token] = {"percentual": 0, "etapa": "Iniciando", "concluido": False, "atualizado": time.monotonic()}
    return _current.set(token)


def end(handle: contextvars.Token | None) -> None:
    if handle is None:
        return
    token = _current.get()
    with _lock:
        if token in _states:
            _states[token].update(percentual=100, etapa="Concluído", concluido=True, atualizado=time.monotonic())
    _current.reset(handle)


@contextlib.contextmanager
def scope(start: float, end_: float):
    """Faz uma tarefa interna ocupar so uma faixa da barra, como 0 a 30% do total."""
    outer_start, outer_end = _range.get()
    width = (outer_end - outer_start) / 100
    handle = _range.set((outer_start + start * width, outer_start + end_ * width))
    try:
        yield
    finally:
        _range.reset(handle)


def step(percent: float, stage: str | None = None) -> None:
    """Avanca sem nunca voltar, para a barra nao recuar entre etapas."""
    token = _current.get()
    if not token:
        return
    low, high = _range.get()
    percent = low + (high - low) * percent / 100
    with _lock:
        state = _states.get(token)
        if state is None:
            return
        state["percentual"] = max(state["percentual"], min(99, int(percent)))
        if stage:
            state["etapa"] = stage
        state["atualizado"] = time.monotonic()


def part(start: float, end_: float, done: int, total: int, stage: str | None = None) -> None:
    step(start + (end_ - start) * (done / total if total else 1), stage)


def read(token: str) -> dict:
    with _lock:
        state = _states.get(token)
        return {key: state[key] for key in ("percentual", "etapa", "concluido")} if state else {"percentual": 0, "etapa": "Aguardando", "concluido": False}


def _clean() -> None:
    limit = time.monotonic() - KEEP_SECONDS
    for token in [key for key, state in _states.items() if state["atualizado"] < limit]:
        del _states[token]
