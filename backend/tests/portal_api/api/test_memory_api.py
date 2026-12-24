"""HTTP sözleşmesi: Belleğim ve asistan belleği (AM5, ADR-084): kişi ayrımı, yönetici yetkisi, içeriksiz denetim."""
from hisar_core.identity import Role
from modules.harness.services.long_memory import assistant_namespace, user_namespace
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


def _seed(world, namespace, **notes):
    world.__dict__.setdefault("memory_notes", {})[".".join(namespace)] = dict(notes)


async def test_my_notes_are_listed_edited_forgotten_and_only_mine(client, idp, world):
    t = await _setup(client, idp, world)
    me = next(iter(world.users[t.id]))
    _seed(world, user_namespace(t.id, me, "a"), k1="Rapor kısa olsun", k2="Tablo sevmem")
    _seed(world, user_namespace(t.id, "u-baska", "a"), k9="Başkasının notu")
    notes = (await client.get("/memory")).json()
    assert {n["note"] for n in notes} == {"Rapor kısa olsun", "Tablo sevmem"}
    ids = {n["note"]: n["key"] for n in notes}
    k1, k2 = ids["Rapor kısa olsun"], ids["Tablo sevmem"]
    assert all(n["assistant"] for n in notes)
    assert (await client.put(f"/memory/{k1}", json={"note": "  Çok   kısa "}, headers=CSRF)).status_code == 204
    assert world.memory_notes[".".join(user_namespace(t.id, me, "a"))]["k1"] == "Çok kısa"
    other = user_namespace(t.id, "u-baska", "a")[-1]
    assert (await client.put(f"/memory/{other}.k9", json={"note": "x"}, headers=CSRF)).status_code == 404
    assert (await client.delete("/memory/k9", headers=CSRF)).status_code == 404
    assert (await client.delete(f"/memory/{other}.k9", headers=CSRF)).status_code == 404
    assert (await client.delete(f"/memory/{k2}", headers=CSRF)).status_code == 204
    assert (await client.delete("/memory", headers=CSRF)).status_code == 204
    assert (await client.get("/memory")).json() == []
    assert world.memory_notes[".".join(user_namespace(t.id, "u-baska", "a"))] == {"k9": "Başkasının notu"}


async def test_audit_has_no_note_text_and_setting_round_trips(client, idp, world):
    t = await _setup(client, idp, world)
    me = next(iter(world.users[t.id]))
    _seed(world, user_namespace(t.id, me, "a"), k1="Gizli tercih")
    key = (await client.get("/memory")).json()[0]["key"]
    await client.delete(f"/memory/{key}", headers=CSRF)
    assert any(act == "memory.user_forgotten" for tid, act, _, _ in world.audit if tid == t.id)
    assert "Gizli tercih" not in str(world.audit)
    assert (await client.get("/memory/settings")).json() == {"off": False, "general_chat": False}
    put = await client.put("/memory/settings", json={"off": True}, headers=CSRF)
    assert put.json() == {"off": True, "general_chat": False}
    assert (await client.get("/memory/settings")).json() == {"off": True, "general_chat": False}


async def test_general_chat_preference_starts_off_and_each_write_keeps_the_other_field(client, idp, world):
    """GY kabul 5, TN4: genel sohbet tercihi kapalı başlar; yazma öbür alanı korur; yanıt saklı durumdur (istek
    değil); denetim ayrıntısında iki alan, içerik yok."""
    t = await _setup(client, idp, world)
    assert (await client.get("/memory/settings")).json()["general_chat"] is False
    put = await client.put("/memory/settings", json={"off": False, "general_chat": True}, headers=CSRF)
    assert put.json() == {"off": False, "general_chat": True}
    put = await client.put("/memory/settings", json={"off": True}, headers=CSRF)          # alan yok: korunur
    assert put.json() == {"off": True, "general_chat": True}
    assert (await client.get("/memory/settings")).json() == {"off": True, "general_chat": True}
    put = await client.put("/memory/settings", json={"off": False, "general_chat": False}, headers=CSRF)
    assert put.json() == {"off": False, "general_chat": False}
    details = [d for tid, act, _, d in world.audit if tid == t.id and act == "memory.user_setting"]
    assert details[-2:] == [{"by": details[-1]["by"], "off": True, "general_chat": True},
                            {"by": details[-1]["by"], "off": False, "general_chat": False}]


async def test_assistant_memory_is_for_managers(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    _seed(world, assistant_namespace(t.id, a["slug"]), k1="Ankara VPN kapatılamaz")
    url = f"/assistants/{a['id']}/memory"
    assert [n["note"] for n in (await client.get(url)).json()] == ["Ankara VPN kapatılamaz"]
    assert (await client.put(f"{url}/k1", json={"note": "Düzeltildi"}, headers=CSRF)).status_code == 204
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(url)).status_code == 404
    assert (await client.delete(f"{url}/k1", headers=CSRF)).status_code == 404
    assert world.memory_notes[".".join(assistant_namespace(t.id, a["slug"]))] == {"k1": "Düzeltildi"}
