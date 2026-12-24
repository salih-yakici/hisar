"""docgen-service'in çağıran bağı (SM, security koşul 5): iç uçlar servis belirteci (çağıran başına, SG F1.4) ve kasada
imzalı iş belirteci (`hisar_core.job_token`; `aud = docgen-service`) ister. Kurum gövdeden değil iş belirtecinden
okunur; bir çağıranın servis belirteci başka çağıranın imzasıyla geçmez (sandbox `SIGNER_OF` emsali).

Uç → çağıran: şablon işleme ve nesne silme yalnızca portal-api; çizim ve önizleme yalnızca agent-service ve
runs-worker."""
from __future__ import annotations

DOCGEN_TOKEN_AUDIENCE = "docgen-service"
DOCGEN_TOKEN_SIGNERS = {"portal-api": "docgen-portal", "agent-service": "docgen-agent", "runs-worker": "docgen-runs"}
TEMPLATE_CALLERS = frozenset({"portal-api"})
RENDER_CALLERS = frozenset({"agent-service", "runs-worker"})
