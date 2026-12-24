"""Kurumun sunum anahtarı (GY 9e, ADR-108 GY eki): kurum sunum şablonlarını yöneten (`docgen.templates.manage`)
sunum hazırlamayı kurumun bütün asistanlarında açar ya da kapatır. Değer platformun kısıt mekanizmasında
(`presentations_allowed`, kurumun kararı); iz `kurum:<kişi>`, gerekçe isteğe bağlı. Okuma `/tenants/me` kısıtlarından;
araç kurulumu (harness) değeri her koşuda okur."""
from __future__ import annotations

from hisar_core.identity import Principal
from hisar_core.limits import Limit, tenant_trace
from hisar_core.permissions import Perm
from modules.docgen.ports import DocgenScope


class PresentationSettingsService:
    def __init__(self, scope: DocgenScope) -> None:
        self._scope = scope

    async def set(self, actor: Principal, *, allowed: bool, reason: str | None) -> bool:
        """Anahtarı yazar, kurumun yeni değerini döner. İzin kapsam açılmadan önce denetlenir."""
        actor.require(Perm.DOCGEN_TEMPLATES_MANAGE)
        by, why = tenant_trace(actor.subject, reason)
        async with self._scope(actor.tenant_id) as uow:
            await uow.allow_presentations(allowed=allowed, by=by, reason=why)
            return (await uow.effective_limits())[Limit.PRESENTATIONS_ALLOWED] == 1
