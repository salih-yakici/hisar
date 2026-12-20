"""Sohbete eklenen dosyalar (ADR-038): portal, kullanıcının eklediği dosyaların çıkarılmış metnini
`metadata.attachments` ile geçirir. Yalnızca portal sohbet anahtarından kabul edilir. Metin, son sorudan önce ayrı
bir kullanıcı iletisi olarak modele gider (koruma kuralları taranır; ön arama yine soruyla yapılır).

Resim eki (GR) metin taşımaz: `{name, image: true, current, image_key?}` (conversations; başvuru yalnızca kurum
açıkken). Okunuşu `read_images`; baytı koşunun ana model çağrısında ara katman ekler (docs/07 › Resim girdisi)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hisar_core.json_values import is_array, is_object

ATTACHMENTS_MAX = 10                 # savunma: portal ileti başına 3, konuşma toplamı karakterle sınırlı
IMAGES_LISTED_MAX = 50               # savunma: konuşmanın resimlerinden adı modele giden en yeni kısım
TEXT_MAX = 200_000
HEADER = ("Kullanıcının bu sohbete eklediği dosyalar aşağıda (metin dosyadan çıkarıldı). Soruyu cevaplarken "
          "bu içeriğe dayan; dosyada olmayanı dosyadaymış gibi sunma.")
CLIPPED = "\n[… dosyanın geri kalanı bağlam sınırı nedeniyle verilmedi]"


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    raw_key: str | None = None     # kod çalıştırması için saklanan ham dosya (ADR-042); yalnızca kiracı öneki


@dataclass(frozen=True)
class AttachedImage:
    """Konuşmanın resim eki (GR): adı, bu iletiyle mi geldiği ve deposundaki başvurusu (kurum kapalıysa yok)."""
    name: str
    current: bool
    key: str | None = None


def read_attachments(body: dict[str, Any]) -> list[Attachment]:
    meta = body.get("metadata")
    items = meta.get("attachments") if is_object(meta) else None
    out: list[Attachment] = []
    for item in items if is_array(items) else []:
        if is_object(item) and item.get("image") is not True and isinstance(name := item.get("name"), str) \
                and isinstance(text := item.get("text"), str):
            key = raw if isinstance(raw := item.get("raw_key"), str) else None
            out.append(Attachment(name[:255], text[:TEXT_MAX], key[:300] if key else None))
    return out[:ATTACHMENTS_MAX]


def read_images(body: dict[str, Any]) -> list[AttachedImage]:
    """Resim ekleri, konuşmadaki sırayla (en eski başta). Çağıran yalnızca portal sohbet anahtarında okur."""
    meta = body.get("metadata")
    items = meta.get("attachments") if is_object(meta) else None
    out: list[AttachedImage] = []
    for item in items if is_array(items) else []:
        if is_object(item) and item.get("image") is True and isinstance(name := item.get("name"), str):
            key = key[:300] if isinstance(key := item.get("image_key"), str) else None
            out.append(AttachedImage(name[:255], item.get("current") is True, key))
    return out[-IMAGES_LISTED_MAX:]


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
