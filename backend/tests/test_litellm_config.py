"""LiteLLM → Langfuse iz yolu (H16, ADR-005 eki): içerik yok, yalnızca kendi Langfuse'umuz.

`langfuse_otel` geri çağrısı adres verilmezse Langfuse Cloud'a gönderir; SaaS izleme yasak (ANAYASA §7.11). Eski
`langfuse` geri çağrısı Python SDK v2 kullanır ve Langfuse v4 onu reddeder.
"""
import pytest
import yaml

from hisar_core.config import INFRA_DIR

CONFIGS = ["config.ollama.yaml", "config.vllm.yaml"]
LITELLM_ENV = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))["services"]["litellm"][
    "environment"]


@pytest.mark.parametrize("name", CONFIGS)
def test_traces_go_through_otel_without_content(name):
    settings = yaml.safe_load((INFRA_DIR / "litellm" / name).read_text(encoding="utf-8"))["litellm_settings"]
    assert settings["success_callback"] == ["langfuse_otel"]
    assert settings["failure_callback"] == ["langfuse_otel"]
    assert settings["turn_off_message_logging"] is True          # içerik loglanmaz (§7.7)


def test_langfuse_address_is_internal():
    host = LITELLM_ENV.get("LANGFUSE_OTEL_HOST") or LITELLM_ENV.get("LANGFUSE_HOST")
    assert host == "http://langfuse:3000", "adres yoksa langfuse_otel Langfuse Cloud'a gönderir (§7.11)"
