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
from collections.abc import Iterator, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import TracebackType
from typing import cast

from hisar_core.config import LogSettings

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)
job_id_var: ContextVar[str | None] = ContextVar("job_id", default=None)       # kuyruk işi / iş akışı (H17: DBOS)

# Sızmaması gerekenlerin biçimleri: gizlenen değer `v` grubudur. Kapanışı görünmeyen değer metnin sonuna kadar
# gizlenir (KAY Ş2): saklanan metnin kesim noktası hiçbir değerin içine düşmez. Log satırında metin tek alandır,
# JSON'a sonra çevrilir (`_clean`): komşu alanlar (alarmların okuduğu error_code, status) etkilenmez.
_SECRET_NAMES = (r"(?:password|passwd|pwd|passphrase|secret|token|(?:api|access|private)[ _-]?key|code_verifier|cookie"
                 r"|authorization|x-amz-signature|(?:parola|[şs]ifre)(?:m|n|s[ıi]|m[ıi]z|n[ıi]z)?)\d*")
_OTHER_NAMES = r"code|state|session_state"          # yalnızca tam ad: error_code maskelenmez (alarmlar ona göre süzer)
_FORMATS = [
    # Özel anahtar bloğu (PKCS8, RSA, EC, OPENSSH, ENCRYPTED, PGP); PUBLIC KEY ve CERTIFICATE sır değil
    re.compile(r"(?s)(?P<v>-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----"
               r".*?(?:-----END [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----|\Z))"),
    re.compile(r"(?P<v>sk-[A-Za-z0-9_\-]{8,})"),                                             # LiteLLM anahtarı
    re.compile(r"(?i)\b(?:bearer|basic)\s+(?P<v>[A-Za-z0-9._~+/=\-]+)"),                    # Authorization şemaları
    re.compile(r"(?i)\bauthorization\\?[\"']?\s*[:=]\s*\\?[\"']?(?:token|api-?key)[ \t]+(?P<v>[^\s\"',;{}\\]+)"),
    re.compile(r"(?P<v>eyJ[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]*)"),       # JWT
    # DSN parolası; içinde @ geçebilir (adres, sonraki yol ve sorgudan önceki son @'ten başlar), kullanıcı adı boş
    # olabilir. Süre için sınırlı: 200 karakterden uzun kullanıcı adı ya da 500'den uzun parola TANINMAZ, gizlenmez
    re.compile(r"(?i)\b[a-z][a-z0-9+.\-]{0,30}://[^:/\s@]{0,200}:"
               r"(?P<v>[^@\s]{1,500}(?:@[^@\s/?&;,\"'\\]{1,200}){0,5})@"),
    re.compile(r"(?i)[?&;]sig=(?P<v>[^\s&;,{}\"'\\]+)"),                                    # imzalı adres (Azure SAS)
    # XML öğesi; kullanım metnindeki `<password> yazın` değer sayılmaz: boşluklu değerde kapanış aranır
    re.compile(r"(?is)<[\w.:-]*" + _SECRET_NAMES + r"(?:\s[^<>]*)?>"
               r"(?P<v><!\[CDATA\[.*?(?:\]\]>|\Z)|[^<]+(?=</)|[^<\s]+)"),
]
# anahtar=değer, "anahtar": "değer", env['ANAHTAR'] = 'değer', --anahtar değer. Ad, sır adıyla BİTMELİ (refresh_token,
# x-api-key, accessToken); max_tokens ve api_key_id maskelenmez. Liste ve nesne değerinde `v` yalnız ilk parantezdir.
_KEY_VALUE = re.compile(
    r"(?is)(?<![\w-])(?P<flag>--)?(?:[\w-]*" + _SECRET_NAMES + r"|(?(flag)(?!)|(?:" + _OTHER_NAMES + r")))"
    r"(?:\\?[\"']?\]?\s*[:=]\s*|(?(flag)[ \t]+(?!-)|(?!)))"
    r"(?P<v>\\\"(?:\\\\\\\"|[^\"\\]|\\(?!\"))*(?:\\\"|(?=\")|\Z)|\"(?:[^\"\\]|\\.)*(?:\"|\\?\Z)"
    r"|'(?:[^'\\]|\\.)*(?:'|\\?\Z)|[\[{]|[^\s\"&,;}]+)")
# Parantez dengesi için: tırnaklı parçalar (içlerindeki parantez sayılmaz), kapanmamış tırnak ve parantezler
_NESTED = re.compile(r"(?s)\\\"(?:\\\\\\\"|[^\"\\]|\\(?!\"))*\\\"|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"
                     r"|(?P<open>[\[{])|(?P<close>[\]}])|(?P<broken>[\"'])")
_SECRET_NAME = re.compile(rf"(?i){_SECRET_NAMES}\s*\Z")                 # adın sonu: db.password, /x/token, x:secret
_OTHER_NAME = re.compile(rf"(?i)(?<![\w-])(?:{_OTHER_NAMES})\s*\Z")
# Ad / değer çifti (KAY3): {"name": "password", "value": "…"}; ad `name` ya da `key` alanının değerindedir. Düz desen
# araya giren nesneyi aşamaz: metin tek geçişte, parantez sayılarak okunur. Geçerli JSON şart değil: kesik, önünde
# metin olan, tek ya da kaçışlı tırnaklı da okunur. Parantez dışındaki tırnak sayılmaz, satır sonunu aşan tırnak
# kapanmamıştır: önceki metin sırayı bozmaz.
_OPEN = re.compile(r"[\[{]")
_TOKEN = re.compile(r"\\\"(?:\\\\\\\\|\\\\\\\"|[^\"\\\n]|\\(?!\"))*+(?:\\\"|\Z)"
                    r"|(?P<text>\"(?:[^\"\\\n]|\\.)*(?:\"|\\?\Z)"
                    r"|(?<!\w)'(?:[^'\\\n]|\\.)*(?:'(?!\w)|\\?\Z))|[^\s\"'\\\[\]{}(),:]+"
                    # Kapanmamış tırnaktan sonraki kaçışlı parça bütün geçilir: her tırnakta satır yeniden taranmaz
                    r"|\\\\\\\\|\\\\\\\"|\\[^\"\\]|\S")
_CLOSES = {"]": "[", "}": "{", ")": "("}         # demet: Python çıktısı
_NAMES, _VALUE = ("name", "key"), "value"
_INNER = 2          # metin içinde metin JSON: iki kat açılır
MASK = "***"
DEPTH_MAX, TOO_DEEP = 20, "[çok derin]"


def is_secret_name(name: str) -> bool:
    """Alan adı sır anlatıyor mu (`dbPassword`, `x-api-key`, `Şifre`): değeri hiçbir kayda yazılmaz."""
    return _SECRET_NAME.search(name) is not None


def _closing(text: str, start: int) -> int:
    """`start`'taki parantezin kapandığı yer; kapanmıyorsa metnin sonu."""
    depth = 0
    for m in _NESTED.finditer(text, start):
        if m["broken"]:
            break
        depth += 1 if m["open"] else -1 if m["close"] else 0
        if not depth:
            return m.end()
    return len(text)


@dataclass(slots=True)
class _Open:
    start: int
    bracket: str
    key: str | None = None
    last: str | None = None
    secret: bool = False
    values: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])


def _scan(text: str, at: int, end: int, inner: int) -> Iterator[tuple[int, int]]:
    """Adı sır anlatan çiftlerin `value` aralıkları; çift yalnızca aynı nesnede kurulur."""
    stack: list[_Open] = []
    while m := (_TOKEN if stack else _OPEN).search(text, at, end):
        token, at = m[0], m.end()
        if token in _CLOSES.values():
            stack.append(_Open(m.start(), token))
            continue
        top = stack[-1]
        if token in _CLOSES:
            if top.bracket == _CLOSES[token]:
                yield from _close(stack, at)
            continue
        if inner and m.lastgroup and "{" in token:
            yield from _scan(text, m.start() + 1, at - (len(token) > 1 and token[-1] == token[0]), inner - 1)
        if top.bracket == "{":
            # Satır sonunu aşan tırnak: değerin bittiği yer bilinmiyor
            _read(top, token, (m.start(), end if token in ("\"", "'") else at))
    while stack:
        yield from _close(stack, end)


def _read(top: _Open, token: str, span: tuple[int, int]) -> None:
    """Nesnenin içindeki parça: alan adı, çiftin adı ya da değeri."""
    if token == ",":
        top.key = top.last = None
    elif top.key is None:
        if token == ":" and top.last is not None:
            top.key = _plain(top.last).casefold()
        top.last = token
    elif top.key in _NAMES:
        top.secret = top.secret or is_secret_name(_plain(token))
    elif top.key == _VALUE:
        top.values.append(span)


def _close(stack: list[_Open], end: int) -> list[tuple[int, int]]:
    done = stack.pop()
    if stack and stack[-1].key == _VALUE:
        stack[-1].values.append((done.start, end))
    return done.values if done.secret else []


def _plain(token: str) -> str:
    """Tırnaksız, kaçışları (`\\u015fifre`) çözülmüş ad."""
    escaped = token.startswith("\\")
    quote = "\\\"" if escaped else token[0]
    name = token.removeprefix(quote).removesuffix(quote) if escaped or quote in "\"'" else token
    try:
        for _ in range(2 if escaped else 1):   # kaçışlı tırnakta kaçış iki kattır
            name = str(json.loads(f'"{name}"'))
    except ValueError:  # JSON kaçışı değil: ad olduğu gibi
        pass
    return name


def secret_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Metindeki sır değerlerinin aralıkları; sıralı, çakışmayan (KAY Ş1): başka maskenin aralıklarıyla
    birleştirilsin diye. Kapanışı görünmeyen değer metnin sonuna kadar sürer."""
    found = [m.span("v") for pattern in _FORMATS for m in pattern.finditer(text)]
    found += _scan(text, 0, len(text), _INNER) if _VALUE in text.casefold() else []
    done = 0
    for m in _KEY_VALUE.finditer(text):
        start, end = m.span("v")
        if m["v"] in ("[", "{") and start >= done:          # gizlenen nesnenin içi yeniden taranmaz
            end = done = _closing(text, start)
        found.append((start, end))
    out: list[tuple[int, int]] = []
    for start, end in sorted(found):
        if out and start < out[-1][1]:
            out[-1] = (out[-1][0], max(end, out[-1][1]))
        else:
            out.append((start, end))
    return tuple(out)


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
        message = HIDDEN if _carries_data(current) else redact(str(current))
        # Kaynak satırları tek tek: yarım kalan tırnak ya da parantez sonraki çerçeveleri gizlemesin
        frames = traceback.format_tb(tb) if tb else []
        block = "".join(redact(line) for frame in frames for line in frame.splitlines(keepends=True))
        parts.append(f"{type(current).__module__}.{type(current).__qualname__}: {message}\n{block}")
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    return "\n-- neden --\n".join(reversed(parts))


def redact(text: str) -> str:
    """Metindeki sır değerleri `***`; değerin adı kalır."""
    parts: list[str] = []
    at = 0
    for start, end in secret_spans(text):
        parts += (text[at:start], MASK)
        at = end
    return "".join((*parts, text[at:]))


def _clean(value: object, parents: tuple[int, ...] = ()) -> object:
    """Log alanı JSON'a çevrilmeden maskelenir: kaçış ve tırnak bozulmaz, satır hep geçerli JSON'dur. Sır adlı alanın
    değeri bütünüyle gizlenir; adın kendisi de maskeden geçer. `parents`: içinde bulunulan nesneler (kendine dönen ve
    çok derin değer sabit metin olur; log çağrısı hata vermez)."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if not isinstance(value, (dict, list, tuple)):
        return redact(value if isinstance(value, str) else str(value))
    if len(parents) >= DEPTH_MAX or id(cast("object", value)) in parents:
        return TOO_DEEP
    parents = (*parents, id(cast("object", value)))
    if isinstance(value, dict):
        fields = cast("dict[object, object]", value)
        return {_clean_name(k): MASK if _masked_field(str(k)) else _clean(v, parents) for k, v in fields.items()}
    return [_clean(v, parents) for v in cast("Sequence[object]", value)]


def _clean_name(name: object) -> object:
    return name if name is None or isinstance(name, (int, float)) else redact(str(name))


def _masked_field(name: str) -> bool:
    return is_secret_name(name) or _OTHER_NAME.search(name) is not None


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
        return json.dumps(_clean(entry), ensure_ascii=False)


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
