"""McpGateway'in LiteLLM uygulaması (ADR-021), master key yalnızca portal-api'de.

Araç keşfi MCP protokol ucundan (`/<sunucu>/mcp`): REST listesi readOnlyHint'i düşürüyor (ölçüldü, LiteLLM 1.103).
Oturum ve taşıma `langchain-mcp-adapters`'ın (`create_session`, resmî `mcp` SDK'sı; H20 adım 6). LiteLLM'in sunucuya
giden bağlantısı mcp-egress vekilinden geçer.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Any, TypeGuard

import httpx
from langchain_mcp_adapters.sessions import StreamableHttpConnection, create_session
from mcp.types import ListToolsResult

from hisar_core.errors import AppError, Shared
from modules.connections.contract import MCP_CALL_TIMEOUT_S, MCP_UNREACHABLE, MCP_USER_AUTH_REQUIRED, McpTool
from modules.connections.domain.mcp import schema_tokens
from modules.connections.domain.oauth import OAuthClient, Tokens
from modules.connections.ports import GatewayProbe

log = logging.getLogger("hisar.mcp")
ADMIN_TIMEOUT_S = 40          # geçidin MCP yönetim ucu (sunucu kaydı araç listesini çekerken bekler)

_AUTH_FAILED = ("mcp_auth_failed", 502,
                "Bağlı sistem kimlik bilgisini reddetti; kullanıcı adı / anahtarı kontrol edip güncelle")
_REJECTED = ("mcp_server_rejected", 502, "Model geçidi MCP sunucu kaydını reddetti")
_AUTH = {"none": "none", "bearer": "bearer_token", "api_key": "api_key", "basic": "basic"}


class LiteLLMMcp:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str,
                 mcp_client_factory: Any = None) -> None:
        """`mcp_client_factory`: MCP oturumunun httpx istemcisini kuran işlev (testte sahte taşıma)."""
        self._client, self._base, self._factory = client, base_url, mcp_client_factory
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def create_server(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                            description: str) -> None:
        body: dict[str, Any] = {"server_id": server_id, "server_name": server_name, "alias": server_name,
                      "description": description[:200], "transport": "http", "url": url, "auth_type": _AUTH[auth],
                      "allow_all_keys": False, "timeout": MCP_CALL_TIMEOUT_S}          # hiçbir anahtara açık değil
        if auth != "none":
            body["credentials"] = {"auth_value": secret or ""}
        await self._create(server_id, body)

    async def _create(self, server_id: str, body: dict[str, Any]) -> None:
        """Çağıranın kimliğiyle kayıt (DZ3 A3). LiteLLM var olan kimlikte 400 döner (v1.103.4'te ölçüldü; v1.103.11'de
        tekrar kayıt canlı testte geçti); 400 başka doğrulama hatasında da döndüğü için ileti okunmaz, sunucunun
        varlığı ayrıca sorulur."""
        r = await self._call("POST", "/v1/mcp/server", json=body)
        if r.status_code in (200, 201):
            return
        if r.status_code == HTTPStatus.BAD_REQUEST:
            if (await self._call("GET", f"/v1/mcp/server/{server_id}")).status_code == HTTPStatus.OK:
                return
            raise AppError(*_REJECTED)
        raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def update_credentials(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                                 description: str) -> None:
        """Kimlik bilgisini değiştir (bağlantı silinmeden). Sunucu yine hiçbir anahtara açık değil."""
        body: dict[str, Any] = {"server_id": server_id, "server_name": server_name, "alias": server_name,
                      "description": description[:200], "transport": "http", "url": url, "auth_type": _AUTH[auth],
                      "allow_all_keys": False, "timeout": MCP_CALL_TIMEOUT_S}
        if auth != "none":
            body["credentials"] = {"auth_value": secret or ""}
        r = await self._call("PUT", "/v1/mcp/server", json=body)
        if r.status_code not in (200, 201, 202):                    # LiteLLM güncellemede 202 döner (ölçüldü)
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def create_oauth_server(self, server_id: str, server_name: str, url: str, client: OAuthClient,
                                  secret: str | None, description: str) -> None:
        """Kullanıcı başına OAuth sunucusu (ADR-072): belirteci geçit kullanıcının `user_id`'sine bağlı saklar ve
        süresi dolunca bu istemciyle yeniler (KK0 ölçümü). Sunucu yine hiçbir anahtara açık değil."""
        credentials: dict[str, Any] = {"client_id": client.client_id, "scopes": list(client.scopes)}
        if secret:
            credentials["client_secret"] = secret
        await self._create(server_id, {
            "server_id": server_id, "server_name": server_name, "alias": server_name,
            "description": description[:200], "transport": "http", "url": url, "auth_type": "oauth2",
            "oauth2_flow": "authorization_code", "authorization_url": client.authorization_endpoint,
            "token_url": client.token_endpoint, "credentials": credentials, "allow_all_keys": False,
            "timeout": MCP_CALL_TIMEOUT_S})

    async def store_user_token(self, server_id: str, subject: str, tokens: Tokens) -> None:
        """Belirteç kullanıcının adına geçide (uç yalnızca çağıranın kendi kimliğine yazar: kısa ömürlü anahtar)."""
        async with self._user_key(subject, server_id) as key:
            body: dict[str, Any] = {"access_token": tokens.access_token, "refresh_token": tokens.refresh_token,
                          "expires_in": tokens.expires_in}
            if tokens.scopes:
                body["scopes"] = list(tokens.scopes)
            r = await self._call("POST", f"/v1/mcp/server/{server_id}/oauth-user-credential",
                                 json={k: v for k, v in body.items() if v is not None},
                                 headers={"Authorization": f"Bearer {key}"})
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def delete_user_token(self, server_id: str, subject: str) -> None:
        r = await self._call("DELETE", f"/v1/mcp/server/{server_id}/oauth-user-credential",
                             params={"user_id": subject})
        if r.status_code not in (200, 204, 404):
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def list_tools_as(self, server_name: str, server_id: str, subject: str) -> list[McpTool]:
        """Kullanıcı kipindeki bağlantının araçları: kurum kimliği yok, bağlayan yöneticinin kendi belirteciyle."""
        async with self._user_key(subject, server_id) as key:
            return await self._list(server_name, {"Authorization": f"Bearer {key}"}, user=True)

    @asynccontextmanager
    async def _user_key(self, subject: str, server_id: str):
        """Yalnızca bu sunucuya izinli, 2 dk ömürlü, kullanıcı kimlikli anahtar; iş bitince silinir."""
        r = await self._call("POST", "/key/generate", json={
            "user_id": subject, "duration": "120s", "key_alias": f"hisar-mcp-oauth-{secrets.token_hex(4)}",
            "object_permission": {"mcp_servers": [server_id]}, "metadata": {"purpose": "mcp-oauth"}})
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        body = r.json()
        try:
            yield body["key"]
        finally:
            ref = body.get("token") or body.get("token_id")
            if ref:
                try:
                    await self._call("POST", "/key/delete", json={"keys": [ref]})
                except AppError:
                    log.warning("mcp.oauth_key_cleanup_deferred")      # 2 dk sonra zaten geçersiz

    async def delete_server(self, server_id: str) -> None:
        r = await self._call("DELETE", f"/v1/mcp/server/{server_id}")
        if r.status_code not in (200, 202, 204, 404):
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def list_tools(self, server_name: str) -> list[McpTool]:
        return await self._list(server_name, dict(self._headers))

    async def probe(self, server_name: str, timeout_s: float) -> GatewayProbe:
        return await self._probe(server_name, dict(self._headers), timeout_s)

    async def probe_as(self, server_name: str, server_id: str, subject: str, timeout_s: float) -> GatewayProbe:
        async with self._user_key(subject, server_id) as key:
            return await self._probe(server_name, {"Authorization": f"Bearer {key}"}, timeout_s, user=True)

    async def _probe(self, server_name: str, headers: dict[str, Any], timeout_s: float, *,
                     user: bool = False) -> GatewayProbe:
        """Yalnızca geçidin sunucu için bildirdiği sonuç sayılır. Süre dolarsa yavaş olan geçit mi sunucu mu
        bilinmez; sonuç kaydı yoksa boş liste "çalışıyor" demek değildir: ikisi de `mcp_unreachable`."""
        started = time.monotonic()
        try:
            async with asyncio.timeout(timeout_s):
                listed = await self._listed(server_name, headers, user=user)
        except TimeoutError:
            raise AppError(*MCP_UNREACHABLE) from None
        outcome = _outcome(listed, server_name)
        if not outcome.get("status"):
            raise AppError(*MCP_UNREACHABLE)
        refused = outcome.get("http_status") in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN)
        return GatewayProbe("auth_required" if refused else str(outcome["status"]),
                            int((time.monotonic() - started) * 1000))

    async def _listed(self, server_name: str, headers: dict[str, Any], *, user: bool) -> ListToolsResult:
        connection: StreamableHttpConnection = {
            "transport": "streamable_http", "url": f"{self._base}/{server_name}/mcp", "headers": headers,
            "timeout": 40}
        if self._factory is not None:
            connection["httpx_client_factory"] = self._factory
        try:
            async with create_session(connection) as session:
                await session.initialize()
                return await session.list_tools()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # kullanıcı belirteci yok / iptal edilmiş (KK2 ölçümü)
            if user and _status(exc) == HTTPStatus.UNAUTHORIZED:
                raise AppError(*MCP_USER_AUTH_REQUIRED) from exc
            raise AppError(*MCP_UNREACHABLE) from exc

    async def _list(self, server_name: str, headers: dict[str, Any], *, user: bool = False) -> list[McpTool]:
        listed = await self._listed(server_name, headers, user=user)
        prefix = f"{server_name}-"
        outcome = _outcome(listed, server_name)                       # 401 ayrı ve anlaşılır hata
        if outcome.get("status") == "auth_required" or outcome.get("http_status") in (401, 403):
            raise AppError(*_AUTH_FAILED)
        if outcome.get("status") not in (None, "ok", "success") and not listed.tools:
            raise AppError(*MCP_UNREACHABLE)
        tools: list[McpTool] = []
        for t in listed.tools:
            annotations = t.annotations
            raw = t.model_dump(by_alias=True, exclude_none=True)
            tools.append(McpTool(name=t.name.removeprefix(prefix),
                                 title=(annotations.title if annotations else None) or t.title,
                                 description=str(t.description or "")[:500],
                                 read_only=bool(annotations and annotations.readOnlyHint is True),
                                 destructive=bool(annotations and annotations.destructiveHint is True),
                                 schema_tokens=schema_tokens(raw.get("inputSchema"), str(raw.get("description") or "")),
                                 input_schema=t.inputSchema))
        return tools

    async def set_team_permissions(self, team_id: str, permissions: dict[str, list[str]]) -> None:
        r = await self._call("POST", "/team/update", json={"team_id": team_id, "object_permission": {
            "mcp_servers": list(permissions), "mcp_tool_permissions": permissions}})
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)

    async def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        kwargs.setdefault("headers", self._headers)
        try:
            return await self._client.request(method, f"{self._base}{path}", timeout=ADMIN_TIMEOUT_S, **kwargs)
        except httpx.HTTPError:
            raise AppError(*MCP_UNREACHABLE) from None


def _outcome(listed: ListToolsResult, server_name: str) -> dict[str, Any]:
    """LiteLLM sunucu hatasını boş araç listesiyle bildirir; nedeni `_meta`'da (`faults/list_outcomes.py`)."""
    meta: dict[str, Any] = listed.meta or {}
    outcomes: dict[str, Any] = meta.get("litellm.ai/server_outcomes") or {}
    return outcomes.get(server_name) or {}


def _is_group(exc: BaseException) -> TypeGuard[BaseExceptionGroup[BaseException]]:
    """`isinstance` istisna grubunun öğe türünü bilinmez bırakır; öğeler her zaman `BaseException`."""
    return isinstance(exc, BaseExceptionGroup)


def _status(exc: BaseException) -> int | None:
    """İstisna ağacındaki (anyio görev grubu iç içe sarar) ilk HTTP durumu."""
    if _is_group(exc):
        return next((s for e in exc.exceptions if (s := _status(e)) is not None), None)
    return getattr(getattr(exc, "response", None), "status_code", None)
