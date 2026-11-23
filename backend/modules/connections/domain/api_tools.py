"""REST API → araç (ADR-051): OpenAPI / Swagger ya da elle tanımlanan uçları ajan aracına çevirir — saf, portal ve
köprü (api-bridge) ortak.

- Her işlem bir araç: ad `operationId` ya da `yöntem_yol`; açıklama özet + açıklama; girdi şeması yol / sorgu
  parametreleri ve (varsa) istek gövdesi `body`.
- Sınıf yöntemden: GET/HEAD okuma, POST/PUT/PATCH yazma, DELETE yıkıcı (açılamaz, ADR-040). Yönetici yalnızca
  **daraltabilir** (okuma → yazma → yıkıcı); genişletemez.
- Spec'teki sunucu adresi kullanılmaz: istek yalnızca kurumun girdiği temel adrese gider (öneri olarak döner).
- `$ref` yalnızca belge içi (`#/…`), derinlik ve boyut sınırlı; döngü kırılır.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Any
from urllib.parse import quote

from hisar_core.errors import AppError
from modules.connections.contract import OperationKind
from modules.connections.domain.json_shapes import is_array, is_object

METHODS = ("get", "head", "post", "put", "patch", "delete")
KINDS = tuple(OperationKind)          # daraltma sırası
SPEC_MAX_BYTES = 2_000_000
OPERATIONS_MAX = 500                 # ayrıştırmada; kayıtta kısıt (api_operations_per_connection)
DESCRIPTION_MIN = 40                 # docs/07: uç yolu modele bir şey söylemez
DESCRIPTION_MAX = 1000
SCHEMA_MAX_BYTES = 20_000            # tek aracın girdi şeması (modele giden)
PATH_MAX = 300                       # uç yolu (sorgusuz)
REF_DEPTH = 6                        # iç içe $ref zinciri
STRUCTURE_DEPTH = 30
PARAM_LOCATIONS = ("path", "query")
_NAME = re.compile(r"[^A-Za-z0-9_]+")
_PATH_PARAM = re.compile(r"\{([^{}/]+)\}")


@dataclass(frozen=True)
class Param:
    name: str
    location: str                    # path | query
    required: bool
    schema: dict[str, Any]
    description: str = ""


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
            props[p.name] = {**p.schema, **({"description": p.description[:300]} if p.description else {})}
            if p.required:
                required.append(p.name)
        if self.body is not None:
            props[self.body_key] = {**self.body, "description": (self.body.get("description") or
                                                                 "İstek gövdesi (JSON)")[:300]}
            if self.body_required:
                required.append(self.body_key)
        return {"type": "object", "properties": props, **({"required": required} if required else {})}


@dataclass
class ParseResult:
    operations: list[Operation] = field(default_factory=list[Operation])
    warnings: list[str] = field(default_factory=list[str])
    title: str | None = None
    version: str | None = None
    servers: list[str] = field(default_factory=list[str])  # öneri: kurum temel adresi girer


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


# --- spec ayrıştırma -------------------------------------------------------------------------------------------

def check_document(doc: object) -> dict[str, Any]:
    """Okunmuş belge (JSON / YAML okuma adaptörde: `adapters/openapi_reader.py`) OpenAPI 3.x ya da Swagger 2.0 mı."""
    if not is_object(doc) or not is_object(doc.get("paths")):
        raise AppError("api_spec_invalid", 422, "OpenAPI / Swagger belgesi değil (paths yok)")
    if not (str(doc.get("openapi", "")).startswith("3") or str(doc.get("swagger", "")) == "2.0"):
        raise AppError("api_spec_invalid", 422, "Yalnızca OpenAPI 3.x ve Swagger 2.0 desteklenir")
    return doc


class _Refs:
    def __init__(self, doc: dict[str, Any]) -> None:
        self._doc, self.broken = doc, 0

    def resolve(self, node: Any, depth: int = 0, seen: frozenset[str] = frozenset()) -> Any:
        """JSON değeri (`$ref`'leri çözülmüş). `depth`: yapı derinliği (STRUCTURE_DEPTH); `seen`: izlenen `$ref`
        zinciri (döngü ve REF_DEPTH)."""
        if depth > STRUCTURE_DEPTH:
            return {}
        if is_object(node):
            ref = node.get("$ref")
            if isinstance(ref, str):
                if not ref.startswith("#/") or ref in seen or len(seen) >= REF_DEPTH:
                    self.broken += 1
                    return {}
                target = self._doc
                for part in ref[2:].split("/"):
                    part = part.replace("~1", "/").replace("~0", "~")
                    target = target.get(part) if is_object(target) else None
                if target is None:
                    self.broken += 1
                    return {}
                return self.resolve(target, depth + 1, seen | {ref})
            return {k: self.resolve(v, depth + 1, seen) for k, v in node.items()
                    if k not in ("example", "examples", "xml", "externalDocs")}
        if is_array(node):
            return [self.resolve(v, depth + 1, seen) for v in node[:100]]
        return node


def _schema_of(param: dict[str, Any]) -> dict[str, Any]:
    """OpenAPI 3 `schema` ya da Swagger 2 düz tür alanları."""
    if is_object(param.get("schema")):
        return param["schema"]
    return {k: param[k] for k in ("type", "format", "enum", "items", "default", "minimum", "maximum") if k in param}


def parse_spec(document: object) -> ParseResult:
    doc = check_document(document)
    refs = _Refs(doc)
    info: dict[str, Any] = doc.get("info") or {}
    out = ParseResult(title=str(info.get("title") or "")[:120] or None,
                      version=str(info.get("version") or "")[:40] or None)
    out.servers += _servers(doc)
    names: set[str] = set()
    skipped = {"header": 0, "form": 0}
    for path, item in doc["paths"].items():
        if not is_object(item) or not isinstance(path, str):
            continue
        shared = [refs.resolve(p) for p in item.get("parameters") or ()]
        for method in METHODS:
            op = item.get(method)
            if not is_object(op):
                continue
            if len(out.operations) >= OPERATIONS_MAX:
                out.warnings.append(f"İlk {OPERATIONS_MAX} işlem alındı; spec daha büyük")
                break
            out.operations.append(_operation(refs, out, names, skipped, path, method, op, shared))
    if skipped["header"]:
        out.warnings.append(f"{skipped['header']} başlık parametresi atlandı (kimlik dışı başlık desteklenmiyor)")
    if skipped["form"]:
        out.warnings.append(f"{skipped['form']} JSON olmayan gövde (form, dosya) atlandı")
    if refs.broken:
        out.warnings.append(f"{refs.broken} çözülemeyen ya da dış $ref boş şemaya indirildi")
    if not out.operations:
        raise AppError("api_spec_invalid", 422, "Spec'te işlem bulunamadı")
    return out


def _servers(doc: dict[str, Any]) -> list[str]:
    if doc.get("swagger") == "2.0":
        host, base = doc.get("host"), doc.get("basePath") or ""
        return [f"{(doc.get('schemes') or ['https'])[0]}://{host}{base}"] if host else []
    return [str(s.get("url")) for s in doc.get("servers") or () if is_object(s) and s.get("url")]


def _params(refs: _Refs, skipped: dict[str, int], op: dict[str, Any],
            shared: list[Any]) -> tuple[list[Param], Any, bool]:
    """Bildirilen parametreler (yol düzeyi + işlem düzeyi) ve Swagger 2 gövdesi; başlık / form sayılır."""
    params: list[Param] = []
    body, body_required = None, False
    declared = {(p.get("name"), p.get("in")): p for p in shared if is_object(p)}
    declared |= {(p.get("name"), p.get("in")): p
                 for p in (refs.resolve(x) for x in op.get("parameters") or ()) if is_object(p)}
    for (pname, loc), p in declared.items():
        if not isinstance(pname, str):
            continue
        if loc in PARAM_LOCATIONS:
            params.append(Param(pname, loc, bool(p.get("required")) or loc == "path",
                                refs.resolve(_schema_of(p)) or {"type": "string"},
                                str(p.get("description") or "")))
        elif loc == "body":                                 # Swagger 2
            body, body_required = refs.resolve(p.get("schema") or {}), bool(p.get("required"))
        elif loc == "header":
            skipped["header"] += 1
        elif loc == "formData":
            skipped["form"] += 1
    return params, body, body_required


def _request_body(refs: _Refs, skipped: dict[str, int], op: dict[str, Any],
                  swagger_body: tuple[Any, bool]) -> tuple[Any, bool]:
    """OpenAPI 3 `requestBody`: JSON gövde varsa onu alır; JSON olmayan içerik sayılır."""
    request = refs.resolve(op.get("requestBody") or {})
    content = request.get("content") if is_object(request) else None
    if is_object(content):
        media = content.get("application/json") or next(
            (v for k, v in content.items() if "json" in k), None)
        if is_object(media):
            return media.get("schema") or {"type": "object"}, bool(request.get("required"))
        if content:
            skipped["form"] += 1
    return swagger_body


def _unique_name(names: set[str], method: str, path: str, op: dict[str, Any]) -> str:
    base_name = tool_name(str(op.get("operationId") or f"{method}_{path}"))
    name, n = base_name, 2
    while name in names:
        name, n = f"{base_name[:60]}_{n}", n + 1
    names.add(name)
    return name


def _operation(refs: _Refs, out: ParseResult, names: set[str], skipped: dict[str, int], path: str, method: str,
               op: dict[str, Any], shared: list[Any]) -> Operation:
    params, body, body_required = _params(refs, skipped, op, shared)
    body, body_required = _request_body(refs, skipped, op, (body, body_required))
    for missing in set(_PATH_PARAM.findall(path)) - {p.name for p in params if p.location == "path"}:
        params.append(Param(missing, "path", True, {"type": "string"}))
    name = _unique_name(names, method, path, op)
    description = " — ".join(x for x in (str(op.get("summary") or "").strip(),
                                          str(op.get("description") or "").strip()) if x)
    description = " ".join(description.split())[:DESCRIPTION_MAX] or f"{method.upper()} {path}"
    operation = Operation(name, method, path, description, tuple(params), body, body_required,
                          default_kind(method))
    if len(json.dumps(operation.input_schema())) > SCHEMA_MAX_BYTES:
        out.warnings.append(f"{name}: girdi şeması çok büyük, gövde serbest nesneye indirildi")
        operation = Operation(name, method, path, description, tuple(params),
                              {"type": "object"} if body is not None else None, body_required,
                              default_kind(method))
    if len(description) < DESCRIPTION_MIN:
        out.warnings.append(f"{name}: açıklama kısa; model aracı doğru seçemeyebilir")
    return operation


# --- elle uç ---------------------------------------------------------------------------------------------------

def manual_operation(raw: dict[str, Any]) -> Operation:
    """Formdan uç: yöntem, yol, ad, açıklama (≥ 40), parametreler [{name, in, type, required, description}],
    gövde (isteğe bağlı JSON şeması ya da serbest nesne)."""
    method = str(raw.get("method") or "").lower()
    if method not in METHODS:
        raise AppError("api_spec_invalid", 422, f"Yöntem: {', '.join(m.upper() for m in METHODS)}")
    path = str(raw.get("path") or "").strip()
    if not path.startswith("/") or len(path) > PATH_MAX or any(c in path for c in "?# \\"):
        raise AppError("api_spec_invalid", 422, f"Yol / ile başlamalı; sorgu ve boşluk içermemeli (≤ {PATH_MAX})")
    description = " ".join(str(raw.get("description") or "").split())
    if not DESCRIPTION_MIN <= len(description) <= DESCRIPTION_MAX:
        raise AppError("api_spec_invalid", 422,
                       f"Açıklama {DESCRIPTION_MIN}–{DESCRIPTION_MAX} karakter: model aracı açıklamadan seçer")
    params: list[Param] = []
    for p in raw.get("params") or ():
        pname, loc = str(p.get("name") or "").strip(), p.get("in")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.\-]{0,63}", pname) or loc not in PARAM_LOCATIONS:
            raise AppError("api_spec_invalid", 422, f"Parametre adı ya da yeri geçersiz: {pname[:40]}")
        ptype = p.get("type") or "string"
        if ptype not in ("string", "integer", "number", "boolean"):
            raise AppError("api_spec_invalid", 422, "Parametre türü: string, integer, number, boolean")
        params.append(Param(pname, loc, bool(p.get("required")) or loc == "path", {"type": ptype},
                            str(p.get("description") or "")[:300]))
    missing = set(_PATH_PARAM.findall(path)) - {p.name for p in params if p.location == "path"}
    if missing:
        raise AppError("api_spec_invalid", 422, f"Yoldaki parametre tanımlı değil: {', '.join(sorted(missing))}")
    if len({(p.name, p.location) for p in params}) != len(params):
        raise AppError("api_spec_invalid", 422, "Aynı parametre iki kez")
    body = raw.get("body")
    if body is not None and not is_object(body):
        raise AppError("api_spec_invalid", 422, "Gövde şeması JSON nesnesi olmalı")
    if body is not None and len(json.dumps(body)) > SCHEMA_MAX_BYTES:
        raise AppError("api_spec_invalid", 422, "Gövde şeması çok büyük")
    name = tool_name(str(raw.get("name") or f"{method}_{path}"))
    return Operation(name, method, path, description, tuple(params), body, bool(raw.get("body_required")),
                     narrowed(method, raw.get("kind")))


# --- çağrı -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Request:
    method: str
    url: str
    query: list[tuple[str, str]]
    json: object | None


def build_request(op: Operation, args: dict[str, Any], base_url: str) -> Request:
    """Modelin argümanlarından istek. Yalnızca şemadaki parametreler; yol parametreleri tek parça olarak kodlanır
    (`../` ile yol kaçışı yok); adres her zaman kurumun temel adresi + işlemin yolu."""
    if not is_object(args):
        raise AppError("api_call_invalid", 422, "Argüman nesne olmalı")
    path = op.path
    query: list[tuple[str, str]] = []
    for p in op.params:
        value = args.get(p.name)
        if value is None or value == "":
            if p.required:
                raise AppError("api_call_invalid", 422, f"Eksik parametre: {p.name}")
            continue
        if p.location == "path":
            path = path.replace("{" + p.name + "}", quote(_scalar(value), safe=""))
        else:
            values = value if is_array(value) else [value]
            query += [(p.name, _scalar(v)) for v in values[:50]]
    body = args.get(op.body_key) if op.body is not None else None
    if op.body_required and body is None:
        raise AppError("api_call_invalid", 422, f"Eksik gövde: {op.body_key}")
    return Request(op.method.upper(), base_url.rstrip("/") + path, query, body)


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
                        "description": p.description} for p in op.params],
            "body": op.body, "body_required": op.body_required, "kind": op.kind}


def from_row(row: dict[str, Any]) -> Operation:
    return Operation(row["name"], row["method"], row["path"], row["description"],
                     tuple(Param(p["name"], p["in"], bool(p.get("required")), p.get("schema") or {"type": "string"},
                                 p.get("description") or "") for p in row.get("params") or ()),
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
