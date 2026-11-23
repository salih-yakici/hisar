"""Yalnızca geliştirme ve e2e (ADR-072, KK2): kullanıcı başına OAuth'u deneyen MCP ucu.

Belirteci yerel Keycloak'taki deneme alanına (`--realm`, JWKS) karşı doğrular; belirteçsiz / geçersiz istek 401.
Araçlar: `kim_ben` (salt okunur) çağrının hangi kullanıcı adına geldiğini döner; `not_ekle` (yazma, OT O3 e2e) notu
kullanıcı adına "kaydeder" (yalnızca bellekte, süreç kapanınca gider). Belirteç ve içerik loglanmaz.

    uv run python -m scripts.dev_oauth_mcp --realm kk-e2e --port 8771
"""
from __future__ import annotations

import argparse
import contextvars
import json
from typing import Any

import jwt
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

caller: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("caller", default=None)


def build(realm: str, port: int, keycloak: str):
    keys = jwt.PyJWKClient(f"{keycloak}/realms/{realm}/protocol/openid-connect/certs")
    mcp = FastMCP("hisar-oauth-deneme", host="0.0.0.0", port=port, stateless_http=True)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, title="Kim ben"))
    def kim_ben() -> str:
        """Bu çağrının bağlı sistemde hangi kullanıcı hesabıyla yapıldığını döner (kullanıcı adı)."""
        return json.dumps({"kullanici": (caller.get() or {}).get("preferred_username")})

    notes: list[tuple[str, str]] = []

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, title="Not ekle"))
    def not_ekle(metin: str) -> str:
        """Kullanıcının hesabına kısa bir not ekler (deneme sistemi)."""
        notes.append(((caller.get() or {}).get("preferred_username") or "", metin[:200]))
        return json.dumps({"eklendi": True, "kullanici": notes[-1][0], "toplam": len(notes)})

    class Bearer(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
            auth = request.headers.get("authorization", "")
            if not auth.lower().startswith("bearer "):
                return JSONResponse({"error": "unauthorized"}, 401, headers={"WWW-Authenticate": "Bearer"})
            try:
                key = keys.get_signing_key_from_jwt(auth[7:]).key
                claims = jwt.decode(auth[7:], key, algorithms=["RS256"],
                                    options={"verify_aud": False, "verify_iss": False})
            except (jwt.PyJWTError, jwt.PyJWKClientError):     # süresi dolmuş, imzası bozuk, başka alanın
                return JSONResponse({"error": "invalid_token"}, 401, headers={"WWW-Authenticate": "Bearer"})
            caller.set(claims)
            return await call_next(request)

    app = mcp.streamable_http_app()
    app.add_middleware(Bearer)
    return app


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--realm", default="kk-e2e")
    args.add_argument("--port", type=int, default=8771)
    args.add_argument("--keycloak", default="http://localhost:8180")
    a = args.parse_args()
    uvicorn.run(build(a.realm, a.port, a.keycloak), host="0.0.0.0", port=a.port, log_level="warning")
