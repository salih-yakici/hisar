"""Gömme boyutu tek kaynak (DZ4 adım 6, K2): `infra/models.toml` gömme modelinin `dimensions`'ı. Göçlerdeki her
`vector(N)` ve uzun süreli belleğin store dizini (`dims`) buna eşit. Boyut değişirse yeni göç ve yeniden gömme gerekir
(docs/06 › Gömme boyutu); göçler değiştirilmez."""
from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

import pytest

from hisar_core.config import INFRA_DIR
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers
from modules.harness.services.long_memory import memory_index
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalogError
from modules.inference.domain.catalog import parse

BACKEND = Path(__file__).resolve().parents[1]
VECTOR = re.compile(r"\bvector\((\d+)\)")
BACKENDS = ("vllm", "ollama")


def _migration_dims() -> dict[str, set[int]]:
    return {f.name: {int(n) for n in VECTOR.findall(f.read_text(encoding="utf-8"))}
            for f in sorted((BACKEND / "migrations" / "versions").glob("*.py")) if VECTOR.search(f.read_text())}


@pytest.mark.parametrize("backend", BACKENDS)
def test_every_vector_column_matches_the_catalog(backend):
    dims = catalog(INFRA_DIR / "models.toml", backend).dimensions()
    found = _migration_dims()
    assert {"0001_core_tables.py", "0024_question_insights.py", "0041_tool_catalog_webhooks.py",
            "0080_store_vectors.py"} <= set(found)
    assert all(sizes == {dims} for sizes in found.values()), found


def test_backends_share_the_vector_space():
    assert len({catalog(INFRA_DIR / "models.toml", b).dimensions() for b in BACKENDS}) == 1


async def test_memory_store_index_takes_the_catalog_dims(monkeypatch):
    dims = catalog(INFRA_DIR / "models.toml", "ollama").dimensions()
    seen: dict = {}

    class Store:
        def __init__(self, conn, *, index, ttl):
            seen.update(index)

    monkeypatch.setattr("modules.harness.adapters.tenant_checkpointers.AsyncPostgresStore", Store)
    pools = TenantCheckpointers("postgresql://u:p@postgres:5432/hisar", embedding_dims=dims)

    async def pool(tenant_id):
        return object()

    monkeypatch.setattr(pools, "_pool", pool)

    async def embed(text: str) -> list[float]:
        return [0.0]

    await pools.store(uuid4(), memory_index(embed))
    assert seen["dims"] == dims and "dims" not in memory_index(embed)


async def test_indexed_store_without_dims_is_a_wiring_error(monkeypatch):
    pools = TenantCheckpointers("postgresql://u:p@postgres:5432/hisar")

    async def embed(text: str) -> list[float]:
        return [0.0]

    with pytest.raises(RuntimeError, match="embedding_dims"):
        await pools.store(uuid4(), memory_index(embed))


def test_embedding_model_requires_dimensions():
    raw = {"prefix": "hisar", "pricing": {"currency": "TRY"}, "ollama": {"models": {
        "e": {"kind": "embedding", "customer": True, "price_in": 1, "price_out": 0, "ollama": "e", "context": 8192}}}}
    with pytest.raises(ModelCatalogError, match="dimensions"):
        parse(raw, "ollama")
