"""Koruma profilinin asistan kayıtlarındaki bağı (KS, §2): guard profili silmeden önce aynı işlemde sayar (bileşim aynı
oturumu verir; `group_references` deseni). Tanım alanı `guard_profile` (adım 12); taslak ve yayındaki tanım birlikte.
guard sözleşmesini içe aktarmaz (döngü yok)."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

# Koruma seçimi kurumun asistanındadır: şablon ve pazaryeri paketi bu tanım alanlarını taşımaz (KS, KYR)
GUARD_CHOICE_FIELDS = ("guard_profile", "semantic_guard", "guard_enabled")


class GuardProfileReferences(Protocol):
    async def count(self, profile_id: UUID) -> int:
        """Taslak ya da yayındaki tanımı bu profili kullanan asistan sayısı (bu kurumda)."""
        ...

    async def profile_ids(self) -> set[UUID]:
        """Taslak ya da yayındaki tanımlarda geçen profil kimlikleri (bu kurumda; sallanan bağ sayımı, KS adım 12)."""
        ...
