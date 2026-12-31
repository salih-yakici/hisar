"""studio sözleşmesi: skill deposu `TenantSkills` (ADR-045; ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek servis
(`SkillsService`) sahte kapsamla (`FakeSkills`; portal testlerinin dünyası) ve Postgres kapsamıyla
(`PgSkillRepository`) aynı testten geçer.

Kullanıcı tarafı — portal (Skill'ler ekranı, asistan formu) ve dört göz uygulayıcısı şuna dayanır:
- platform skill'leri salt okunur; asistan formunun listesi platform + kurumun yalnızca yayınlanmış skill'leri;
- kurum skill'i taslakta yazılır: kısa ad kuralı (422), platform ya da kurumda kullanılan kısa ad
  `skill_slug_taken` (409); yayınlanmış skill'in türü değişmez (422);
- yayın yeni ve değişmez sürüm; taslak yayınla aynıysa `nothing_to_publish` (409); sürümler yeni önce, olmayan
  sürüm `not_found` (404); geri dönüş eski içeriği yeni sürüm olarak yayınlar ve taslağı eşitler;
- boş (yalnız boşluk dahil) ek dosya oluşturma ve güncellemede kaydedilmez (422, dosya adıyla); kuraldan önce
  yayınlanmış boş dosyalı sürüme geri dönülür (TPD);
- tarama istem enjeksiyonu işaretlerini uyarı olarak verir (engel değil);
- kullanım: taslağında seçen ya da yayındaki sürümünde kopyası olan asistanlar, ada göre;
- başka kurumun skill'i `skill_not_found` (404); okuma `studio.skills.view`, yazma `studio.skills.manage` (403).
"""
from contextlib import suppress
from dataclasses import replace
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.contract import Definition, Skill, SkillContent, SkillDraft, SkillKind, TenantSkills
from modules.studio.services.skills import SkillsService
from tests.contracts.studio.support import made

PLATFORM = {"document-summary": Skill("document-summary", "Belge özeti", "Genel", "Belgeyi özetler", "Üç madde yaz.")}
DRAFT = SkillDraft("Aylık rapor", "Aylık rapor biçimi", "task", "Raporlama", "Başlık + üç madde.\nKaynak: "
                   "https://ornek.test/rehber", {"references/ornek.md": "Örnek rapor"})


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def test_tenant_skill_lifecycle(scope):
    svc: TenantSkills = SkillsService(scope.scope, PLATFORM)
    owner = scope.actor()
    slug = f"rapor-{uuid4().hex[:8]}"
    assert [s.slug for s in svc.platform()] == ["document-summary"]
    try:
        created = await svc.create(owner, slug, DRAFT)
        assert (created.slug, created.published_version, created.created_by) == (slug, None, "kc-acme")
        assert created.has_unpublished_changes and created.content.files == (("references/ornek.md", "Örnek rapor"),)
        assert slug in {s.slug for s in await svc.list(owner)} and (await svc.get(owner, slug)) == created
        assert slug not in {s.slug for s in await svc.available(owner)}                # yayınlanmamış
        assert "url" in {w.rule for w in await svc.scan(owner, slug)}
        for bad_slug, code in ((slug, ("skill_slug_taken", 409)), ("document-summary", ("skill_slug_taken", 409)),
                               ("Büyük Harf", ("validation_error", 422))):
            with pytest.raises(AppError) as e:
                await svc.create(owner, bad_slug, DRAFT)
            assert _code(e) == code

        v1 = await svc.publish(owner, slug, "İlk sürüm")
        assert (v1.published_version, v1.has_unpublished_changes) == (1, False)
        assert {"document-summary", slug} <= {s.slug for s in await svc.available(owner)}
        with pytest.raises(AppError) as e:
            await svc.publish(owner, slug, "not")
        assert _code(e) == ("nothing_to_publish", 409)
        with pytest.raises(AppError) as e:
            await svc.update(owner, slug, replace(DRAFT, kind="format", files={}))
        assert _code(e) == ("validation_error", 422)
        changed = await svc.update(owner, slug, replace(DRAFT, body="Başlık + beş madde."))
        assert changed.has_unpublished_changes and changed.published_version == 1
        await svc.publish(owner, slug, "İkinci")
        skill, versions = await svc.versions(owner, slug)
        assert skill.published_version == 2 and [v.version for v in versions] == [2, 1]
        first = await svc.version(owner, slug, 1)
        assert (first.note, first.published_by, first.warnings) == ("İlk sürüm", "kc-acme", 1)
        assert first.content.body.startswith("Başlık + üç madde.")
        with pytest.raises(AppError) as e:
            await svc.version(owner, slug, 9)
        assert _code(e) == ("not_found", 404)
        restored = await svc.restore(owner, slug, 1, None)
        assert (restored.published_version, restored.content) == (3, first.content)
        assert (await svc.version(owner, slug, 3)).note == "v1 sürümüne geri dönüldü"
        with pytest.raises(AppError) as e:
            await svc.restore(owner, slug, 9, None)
        assert _code(e) == ("not_found", 404)
    finally:
        with suppress(AppError):
            await svc.delete(owner, slug)
    with pytest.raises(AppError) as e:
        await svc.get(owner, slug)
    assert _code(e) == ("skill_not_found", 404)
    with pytest.raises(AppError) as e:
        await svc.delete(owner, slug)
    assert _code(e) == ("skill_not_found", 404)


@pytest.mark.parametrize("empty", ["", " \r\n\t "])
async def test_empty_file_is_not_saved_but_old_version_restores(scope, empty):
    svc: TenantSkills = SkillsService(scope.scope, PLATFORM)
    owner = scope.actor()
    slug = f"rapor-{uuid4().hex[:8]}"
    bad = replace(DRAFT, files={**DRAFT.files, "scripts/teklif.py": empty})
    message = "Dosya boş, içeriğini ekle ya da kaldır: scripts/teklif.py"
    with pytest.raises(AppError) as e:
        await svc.create(owner, slug, bad)
    assert (_code(e), e.value.message) == (("validation_error", 422), message)
    old = SkillContent(DRAFT.title, DRAFT.description, SkillKind.TASK, DRAFT.category, DRAFT.body,
                       (("scripts/teklif.py", empty),))
    async with scope.scope(scope.acme) as uow:                             # kuraldan önce kaydedilmiş skill
        await uow.skills.create(slug, old, owner.subject)
        await uow.skills.add_version(slug, old, "eski", 0, owner.subject)
    try:
        with pytest.raises(AppError) as e:
            await svc.update(owner, slug, bad)
        assert (_code(e), e.value.message) == (("validation_error", 422), message)
        assert (await svc.update(owner, slug, DRAFT)).content.files == tuple(DRAFT.files.items())
        await svc.publish(owner, slug, "dolu")
        restored = await svc.restore(owner, slug, 1, None)
        assert (restored.published_version, restored.content.files) == (3, old.files)
    finally:
        await svc.delete(owner, slug)


async def test_tenant_skill_isolation_permissions_and_usage(scope):
    svc: TenantSkills = SkillsService(scope.scope, PLATFORM)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    slug = f"rapor-{uuid4().hex[:8]}"
    await svc.create(owner, slug, DRAFT)
    try:
        await svc.publish(owner, slug, "not")
        for call in (svc.get(other, slug), svc.versions(other, slug), svc.usage(other, slug),
                     svc.publish(other, slug, "not"), svc.update(other, slug, DRAFT), svc.scan(other, slug)):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == ("skill_not_found", 404)
        assert slug not in {s.slug for s in await svc.list(other)}
        assert slug not in {s.slug for s in await svc.available(other)}
        assert slug in {s.slug for s in await svc.available(member)}                 # form listesi herkese
        for call in (svc.list(member), svc.create(member, f"x-{uuid4().hex[:6]}", DRAFT),
                     svc.delete(member, slug)):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == ("forbidden", 403)

        async with made(scope) as m:
            uses = Definition("strong", "Rapor yaz", (), skills=(slug,))
            b = await m.new(name=f"B kullanan {uuid4().hex[:6]}", definition=uses)
            a = await m.new(name=f"A yayında {uuid4().hex[:6]}", publish=False)
            async with scope.scope(scope.acme) as uow:                     # yayındaki kopyası (taslakta yok)
                await uow.assistants.add_version(a.id, a.definition, (), {slug: {"version": 1}}, "f" * 64, "v1",
                                                 "test")
            await m.new(name=f"C kullanmayan {uuid4().hex[:6]}")
            usage = await svc.usage(owner, slug)
            assert [(u.assistant_id, u.in_draft, u.published_skill_version) for u in usage] == [
                (str(a.id), False, 1), (str(b.id), True, None)]
    finally:
        await svc.delete(owner, slug)
