"""Inicia o programa sem instalar nada e sem deixar perfil de navegador na maquina."""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from .server import create_app
from .service import Service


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
    ])


def run(workspace: str, open_window: bool = True) -> int:
    service = Service(workspace)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    token = secrets.token_urlsafe(32)
    holder: dict[str, uvicorn.Server] = {}

    def stop() -> None:
        threading.Timer(0.3, lambda: setattr(holder["server"], "should_exit", True)).start()

    app = create_app(service, token, port, stop)
    config = uvicorn.Config(app, log_level="warning", access_log=False, server_header=False, date_header=False)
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
