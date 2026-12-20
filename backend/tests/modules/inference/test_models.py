"""Model kataloğu (ADR-026, ANAYASA §7.5): models.toml tek kaynak; doğrulama, rol → ad, üretilen dosyaların eşitliği."""
import re
import tomllib
from copy import deepcopy
from datetime import date

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.adapters.gpu_compose import MODELS_BRIDGE, outputs, render_gpu_compose
from modules.inference.adapters.litellm_deployments import deployments
from modules.inference.contract import AUDIO_KINDS, ModelCatalogError, ModelState
from modules.inference.domain.catalog import parse


def _entries(raw, backend, prices=None):
    return {e["model_name"]: e for e in deployments(parse(raw, backend), prices)}

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
RETIRED_ON = date(2027, 1, 15)
STRONG = RAW["vllm"]["roles"]["strong"]          # gerçek katalogdaki anahtar (model değişince test değişmez)
PLATFORM_TRIAL = "deneme-platform"


def _block(raw, key, spec):
    """vllm'e blok ekler; `None` değerli alan yazılmamış sayılır."""
    raw["vllm"]["models"][key] = {k: v for k, v in spec.items() if v is not None}
    return raw


def _standby(raw, key="yedek-27b", **spec):
    """Açık strong modelinin kopyası (ayrı port), beklemede."""
    return _block(raw, key, deepcopy(raw["vllm"]["models"][STRONG]) | {"port": 8099, "state": "standby"} | spec)


def _retired(raw, key="eski-14b", **spec):
    return _block(raw, key, {"state": "retired", "kind": "chat", "customer": True, "replacement": STRONG,
                             "retired_on": RETIRED_ON} | spec)


def _add_platform_model(raw, **spec) -> str:
    """Kopyaya `customer = false` deneme sohbet modeli ekler; gerçek dosya değişmez. Koruma modeli beklemedeyken de
    (Q4) platform modeli kontrolleri anlamlı kalsın diye: boş port, pay 0 (toplam sınırı aşılmaz)."""
    models = raw["vllm"]["models"]
    port = max(m.get("port", 0) for m in models.values()) + 1
    _block(raw, PLATFORM_TRIAL, {"kind": "chat", "customer": False, "port": port, "gpu_share": 0.0, "context": 8192,
                                 "args": ["--language-model-only"]} | spec)
    return PLATFORM_TRIAL


def _with_guard(raw, **spec):
    """Katalog + deneme platform modeli, koruma rolü ona bağlı (gerçek katalogda koruma beklemede olabilir, Q4)."""
    raw["vllm"]["roles"]["guard"] = _add_platform_model(raw, **spec)
    return raw


def test_generated_files_match_models_toml():
    """Elle düzenleme ya da `make models` unutulursa burada yakalanır."""
    for path, text in outputs(INFRA_DIR).items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name} güncel değil: make models"


@pytest.mark.parametrize("raw", [RAW, _standby(deepcopy(RAW))], ids=["katalog", "beklemedeki-model"])
def test_gpu_services_are_unprivileged_and_isolated(raw):
    """VS: model konteyneri yetkisiz, kendi köprüsünde, dış çözücüsüz; araçlar yetkisiz ve ağsız (GD TN3)."""
    import yaml
    doc = yaml.safe_load(render_gpu_compose(raw))
    services = doc["services"]
    models = {k: s for k, s in services.items() if k.startswith("vllm-")}
    assert len(models) == len(parse(raw, "vllm").models) > 0     # her açık model servis; hepsi kurala tabi
    for name, svc in models.items():
        assert svc["cap_drop"] == ["ALL"] and "cap_add" not in svc and "privileged" not in svc, name
        assert "no-new-privileges:true" in svc["security_opt"], name
        assert svc["networks"] == ["models"] and svc["dns"] == ["127.0.0.1"], name
    gpu = {"driver": "nvidia", "device_ids": ["0"], "capabilities": ["gpu"]}
    for m in parse(raw, "vllm").models.values():       # korunan ayarlar (güvenlik danışması DÜŞÜK 1)
        svc = models[f"vllm-{re.sub(r'[^a-z0-9]+', '-', m.key)}"]
        assert svc["environment"]["VLLM_API_KEY"].startswith("${VLLM_API_KEY:?"), m.key     # anahtar zorunlu
        assert svc["environment"]["HF_HUB_OFFLINE"] == "1", m.key
        assert svc["ports"] == [f"${{HOST_IP}}:{m.spec['port']}:8000"], m.key          # yalnızca özel IP
        assert svc["volumes"] == ["/data/models:/models:ro"], m.key
        assert svc["ipc"] == "host" and svc["ulimits"]["memlock"] == -1, m.key
        assert svc["deploy"]["resources"]["reservations"]["devices"] == [gpu], m.key
    assert doc["networks"]["models"]["driver_opts"]["com.docker.network.bridge.name"] == MODELS_BRIDGE
    assert doc["networks"]["models"]["enable_ipv6"] is False           # IPv6 açıkça kapalı (daemon varsayılanına karşı)
    assert len(MODELS_BRIDGE) <= 15                    # Linux arayüz adı sınırı
    tools = {k: services[k] for k in ("gpu-test", "model-tools")}
    for name, svc in tools.items():
        assert svc["cap_drop"] == ["ALL"] and "privileged" not in svc, name
        assert svc["network_mode"] == "none" and "no-new-privileges:true" in svc["security_opt"], name
    assert "cap_add" not in tools["gpu-test"]
    assert tools["model-tools"]["cap_add"] == ["DAC_OVERRIDE"]     # model klasörüne root yazar (fetch-models.sh)


@pytest.mark.parametrize("backend", ["vllm", "ollama"])
def test_every_name_carries_prefix_and_tenant_roles_are_customer_models(backend):
    cat = parse(RAW, backend)
    assert all(m.name.startswith(f"{cat.prefix}-") for m in cat.models.values())
    for role in ("strong", "medium", "judge", "embedding"):
        assert cat.name(role) in cat.customer_names()
    entries = _entries(RAW, backend)
    assert all(m.name in entries for m in cat.models.values())
    assert all(e["model_info"]["id"] == f"hisar-{name}" for name, e in entries.items())   # eşitleme kimliği


def test_server_platform_models_are_not_customer_models():
    trial = parse(_with_guard(deepcopy(RAW)), "vllm")
    assert trial.name("guard") not in trial.customer_names()
    cat = parse(RAW, "vllm")
    # Yeniden sıralayıcı kurumun aramasında kurumun anahtarıyla çağrılır (RR K1): takım izninde, fiyatlı
    assert cat.name("reranker") in cat.customer_names()
    assert "input_cost_per_token" in _entries(RAW, "vllm")[cat.name("reranker")]["litellm_params"]
    compose = render_gpu_compose(RAW)
    assert all(f"- {m.name}\n" in compose for m in cat.models.values())        # vLLM aynı adla sunar


def test_prefix_change_renames_every_layer():
    raw = deepcopy(RAW)
    raw["prefix"] = "acme"
    cat = parse(raw, "vllm")
    assert cat.name("strong") == f"acme-{STRONG}"
    assert f"acme-{STRONG}" in _entries(raw, "vllm") and f"acme-{STRONG}" in render_gpu_compose(raw)
    entries = _entries(raw, "vllm")
    assert all(name.startswith("acme-") for name in entries)                   # LiteLLM model adları
    assert all(e["model_info"]["id"] == f"hisar-{n}" for n, e in entries.items())   # dağıtım kimliği öneki ayrı
    assert "hisar-qwen" not in render_gpu_compose(raw)


def test_previous_prefix_maps_history_to_current_names():
    cat = parse(deepcopy(RAW), "vllm")
    legacy = cat.legacy_names()
    assert legacy[f"bp-{STRONG}"] == f"hisar-{STRONG}" and legacy["bp-judge"] == cat.name("judge")
    with pytest.raises(ModelCatalogError, match="previous_prefixes"):
        parse(deepcopy(RAW) | {"previous_prefixes": ["hisar"]}, "vllm")


@pytest.mark.parametrize("mutate,message", [
    (lambda r: r.update(prefix="BP"), "önek"),
    (lambda r: r["vllm"]["roles"].update(strong="yok"), "tanımlı model değil"),
    (lambda r: r["vllm"]["roles"].pop("embedding"), "zorunlu roller eksik"),
    (lambda r: r["vllm"]["roles"].update(strong="bge-m3"), "chat türünde"),
    (lambda r: r["vllm"]["roles"].update(judge=_add_platform_model(r)), "customer = true"),
    (lambda r: r["vllm"]["models"]["bge-m3"].update(port=8001), "port"),
    (lambda r: r["vllm"]["models"][STRONG].update(gpu_share=0.80), "0.92"),
    (lambda r: r["vllm"]["aliases"].update(judge=STRONG), "çakışıyor"),
    (lambda r: r["vllm"]["models"][STRONG].pop("price_out"), "fiyat ister"),
    (lambda r: r["vllm"]["models"]["bge-m3"].update(price_in=-1), "negatif olmayan"),
    (lambda r: r["pricing"].update(currency="GBP"), "currency"),
    (lambda r: r["vllm"]["aliases"].update(reranker="Rerank"), "geçersiz"),
    (lambda r: r["vllm"]["aliases"].update(yok="x"), "rol tanımlı değil"),
    (lambda r: r["vllm"]["models"]["bge-m3"].pop("context"), "context"),
    (lambda r: r["vllm"]["models"]["bge-m3"]["args"].extend(["--max-model-len", "512"]), "tek kaynak"),
    (lambda r: r["vllm"].update(fallbacks={"strong": "yok"}), "iki rol de tanımlı"),
    (lambda r: r["vllm"].update(fallbacks={"strong": "embedding"}), "sohbet rolü"),
    (lambda r: r["vllm"]["models"]["qwen3-reranker-0.6b"].update(customer=False), "reranker rolü kurum anahtarıyla"),
    (lambda r: r["vllm"]["models"]["qwen3-reranker-0.6b"].update(rerank_query="yer tutucusuz"), "rerank_query"),
    (lambda r: r["vllm"]["models"]["bge-m3"].update(rerank_document="{document}"), "yalnızca rerank"),
    (lambda r: r["vllm"]["models"]["voxcpm2"].pop("family"), "family"),
    (lambda r: r["vllm"]["models"]["voxcpm2"].pop("price_in"), "kurum ses modeli fiyat"),
    (lambda r: r["vllm"]["models"]["voxcpm2"].update(context=4096), "price_out ve context yok"),
    (lambda r: r["vllm"]["models"]["voxcpm2"].pop("image"), "image"),
    (lambda r: r["vllm"]["roles"].update(tts="whisper-large-v3-turbo"), "speech türünde"),
    (lambda r: r["vllm"]["models"]["whisper-large-v3-turbo"].update(customer=False), "stt rolü kurum anahtarıyla"),
    # MY (ADR-026 eki) kural 2: rol yalnızca açık modeli gösterir — takma ad ve yedek rol üzerinden tanımlı, aynı ret
    (lambda r: _with_guard(r, state="standby"),
     f"guard rolü '{PLATFORM_TRIAL}' modeline bağlı ama model standby: önce rolü açık bir modele bağla"),
    (lambda r: _retired(_with_guard(r), PLATFORM_TRIAL, customer=False),
     f"guard rolü '{PLATFORM_TRIAL}' .* model retired"),
    (lambda r: _standby(r)["vllm"]["roles"].update(judge="yedek-27b"), "judge rolü 'yedek-27b' .* standby"),
    (lambda r: _standby(r)["vllm"].update(fallbacks={"strong": "medium"}, roles=r["vllm"]["roles"] | {
        "medium": "yedek-27b"}), "medium rolü 'yedek-27b' .* standby"),
    (lambda r: _standby(r)["vllm"]["aliases"].update(judge="yedek-27b"), "çakışıyor"),   # ad beklemedekiyle de tek
    # kural 1, 4: durum değeri ve emekli model alanları
    (lambda r: _standby(r, state="paused"), "bilinmeyen state 'paused'"),
    (lambda r: _retired(r, replacement=None), "replacement"),
    (lambda r: _retired(_standby(r), replacement="yedek-27b"), "replacement 'yedek-27b' açık ve aynı türde"),
    (lambda r: _retired(r, replacement="bge-m3"), "replacement 'bge-m3' açık ve aynı türde"),
    (lambda r: _retired(r, replacement="eski-14b"), "replacement 'eski-14b' açık"),
    (lambda r: _retired(r, retired_on=None), "retired_on"),
    (lambda r: _retired(r, retired_on="2027-01-15"), "retired_on"),
    (lambda r: _retired(r, customer=None), "customer"),
    # kural 3, 5: beklemedeki model tam alan kurallarından geçer; port ve image açık + beklemedekinden, pay açıktan
    (lambda r: _standby(r, port=8001), "port"),
    (lambda r: _standby(r, build="gpu/x", image=None), "image"),
    (lambda r: _standby(r, price_in=None), "fiyat ister"),
    (lambda r: _standby(r, gpu_share=0.5, state="active"), "0.92"),
])
def test_invalid_catalog_is_rejected(mutate, message):
    raw = deepcopy(RAW)
    mutate(raw)
    with pytest.raises(ModelCatalogError, match=message):
        parse(raw, "vllm")


def test_state_omitted_is_active_and_output_is_unchanged():
    """`state` yazılmamış model = açık; GPU dosyası (pay toplamı satırı dahil) ve geçit kaydı aynı. Gerçek katalogda
    durumu açıkça yazılmış (beklemede, Q4) modeller olabilir: yalnızca onlar `inactive`'de."""
    raw = deepcopy(RAW)
    omitted = [spec for spec in raw["vllm"]["models"].values() if "state" not in spec]
    assert omitted                                                   # kontrol en az bir modelde anlamlı
    for spec in omitted:
        spec["state"] = "active"
    assert render_gpu_compose(raw) == render_gpu_compose(RAW)
    assert _entries(raw, "vllm") == _entries(RAW, "vllm")
    cat = parse(RAW, "vllm")
    stated = {k for k, spec in RAW["vllm"]["models"].items() if spec.get("state", "active") != "active"}
    assert all(m.state == ModelState.ACTIVE for m in cat.models.values()) and set(cat.inactive) == stated
    assert "# Bellek payı toplamı: 0.92\n" in render_gpu_compose(RAW)


def test_standby_model_is_validated_but_not_served_priced_or_permitted():
    """Beklemedeki model diskte durur: GPU servisi, pay toplamı, geçit kaydı ve takım izni yok; açılışa hazır."""
    raw = _standby(deepcopy(RAW), gpu_share=0.5)
    cat = parse(raw, "vllm")
    assert "yedek-27b" not in cat.models and cat.inactive["yedek-27b"].state == ModelState.STANDBY
    assert render_gpu_compose(raw) == render_gpu_compose(RAW)        # servis yok, pay toplamı 0.92 kalır
    assert "hisar-yedek-27b" not in cat.customer_names() and "hisar-yedek-27b" not in _entries(raw, "vllm")
    assert cat.inactive_model("hisar-yedek-27b") is cat.inactive["yedek-27b"]


def test_retired_model_needs_no_price_port_or_context():
    """Emekli model: yalnızca tür, müşteri, tarih ve (müşteri modelinde) yerine geçen açık model."""
    raw = _retired(deepcopy(RAW))
    cat = parse(raw, "vllm")
    old = cat.inactive["eski-14b"]
    assert (old.state, old.replacement, old.retired_on) == (ModelState.RETIRED, f"hisar-{STRONG}", RETIRED_ON)
    assert render_gpu_compose(raw) == render_gpu_compose(RAW) and "hisar-eski-14b" not in _entries(raw, "vllm")
    assert "hisar-eski-14b" not in cat.customer_names()
    internal = parse(_retired(deepcopy(RAW), customer=False, replacement=None), "vllm")   # iç model: yerine geçen yok
    assert internal.inactive["eski-14b"].replacement is None


def test_unknown_role_lookup_is_configuration_error():
    with pytest.raises(ModelCatalogError, match="reranker"):
        parse(RAW, "ollama").name("reranker")                                 # yerelde yeniden sıralayıcı yok


@pytest.mark.parametrize("backend", ["vllm", "ollama"])
def test_judge_has_its_own_name_on_the_same_model(backend):
    """Yargıç hisar-judge adıyla çağrılır (kullanım/harcama ayrı satır), arka uç strong ile aynı model."""
    cat = parse(RAW, backend)
    assert cat.name("judge") == "hisar-judge" and cat.model("judge") is cat.model("strong")
    assert "hisar-judge" in cat.customer_names()                     # kurum anahtarı çağırabilsin (ADR-009)
    entries = _entries(RAW, backend)
    assert entries["hisar-judge"]["litellm_params"] == entries[cat.model("judge").name]["litellm_params"]
    assert "hisar-judge" not in render_gpu_compose(RAW)                # GPU tarafında ayrı servis yok


@pytest.mark.parametrize("backend", ["vllm", "ollama"])
def test_list_price_reaches_litellm_for_customer_models_only(backend):
    """ADR-030: LiteLLM harcamayı liste fiyatından hesaplar (1M token → token başı); iç modellerde fiyat yok."""
    cat = parse(RAW, backend)
    assert cat.currency == RAW["pricing"]["currency"]
    entries = {n: e["litellm_params"] for n, e in _entries(RAW, backend).items()}
    strong = cat.model("strong")
    assert entries[strong.name]["input_cost_per_token"] == pytest.approx(strong.price_in / 1e6)
    assert entries[strong.name]["output_cost_per_token"] == pytest.approx(strong.price_out / 1e6)
    assert entries["hisar-judge"]["input_cost_per_token"] == entries[strong.name]["input_cost_per_token"]
    for m in cat.models.values():
        if m.kind not in AUDIO_KINDS:
            assert ("input_cost_per_token" in entries[m.name]) is m.customer


@pytest.mark.parametrize("backend", ["vllm", "ollama"])
def test_console_price_overrides_models_toml_and_alias_follows(backend):
    """ADR-030 eki: konsoldaki güncel fiyat models.toml başlangıç değerinin yerine geçer; takma ad modelini izler."""
    cat = parse(RAW, backend)
    strong = cat.model("strong")
    entries = {n: e["litellm_params"] for n, e in _entries(RAW, backend, {strong.name: (100, 300)}).items()}
    assert entries[strong.name]["input_cost_per_token"] == pytest.approx(100 / 1e6)
    assert entries["hisar-judge"]["output_cost_per_token"] == pytest.approx(300 / 1e6)
    emb = cat.model("embedding")
    assert entries[emb.name]["input_cost_per_token"] == pytest.approx(emb.price_in / 1e6)   # değişmeyen model


def test_context_is_single_source_for_vllm_and_ollama():
    """ADR-032: bağlam models.toml `context`'ten — vLLM --max-model-len ve Ollama num_ctx aynı değeri taşır."""
    cat = parse(RAW, "vllm")
    compose = render_gpu_compose(RAW)
    for m in cat.models.values():
        if m.kind not in AUDIO_KINDS:
            assert f"--max-model-len\n    - '{m.context}'" in compose
    local = parse(RAW, "ollama")
    entries = _entries(RAW, "ollama")
    strong = local.model("strong")
    assert entries[strong.name]["litellm_params"]["num_ctx"] == strong.context
    assert "num_ctx" not in entries[local.model("embedding").name]["litellm_params"]


def test_fallback_role_only_when_it_is_another_model():
    """ADR-050: yedek yalnızca başka bir modelse; yerelde ve sunucuda tek model → yedek yok."""
    assert parse(RAW, "ollama").fallback("strong") is None
    raw = deepcopy(RAW)
    raw["ollama"]["fallbacks"] = {"strong": "medium"}
    assert parse(raw, "ollama").fallback("strong") is None                   # medium da 14b
    raw = deepcopy(RAW)
    raw["vllm"]["fallbacks"] = {"strong": "medium"}
    assert parse(raw, "vllm").fallback("strong") is None                     # tek GPU: aynı model


# --- H18 adım 2: sağlayıcı kayıt defteri, dış (frontier) model reddi (ANAYASA §7.13) ---------------------------
def test_registry_covers_exactly_the_local_backends():
    from modules.inference.contract import BACKENDS
    from modules.inference.domain.providers import PROVIDERS
    assert set(PROVIDERS) == set(BACKENDS) == {"ollama", "vllm"}


@pytest.mark.parametrize("mutate", [
    lambda r: r.update(openai={"models": {"gpt": {"kind": "chat"}}}),                 # dış sağlayıcı bölümü
    lambda r: r.update(anthropic={}),
    lambda r: r["vllm"]["models"]["bge-m3"].update(type="external"),
    lambda r: r["vllm"]["models"]["bge-m3"].update(provider="openai"),
    lambda r: r["ollama"]["models"][next(iter(r["ollama"]["models"]))].update(api_key="os.environ/X"),
    lambda r: r["vllm"]["models"]["bge-m3"].update(api_base="https://api.example.com/v1"),
])
@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_external_provider_is_rejected(mutate, backend):
    raw = deepcopy(RAW)
    mutate(raw)
    with pytest.raises(ModelCatalogError, match="frontier"):
        parse(raw, backend)


def test_unknown_backend_and_missing_ollama_name():
    with pytest.raises(ModelCatalogError, match="bilinmeyen arka uç"):
        parse(deepcopy(RAW), "openai")
    raw = deepcopy(RAW)
    first = next(iter(raw["ollama"]["models"]))
    del raw["ollama"]["models"][first]["ollama"]
    with pytest.raises(ModelCatalogError, match="ollama"):
        parse(raw, "ollama")


# --- ADR-088: ses modelleri (stt / tts) --------------------------------------------------------------------------
def test_audio_roles_are_optional_customer_models_priced_per_minute_and_character():
    """Ses rolü yerelde yok (uçlar kapalı); sunucuda kurum modeli: STT dakika → saniye, TTS 1M karakter → karakter."""
    assert not parse(RAW, "ollama").has("stt") and not parse(RAW, "ollama").has("tts")
    cat = parse(RAW, "vllm")
    stt, tts = cat.model("stt"), cat.model("tts")
    assert {stt.kind, tts.kind} == {"transcription", "speech"} and stt.context == tts.context == 0
    assert cat.name("stt") in cat.customer_names() and cat.name("tts") in cat.customer_names()
    entries = _entries(RAW, "vllm", {stt.name: (0.6, 0)})
    assert entries[stt.name]["litellm_params"]["input_cost_per_second"] == pytest.approx(0.6 / 60)   # konsol fiyatı
    assert entries[tts.name]["litellm_params"]["input_cost_per_character"] == pytest.approx(tts.price_in / 1e6)
    assert "input_cost_per_token" not in entries[tts.name]["litellm_params"]
    assert entries[stt.name]["model_info"]["mode"] == "audio_transcription"
    assert entries[tts.name]["model_info"]["mode"] == "audio_speech"
    assert entries[tts.name]["model_info"]["health_check_voice"] == "default"     # LiteLLM'in "alloy"u modelde yok
    assert "health_check_voice" not in entries[stt.name]["model_info"]
    assert entries[tts.name]["litellm_params"]["model"].startswith("openai/")          # speech: OpenAI uyumlu yol
    assert entries[stt.name]["litellm_params"]["model"].startswith("hosted_vllm/")


def test_omni_model_is_served_with_its_own_image_and_without_context():
    """VoxCPM2 vLLM-Omni ile (`vllm serve … --omni`), kendi kurduğumuz imajla; ses modeline --max-model-len gitmez."""
    import yaml
    services = yaml.safe_load(render_gpu_compose(RAW))["services"]
    tts = services["vllm-voxcpm2"]
    assert tts["image"] == RAW["vllm"]["models"]["voxcpm2"]["image"] and tts["build"] == "gpu/voxcpm"
    assert tts["command"][:4] == ["vllm", "serve", "/models/VoxCPM2", "--omni"]
    assert "--max-model-len" not in tts["command"]
    stt = services["vllm-whisper-large-v3-turbo"]
    assert stt["image"] == RAW["vllm"]["server"]["image"] and "build" not in stt
    assert stt["command"][0] == "--model" and "--max-model-len" not in stt["command"]


def test_ollama_rejects_audio_models():
    raw = deepcopy(RAW)
    raw["ollama"]["models"]["whisper"] = {"kind": "transcription", "family": "whisper", "customer": True,
                                         "price_in": 1.0, "ollama": "whisper"}
    with pytest.raises(ModelCatalogError, match="ses modeli sunulmaz"):
        parse(raw, "ollama")
