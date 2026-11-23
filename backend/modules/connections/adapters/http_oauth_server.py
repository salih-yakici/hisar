"""OAuthServer'ın httpx uygulaması (ADR-072): keşif ve istemci kaydı resmî `mcp` SDK'sının yardımcılarıyla
(RFC 9728 korunan kaynak → RFC 8414 / OIDC yetki sunucusu; yoksa MCP 2025-03-26 kök yolu; RFC 7591 DCR).

Bütün dış istekler çıkış vekilinden (mcp-egress: iç / özel adres yok, yalnızca 443); geliştirme ana makineleri
(MCP_DEV_HOSTS) doğrudan ve http olabilir. Yönlendirme izlenmez, ortamdaki vekil ayarına güvenilmez. Belirteç
yanıtı yalnızca bellekte döner; hata iletisinde sağlayıcının gövdesi yok (sır içerebilir).
"""
from __future__ import annotations

import logging
from http import HTTPStatus
from urllib.parse import urlsplit

import httpx
from mcp.client.auth.utils import (
    build_oauth_authorization_server_metadata_discovery_urls,
    build_protected_resource_metadata_discovery_urls,
    extract_resource_metadata_from_www_auth,
    handle_auth_metadata_response,
    handle_protected_resource_response,
    handle_registration_response,
)
from mcp.shared.auth import OAuthClientMetadata, OAuthToken
from pydantic import AnyUrl

from hisar_core.errors import AppError
from modules.connections.domain.oauth import AuthServer, OAuthClient, Tokens

log = logging.getLogger("hisar.mcp")
USER_AGENT = "Hisar-MCP-OAuth/1"
_UNSUPPORTED = ("mcp_oauth_unsupported", 422, "Bu sistem kullanıcı başına girişi (OAuth) duyurmuyor; istemci "
                "bilgisini elle gir ya da kurum hesabıyla bağla")
_REGISTRATION = ("mcp_oauth_registration_failed", 422,
                 "Sistem otomatik istemci kaydını kabul etmedi; OAuth istemci kimliğini ve sırrını elle gir")
_EXCHANGE = ("mcp_oauth_exchange_failed", 502, "Bağlı sistem girişi tamamlamadı; yeniden dene")


class HttpOAuthServer:
    def __init__(self, egress: httpx.AsyncClient, direct: httpx.AsyncClient,
                 dev_hosts: frozenset[str] = frozenset()) -> None:
        """`egress`: çıkış vekilli istemci; `direct`: yalnızca geliştirme ana makineleri için."""
        self._egress, self._direct, self._dev = egress, direct, dev_hosts

    def _client(self, url: str) -> httpx.AsyncClient:
        parts = urlsplit(url)
        if parts.hostname in self._dev and parts.scheme in ("http", "https"):
            return self._direct
        if parts.scheme != "https":
            raise AppError("validation_error", 422, "Yetki sunucusu adresi https olmalı")
        return self._egress

    async def _send(self, request: httpx.Request) -> httpx.Response:
        try:
            return await self._client(str(request.url)).send(request, follow_redirects=False)
        except httpx.HTTPError:
            raise AppError("mcp_unreachable", 502, "Yetki sunucusuna ulaşılamadı") from None

    async def _get(self, url: str) -> httpx.Response:
        return await self._send(httpx.Request("GET", url, headers={"User-Agent": USER_AGENT,
                                                                    "Accept": "application/json"}))

    async def discover(self, mcp_url: str) -> AuthServer:
        www = None
        probe = await self._send(httpx.Request(
            "POST", mcp_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/event-stream",
                                      "Content-Type": "application/json"},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "hisar", "version": "1"}}}))
        if probe.status_code == HTTPStatus.UNAUTHORIZED:
            www = extract_resource_metadata_from_www_auth(probe)
        resource = auth_url = None
        scopes: tuple[str, ...] = ()
        for url in build_protected_resource_metadata_discovery_urls(www, mcp_url):
            prm = await handle_protected_resource_response(await self._get(url))
            if prm is not None:
                resource = str(prm.resource)
                auth_url = str(prm.authorization_servers[0]) if prm.authorization_servers else None
                scopes = tuple(prm.scopes_supported or ())
                break
        for url in build_oauth_authorization_server_metadata_discovery_urls(auth_url, mcp_url):
            go_on, meta = await handle_auth_metadata_response(await self._get(url))
            if meta is not None:
                return AuthServer(
                    issuer=str(meta.issuer), authorization_endpoint=str(meta.authorization_endpoint),
                    token_endpoint=str(meta.token_endpoint),
                    registration_endpoint=str(meta.registration_endpoint) if meta.registration_endpoint else None,
                    scopes=scopes or tuple(meta.scopes_supported or ()), resource=resource)
            if not go_on:
                break
        raise AppError(*_UNSUPPORTED)

    async def register(self, server: AuthServer, redirect_uri: str, client_name: str,
                       scopes: tuple[str, ...]) -> tuple[str, str | None]:
        if not server.registration_endpoint:
            raise AppError(*_REGISTRATION)
        metadata = OAuthClientMetadata(redirect_uris=[AnyUrl(redirect_uri)], client_name=client_name,
                                       grant_types=["authorization_code", "refresh_token"], response_types=["code"],
                                       token_endpoint_auth_method="client_secret_post",
                                       scope=" ".join(scopes) or None)
        request = httpx.Request("POST", server.registration_endpoint,
                                json=metadata.model_dump(by_alias=True, mode="json", exclude_none=True),
                                headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            info = await handle_registration_response(await self._send(request))
        except AppError:
            raise
        except Exception:             # kayıt reddi / bozuk yanıt; gövde iletiye girmez (log mesajsız tür ve iz)
            log.warning("mcp.oauth_registration_failed", exc_info=True)
            raise AppError(*_REGISTRATION) from None
        return info.client_id or "", info.client_secret

    async def exchange(self, client: OAuthClient, secret: str | None, code: str, verifier: str,
                       redirect_uri: str, resource: str | None) -> Tokens:
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                "code_verifier": verifier, "client_id": client.client_id}
        if secret:
            form["client_secret"] = secret
        if resource:
            form["resource"] = resource
        response = await self._send(httpx.Request("POST", client.token_endpoint, data=form,
                                                  headers={"User-Agent": USER_AGENT, "Accept": "application/json"}))
        if response.status_code != HTTPStatus.OK:
            log.warning("mcp.oauth_exchange_failed", extra={"status": response.status_code})
            raise AppError(*_EXCHANGE)
        try:
            token = OAuthToken.model_validate_json(response.content)
        except ValueError:
            raise AppError(*_EXCHANGE) from None
        return Tokens(token.access_token, token.refresh_token, token.expires_in,
                      tuple((token.scope or "").split()))
