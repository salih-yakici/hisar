"""Görsel girdi (GR, ADR-026 eki): modelin resim kabul etme yeteneği ve sınırları."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VisionSpec:
    """Modelin resim girdisi (models.toml `[…models."<anahtar>".vision]`; yalnızca sohbet modeli). vLLM'de katalog
    açılışta argümanlarla tutarlılığı denetler (`--limit-mm-per-prompt`, `--allowed-media-domains` …)."""
    max_images: int         # istek başına en çok resim (vLLM `--limit-mm-per-prompt` görüntü sayısıyla aynı)
    max_side: int           # resmin uzun kenarı, piksel (vLLM profilleme genişlik / yüksekliği; yüklemede küçültme)
    image_tokens: int       # resim başına bağlam tahmini, jeton (sunucuda ölçülen; ajan bağlam bütçesi)
