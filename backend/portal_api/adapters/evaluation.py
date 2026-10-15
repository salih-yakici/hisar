"""evaluation modülünün portal-api'deki portları (H19, ADR-058).

- `eval_scope`: portalın kiracı işlemi (tek transaction) → `EvalUnit`. Asistanın varlığı ve sürümleri studio deposundan
  aynı işlemde okunur (ANAYASA §2).
- `RunsAssistantProbe` (H20 adım 9, §15.23 kapandı): asistanı değerlendirme kanalında harness `Runs` üzerinden ve
  platformun `CallKeys` sözleşmesiyle çalıştırır — kurumun kısa ömürlü anahtarı, harcama kurum takımına, dakikalık
  sınır ortak, sağlık ölçüsüne girmez (ADR-031). Portal sohbetinden (`ChatService`) bağımsızdır; çağrı planı ortak
  (`ChatCalls`: taslak doğrulaması, koleksiyon grupları, kurum bağlamı).
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.evaluation.contract import EvalAssistant, ProbeReply
from modules.studio.contract import Definition
from portal_api.domain.chat import ChatAnswer, ChatStep
from portal_api.ports import TenantScope


def step_json(s: ChatStep) -> dict:
    """Sonuçta saklanan adım (müşteri verisi, RLS): araç, argüman, sonuç işaretleri; kod çıktısı yok."""
    return {"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
            **({"pending": True} if s.pending else {}), **({"message": s.message} if s.message else {}),
            **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
            **({"dry_run": True} if s.dry_run else {}),
            **({"steps": [step_json(c) for c in s.children]} if s.children else {})}


class _StudioAssistants:
    def __init__(self, repo) -> None:
        self._repo = repo

    async def get(self, assistant_id: UUID) -> EvalAssistant | None:
        a = await self._repo.get(assistant_id)
        if a is None:
            return None
        return EvalAssistant(a.id, tuple(a.collection_ids), a.draft_fingerprint, a.test_version, a.published_version)

    async def version_fingerprint(self, assistant_id: UUID, version: int) -> str | None:
        found = await self._repo.version(assistant_id, version)
        return found.fingerprint if found else None


class _Unit:
    def __init__(self, uow) -> None:
        self.evals, self.audit, self.jobs = uow.evals, uow.audit, uow.jobs
        self.assistants = _StudioAssistants(uow.assistants)
        self._uow = uow

    async def limits(self) -> Mapping[Limit, int]:
        return await self._uow.effective_limits()


def eval_scope(scope: TenantScope) -> Callable[[UUID], AbstractAsyncContextManager[_Unit]]:
    @asynccontextmanager
    async def unit(tenant_id: UUID) -> AsyncIterator[_Unit]:
        async with scope(tenant_id) as uow:
            yield _Unit(uow)
    return unit


class _Calls(Protocol):
    async def evaluation(self, actor: Principal, assistant_id: UUID, question: str,
                         draft: tuple[Definition, list[UUID]] | None = None, version: int | None = None,
                         eval_data: dict | None = None, record: bool = False) -> Any: ...

    async def plain(self, actor: Principal, role: str, system: str, prompt: str, temperature: float) -> Any: ...


class _Sender(Protocol):
    async def send(self, call: Any) -> ChatAnswer: ...


JUDGE_ROLE = "judge"             # değerlendirme yargıcının rolü (kural 3)


class RunsAssistantProbe:
    def __init__(self, calls: _Calls, sender: _Sender) -> None:
        self._calls, self._sender = calls, sender

    async def ask(self, actor: Principal, assistant_id: UUID, question: str,
                  draft: tuple[Definition, list[UUID]] | None = None, version: int | None = None,
                  eval_data: dict | None = None, record: bool = False) -> ProbeReply:
        reply = await self._sender.send(await self._calls.evaluation(actor, assistant_id, question, draft, version,
                                                                     eval_data, record))
        tokens = (reply.usage.prompt_tokens + reply.usage.completion_tokens) if reply.usage else None
        sources = tuple({"n": s.n, "filename": s.filename, "heading_path": list(s.heading_path),
                         "page_from": s.page_from} for s in reply.sources)
        return ProbeReply(reply.answer, sources, tuple(step_json(s) for s in reply.steps), tokens, reply.recorded)

    async def judge(self, actor: Principal, system: str, prompt: str) -> str:
        """Yargıç (ADR-024): `judge` takma adı, sıcaklık 0."""
        return await self.complete(actor, JUDGE_ROLE, system, prompt, 0.0)

    async def complete(self, actor: Principal, role: str, system: str, prompt: str, temperature: float) -> str:
        return (await self._sender.send(await self._calls.plain(actor, role, system, prompt, temperature))).answer
