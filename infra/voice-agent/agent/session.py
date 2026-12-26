"""Bir sesli görüşme (ADR-089): oturum bileti → Pipecat hattı → görüşme kaydı.

Bilet portal-api'den (Redis `vt:<bilet>`, 60 sn, tek kullanım — GETDEL): kurum, asistanın kısa adı, kişinin kısa
ömürlü portal anahtarı, ses kanalı ayarları, kurumun eşzamanlı görüşme sınırı. Kurum sınırı Redis sayacıyla
(`vc:<kurum>`), süreç sınırı semaforla. Görüşme bitince üst veri (süre, tur, gecikmeler, bitiş nedeni), konuşma
ölçüleri ve turlar (denetim izi, ADR-089 ek 3) voice-service'e; turlar Pipecat'in tur olaylarından
(`on_user_turn_stopped`, `on_assistant_turn_stopped`), gecikme `UserBotLatencyObserver`'dan, konuşma süreleri
`SpeakingObserver`'dan. Metin loglanmaz.

Telefon (TEL, ADR-106): bilet Redis'ten değil, portal-api'nin telefon bileti ucundan (numara → kurum ve asistan,
kişisiz anahtar); aynı hat Asterisk serileştiricisiyle (slin16, 16 kHz giriş ve çıkış), RTVI yok, karşılama bağlantıda.
Kurumun eşzamanlı görüşme sayacı tarayıcıyla ortak; kayıt `channel = phone`."""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, replace

import httpx
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import EndFrame, TTSSpeakFrame
from pipecat.observers.speaking_observer import SpeakingObserver, SpeechEventKind
from pipecat.observers.user_bot_latency_observer import MeasuredFrom, UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_start import TranscriptionUserTurnStartStrategy, VADUserTurnStartStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from agent.asterisk import ASTERISK_RATE, AsteriskFrameSerializer
from agent.clients import HisarClient, HisarError, phone_session
from agent.config import Settings
from agent.services import CallStats, DenoiseFilter, Fillers, HisarAgent, HisarSTT, HisarTTS
from agent.speaker import SpeakerGate, SpeakerParams
from agent.speaker_model import Embedder, GateObserver, SpeakerStats, load_speaker_model, workers

TICKET_PREFIX = "vt:"
COUNTER_PREFIX = "vc:"
BROWSER, PHONE = "browser", "phone"         # görüşmenin geldiği yol (voice `CallChannel`)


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
    checklist: tuple[str, ...] = ()        # kalite kontrol listesi (S6b): kayıtla voice-service'e, analizde kullanılır
    filler: bool = True                    # araç başlarken / cevap gecikince ara cümle (bekleme ifadeleri, göç 0096)
    silence_check: bool = True             # sessizlikte önce sor, sürerse vedalaşıp kapat
    filler_after_s: float = 2.0            # araç başlayınca ara cümle bu süre içinde cevap gelmezse (asistan ayarı)
    waiting: tuple[str, ...] = ()          # kurumun cümleleri (portal biletle verir): uzun bekleme · sessizlik · veda
    silence: tuple[str, ...] = ()
    farewell: tuple[str, ...] = ()
    renew: str | None = None               # SG F2: kurum belirtecini yenileme yetkisi (portal verir)
    speaker: SpeakerParams | None = None   # KV: konuşmacı doğrulama (kurumda açıksa portal verir)
    # Görüşme sonucu (ADR-100): yayın sürümünün şeması (yalnızca açıksa) ve sürüm; kayıtla voice-service'e aynen,
    # doğrulaması orada (geçersizse sonuç çıkarılmaz)
    outcome: dict | None = None
    assistant_version: int | None = None
    channel: str = BROWSER                 # yolu bağlantı belirler (gövdedeki değere bakılmaz)


class TicketError(Exception):
    """Bilet geçersiz, süresi dolmuş ya da kullanılmış (ayrım verilmez)."""


def parse_ticket(raw: bytes | str | None) -> Ticket:
    if not raw:
        raise TicketError("invalid")
    try:
        d = json.loads(raw)
        v, w = d["voice"], d.get("wait") if isinstance(d.get("wait"), dict) else {}
        return Ticket(str(d["tenant_id"]), str(d["assistant"]), str(d["key"]), str(v.get("voice") or "default"),
                      str(v.get("greeting") or ""), bool(v.get("interruptions", True)),
                      max(5, min(int(v.get("silence_s", 20)), 120)), max(1, min(int(v.get("max_minutes", 10)), 30)),
                      str(v.get("handoff") or ""), max(1, int(d.get("max_concurrent", 3))),
                      tuple(str(x) for x in (v.get("checklist") or [])[:10] if isinstance(x, str)),
                      bool(v.get("filler", True)), bool(v.get("silence_check", True)),
                      max(0.0, min(float(v.get("filler_after_s", 2.0)), 10.0)),
                      *(_phrases(w.get(k)) for k in ("waiting", "silence", "farewell")),
                      str(d["renew"]) if isinstance(d.get("renew"), str) and d["renew"] else None,
                      _speaker(d.get("speaker")),
                      d["outcome"] if isinstance(d.get("outcome"), dict) else None,
                      _version(d.get("assistant_version")))
    except (ValueError, KeyError, TypeError):
        raise TicketError("invalid") from None


def _version(raw: object) -> int | None:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 1 else None


def _speaker(raw: object) -> SpeakerParams | None:
    """Alan yoksa ya da bozuksa özellik kapalı (bilet geçersiz sayılmaz); değerler platform aralığına sınırlanır."""
    if not isinstance(raw, dict):
        return None
    try:
        window = max(300, min(int(raw["window_ms"]), 2000))
        return SpeakerParams(threshold=max(0.10, min(float(raw["threshold"]), 0.90)),
                             enroll_ms=max(1000, min(int(raw["enroll_ms"]), 15000)), window_ms=window,
                             min_ms=min(max(200, min(int(raw["min_ms"]), 2000)), window),
                             reject_streak=max(0, min(int(raw["reject_streak"]), 20)))
    except (ValueError, KeyError, TypeError):
        return None


def _phrases(raw: object) -> tuple[str, ...]:
    return tuple(x.strip() for x in (raw if isinstance(raw, list) else [])[:10] if isinstance(x, str) and x.strip())


async def take_ticket(redis, token: str) -> Ticket:
    if not token or len(token) > 128:
        raise TicketError("invalid")
    return parse_ticket(await redis.getdel(TICKET_PREFIX + token))


async def phone_ticket(http: httpx.AsyncClient, settings: Settings, number: str) -> Ticket:
    """Telefon bileti portal-api'den (servis belirteciyle); ret HisarError, bozuk gövde TicketError."""
    raw = await phone_session(http, settings.portal_url, settings.portal_token, number)
    return replace(parse_ticket(raw), channel=PHONE, renew=None)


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


def build_pipeline(transport, ticket: Ticket, client: HisarClient, stats: CallStats, settings: Settings,
                   embedder: Embedder | None = None, speaker_stats: SpeakerStats | None = None):
    """VAD Pipecat'in `VADProcessor`'ında (birleştiricide değil); konuşmacı doğrulama açık ve model yüklüyse
    `SpeakerGate` VAD'dan sonra, STT'den önce (KV, ADR-089 ek 6)."""
    context = LLMContext()
    start = [VADUserTurnStartStrategy(enable_interruptions=ticket.interruptions),
             TranscriptionUserTurnStartStrategy(enable_interruptions=ticket.interruptions)]
    user_agg, assistant_agg = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(
        user_turn_strategies=UserTurnStrategies(start=start),
        user_idle_timeout=float(ticket.silence_s)))
    gate = ([SpeakerGate(embedder, ticket.speaker, speaker_stats, workers(settings.speaker_workers))]
            if ticket.speaker and embedder is not None and speaker_stats is not None else [])
    agent = HisarAgent(client, ticket.assistant, stats, ticket.handoff,
                       fillers=Fillers(ticket.waiting, settings.waiting_after_s, ticket.filler_after_s)
                       if ticket.filler else None)
    pipeline = Pipeline([
        transport.input(),
        VADProcessor(vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.3))),
        *gate,
        HisarSTT(client, stats),
        user_agg,
        agent,
        HisarTTS(client, ticket.voice, stats, settings.sample_rate_out),
        transport.output(),
        assistant_agg,
    ])
    track_turns(user_agg, assistant_agg, stats)
    return pipeline, user_agg, agent


def track_turns(user_agg, assistant_agg, stats: CallStats) -> None:
    """Kesinleşen kullanıcı sözü ve asistanın söylediği (kesildiyse işaretli) sırayla turlara."""
    @user_agg.event_handler("on_user_turn_stopped")
    async def on_user(_aggregator, _strategy, message):
        stats.turn("user", message.content)

    @assistant_agg.event_handler("on_assistant_turn_stopped")
    async def on_assistant(_aggregator, message):
        stats.turn("assistant", message.content, message.interrupted)


def observers(stats: CallStats) -> list:
    """Yanıt gecikmesi (kullanıcı susunca ilk ses), kırılımı (nereye gittiği) ve konuşma süreleri: Pipecat
    gözlemcileri."""
    latency, speaking = UserBotLatencyObserver(), SpeakingObserver()

    @latency.event_handler("on_latency_breakdown")
    async def on_breakdown(_observer, breakdown):
        # Yalnızca kullanıcıya cevap (karşılama ve araya girilen tur CLIENT_CONNECTED gelir, aralığı anlamsız).
        # Bekleme ve kırılım aynı cevaplardan: bekleme Pipecat'in ölçtüğü aralık (`total_secs`; parçalar bunun
        # toplamı) — GA
        if breakdown.measured_from == MeasuredFrom.USER_SILENCE:
            stats.latency.append(breakdown.total_secs * 1000)
            stats.breakdown(breakdown.contributions)

    @speaking.event_handler("on_speech_event")
    async def on_speech(_observer, event):
        if event.kind == SpeechEventKind.USER_SPEECH_STOPPED:
            stats.speech("user", event.started_at, event.timestamp)
        elif event.kind == SpeechEventKind.BOT_SPEECH_STOPPED:
            stats.speech("bot", event.started_at, event.timestamp)
    return [latency, speaking]


def out_rate(ticket: Ticket, settings: Settings) -> int:
    """Hattın çıkış hızı: telefonda Asterisk'in slin16'sı (48 → 16 kHz dönüşümü Pipecat'in çıkışında), tarayıcıda
    seslendirmenin hızı."""
    return ASTERISK_RATE if ticket.channel == PHONE else settings.sample_rate_out


def call_serializer(ticket: Ticket) -> AsteriskFrameSerializer | ProtobufFrameSerializer:
    """Tarayıcı: Pipecat protobuf (RTVI); telefon: Asterisk `chan_websocket` (JSON denetim + slin16)."""
    return AsteriskFrameSerializer() if ticket.channel == PHONE else ProtobufFrameSerializer()


def call_transport(websocket, ticket: Ticket, settings: Settings,
                   serializer: AsteriskFrameSerializer | ProtobufFrameSerializer) -> FastAPIWebsocketTransport:
    return FastAPIWebsocketTransport(websocket=websocket, params=FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False,
        audio_in_sample_rate=settings.sample_rate_in, audio_out_sample_rate=out_rate(ticket, settings),
        serializer=serializer,
        audio_in_filter=DenoiseFilter(settings.denoise_model) if settings.denoise else None))


async def run_call(websocket, ticket: Ticket, settings: Settings, http: httpx.AsyncClient) -> dict:
    """Görüşmeyi yürütür; bitince kayıt özetini (ölçüler ve turlar) döner."""
    stats, started, reason = CallStats(), time.time(), {"value": "client_left"}
    client = HisarClient(http, settings.voice_url, settings.agent_url, ticket.key, ticket.renew,
                         settings.portal_url, settings.portal_token)
    phone = ticket.channel == PHONE
    rate_out = out_rate(ticket, settings)
    serializer = call_serializer(ticket)
    transport = call_transport(websocket, ticket, settings, serializer)
    embedder = await load_speaker_model(settings.speaker_model) if ticket.speaker else None
    speaker_stats = SpeakerStats() if embedder is not None else None
    pipeline, user_agg, agent = build_pipeline(transport, ticket, client, stats, settings, embedder, speaker_stats)
    gate = next((p for p in pipeline.processors if isinstance(p, SpeakerGate)), None)
    watch = observers(stats)
    if gate is not None:                        # gözlemciler VAD karelerini kapının çıkışında görür (KV)
        watch = [GateObserver(o, gate) for o in watch]
    worker = PipelineWorker(pipeline, idle_timeout_secs=None, observers=watch, enable_rtvi=not phone,
                            params=PipelineParams(audio_in_sample_rate=settings.sample_rate_in,
                                                  audio_out_sample_rate=rate_out, enable_metrics=True))
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)

    async def end(why: str) -> None:
        reason["value"] = why
        await worker.queue_frames([EndFrame()])

    async def greet(*_args) -> None:
        if ticket.greeting:
            await worker.queue_frames([TTSSpeakFrame(ticket.greeting)])

    # Tarayıcı RTVI istemcisi hazır olunca; telefonda (RTVI yok) Asterisk bağlanınca
    if phone:
        transport.add_event_handler("on_client_connected", greet)
    else:
        worker.rtvi.add_event_handler("on_client_ready", greet)

    silence = Silence(ticket)

    @user_agg.event_handler("on_user_turn_idle")
    async def on_idle(_aggregator):
        say, close = silence.next(busy=agent.busy)
        frames = [TTSSpeakFrame(say)] if say else []
        if close:
            reason["value"] = "silence"
            frames.append(EndFrame())       # veda seslendirildikten sonra kapanır (kuyruk sırası)
        await worker.queue_frames(frames)

    @user_agg.event_handler("on_user_turn_stopped")
    async def on_spoke(_aggregator, _strategy, _message):
        silence.reset()                     # kullanıcı konuştu: sessizlik sayacı baştan

    @transport.event_handler("on_client_disconnected")
    async def on_left(_transport, _client):
        await runner.cancel()

    async def stalled() -> None:            # santral XON göndermedi (HANGUP gitti): görüşme hata ile kapanır
        reason["value"] = "error"
        await runner.cancel()

    if isinstance(serializer, AsteriskFrameSerializer):
        serializer.on_stall = stalled

    async def limit() -> None:
        await asyncio.sleep(ticket.max_minutes * 60)
        await end("max_duration")

    timer = asyncio.create_task(limit())
    try:
        await runner.run()
    finally:
        timer.cancel()
    return await finish_call(client, ticket, stats, speaker_stats, started, reason["value"])


async def finish_call(client: HisarClient, ticket: Ticket, stats: CallStats, speaker_stats: SpeakerStats | None,
                      started: float, reason: str) -> dict:
    """Görüşme kaydı (voice-service) ve konuşmacı doğrulamanın ayrı log satırı; sayaçlar kayda gitmez (KV)."""
    summary = {"call_id": stats.call_id, "assistant": ticket.assistant, "duration_s": round(time.time() - started, 1),
               "end_reason": reason, "checklist": list(ticket.checklist), **stats.summary()}
    if ticket.outcome is not None:
        summary["outcome"] = ticket.outcome
    if ticket.assistant_version is not None:
        summary["assistant_version"] = ticket.assistant_version
    if ticket.channel == PHONE:                 # tarayıcı alanı göndermez (voice-service varsayılanı browser)
        summary["channel"] = PHONE
    await record(client, summary)
    if speaker_stats is not None:
        logger.info(speaker_stats.line())
    return summary


class Silence:
    """Sessizlik (bekleme ifadeleri, göç 0096): kullanıcı `silence_s` boyunca konuşmazsa önce soru ("Orada mısınız?");
    asistan sustuktan sonra (Pipecat sayacı yeniden kurar) yine sessizse veda ve kapanış. Kapalıysa ya da cümle
    yoksa ilk sessizlikte doğrudan kapanır (eski davranış). Asistan cevap hazırlarken (araç, ara cümleden sonra)
    sessizlik sayılmaz: hiçbir şey söylenmez, cevap seslendirilip bitince Pipecat sayacı yeniden kurar."""

    def __init__(self, ticket: Ticket) -> None:
        self._ticket, self._asked, self._next = ticket, False, 0

    def next(self, busy: bool = False) -> tuple[str | None, bool]:
        """(söylenecek cümle, görüşme kapansın mı)."""
        if busy:
            return None, False
        t = self._ticket
        if t.silence_check and t.silence and not self._asked:
            self._asked = True
            phrase = t.silence[self._next % len(t.silence)]
            self._next += 1
            return phrase, False
        return (t.farewell[0] if t.silence_check and t.farewell else None), True

    def reset(self) -> None:
        self._asked = False


RECORD_ATTEMPTS = 3


async def record(client: HisarClient, summary: dict, delay_s: float = 1.0) -> bool:
    """Kayıt denetim izi: geçici hatada (ağ, 5xx) birkaç kez yeniden denenir; doğrulama hatası denenmez."""
    for attempt in range(RECORD_ATTEMPTS):
        try:
            await client.record_call(summary)
            return True
        except (HisarError, httpx.HTTPError) as exc:
            transient = not isinstance(exc, HisarError) or exc.status >= 500
            if not transient or attempt == RECORD_ATTEMPTS - 1:
                logger.warning(f"voice.call_record_failed {getattr(exc, 'code', type(exc).__name__)}")
                return False
            await asyncio.sleep(delay_s * (attempt + 1))
    return False
