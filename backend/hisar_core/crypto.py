"""Şifreleme hizmeti (SG F1.7, ANAYASA §7.16): `Crypto` portu ve OpenBao transit adaptörü.

Anahtar uygulamaya hiç girmez: şifreleme / çözme kasada, amaç başına ayrı anahtar (`runs-key`, `voice-batch`,
`api-secrets`, `webhook`). Bağlam (`aad`: iş, bağlantı, parti kimliği …) transit'in türetilmiş anahtar bağlamıdır —
bir kaydın şifreli metni başka kayda taşınamaz (SecretBox'taki AAD'nin eşi). Şifreli metin `bao:v<sürüm>:…`; anahtar
kasada döndürülünce yeni metinler yeni sürümle yazılır, eskiler okunur (`make crypto-rewrap` yeniye çevirir).
Eski `v1.` SecretBox metnini okuma yolu kalktı (2026-11-20: `crypto-rewrap check=1` sunucuda ve yerelde 0).
Kasa yapılandırılmamışsa (yerel test, CI) `LocalCrypto` aynı arayüzle SecretBox'ı kullanır.
hvac eşzamanlıdır: çağrılar `asyncio.to_thread` ile (olay döngüsü beklemez). Değerler loglanmaz.
"""
from __future__ import annotations

import asyncio
import base64
from typing import Protocol

from hisar_core.secretbox import SecretBox, SecretBoxError
from hisar_core.vault import JsonObject, OpenBaoSecrets, TransitApi, engines

CryptoError = SecretBoxError          # çağıranlar tek hata türünü yakalar (eski adı da geçerli)
PREFIX = "bao:"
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
    def __init__(self, secrets: OpenBaoSecrets, key: str, mount: str = TRANSIT_MOUNT) -> None:
        self._secrets, self._key, self._mount = secrets, key, mount

    def _transit(self) -> TransitApi:
        return engines(self._secrets.client()).transit

    def _encrypt(self, plain: str, aad: str) -> str:
        out = self._transit().encrypt_data(name=self._key, plaintext=_b64(plain), context=_b64(aad),
                                           mount_point=self._mount)
        return PREFIX + str(out["data"]["ciphertext"]).removeprefix("vault:")

    def _decrypt(self, token: str, aad: str) -> str:
        out = self._transit().decrypt_data(
            name=self._key, ciphertext="vault:" + token.removeprefix(PREFIX), context=_b64(aad),
            mount_point=self._mount)
        return base64.b64decode(str(out["data"]["plaintext"])).decode()

    async def seal(self, plain: str, aad: str) -> str:
        try:
            return await asyncio.to_thread(self._encrypt, plain, aad)
        except Exception as exc:
            raise CryptoError(f"şifrelenemedi ({self._key}: {type(exc).__name__})") from exc

    async def open(self, token: str, aad: str) -> str:
        if not token.startswith(PREFIX):
            raise CryptoError("çözülemedi")
        try:
            return await asyncio.to_thread(self._decrypt, token, aad)
        except Exception as exc:
            raise CryptoError(f"çözülemedi ({self._key}: {type(exc).__name__})") from exc

    async def rewrap(self, token: str, aad: str) -> str:
        """Eski anahtar sürümünü güncel sürüme çevirir (kasa döndürmesinden sonra; düz metin kasadan çıkmaz)."""
        def call() -> str:
            out = self._transit().rewrap_data(
                name=self._key, ciphertext="vault:" + token.removeprefix(PREFIX), context=_b64(aad),
                mount_point=self._mount)
            return PREFIX + str(out["data"]["ciphertext"]).removeprefix("vault:")
        try:
            return await asyncio.to_thread(call)
        except Exception as exc:
            raise CryptoError(f"yeniden şifrelenemedi ({self._key}: {type(exc).__name__})") from exc


class VaultRequiredError(RuntimeError):
    """Gevşek olmayan ortamda (staging, prod) kasa yapılandırılmamış: süreç açılmaz (ANAYASA §7.16, DZ3 A5)."""


def make_crypto(key: str, local_secret: str | None) -> Crypto | None:
    """Kasa açıksa transit; değilse yalnızca yerel / test kurulumunda (`HISAR_ENV` local | test) `local_secret` ile
    SecretBox, ikisi de yoksa None (özellik kapalı). Başka ortamda kasasız şifreleme yoktur: `VaultRequiredError`
    (bileşimler açılışta kurar, süreç başlamaz). Denetim tek yerde, burada; `make check-env` aynı koşulu bakar."""
    from hisar_core.config import relaxed_env, vault_secrets
    secrets = vault_secrets()
    if secrets is not None:
        return TransitCrypto(secrets, key)
    if not relaxed_env():
        raise VaultRequiredError(f"kasa yapılandırılmamış ({key}); HISAR_ENV yerel ya da test değil")
    return LocalCrypto(SecretBox(local_secret)) if local_secret else None


async def rewrap_value(crypto: TransitCrypto, value: str, aad: str) -> str | None:
    """Tek değeri güncel anahtar sürümüne çevirir (`make crypto-rewrap`): değiştiyse yeni metin, değilse None."""
    new = await crypto.rewrap(value, aad)
    return new if new != value else None


def is_current(value: str) -> bool:
    return value.startswith(PREFIX)


class TransitSigner:
    """Kasadaki asimetrik anahtarla JWT imzası (YT1, ADR-092): özel anahtar kasadan çıkmaz. Keycloak istemci kimliği
    (private_key_jwt) ve iş belirteci için. Açık anahtar JWK olarak dışarı verilir (realm şablonu, doğrulayıcı)."""

    def __init__(self, secrets: OpenBaoSecrets, key: str, mount: str = TRANSIT_MOUNT) -> None:
        self._secrets, self._key, self._mount = secrets, key, mount

    def _read(self) -> JsonObject:
        data: JsonObject = engines(self._secrets.client()).transit.read_key(name=self._key,
                                                                            mount_point=self._mount)["data"]
        return data

    def public_jwks(self) -> JsonObject:
        """Bütün sürümlerin açık anahtarları (döndürmede eski imzalar da doğrulanır)."""
        keys: dict[str, JsonObject] = self._read()["keys"]
        return {"keys": [{**_pem_to_jwk(str(info["public_key"])), "kid": f"{self._key}-v{v}", "use": "sig",
                          "alg": "RS256"} for v, info in sorted(keys.items(), key=lambda kv: int(kv[0]))]}

    def _build(self, claims: JsonObject) -> str:
        version = int(self._read()["latest_version"])
        header = {"alg": "RS256", "typ": "JWT", "kid": f"{self._key}-v{version}"}
        signing_input = f"{_b64json(header)}.{_b64json(claims)}"
        out = engines(self._secrets.client()).transit.sign_data(
            name=self._key, hash_input=base64.b64encode(signing_input.encode()).decode(), hash_algorithm="sha2-256",
            signature_algorithm="pkcs1v15", mount_point=self._mount, key_version=version)
        raw = base64.b64decode(str(out["data"]["signature"]).split(":", 2)[2])
        return f"{signing_input}.{base64.urlsafe_b64encode(raw).decode().rstrip('=')}"

    async def sign_jwt(self, claims: JsonObject) -> str:
        try:
            return await asyncio.to_thread(self._build, claims)
        except Exception as exc:
            raise CryptoError(f"imzalanamadı ({self._key}: {type(exc).__name__})") from exc


def _b64json(obj: JsonObject) -> str:
    import json
    return base64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode()).decode().rstrip("=")


def _pem_to_jwk(pem: str) -> dict[str, str]:
    """PEM RSA açık anahtarı → JWK (n, e)."""
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    key = load_pem_public_key(pem.encode())
    if not isinstance(key, RSAPublicKey):
        raise CryptoError(f"RSA açık anahtarı değil: {type(key).__name__}")
    numbers = key.public_numbers()
    return {"kty": "RSA", "n": _b64int(numbers.n), "e": _b64int(numbers.e)}


def _b64int(i: int) -> str:
    return base64.urlsafe_b64encode(i.to_bytes((i.bit_length() + 7) // 8, "big")).decode().rstrip("=")


def make_signer(key: str) -> TransitSigner | None:
    from hisar_core.config import vault_secrets
    secrets = vault_secrets()
    return TransitSigner(secrets, key) if secrets is not None else None
