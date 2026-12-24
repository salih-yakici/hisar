"""Sunum çizimi sözleşmesi (SM, ADR-108 madde 2, 5, 6). Taşıma (B3): docgen-service'in süreç içi çizicisi ve
çağıranın HTTP istemcisi (agent-service, runs-worker → docgen-service; adım 6). Kurum kimliği sözleşmede; servis
belirteci ve kiracı imzalı iş belirteci HTTP adaptöründe eklenir (SM teslim notu 4, sandbox `Sandboxes.open` emsali).
docgen bayt döner, dosyayı çağıran kendi yolunda teslim eder (harness `saver`, B1)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from modules.docgen.contract.deck import Deck


@dataclass(frozen=True, kw_only=True)
class RenderedDeck:
    filename: str                 # sunum başlığından türetilen güvenli ad (`.pptx`)
    content: bytes
    slide_count: int


class PresentationRenderer(Protocol):
    async def render(self, tenant_id: UUID, deck: Deck) -> RenderedDeck:
        """`deck` kurumun şablonuyla .pptx'e çizilir (`"default"`: kurum varsayılanı, yoksa Hisar şablonu). Geçersiz
        yapı `DeckError` (modele araç hatası); başka kurumun ya da bilinmeyen şablon kimliği bulunamadı sayılır,
        varlığı sızmaz. Yapı ve metin loglanmaz."""
        ...

    async def preview_html(self, tenant_id: UUID, deck: Deck) -> str:
        """Aynı yerleşim sonucundan HTML önizleme (metin kaçışlı, dış kaynak yok). A2'de saklanmaz, portala çıkmaz;
        tüketici A3 öz denetimi (ADR-108 madde 6)."""
        ...
