"""studio sözleşmesi: kurum ayarları — `GeneralAssistant` (genel asistan, ADR-037) ve `AgentInstructions` (kurum
talimatı, docs/19 §3.1) (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek servisler (`GeneralAssistantService`,
`AgentSettingsService`) sahte kapsamla (`FakeGeneralAssistant`, `FakeAgentSettings`) ve Postgres kapsamıyla
(`PgGeneralAssistantRepository`, `PgAgentSettingsRepository`) aynı testten geçer.

Kullanıcı tarafı — portal (Ayarlar, Sohbet ekranı) şuna dayanır:
- herkes okur (üye dahil: Sohbet ekranı genel asistan açık mı bilir); yalnızca `studio.assistants.manage` yazar,
  üyeye `forbidden` (403);
- kayıt kurum başına; talimat temizlenir (baş / son boşluk), boş talimat "" olur ve öyle kalır (varsayılan metne dönmez, AHD2); değiştiren kişinin e-postası
  (`changed_by`) ve zamanı döner;
- denetim kaydına içerik yazılmaz (yalnızca talimat var mı);
- GY: yetenek anahtarları herkese okunur, yalnızca gönderilen anahtar değişir, varsayılan web araması kapalı öbürleri
  açık; denetim ayrıntısında her anahtar ayrı alanda (web araması dahil) ve bağlı koleksiyon sayısı, içerik yok;
- RE: genel sohbetin düşünme seviyesi herkese okunur, varsayılan boş (gönderilmez; sunucu varsayılanı kapalı, K1);
  yalnızca gönderildiyse değişir (boş gönderilen boşaltır), anahtarlar ve talimat korunur; genel sohbetin rolünün
  modelinin listesinde olmayan `validation_error` (422, `reasoning_effort`) ve kayıt değişmez; kurum başına; denetim
  ayrıntısında seviye;
- GY: genel sohbete bağlı koleksiyonları yalnızca `studio.assistants.manage` okur ve yazar (üyeye 403); kurumda
  olmayan (başka kurumun) koleksiyon 404 `collection_not_found`, sınır üstü 422; bağ kurum başına;
- GSS: genel sohbet görüşmesinin sesi herkese okunur, varsayılan boş (görüşme sesi); yalnızca gönderildiyse değişir
  (boş gönderilen boşaltır); voice'un uygunluk sorusundan geçmeyen her ses (örneksiz, bilinmeyen, başka kurumun,
  taslak, rıza / onay bekleyen, askıda, geri çekilmiş, gruba kısıtlı; kurulum seslendiremiyorsa her ses) tek, ayırt
  etmeyen `validation_error` (422, `voice`) ve kayıt değişmez; `allowed_keys` dolu grupsuz ses uygun; denetim
  ayrıntısında yalnız ses kimliği; `voice_available` kurum düzeyinde (seçili ses sonradan kısıtlanırsa False, kurulum
  seslendiremiyorsa None). Hazır ses bilgisi Postgres tarafında bileşimin kendi bağlamasıyla (`tenant_scope`,
  `state.voice_presets`).
"""
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from apps.shared.wiring.transaction import tenant_scope
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import load_defaults
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.knowledge.contract import MAX_COLLECTIONS
from modules.studio.contract import AgentInstructions, GeneralAssistant, GeneralSwitch
from modules.studio.services.settings import AgentSettingsService, GeneralAssistantService
from modules.voice.contract import DEFAULT_VOICE
from tests.contracts.voice.test_general_voice import PRESETS, _store, _Voices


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
        restored = await svc.save(owner, enabled=True, instructions="")
    assert (restored.enabled, restored.instructions) == (True, "")
    assert (await svc.get(member)).instructions == ""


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


async def _audits(scope, tenant) -> list[dict]:
    """`general_assistant.changed` ayrıntıları, eskiden yeniye."""
    if scope.fake:
        return [d for t, a, _r, d in scope.world.audit if t == tenant and a == "general_assistant.changed"]
    async with tenant_session(scope.sessions, tenant) as s:
        return list((await s.execute(text("""SELECT detail FROM audit_log WHERE tenant_id = :t
                                              AND action = 'general_assistant.changed' ORDER BY id"""),
                                     {"t": tenant})).scalars())


async def test_general_switches_partial_update_and_content_free_audit(scope):
    svc: GeneralAssistant = GeneralAssistantService(scope.scope)
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    before = await svc.get(owner)
    assert before.switches() == {GeneralSwitch.CODE_EXEC: True, GeneralSwitch.FILE_UPLOAD: True,
                                 GeneralSwitch.DOCUMENTS: True, GeneralSwitch.USER_MEMORY: True,
                                 GeneralSwitch.WEB_SEARCH: False,                  # K1: web kapalı, öbürleri açık
                                 GeneralSwitch.PLAN_MODE_ALLOWED: True,            # göç B: plan modu açık
                                 GeneralSwitch.CHARTS: True, GeneralSwitch.PRESENTATIONS: True,   # göç C: açık
                                 GeneralSwitch.VOICE_CALL: False}                  # GSA K2: sesli görüşme kapalı
    try:
        saved = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                               switches={GeneralSwitch.WEB_SEARCH: True, GeneralSwitch.CODE_EXEC: False})
        assert (saved.web_search, saved.code_exec, saved.file_upload, saved.documents) == (True, False, True, True)
        again = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                               switches={GeneralSwitch.DOCUMENTS: False})
        assert (again.web_search, again.code_exec, again.documents) == (True, False, False)   # öbürleri korunur
        planless = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                                  switches={GeneralSwitch.PLAN_MODE_ALLOWED: False})
        assert planless == replace(again, plan_mode_allowed=False, changed_at=planless.changed_at)  # yalnız o
        again = planless
        chartless = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                                   switches={GeneralSwitch.CHARTS: False})
        assert chartless == replace(again, charts=False, changed_at=chartless.changed_at)        # göç C: yalnız o
        deckless = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                                  switches={GeneralSwitch.PRESENTATIONS: False})
        assert deckless == replace(chartless, presentations=False, changed_at=deckless.changed_at)
        voiced = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                                   switches={GeneralSwitch.VOICE_CALL: True})
        assert voiced == replace(deckless, voice_call=True, changed_at=voiced.changed_at)   # GSA: yalnız o
        again = await svc.save(owner, enabled=True, instructions="Gizli kurum talimatı",
                               switches={GeneralSwitch.CHARTS: False})       # yazılmayan anahtar değişmez
        assert again == replace(voiced, changed_at=again.changed_at) and again.voice_call is True
        assert await svc.get(member) == again                                   # üye anahtarları görür
        assert (await svc.get(scope.actor(scope.globex))).switches() == before.switches()    # kurum başına
        with pytest.raises(AppError) as e:
            await svc.save(member, enabled=True, instructions=None, switches={GeneralSwitch.WEB_SEARCH: False})
        assert (e.value.code, e.value.status) == ("forbidden", 403)
        with pytest.raises(AppError) as e:                                     # GSA şart 5: yalnızca yönetici
            await svc.save(member, enabled=True, instructions=None, switches={GeneralSwitch.VOICE_CALL: False})
        assert (e.value.code, e.value.status) == ("forbidden", 403)
        assert (await svc.get(owner)).voice_call is True                       # 403: değer değişmedi
        detail = (await _audits(scope, scope.acme))[-1]
        assert detail == {"enabled": True, "instructions": True, "name": False, "setup_state": "pending", "code_exec": False, "file_upload": True,
                          "documents": False, "user_memory": True, "web_search": True, "plan_mode_allowed": False,
                          "charts": False, "presentations": False, "voice_call": True, "reasoning_effort": None,
                          "voice": None, "collections": 0}
        assert (await _audits(scope, scope.acme))[-2]["voice_call"] is True             # GSA: ayrı alan, ayrı kayıt
        assert (await _audits(scope, scope.acme))[-3]["voice_call"] is False
        assert (await _audits(scope, scope.acme))[-4]["charts"] is False                # ayrı alan, ayrı kayıt
        assert "Gizli" not in str(detail)                                      # koşul 6: içerik yok
    finally:
        await svc.save(owner, enabled=True, instructions=None, switches=before.switches())
    assert (await svc.get(owner)).switches() == before.switches()


async def test_general_reasoning_effort_set_kept_cleared_and_checked(scope):
    e = ReasoningEffort
    specs = {"strong": ReasoningSpec((e.NONE, e.LOW, e.HIGH), e.NONE, e.HIGH)}         # genel sohbetin rolü strong
    svc: GeneralAssistant = GeneralAssistantService(scope.scope, lambda tenant_id: specs)
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    before = await svc.get(owner)
    assert before.reasoning_effort is None                                     # K1: boş, gönderilmez
    try:
        saved = await svc.save(owner, enabled=True, instructions="Talimat", reasoning_effort=e.LOW, reasoning_set=True)
        assert saved.reasoning_effort is e.LOW and await svc.get(member) == saved       # üye okur
        assert (await svc.get(scope.actor(scope.globex))).reasoning_effort is None      # kurum başına
        kept = await svc.save(owner, enabled=True, instructions="Talimat", switches={GeneralSwitch.CHARTS: False})
        assert (kept.reasoning_effort, kept.charts) == (e.LOW, False)           # gönderilmeyen seviye değişmez
        assert (await _audits(scope, scope.acme))[-1]["reasoning_effort"] == "low"
        for bad, s in ((e.XHIGH, specs), (e.NONE, {"strong": None})):          # listede yok / model yeteneksiz
            with pytest.raises(AppError) as err:
                await GeneralAssistantService(scope.scope, lambda tenant_id, s=s: s).save(
                    owner, enabled=False, instructions="x", reasoning_effort=bad, reasoning_set=True)
            assert (err.value.code, err.value.status) == ("validation_error", 422)
            assert err.value.details == [{"field": "reasoning_effort", "issue": "unsupported"}]
        assert await svc.get(owner) == kept                                    # reddedilen yazım iz bırakmaz
        with pytest.raises(AppError) as err:
            await svc.save(member, enabled=True, instructions=None, reasoning_effort=e.NONE, reasoning_set=True)
        assert (err.value.code, err.value.status) == ("forbidden", 403)
        cleared = await svc.save(owner, enabled=True, instructions="Talimat", reasoning_effort=None, reasoning_set=True)
        assert cleared.reasoning_effort is None and cleared.charts is False
    finally:
        await svc.save(owner, enabled=True, instructions=before.instructions, switches=before.switches(),
                       reasoning_effort=None, reasoning_set=True)
    assert await svc.get(owner) == replace(before, changed_by=(await svc.get(owner)).changed_by,
                                           changed_at=(await svc.get(owner)).changed_at)


async def test_general_collections_permission_tenant_and_limits(scope):
    svc: GeneralAssistant = GeneralAssistantService(scope.scope)
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    other_owner = scope.actor(scope.globex, subject=scope.subject(scope.globex))
    try:
        assert await svc.set_collections(owner, [scope.collection, scope.collection]) == (scope.collection,)
        assert await svc.collections(owner) == (scope.collection,)
        detail = (await _audits(scope, scope.acme))[-1]
        assert detail["collections"] == 1 and str(scope.collection) not in str(detail) and "Belgeler" not in str(detail)
        for call in (svc.collections(member), svc.set_collections(member, [])):    # koşul 8: izinsize 403
            with pytest.raises(AppError) as e:
                await call
            assert (e.value.code, e.value.status) == ("forbidden", 403)
        # koşul 1: başka kurumun koleksiyonu (ve olmayan) 404; başka kurum acme'nin bağını görmez
        for ids in ([scope.collection], [uuid.uuid4()]):
            with pytest.raises(AppError) as e:
                await svc.set_collections(other_owner, ids)
            assert (e.value.code, e.value.status) == ("collection_not_found", 404)
        assert await svc.collections(other_owner) == ()
        with pytest.raises(AppError) as e:
            await svc.set_collections(owner, [uuid.uuid4() for _ in range(MAX_COLLECTIONS + 1)])
        assert (e.value.code, e.value.status) == ("validation_error", 422)
        assert await svc.collections(owner) == (scope.collection,)             # reddedilen yazım iz bırakmaz
    finally:
        assert await svc.set_collections(owner, []) == ()


def _voiced(scope, presets=PRESETS):
    """Hazır ses bilgisi bağlı kapsam: sahte dünyada `voice_presets`, Postgres'te bileşimin `tenant_scope`'u (portal
    açılışındaki `state.voice_presets` ile aynı bağlama)."""
    if scope.fake:
        scope.world.voice_presets = presets
        return scope.scope
    return tenant_scope(SimpleNamespace(sessions=scope.sessions, limit_defaults=load_defaults(get_settings().limits_file),
                                        jobs_client=None, voice_presets=presets))


async def test_general_voice_checked_kept_cleared_and_audited(scope):
    svc: GeneralAssistant = GeneralAssistantService(_voiced(scope))
    owner, member = scope.actor(subject=scope.subject()), scope.actor(role=Role.MEMBER, subject="kc-uye")
    voices = _Voices(_store(scope))
    try:
        approved = str(await voices.designed(scope.acme, "approved"))
        keyed = str(await voices.designed(scope.acme, "approved", keys=("ivr",)))     # anahtar listesi dolu, grupsuz
        consent = await voices.draft(scope.acme)
        await voices.store.open_consent(scope.acme, consent, uuid.uuid4(), b"h" * 32, "cümle", "v1",
                                        datetime.now(UTC) + timedelta(hours=1), "kc-acme")
        refused = [DEFAULT_VOICE, "yok", str(uuid.uuid4()), str(await voices.draft(scope.acme)), str(consent),
                   str(await voices.designed(scope.acme)),
                   str(await voices.designed(scope.acme, "approved", groups=("ik",))),
                   str(await voices.designed(scope.acme, "suspended")),
                   str(await voices.designed(scope.acme, "revoked")),
                   str(await voices.designed(scope.globex, "approved"))]                 # başka kurumun grupsuz sesi
        assert (await svc.get(owner)).voice is None and await svc.voice_available(owner) is True
        for chosen in ("ebru", keyed, approved):
            saved = await svc.save(owner, enabled=True, instructions=None, voice=chosen, voice_set=True)
            assert saved.voice == chosen and await svc.voice_available(member) is True
        kept = await svc.save(owner, enabled=True, instructions=None, switches={GeneralSwitch.CHARTS: False})
        assert kept.voice == approved and await svc.get(member) == kept              # gönderilmeyen değişmez
        detail = (await _audits(scope, scope.acme))[-1]
        assert detail["voice"] == approved and "Ses " not in str(detail)            # şart 6: kimlik, ad değil
        refusals = set()
        for bad in refused:
            with pytest.raises(AppError) as e:
                await svc.save(owner, enabled=True, instructions=None, voice=bad, voice_set=True)
            refusals.add((e.value.code, e.value.status, e.value.message, str(e.value.details)))
        [(code, status, _message, details)] = refusals                              # tek, ayırt etmeyen ret
        assert (code, status, details) == ("validation_error", 422, str([{"field": "voice", "issue": "unsupported"}]))
        assert (await svc.get(owner)).voice == approved                              # reddedilen yazım iz bırakmaz
        with pytest.raises(AppError) as e:
            await svc.save(member, enabled=True, instructions=None, voice="ebru", voice_set=True)
        assert (e.value.code, e.value.status) == ("forbidden", 403)
        assert (await svc.get(scope.actor(scope.globex))).voice is None             # kurum başına
        await voices.store.set_access(scope.acme, uuid.UUID(approved), ("ik",), "kc-acme")   # sonradan kısıtlandı
        assert await svc.voice_available(owner) is False and await svc.voice_available(member) is False
        silent: GeneralAssistant = GeneralAssistantService(_voiced(scope, replace(PRESETS, ready=False)))
        assert await silent.voice_available(owner) is None                           # kurulum seslendiremez
        with pytest.raises(AppError) as e:
            await silent.save(owner, enabled=True, instructions=None, voice="duru", voice_set=True)
        assert (e.value.code, e.value.details) == ("validation_error", [{"field": "voice", "issue": "unsupported"}])
        svc = GeneralAssistantService(_voiced(scope))                               # sahte dünya ortak: yeniden bağla
        cleared = await svc.save(owner, enabled=True, instructions=None, voice=None, voice_set=True)
        assert cleared.voice is None and cleared.charts is False and await svc.voice_available(owner) is True
    finally:
        await svc.save(owner, enabled=True, instructions=None, switches={GeneralSwitch.CHARTS: True}, voice=None,
                       voice_set=True)
        if not scope.fake:
            await voices.remove()


async def test_stored_voice_that_became_unfit_does_not_block_other_fields(scope):
    """Teslim düzeltmesi: kayıtlı ses sonradan kısıtlanır / geri çekilirse ayarın öteki alanları yine kaydedilir —
    kayıtlıya eşit ses denetlenmez ve değişmez; farklı uygunsuz ses yine tek 422. Kurum sesi kimliği kanonik
    saklanır (büyük harf, tiresiz biçim → küçük harf tireli)."""
    svc: GeneralAssistant = GeneralAssistantService(_voiced(scope))
    owner = scope.actor(subject=scope.subject())
    voices = _Voices(_store(scope))
    try:
        grouped, revoked = await voices.designed(scope.acme, "approved"), await voices.designed(scope.acme, "approved")
        saved = await svc.save(owner, enabled=True, instructions=None, voice=grouped.hex.upper(), voice_set=True)
        assert saved.voice == str(grouped) and await svc.voice_available(owner) is True        # kanonik
        before = len(await _audits(scope, scope.acme))
        await voices.store.set_access(scope.acme, grouped, ("ik",), "kc-acme")               # sonradan kısıtlandı
        for sent in (str(grouped), str(grouped).upper(), None):                              # aynı ses ya da yok
            kwargs = {"voice": sent, "voice_set": True} if sent else {}
            kept = await svc.save(owner, enabled=True, instructions=None,
                                  switches={GeneralSwitch.CHARTS: False}, **kwargs)
            assert (kept.voice, kept.charts) == (str(grouped), False)
        assert await svc.voice_available(owner) is False                                     # bilet Duru'ya düşer
        assert {d["voice"] for d in (await _audits(scope, scope.acme))[before:]} == {str(grouped)}
        saved = await svc.save(owner, enabled=True, instructions=None, voice=str(revoked), voice_set=True)
        await voices.store.transition(scope.acme, revoked, ("approved",), "revoked", "kc-onay", "voice.revoked")
        kept = await svc.save(owner, enabled=False, instructions=None, voice=str(revoked), voice_set=True)
        assert (kept.voice, kept.enabled) == (str(revoked), False)                           # geri çekilmiş de
        with pytest.raises(AppError) as e:                                                   # farklı uygunsuz ses
            await svc.save(owner, enabled=True, instructions=None, voice=str(grouped), voice_set=True)
        assert (e.value.code, e.value.status, e.value.details) == (
            "validation_error", 422, [{"field": "voice", "issue": "unsupported"}])
        assert (await svc.get(owner)).voice == str(revoked)
    finally:
        await svc.save(owner, enabled=True, instructions=None, switches={GeneralSwitch.CHARTS: True}, voice=None,
                       voice_set=True)
        if not scope.fake:
            await voices.remove()
