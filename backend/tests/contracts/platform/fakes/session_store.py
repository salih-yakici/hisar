"""platform sözleşme sahtesi: `FakeSessionStore` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

import secrets

from modules.platform.domain.session import SessionData


class FakeSessionStore:
    def __init__(self) -> None:
        self.data: dict[str, SessionData] = {}
        self.org_tokens = {}

    async def create(self, data: SessionData) -> str:
        sid = secrets.token_urlsafe(16)
        self.data[sid] = data
        return sid

    async def get(self, session_id: str) -> SessionData | None:
        return self.data.get(session_id)

    async def delete(self, session_id: str) -> None:
        self.data.pop(session_id, None)
        self.org_tokens.pop(session_id, None)

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> list[SessionData]:
        doomed = [sid for sid, d in self.data.items()
                  if (idp_session_id and d.idp_session_id == idp_session_id) or (subject and d.subject == subject)]
        for sid in doomed:
            self.org_tokens.pop(sid, None)
        return [self.data.pop(sid) for sid in doomed]

    async def refreshed(self, session_id: str, data: SessionData) -> None:
        if session_id in self.data:
            self.data[session_id] = data

    async def org_token(self, session_id: str) -> str | None:
        return self.org_tokens.get(session_id)

    async def put_org_token(self, session_id: str, token: str, ttl_s: int) -> None:
        self.org_tokens[session_id] = token

    async def put_renewal(self, secret: str, session_id: str, ttl_s: int) -> bool:
        self.__dict__.setdefault("renewals", {})[secret] = session_id
        return True

    async def renewal_session(self, secret: str) -> str | None:
        return self.__dict__.get("renewals", {}).get(secret)
