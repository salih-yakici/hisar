"""HTTP sözleşmesi: sohbette resim (GR adım 6, K4–K8) — `POST /chat/attachments` resmi temizleyip kurumun deposunda
saklar (`image: true`, `chars` 0, anahtar ve resim yanıtta yok); gönderimde modele ad + başvuru gider; konuşma
silinince nesne gider. Hatalar: 415 biçim, 413 boyut, 403 kurum kapalı (yüklemede ve gönderimde), 422 görme modeli
yok, 503 depo tanımsız; başka kurumun ve başka kişinin eki 404."""
import io

from PIL import Image

from apps.portal_api.wiring import conversations as conversations_wiring
from hisar_core.identity import Role
from modules.conversations.contract import owned_by
from modules.conversations.services.image_upload import ImageIntake
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


def _png(size=(120, 80)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (10, 120, 200)).save(out, "PNG")
    return out.getvalue()


async def _attach(client, name="ekran.png", data=None):
    return await client.post("/chat/attachments", files={"file": (name, _png() if data is None else data)},
                             headers=CSRF)


def _override(client, dependency, value):
    client._transport.app.dependency_overrides[dependency] = value   # type: ignore[attr-defined]


async def test_image_is_stored_sent_by_reference_and_deleted_with_conversation(client, idp, world, assistants,
                                                                               image_store):
    t = await _setup(client, idp, world)
    r = await _attach(client)
    assert r.status_code == 201, r.text
    att = r.json()
    assert att == {"id": att["id"], "filename": "ekran.png", "chars": 0, "truncated": False, "image": True}
    (key,) = image_store.objects_by_key
    assert owned_by(t.id, key) and key.endswith(att["id"])
    r = await client.post("/chat", json={"message": "Resimde ne var?", "attachment_ids": [att["id"]]}, headers=CSRF)
    assert r.status_code == 200, r.text
    cid = r.json()["conversation_id"]
    assert assistants.calls[-1]["metadata"]["attachments"] == [
        {"name": "ekran.png", "image": True, "current": True, "image_key": key}]
    detail = await client.get(f"/conversations/{cid}")
    assert detail.json()["messages"][0]["attachments"] == [att] and key not in detail.text
    text = (await _attach(client, "not.md", b"# Not\n\nMetin.\n")).json()
    assert text["image"] is None and text["chars"] > 0                                  # metin eki aynen
    assert (await client.delete(f"/conversations/{cid}", headers=CSRF)).status_code == 204
    assert key not in image_store.objects_by_key


async def test_image_upload_errors(client, idp, world, assistants, image_store):
    await _setup(client, idp, world)
    assert (await _attach(client, "a.gif", b"GIF89a" + b"\x00" * 30)).status_code == 415
    r = await _attach(client, "sahte.png", b"%PDF-1.7 ........")
    assert (r.status_code, r.json()["error"]["code"]) == (415, "unsupported_document_type")
    r = await _attach(client, "buyuk.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * (1 << 20))
    assert (r.status_code, r.json()["error"]["code"]) == (413, "document_too_large")
    r = await _attach(client, "kirik.png", _png()[:40])
    assert (r.status_code, r.json()["error"]["code"]) == (422, "parse_failed")

    app = client._transport.app                                                       # type: ignore[attr-defined]
    _override(client, conversations_wiring.get_image_intake,
              lambda: ImageIntake(image_store, app.state.image_cleaner, None))
    r = await _attach(client)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "image_input_unsupported")
    _override(client, conversations_wiring.get_image_intake, lambda: ImageIntake(None, app.state.image_cleaner, 64))
    r = await _attach(client)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "image_store_disabled")
    assert image_store.objects_by_key == {}


async def test_tenant_switch_blocks_upload_and_send(client, idp, world, assistants, image_store):
    await _setup(client, idp, world)
    att = (await _attach(client)).json()
    assert (await client.put("/tenants/me/image-input", json={"allowed": False}, headers=CSRF)).status_code == 200
    r = await _attach(client)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "image_input_not_allowed")
    r = await client.post("/chat", json={"message": "Bak", "attachment_ids": [att["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "image_input_not_allowed")
    assert len(image_store.objects_by_key) == 1


async def test_other_person_and_other_tenant_cannot_use_or_delete(client, idp, world, assistants, image_store):
    t = await _setup(client, idp, world)
    att = (await _attach(client)).json()
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/chat", json={"message": "Bak", "attachment_ids": [att["id"]]}, headers=CSRF)
    assert r.status_code == 404
    assert (await client.delete(f"/chat/attachments/{att['id']}", headers=CSRF)).status_code == 404
    await _setup(client, idp, world, slug="globex")
    assert (await client.delete(f"/chat/attachments/{att['id']}", headers=CSRF)).status_code == 404
    assert len(image_store.objects_by_key) == 1
