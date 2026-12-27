"""REST API → araç (ADR-051): OpenAPI / Swagger ya da elle tanımlanan uçları ajan aracına çevirir — saf, portal ve
köprü (api-bridge) ortak.

- Her işlem bir araç: ad `operationId` ya da `yöntem_yol`; açıklama özet + açıklama; girdi şeması yol / sorgu
  parametreleri ve (varsa) istek gövdesi `body`.
- Sınıf yöntemden: GET/HEAD okuma, POST/PUT/PATCH yazma, DELETE yıkıcı (açılamaz, ADR-040). Yönetici yalnızca
  **daraltabilir** (okuma → yazma → yıkıcı); genişletemez.
- Spec'teki sunucu adresi kullanılmaz: istek yalnızca kurumun girdiği temel adrese gider (öneri olarak döner). Yolda ve
  yol parametresinde `.` / `..` parçası kabul edilmez (kodlanmış biçimi dahil): istek temel adresin dışına çıkamaz.
- Sorguda liste: en çok `LIST_ITEMS_MAX` değer, fazlası kesilmez, hata döner.
- Parametrenin örnek değeri (`example`) yalnızca denetim içindir: girdi şemasına, dolayısıyla modele girmez.
- Spec ayrıştırma (`$ref`, sınırlar) `domain/openapi_spec.py`'de; burada işlem modeli, elle uç, istek / yanıt ve
  saklama biçimi.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from hisar_core.errors import AppError
from hisar_core.json_values import as_object, is_array, is_object
from modules.connections.contract import OperationKind

METHODS = ("get", "head", "post", "put", "patch", "delete")
KINDS = tuple(OperationKind)          # daraltma sırası
DESCRIPTION_MIN = 40                 # docs/07: uç yolu modele bir şey söylemez
DESCRIPTION_MAX = 1000
PARAM_DESCRIPTION_MAX = 300
SCHEMA_MAX_BYTES = 20_000            # tek aracın girdi şeması (modele giden)
PATH_MAX = 300                       # uç yolu (sorgusuz)
SCHEMA_DEPTH_MAX = 40                # elle girilen gövde şemasının iç içe derinliği
PARAM_LOCATIONS = ("path", "query")
SCALAR_TYPES = ("string", "integer", "number", "boolean")
LIST_ITEM_TYPES = ("string", "integer", "number")
LIST_ITEMS_MAX = 50                  # sorguda yinelenen anahtar
EXAMPLE_MAX = 200
_NAME = re.compile(r"[^A-Za-z0-9_]+")
PATH_PARAM = re.compile(r"\{([^{}/]+)\}")


Scalar = str | int | float | bool


@dataclass(frozen=True)
class Param:
    name: str
    location: str                    # path | query
    required: bool
    schema: dict[str, Any]
    description: str = ""
    example: Scalar | None = None    # yalnızca denetim; modele ve araç şemasına gitmez

    def input_schema(self) -> dict[str, Any]:
        """Modele giden biçim; listede en çok `LIST_ITEMS_MAX` öğe (`build_request` fazlasını reddeder)."""
        out = {**self.schema, **({"description": self.description[:PARAM_DESCRIPTION_MAX]} if self.description else {})}
        if out.get("type") == "array":
            declared = out.get("maxItems")
            out["maxItems"] = min(declared, LIST_ITEMS_MAX) if isinstance(declared, int) else LIST_ITEMS_MAX
        return out

    def form_type(self) -> tuple[str | None, str | None]:
        """Şemanın formdaki karşılığı (tür, liste öğesinin türü); form gösteremiyorsa (None, None)."""
        if self.schema in [{"type": t} for t in SCALAR_TYPES]:
            return self.schema["type"], None
        if self.schema in [{"type": "array", "items": {"type": t}} for t in LIST_ITEM_TYPES]:
            return "array", self.schema["items"]["type"]
        return None, None


@dataclass(frozen=True)
class Operation:
    name: str                        # araç adı (bağlantıda benzersiz)
    method: str                      # küçük harf
    path: str                        # /izinler/{personel_no}
    description: str
    params: tuple[Param, ...] = ()
    body: dict[str, Any] | None = None         # istek gövdesinin şeması
    body_required: bool = False
    kind: OperationKind = OperationKind.READ

    @property
    def body_key(self) -> str:
        return "istek_govdesi" if any(p.name == "body" for p in self.params) else "body"

    def input_schema(self) -> dict[str, Any]:
        props: dict[str, Any] = {}
        required: list[str] = []
        for p in self.params:
            props[p.name] = p.input_schema()
            if p.required:
                required.append(p.name)
        if self.body is not None:
            props[self.body_key] = {**self.body, "description": (self.body.get("description") or
                                                                 "İstek gövdesi (JSON)")[:300]}
            if self.body_required:
                required.append(self.body_key)
        return {"type": "object", "properties": props, **({"required": required} if required else {})}


def default_kind(method: str) -> OperationKind:
    m = method.lower()
    return (OperationKind.READ if m in ("get", "head") else OperationKind.DESTRUCTIVE if m == "delete"
            else OperationKind.WRITE)


def narrowed(method: str, chosen: str | None) -> OperationKind:
    """Yöneticinin seçtiği sınıf: yalnızca daraltma (okuma → yazma → yıkıcı)."""
    base = default_kind(method)
    if chosen is None:
        return base
    if chosen not in KINDS:
        raise AppError("api_spec_invalid", 422, f"Sınıf: {', '.join(KINDS)}")
    if KINDS.index(chosen) < KINDS.index(base):
        raise AppError("api_spec_invalid", 422, f"{method.upper()} işlemi {chosen} sayılamaz (yalnızca daraltılabilir)")
    return OperationKind(chosen)


def tool_name(raw: str) -> str:
    name = re.sub("_+", "_", _NAME.sub("_", raw)).strip("_")[:64]
    return name or "islem"


def escapes_base(path: str) -> bool:
    """Yolda `.` / `..` parçası (kodlanmış, ters bölülü, `;` ekli biçimleri dahil) ya da görünmeyen karakter var mı.
    İstemci ve sunucular bunları sadeleştirir; istek temel adresin dışına çıkardı."""
    while (decoded := unquote(path)) != path:
        path = decoded
    return not path.isprintable() or any(part.split(";")[0] in (".", "..") for part in re.split(r"[/\\]", path))


# --- elle uç ---------------------------------------------------------------------------------------------------

def manual_operation(raw: dict[str, Any], current: Operation | None = None) -> Operation:
    """Formdan uç: yöntem, yol, ad, açıklama (≥ 40), parametreler [{name, in, type, items, required, description,
    example}], gövde (isteğe bağlı JSON şeması ya da serbest nesne). `current`: düzenlenen uç — formun gösteremediği
    parametre şeması (`type` boş gelir) ve değişmemiş gövde ondan aynen korunur; OpenAPI'den gelmiş ve değişmemiş yol,
    açıklama ve girdi elle uç kurallarına takılmaz (ayrıntıyı oku, aynen kaydet)."""
    method = str(raw.get("method") or "").lower()
    if method not in METHODS:
        raise AppError("api_spec_invalid", 422, f"Yöntem: {', '.join(m.upper() for m in METHODS)}")
    path = str(raw.get("path") or "")
    if current is None or path != current.path:
        path = _manual_path(path.strip())
    check_path(path)
    description = " ".join(str(raw.get("description") or "").split())
    kept = current is not None and description == " ".join(current.description.split())
    if not (kept or DESCRIPTION_MIN <= len(description) <= DESCRIPTION_MAX):
        raise AppError("api_spec_invalid", 422,
                       f"Açıklama {DESCRIPTION_MIN}–{DESCRIPTION_MAX} karakter: model aracı açıklamadan seçer")
    params = [_manual_param(p, current) for p in raw.get("params") or ()]
    missing = set(PATH_PARAM.findall(path)) - {p.name for p in params if p.location == "path"}
    if missing:
        raise AppError("api_spec_invalid", 422, f"Yoldaki parametre tanımlı değil: {', '.join(sorted(missing))}")
    if len({(p.name, p.location) for p in params}) != len(params):
        raise AppError("api_spec_invalid", 422, "Aynı parametre iki kez")
    body = raw.get("body")
    if body is not None and not is_object(body):
        raise AppError("api_spec_invalid", 422, "Gövde şeması JSON nesnesi olmalı")
    if body is not None:
        body = without_samples(body)
        if current is not None and current.body is not None and without_samples(current.body) == body:
            body = current.body
    name = tool_name(str(raw.get("name") or f"{method}_{path}"))
    op = Operation(name, method, path, description, tuple(params), body, bool(raw.get("body_required")),
                   narrowed(method, raw.get("kind")))
    schema = op.input_schema()
    if len(json.dumps(schema)) > SCHEMA_MAX_BYTES and (current is None or schema != current.input_schema()):
        raise AppError("api_spec_invalid", 422, "Uç tanımı çok büyük: parametre ve gövde şeması toplamı sınırı aşıyor")
    if "\\u0000" in json.dumps(to_row(op)):
        raise AppError("api_spec_invalid", 422, "Uç tanımında geçersiz karakter var")
    return op


def _manual_path(path: str) -> str:
    if not path.startswith("/") or len(path) > PATH_MAX or any(c in path for c in "?# \\"):
        raise AppError("api_spec_invalid", 422, f"Yol / ile başlamalı; sorgu ve boşluk içermemeli (≤ {PATH_MAX})")
    return path


def valid_path(path: str) -> bool:
    """OpenAPI yolu kaydedilebilir mi (veritabanı sınırı ve temel adresin altında kalma)."""
    return path.startswith("/") and len(path) <= PATH_MAX and not escapes_base(path)


def check_path(path: str) -> None:
    if escapes_base(path):
        raise AppError("api_spec_invalid", 422, "Yolda . ya da .. parçası olamaz")


def _manual_param(raw: dict[str, Any], current: Operation | None) -> Param:
    name, loc = str(raw.get("name") or ""), raw.get("in")
    kept = next((p for p in current.params if (p.name, p.location) == (name, loc)), None) if current else None
    name = name if kept else name.strip()
    if loc not in PARAM_LOCATIONS or not (kept or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.\-]{0,63}", name)):
        raise AppError("api_spec_invalid", 422, f"Parametre adı ya da yeri geçersiz: {name[:40]}")
    kind = raw.get("type", "string")
    if kind is None and kept is not None:                       # formun gösteremediği şema aynen kalır
        schema = kept.schema
    elif kind == "array":
        items = raw.get("items") or "string"
        if loc != "query" or items not in LIST_ITEM_TYPES:
            raise AppError("api_spec_invalid", 422,
                           f"Liste yalnızca sorgu parametresinde; öğe türü: {', '.join(LIST_ITEM_TYPES)}")
        schema = {"type": "array", "items": {"type": items}}
    elif kind in SCALAR_TYPES:
        schema = {"type": kind}
    else:
        raise AppError("api_spec_invalid", 422, f"Parametre türü: {', '.join((*SCALAR_TYPES, 'array'))}")
    return Param(name, loc, bool(raw.get("required")) or loc == "path", schema,
                 str(raw.get("description") or "")[:PARAM_DESCRIPTION_MAX], _example(raw.get("example"), schema, name))


def _example(value: object, schema: dict[str, Any], name: str) -> Scalar | None:
    """Denetimin örnek değeri: skaler, kısa, parametrenin (listede öğenin) türünde. Değer hata metnine girmez."""
    if value is None or value == "":
        return None
    kind = as_object(schema.get("items") if schema.get("type") == "array" else schema).get("type")
    match value:
        case bool():
            fits = kind == "boolean"
        case int():
            fits = kind in ("integer", "number")
        case float():
            fits = kind == "number" and math.isfinite(value)
        case str():
            fits = kind == "string"
        case _:
            fits = False
    if not isinstance(value, str | int | float) or not (fits or kind not in SCALAR_TYPES) \
            or len(str(value)) > EXAMPLE_MAX:
        raise AppError("api_spec_invalid", 422,
                       f"{name[:40]}: örnek değer parametrenin türünde ve en çok {EXAMPLE_MAX} karakter olmalı")
    return value


_SAMPLES = ("example", "examples", "default")
_NAMED = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")   # anahtarı ad olan sözlükler


def without_samples(schema: dict[str, Any], depth: int = 0) -> dict[str, Any]:
    """Elle girilen şemadan örnek ve varsayılan değerler her derinlikte atılır (modele gitmesin); `properties`
    altındaki aynı adlı gerçek alan kalır."""
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key in _SAMPLES:
            continue
        if key in _NAMED and is_object(value):
            out[key] = {name: _clean(sub, depth + 1) for name, sub in value.items()}
        else:
            out[key] = value if key in ("enum", "const") else _clean(value, depth + 1)
    return out


def _clean(value: object, depth: int) -> object:
    if depth > SCHEMA_DEPTH_MAX:
        raise AppError("api_spec_invalid", 422, "Gövde şeması çok derin")
    if is_object(value):
        return without_samples(value, depth)
    return [_clean(v, depth + 1) for v in value] if is_array(value) else value


# --- çağrı -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Request:
    method: str
    url: str
    query: list[tuple[str, str]]
    json: object | None


def build_request(op: Operation, args: dict[str, Any], base_url: str) -> Request:
    """Modelin argümanlarından istek. Yalnızca şemadaki parametreler; yol parametreleri tek parça olarak kodlanır, `.` /
    `..` parçası reddedilir; adres her zaman kurumun temel adresinin altında."""
    if not is_object(args):
        raise AppError("api_call_invalid", 422, "Argüman nesne olmalı")
    path = op.path
    query: list[tuple[str, str]] = []
    for p in op.params:
        value = args.get(p.name)
        if value is None or value in ("", []):
            if p.required:
                raise AppError("api_call_invalid", 422, f"Eksik parametre: {p.name}")
            continue
        if p.location == "path":
            if escapes_base(_scalar(value)):
                raise AppError("api_call_invalid", 422, f"{p.name}: . ya da .. içeren yol değeri kullanılamaz")
            path = path.replace("{" + p.name + "}", quote(_scalar(value), safe=""))
        else:
            values = value if is_array(value) else [value]
            if len(values) > LIST_ITEMS_MAX:
                raise AppError("api_call_invalid", 422, f"{p.name}: en çok {LIST_ITEMS_MAX} değer; daha azıyla dene")
            query += [(p.name, _scalar(v)) for v in values]
    body = args.get(op.body_key) if op.body is not None else None
    if op.body_required and body is None:
        raise AppError("api_call_invalid", 422, f"Eksik gövde: {op.body_key}")
    url = base_url.rstrip("/") + path
    if escapes_base(path) or not _under(base_url, url):
        raise AppError("api_call_invalid", 422, "İşlemin yolu bağlantının adresinin dışına çıkıyor")
    return Request(op.method.upper(), url, query, body)


def _under(base_url: str, url: str) -> bool:
    base, full = urlsplit(base_url), urlsplit(url)
    return (base.scheme, base.netloc) == (full.scheme, full.netloc) \
        and full.path.startswith(base.path.rstrip("/") + "/")


def _scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict | list):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def render_response(status: int, content_type: str, body: bytes, max_chars: int = 8000) -> tuple[str, bool]:
    """Yanıt → modele giden metin. 2xx değilse hata. JSON düzenlenir; ikili içerik yalnızca türü ve boyutuyla."""
    error = not HTTPStatus.OK <= status < HTTPStatus.MULTIPLE_CHOICES
    head = f"HTTP {status}" if error else ""
    ctype = (content_type or "").split(";")[0].strip().lower()
    if "json" in ctype or (not ctype and body[:1] in (b"{", b"[")):
        try:
            text = json.dumps(json.loads(body.decode("utf-8", "replace")), ensure_ascii=False, indent=1)
        except json.JSONDecodeError:
            text = body.decode("utf-8", "replace")
    elif ctype.startswith("text/") or ctype in ("application/xml", "") and body.isascii():
        text = body.decode("utf-8", "replace")
    else:
        text = f"[ikili yanıt: {ctype or 'bilinmeyen tür'}, {len(body)} bayt]"
    text = text.strip() or ("[boş yanıt]" if not error else "")
    out = f"{head}\n{text}".strip() if head else text
    if len(out) > max_chars:
        out = out[:max_chars] + "\n…[kısaltıldı]"
    return out, error


# --- saklama ve köprü ------------------------------------------------------------------------------------------

def to_row(op: Operation) -> dict[str, Any]:
    return {"name": op.name, "method": op.method, "path": op.path, "description": op.description,
            "params": [{"name": p.name, "in": p.location, "required": p.required, "schema": p.schema,
                        "description": p.description, **({"example": p.example} if p.example is not None else {})}
                       for p in op.params],
            "body": op.body, "body_required": op.body_required, "kind": op.kind}


def from_row(row: dict[str, Any]) -> Operation:
    return Operation(row["name"], row["method"], row["path"], row["description"],
                     tuple(Param(p["name"], p["in"], bool(p.get("required")), p.get("schema") or {"type": "string"},
                                 p.get("description") or "", p.get("example")) for p in row.get("params") or ()),
                     row.get("body"), bool(row.get("body_required")), OperationKind(row["kind"]))


def mcp_tool(op: Operation) -> dict[str, Any]:
    """MCP `tools/list` biçimi; ipuçları sınıftan (okuma → readOnlyHint, yıkıcı → destructiveHint)."""
    return {"name": op.name, "description": op.description, "inputSchema": op.input_schema(),
            "annotations": {"title": f"{op.method.upper()} {op.path}"[:120],
                            "readOnlyHint": op.kind == OperationKind.READ,
                            "destructiveHint": op.kind == OperationKind.DESTRUCTIVE}}


def bridge_token(secret: str, tenant_id: object, connection_id: object) -> str:
    """LiteLLM'in köprüye bağlantı başına taşıdığı belirteç: köprü ortak sırla yeniden hesaplayıp karşılaştırır
    (başka kurumun bağlantısı tahmin edilemez)."""
    return hmac.new(secret.encode(), f"{tenant_id}:{connection_id}".encode(), hashlib.sha256).hexdigest()
