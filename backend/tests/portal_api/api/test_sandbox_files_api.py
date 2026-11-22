"""HTTP sözleşmesi: sandbox dosyaları (ADR-042) — ham ek yalnızca istenince ve kısa süre; üretilen dosya kartı
konuşmada kalır; indirme yalnızca üretene (ya da yöneticiye), süresi dolmamışsa, her zaman ek olarak."""
from datetime import timedelta
from uuid import UUID, uuid4

from hisar_core.identity import Role
from modules.conversations.contract import ChatAnswer, ChatFile, ChatStep, ChatUsage
from modules.harness.contract import GeneratedFile
from tests.contracts.core.fakes import now
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup

CSV = b"bolge,tutar\nEge,10\n"


async def test_raw_attachment_kept_only_when_asked_and_reaches_agent(client, idp, world, assistants, sandbox_files):
    t = await _setup(client, idp, world)
    plain = (await client.post("/chat/attachments", files={"file": ("a.md", b"# not\n")}, headers=CSRF)).json()
    assert sandbox_files.raw == {}                                                  # varsayılan: ham dosya yok
    r = await client.post("/chat/attachments?raw=true", files={"file": ("veri.md", b"# veri\n")}, headers=CSRF)
    assert r.status_code == 201, r.text
    att = r.json()
    key = f"attachments/{t.id}/{att['id']}"
    assert sandbox_files.raw[key] == b"# veri\n"
    a = await _create(client, [])
    r = await client.post(f"/assistants/{a['id']}/chat", json={"message": "Özetle",
                                                                "attachment_ids": [plain["id"], att["id"]]},
                          headers=CSRF)
    assert r.status_code == 200
    sent = assistants.calls[-1]["metadata"]["attachments"]
    assert "raw_key" not in sent[0] and sent[1]["raw_key"] == key
    # Süresi dolmuş ham dosya gönderilmez
    entry = world.attachments[UUID(att["id"])]
    from dataclasses import replace
    entry["att"] = replace(entry["att"], raw_expires_at=now() - timedelta(hours=1))
    await client.post(f"/assistants/{a['id']}/chat", json={"message": "Tekrar", "conversation_id":
                                                            r.json()["conversation_id"]}, headers=CSRF)
    assert all("raw_key" not in x for x in assistants.calls[-1]["metadata"]["attachments"])
    # Gönderilmemiş ham eki silmek nesneyi de siler
    other = (await client.post("/chat/attachments?raw=true", files={"file": ("b.md", b"# b\n")},
                               headers=CSRF)).json()
    await client.delete(f"/chat/attachments/{other['id']}", headers=CSRF)
    assert sandbox_files.deleted == [f"attachments/{t.id}/{other['id']}"]


def _file(world, tenant_id, subject, name="rapor.xlsx", ctype="application/vnd.openxmlformats-officedocument."
          "spreadsheetml.sheet", expires_in=timedelta(days=7)):
    fid = uuid4()
    f = GeneratedFile(fid, subject, "veri", name, 4, ctype, f"generated/{tenant_id}/{fid}", now(), now() + expires_in)
    world.__dict__.setdefault("generated_files", {})[fid] = (tenant_id, f)
    return f


async def test_download_only_owner_or_admin_unexpired_as_attachment(client, idp, world, sandbox_files):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    world.add_user(t, "u-diger", role=Role.MEMBER)
    mine = _file(world, t.id, "u-uye", name="Bölge raporu.xlsx")
    sandbox_files.generated[mine.object_key] = b"XLSX"
    html = _file(world, t.id, "u-uye", name="x.html", ctype="text/html")
    sandbox_files.generated[html.object_key] = b"<script>"
    old = _file(world, t.id, "u-uye", expires_in=timedelta(seconds=-1))
    sandbox_files.generated[old.object_key] = b"OLD"
    await sign_in(client, idp, claims("u-uye"))
    r = await client.get(f"/files/{mine.id}")
    assert r.status_code == 200 and r.content == b"XLSX"
    assert r.headers["content-disposition"].startswith("attachment;") and "filename*=UTF-8''B%C3%B6lge" in \
        r.headers["content-disposition"]
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "private, no-store"
    r = await client.get(f"/files/{html.id}")
    assert r.headers["content-type"] == "application/octet-stream"                 # html satır içi açılmaz
    assert (await client.get(f"/files/{old.id}")).json()["error"]["code"] == "file_not_found"
    await sign_in(client, idp, claims("u-diger"))
    assert (await client.get(f"/files/{mine.id}")).status_code == 404               # başkasının dosyası
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.get(f"/files/{mine.id}")).status_code == 200                # kurum yöneticisi
    await _setup(client, idp, world, slug="rakip")
    assert (await client.get(f"/files/{mine.id}")).status_code == 404                # başka kurum


async def test_generated_files_and_code_output_are_shown_and_kept(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    fid = uuid4()
    assistants.next_answers = [ChatAnswer(
        "Rapor hazır.", (), (ChatStep("run_code", {"language": "python", "code": "print(1)"}, True, output="1"),),
        ChatUsage(10, 2), files=(ChatFile(fid, "rapor.xlsx", 4, "application/vnd.ms-excel"),))]
    r = await client.post(f"/assistants/{a['id']}/chat", json={"message": "Rapor"}, headers=CSRF)
    body = r.json()
    assert body["files"] == [{"id": str(fid), "name": "rapor.xlsx", "size": 4, "content_type": "application/vnd.ms-excel"}]
    assert body["steps"][0]["output"] == "1"
    detail = (await client.get(f"/conversations/{body['conversation_id']}")).json()
    assert detail["messages"][1]["files"][0]["name"] == "rapor.xlsx"
