"""docgen-service süreci (SM adım 6): uç-çağıran bağı ve iş belirteci (security koşul 5), şablon işleme (413, makro,
dış bağlantı, bozuk, parolalı, slaytlı, .potx; tek doğrulanmış nesne ve sha256, koşul 3), logo, nesne silme, çizim
(Hisar şablonu, kurum şablonu, başka kurumun kimliği 404, özet uyuşmazlığı, geçersiz yapı), zaman aşımı ve eş zamanlı
iş tavanı (koşul 7), loglama (koşul 9)."""
import asyncio
import base64
import hashlib
import io
import json
import logging
import threading
import time
from uuid import uuid4

import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from apps.docgen_service.config import DocgenSettings
from hisar_core.errors import AppError
from hisar_core.images import MAX_PIXELS
from modules.docgen.services.gate import WorkGate
from tests.modules.docgen.packages import (
    REL,
    build,
    default_template,
    members,
    potx,
    with_master_rel,
    with_slide,
    with_types,
)
from tests.modules.docgen.service_support import client, headers, world
from tests.modules.docgen.support import COLUMN, payload, slide

SECRET = "GIZLI-ICERIK-7f3a"


def deck_json(*slides, **fields) -> bytes:
    return json.dumps(payload(*(slides or (slide("cover"),)), **fields)).encode()


async def put_template(w, tenant, data, caller="portal-api", template_id=None):
    async with client(w) as c:
        return await c.put(f"/internal/templates/{template_id or uuid4()}", content=data,
                           headers=await headers(caller, tenant))


async def render(w, tenant, body, caller="agent-service"):
    async with client(w) as c:
        return await c.post("/internal/render", content=body, headers=await headers(caller, tenant))


# --- uç-çağıran bağı (koşul 5) -------------------------------------------------------------------------------------
async def test_calls_without_tokens_or_from_the_wrong_caller_are_rejected():
    w, tenant = world(), uuid4()
    template_id = uuid4()
    async with client(w) as c:
        none = await c.put(f"/internal/templates/{template_id}", content=default_template())
        portal = await headers("portal-api", tenant)
        no_job = await c.put(f"/internal/templates/{template_id}", content=default_template(),
                             headers={k: v for k, v in portal.items() if k == "x-hisar-service-token"})
        agent_on_templates = await c.put(f"/internal/templates/{template_id}", content=default_template(),
                                         headers=await headers("agent-service", tenant))
        portal_on_render = await c.post("/internal/render", content=deck_json(),
                                        headers=await headers("portal-api", tenant))
        foreign_signature = await c.put(f"/internal/templates/{template_id}", content=default_template(),
                                        headers=await headers("portal-api", tenant, signer="docgen-agent"))
        stranger = await c.post("/internal/render", content=deck_json(),
                                headers=await headers("agent-service", tenant, signer="yabanci"))
        runs = await c.post("/internal/render", content=deck_json(), headers=await headers("runs-worker", tenant))
    for r in (none, no_job, agent_on_templates, portal_on_render, foreign_signature, stranger):
        assert r.status_code == 401 and r.json()["error"]["code"] == "not_authenticated"
    assert runs.status_code == 200
    assert w.objects.objects == {}


async def test_tenant_comes_only_from_the_job_token():
    """Nesne anahtarı iş belirtecindeki kurumdan kurulur; başka kurumun nesnesi silinemez."""
    w, acme, other = world(), uuid4(), uuid4()
    template_id = uuid4()
    r = await put_template(w, acme, default_template(), template_id=template_id)
    assert r.status_code == 200 and r.json()["object_key"] == f"docgen/{acme}/{template_id}"
    async with client(w) as c:
        gone = await c.delete(f"/internal/objects/{template_id}", headers=await headers("portal-api", other))
    assert gone.status_code == 204 and f"docgen/{acme}/{template_id}" in w.objects.objects


# --- şablon işleme -------------------------------------------------------------------------------------------------
async def test_template_is_validated_stored_once_and_digest_matches():
    w, tenant = world(), uuid4()
    r = await put_template(w, tenant, default_template())
    body = r.json()
    stored = w.objects.objects[body["object_key"]]
    assert body["sha256"] == hashlib.sha256(stored).hexdigest() and body["size"] == len(stored)
    assert body["inventory"]["version"] == 1 and body["inventory"]["roles"]["title_only"] == 5
    assert w.objects.types[body["object_key"]].endswith("presentationml.presentation")


async def test_potx_is_stored_converted():
    w, tenant = world(), uuid4()
    raw = potx()
    body = (await put_template(w, tenant, raw)).json()
    stored = w.objects.objects[body["object_key"]]
    assert stored != raw and body["sha256"] == hashlib.sha256(stored).hexdigest()
    assert "template.main+xml" not in members(stored)["[Content_Types].xml"].decode()


@pytest.mark.parametrize(("data", "status", "code"), [
    (build(with_types(default_template(), main="application/vnd.ms-powerpoint.presentation.macroEnabled.main+xml")),
     422, "template_macro"),
    (build(with_types(default_template(), main="application/vnd.ms-powerpoint.template.macroEnabled.main+xml")),
     422, "template_macro"),
    (build(with_master_rel(members(default_template()), REL + "hyperlink", "https://ornek.test", external=True)),
     422, "template_external_link"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 1024, 422, "presentation_template_invalid"),     # parolalı
    (b"bozuk zip", 422, "presentation_template_invalid"),
    (with_slide(), 422, "template_has_slides"),
])
async def test_rejected_templates_are_not_stored(data, status, code):
    w = world()
    r = await put_template(w, uuid4(), data)
    assert (r.status_code, r.json()["error"]["code"]) == (status, code)
    assert w.objects.objects == {}


async def test_size_limits_answer_413():
    w = world(presentation_template_max_bytes=1000)
    r = await put_template(w, uuid4(), default_template())
    assert (r.status_code, r.json()["error"]["code"]) == (413, "template_too_large")
    bomb = world(presentation_template_unpacked_max_bytes=20_000)
    r = await put_template(bomb, uuid4(), default_template())
    assert (r.status_code, r.json()["error"]["code"]) == (413, "template_too_large")


async def test_body_cap_of_the_process(monkeypatch):
    from apps.docgen_service import main
    monkeypatch.setattr(main, "get_docgen_settings", lambda: DocgenSettings(docgen_max_body_bytes=4096))
    w = world()
    r = await put_template(w, uuid4(), default_template())
    assert (r.status_code, r.json()["error"]["code"]) == (413, "payload_too_large")


async def test_logo_store_and_delete():
    w, tenant = world(), uuid4()
    out = io.BytesIO()
    Image.new("RGB", (30, 10)).save(out, "JPEG")
    logo_id = uuid4()
    async with client(w) as c:
        h = await headers("portal-api", tenant)
        ok = await c.put(f"/internal/logos/{logo_id}", content=out.getvalue(), headers=h)
        svg = await c.put(f"/internal/logos/{uuid4()}", content=b"<svg/>", headers=h)
        key = ok.json()["object_key"]
        assert w.objects.objects[key].startswith(b"\x89PNG")
        deleted = await c.delete(f"/internal/objects/{logo_id}", headers=h)
        again = await c.delete(f"/internal/objects/{logo_id}", headers=h)
    assert key == f"docgen/{tenant}/{logo_id}"
    assert (svg.status_code, svg.json()["error"]["code"]) == (422, "logo_invalid")
    assert deleted.status_code == again.status_code == 204 and key not in w.objects.objects


# --- çizim ---------------------------------------------------------------------------------------------------------
async def test_render_with_hisar_template_when_tenant_has_none():
    w = world()
    r = await render(w, uuid4(), deck_json(slide("cover"), slide("chart")))
    body = r.json()
    prs = Presentation(io.BytesIO(base64.b64decode(body["content_b64"])))
    assert body["slide_count"] == len(prs.slides) == 2 and body["filename"] == "Sunum.pptx"


async def test_render_uses_the_tenants_default_and_named_template():
    w, tenant = world(), uuid4()
    narrow = build(members(default_template()))
    named = w.records.add(tenant, w.objects, narrow)
    w.records.add(tenant, w.objects, default_template(), default=True, logo=_png())
    by_default = await render(w, tenant, deck_json())
    by_id = await render(w, tenant, deck_json(template=str(named.id)))
    assert by_default.status_code == by_id.status_code == 200
    pictures = [s for s in Presentation(io.BytesIO(base64.b64decode(by_default.json()["content_b64"]))).slides[0]
                .shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert len(pictures) == 1                                       # varsayılan şablonun logosu


async def test_other_tenants_template_is_not_found():
    w, acme, other = world(), uuid4(), uuid4()
    record = w.records.add(acme, w.objects, default_template())
    r = await render(w, other, deck_json(template=str(record.id)))
    assert (r.status_code, r.json()["error"]["code"]) == (404, "presentation_template_not_found")
    missing = await render(w, acme, deck_json(template=str(uuid4())))
    assert missing.status_code == 404


async def test_digest_mismatch_is_refused():
    w, tenant = world(), uuid4()
    record = w.records.add(tenant, w.objects, default_template(), default=True)
    w.objects.objects[record.object_key] = build(members(default_template()))   # geçerli ama başka baytlar
    r = await render(w, tenant, deck_json())
    assert (r.status_code, r.json()["error"]["code"]) == (422, "presentation_template_invalid")


@pytest.mark.parametrize(("deck", "path"), [
    (payload({"layout": "title_bullets", "vars": {"title": "x", "bullets": "tek"}}), "slides[0].vars.bullets"),
    (payload(slide("chart", chart={**COLUMN, "categories": ["=1+1", "Ç2"]})), "slides[0].vars.chart.categories[0]"),
    (payload(*[slide("cover")] * 3), "slides"),
])
async def test_invalid_deck_is_a_deck_error_not_an_http_error_code(deck, path):
    w = world(presentation_slides_max=2)
    r = await render(w, uuid4(), json.dumps(deck).encode())
    assert r.status_code == 422 and r.json()["deck_error"]["path"] == path and "error" not in r.json()


async def test_preview_returns_html_for_agents_only():
    w, tenant = world(), uuid4()
    async with client(w) as c:
        ok = await c.post("/internal/preview", content=deck_json(), headers=await headers("runs-worker", tenant))
        portal = await c.post("/internal/preview", content=deck_json(), headers=await headers("portal-api", tenant))
    assert ok.json()["html"].startswith("<!DOCTYPE html>") and portal.status_code == 401


def test_pixel_cap_holds_in_the_process():
    Image.MAX_IMAGE_PIXELS = None
    world()
    assert Image.MAX_IMAGE_PIXELS == MAX_PIXELS


# --- zaman aşımı ve eş zamanlı iş tavanı (koşul 7) ----------------------------------------------------------------
class SlowDrawer:
    def __init__(self, seconds: float) -> None:
        self.seconds, self.running, self.peak = seconds, 0, 0
        self._lock = threading.Lock()

    def draw(self, template, plans, title, logo):
        with self._lock:
            self.running += 1
            self.peak = max(self.peak, self.running)
        time.sleep(self.seconds)
        with self._lock:
            self.running -= 1
        return b"pptx"

    def preview(self, template, plans, title):
        return ""


async def test_render_timeout_answers_504():
    w = world(presentation_render_timeout_s=1)
    slow = SlowDrawer(1.5)
    w.services.rendering._drawer = slow
    r = await render(w, uuid4(), deck_json())
    assert (r.status_code, r.json()["error"]["code"]) == (504, "docgen_timeout")


async def test_gate_caps_concurrency_even_after_timeouts():
    gate, slow = WorkGate(1), SlowDrawer(0.3)
    first = asyncio.create_task(gate.run(lambda: slow.draw(None, (), "", None), 0.1, "render"))
    with pytest.raises(AppError):
        await first                                          # süre doldu, iş arka planda sürüyor
    with pytest.raises(AppError) as caught:
        await gate.run(lambda: slow.draw(None, (), "", None), 0.1, "render")     # yer boşalmadı
    assert caught.value.code == "docgen_timeout"
    await asyncio.sleep(0.4)
    assert await gate.run(lambda: slow.draw(None, (), "", None), 1, "render") == b"pptx"
    assert slow.peak == 1


# --- loglama (koşul 9) --------------------------------------------------------------------------------------------
async def test_logs_carry_no_structure_text_or_library_messages(caplog):
    caplog.set_level(logging.DEBUG)
    w, tenant = world(), uuid4()
    await render(w, tenant, deck_json(slide("title_bullets", title=SECRET)))
    corrupt = default_template()[:4000] + SECRET.encode()
    r = await put_template(w, tenant, corrupt)
    assert r.status_code == 422
    text = "\n".join(f"{rec.getMessage()} {rec.__dict__}" for rec in caplog.records)
    assert SECRET not in text and SECRET not in r.text
    assert r.json()["error"]["message"] == "Şablon dosyası açılamıyor: bozuk ya da .pptx / .potx değil"
    assert "Bad" not in r.text and "zipfile" not in text.lower() and "lxml" not in text.lower()
    assert any(rec.getMessage() == "docgen.template_rejected" for rec in caplog.records)


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 20), (0, 90, 200)).save(out, "PNG")
    return out.getvalue()


async def test_previous_token_passes_during_rotation():
    """Döndürmede önceki belirteç de geçer (guard-service emsali); tanımsız önceki değer hiçbir çağrıyı geçirmez."""
    settings = DocgenSettings(docgen_token_portal="yeni-portal", docgen_token_portal_previous="eski-portal",
                              docgen_token_agent="yeni-agent", docgen_token_runs="yeni-runs")
    assert settings.service_tokens()["portal-api"] == ("yeni-portal", "eski-portal")
    assert settings.service_tokens()["agent-service"] == ("yeni-agent", None)
    w, tenant = world(), uuid4()
    w.app.state.service_tokens = settings.service_tokens()
    template_id = uuid4()
    async with client(w) as c:
        for token, status in (("eski-portal", 200), ("yeni-portal", 200), ("baska", 401), ("", 401)):
            h = {**await headers("portal-api", tenant), "x-hisar-service-token": token}
            r = await c.put(f"/internal/templates/{template_id}", content=default_template(), headers=h)
            assert r.status_code == status, token
