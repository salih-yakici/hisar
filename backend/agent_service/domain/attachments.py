"""Sohbete eklenen dosyalar (ADR-038): portal, kullanıcının eklediği dosyaların çıkarılmış metnini
`metadata.attachments` ile geçirir. Yalnızca portal sohbet anahtarından kabul edilir. Metin, son sorudan önce ayrı
bir kullanıcı iletisi olarak modele gider (koruma kuralları taranır; ön arama yine soruyla yapılır)."""
from __future__ import annotations

from dataclasses import dataclass

ATTACHMENTS_MAX = 10                 # savunma: portal ileti başına 3, konuşma toplamı karakterle sınırlı
TEXT_MAX = 200_000
HEADER = ("Kullanıcının bu sohbete eklediği dosyalar aşağıda (metin dosyadan çıkarıldı). Soruyu cevaplarken "
          "bu içeriğe dayan; dosyada olmayanı dosyadaymış gibi sunma.")
CLIPPED = "\n[… dosyanın geri kalanı bağlam sınırı nedeniyle verilmedi]"


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    raw_key: str | None = None     # kod çalıştırması için saklanan ham dosya (ADR-042); yalnızca kiracı öneki

def read_attachments(body: dict) -> list[Attachment]:
    raw = (body.get("metadata") or {}).get("attachments") if isinstance(body.get("metadata"), dict) else None
    out: list[Attachment] = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("name"), str) and isinstance(item.get("text"), str):
            raw = item.get("raw_key") if isinstance(item.get("raw_key"), str) else None
            out.append(Attachment(item["name"][:255], item["text"][:TEXT_MAX], raw[:300] if raw else None))
    return out[:ATTACHMENTS_MAX]


def attachment_message(attachments: list[Attachment], max_chars: int) -> tuple[str, bool]:
    """Eklerin tek ileti metni, en çok `max_chars`; sığmayan kısım kesilir. (metin, kırpıldı mı)."""
    parts, used, truncated = [HEADER], len(HEADER), False
    for a in attachments:
        head = f"\n\n### {a.name}\n"
        room = max_chars - used - len(head) - len(CLIPPED)
        if room <= 0:
            truncated = True
            break
        text = a.text if len(a.text) <= room else a.text[:room] + CLIPPED
        truncated = truncated or len(a.text) > room
        parts.append(head + text)
        used += len(head) + len(text)
    return "".join(parts), truncated
