"""studio sözleşmesi: kurum ayarları — `GeneralAssistant` (genel asistan, ADR-037) ve `AgentInstructions` (kurum
talimatı, docs/19 §3.1) (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek servisler (`GeneralAssistantService`,
`AgentSettingsService`) sahte kapsamla (`FakeGeneralAssistant`, `FakeAgentSettings`) ve Postgres kapsamıyla
(`PgGeneralAssistantRepository`, `PgAgentSettingsRepository`) aynı testten geçer.

Kullanıcı tarafı — portal (Ayarlar, Sohbet ekranı) şuna dayanır:
- herkes okur (üye dahil: Sohbet ekranı genel asistan açık mı bilir); yalnızca `studio.assistants.manage` yazar,
  üyeye `forbidden` (403);
- kayıt kurum başına; talimat temizlenir (baş / son boşluk), boş talimat "" olur; değiştiren kişinin e-postası
  (`changed_by`) ve zamanı döner;
- denetim kaydına içerik yazılmaz (yalnızca talimat var mı).
"""
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.contract import AgentInstructions, GeneralAssistant
from modules.studio.services.settings import AgentSettingsService, GeneralAssistantService


async def test_general_assistant_read_write_and_permission(scope):
    svc: GeneralAssistant = GeneralAssistantService(scope.scope)
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    other_before = await svc.get(scope.actor(scope.globex))
    try:
        saved = await svc.save(owner, enabled=False, instructions="  Kısa ve resmi yaz.  ")
        assert (saved.enabled, saved.instructions, saved.changed_by) == (False, "Kısa ve resmi yaz.",
                                                                          scope.email())
        assert saved.changed_at is not None
        assert await svc.get(member) == saved                            # üye okur
        assert await svc.get(scope.actor(scope.globex)) == other_before  # kurum başına
        with pytest.raises(AppError) as e:
            await svc.save(member, enabled=True, instructions="x")
        assert (e.value.code, e.value.status) == ("forbidden", 403)
        assert (await svc.get(owner)).instructions == "Kısa ve resmi yaz."   # reddedilen yazım iz bırakmaz
    finally:
        restored = await svc.save(owner, enabled=True, instructions=None)
    assert (restored.enabled, restored.instructions) == (True, "")


async def test_agent_instructions_read_write_and_permission(scope):
    svc: AgentInstructions = AgentSettingsService(scope.scope)
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    other_before = await svc.get(scope.actor(scope.globex))
    try:
        saved = await svc.save(owner, "\nKurum dili Türkçe.\n")
        assert (saved.instructions, saved.changed_by) == ("Kurum dili Türkçe.", scope.email())
        assert await svc.get(member) == saved
        assert await svc.get(scope.actor(scope.globex)) == other_before
        with pytest.raises(AppError) as e:
            await svc.save(member, "x")
        assert (e.value.code, e.value.status) == ("forbidden", 403)
        with pytest.raises(AppError) as e:
            await svc.save(owner, "x" * 100_000)
        assert (e.value.code, e.value.status) == ("validation_error", 422)
    finally:
        restored = await svc.save(owner, "")
    assert restored.instructions == ""
