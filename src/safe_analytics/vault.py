"""Cofre local: tudo que e salvo fica cifrado com AES-256-GCM e senha do usuario."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_CHECK = b"safe-analytics-vault-v1"
_NAME = re.compile(r"^[a-zA-Z0-9_-]+(/[a-zA-Z0-9_-]+)*$")
MIN_PASSWORD = 10


class WrongPassword(ValueError):
    pass


def _derive(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode("utf-8"))


class Vault:
    def __init__(self, root: str | Path, key: bytes):
        self.root = Path(root)
        self._aead = AESGCM(key)

    @staticmethod
    def exists(root: str | Path) -> bool:
        return (Path(root) / "cofre.json").exists()

    @classmethod
    def create(cls, root: str | Path, password: str) -> "Vault":
        if len(password) < MIN_PASSWORD:
            raise ValueError(f"A senha precisa ter ao menos {MIN_PASSWORD} caracteres.")
        base = Path(root)
        if cls.exists(base):
            raise FileExistsError("O cofre ja existe.")
        base.mkdir(parents=True, exist_ok=True)
        salt = os.urandom(16)
        vault = cls(base, _derive(password, salt))
        nonce = os.urandom(12)
        check = vault._aead.encrypt(nonce, _CHECK, b"check")
        (base / "cofre.json").write_text(
            json.dumps({"versao": 1, "kdf": "scrypt", "n": 2**16, "sal": salt.hex(), "nonce": nonce.hex(), "verificador": check.hex()}),
            encoding="utf-8",
        )
        return vault

    @classmethod
    def unlock(cls, root: str | Path, password: str) -> "Vault":
        base = Path(root)
        meta = json.loads((base / "cofre.json").read_text(encoding="utf-8"))
        vault = cls(base, _derive(password, bytes.fromhex(meta["sal"])))
        try:
            vault._aead.decrypt(bytes.fromhex(meta["nonce"]), bytes.fromhex(meta["verificador"]), b"check")
        except InvalidTag as error:
            raise WrongPassword("Senha incorreta.") from error
        return vault

    def _path(self, name: str) -> Path:
        if not _NAME.match(name):
            raise ValueError("Nome invalido no cofre.")
        return self.root / "cifrado" / f"{name}.bin"

    def write_json(self, name: str, value) -> None:
        path = self._path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        nonce = os.urandom(12)
        body = json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")
        temp = path.with_suffix(".tmp")
        temp.write_bytes(nonce + self._aead.encrypt(nonce, body, name.encode()))
        os.replace(temp, path)

    def read_json(self, name: str, default=None):
        path = self._path(name)
        if not path.exists():
            return default
        raw = path.read_bytes()
        return json.loads(self._aead.decrypt(raw[:12], raw[12:], name.encode()))

    def write_bytes(self, name: str, body: bytes) -> None:
        """Bloco binario cifrado, como a base ja cruzada. O texto aberto nunca vai ao disco."""
        path = self._path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        nonce = os.urandom(12)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(nonce + self._aead.encrypt(nonce, body, name.encode()))
        os.replace(temp, path)

    def read_bytes(self, name: str) -> bytes | None:
        path = self._path(name)
        if not path.exists():
            return None
        raw = path.read_bytes()
        return self._aead.decrypt(raw[:12], raw[12:], name.encode())

    def seal(self, body: bytes, label: str) -> bytes:
        """Cifra um bloco avulso, como o selo do backup. So quem tem a senha consegue conferir."""
        nonce = os.urandom(12)
        return nonce + self._aead.encrypt(nonce, body, label.encode())

    def unseal(self, raw: bytes, label: str) -> bytes:
        return self._aead.decrypt(raw[:12], raw[12:], label.encode())

    def delete(self, name: str) -> None:
        self._path(name).unlink(missing_ok=True)

    def list(self, prefix: str) -> list[str]:
        folder = self.root / "cifrado" / prefix
        return sorted(f"{prefix}/{item.stem}" for item in folder.glob("*.bin")) if folder.exists() else []
