"""Inicia o programa sem instalar nada e sem deixar perfil de navegador na maquina."""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

# Sem janela de console (pythonw), stdout e stderr nao existem e o servidor falharia ao iniciar.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import uvicorn

from .server import create_app
from .service import Service

FIRST_CONTACT_SECONDS = 300
WINDOW_GONE_SECONDS = 90
SUSPEND_GAP_SECONDS = 30


def _find_browser() -> tuple[str, str] | None:
    roots = [os.environ.get(name) for name in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")]
    for relative, private in ((r"Microsoft\Edge\Application\msedge.exe", "--inprivate"), (r"Google\Chrome\Application\chrome.exe", "--incognito")):
        for root in filter(None, roots):
            candidate = Path(root) / relative
            if candidate.exists():
                return str(candidate), private
    return None


def _open_browser(url: str, profile: Path) -> subprocess.Popen | None:
    found = _find_browser()
    if found is None:
        webbrowser.open(url)
        return None
    executable, private = found
    return subprocess.Popen([
        executable, private, f"--user-data-dir={profile}", f"--app={url}", "--no-first-run",
        "--no-default-browser-check", "--disable-sync", "--disable-background-networking",
        "--disable-extensions", "--disk-cache-size=1", "--window-size=1440,920",
        "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    ])


class WindowWatch:
    """Encerra o programa quando a janela e fechada, pois sem console ele ficaria invisivel."""

    def __init__(self, ready_file: str | None):
        self.last = time.monotonic()
        self.contacted = False
        self.ready_file = ready_file

    def beat(self) -> None:
        self.last = time.monotonic()
        if not self.contacted:
            self.contacted = True
            if self.ready_file:
                Path(self.ready_file).touch()

    def run(self, server: uvicorn.Server) -> None:
        previous = time.monotonic()
        while not server.should_exit:
            time.sleep(5)
            now = time.monotonic()
            if now - previous > SUSPEND_GAP_SECONDS:  # o computador dormiu: da tempo de a janela voltar
                self.last = now
            previous = now
            limit = WINDOW_GONE_SECONDS if self.contacted else FIRST_CONTACT_SECONDS
            if now - self.last > limit:
                server.should_exit = True


def run(workspace: str, open_window: bool = True) -> int:
    service = Service(workspace)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    token = secrets.token_urlsafe(32)
    holder: dict[str, uvicorn.Server] = {}
    watch = WindowWatch(os.environ.get("SA_READY_FILE"))

    def stop() -> None:
        threading.Timer(0.3, lambda: setattr(holder["server"], "should_exit", True)).start()

    app = create_app(service, token, port, stop, watch.beat)
    config = uvicorn.Config(app, log_level="warning", access_log=False, server_header=False, date_header=False, log_config=None)
    server = uvicorn.Server(config)
    holder["server"] = server
    url = f"http://127.0.0.1:{port}/entrar?t={token}"
    profile = Path(tempfile.mkdtemp(prefix="safe-analytics-navegador-"))
    browser: list[subprocess.Popen | None] = [None]

    def launch() -> None:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        if open_window:
            browser[0] = _open_browser(url, profile)
            watch.last = time.monotonic()
            threading.Thread(target=watch.run, args=(server,), daemon=True).start()
        else:
            print(f"Endereço local: {url}", flush=True)

    threading.Thread(target=launch, daemon=True).start()
    try:
        server.run(sockets=[listener])
    finally:
        service.shutdown()
        if browser[0] is not None:
            browser[0].terminate()
            try:
                browser[0].wait(timeout=5)
            except subprocess.TimeoutExpired:
                browser[0].kill()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="safe-analytics-app")
    parser.add_argument("--workspace", default="workspace")
    parser.add_argument("--sem-janela", action="store_true")
    args = parser.parse_args()
    return run(args.workspace, not args.sem_janela)


if __name__ == "__main__":
    raise SystemExit(main())
