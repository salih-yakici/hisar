"""harness sözleşmesi — koşu (HS adım 4c): Agent Protocol, durumsuz koşu (`/runs/wait`, `/runs/stream`).

Tipler `langgraph_sdk.schema`'dan (plan istisnası): akış parçası `StreamPart`, onay kararı `Command`
(`{"resume": {"action_id", "decision"}}`). K4: yalnızca bugün kullanılan uçlar; `get` / `cancel` gerekince.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, Protocol, TypedDict

from langgraph_sdk.schema import Command, StreamMode, StreamPart

STREAM_MODES: tuple[StreamMode, ...] = ("messages-tuple", "custom", "values")   # metin parçası, araç adımı, son durum


class RunContext(TypedDict, total=False):
    """Koşunun bağlamı (Agent Protocol `context`). Gövdeyi portal kurar; son kullanıcı değiştiremez."""
    hisar_channel: str                    # "eval" (değerlendirme) | "preview" (gömme önizlemesi)
    hisar_eval: dict[str, Any]                      # değerlendirme: kayıtlı araç yanıtları (sahte araç ortamı, ADR-047)
    hisar_record: bool                    # değerlendirme kayıt kipi: okumalar canlı, yanıtlar döner
    hisar_workspace: str                  # kalıcı çalışma alanı = konuşma kimliği (ADR-053)
    hisar_summary: dict[str, Any]         # portal konuşmasının saklı özeti {text} (AM2); varsa geçmiş özetlenir
    # Portal genel sohbetinin proje talimatı {instructions: str, shared: bool} (KPA, PPY; ADR-110). `shared`: metni
    # çağırandan başkası yazdı ya da yazabilir → kullanıcı belleği kapalı, başlık değişir. Alan yoksa paylaşılmamış
    hisar_project: dict[str, Any]
    hisar_embed_session: str              # gömme ziyaretçi oturumu
    hisar_embed_user: str
    hisar_embed_write: bool
    attachments: list[Any]                # ekli dosyalar (ADR-038): {name, text, raw_key}
    collection_ids: list[Any]                  # istenen koleksiyonlar (metin kimlik)
    draft: dict[str, Any]                           # taslak asistan: {definition, collection_ids}


class RunValues(TypedDict):
    """Koşunun son durumu (`values`): cevap iletisi, Hisar ayrıntısı (kaynaklar, adımlar, onay, dosyalar,
    bulunamadı, kayıtlı yanıtlar) ve kullanım."""
    messages: list[dict[str, Any]]                  # [{"type": "ai", "content": ...}]
    hisar: dict[str, Any]
    usage: dict[str, Any] | None


class Runs(Protocol):
    """Asistan koşusu. `key`: çağıranın kimliği (portal sohbet ya da gömme anahtarı); taşıma bilmez (B3)."""

    async def wait(self, key: str, assistant_id: str, messages: list[dict[str, Any]], context: RunContext,
                   command: Command | None = None) -> RunValues:
        """Bitene ya da onay gerekene kadar bekler. Hata `AppError` (koduyla)."""
        ...

    def stream(self, key: str, assistant_id: str, messages: list[dict[str, Any]], context: RunContext,
               command: Command | None = None) -> AsyncIterator[StreamPart]:
        """`metadata`, `messages` (metin), `custom` (adım), `values` (son durum), `error`, `end` parçaları."""
        ...
