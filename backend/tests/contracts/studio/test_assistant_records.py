"""studio sözleşmesi: kurum işlemindeki asistan kayıtları — `AssistantLookup`, `AssistantSlugs`,
`GeneralAssistantLookup` — ve kademe taşıyan kayıt `Granted` (ANAYASA §9 sözleşme testi; DZ3 A1). Depo sözleşmeleri
sahte kapsama (`FakeAssistants`, `FakeGeneralAssistant`; portal testlerinin dünyası) ve Postgres kapsamına
(`PgAssistantRepository`, `PgGeneralAssistantRepository`) karşı aynı testle koşar.

Kullanıcı tarafı — modüllerin dayandığı davranış:
- AssistantLookup (conversations: hedef var mı ve kısa adı; platform: kurum özeti; harness: OT O3 kapısı yayındaki
  sürümün bağlantıları): kendi kurumunun asistanı kimlikle bulunur, başka kurumunki ve bilinmeyen None; liste
  yalnızca kurumun asistanları; `version` yalnızca var olan yayın sürümünü (tanım ve koleksiyonlar donmuş) verir,
  başka kurumun asistanında None.
- AssistantSlugs (connections kurum kuralının asistan süzgeci): kurumun bütün kısa adları, başkasınınki yok.
- GeneralAssistantLookup (sohbet çağrısı, kurum özeti): satır yoksa açık ve varsayılan talimatla
  (AHD2); boş kaydedilen talimat boş kalır; kayıt kurum başına.
- Granted (studio `Assistant`, evaluation `EvalAssistant`, hisar_core `GrantedRecord`): `grants` dört kademeyi
  taşır; `access_level` / `require_level` bunu okur — kullanamayana 404 (varlık sızmaz), kademesi yetmeyene 403.
- require_guard_off_allowed (conversations taslakla deneme / sohbet, evaluation formdaki taslakla başlatma; KYR
  sürüm 5): "Koruma kapalı" taslak `studio.assistants.manage` ister, yoksa 403 `forbidden`; açık taslakta izin
  aranmaz.
"""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from hisar_core.resource_access import GrantedRecord, Grants, Level
from modules.evaluation.contract import EvalAssistant
from modules.studio.contract import (
    Assistant,
    AssistantLookup,
    AssistantSlugs,
    Definition,
    GeneralAssistantLookup,
    GeneralAssistantSettings,
    Granted,
    access_level,
    require_guard_off_allowed,
    require_level,
)
from tests.contracts.studio.support import DEF, made


async def test_assistant_lookup_is_tenant_scoped_and_versions_are_frozen(scope):
    async with made(scope) as m:
        mine = await m.new(publish=True)
        other = await m.new(scope.globex)
        async with scope.scope(scope.acme) as uow:                      # taslak sonradan değişir
            await uow.assistants.update(mine.id, mine.name, None, Definition("medium", "Yeni taslak", ()))
        async with scope.scope(scope.acme) as uow:
            lookup: AssistantLookup = uow.assistants
            got = await lookup.get(mine.id)
            assert (got.id, got.slug, got.definition.model) == (mine.id, mine.slug, "medium")
            assert got.published_version == 1
            assert await lookup.get(other.id) is None                   # başka kurumun asistanı
            assert await lookup.get(uuid4()) is None
            listed = {a.id for a in await lookup.list()}
            assert mine.id in listed and other.id not in listed
            v1 = await lookup.version(mine.id, 1)
            assert (v1.version, v1.definition, v1.collection_ids) == (1, DEF, ())   # yayın anındaki tanım
            assert await lookup.version(mine.id, 2) is None
            assert await lookup.version(other.id, 1) is None
        async with scope.scope(scope.globex) as uow:
            assert await uow.assistants.get(mine.id) is None
            assert await uow.assistants.version(mine.id, 1) is None


async def test_assistant_slugs_are_the_tenants(scope):
    async with made(scope) as m:
        a, b = await m.new(), await m.new()
        other = await m.new(scope.globex)
        async with scope.scope(scope.acme) as uow:
            slugs: AssistantSlugs = uow.assistants
            got = await slugs.slugs()
            assert isinstance(got, set) and {a.slug, b.slug} <= got and other.slug not in got


async def test_general_assistant_lookup_defaults_and_is_per_tenant(scope):
    async with scope.scope(scope.globex) as uow:
        lookup: GeneralAssistantLookup = uow.general_assistant
        before = await lookup.get()
    assert isinstance(before, GeneralAssistantSettings)
    try:
        async with scope.scope(scope.acme) as uow:
            await uow.general_assistant.save(enabled=False, instructions="Kısa yaz", actor="test")
        async with scope.scope(scope.acme) as uow:
            got = await uow.general_assistant.get()
            assert (got.enabled, got.instructions, got.changed_by) == (False, "Kısa yaz", "test")
        async with scope.scope(scope.globex) as uow:
            assert (await uow.general_assistant.get()) == before         # başka kurumu etkilemez
    finally:
        async with scope.scope(scope.acme) as uow:
            await uow.general_assistant.save(enabled=True, instructions="", actor="test")
            assert (await uow.general_assistant.get()).instructions == ""    # varsayılana dönmez
    if scope.fake:                                                       # satırsız kurum
        assert (before.enabled, before.instructions) == (True, GeneralAssistantSettings().instructions) != (True, "")


# --- Granted: saf veri sözleşmesi (uygulamalar kayıt türleri; sahte / gerçek ayrımı yok) ----------------------
GRANTS = Grants(allowed=("satis",), view=("izleme",), edit=("yazar",), delete=("sahip",))


def _records(grants: Grants) -> list[Granted]:
    now = datetime.now(UTC)
    return [Assistant(uuid4(), "a", "A", None, None, None, DEF, (), now, now, allowed_groups=grants.allowed,
                      view_groups=grants.view, edit_groups=grants.edit, delete_groups=grants.delete),
            EvalAssistant(uuid4(), (), None, None, None, grants),
            GrantedRecord("assistant", "a", "A", grants)]


def _member(groups: tuple[str, ...] = (), role: Role = Role.MEMBER) -> Principal:
    return Principal(uuid4(), Actor.USER, "kc-uye", role, groups)


@pytest.mark.parametrize("record", _records(GRANTS), ids=["studio", "evaluation", "core"])
def test_granted_records_carry_levels(record):
    assert record.grants == GRANTS
    for group, level in (("satis", Level.USE), ("izleme", Level.VIEW), ("yazar", Level.EDIT),
                         ("sahip", Level.DELETE)):
        assert access_level(_member((group,)), record) == level
    assert access_level(_member(("baska",)), record) is None
    assert require_level(_member(("yazar",)), record, Level.EDIT) is record
    with pytest.raises(AppError) as e:                                   # kullanamayan: varlık sızmaz
        require_level(_member(("baska",)), record, Level.USE)
    assert (e.value.code, e.value.status) == ("assistant_not_found", 404)
    with pytest.raises(AppError) as e:                                   # kullanır ama düzenleyemez
        require_level(_member(("satis",)), record, Level.EDIT)
    assert (e.value.code, e.value.status) == ("forbidden", 403)
    with pytest.raises(AppError) as e:
        require_level(_member(), None, Level.USE)
    assert e.value.status == 404


@pytest.mark.parametrize("record", _records(Grants()), ids=["studio", "evaluation", "core"])
def test_granted_empty_use_group_means_everyone(record):
    assert access_level(_member(), record) == Level.USE
    assert access_level(_member(role=Role.OWNER), record) >= Level.EDIT          # modül izni (studio.assistants.manage)


def test_guard_off_draft_requires_assistant_permission():
    drafter = Principal(uuid4(), Actor.USER, "kc-deneyen", Role.MEMBER,
                        permissions=frozenset({Perm.CHAT_USE.value, Perm.CHAT_DRAFT.value}))
    editor = Principal(uuid4(), Actor.USER, "kc-yazar", Role.MEMBER,
                       permissions=frozenset({Perm.CHAT_DRAFT.value, Perm.ASSISTANTS_MANAGE.value}))
    off = Definition("strong", "Taslak", (), guard_enabled=False)
    require_guard_off_allowed(drafter, DEF)                              # açık tanımda izin aranmaz
    require_guard_off_allowed(editor, off)                               # asistan izniyle kapalı geçer
    with pytest.raises(AppError) as e:
        require_guard_off_allowed(drafter, off)
    assert (e.value.code, e.value.status) == ("forbidden", 403)
