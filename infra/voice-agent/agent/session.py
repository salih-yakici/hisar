"""Bir sesli görüşme (ADR-089): oturum bileti → Pipecat hattı → görüşme kaydı.

Bilet portal-api'den (Redis `vt:<bilet>`, 60 sn, tek kullanım — GETDEL): kurum, asistanın kısa adı, kişinin kısa
ömürlü portal anahtarı, ses kanalı ayarları, kurumun eşzamanlı görüşme sınırı. Kurum sınırı Redis sayacıyla
(`vc:<kurum>`), süreç sınırı semaforla. Görüşme bitince üst veri (süre, tur, gecikmeler, bitiş nedeni; içerik yok)
voice-service'e."""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass

import httpx
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import EndFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_start import TranscriptionUserTurnStartStrategy, VADUserTurnStartStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from agent.clients import HisarClient, HisarError
from agent.config import Settings
from agent.services import CallStats, DenoiseFilter, HisarAgent, HisarSTT, HisarTTS

TICKET_PREFIX = "vt:"
COUNTER_PREFIX = "vc:"


@dataclass(frozen=True)
class Ticket:
    tenant_id: str
    assistant: str
    key: str
    voice: str
    greeting: str
    interruptions: bool
    silence_s: int
    max_minutes: int
    handoff: str
    max_concurrent: int


class TicketError(Exception):
    """Bilet geçersiz, süresi dolmuş ya da kullanılmış (ayrım verilmez)."""


def parse_ticket(raw: bytes | str | None) -> Ticket:
    if not raw:
        raise TicketError("invalid")
    try:
        d = json.loads(raw)
        v = d["voice"]
        return Ticket(str(d["tenant_id"]), str(d["assistant"]), str(d["key"]), str(v.get("voice") or "varsayilan"),
                      str(v.get("greeting") or ""), bool(v.get("interruptions", True)),
                      max(5, min(int(v.get("silence_s", 20)), 120)), max(1, min(int(v.get("max_minutes", 10)), 30)),
                      str(v.get("handoff") or ""), max(1, int(d.get("max_concurrent", 3))))
    except (ValueError, KeyError, TypeError):
        raise TicketError("invalid") from None


async def take_ticket(redis, token: str) -> Ticket:
    if not token or len(token) > 128:
        raise TicketError("invalid")
    return parse_ticket(await redis.getdel(TICKET_PREFIX + token))


async def acquire_slot(redis, ticket: Ticket) -> bool:
    """Kurumun eşzamanlı görüşme sınırı; sayaç görüşme süresinden biraz uzun yaşar (süreç düşse de kendiliğinden
    temizlenir)."""
    key = COUNTER_PREFIX + ticket.tenant_id
    count = await redis.incr(key)
    await redis.expire(key, ticket.max_minutes * 60 + 120)
    if count > ticket.max_concurrent:
        await redis.decr(key)
        return False
    return True


async def release_slot(redis, ticket: Ticket) -> None:
    await redis.decr(COUNTER_PREFIX + ticket.tenant_id)


def build_pipeline(transport, ticket: Ticket, client: HisarClient, stats: CallStats, settings: Settings):
    context = LLMContext()
    start = [VADUserTurnStartStrategy(enable_interruptions=ticket.interruptions),
             TranscriptionUserTurnStartStrategy(enable_interruptions=ticket.interruptions)]
    user_agg, assistant_agg = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.3)),
        user_turn_strategies=UserTurnStrategies(start=start),
        user_idle_timeout=float(ticket.silence_s)))
    pipeline = Pipeline([
        transport.input(),
        HisarSTT(client, stats),
        user_agg,
        HisarAgent(client, ticket.assistant, stats, ticket.handoff),
        HisarTTS(client, ticket.voice, stats, settings.sample_rate_out),
        transport.output(),
        assistant_agg,
    ])
    return pipeline, user_agg


async def run_call(websocket, ticket: Ticket, settings: Settings, http: httpx.AsyncClient) -> dict:
    """Görüşmeyi yürütür; bitince kayıt özeti (içerik yok) döner."""
    stats, started, reason = CallStats(), time.time(), {"value": "client_left"}
    client = HisarClient(http, settings.voice_url, settings.agent_url, ticket.key)
    transport = FastAPIWebsocketTransport(websocket=websocket, params=FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False,
        audio_in_sample_rate=settings.sample_rate_in, audio_out_sample_rate=settings.sample_rate_out,
        serializer=ProtobufFrameSerializer(),
        audio_in_filter=DenoiseFilter(settings.denoise_model) if settings.denoise else None))
    pipeline, user_agg = build_pipeline(transport, ticket, client, stats, settings)
    worker = PipelineWorker(pipeline, idle_timeout_secs=None, params=PipelineParams(
        audio_in_sample_rate=settings.sample_rate_in, audio_out_sample_rate=settings.sample_rate_out,
        enable_metrics=True))
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)

    async def end(why: str) -> None:
        reason["value"] = why
        await worker.queue_frames([EndFrame()])

    @worker.rtvi.event_handler("on_client_ready")
    async def on_ready(_rtvi):
        if ticket.greeting:
            await worker.queue_frames([TTSSpeakFrame(ticket.greeting)])

    @user_agg.event_handler("on_user_turn_idle")
    async def on_idle(_aggregator):
        await end("silence")

    @transport.event_handler("on_client_disconnected")
    async def on_left(_transport, _client):
        await runner.cancel()

    async def limit() -> None:
        await asyncio.sleep(ticket.max_minutes * 60)
        await end("max_duration")

    timer = asyncio.create_task(limit())
    try:
        await runner.run()
    finally:
        timer.cancel()
    summary = {"assistant": ticket.assistant, "duration_s": round(time.time() - started, 1),
               "end_reason": reason["value"], **stats.summary()}
    try:
        await client.record_call(summary)
    except (HisarError, httpx.HTTPError) as exc:
        logger.warning(f"voice.call_record_failed {getattr(exc, 'code', type(exc).__name__)}")
    return summary
