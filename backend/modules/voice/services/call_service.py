"""Sesli görüşme kaydı, analizi ve saklaması (SES S6, S6b; ADR-089 ek 3).

`CallRecorder` (voice-service iç ucu): voice-agent'ın özetini platformun metin tavanlarıyla doğrular, üst veri ve
turları yazar; analiz açıksa (`voice_call_analysis`, SecretBox var, kullanıcı konuşmuş) görüşmenin çağrı anahtarını
şifreleyip satıra koyar ve analiz işini aynı transaction'da kuyruğa koyar.

`CallAnalyzer` (voice-worker, DBOS adımı): anahtarı açar ve LiteLLM'den yeniden doğrular (başka kurumun ya da ömrü
dolmuş anahtar analizi durdurur), transkripti `strong` rolüyle ChatGateway'e katı JSON şemasıyla verir (S5 deseni),
sonucu yazar, anahtarı siler. Geçici hata (geçit, zaman aşımı, kota) adımın yeniden denemesine bırakılır.

`CallRetention` (voice-worker, zamanlanmış): kurumun `voice_call_retention_days` süresi dolan görüşmelerinin turlarını
ve analiz metnini siler, kiracı kiracı. İçerik loglanmaz; DBOS'ta yalnızca kimlik ve sonuç kodu.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox, SecretBoxError
from modules.inference.contract import ChatGateway
from modules.platform.contract import ApiKeyIdentity, TenantDirectory, TenantLimits
from modules.voice.contract import BATCH_APP, CALL_QUEUE, CALL_WORKFLOW
from modules.voice.domain.call_analysis import SYSTEM, analysis_prompt, analysis_schema, parse_analysis
from modules.voice.domain.calls import parse_summary
from modules.voice.ports import CallLog

log = logging.getLogger("hisar.voice")
TRANSIENT = {"gateway_unavailable", "model_timeout", "quota_exceeded", "rate_limited"}
Authenticate = Callable[[str], Awaitable[ApiKeyIdentity]]


class TransientCallError(Exception):
    """Geçici hata: DBOS adımı yeniden dener (mesajda içerik yok)."""


def job_id(call_id: UUID) -> str:
    return f"voice-call:{call_id}"


class CallRecorder:
    def __init__(self, calls: CallLog, limits: TenantLimits, box: SecretBox | None = None) -> None:
        """`box` yoksa (VOICE_BATCH_KEY_SECRET tanımlı değil) analiz kapalı; kayıt sürer."""
        self._calls, self._limits, self._box = calls, limits, box

    async def record(self, tenant_id: UUID, actor: str, body: dict, key: str = "") -> UUID:
        turns_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TURNS_MAX)
        chars_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TRANSCRIPT_CHARS)
        call = parse_summary(body, turns_max, chars_max)
        if self._box is None or not key or not await self._limits.get(tenant_id, Limit.VOICE_CALL_ANALYSIS):
            return await self._calls.record(tenant_id, actor, call)
        if not any(t.role == "user" for t in call.transcript):
            return await self._calls.record(tenant_id, actor, call, status="skipped")
        call_id = uuid4()
        job = Job(BATCH_APP, CALL_QUEUE, CALL_WORKFLOW, job_id(call_id), (tenant_id, call_id),
                  partition=str(tenant_id))
        return await self._calls.record(tenant_id, actor, call, call_id, "pending",
                                        self._box.seal(key, str(call_id)), job)


class CallAnalyzer:
    def __init__(self, calls: CallLog, chat: ChatGateway, model: str, authenticate: Authenticate, box: SecretBox,
                 limits: TenantLimits) -> None:
        self._calls, self._chat, self._model = calls, chat, model
        self._authenticate, self._box, self._limits = authenticate, box, limits

    async def analyze(self, tenant_id: UUID, call_id: UUID) -> str:
        """Sonuç kodu: done · skip (bekleyen analiz yok) · failed:<kod>. Geçici hata TransientCallError."""
        pending = await self._calls.pending(tenant_id, call_id)
        if pending is None:
            return "skip"
        try:
            key = self._box.open(pending.key_sealed, str(call_id))
            caller = await self._authenticate(key)
            if caller.tenant_id != tenant_id:
                raise AppError("call_key_invalid", 403, "Görüşmenin anahtarı bu kuruma ait değil")
            max_chars = await self._limits.get(tenant_id, Limit.VOICE_BATCH_ANALYSIS_CHARS)
            prompt, _ = analysis_prompt(pending.turns, pending.checklist, max_chars)
            raw = await self._chat.complete_json(caller.key, self._model, SYSTEM, prompt,
                                                 analysis_schema(pending.checklist), "sesli_gorusme_analizi",
                                                 {"purpose": "voice_call", "call_id": str(call_id)})
            analysis = parse_analysis(raw, pending.checklist, len(pending.turns))
        except SecretBoxError:
            return await self.fail(tenant_id, call_id, "call_key_invalid")
        except AppError as exc:
            if exc.code in TRANSIENT:
                raise TransientCallError(exc.code) from None
            return await self.fail(tenant_id, call_id, exc.code)
        await self._calls.save_analysis(tenant_id, call_id, analysis)
        return "done"

    async def fail(self, tenant_id: UUID, call_id: UUID, code: str) -> str:
        await self._calls.fail_analysis(tenant_id, call_id, code)
        return f"failed:{code}"


class CallRetention:
    def __init__(self, directory: TenantDirectory, calls: CallLog, limits: TenantLimits) -> None:
        self._dir, self._calls, self._limits = directory, calls, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.VOICE_CALL_RETENTION_DAYS)
                purged += await self._calls.purge_transcripts(tenant_id, max(days, 1))
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("voice.call_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("voice.call_retention", extra={"purged": purged})
        return purged
