"""Thread'de koşu (H20 adım 8a; Agent Protocol, LangGraph Server API biçimi): `/threads/{id}/runs…`.

Koşu thread'in LangGraph thread'inde yürür: geçmiş checkpoint'te, girdi yalnızca bu koşunun iletileri. Yürütme (K10):
- arka plan: DBOS (`harness.runs`, bölüm = thread; thread'in koşuları sırayla), çalıştırma API'siyle aynı yol;
- wait / stream: thread boşsa istek sürecinde (metin parçaları canlı); meşgulse `reject` 409 `thread_busy`, `enqueue`
  arka plana düşer ve wait / stream ona bağlanır (bağlanan son durumu alır, metin parçası saklanmaz: K7a).
Thread başına tek süren koşu DB'de (`runs_thread_running`). Onayda duran thread yalnızca `command.resume` ile sürer
(K12); bekleyen işlem thread'in son koşusundan, karar aynı anahtarla yazılır. İçerik loglanmaz (§7.7).
"""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import is_array
from hisar_core.limits import Limit
from modules.conversations.contract import Thread
from modules.harness.contract import AgentRunStatus
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Stream
from modules.harness.domain.run import ACTIVE, Run, failed_output, key_ref, outcome_of, run_chat_body
from modules.harness.domain.run_stream import AgentProtocolParts, single_parts
from modules.harness.domain.thread_run import AP_STATUS, parse_thread_run, run_out
from modules.harness.ports import RunStore, TenantLimits, Webhooks
from modules.harness.services.gate_lease import run_limit_s
from modules.harness.services.run_result import error_body, error_output
from modules.harness.services.run_service import RunService
from modules.harness.services.thread_service import ThreadService

JOIN_POLL_S = 1.0

Handler = Callable[..., Awaitable[ChatOutcome]]


class ThreadRunService:
    def __init__(self, threads: ThreadService, store: RunStore, runs: RunService, handle: Handler,
                 limits: TenantLimits, hooks: Webhooks | None = None) -> None:
        """`hooks`: koşu başına webhook adresinin kurumun kayıtlı adresi olduğunu doğrular (8d)."""
        self._threads, self._store, self._runs, self._handle, self._limits = threads, store, runs, handle, limits
        self._hooks = hooks

    # --- başlat ----------------------------------------------------------------------------------------------
    async def background(self, caller: CallerKey, thread_id: str, payload: object) -> dict[str, Any]:
        thread, run_input, command = await self._prepare(caller, thread_id, payload)
        return run_out(await self._enqueue(caller, thread, run_input, command))

    async def wait(self, caller: CallerKey, thread_id: str, payload: object) -> dict[str, Any]:
        thread, run_input, command = await self._prepare(caller, thread_id, payload)
        run = await self._start_here(caller, thread, run_input, command)
        if run.durable:                                   # enqueue: thread meşguldü, sıradaki koşuya bağlan
            return await self._joined(caller, run)
        done = await self._runs.execute(caller, run, run_chat_body(run, command), {}, raise_errors=True)
        return await self._values(caller, done)

    async def stream(self, caller: CallerKey, thread_id: str, payload: object) -> AsyncIterator[bytes]:
        thread, run_input, command = await self._prepare(caller, thread_id, payload)
        run = await self._start_here(caller, thread, run_input, command)
        if run.durable:
            return self._join_stream(caller, run)
        return self._stream_here(caller, run, run_chat_body(run, command))

    # --- oku / bekle / iptal / sil ---------------------------------------------------------------------------
    async def list(self, caller: CallerKey, thread_id: str, limit: int, offset: int, status: str | None) -> list[Any]:
        thread = await self._threads.owned(caller, thread_id)
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        if not (1 <= limit <= page_max and offset >= 0):
            raise AppError("validation_error", 422, f"limit 1–{page_max}, offset ≥ 0 olmalı")
        if status is not None and status not in set(AP_STATUS.values()):
            raise AppError("validation_error", 422, "status: pending | running | interrupted | success | error")
        runs = await self._store.thread_runs(caller.tenant_id, thread.id, key_ref(caller.key), limit, offset, status)
        return [run_out(r) for r in runs]

    async def get(self, caller: CallerKey, thread_id: str, run_id: UUID) -> dict[str, Any]:
        return run_out(await self._run(caller, thread_id, run_id))

    async def join(self, caller: CallerKey, thread_id: str, run_id: UUID) -> dict[str, Any]:
        return await self._joined(caller, await self._run(caller, thread_id, run_id))

    async def reconnect(self, caller: CallerKey, thread_id: str, run_id: UUID) -> AsyncIterator[bytes]:
        """Koşunun akışına yeniden bağlanma (K7a): kimlik, checkpoint'e giren adımlar (koşu sürerken yenileri),
        son durum ve `end`. Metin parçası saklanmadığı için tekrar gönderilmez; son durum cevabı taşır."""
        return self._follow(caller, await self._run(caller, thread_id, run_id))

    async def cancel(self, caller: CallerKey, thread_id: str, run_id: UUID) -> dict[str, Any]:
        """Kuyruktaki koşu hiç başlamaz; süren koşunun sonucu yazılmaz (`interrupted`)."""
        run = await self._run(caller, thread_id, run_id)
        if run.status in ACTIVE:
            run = await self._store.update(run.tenant_id, run.id, "cancelled", error_code="cancelled")
        return run_out(run)

    async def delete(self, caller: CallerKey, thread_id: str, run_id: UUID) -> None:
        run = await self._run(caller, thread_id, run_id)
        deleted = await self._store.delete_run(run.tenant_id, run.id, key_ref(caller.key))
        if deleted is False:
            raise AppError("run_active", 409, "Süren koşu silinemez; önce iptal et")

    # --- iç ------------------------------------------------------------------------------------------------
    async def _prepare(self, caller: CallerKey, thread_id: str,
                       payload: object) -> tuple[Thread, dict[str, Any], dict[str, Any] | None]:
        thread = await self._threads.owned(caller, thread_id)
        req = parse_thread_run(payload)
        last = await self._store.last_thread_run(caller.tenant_id, thread.id)
        waiting = last is not None and last.status == AgentRunStatus.REQUIRES_ACTION
        command: dict[str, Any] | None = None
        messages: list[Any]
        if req.decision is not None:
            if not waiting or last is None or last.required_action is None:
                raise AppError("thread_not_interrupted", 409, "Thread onay beklemiyor")
            command = {"action": {"id": last.required_action["action"]["id"], **req.decision}}
            messages = last.input.get("messages") or []          # araç seçimi aynı kalsın (devam aynı turda)
        else:
            if waiting:
                raise AppError("thread_interrupted", 409, "Thread onay bekliyor; command.resume ile karar ver")
            messages = req.messages
        run_input: dict[str, Any] = {"messages": messages, "metadata": req.metadata, "multitask_strategy": req.strategy,
                     "assistant_id": req.assistant}
        await self._threads.touch(caller, thread)                # kullanılan thread saklamada silinmez
        if is_array(req.context.get("collection_ids")):
            run_input["collection_ids"] = [str(c) for c in req.context["collection_ids"]]
        if req.end_user:
            run_input["user"] = req.end_user
        if req.webhook is not None:
            hook = await self._hooks.active_by_url(caller.tenant_id, req.webhook) if self._hooks else None
            if hook is None:
                raise AppError("webhook_not_registered", 422,
                               "Webhook adresi kurumun kayıtlı ve etkin adreslerinden biri olmalı (portal › Webhook)")
            run_input["webhook_id"] = str(hook)
        return thread, run_input, command

    async def _enqueue(self, caller: CallerKey, thread: Thread, run_input: dict[str, Any],
                       command: dict[str, Any] | None) -> Run:
        return await self._runs.enqueue(caller, uuid.uuid4(), run_input["assistant_id"], run_input, {},
                                        thread_id=thread.id, command=command)

    async def _start_here(self, caller: CallerKey, thread: Thread, run_input: dict[str, Any],
                          command: dict[str, Any] | None) -> Run:
        """Thread boşsa bu süreçte (running); meşgulse `reject` 409, `enqueue` arka plana."""
        run = await self._store.start_thread_run(caller.tenant_id, uuid.uuid4(), thread.id, key_ref(caller.key),
                                                 caller.alias, run_input["assistant_id"], run_input)
        if run is not None:
            return run
        if run_input["multitask_strategy"] != "enqueue":
            raise AppError("thread_busy", 409, "Thread'de süren koşu var (multitask_strategy: enqueue ile sıraya al)")
        return await self._enqueue(caller, thread, run_input, command)

    async def _stream_here(self, caller: CallerKey, run: Run, chat: dict[str, Any]) -> AsyncIterator[bytes]:
        """İstek sürecindeki akış: koşucunun Agent Protocol olayları; `metadata` koşu ve thread kimliğiyle, son
        `values` thread'in durumuyla. Koşunun sonucu `values` ya da `error` olayından yazılır."""
        settled = False
        steps: list[dict[str, Any]] = []
        try:
            outcome = await self._handle(caller, chat | {"stream": True}, run_id=run.id, thread=str(run.thread_id),
                                         protocol="agent")
            chunks = outcome.chunks if isinstance(outcome, Stream) else single_parts(outcome.body)
            async for raw in chunks:
                for name, data in _events(raw):
                    if name == "metadata":
                        yield _event("metadata", {"run_id": str(run.id), "thread_id": str(run.thread_id)})
                    elif name == "values":
                        messages: list[Any] = data.get("messages") or [{}]
                        answer = messages[-1].get("content") or ""
                        status, output, required = outcome_of(data.get("hisar") or {}, answer)
                        done = await self._runs.settle(await self._store.update(run.tenant_id, run.id, status,
                                                                                output, required))
                        settled = True
                        yield _event("values", await self._values(caller, done) | {"hisar": data.get("hisar")})
                    elif name == "error":
                        await self._runs.settle(await self._store.update(
                            run.tenant_id, run.id, "failed", failed_output(steps),
                            error_code=str(data.get("error") or "internal_error")))
                        settled = True
                        yield _event(name, data)
                    else:
                        if name == "custom" and data.get("type") == "step":
                            steps.append({k: v for k, v in data.items() if k != "type"})
                        yield _event(name, data)
        except AppError as exc:
            await self._runs.settle(await self._store.update(
                run.tenant_id, run.id, "failed", error_output(exc, run.model) or failed_output(steps),
                error_code=exc.code))
            settled = True
            parts = AgentProtocolParts()
            yield parts.error(error_body(exc))
            yield parts.end()
        finally:
            if not settled:                    # istemci koptu ya da akış yarıda bitti: sonuç bilinmiyor
                await self._store.update(run.tenant_id, run.id, "failed", failed_output(steps),
                                         error_code="interrupted")

    def _join_stream(self, caller: CallerKey, run: Run) -> AsyncIterator[bytes]:
        """Sıradaki (arka plan) koşuya bağlanan akış: yeniden bağlanmayla aynı (K7a)."""
        return self._follow(caller, run)

    async def _follow(self, caller: CallerKey, run: Run) -> AsyncIterator[bytes]:
        thread_id = run.thread_id
        if thread_id is None:
            raise RuntimeError("thread koşusunun thread'i yok")
        yield _event("metadata", {"run_id": str(run.id), "thread_id": str(thread_id)})
        sent: set[str] = set()
        waited, join_max = 0.0, await run_limit_s(self._limits, caller.tenant_id)   # en uzun koşu (DZ3 A2)
        while True:
            for key, step in await self._threads.run_steps(caller, thread_id, run.id):
                if key not in sent:
                    sent.add(key)
                    yield _event("custom", step)
            if run.status not in ACTIVE or waited >= join_max:
                break
            await asyncio.sleep(JOIN_POLL_S)
            waited += JOIN_POLL_S
            run = await self._store.get(caller.tenant_id, run.id, key_ref(caller.key)) or run
        yield _event("values", await self._values(caller, run))
        yield _event("end", None)

    async def _joined(self, caller: CallerKey, run: Run) -> dict[str, Any]:
        """Koşu bitene (ya da onaya düşene) kadar bekler; thread'in son durumu."""
        waited, join_max = 0.0, await run_limit_s(self._limits, caller.tenant_id)   # en uzun koşu (DZ3 A2)
        while run.status in ACTIVE and waited < join_max:
            await asyncio.sleep(JOIN_POLL_S)
            waited += JOIN_POLL_S
            run = await self._store.get(caller.tenant_id, run.id, key_ref(caller.key)) or run
        return await self._values(caller, run)

    async def _values(self, caller: CallerKey, run: Run) -> dict[str, Any]:
        """Thread durumunun değerleri; onayda durduysa LangGraph gibi `__interrupt__`, hatada `__error__`."""
        state = await self._threads.state(caller, str(run.thread_id))
        values = dict(state["values"])
        if state["interrupts"]:
            values["__interrupt__"] = state["interrupts"]
        if run.status == AgentRunStatus.FAILED:
            values["__error__"] = {"error": run.error_code}
        return values

    async def _run(self, caller: CallerKey, thread_id: str, run_id: UUID) -> Run:
        thread = await self._threads.owned(caller, thread_id)
        run = await self._store.get(caller.tenant_id, run_id, key_ref(caller.key))
        if run is None or run.thread_id != thread.id:
            raise AppError("run_not_found", 404, "Koşu bulunamadı")
        return run


def _event(name: str, data: object) -> bytes:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n".encode()


def _events(raw: bytes) -> list[tuple[str, Any]]:
    """SSE parçaları: (olay adı, JSON değeri)."""
    out: list[tuple[str, Any]] = []
    name: str | None = None
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if line.startswith("event: "):
            name = line[7:].strip()
        elif line.startswith("data: ") and name is not None:
            try:
                out.append((name, json.loads(line[6:])))
            except ValueError:
                continue
            name = None
    return out

