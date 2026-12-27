"""ADR-051: REST API → araç dönüşümü (saf)."""
import json

import pytest

from hisar_core.errors import AppError
from modules.connections.adapters.openapi_reader import parse_spec_text
from modules.connections.domain.api_tools import (
    Operation,
    build_request,
    default_kind,
    from_row,
    manual_operation,
    mcp_tool,
    narrowed,
    render_response,
    to_row,
)

OPENAPI = {
    "openapi": "3.0.3", "info": {"title": "İK API", "version": "1.2"},
    "servers": [{"url": "https://ik.firma.com.tr/api/v1"}],
    "paths": {
        "/izinler/{personel_no}": {
            "parameters": [{"name": "personel_no", "in": "path", "required": True, "schema": {"type": "string"}}],
            "get": {"operationId": "izinBakiyesi", "summary": "Personelin kalan yıllık izin gününü getirir",
                    "description": "Personel numarasıyla sorgulanır.",
                    "parameters": [{"name": "yil", "in": "query", "schema": {"type": "integer"}},
                                   {"name": "X-Iz", "in": "header", "schema": {"type": "string"}}]},
            "delete": {"operationId": "izinSil", "summary": "Kaydı siler"},
        },
        "/talepler": {
            "post": {"operationId": "talep-olustur", "summary": "İzin talebi oluşturur (onay gerekir, gün sayısıyla)",
                     "requestBody": {"required": True, "content": {"application/json": {
                         "schema": {"$ref": "#/components/schemas/Talep"}}}}},
        },
    },
    "components": {"schemas": {
        "Talep": {"type": "object", "required": ["gun"], "properties": {
            "gun": {"type": "integer"}, "yonetici": {"$ref": "#/components/schemas/Kisi"}}},
        "Kisi": {"type": "object", "properties": {"ust": {"$ref": "#/components/schemas/Kisi"}}},
    }},
}


def test_openapi3_operations_schema_kind_and_warnings():
    r = parse_spec_text(json.dumps(OPENAPI))
    assert (r.title, r.version, r.servers) == ("İK API", "1.2", ["https://ik.firma.com.tr/api/v1"])
    ops = {o.name: o for o in r.operations}
    assert set(ops) == {"izinBakiyesi", "izinSil", "talep_olustur"}
    get = ops["izinBakiyesi"]
    assert get.kind == "read" and ops["izinSil"].kind == "destructive" and ops["talep_olustur"].kind == "write"
    schema = get.input_schema()
    assert schema["required"] == ["personel_no"] and schema["properties"]["yil"]["type"] == "integer"
    assert "X-Iz" not in schema["properties"]                                      # başlık atlandı
    body = ops["talep_olustur"].input_schema()["properties"]["body"]
    assert body["required"] == ["gun"] and ops["talep_olustur"].input_schema()["required"] == ["body"]
    assert body["properties"]["yonetici"]["properties"]["ust"] == {}               # döngü kırıldı
    assert any("başlık" in w for w in r.warnings) and any("izinSil" in w and "kısa" in w for w in r.warnings)


def test_swagger2_body_and_duplicate_names_and_yaml():
    spec = """
swagger: "2.0"
info: {title: Eski, version: "0.9"}
host: eski.firma.com
basePath: /v2
paths:
  /a:
    get: {operationId: liste, summary: x}
    post:
      operationId: liste
      parameters:
        - {name: veri, in: body, required: true, schema: {$ref: "#/definitions/V"}}
definitions:
  V: {type: object, properties: {ad: {type: string}}}
"""
    r = parse_spec_text(spec)
    assert r.servers == ["https://eski.firma.com/v2"]
    assert [o.name for o in r.operations] == ["liste", "liste_2"]
    assert r.operations[1].body == {"type": "object", "properties": {"ad": {"type": "string"}}}


@pytest.mark.parametrize("text", ["{bozuk", '{"openapi": "3.0.0"}', '{"swagger": "1.2", "paths": {}}',
                                  '{"openapi": "3.0.0", "paths": {}}'])
def test_invalid_specs(text):
    with pytest.raises(AppError) as e:
        parse_spec_text(text)
    assert e.value.code == "api_spec_invalid"


def test_manual_operation_and_narrowing():
    op = manual_operation({"method": "get", "path": "/stok/{kod}", "name": "stok sorgu",
                           "description": "Ürün koduna göre depodaki güncel stok miktarını ve rezervleri getirir.",
                           "params": [{"name": "kod", "in": "path"}, {"name": "depo", "in": "query",
                                                                       "type": "integer"}]})
    assert op.name == "stok_sorgu" and op.kind == "read"
    assert op.input_schema()["properties"]["depo"] == {"type": "integer"}
    assert manual_operation({"method": "get", "path": "/x", "description": "a" * 40, "kind": "write"}).kind == "write"
    for bad in ({"method": "get", "path": "/x", "description": "kısa"},
                {"method": "get", "path": "/x/{y}", "description": "a" * 40},
                {"method": "post", "path": "/x", "description": "a" * 40, "kind": "read"},       # genişletme yok
                {"method": "get", "path": "x?a=1", "description": "a" * 40}):
        with pytest.raises(AppError):
            manual_operation(bad)
    assert default_kind("HEAD") == "read" and narrowed("delete", None) == "destructive"


def test_build_request_encodes_path_and_keeps_base():
    op = parse_spec_text(json.dumps(OPENAPI)).operations[0]
    req = build_request(op, {"personel_no": "a/b c?d", "yil": 2026, "fazla": "yok"},
                        "https://ik.firma.com.tr/api/v1/")
    assert req.url == "https://ik.firma.com.tr/api/v1/izinler/a%2Fb%20c%3Fd"
    assert req.query == [("yil", "2026")] and req.method == "GET" and req.json is None
    with pytest.raises(AppError):
        build_request(op, {}, "https://x.com")
    post = next(o for o in parse_spec_text(json.dumps(OPENAPI)).operations if o.method == "post")
    assert build_request(post, {"body": {"gun": 3}}, "https://x.com").json == {"gun": 3}


ESCAPES = ("..", ".", "../admin", "a/../../b", "%2e%2e", "%2E%2E%2fadmin", "%252e%252e", "..\\admin", "..;x=1/admin",
           "a\nb")


@pytest.mark.parametrize("value", ESCAPES)
def test_dot_segments_are_refused(value):
    """G-T7: `.` / `..` (kodlanmışı dahil) uç yolunda, spec'te ve yol parametresinde reddedilir."""
    op = manual_operation({"method": "get", "path": "/izin/{no}", "description": "a" * 40,
                           "params": [{"name": "no", "in": "path"}]})
    with pytest.raises(AppError) as e:
        build_request(op, {"no": value}, "https://ik.firma.com.tr/api/v1")
    assert (e.value.code, e.value.status) == ("api_call_invalid", 422)
    with pytest.raises(AppError) as e:
        manual_operation({"method": "get", "path": f"/izin/{value}", "description": "a" * 40})
    assert e.value.code == "api_spec_invalid"
    with pytest.raises(AppError) as e:
        parse_spec_text(json.dumps({**OPENAPI, "paths": {f"/izin/{value}": {"get": {"summary": "x"}}}}))
    assert e.value.code == "api_spec_invalid"                                      # tek yol da bozuksa işlem kalmaz


def test_a_bad_path_drops_only_itself():
    bad = {"/../admin": "/../admin", "goreli": "goreli", "/" + "u" * 300: "/uuu", "/a\nb": "/a b"}
    spec = {**OPENAPI, "paths": {**{p: {"get": {"operationId": "izinBakiyesi"}} for p in bad}, **OPENAPI["paths"]}}
    r = parse_spec_text(json.dumps(spec))
    assert [o.name for o in r.operations] == ["izinBakiyesi", "izinSil", "talep_olustur"]   # ad boşa harcanmaz
    for shown in bad.values():
        assert any("atlandı" in w and shown in w for w in r.warnings), shown
    assert all(len(w) < 400 and w.isprintable() for w in r.warnings)
    many = {f"/../{i}": {"get": {}, "post": {}} for i in range(60)}
    r = parse_spec_text(json.dumps({**OPENAPI, "paths": {**many, **OPENAPI["paths"]}}))
    assert len(r.warnings) < 20 and any("50 yol daha" in w for w in r.warnings)


def test_body_schema_that_is_not_an_object_becomes_a_free_object():
    spec = {**OPENAPI, "paths": {"/a": {"post": {"summary": "x", "requestBody": {
        "content": {"application/json": {"schema": True}}}}}}}
    assert parse_spec_text(json.dumps(spec)).operations[0].body == {"type": "object"}


def test_final_url_stays_under_the_base():
    # Bu denetimden önce kaydedilmiş uç: yol satırdan gelir, tanım denetiminden geçmemiş olabilir
    for path in ("/../admin", "/%2e%2e/admin", "/x/../../admin"):
        with pytest.raises(AppError) as e:
            build_request(Operation("eski", "get", path, "a" * 40), {}, "https://ik.firma.com.tr/api/v1")
        assert e.value.code == "api_call_invalid"
    op = manual_operation({"method": "get", "path": "/a.b/..c/{v}", "description": "a" * 40,
                           "params": [{"name": "v", "in": "path"}]})                    # nokta içeren ad serbest
    assert build_request(op, {"v": "1.2"}, "https://x.com/api").url == "https://x.com/api/a.b/..c/1.2"


def test_list_query_parameter():
    """A-T7: liste yalnızca sorguda, en çok 50 değer; fazlası kesilmez."""
    op = manual_operation({"method": "get", "path": "/stok", "description": "a" * 40, "params": [
        {"name": "kod", "in": "query", "type": "array", "items": "integer"}]})
    assert op.params[0].schema == {"type": "array", "items": {"type": "integer"}}
    assert op.input_schema()["properties"]["kod"] == {"type": "array", "items": {"type": "integer"}, "maxItems": 50}
    assert build_request(op, {"kod": [1, 2]}, "https://x.com").query == [("kod", "1"), ("kod", "2")]
    assert build_request(op, {"kod": []}, "https://x.com").query == []
    assert len(build_request(op, {"kod": list(range(50))}, "https://x.com").query) == 50
    with pytest.raises(AppError) as e:
        build_request(op, {"kod": list(range(51))}, "https://x.com")
    assert e.value.code == "api_call_invalid"
    for bad in ({"name": "kod", "in": "path", "type": "array"},
                {"name": "kod", "in": "query", "type": "array", "items": "object"},
                {"name": "kod", "in": "query", "type": None}):                            # korunacak şema yok
        with pytest.raises(AppError) as e:
            manual_operation({"method": "get", "path": "/stok", "description": "a" * 40, "params": [bad]})
        assert e.value.code == "api_spec_invalid"


def test_example_stays_out_of_the_tool_schema():
    def op(example, kind="string", **more):
        return manual_operation({"method": "get", "path": "/stok", "description": "a" * 40, "params": [
            {"name": "kod", "in": "query", "type": kind, "example": example, **more}]})
    plain, with_example = op(None), op("GIZLI-ORNEK")
    assert with_example.params[0].example == "GIZLI-ORNEK" and from_row(to_row(with_example)) == with_example
    assert "example" not in to_row(plain)["params"][0]
    assert mcp_tool(with_example) == mcp_tool(plain)                                        # A-T5
    assert op(5, "integer").params[0].example == 5 and op(1.5, "number").params[0].example == 1.5
    assert op(7, "array", items="integer").params[0].example == 7
    for example, kind in (("GIZLI", "integer"), (True, "integer"), (5, "string"), ("x" * 201, "string"),
                          (float("inf"), "number"), ({"GIZLI": 1}, "string")):
        with pytest.raises(AppError) as e:
            op(example, kind)
        assert e.value.code == "api_spec_invalid" and "GIZLI" not in e.value.message


def test_manual_body_drops_samples_keeps_real_fields():
    body = {"type": "object", "example": {"tc": "1"}, "default": {}, "properties": {
        "example": {"type": "string", "example": "GIZLI"}, "default": {"type": "integer", "default": 3},
        "liste": {"type": "array", "items": {"type": "object", "examples": ["GIZLI"], "properties": {
            "ad": {"type": "string", "enum": ["a", "b"], "example": "GIZLI"}}}}}}
    op = manual_operation({"method": "post", "path": "/t", "description": "a" * 40, "body": body})
    assert op.body == {"type": "object", "properties": {
        "example": {"type": "string"}, "default": {"type": "integer"},
        "liste": {"type": "array", "items": {"type": "object", "properties": {
            "ad": {"type": "string", "enum": ["a", "b"]}}}}}}
    deep: dict = {}
    for _ in range(60):
        deep = {"items": deep}
    big = {"type": "object", "properties": {f"alan_{i}": {"type": "string"} for i in range(900)}}
    for bad in (deep, big):
        with pytest.raises(AppError) as e:
            manual_operation({"method": "post", "path": "/t", "description": "a" * 40, "body": bad})
        assert e.value.code == "api_spec_invalid"


def test_render_response():
    text, err = render_response(200, "application/json; charset=utf-8", '{"kalan": 14, "ad": "Ayşe"}'.encode())
    assert not err and '"kalan": 14' in text and "Ayşe" in text
    text, err = render_response(404, "text/plain", b"yok")
    assert err and text.startswith("HTTP 404")
    assert render_response(200, "image/png", b"\x89PNG")[0].startswith("[ikili yanıt")
    assert render_response(200, "text/plain", b"a" * 9000, 100)[0].endswith("[kısaltıldı]")
