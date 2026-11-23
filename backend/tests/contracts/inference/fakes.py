"""inference sözleşmesinin sahteleri (ANAYASA §9): bellek içi, gerçek uygulamanın (LiteLLM, vLLM-Omni, Postgres)
anlamıyla aynı."""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping

from hisar_core.errors import AppError
from modules.inference.contract import AudioStream, EmbeddingUnavailable, RerankUnavailable


class FakeEmbeddings:
    """`EmbeddingGateway`: metnin uzunluğundan sabit vektör; `down` ise EmbeddingUnavailable."""

    def __init__(self, dimensions: int = 4, down: bool = False) -> None:
        self.dims, self.down, self.calls = dimensions, down, []

    async def embed(self, texts: list[str], metadata: dict[str, str]) -> list[list[float]]:
        self.calls.append((list(texts), dict(metadata)))
        if self.down:
            raise EmbeddingUnavailable("kapalı")
        return [[float(len(t))] + [0.0] * (self.dims - 1) for t in texts]


def _key_check(keys: set[str] | None, key: str, code: str, message: str) -> None:
    """LiteLLM: tanınmayan / modele izni olmayan anahtar 401 / 403 → sözleşmenin izin hatası."""
    if keys is not None and key not in keys:
        raise AppError(code, 403, message)


class FakeAudioGateway:
    """`AudioGateway` (gerçeği `LiteLLMAudio`): transkripsiyon `response_format`'a göre (json / verbose_json gövdesi
    `text` alanlı, text / srt / vtt düz metin), seslendirme `audio/wav` akışı. `keys` verilirse yalnızca onlar geçer
    (`voice_model_not_allowed` 403); `down` ise `gateway_unavailable` (502). Son çağrılar `stt` / `tts`'te (çağrı
    yoksa öznitelik yok)."""

    def __init__(self, text: str = "merhaba", keys: set[str] | None = None, down: bool = False) -> None:
        self.text, self.keys, self.down = text, keys, down       # `stt` / `tts` yalnızca çağrılınca kurulur

    def _check(self, key: str) -> None:
        if self.down:
            raise AppError("gateway_unavailable", 502, "Model geçidi yanıt vermiyor")
        _key_check(self.keys, key, "voice_model_not_allowed", "Bu anahtarın ses modeline erişim izni yok")

    async def transcribe(self, key, model, audio, filename, content_type, fields):
        self._check(key)
        self.stt = (key, model, filename, dict(fields))
        fmt = fields.get("response_format", "json")
        if fmt in ("text", "srt", "vtt"):
            return self.text.encode(), "text/plain; charset=utf-8"
        return json.dumps({"text": self.text}).encode(), "application/json"

    async def speech(self, key, model, body):
        self._check(key)
        self.tts = (key, model, dict(body))

        async def chunks():
            yield b"RIFF"

        async def close():
            pass
        return AudioStream("audio/wav", chunks(), close)


class FakeChatGateway:
    """`ChatGateway` (gerçeği `LiteLLMChat`): `reply` döner (sözlük değilse `invalid_model_output` 502, şemaya
    uymayan yanıt gibi), `error` verilirse onu atar; `keys` verilirse yalnızca onlar geçer (`chat_model_not_allowed`
    403). Çağrılar `calls`'ta: (anahtar, model, sistem, kullanıcı, şema, ad, meta veri)."""

    def __init__(self, reply: object = None, error: Exception | None = None, keys: set[str] | None = None) -> None:
        self.reply, self.error, self.keys, self.calls = reply, error, keys, []

    async def complete_json(self, key, model, system, user, schema, name, metadata=None):
        self.calls.append((key, model, system, user, schema, name, metadata))
        _key_check(self.keys, key, "chat_model_not_allowed", "Kurumun bu modele erişim izni yok")
        if self.error:
            raise self.error
        if not isinstance(self.reply, dict):
            raise AppError("invalid_model_output", 502, "Model beklenen biçimde yanıt vermedi")
        return self.reply


_WORD = re.compile(r"\w+")


class FakeRerankGateway:
    """`RerankGateway` (gerçeği `LiteLLMRerank`): puan girdi sırasıyla; varsayılan puan sorguyla ortak kelime oranı
    (ilgili doküman yüksek), `score(sorgu, sıra, doküman)` ya da sabit `scores` verilebilir; doküman yoksa çağrı
    yok, boş liste; `down` ise RerankUnavailable. Son dokümanlar `documents`'ta."""

    def __init__(self, scores: list[float] | None = None, down: bool = False,
                 score: Callable[[str, int, str], float] | None = None) -> None:
        self.scores, self.down, self.score, self.documents = scores, down, score, None

    async def rerank(self, query, documents):
        if not documents:
            return []
        self.documents = documents
        if self.down:
            raise RerankUnavailable("HTTP 503")
        if self.scores is not None:
            return list(self.scores)
        if self.score is not None:
            return [self.score(query, i, d) for i, d in enumerate(documents)]
        words = set(_WORD.findall(query.casefold()))
        return [len(words & set(_WORD.findall(d.casefold()))) / max(1, len(words)) for d in documents]


class FakeSpeakerRegistry:
    """`SpeakerRegistry` (gerçeği `OmniSpeakers`): ad → örnek; olmayanı silmek sessiz; `down` ise
    `voice_engine_unavailable` (503)."""

    def __init__(self) -> None:
        self.voices: dict[str, bytes] = {}
        self.down = False

    def _check(self) -> None:
        if self.down:
            raise AppError("voice_engine_unavailable", 503, "Ses modelinin kayıt defterine ulaşılamadı")

    async def names(self):
        self._check()
        return set(self.voices)

    async def upload(self, name, audio, filename, content_type, consent):
        self._check()
        self.voices[name] = audio

    async def delete(self, name):
        self._check()
        self.voices.pop(name, None)


class FakeSpeechStreamer:
    """`SpeechStreamer` (gerçeği `OmniSpeechStream`): verilen PCM parçaları sırayla; `down` ise ilk parçadan önce
    `speech_unavailable` (503). Çağrılar `calls`'ta: (metin, ses, hız)."""

    def __init__(self, *parts: bytes, rate: int = 1000, down: bool = False) -> None:
        self.parts, self.rate, self.down, self.calls = parts, rate, down, []

    async def stream(self, text, voice, speed=None):
        self.calls.append((text, voice, speed))
        if self.down:
            raise AppError("speech_unavailable", 503, "Ses modeline ulaşılamadı; biraz sonra tekrar dene")
        for p in self.parts:
            yield p


class FakeModelPriceLog:
    """`ModelPriceLog` (gerçeği `PgModelPriceLog`, model_prices): yalnızca eklenir; güncel = modelin son kaydı,
    geçmiş en yeni önce, sınırlı."""

    def __init__(self) -> None:
        self.rows: list = []

    async def latest(self):
        return {c.model: c for c in self.rows}           # sırayla eklenir: sonuncu kazanır

    async def history(self, model, limit):
        return [c for c in reversed(self.rows) if c.model == model][:limit]

    async def add(self, change):
        self.rows.append(change)
        return change


class FakeModelDeployments:
    """`ModelDeployments` (gerçeği `LiteLLMModels`): istenen dağıtım listesini (`deployments`, gerçeğin kurduğu
    liste) tutar; eşitleme önceki listeye göre (eklenen, güncellenen, silinen) — gerçeği gibi var olan her dağıtım
    yeniden yazılır (güncellenen sayılır)."""

    def __init__(self) -> None:
        self.desired: list[dict] = []

    async def sync(self, catalog, prices: Mapping[str, tuple[float, float]]):
        from modules.inference.adapters.litellm_deployments import deployments
        before = {d["model_info"]["id"]: d for d in self.desired}
        self.desired = deployments(catalog, prices)
        after = {d["model_info"]["id"]: d for d in self.desired}
        added = len(after.keys() - before.keys())
        updated = len(after.keys() & before.keys())
        return added, updated, len(before.keys() - after.keys())
