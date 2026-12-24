"""Kurumun sohbette resim anahtarı (GR, TL K4): kurum ayarlarını değiştiren (`platform.settings.manage`, Ayarlar ›
Kurum) görsel girdiyi kurumun bütün yollarında açar ya da kapatır. Değer platformun kısıt mekanizmasında
(`image_input_allowed`, kurumun kararı; önerilen varsayılan açık); iz `kurum:<kişi>`, gerekçe isteğe bağlı, değişiklik
`limit.changed` olarak aynı işlemde `audit_log`'da. Operatör değiştiremez (`TENANT_DECIDED`). Okuma `/tenants/me`
kısıtlarından; yaptırım agent-service'te her istekte ve harness'te her koşuda değeri yeniden okur."""
from __future__ import annotations

from hisar_core.identity import Principal
from hisar_core.limits import Limit, tenant_trace
from hisar_core.permissions import Perm
from modules.conversations.ports import ConversationsScope


class ImageInputSettingsService:
    def __init__(self, scope: ConversationsScope) -> None:
        self._scope = scope

    async def set(self, actor: Principal, *, allowed: bool, reason: str | None) -> bool:
        """Anahtarı yazar, kurumun yeni değerini döner. İzin kapsam açılmadan önce denetlenir."""
        actor.require(Perm.SETTINGS_MANAGE)
        by, why = tenant_trace(actor.subject, reason)
        async with self._scope(actor.tenant_id) as uow:
            await uow.limits.change(actor.tenant_id, Limit.IMAGE_INPUT_ALLOWED, int(allowed), by, why,
                                    within_bounds=True)
            return await uow.limits.get(actor.tenant_id, Limit.IMAGE_INPUT_ALLOWED) == 1
