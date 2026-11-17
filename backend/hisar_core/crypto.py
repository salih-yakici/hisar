"""Şifreleme hizmeti (SG F1.7, ANAYASA §7.16): `Crypto` portu ve OpenBao transit adaptörü.

Anahtar uygulamaya hiç girmez: şifreleme / çözme kasada, amaç başına ayrı anahtar (`runs-key`, `voice-batch`,
`api-secrets`, `webhook`). Bağlam (`aad`: iş, bağlantı, parti kimliği …) transit'in türetilmiş anahtar bağlamıdır —
bir kaydın şifreli metni başka kayda taşınamaz (SecretBox'taki AAD'nin eşi). Şifreli metin `bao:v<sürüm>:…`; anahtar
kasada döndürülünce yeni metinler yeni sürümle yazılır, eskiler okunur (`make crypto-rewrap` yeniye çevirir).
Geçişte okuma iki biçimi de tanır: `v1.` eski SecretBox metni (anahtarı kasada KV'de) — rewrap bitince kalkar.
Kasa yapılandırılmamışsa (yerel test, CI) `LocalCrypto` aynı arayüzle SecretBox'ı kullanır.
hvac eşzamanlıdır: çağrılar `asyncio.to_thread` ile (olay döngüsü beklemez). Değerler loglanmaz.
"""
from __future__ import annotations

import asyncio
import base64
from typing import Protocol

from hisar_core.secretbox import SecretBox, SecretBoxError
from hisar_core.vault import OpenBaoSecrets

CryptoError = SecretBoxError          # çağıranlar tek hata türünü yakalar (eski adı da geçerli)
PREFIX = "bao:"
LEGACY = "v1."
TRANSIT_MOUNT = "transit"


class Crypto(Protocol):
    async def seal(self, plain: str, aad: str) -> str: ...

    async def open(self, token: str, aad: str) -> str: ...


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


class LocalCrypto:
    """Kasasız kurulum (yerel test, CI): SecretBox, aynı arayüz."""

    def __init__(self, box: SecretBox) -> None:
        self._box = box

    async def seal(self, plain: str, aad: str) -> str:
        return self._box.seal(plain, aad)

    async def open(self, token: str, aad: str) -> str:
        return self._box.open(token, aad)


class TransitCrypto:
    def __init__(self, secrets: OpenBaoSecrets, key: str, legacy: SecretBox | None = None,
                 mount: str = TRANSIT_MOUNT) -> None:
        self._secrets, self._key, self._legacy, self._mount = secrets, key, legacy, mount

    def _encrypt(self, plain: str, aad: str) -> str:
        out = self._secrets.client().secrets.transit.encrypt_data(name=self._key, plaintext=_b64(plain),
                                                                    context=_b64(aad), mount_point=self._mount)
        return PREFIX + out["data"]["ciphertext"].removeprefix("vault:")

    def _decrypt(self, token: str, aad: str) -> str:
        out = self._secrets.client().secrets.transit.decrypt_data(
            name=self._key, ciphertext="vault:" + token.removeprefix(PREFIX), context=_b64(aad),
            mount_point=self._mount)
        return base64.b64decode(out["data"]["plaintext"]).decode()

    async def seal(self, plain: str, aad: str) -> str:
        try:
            return await asyncio.to_thread(self._encrypt, plain, aad)
        except Exception as exc:  # noqa: BLE001 — kasa hatası değer içermez; çağıran tek türü yakalar
            raise CryptoError(f"şifrelenemedi ({self._key}: {type(exc).__name__})") from exc

    async def open(self, token: str, aad: str) -> str:
        if token.startswith(LEGACY):
            if self._legacy is None:
                raise CryptoError("eski biçim: anahtar yok (make crypto-rewrap)")
            return self._legacy.open(token, aad)
        if not token.startswith(PREFIX):
            raise CryptoError("çözülemedi")
        try:
            return await asyncio.to_thread(self._decrypt, token, aad)
        except Exception as exc:  # noqa: BLE001
            raise CryptoError(f"çözülemedi ({self._key}: {type(exc).__name__})") from exc

    async def rewrap(self, token: str, aad: str) -> str:
        """Eski biçimi ya da eski anahtar sürümünü güncel sürüme çevirir (düz metin kasadan çıkmaz yalnız eski
        biçimde: SecretBox metni süreçte çözülüp transit'le şifrelenir)."""
        if token.startswith(LEGACY):
            return await self.seal(await self.open(token, aad), aad)

        def call() -> str:
            out = self._secrets.client().secrets.transit.rewrap_data(
                name=self._key, ciphertext="vault:" + token.removeprefix(PREFIX), context=_b64(aad),
                mount_point=self._mount)
            return PREFIX + out["data"]["ciphertext"].removeprefix("vault:")
        try:
            return await asyncio.to_thread(call)
        except Exception as exc:  # noqa: BLE001
            raise CryptoError(f"yeniden şifrelenemedi ({self._key}: {type(exc).__name__})") from exc


def make_crypto(key: str, legacy_secret: str | None) -> Crypto | None:
    """Kasa açıksa transit (eski metinler için SecretBox anahtarı varsa okuma yolu); değilse SecretBox; ikisi de
    yoksa None (özellik kapalı)."""
    from hisar_core.config import vault_secrets
    legacy = SecretBox(legacy_secret) if legacy_secret else None
    secrets = vault_secrets()
    if secrets is not None:
        return TransitCrypto(secrets, key, legacy)
    return LocalCrypto(legacy) if legacy else None


async def rewrap_value(crypto: TransitCrypto, value: str, aad: str, plain_legacy: bool = False) -> str | None:
    """Tek değeri güncel biçime çevirir (`make crypto-rewrap`): güncel değilse yeni metin, değilse None. Düz eski
    kayıt (`plain_legacy`, webhook sırrı) şifrelenir; `v1.` SecretBox metni ve eski anahtar sürümü yeniden sarılır."""
    if value.startswith(PREFIX) or not plain_legacy:
        new = await crypto.rewrap(value, aad)
    else:
        new = await crypto.seal(value, aad)
    return new if new != value else None


def is_current(value: str) -> bool:
    return value.startswith(PREFIX)
