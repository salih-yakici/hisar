"""Kullanıcı / karma kip bağlantının OAuth istemcisi (ADR-072, KK2): yönetici girdiyse o (K4), değilse keşif + DCR.

Adresler https (geliştirme ana makinesi hariç); belirteç adresi sunucu tarafında çağrılır, iç adres denetimi burada
da yapılır (çıkış vekili yine reddeder). İstemci sırrı yalnızca şifreli saklanır.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError
from hisar_core.urls import check_resolved, clean_url
from modules.connections.domain.oauth import OAuthClient, clean_scopes
from modules.connections.ports import HostResolver, OAuthServer


async def resolve_client(oauth: OAuthServer | None, *, can_seal: bool, redirect_uri: str, resolver: HostResolver,
                         dev_hosts: frozenset[str], url: str, name: str,
                         manual: dict[str, Any]) -> tuple[OAuthClient, str | None]:
    """(istemci, sır ya da None). `manual`: client_id, client_secret, authorization_endpoint, token_endpoint,
    scopes — adresler boşsa keşiften."""
    if oauth is None or not can_seal or not redirect_uri:
        raise AppError("mcp_oauth_unsupported", 422, "Kullanıcı başına giriş bu kurulumda kapalı")
    scopes = clean_scopes(manual.get("scopes"))
    client_id = (manual.get("client_id") or "").strip()[:300]
    authorize = (manual.get("authorization_endpoint") or "").strip()
    token = (manual.get("token_endpoint") or "").strip()
    if (authorize or token) and not client_id:
        raise AppError("validation_error", 422, "Elle adres girildiyse istemci kimliği de gerekli")
    found = None
    if not (authorize and token):
        found = await oauth.discover(url)
        authorize, token = found.authorization_endpoint, found.token_endpoint
        scopes = scopes or found.scopes
    authorize, token = clean_url(authorize, dev_hosts), clean_url(token, dev_hosts)
    host = urlsplit(token).hostname or ""
    if host not in dev_hosts:
        check_resolved(await resolver.resolve(host))
    issuer = found.issuer if found else None
    if client_id:
        secret = (manual.get("client_secret") or "").strip() or None
        return OAuthClient(issuer, authorize, token, "manual", client_id, None, scopes), secret
    assert found is not None
    client_id, secret = await oauth.register(found, redirect_uri, f"Hisar · {name}", scopes)
    return OAuthClient(issuer, authorize, token, "dcr", client_id, None, scopes), secret


async def sealed(client: OAuthClient, secret: str | None, connection_id: UUID, box: Crypto | None) -> OAuthClient:
    """Sır şifrelenir; bağlam bağlantı kimliği (başka bağlantıya taşınamaz)."""
    if not secret:
        return client
    assert box is not None
    return OAuthClient(client.issuer, client.authorization_endpoint, client.token_endpoint, client.registration,
                       client.client_id, await box.seal(secret, f"oauth:{connection_id}"), client.scopes)
