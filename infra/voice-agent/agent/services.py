"""Pipecat hattının Hisar parçaları (ADR-089): her biri Pipecat'in kendi taban sınıfıyla, işi Hisar servislerine
devreder — kural, sözlük, filigran ve kayıt o servislerde.

- `HisarSTT` (SegmentedSTTService): VAD'ın kestiği konuşma parçası (WAV) → voice-service yazıya döker.
- `HisarAgent` (FrameProcessor, LLM yuvası): bağlam karesi gelince harness'ı akışla çağırır, metni Pipecat'in LLM
  kareleriyle iletir (Pipecat'in kendi model döngüsü kullanılmaz).
- `HisarTTS` (TTSService, cümle birleştirme): cümle → voice-service seslendirir (PCM 48 kHz, filigranlı).
- `DenoiseFilter` (BaseAudioFilter): DPDFNet (sherpa-onnx) gürültü bastırma; varsayılan kapalı.
- `CallStats`: tur başına STT / LLM / TTS süresi, konuşma ölçüleri ve turlar (görüşme kaydı; metin denetim izi olarak
  voice-service'e gider, loglanmaz).
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass, field
from uuid import uuid4

import numpy as np
from loguru import logger
from pipecat.audio.filters.base_audio_filter import BaseAudioFilter
from pipecat.frames.frames import (
    ErrorFrame,
    FilterControlFrame,
    FilterEnableFrame,
    Frame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.processors.frameworks.rtvi import RTVIServerMessageFrame
from pipecat.services.settings import STTSettings, TTSSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.services.tts_service import TTSService
from pipecat.utils.time import time_now_iso8601

from agent.clients import HisarClient, HisarError, RunDone, RunStep, ToolStarted

ROLES = ("system", "user", "assistant")
# Pipecat `UserBotLatencyObserver` kırılımının parçaları (1.14): susmayı bekleme (VAD stop_secs), yazıya dökme, söz
# sırası kararı, LLM ilk parça, ilk cümleyi bekleme, ilk ses, iletim ve adı konmamış ara süre
LATENCY_PARTS = ("endpointing_wait", "transcription", "turn_detection", "llm_inference", "sentence_aggregation",
                 "speech_synthesis", "output_transport", "pipeline")


@dataclass
class CallStats:
    """Görüşmenin ölçüleri: tur başına süreler (ms; ortalama ve en yüksek), hata kodları (aşama önekli: `stt:` ·
    `llm:` · `tts:`), konuşma süreleri, araya girme, kullanıcı susunca ilk sese gecikme ve turlar (Pipecat'in tur ve
    konuşma olaylarından; ADR-089 ek 3)."""
    stt: list[float] = field(default_factory=list)
    llm: list[float] = field(default_factory=list)
    tts: list[float] = field(default_factory=list)             # her cevabın ilk sesine kadar (ilk TTS, ilk parça)
    tts_total: list[float] = field(default_factory=list)       # her seslendirmenin tamamı (yük; beklemeye girmez)
    errors: list[str] = field(default_factory=list)
    latency: list[float] = field(default_factory=list)          # ms
    talk: dict = field(default_factory=lambda: {"user": 0.0, "bot": 0.0})   # sn
    interruptions: int = 0
    transcript: list[dict] = field(default_factory=list)
    started: float = field(default_factory=time.time)
    parts: dict[str, float] = field(default_factory=dict)       # bekleme kırılımı: parça → toplam ms (cevaplar boyu)
    parts_turns: int = 0                                         # kırılımı ölçülen cevap sayısı
    call_id: str = field(default_factory=lambda: str(uuid4()))   # görüşme başında; yinelenen kayıtta aynı (CY2 K2)
    fillers: int = 0                                             # söylenen ara cümle (bekleme ifadeleri)

    def breakdown(self, contributions) -> None:
        """Pipecat'in bir cevaptaki bekleme kırılımı (`LatencyContribution`: key, duration_secs; toplamı kullanıcı
        susunca ilk sese kadar geçen süre). Bilinmeyen parça "Diğer"e (`pipeline`) eklenir; böylece kırılımın toplamı
        beklemeyle aynı kalır (GA). Olmayan parça o cevapta sıfır sayılır."""
        measured = False
        for c in contributions:
            key = c.key if c.key in LATENCY_PARTS else "pipeline"
            self.parts[key] = self.parts.get(key, 0.0) + c.duration_secs * 1000
            measured = True
        if measured:
            self.parts_turns += 1

    def turn(self, role: str, text: str, interrupted: bool = False) -> None:
        if text and text.strip():
            self.transcript.append({"role": role, "text": text.strip(), "interrupted": interrupted,
                                    "at_ms": max(0, round((time.time() - self.started) * 1000))})
        if role == "assistant" and interrupted:
            self.interruptions += 1

    def speech(self, who: str, started_at: float | None, ended_at: float) -> None:
        if started_at is not None and ended_at >= started_at:
            self.talk[who] += ended_at - started_at

    def summary(self) -> dict:
        def pair(values: list[float]) -> dict:
            return {"avg_ms": round(sum(values) / len(values)) if values else None,
                    "max_ms": round(max(values)) if values else None,
                    "total_ms": round(sum(values)) if values else None, "count": len(values)}
        ordered = sorted(self.latency)
        p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))] if ordered else None
        tts = {**pair(self.tts), "total_ms": round(sum(self.tts_total)) if self.tts_total else None,
               "count": len(self.tts_total)}
        return {"turns": len(self.llm), "stt": pair(self.stt), "llm": pair(self.llm), "tts": tts,
                "errors": self.errors[-20:], "interruptions": self.interruptions,
                "talk": {"user_s": round(self.talk["user"], 1), "bot_s": round(self.talk["bot"], 1)},
                "latency": {"avg_ms": pair(self.latency)["avg_ms"], "p95_ms": round(p95) if p95 is not None else None},
                "latency_parts": {k: round(v / self.parts_turns) for k, v in self.parts.items()}
                if self.parts_turns else {}, "fillers": self.fillers,
                "transcript": self.transcript}


def _ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000


UNAVAILABLE = "Şu an cevap veremiyorum, lütfen biraz sonra tekrar deneyin."


def _spoken(exc: HisarError) -> str:
    """Hatada okunan cümle: kurumun ret metni işaretliyse o aynen (KYR), aksi hâlde genel cümle."""
    return exc.message if exc.code == "content_blocked" and exc.tenant and exc.message else UNAVAILABLE


class HisarSTT(SegmentedSTTService):
    def __init__(self, client: HisarClient, stats: CallStats, language: str | None = "tr", **kwargs) -> None:
        # Model ve dil voice-service'te (rol + kurum sözlüğü); Pipecat'in çalışırken değişen ayarları yok → None
        super().__init__(settings=STTSettings(model=None, language=None), **kwargs)
        self._client, self._stats, self._language = client, stats, language

    def can_generate_metrics(self) -> bool:
        return True

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        start = time.perf_counter()
        await self.start_processing_metrics()
        try:
            text = await self._client.transcribe(audio, self._language)
        except HisarError as exc:
            self._stats.errors.append(f"stt:{exc.code}")
            yield ErrorFrame(error=f"stt:{exc.code}")
            return
        finally:
            await self.stop_processing_metrics()
        self._stats.stt.append(_ms(start))
        if text:
            yield TranscriptionFrame(text, self._user_id, time_now_iso8601())


def wire(messages: list, handoff: str) -> list[dict]:
    """Pipecat bağlamı → OpenAI biçimi (yalnızca metin). İnsana aktarma cümlesi başa sistem iletisi olarak."""
    out = [{"role": "system", "content": f"Kullanıcı bir insanla / temsilciyle görüşmek isterse aynen şunu söyle: "
                                         f"\"{handoff}\""}] if handoff else []
    for m in messages:
        role = m.get("role") if isinstance(m, dict) else None
        content = m.get("content") if isinstance(m, dict) else None
        if role == "developer":
            role = "system"
        if role not in ROLES:
            continue
        if isinstance(content, list):          # çok parçalı içerikte yalnızca metin
            content = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
        if isinstance(content, str) and content.strip():
            out.append({"role": role, "content": content})
    return out


@dataclass
class Fillers:
    """Ara cümle (bekleme ifadeleri, göç 0096): araç başlayınca koşunun gönderdiği cümle, `tool_after_s` (asistan ayarı)
    içinde cevap gelmezse; araç olayı gelmeden cevap `after_s` saniye gecikirse kurumun "uzun bekleme" cümlelerinden
    sıradaki. Bir cevapta en çok bir tane, cevap başladıysa söylenmez (hızlı cevapta hiç duyulmaz)."""
    waiting: tuple[str, ...] = ()
    after_s: float = 3.0
    tool_after_s: float = 2.0
    _next: int = 0

    def next_waiting(self) -> str | None:
        if not self.waiting:
            return None
        phrase = self.waiting[self._next % len(self.waiting)]
        self._next += 1
        return phrase


RUN_MESSAGE = "hisar-run"           # tarayıcıya giden koşu olaylarının sunucu mesajı türü (docs/03)


class HisarAgent(FrameProcessor):
    """LLM yuvası: harness asistanı (kısa adı) `voice` kanalında. Araya girilince Pipecat bu işlemcinin süren işini
    iptal eder; akış kesilir. `fillers` verilirse beklerken ara cümle söyler (TTSSpeakFrame: seslendirilir ve
    asistanın söylediği olarak bağlama girer). `busy`: cevap hazırlanıyor (araçlar Pipecat'in değil harness'ın; Pipecat
    sessizlik sayacı bunu görmez, ara cümleden sonra sayar). Araç başlarken söylenmiş söz varsa cevap orada bölünür: söz
    araç çalışırken okunur, kayıtta ayrı asistan turu olur (AHD adım 21)."""

    def __init__(self, client: HisarClient, assistant: str, stats: CallStats, handoff: str = "",
                 on_error: Callable[[str], None] | None = None, fillers: Fillers | None = None) -> None:
        super().__init__()
        self._client, self._assistant, self._stats, self._handoff = client, assistant, stats, handoff
        self._on_error, self._fillers = on_error, fillers
        self.busy = False

    def can_generate_metrics(self) -> bool:
        return True

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if not isinstance(frame, LLMContextFrame):
            await self.push_frame(frame, direction)
            return
        messages = wire(frame.context.get_messages(), self._handoff)
        start, first = time.perf_counter(), True
        turn = {"text": False, "filled": False}
        await self.push_frame(LLMFullResponseStartFrame())
        await self.start_ttfb_metrics()
        late = asyncio.create_task(self._late(turn)) if self._fillers and self._fillers.waiting else None
        tool: asyncio.Task | None = None
        said = False                    # açık cevapta metin gönderildi
        self.busy = True
        await self._run({"event": "start"})
        try:
            async for item in self._client.chat(self._assistant, messages):
                if isinstance(item, RunStep):
                    await self._run({"event": "step", "step": item.step})
                    continue
                if isinstance(item, RunDone):
                    await self._run({"event": "done", "reply": item.reply})
                    continue
                if isinstance(item, ToolStarted):
                    if said:            # araç öncesi söz: Pipecat bekleyen cümleyi ancak cevap kapanınca okur
                        said = False
                        await self.push_frame(LLMFullResponseEndFrame())
                        await self.push_frame(LLMFullResponseStartFrame())
                    if self._fillers is not None and tool is None:     # ilk araç: gecikmeli, cevap gelirse düşer
                        tool = asyncio.create_task(self._after(turn, item.say, self._fillers.tool_after_s))
                    continue
                if first:
                    await self.stop_ttfb_metrics()
                    self._stats.llm.append(_ms(start))
                    first = False
                turn["text"] = said = True
                await self.push_frame(LLMTextFrame(item))
        except HisarError as exc:
            self._stats.errors.append(f"llm:{exc.code}")
            logger.warning(f"voice.agent_error {exc.code}")
            if self._on_error:
                self._on_error(exc.code)
            await self._run({"event": "failed", "code": exc.code})
            await self.push_frame(LLMTextFrame(_spoken(exc)))
        finally:
            self.busy = False
            for task in (late, tool):
                if task is not None:
                    task.cancel()
            await self.push_frame(LLMFullResponseEndFrame())

    async def _fill(self, turn: dict, say: str | None) -> None:
        if self._fillers is None or not say or turn["text"] or turn["filled"]:
            return
        turn["filled"] = True
        self._stats.fillers += 1
        await self.push_frame(TTSSpeakFrame(say))

    async def _run(self, data: dict) -> None:
        """Koşu olayı tarayıcıya (Pipecat RTVI sunucu mesajı): Playground çalışma paneli yazı modundaki gibi dolar.
        İçerik aynı kişinin yazı modunda gördüğüyle aynı (mühürlü ajanda adımlar sunucuda ayıklanmış)."""
        await self.push_frame(RTVIServerMessageFrame(data={"type": RUN_MESSAGE, **data}))

    async def _after(self, turn: dict, say: str, delay: float) -> None:
        if delay > 0:
            await asyncio.sleep(delay)
        await self._fill(turn, say)

    async def _late(self, turn: dict) -> None:
        await asyncio.sleep(self._fillers.after_s)
        await self._fill(turn, self._fillers.next_waiting())


class HisarTTS(TTSService):
    """Akışlı seslendirme (ADR-089 ek 4): parçalar geldiği anda çalınır. TTS ölçüsü kullanıcının beklediği süre:
    her cevabın (araçla bölündüyse her parçasının) ilk seslendirmesinde ilk parçaya kadar (`stats.tts`); sonraki
    cümleler ilk çalarken üretildiğinden beklemeye girmez, tamamı yük olarak `stats.tts_total`'a. Kurulumda akış yoksa
    (yerel) akışsız yola düşer."""

    def __init__(self, client: HisarClient, voice: str, stats: CallStats, sample_rate: int = 48_000) -> None:
        super().__init__(sample_rate=sample_rate, push_start_frame=True, push_stop_frames=True,
                         settings=TTSSettings(model=None, voice=voice, language=None))
        self._client, self._voice, self._stats = client, voice, stats
        self._stream, self._turn_first = True, True

    def can_generate_metrics(self) -> bool:
        return True

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        if isinstance(frame, LLMFullResponseStartFrame):
            self._turn_first = True                 # yeni cevap: ilk seslendirmesi beklemeyi belirler
        await super().process_frame(frame, direction)

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame | None, None]:
        start, first_of_turn, got = time.perf_counter(), self._turn_first, False
        self._turn_first = False
        await self.start_ttfb_metrics()
        try:
            async for pcm in self._audio(text):
                if not got:
                    got = True
                    await self.stop_ttfb_metrics()
                    if first_of_turn:
                        self._stats.tts.append(_ms(start))
                yield TTSAudioRawFrame(pcm, self.sample_rate, 1, context_id=context_id)
        except HisarError as exc:
            self._stats.errors.append(f"tts:{exc.code}")
            yield ErrorFrame(error=f"tts:{exc.code}")
            return
        finally:
            if not got:
                await self.stop_ttfb_metrics()
        self._stats.tts_total.append(_ms(start))

    async def _audio(self, text: str) -> AsyncGenerator[bytes, None]:
        if self._stream:
            try:
                async for pcm in self._client.speak_stream(text, self._voice):
                    yield pcm
                return
            except HisarError as exc:
                if exc.code != "streaming_unavailable":
                    raise
                self._stream = False                 # bu kurulumda akış yok: görüşme boyunca akışsız
        yield await self._client.speak(text, self._voice)


class DenoiseFilter(BaseAudioFilter):
    """DPDFNet gürültü bastırma (sherpa-onnx akışlı denoiser). Model 16 kHz; giriş hızı farklıysa sherpa içeride
    yeniden örnekler, çıkış giriş hızına geri çevrilir. Model yüklenemezse ses olduğu gibi geçer."""

    def __init__(self, model: str) -> None:
        self._model, self._denoiser, self._rate, self._enabled = model, None, 0, True
        self._pending = np.zeros(0, dtype=np.float32)

    async def start(self, sample_rate: int) -> None:
        self._rate = sample_rate
        try:
            import sherpa_onnx
            config = sherpa_onnx.OnlineSpeechDenoiserConfig(
                model=sherpa_onnx.OfflineSpeechDenoiserModelConfig(
                    dpdfnet=sherpa_onnx.OfflineSpeechDenoiserDpdfNetModelConfig(model=self._model),
                    num_threads=1, provider="cpu"))
            self._denoiser = sherpa_onnx.OnlineSpeechDenoiser(config)
        except Exception as exc:  # noqa: BLE001 — filtre yoksa ses filtresiz geçer (görüşme kesilmez; §4.2.6)
            logger.opt(exception=exc).warning("voice.denoise_unavailable")
            self._denoiser = None

    async def stop(self) -> None:
        self._denoiser = None

    async def process_frame(self, frame: FilterControlFrame) -> None:
        if isinstance(frame, FilterEnableFrame):
            self._enabled = frame.enable

    async def filter(self, audio: bytes) -> bytes:
        if self._denoiser is None or not self._enabled or not audio:
            return audio
        samples = np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0
        result = self._denoiser.run(samples, self._rate)
        out = np.asarray(result.samples, dtype=np.float32)
        if result.sample_rate != self._rate and out.size:
            idx = np.linspace(0, out.size - 1, num=round(out.size * self._rate / result.sample_rate))
            out = np.interp(idx, np.arange(out.size), out).astype(np.float32)
        # Akışlı denoiser çerçeve kaydırması kadar geride kalır: çıkışı girişle aynı uzunlukta tut (sessizlikle doldur)
        self._pending = np.concatenate([self._pending, out])
        n = samples.size
        chunk, self._pending = (self._pending[:n], self._pending[n:]) if self._pending.size >= n else (
            np.concatenate([self._pending, np.zeros(n - self._pending.size, dtype=np.float32)]),
            np.zeros(0, dtype=np.float32))
        return (np.clip(chunk, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
