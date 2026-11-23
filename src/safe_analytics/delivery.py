"""Entrega de arquivos: classifica o destino, alerta sobre riscos e grava com conferencia."""

from __future__ import annotations

import os
import re
import secrets
import shutil
from pathlib import Path

from .connectors import file_sha256

CLOUD = re.compile(r"(^|[\\/])(onedrive|dropbox|google ?drive|meu drive|my drive|icloud ?drive|icloud|nextcloud|mega|box)([ -][^\\/]*)?([\\/]|$)", re.IGNORECASE)
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_REMOTE = 2, 3, 4
TYPE_NAMES = {"local": "Disco deste computador", "removivel": "Drive removível", "rede": "Pasta de rede ou servidor", "nuvem": "Pasta sincronizada com a nuvem"}


def _drive_kind(folder: Path) -> str:
    text = str(folder)
    if text.startswith("\\\\"):
        return "rede"
    if os.name != "nt":
        return "local"
    import ctypes
    kind = ctypes.windll.kernel32.GetDriveTypeW(folder.anchor)
    return {DRIVE_REMOVABLE: "removivel", DRIVE_REMOTE: "rede"}.get(kind, "local")


def classify(folder: Path) -> str:
    return "nuvem" if CLOUD.search(str(folder)) else _drive_kind(folder)


def _is_system_folder(folder: Path) -> bool:
    for name in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(name)
        if base and folder.is_relative_to(Path(base)):
            return True
    return False


def _writable(folder: Path) -> bool:
    probe = folder / f".safe-analytics-teste-{secrets.token_hex(4)}"
    try:
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


def inspect_folder(pasta: str, program_root: Path) -> dict:
    """Descreve o destino e os riscos dele, sem gravar nada alem de um teste de escrita."""
    text = str(pasta or "").strip()
    if not text:
        raise ValueError("Escolha uma pasta de destino.")
    folder = Path(text)
    if not folder.is_absolute():
        raise ValueError("Informe o caminho completo da pasta.")
    if not folder.is_dir():
        raise ValueError("Pasta não encontrada ou sem acesso.")
    folder = folder.resolve()
    kind = classify(folder)
    blocked = _is_system_folder(folder)
    writable = not blocked and _writable(folder)
    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        free = None
    warnings = [{"severidade": "atencao", "texto": "O arquivo será salvo sem criptografia. Quem tiver acesso a esta pasta poderá abri-lo."}]
    if kind == "nuvem":
        warnings.append({"severidade": "critico", "texto": "Esta pasta sincroniza com a nuvem. O arquivo pode sair da empresa automaticamente."})
    elif kind == "rede":
        warnings.append({"severidade": "atencao", "texto": "Pasta de rede: confirme quem tem permissão de leitura antes de salvar."})
    elif kind == "removivel":
        warnings.append({"severidade": "atencao", "texto": "Drive removível: em caso de perda, o arquivo fica exposto. Use BitLocker To Go ou equivalente."})
    elif folder.anchor.lower() != program_root.anchor.lower():
        warnings.append({"severidade": "atencao", "texto": "O arquivo ficará neste computador, mesmo depois de remover o pen drive."})
    if blocked:
        warnings.append({"severidade": "critico", "texto": "Pasta do sistema: escolha outro destino."})
    elif not writable:
        warnings.append({"severidade": "critico", "texto": "Sem permissão para gravar nesta pasta."})
    return {"pasta": str(folder), "tipo": kind, "tipo_nome": TYPE_NAMES[kind], "gravavel": writable, "espaco_livre": free, "avisos": warnings}


def safe_filename(name: str, extension: str) -> str:
    """Nome sem caminho, sem caracteres invalidos e sempre com a extensao correta."""
    text = str(name or "").strip()
    if text.lower().endswith(f".{extension}"):
        text = text[: -len(extension) - 1]
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")[:120]
    if not text or text.upper() in RESERVED:
        raise ValueError("Informe um nome de arquivo válido.")
    return f"{text}.{extension}"


def deliver(source: Path, target: Path, overwrite: bool = False) -> str:
    """Copia, confere o hash e so entao publica, para nao deixar arquivo incompleto em rede ou USB."""
    if target.exists() and not overwrite:
        raise FileExistsError("Já existe um arquivo com este nome.")
    expected = file_sha256(source)
    partial = target.with_name(f"{target.name}.parcial")
    try:
        shutil.copyfile(source, partial)
        if file_sha256(partial) != expected:
            raise OSError("Falha na conferência do arquivo gravado.")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return expected


def create_folder(parent: str, name: str) -> str:
    base = Path(str(parent or ""))
    if not base.is_absolute() or not base.is_dir():
        raise ValueError("Pasta de origem inválida.")
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name or "")).strip(" .")[:80]
    if not clean or clean.upper() in RESERVED:
        raise ValueError("Informe um nome de pasta válido.")
    target = base / clean
    target.mkdir(exist_ok=True)
    return str(target)
