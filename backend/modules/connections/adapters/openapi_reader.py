"""OpenAPI / Swagger metni → işlemler (ADR-051): boyut sınırı ve JSON / YAML okuma burada (kütüphane), belge
denetimi ve işlemlere çevirme domain'de (`domain/openapi_spec.parse_spec`)."""
from __future__ import annotations

import json

import yaml

from hisar_core.errors import AppError
from modules.connections.domain.openapi_spec import SPEC_MAX_BYTES, ParseResult, parse_spec


def parse_spec_text(text: str) -> ParseResult:
    if len(text.encode()) > SPEC_MAX_BYTES:
        raise AppError("api_spec_invalid", 422, f"Spec en çok {SPEC_MAX_BYTES // 1_000_000} MB olabilir")
    try:
        doc = json.loads(text) if text.lstrip().startswith("{") else yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError):
        raise AppError("api_spec_invalid", 422, "Spec JSON ya da YAML olarak okunamadı") from None
    return parse_spec(doc)


class OpenApiSpecReader:
    """`SpecReader` (ports): servis bağlamada alır (ANAYASA §4, services → adapters yok)."""

    def parse(self, text: str) -> ParseResult:
        return parse_spec_text(text)
