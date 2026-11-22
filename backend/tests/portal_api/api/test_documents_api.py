"""HTTP sözleşmesi: koleksiyonlar ve doküman yükleme (docs/03 › Koleksiyonlar ve dokümanlar)."""
from uuid import UUID

from apps.portal_api import dependencies as deps
from hisar_core.identity import Role
from modules.knowledge.contract import DocumentSection
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in

PDF = b"%PDF-1.7\n" + b"x" * 200


async def _admin(client, idp, world, slug="acme", role=Role.ADMIN, groups=()):
    t = world.add_tenant(slug)
    world.add_user(t, f"u-{slug}", role=role, groups=groups)
    await sign_in(client, idp, claims(f"u-{slug}"))
    return t


async def _collection(client, name="Sözleşmeler", groups=()):
    r = await client.post("/collections", json={"name": name, "allowed_groups": list(groups)}, headers=CSRF)
    assert r.status_code == 201, r.text
    return r.json()


async def test_create_list_upload_list_delete(client, idp, world, store, queue):
    await _admin(client, idp, world)
    col = await _collection(client)
    r = await client.post(f"/collections/{col['id']}/documents", files={"file": ("sozlesme.pdf", PDF, "image/png")},
                          headers=CSRF)
    assert r.status_code == 202, r.text
    doc = r.json()["document"]
    assert doc["status"] == "pending" and doc["mime_type"] == "application/pdf"   # istemci MIME'ına güvenilmez
    listed = (await client.get(f"/collections/{col['id']}/documents")).json()
    assert listed[0]["id"] == doc["id"] and listed[0]["queue_position"] == 1
    cols = (await client.get("/collections")).json()
    assert cols[0]["document_count"] == 1 and cols[0]["total_bytes"] == len(PDF)

    again = await client.post(f"/collections/{col['id']}/documents", files={"file": ("sozlesme.pdf", PDF)},
                              headers=CSRF)
    assert again.status_code == 200 and again.json()["unchanged"] is True

    assert (await client.delete(f"/documents/{doc['id']}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/collections/{col['id']}/documents")).json() == [] and store.objects   # Silinenler
    trash = (await client.get(f"/collections/{col['id']}/trash")).json()
    assert trash["retention_days"] == 30 and trash["documents"][0]["deleted_at"] is not None
    r = await client.post(f"/documents/{doc['id']}/restore", headers=CSRF)
    assert r.status_code == 200 and r.json()["deleted_at"] is None
    r = await client.delete(f"/documents/{doc['id']}?purge=true", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")      # yönetici: hemen imha yok


async def test_upload_errors(client, idp, world):
    await _admin(client, idp, world)
    col = await _collection(client)
    url = f"/collections/{col['id']}/documents"
    r = await client.post(url, files={"file": ("x.exe", b"MZ")}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (415, "unsupported_document_type")
    world.document_max_bytes = 100
    r = await client.post(url, files={"file": ("buyuk.pdf", PDF + b"y" * 70_000)}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (413, "document_too_large")   # gövde okunmadan
    r = await client.post(url, data={"baska": "alan"}, headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"


async def test_member_reads_only_visible_and_cannot_write(client, idp, world):
    t = await _admin(client, idp, world)
    hukuk = await _collection(client, "Hukuk", ["hukuk"])
    await _collection(client, "Genel")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert [c["name"] for c in (await client.get("/collections")).json()] == ["Genel"]
    r = await client.get(f"/collections/{hukuk['id']}/documents")
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    r = await client.post("/collections", json={"name": "X"}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"


async def test_cross_tenant_collection_and_document_are_404(client, idp, world):
    """ANAYASA §13 bitti tanımı: iki kiracıyla sızıntı testi."""
    await _admin(client, idp, world, "acme")
    col = await _collection(client)
    doc = (await client.post(f"/collections/{col['id']}/documents", files={"file": ("a.pdf", PDF)},
                             headers=CSRF)).json()["document"]
    await _admin(client, idp, world, "rakip")
    for method, url in [("get", f"/collections/{col['id']}/documents"), ("delete", f"/collections/{col['id']}"),
                        ("delete", f"/documents/{doc['id']}"), ("patch", f"/collections/{col['id']}")]:
        kwargs = {"headers": CSRF} if method != "get" else {}
        if method == "patch":
            kwargs["json"] = {"name": "ele geçir"}
        r = await getattr(client, method)(url, **kwargs)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found"), url
    r = await client.post(f"/collections/{col['id']}/documents", files={"file": ("b.pdf", PDF)}, headers=CSRF)
    assert r.status_code == 404
    r = await client.get(f"/documents/{doc['id']}/content")
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert (await client.get("/collections")).json() == []


async def test_document_content_sections_follow_group_rules(client, idp, world, monkeypatch):
    t = await _admin(client, idp, world)
    col = await _collection(client, "İK")
    doc = (await client.post(f"/collections/{col['id']}/documents", files={"file": ("izin.pdf", PDF)},
                             headers=CSRF)).json()["document"]
    world.document_sections[UUID(doc["id"])] = [
        (DocumentSection(("İzin", "Yıllık"), 1, 1, "On dört gün."), ()),
        (DocumentSection(("Ücret",), 2, 3, "Gizli tablo."), ("yonetim",)),
    ]
    r = await client.get(f"/documents/{doc['id']}/content")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["document"]["filename"] == "izin.pdf" and body["truncated"] is False
    assert body["sections"][0] == {"heading_path": ["İzin", "Yıllık"], "page_from": 1, "page_to": 1,
                                   "content": "On dört gün."}
    assert len(body["sections"]) == 2                                              # yönetici hepsini görür
    monkeypatch.setattr(deps.get_portal_settings(), "document_view_max_sections", 1)
    body = (await client.get(f"/documents/{doc['id']}/content")).json()
    assert len(body["sections"]) == 1 and body["truncated"] is True
    monkeypatch.undo()
    assert (await client.patch(f"/collections/{col['id']}", json={"view_groups": ["ik/uzman"]},
                               headers=CSRF)).status_code == 200
    world.add_user(t, "u-uye", role=Role.MEMBER)                                   # YT3: kullanır, görmez
    await sign_in(client, idp, claims("u-uye"))
    r = await client.get(f"/documents/{doc['id']}/content")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    world.add_user(t, "u-uzman", role=Role.MEMBER, groups=("ik/uzman",))           # görür: dokümanın tamamı
    await sign_in(client, idp, claims("u-uzman"))
    body = (await client.get(f"/documents/{doc['id']}/content")).json()
    assert [s["content"] for s in body["sections"]] == ["On dört gün.", "Gizli tablo."]
    assert (await client.get("/documents/00000000-0000-0000-0000-000000000000/content")).status_code == 404


def test_without_overlap_removes_repeated_tail_only_within_section():
    from modules.knowledge.domain.collection import without_overlap
    a = DocumentSection(("Madde 1",), 1, 1, "Birinci fıkra.\n\nİkinci fıkra uzun metin.")
    b = DocumentSection(("Madde 1",), 1, 2, "İkinci fıkra uzun metin.\n\nÜçüncü fıkra.")
    c = DocumentSection(("Madde 2",), 2, 2, "Üçüncü fıkra.\n\nBaşka madde.")            # başka bölüm: dokunulmaz
    d = DocumentSection(("Madde 2",), 3, 3, "Yeni paragraf.\n\nDevam.")               # örtüşme yok
    out = without_overlap([a, b, c, d])
    assert [s.content for s in out] == [a.content, "Üçüncü fıkra.", c.content, d.content]
