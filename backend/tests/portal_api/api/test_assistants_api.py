"""HTTP sözleşmesi: katalog ve asistanlar (docs/03 › Asistanlar, 1.6)."""
import tomllib

from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from modules.inference.domain.catalog import parse
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_documents_api import _admin, _collection


async def _setup(client, idp, world, slug="acme", groups=()):
    t = await _admin(client, idp, world, slug, groups=groups)
    world.team_ids[t.id] = f"team-{slug}"
    return t


async def _create(client, col_ids, name="İK Asistanı", template="hr-policy", publish=True):
    r = await client.post("/assistants", json={"template_slug": template, "name": name, "collection_ids": col_ids},
                          headers=CSRF)
    assert r.status_code == 201, r.text
    if not publish:
        return r.json()
    p = await client.post(f"/assistants/{r.json()['id']}/publish", json={"note": "İlk sürüm"}, headers=CSRF)
    assert p.status_code == 200, p.text
    return (await client.get(f"/assistants/{r.json()['id']}")).json()


async def test_catalog_lists_yaml_templates(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/catalog/assistants")
    assert r.status_code == 200
    slugs = {t["slug"]: t for t in r.json()}
    assert {"general-document", "hr-policy", "contract-review"} <= set(slugs)
    ik = slugs["hr-policy"]
    assert ik["verified"] is False and ik["definition"]["model"] == "strong" and ik["example_questions"]


async def test_unlisted_template_stays_in_catalog_and_can_be_created(client, idp, world):
    """SGT Y1: `listed: false` yanıttan süzülmez (hazırlık şeridi, görev önerisi, önden doldurma şablonu bulur); kart
    alanları yanıtta; gizli şablondan asistan kurulur (gizlilik değil, vitrin düzeni). Gerçek katalog (adım 2)."""
    await _setup(client, idp, world)
    slugs = {t["slug"]: t for t in (await client.get("/catalog/assistants")).json()}
    assert len(slugs) == 9 and [s for s, t in slugs.items() if t["listed"]] == ["vulnerability-impact-analysis"]
    vuln, ik = slugs["vulnerability-impact-analysis"], slugs["hr-policy"]
    assert vuln["data_note"] and [s["optional"] for s in vuln["how_it_works"]] == [False, False, True, True]
    assert vuln["how_it_works"][0] == {"text": "Bülteni üreticinin sayfasından okur", "note": "", "optional": False}
    assert (ik["listed"], ik["how_it_works"], ik["data_note"]) == (False, [], "")
    a = await _create(client, [], "Gizli İK")
    assert a["template_slug"] == "hr-policy" and a["template_name"] == "İK politika asistanı"


async def test_catalog_plan_mode_off_unless_template_gives_it(client, idp, world):
    """PYV (ADR-109 Ek 1): plan modunu yazmayan şablonun kartı `off` döner (saklı tanımla aynı kural); modu yazan
    şablon kendi değeriyle gelir."""
    await _setup(client, idp, world)
    modes = {t["slug"]: t["definition"]["plan_mode"] for t in (await client.get("/catalog/assistants")).json()}
    assert (modes["general-document"], modes["vulnerability-impact-analysis"], modes["satisfaction-survey"]) == (
        "off", "when_needed", "off")


async def test_fork_template_with_collections_three_clicks(client, idp, world):
    await _setup(client, idp, world)
    col = await _collection(client, "İK", ["ik"])
    a = await _create(client, [col["id"]], "İK Asistanı")
    assert a["slug"] == "ik-asistani" and a["model_name"] == "assistant:ik-asistani"
    assert a["template_slug"] == "hr-policy" and a["template_name"] == "İK politika asistanı"
    assert a["collection_ids"] == [col["id"]] and a["verified"] is False
    assert "calculate" in a["definition"]["tools"]
    # Aynı ad → benzersiz slug; liste herkese açık
    b = await _create(client, [], "İK Asistanı")
    assert b["slug"] == "ik-asistani-2"
    assert [x["slug"] for x in (await client.get("/assistants")).json()] == ["ik-asistani", "ik-asistani-2"]


async def test_blank_assistant_without_template_needs_definition(client, idp, world):
    """Şablon seçimi zorunlu değil: şablonsuz asistan tanımıyla oluşur; tanımsız şablonsuz istek 422."""
    await _setup(client, idp, world)
    r = await client.post("/assistants", json={"name": "Jira asistanı"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    definition = {"model": "strong", "system_prompt": "Sen Jira asistanısın.", "tools": []}
    r = await client.post("/assistants", json={"name": "Jira asistanı", "definition": definition}, headers=CSRF)
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["template_slug"] is None and a["template_name"] is None and a["slug"] == "jira-asistani"
    assert a["definition"]["system_prompt"] == "Sen Jira asistanısın." and a["description"] is None
    r = await client.post("/assistants", json={"template_slug": "yok", "name": "x", "definition": definition},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "template_not_found"


async def test_reserved_slug_is_never_taken(client, idp, world):
    await _setup(client, idp, world)
    a = await _create(client, [], "Document assistant", "general-document")
    assert a["slug"] == "document-assistant-1"


async def test_update_rebinds_collections_and_edits_definition(client, idp, world):
    await _setup(client, idp, world)
    hukuk, ik = await _collection(client, "Hukuk"), await _collection(client, "İK")
    a = await _create(client, [hukuk["id"]])
    d = a["definition"] | {"system_prompt": "Kısa cevap ver.", "tools": ["search_documents"], "model": "medium"}
    r = await client.put(f"/assistants/{a['id']}", json={"name": "Yeni ad", "description": "x", "definition": d,
                                                          "collection_ids": [ik["id"]]}, headers=CSRF)
    assert r.status_code == 200, r.text
    u = r.json()
    assert u["collection_ids"] == [ik["id"]] and u["definition"]["model"] == "medium"
    assert u["slug"] == a["slug"]                                             # slug değişmez (API adı)
    bad = d | {"tools": ["search_documents", "delete_everything"]}
    r = await client.put(f"/assistants/{a['id']}", json={"name": "x", "definition": bad, "collection_ids": []},
                         headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"



async def test_retrieval_mode_saved_returned_and_validated(client, idp, world):
    """RM: `definition.retrieval_mode` kaydedilir ve döner; doküman şablonu `auto` yazar (AKK); küme dışı 422; üye
    düzenleyemez (403), başka kurum göremez (404)."""
    t = await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    assert a["definition"]["retrieval_mode"] == "auto"                       # şablon `auto` yazar (AKK K3)
    d = a["definition"] | {"tools": ["search_documents"], "retrieval_mode": "always"}
    body = {"name": "x", "definition": d, "collection_ids": []}
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (await client.get(f"/assistants/{a['id']}")).json()["definition"]["retrieval_mode"] == "always"
    for refused in ("her-zaman", "routed"):                                  # `routed` kalktı (AHD): istekte 422
        r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"retrieval_mode": refused}},
                             headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), refused
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"retrieval_mode": "always"}},
                         headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, "rakip")
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")


async def test_plan_mode_and_workflow_saved_returned_and_validated(client, idp, world):
    """PY adım 1: `plan_mode` ve `workflow` kaydedilir ve döner; plan modu kapalıyken iş akışı ya da plan onayı 422.
    Plan modu gönderilmezse `off`; eski `planning` girişte artık okunmaz (PY adım 6c; saklı tanımda okunur), kapalı
    modda plan onayı göndermeyen gövde 422 almaz (TESLİM NOTU 8); başka kurum 404."""
    await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    d = a["definition"]
    assert (d["plan_mode"], d["workflow"], "planning" in d) == ("off", [], False)
    rows = [{"text": "Etkilenen sistemleri bul", "required": True}, {"text": "Raporu yaz", "required": False}]
    body = {"name": "x", "collection_ids": []}

    async def put(definition):
        return await client.put(f"/assistants/{a['id']}", json=body | {"definition": definition}, headers=CSRF)

    r = await put(d | {"plan_mode": "always", "workflow": rows, "plan_approval": True})
    assert r.status_code == 200, r.text
    got = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (got["plan_mode"], got["workflow"], got["plan_approval"]) == ("always", rows, True)
    for bad in ({"plan_mode": "off", "workflow": rows}, {"plan_mode": "off", "plan_approval": True},
                {"plan_mode": "hep"}, {"plan_mode": "always", "workflow": [{"text": "", "required": True}]}):
        r = await put(d | bad)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), bad
    unset = {k: v for k, v in d.items() if k not in ("plan_mode", "workflow")}
    r = await put(unset | {"plan_approval": False})                             # kapalı mod (teslim notu 8)
    got = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (r.status_code, got["plan_mode"], got["plan_approval"], got["workflow"]) == (200, "off", False, [])
    r = await put(unset | {"planning": True})                                   # eski anahtar girişte yok sayılır
    got = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (r.status_code, got["plan_mode"], "planning" in got) == (200, "off", False)
    await _setup(client, idp, world, "rakip")
    r = await put(d | {"plan_mode": "always"})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")


async def test_sampling_saved_returned_and_validated_against_model_schema(client, idp, world):
    """MAY: `definition.sampling` rolün modelinin şemasıyla (GET /models `sampling`) denetlenir, kaydedilip döner;
    şemada olmayan ya da aralık dışı değer 422 `sampling.<ad>`; bool, dize ve bilinmeyen ad API sınırında 422 (sayıya
    çevrilmez); boş gönderilmez (anahtar `{}` döner)."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["strong"]]["sampling"] = {
            "top_k": {"min": 1, "max": 100, "default": 20}}
    cat = parse(raw, get_model_catalog().backend)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    assert a["definition"]["sampling"] == {}
    d = a["definition"] | {"model": "strong", "sampling": {"top_k": 40}}
    body = {"name": "x", "definition": d, "collection_ids": []}
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (await client.get(f"/assistants/{a['id']}")).json()["definition"]["sampling"] == {"top_k": 40}
    for bad in ({"top_k": 500}, {"min_p": 0.1}):
        r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"sampling": bad}},
                             headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
        assert r.json()["error"]["details"] == [{"field": f"sampling.{next(iter(bad))}", "issue": "invalid"}]
    for loose in ({"top_k": True}, {"top_k": "20"}, {"temperature": 0.5}):   # gevşek dönüşüm yok (top_k=1 olmaz)
        r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"sampling": loose}},
                             headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), r.text
    assert (await client.get(f"/assistants/{a['id']}")).json()["definition"]["sampling"] == {"top_k": 40}


async def test_reasoning_effort_saved_returned_and_validated_against_model_levels(client, idp, world):
    """RE: `definition.reasoning_effort` ve `definition.voice.reasoning_effort` rolün modelinin listesiyle
    (GET /models `reasoning`) denetlenir, kaydedilip döner; listede olmayan 422 (alanlı); küme dışı ad API sınırında
    422; boş gönderilmez (anahtar `null` döner, K1). Yeteneği olmayan model: sözleşme testi (yerelde strong ve medium
    aynı model)."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["strong"]]["reasoning"] = {
            "levels": ["none", "low", "high", "xhigh"], "default": "none", "suggested": "high"}
    cat = parse(raw, get_model_catalog().backend)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    assert a["definition"]["reasoning_effort"] is None
    voice = {"voice": "ebru", "reasoning_effort": "none"}
    d = a["definition"] | {"model": "strong", "reasoning_effort": "high", "voice": voice}
    body = {"name": "x", "definition": d, "collection_ids": []}
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    got = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (got["reasoning_effort"], got["voice"]["reasoning_effort"]) == ("high", "none")
    for bad, field in (({"reasoning_effort": "medium"}, "reasoning_effort"),
                       ({"voice": voice | {"reasoning_effort": "max"}}, "voice.reasoning_effort")):
        r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
        assert r.json()["error"]["details"] == [{"field": field, "issue": "unsupported"}]
    r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"reasoning_effort": "çok"}},
                         headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), r.text
    got = (await client.get(f"/assistants/{a['id']}")).json()["definition"]
    assert (got["reasoning_effort"], got["voice"]["reasoning_effort"]) == ("high", "none")   # iz bırakmaz
    r = await client.put(f"/assistants/{a['id']}", json=body | {"definition": d | {"reasoning_effort": None}},
                         headers=CSRF)
    assert (r.status_code, r.json()["definition"]["reasoning_effort"]) == (200, None)


async def test_prompt_limit_comes_from_tenant_limit_not_a_fixed_cap(client, idp, world):
    """Talimat sınırı kurum kısıtından (assistant_prompt_max_chars, 20000): 8000'i aşan talimat kaydedilir."""
    await _setup(client, idp, world)
    a = await _create(client, [])
    d = a["definition"] | {"system_prompt": "Kural. " * 1500}                     # ~10 500 karakter
    r = await client.put(f"/assistants/{a['id']}", json={"name": "x", "definition": d, "collection_ids": []},
                         headers=CSRF)
    assert r.status_code == 200, r.text
    r = await client.put(f"/assistants/{a['id']}", json={"name": "x", "collection_ids": [],
                                                          "definition": d | {"system_prompt": "x" * 20001}},
                         headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"

async def test_limits_and_unknowns(client, idp, world):
    await _setup(client, idp, world)
    r = await client.post("/assistants", json={"template_slug": "yok", "name": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "template_not_found")
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "x",
                                               "collection_ids": ["00000000-0000-0000-0000-000000000001"]},
                          headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "collection_not_found")
    world.assistants_per_tenant = 1
    await _create(client, [])
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "ikinci"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "assistant_limit_reached")


async def test_member_can_list_and_chat_but_not_manage(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    world.add_user(t, "u-uye", role=Role.MEMBER, groups=("ik",))
    await sign_in(client, idp, claims("u-uye"))
    assert len((await client.get("/assistants")).json()) == 1
    r = await client.post(f"/assistants/{a['id']}/chat", json={"messages": [{"role": "user", "content": "izin?"}]},
                          headers=CSRF)
    assert r.status_code == 200 and assistants.calls[-1]["assistant"] == "assistant:ik-asistani"
    assert assistants.calls[-1]["groups"] == ("ik",)
    assert (await client.delete(f"/assistants/{a['id']}", headers=CSRF)).json()["error"]["code"] == "forbidden"
    r = await client.post(f"/assistants/{a['id']}/chat", json={
        "messages": [{"role": "user", "content": "x"}],
        "draft": {"definition": a["definition"], "collection_ids": []}}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"                          # taslak yalnızca yönetici


async def test_draft_chat_sends_unsaved_definition_and_bound_groups(client, idp, world, assistants):
    await _setup(client, idp, world, groups=("yonetim",))
    ik = await _collection(client, "İK", ["ik"])
    a = await _create(client, [])
    draft = {"definition": a["definition"] | {"system_prompt": "Taslak talimat"}, "collection_ids": [ik["id"]]}
    r = await client.post(f"/assistants/{a['id']}/chat", json={"messages": [{"role": "user", "content": "x"}],
                                                                 "draft": draft}, headers=CSRF)
    assert r.status_code == 200, r.text
    call = assistants.calls[-1]
    assert call["assistant"] == "assistant:draft"
    assert call["metadata"]["draft"]["definition"]["system_prompt"] == "Taslak talimat"
    assert call["metadata"]["draft"]["collection_ids"] == [ik["id"]]
    assert call["groups"] == ("yonetim", "ik")                                # yönetici bağlı koleksiyonu görür
    # Araç kuralının adı kayıttan (KGD): gövdede gelen ad yok sayılır, kayıtsız denemede ad yoktur
    forged = {"messages": [{"role": "user", "content": "x"}], "draft": draft | {"assistant": "baska-asistan"}}
    for path, expected in ((f"/assistants/{a['id']}/chat", a["slug"]), ("/assistants/preview/chat", None)):
        assert (await client.post(path, json=forged, headers=CSRF)).status_code == 200
        assert assistants.calls[-1]["metadata"]["draft"].get("assistant") == expected
    # Kaydedilmedi
    assert (await client.get(f"/assistants/{a['id']}")).json()["definition"]["system_prompt"] != "Taslak talimat"


async def test_cross_tenant_assistant_is_404(client, idp, world, assistants):
    await _setup(client, idp, world, "acme")
    a = await _create(client, [])
    await _setup(client, idp, world, "rakip")
    for method, url, body in [("get", f"/assistants/{a['id']}", None), ("delete", f"/assistants/{a['id']}", None),
                              ("post", f"/assistants/{a['id']}/chat", {"messages": [{"role": "user", "content": "x"}]})]:
        kwargs = {"headers": CSRF} if method != "get" else {}
        if body:
            kwargs["json"] = body
        r = await getattr(client, method)(url, **kwargs)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found"), url
    assert (await client.get("/assistants")).json() == [] and assistants.calls == []


async def test_rival_collection_cannot_be_bound(client, idp, world):
    await _setup(client, idp, world, "acme")
    acme_col = await _collection(client)
    await _setup(client, idp, world, "rakip")
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "x",
                                               "collection_ids": [acme_col["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "collection_not_found")


async def test_skill_catalog_and_create_with_custom_definition(client, idp, world):
    await _setup(client, idp, world)
    skills = {s["slug"] for s in (await client.get("/catalog/skills")).json()}
    assert {"formal-correspondence", "short-answer"} <= skills
    col = await _collection(client)
    tpl = next(t for t in (await client.get("/catalog/assistants")).json() if t["slug"] == "hr-policy")
    definition = tpl["definition"] | {"model": "medium", "skills": ["short-answer"], "tools": ["search_documents"]}
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "Özel İK",
                                               "collection_ids": [col["id"]], "definition": definition}, headers=CSRF)
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["definition"]["skills"] == ["short-answer"] and a["definition"]["model"] == "medium"
    bad = definition | {"skills": ["olmayan"]}
    r = await client.post("/assistants", json={"template_slug": "hr-policy", "name": "x", "definition": bad},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"


async def test_preview_chat_without_saved_assistant(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK", ["ik"])
    tpl = next(x for x in (await client.get("/catalog/assistants")).json() if x["slug"] == "general-document")
    draft = {"definition": tpl["definition"] | {"skills": ["bullet-points"]}, "collection_ids": [col["id"]]}
    r = await client.post("/assistants/preview/chat", json={"messages": [{"role": "user", "content": "x"}],
                                                             "draft": draft}, headers=CSRF)
    assert r.status_code == 200, r.text
    call = assistants.calls[-1]
    assert call["assistant"] == "assistant:draft" and call["metadata"]["draft"]["definition"]["skills"] == ["bullet-points"]
    assert call["groups"] == ("ik",)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/assistants/preview/chat", json={"messages": [{"role": "user", "content": "x"}],
                                                             "draft": draft}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"


async def test_catalog_merges_operator_templates_for_audience(client, idp, world):
    """SK: operatörün yayımladığı şablon hedef kurumun kataloğuna girer (aynı kurallar); başka kuruma hedeflenen,
    yerleşikle çakışan ya da kurala uymayan görünmez; şablondan asistan kurulur ve sürümü taşınır."""
    from datetime import UTC, datetime
    from uuid import uuid4
    t = await _setup(client, idp, world)
    doc = {"slug": "satin-alma", "name": "Satın alma", "description": "Tedarikçi teklifleri", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Kısa cevap ver.", "category": "Finans"}
    at = datetime(2026, 10, 28, tzinfo=UTC)
    world.catalog_templates += [
        (doc, 3, at, frozenset({t.id})),
        ({**doc, "slug": "baska-kurum"}, 1, at, frozenset({uuid4()})),
        ({**doc, "slug": "hr-policy", "name": "Gölge"}, 1, at, None),          # yerleşikle çakışır
        ({**doc, "slug": "bozuk", "tools": ["rm"]}, 1, at, None),               # kurala uymaz
    ]
    slugs = {x["slug"]: x for x in (await client.get("/catalog/assistants")).json()}
    assert slugs["satin-alma"]["version"] == 3 and slugs["satin-alma"]["published_at"].startswith("2026-10-28")
    assert slugs["hr-policy"]["name"] != "Gölge" and slugs["hr-policy"]["published_at"] is None
    assert not {"baska-kurum", "bozuk"} & set(slugs)
    a = await _create(client, [], "Satın alma", template="satin-alma", publish=False)
    assert (a["template_slug"], a["template_name"]) == ("satin-alma", "Satın alma")
    r = await client.post("/assistants", json={"template_slug": "baska-kurum", "name": "X", "collection_ids": []},
                          headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "template_not_found")


async def test_template_update_notice_diff_apply_and_dismiss(client, idp, world):
    """SK adım 5: şablonun yeni sürümü listede ve asistanda görünür; fark → taslağa uygula (yayın ayrı, kurum
    kuralıyla); eski sürüme uygulama reddedilir; "şimdilik değil" o sürümü kapatır, daha yenisinde yeniden çıkar."""
    from datetime import UTC, datetime
    t = await _setup(client, idp, world)
    doc = {"slug": "satin-alma", "name": "Satın alma", "description": "Teklifler", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Kısa cevap ver."}
    at = datetime(2026, 10, 28, tzinfo=UTC)
    world.catalog_templates[:] = [(doc, 1, at, None)]
    a = await _create(client, [], "Satın alma", template="satin-alma")
    assert a["template_update"] is None
    world.catalog_templates[:] = [({**doc, "system_prompt": "Tablo ver.", "tools": ["search_documents", "calculate"]},
                                   2, at, None)]
    (row,) = [x for x in (await client.get("/assistants")).json() if x["id"] == a["id"]]
    assert row["template_update"] == 2
    d = (await client.get(f"/assistants/{a['id']}/template-update")).json()
    assert (d["from_version"], d["to_version"], d["current"]["system_prompt"], d["proposed"]["system_prompt"]) == \
        (1, 2, "Kısa cevap ver.", "Tablo ver.")
    r = await client.post(f"/assistants/{a['id']}/template-update", json={"version": 1}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "template_update_stale")
    r = await client.post(f"/assistants/{a['id']}/template-update", json={"version": 2}, headers=CSRF)
    assert r.status_code == 200, r.text
    u = r.json()
    assert u["template_update"] is None and u["has_unpublished_changes"] is True        # yayın kurumun kuralıyla
    assert u["definition"]["system_prompt"] == "Tablo ver." and "calculate" in u["definition"]["tools"]
    assert (await client.get(f"/assistants/{a['id']}/template-update")).status_code == 404
    world.catalog_templates[:] = [({**doc, "system_prompt": "Üçüncü."}, 3, at, None)]
    assert (await client.post(f"/assistants/{a['id']}/template-update/dismiss", json={"version": 3},
                              headers=CSRF)).status_code == 204
    assert (await client.get(f"/assistants/{a['id']}")).json()["template_update"] is None
    world.catalog_templates[:] = [({**doc, "system_prompt": "Dördüncü."}, 4, at, None)]
    assert (await client.get(f"/assistants/{a['id']}")).json()["template_update"] == 4
    actions = [x for _, x, _, _ in world.audit if x.startswith("assistant.template_")]
    assert actions == ["assistant.template_applied", "assistant.template_update_dismissed"]
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/assistants/{a['id']}/template-update")).status_code == 403


async def test_hidden_template_shows_no_update(client, idp, world):
    """SOS Kabul 4: gerçek katalogda gizli `hr-policy`nin eski sürümünden kurulmuş asistanda uyarı ne listede ne
    ayrıntıda; doğrudan adres 404, taslak ve denetim kaydı aynı. Vitrindeki şablonda uyarı sürer."""
    from dataclasses import replace
    from uuid import UUID
    await _setup(client, idp, world)
    hidden = await _create(client, [], "Eski İK")
    shown = await _create(client, [], "Zafiyet", template="vulnerability-impact-analysis")
    for made in (hidden, shown):
        tenant, saved = world.assistants[UUID(made["id"])]
        world.assistants[UUID(made["id"])] = (tenant, replace(saved, template_version=1))
    rows = {x["id"]: x for x in (await client.get("/assistants")).json()}
    assert rows[hidden["id"]]["template_update"] is None and rows[shown["id"]]["template_update"] == 3
    before = (await client.get(f"/assistants/{hidden['id']}")).json()
    assert before["template_update"] is None
    assert (await client.get(f"/assistants/{shown['id']}")).json()["template_update"] == 3
    url = f"/assistants/{hidden['id']}/template-update"
    for r in (await client.get(url), await client.post(url, json={"version": 3}, headers=CSRF),
              await client.post(f"{url}/dismiss", json={"version": 3}, headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (404, "template_update_none")
    assert (await client.get(f"/assistants/{hidden['id']}")).json() == before
    assert not [x for _, x, _, _ in world.audit if x.startswith("assistant.template_")]
