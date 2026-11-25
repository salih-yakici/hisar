"""Ses › portal yanıt şemaları. Toplu işin kayıt dökümü saklı `verbose_json`'dan okunur; `duration` ve `segments`
saklı nesnede bulunmayabilir (vLLM çıktısının ikisini hep taşıdığı kanıtlı değil), eksik anahtar `null` döner."""
from __future__ import annotations

from pydantic import BaseModel


class TranscriptSegmentOut(BaseModel):
    id: int
    start: float                    # saniye
    end: float
    text: str


class BatchTranscriptOut(BaseModel):
    text: str
    duration: float | None = None   # saniye
    segments: list[TranscriptSegmentOut] | None = None
