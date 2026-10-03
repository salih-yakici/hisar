"""Yapılandırılmış log (ADR-016): stdout'a tek satır JSON, Alloy toplar, Loki saklar.

Her satırda `request_id` ve bilindiğinde `tenant_id` (bağlam değişkenlerinden). ASLA:
istek/yanıt gövdesi, prompt, araç çıktısı (CLAUDE.md kural 4), anahtar, token, parola,
çerez. Birinci savunma çağıranın dikkati; ikincisi aşağıdaki maskeleme (Alloy'da üçüncüsü).
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)

# Sızmaması gerekenlerin biçimleri. Değer gizlenir, iz (ne olduğu) kalır.
_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{8,}"), "sk-***"),                                    # LiteLLM anahtarı
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=\-]+"), "Bearer ***"),
    (re.compile(r"eyJ[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]*"), "jwt-***"),  # JWT
    (re.compile(r"(?i)\b(password|passwd|secret|client_secret|token|code|cookie|authorization)"
                r"(\"?\s*[:=]\s*\"?)[^\s\"&,;}]+"), r"\1\2***"),
]

# LogRecord'un kendi alanları; geri kalanı `extra=` ile gelen yapılandırılmış alanlardır
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "color_message"}


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "service": self._service,
            "logger": record.name,
            "event": record.getMessage(),
        }
        if rid := request_id_var.get():
            entry["request_id"] = rid
        if tid := tenant_id_var.get():
            entry["tenant_id"] = tid
        for key, value in vars(record).items():
            if key not in _RESERVED and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
            entry["traceback"] = self.formatException(record.exc_info)
        return redact(json.dumps(entry, ensure_ascii=False, default=str))


def configure_logging(service: str) -> None:
    """Kök log yapılandırması. uvicorn'un kendi erişim logu kapatılır: sorgu dizesini
    (ör. /auth/callback?code=…) yazar; yerine `http.request` olayı yolu sorgusuz yazar."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers[:] = []
        logging.getLogger(name).propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers[:] = []
    access.propagate = False
    access.disabled = True
    # Bağımlılıkların ayrıntısı (httpx her isteği URL'siyle yazar: sorgu dizesinde sır olabilir)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
