"""HTTP sözleşmesi: genel sohbet yetenek anahtarları ve genel sohbete bağlı koleksiyonlar (GY, ADR-037 eki).

Anahtarlar `GET /tenants/me/general-assistant`'ta herkese (Sohbet ekranı bilir), bağlı koleksiyonlar yalnızca
`studio.assistants.manage` ile ayrı uçta (üyeye 403; ayar yanıtında kimlik yok, TN1). Başka kurumun koleksiyonu 404,
arşivdeki 409, sınır üstü 422. Denetim kaydı içeriksiz: anahtarlar ayrı alanlarda (web araması dahil), koleksiyon
sayısı; talimat metni ve koleksiyon adı yok. Genel sohbetin düşünme seviyesi (RE): varsayılan boş (K1), anahtar yoksa
değişmez, `null` boşaltır; genel sohbetin rolünün modelinin listesinde olmayan 422 (`field: reasoning_effort`).
Genel sohbet görüşmesinin sesi (GSS): varsayılan boş (görüşme sesi), anahtar yoksa değişmez, `null` boşaltır; uygun
olmayan her ses (örneksiz, bilinmeyen, başka kurumun, onaysız, gruba kısıtlı) tek, ayırt etmeyen 422 (`field: voice`);
`voice_available` kurum düzeyinde (çağırandan bağımsız, neden ya da ad yok; security şart 1, 6, 9)."""
import tomllib
import uuid

from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from modules.inference.domain.catalog import parse
from modules.knowledge.contract import MAX_COLLECTIONS
from modules.voice.contract import DEFAULT_VOICE
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeVoiceStore
from tests.contracts.voice.test_general_voice import _Voices

from .conftest import CSRF, sign_in
from .test_chat_api import _setup
from .test_documents_api import _collection

SWITCHES = ("code_exec", "file_upload", "documents", "user_memory", "web_search", "plan_mode_allowed", "charts",
            "presentations", "voice_call")
URL, COLLECTIONS = "/tenants/me/general-assistant", "/tenants/me/general-assistant/collections"


async def test_switches_default_partial_update_and_audit(client, idp, world):
    t = await _setup(client, idp, world)
    got = (await client.get(URL)).json()
    assert {k: got[k] for k in SWITCHES} == {"code_exec": True, "file_upload": True, "documents": True,
                                             "user_memory": True, "web_search": False,     # K1
                                             "plan_mode_allowed": True,                   # göç B: açık
                                             "charts": True, "presentations": True,       # göç C: açık
                                             "voice_call": False}                         # GSA K2: kapalı
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "web_search": True,
                                    "code_exec": False}, headers=CSRF)
    assert r.status_code == 200, r.text
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "documents": False},
                         headers=CSRF)
    assert {k: r.json()[k] for k in SWITCHES} == {"code_exec": False, "file_upload": True, "documents": False,
                                                  "user_memory": True, "web_search": True,
                                                  "plan_mode_allowed": True, "charts": True,
                                                  "presentations": True,
                                                  "voice_call": False}                       # gönderilmeyen korunur
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "plan_mode_allowed": False,
                                    "web_search": None}, headers=CSRF)                  # None = değişmez
    assert {k: r.json()[k] for k in SWITCHES} == {"code_exec": False, "file_upload": True, "documents": False,
                                                  "user_memory": True, "web_search": True,
                                                  "plan_mode_allowed": False, "charts": True, "presentations": True,
                                                  "voice_call": False}
    assert (await client.get(URL)).json()["plan_mode_allowed"] is False
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "charts": False},
                         headers=CSRF)                                                   # göç C: yalnız grafik
    assert {k: r.json()[k] for k in ("charts", "presentations", "plan_mode_allowed")} == {
        "charts": False, "presentations": True, "plan_mode_allowed": False}
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "presentations": False,
                                    "charts": None}, headers=CSRF)                      # None = değişmez
    assert {k: r.json()[k] for k in ("charts", "presentations")} == {"charts": False, "presentations": False}
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "voice_call": True},
                         headers=CSRF)                                                   # GSA: yalnız ses
    assert {k: r.json()[k] for k in SWITCHES} == {"code_exec": False, "file_upload": True, "documents": False,
                                                  "user_memory": True, "web_search": True,
                                                  "plan_mode_allowed": False, "charts": False,
                                                  "presentations": False, "voice_call": True}
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "voice_call": None},
                         headers=CSRF)                                                   # None = değişmez
    assert r.json()["voice_call"] is True and (await client.get(URL)).json()["voice_call"] is True
    changes = [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"]
    assert changes[-1] == {"enabled": True, "instructions": True, "name": False, "setup_state": "pending", "code_exec": False, "file_upload": True,
                           "documents": False, "user_memory": True, "web_search": True, "plan_mode_allowed": False,
                           "charts": False, "presentations": False, "voice_call": True, "reasoning_effort": None,
                           "voice": None, "collections": 0}
    assert changes[-2]["voice_call"] is True and changes[-3]["voice_call"] is False     # GSA: ayrı alan
    assert (changes[-4]["charts"], changes[-4]["presentations"]) == (False, True)       # ayrı alan, ayrı kayıt
    assert changes[-5]["plan_mode_allowed"] is False and changes[-5]["charts"] is True
    assert changes[-6]["plan_mode_allowed"] is True
    assert changes[-7]["web_search"] is True and "Gizli" not in str(changes)              # koşul 5 / 6

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    got = (await client.get(URL)).json()
    assert got["documents"] is False and "collection_ids" not in got                      # üye anahtarları görür
    assert (got["plan_mode_allowed"], got["charts"], got["presentations"]) == (False, False, False)
    for body in ({"enabled": True, "web_search": False}, {"enabled": True, "plan_mode_allowed": True},
                 {"enabled": True, "charts": True}, {"enabled": True, "presentations": True},
                 {"enabled": True, "voice_call": False}):
        r = await client.put(URL, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    got = (await client.get(URL)).json()
    assert (got["presentations"], got["voice_call"]) == (False, True)                     # 403: değer değişmedi


async def test_collections_need_permission_and_stay_in_tenant(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK Gizli Yönetmelik")
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()) == (200, {"collection_ids": [col["id"]]})
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": [col["id"]]}
    assert "collection_ids" not in (await client.get(URL)).json()                      # TN1: ayar yanıtında yok
    detail = [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"][-1]
    assert detail["collections"] == 1 and "Gizli" not in str(detail) and col["id"] not in str(detail)
    too_many = {"collection_ids": [str(uuid.uuid4()) for _ in range(MAX_COLLECTIONS + 1)]}
    assert (await client.put(COLLECTIONS, json=too_many, headers=CSRF)).status_code == 422

    archived = await _collection(client, "Arşiv")
    assert (await client.post(f"/collections/{archived['id']}/archive", headers=CSRF)).status_code == 204
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"], archived["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_archived")
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": [col["id"]]}      # reddedilen iz bırakmaz

    world.add_user(t, "u-uye", role=Role.MEMBER)                                       # koşul 8
    await sign_in(client, idp, claims("u-uye"))
    for r in (await client.get(COLLECTIONS), await client.put(COLLECTIONS, json={"collection_ids": []},
                                                              headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    await _setup(client, idp, world, slug="globex")                                     # koşul 1
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": []}
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "collection_not_found")


def _reasoning_catalog(client) -> None:
    """Katalogda strong rolünün modeline düşünme tablosu (adım 3'ün Qwen4 satırının biçimi); iki arka uçta da."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["strong"]]["reasoning"] = {
            "levels": ["none", "low", "high"], "default": "none", "suggested": "high"}
    cat = parse(raw, get_model_catalog().backend)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]


async def test_reasoning_effort_default_kept_cleared_and_checked(client, idp, world):
    t = await _setup(client, idp, world)
    _reasoning_catalog(client)
    assert (await client.get(URL)).json()["reasoning_effort"] is None                 # K1: boş, gönderilmez
    r = await client.put(URL, json={"enabled": True, "reasoning_effort": "low"}, headers=CSRF)
    assert (r.status_code, r.json()["reasoning_effort"]) == (200, "low"), r.text
    r = await client.put(URL, json={"enabled": True, "charts": False}, headers=CSRF)  # anahtar yok: değişmez
    assert (r.json()["reasoning_effort"], r.json()["charts"]) == ("low", False)
    assert [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"][-1]["reasoning_effort"] == "low"
    for bad in ("xhigh", "cok"):                         # listede yok (422 alanlı) / küme dışı (şema 422)
        r = await client.put(URL, json={"enabled": True, "reasoning_effort": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), r.text
    assert r.json()["error"]["details"][0]["field"].endswith("reasoning_effort")
    r = await client.put(URL, json={"enabled": True, "reasoning_effort": "xhigh"}, headers=CSRF)
    assert r.json()["error"]["details"] == [{"field": "reasoning_effort", "issue": "unsupported"}]
    assert (await client.get(URL)).json()["reasoning_effort"] == "low"                 # reddedilen yazım iz bırakmaz
    r = await client.put(URL, json={"enabled": True, "reasoning_effort": None}, headers=CSRF)   # null: boşaltır
    assert (r.status_code, r.json()["reasoning_effort"]) == (200, None)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(URL)).json()["reasoning_effort"] is None                 # üye görür
    r = await client.put(URL, json={"enabled": True, "reasoning_effort": "high"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


async def test_general_voice_saved_checked_and_read_by_everyone(client, idp, world):
    t = await _setup(client, idp, world)
    voices = _Voices(FakeVoiceStore())
    world.voice_store = voices.store
    approved, keyed = await voices.designed(t.id, "approved"), await voices.designed(t.id, "approved", keys=("ivr",))
    refused = {"default": DEFAULT_VOICE, "unknown": "yok", "unknown_id": str(uuid.uuid4()),
               "draft": str(await voices.draft(t.id)), "pending": str(await voices.designed(t.id)),
               "grouped": str(await voices.designed(t.id, "approved", groups=("ik",))),
               "suspended": str(await voices.designed(t.id, "suspended")),
               "revoked": str(await voices.designed(t.id, "revoked"))}
    got = (await client.get(URL)).json()
    assert (got["voice"], got["voice_available"]) == (None, True)                 # boş: görüşme sesi, kullanılabilir
    for chosen in ("ebru", str(keyed), str(approved)):                             # hazır ses, kurum sesi
        r = await client.put(URL, json={"enabled": True, "voice": chosen}, headers=CSRF)
        assert (r.status_code, r.json()["voice"], r.json()["voice_available"]) == (200, chosen, True), r.text
    r = await client.put(URL, json={"enabled": True, "charts": False}, headers=CSRF)     # anahtar yok: değişmez
    assert r.json()["voice"] == str(approved)
    changes = [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"]
    assert changes[-1]["voice"] == str(approved) and "Ses " not in str(changes)   # şart 6: kimlik, ad değil
    errors = set()
    for bad in refused.values():
        r = await client.put(URL, json={"enabled": True, "voice": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), r.text
        errors.add((r.json()["error"]["message"], str(r.json()["error"]["details"])))
    [(message, details)] = errors                                                  # tek, ayırt etmeyen ret
    assert details == str([{"field": "voice", "issue": "unsupported"}]) and "yok" not in message
    for bad in ("", "x" * 41):                                                     # şema sınırı
        r = await client.put(URL, json={"enabled": True, "voice": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert (await client.get(URL)).json()["voice"] == str(approved)                # reddedilen iz bırakmaz

    other = await _setup(client, idp, world, slug="globex")                        # teslim notu c: çapraz kurum
    foreign = await voices.designed(other.id, "approved")
    assert (await client.get(URL)).json()["voice"] is None                         # kurum başına
    r = await client.put(URL, json={"enabled": True, "voice": str(approved)}, headers=CSRF)
    assert (r.status_code, str(r.json()["error"]["details"])) == (422, str([{"field": "voice", "issue": "unsupported"}]))
    r = await client.put(URL, json={"enabled": True, "voice": str(foreign)}, headers=CSRF)
    assert (r.status_code, r.json()["voice"]) == (200, str(foreign))

    await _admin_back(client, idp, t)
    r = await client.put(URL, json={"enabled": True, "voice": str(foreign)}, headers=CSRF)
    assert r.status_code == 422 and str(foreign) not in r.text                     # başka kurumun sesi bilinmeyen gibi
    world.add_user(t, "u-uye", role=Role.MEMBER)
    world.add_user(t, "u-ik", role=Role.MEMBER, groups=("ik",))
    await voices.store.set_access(t.id, approved, ("ik",), "kc-acme")              # seçili ses sonradan kısıtlandı
    for subject in ("u-uye", "u-ik"):                                              # şart 9: herkese aynı, nedensiz
        await sign_in(client, idp, claims(subject))
        got = (await client.get(URL)).json()
        assert (got["voice"], got["voice_available"]) == (str(approved), False)
        assert "restricted" not in str(got) and "Ses " not in str(got)
    r = await client.put(URL, json={"enabled": True, "voice": "ebru"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")        # yalnızca yönetici yazar

    await _admin_back(client, idp, t)
    r = await client.put(URL, json={"enabled": True, "voice": None}, headers=CSRF)  # null: boşaltır
    assert (r.status_code, r.json()["voice"], r.json()["voice_available"]) == (200, None, True)


async def _admin_back(client, idp, tenant) -> None:
    """Kurumun yöneticisiyle yeniden giriş (`_setup`'ın kişisi)."""
    await sign_in(client, idp, claims(f"u-{tenant.slug}"))


async def test_stored_voice_that_became_unfit_does_not_block_saving(client, idp, world):
    """Teslim düzeltmesi: kayıtlı ses sonradan kısıtlanınca ayarın öteki alanları kaydedilir (ses aynen); farklı
    uygunsuz ses yine 422; kurum sesi kimliği kanonik saklanır."""
    t = await _setup(client, idp, world)
    voices = _Voices(FakeVoiceStore())
    world.voice_store = voices.store
    chosen, other = await voices.designed(t.id, "approved"), await voices.designed(t.id, "approved")
    r = await client.put(URL, json={"enabled": True, "voice": chosen.hex.upper()}, headers=CSRF)   # tiresiz, büyük
    assert (r.status_code, r.json()["voice"], r.json()["voice_available"]) == (200, str(chosen), True), r.text
    await voices.store.set_access(t.id, chosen, ("ik",), "kc-acme")
    await voices.store.set_access(t.id, other, ("ik",), "kc-acme")
    for body in ({"enabled": True, "charts": False, "voice": str(chosen)}, {"enabled": True, "charts": False}):
        r = await client.put(URL, json=body, headers=CSRF)
        assert (r.status_code, r.json()["voice"], r.json()["charts"]) == (200, str(chosen), False), r.text
        assert r.json()["voice_available"] is False
    r = await client.put(URL, json={"enabled": True, "voice": str(other)}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["details"]) == (422, [{"field": "voice", "issue": "unsupported"}])
