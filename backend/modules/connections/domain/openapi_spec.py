"""OpenAPI 3.x / Swagger 2.0 belgesi → işlemler (ADR-051): saf ayrıştırma. Okuma (JSON / YAML) adaptörde
(`adapters/openapi_reader.py`); işlem modeli ve araç dönüşümü `domain/api_tools.py`'de.

- Her işlem bir araç: ad `operationId` ya da `yöntem_yol`; açıklama özet + açıklama; girdi şeması yol / sorgu
  parametreleri ve (varsa) istek gövdesi `body`.
- Spec'teki sunucu adresi kullanılmaz: istek yalnızca kurumun girdiği temel adrese gider (öneri olarak döner).
- `$ref` yalnızca belge içi (`#/…`), derinlik ve boyut sınırlı; döngü kırılır.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, is_array, is_object
from modules.connections.domain.api_tools import (
    DESCRIPTION_MAX,
    DESCRIPTION_MIN,
    METHODS,
    PARAM_DESCRIPTION_MAX,
    PARAM_LOCATIONS,
    PATH_MAX,
    PATH_PARAM,
    SCHEMA_MAX_BYTES,
    Operation,
    Param,
    default_kind,
    tool_name,
    valid_path,
)

SPEC_MAX_BYTES = 2_000_000
BAD_PATHS_SHOWN = 10
OPERATIONS_MAX = 500                 # ayrıştırmada; kayıtta kısıt (api_operations_per_connection)
REF_DEPTH = 6                        # iç içe $ref zinciri
STRUCTURE_DEPTH = 30


@dataclass
class ParseResult:
    operations: list[Operation] = field(default_factory=list[Operation])
    warnings: list[str] = field(default_factory=list[str])
    title: str | None = None
    version: str | None = None
    servers: list[str] = field(default_factory=list[str])  # öneri: kurum temel adresi girer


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
    bad_paths: list[str] = []
    for path, item in doc["paths"].items():
        if not is_object(item) or not isinstance(path, str):
            continue
        if not valid_path(path):                            # yalnızca bu yol atlanır, belgenin kalanı alınır
            if any(is_object(item.get(m)) for m in METHODS):
                bad_paths.append(path)
            continue
        shared = [refs.resolve(p) for p in as_array(item.get("parameters"))]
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
    out.warnings[:0] = _bad_path_warnings(bad_paths)
    if not out.operations:
        raise AppError("api_spec_invalid", 422, "; ".join(["Spec'te işlem bulunamadı", *out.warnings[:1]]))
    return out


def _bad_path_warnings(paths: list[str]) -> list[str]:
    out = [f"{''.join(c if c.isprintable() else ' ' for c in p[:80])}: yol geçersiz, atlandı (/ ile başlamalı, en çok "
           f"{PATH_MAX} karakter, . ya da .. parçası olamaz)" for p in paths[:BAD_PATHS_SHOWN]]
    if len(paths) > BAD_PATHS_SHOWN:
        out.append(f"{len(paths) - BAD_PATHS_SHOWN} yol daha geçersiz olduğu için atlandı")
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
                                str(p.get("description") or "")[:PARAM_DESCRIPTION_MAX]))
        elif loc == "body":                                 # Swagger 2
            schema = refs.resolve(p.get("schema") or {})
            body, body_required = schema if is_object(schema) else {"type": "object"}, bool(p.get("required"))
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
            schema = media.get("schema")
            return schema if is_object(schema) and schema else {"type": "object"}, bool(request.get("required"))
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
    for missing in set(PATH_PARAM.findall(path)) - {p.name for p in params if p.location == "path"}:
        params.append(Param(missing, "path", True, {"type": "string"}))
    name = _unique_name(names, method, path, op)
    description = " — ".join(x for x in (str(op.get("summary") or "").strip(),
                                          str(op.get("description") or "").strip()) if x)
    description = " ".join(description.split())[:DESCRIPTION_MAX].strip() or f"{method.upper()} {path}"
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
