"""conversations sözleşme sahtesi: `FakeModelGateway` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.conversations.fakes.assistant_gateway import FakeAssistantGateway


class FakeModelGateway:
    """`ModelGateway` sahtesi: düz model çağrısını aynı sahte geçide yönlendirir (çağrılar tek listede)."""

    def __init__(self, assistants: FakeAssistantGateway) -> None:
        self._a = assistants

    async def ask(self, api_key, model, messages, system=None, temperature=None):
        return await self._a.ask(api_key, model, messages, {}, system, temperature)

    def stream(self, api_key, model, messages, system=None, temperature=None):
        return self._a.stream(api_key, model, messages, {}, system, temperature)
