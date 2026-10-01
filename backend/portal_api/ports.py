"""portal-api'nin dış dünyaya bağımlılıkları (docs/14). Servisler yalnızca bunları bilir."""
from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from hisar_core.limits import Limit
from portal_api.domain.login import IdentityClaims, LoginState
from portal_api.domain.session import SessionData
from portal_api.domain.tenant import DirectoryEntry, Tenant, User


class IdentityProvider(Protocol):
    def authorization_url(self, login: LoginState, register: bool) -> str: ...

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        """Kodu token'a çevirir, ID token'ı (imza, iss, aud, exp, nonce) doğrular."""
        ...

    def logout_url(self) -> str: ...


class SessionStore(Protocol):
    async def create(self, data: SessionData) -> str: ...
    async def get(self, session_id: str) -> SessionData | None: ...
    async def delete(self, session_id: str) -> None: ...


class LoginStateStore(Protocol):
    async def put(self, login: LoginState) -> None: ...

    async def pop(self, state: str) -> LoginState | None:
        """Tek kullanımlık: okunan durum silinir (tekrar saldırısı yok)."""
        ...


class RateLimiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...


class TenantDirectory(Protocol):
    """Kiracılar arası tek değer soruları — RLS dışı, dar fonksiyonlar (ADR-014)."""

    async def by_org_alias(self, alias: str) -> DirectoryEntry | None: ...
    async def pending_for_subject(self, subject: str) -> DirectoryEntry | None: ...
    async def active_count(self) -> int: ...


class UserRepository(Protocol):
    async def get_by_subject(self, subject: str) -> User | None: ...

    async def record_login(self, subject: str, email: str) -> User:
        """Giriş anını yazar; satır yoksa member olarak oluşturur (ADR-013 madde 5)."""
        ...


class TenantRepository(Protocol):
    async def get(self) -> Tenant | None: ...


class TenantUnitOfWork(Protocol):
    """Tek kiracı bağlamında tek işlem: repository'ler aynı tenant_session'ı paylaşır."""

    users: UserRepository
    tenants: TenantRepository

    async def effective_limits(self) -> Mapping[Limit, int]: ...


class TenantScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[TenantUnitOfWork]: ...
