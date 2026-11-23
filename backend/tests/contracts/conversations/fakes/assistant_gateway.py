"""conversations sözleşme sahtesi: `FakeAssistantGateway` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError

if TYPE_CHECKING:
    from tests.contracts.platform.fakes import FakeApiKeyGateway


class FakeAssistantGateway:
    """agent-service yerine: hangi anahtar/asistan/koleksiyonla çağrıldığını kaydeder.
    Yalnızca `valid` kümesindeki anahtarları kabul eder (silinmiş anahtar → invalid_api_key)."""

    def __init__(self, gateway: FakeApiKeyGateway) -> None:
        self._gateway = gateway
        self.calls: list[dict] = []
        self.down = False
        self.fail_mid_stream = False
        self.judge_reply = '{"verdict": "correct", "reason": "Süre doğru verilmiş."}'
        self.judge_replies: list[str] = []         # sırayla tüketilir, bitince judge_reply
        self.suggest_reply = ('[{"passage": 1, "question": "Yıllık izin kaç gün?", "answer": "On dört iş günü.", '
                              '"terms": ["on dört", "uydurma ifade"]}]')
        self.suggest_replies: list[str] = []

    async def ask(self, api_key, assistant, messages, metadata, system=None, temperature=None):
        from hisar_core.errors import AppError
        from modules.conversations.contract import ChatAnswer, ChatSource, ChatStep, ChatUsage

        if self.down:
            raise AppError("assistant_unavailable", 502, "kapalı")
        entry = self._gateway.chat_secrets.get(api_key)
        if entry is None or entry[0] not in self._gateway.keys:
            raise AppError("invalid_api_key", 401, "x")
        self.calls.append({"key": api_key, "assistant": assistant, "metadata": metadata,
                           "collection_ids": [UUID(c) for c in metadata.get("collection_ids", [])],
                           "messages": messages, "groups": entry[1], "system": system, "temperature": temperature})
        if system and system.startswith("Bir kurum asistanını değerlendirmek"):
            return ChatAnswer(self.suggest_replies.pop(0) if self.suggest_replies else self.suggest_reply, (), (),
                              ChatUsage(1500, 300))
        if assistant == "judge":
            return ChatAnswer(self.judge_replies.pop(0) if self.judge_replies else self.judge_reply, (), (),
                              ChatUsage(200, 20))
        if not assistant.startswith("assistant:"):
            return ChatAnswer("Merhaba!", (), (), ChatUsage(12, 3))
        if getattr(self, "next_answers", None):
            return self.next_answers.pop(0)
        return ChatAnswer("On dört gün [1].", (ChatSource(1, uuid4(), "izin.md", ("Madde 2",), 3),),
                          (ChatStep("search_documents", {"query": "yıllık izin"}, True),), ChatUsage(900, 40))

    async def stream(self, api_key, assistant, messages, metadata, system=None, temperature=None):
        """Gerçek akış gibi: önce adım, sonra kelime kelime metin, sonda yetkili cevap."""
        from modules.conversations.contract import ChatDelta, ChatProgress
        self.streams = getattr(self, "streams", 0) + 1
        answer = await self.ask(api_key, assistant, messages, metadata, system, temperature)
        if self.fail_mid_stream:
            yield ChatDelta("Yarım ")
            raise AppError("assistant_unavailable", 502, "kesildi")
        for step in answer.steps:
            yield ChatProgress(step)
        for word in answer.answer.split(" "):
            yield ChatDelta(word + " ")
        yield answer
