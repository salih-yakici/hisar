"""Geçit resim kuralı (GR, ek katman): istek tarafının her aşamasında (kural, anlam, yönlendirme), kurum, profil,
"Koruma kapalı" ve "Korumayı tamamen kapat"tan önce ve onlardan bağımsız (ADR-104'e göre sıkılaştırma).

Sıra: adres ve rol (`domain/images.py`) → kurum çözülemedi → kurumun `image_input_allowed`'ı (her istekte okunur,
önbelleksiz) 1 değil. Kısıt okunamazsa resimli istek engellenir (arızada kapalı; hata `exc_info` ile loglanır).
Bu katman tek başına yeterli değil: resim-tek istekte LiteLLM korumayı hiç çağırmaz, servis erişilemezse istek
`fail_open` geçer; asıl yaptırım agent-service ve harness'ta.
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from uuid import UUID

from hisar_core.limits import Limit
from modules.guard.domain.images import ImageProblem, has_images, image_problem
from modules.guard.domain.messages import Row
from modules.guard.ports import GuardCheckScope

log = logging.getLogger("hisar.guard")


class ImageGate:
    def __init__(self, scope: GuardCheckScope) -> None:
        self._scope = scope

    async def problem(self, tenant_id: UUID | None, images: Sequence[object],
                      rows: Sequence[Row] | None) -> ImageProblem | None:
        """Resim yoksa ya da kurallara uyuyorsa `None`; değilse engel nedeni."""
        if not has_images(images, rows):
            return None
        if (found := image_problem(images, rows)) is not None:
            return found
        if tenant_id is None:
            return ImageProblem.NO_TENANT
        try:
            async with self._scope(tenant_id) as uow:
                allowed = (await uow.effective_limits())[Limit.IMAGE_INPUT_ALLOWED]
        except Exception:
            log.error("guard.image_limit_unreadable", exc_info=True, extra={"tenant_id": str(tenant_id)})
            return ImageProblem.UNREADABLE
        return None if allowed == 1 else ImageProblem.NOT_ALLOWED
