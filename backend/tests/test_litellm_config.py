"""LiteLLM → Langfuse iz yolu (H16, ADR-005 eki): içerik yok, yalnızca kendi Langfuse'umuz.

`langfuse_otel` geri çağrısı adres verilmezse Langfuse Cloud'a gönderir; SaaS izleme yasak (ANAYASA §7.11). Eski
`langfuse` geri çağrısı Python SDK v2 kullanır ve Langfuse v4 onu reddeder.
"""
import pytest
import yaml

from hisar_core.config import INFRA_DIR

CONFIGS = ["config.ollama.yaml", "config.vllm.yaml"]
LITELLM = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))["services"]["litellm"]
LITELLM_ENV = LITELLM["environment"]
LOG_HOOK = "log_redaction.guard_token_redactor"


@pytest.mark.parametrize("name", CONFIGS)
def test_traces_go_through_otel_without_content(name):
    config = yaml.safe_load((INFRA_DIR / "litellm" / name).read_text(encoding="utf-8"))
    settings = config["litellm_settings"]
    assert settings["success_callback"] == ["langfuse_otel"]
    # GTI: belirteci gizleyen kanca yalnızca başarılı istekte çağrılır; hatalı isteğin izi Langfuse'a gitmez (K2)
    assert settings["callbacks"] == [LOG_HOOK]
    assert settings["failure_callback"] == []
    assert settings["turn_off_message_logging"] is True          # içerik loglanmaz (§7.7)
    assert settings["redact_messages_in_exceptions"] is True     # LHR: hata iletisinde istem önizlemesi yok
    # LHR: harcama kaydının hata süzgeci yalnızca bu ayar kapalıyken çalışır
    stored = config["general_settings"].get("store_prompts_in_spend_logs")
    assert stored is None or str(stored).lower() != "true"


def test_spend_logs_prompt_storage_not_enabled_by_env():
    # LHR: LiteLLM ayarın yanında aynı adlı ortam değişkenine de bakar; açılırsa hata süzgeci devre dışı kalır
    assert "STORE_PROMPTS_IN_SPEND_LOGS" not in LITELLM_ENV


@pytest.mark.parametrize("name", CONFIGS)
def test_guard_token_reaches_only_the_guard_service(name):
    """GTI, security şart 5, 8 ve 10. Hazır yükü basan ayar ve DEBUG günlüğü belirteci kancadan önce yazar;
    `LITELLM_OTEL_V2` span'i istek anındaki kopyadan kurar; sır maskesi kapanırsa kancanın hata kaydı açık çıkar;
    istemci başlıkları model sunucusuna iletilmez."""
    forbidden = {"LITELLM_PRINT_STANDARD_LOGGING_PAYLOAD", "LITELLM_LOG", "DEBUG", "DETAILED_DEBUG", "SET_VERBOSE",
                 "LITELLM_OTEL_V2", "LITELLM_DISABLE_REDACT_SECRETS"}
    assert forbidden.isdisjoint(LITELLM_ENV)
    assert not [arg for arg in LITELLM["command"] if "debug" in arg]
    text = (INFRA_DIR / "litellm" / name).read_text(encoding="utf-8")
    assert "forward_client_headers_to_llm_api" not in text and "set_verbose" not in text


def test_log_hook_is_mounted_next_to_the_configuration():
    # LiteLLM `modül.örnek` değerini yapılandırma dosyasının dizininden yükler
    assert "./litellm:/app/config:ro" in LITELLM["volumes"]
    module, instance = LOG_HOOK.split(".")
    assert f"\n{instance} = " in (INFRA_DIR / "litellm" / f"{module}.py").read_text(encoding="utf-8")


def test_langfuse_address_is_internal():
    host = LITELLM_ENV.get("LANGFUSE_OTEL_HOST") or LITELLM_ENV.get("LANGFUSE_HOST")
    assert host == "http://langfuse:3000", "adres yoksa langfuse_otel Langfuse Cloud'a gönderir (§7.11)"


GUARDS = {"hisar-koruma": ["pre_call", "post_call"], "hisar-koruma-anlam": "during_call",
          "hisar-koruma-yonlendir": "pre_call"}
REDIRECT = "hisar-koruma-yonlendir"           # KYR adım 10: sistem iletisini görür ve değiştirir


def _guards(name: str) -> dict[str, dict]:
    config = yaml.safe_load((INFRA_DIR / "litellm" / name).read_text(encoding="utf-8"))
    return {g["guardrail_name"]: g["litellm_params"] for g in config.get("guardrails") or []}


@pytest.mark.parametrize("name", CONFIGS)
def test_guard_service_guardrails_are_global_and_fail_open(name):
    """KS (ADR-104) adım 20, KYR adım 10: yalnızca Koruma Servisi'nin üç koruyucusu; hepsi genel (`default_on`:
    korumadan çıkış `opted_out_global_guardrails` yalnızca genel koruyucuda çalışır), yalnızca imzalı koruma belirteci
    iletilir, servis düşerse istek geçer (K3). Sistem iletisini yalnızca yönlendirme koruyucusu görür; öteki ikisinde KS
    değişmezi sürer. Eski süreç içi koruyucu (`hisar-anlamsal`, hisar_guard.py) yok."""
    guards = _guards(name)
    assert set(guards) == set(GUARDS)
    for guard, mode in GUARDS.items():
        p = guards[guard]
        assert p["guardrail"] == "generic_guardrail_api" and p["mode"] == mode, guard
        assert p["default_on"] is True, guard
        # ADR-104 Ek 5: yeni ad `x-` öneksiz (LiteLLM `x-` başlıklarını ize kopyalar); ikincisi geçiş adı
        assert p["extra_headers"] == ["hisar-guard-token", "x-hisar-guard-token"], guard
        assert not p["extra_headers"][0].lower().startswith("x-"), guard
        assert p["unreachable_fallback"] == "fail_open" and p["fail_on_error"] is False, guard
        assert p["api_base"] == "http://guard-service:8500", guard
        assert p["api_key"] == "os.environ/GUARD_GATEWAY_SECRET", guard
        assert p["skip_system_message_in_guardrail"] is (guard != REDIRECT), guard
    assert guards["hisar-koruma"]["streaming_transform_mode"] == "incremental_diff"
    assert guards["hisar-koruma"]["streaming_sampling_rate"] == 1             # her parça denetlenir
    assert guards["hisar-koruma-anlam"]["additional_provider_specific_params"] == {"stage": "semantic"}
    assert guards[REDIRECT]["additional_provider_specific_params"] == {"stage": "redirect"}
    assert guards[REDIRECT]["skip_system_message_in_guardrail"] is False
    assert "GUARD_GATEWAY_SECRET" in LITELLM_ENV and "guard-service" in LITELLM_ENV["NO_PROXY"].split(",")
    assert not (INFRA_DIR / "litellm" / "hisar_guard.py").exists()


def test_guard_service_serves_the_path_litellm_appends():
    """LiteLLM 1.103.11 `api_base`'e `/beta/litellm_basic_guardrail_api` ekler (`GenericGuardrailAPI.__init__`);
    servis ucu ve iki koruyucunun aşaması (`stage`) servisin beklediğiyle aynı."""
    from apps.guard_service.api.gateway import GATEWAY_PATH
    from modules.guard.services.gateway import Stage
    assert GATEWAY_PATH == "/beta/litellm_basic_guardrail_api"
    for name in CONFIGS:
        assert _guards(name)["hisar-koruma-anlam"]["additional_provider_specific_params"]["stage"] == Stage.SEMANTIC
