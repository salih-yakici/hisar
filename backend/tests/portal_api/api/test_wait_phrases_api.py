"""HTTP sözleşmesi: bekleme ifadeleri (göç 0096) — herkes okur (merkezi varsayılan + kurumun ifadesi), owner/admin
değiştirir ya da varsayılana döner; bilinmeyen tür 422."""
from apps.portal_api.wiring.studio import get_wait_phrases_service
from hisar_core.identity import Role
from modules.studio.services.wait_phrases import TenantWaitPhrasesService
from tests.contracts.platform.fakes import claims
from tests.contracts.studio.fakes import FakeTenantWaitPhraseStore

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


async def test_tenant_reads_overrides_and_resets_wait_phrases(client, idp, world):
    t = await _setup(client, idp, world)
    store = FakeTenantWaitPhraseStore()
    client._transport.app.dependency_overrides[get_wait_phrases_service] = lambda: TenantWaitPhrasesService(store)
    rows = (await client.get("/tenants/me/wait-phrases")).json()
    assert rows[0] == {"kind": "documents", "default_status": "documents durum", "default_phrases": ["documents cümle"],
                       "status": None, "phrases": None, "updated_at": None}
    r = await client.put("/tenants/me/wait-phrases/silence", json={"phrases": ["Hâlâ orada mısınız?"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["phrases"] == ["Hâlâ orada mısınız?"]
    assert (await client.put("/tenants/me/wait-phrases/spor", json={"phrases": ["x"]}, headers=CSRF)).status_code == 422
    r = await client.delete("/tenants/me/wait-phrases/silence", headers=CSRF)
    assert r.json()["phrases"] is None and store.rows == {}
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tenants/me/wait-phrases")).status_code == 200
    r = await client.put("/tenants/me/wait-phrases/silence", json={"phrases": ["x"]}, headers=CSRF)
    assert r.status_code == 403
