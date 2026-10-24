"""ADR-051: REST API → araç dönüşümü (saf)."""
import json

import pytest

from hisar_core.errors import AppError
from modules.connections.adapters.openapi_reader import parse_spec_text
from modules.connections.domain.api_tools import (
    build_request,
    default_kind,
    manual_operation,
    narrowed,
    render_response,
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
    req = build_request(op, {"personel_no": "../../admin", "yil": 2026, "fazla": "yok"},
                        "https://ik.firma.com.tr/api/v1/")
    assert req.url == "https://ik.firma.com.tr/api/v1/izinler/..%2F..%2Fadmin"         # kaçış yok
    assert req.query == [("yil", "2026")] and req.method == "GET" and req.json is None
    with pytest.raises(AppError):
        build_request(op, {}, "https://x.com")
    post = next(o for o in parse_spec_text(json.dumps(OPENAPI)).operations if o.method == "post")
    assert build_request(post, {"body": {"gun": 3}}, "https://x.com").json == {"gun": 3}


def test_render_response():
    text, err = render_response(200, "application/json; charset=utf-8", '{"kalan": 14, "ad": "Ayşe"}'.encode())
    assert not err and '"kalan": 14' in text and "Ayşe" in text
    text, err = render_response(404, "text/plain", b"yok")
    assert err and text.startswith("HTTP 404")
    assert render_response(200, "image/png", b"\x89PNG")[0].startswith("[ikili yanıt")
    assert render_response(200, "text/plain", b"a" * 9000, 100)[0].endswith("[kısaltıldı]")
