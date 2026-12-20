"""inference `ModelCatalog` (ANAYASA §9 sözleşme testi; H18): gerçek `infra/models.toml`, iki yerel arka uç.

Kullanıcı tarafı — studio, harness, portal şuna dayanır:
- `available_models(kiracı)`: kurumun asistanda seçebileceği roller, modelin gerçek adıyla (`hisar-…`) ve bağlamla;
  bugün kiracıdan bağımsız (kurum bazlı açma §16);
- rol → ad her arka uçta tanımlı; yedek yalnızca başka bir yerel sohbet modeli; eski önekli ad güncel ada eşlenir;
- durum (MY, ADR-026 eki): `models` yalnızca açık modeller; beklemedeki / emekli model `inactive_model(ad)` ile bulunur
  (sohbet ucu), adı `known_names` / `legacy_names`'te kalır (kullanım geçmişi); pay toplamı yalnızca açıktan.
"""
import tomllib
import uuid
from datetime import date

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.adapters.toml_catalog import load
from modules.inference.contract import (
    ASSISTANT_ROLES,
    AvailableModel,
    ModelCatalog,
    ModelState,
    ReasoningEffort,
    ReasoningSpec,
    SamplingName,
    SamplingParam,
    VisionSpec,
)
from modules.inference.domain.catalog import parse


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
    # MAY: her model rolün modelinin örnekleme şemasını taşır (asistanın Gelişmiş bölümü, studio kayıt denetimi)
    assert all(m.sampling == cat.model(m.role).sampling for m in models)
    # RE: her model rolün modelinin düşünme yeteneğini taşır (sihirbazın Davranış adımı, studio kayıt denetimi)
    assert all(m.reasoning == cat.model(m.role).reasoning for m in models)
    # GR: her model rolün modelinin görme yeteneğini taşır (ek düğmesi, gönderim denetimi)
    assert all(m.vision == cat.model(m.role).vision for m in models)


def test_available_models_carry_the_model_sampling_schema():
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    strong = raw["vllm"]["roles"]["strong"]                                      # strong: gerçek katalogdaki anahtar
    raw["vllm"]["models"][strong]["sampling"] = {"top_k": {"min": 1, "max": 100, "default": 20}}
    cat = parse(raw, "vllm")
    by_role = {m.role: m.sampling for m in cat.available_models(uuid.uuid4())}
    assert by_role["strong"] == (SamplingParam(SamplingName.TOP_K, True, 1, 100, 20),)


def test_available_models_carry_the_model_reasoning_capability():
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    strong = raw["vllm"]["roles"]["strong"]
    raw["vllm"]["models"][strong]["reasoning"] = {"levels": ["none", "high"], "default": "none", "suggested": "high"}
    cat = parse(raw, "vllm")
    by_role = {m.role: m.reasoning for m in cat.available_models(uuid.uuid4())}
    assert by_role["strong"] == ReasoningSpec((ReasoningEffort.NONE, ReasoningEffort.HIGH), ReasoningEffort.NONE,
                                              ReasoningEffort.HIGH)


def test_available_models_carry_the_model_vision_capability_and_upload_side():
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    strong = raw["vllm"]["models"][raw["vllm"]["roles"]["strong"]]
    strong["vision"] = {"max_images": 4, "max_side": 2048, "image_tokens": 4098}
    strong["args"] = [*[a for a in strong["args"] if a != "--language-model-only"], "--limit-mm-per-prompt",
                      '{"image": {"count": 4, "width": 2048, "height": 2048}, "video": 0, "audio": 0}',
                      "--allowed-media-domains", "hisar.invalid"]
    cat = parse(raw, "vllm")
    by_role = {m.role: m.vision for m in cat.available_models(uuid.uuid4())}
    assert by_role["strong"] == VisionSpec(4, 2048, 4098)
    assert cat.image_side() == 2048                     # yükleme kenarı katalogdan (teslim notu 9)


def test_roles_names_and_fallbacks(cat):
    for role in ("strong", "medium", "judge", "embedding"):
        assert cat.name(role).startswith("hisar-")
    for role in cat.fallbacks:
        fb = cat.fallback(role)
        assert fb is None or fb in cat.customer_names()
    assert cat.context_of(cat.name("strong")) == cat.model("strong").context
    assert cat.legacy_names()["bp-" + cat.name("strong").removeprefix("hisar-")] == cat.name("strong")


def _with_inactive() -> ModelCatalog:
    """Gerçek vllm kataloğu + beklemede bir sohbet modeli (pay 0,5) ve emekli bir kurum modeli."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    models, strong = raw["vllm"]["models"], raw["vllm"]["roles"]["strong"]     # strong: gerçek katalogdaki anahtar
    models["yedek-27b"] = models[strong] | {"port": 8099, "gpu_share": 0.5, "state": "standby"}
    models["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True, "replacement": strong,
                          "retired_on": date(2027, 1, 15)}
    return parse(raw, "vllm")


def test_gpu_share_total_counts_active_models_only():
    assert load(INFRA_DIR / "models.toml", "vllm").gpu_share_total == pytest.approx(0.92)
    assert _with_inactive().gpu_share_total == pytest.approx(0.92)               # beklemedeki pay sayılmaz


def test_inactive_models_are_found_by_name_and_kept_in_usage_names():
    cat = _with_inactive()
    standby, retired = cat.inactive_model("hisar-yedek-27b"), cat.inactive_model("hisar-eski-14b")
    assert standby is not None and standby.state == ModelState.STANDBY
    assert retired is not None and retired.state == ModelState.RETIRED and retired.replacement == cat.name("strong")
    assert cat.inactive_model(cat.name("strong")) is None and cat.inactive_model("hisar-yok") is None
    assert {"hisar-yedek-27b", "hisar-eski-14b"} <= cat.known_names() and cat.name("judge") in cat.known_names()
    assert {m.name for m in cat.models.values()} <= cat.known_names()
    assert not {"hisar-yedek-27b", "hisar-eski-14b"} & {m.name for m in cat.models.values()}
    assert cat.legacy_names()["bp-eski-14b"] == "hisar-eski-14b"
    assert cat.legacy_names()["bp-yedek-27b"] == "hisar-yedek-27b"
