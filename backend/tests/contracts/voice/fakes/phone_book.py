"""voice sözleşme sahtesi: `FakePhoneBook` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError, Shared
from modules.voice.contract import PhoneNumber, PhoneRoute
from modules.voice.domain.phone import PHONE_NUMBER_TAKEN


class FakePhoneBook:
    """`PhoneNumberStore` + `PhoneDirectory` (göç 0119'un davranışı): asistan yalnızca kendi kurumunda var sayılır
    (`assistants`: kurum → asistanlar); başka kurumdaki numara (kapalı da olsa) `phone_number_taken`; aynı kurumda
    yeniden atama numarayı açar. `events`: (numara kimliği, kurum, eylem, kişi); `audit`: (kurum, eylem, kaynak,
    asistan, kişi)."""

    def __init__(self, assistants: dict[UUID, set[UUID]]) -> None:
        self._assistants = assistants
        self.numbers: dict[str, PhoneNumber] = {}
        self.events: list[tuple[UUID, UUID, str, str]] = []
        self.audit: list[tuple[UUID, str, str, UUID, str]] = []

    async def assign(self, actor: str, number: str, tenant_id: UUID, assistant_id: UUID) -> PhoneNumber:
        if assistant_id not in self._assistants.get(tenant_id, set()):
            raise AppError.shared(Shared.NOT_FOUND, "Asistan bu kurumda bulunamadı")
        now, old = datetime.now(UTC), self.numbers.get(number)
        if old is not None and old.tenant_id != tenant_id:
            raise AppError(*PHONE_NUMBER_TAKEN)
        row = (PhoneNumber(uuid4(), number, tenant_id, assistant_id, True, actor, now, now) if old is None
               else replace(old, assistant_id=assistant_id, enabled=True, updated_at=now))
        self.numbers[number] = row
        self._log(row, "assigned" if old is None else "reassigned", actor)
        return row

    async def list(self, tenant_id: UUID | None = None) -> list[PhoneNumber]:
        return sorted((n for n in self.numbers.values() if tenant_id in (None, n.tenant_id)), key=lambda n: n.number)

    async def disable(self, actor: str, number: str) -> PhoneNumber:
        old = self.numbers.get(number)
        if old is None:
            raise AppError.shared(Shared.NOT_FOUND, "Numara bulunamadı")
        row = self.numbers[number] = replace(old, enabled=False, updated_at=datetime.now(UTC))
        self._log(row, "disabled", actor)
        return row

    def _log(self, row: PhoneNumber, action: str, actor: str) -> None:
        self.events.append((row.id, row.tenant_id, action, actor))
        self.audit.append((row.tenant_id, f"voice.phone_{action}", str(row.id), row.assistant_id, actor))

    async def resolve(self, number: str) -> PhoneRoute | None:
        row = self.numbers.get(number)
        return PhoneRoute(row.id, row.tenant_id, row.assistant_id) if row is not None and row.enabled else None

    async def assistant_refs(self, tenant_id: UUID) -> set[UUID]:
        return {n.assistant_id for n in self.numbers.values() if n.tenant_id == tenant_id and n.enabled}
