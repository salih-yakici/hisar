"""agent-service'in dış dünyaya bağımlılıkları. Servisler yalnızca bunları bilir."""
from collections.abc import AsyncIterator
from typing import Protocol

from agent_service.domain.caller import CallerKey


class KeyVerifier(Protocol):
    async def verify(self, key: str) -> CallerKey:
        """Anahtarı doğrular; geçersizse AppError yükseltir."""
        ...


class ModelGateway(Protocol):
    """Model çağrısı. Her metot CallerKey ister: servis anahtarıyla çağrı yapmanın yolu yok."""

    async def complete(self, caller: CallerKey, body: dict) -> dict: ...

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        """Hata durumu akış BAŞLAMADAN yükselir."""
        ...
