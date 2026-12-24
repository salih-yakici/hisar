"""Sunum şablonları HTTP sözleşmesi (SM adım 7, docs/03 › Sunum şablonları; denetmen teslim notu 9). Gerçek
`TemplatesService` sahte docgen kapsamıyla (`tests/contracts/docgen/fakes.py`); dosya işleme ya sahte `TemplateFiles`
ya da gerçek HTTP istemcisi → docgen-service uygulaması (ASGI). Mutlu yol, izinsiz üye 403, geçersiz girdi 422
(makrolu dosya docgen-service'ten), başka kurum 404, Content-Length 413, `Idempotency-Key`, `/auth/me`
`features.presentations`, docgen bağlı değilken 502."""
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from fastapi import Request

from apps.portal_api import dependencies as deps
from apps.portal_api.wiring import docgen as wiring
from apps.shared.config import PortalSettings
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.docgen.services.templates import TemplatesService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.docgen.fakes import DocgenStore, FakeTemplateFiles, fake_scope
from tests.contracts.platform.fakes import claims
from tests.modules.docgen.packages import PNG_1PX, build, default_template, with_types
from tests.modules.docgen.service_support import files as docgen_files
from tests.modules.docgen.service_support import world as docgen_world

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
LIMITS = {**DEFAULTS, Limit.PRESENTATION_TEMPLATES_PER_TENANT: 3}


def _use(client, files, limits=LIMITS) -> DocgenStore:
    store = DocgenStore()
    service = TemplatesService(fake_scope(store, limits), files)
    client._transport.app.dependency_overrides[wiring.get_templates_service] = lambda: service  # type: ignore[attr-defined]
    return store


@pytest.fixture
def templates(client):
    files = FakeTemplateFiles()
    return _use(client, files), files


async def _upload(client, data=None, filename="Kurum.pptx", **params):
    return await client.post("/presentation-templates", params=params,
                             files={"file": (filename, data or default_template(), PPTX)}, headers=CSRF)


async def test_upload_list_patch_logo_and_delete(client, idp, world, templates):
    store, files = templates
    await _setup(client, idp, world)
    r = await _upload(client, filename="Kurumsal Şablon.potx", is_default="true")
    assert r.status_code == 201, r.text
    made = r.json()
    assert made["name"] == "Kurumsal Şablon" and made["is_default"] and not made["has_logo"]
    assert {"object_key", "sha256", "inventory"}.isdisjoint(made)              # iç alanlar dışarı çıkmaz
    assert made["layouts"] == {"covered": 12, "total": 12, "missing": []}
    assert made["created_by"] == "u-acme@test"                                # yükleyenin e-postası
    named = (await _upload(client, filename="x.pptx", name="Satış")).json()
    listed = (await client.get("/presentation-templates")).json()
    assert [t["name"] for t in listed] == ["Kurumsal Şablon", "Satış"]
    r = await client.patch(f"/presentation-templates/{named['id']}", json={"name": "Satış 2026", "is_default": True},
                           headers=CSRF)
    assert r.json()["is_default"] and r.json()["name"] == "Satış 2026"
    assert not (await client.get(f"/presentation-templates/{made['id']}")).json()["is_default"]
    r = await client.patch(f"/presentation-templates/{named['id']}", json={"is_default": False}, headers=CSRF)
    assert not r.json()["is_default"]                                         # kurum Hisar şablonuna döner
    r = await client.put(f"/presentation-templates/{made['id']}/logo", files={"file": ("logo.png", PNG_1PX)},
                         headers=CSRF)
    assert r.status_code == 200 and r.json()["has_logo"]
    r = await client.delete(f"/presentation-templates/{made['id']}/logo", headers=CSRF)
    assert not r.json()["has_logo"]
    assert (await client.delete(f"/presentation-templates/{made['id']}", headers=CSRF)).status_code == 204
    assert [t["id"] for t in (await client.get("/presentation-templates")).json()] == [named["id"]]
    assert len(files.objects) == 1


async def test_idempotency_key_returns_the_first_template(client, idp, world, templates):
    await _setup(client, idp, world)
    key = {"Idempotency-Key": "sablon-0001"}
    first = await client.post("/presentation-templates", files={"file": ("a.pptx", default_template(), PPTX)},
                              headers={**CSRF, **key})
    again = await client.post("/presentation-templates", files={"file": ("a.pptx", default_template(), PPTX)},
                              headers={**CSRF, **key})
    assert first.status_code == again.status_code == 201 and first.json()["id"] == again.json()["id"]
    assert len((await client.get("/presentation-templates")).json()) == 1


async def test_layout_summary_and_uploader_come_from_the_row(client, idp, world, templates):
    """Yerleşim özeti envanterden (eksik rolün yerleşimleri katalog sırasıyla); kurumdan çıkmış yükleyen boş."""
    store, _ = templates
    await _setup(client, idp, world)
    made = (await _upload(client)).json()
    tenant, record = store.templates[UUID(made["id"])]
    store.templates[record.id] = (tenant, replace(record, created_by=uuid4(),
                                                  inventory={"roles": {"cover": 0, "section": 1, "title_body": 2}}))
    got = (await client.get(f"/presentation-templates/{made['id']}")).json()
    assert got["layouts"] == {"covered": 4, "total": 12, "missing": [
        "two_column", "comparison", "chart", "chart_text", "kpis", "table", "timeline", "highlight"]}
    assert got["created_by"] is None
    assert {"object_key", "sha256", "inventory"}.isdisjoint(got)


async def test_member_without_permission_gets_403(client, idp, world, templates):
    t = await _setup(client, idp, world)
    made = (await _upload(client)).json()
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for r in (await client.get("/presentation-templates"), await _upload(client),
              await client.delete(f"/presentation-templates/{made['id']}", headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


async def test_other_tenant_gets_404(client, idp, world, templates):
    await _setup(client, idp, world)
    made = (await _upload(client)).json()
    await _setup(client, idp, world, slug="globex")
    assert (await client.get("/presentation-templates")).json() == []         # yükleyen ve özet de görünmez
    url = f"/presentation-templates/{made['id']}"
    for r in (await client.get(url), await client.patch(url, json={"name": "x"}, headers=CSRF),
              await client.delete(url, headers=CSRF),
              await client.put(f"{url}/logo", files={"file": ("l.png", PNG_1PX)}, headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (404, "presentation_template_not_found")


async def test_invalid_input_422(client, idp, world, templates):
    await _setup(client, idp, world)
    made = (await _upload(client)).json()
    url = f"/presentation-templates/{made['id']}"
    for body in ({}, {"name": ""}, {"name": "x" * 121}, {"nme": "x"}):
        r = await client.patch(url, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
    r = await client.post("/presentation-templates", data={"x": "y"}, headers=CSRF)
    assert r.status_code == 422


async def test_macro_template_is_rejected_by_docgen_service(client, idp, world):
    """Gerçek yol: portal → HTTP istemcisi → docgen-service (izin listesi); hiçbir satır ve nesne kalmaz."""
    service = docgen_world()
    store = _use(client, docgen_files(service))
    await _setup(client, idp, world)
    macro = build(with_types(default_template(),
                             main="application/vnd.ms-powerpoint.presentation.macroEnabled.main+xml"))
    r = await _upload(client, macro, filename="makro.pptm")
    assert (r.status_code, r.json()["error"]["code"]) == (422, "template_macro")
    assert store.templates == {} and service.objects.objects == {}
    ok = await _upload(client)
    assert ok.status_code == 201 and len(service.objects.objects) == 1


async def test_content_length_over_the_tenant_limit_is_413_before_reading(client, idp, world):
    _use(client, FakeTemplateFiles(), {**LIMITS, Limit.PRESENTATION_TEMPLATE_MAX_BYTES: 1000,
                                       Limit.PRESENTATION_LOGO_MAX_BYTES: 100})
    await _setup(client, idp, world)
    r = await _upload(client)
    assert (r.status_code, r.json()["error"]["code"]) == (413, "template_too_large")
    _use(client, FakeTemplateFiles(), {**LIMITS, Limit.PRESENTATION_LOGO_MAX_BYTES: 10})
    made = (await _upload(client)).json()
    r = await client.put(f"/presentation-templates/{made['id']}/logo",
                         files={"file": ("l.png", PNG_1PX * 2000)}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "logo_invalid")


async def test_unconfigured_docgen_service_answers_502_only_for_file_work(client, idp, world):
    """Dosya istemcisi yalnızca yükleme, logo ve silmede kurulur: docgen bağlı değilken liste, tekil ve PATCH
    çalışır, dosya işi 502; izin denetimi önce (izinsiz üye 403, 502 değil)."""
    store = DocgenStore()

    def unconfigured(request: Request) -> TemplatesService:      # bağlamadaki dosya istemcisi, sahte tablo
        return TemplatesService(fake_scope(store, LIMITS), wiring.OnDemandFiles(request))
    client._transport.app.dependency_overrides[wiring.get_templates_service] = unconfigured  # type: ignore[attr-defined]
    t = await _setup(client, idp, world)
    r = await client.get("/presentation-templates")
    assert (r.status_code, r.json()) == (200, [])
    missing = uuid4()
    r = await client.get(f"/presentation-templates/{missing}")
    assert (r.status_code, r.json()["error"]["code"]) == (404, "presentation_template_not_found")
    r = await client.patch(f"/presentation-templates/{missing}", json={"name": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "presentation_template_not_found")
    r = await _upload(client)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "docgen_unavailable")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for r in (await client.get("/presentation-templates"), await _upload(client),
              await client.delete(f"/presentation-templates/{missing}", headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


def test_features_presentations_needs_flag_and_token(monkeypatch):
    for enabled, token, expected in ((False, "t", False), (True, None, False), (True, "t", True)):
        settings = PortalSettings(presentations_enabled=enabled, docgen_service_token=token)
        monkeypatch.setattr(deps, "get_portal_settings", lambda s=settings: s)
        assert deps.get_features()["presentations"] is expected


async def test_me_reports_presentations_feature(client, idp, world):
    await _setup(client, idp, world)
    assert (await client.get("/auth/me")).json()["features"]["presentations"] is False
