"""SD: GET /assistants/{id}/template-export — owner / admin, kaynak yayındaki sürüm, YAML, denetim; bağlantının
yalnızca katalog kartı adı yorumda; üye 403, başka kurum 404."""
import yaml

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup
from .test_mcp_api import _approve, _connect


async def test_owner_downloads_catalog_yaml_without_tenant_specific_parts(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c = await _connect(client, {"name": "Atlassian", "catalog_slug": "atlassian-cloud", "auth": "basic",
                                "secret": "a@b.com:tok", "context": "Site: firma.atlassian.net\nProje: SCRUM"})
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    assistant = await _create(client, [], name="İK Asistanı")
    definition = {**assistant["definition"], "mcp": [c["slug"]], "mcp_write": True}
    r = await client.put(f"/assistants/{assistant['id']}", json={"name": "İK Asistanı", "definition": definition,
                                                                  "collection_ids": []}, headers=CSRF)
    assert r.status_code == 200, r.text
    await client.post(f"/assistants/{assistant['id']}/publish", json={"note": "bağlantılı"}, headers=CSRF)

    r = await client.get(f"/assistants/{assistant['id']}/template-export")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/yaml")
    assert r.headers["content-disposition"] == f'attachment; filename="{assistant["slug"]}.yaml"'
    text = r.text
    assert "# önerilen bağlantılar: atlassian-cloud" in text
    assert "a@b.com" not in text and "firma.atlassian.net" not in text and "acme" not in text.lower()
    assert "1 bağlantı" in text and "1 yazma ayarı" in text
    doc = yaml.safe_load(text)
    assert doc["slug"] == assistant["slug"] and "mcp" not in doc and doc["verified"] is False
    assert [a[1] for a in world.audit if a[0] == t.id][-1] == "assistant.template_exported"


async def test_members_and_other_tenants_cannot_export(client, idp, world):
    t = await _setup(client, idp, world)
    assistant = await _create(client, [])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/assistants/{assistant['id']}/template-export")).status_code == 403
    await _setup(client, idp, world, "rakip")
    assert (await client.get(f"/assistants/{assistant['id']}/template-export")).status_code == 404
    assert (await client.get(f"/assistants/{assistant['id']}/template-export?version=99")).status_code == 404
