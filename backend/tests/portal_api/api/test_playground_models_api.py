"""HTTP sözleşmesi: kurumun model listeleri (docs/03 › Playground modelleri, H18). Düz model sohbeti UX1'de kalktı."""
import tomllib
import uuid

from apps.shared.wiring.catalog import assistant_sampling, get_model_catalog
from hisar_core.config import INFRA_DIR
from modules.inference.contract import SamplingParam
from modules.inference.domain.catalog import parse

from .test_chat_api import _setup


async def test_models_lists_catalog_names_per_role(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/playground/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": "strong", "name": cat.name("strong"), "kind": "chat"},
                        {"role": "medium", "name": cat.name("medium"), "kind": "chat"},
                        {"role": "embedding", "name": cat.name("embedding"), "kind": "embedding"}]
    assert all(m["name"].startswith(f"{cat.prefix}-") for m in r.json())


async def test_available_models_are_catalog_roles_with_real_names(client, idp, world):
    """H18: asistanda ve playground'da seçilebilenler katalogdan; ekranda modelin gerçek adı (hisar-…)."""
    await _setup(client, idp, world)
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": role, "name": cat.name(role), "context": cat.model(role).context,
                         "sampling": [_param_json(p) for p in cat.model(role).sampling]}
                        for role in ("strong", "medium")]
    assert all(m["name"].startswith("hisar-") for m in r.json())


def _param_json(p: SamplingParam) -> dict[str, object]:
    return {"name": p.name.value, "integer": p.integer, "low": p.low, "high": p.high, "default": p.default,
            "step": p.step}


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
