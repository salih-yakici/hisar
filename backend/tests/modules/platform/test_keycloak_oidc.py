"""ID token doğrulaması — güvenlik açısından en kritik sınır. Gerçek RSA imzası, sahte Keycloak."""
import base64
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from hisar_core.errors import AppError
from modules.platform.adapters.keycloak_oidc import KeycloakOIDC
from modules.platform.domain.login import LoginState

ISSUER = "http://kc.test/realms/hisar"
CLIENT = "hisar-portal"


def _key(kid: str):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    return private, {**jwk, "kid": kid, "use": "sig", "alg": "RS256"}


KEY1, JWK1 = _key("k1")
KEY2, JWK2 = _key("k2")


class FakeKeycloak:
    def __init__(self):
        self.jwks = [JWK1]
        self.id_token = ""
        self.token_status = 200
        self.cert_calls = 0
        self.token_forms: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/certs"):
            self.cert_calls += 1
            return httpx.Response(200, json={"keys": self.jwks})
        if request.url.path.endswith("/token"):
            self.token_forms.append({k: v[0] for k, v in parse_qs(request.content.decode()).items()})
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"id_token": self.id_token, "access_token": "x"})
        return httpx.Response(404)


def _token(login: LoginState, key=KEY1, kid="k1", alg="RS256", **override) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": CLIENT, "sub": "kc-1", "iat": now, "exp": now + 300,
              "nonce": login.nonce, "email": "a@acme.test", "email_verified": True, **override}
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=alg, headers={"kid": kid})


@pytest.fixture
def kc():
    return FakeKeycloak()


@pytest.fixture
async def oidc(kc):
    async with httpx.AsyncClient(transport=httpx.MockTransport(kc)) as client:
        yield KeycloakOIDC(client, public_url="http://kc.test", internal_url="http://kc.internal",
                           realm="hisar", client_id=CLIENT, client_secret="sir",
                           redirect_uri="http://api.test/auth/callback", post_logout_uri="http://portal.test/")


@pytest.fixture
def login():
    return LoginState.new("/x")


async def test_valid_token(oidc, kc, login):
    kc.id_token = _token(login)
    c = await oidc.exchange_code("kod", login)
    assert (c.subject, c.email, c.email_verified) == ("kc-1", "a@acme.test", True)


async def test_code_exchange_sends_pkce_verifier_and_secret(oidc, kc, login):
    kc.id_token = _token(login)
    await oidc.exchange_code("kod", login)
    form = kc.token_forms[0]
    assert form["code_verifier"] == login.code_verifier
    assert form["client_secret"] == "sir"
    assert form["redirect_uri"] == "http://api.test/auth/callback"


def test_authorization_url_uses_pkce_s256_and_public_host(oidc, login):
    url = urlparse(oidc.authorization_url(login, register=True))
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert url.netloc == "kc.test"     # tarayıcı genel adrese gider, iç adrese değil
    assert q["code_challenge"] == login.code_challenge and q["code_challenge_method"] == "S256"
    assert q["state"] == login.oidc_state and q["nonce"] == login.nonce
    assert q["scope"] == "openid email profile" and q["prompt"] == "create"
    assert q["ui_locales"] == "tr"
    q = parse_qs(urlparse(oidc.authorization_url(login, register=False, lang="en")).query)
    assert q["ui_locales"] == ["en"] and "prompt" not in q
    assert parse_qs(urlparse(oidc.authorization_url(login, register=False, lang="de")).query)["ui_locales"] == ["tr"]


@pytest.mark.parametrize("override", [
    {"iss": "http://kotu.test/realms/hisar"},
    {"aud": "baska-istemci"},
    {"exp": int(time.time()) - 60},
    {"sub": None},
    {"nonce": "baska-nonce"},
])
async def test_tampered_claims_rejected(oidc, kc, login, override):
    kc.id_token = _token(login, **override)
    with pytest.raises(AppError) as exc:
        await oidc.exchange_code("kod", login)
    assert exc.value.code == "invalid_login_state"


async def test_signature_from_unknown_key_rejected(oidc, kc, login):
    kc.id_token = _token(login, key=KEY2, kid="k1")   # kid tanıdık, imza yabancı
    with pytest.raises(AppError):
        await oidc.exchange_code("kod", login)


async def test_alg_none_rejected(oidc, kc, login):
    kc.id_token = jwt.encode({"iss": ISSUER, "aud": CLIENT, "sub": "x", "nonce": login.nonce,
                              "iat": int(time.time()), "exp": int(time.time()) + 60},
                             key=None, algorithm="none", headers={"kid": "k1"})
    with pytest.raises(AppError):
        await oidc.exchange_code("kod", login)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


async def test_hs256_with_public_key_rejected(oidc, kc, login):
    """Algoritma karışıklığı saldırısı: açık anahtarın PEM'i HMAC sırrı yapılır (elle imzalanır)."""
    pem = KEY1.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "k1"}).encode())
    payload = _b64(json.dumps({"iss": ISSUER, "aud": CLIENT, "sub": "x", "nonce": login.nonce,
                               "iat": int(time.time()), "exp": int(time.time()) + 60}).encode())
    sig = _b64(hmac.new(pem, f"{header}.{payload}".encode(), hashlib.sha256).digest())
    kc.id_token = f"{header}.{payload}.{sig}"
    with pytest.raises(AppError):
        await oidc.exchange_code("kod", login)


async def test_key_rotation_refetches_jwks_once(oidc, kc, login):
    """Dönüşümden sonra yeni kid ile gelen token JWKS'i bir kez yeniler. Son yenilemeden bu
    yana 30 sn geçmemişse reddedilir (Y6 bedeli: dönüşüm anında en çok 30 sn)."""
    kc.id_token = _token(login)
    await oidc.exchange_code("kod", login)
    keys, fetched_at = oidc._jwks._sets[oidc.realm]
    oidc._jwks._sets[oidc.realm] = (keys, fetched_at - 31)     # zaman geçti
    kc.jwks = [JWK1, JWK2]
    kc.id_token = _token(login, key=KEY2, kid="k2")
    assert (await oidc.exchange_code("kod", login)).subject == "kc-1"
    assert kc.cert_calls == 2


async def test_used_code_maps_to_invalid_login(oidc, kc, login):
    kc.token_status = 400
    with pytest.raises(AppError) as exc:
        await oidc.exchange_code("kod", login)
    assert exc.value.code == "invalid_login_state"


async def test_keycloak_down(login):
    def down(request):
        raise httpx.ConnectError("yok")
    async with httpx.AsyncClient(transport=httpx.MockTransport(down)) as client:
        oidc = KeycloakOIDC(client, public_url="http://kc.test", internal_url="http://kc.test", realm="hisar",
                            client_id=CLIENT, client_secret="s", redirect_uri="r", post_logout_uri="p")
        with pytest.raises(AppError) as exc:
            await oidc.exchange_code("kod", login)
    assert exc.value.code == "identity_unavailable"


BACKCHANNEL = {"http://schemas.openid.net/event/backchannel-logout": {}}


def _logout_token(key=KEY1, **override) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": CLIENT, "iat": now, "sid": "kc-oturum", "sub": "kc-1",
              "events": BACKCHANNEL, "jti": "j1", **override}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256",
                      headers={"kid": "k1"})


async def test_logout_token_valid(oidc):
    c = await oidc.verify_logout_token(_logout_token())
    assert (c.idp_session_id, c.subject) == ("kc-oturum", "kc-1")


@pytest.mark.parametrize("override", [
    {"events": None}, {"events": {"baska-olay": {}}}, {"nonce": "x"},
    {"aud": "baska"}, {"iss": "http://kotu"}, {"sid": None, "sub": None},
])
async def test_logout_token_rejected(oidc, override):
    with pytest.raises(AppError):
        await oidc.verify_logout_token(_logout_token(**override))


async def test_logout_token_wrong_signature(oidc):
    with pytest.raises(AppError):
        await oidc.verify_logout_token(_logout_token(key=KEY2))


def test_logout_url_hint(oidc):
    q = parse_qs(urlparse(oidc.logout_url("tok")).query)
    assert q["id_token_hint"] == ["tok"] and q["client_id"] == [CLIENT]
    assert "id_token_hint" not in oidc.logout_url(None)


async def test_exchange_returns_sid_and_raw_id_token(oidc, kc, login):
    kc.id_token = _token(login, sid="kc-s-9")
    c = await oidc.exchange_code("kod", login)
    assert c.idp_session_id == "kc-s-9" and c.id_token == kc.id_token


async def test_multi_audience_requires_azp(oidc, kc, login):
    """OIDC Core 3.1.3.7: birden fazla aud varsa azp bizim istemcimiz olmalı (Ö7)."""
    kc.id_token = _token(login, aud=[CLIENT, "baska-istemci"], azp="baska-istemci")
    with pytest.raises(AppError):
        await oidc.exchange_code("kod", login)
    kc.id_token = _token(login, aud=[CLIENT, "baska-istemci"], azp=CLIENT)
    assert (await oidc.exchange_code("kod", login)).subject == "kc-1"


async def test_jwks_cached_across_logins(oidc, kc):
    for _ in range(3):
        login = LoginState.new("/")
        kc.id_token = _token(login)
        await oidc.exchange_code("kod", login)
    assert kc.cert_calls == 1


async def test_unknown_kid_does_not_hammer_keycloak(oidc, kc, login):
    """Y6: bilinmeyen kid her seferinde JWKS çektirmez (en çok 30 sn'de bir)."""
    kc.id_token = _token(login)
    await oidc.exchange_code("kod", login)
    for _ in range(5):
        with pytest.raises(AppError):
            await oidc.verify_logout_token(jwt.encode(
                {"iss": ISSUER, "aud": CLIENT, "iat": int(time.time()), "sid": "s", "events": BACKCHANNEL},
                KEY2, algorithm="RS256", headers={"kid": "yabanci"}))
    assert kc.cert_calls == 1
