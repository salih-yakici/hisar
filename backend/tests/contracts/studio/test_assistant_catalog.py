"""studio `AssistantCatalog` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness şuna dayanır:
- `assistant:<ad>` (sürüm yok) yayımlı sürümü, sayı o sürümü, `"test"` test etiketini, `"draft"` taslağı ve güncel
  koleksiyon bağlarını verir; yayın yoksa ya da ad bilinmiyorsa None;
- sürüm, yayın anındaki koleksiyonları ve skill anlık görüntüsünü taşır;
- genel asistan ayarı ve kurum talimatı ayarlanmamışsa (açık, "") ve "";
- kurum skill'lerinden yalnızca istenen ve yayımlanmış olanlar döner;
- başka kiracının asistanı görünmez.
"""
import uuid

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.assistants import Definition
from hisar_core.db import tenant_session
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.contract import AssistantCatalog
from portal_api.domain.skill import SkillContent
from portal_api.repositories.agent_settings import PgAgentSettingsRepository
from portal_api.repositories.assistants import PgAssistantRepository
from portal_api.repositories.general_assistant import PgGeneralAssistantRepository
from portal_api.repositories.skills import PgSkillRepository
from tests.contracts.studio.fakes import FakeAssistantCatalog

DRAFT = Definition("strong", "Taslak talimat", ())
V1 = Definition("strong", "Birinci sürüm", ())
V2 = Definition("medium", "İkinci sürüm (test)", ())
FP = "a" * 64
SNAPSHOT = {"belge-ozeti": {"version": "1"}}
SKILL = SkillContent("Rapor", "Aylık rapor biçimi", "bicim", "Genel", "Başlık + üç madde")


@pytest.fixture(params=["sahte", "postgres"])
async def seeded(request, app_engine, tenants):
    """Bir asistan: taslak + v1 (yayın, koleksiyon + skill anlık görüntüsü) + v2 (yalnızca test). Kurum ayarları ve bir
    yayımlı kurum skill'i. → (katalog, kiracı, öteki kiracı, asistan adı, koleksiyon, skill adı)"""
    acme, globex = tenants["acme"], tenants["globex"]
    t, col = acme["tenant"], acme["collection"]
    slug, skill = f"soz-{uuid.uuid4().hex[:6]}", f"rapor-{uuid.uuid4().hex[:6]}"
    if request.param == "sahte":
        catalog = FakeAssistantCatalog()
        catalog.add(t, slug, "Sözleşme", DRAFT, links=(col,), versions={1: (V1, (col,), SNAPSHOT), 2: (V2, (), {})},
                    published=1, test=2)
        catalog.general_settings[t] = (False, "Kısa yaz")
        catalog.instructions[t] = "Kurum talimatı"
        catalog.skills[(t, skill)] = SKILL.as_skill(skill, 1)
        yield catalog, t, globex["tenant"], slug, col, skill
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, t) as s:
        repo = PgAssistantRepository(s, t)
        aid = await repo.create(slug, "Sözleşme", None, None, None, DRAFT, None)
        await repo.set_collections(aid, (col,))
        await repo.add_version(aid, V1, (col,), SNAPSHOT, FP, "v1", "test", target="all")
        await repo.add_version(aid, V2, (), {}, FP, "v2", "test", target="test")
        await PgGeneralAssistantRepository(s, t).save(False, "Kısa yaz", "test")
        await PgAgentSettingsRepository(s, t).save("Kurum talimatı", "test")
        skills = PgSkillRepository(s, t)
        await skills.create(skill, SKILL, "test")
        await skills.add_version(skill, SKILL, "ilk", 0, "test")
    yield PgAssistantCatalog(sessions), t, globex["tenant"], slug, col, skill
    async with tenant_session(sessions, t) as s:                # öteki testler varsayılanı görsün
        await PgGeneralAssistantRepository(s, t).save(True, "", "test")
        await PgAgentSettingsRepository(s, t).save("", "test")
        await PgAssistantRepository(s, t).delete(aid)


async def test_version_selection(seeded):
    catalog, t, _other, slug, col, _skill = seeded
    c: AssistantCatalog = catalog
    published = await c.get(t, slug)
    assert (published.definition, published.collection_ids, published.skills_snapshot) == (V1, (col,), SNAPSHOT)
    assert (await c.get(t, slug, 1)).definition == V1
    assert (await c.get(t, slug, 2)).definition == V2                    # sayı: o sürüm, yayın olmasa da
    assert (await c.get(t, slug, "test")).definition == V2
    draft = await c.get(t, slug, "draft")
    assert (draft.definition, draft.collection_ids, draft.name) == (DRAFT, (col,), "Sözleşme")


async def test_unknown_or_other_tenant_is_none(seeded):
    catalog, t, other, slug, _col, _skill = seeded
    for version in (None, 1, "test", "draft"):
        assert await catalog.get(t, "olmayan-asistan", version) is None
        assert await catalog.get(other, slug, version) is None


async def test_tenant_settings_and_published_skills(seeded):
    catalog, t, other, _slug, _col, skill = seeded
    assert await catalog.general(t) == (False, "Kısa yaz")
    assert await catalog.tenant_instructions(t) == "Kurum talimatı"
    got = await catalog.tenant_skills(t, (skill, "olmayan-skill"))
    assert set(got) == {skill} and (got[skill].instruction, got[skill].version) == ("Başlık + üç madde", 1)
    assert await catalog.tenant_skills(t, ()) == {}
    assert await catalog.tenant_skills(other, (skill,)) == {}
