"""İmzalı koruma belirteci (`hisar_core.job_token`, KS): harness model çağrısına `hisar-guard-token` ekler (geçişte
geçit eski `x-hisar-guard-token` adını da okur, ADR-104 Ek 5), geçit profili, anlamsal anahtarı ve "Koruma kapalı"yı
(KYR) yalnızca bundan seçer. Hedef guard-service; çağıran süreç → imzalayan kasa anahtarı. Bir sürecin belirteci başka
sürecin imzasıyla geçmez (sandbox `SIGNER_OF` emsali)."""
from __future__ import annotations

from enum import StrEnum

GUARD_TOKEN_AUDIENCE = "guard-service"
GUARD_TOKEN_SIGNERS = {"agent-service": "guard-agent", "runs-worker": "guard-runs"}
GUARD_INPUT_CLAIM = "input"          # girdi kipi iddiasının anahtarı (ADR-104 ek 4)
GUARD_PROFILE_CLAIM = "profile"      # koruma profili iddiasının anahtarı (profil kimliği)
GUARD_SEMANTIC_CLAIM = "semantic"    # anlamsal denetim iddiasının anahtarı (bool)
GUARD_ENABLED_CLAIM = "enabled"      # "Koruma kapalı" asistan (KYR): yalnızca `false` anlamlı → yalnızca kurum tabanı


class GuardInputMode(StrEnum):
    """Belirteçteki girdi kipi iddiası (ADR-104 ek 4): harness yazar, geçit okur."""
    JUDGE = "judge"                  # son kullanıcı metni girdi anlamında yargılanır, istek nasıl biterse bitsin
    SKIP = "skip"                    # girdi anlamı koşmaz (kural katmanı her zaman koşar)
