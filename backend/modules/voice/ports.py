"""voice modülünün dış bağımlılıkları (ANAYASA §4, ADR-088). `Transcriber` / `Synthesizer` SpeechEngine
bağdaştırıcılarıdır: model ailesine özgü fark (biçimler, ses adı, parametre) yalnızca bunlarda; ailesi
`models.toml` `family` alanından seçilir. Model değişince aile aynıysa kod değişmez."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Job
from modules.inference.contract import AudioStream
from modules.platform.contract import ApiKeyIdentity
from modules.platform.contract import TenantLimits as TenantLimits  # platform sözleşmesi (kısıtlar), dışa açık
from modules.studio.contract import OutcomeSchema
from modules.voice.contract import (
    Batch,
    BatchDraft,
    BatchItem,
    CentralEntry,
    CentralInput,
    ConsentStatus,
    LexiconEntry,
    LexiconInput,
    SpeechRequest,
    Synthesis,
    Transcript,
    TranscriptionRequest,
    VoiceDraft,
    VoiceProfile,
    VoiceStatus,
)
from modules.voice.domain.call_analysis import CallAnalysis
from modules.voice.domain.call_outcome import CallOutcome, OutcomeAbsence, Position, StoredOutcome
from modules.voice.domain.calls import CallSummary, Turn
from modules.voice.domain.lexicon import CentralTerm


class Transcriber(Protocol):
    family: str
    formats: tuple[str, ...]                 # modelin desteklediği yanıt biçimleri
    granularities: tuple[str, ...]           # verilebilen zaman damgası düzeyleri (word / segment)

    async def transcribe(self, key: str, request: TranscriptionRequest) -> Transcript: ...


class Synthesizer(Protocol):
    family: str
    formats: tuple[str, ...]

    async def synthesize(self, key: str, request: SpeechRequest, engine_voice: str) -> AudioStream:
        """`engine_voice`: kataloğun sesinin modeldeki adı."""
        ...


class LexiconStore(Protocol):
    """Kurum sözlüğünün deposu (RLS; değişiklik denetim kaydıyla aynı transaction'da)."""

    async def list(self, tenant_id: UUID, kind: str | None = None) -> list[LexiconEntry]: ...

    async def count(self, tenant_id: UUID) -> int: ...

    async def add(self, tenant_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry: ...

    async def update(self, tenant_id: UUID, entry_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry: ...

    async def delete(self, tenant_id: UUID, entry_id: UUID, actor: str) -> None: ...


class CentralLexiconStore(Protocol):
    """Merkezi sözlüğün yazma tarafı (operatör rolü); her yazma işlem kaydıyla aynı transaction'da."""

    async def list(self) -> list[CentralEntry]: ...

    async def add(self, entry: CentralInput, actor: str) -> CentralEntry: ...

    async def update(self, entry_id: UUID, entry: CentralInput, actor: str) -> CentralEntry: ...

    async def delete(self, entry_id: UUID, actor: str) -> None: ...


class CentralLexiconSource(Protocol):
    """Seslendirmede merkezi sözlük (önbellekli okuma, uygulama rolü)."""

    async def terms(self) -> list[CentralTerm]: ...


class LexiconSource(Protocol):
    """Seslendirme ve yazıya dökmede kurumun sözlüğü (önbellekli okuma)."""

    async def entries(self, tenant_id: UUID) -> list[LexiconEntry]: ...


@dataclass(frozen=True)
class VoiceRecord:
    """Kurum sesinin iç kaydı: profil + modeldeki adı ve örneğin nesne anahtarı (dışarı verilmez)."""
    profile: VoiceProfile
    engine_voice: str | None
    sample_key: str | None


@dataclass(frozen=True)
class ConsentRecord:
    id: UUID
    voice_id: UUID
    secret_hash: bytes
    status: ConsentStatus
    phrase: str
    consent_version: str
    attempts: int
    expires_at: datetime
    voice_name: str
    owner_name: str
    voice_status: VoiceStatus
    evidence_key: str | None


class VoiceStore(Protocol):
    """Kurum sesleri ve rızaları (RLS; her değişiklik denetim kaydıyla aynı transaction'da). Durum değişikliği
    beklenen durumla koşullu (yarış: iki yönetici aynı anda) — tutmazsa invalid_voice_state."""

    async def list(self, tenant_id: UUID) -> list[VoiceProfile]: ...

    async def record(self, tenant_id: UUID, voice_id: UUID) -> VoiceRecord | None: ...

    async def approved(self, tenant_id: UUID) -> list[VoiceRecord]: ...

    async def count_active(self, tenant_id: UUID) -> int: ...

    async def create(self, tenant_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile: ...

    async def update(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile: ...

    async def create_designed(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, gender: str,
                              engine_voice: str, sample_key: str, seconds: float, actor: str) -> VoiceProfile:
        """Tasarlanmış ses (kind designed): doğrudan approval_pending."""
        ...

    async def transition(self, tenant_id: UUID, voice_id: UUID, expected: tuple[str, ...], status: str,
                         actor: str, action: str) -> VoiceProfile:
        """`action`: denetim eylemi (voice.approved, voice.suspended …); approve onaylayanı, revoke geri çekeni yazar
        ve örneğin anahtarını siler."""
        ...

    async def delete(self, tenant_id: UUID, voice_id: UUID, expected: tuple[str, ...], actor: str) -> None: ...

    async def set_access(self, tenant_id: UUID, voice_id: UUID, groups: tuple[str, ...], actor: str) -> VoiceProfile:
        """Kullanır grupları + denetim `voice.access` (değiştiyse) aynı transaction'da. Yoksa not_found."""
        ...

    async def open_consent(self, tenant_id: UUID, voice_id: UUID, consent_id: UUID, secret_hash: bytes,
                           phrase: str, version: str, expires_at: datetime, actor: str) -> None:
        """Öncekiler expired; ses consent_pending."""
        ...

    async def consent(self, tenant_id: UUID, consent_id: UUID) -> ConsentRecord | None: ...

    async def record_attempt(self, tenant_id: UUID, consent_id: UUID, score: float, *, passed: bool,
                             evidence_key: str | None) -> int:
        """Denemeyi sayar (geçtiyse verified); kalan deneme."""
        ...

    async def accept(self, tenant_id: UUID, consent_id: UUID, engine_voice: str, sample_key: str,
                     seconds: float) -> None:
        """Rıza accepted, ses approval_pending (yalnızca verified rıza ve consent_pending ses)."""
        ...

    async def decline(self, tenant_id: UUID, consent_id: UUID) -> None:
        """Rıza declined, ses draft'a döner."""
        ...

    async def media_keys(self, tenant_id: UUID, voice_id: UUID) -> list[str]:
        """Sesin örnek ve rıza kayıtlarının nesne anahtarları (geri çekme ve silmede)."""
        ...


class AudioObjects(Protocol):
    """Kurumun nesne deposundaki ses kayıtları (`voice` kovası; anahtar kurum kimliğiyle başlar)."""

    async def put(self, key: str, data: bytes, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes | None: ...

    async def delete(self, keys: list[str]) -> None: ...


class TenantCaller(Protocol):
    """Girişsiz rıza sayfasının adına çalıştığı kurum: kurumun adı ve doğrulama cümlesini yazıya dökmek için kurumun
    kısa ömürlü çağrı anahtarı (harcama kuruma, ADR-009)."""

    async def tenant_name(self, tenant_id: UUID) -> str: ...

    async def caller(self, tenant_id: UUID) -> ApiKeyIdentity: ...


@dataclass(frozen=True)
class Marked:
    """İzli ses, istenen biçimde."""
    audio: bytes
    media_type: str
    duration_ms: int


@dataclass(frozen=True)
class Reading:
    """İz okuması: `probability` sesin izli kısmının payı, `code` çözülen 16 bit (iz yoksa rastgele)."""
    probability: float
    code: int
    duration_ms: int


class Watermarker(Protocol):
    """Filigran (S4b, ADR-088 eki; AudioSeal servisi). Hata: watermark_unavailable (502), unreadable_audio (422),
    audio_too_large (413)."""

    async def embed(self, audio: bytes, code: int, response_format: str) -> Marked:
        """`audio`: WAV; çıktı `response_format` biçiminde (wav, flac, mp3, opus, pcm)."""
        ...

    async def embed_pcm(self, pcm: bytes, code: int, rate: int) -> bytes:
        """Akışlı TTS parçası (ADR-089 ek 4): başlıksız 16 bit tek kanal PCM girer, izli PCM çıkar."""
        ...

    async def read(self, audio: bytes) -> Reading: ...


@dataclass(frozen=True)
class SynthesisEntry:
    voice: str
    voice_id: UUID | None
    voice_name: str
    channel: str
    actor: str
    chars: int
    duration_ms: int


class SynthesisLog(Protocol):
    """Seslendirme kayıtları (S4b; RLS, yalnızca üst veri)."""

    async def record(self, tenant_id: UUID, entry: SynthesisEntry) -> None: ...

    async def for_voice(self, tenant_id: UUID, voice_id: UUID, limit: int) -> list[Synthesis]: ...

    async def near_duration(self, tenant_id: UUID, duration_ms: int, tolerance_ms: int,
                            limit: int) -> list[Synthesis]:
        """Süresi `duration_ms` ± `tolerance_ms` olan son kayıtlar (yeniden eskiye)."""
        ...

    async def purge(self, tenant_id: UUID, older_than_days: int) -> int: ...


@dataclass(frozen=True)
class BatchFile:
    """Kaydın iç hâli: dışarı görünen kayıt + nesne anahtarları."""
    item: BatchItem
    content_type: str
    audio_key: str | None
    transcript_key: str | None


@dataclass(frozen=True)
class ItemResult:
    status: str                                       # done · failed
    error_code: str | None = None
    duration_s: float | None = None
    transcript_key: str | None = None
    summary: str | None = None
    sentiment: str | None = None
    topics: tuple[str, ...] = ()
    answers: tuple[tuple[str, str], ...] = ()
    truncated: bool = False


class BatchStore(Protocol):
    """Toplu işler (RLS; oluşturma, başlatma, iptal ve silme denetim kaydıyla aynı transaction'da). Durum geçişleri
    beklenen durumla koşullu — tutmazsa invalid_batch_state."""

    async def create(self, tenant_id: UUID, draft: BatchDraft, channel: str, actor: str,
                     open_limit: int) -> Batch | None:
        """Kurumda bitmemiş iş sayısı `open_limit`'e ulaştıysa None."""
        ...

    async def add_item(self, tenant_id: UUID, batch_id: UUID, item_id: UUID, filename: str, content_type: str,
                       size: int, audio_key: str, files_max: int) -> BatchItem | None:
        """Yalnızca taslak işe; kayıt sayısı `files_max`'a ulaştıysa None."""
        ...

    async def start(self, tenant_id: UUID, batch_id: UUID, key_sealed: str, status: str, not_before: datetime | None,
                    job: Job, actor: str) -> Batch:
        """draft → queued | waiting_window; iş kuyruğa aynı transaction'da."""
        ...

    async def get(self, tenant_id: UUID, batch_id: UUID) -> Batch | None: ...

    async def files(self, tenant_id: UUID, batch_id: UUID) -> list[BatchFile]: ...

    async def list(self, tenant_id: UUID, actor: str | None) -> list[Batch]: ...

    async def sealed_key(self, tenant_id: UUID, batch_id: UUID) -> str | None: ...

    async def claim(self, tenant_id: UUID, batch_id: UUID) -> bool:
        """queued | waiting_window → running (kurtarmada running kalır, True)."""
        ...

    async def finish_item(self, tenant_id: UUID, item_id: UUID, result: ItemResult) -> None: ...

    async def finish(self, tenant_id: UUID, batch_id: UUID, error_code: str | None) -> str:
        """running → done (hata kodu varsa failed); şifreli anahtar silinir; bekleyen kayıtlar canceled. Sonuç durum."""
        ...

    async def cancel(self, tenant_id: UUID, batch_id: UUID, actor: str) -> Batch: ...

    async def delete(self, tenant_id: UUID, batch_id: UUID, actor: str) -> list[str]:
        """Bitmiş / iptal / taslak iş silinir; silinecek nesne anahtarları döner."""
        ...

    async def expired(self, tenant_id: UUID, days: int) -> list[tuple[UUID, list[str]]]:
        """Bitişinden `days` gün geçmiş işler ve 24 saati geçmiş taslaklar: (iş, nesne anahtarları)."""
        ...

    async def purge(self, tenant_id: UUID, batch_id: UUID) -> None: ...


class DesignCandidates(Protocol):
    """Ses tasarlama adayları (RLS; örnek nesne deposunda, 1 saat)."""

    async def add(self, tenant_id: UUID, candidate_id: UUID, sample_key: str, seconds: float, actor: str) -> None: ...

    async def get(self, tenant_id: UUID, candidate_id: UUID, newer_than: datetime) -> tuple[str, float] | None: ...

    async def count_since(self, tenant_id: UUID, since: datetime) -> int: ...

    async def drop(self, tenant_id: UUID, candidate_id: UUID) -> None: ...

    async def expired(self, tenant_id: UUID, older_than: datetime) -> list[tuple[UUID, str]]: ...


@dataclass(frozen=True)
class PendingAnalysis:
    """Analizi bekleyen görüşme: şifreli çağrı anahtarı, kontrol listesi, turlar; sonuç şeması açıksa şema ve görüşme
    günü (ADR-100)."""
    key_sealed: str
    checklist: tuple[str, ...]
    turns: tuple[Turn, ...]
    outcome: OutcomeSchema | None = None
    call_at: datetime | None = None


class TextMasker(Protocol):
    """Kurumun koruma kurallarıyla saklama maskesi (ADR-100): görüşme sonucunun metin alanları için."""

    async def for_tenant(self, tenant_id: UUID) -> Callable[[str, int], str]: ...


class CallLog(Protocol):
    """Sesli görüşme kaydı (RLS; SES S6, S6b): üst veri, turlar ve (varsa) analiz işi aynı transaction'da."""

    async def record(self, tenant_id: UUID, actor: str, call: CallSummary, call_id: UUID | None = None,
                     status: str = "none", key_sealed: str | None = None, job: Job | None = None) -> UUID: ...

    async def pending(self, tenant_id: UUID, call_id: UUID) -> PendingAnalysis | None:
        """Analiz bekliyorsa (durum `pending`, metin silinmemiş) girdisi; değilse None."""
        ...

    async def save_analysis(self, tenant_id: UUID, call_id: UUID, analysis: CallAnalysis,
                            outcome: CallOutcome | None = None) -> None:
        """Analiz, (varsa) sonuç belgesi ve `voice.call_outcome_recorded` olayı tek transaction'da (ADR-100); olay
        yalnızca bekleyen analiz bu çağrıyla kapandıysa ve sonuç yazıldıysa."""
        ...

    async def fail_analysis(self, tenant_id: UUID, call_id: UUID, code: str) -> None: ...

    async def purge_outcomes(self, tenant_id: UUID, older_than_days: int) -> int:
        """Süresi dolan görüşme sonuçları silinir (ADR-100); sayı döner."""
        ...

    async def purge_transcripts(self, tenant_id: UUID, older_than_days: int) -> int:
        """Süresi dolan görüşmelerin turları ve analiz metni silinir (üst veri, duygu ve puan kalır); sayı döner."""
        ...


class CallOutcomes(Protocol):
    """Görüşme sonucu okuma (ADR-100, dış API): kurumun sonuçları; başarılı okuma denetim kaydı yazar."""

    async def get(self, tenant_id: UUID, call_id: UUID, by: str) -> StoredOutcome | OutcomeAbsence: ...

    async def page(self, tenant_id: UUID, by: str, *, assistant: str | None, since: datetime | None,
                   until: datetime | None, after: Position | None, limit: int) -> tuple[list[StoredOutcome], bool]:
        """En çok `limit` sonuç ve sonraki sayfa var mı."""
        ...
