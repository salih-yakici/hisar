"""voice `VoiceAccess`: kurum seslerinin kullanır grupları, çağıranın işleminde (ANAYASA §9 sözleşme testi; DZ3 A1).
Aynı test sahte kapsama (`FakeWorld` → `FakeVoiceAccess`, kütüphane `FakeVoiceStore`) ve gerçek kapsama
(`PgTenantScope` → `PgVoiceAccess`, kütüphane `PgVoiceStore`; RLS) karşı koşar; sesler iki tarafta kütüphanenin kendi
yazma yüzüyle kurulur.

Kullanıcı tarafı — studio'nun bağımlılık uyarısı (YT3 K9: asistanın sesi kişinin kullanamayacağı bir gruba kısıtlı mı)
şuna dayanır:
- yalnızca gruba kısıtlı sesler listede; anahtar sesin kimliği metin olarak (asistan tanımındaki değer), değer grupları;
- grupsuz ses ve geri çekilmiş ses listede yok; grupları kaldırılan ses listeden çıkar;
- başka kurumun sesleri görünmez.
"""
from __future__ import annotations

from uuid import uuid4

from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.adapters.pg_library import PgVoiceStore
from modules.voice.contract import VoiceAccess, VoiceDraft
from tests.contracts.voice.fakes import FakeVoiceStore


async def test_groups_of_restricted_voices(scope):
    side = scope
    if side.fake:
        store = side.world.voice_store = FakeVoiceStore()
    else:
        store = PgVoiceStore(side.sessions, PgAuditLog)
    made: list[tuple] = []

    async def voice(tenant, groups=()):
        v = await store.create(tenant, VoiceDraft(f"Ses {uuid4().hex[:8]}", "Ayşe"), "kc-acme")
        made.append((tenant, v.id))
        if groups:
            await store.set_access(tenant, v.id, groups, "kc-acme")
        return v.id
    try:
        restricted = await voice(side.acme, ("ik", "ik/bordro"))
        await voice(side.acme)                                                     # grupsuz
        revoked = await voice(side.acme, ("hukuk",))
        await store.transition(side.acme, revoked, ("draft",), "revoked", "kc-acme", "voice.revoked")
        cleared = await voice(side.acme, ("satis",))
        await store.set_access(side.acme, cleared, (), "kc-acme")
        await voice(side.globex, ("ik",))                                          # başka kurum
        async with side.scope(side.acme) as uow:
            access: VoiceAccess = uow.voices
            assert dict(await access.groups()) == {str(restricted): ("ik", "ik/bordro")}
        async with side.scope(side.globex) as uow:
            assert list((await uow.voices.groups()).values()) == [("ik",)]
    finally:
        if not side.fake:
            for tenant, voice_id in made:
                status = (await store.record(tenant, voice_id)).profile.status
                await store.delete(tenant, voice_id, (status,), "kc-acme")
