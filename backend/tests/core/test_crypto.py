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


class FakeSigningTransit:
    """Kasa yerine yerel RSA anahtarı: imza transit'in pkcs1v15 / sha2-256 biçiminde (vault:v1:base64)."""
    def __init__(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.secrets = SimpleNamespace(transit=self)

    def client(self):
        return self

    def read_key(self, name, mount_point):
        from cryptography.hazmat.primitives import serialization
        pem = self.key.public_key().public_bytes(serialization.Encoding.PEM,
                                                 serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        return {"data": {"latest_version": 1, "keys": {"1": {"public_key": pem}}}}

    def sign_data(self, name, hash_input, hash_algorithm, signature_algorithm, mount_point, key_version):
        import base64 as b64

        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        assert (hash_algorithm, signature_algorithm, key_version) == ("sha2-256", "pkcs1v15", 1)
        sig = self.key.sign(b64.b64decode(hash_input), padding.PKCS1v15(), hashes.SHA256())
        return {"data": {"signature": "vault:v1:" + b64.b64encode(sig).decode()}}


async def test_transit_signer_jwt_verifies_with_published_jwks():
    import jwt

    from hisar_core.crypto import TransitSigner
    signer = TransitSigner(FakeSigningTransit(), "portal-client")
    token = await signer.sign_jwt({"iss": "hisar-portal", "aud": "https://kc/realms/t-acme", "exp": 9999999999})
    jwks = signer.public_jwks()
    assert jwks["keys"][0]["kid"] == "portal-client-v1"
    key = jwt.PyJWK(jwks["keys"][0]).key
    claims = jwt.decode(token, key, algorithms=["RS256"], audience="https://kc/realms/t-acme")
    assert claims["iss"] == "hisar-portal" and jwt.get_unverified_header(token)["kid"] == "portal-client-v1"
