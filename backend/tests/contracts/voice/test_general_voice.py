"""voice `VoiceAccess` görüşme sesi soruları (GSS; ANAYASA §9 sözleşme testi): `call_voice` ve `unfit_for_general`.
Aynı test sahte kapsama (`FakeWorld` → `FakeVoiceAccess`, `world.voice_presets`) ve gerçek Postgres'e (kurumun işlemi
`tenant_session` + `PgVoiceTables(..., presets=...)`; bileşimin `partial` bağlamasıyla aynı; RLS) karşı koşar; kurum
sesleri iki tarafta kütüphanenin kendi yazma yüzüyle kurulur. Hazır ses bilgisi deponun gerçek kataloğundan
(`load_presets`, açılışta bileşimin okuduğu yol).

Kullanıcı tarafı (studio ayarı ve portal bileti, adım 3) şuna dayanır:
- örneksiz hazır ses görüşmede görüşme sesine (`duru`) çözülür, öteki kimlikler aynen (kayıt defteri kapalıyken de);
- genel sohbete uygun: örnekli hazır ses ve bu kurumun onaylı, gruba kısıtsız sesi (`allowed_keys` dolu olsa da);
  öteki her durum bir iç neden kodu (security şart 1 dalları), başka kurumun sesi bilinmeyenle aynı (`not_found`);
- kurulum seslendiremiyorsa her ses için önce `unavailable` (sesten bağımsız);
- hazır ses bilgisi bağlanmamış kapsamda iki soru da hata verir (sessiz boş sonuç yok).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.db import tenant_session
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.adapters.pg_library import PgVoiceStore
from modules.voice.adapters.pg_tables import PgVoiceTables
from modules.voice.adapters.yaml_voices import load_presets
from modules.voice.contract import CALL_VOICE, DEFAULT_VOICE, VoiceAccess, VoiceDraft, VoiceUnfitReason
from tests.contracts.voice.fakes import FakeVoiceStore

PRESETS = load_presets(INFRA_DIR.parent / "catalog" / "voices", "voxcpm", registry=True)
R = VoiceUnfitReason


def _store(side):
    if side.fake:
        side.world.voice_store = FakeVoiceStore()
        return side.world.voice_store
    return PgVoiceStore(side.sessions, PgAuditLog)


def _access(side, presets):
    """Kurumun işleminde `VoiceAccess`; hazır ses bilgisi bağlı."""
    @asynccontextmanager
    async def opened(tenant):
        if side.fake:
            side.world.voice_presets = presets
            async with side.scope(tenant) as uow:
                yield uow.voices
        else:
            async with tenant_session(side.sessions, tenant) as s:
                yield PgVoiceTables(s, tenant, presets=presets).access
    return opened


class _Voices:
    """Kütüphanenin yazma yüzüyle istenen durumda kurum sesi; sonda Postgres'ten silinir."""

    def __init__(self, store) -> None:
        self.store, self.made = store, []

    async def draft(self, tenant, keys=()):
        v = await self.store.create(tenant, VoiceDraft(f"Ses {uuid4().hex[:8]}", "Ayşe", "", keys), "kc-acme")
        self.made.append((tenant, v.id))
        return v.id

    async def designed(self, tenant, status="approval_pending", groups=(), keys=()):
        vid = uuid4()
        await self.store.create_designed(tenant, vid, VoiceDraft(f"Ses {uuid4().hex[:8]}", "Yapay ses", "", keys),
                                         "female", f"hv{uuid4().hex[:12]}", f"{tenant}/voices/{vid}.wav", 10.0,
                                         "kc-acme")
        self.made.append((tenant, vid))
        path = {"approval_pending": (), "approved": ("approved",), "suspended": ("approved", "suspended"),
                "revoked": ("approved", "revoked")}[status]
        before = "approval_pending"
        for step in path:
            await self.store.transition(tenant, vid, (before,), step, "kc-onay", f"voice.{step}")
            before = step
        if groups:
            await self.store.set_access(tenant, vid, groups, "kc-acme")
        return vid

    async def remove(self):
        for tenant, vid in self.made:
            record = await self.store.record(tenant, vid)
            if record is not None:
                await self.store.delete(tenant, vid, (record.profile.status,), "kc-acme")


async def test_call_voice_resolves_only_the_sampleless_preset(scope):
    side = scope
    for presets in (PRESETS, replace(PRESETS, ready=False)):          # kayıt defteri kapalıyken de (şart 12)
        async with _access(side, presets)(side.acme) as access:
            voices: VoiceAccess = access
            assert await voices.call_voice(DEFAULT_VOICE) == CALL_VOICE == "duru"
            clone = str(uuid4())
            assert [await voices.call_voice(v) for v in ("duru", "ebru", clone, "yok")] == ["duru", "ebru", clone,
                                                                                            "yok"]


async def test_unfit_for_general_covers_every_branch(scope):
    side = scope
    voices = _Voices(_store(side))
    try:
        draft = await voices.draft(side.acme)
        consent = await voices.draft(side.acme)
        await voices.store.open_consent(side.acme, consent, uuid4(), b"h" * 32, "cümle", "v1",
                                        datetime.now(UTC) + timedelta(hours=1), "kc-acme")
        pending = await voices.designed(side.acme)
        approved = await voices.designed(side.acme, "approved")
        keyed = await voices.designed(side.acme, "approved", keys=("ivr",))         # anahtar listesi dolu, grupsuz
        grouped = await voices.designed(side.acme, "approved", groups=("ik",))
        suspended = await voices.designed(side.acme, "suspended")
        revoked = await voices.designed(side.acme, "revoked")
        other = await voices.designed(side.globex, "approved")                        # başka kurumun grupsuz sesi
        expected = {
            DEFAULT_VOICE: R.SAMPLELESS, "duru": None, "ebru": None, "yok": R.NOT_FOUND, str(uuid4()): R.NOT_FOUND,
            str(draft): R.NOT_APPROVED, str(consent): R.NOT_APPROVED, str(pending): R.NOT_APPROVED,
            str(approved): None, str(keyed): None, str(grouped): R.RESTRICTED, str(suspended): R.NOT_APPROVED,
            str(revoked): R.NOT_APPROVED, str(other): R.NOT_FOUND,
        }
        async with _access(side, PRESETS)(side.acme) as access:
            assert {v: await access.unfit_for_general(v) for v in expected} == expected
        async with _access(side, PRESETS)(side.globex) as access:
            assert await access.unfit_for_general(str(other)) is None
            assert await access.unfit_for_general(str(approved)) == R.NOT_FOUND
        async with _access(side, replace(PRESETS, ready=False))(side.acme) as access:   # kurulum seslendiremez
            assert {await access.unfit_for_general(v) for v in expected} == {R.UNAVAILABLE}
    finally:
        if not side.fake:
            await voices.remove()


async def test_questions_fail_loudly_when_presets_are_not_bound(scope):
    """Bileşim bağlamadıysa (ör. hazır ses bilgisi olmayan kapsam) sessiz sonuç yok; `groups` aynen çalışır."""
    side = scope
    async with side.scope(side.acme) as uow:
        assert isinstance(await uow.voices.groups(), dict)
        with pytest.raises(RuntimeError, match="bağlanmadı"):
            await uow.voices.call_voice(DEFAULT_VOICE)
        with pytest.raises(RuntimeError, match="bağlanmadı"):
            await uow.voices.unfit_for_general("duru")
