"""Düşünme yeteneği (RE, ADR-026 eki): models.toml `reasoning` ayrıştırması, açılış denetimi ve tek temizleme kuralı
`clean_reasoning`."""
import tomllib
from copy import deepcopy
from datetime import date

import pytest

import modules.inference.contract as contract
from hisar_core.config import INFRA_DIR
from modules.inference.adapters.gpu_compose import render_gpu_compose
from modules.inference.adapters.litellm_deployments import deployments
from modules.inference.contract import ModelCatalogError, ReasoningEffort, ReasoningSpec, clean_reasoning
from modules.inference.domain.catalog import parse

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
STRONG = RAW["vllm"]["roles"]["strong"]          # gerçek katalogdaki anahtar (model değişince test değişmez)
TABLE = {"levels": ["none", "low", "high", "xhigh"], "default": "none", "suggested": "high"}
SPEC = ReasoningSpec((ReasoningEffort.NONE, ReasoningEffort.LOW, ReasoningEffort.HIGH, ReasoningEffort.XHIGH),
                     ReasoningEffort.NONE, ReasoningEffort.HIGH)


def _with(table, key=STRONG):
    raw = deepcopy(RAW)
    raw["vllm"]["models"][key] |= {"reasoning": table}
    return raw


def test_root_exports_reasoning_names():
    assert {"ReasoningEffort", "ReasoningSpec", "clean_reasoning"} <= set(contract.__all__)


def test_values_follow_openai_vllm_vocabulary_in_order():
    assert [e.value for e in ReasoningEffort] == ["none", "minimal", "low", "medium", "high", "xhigh", "max"]


def test_chat_model_table_is_parsed_and_reaches_available_models():
    cat = parse(_with(TABLE), "vllm")
    assert cat.models[STRONG].reasoning == SPEC
    by_role = {m.role: m.reasoning for m in cat.available_models(None)}
    assert by_role["strong"] == SPEC
    assert all(m.reasoning is None for k, m in cat.models.items() if k != STRONG)      # tablo yoksa None


@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_catalog_without_table_has_no_reasoning(backend):
    """Tablo yazılmamış katalog (yerel 14B dahil): alan ekranda görünmez."""
    raw = deepcopy(RAW)
    for spec in raw[backend]["models"].values():
        spec.pop("reasoning", None)
    assert all(m.reasoning is None for m in parse(raw, backend).available_models(None))


def test_table_does_not_change_generated_outputs():
    """GPU dosyası ve geçit kaydı tabloyu okumaz: seviye istek alanıdır, vLLM yeniden başlamaz."""
    raw = _with(TABLE)
    assert render_gpu_compose(raw) == render_gpu_compose(RAW)
    assert deployments(parse(raw, "vllm"), None) == deployments(parse(RAW, "vllm"), None)


def test_retired_model_table_is_ignored():
    raw = deepcopy(RAW)
    raw["vllm"]["models"]["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True,
                                         "replacement": STRONG, "retired_on": date(2027, 1, 15),
                                         "reasoning": {"yok": 1}}
    assert parse(raw, "vllm").inactive["eski-14b"].reasoning is None


@pytest.mark.parametrize("table,message", [
    ({**TABLE, "default": "medium"}, r"reasoning\.default: 'medium' levels içinde"),
    ({**TABLE, "suggested": "max"}, r"reasoning\.suggested: 'max' levels içinde"),
    ({**TABLE, "levels": ["none", "ultra"]}, r"reasoning\.levels: bilinmeyen seviye 'ultra'"),
    ({**TABLE, "default": "kapali"}, r"reasoning\.default: bilinmeyen seviye"),
    ({**TABLE, "suggested": 3}, r"reasoning\.suggested: bilinmeyen seviye"),
    ({**TABLE, "levels": []}, r"reasoning\.levels: boş olmayan liste"),
    ({**TABLE, "levels": "high"}, r"reasoning\.levels: boş olmayan liste"),
    ({**TABLE, "levels": ["high", "none", "low"]}, r"reasoning\.levels: tekrarsız ve .* sırasıyla"),
    ({**TABLE, "levels": ["none", "high", "high"]}, r"reasoning\.levels: tekrarsız"),
    ({"levels": ["none"], "default": "none"}, r"reasoning: \{ levels, default, suggested \}"),
    ({**TABLE, "budget": 1000}, r"reasoning: \{ levels, default, suggested \}"),
    ("high", r"reasoning: bir tablo olmalı"),
])
def test_invalid_table_is_rejected(table, message):
    with pytest.raises(ModelCatalogError, match=f"{STRONG}.{message}"):
        parse(_with(table), "vllm")


def test_table_on_non_chat_model_is_rejected():
    with pytest.raises(ModelCatalogError, match="bge-m3.reasoning: yalnızca sohbet"):
        parse(_with(TABLE, key="bge-m3"), "vllm")


@pytest.mark.parametrize("value,expected", [
    ("high", ReasoningEffort.HIGH),
    (ReasoningEffort.NONE, ReasoningEffort.NONE),       # açıkça seçilen Kapalı korunur (gönderilir)
    ("xhigh", ReasoningEffort.XHIGH),
])
def test_clean_reasoning_keeps_supported_level(value, expected):
    assert clean_reasoning(value, SPEC) is expected


@pytest.mark.parametrize("value", [None, "", "medium", "max", "ultra", "HIGH", 1, True])
def test_clean_reasoning_drops_unsupported_value(value):
    assert clean_reasoning(value, SPEC) is None


def test_clean_reasoning_without_capability_drops_everything():
    """Yeteneği olmayan model (yerel 14B) ya da model değişince eski seviye gönderilmez."""
    assert clean_reasoning("high", None) is None
    assert clean_reasoning("none", None) is None
