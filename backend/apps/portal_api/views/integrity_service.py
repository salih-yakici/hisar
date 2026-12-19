"""FK'sız bütünlük göstergesi (HS adım 3, TL önlemi): başka modüldeki silinmiş kayda işaret eden bağları sayar.

Modüller arası FK yerine olay + idempotent tüketici var; tüketici başarısız kalırsa ya da yazma silmeyle yarışırsa
yetim bağ oluşabilir. Bu iş onu **görünür kılar** (gösterge + alarm), kendiliğinden silmez: kök neden aranır
(süpürücüyle kapatmak yama olurdu, ANAYASA §1.1). Her modül yalnızca kendi kimliklerini verir (B1); karşılaştırma
burada yapılır, tablolar birleştirilmez.
"""
from __future__ import annotations

import logging
from uuid import UUID

from apps.shared.views.ports import ViewScope
from hisar_core import metrics
from modules.platform.ports import TenantDirectory
from modules.voice.contract import PhoneDirectory

log = logging.getLogger("hisar.integrity")
REFERENCES = ("assistant_collections.collection", "general_assistant_collections.collection",
              "conversations.assistant", "conversations.collection", "message_feedback.assistant",
              "message_feedback.collection", "evaluation.assistant", "assistants.guard_profile",
              "voice_phone_numbers.assistant")


class DanglingReferences:
    def __init__(self, directory: TenantDirectory, scope: ViewScope, phones: PhoneDirectory) -> None:
        self._dir, self._scope, self._phones = directory, scope, phones

    async def run(self) -> int:
        totals: dict[str, int] = dict.fromkeys(REFERENCES, 0)
        for tenant_id in await self._dir.tenant_ids():
            for reference, n in (await self.count(tenant_id)).items():
                totals[reference] += n
        metrics.observe_dangling(totals)
        if any(totals.values()):
            log.warning("integrity.dangling_references", extra={k.replace(".", "_"): v for k, v in totals.items() if v})
        return sum(totals.values())

    async def count(self, tenant_id: UUID) -> dict[str, int]:
        async with self._scope(tenant_id) as uow:
            assistants, linked = await uow.assistants.reference_ids()
            general_linked = set(await uow.general_assistant.collection_ids())      # GY: genel sohbetin bağı
            collections = await uow.collections.ids()
            conv_assistants, conv_collections = await uow.conversations.target_ids()
            fb_assistants, fb_collections = await uow.feedback.target_ids()
            eval_assistants = await uow.evals.assistant_ids()
            # KS: silinmiş koruma profiline bağlı asistan (yarış; çalışma kurum varsayılanına düşer, bozulmaz)
            guard_used = await uow.guard_references.profile_ids()
            guard_profiles = {p.id for p in await uow.guard_profiles.list()}
        # TEL (ADR-106): açık numaranın asistanı silinmiş (abonelik yok; çağrı anında red, operatör numarayı kapatır)
        phone_assistants = await self._phones.assistant_refs(tenant_id)
        return {"assistant_collections.collection": len(linked - collections),
                "general_assistant_collections.collection": len(general_linked - collections),
                "conversations.assistant": len(conv_assistants - assistants),
                "conversations.collection": len(conv_collections - collections),
                "message_feedback.assistant": len(fb_assistants - assistants),
                "message_feedback.collection": len(fb_collections - collections),
                "evaluation.assistant": len(eval_assistants - assistants),
                "assistants.guard_profile": len(guard_used - guard_profiles),
                "voice_phone_numbers.assistant": len(phone_assistants - assistants)}
