"""Geçitte resim kuralı (GR, ek katman; asıl yaptırım agent-service `ChatService.run` ve harness'ta).

LiteLLM 1.103.11 resmi iki yerde gönderir: `images` (liste içerikteki `image_url` adresleri) ve `structured_messages`
satırlarının `image_url` parçaları. İkisi de okunur. Engel: adres `data:image/(png|jpeg|webp);base64,` ile başlamıyorsa;
resim `user` dışı (ya da rolsüz) satırdaysa. Kurum anahtarı servis katmanında (`services/image_gate.py`). Her aşama
yalnızca kendisine gelen satırları görür: `hisar-koruma` ve `hisar-koruma-anlam` sistem satırını görmez
(`skip_system_message_in_guardrail`), sistem satırındaki resmi `hisar-koruma-yonlendir` engeller. Resmin içeriği
denetlenmez (K4); adres ve bayt loglanmaz.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from enum import StrEnum

from hisar_core.json_values import as_array, as_object, is_object
from modules.guard.domain.messages import USER, Row

IMAGE_LABEL = "image_input"          # engel iletisinin etiketi (`Content blocked: image_input (input)`)
IMAGE_PART = "image_url"
_DATA_IMAGE = re.compile(r"data:image/(?:png|jpeg|webp);base64,")


class ImageProblem(StrEnum):
    """Engelin nedeni (yalnızca log; yanıtta tek etiket)."""
    ADDRESS = "address"              # `data:image/(png|jpeg|webp);base64,` değil (http, file, svg, gif …)
    ROLE = "role"                    # resim `user` dışı satırda
    NO_TENANT = "no_tenant"          # kurum çözülemedi
    NOT_ALLOWED = "not_allowed"      # kurumun `image_input_allowed`'ı 1 değil
    UNREADABLE = "unreadable"        # kurum kısıtı okunamadı (arızada kapalı)


def _address(value: object) -> object:
    """`image_url` nesne (`{"url": …}`) ya da dize biçiminde; başka biçim adres sayılmaz (engel)."""
    return as_object(value).get("url") if is_object(value) else value


def _row_images(row: Row) -> list[object]:
    return [_address(as_object(part).get(IMAGE_PART)) for part in as_array(row.get("content"))
            if is_object(part) and (as_object(part).get("type") == IMAGE_PART or IMAGE_PART in as_object(part))]


def has_images(images: Sequence[object], rows: Sequence[Row] | None) -> bool:
    return bool(images) or any(_row_images(row) for row in rows or ())


def image_problem(images: Sequence[object], rows: Sequence[Row] | None) -> ImageProblem | None:
    """Adres ve rol kuralı; kurum anahtarından bağımsız. Resim yoksa `None`."""
    for row in rows or ():
        found = _row_images(row)
        if found and row.get("role") != USER:
            return ImageProblem.ROLE
        if any(not _allowed(a) for a in found):
            return ImageProblem.ADDRESS
    if any(not _allowed(_address(a)) for a in images):
        return ImageProblem.ADDRESS
    return None


def _allowed(address: object) -> bool:
    return isinstance(address, str) and _DATA_IMAGE.match(address) is not None
