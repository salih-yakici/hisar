"""Çalıştırma API'si (ADR-046): `/v1/runs` — senkron, akış (SSE) ve arka plan; onay (`requires_action`) ve devam.

Asistan aynı ajan döngüsüyle (AgentRunner) çalışır; çalıştırma kaydı (`runs`, göç 0055) yalnızca başlatan anahtarındır.
Onaya düşen çalıştırma aynı kimlikle `actions` ucundan sürer: karar ajan döngüsüne `hisar_action` olarak gider ve
checkpointer'daki thread kaldığı yerden devam eder (ADR-044). Arka plan görevleri süreç içidir (tek kopya): süreç
yeniden başlarsa yarım kalan çalıştırma okunurken `failed: interrupted` olur. İçerik loglanmaz (ANAYASA §7.7).

Çok kopya (ADR-048): kuyruk verilmişse arka plan çalıştırması Redis + Arq'a gider (`runs-worker`); müşteri anahtarı
iş yükünde şifreli (SecretBox, bağlam = çalıştırma kimliği). İşçi çalıştırmayı atomik alır (queued → running): iki
kopya aynı işi yürütmez. Durum değişince kurumun webhook'larına bildirim (içeriksiz) kuyruğa atılır.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.domain.run import ACTIVE, Run, key_ref, outcome_of, parse_request, public
from agent_service.ports import FileStore, RunQueue, RunStore, TenantLimits
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox, SecretBoxError

log = logging.getLogger("hisar.runs")
RUN_STALE = timedelta(minutes=45)        # işçinin iş süresi sınırından (30 dk) uzun: hâlâ running ise düştü

Handler = Callable[..., Awaitable[ChatOutcome]]


@dataclass(frozen=True)
class Accepted:
    """Arka plan: 202 + çalıştırma (queued)."""
    run: dict


@dataclass(frozen=True)
class Done:
    run: dict


@dataclass(frozen=True)
class Events:
    chunks: AsyncIterator[bytes]


class RunService:
    def __init__(self, store: RunStore, handle: Handler, limits: TenantLimits, files: FileStore | None,
                 tasks: dict[UUID, asyncio.Task], booted_at: datetime, queue: RunQueue | None = None,
                 box: SecretBox | None = None, notify: Callable[[UUID, dict], Awaitable[None]] | None = None) -> None:
        self._store, self._handle, self._limits, self._files = store, handle, limits, files
        self._tasks, self._booted = tasks, booted_at
        self._queue, self._box, self._notify = (queue, box, notify) if queue is not None and box is not None \
            else (None, None, notify)

    # --- başlat ----------------------------------------------------------------------------------------------
    async def start(self, caller: CallerKey, body: object) -> Accepted | Done | Events:
        _api_only(caller)
        t = caller.tenant_id
        req = parse_request(body, await self._limits.get(t, Limit.API_RUN_FILES_MAX),
                            await self._limits.get(t, Limit.API_RUN_FILE_MAX_BYTES))
        run = await self._store.create(t, key_ref(caller.key), caller.alias, req.model,
                                       "queued" if req.background else "running",
                                       {"messages": req.messages, "collection_ids": req.collection_ids,
                                        "files": sorted(req.files)})
        return await self._dispatch(caller, run, _chat_body(req.model, req.messages, req.collection_ids,
                                                            req.max_tokens), req.files, req.stream, req.background)

    async def act(self, caller: CallerKey, run_id: UUID, action_id: UUID, body: object) -> Accepted | Done | Events:
        """Onay / ret: aynı anahtar, bekleyen işlem bu çalıştırmanın."""
        _api_only(caller)
        b = body if isinstance(body, dict) else {}
        if b.get("decision") not in ("approve", "reject"):
            raise AppError("validation_error", 422, "decision: approve ya da reject")
        run = await self._get(caller, run_id)
        waiting = (run.required_action or {}).get("action") or {}
        if run.status != "requires_action" or str(waiting.get("id")) != str(action_id):
            raise AppError("run_not_waiting", 409, "Çalıştırma bu işlem için onay beklemiyor")
        run = await self._store.update(run.tenant_id, run.id, "queued" if b.get("background") else "running")
        chat = _chat_body(run.model, run.input["messages"], run.input.get("collection_ids"), None)
        chat["metadata"]["hisar_action"] = {"id": str(action_id), "decision": b["decision"]}
        return await self._dispatch(caller, run, chat, {}, b.get("stream") is True, b.get("background") is True)

    async def _dispatch(self, caller: CallerKey, run: Run, chat: dict, files: dict[str, bytes], stream: bool,
                        background: bool) -> Accepted | Done | Events:
        if background and self._queue is not None and self._box is not None:
            # Çok kopya: iş Redis'e; anahtar şifreli, bağlam çalıştırma kimliği (başka işe taşınamaz)
            await self._queue.enqueue_run(f"run:{run.id}:{uuid.uuid4().hex[:8]}", {
                "run_id": str(run.id), "tenant_id": str(caller.tenant_id),
                "key": self._box.seal(caller.key, str(run.id)), "alias": caller.alias, "team_id": caller.team_id,
                "user_groups": list(caller.user_groups), "user": caller.user, "chat": chat,
                "files": {k: base64.b64encode(v).decode() for k, v in files.items()}})
            return Accepted(public(run))
        if background:
            task = asyncio.create_task(self._execute(caller, run, chat, files))
            self._tasks[run.id] = task
            task.add_done_callback(lambda _t, rid=run.id: self._tasks.pop(rid, None))
            return Accepted(public(run))
        if stream:
            return Events(self._stream(caller, run, chat, files))
        return Done(public(await self._execute(caller, run, chat, files, raise_errors=True)))

    async def execute_queued(self, payload: dict) -> str:
        """İşçi (runs-worker): kuyruktaki çalıştırmayı tek kopya alır ve yürütür. Anahtar çözülemezse failed."""
        tenant_id, run_id = UUID(payload["tenant_id"]), UUID(payload["run_id"])
        run = await self._store.claim(tenant_id, run_id)
        if run is None:                       # başka kopya aldı, iptal edildi ya da zaten bitti
            return "skipped"
        try:
            key = self._box.open(payload["key"], str(run_id)) if self._box is not None else ""
        except SecretBoxError:
            await self._settle(await self._store.update(tenant_id, run_id, "failed", error_code="internal_error"))
            return "failed"
        caller = CallerKey(key=key, tenant_id=tenant_id, alias=payload.get("alias"), team_id=payload.get("team_id"),
                           user_groups=tuple(payload.get("user_groups") or ()), user=payload.get("user"))
        files = {k: base64.b64decode(v) for k, v in (payload.get("files") or {}).items()}
        done = await self._execute(caller, run, payload["chat"], files)
        return done.status

    async def _settle(self, run: Run) -> Run:
        """Durum değişikliğinin bildirimi (webhook, ADR-048); bildirim hatası sonucu etkilemez."""
        if self._notify is not None and run.status in ("requires_action", "completed", "failed"):
            await self._notify(run.tenant_id, public(run))
        return run

    async def _execute(self, caller: CallerKey, run: Run, chat: dict, files: dict[str, bytes],
                       raise_errors: bool = False) -> Run:
        if run.status == "queued":
            run = await self._store.update(run.tenant_id, run.id, "running")
        try:
            outcome = await self._handle(caller, chat, run_id=run.id, inline_files=files)
        except asyncio.CancelledError:
            await self._store.update(run.tenant_id, run.id, "cancelled", error_code="cancelled")
            raise
        except AppError as exc:
            run = await self._settle(await self._store.update(run.tenant_id, run.id, "failed", error_code=exc.code))
            if raise_errors:
                raise
            return run
        except Exception as exc:  # noqa: BLE001 — arka planda düşen çalıştırma kayıtta görünür
            log.exception("runs.failed", exc_info=exc)
            return await self._settle(await self._store.update(run.tenant_id, run.id, "failed",
                                                               error_code="internal_error"))
        if await self._store.status(run.tenant_id, run.id) == "cancelled":   # iptal edildi: sonuç yazılmaz
            return run
        if not isinstance(outcome, Completion):          # akışsız çağrıldı; savunma
            return await self._settle(await self._store.update(run.tenant_id, run.id, "failed",
                                                               error_code="internal_error"))
        message = outcome.body["choices"][0]["message"].get("content") or ""
        status, output, required = outcome_of(outcome.body.get("metadata") or {}, message)
        return await self._settle(await self._store.update(run.tenant_id, run.id, status, output, required))

    async def _stream(self, caller: CallerKey, run: Run, chat: dict,
                      files: dict[str, bytes]) -> AsyncIterator[bytes]:
        """OpenAI Responses olay adlarıyla hizalı SSE: run.created → run.step / run.delta → run.completed |
        run.requires_action | run.failed."""
        yield _event("run.created", public(run))
        text: list[str] = []
        meta: dict = {}
        try:
            outcome = await self._handle(caller, chat | {"stream": True}, run_id=run.id, inline_files=files)
            chunks = outcome.chunks if isinstance(outcome, Stream) else _single(outcome)
            async for raw in chunks:
                for payload in _payloads(raw):
                    if "error" in payload:
                        err = payload["error"] if isinstance(payload["error"], dict) else {}
                        failed = await self._settle(await self._store.update(
                            run.tenant_id, run.id, "failed", error_code=str(err.get("code") or "internal_error")))
                        yield _event("run.failed", public(failed))
                        return
                    if isinstance(payload.get("hisar"), dict) and payload["hisar"].get("type") == "step":
                        yield _event("run.step", {"run_id": str(run.id), "step": payload["hisar"]})
                    for choice in payload.get("choices") or []:
                        delta = (choice.get("delta") or {}).get("content")
                        if delta:
                            text.append(delta)
                            yield _event("run.delta", {"run_id": str(run.id), "delta": delta})
                    if isinstance(payload.get("metadata"), dict):
                        meta = payload["metadata"]
        except AppError as exc:
            failed = await self._settle(await self._store.update(run.tenant_id, run.id, "failed", error_code=exc.code))
            yield _event("run.failed", public(failed))
            return
        status, output, required = outcome_of(meta, str(meta.get("answer") or "".join(text)))
        done = await self._settle(await self._store.update(run.tenant_id, run.id, status, output, required))
        yield _event("run.requires_action" if status == "requires_action" else "run.completed", public(done))

    # --- oku / iptal / dosya ---------------------------------------------------------------------------------
    async def get(self, caller: CallerKey, run_id: UUID) -> dict:
        return public(await self._get(caller, run_id))

    async def cancel(self, caller: CallerKey, run_id: UUID) -> dict:
        run = await self._get(caller, run_id)
        task = self._tasks.get(run.id)
        if task is not None and not task.done():
            task.cancel()
        if run.status in (*ACTIVE, "requires_action"):
            run = await self._store.update(run.tenant_id, run.id, "cancelled", error_code="cancelled")
        return public(run)

    async def download(self, caller: CallerKey, run_id: UUID, file_id: UUID) -> tuple[str, str, bytes]:
        run = await self._get(caller, run_id)
        found = await self._store.file(run.tenant_id, run.id, file_id)
        data = await self._files.read_generated(found[2]) if found and self._files is not None else None
        if found is None or data is None:
            raise AppError("file_not_found", 404, "Dosya bulunamadı ya da indirme süresi doldu")
        return found[0], found[1], data

    async def adopt(self, caller: CallerKey, request_body: dict, completion: dict) -> dict:
        """`/v1/chat/completions` onaya düştüyse (API anahtarı): çalıştırma kaydı açılır, yanıta
        `metadata.hisar.required_action` eklenir; devam `/v1/runs/{id}/actions/{aid}` ile."""
        meta = completion.get("metadata") or {}
        if not isinstance(meta.get("pending_action"), dict) or caller.is_portal_chat or caller.is_embed:
            return completion
        messages = [m for m in request_body.get("messages") or [] if isinstance(m, dict)
                    and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
        message = completion["choices"][0]["message"].get("content") or ""
        status, output, required = outcome_of(meta, message)
        run = await self._store.create(caller.tenant_id, key_ref(caller.key), caller.alias,
                                       str(request_body.get("model")), "running", {"messages": messages})
        run = await self._store.update(run.tenant_id, run.id, status, output, required)
        completion["metadata"]["hisar"] = {"run_id": str(run.id), "required_action": required}
        return completion

    async def _get(self, caller: CallerKey, run_id: UUID) -> Run:
        _api_only(caller)
        run = await self._store.get(caller.tenant_id, run_id, key_ref(caller.key))
        if run is None:
            raise AppError("run_not_found", 404, "Çalıştırma bulunamadı")
        if run.status in ACTIVE and run.id not in self._tasks and self._stale(run):
            # Yarım kalmış: süreç içi kipte bu süreç başlamadan önce, kuyruk kipinde işçinin süre sınırını aştı
            run = await self._store.update(run.tenant_id, run.id, "failed", error_code="interrupted")
        return run


    def _stale(self, run: Run) -> bool:
        if self._queue is not None:
            return run.updated_at < datetime.now(UTC) - RUN_STALE
        return run.updated_at < self._booted


def _api_only(caller: CallerKey) -> None:
    if caller.is_portal_chat or caller.is_embed:
        raise AppError("forbidden", 403, "Çalıştırma API'si yalnızca kurumun API anahtarıyla")


def _chat_body(model: str, messages: list[dict], collections: list[str] | None, max_tokens: int | None) -> dict:
    body: dict = {"model": model, "messages": messages, "metadata": {}}
    if collections:
        body["metadata"]["collection_ids"] = collections
    if max_tokens:
        body["max_tokens"] = max_tokens
    return body


def _event(name: str, data: dict) -> bytes:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


def _payloads(raw: bytes) -> list[dict]:
    out: list[dict] = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            try:
                out.append(json.loads(line[6:]))
            except ValueError:
                continue
    return out


async def _single(outcome: ChatOutcome) -> AsyncIterator[bytes]:
    if isinstance(outcome, Completion):
        body = outcome.body
        yield f"data: {json.dumps({'choices': [{'delta': {'content': body['choices'][0]['message']['content']}}], 'metadata': body.get('metadata')}, ensure_ascii=False)}\n\n".encode()  # noqa: E501


def booted_now() -> datetime:
    return datetime.now(UTC)
