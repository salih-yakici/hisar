"""OAuthFlows'un Redis uygulaması (ADR-072): `oauth:<state özeti>` anahtarı, kısa ömürlü, okununca silinir (GETDEL).
Anahtarda `state`in kendisi değil SHA-256 özeti durur; değerde sır yok (PKCE doğrulayıcı tek kullanımlık)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict

from redis.asyncio import Redis

from modules.connections.domain.oauth import FlowState

PREFIX = "oauth:"


def _key(state: str) -> str:
    return PREFIX + hashlib.sha256(state.encode()).hexdigest()


class RedisOAuthFlows:
    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def put(self, state: str, flow: FlowState, ttl_s: int) -> None:
        await self._r.set(_key(state), json.dumps(asdict(flow)), ex=ttl_s)

    async def pop(self, state: str) -> FlowState | None:
        raw = await self._r.getdel(_key(state))
        if not raw:
            return None
        try:
            return FlowState(**json.loads(raw))
        except (TypeError, ValueError):
            return None
