"""Toplu transkripsiyon ve analiz (SES S5, ADR-088 eki).

`BatchService` (portal ve genel API): taslak → dosya ekle → başlat (anahtar Crypto ile satırda, iş kuyruğa; gece
işaretliyse pencere başına ertelenir) → liste, ayrıntı, transkript, iptal, sil.

`BatchRunner` (voice-worker, DBOS adımları): kaydı alır, işin anahtarını açar ve LiteLLM'den yeniden doğrular (iptal
edilmiş anahtar ya da durdurulmuş kurumda iş durur), sesi kurumun sözlüğüyle yazıya döker (Speech.transcribe),
transkripti depoya yazar, `strong` rolüyle analiz eder (ChatGateway, JSON şeması). Geçici hata (geçit, zaman aşımı)
adımın yeniden denemesine bırakılır; bütçe dolması ve anahtar sorunu işi durdurur; diğer hata yalnızca o kaydı
başarısız sayar. İçerik loglanmaz; DBOS'ta yalnızca kimlik ve sonuç kodu.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID, uuid4

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.errors import AppError
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from modules.inference.contract import ChatGateway
from modules.platform.contract import ApiKeyIdentity, TenantLimits, TenantTimezones
from modules.voice.contract import (
    BATCH_APP,
    BATCH_QUEUE,
    BATCH_WORKFLOW,
    Batch,
    BatchDraft,
    BatchItem,
    BatchStatus,
    ItemStatus,
    Sentiment,
    Speech,
    TranscriptionRequest,
)
from modules.voice.domain.batches import (
    SYSTEM,
    analysis_prompt,
    analysis_schema,
    audio_key,
    clean_draft,
    job_id,
    parse_analysis,
    transcript_key,
    window_start,
)
from modules.voice.ports import AudioObjects, BatchStore, ItemResult

log = logging.getLogger("hisar.voice")
_NO_BOX = ("queue_disabled", 503, "Toplu iş bu kurulumda kapalı (VOICE_BATCH_KEY_SECRET tanımlı değil)")
TRANSIENT = {"gateway_unavailable", "model_timeout", "speech_unavailable", "quota_exceeded"}
ABORT = {"budget_exceeded", "invalid_api_key", "key_not_bound_to_tenant", "tenant_not_active",
         "voice_model_not_allowed", "chat_model_not_allowed", "batch_key_invalid"}


class TransientBatchError(Exception):
    """Geçici hata: DBOS adımı yeniden dener (mesajda içerik yok)."""


class BatchService:
    def __init__(self, store: BatchStore, objects: AudioObjects, limits: TenantLimits, box: Crypto | None,
                 zones: TenantTimezones, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        """`zones`: kurumun saat dilimi (gece penceresi kurumun saatiyle, DZ3 A5)."""
        self._store, self._objects, self._limits, self._box, self._clock = store, objects, limits, box, clock
        self._zones = zones

    async def create(self, tenant_id: UUID, draft: BatchDraft, channel: str, actor: str) -> Batch:
        limit = await self._limits.get(tenant_id, Limit.VOICE_BATCHES_PER_TENANT)
        batch = await self._store.create(tenant_id, clean_draft(draft), channel, actor, limit)
        if batch is None:
            raise AppError("batch_limit", 409, f"Kurumda en çok {limit} bitmemiş toplu iş olabilir; biri bitince dene")
        return batch

    async def add_file(self, tenant_id: UUID, batch_id: UUID, filename: str, content_type: str,
                       audio: bytes) -> BatchItem:
        if not audio:
            raise AppError("validation_error", 422, "Ses dosyası boş")
        max_bytes = await self._limits.get(tenant_id, Limit.STT_FILE_MAX_BYTES)
        if len(audio) > max_bytes:
            raise AppError("audio_too_large", 413, f"Ses dosyası en fazla {max_bytes} bayt")
        name = PurePosixPath(filename.replace("\\", "/")).name.strip()[:200] or "kayit"
        item_id = uuid4()
        key = audio_key(tenant_id, batch_id, item_id)
        batch = await self._store.get(tenant_id, batch_id)
        if batch is None:
            raise AppError("not_found", 404, "Toplu iş bulunamadı")
        if batch.status != BatchStatus.DRAFT:
            raise AppError("invalid_batch_state", 409, "Başlamış işe kayıt eklenmez")
        await self._objects.put(key, audio, content_type or "application/octet-stream")
        files_max = await self._limits.get(tenant_id, Limit.VOICE_BATCH_FILES_MAX)
        try:
            item = await self._store.add_item(tenant_id, batch_id, item_id, name, content_type or "audio/wav",
                                              len(audio), key, files_max)
        except AppError:
            await self._objects.delete([key])
            raise
        if item is None:
            await self._objects.delete([key])
            raise AppError("batch_file_limit", 409, f"Toplu işte en çok {files_max} kayıt olabilir")
        return item

    async def start(self, tenant_id: UUID, batch_id: UUID, key: str, actor: str = "") -> Batch:
        if self._box is None:
            raise AppError(*_NO_BOX)
        batch = await self._get(tenant_id, batch_id)
        if batch.status != BatchStatus.DRAFT or batch.files == 0:
            raise AppError("invalid_batch_state", 409, "Toplu iş kayıt eklenmiş taslak olmalı")
        status, not_before, delay = "queued", None, None
        if batch.night:
            start_h = await self._limits.get(tenant_id, Limit.VOICE_BATCH_WINDOW_START)
            end_h = await self._limits.get(tenant_id, Limit.VOICE_BATCH_WINDOW_END)
            not_before = window_start(self._clock(), start_h, end_h, await self._zones.timezone(tenant_id))
            if not_before is not None:
                status, delay = "waiting_window", (not_before - self._clock()).total_seconds()
        job = Job(BATCH_APP, BATCH_QUEUE, BATCH_WORKFLOW, job_id(batch_id), (tenant_id, batch_id),
                  partition=str(tenant_id), delay_s=delay)
        sealed = await self._box.seal(key, str(batch_id))
        return await self._store.start(tenant_id, batch_id, sealed, status, not_before, job, actor or batch.created_by)

    async def list(self, tenant_id: UUID, actor: str | None = None) -> list[Batch]:
        return await self._store.list(tenant_id, actor)

    async def get(self, tenant_id: UUID, batch_id: UUID) -> tuple[Batch, list[BatchItem]]:
        batch = await self._get(tenant_id, batch_id)
        return batch, [f.item for f in await self._store.files(tenant_id, batch_id)]

    async def transcript(self, tenant_id: UUID, batch_id: UUID, item_id: UUID) -> dict[str, Any]:
        await self._get(tenant_id, batch_id)
        file = next((f for f in await self._store.files(tenant_id, batch_id) if f.item.id == item_id), None)
        data = await self._objects.get(file.transcript_key) if file and file.transcript_key else None
        if data is None:
            raise AppError("not_found", 404, "Transkript yok (kayıt işlenmedi ya da başarısız)")
        return json.loads(data)

    async def cancel(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> Batch:
        return await self._store.cancel(tenant_id, batch_id, actor)

    async def delete(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> None:
        keys = await self._store.delete(tenant_id, batch_id, actor)
        if keys:
            await self._objects.delete(keys)

    async def _get(self, tenant_id: UUID, batch_id: UUID) -> Batch:
        batch = await self._store.get(tenant_id, batch_id)
        if batch is None:
            raise AppError("not_found", 404, "Toplu iş bulunamadı")
        return batch


Authenticate = Callable[[str], Awaitable[ApiKeyIdentity]]


class BatchRunner:
    def __init__(self, store: BatchStore, objects: AudioObjects, speech: Speech, chat: ChatGateway,
                 model: str, authenticate: Authenticate, box: Crypto, limits: TenantLimits) -> None:
        self._store, self._objects, self._speech, self._chat = store, objects, speech, chat
        self._model, self._authenticate, self._box, self._limits = model, authenticate, box, limits

    async def claim(self, tenant_id: UUID, batch_id: UUID) -> list[str]:
        """İş running olur; işlenecek (bekleyen) kayıtların kimlikleri. İş yoksa ya da iptal edildiyse boş."""
        if not await self._store.claim(tenant_id, batch_id):
            return []
        files = await self._store.files(tenant_id, batch_id)
        return [str(f.item.id) for f in files if f.item.status == ItemStatus.PENDING]

    async def process(self, tenant_id: UUID, batch_id: UUID, item_id: UUID) -> str:
        """Sonuç: done · failed · canceled · abort:<kod>. Geçici hata TransientBatchError (adım yeniden dener)."""
        batch = await self._store.get(tenant_id, batch_id)
        if batch is None or batch.status != BatchStatus.RUNNING:
            return "canceled"
        file = next((f for f in await self._store.files(tenant_id, batch_id) if f.item.id == item_id), None)
        if file is None or file.item.status != ItemStatus.PENDING:
            return "done"                                    # kurtarmada daha önce işlenmiş
        try:
            caller = await self._caller(tenant_id, batch_id)
        except AppError as exc:
            return f"abort:{exc.code}"
        try:
            result = await self._run(caller, batch, file.item, file.content_type, file.audio_key)
        except AppError as exc:
            if exc.code in TRANSIENT:
                raise TransientBatchError(exc.code) from None
            if exc.code in ABORT:
                return f"abort:{exc.code}"
            result = ItemResult("failed", exc.code)
        await self._store.finish_item(tenant_id, item_id, result)
        return result.status

    async def finish(self, tenant_id: UUID, batch_id: UUID, error_code: str | None = None) -> str:
        return await self._store.finish(tenant_id, batch_id, error_code)

    async def fail_item(self, tenant_id: UUID, item_id: UUID, code: str) -> None:
        """Denemeler tükendi (geçici hata sürdü): kayıt başarısız, iş sürer."""
        await self._store.finish_item(tenant_id, item_id, ItemResult("failed", code))

    async def _caller(self, tenant_id: UUID, batch_id: UUID) -> ApiKeyIdentity:
        sealed = await self._store.sealed_key(tenant_id, batch_id)
        try:
            key = await self._box.open(sealed or "", str(batch_id))
        except CryptoError:
            raise AppError("batch_key_invalid", 403, "Toplu işin anahtarı çözülemedi") from None
        caller = await self._authenticate(key)
        if caller.tenant_id != tenant_id:
            raise AppError("batch_key_invalid", 403, "Toplu işin anahtarı bu kuruma ait değil")
        return caller

    async def _run(self, caller: ApiKeyIdentity, batch: Batch, item: BatchItem, content_type: str,
                   key: str | None) -> ItemResult:
        tkey = transcript_key(caller.tenant_id, batch.id, item.id)
        stored = await self._objects.get(tkey)          # yeniden denemede yazıya dökme tekrarlanmaz
        if stored is None:
            audio = await self._objects.get(key) if key else None
            if audio is None:
                return ItemResult("failed", "batch_audio_missing")
            transcript = await self._speech.transcribe(caller, TranscriptionRequest(
                audio, item.filename, content_type, response_format="verbose_json", language=batch.language,
                timestamps=("segment",)))
            stored = transcript.body
            await self._objects.put(tkey, stored, "application/json")
        body = json.loads(stored)
        text, duration = str(body.get("text") or "").strip(), body.get("duration")
        if not text:
            return ItemResult("done", None, duration, tkey, summary="", sentiment=Sentiment.NEUTRAL)
        max_chars = await self._limits.get(caller.tenant_id, Limit.VOICE_BATCH_ANALYSIS_CHARS)
        prompt, truncated = analysis_prompt(text, batch.questions, max_chars)
        try:
            raw = await self._chat.complete_json(caller.key, self._model, SYSTEM, prompt,
                                                 analysis_schema(batch.questions), "gorusme_analizi",
                                                 {"purpose": "voice_batch", "batch_id": str(batch.id)})
            summary, sentiment, topics, answers = parse_analysis(raw, batch.questions)
        except AppError as exc:
            if exc.code in TRANSIENT or exc.code in ABORT:
                raise
            return ItemResult("failed", exc.code, duration, tkey)    # transkript kalır, analiz yok
        return ItemResult("done", None, duration, tkey, summary, sentiment, topics, answers, truncated)
