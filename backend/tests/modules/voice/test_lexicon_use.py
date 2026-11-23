"""Kurum sözlüğünün uygulanması (SES S3): telaffuz kaydı genel kuraldan önce gelir, ek okunuşa uyar; tanınacak
kelimeler Whisper ipucuna kullanıcının ipucundan önce girer; sözlük önbellekten okunur (her istekte veritabanı yok)."""
import tomllib
import uuid

from hisar_core.config import INFRA_DIR
from hisar_core.limits import Limit
from modules.inference.domain.catalog import parse
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.pg_lexicon import PgCachedLexicon
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import LexiconEntry, SpeechRequest, TranscriptionRequest
from modules.voice.domain.lexicon import whisper_prompt
from modules.voice.domain.normalize import normalize
from modules.voice.services.speech_service import SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway
from tests.contracts.voice.fakes import FakeSynthesisLog, FakeWatermarker

T = uuid.uuid4()
KEY = ApiKeyIdentity("sk-kurum", T, "team", None, {})
RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))


def _e(kind, term, reading=None, exact=False):
    return LexiconEntry(uuid.uuid4(), kind, term, reading, exact)


LEXICON = [_e("tts", "Maxi", "maksi"), _e("tts", "TL", "Türk lirası"), _e("tts", "Hisar", "hisar", exact=True),
           _e("stt", "KVKK"), _e("stt", "VPN")]


def test_lexicon_comes_before_rules_and_keeps_suffix_harmony():
    r = normalize("Maxi kartla 15 TL öde; MAXI'ye geç, hisar ve Hisar.", LEXICON)
    assert r.spoken == "maksi kartla on beş Türk lirası öde; maksiye geç, hisar ve hisar."
    assert [(c.original, c.source) for c in r.changes] == [
        ("Maxi", "lexicon"), ("15", "rule"), ("TL", "lexicon"), ("MAXI'ye", "lexicon"), ("Hisar", "lexicon")]


def test_whisper_prompt_puts_tenant_terms_first_within_the_limit():
    assert whisper_prompt(LEXICON, "Ürün adları", 1000) == "KVKK, VPN. Ürün adları"
    assert whisper_prompt(LEXICON, None, 1000) == "KVKK, VPN"
    assert whisper_prompt([], "  ", 1000) is None
    many = [_e("stt", f"terim{i:03d}") for i in range(200)]
    assert len(whisper_prompt(many, None, 1000)) <= 600                     # kurum terimlerinin payı


class Store:
    calls = 0

    async def list(self, tenant_id, kind=None):
        Store.calls += 1
        return LEXICON


async def test_cached_lexicon_reads_the_database_once_per_ttl():
    now = [0.0]
    cache = PgCachedLexicon(Store(), ttl_s=60, clock=lambda: now[0])
    Store.calls = 0
    await cache.entries(T)
    await cache.entries(T)
    assert Store.calls == 1
    now[0] = 61
    await cache.entries(T)
    assert Store.calls == 2


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.STT_FILE_MAX_BYTES: 10_000, Limit.TTS_INPUT_CHARS: 500}[limit]


class Source:
    async def entries(self, tenant_id):
        return LEXICON


async def test_speech_service_applies_the_lexicon_everywhere():
    gateway = FakeAudioGateway()
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), load_voices(INFRA_DIR.parent / "catalog" / "voices"),
                        Limits(), Source(), watermarker=FakeWatermarker(), syntheses=FakeSynthesisLog())
    await svc.synthesize(KEY, SpeechRequest("Maxi ile 15 TL"))
    assert gateway.tts[2]["input"] == "maksi ile on beş Türk lirası"
    assert (await svc.normalize(KEY, "Maxi")).changes[0].source == "lexicon"
    await svc.transcribe(KEY, TranscriptionRequest(b"RIFF", "a.wav", "audio/wav", prompt="Kampanya"))
    assert gateway.stt[3]["prompt"] == "KVKK, VPN. Kampanya"
