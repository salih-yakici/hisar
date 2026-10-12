"""LiteLLM gömme çağrısı: `embedding` takma adı (ANAYASA §7.5). ingest-worker ve rag-service ortak kullanır.

Anahtar çağırandan gelir (sistem anahtarı, docs/05); içerik loglanmaz (ADR-005).
"""
from __future__ import annotations

import httpx


class EmbeddingUnavailable(Exception):
    """Geçici: model yanıt vermedi / zaman aşımı. Yeniden denenebilir."""


async def embed(http: httpx.AsyncClient, key: str, texts: list[str], metadata: dict[str, str],
                dimensions: int, *, model: str) -> list[list[float]]:
    """`model`: katalogdaki `embedding` rolünün adı (hisar_core.models, ANAYASA §7.5)."""
    try:
        response = await http.post(
            "/v1/embeddings",
            headers={"Authorization": f"Bearer {key}"},
            # metadata.tenant_id: maliyet atfı (ADR-009 istisnası, docs/05)
            json={"model": model, "input": texts, "metadata": metadata},
        )
    except httpx.HTTPError as exc:
        raise EmbeddingUnavailable(type(exc).__name__) from None
    if response.status_code >= 400:
        raise EmbeddingUnavailable(f"HTTP {response.status_code}")
    data = sorted(response.json()["data"], key=lambda d: d["index"])
    vectors = [d["embedding"] for d in data]
    if len(vectors) != len(texts) or any(len(v) != dimensions for v in vectors):
        raise RuntimeError(f"gömme boyutu beklenmiyor (beklenen {dimensions}); ADR-011 geçiş yolu")
    return vectors
