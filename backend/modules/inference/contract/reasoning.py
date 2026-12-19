"""Düşünme seviyesi (RE, ADR-026 eki): kapalı değer kümesi, modelin yeteneği ve tek temizleme kuralı."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ReasoningEffort(StrEnum):
    """Modelin cevaptan önce ne kadar düşüneceği (OpenAI / vLLM `reasoning_effort` sözlüğü; sıra azdan çoğa).
    Model hangilerini desteklediğini models.toml'da seçer; yeni değer önce ön yüz satırı, sonra burada (enum ekleme
    kuralı)."""
    NONE = "none"
    MINIMAL = "minimal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


@dataclass(frozen=True)
class ReasoningSpec:
    """Modelin düşünme yeteneği (models.toml `[…models."<anahtar>".reasoning]`; yalnızca sohbet modeli)."""
    levels: tuple[ReasoningEffort, ...]     # desteklenen seviyeler, `ReasoningEffort` sırasıyla
    default: ReasoningEffort                # alan boşken sunucunun uyguladığı seviye (Qwen4: none)
    suggested: ReasoningEffort              # yeni asistanın ön değeri (ölçülen önerilen varsayılan)


def clean_reasoning(value: object, spec: ReasoningSpec | None) -> ReasoningEffort | None:
    """Modelin desteklediği seviye ya da None: boş değer, bilinmeyen ad ve modelin listesinde olmayan seviye (yeteneği
    olmayan modelde hepsi) düşer. Studio kayıtta düşeni reddeder (422), harness çağrıda göndermez."""
    if spec is None or not isinstance(value, str) or value not in tuple(ReasoningEffort):
        return None
    effort = ReasoningEffort(value)
    return effort if effort in spec.levels else None
