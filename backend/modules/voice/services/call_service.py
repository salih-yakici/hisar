"""Sesli görüşme kaydı, analizi ve saklaması (SES S6, S6b; ADR-089 ek 3).

`CallRecorder` (voice-service iç ucu): voice-agent'ın özetini platformun metin tavanlarıyla doğrular, üst veri ve
turları yazar; analiz açıksa (`voice_call_analysis`, Crypto var, kullanıcı konuşmuş) görüşmenin çağrı anahtarını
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
from datetime import date
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.errors import AppError
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from modules.inference.contract import ChatGateway
from modules.platform.contract import ApiKeyIdentity, TenantDirectory, TenantLimits, TenantTimezones
from modules.studio.contract import OutcomeSchema, ValueContext
from modules.voice.contract import BATCH_APP, CALL_QUEUE, CALL_WORKFLOW
from modules.voice.domain.call_analysis import (
    CallAnalysis,
    analysis_prompt,
    analysis_schema,
    analysis_system,
    parse_analysis,
)
from modules.voice.domain.call_outcome import CallOutcome, build_outcome
from modules.voice.domain.calls import parse_summary
from modules.voice.ports import CallLog, TextMasker

log = logging.getLogger("hisar.voice")
TRANSIENT = {"gateway_unavailable", "model_timeout", "quota_exceeded", "rate_limited"}
Authenticate = Callable[[str], Awaitable[ApiKeyIdentity]]


class TransientCallError(Exception):
    """Geçici hata: DBOS adımı yeniden dener (mesajda içerik yok)."""


def job_id(tenant_id: UUID, call_id: UUID) -> str:
    """Kiracı kimliğin parçası: görüşme kimliği istemciden gelir, DBOS kimliği ise bütün kurumlarda ortaktır (CY2)."""
    return f"voice-call:{tenant_id}:{call_id}"


class CallRecorder:
    def __init__(self, calls: CallLog, limits: TenantLimits, box: Crypto | None = None) -> None:
        """`box` yoksa (VOICE_BATCH_KEY_SECRET tanımlı değil) analiz kapalı; kayıt sürer."""
        self._calls, self._limits, self._box = calls, limits, box

    async def record(self, tenant_id: UUID, actor: str, body: dict[str, Any], key: str = "") -> UUID:
        turns_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TURNS_MAX)
        chars_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TRANSCRIPT_CHARS)
        call = parse_summary(body, turns_max, chars_max)
        if call.outcome_dropped:            # görüşme kaydedilir, sonuç çıkarılmaz — düşme görünür (ADR-100), içeriksiz
            log.warning("voice.call_outcome_schema_invalid", extra={"tenant_id": str(tenant_id)})
        call_id = call.call_id or uuid4()   # eski voice-agent kimlik yollamaz
        if self._box is None or not key or not await self._limits.get(tenant_id, Limit.VOICE_CALL_ANALYSIS):
            return await self._calls.record(tenant_id, actor, call, call_id)
        if not any(t.role == "user" for t in call.transcript):
            return await self._calls.record(tenant_id, actor, call, call_id, "skipped")
        job = Job(BATCH_APP, CALL_QUEUE, CALL_WORKFLOW, job_id(tenant_id, call_id), (tenant_id, call_id),
                  partition=str(tenant_id))
        return await self._calls.record(tenant_id, actor, call, call_id, "pending",
                                        await self._box.seal(key, str(call_id)), job)


class CallAnalyzer:
    def __init__(self, calls: CallLog, chat: ChatGateway, model: str, authenticate: Authenticate, box: Crypto,
                 limits: TenantLimits, timezones: TenantTimezones, masker: TextMasker) -> None:
        """`timezones`, `masker`: görüşme sonucu (ADR-100) — gün kurum diliminde, metinler kurumun maskesiyle."""
        self._calls, self._chat, self._model = calls, chat, model
        self._authenticate, self._box, self._limits = authenticate, box, limits
        self._timezones, self._masker = timezones, masker

    async def analyze(self, tenant_id: UUID, call_id: UUID) -> str:
        """Sonuç kodu: done · skip (bekleyen analiz yok) · failed:<kod>. Geçici hata TransientCallError."""
        pending = await self._calls.pending(tenant_id, call_id)
        if pending is None:
            return "skip"
        try:
            key = await self._box.open(pending.key_sealed, str(call_id))
            caller = await self._authenticate(key)
            if caller.tenant_id != tenant_id:
                raise AppError("call_key_invalid", 403, "Görüşmenin anahtarı bu kuruma ait değil")
            max_chars = await self._limits.get(tenant_id, Limit.VOICE_BATCH_ANALYSIS_CHARS)
            schema = pending.outcome if pending.outcome is not None and pending.outcome.fields else None
            zone = await self._timezones.timezone(tenant_id) if schema is not None else None
            if schema is not None and not zone:
                log.warning("voice.call_outcome_no_timezone", extra={"tenant_id": str(tenant_id)})
            call_day = pending.call_at.astimezone(ZoneInfo(zone)).date() if zone and pending.call_at else None
            prompt, _ = analysis_prompt(pending.turns, pending.checklist, max_chars, schema, call_day)
            raw = await self._chat.complete_json(caller.key, self._model, analysis_system(schema), prompt,
                                                 analysis_schema(pending.checklist, schema), "sesli_gorusme_analizi",
                                                 {"purpose": "voice_call", "call_id": str(call_id)})
            analysis = parse_analysis(raw, pending.checklist, len(pending.turns), schema)
            outcome = await self._outcome(tenant_id, schema, analysis, call_day, zone)
        except CryptoError:
            return await self.fail(tenant_id, call_id, "call_key_invalid")
        except AppError as exc:
            if exc.code in TRANSIENT:
                raise TransientCallError(exc.code) from None
            return await self.fail(tenant_id, call_id, exc.code)
        await self._calls.save_analysis(tenant_id, call_id, analysis, outcome)
        return "done"

    async def _outcome(self, tenant_id: UUID, schema: OutcomeSchema | None, analysis: CallAnalysis,
                       call_day: date | None, zone: str | None) -> CallOutcome | None:
        """Ham değerler → doğrulanmış, maskeli sonuç belgesi; şema yoksa ya da kayıt koşulu tutmazsa None."""
        if schema is None or analysis.outcome is None or call_day is None or zone is None:
            return None
        return build_outcome(schema, analysis.outcome, ValueContext(call_day, zone),
                             await self._masker.for_tenant(tenant_id))

    async def fail(self, tenant_id: UUID, call_id: UUID, code: str) -> str:
        await self._calls.fail_analysis(tenant_id, call_id, code)
        return f"failed:{code}"


class CallRetention:
    def __init__(self, directory: TenantDirectory, calls: CallLog, limits: TenantLimits) -> None:
        self._dir, self._calls, self._limits = directory, calls, limits

    async def run(self) -> int:
        """Silinen görüşme metni sayısı. Görüşme sonucu (ADR-100) kendi süresiyle ve ayrı adımda: biri bir kurumda
        düşse de öteki koşar (KVKK silme yükümlülüğü), sayıları ayrı loglanır."""
        purged = outcomes = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.VOICE_CALL_RETENTION_DAYS)
                purged += await self._calls.purge_transcripts(tenant_id, max(days, 1))
            except Exception:
                log.warning("voice.call_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
            try:
                keep = await self._limits.get(tenant_id, Limit.VOICE_CALL_OUTCOME_RETENTION_DAYS)
                outcomes += await self._calls.purge_outcomes(tenant_id, max(keep, 1))
            except Exception:
                log.warning("voice.call_outcome_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("voice.call_retention", extra={"purged": purged})
        if outcomes:
            log.info("voice.call_outcome_retention", extra={"purged": outcomes})
        return purged
