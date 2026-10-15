"""EmbedSessionStore'un Redis uygulaması (ADR-020): gömme oturumu, belirtecin yalnızca özetiyle. Gömme penceresi
bileşimin görünümü (M6 K2)."""
from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

from redis.asyncio import Redis

from apps.portal_api.domain.embed import EmbedSession


class RedisEmbedSessionStore:
    """Gömme oturumları (ADR-020): `embedsess:<belirteç özeti>`; ham belirteç saklanmaz."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None:
        await self._redis.set(f"embedsess:{digest}", json.dumps({
            "tenant_id": str(session.tenant_id), "assistant_id": str(session.assistant_id),
            "assistant_slug": session.assistant_slug, "assistant_name": session.assistant_name,
            "groups": list(session.groups), "restricted": session.restricted, "origins": list(session.origins),
            "expires_at": session.expires_at.isoformat(), "preview": session.preview,
            "user_id": session.user_id, "user_name": session.user_name, "environment": session.environment},
            ensure_ascii=False), ex=ttl_s)

    async def get(self, digest: str) -> EmbedSession | None:
        raw = await self._redis.get(f"embedsess:{digest}")
        if not raw:
            return None
        d = json.loads(raw)
        return EmbedSession(UUID(d["tenant_id"]), UUID(d["assistant_id"]), d["assistant_slug"], d["assistant_name"],
                            tuple(d["groups"]), bool(d["restricted"]), tuple(d["origins"]),
                            datetime.fromisoformat(d["expires_at"]), bool(d.get("preview", False)),
                            d.get("user_id"), d.get("user_name"), d.get("environment") or "production")
