"""İstekteki resim girdisi (GR, K5; docs/07 › Resim girdisi): biçim kuralı, resmin çıkarılması, temizlenen resmin
gövdeye yazılması ve modele giden metindeki ad yer tutucusu. Saf fonksiyonlar; kurum anahtarı, model yeteneği ve
temizleme `services/image_input.py`'de.

Kural (yalnızca `/v1/chat/completions`, müşteri API anahtarı, OpenAI biçimi): ileti içeriği dize ya da parça dizisi;
parça türü yalnızca `text` ve `image_url`; resim yalnızca `user` rolünde; `image_url` nesne, adresi katı biçimde
`data:image/(png|jpeg|webp);base64,` ve base64'ü geçerli (`detail` kabul edilir, yok sayılır). Öteki çağıranlarda
(portal sohbeti, gömme, telefon, görev, Agent Protocol) parça dizisi kabul edilmez. Hata 422 `validation_error`,
`details` yalnızca alan yolu ve sabit sorun adı: girdi yansıtılmaz, adres ve bayt loglanmaz (security koşul 12)."""
from __future__ import annotations

import base64
import binascii
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import as_object, is_array, is_object

_IMAGE_ADDRESS = re.compile(r"data:image/(png|jpeg|webp);base64,")
_PILLOW = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP"}      # adresteki tür → Pillow biçimi (imza bununla açılır)
_PART_TYPES = frozenset({"text", "image_url"})
_PLACEHOLDER = "[resim {n}]"                                   # modele giden metinde resmin adı (1'den)
PLACEHOLDER = re.compile(r"\[resim ([1-9][0-9]{0,3})\]")          # ara katman resmi bu adın iletisine ekler


class ImageIssue(StrEnum):
    """`details[].issue`: sabit sorun adı (girdi değil)."""
    PARTS_NOT_ALLOWED = "parts_not_allowed"      # bu çağıranda ve uçta içerik yalnızca dize
    CONTENT = "content"                          # içerik dize, boş ya da parça dizisi değil
    PART_TYPE = "part_type"                      # `text` / `image_url` dışı parça (input_audio, file, refusal …)
    TEXT = "text"                                # metin parçasının `text`'i dize değil
    ROLE = "role"                                # resim `user` dışı iletide
    IMAGE_URL = "image_url"                      # `image_url` nesne değil ya da `url` dize değil
    ADDRESS = "address"                          # adres `data:image/(png|jpeg|webp);base64,` değil (http, file, svg …)
    BASE64 = "base64"                            # base64 çözülmüyor
    COUNT = "count"                              # istek başına resim sayısı modelin sınırını aşıyor
    SIZE = "size"                                # çözülmüş resim baytı kurumun sınırını aşıyor
    UNREADABLE = "unreadable"                    # temizleme başarısız (imza / biçim, bomba, bozuk, süre)


@dataclass(frozen=True)
class RequestImage:
    """İstekteki bir resim: yeri (ileti, parça), Pillow biçimi ve çözülmüş baytı (repr'de yok)."""
    message: int
    part: int
    format: str
    data: bytes = field(repr=False)

    @property
    def field(self) -> str:
        return f"messages.{self.message}.content.{self.part}"


def invalid(where: str, issue: ImageIssue) -> AppError:
    return AppError("validation_error", 422, "İleti içeriği geçersiz", [{"field": where, "issue": issue.value}])


def not_allowed() -> AppError:
    return AppError("image_input_not_allowed", 403, "Kurumunuzda resim girdisi kapalı")


def unsupported() -> AppError:
    return AppError("image_input_unsupported", 422, "Seçilen model resim girdisi kabul etmiyor")


def request_images(messages: object, *, parts_allowed: bool) -> list[RequestImage]:
    """İletilerdeki resimler, sırayla. Kurala uymayan içerik 422. Dize içerik ve dizi olmayan `messages` bu kuralın
    konusu değildir (öteki denetimler bugünkü gibi)."""
    images: list[RequestImage] = []
    for i, message in enumerate(messages if is_array(messages) else []):
        if not is_object(message):
            continue
        content = message.get("content")
        if content is None or isinstance(content, str):
            continue
        if not parts_allowed:
            raise invalid(f"messages.{i}.content", ImageIssue.PARTS_NOT_ALLOWED)
        if not is_array(content):
            raise invalid(f"messages.{i}.content", ImageIssue.CONTENT)
        for j, part in enumerate(content):
            image = _part(message.get("role"), part, f"messages.{i}.content.{j}")
            if image is not None:
                images.append(RequestImage(i, j, *image))
    return images


def _part(role: object, part: object, where: str) -> tuple[str, bytes] | None:
    kind = as_object(part).get("type") if is_object(part) else None
    if kind not in _PART_TYPES:
        raise invalid(where, ImageIssue.PART_TYPE)
    if kind == "text":
        if not isinstance(as_object(part).get("text"), str):
            raise invalid(where, ImageIssue.TEXT)
        return None
    if role != "user":
        raise invalid(where, ImageIssue.ROLE)
    image_url = as_object(part).get("image_url")
    url = as_object(image_url).get("url") if is_object(image_url) else None
    if not isinstance(url, str):
        raise invalid(where, ImageIssue.IMAGE_URL)
    matched = _IMAGE_ADDRESS.match(url)
    if matched is None:
        raise invalid(where, ImageIssue.ADDRESS)
    try:
        data = base64.b64decode(url[matched.end():], validate=True)
    except (binascii.Error, ValueError):
        raise invalid(where, ImageIssue.BASE64) from None
    return _PILLOW[matched.group(1)], data


def with_images(body: dict[str, Any], images: Sequence[RequestImage], cleaned: Sequence[bytes]) -> dict[str, Any]:
    """Temizlenen resimler istekteki resimlerin yerine (meta verisiz WebP; `detail` düşer). Girdi değişmez."""
    messages = [dict(m) if is_object(m) else m for m in body["messages"]]
    for image, data in zip(images, cleaned, strict=True):
        message = messages[image.message]
        parts = list(message["content"]) if is_object(message) and is_array(message["content"]) else []
        parts[image.part] = {"type": "image_url", "image_url": {"url": webp_address(data)}}
        message["content"] = parts
    return body | {"messages": messages}


def webp_address(data: bytes) -> str:
    """Temizlenmiş resmin (meta verisiz WebP) modele giden `data:` adresi."""
    return "data:image/webp;base64," + base64.b64encode(data).decode("ascii")


def placeholder(number: int) -> str:
    """Modele giden metinde resmin adı (konuşmada 1'den); bayt yalnızca ana model çağrısında bu adın yanına girer."""
    return _PLACEHOLDER.format(n=number)


def content_text(parts: Sequence[object], seen: int) -> tuple[str, int]:
    """Parça dizisi → modele giden metin: metin parçaları sırayla, resim yerine ad yer tutucusu (`[resim n]`,
    konuşmada 1'den). Döner: (metin, şimdiye kadarki resim sayısı). Resmin baytı metne girmez (checkpoint, koşu
    kaydı; envanter)."""
    lines: list[str] = []
    for part in parts:
        kind = as_object(part).get("type") if is_object(part) else None
        if kind == "text" and isinstance(text := as_object(part).get("text"), str):
            lines.append(text)
        elif kind == "image_url":
            seen += 1
            lines.append(placeholder(seen))
    return "\n".join(lines), seen
