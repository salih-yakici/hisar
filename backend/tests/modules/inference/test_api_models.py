"""`ModelCatalog.api_models` (MH, K1): müşterinin API'de gördüğü modeller — `API_ROLES` içinden katalogda olan ve
`customer = true` roller; ses modelinde bağlam yok, vektör boyu yalnızca gömmede. Gerçek `infra/models.toml`, iki arka uç."""
import dataclasses
import tomllib
import uuid
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.contract import API_ROLES, ApiModel, ModelCatalog, ModelKind
from modules.inference.domain.catalog import parse

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
PLATFORM_TRIAL = "deneme-platform"


def _catalog(backend: str, raw: dict[str, object] | None = None) -> ModelCatalog:
    return parse(deepcopy(raw or RAW), backend)


def _by_role(cat: ModelCatalog) -> dict[str, ApiModel]:
    return {m.role: m for m in cat.api_models(uuid.uuid4())}


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_roles_in_api_order_with_real_names_and_tenant_independent(backend):
    cat = _catalog(backend)
    models = cat.api_models(uuid.uuid4())
    assert [m.role for m in models] == [r for r in API_ROLES if cat.has(r)]
    assert all(m.name == cat.name(m.role) and m.name.startswith(f"{cat.prefix}-") for m in models)
    assert all(m.kind == cat.model(m.role).kind for m in models)
    assert cat.api_models(uuid.uuid4()) == models                    # bugün kiracıdan bağımsız (§16, b)


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_chat_and_embedding_carry_context_and_only_embedding_dimensions(backend):
    cat = _catalog(backend)
    by_role = _by_role(cat)
    for role in ("strong", "medium"):
        assert by_role[role].kind is ModelKind.CHAT
        assert by_role[role].context == cat.model(role).context
        assert by_role[role].dimensions is None
    emb = by_role["embedding"]
    assert (emb.kind, emb.context, emb.dimensions) == (ModelKind.EMBEDDING, 8192, cat.dimensions())


def test_vllm_lists_audio_without_context_and_reranker_with_context():
    by_role = _by_role(_catalog("vllm"))
    assert (by_role["stt"].kind, by_role["stt"].context, by_role["stt"].dimensions) == (
        ModelKind.TRANSCRIPTION, None, None)
    assert (by_role["tts"].kind, by_role["tts"].context, by_role["tts"].dimensions) == (ModelKind.SPEECH, None, None)
    reranker = by_role["reranker"]
    assert (reranker.kind, reranker.dimensions) == (ModelKind.RERANK, None)
    assert reranker.context == _catalog("vllm").model("reranker").context


def test_ollama_has_no_audio_or_reranker_role_and_lists_none():
    cat = _catalog("ollama")
    assert not any(cat.has(r) for r in ("stt", "tts", "reranker"))
    assert set(_by_role(cat)) == {"strong", "medium", "embedding"}


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_judge_and_platform_guard_are_never_listed(backend):
    """judge `API_ROLES` dışında; guard `customer = false` platform modeli (katalogda beklemede olabilir, Q4)."""
    raw = deepcopy(RAW)
    models = raw[backend]["models"]
    trial = deepcopy(models[raw[backend]["roles"]["strong"]]) | {"customer": False}    # strong'un kopyası, platformun
    if "port" in trial:                                                     # vllm: boş port, pay 0 (toplam aşılmaz)
        trial |= {"port": max(m.get("port", 0) for m in models.values()) + 1, "gpu_share": 0.0}
    models[PLATFORM_TRIAL] = trial
    raw[backend]["roles"]["guard"] = PLATFORM_TRIAL
    cat = _catalog(backend, raw)
    assert cat.has("judge") and cat.has("guard") and not cat.model("guard").customer
    assert {"judge", "guard"}.isdisjoint(_by_role(cat))


def test_role_bound_to_non_customer_model_is_not_listed():
    """Kural `customer = true` ister; ayrıştırma bugün API rollerinde bunu zorunlu kılsa da liste kendisi süzer."""
    cat = _catalog("vllm")
    hidden = dataclasses.replace(cat.roles["tts"], customer=False)
    cat = dataclasses.replace(cat, roles={**cat.roles, "tts": hidden})
    assert "tts" not in _by_role(cat)
    assert "stt" in _by_role(cat)
