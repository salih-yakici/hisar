"""Ses kütüphanesinde kullanır kademesi (YT3 K1, K9): kural tek yerde, saf. Portal (Ses Stüdyosu, seçici, sesli
görüşme bileti) ve genel ses API'si (voice-service; sesli görüşmenin seslendirmesi dahil) aynı kuralı uygular.

- **Portal kişisi** (anahtar meta verisinde `user`; yalnızca master key yazar, etkileşimli trafikte kurum
  belirtecinden): ses grupsuzsa kullanır; gruplu seste etkin grupları kesişmeli ya da yönetici (`manager`).
- **API anahtarı** (kişisiz): grupsuz seste bugünkü anahtar listesi (`allowed_keys`; boş = bütün anahtarlar). Gruplu
  ses API anahtarı kanalında kapalı (K1 a) — yalnızca anahtar adı listede açıkça yazılıysa (yöneticinin doğrudan
  verdiği izin) kullanılır.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol
from uuid import UUID

from hisar_core.resource_access import Grants, Level, level
from modules.platform.contract import ApiKeyIdentity

__all__ = ["VoiceAccess", "VoiceTablesFor", "may_use_voice"]


def may_use_voice(allowed_groups: tuple[str, ...], allowed_keys: tuple[str, ...], caller: ApiKeyIdentity) -> bool:
    if caller.metadata.get("user"):
        if not allowed_groups:
            return True
        manager = Level.USE if caller.metadata.get("manager") is True else None
        return level(caller.user_groups, Grants(allowed_groups), manager) is not None
    name = (caller.alias or "").split("/", 1)[-1]       # portalda görünen ad: LiteLLM takma adı "<kurum>/<ad>"
    if allowed_groups:
        return name in allowed_keys
    return not allowed_keys or name in allowed_keys


class VoiceAccess(Protocol):
    """Aynı işlemde kurum seslerinin kullanır grupları (studio bağımlılık uyarısı, YT3 K9)."""

    async def groups(self) -> Mapping[str, tuple[str, ...]]:
        """Gruba kısıtlı sesler: ses kimliği (asistan tanımındaki değer) → gruplar. Grupsuz ses listede yok."""
        ...


# (açık transaction, kiracı) → VoiceTables (.access: VoiceAccess, .group_refs: grup silmede sayım / temizlik). SQL
# modülün adaptörlerinde; bileşimin kiracı işlemi kurar.
VoiceTablesFor = Callable[[Any, UUID], Any]
