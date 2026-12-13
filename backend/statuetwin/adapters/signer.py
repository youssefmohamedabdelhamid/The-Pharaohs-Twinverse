"""Ed25519 package signer (ISigner). The private key is generated on first use in a
Docker volume and never stored in the repository."""
from __future__ import annotations

import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ..config import settings


class Ed25519Signer:
    def __init__(self, path: str | None = None):
        self.path = Path(path or settings.signing_key_path)
        self._key: Ed25519PrivateKey | None = None

    def _load(self) -> Ed25519PrivateKey:
        if self._key:
            return self._key
        if self.path.exists():
            self._key = serialization.load_pem_private_key(self.path.read_bytes(), password=None)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._key = Ed25519PrivateKey.generate()
            pem = self._key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption())
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(pem)
        return self._key

    def sign(self, data: bytes) -> bytes:
        return self._load().sign(data)

    def public_key_pem(self) -> bytes:
        return self._load().public_key().public_bytes(serialization.Encoding.PEM,
                                                      serialization.PublicFormat.SubjectPublicKeyInfo)
