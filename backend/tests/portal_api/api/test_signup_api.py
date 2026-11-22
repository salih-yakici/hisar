"""POST/GET /signup HTTP sözleşmesi (docs/03 › Kayıt, ADR-014)."""
import pytest

from tests.contracts.core.fakes import deliver_notices
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in

BODY = {"company_name": "Kurum AŞ", "slug": "kurum"}


async def test_signup_flow(client, idp):
    await sign_in(client, idp, claims("kc-yeni"))
    r = await client.post("/signup", json=BODY, headers=CSRF)
    assert r.status_code == 201
    assert r.json()["status"] == "pending_approval" and r.json()["slug"] == "kurum"
    assert (await client.get("/signup")).json()["status"] == "pending_approval"
    me = (await client.get("/auth/me")).json()
    assert me["tenant"] is None and me["signup"]["status"] == "pending_approval"


async def test_signup_notifies_operator(client, idp, world, notifier, monkeypatch):
    from apps.portal_api.config import get_portal_settings
    monkeypatch.setattr(get_portal_settings(), "ops_notify_email", "ops@hisar.test")
    await sign_in(client, idp, claims("kc-bildirim"))
    assert (await client.post("/signup", json=BODY, headers=CSRF)).status_code == 201
    await deliver_notices(world, notifier, "ops@hisar.test")          # bildirim işçisi (H17)
    assert [(to, slug) for to, _, slug, _ in notifier.signups] == [("ops@hisar.test", "kurum")]


async def test_signup_requires_session(client):
    r = await client.post("/signup", json=BODY, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (401, "not_authenticated")


async def test_signup_requires_csrf(client, idp):
    await sign_in(client, idp, claims("kc-yeni"))
    assert (await client.post("/signup", json=BODY)).json()["error"]["code"] == "csrf_required"


async def test_unverified_email(client, idp):
    await sign_in(client, idp, claims("kc-yeni", verified=False))
    r = await client.post("/signup", json=BODY, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "email_not_verified")


@pytest.mark.parametrize(("body", "field"), [
    ({"company_name": "K", "slug": "kurum"}, "company_name"),
    ({"company_name": "Kurum", "slug": "Kurum"}, "slug"),
    ({"company_name": "Kurum", "slug": "ku"}, "slug"),
    ({"company_name": "Kurum", "slug": "1kurum"}, "slug"),
    ({"company_name": "Kurum", "slug": "kurum_x"}, "slug"),
    ({"company_name": "Kurum"}, "slug"),
])
async def test_validation_error_in_standard_format(client, idp, body, field):
    await sign_in(client, idp, claims("kc-yeni"))
    r = await client.post("/signup", json=body, headers=CSRF)
    err = r.json()["error"]
    assert r.status_code == 422 and err["code"] == "validation_error" and err["request_id"]
    assert field in [d["field"] for d in err["details"]]
    assert "detail" not in r.json()     # FastAPI'nin ham biçimi sızmıyor


async def test_slug_taken(client, idp, world):
    world.add_tenant("kurum")
    await sign_in(client, idp, claims("kc-yeni"))
    r = await client.post("/signup", json=BODY, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "slug_taken")


async def test_get_signup_without_application(client, idp):
    await sign_in(client, idp, claims("kc-yeni"))
    assert (await client.get("/signup")).status_code == 404
