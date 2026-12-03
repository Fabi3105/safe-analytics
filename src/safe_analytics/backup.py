"""Backup do cofre e migracao para uma versao nova do programa.

O backup e um unico arquivo .sabk com os arquivos do cofre exatamente como estao no disco:
continuam cifrados com a senha do usuario, entao o backup sozinho nao revela nada. Um manifesto
guarda o SHA-256 de cada arquivo e um selo cifrado com a chave do cofre: na restauracao, a senha
confere o selo e cada arquivo e conferido antes de ir para o lugar.

Restaurar e importar so funcionam numa pasta sem cofre: nada e sobrescrito.
A senha continua impossivel de recuperar. Sem ela, nem o programa nem o backup abrem os dados.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__
from .vault import Vault, WrongPassword

FORMAT = "safe-analytics-backup"
SUFFIX = ".sabk"
ALLOWED = re.compile(r"^(cofre\.json|auditoria\.jsonl|cifrado/[a-zA-Z0-9_-]+(/[a-zA-Z0-9_-]+)*\.bin)$")
SEAL_LABEL = "backup-manifesto"
MAX_FILES = 200_000


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _vault_files(root: Path) -> list[tuple[str, Path]]:
    files = [("cofre.json", root / "cofre.json")]
    if (root / "auditoria.jsonl").exists():
        files.append(("auditoria.jsonl", root / "auditoria.jsonl"))
    encrypted = root / "cifrado"
    if encrypted.exists():
        for path in sorted(encrypted.rglob("*.bin")):
            name = path.relative_to(root).as_posix()
            if ALLOWED.match(name):
                files.append((name, path))
    return files


def _manifest_digest(manifest: dict) -> bytes:
    body = {key: value for key, value in manifest.items() if key != "selo"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).digest()


def analyses_count(root: Path) -> int:
    folder = root / "cifrado" / "analises"
    return len(list(folder.glob("*.bin"))) if folder.exists() else 0


def create(root: Path, vault: Vault, folder: Path) -> dict:
    """Grava o backup em `folder` sem sobrescrever nada e confere o arquivo gravado."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    if folder.resolve() == root.resolve() or root.resolve() in folder.resolve().parents:
        raise ValueError("Escolha uma pasta fora do cofre para o backup.")
    files = _vault_files(root)
    manifest = {"formato": FORMAT, "versao": 1, "programa": __version__, "criado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
                "analises": analyses_count(root), "arquivos": [{"nome": name, "sha256": _sha256(path), "bytes": path.stat().st_size} for name, path in files]}
    manifest["selo"] = vault.seal(_manifest_digest(manifest), SEAL_LABEL).hex()
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    target = folder / f"cofre_safe_analytics_{stamp}{SUFFIX}"
    number = 2
    while target.exists():
        target = folder / f"cofre_safe_analytics_{stamp}_{number}{SUFFIX}"
        number += 1
    temp = target.with_suffix(".parcial")
    try:
        # Os arquivos ja sao cifrados: compactar nao ganha espaco e so gasta tempo.
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_STORED) as archive:
            archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=1))
            for name, path in files:
                archive.write(path, name)
        verify(temp)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return {"caminho": str(target), "arquivos": len(files), "analises": manifest["analises"], "bytes": target.stat().st_size, "sha256": _sha256(target)}


def _read_manifest(archive: zipfile.ZipFile) -> dict:
    try:
        manifest = json.loads(archive.read("manifesto.json"))
    except (KeyError, ValueError) as error:
        raise ValueError("O arquivo não é um backup do Safe Analytics.") from error
    if manifest.get("formato") != FORMAT or manifest.get("versao") != 1:
        raise ValueError("O arquivo não é um backup do Safe Analytics.")
    names = [item["nome"] for item in manifest.get("arquivos") or []]
    if "cofre.json" not in names or len(names) > MAX_FILES or len(set(names)) != len(names) or not all(ALLOWED.match(name) for name in names):
        raise ValueError("O backup está incompleto ou foi alterado.")
    present = set(archive.namelist()) - {"manifesto.json"}
    if present != set(names):
        raise ValueError("O backup está incompleto ou foi alterado.")
    return manifest


def verify(path: Path) -> dict:
    """Confere estrutura e hashes sem a senha. Devolve so contagens e datas."""
    with zipfile.ZipFile(path) as archive:
        manifest = _read_manifest(archive)
        for item in manifest["arquivos"]:
            digest = hashlib.sha256()
            with archive.open(item["nome"]) as handle:
                while chunk := handle.read(1024 * 1024):
                    digest.update(chunk)
            if digest.hexdigest() != item["sha256"]:
                raise ValueError("O backup está corrompido: um arquivo não confere com o manifesto.")
    return {"criado_em": manifest["criado_em"], "programa": manifest["programa"], "analises": manifest.get("analises", 0), "arquivos": len(manifest["arquivos"])}


def list_backups(folder: Path) -> list[dict]:
    """Backups de uma pasta, do mais novo para o mais antigo. So nomes, datas e tamanhos."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    found = sorted(folder.glob(f"*{SUFFIX}"), key=lambda item: item.stat().st_mtime, reverse=True)[:50]
    return [{"nome": item.name, "caminho": str(item), "bytes": item.stat().st_size, "modificado_em": datetime.fromtimestamp(item.stat().st_mtime).isoformat(timespec="seconds")} for item in found]


def _move_into(staging: Path, root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for item in staging.iterdir():
        shutil.move(str(item), str(root / item.name))


def restore(path: Path, root: Path, password: str) -> dict:
    """Restaura numa pasta sem cofre. A senha precisa abrir o cofre do backup e conferir o selo."""
    if Vault.exists(root):
        raise FileExistsError("Já existe um cofre neste programa. A restauração só funciona num programa sem cofre, para nada ser sobrescrito.")
    info = verify(path)
    staging = root.parent / f".restaurando_{uuid.uuid4().hex[:8]}"
    staging.mkdir(parents=True)
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = _read_manifest(archive)
            for item in manifest["arquivos"]:
                target = staging / item["nome"]
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item["nome"]) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
                if _sha256(target) != item["sha256"]:
                    raise ValueError("O backup está corrompido: um arquivo não confere com o manifesto.")
        vault = Vault.unlock(staging, password)
        try:
            sealed = vault.unseal(bytes.fromhex(manifest["selo"]), SEAL_LABEL)
        except Exception as error:
            raise ValueError("O selo do backup não confere: o arquivo foi alterado.") from error
        if sealed != _manifest_digest(manifest):
            raise ValueError("O selo do backup não confere: o arquivo foi alterado.")
        _move_into(staging, root)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return info


def find_previous(folder: Path) -> Path:
    """Cofre de outra copia do programa: a pasta do programa antigo ou a pasta workspace dele."""
    folder = Path(folder)
    for candidate in (folder / "workspace", folder):
        if Vault.exists(candidate):
            return candidate
    raise ValueError("Não há cofre nesta pasta. Escolha a pasta do programa antigo.")


def import_previous(folder: Path, root: Path, password: str) -> dict:
    """Copia o cofre de uma versao anterior. O original fica intacto, como copia de seguranca."""
    source = find_previous(folder)
    if source.resolve() == root.resolve():
        raise ValueError("Essa é a pasta do próprio programa. Escolha a pasta da versão anterior.")
    if Vault.exists(root):
        raise FileExistsError("Já existe um cofre neste programa. A importação só funciona num programa sem cofre, para nada ser sobrescrito.")
    Vault.unlock(source, password)  # senha errada para aqui, antes de copiar
    staging = root.parent / f".importando_{uuid.uuid4().hex[:8]}"
    staging.mkdir(parents=True)
    try:
        files = _vault_files(source)
        for name, path in files:
            target = staging / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            if _sha256(target) != _sha256(path):
                raise ValueError("A cópia de um arquivo do cofre não conferiu. Nada foi importado.")
        Vault.unlock(staging, password)
        _move_into(staging, root)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return {"arquivos": len(files), "analises": analyses_count(root)}


__all__ = ["create", "verify", "restore", "list_backups", "import_previous", "find_previous", "WrongPassword"]
