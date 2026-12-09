"""conversations'ın `StorageMasker` sözleşmesinin uygulaması (M5 K1 a): koruma kuralları platformun ve bugün portalda
(`domain/guardrails`), M6'da platform sözleşmesine geçer. Kurumun ayarından bağımsız: paketteki bütün desenler ve
kurumun kendi kuralları MASKE kipinde (ADR-033, ADR-036)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from modules.guard.contract import EntityRule, Pack
from modules.platform.contract import GuardrailSettings, preview


def mask_for_storage(settings: GuardrailSettings, pack: Pack, text: str, limit: int) -> str:
    """`limit`: saklanacak en çok karakter (soru konuları 1000; paylaşılan geri bildirim daha uzun)."""
    strict = replace(
        settings.with_pack(pack), enabled=True,
        entities={e.slug: EntityRule(True, "MASK") for e in pack.entities},
        custom=tuple(replace(c, action="MASK") for c in settings.custom),
    )
    return preview(strict, pack, text[:limit]).text[:limit]


class GuardrailStorageMasker:
    def __init__(self, pack: Pack) -> None:
        self._pack = pack

    async def for_tenant(self, uow: Any) -> Callable[[str, int], str]:
        stored = await uow.guardrails.get()
        settings = stored[0] if stored else GuardrailSettings.defaults(self._pack)
        return lambda text, limit: mask_for_storage(settings, self._pack, text, limit)
