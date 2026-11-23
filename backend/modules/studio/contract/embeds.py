"""Gömme ayarı (docs/03 › Gömme, ADR-020): asistan başına etkin mi, izinli kaynaklar, pencerede yazma, ortam. Saf
kurallar; oturum ve belirteç portalda (müşteri arka ucu ve pencere)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit

from hisar_core.errors import AppError

MAX_ORIGINS = 10


class Environment(StrEnum):
    """Yayın ortamı (ADR-047): asistanın test sürümü | yayındaki sürüm."""
    TEST = "test"
    PRODUCTION = "production"


ENVIRONMENTS = tuple(Environment)
_HOST = re.compile(r"(?:\*\.)?(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
# Geliştirme adresleri düz http olabilir; gerisi https (izinli kaynak düz http ise belirteç ağda açık gider)
_DEV_HOST = re.compile(r"(?:localhost|127\.0\.0\.1|(?:.+\.)?localhost|(?:.+\.)?test)")


@dataclass(frozen=True)
class EmbedSettings:
    enabled: bool = False
    origins: tuple[str, ...] = ()
    write_enabled: bool = False   # ADR-046: pencerede onaylı yazma (ziyaretçi kimliği verilen oturumda)
    environment: Environment = Environment.PRODUCTION   # ADR-047: pencerenin varsayılan ortamı


def clean_origin(raw: str) -> str:
    """`https://ik.firma.com[:port]` ya da `https://*.firma.com`; yol, sorgu, kullanıcı bilgisi yok."""
    value = raw.strip().rstrip("/").lower()
    parts = urlsplit(value)
    host = parts.hostname or ""
    if (parts.scheme not in ("https", "http") or parts.path or parts.query or parts.fragment
            or parts.username or parts.password or not _HOST.fullmatch(host)):
        raise AppError("validation_error", 422, f"Geçersiz adres: {raw.strip()[:80]} (ör. https://ik.firma.com)")
    if parts.scheme == "http" and not _DEV_HOST.fullmatch(host.removeprefix("*.")):
        raise AppError("validation_error", 422, f"Adres https olmalı: {raw.strip()[:80]}")
    try:
        port = parts.port
    except ValueError:
        raise AppError("validation_error", 422, f"Geçersiz port: {raw.strip()[:80]}") from None
    return f"{parts.scheme}://{host}" + (f":{port}" if port else "")


def clean_environment(raw: str | None) -> Environment | None:
    if raw is None:
        return None
    if raw not in ENVIRONMENTS:
        raise AppError("validation_error", 422, "Ortam: test ya da production")
    return Environment(raw)


def clean_settings(enabled: bool, origins: list[str], write_enabled: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                   environment: str = Environment.PRODUCTION) -> EmbedSettings:
    cleaned = tuple(dict.fromkeys(clean_origin(o) for o in origins if o.strip()))
    if len(cleaned) > MAX_ORIGINS:
        raise AppError("validation_error", 422, f"En fazla {MAX_ORIGINS} izinli adres")
    if enabled and not cleaned:
        raise AppError("validation_error", 422, "Gömmeyi açmak için en az bir izinli adres gir")
    return EmbedSettings(enabled, cleaned, bool(write_enabled),
                         clean_environment(environment) or Environment.PRODUCTION)
