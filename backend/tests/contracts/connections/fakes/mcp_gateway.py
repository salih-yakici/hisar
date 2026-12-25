"""connections sözleşme sahtesi: `FakeMcpGateway` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeMcpGateway:
    """LiteLLM MCP geçidi yerine: sunucular, araçları ve takım izinleri."""

    def __init__(self) -> None:
        from modules.connections.contract import McpTool
        self.servers: dict[str, dict] = {}                      # server_id → {name, url, auth, secret}
        self.team_permissions: dict[str, dict] = {}
        self.tools = [McpTool("izin_bakiyesi", "İzin bakiyesi", "Kalan izin", True),
                      McpTool("izin_talebi_olustur", "İzin talebi", "Talep oluşturur", False)]
        self.unreachable = False
        self.probes: list[tuple[str, str | None]] = []          # (sunucu adı, kişi) — sağlık yoklaması
        self.outcomes: dict[str, object] = {}                   # sunucu adı → (sonuç, ms) ya da istisna

    async def create_server(self, server_id, server_name, url, auth, secret, description):
        """LiteLLM gibi: çağıranın kimliğiyle; aynı kimlik yeniden gelirse kayıt değişmez (idempotent, DZ3 A3)."""
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": auth, "secret": secret})

    async def update_credentials(self, server_id, server_name, url, auth, secret, description):
        self.servers[server_id] |= {"auth": auth, "secret": secret}

    async def delete_server(self, server_id):
        self.servers.pop(server_id, None)

    async def list_tools(self, server_name):
        if self.unreachable:
            raise AppError("mcp_unreachable", 502, "x")
        if getattr(self, "auth_failed", False):
            raise AppError("mcp_auth_failed", 502, "x")
        return list(self.tools)

    async def probe(self, server_name, timeout_s, subject=None):
        from modules.connections.ports import GatewayProbe
        self.probes.append((server_name, subject))
        result = self.outcomes.get(server_name, ("ok", 40))
        if isinstance(result, Exception):
            raise result
        return GatewayProbe(*result)

    async def probe_as(self, server_name, server_id, subject, timeout_s):
        if (server_id, subject) not in self.__dict__.get("user_tokens", {}):
            raise AppError("mcp_user_auth_required", 409, "x")
        return await self.probe(server_name, timeout_s, subject)

    async def set_team_permissions(self, team_id, permissions):
        self.team_permissions[team_id] = dict(permissions)

    # ADR-072: kullanıcı başına OAuth sunucusu ve belirteçler (server_id, kimlik) → belirteç
    async def create_oauth_server(self, server_id, server_name, url, client, secret, description):
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": "oauth2", "client": client,
                                            "secret": secret})

    async def store_user_token(self, server_id, subject, tokens):
        self.__dict__.setdefault("user_tokens", {})[(server_id, subject)] = tokens

    async def delete_user_token(self, server_id, subject):
        self.__dict__.setdefault("user_tokens", {}).pop((server_id, subject), None)
        self.__dict__.setdefault("revoked", []).append((server_id, subject))

    async def list_tools_as(self, server_name, server_id, subject):
        if (server_id, subject) not in self.__dict__.get("user_tokens", {}):
            raise AppError("mcp_user_auth_required", 409, "x")
        return await self.list_tools(server_name)
