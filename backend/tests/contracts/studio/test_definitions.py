"""studio sözleşmesi: asistan tanımı `AssistantDefinitions` (docs/03 › Asistanlar, YT3, SK; ANAYASA §9 sözleşme
testi; DZ3 A1). Gerçek servis (`AssistantDefinitionsService`) sahte kapsamla (`FakeAssistants`,
`FakeCatalogTemplates`; portal testlerinin dünyası) ve Postgres kapsamıyla (`PgAssistantRepository`,
`PgCatalogTemplateReader`) aynı testten geçer.

Kullanıcı tarafı — portal (asistan ekranları), değerlendirme kurulumu ve dört göz uygulayıcısı şuna dayanır:
- katalog: yerleşik şablonlar (+ kuruma yayımlanmış operatör şablonları); şablondan oluşturulan asistan şablonun
  kısa adını, sürümünü ve açıklamasını taşır; kısa ad addan türetilir ve kurumda tekildir;
- oluşturma ve erişim yalnızca `studio.assistants.manage` (403); bilinmeyen şablon `template_not_found` (404),
  şablonsuz ve tanımsız `validation_error` (422), kurumun olmayan koleksiyonu `collection_not_found` (404);
- liste: `görür` ve üstü taslağı da görür, yalnızca kullanan yayındakini; başka kurumun asistanı 404 (varlık
  sızmaz); düzenleme `düzenler` kademesi (kullanana 403);
- erişim (kademe grupları) hemen geçerli: kullanır grubu dışındaki üye için asistan yok (404);
- şablon güncellemesi: yeni sürüm yoksa `template_update_none` (404), eski sürüm numarasıyla
  `template_update_stale` (409); uygulanınca taslak ve şablon sürümü değişir, "şimdilik değil" o sürümü kapatır.
  Gizli (`listed: false`) şablonda yeni sürüm de `template_update_none` (yetki denetimi önce); taslak, şablon sürümü,
  kapatılan sürüm ve denetim kaydı değişmez. Şablon yeniden vitrine alınınca güncelleme geri gelir (SOS).

Kullanıcı tarafı — harness (koşuda arama kipi, RM) şuna dayanır:
- `Definition.retrieval_mode` ve `RetrievalMode` değerleri (`auto`, `always`); anahtar yokken ve saklı değer
  bilinmeyenken `ALWAYS` (bugünkü davranış, K4); `search_documents` araçsız doğrulanmış tanımda varsayılan
  (`ALWAYS`); açık `auto` kaydedilip okunduğunda aynen döner; saklı eski `routed` taslakta ve yayın sürümünde `auto`
  okunur, yeniden yazılınca `auto` saklanır (AHD);
- `Definition.context_keep_pct` (BGD, özetten sonra aynen kalan kısım): boş → `None` (kurumun ayarı), kaydedilen
  değer aynen döner; aralık dışı `validation_error` (422) ve taslak değişmez;
- `Definition.sampling` (MAY, gelişmiş model ayarları): boş → `{}`; rolün modelinin şemasındaki değer kaydedilip aynen
  döner; şemada olmayan ad ya da aralık dışı değer `validation_error` (422, `sampling.<ad>`) ve taslak değişmez;
- `Definition.reasoning_effort` ve `VoiceChannel.reasoning_effort` (RE, düşünme seviyesi): boş → `None` (gönderilmez;
  sözlükte yok, parmak izi değişmez, K1); rolün modelinin listesindeki değer kaydedilip aynen döner; listede olmayan
  `validation_error` (422, `reasoning_effort` / `voice.reasoning_effort`) ve taslak değişmez;
- `Definition.plan_mode` (PY; `off`, `when_needed`, `always`) ve `Definition.workflow` (satır metni + `required`):
  boş → `off` ve iş akışı yok; kaydedilen değer aynen döner; eski saklı `planning: true` → `when_needed` (K3;
  tanımda ayrı `planning` alanı ya da özelliği yok, yalnızca `plan_mode`); plan modu kapalıyken iş akışı ya da plan onayı `validation_error`
  (422) ve taslak değişmez. Parmak izi (ADR-043): plan anahtarı olmayan tanımda aynı; saklı `planning: true` tanım
  yeniden yazılınca `plan_mode: when_needed` olur ve parmak izi değişir (yayınlanmamış değişiklik, yeniden
  değerlendirme; TESLİM NOTU 3, K3'ün sonucu);
- yerleşik araçlar `web_search` (WA, ADR-107) ve `create_presentation` (SM; `BUILTIN_TOOLS`): tanımda kaydedilip
  aynen döner, bilinmeyen araç `validation_error` (422). Verilip verilmemesi koşuda (kurulum, kurum ayarı, kanal) harness'ın kararıdır.

Kullanıcı tarafı — portal ("doğrulanmış şablon" rozeti, `is_verified`): şablondan türetilen asistanın araç listesi
değişince (ör. `web_search` eklenince) rozet düşer; garanti şablonun tanımına aittir (WA teslim notu, ai-quality).
"""
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.inference.contract import ReasoningEffort, ReasoningSpec, SamplingName, SamplingParam
from modules.studio.contract import (
    CONTEXT_KEEP_PCT_RANGE,
    AssistantDefinitions,
    AssistantLevels,
    Definition,
    PlanMode,
    RetrievalMode,
    VoiceChannel,
    WorkflowStep,
    fingerprint,
    is_verified,
)
from modules.studio.domain.template_rules import parse_template
from modules.studio.services.definitions import AssistantDefinitionsService
from tests.contracts.studio.support import made

RAW = {"slug": "soz-satis", "name": "Satış asistanı", "description": "Teklif hazırlar", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Teklifleri kısa yaz.", "category": "Satış"}
V1 = {"soz-satis": parse_template({**RAW, "version": 1}, max_tools=6, known_skills=set())}
V2 = {"soz-satis": parse_template({**RAW, "version": 2, "system_prompt": "Teklifleri tabloyla yaz."}, max_tools=6,
                                  known_skills=set())}


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def test_catalog_create_get_list_update(scope):
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    assert "soz-satis" in {t.slug for t in await svc.catalog(owner)}
    assert (await svc.templates(owner))["soz-satis"].version == 1
    async with made(scope) as m:
        name = f"Satış {uuid4().hex[:6]}"
        a = await svc.create(owner, "soz-satis", name, [scope.collection], None, None)
        m.track(scope.acme, a.id)
        assert (a.name, a.template_slug, a.template_version, a.description) == (name, "soz-satis", 1,
                                                                                "Teklif hazırlar")
        assert a.definition.system_prompt == "Teklifleri kısa yaz." and a.collection_ids == (scope.collection,)
        assert a.published_version is None and a.slug.startswith("satis-")
        b = await svc.create(owner, None, name, [], "Boş", None, Definition("medium", "Kendi talimatım", ()))
        m.track(scope.acme, b.id)
        assert b.slug != a.slug and b.template_slug is None and b.definition.model == "medium"

        for call, code in ((svc.create(owner, "olmayan", "X", [], None, None), ("template_not_found", 404)),
                           (svc.create(owner, None, "X", [], None, None), ("validation_error", 422)),
                           (svc.create(owner, "soz-satis", "X", [uuid4()], None, None), ("collection_not_found", 404)),
                           (svc.create(member, "soz-satis", "X", [], None, None), ("forbidden", 403))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code

        assert (await svc.get(owner, a.id)).id == a.id
        assert (await svc.get(member, a.id)).id == a.id                     # kullanır yeter
        with pytest.raises(AppError) as e:
            await svc.get(other, a.id)                                       # başka kurum: varlık sızmaz
        assert _code(e) == ("assistant_not_found", 404)
        assert {a.id, b.id} <= {x.id for x in await svc.list(owner)}
        assert a.id not in {x.id for x in await svc.list(member)}           # yayınlanmamış: kullanan görmez
        assert a.id not in {x.id for x in await svc.list(other)}

        new = Definition("strong", "Teklifleri maddeyle yaz.", ("search_documents",))
        u = await svc.update(owner, a.id, f"{name} 2", "Yeni açıklama", new, [])
        assert (u.name, u.description, u.definition, u.collection_ids) == (f"{name} 2", "Yeni açıklama", new, ())
        assert u.slug == a.slug                                              # kısa ad değişmez
        with pytest.raises(AppError) as e:
            await svc.update(member, a.id, name, None, new, [])
        assert _code(e) == ("forbidden", 403)
        with pytest.raises(AppError) as e:
            await svc.update(other, a.id, name, None, new, [])
        assert _code(e) == ("assistant_not_found", 404)


async def test_set_access_levels(scope):
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1)
    owner = scope.actor()
    outsider = scope.actor(role=Role.MEMBER, subject="kc-uye", groups=("muhasebe",))
    insider = scope.actor(role=Role.MEMBER, subject="kc-uye2", groups=("satis",))
    async with made(scope) as m:
        a = await m.new(publish=True)
        assert a.id in {x.id for x in await svc.list(outsider)}             # yayında, kullanır boş = herkes
        got = await svc.set_access(owner, a.id, AssistantLevels(["satis", "satis"], edit=["satis/yonetici"]))
        assert (got.allowed_groups, got.view_groups, got.edit_groups) == (("satis",), (), ("satis/yonetici",))
        with pytest.raises(AppError) as e:
            await svc.get(outsider, a.id)
        assert _code(e) == ("assistant_not_found", 404)
        assert (await svc.get(insider, a.id)).id == a.id
        got = await svc.set_access(owner, a.id, AssistantLevels([]))       # verilmeyen kademe değişmez
        assert (got.allowed_groups, got.edit_groups) == ((), ("satis/yonetici",))
        for actor, levels, code in ((insider, AssistantLevels([]), ("forbidden", 403)),
                                    (owner, AssistantLevels(["Geçersiz Grup!"]), ("validation_error", 422))):
            with pytest.raises(AppError) as e:
                await svc.set_access(actor, a.id, levels)
            assert _code(e) == code
        with pytest.raises(AppError) as e:
            await svc.set_access(scope.actor(scope.globex), a.id, AssistantLevels([]))
        assert _code(e) == ("assistant_not_found", 404)


async def test_template_update_apply_and_dismiss(scope):
    old, new = AssistantDefinitionsService(scope.scope, V1), AssistantDefinitionsService(scope.scope, V2)
    owner, member = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye")
    async with made(scope) as m:
        a = await old.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        b = await old.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        m.track(scope.acme, b.id)
        with pytest.raises(AppError) as e:
            await old.template_update(owner, a.id)
        assert _code(e) == ("template_update_none", 404)
        upd = await new.template_update(owner, a.id)
        assert (upd.template_slug, upd.from_version, upd.to_version) == ("soz-satis", 1, 2)
        assert upd.current == a.definition and upd.proposed.system_prompt == "Teklifleri tabloyla yaz."
        for call in (new.apply_template_update(owner, a.id, 3), new.dismiss_template_update(owner, a.id, 1)):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == ("template_update_stale", 409)
        with pytest.raises(AppError) as e:
            await new.apply_template_update(member, a.id, 2)
        assert _code(e) == ("forbidden", 403)
        applied = await new.apply_template_update(owner, a.id, 2)
        assert (applied.template_version, applied.definition) == (2, upd.proposed)
        with pytest.raises(AppError) as e:
            await new.template_update(owner, a.id)
        assert _code(e) == ("template_update_none", 404)

        await new.dismiss_template_update(owner, b.id, 2)
        with pytest.raises(AppError) as e:
            await new.template_update(owner, b.id)                          # o sürüm kapandı
        assert _code(e) == ("template_update_none", 404)
        current = await new.get(owner, b.id)
        assert (current.template_version, current.template_dismissed_version) == (1, 2)


async def _template_audits(scope, assistant_id) -> list[str]:
    """Asistanın şablon güncellemesi denetim kayıtları, eskiden yeniye."""
    if scope.fake:
        return [a for t, a, r, _d in scope.world.audit
                if (t, r) == (scope.acme, str(assistant_id)) and a.startswith("assistant.template_")]
    async with tenant_session(scope.sessions, scope.acme) as s:
        return list((await s.execute(text("""SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r
                                              AND starts_with(action, 'assistant.template_') ORDER BY id"""),
                                     {"t": scope.acme, "r": str(assistant_id)})).scalars())


async def test_hidden_template_offers_no_update_until_listed_again(scope):
    """SOS Kabul 4: gizli şablonda üç uç da 404 ve iz yok; `listed` geri gelince güncelleme ve kapatılan sürüm aynen."""
    def catalog(version: int, listed: bool) -> AssistantDefinitionsService:
        template = replace(V2["soz-satis"], version=version, listed=listed, verified=True)
        return AssistantDefinitionsService(scope.scope, {"soz-satis": template})
    old, hidden = AssistantDefinitionsService(scope.scope, V1), catalog(2, listed=False)
    owner, member = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye")
    async with made(scope) as m:
        a = await old.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        for actor, code in ((owner, ("template_update_none", 404)), (member, ("forbidden", 403)),
                            (scope.actor(scope.globex), ("assistant_not_found", 404))):
            for call in (hidden.template_update(actor, a.id), hidden.apply_template_update(actor, a.id, 2),
                         hidden.dismiss_template_update(actor, a.id, 2)):
                with pytest.raises(AppError) as e:
                    await call
                assert _code(e) == code
        assert await hidden.get(owner, a.id) == a                            # taslak ve şablon sürümü aynı
        assert await _template_audits(scope, a.id) == []

        await catalog(2, listed=True).dismiss_template_update(owner, a.id, 2)
        for svc in (catalog(3, listed=False), catalog(2, listed=True)):      # gizli; yeniden vitrinde ama kapatılmış
            with pytest.raises(AppError) as e:
                await svc.template_update(owner, a.id)
            assert _code(e) == ("template_update_none", 404)
        assert (await old.get(owner, a.id)).template_dismissed_version == 2
        assert (await catalog(3, listed=True).template_update(owner, a.id)).to_version == 3
        applied = await catalog(3, listed=True).apply_template_update(owner, a.id, 3)
        assert applied.template_version == 3
        assert await _template_audits(scope, a.id) == ["assistant.template_update_dismissed",
                                                       "assistant.template_applied"]
        for listed in (True, False):                                         # rozet vitrin düzenine bağlı değil
            assert is_verified(applied, await catalog(3, listed=listed).templates(owner))


async def test_retrieval_mode_for_harness(scope):
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1)
    owner = scope.actor()
    assert {m.value for m in RetrievalMode} == {"auto", "always"}
    assert Definition.from_dict({"model": "strong", "system_prompt": "x", "retrieval_mode": "gelecek"}).retrieval_mode \
        is RetrievalMode.ALWAYS                                             # saklı bilinmeyen değer
    old = Definition.from_dict({**STORED, "retrieval_mode": "routed"})                       # kalkan kip (AHD)
    assert old.retrieval_mode is RetrievalMode.AUTO and old.to_dict()["retrieval_mode"] == "auto"
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        assert (await svc.get(owner, a.id)).definition.retrieval_mode is RetrievalMode.ALWAYS   # anahtar yok
        auto = Definition("strong", "Ara ve cevapla.", ("search_documents",), retrieval_mode=RetrievalMode.AUTO)
        await svc.update(owner, a.id, a.name, None, auto, [])
        assert (await svc.get(owner, a.id)).definition.retrieval_mode is RetrievalMode.AUTO
        no_search = Definition("strong", "Hesapla.", ("calculate",), retrieval_mode=RetrievalMode.AUTO)
        u = await svc.update(owner, a.id, a.name, None, no_search, [])
        assert u.definition.retrieval_mode is RetrievalMode.ALWAYS
        assert (await svc.get(owner, a.id)).definition.retrieval_mode is RetrievalMode.ALWAYS


async def test_context_keep_pct_for_harness(scope):
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1)
    owner = scope.actor()
    low, high = CONTEXT_KEEP_PCT_RANGE
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        assert (await svc.get(owner, a.id)).definition.context_keep_pct is None            # kurumun ayarı
        kept = Definition("strong", "Ara ve cevapla.", ("search_documents",), context_keep_pct=high)
        await svc.update(owner, a.id, a.name, None, kept, [])
        assert (await svc.get(owner, a.id)).definition.context_keep_pct == high
        too_low = Definition("strong", "Ara ve cevapla.", ("search_documents",), context_keep_pct=low - 1)
        with pytest.raises(AppError) as e:
            await svc.update(owner, a.id, a.name, None, too_low, [])
        assert _code(e) == ("validation_error", 422)
        assert (await svc.get(owner, a.id)).definition.context_keep_pct == high
        cleared = Definition("strong", "Ara ve cevapla.", ("search_documents",))
        await svc.update(owner, a.id, a.name, None, cleared, [])
        assert (await svc.get(owner, a.id)).definition.context_keep_pct is None


async def test_sampling_for_harness(scope):
    schema = {"strong": (SamplingParam(SamplingName.TOP_K, True, 1, 100, 20),)}
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1, assistant_sampling=lambda t: schema)
    owner = scope.actor()
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        assert (await svc.get(owner, a.id)).definition.sampling == {}             # boş: model kendi önerisiyle
        kept = Definition("strong", "Ara ve cevapla.", ("search_documents",), sampling={"top_k": 40})
        await svc.update(owner, a.id, a.name, None, kept, [])
        assert (await svc.get(owner, a.id)).definition.sampling == {"top_k": 40}
        for bad in ({"top_k": 101}, {"top_p": 0.8}):
            wrong = Definition("strong", "Ara ve cevapla.", ("search_documents",), sampling=bad)
            with pytest.raises(AppError) as e:
                await svc.update(owner, a.id, a.name, None, wrong, [])
            assert _code(e) == ("validation_error", 422)
            assert e.value.details == [{"field": f"sampling.{next(iter(bad))}", "issue": "invalid"}]
        assert (await svc.get(owner, a.id)).definition.sampling == {"top_k": 40}


async def test_reasoning_for_harness(scope):
    """RE: kayıtta rolün modelinin listesi; boş seviye parmak izini değiştirmez (K1)."""
    e = ReasoningEffort
    specs = {"strong": ReasoningSpec((e.NONE, e.LOW, e.HIGH), e.NONE, e.HIGH), "medium": None}
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1, assistant_reasoning=lambda t: specs)
    owner = scope.actor()
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        stored = (await svc.get(owner, a.id)).definition
        assert stored.reasoning_effort is None                                   # boş: gönderilmez
        same = Definition("strong", stored.system_prompt, stored.tools, retrieval_mode=stored.retrieval_mode)
        await svc.update(owner, a.id, a.name, None, same, [])
        assert fingerprint((await svc.get(owner, a.id)).definition, []) == fingerprint(stored, [])
        kept = Definition("strong", "Ara ve cevapla.", ("search_documents",), reasoning_effort=e.HIGH,
                          voice=VoiceChannel("ebru", reasoning_effort=e.NONE))
        await svc.update(owner, a.id, a.name, None, kept, [])
        got = (await svc.get(owner, a.id)).definition
        assert (got.reasoning_effort, got.voice and got.voice.reasoning_effort) == (e.HIGH, e.NONE)
        for bad, field in ((replace(kept, reasoning_effort=e.XHIGH), "reasoning_effort"),
                           (replace(kept, model="medium"), "reasoning_effort"),
                           (replace(kept, voice=VoiceChannel("ebru", reasoning_effort=e.MAX)),
                            "voice.reasoning_effort")):
            with pytest.raises(AppError) as err:
                await svc.update(owner, a.id, a.name, None, bad, [])
            assert _code(err) == ("validation_error", 422)
            assert err.value.details == [{"field": field, "issue": "unsupported"}]
        assert (await svc.get(owner, a.id)).definition == got                     # reddedilen yazım iz bırakmaz


async def test_web_search_tool_and_verified_badge(scope):
    verified = {"soz-satis": replace(V1["soz-satis"], verified=True)}
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, verified)
    owner = scope.actor()
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        assert is_verified(a, verified)                                     # şablondakiyle aynı tanım
        web = replace(a.definition, tools=("search_documents", "web_search", "create_presentation"))
        u = await svc.update(owner, a.id, a.name, None, web, [])
        assert (await svc.get(owner, a.id)).definition.tools == ("search_documents", "web_search", "create_presentation")
        assert not is_verified(u, verified)                                 # araç listesi değişti: rozet düşer
        back = await svc.update(owner, a.id, a.name, None, a.definition, [])
        assert is_verified(back, verified)
        with pytest.raises(AppError) as e:
            await svc.update(owner, a.id, a.name, None, replace(a.definition, tools=("web_fetch",)), [])
        assert _code(e) == ("validation_error", 422)


# PY öncesi kaydedilmiş tanım sözlüğü (JSONB biçimi) ve PY öncesi kodun bu girdilerde verdiği parmak izleri
STORED = {"model": "strong", "system_prompt": "Adım adım çalış.", "tools": ["search_documents"], "temperature": 0.2,
          "output_format": "markdown", "max_tool_calls": 8, "skills": [], "mcp": [], "stream": True,
          "mcp_write": False, "code_exec": False, "api_write": "off", "api_auto_tools": [], "delegates": []}
COLLECTION = "00000000-0000-0000-0000-000000000001"
STORED_FINGERPRINT = "25983f10d79770c382a0c63e3f266b423fb78ad5c93d69814ea90d243e62e030"
PLANNING_FINGERPRINT = "854d5f94d877e9510a67b9f616ae8981d7408a98bb51e598ac1e5b2c4c03f0e2"     # `planning: true`


def test_plan_fields_keep_old_fingerprints_and_legacy_planning_changes_it():
    """TESLİM NOTU 3: plan anahtarı olmayan tanımın parmak izi aynı; `planning: true` tanım `plan_mode: when_needed`
    yazılır, parmak izi değişir (K3'ün sonucu: yayınlanmamış değişiklik görünür, yayından önce yeniden değerlendirme)."""
    plain = Definition.from_dict(STORED)
    assert plain.to_dict() == STORED and fingerprint(plain, [COLLECTION]) == STORED_FINGERPRINT
    legacy = Definition.from_dict({**STORED, "planning": True})
    assert legacy.plan_mode is PlanMode.WHEN_NEEDED and not hasattr(legacy, "planning")
    assert legacy.to_dict() == {**STORED, "plan_mode": "when_needed"}
    assert fingerprint(legacy, [COLLECTION]) != PLANNING_FINGERPRINT
    assert fingerprint(legacy, [COLLECTION]) == fingerprint(
        Definition.from_dict({**STORED, "plan_mode": "when_needed"}), [COLLECTION])


async def test_plan_mode_and_workflow_for_harness(scope):
    svc: AssistantDefinitions = AssistantDefinitionsService(scope.scope, V1)
    owner = scope.actor()
    async with made(scope) as m:
        a = await svc.create(owner, "soz-satis", f"Satış {uuid4().hex[:6]}", [], None, None)
        m.track(scope.acme, a.id)
        got = (await svc.get(owner, a.id)).definition
        assert (got.plan_mode, got.workflow) == (PlanMode.OFF, ())
        rows = (WorkflowStep("Etkilenen sistemleri bul", required=True), WorkflowStep("Raporu yaz"))
        planned = Definition("strong", "Adım adım çalış.", (), plan_mode=PlanMode.ALWAYS, workflow=rows,
                             plan_approval=True)
        await svc.update(owner, a.id, a.name, None, planned, [])
        got = (await svc.get(owner, a.id)).definition
        assert (got.plan_mode, got.workflow, got.plan_approval) == (PlanMode.ALWAYS, rows, True)
        for bad in ({"workflow": rows}, {"plan_approval": True}):
            with pytest.raises(AppError) as e:
                await svc.update(owner, a.id, a.name, None, Definition("strong", "Adım adım çalış.", (), **bad), [])
            assert _code(e) == ("validation_error", 422)
        assert (await svc.get(owner, a.id)).definition.workflow == rows
        # Satır sınırı kurumun `plan_steps_per_run` kısıtı (8; tavan 20'nin altında): 9 satır 422, taslak değişmez
        many = tuple(WorkflowStep(f"Adım {i}") for i in range(9))
        with pytest.raises(AppError) as e:
            await svc.update(owner, a.id, a.name, None, replace(planned, workflow=many), [])
        assert _code(e) == ("validation_error", 422) and e.value.details == [{"field": "workflow", "issue": "max:8"}]
        assert (await svc.get(owner, a.id)).definition.workflow == rows
        legacy = Definition.from_dict({**STORED, "planning": True})
        await svc.update(owner, a.id, a.name, None, legacy, [])
        got = (await svc.get(owner, a.id)).definition
        assert (got.plan_mode, got.workflow) == (PlanMode.WHEN_NEEDED, ())
