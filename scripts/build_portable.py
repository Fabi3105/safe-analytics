"""Gera a pasta portatil do Safe Analytics para copiar em um drive externo."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tomllib
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_VERSION = "3.12.10"
PY_URL = f"https://www.python.org/ftp/python/{PY_VERSION}/python-{PY_VERSION}-embed-amd64.zip"
# Conferido contra o MD5 do python.org e a assinatura digital da Python Software Foundation.
PY_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
VC_RUNTIME = ["vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "concrt140.dll"]
PRUNE_DIRS = {"tests", "test", "__pycache__", "sample_data", "include"}

LAUNCHER = r"""@echo off
setlocal
title Safe Analytics
set "SA_ROOT=%~dp0"
set "SA_ROOT=%SA_ROOT:~0,-1%"
set "SA_TMP=%SA_ROOT%\runtime\tmp"
if exist "%SA_TMP%" rmdir /s /q "%SA_TMP%"
mkdir "%SA_TMP%" 2>nul
set "TEMP=%SA_TMP%"
set "TMP=%SA_TMP%"
set "HOME=%SA_TMP%"
set "USERPROFILE=%SA_TMP%"
set "MPLCONFIGDIR=%SA_ROOT%\runtime\graficos"
echo Safe Analytics em execucao. Nao feche esta janela nem remova o drive.
echo Para sair, use o botao Encerrar no programa.
"%SA_ROOT%\runtime\python\python.exe" -B -X utf8 -m safe_analytics.app --workspace "%SA_ROOT%\workspace"
set "SA_EXIT=%ERRORLEVEL%"
cd /d "%SA_ROOT%"
rmdir /s /q "%SA_TMP%" 2>nul
if not "%SA_EXIT%"=="0" (
  echo O programa terminou com erro. Nenhum dado foi exibido nesta janela.
  pause
)
endlocal
"""

README = """SAFE ANALYTICS - VERSAO PORTATIL

1. Copie esta pasta inteira para um drive em NTFS ou exFAT.
2. Abra "Abrir Safe Analytics.bat".
3. Crie ou digite a senha do cofre.
4. Para sair, clique em Encerrar e aguarde a janela fechar antes de remover o drive.

Resultados ficam cifrados em "workspace". Relatorios ficam em "exportados" e NAO sao cifrados.
A senha do cofre nao pode ser recuperada.
"""


def download(cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / Path(PY_URL).name
    if not target.exists():
        print("Baixando Python portatil...")
        with urllib.request.urlopen(PY_URL, timeout=120) as response, target.open("wb") as handle:
            shutil.copyfileobj(response, handle)
    if hashlib.sha256(target.read_bytes()).hexdigest() != PY_SHA256:
        target.unlink()
        raise SystemExit("Python baixado nao confere com o hash publicado.")
    return target


def dependencies() -> list[str]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["dependencies"]


def build(output: Path) -> None:
    if not (ROOT / "src/safe_analytics/web/index.html").exists():
        raise SystemExit("Compile a interface antes: npm run build em frontend.")
    if output.exists():
        if not (output / "runtime").exists():
            raise SystemExit("A pasta de saida existe e nao parece ser um pacote portatil.")
        if (output / "workspace").exists() or (output / "exportados").exists():
            raise SystemExit("A pasta de saida contem resultados. Escolha outra pasta.")
        shutil.rmtree(output)
    python_dir, lib_dir, app_dir = output / "runtime/python", output / "runtime/lib", output / "runtime/app"
    python_dir.mkdir(parents=True)
    with zipfile.ZipFile(download(ROOT / "build/cache")) as archive:
        archive.extractall(python_dir)
    system32 = Path(r"C:\Windows\System32")
    for name in VC_RUNTIME:
        if (system32 / name).exists() and not (python_dir / name).exists():
            shutil.copy2(system32 / name, python_dir / name)
    (python_dir / "python312._pth").write_text("python312.zip\n.\n..\\lib\n..\\app\n", encoding="utf-8")

    # Sem --platform porque nem todo driver publica wheel. A versao precisa ser a mesma do pacote.
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise SystemExit("Gere o pacote com Python 3.12 de 64 bits.")
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--target", str(lib_dir), *dependencies()], check=True)
    shutil.copytree(ROOT / "src/safe_analytics", app_dir / "safe_analytics", ignore=shutil.ignore_patterns("__pycache__", ".gitkeep"))
    for folder in sorted(lib_dir.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if folder.is_dir() and folder.name in PRUNE_DIRS and "numpy" not in folder.parts:
            shutil.rmtree(folder, ignore_errors=True)
    subprocess.run([
        str(python_dir / "python.exe"), "-B", "-m", "compileall", "-q", "-j", "0",
        "--invalidation-mode", "unchecked-hash", str(lib_dir), str(app_dir),
    ], check=False)
    (output / "Abrir Safe Analytics.bat").write_text(LAUNCHER.replace("\n", "\r\n"), encoding="ascii")
    (output / "LEIA-ME.txt").write_text(README.replace("\n", "\r\n"), encoding="utf-8")
    size = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    print(f"Pacote criado em {output} ({size / 1024**2:.0f} MB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", default=str(ROOT / "dist/SafeAnalytics"))
    build(Path(parser.parse_args().saida).resolve())
