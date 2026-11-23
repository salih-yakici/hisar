"""Asimetrik mühür (MP MK2, ADR-062): açık anahtarla mühürlenir, yalnızca gizli anahtarın sahibi açar.

Pazaryeri paketinin içeriği (talimat, skill'ler, araç düzeni) operatörün yayım aracında platformun **açık**
anahtarıyla mühürlenir; gizli anahtar (`MARKETPLACE_SEAL_KEY`) yalnızca harness süreçlerindedir (agent-service,
runs-worker). Yayımlayan araç, portal-api ve veritabanını okuyan biri içeriği açamaz.

Yöntem: X25519 (geçici anahtar çifti) + HKDF-SHA256 + AES-GCM (`cryptography`; `SecretBox` ile aynı kitaplık).
Biçim `s1.<geçici açık anahtar>.<nonce>.<şifreli>` (base64url). Bağlam (`aad`) paket + sürümdür: bir sürümün mühürü
başka pakete ya da sürüme taşınamaz. Gizli anahtar herhangi bir dizeden türetilir (SHA-256): `.env` sırrı biçimi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from hisar_core.secretbox import SECRET_MIN_CHARS

_INFO = b"hisar-sealedbox-v1"
_RAW = serialization.Encoding.Raw


class SealedBoxError(Exception):
    """Açılamadı: yanlış anahtar, bozuk metin ya da başka bağlamın mühürü."""


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _private(secret: str) -> X25519PrivateKey:
    if len(secret) < SECRET_MIN_CHARS:
        raise ValueError(f"mühür sırrı en az {SECRET_MIN_CHARS} karakter olmalı")
    return X25519PrivateKey.from_private_bytes(hashlib.sha256(secret.encode()).digest())


def _key(shared: bytes, ephemeral: bytes, recipient: bytes) -> bytes:
    return HKDF(hashes.SHA256(), 32, salt=ephemeral + recipient, info=_INFO).derive(shared)


def public_key_of(secret: str) -> str:
    """Gizli sırdan açık anahtar (yapılandırmaya yazılır; sır değildir)."""
    return _b64(_private(secret).public_key().public_bytes(_RAW, serialization.PublicFormat.Raw))


class SealedBox:
    """Yalnızca mühürler (açık anahtar)."""

    def __init__(self, public_key: str) -> None:
        try:
            self._raw = _unb64(public_key)
            self._recipient = X25519PublicKey.from_public_bytes(self._raw)
        except ValueError:
            raise ValueError("açık anahtar geçersiz (make marketplace-keys)") from None

    def seal(self, plaintext: bytes, context: str) -> str:
        ephemeral = X25519PrivateKey.generate()
        eph_raw = ephemeral.public_key().public_bytes(_RAW, serialization.PublicFormat.Raw)
        key = _key(ephemeral.exchange(self._recipient), eph_raw, self._raw)
        nonce = os.urandom(12)
        sealed = AESGCM(key).encrypt(nonce, plaintext, context.encode())
        return ".".join(("s1", _b64(eph_raw), _b64(nonce), _b64(sealed)))


class SealedBoxOpener:
    """Mührü açar (gizli anahtar); yalnızca harness süreçlerinde kurulur."""

    def __init__(self, secret: str) -> None:
        self._private = _private(secret)
        self._raw = self._private.public_key().public_bytes(_RAW, serialization.PublicFormat.Raw)
        self._mark_key = hashlib.sha256(b"hisar-sealedbox-mark-v1" + secret.encode()).digest()

    def mark(self, ident: str) -> str:
        """Kimliğe bağlı gizli işaret (kanarya, MP adım 5): sırrı bilmeyen türetemez; aynı kimlik → aynı işaret."""
        return "hsr-" + hmac.new(self._mark_key, ident.encode(), hashlib.sha256).hexdigest()[:16]

    def open(self, token: str, context: str) -> bytes:
        try:
            version, eph, nonce, sealed = token.split(".")
            if version != "s1":
                raise ValueError(version)
            eph_raw = _unb64(eph)
            key = _key(self._private.exchange(X25519PublicKey.from_public_bytes(eph_raw)), eph_raw, self._raw)
            return AESGCM(key).decrypt(_unb64(nonce), _unb64(sealed), context.encode())
        except (ValueError, InvalidTag):
            raise SealedBoxError("mühür açılamadı") from None
