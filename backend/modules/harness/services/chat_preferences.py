"""Kişinin genel sohbet tercihi (GDS, ADR-026 eki): düşünme seviyesi. Kişinin bellek ayarıyla aynı kayıtta ayrı alan;
bellek anahtarlarından bağımsız. Boş = kurumun seçimi. Koşuda uygulanışı `assistant_resolver`'da."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.harness.ports import PREF_REASONING, MemoryScope
from modules.harness.services.long_memory import SETTINGS_KEY, settings_prefix
from modules.inference.contract import ReasoningEffort, ReasoningSpec, clean_reasoning
from modules.studio.contract import GENERAL_ROLE, checked_reasoning


class ChatPreferences:
    def __init__(self, scope: MemoryScope,
                 assistant_reasoning: Callable[[UUID], Mapping[str, ReasoningSpec | None]]) -> None:
        """`assistant_reasoning`: kiracı → rol → modelin düşünme yeteneği (RE; inference `available_models`)."""
        self._scope, self._reasoning = scope, assistant_reasoning

    async def reasoning(self, actor: Principal) -> ReasoningEffort | None:
        """Geçerli seçim; None = kurumun seçimi. Model değişip saklı seviye listeden çıktıysa da None: koşu da o zaman
        kurumun değerini uygular."""
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            saved = await uow.memory.reasoning_preference(settings_prefix(actor.tenant_id, actor.subject), SETTINGS_KEY)
        return clean_reasoning(saved, self._reasoning(actor.tenant_id).get(GENERAL_ROLE))

    async def save_reasoning(self, actor: Principal, effort: ReasoningEffort | None) -> ReasoningEffort | None:
        """Genel sohbetin rolünün modelinin listesinde olmayan 422; None seçimi kaldırır (kurumun seçimi)."""
        actor.require(Perm.CHAT_USE)
        kept = checked_reasoning(effort, self._reasoning(actor.tenant_id), GENERAL_ROLE, PREF_REASONING)
        async with self._scope(actor.tenant_id) as uow:
            await uow.memory.save_preferences(settings_prefix(actor.tenant_id, actor.subject), SETTINGS_KEY,
                                              {PREF_REASONING: kept})
            await uow.audit.append("chat.user_setting", resource="settings", actor_type="user",
                                   detail={"by": actor.subject, PREF_REASONING: kept})
        return kept
