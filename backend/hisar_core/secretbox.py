"""Kuyruğa giren sırrın şifrelenmesi (ADR-048): AES-GCM, anahtar ortamdan (`RUNS_KEY_SECRET`, ANAYASA §7.4).

Arka plan çalıştırması müşterinin anahtarıyla yürür (ADR-009); anahtar Redis'teki iş yükünde yalnızca şifreli
durur, iş bitince iş kaydıyla silinir. Şifreli metin `v1.<nonce>.<şifreli>` (base64url). Bağlam (`aad`) iş
kimliğidir: bir işin şifreli anahtarı başka işe taşınamaz.
"""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class SecretBoxError(Exception):
    """Çözülemedi: yanlış anahtar, bozuk ya da başka işe ait metin."""


SECRET_MIN_CHARS = 32         # sır SHA-256 ile anahtara iner; kısa sır kaba kuvvete açık


class SecretBox:
    def __init__(self, secret: str) -> None:
        if len(secret) < SECRET_MIN_CHARS:
            raise ValueError(f"RUNS_KEY_SECRET en az {SECRET_MIN_CHARS} karakter olmalı")
        self._aead = AESGCM(hashlib.sha256(secret.encode()).digest())

    def seal(self, plain: str, aad: str) -> str:
        nonce = os.urandom(12)
        sealed = self._aead.encrypt(nonce, plain.encode(), aad.encode())
        return "v1." + _b64(nonce) + "." + _b64(sealed)

    def open(self, token: str, aad: str) -> str:
        try:
            version, nonce, sealed = token.split(".")
            if version != "v1":
                raise ValueError
            return self._aead.decrypt(_unb64(nonce), _unb64(sealed), aad.encode()).decode()
        except (ValueError, InvalidTag):
            raise SecretBoxError("çözülemedi") from None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
