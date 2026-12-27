"""Sesli görüşme kaydı (SES S6, ADR-089; S6b ek 3): voice-agent'ın gönderdiği özetin doğrulanması — üst veri, konuşma
ölçüleri ve turlar (denetim izi; metin tavanı `voice_call_turns_max` / `voice_call_transcript_chars`)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, as_object, is_object
from modules.studio.contract import OutcomeSchema
from modules.voice.contract import CallChannel

END_REASONS = ("client_left", "silence", "max_duration", "error")
ROLES = ("user", "assistant")
TURNS_MAX, TRANSCRIPT_CHARS = 400, 100_000
CHECKS_MAX, CHECK_ITEM_MAX = 10, 200
CALL_S_MAX = 7200                    # görüşme en çok iki saat (voice-agent özeti; daha uzunu bozuk sayılır)
CALL_MS_MAX = CALL_S_MAX * 1000
STAGE_MS_MAX = 600_000               # tek aşama (STT / LLM / TTS) bekleme süresi tavanı
COUNT_MAX = 10_000                   # tur ve söz kesme sayısı tavanı
ASSISTANT_SLUG_MAX = 80
_CODE = re.compile(r"[a-z0-9_:]{1,60}")
# Bekleme kırılımı (Pipecat UserBotLatencyObserver): kullanıcı susunca ilk sese kadar geçen sürenin parçaları
LATENCY_PARTS = ("endpointing_wait", "transcription", "turn_detection", "llm_inference", "sentence_aggregation",
                 "speech_synthesis", "output_transport", "pipeline")


@dataclass(frozen=True)
class Turn:
    role: str                                    # user · assistant
    text: str
    at_ms: int                                   # görüşme başından
    interrupted: bool = False


@dataclass(frozen=True)
class CallSummary:
    assistant: str
    duration_s: float
    turns: int
    stt: tuple[int | None, int | None]           # (ortalama, en yüksek) ms
    llm: tuple[int | None, int | None]
    tts: tuple[int | None, int | None]
    end_reason: str
    errors: tuple[str, ...]
    user_talk_s: float | None = None
    bot_talk_s: float | None = None
    interruptions: int = 0
    latency: tuple[int | None, int | None] = (None, None)    # kullanıcı susunca ilk ses: (ortalama, p95) ms
    transcript: tuple[Turn, ...] = ()
    checklist: tuple[str, ...] = ()                           # asistanın kalite kontrol listesi (görüşme anındaki)
    totals: tuple[int | None, int | None, int | None] = (None, None, None)   # STT, LLM, TTS toplam ms
    latency_parts: dict[str, int] | None = None               # bekleme kırılımı: parça → cevap başına ortalama ms
    outcome_schema: dict[str, Any] | None = None              # asistanın yayın sürümündeki sonuç şeması (ADR-100)
    assistant_version: int | None = None                      # o yayın sürümü
    outcome_dropped: bool = False                             # gövdede şema vardı ama geçersiz ya da kapalıydı
    channel: CallChannel = CallChannel.BROWSER                # görüşmenin geldiği yol (TEL; yoksa tarayıcı)
    call_id: UUID | None = None                               # voice-agent'ın görüşme başında ürettiği kimlik (CY2 K2)


def _pair(raw: object) -> tuple[int | None, int | None]:
    d = as_object(raw)

    def ms(v: object) -> int | None:
        return int(v) if isinstance(v, int | float) and 0 <= v < STAGE_MS_MAX else None
    return ms(d.get("avg_ms")), ms(d.get("max_ms"))


def _total(raw: object) -> int | None:
    """Aşamanın görüşme boyunca toplam süresi (ms); en çok iki saat."""
    v = raw.get("total_ms") if is_object(raw) else None
    return int(v) if isinstance(v, int | float) and not isinstance(v, bool) and 0 <= v <= CALL_MS_MAX else None


def _seconds(v: object, ceiling: float) -> float | None:
    return round(float(v), 1) if isinstance(v, int | float) and not isinstance(v, bool) and 0 <= v <= ceiling else None


def parse_turns(raw: object, turns_max: int, chars_max: int) -> tuple[Turn, ...]:
    """Geçerli turlar sırasıyla; boş metin atlanır, tavanı aşan tur ve metin kırpılır."""
    out: list[Turn] = []
    used = 0
    for t in as_array(raw):
        if len(out) >= turns_max or used >= chars_max:
            break
        if not is_object(t):
            continue
        role, said = t.get("role"), t.get("text")
        if not isinstance(role, str) or role not in ROLES or not isinstance(said, str):
            continue
        text = " ".join(said.split())[: chars_max - used]
        at = t.get("at_ms")
        if not text or not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= CALL_MS_MAX:
            continue
        used += len(text)
        out.append(Turn(role, text, at, t.get("interrupted") is True))
    return tuple(out)


def parse_summary(raw: dict[str, Any], turns_max: int = TURNS_MAX, chars_max: int = TRANSCRIPT_CHARS) -> CallSummary:
    assistant = str(raw.get("assistant") or "")
    reason = str(raw.get("end_reason"))
    try:
        duration, turns = float(raw.get("duration_s", -1)), int(raw.get("turns", -1))
    except (TypeError, ValueError):
        duration, turns = -1.0, -1
    channel = raw.get("channel") or CallChannel.BROWSER
    valid = (1 <= len(assistant) <= ASSISTANT_SLUG_MAX and reason in END_REASONS and 0 <= duration <= CALL_S_MAX
             and 0 <= turns <= COUNT_MAX and channel in tuple(CallChannel))
    if not valid:
        raise AppError("validation_error", 422, "Görüşme özeti geçersiz")
    errors = tuple(e for e in (raw.get("errors") or ())[:20] if isinstance(e, str) and _CODE.fullmatch(e))
    talk = as_object(raw.get("talk"))
    latency = as_object(raw.get("latency"))
    interruptions = raw.get("interruptions")
    outcome = parse_outcome_schema(raw.get("outcome"))
    return CallSummary(
        assistant, round(duration, 1), turns, _pair(raw.get("stt")), _pair(raw.get("llm")), _pair(raw.get("tts")),
        reason, errors, _seconds(talk.get("user_s"), CALL_S_MAX), _seconds(talk.get("bot_s"), CALL_S_MAX),
        interruptions if isinstance(interruptions, int) and not isinstance(interruptions, bool)
        and 0 <= interruptions <= COUNT_MAX else 0,
        _pair({"avg_ms": latency.get("avg_ms"), "max_ms": latency.get("p95_ms")}),
        parse_turns(raw.get("transcript"), turns_max, chars_max), parse_checklist(raw.get("checklist")),
        (_total(raw.get("stt")), _total(raw.get("llm")), _total(raw.get("tts"))),
        parse_latency_parts(raw.get("latency_parts")), outcome, _version(raw.get("assistant_version")),
        raw.get("outcome") is not None and outcome is None, CallChannel(channel), parse_call_id(raw.get("call_id")))


def parse_call_id(raw: object) -> UUID | None:
    """Yinelenen kaydı tekilleştiren görüşme kimliği; eski voice-agent yollamaz (None), bozuk kimlik 422."""
    if raw is None:
        return None
    try:
        return UUID(raw if isinstance(raw, str) else "")
    except ValueError:
        raise AppError("validation_error", 422, "Görüşme kimliği geçersiz") from None


def parse_outcome_schema(raw: object) -> dict[str, Any] | None:
    """Biletten gelen sonuç şeması (ADR-100): yalnızca geçerli ve açıksa saklanır; geçersizse görüşme yine kaydedilir,
    sonuç çıkarılmaz (voice-agent eski ya da bozuk gövde)."""
    if not is_object(raw):
        return None
    try:
        schema = OutcomeSchema.from_dict(raw).validated()
    except AppError:
        return None
    return schema.to_dict() if schema.enabled and schema.fields else None


def _version(raw: object) -> int | None:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 1 else None


def parse_latency_parts(raw: object) -> dict[str, int] | None:
    """Bilinen parçalar, 0–600 000 ms tam sayı; hiçbiri yoksa None (eski voice-agent ya da ölçülmemiş)."""
    d = as_object(raw)
    out = {k: int(v) for k, v in d.items() if k in LATENCY_PARTS and isinstance(v, int | float)
           and not isinstance(v, bool) and 0 <= v < STAGE_MS_MAX}
    return {k: out[k] for k in LATENCY_PARTS if k in out} or None


def parse_checklist(raw: object) -> tuple[str, ...]:
    items = (" ".join(x.split())[:CHECK_ITEM_MAX] for x in as_array(raw) if isinstance(x, str))
    return tuple(dict.fromkeys(x for x in items if x))[:CHECKS_MAX]
