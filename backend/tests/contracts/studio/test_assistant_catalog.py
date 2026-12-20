"""studio `AssistantCatalog` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness şuna dayanır:
- `assistant:<ad>` (sürüm yok) yayımlı sürümü, sayı o sürümü, `"test"` test etiketini, `"draft"` taslağı ve güncel
  koleksiyon bağlarını verir; yayın yoksa ya da ad bilinmiyorsa None;
- sürüm, yayın anındaki koleksiyonları ve skill anlık görüntüsünü taşır;
- `general_settings` genel asistan ayarını (açık mı, kurum talimatı, anahtarlar) ve genel sohbete bağlı
  koleksiyonları verir, başka kurumda varsayılan ve yalnızca kendi bağı (Postgres tohumu); kurum talimatı
  ayarlanmamışsa "";
- kurum skill'lerinden yalnızca istenen ve yayımlanmış olanlar döner;
- başka kiracının asistanı görünmez;
- asistan listesinde (Agent Protocol) yalnızca yayımlılar, ad süzgeci büyük-küçük harf duyarsız, sıralama kararlı.
"""
import uuid

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.studio.adapters.pg_agent_settings import PgAgentSettingsRepository
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.adapters.pg_assistants import PgAssistantRepository
from modules.studio.adapters.pg_general_assistant import PgGeneralAssistantRepository
from modules.studio.adapters.pg_skills import PgSkillRepository
from modules.studio.contract import (
    AssistantCatalog,
    Definition,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
    GeneralSwitch,
    SkillContent,
)
from tests.contracts.studio.fakes import FakeAssistantCatalog
from tests.fixtures.db import seed_general_link

DRAFT = Definition("strong", "Taslak talimat", ())
V1 = Definition("strong", "Birinci sürüm", ())
V2 = Definition("medium", "İkinci sürüm (test)", ())
FP = "a" * 64
SNAPSHOT = {"document-summary": {"version": "1"}}
SKILL = SkillContent("Rapor", "Aylık rapor biçimi", "format", "Genel", "Başlık + üç madde")


@pytest.fixture(params=["sahte", "postgres"])
async def seeded(request, app_engine, tenants):
    """Bir asistan: taslak + v1 (yayın, koleksiyon + skill anlık görüntüsü) + v2 (yalnızca test). Kurum ayarları ve bir
    yayımlı kurum skill'i. → (katalog, kiracı, öteki kiracı, asistan adı, koleksiyon, skill adı, öteki kiracının
    genel sohbet bağı: sahtede yok, Postgres'te tohumun kesin değeri — kendi 'Sözleşmeler' koleksiyonu,
    `seed_general_link`)"""
    acme, globex = tenants["acme"], tenants["globex"]
    t, col = acme["tenant"], acme["collection"]
    slug, skill = f"soz-{uuid.uuid4().hex[:6]}", f"rapor-{uuid.uuid4().hex[:6]}"
    if request.param == "sahte":
        catalog = FakeAssistantCatalog()
        catalog.add(t, slug, "Sözleşme", DRAFT, links=(col,), versions={1: (V1, (col,), SNAPSHOT), 2: (V2, (), {})},
                    published=1, test=2)
        catalog.general_setups[t] = GeneralAssistantSetup(
            GeneralAssistantSettings(False, "Kısa yaz", web_search=True, code_exec=False, plan_mode_allowed=False,
                                     charts=False, voice_call=True),
            (col,))
        catalog.instructions[t] = "Kurum talimatı"
        catalog.skills[(t, skill)] = SKILL.as_skill(skill, 1)
        yield catalog, t, globex["tenant"], slug, col, skill, ()
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, t) as s:
        repo = PgAssistantRepository(s, t)
        aid = await repo.create(slug, "Sözleşme", None, None, None, DRAFT, None)
        await repo.set_collections(aid, (col,))
        await repo.add_version(aid, V1, (col,), SNAPSHOT, FP, "v1", "test", target="all")
        await repo.add_version(aid, V2, (), {}, FP, "v2", "test", target="test")
        general = PgGeneralAssistantRepository(s, t)
        await general.save(enabled=False, instructions="Kısa yaz", actor="test",
                           switches={GeneralSwitch.WEB_SEARCH: True, GeneralSwitch.CODE_EXEC: False,
                                     GeneralSwitch.PLAN_MODE_ALLOWED: False, GeneralSwitch.CHARTS: False,
                                     GeneralSwitch.VOICE_CALL: True})
        await general.set_collections((col,))
        await PgAgentSettingsRepository(s, t).save("Kurum talimatı", "test")
        skills = PgSkillRepository(s, t)
        await skills.create(skill, SKILL, "test")
        await skills.add_version(skill, SKILL, "ilk", 0, "test")
    yield PgAssistantCatalog(sessions), t, globex["tenant"], slug, col, skill, (globex["collection"],)
    async with tenant_session(sessions, t) as s:                # öteki testler varsayılanı görsün
        general = PgGeneralAssistantRepository(s, t)
        await general.save(enabled=True, instructions="", actor="test",
                           switches={GeneralSwitch.WEB_SEARCH: False, GeneralSwitch.CODE_EXEC: True,
                                     GeneralSwitch.PLAN_MODE_ALLOWED: True, GeneralSwitch.CHARTS: True,
                                     GeneralSwitch.VOICE_CALL: False})
        await general.set_collections(())
        await PgAgentSettingsRepository(s, t).save("", "test")
        await PgAssistantRepository(s, t).delete(aid)
    await seed_general_link(sessions, t)                        # tohum bağı geri (tests/fixtures/db.py)


async def test_version_selection(seeded):
    catalog, t, _other, slug, col, _skill, _links = seeded
    c: AssistantCatalog = catalog
    published = await c.get(t, slug)
    assert (published.definition, published.collection_ids, published.skills_snapshot) == (V1, (col,), SNAPSHOT)
    assert (await c.get(t, slug, 1)).definition == V1
    assert (await c.get(t, slug, 2)).definition == V2                    # sayı: o sürüm, yayın olmasa da
    assert (await c.get(t, slug, "test")).definition == V2
    draft = await c.get(t, slug, "draft")
    assert (draft.definition, draft.collection_ids, draft.name) == (DRAFT, (col,), "Sözleşme")


async def test_unknown_or_other_tenant_is_none(seeded):
    catalog, t, other, slug, _col, _skill, _links = seeded
    for version in (None, 1, "test", "draft"):
        assert await catalog.get(t, "olmayan-asistan", version) is None
        assert await catalog.get(other, slug, version) is None


async def test_tenant_settings_and_published_skills(seeded):
    catalog, t, other, _slug, col, skill, other_links = seeded
    setup = await catalog.general_settings(t)
    assert (setup.settings.enabled, setup.settings.instructions, setup.collection_ids) == (False, "Kısa yaz", (col,))
    assert setup.settings.switches() == {GeneralSwitch.CODE_EXEC: False, GeneralSwitch.FILE_UPLOAD: True,
                                         GeneralSwitch.DOCUMENTS: True, GeneralSwitch.USER_MEMORY: True,
                                         GeneralSwitch.WEB_SEARCH: True, GeneralSwitch.PLAN_MODE_ALLOWED: False,
                                         GeneralSwitch.CHARTS: False, GeneralSwitch.PRESENTATIONS: True,
                                         GeneralSwitch.VOICE_CALL: True}     # GSA: ses bileti bu yoldan okur
    other_setup = await catalog.general_settings(other)                  # başka kurum: varsayılan, yalnız kendi bağı
    assert other_setup.settings.switches() == GeneralAssistantSettings().switches()
    assert other_setup.collection_ids == other_links
    assert await catalog.tenant_instructions(t) == "Kurum talimatı"
    got = await catalog.tenant_skills(t, (skill, "olmayan-skill"))
    assert set(got) == {skill} and (got[skill].instruction, got[skill].version) == ("Başlık + üç madde", 1)
    assert await catalog.tenant_skills(t, ()) == {}
    assert await catalog.tenant_skills(other, (skill,)) == {}


@pytest.fixture(params=["sahte", "postgres"])
async def listed(request, app_engine, tenants):
    """Ortak ad belirteci taşıyan üç asistan: ikisi yayımlı (Alfa, Beta), biri yalnızca taslak (Gama). Kiracının
    başka asistanları belirteçle dışarıda kalır. → (katalog, kiracı, öteki kiracı, belirteç, kısa adlar)"""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    token = uuid.uuid4().hex[:6]
    slugs = {n: f"lst-{n.lower()}-{token}" for n in ("Alfa", "Beta", "Gama")}
    if request.param == "sahte":
        catalog = FakeAssistantCatalog()
        for n, slug in slugs.items():
            catalog.add(acme, slug, f"{n} İK {token}", DRAFT, versions={1: (V1, (), None)} if n != "Gama" else {},
                        published=1 if n != "Gama" else None, description=f"{n} açıklaması")
        yield catalog, acme, globex, token, slugs
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    ids = []
    async with tenant_session(sessions, acme) as s:
        repo = PgAssistantRepository(s, acme)
        for n, slug in slugs.items():
            aid = await repo.create(slug, f"{n} İK {token}", f"{n} açıklaması", None, None, DRAFT, None)
            ids.append(aid)
            if n != "Gama":
                await repo.add_version(aid, V1, (), {}, FP, "v1", "test", target="all")
    yield PgAssistantCatalog(sessions), acme, globex, token, slugs
    async with tenant_session(sessions, acme) as s:
        for aid in ids:
            await PgAssistantRepository(s, acme).delete(aid)


async def test_published_lists_only_published_with_filters_sort_and_paging(listed):
    catalog, t, other, token, slugs = listed
    c: AssistantCatalog = catalog
    got = await c.published(t, name=token.upper())                       # büyük-küçük harf duyarsız
    assert [a.slug for a in got] == [slugs["Alfa"], slugs["Beta"]]        # taslak (Gama) yok
    assert (got[0].name, got[0].description, got[0].version) == (f"Alfa İK {token}", "Alfa açıklaması", 1)
    assert got[0].created_at.tzinfo is not None
    assert [a.slug for a in await c.published(t, name=token, descending=True)] == [slugs["Beta"], slugs["Alfa"]]
    assert [a.slug for a in await c.published(t, name=token, limit=1, offset=1)] == [slugs["Beta"]]
    assert [a.slug for a in await c.published(t, slug=slugs["Beta"])] == [slugs["Beta"]]
    assert await c.published(t, slug=slugs["Gama"]) == []
    assert await c.count_published(t, token) == 2
    assert [a.slug for a in await c.published(t, name=f"alfa ik {token}")] == [slugs["Alfa"]]   # Türkçe İ
    assert await c.count_published(t, f"IK {token}") == 2 and await c.count_published(t, f"ık {token}") == 2
    assert await c.published(other, name=token) == [] and await c.count_published(other, token) == 0
