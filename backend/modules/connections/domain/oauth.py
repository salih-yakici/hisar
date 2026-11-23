"""Kullanıcı başına OAuth (ADR-072, KK2): saf kurallar — kimlik kipi, PKCE, `state`, dönüş adresi.

Akış portal güdümlüdür: portal yetki adresini kurar (PKCE S256 + `state`), sağlayıcı kullanıcıyı portalın geri dönüş
ucuna gönderir, portal kodu belirtece çevirir ve belirteci kullanıcının anahtarıyla geçide kaydeder. Belirteç
Hisar veritabanına yazılmaz (LiteLLM saklar ve yeniler); burada yalnızca istemci bilgisi ve kısa ömürlü akış durumu.
"""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

from hisar_core.errors import AppError
from modules.connections.contract import IdentityMode

FLOW_TTL_S = 600                 # başlat → geri dönüş arası en çok 10 dk
SCOPES_MAX = 30


@dataclass(frozen=True)
class OAuthClient:
    """Bağlantının OAuth istemcisi (göç 0062). Sır yalnızca şifreli (`client_secret_enc`)."""
    issuer: str | None
    authorization_endpoint: str
    token_endpoint: str
    registration: str            # dcr | manual
    client_id: str
    client_secret_enc: str | None
    scopes: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuthServer:
    """Keşfedilen yetki sunucusu (RFC 9728 → RFC 8414 / OIDC; yoksa MCP 2025-03-26 kök yolu)."""
    issuer: str | None
    authorization_endpoint: str
    token_endpoint: str
    registration_endpoint: str | None
    scopes: tuple[str, ...] = ()
    resource: str | None = None      # RFC 9728 korunan kaynak (varsa yetki isteğinde `resource`, RFC 8707)


@dataclass(frozen=True, repr=False)
class Tokens:
    """Kod değişiminin sonucu; yalnızca bellekte, hemen geçide gider (loglanmaz, `repr` belirteç göstermez)."""
    access_token: str
    refresh_token: str | None
    expires_in: int | None
    scopes: tuple[str, ...] = ()

    def __repr__(self) -> str:
        return f"Tokens(refresh={'var' if self.refresh_token else 'yok'}, expires_in={self.expires_in})"


@dataclass(frozen=True)
class FlowState:
    """Başlat ile geri dönüş arasında Redis'te (kısa ömürlü, tek kullanımlık). Sır yok; doğrulayıcı PKCE'nin."""
    tenant_id: str
    connection_id: str
    subject: str
    verifier: str
    return_to: str


def check_mode(mode: str) -> IdentityMode:
    if mode not in tuple(IdentityMode):
        raise AppError("validation_error", 422, "Kimlik kipi: tenant, user ya da mixed")
    return IdentityMode(mode)


def user_server_name(server_name: str) -> str:
    """Karma kipte kullanıcı kimlikli ikinci sunucunun adı (LiteLLM adında `-` yok, araç öneki ayracı)."""
    return f"{server_name}_k"


def pkce() -> tuple[str, str]:
    """(doğrulayıcı, S256 meydan okuması) — RFC 7636."""
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def new_state() -> str:
    return secrets.token_urlsafe(32)


def authorize_url(server_endpoint: str, client_id: str, redirect_uri: str, state: str, challenge: str,
                  scopes: tuple[str, ...], resource: str | None) -> str:
    query = {"response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri, "state": state,
             "code_challenge": challenge, "code_challenge_method": "S256"}
    if scopes:
        query["scope"] = " ".join(scopes)
    if resource:
        query["resource"] = resource           # RFC 8707: belirteç bu MCP sunucusuna bağlansın
    sep = "&" if urlsplit(server_endpoint).query else "?"
    return f"{server_endpoint}{sep}{urlencode(query)}"


_RETURN = re.compile(r"^/[A-Za-z0-9\-._~/?=&%]*$")


def safe_return(path: str | None) -> str:
    """Akış sonrası dönülecek portal yolu: yalnızca göreli yol (açık yönlendirme yok)."""
    value = (path or "").strip()
    if not value or not _RETURN.fullmatch(value) or value.startswith("//") or len(value) > 300:  # noqa: PLR2004 DZ2 taban (ADR-094)
        return "/"
    return value


def clean_scopes(raw: list[str] | tuple[str, ...] | None) -> tuple[str, ...]:
    scopes = tuple(dict.fromkeys(s.strip() for s in (raw or ()) if s and s.strip()))
    if len(scopes) > SCOPES_MAX or any(len(s) > 200 or not re.fullmatch(r"[\x21\x23-\x5b\x5d-\x7e]+", s)  # noqa: PLR2004 DZ2 taban (ADR-094)
                                       for s in scopes):
        raise AppError("validation_error", 422, "Kapsamlar geçersiz")
    return scopes
