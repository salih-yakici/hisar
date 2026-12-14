"""Örnekleme şeması (MAY, ADR-026 eki): models.toml `sampling` ayrıştırması ve tek temizleme kuralı `clean_sampling`."""
import math
import tomllib
from copy import deepcopy
from datetime import date

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.adapters.gpu_compose import render_gpu_compose
from modules.inference.adapters.litellm_deployments import deployments
from modules.inference.contract import (
    SAMPLING_BOUNDS,
    ModelCatalogError,
    SamplingName,
    SamplingParam,
    clean_sampling,
)
from modules.inference.domain.catalog import parse

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
STRONG = RAW["vllm"]["roles"]["strong"]          # gerçek katalogdaki anahtar (model değişince test değişmez)
TABLE = {"top_p": {"min": 0.05, "max": 1.0, "default": 0.8, "step": 0.05},
         "top_k": {"min": 1, "max": 100, "default": 20},
         "presence_penalty": {"min": 0.0, "max": 2.0, "default": 1.5, "step": 0.1}}


def _with(table, key=STRONG, **spec):
    raw = deepcopy(RAW)
    raw["vllm"]["models"][key] |= {"sampling": table} | spec
    return raw


def test_chat_model_schema_is_parsed_and_reaches_available_models():
    cat = parse(_with(TABLE), "vllm")
    params = cat.models[STRONG].sampling
    assert params == (SamplingParam(SamplingName.TOP_P, False, 0.05, 1.0, 0.8, 0.05),
                      SamplingParam(SamplingName.TOP_K, True, 1, 100, 20),
                      SamplingParam(SamplingName.PRESENCE_PENALTY, False, 0.0, 2.0, 1.5, 0.1))
    by_role = {m.role: m.sampling for m in cat.available_models(None)}
    assert by_role["strong"] == params
    assert all(m.sampling == () for k, m in cat.models.items() if k != STRONG)        # tablo yoksa boş


def test_schema_does_not_change_generated_outputs():
    """GPU dosyası ve geçit kaydı tabloyu okumaz (spec alanlarını tek tek alır)."""
    raw = _with(TABLE)
    assert render_gpu_compose(raw) == render_gpu_compose(RAW)
    assert deployments(parse(raw, "vllm"), None) == deployments(parse(RAW, "vllm"), None)


def test_retired_model_table_is_ignored():
    raw = deepcopy(RAW)
    raw["vllm"]["models"]["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True,
                                         "replacement": STRONG, "retired_on": date(2027, 1, 15),
                                         "sampling": {"yok": 1}}
    assert parse(raw, "vllm").inactive["eski-14b"].sampling == ()


@pytest.mark.parametrize("table,spec,message", [
    ({"temperature": {"min": 0, "max": 1, "default": 0.7}}, {}, "bilinmeyen parametre"),
    ({"top_p": {"min": 0.0, "max": 1.0, "default": 0.8}}, {}, "≤ min ≤ default ≤ max ≤"),       # top_p 0 olamaz
    ({"top_k": {"min": 1, "max": 5000, "default": 20}}, {}, "≤ max ≤ 1000"),
    ({"top_p": {"min": 0.1, "max": 0.5, "default": 0.8}}, {}, "≤ default ≤"),
    ({"top_k": {"min": 1, "max": 100, "default": 20.5}}, {}, "tam sayı"),
    ({"top_k": {"min": 1.0, "max": 100, "default": 20}}, {}, "tam sayı"),
    ({"top_p": {"min": 0.1, "max": 1.0, "default": True}}, {}, "sayı olmalı"),
    ({"top_p": {"min": 0.1, "max": 1.0}}, {}, "min, max, default"),
    ({"top_p": {"min": 0.1, "max": 1.0, "default": 0.8, "öneri": 1}}, {}, "min, max, default"),
    ({"top_p": {"min": 0.1, "max": 1.0, "default": 0.8, "step": 0}}, {}, "step"),
    ({"top_p": 0.8}, {}, "tablosu olmalı"),
    ("top_p", {}, "sampling bir tablo"),
])
def test_invalid_schema_is_rejected(table, spec, message):
    with pytest.raises(ModelCatalogError, match=f"{STRONG}.*{message}"):
        parse(_with(table, **spec), "vllm")


def test_table_on_non_chat_model_is_rejected():
    with pytest.raises(ModelCatalogError, match="bge-m3: sampling yalnızca sohbet"):
        parse(_with(TABLE, key="bge-m3"), "vllm")


def test_bounds_cover_every_name():
    assert set(SAMPLING_BOUNDS) == set(SamplingName)
    assert all(low < high for _, low, high in SAMPLING_BOUNDS.values())


SCHEMA = (SamplingParam(SamplingName.TOP_P, False, 0.05, 1.0, 0.8, 0.05),
          SamplingParam(SamplingName.TOP_K, True, 1, 100, 20))


def test_clean_sampling_keeps_valid_values_with_their_types():
    kept, dropped = clean_sampling({"top_p": 1, "top_k": 40.0}, SCHEMA)
    assert kept == {"top_p": 1.0, "top_k": 40} and dropped == ()
    assert isinstance(kept["top_p"], float) and isinstance(kept["top_k"], int)
    assert clean_sampling({}, SCHEMA) == ({}, ())


@pytest.mark.parametrize("values,dropped", [
    ({"min_p": 0.1}, ("min_p",)),                           # şemada yok (model açmamış)
    ({"model": "x", "metadata": 1}, ("model", "metadata")),   # denetim alanı adı geçemez
    ({"top_k": True}, ("top_k",)),                          # bool sayı sayılmaz
    ({"top_p": "0.8"}, ("top_p",)),
    ({"top_p": 0.01}, ("top_p",)),                          # aralık altı
    ({"top_k": 101}, ("top_k",)),                           # aralık üstü
    ({"top_k": 20.5}, ("top_k",)),                          # tamsayı alanda kesir
    ({"top_p": math.nan}, ("top_p",)),
    ({"top_p": math.inf}, ("top_p",)),
])
def test_clean_sampling_drops_invalid_values(values, dropped):
    kept, gone = clean_sampling({**values, "top_p": values.get("top_p", 0.9)}, SCHEMA)
    assert gone == dropped and all(name not in kept for name in dropped)


def test_clean_sampling_with_empty_schema_drops_everything():
    assert clean_sampling({"top_k": 20}, ()) == ({}, ("top_k",))
