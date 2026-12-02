"""Gera a pasta portatil do Safe Analytics para copiar em um drive externo."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

from gerar_exemplo import gerar as gerar_exemplo

ROOT = Path(__file__).resolve().parents[1]
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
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
2. Abra "SafeAnalytics.exe".
3. Crie ou digite a senha do cofre.
4. Para sair, clique em Encerrar e aguarde a janela fechar antes de remover o drive.

Para cruzar varios arquivos, veja "Tutorial - Cruzar arquivos.html".
Se a empresa bloquear o .exe, use "Iniciar pelo prompt (alternativo).bat".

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


MANIFEST_DIRS = ("app", "python", "lib")
VERIFY_BAT = """@echo off
rem Confere o hash SHA-256 de todos os arquivos do pacote (cerca de 15 segundos).
"%~dp0SafeAnalytics.exe" --verificar
"""
INTEGRITY_TXT = """INTEGRIDADE DO PACOTE

A cada abertura, o SafeAnalytics.exe confere o programa e o Python pelo hash SHA-256 e as bibliotecas
pelo tamanho, e avisa se algum arquivo foi alterado, removido ou acrescentado.
Para conferir o hash de todos os arquivos, abra "Verificar integridade.bat".

O hash do proprio SafeAnalytics.exe desta versao e:
  {exe}
Para conferir uma copia recebida, no PowerShell:
  Get-FileHash .\SafeAnalytics.exe
O valor deve ser igual ao registrado por quem gerou o pacote (arquivo HASHES.md do repositorio).
O .exe nao tem assinatura digital: esta conferencia e a forma de saber que ele nao foi trocado.
"""


def write_manifest(runtime: Path) -> str:
    """runtime/manifesto.txt: hash, tamanho e caminho de cada arquivo. Devolve o hash do manifesto."""
    lines = []
    for folder in MANIFEST_DIRS:
        for path in sorted((runtime / folder).rglob("*")):
            if path.is_file():
                relative = path.relative_to(runtime).as_posix()
                lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()} {path.stat().st_size} {relative}")
    body = ("\n".join(lines) + "\n").encode("utf-8")
    (runtime / "manifesto.txt").write_bytes(body)
    return hashlib.sha256(body).hexdigest()


def build_exe(target: Path, manifest_sha: str = "") -> None:
    """Compila o inicializador com o .NET Framework que acompanha o Windows. O hash do manifesto fica no .exe."""
    if not CSC.exists():
        raise SystemExit("Compilador C# do Windows nao encontrado.")
    sys.path.insert(0, str(ROOT / "src"))
    from safe_analytics.brand import mark_png
    work = ROOT / "build"
    work.mkdir(exist_ok=True)
    icon = work / "safe-analytics.ico"
    generated = work / "IntegridadeGerada.cs"
    if not all(c in "0123456789abcdef" for c in manifest_sha):
        raise SystemExit("Hash do manifesto invalido.")
    generated.write_text('static class IntegridadeGerada { public const string Manifesto = "' + manifest_sha + '"; }\n', encoding="utf-8")
    Image.open(io.BytesIO(mark_png(256))).save(icon, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    subprocess.run([
        str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", f"/out:{target}", f"/win32icon:{icon}",
        "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", str(ROOT / "launcher/SafeAnalytics.cs"),
        str(ROOT / "launcher/Integridade.cs"), str(generated),
    ], check=True)


def standalone_tutorial(path: Path) -> str:
    """Embute as imagens para o tutorial abrir sozinho, fora do programa."""
    def embed(match: re.Match) -> str:
        data = base64.b64encode((path.parent / match.group(1)).read_bytes()).decode()
        return f'src="data:image/png;base64,{data}"'
    return re.sub(r'src="(tutorial/[^"]+\.png)"', embed, path.read_text(encoding="utf-8"))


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
    manifest_sha = write_manifest(output / "runtime")
    build_exe(output / "SafeAnalytics.exe", manifest_sha)
    exe_sha = hashlib.sha256((output / "SafeAnalytics.exe").read_bytes()).hexdigest()
    (output / "Verificar integridade.bat").write_text(VERIFY_BAT.replace("\n", "\r\n"), encoding="ascii")
    (output / "INTEGRIDADE.txt").write_text(INTEGRITY_TXT.format(exe=exe_sha).replace("\n", "\r\n"), encoding="utf-8")
    # Registro no repositorio: quem recebe uma copia confere o .exe contra este valor.
    record = ROOT / "HASHES.md"
    if not record.exists():
        record.write_text("# Hashes dos pacotes\n\nSHA-256 do `SafeAnalytics.exe` de cada pacote gerado. Confira com `Get-FileHash .\\SafeAnalytics.exe`.\n\n"
                          "| Pacote | SafeAnalytics.exe | Manifesto |\n|---|---|---|\n", encoding="utf-8")
    with record.open("a", encoding="utf-8") as handle:
        handle.write(f"| {output.name} | `{exe_sha}` | `{manifest_sha}` |\n")
    print(f"SafeAnalytics.exe SHA-256: {exe_sha}")
    gerar_exemplo(output / "Exemplo")
    (output / "Iniciar pelo prompt (alternativo).bat").write_text(LAUNCHER.replace("\n", "\r\n"), encoding="ascii")
    (output / "LEIA-ME.txt").write_text(README.replace("\n", "\r\n"), encoding="utf-8")
    tutorial = ROOT / "frontend/public/tutorial.html"
    if tutorial.exists():
        (output / "Tutorial - Cruzar arquivos.html").write_text(standalone_tutorial(tutorial), encoding="utf-8")
    size = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    print(f"Pacote criado em {output} ({size / 1024**2:.0f} MB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", default=str(ROOT / "dist/SafeAnalytics"))
    build(Path(parser.parse_args().saida).resolve())
