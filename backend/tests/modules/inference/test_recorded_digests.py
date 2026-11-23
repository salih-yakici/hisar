"""Kayıtlı özetler değişmez (DZ4 adım 8, `hisar_core.digest`): sabit değerler eski kopyanın bu girdideki çıktısı."""
from __future__ import annotations

from modules.inference.adapters.litellm_models import FINGERPRINT, _fingerprinted


def test_deployment_fingerprint_stays_ascii():
    entry = {"model_name": "güçlü", "litellm_params": {"model": "ollama/qwen", "x": "ş"}, "model_info": {}}
    assert _fingerprinted(entry)["model_info"][FINGERPRINT] == "5a76b13a9eafc3e9"
