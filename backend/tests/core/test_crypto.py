"""SG F1.7: Crypto portu — transit'te şifreleme (bağlam = kayıt kimliği), `bao:` biçimi, eski SecretBox metni
geçişte okunur, kasa hatası tek hata türüyle (değer yok); kasasız kurulumda SecretBox aynı arayüzle."""
from types import SimpleNamespace

import pytest

from hisar_core.crypto import CryptoError, LocalCrypto, TransitCrypto
from hisar_core.secretbox import SecretBox


class FakeTransit:
    """Bağlamı şifreli metne gömen sahte transit: başka bağlamla çözülmez."""
    def __init__(self):
        self.secrets = SimpleNamespace(transit=self)

    def client(self):
        return self

    def encrypt_data(self, name, plaintext, context, mount_point):
        assert (name, mount_point) == ("api-secrets", "transit")
        return {"data": {"ciphertext": f"vault:v1:{context}|{plaintext}"}}

    def decrypt_data(self, name, ciphertext, context, mount_point):
        ctx, plain = ciphertext.removeprefix("vault:v1:").split("|")
        if ctx != context:
            raise RuntimeError("bağlam uyuşmuyor")
        return {"data": {"plaintext": plain}}

    def rewrap_data(self, name, ciphertext, context, mount_point):
        return {"data": {"ciphertext": ciphertext.replace("vault:v1:", "vault:v2:")}}


async def test_transit_seals_with_context_and_bao_prefix():
    crypto = TransitCrypto(FakeTransit(), "api-secrets")
    token = await crypto.seal("gizli", "bag-1")
    assert token.startswith("bao:v1:") and "gizli" not in token.split("|")[0]
    assert await crypto.open(token, "bag-1") == "gizli"
    with pytest.raises(CryptoError):
        await crypto.open(token, "bag-2")
    with pytest.raises(CryptoError):
        await crypto.open("bozuk", "bag-1")


async def test_legacy_secretbox_text_is_read_and_rewrapped():
    legacy = SecretBox("e" * 40)
    old = legacy.seal("eski-sir", "bag-1")
    crypto = TransitCrypto(FakeTransit(), "api-secrets", legacy)
    assert await crypto.open(old, "bag-1") == "eski-sir"
    new = await crypto.rewrap(old, "bag-1")
    assert new.startswith("bao:") and await crypto.open(new, "bag-1") == "eski-sir"
    assert (await crypto.rewrap(new, "bag-1")).startswith("bao:v2:")
    with pytest.raises(CryptoError):
        await TransitCrypto(FakeTransit(), "api-secrets").open(old, "bag-1")      # eski anahtar yoksa okunmaz


async def test_local_crypto_keeps_secretbox_format():
    crypto = LocalCrypto(SecretBox("l" * 40))
    token = await crypto.seal("x", "a")
    assert token.startswith("v1.") and await crypto.open(token, "a") == "x"
