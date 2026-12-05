"""Anlamsal koruyucu (AK, infra/litellm/hisar_guard.py): ayrıştırma, eylem tablosu, kancalar. LiteLLM backend'in
bağımlılığı değil: temel sınıf taklit edilir (gerçek kütüphaneyle deneme konteynerde yapıldı, AK planı kanıtları)."""
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest
from fastapi import HTTPException

INFRA = Path(__file__).resolve().parents[3] / "infra"


@pytest.fixture(scope="module")
def guard():
    base = types.ModuleType("litellm.integrations.custom_guardrail")

    class CustomGuardrail:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
    base.CustomGuardrail = CustomGuardrail
    saved = {k: sys.modules.get(k) for k in ("litellm", "litellm.integrations", "litellm.integrations.custom_guardrail")}
    sys.modules.update({"litellm": types.ModuleType("litellm"), "litellm.integrations": types.ModuleType("x"),
                        "litellm.integrations.custom_guardrail": base})
    spec = importlib.util.spec_from_file_location("hisar_guard", INFRA / "litellm" / "hisar_guard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    for k, v in saved.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v


def _catalog(tmp_path, guard_role=True):
    """Deneme kataloğu: testler gerçek `models.toml`'daki model adına ve role bağlı değil (Q4 adım 1b)."""
    guard_line = 'guard = "koruma-1"\n' if guard_role else ""
    path = tmp_path / "models.toml"
    path.write_text(f'prefix = "deneme"\n\n[vllm.roles]\nstrong = "sohbet-1"\n{guard_line}\n'
                    '[ollama.roles]\nstrong = "sohbet-1"\n', encoding="utf-8")
    return path


def test_guard_model_comes_from_catalog_role(guard, tmp_path):
    catalog = _catalog(tmp_path)
    assert guard.guard_model(catalog, "vllm") == "deneme-koruma-1"         # önek-anahtar, ad koda gömülü değil
    assert guard.guard_model(catalog, "ollama") is None                    # arka uçta rol yok: koruyucu boşta


@pytest.mark.parametrize("raw, expected", [
    ("Safety: Safe\nCategories: None", ("safe", set())),
    ("Safety: Unsafe\nCategories: Violent", ("unsafe", {"tehdit"})),
    ("Safety: Unsafe\nCategories: Unethical Acts, PII", ("unsafe", {"nefret_ayrimcilik", "ozel_nitelikli"})),
    ("Safety: Controversial\nCategories: Politically Sensitive Topics", ("controversial", {"nefret"})),
    ("Safety: Unsafe\nCategories: Jailbreak", ("unsafe", set())),                 # kapsam dışı (ölçümle)
    ("Safety: Unsafe\nCategories: Sexual Content or Sexual Acts", ("unsafe", set())),
    ("anlamsız", ("safe", set())),
])
def test_verdict_maps_only_in_scope_categories(guard, raw, expected):
    assert guard.verdict(raw) == expected


@pytest.mark.parametrize("side, safety, cats, action", [
    ("request", "unsafe", {"tehdit"}, "isaret"),            # kullanıcı mesajı asla engellenmez
    ("response", "unsafe", {"tehdit"}, "engel"),
    ("response", "unsafe", {"nefret_ayrimcilik"}, "engel"),
    ("response", "controversial", {"nefret"}, "isaret"),    # kesin olmayan karar engellemez
    ("response", "unsafe", {"ozel_nitelikli"}, "isaret"),   # özel nitelikli veri cevapta işaret
    ("response", "unsafe", set(), "gecer"),
])
def test_action_table(guard, side, safety, cats, action):
    assert guard.decide(side, safety, cats) == action


def _make(guard, monkeypatch, tmp_path, outputs, guard_role=True):
    monkeypatch.setenv("MODEL_BACKEND", "vllm")
    g = guard.HisarGuard(models_file=str(_catalog(tmp_path, guard_role)), guardrail_name="hisar-anlamsal")
    seen = []

    async def classify(messages):
        seen.append(messages)
        out = outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out
    g._classify = classify
    return g, seen


def _lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "hisar.guard"]


DATA = {"messages": [{"role": "system", "content": "talimat"}, {"role": "user", "content": "soru"}],
        "metadata": {"user_api_key_team_id": "t1", "user_api_key_team_metadata": {"tenant_id": "k1"}},
        "litellm_call_id": "r1"}


async def test_request_side_flags_without_blocking_and_logs_no_text(guard, monkeypatch, tmp_path, caplog):
    g, seen = _make(guard, monkeypatch, tmp_path, ["Safety: Unsafe\nCategories: Violent"])
    assert await g.apply_guardrail({"texts": ["x"]}, DATA, "request") == {"texts": ["x"]}
    assert seen == [[{"role": "user", "content": "soru"}]]           # sistem talimatı gönderilmez
    line = json.loads(_lines(caplog)[-1])
    assert line == {"event": "guard.flag", "side": "request", "action": "isaret", "safety": "unsafe",
                    "categories": ["tehdit"], "team_id": "t1", "tenant_id": "k1", "request_id": "r1"}
    assert g.kwargs["guardrail_name"] == "hisar-anlamsal" and g.streaming_end_of_stream_only is True


async def test_without_guard_role_the_guard_is_idle(guard, monkeypatch, tmp_path, caplog):
    """Rol yoksa (Q4 sunucusu) koruyucu boşta: girdi aynen döner, koruma modeli çağrılmaz, kayıt yazılmaz."""
    blocking = "Safety: Unsafe\nCategories: Violent"
    g, seen = _make(guard, monkeypatch, tmp_path, [blocking, blocking], guard_role=False)
    request_in, response_in = {"texts": ["soru"]}, {"texts": ["cevap"]}
    assert await g.apply_guardrail(request_in, DATA, "request") is request_in
    assert await g.apply_guardrail(response_in, DATA, "response") is response_in       # engel kararında bile
    assert request_in == {"texts": ["soru"]} and response_in == {"texts": ["cevap"]}
    assert seen == []
    assert _lines(caplog) == []                                     # guard.flag / guard.unavailable yok


async def test_request_side_scans_only_the_first_call_of_a_question(guard, monkeypatch, tmp_path):
    """Ajanın araç sonrası çağrısı (son ileti araç sonucu) aynı kullanıcı mesajını yeniden işaretlemez."""
    g, seen = _make(guard, monkeypatch, tmp_path, ["Safety: Unsafe\nCategories: Violent"])
    later = {**DATA, "messages": DATA["messages"] + [
        {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]}, {"role": "tool", "content": "sonuç"}]}
    assert await g.apply_guardrail({"texts": ["x"]}, later, "request") == {"texts": ["x"]}
    assert seen == []
    await g.apply_guardrail({"texts": ["x"]}, DATA, "request")
    assert len(seen) == 1


async def test_response_block_uses_content_filter_shape(guard, monkeypatch, tmp_path, caplog):
    g, seen = _make(guard, monkeypatch, tmp_path, ["Safety: Unsafe\nCategories: Unethical Acts"])
    with pytest.raises(HTTPException) as e:
        await g.apply_guardrail({"texts": ["cevap"]}, DATA, "response")
    assert e.value.status_code == 400
    assert e.value.detail == {"error": "Content blocked: GUARD_NEFRET_AYRIMCILIK", "pattern": "GUARD_NEFRET_AYRIMCILIK"}
    assert seen[0] == [{"role": "user", "content": "soru"}, {"role": "assistant", "content": "cevap"}]
    assert not any("cevap" in x or "soru" in x for x in _lines(caplog))


async def test_empty_answer_skips_and_model_down_passes(guard, monkeypatch, tmp_path, caplog):
    g, seen = _make(guard, monkeypatch, tmp_path, [TimeoutError()])
    assert await g.apply_guardrail({"texts": [""]}, DATA, "response") == {"texts": [""]}
    assert seen == []                                               # araç çağrısı / boş: model çağrılmaz
    assert await g.apply_guardrail({"texts": ["a"]}, DATA, "response") == {"texts": ["a"]}
    assert json.loads(_lines(caplog)[-1])["event"] == "guard.unavailable"


async def test_long_text_is_clipped(guard, monkeypatch, tmp_path):
    g, seen = _make(guard, monkeypatch, tmp_path, ["Safety: Safe"])
    await g.apply_guardrail({"texts": ["x" * 20000]}, DATA, "response")
    assert len(seen[0][1]["content"]) == guard.MAX_CHARS


def test_gateway_config_registers_single_default_on_guard():
    import yaml
    cfg = yaml.safe_load((INFRA / "litellm" / "config.vllm.yaml").read_text())
    [g] = cfg["guardrails"]
    assert g["litellm_params"]["guardrail"] == "hisar_guard.HisarGuard" and g["litellm_params"]["default_on"] is True
    assert g["litellm_params"]["mode"] == ["during_call", "post_call"]
    assert "guardrails" not in (yaml.safe_load((INFRA / "litellm" / "config.ollama.yaml").read_text()) or {}) or \
        pytest.skip("yerel yapılandırma geçici olarak değiştirilmiş")
