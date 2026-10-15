"""Soru konuları (ADR-033): kurumun asistanlarına en çok ne soruluyor — kişi değil konu, k-anonim.

- Kurum açar (varsayılan kapalı); açıkken çalışanlara sohbette not gösterilir (aydınlatma).
- Soru, kurumun koruma kuralı ne olursa olsun bütün kişisel veri desenleriyle MASKELENİR, sonra saklanır
  (`StorageMasker` sözleşmesi; uygulama koruma kurallarının sahibinde).
- Kişi anahtarı: kurum tuzuyla özet — yalnızca "kaç farklı kişi" sayımı için; kimin sorduğu hiçbir yerde gösterilmez.
- Konu yalnızca en az MIN_PEOPLE farklı kişi sorduysa görünür.
"""
from __future__ import annotations

import hashlib
import secrets

QUESTION_MAX = 1000
TOPIC_LIMIT = 20


def new_salt() -> str:
    return secrets.token_hex(16)


def person_key(salt: str, subject: str) -> str:
    return hashlib.sha256(f"{salt}:{subject}".encode()).hexdigest()
