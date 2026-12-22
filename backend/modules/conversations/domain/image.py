"""Sohbet resmi (GR): biçim tanıma (uzantı + imza), izinli biçimler ve hata yanıtları. Pillow çağrısı burada değil
(servis `hisar_core.images` ile, iş parçacığında ve süre / eşzamanlılık sınırıyla)."""
from __future__ import annotations

from hisar_core.errors import AppError

# Uzantı → Pillow biçim adı; izin listesi PNG / JPEG / WebP (GIF, TIFF, SVG, BMP … metin eki gibi tanınmaz: 415)
_BY_EXTENSION = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
FORMATS = frozenset(_BY_EXTENSION.values())


def _by_signature(head: bytes) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if head.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    return None


def image_format(filename: str, head: bytes) -> str | None:
    """Resim ekiyse Pillow biçim adı; değilse None (metin eki yolu). Uzantı ya da imzadan biri resim deyip öteki
    uyuşmazsa 415 (içerik ve uzantı birlikte)."""
    dot = filename.rfind(".")
    by_name = _BY_EXTENSION.get(filename[dot:].lower()) if dot >= 0 else None
    by_bytes = _by_signature(head)
    if by_name is None and by_bytes is None:
        return None
    if by_name != by_bytes:
        raise AppError("unsupported_document_type", 415, "Resim uzantısı ve içeriği uyuşmuyor (PNG, JPEG, WebP)")
    return by_name


def not_allowed() -> AppError:
    return AppError("image_input_not_allowed", 403, "Kurumunuzda sohbette resim kapalı")


def unsupported() -> AppError:
    return AppError("image_input_unsupported", 422, "Bu kurulumdaki modeller resim girdisi kabul etmiyor")


def store_disabled() -> AppError:
    return AppError("image_store_disabled", 503, "Resim deposu bu kurulumda tanımlı değil (IMAGES_STORE_SECRET)")
