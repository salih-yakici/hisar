"""Yapılandırılmış log (ADR-016): stdout'a tek satır JSON, Alloy toplar, Loki saklar.

Her satırda bilindiğinde `request_id`, `tenant_id` ve `job_id` (bağlam değişkenlerinden). Standart: ANAYASA §4.3. ASLA:
istek/yanıt gövdesi, prompt, araç çıktısı (ANAYASA §7.7), anahtar, token, parola,
çerez. Birinci savunma çağıranın dikkati; ikincisi aşağıdaki maskeleme (Alloy'da üçüncüsü).
"""
from __future__ import annotations

import json
import logging
import re
import sys
import traceback
from contextvars import ContextVar
from datetime import UTC, datetime
from types import TracebackType

from hisar_core.config import LogSettings

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)
job_id_var: ContextVar[str | None] = ContextVar("job_id", default=None)       # kuyruk işi / iş akışı (H17: DBOS)

# Sızmaması gerekenlerin biçimleri. Değer gizlenir, iz (ne olduğu) kalır. (3. tur Y6 ile genişledi)
_SECRET_NAMES = (r"(?:password|passwd|pwd|secret|token|api[ _-]?key|code_verifier|cookie|authorization"
                 r"|(?:parola|[şs]ifre)(?:m|n|s[ıi]|m[ıi]z|n[ıi]z)?)")
# (desen, yerine yazılan, gizlenen değerin grubu)
_REDACTIONS: list[tuple[re.Pattern[str], str, int]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{8,}"), "sk-***", 0),                                    # LiteLLM anahtarı
    (re.compile(r"(?i)\b(bearer|basic)\s+([A-Za-z0-9._~+/=\-]+)"), r"\1 ***", 2),         # Authorization şemaları
    (re.compile(r"eyJ[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]*"), "jwt-***", 0),      # JWT
    (re.compile(r"(?i)(\b[a-z][a-z0-9+.\-]*://[^:/\s@]+:)([^@\s]+)@"), r"\1***@", 2),      # DSN parolası
]
# anahtar=değer / "anahtar": "değer". Ad, sır adıyla BİTMELİ (refresh_token, x-api-key, accessToken) ya da tam
# code/state olmalı — error_code, max_tokens, request_output_tokens maskelenmez (alarmlar error_code süzer).
_KEY = r"(?i)(?<![\w-])([\w-]*" + _SECRET_NAMES + r"|code|state|session_state)(\\?[\"']?\s*[:=]\s*)"
_BARE = r"[^\s\"&,;}]+"
# Log satırı JSON'dur: tırnaklı değer kapanmıyorsa sonrası gizlenmez (alarmların okuduğu alanlar kalır)
_KEY_VALUE = re.compile(_KEY + r"(\"(?:[^\"\\]|\\.)*\"|\\?\"[^\"\\]*\\?\"|'(?:[^'\"\\]|\\.)*'|" + _BARE + ")")
# Saklanan metinde kapanmayan tırnak sona kadar gizlenir; liste ve nesne değeri de (KAY Ş2)
_KEY_SPAN = re.compile(_KEY + r"(\\\"(?:\\\\\\\"|[^\"\\]|\\(?!\"))*(?:\\\"|(?=\")|\Z)|\"(?:[^\"\\]|\\.)*(?:\"|\\?\Z)"
                       r"|'(?:[^'\\]|\\.)*(?:'|\\?\Z)|\[[^\]]*\]?|\{[^}]*\}?|" + _BARE + ")", re.DOTALL)
_SECRET_NAME = re.compile(r"(?i)[\w\s.-]*" + _SECRET_NAMES)


def _mask_value(m: re.Match[str]) -> str:
    value = m.group(3)
    quote = "\"" if value.startswith(("\"", '\\"')) else "'" if re.fullmatch("'.*'", value, re.DOTALL) else ""
    return f"{m.group(1)}{m.group(2)}{quote}***{quote}"


def is_secret_name(name: str) -> bool:
    """Alan adı sır anlatıyor mu (`dbPassword`, `x-api-key`, `Şifre`): değeri hiçbir kayda yazılmaz."""
    return _SECRET_NAME.fullmatch(name.strip()) is not None


def secret_spans(text: str) -> tuple[tuple[int, int], ...]:
    """`redact`'in gizlediği değerlerin ham metindeki aralıkları, sıralı (KAY Ş1): başka maskenin aralıklarıyla
    birleştirilsin diye. Kapanmamış tırnaklı değer metnin sonuna kadar sürer."""
    spans = [m.span(group) for pattern, _, group in _REDACTIONS for m in pattern.finditer(text)]
    return tuple(sorted([*spans, *(m.span(3) for m in _KEY_SPAN.finditer(text))]))


# LogRecord'un kendi alanları; geri kalanı `extra=` ile gelen yapılandırılmış alanlardır
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "color_message"}


# Mesajı veri taşıyabilen istisnalar (3. tur Z2): SQL parametreleri ve DETAIL satırları (e-posta,
# doküman metni), pydantic input_value, çözülemeyen bayt dizisi, sözlükte aranan değer.
# Modül adına göre tanınır: hisar_core bu kütüphaneleri import etmek zorunda kalmasın.
_DATA_BEARING_MODULES = ("sqlalchemy", "psycopg", "pydantic", "pydantic_core")
_DATA_BEARING_TYPES = (UnicodeError, KeyError)
HIDDEN = "[mesaj gizlendi: veri içerebilir]"


def _carries_data(exc: BaseException) -> bool:
    if isinstance(exc, _DATA_BEARING_TYPES):
        return True
    return any(cls.__module__.split(".")[0] in _DATA_BEARING_MODULES for cls in type(exc).__mro__)


def safe_traceback(exc: BaseException) -> str:
    """Zincir (__cause__/__context__) dahil traceback; veri taşıyabilen istisnanın mesajı gizli.
    Çerçeveler (dosya:satır, kod satırı) korunur — hata ayıklama için yeterli, yerel değişken yok."""
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        tb: TracebackType | None = current.__traceback__
        message = HIDDEN if _carries_data(current) else str(current)
        block = "".join(traceback.format_tb(tb)) if tb else ""
        parts.append(f"{type(current).__module__}.{type(current).__qualname__}: {message}\n{block}")
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    return "\n-- neden --\n".join(reversed(parts))


def redact(text: str) -> str:
    for pattern, replacement, _ in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return _KEY_VALUE.sub(_mask_value, text)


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
        if jid := job_id_var.get():
            entry["job_id"] = jid
        for key, value in vars(record).items():
            if key not in _RESERVED and not key.startswith("_"):
                entry[key] = value
        if record.exc_info and record.exc_info[1] is not None:
            entry["exc_type"] = type(record.exc_info[1]).__name__
            entry["traceback"] = safe_traceback(record.exc_info[1])
        return redact(json.dumps(entry, ensure_ascii=False, default=str))


def configure_logging(service: str) -> None:
    """Kök log yapılandırması. uvicorn'un kendi erişim logu kapatılır: sorgu dizesini
    (ör. /auth/callback?code=…) yazar; yerine `http.request` olayı yolu sorgusuz yazar."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(LogSettings().log_level.upper())
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers[:] = []
        logging.getLogger(name).propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers[:] = []
    access.propagate = False
    access.disabled = True
    # DBOS düz metin konsol handler'ını yalnızca `dbos` logger'ında handler yoksa ekler (propagate kapalı);
    # JSON handler önceden bağlanır, DBOS'un logları da tek biçimde çıkar (H17)
    dbos = logging.getLogger("dbos")
    dbos.handlers[:] = [handler]
    dbos.propagate = False
    # Bağımlılıkların ayrıntısı (httpx her isteği URL'siyle yazar: sorgu dizesinde sır olabilir)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
