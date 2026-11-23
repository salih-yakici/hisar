"""conversations sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.conversations.contract import THREAD_SORTS, Thread, ThreadDeleted, clean_metadata
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.platform.fakes import FakeApiKeyGateway


class FakeThreads:
    """`Threads`: sahip (anahtar izi) başına thread'ler; zaman her yazımda ilerler (sıralama kararlı olsun)."""

    def __init__(self) -> None:
        self.threads: dict[tuple[UUID, UUID], tuple[str, Thread]] = {}       # (kiracı, kimlik) → (sahip, thread)
        self._clock = datetime(2026, 10, 1, tzinfo=UTC)
        self.events: list[ThreadDeleted] = []                                 # yayımlanan silme olayları

    def _now(self) -> datetime:
        self._clock += timedelta(seconds=1)
        return self._clock

    def _owned(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None:
        found = self.threads.get((tenant_id, thread_id))
        return found[1] if found and found[0] == owner else None

    async def create(self, tenant_id: UUID, owner: str, metadata: dict, thread_id: UUID | None = None) -> Thread:
        meta = clean_metadata(metadata)
        tid = thread_id or uuid4()
        if (tenant_id, tid) in self.threads:
            raise AppError("thread_exists", 409, "Bu kimlikle bir thread var")
        now = self._now()
        thread = Thread(tid, meta, None, 0, now, now)
        self.threads[(tenant_id, tid)] = (owner, thread)
        return thread

    async def get(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None:
        return self._owned(tenant_id, owner, thread_id)

    def _matching(self, tenant_id, owner, metadata, ids, exclude=()) -> list[Thread]:
        return [t for (tn, _), (o, t) in self.threads.items() if tn == tenant_id and o == owner
                and all(t.metadata.get(k) == v for k, v in (metadata or {}).items())
                and (ids is None or t.id in ids) and t.id not in exclude]

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict | None = None,
                     ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = (), sort: str = "updated_at",
                     descending: bool = True, limit: int = 10, offset: int = 0) -> list[Thread]:
        if sort not in THREAD_SORTS:
            raise KeyError(sort)
        rows = sorted(self._matching(tenant_id, owner, metadata, ids, exclude), key=lambda t: str(t.id))
        rows.sort(key=lambda t: getattr(t, sort), reverse=descending)
        return rows[offset:offset + limit]

    async def count(self, tenant_id: UUID, owner: str, metadata: dict | None = None, *,
                    ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = ()) -> int:
        return len(self._matching(tenant_id, owner, metadata, ids, exclude))

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID, metadata: dict) -> Thread | None:
        current = self._owned(tenant_id, owner, thread_id)
        if current is None:
            return None
        updated = replace(current, metadata=clean_metadata(current.metadata | clean_metadata(metadata)),
                          updated_at=self._now())
        self.threads[(tenant_id, thread_id)] = (owner, updated)
        return updated

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool:
        if self._owned(tenant_id, owner, thread_id) is None:
            return False
        del self.threads[(tenant_id, thread_id)]
        self.events.append(ThreadDeleted(tenant_id, thread_id))
        return True

    async def touch(self, tenant_id: UUID, owner: str, thread_id: UUID) -> None:
        current = self._owned(tenant_id, owner, thread_id)
        if current is not None:
            self.threads[(tenant_id, thread_id)] = (owner, replace(current, updated_at=self._now()))


class FakeConversations:
    """Konuşma geçmişi (ADR-032): gerçek depo gibi kurum + kullanıcı süzgeçli."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self, user_id):
        return [e for e in self._w.conversations.values() if e["tenant"] == self._t and e["user"] == user_id]

    async def target_ids(self):
        """Tutarlılık göstergesi (HS): konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri."""
        targets = [e["conv"].target for e in self._w.conversations.values() if e["tenant"] == self._t]
        return ({t.id for t in targets if t.kind == "assistant"}, {t.id for t in targets if t.kind == "collection"})

    async def list(self, user_id, target, limit):
        rows = [e["conv"] for e in self._mine(user_id) if target is None or e["conv"].target == target]
        return sorted(rows, key=lambda c: c.updated_at, reverse=True)[:limit]

    async def get(self, user_id, conversation_id, lock=False):
        e = self._w.conversations.get(conversation_id)
        return e["conv"] if e and e["tenant"] == self._t and e["user"] == user_id else None

    async def messages(self, conversation_id, last=None):
        e = self._w.conversations.get(conversation_id)
        msgs = e["messages"] if e and e["tenant"] == self._t else []
        if last is None:
            return list(msgs)
        return list(msgs[-last:]) if last > 0 else []                       # Postgres: LIMIT :last

    async def create(self, user_id, target, title, conversation_id=None):

        from modules.conversations.contract import Conversation
        now = datetime.now(UTC)
        conv = Conversation(conversation_id or uuid4(), target, title, 0, now, now)
        self._w.conversations[conv.id] = {"tenant": self._t, "user": user_id, "conv": conv, "messages": []}
        return conv

    async def summary(self, conversation_id):
        e = self._w.conversations.get(conversation_id)
        return e.get("summary") if e and e["tenant"] == self._t else None

    async def set_summary(self, conversation_id, text, upto_seq):
        e = self._w.conversations[conversation_id]
        if e.get("summary") is None or e["summary"][1] <= upto_seq:
            from modules.conversations.adapters.pg_conversations import SUMMARY_MAX_CHARS
            e["summary"] = (text[:SUMMARY_MAX_CHARS], upto_seq)

    async def append(self, conversation, messages):
        e = self._w.conversations[conversation.id]
        base, at = e["conv"].message_count, datetime.now(UTC)
        e["messages"] += [replace(m, seq=base + i, created_at=at, files=m.files or []) for i, m in enumerate(messages)]
        e["conv"] = replace(e["conv"], message_count=base + len(messages), updated_at=at)

    async def delete(self, user_id, conversation_id):
        if await self.get(user_id, conversation_id) is None:
            return False
        del self._w.conversations[conversation_id]
        return True

    async def delete_all(self, user_id):
        mine = [e["conv"].id for e in self._mine(user_id)]
        for cid in mine:
            del self._w.conversations[cid]
        return len(mine)


class FakeFeedback:
    """FeedbackRepository (ADR-036): kurum + kullanıcı süzgeçli; konuşma silinince geri bildirim de yok (CASCADE)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "feedback"):
            world.feedback = {}

    def _alive(self):
        return {k: v for k, v in self._w.feedback.items()
                if k[0] == self._t and k[1] in self._w.conversations}

    async def target_ids(self):
        """Tutarlılık göstergesi (HS): geri bildirimlerin işaret ettiği (asistan, koleksiyon) kimlikleri."""
        targets = [v["target"] for v in self._alive().values()]
        return ({t.id for t in targets if t.kind == "assistant"}, {t.id for t in targets if t.kind == "collection"})

    async def upsert(self, user_id, conversation_id, seq, target, fb, question, answer, sources):
        key = (self._t, conversation_id, seq, user_id)
        old = self._w.feedback.get(key)
        status = "none" if not fb.share else (
            old["status"] if old and old["status"] in ("accepted", "dismissed") else "pending")
        self._w.feedback[key] = {
            "id": old["id"] if old else uuid4(), "target": target, "rating": fb.rating, "reason": fb.reason,
            "note": fb.note, "shared": fb.share, "question": question if fb.share else None,
            "answer": answer if fb.share else None, "sources": sources if fb.share else [], "status": status,
            "created_at": old["created_at"] if old else now()}

    async def delete(self, user_id, conversation_id, seq):
        return self._w.feedback.pop((self._t, conversation_id, seq, user_id), None) is not None

    async def for_conversation(self, user_id, conversation_id):
        from modules.conversations.contract import Feedback
        return {k[2]: Feedback(k[2], v["rating"], v["reason"], v["note"], v["shared"], v["created_at"])
                for k, v in self._alive().items() if k[1] == conversation_id and k[3] == user_id}

    @staticmethod
    def _builtin(target, slug):
        """Yerleşik asistanın süzgeci (Postgres `_scope`): doküman asistanı koleksiyon sohbeti, genel asistan
        asistansız ve koleksiyonsuz sohbet; başka kısa ad hiçbir şey."""
        return ((slug == "document-assistant" and target.kind == "collection")
                or (slug == "general-assistant" and target.kind == "general"))

    def _scoped(self, v, slug, assistant_id):
        t = v["target"]
        return t.kind == "assistant" and t.id == assistant_id if assistant_id is not None else self._builtin(t, slug)

    async def ratings_daily(self, slug, start, end, assistant_id=None):
        days: dict = {}
        for v in self._alive().values():
            if start <= v["created_at"] < end and self._scoped(v, slug, assistant_id):
                up, down = days.get(v["created_at"].date(), (0, 0))
                days[v["created_at"].date()] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return [(d, u, n) for d, (u, n) in sorted(days.items())]

    async def satisfaction_by_slug(self, slug, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if start <= v["created_at"] < end and self._builtin(v["target"], slug)]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons, 0)

    async def pending_candidates(self):
        return sum(1 for v in self._alive().values() if v["status"] == "pending")

    async def counts_by_slug(self, start, end, slugs):
        out: dict[str, tuple[int, int]] = {}
        for v in self._alive().values():
            if not start <= v["created_at"] < end:
                continue
            t = v["target"]          # Postgres: eşlemede olmayan asistan da genel asistana sayılır
            slug = (slugs.get(t.id) if t.kind == "assistant" else None) or (
                "document-assistant" if t.kind == "collection" else "general-assistant")
            up, down = out.get(slug, (0, 0))
            out[slug] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return out

    async def satisfaction(self, assistant_id, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and start <= v["created_at"] < end]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        pending = sum(1 for v in self._alive().values()
                      if v["target"].id == assistant_id and v["status"] == "pending")
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons,
                            pending)

    def _candidate(self, v):
        from modules.conversations.contract import Candidate
        return Candidate(v["id"], v["rating"], v["reason"], v["note"], v["question"] or "", v["answer"] or "",
                         v["sources"], v["status"], v["created_at"])

    async def candidates(self, assistant_id, limit):
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and v["status"] == "pending"]
        rows.sort(key=lambda v: v["created_at"], reverse=True)              # Postgres: rating, created_at DESC
        return [self._candidate(v) for v in sorted(rows, key=lambda v: v["rating"])][:limit]

    async def candidate(self, candidate_id, *, lock=False):
        for v in self._alive().values():
            if v["id"] == candidate_id and v["shared"]:
                return (v["target"].id if v["target"].kind == "assistant" else None), self._candidate(v)
        return None

    async def set_candidate_status(self, candidate_id, status):
        for v in self._alive().values():
            if v["id"] == candidate_id:
                v["status"] = status


class FakeQuestions:
    """Soru konuları (ADR-033): kurum ayarı + yakalanan (maskeli) sorular + hazır konular."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        for name in ("question_settings", "captured_questions", "question_topics"):
            if not hasattr(world, name):
                setattr(world, name, {} if name != "captured_questions" else [])

    async def setting(self):
        return self._w.question_settings.get(self._t, (False, None, None, None))

    async def enabled(self):
        return (await self.setting())[0]

    async def set_enabled(self, enabled, actor):
        was, salt, _, _ = await self.setting()
        if enabled and not was:
            from modules.conversations.domain.question_insights import new_salt
            salt = new_salt()
        self._w.question_settings[self._t] = (enabled, salt, actor, now())
        if not enabled:
            self._w.captured_questions[:] = [q for q in self._w.captured_questions if q[0] != self._t]
            self._w.question_topics.pop(self._t, None)

    async def capture(self, assistant_slug, person, question, not_found):
        self._w.captured_questions.append((self._t, assistant_slug, person, question, not_found))

    async def topics(self, assistant_slug):
        rows = self._w.question_topics.get(self._t, {}).get(assistant_slug, [])
        return rows, (now() if rows else None)

    async def all_topics(self, limit=30):
        rows = [{"assistant_slug": slug, **r} for slug, items in self._w.question_topics.get(self._t, {}).items()
                for r in items]
        return sorted(rows, key=lambda r: -r["questions"])[:limit]


class FakeAttachments:
    """Sohbet ekleri (ADR-038): kurum + sahip süzgeçli; konuşma silinince düşer (CASCADE taklidi)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "attachments"):
            world.attachments = {}

    def _alive(self):
        return {k: v for k, v in self._w.attachments.items()
                if v["tenant"] == self._t and (v["att"].conversation_id is None
                                               or v["att"].conversation_id in self._w.conversations)}

    async def create(self, user_id, filename, doc_type, content, truncated):
        from uuid import uuid4

        from modules.conversations.contract import Attachment
        att = Attachment(uuid4(), filename, doc_type, len(content), truncated, content, created_at=now())
        self._w.attachments[att.id] = {"tenant": self._t, "user": user_id, "att": att}
        return att

    async def pending(self, user_id, ids):
        alive = self._alive()
        return [alive[i]["att"] for i in ids
                if i in alive and alive[i]["user"] == user_id and alive[i]["att"].conversation_id is None]

    async def for_conversation(self, conversation_id):
        rows = [v["att"] for v in self._alive().values() if v["att"].conversation_id == conversation_id]
        return sorted(rows, key=lambda a: (a.message_seq, a.created_at))

    async def link(self, ids, conversation_id, seq):
        for i in ids:
            entry = self._w.attachments.get(i)
            if entry and entry["tenant"] == self._t and entry["att"].conversation_id is None:
                entry["att"] = replace(entry["att"], conversation_id=conversation_id, message_seq=seq)

    async def delete_pending(self, user_id, attachment_id):
        entry = self._alive().get(attachment_id)
        if entry is None or entry["user"] != user_id or entry["att"].conversation_id is not None:
            return False
        del self._w.attachments[attachment_id]
        return entry["att"].raw_key or True

    async def set_raw(self, attachment_id, key, ttl_h):
        from datetime import timedelta
        entry = self._w.attachments.get(attachment_id)
        if entry is None or entry["tenant"] != self._t:                       # Postgres: WHERE tenant_id AND id
            return
        entry["att"] = replace(entry["att"], raw_key=key, raw_expires_at=now() + timedelta(hours=ttl_h))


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


class FakeModelGateway:
    """`ModelGateway` sahtesi: düz model çağrısını aynı sahte geçide yönlendirir (çağrılar tek listede)."""

    def __init__(self, assistants: FakeAssistantGateway) -> None:
        self._a = assistants

    async def ask(self, api_key, model, messages, system=None, temperature=None):
        return await self._a.ask(api_key, model, messages, {}, system, temperature)

    def stream(self, api_key, model, messages, system=None, temperature=None):
        return self._a.stream(api_key, model, messages, {}, system, temperature)


class FakeStorageMasker:
    """`StorageMasker`: koruma paketinin iki deseni (TCKN biçiminde 11 hane, e-posta) ve kurumun `kelime` kuralları
    (büyük / küçük harf duyarsız), hepsi MASKE kipinde; işaretler gerçek paketinkiyle aynı (`[TCKN_REDACTED]`,
    `[EPOSTA_REDACTED]`, `[KEYWORD_REDACTED]`). Kurumun kuralları çağıranın işleminden (`uow.guardrails`) okunur;
    metin maskelemeden önce ve sonra en çok `limit` karaktere kısalır."""

    _PATTERNS = ((re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"), "[TCKN_REDACTED]"),
                 (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EPOSTA_REDACTED]"))

    def __init__(self) -> None:
        self.calls = 0                                      # kaç kez kurumun kuralı okundu

    async def for_tenant(self, uow) -> Callable[[str, int], str]:
        self.calls += 1
        stored = await uow.guardrails.get()
        words = [c.value for c in (stored[0].custom if stored else ()) if c.kind == "kelime"]

        def mask(text: str, limit: int) -> str:
            out = text[:limit]
            for word in words:
                out = re.sub(re.escape(word), "[KEYWORD_REDACTED]", out, flags=re.IGNORECASE)
            for pattern, token in self._PATTERNS:
                out = pattern.sub(token, out)
            return out[:limit]
        return mask
