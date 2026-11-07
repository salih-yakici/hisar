"""voice modülünün dış bağımlılıkları (ANAYASA §4, ADR-088). `Transcriber` / `Synthesizer` SpeechEngine
bağdaştırıcılarıdır: model ailesine özgü fark (biçimler, ses adı, parametre) yalnızca bunlarda; ailesi
`models.toml` `family` alanından seçilir. Model değişince aile aynıysa kod değişmez."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

from modules.inference.contract import AudioStream
from modules.platform.contract import TenantLimits  # noqa: F401 — platform sözleşmesi (kısıtlar)
from modules.voice.contract import LexiconEntry, LexiconInput, SpeechRequest, Transcript, TranscriptionRequest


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


class LexiconSource(Protocol):
    """Seslendirme ve yazıya dökmede kurumun sözlüğü (önbellekli okuma)."""

    async def entries(self, tenant_id: UUID) -> list[LexiconEntry]: ...
