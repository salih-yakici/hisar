"""HTTP sözleşmesi: kurumun model listeleri (docs/03 › Playground modelleri, H18). Düz model sohbeti UX1'de kalktı."""
import tomllib
import uuid

import pytest

from apps.portal_api.api.platform.access_map import ACCESS
from apps.shared.wiring.catalog import assistant_reasoning, assistant_sampling, get_model_catalog
from hisar_core.config import INFRA_DIR
from hisar_core.permissions import Perm
from modules.inference.contract import ApiModel, ReasoningSpec, SamplingParam, VisionSpec
from modules.inference.domain.catalog import parse

from .test_chat_api import _setup


async def test_models_lists_catalog_names_per_role(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/playground/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [_api_json(m) for m in cat.api_models(uuid.uuid4())]
    assert [m["role"] for m in r.json()][:3] == ["strong", "medium", "embedding"]
    assert all(m["name"].startswith(f"{cat.prefix}-") for m in r.json())
    assert ACCESS["GET /playground/models"] == (Perm.CATALOG_VIEW,)


def _api_json(m: ApiModel) -> dict[str, object]:
    return {"role": m.role, "name": m.name, "kind": m.kind.value, "context": m.context, "dimensions": m.dimensions}


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
async def test_models_carry_audio_reranker_context_and_dimensions_per_backend(client, idp, world, backend):
    """MH (K1): ses ve yeniden sıralama rolü yalnızca katalogda varsa; ses modelinde bağlam yok, boy yalnızca gömmede."""
    await _setup(client, idp, world)
    cat = parse(tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8")), backend)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    r = await client.get("/playground/models")
    assert r.status_code == 200, r.text
    assert r.json() == [_api_json(m) for m in cat.api_models(uuid.uuid4())]
    by_role = {m["role"]: m for m in r.json()}
    assert {"judge", "guard"}.isdisjoint(by_role)
    assert by_role["embedding"] | {"name": None} == {"role": "embedding", "name": None, "kind": "embedding",
                                                     "context": 8192, "dimensions": cat.dimensions()}
    for role in ("strong", "medium"):
        assert (by_role[role]["context"], by_role[role]["dimensions"]) == (cat.model(role).context, None)
    if backend == "vllm":
        assert (by_role["stt"]["kind"], by_role["stt"]["context"]) == ("transcription", None)
        assert (by_role["tts"]["kind"], by_role["tts"]["context"]) == ("speech", None)
        assert (by_role["reranker"]["kind"], by_role["reranker"]["context"]) == (
            "rerank", cat.model("reranker").context)
    else:
        assert {"stt", "tts", "reranker"}.isdisjoint(by_role)


async def test_available_models_are_catalog_roles_with_real_names(client, idp, world):
    """H18: asistanda ve playground'da seçilebilenler katalogdan; ekranda modelin gerçek adı (hisar-…)."""
    await _setup(client, idp, world)
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": role, "name": cat.name(role), "context": cat.model(role).context,
                         "sampling": [_param_json(p) for p in cat.model(role).sampling],
                         "reasoning": _reasoning_json(cat.model(role).reasoning),
                         "vision": _vision_json(cat.model(role).vision)}
                        for role in ("strong", "medium")]
    assert all(m["name"].startswith("hisar-") for m in r.json())


def _param_json(p: SamplingParam) -> dict[str, object]:
    return {"name": p.name.value, "integer": p.integer, "low": p.low, "high": p.high, "default": p.default,
            "step": p.step}


def _reasoning_json(spec: ReasoningSpec | None) -> dict[str, object] | None:
    if spec is None:
        return None
    return {"levels": [e.value for e in spec.levels], "default": spec.default.value, "suggested": spec.suggested.value}


def _vision_json(spec: VisionSpec | None) -> dict[str, object] | None:
    return None if spec is None else {"max_images": spec.max_images}


async def test_available_models_carry_model_vision_capability(client, idp, world):
    """GR: ek düğmesi resmi yalnızca modeli görüyorsa kabul eder; GET /models yalnızca istek başına en çok resmi verir
    (küçültme kenarı ve jeton tahmini sunucuda kalır). Tablosu olmayan modelde alan null."""
    await _setup(client, idp, world)
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    limits = '{"image": {"count": 4, "width": 2048, "height": 2048}, "video": 0, "audio": 0}'
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["medium"]].pop("vision", None)
        strong = raw[backend]["models"][raw[backend]["roles"]["strong"]]
        strong["vision"] = {"max_images": 4, "max_side": 2048, "image_tokens": 4098}   # aynı modelse ikisinde de
        if "args" in strong:                                    # vLLM açılış denetimi: argümanlar tabloyla tutarlı
            strong["args"] = [*[a for a in strong["args"] if a != "--language-model-only"], "--limit-mm-per-prompt",
                              limits, "--allowed-media-domains", "hisar.invalid"]
    cat = parse(raw, get_model_catalog().backend)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    by_role = {m["role"]: m for m in r.json()}
    assert by_role["strong"]["vision"] == {"max_images": 4}
    if cat.model("medium").key != cat.model("strong").key:
        assert by_role["medium"]["vision"] is None


async def test_available_models_carry_model_reasoning_capability(client, idp, world):
    """RE: sihirbazın Davranış adımı seviyeleri rolün modelinden (models.toml `reasoning`) GET /models'tan alır;
    tablosu olmayan modelde alan null (ekranda görünmez)."""
    await _setup(client, idp, world)
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    table = {"levels": ["none", "low", "high", "xhigh"], "default": "none", "suggested": "high"}
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["medium"]].pop("reasoning", None)
        raw[backend]["models"][raw[backend]["roles"]["strong"]]["reasoning"] = table   # aynı modelse ikisinde de
    cat = parse(raw, get_model_catalog().backend)
    assert assistant_reasoning(cat)(uuid.uuid4())["strong"] == cat.model("strong").reasoning   # studio kayıt (RE)
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    by_role = {m["role"]: m for m in r.json()}
    assert by_role["strong"]["reasoning"] == table
    if cat.model("medium").key != cat.model("strong").key:
        assert by_role["medium"]["reasoning"] is None


async def test_available_models_carry_model_sampling_schema(client, idp, world):
    """MAY: asistanın Gelişmiş bölümü rolün modelinin şemasını (models.toml `sampling`) GET /models'tan alır."""
    await _setup(client, idp, world)
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    table = {"top_k": {"min": 1, "max": 100, "default": 20},
             "min_p": {"min": 0.0, "max": 0.5, "default": 0.0, "step": 0.01}}
    for backend in ("ollama", "vllm"):
        raw[backend]["models"][raw[backend]["roles"]["strong"]]["sampling"] = table
    cat = parse(raw, get_model_catalog().backend)
    assert assistant_sampling(cat)(uuid.uuid4())["strong"] == cat.model("strong").sampling   # studio kayıt denetimi
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    strong = next(m for m in r.json() if m["role"] == "strong")
    assert strong["sampling"] == [{"name": "top_k", "integer": True, "low": 1, "high": 100, "default": 20,
                                   "step": None},
                                  {"name": "min_p", "integer": False, "low": 0.0, "high": 0.5, "default": 0.0,
                                   "step": 0.01}]
