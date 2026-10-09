"""Soru konuları (ADR-033): kurumun asistanlarına en çok ne soruluyor — kişi değil konu, k-anonim.

- Kurum açar (varsayılan kapalı); açıkken çalışanlara sohbette not gösterilir (aydınlatma).
- Soru, kurumun koruma kuralı ne olursa olsun bütün kişisel veri desenleriyle MASKELENİR, sonra saklanır.
- Kişi anahtarı: kurum tuzuyla özet — yalnızca "kaç farklı kişi" sayımı için; kimin sorduğu hiçbir yerde gösterilmez.
- Konu yalnızca en az MIN_PEOPLE farklı kişi sorduysa görünür.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import replace

from portal_api.domain.guardrails import EntityRule, GuardrailSettings, Pack, preview

QUESTION_MAX = 1000
TOPIC_LIMIT = 20


def new_salt() -> str:
    return secrets.token_hex(16)


def person_key(salt: str, subject: str) -> str:
    return hashlib.sha256(f"{salt}:{subject}".encode()).hexdigest()


def mask_for_storage(settings: GuardrailSettings, pack: Pack, text: str, limit: int = QUESTION_MAX) -> str:
    """Kurumun ayarından bağımsız: paketteki bütün desenler ve kurumun kendi kuralları MASKE kipinde.
    `limit`: saklanacak en çok karakter (soru konuları 1000; paylaşılan geri bildirim, ADR-036, daha uzun)."""
    strict = replace(
        settings.with_pack(pack), enabled=True,
        entities={e.slug: EntityRule(True, "MASK") for e in pack.entities},
        custom=tuple(replace(c, action="MASK") for c in settings.custom),
    )
    return preview(strict, pack, text[:limit]).text[:limit]
