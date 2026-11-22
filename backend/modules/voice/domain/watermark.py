"""Filigran kuralları (SES S4b, ADR-088 eki): kurumun 16 bitlik kodu, okumanın yorumu, seslendirme kanalı."""
from __future__ import annotations

import hashlib
from uuid import UUID

from modules.platform.contract import ApiKeyIdentity

DETECT_THRESHOLD = 0.5          # sesin en az yarısında iz → izli
CODE_MIN_MS = 2_000             # daha kısa seste kod güvenilmez (yerel ölçüm: 1 sn kırpmada bit hatası)
MATCH_TOLERANCE = 0.1           # süresi yakın kayıt: ± %10 (en az 1 sn)
MATCH_LIMIT = 10


def tenant_code(tenant_id: UUID) -> int:
    """Kurum kimliğinin SHA-256'sının ilk iki baytı (65 536 değer; çakışma olasılığı düşük, sıfır değil)."""
    return int.from_bytes(hashlib.sha256(tenant_id.bytes).digest()[:2], "big")


def origin(tenant_id: UUID, probability: float, code: int, duration_ms: int) -> str:
    """tenant · other · unknown (iz var, kod okunamayacak kadar kısa) · none."""
    if probability < DETECT_THRESHOLD:
        return "none"
    if duration_ms < CODE_MIN_MS:
        return "unknown"
    return "tenant" if code == tenant_code(tenant_id) else "other"


def tolerance_ms(duration_ms: int) -> int:
    return max(1_000, round(duration_ms * MATCH_TOLERANCE))


def channel(caller: ApiKeyIdentity, preview: bool) -> str:  # noqa: FBT001 DZ2 taban (ADR-094)
    """Portal üyesi (anahtar meta verisinde kişi) → studio; önizleme → preview; diğer → api."""
    if preview:
        return "preview"
    return "studio" if caller.metadata.get("user") else "api"


def actor(caller: ApiKeyIdentity) -> str:
    """Portal kullanıcısının kimliği ya da API anahtarının portalda görünen adı (takma adın "/" sonrası)."""
    user = caller.metadata.get("user")
    if user:
        return str(user)
    return (caller.alias or "").split("/", 1)[-1] or "api"
