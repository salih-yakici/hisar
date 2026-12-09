"""İmzalı koruma belirteci (`hisar_core.job_token`, KS): harness model çağrısına `x-hisar-guard-token` ekler, geçit
profili ve anlamsal anahtarı yalnızca bundan seçer. Hedef guard-service; çağıran süreç → imzalayan kasa anahtarı. Bir
sürecin belirteci başka sürecin imzasıyla geçmez (sandbox `SIGNER_OF` emsali)."""
from __future__ import annotations

GUARD_TOKEN_AUDIENCE = "guard-service"
GUARD_TOKEN_SIGNERS = {"agent-service": "guard-agent", "runs-worker": "guard-runs"}
