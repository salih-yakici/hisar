"""HTTP sözleşmesi: uzun ileti (GSA Kabul 6) — portal ileti sınırı kurumun `chat_message_max_chars` kısıtından
(önerilen varsayılan 60.000), şema tavanı 100.000; kayıtlı ve durumsuz bütün portal kanalları aynı sınırla; geçmiş
modele giderken kurum sınırında kırpılır. Gömülü pencerenin sınırı (4.000) `test_embed_api.py`'de."""
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_assistants_api import _setup as _assistant_setup
from .test_chat_api import _setup
from .test_documents_api import _collection

DEFAULT = 60000          # infra/limits.toml (önerilen varsayılan)
CEILING = 100000         # şema tavanı = BOUNDS üst sınırı


def _limit(world, tenant, value):
    """Kurum istisnası (operatörün kısıt yolu sahte kapsamda)."""
    world.__dict__.setdefault("limit_overrides", {}).setdefault(tenant.id, {})[Limit.CHAT_MESSAGE_MAX_CHARS] = value


def _one(content, role="user"):
    if role == "user":
        return {"messages": [{"role": "user", "content": content}]}
    return {"messages": [{"role": "user", "content": "a"}, {"role": role, "content": content},
                         {"role": "user", "content": "b"}]}


def _rejected(r):
    body = r.json()
    assert (r.status_code, body["error"]["code"]) == (422, "validation_error"), r.text
    return body


def test_bounds_match_schema_ceiling():
    assert BOUNDS[Limit.CHAT_MESSAGE_MAX_CHARS] == (1000, CEILING)


async def test_default_accepts_60000_and_rejects_60001_in_turkish(client, idp, world, assistants):
    await _setup(client, idp, world)
    col = await _collection(client)
    url = f"/collections/{col['id']}/chat"
    r = await client.post(url, json=_one("x" * DEFAULT), headers=CSRF)
    assert r.status_code == 200, r.text
    assert assistants.calls[-1]["messages"][-1].content == "x" * DEFAULT
    rejected = await client.post(url, json=_one("x" * (DEFAULT + 1)), headers=CSRF)
    body = _rejected(rejected)
    # Yalnızca sınır değeri; girdi ya da uzunluğu yanıta yansımaz (security şart 14)
    assert body["error"]["message"] == f"İleti boş olamaz, en fazla {DEFAULT} karakter"
    assert str(DEFAULT + 1) not in rejected.text and "xxx" not in rejected.text
    # Kayıtlı konuşma (genel sohbet) aynı sınırla
    r = await client.post("/chat", json={"message": "y" * DEFAULT}, headers=CSRF)
    assert r.status_code == 200, r.text
    _rejected(await client.post("/chat", json={"message": "y" * (DEFAULT + 1)}, headers=CSRF))


async def test_tenant_exception_low_and_high(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    col = await _collection(client)
    url = f"/collections/{col['id']}/chat"
    _limit(world, t, 10000)                                                       # düşük istisna
    assert (await client.post(url, json=_one("x" * 10000), headers=CSRF)).status_code == 200
    body = _rejected(await client.post(url, json=_one("x" * 10001), headers=CSRF))
    assert body["error"]["message"] == "İleti boş olamaz, en fazla 10000 karakter"
    _rejected(await client.post("/chat", json={"message": "x" * 10001}, headers=CSRF))
    _limit(world, t, CEILING)                                                     # yüksek istisna
    assert (await client.post(url, json=_one("x" * CEILING), headers=CSRF)).status_code == 200
    assert (await client.post("/chat", json={"message": "x" * CEILING}, headers=CSRF)).status_code == 200
    # Şema tavanı: kurum 100.000'deyken 100.001 → 422 (Pydantic, istek gövdesi)
    for r in (await client.post(url, json=_one("x" * (CEILING + 1)), headers=CSRF),
              await client.post("/chat", json={"message": "x" * (CEILING + 1)}, headers=CSRF)):
        _rejected(r)


async def test_every_stateless_message_checked_whatever_its_role(client, idp, world, assistants):
    """Durumsuz kanalda (koleksiyon, Dene) asistan rolündeki ileti de kurum sınırıyla; 21 ileti 422 (değişmez)."""
    t = await _setup(client, idp, world)
    _limit(world, t, 5000)
    col = await _collection(client)
    url = f"/collections/{col['id']}/chat"
    assert (await client.post(url, json=_one("x" * 5000, role="assistant"), headers=CSRF)).status_code == 200
    _rejected(await client.post(url, json=_one("x" * 5001, role="assistant"), headers=CSRF))
    many = {"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}] * 10
            + [{"role": "user", "content": "c"}]}
    _rejected(await client.post(url, json=many, headers=CSRF))
    # Dene (taslak önizleme): her ileti kurum sınırıyla
    tpl = next(x for x in (await client.get("/catalog/assistants")).json() if x["slug"] == "general-document")
    draft = {"definition": tpl["definition"], "collection_ids": []}
    ok = await client.post("/assistants/preview/chat", json=_one("x" * 5000, role="assistant") | {"draft": draft},
                           headers=CSRF)
    assert ok.status_code == 200, ok.text
    for content, role in (("x" * 5001, "user"), ("x" * 5001, "assistant")):
        r = await client.post("/assistants/preview/chat", json=_one(content, role=role) | {"draft": draft},
                              headers=CSRF)
        _rejected(r)
    assert len(assistants.calls) == 2                                             # reddedilen hiçbiri modele gitmedi


async def test_history_trimmed_at_tenant_limit_not_4000(client, idp, world, assistants):
    """Kayıtlı konuşmada 4.000'i aşan önceki ileti kesilmez; sınır düşürülürse eski uzun ileti hata vermeden kırpılır
    (security şart 13)."""
    t = await _setup(client, idp, world)
    first = await client.post("/chat", json={"message": "u" * 10000}, headers=CSRF)
    cid = first.json()["conversation_id"]
    await client.post("/chat", json={"message": "Devam", "conversation_id": cid}, headers=CSRF)
    sent = assistants.calls[-1]["messages"]
    assert [len(m.content) for m in sent][0] == 10000 and sent[-1].content == "Devam"
    _limit(world, t, 1000)
    r = await client.post("/chat", json={"message": "Özetle", "conversation_id": cid}, headers=CSRF)
    assert r.status_code == 200, r.text
    sent = assistants.calls[-1]["messages"]
    assert sent[0].content == "u" * 1000 and sent[-1].content == "Özetle"


async def test_tenant_paths_cannot_write_the_limit(client, idp, world):
    """Sınır yalnızca operatörün kısıt yolundan değişir (security şart 11): kurum ayar uçları bu anahtarı yazmaz —
    ayar yetkisi olan kurum sahibi de (izin değil anahtar reddi)."""
    t = await _setup(client, idp, world)
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    for path in ("/tasks/limits/chat_message_max_chars", "/usage/limits/chat_message_max_chars"):
        r = await client.put(path, json={"value": 100000}, headers=CSRF)
        error = r.json()["error"]
        assert (r.status_code, error["code"], error["message"]) == (403, "forbidden", "Bu ayarı operatör değiştirir"), \
            path


async def test_eval_question_not_bound_below_its_schema_ceiling(client, idp, world, assistants):
    """Değerlendirme sorusu kurum sınırına düşmez (GSA teslim): sınır 1.000 iken 2.000 karakterlik kayıtlı vaka koşar;
    2.001 eval şemasıyla reddedilir."""
    t = await _assistant_setup(client, idp, world)
    a = await _create(client, [])
    _limit(world, t, 1000)
    url = f"/assistants/{a['id']}/eval/record"
    r = await client.post(url, json={"question": "s" * 2000}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert assistants.calls[-1]["messages"][-1].content == "s" * 2000
    _rejected(await client.post(url, json={"question": "s" * 2001}, headers=CSRF))
    _rejected(await client.post(f"/collections/{(await _collection(client))['id']}/chat", json=_one("s" * 1001),
                                headers=CSRF))     # sohbet kanalı kurum sınırında kalır
