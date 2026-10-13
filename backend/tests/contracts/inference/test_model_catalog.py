"""inference `ModelCatalog` (ANAYASA §9 sözleşme testi; H18): gerçek `infra/models.toml`, iki yerel arka uç.

Kullanıcı tarafı — studio, harness, portal şuna dayanır:
- `available_models(kiracı)`: kurumun asistanda seçebileceği roller, modelin gerçek adıyla (`hisar-…`) ve bağlamla;
  bugün kiracıdan bağımsız (kurum bazlı açma §16);
- rol → ad her arka uçta tanımlı; yedek yalnızca başka bir yerel sohbet modeli; eski önekli ad güncel ada eşlenir.
"""
import uuid

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.adapters.toml_catalog import load
from modules.inference.contract import ASSISTANT_ROLES, AvailableModel, ModelCatalog


@pytest.fixture(params=["ollama", "vllm"])
def cat(request) -> ModelCatalog:
    return load(INFRA_DIR / "models.toml", request.param)


def test_available_models_are_assistant_roles_with_real_names(cat):
    a, b = uuid.uuid4(), uuid.uuid4()
    models = cat.available_models(a)
    assert [m.role for m in models] == list(ASSISTANT_ROLES)
    assert all(isinstance(m, AvailableModel) and m.name.startswith("hisar-") and m.context >= 512 for m in models)
    assert [m.name for m in models] == [cat.name(r) for r in ASSISTANT_ROLES]
    assert cat.available_models(b) == models                                     # bugün kiracıdan bağımsız


def test_roles_names_and_fallbacks(cat):
    for role in ("strong", "medium", "judge", "embedding"):
        assert cat.name(role).startswith("hisar-")
    for role in cat.fallbacks:
        fb = cat.fallback(role)
        assert fb is None or fb in cat.customer_names()
    assert cat.context_of(cat.name("strong")) == cat.model("strong").context
    assert cat.legacy_names()["bp-" + cat.name("strong").removeprefix("hisar-")] == cat.name("strong")
