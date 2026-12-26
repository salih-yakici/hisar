"""Çalıştırma API'si (ADR-046): `/v1/runs` — senkron, akış (SSE) ve arka plan; onay (`requires_action`) ve devam.

Asistan aynı ajan döngüsüyle (AgentRunner) çalışır; çalıştırma kaydı (`runs`, göç 0055) yalnızca başlatan anahtarındır.
Onaya düşen çalıştırma aynı kimlikle `actions` ucundan sürer: karar ajan döngüsüne `hisar_action` olarak gider ve
checkpointer'daki thread kaldığı yerden devam eder (ADR-044). İçerik loglanmaz (ANAYASA §7.7).

Arka plan (H20 adım 7b, §15.13): koşu satırı ve DBOS işi aynı transaction'da; `runs-worker` yürütür. DBOS'ta yalnızca
kimlikler (§2): müşteri anahtarı satırda şifreli (Crypto, bağlam = koşu kimliği), işçi çağıranı LiteLLM'den yeniden
doğrular (anahtar iptal edildiyse ya da kiracı durdurulduysa koşu başlamaz). İş tek yürütücüdedir; işçi düşerse DBOS
işi kurtarır ve grafik checkpointer'daki son süper adımdan sürer. Senkron ve akış koşusu istek sürecindedir: süreç
düşerse koşu okunurken `failed: interrupted` olur. Durum değişince kurumun webhook'larına bildirim (içeriksiz).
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
from typing import Any
from uuid import UUID, uuid5

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from hisar_core.limits import Limit
from modules.harness.contract import AgentRunStatus
from modules.harness.domain.agent import conversation
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Completion, Stream
from modules.harness.domain.decision import parse as parse_decision
from modules.harness.domain.decision import wire
from modules.harness.domain.run import ACTIVE, Reservation, Run, key_ref, outcome_of, parse_request, public
from modules.harness.ports import FileStore, RunIdempotency, RunStore, TenantLimits
from modules.harness.services.run_result import EmptyAnswerError

log = logging.getLogger("hisar.runs")
RUN_STALE = timedelta(minutes=45)        # istek sürecindeki koşu (senkron / akış): ağ geçidi süresinden çok uzun

Handler = Callable[..., Awaitable[ChatOutcome]]
Authenticate = Callable[[str], Awaitable[CallerKey]]


@dataclass(frozen=True)
class Accepted:
    """Arka plan: 202 + çalıştırma (queued)."""
    run: dict[str, Any]


@dataclass(frozen=True)
class Done:
    run: dict[str, Any]


@dataclass(frozen=True)
class Events:
    chunks: AsyncIterator[bytes]


def task_run_thread(task_id: UUID, run_id: UUID) -> UUID:
    """Görev koşusunun thread'i (AM2): görevden ve koşudan türer, her koşu temiz başlar."""
    return uuid5(task_id, str(run_id))


class RunService:
    def __init__(self, store: RunStore, handle: Handler, limits: TenantLimits, files: FileStore | None,
                 box: Crypto | None = None,
                 notify: Callable[[UUID, dict[str, Any], UUID | None], Awaitable[None]] | None = None,
                 authenticate: Authenticate | None = None, idempotency: RunIdempotency | None = None,
                 task_finished: Callable[[Run], Awaitable[None]] | None = None) -> None:
        """`box`: arka plan için şart (yoksa arka plan istenemez). `authenticate`: işçide anahtarı doğrular.
        `idempotency`: `Idempotency-Key` kaydı (yoksa başlık kabul edilmez)."""
        self._store, self._handle, self._limits, self._files = store, handle, limits, files
        self._box, self._notify, self._authenticate = box, notify, authenticate
        self._idempotency = idempotency
        self._task_finished = task_finished          # görev koşusu bitti / onay bekliyor: sahibine bildirim (OT)

    # --- başlat ----------------------------------------------------------------------------------------------
    async def start(self, caller: CallerKey, body: object,
                    idempotency_key: str | None = None) -> Accepted | Done | Events:
        """`Idempotency-Key` (ANAYASA §5): aynı anahtarla aynı gövde ikinci kez koşu açmaz; koşunun güncel hâli döner.
        Kapsam API anahtarı başına, görevde görev (anahtarı her tetikte değişir); kayıtta yalnızca koşu kimliği (içerik
        yok), 24 saat. Arka planda anahtar koşu satırıyla aynı işlemde yazılır (`RunStore.enqueue`)."""
        _api_only(caller)
        if idempotency_key is None:
            return await self._start(caller, body)
        idempotency = self._idempotency
        if idempotency is None:
            raise AppError("validation_error", 422, "Idempotency-Key bu kurulumda desteklenmiyor")
        owner = f"task:{caller.task_id}" if caller.is_task and caller.task_id else key_ref(caller.key)
        t, scope = caller.tenant_id, f"runs.create:{owner}"
        if is_object(body) and body.get("background") is True:
            return await self._start(caller, body, reservation=Reservation(scope, idempotency_key, _fingerprint(body)))
        stored = await idempotency.reserve(t, scope, idempotency_key, _fingerprint(body))
        if stored is not None:
            return Done(await self.get(caller, UUID(stored["run_id"])))
        try:
            result = await self._start(caller, body, lambda run_id: idempotency.complete(
                t, scope, idempotency_key, {"run_id": str(run_id)}))
        except BaseException:
            await idempotency.release(t, scope, idempotency_key)    # koşu açılmadıysa anahtar boşalır
            raise
        return result

    async def _start(self, caller: CallerKey, body: object, opened: Callable[[UUID], Awaitable[None]] | None = None,
                     reservation: Reservation | None = None) -> Accepted | Done | Events:
        t = caller.tenant_id
        req = parse_request(body, await self._limits.get(t, Limit.API_RUN_FILES_MAX),
                            await self._limits.get(t, Limit.API_RUN_FILE_MAX_BYTES))
        input: dict[str, Any] = {"messages": req.messages, "collection_ids": req.collection_ids,
                                 "files": sorted(req.files)}
        if req.max_tokens:
            input["max_tokens"] = req.max_tokens
        if req.end_user:
            input["user"] = req.end_user
        if req.background:
            run_id = uuid.uuid4()
            run = await self.enqueue(caller, run_id, req.model, input,
                                     {k: base64.b64encode(v).decode() for k, v in req.files.items()},
                                     reservation=reservation)
            return Accepted(public(run)) if run.id == run_id else Done(public(run))      # tekrar: ilk koşu
        run = await self._store.create(t, key_ref(caller.key), caller.alias, req.model, "running", input)
        if opened is not None:            # koşu açıldı: tekrar gelen istek artık onu görür (yürütme sürerken de)
            await opened(run.id)
        return await self._run_here(caller, run, run_chat_body(run), req.files, stream=req.stream)

    async def act(self, caller: CallerKey, run_id: UUID, action_id: UUID, body: object) -> Accepted | Done | Events:
        """Onay / ret: aynı anahtar, bekleyen işlem bu çalıştırmanın."""
        _api_only(caller)
        b = body if is_object(body) else {}
        decision = parse_decision(b, action_id=action_id)          # approve | reject | edit | respond (OT O4)
        run = await self._get(caller, run_id)
        required: dict[str, Any] = run.required_action or {}
        waiting: dict[str, Any] = required.get("action") or {}
        if run.status != AgentRunStatus.REQUIRES_ACTION or str(waiting.get("id")) != str(action_id):
            raise AppError("run_not_waiting", 409, "Çalıştırma bu işlem için onay beklemiyor")
        command = {"action": wire(decision)}
        if b.get("background") is True:
            queued = await self._store.requeue(run.tenant_id, run.id, action_id, key_ref(caller.key),
                                               await self._sealer().seal(caller.key, str(run.id)), command)
            if queued is None:                       # arada başka karar geldi
                raise AppError("run_not_waiting", 409, "Çalıştırma bu işlem için onay beklemiyor")
            return Accepted(public(queued))
        run = await self._store.update(run.tenant_id, run.id, "running")
        return await self._run_here(caller, run, run_chat_body(run, command), {}, stream=b.get("stream") is True)

    async def _run_here(self, caller: CallerKey, run: Run, chat: dict[str, Any], files: dict[str, bytes],
                        *, stream: bool) -> Done | Events:
        """Senkron ya da akış: bu istek sürecinde."""
        if stream:
            return Events(self._stream(caller, run, chat, files))
        return Done(public(await self.execute(caller, run, chat, files, raise_errors=True)))

    def _sealer(self) -> Crypto:
        if self._box is None:
            raise AppError("queue_disabled", 503, "Arka plan çalıştırma kapalı (kasa ya da RUNS_KEY_SECRET)")
        return self._box

    async def enqueue(self, caller: CallerKey, run_id: UUID, model: str, input: dict[str, Any],
                      files: dict[str, str], *, thread_id: UUID | None = None,
                      command: dict[str, Any] | None = None, reservation: Reservation | None = None) -> Run:
        """Arka plan koşusu: anahtar şifreli satırda, iş DBOS'ta (bölüm = görev ya da thread). Kurumun sınırı
        (`background_runs_per_tenant`) doluysa 429. Görev koşusu kendi thread'inde (AM2; OT O3 K5'teki ortak thread
        kalktı): önceki koşuların bağlamı taşınmaz, süreklilik görev belleğinde; thread saklanır (koşu dökümü),
        aynı görevin koşuları sırayla yürür (bölüm görev)."""
        t = caller.tenant_id
        if thread_id is None and caller.is_task and caller.task_id:
            thread_id = task_run_thread(UUID(caller.task_id), run_id)
        run = await self._store.enqueue(t, run_id, key_ref(caller.key), caller.alias, model, input,
                                        await self._sealer().seal(caller.key, str(run_id)), files,
                                        limit=await self._limits.get(t, Limit.BACKGROUND_RUNS_PER_TENANT),
                                        thread_id=thread_id, command=command,
                                        channel="task" if caller.is_task else "api",
                                        task_id=UUID(caller.task_id) if caller.task_id else None,
                                        reservation=reservation)
        if run is None:
            raise AppError("background_run_limit", 429, "Kurumun arka plan koşusu sınırı dolu; biri bitince dene")
        return run

    async def execute_queued(self, tenant_id: UUID, run_id: UUID) -> str:
        """İşçi (runs-worker, DBOS işi): kuyruktaki koşuyu alır ve yürütür. Anahtar çözülemez ya da artık geçerli
        değilse koşu başlamaz (failed). Thread'de istek sürecinde koşu sürüyorsa "busy" (iş bekleyip yeniden dener)."""
        claimed = await self._store.claim(tenant_id, run_id)
        if claimed == "busy":
            return "busy"
        if claimed is None:                   # iptal edildi, bitti ya da kuyruk koşusu değil
            settled = await self._store.find(tenant_id, run_id)
            if settled is not None:           # sonuç yazıldı, işçi bildirimden önce düştü: bildirim tamamlanır (tekil)
                await self.settle(settled)
            return "skipped"
        run = claimed.run
        try:
            key = await self._sealer().open(claimed.key_sealed, str(run_id))
            if self._authenticate is None:
                raise RuntimeError("işçide anahtar doğrulama bağlanmadı (RunService authenticate)")
            caller = await self._authenticate(key)
        except CryptoError:
            return (await self._fail(run, "internal_error")).status
        except AppError as exc:                # anahtar iptal, kiracı durduruldu, ağ geçidi yok
            return (await self._fail(run, exc.code)).status
        if caller.tenant_id != tenant_id or key_ref(caller.key) != run.key_ref:
            return (await self._fail(run, "internal_error")).status
        files = {k: base64.b64decode(v) for k, v in claimed.files.items()}
        done = await self.execute(caller, run, run_chat_body(run, claimed.command), files, durable=True,
                                  recovering=claimed.recovered)
        return done.status

    async def _fail(self, run: Run, code: str) -> Run:
        return await self.settle(await self._store.update(run.tenant_id, run.id, "failed", error_code=code))

    async def settle(self, run: Run) -> Run:
        """Durum değişikliğinin bildirimi (webhook, ADR-048); bildirim hatası sonucu etkilemez."""
        if self._notify is not None and run.status in (AgentRunStatus.REQUIRES_ACTION, AgentRunStatus.COMPLETED,
                                                            AgentRunStatus.FAILED):
            hook = run.input.get("webhook_id") if is_object(run.input) else None
            await self._notify(run.tenant_id, public(run), UUID(str(hook)) if hook else None)
        if self._task_finished is not None and run.task_id is not None and \
                run.status in (AgentRunStatus.COMPLETED, AgentRunStatus.FAILED, AgentRunStatus.REQUIRES_ACTION):
            await self._task_finished(run)
        return run

    async def execute(self, caller: CallerKey, run: Run, chat: dict[str, Any], files: dict[str, bytes],
                      *, raise_errors: bool = False, durable: bool = False, recovering: bool = False) -> Run:
        """Koşuyu bu süreçte yürütür ve sonucunu yazar (senkron, işçi ya da thread koşusu)."""
        extra: dict[str, Any] = {"durable": True, "recovering": recovering} if durable else {}
        if run.thread_id is not None:
            extra["thread"] = str(run.thread_id)
        try:
            outcome = await self._handle(caller, chat, run_id=run.id, inline_files=files, **extra)
        except asyncio.CancelledError:
            if not durable:                    # arka plan koşusu süreç kapanınca kalır: DBOS kurtarır
                await self._store.update(run.tenant_id, run.id, "cancelled", error_code="cancelled")
            raise
        except AppError as exc:
            run = await self.settle(await self._store.update(run.tenant_id, run.id, "failed", error_code=exc.code))
            await _release(exc.result.release if isinstance(exc, EmptyAnswerError) else None)
            if raise_errors:
                raise
            return run
        except Exception as exc:
            log.exception("runs.failed", exc_info=exc)
            return await self.settle(await self._store.update(run.tenant_id, run.id, "failed",
                                                               error_code="internal_error"))
        release = outcome.release if isinstance(outcome, Completion) else None
        if await self._store.status(run.tenant_id, run.id) == "cancelled":   # iptal edildi: sonuç yazılmaz
            await _release(release)
            return run
        if not isinstance(outcome, Completion):          # akışsız çağrıldı; savunma
            return await self.settle(await self._store.update(run.tenant_id, run.id, "failed",
                                                               error_code="internal_error"))
        message = outcome.body["choices"][0]["message"].get("content") or ""
        status, output, required = outcome_of(outcome.body.get("metadata") or {}, message)
        run = await self.settle(await self._store.update(run.tenant_id, run.id, status, output, required))
        await _release(release)
        return run

    async def _stream(self, caller: CallerKey, run: Run, chat: dict[str, Any],
                      files: dict[str, bytes]) -> AsyncIterator[bytes]:
        """OpenAI Responses olay adlarıyla hizalı SSE: run.created → run.step / run.delta → run.completed |
        run.requires_action | run.failed."""
        yield _event("run.created", public(run))
        text: list[str] = []
        meta: dict[str, Any] = {}
        try:
            outcome = await self._handle(caller, chat | {"stream": True}, run_id=run.id, inline_files=files)
            chunks = outcome.chunks if isinstance(outcome, Stream) else _single(outcome)
            async for raw in chunks:
                for payload in _payloads(raw):
                    if "error" in payload:
                        err = payload["error"] if is_object(payload["error"]) else {}
                        failed = await self.settle(await self._store.update(
                            run.tenant_id, run.id, "failed", error_code=str(err.get("code") or "internal_error")))
                        yield _event("run.failed", public(failed))
                        return
                    if is_object(payload.get("hisar")) and payload["hisar"].get("type") == "step":
                        yield _event("run.step", {"run_id": str(run.id), "step": payload["hisar"]})
                    for choice in payload.get("choices") or ():
                        part: dict[str, Any] = choice.get("delta") or {}
                        delta = part.get("content")
                        if delta:
                            text.append(delta)
                            yield _event("run.delta", {"run_id": str(run.id), "delta": delta})
                    if is_object(payload.get("metadata")):
                        meta = payload["metadata"]
        except AppError as exc:
            failed = await self.settle(await self._store.update(run.tenant_id, run.id, "failed", error_code=exc.code))
            yield _event("run.failed", public(failed))
            return
        status, output, required = outcome_of(meta, str(meta.get("answer") or "".join(text)))
        done = await self.settle(await self._store.update(run.tenant_id, run.id, status, output, required))
        waiting = status == AgentRunStatus.REQUIRES_ACTION
        yield _event("run.requires_action" if waiting else "run.completed", public(done))

    # --- oku / iptal / dosya ---------------------------------------------------------------------------------
    async def get(self, caller: CallerKey, run_id: UUID) -> dict[str, Any]:
        return public(await self._get(caller, run_id))

    async def cancel(self, caller: CallerKey, run_id: UUID) -> dict[str, Any]:
        run = await self._get(caller, run_id)
        if run.status in (*ACTIVE, AgentRunStatus.REQUIRES_ACTION):
            run = await self._store.update(run.tenant_id, run.id, "cancelled", error_code="cancelled")
        return public(run)

    async def download(self, caller: CallerKey, run_id: UUID, file_id: UUID) -> tuple[str, str, bytes]:
        run = await self._get(caller, run_id)
        found = await self._store.file(run.tenant_id, run.id, file_id)
        data = await self._files.read_generated(found[2]) if found and self._files is not None else None
        if found is None or data is None:
            raise AppError("file_not_found", 404, "Dosya bulunamadı ya da indirme süresi doldu")
        return found[0], found[1], data

    async def adopt(self, caller: CallerKey, request_body: dict[str, Any],
                    completion: dict[str, Any]) -> dict[str, Any]:
        """`/v1/chat/completions` onaya düştüyse (API anahtarı): çalıştırma kaydı açılır, yanıta
        `metadata.hisar.required_action` eklenir; devam `/v1/runs/{id}/actions/{aid}` ile."""
        meta: dict[str, Any] = completion.get("metadata") or {}
        if not is_object(meta.get("pending_action")) or caller.is_portal_chat or caller.is_embed:
            return completion
        messages = conversation(request_body.get("messages"))        # resim yerine adı (GR; bayt kayda girmez)
        message = completion["choices"][0]["message"].get("content") or ""
        status, output, required = outcome_of(meta, message)
        run = await self._store.create(caller.tenant_id, key_ref(caller.key), caller.alias,
                                       str(request_body.get("model")), "running", {"messages": messages})
        run = await self._store.update(run.tenant_id, run.id, status, output, required)
        completion["metadata"]["hisar"] = {"run_id": str(run.id), "required_action": required}
        return completion

    async def _get(self, caller: CallerKey, run_id: UUID) -> Run:
        _api_only(caller)
        if caller.is_task and caller.task_id:    # OT O2: görevin koşusu, sahibinin (yeni) görev anahtarıyla
            run = await self._store.get_task_run(caller.tenant_id, run_id, UUID(caller.task_id))
        else:
            run = await self._store.get(caller.tenant_id, run_id, key_ref(caller.key))
        if run is None:
            raise AppError("run_not_found", 404, "Çalıştırma bulunamadı")
        if run.status in ACTIVE and not run.durable and run.updated_at < datetime.now(UTC) - RUN_STALE:
            # İstek sürecindeki koşu yarım kaldı (süreç düştü); arka plan koşusunu DBOS kurtarır
            run = await self._store.update(run.tenant_id, run.id, "failed", error_code="interrupted")
        return run


async def _release(release: Callable[[], Awaitable[None]] | None) -> None:
    """Biten arka plan koşusunun durumunu siler; yalnız sonucu yazıldıktan sonra (CY): arada düşülürse kurtarma biten
    grafikten aynı sonucu yazar. Silinemezse sonuç değişmez, kalanı saklama süpürmesi toplar."""
    if release is None:
        return
    try:
        await release()
    except Exception:
        log.warning("runs.state_delete_failed", exc_info=True)


def _fingerprint(body: object) -> str:
    return canonical_digest(body, default=str)


def _api_only(caller: CallerKey) -> None:
    if caller.is_portal_chat or caller.is_embed or caller.is_phone:
        raise AppError("forbidden", 403, "Çalıştırma API'si yalnızca kurumun API anahtarıyla")


def run_chat_body(run: Run, command: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ajan döngüsünün gövdesi koşunun girdisinden; devamda karar `hisar_action`."""
    body: dict[str, Any] = {"model": run.model, "messages": run.input["messages"], "metadata": {}}
    if run.input.get("collection_ids"):
        body["metadata"]["collection_ids"] = run.input["collection_ids"]
    if run.input.get("max_tokens"):
        body["max_tokens"] = run.input["max_tokens"]
    if run.input.get("user"):                           # son kullanıcı (8d)
        body["user"] = run.input["user"]
    if command is not None:
        body["metadata"]["hisar_action"] = command["action"]
    return body


def _event(name: str, data: dict[str, Any]) -> bytes:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


def _payloads(raw: bytes) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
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
        chunk = {"choices": [{"delta": {"content": body["choices"][0]["message"]["content"]}}],
                 "metadata": body.get("metadata")}
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode()
