"""Ajan çalıştırıcısının tek kurulumu: sohbet / API isteği ve runs-worker (görev, arka plan koşusu) aynı bağımlılıklarla
kurulur. İki ayrı kurulum ayrışmıştı: arka planda bağlam boyu verilmiyordu (16384 varsayılanı, görevde
`context_too_long`), sohbette bellek deposu ve üye denetimi eksikti."""
from types import SimpleNamespace

import pytest

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import build_runner, get_agent_runner
from apps.agent_service.wiring.infra import build_image_reader, model_reasoning, vision_by_name
from modules.conversations.adapters.s3_images import S3ImageReader
from modules.harness.services.agent_runner import AgentRunner
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ReasoningEffort


def _state():
    store = object()
    return SimpleNamespace(sessions=object(), http=object(), agent_gate=object(), skills={}, harness=None,
                           mcp_hints={}, limit_defaults={}, checkpointers=SimpleNamespace(store=store)), store


def _wiring(runner: AgentRunner) -> dict:
    engine = runner._engine
    return {"context": runner._model_context("strong"), "stores": engine._stores,
            "members": type(engine._members).__name__, "autonomy": type(engine._prepare._autonomy).__name__,
            "saved_reasoning": type(runner._resolver._saved_reasoning).__name__}


def test_chat_and_worker_share_one_wiring_with_model_context():
    state, store = _state()
    s = get_agent_settings()
    worker = _wiring(build_runner(state))
    chat = _wiring(get_agent_runner(SimpleNamespace(app=SimpleNamespace(state=state)), object(), object(), object(),
                                    object(), object()))
    assert worker == chat
    assert worker["context"] == catalog(s.models_file, s.model_backend).model("strong").context
    assert worker["stores"] is store                       # bellek (AM5) sohbette de bağlı
    assert worker["saved_reasoning"] == "PgSavedReasoning"      # kişinin düşünme seviyesi (GDS)
    assert worker["members"] == "PgMemberCheck" and worker["autonomy"] == "PgTaskAutonomy"


def test_runner_refuses_missing_model_context():
    with pytest.raises(TypeError, match="model_context"):
        AgentRunner(object(), object(), object(), object(), object(), object())


def test_runner_cleans_assistant_sampling_with_catalog_schema():
    """MAY: rol → modelin örnekleme şeması kataloğun `available_models` listesinden (studio'nun kayıtta denetlediği);
    asistana kapalı rolde boş."""
    state, _ = _state()
    s = get_agent_settings()
    schema = build_runner(state)._engine._graph._model_sampling
    expected = {m.role: m.sampling for m in catalog(s.models_file, s.model_backend).available_models(None)}
    assert {role: schema(role) for role in expected} == expected
    assert schema("embedding") == () and schema("yok") == ()


def test_runner_cleans_assistant_reasoning_with_catalog_capability(monkeypatch):
    """RE: rol → modelin düşünme yeteneği kataloğun `available_models` listesinden (studio'nun kayıtta denetlediği);
    yeteneği olmayan, asistana kapalı ya da bilinmeyen rolde None. Sunucu kataloğunda (`vllm`) Qwen4 tablosu
    `strong`'a bağlı; ürünün koşucusu onu kullanır."""
    state, _ = _state()
    s = get_agent_settings()
    lookup = build_runner(state)._engine._graph._model_reasoning
    expected = {m.role: m.reasoning for m in catalog(s.models_file, s.model_backend).available_models(None)}
    assert {role: lookup(role) for role in expected} == expected
    assert lookup("embedding") is None and lookup("yok") is None
    assert {role: build_runner(state)._resolver._model_reasoning(role) for role in expected} == expected      # GDS
    monkeypatch.setenv("MODEL_BACKEND", "vllm")
    get_agent_settings.cache_clear()
    try:
        server = get_agent_settings()
        strong = build_runner(state)._engine._graph._model_reasoning("strong")
        assert strong is not None and strong == catalog(server.models_file, "vllm").model("strong").reasoning
        assert ReasoningEffort.HIGH in strong.levels and model_reasoning(server)("embedding") is None
    finally:
        get_agent_settings.cache_clear()


def test_runner_and_chat_service_read_vision_from_catalog(monkeypatch):
    """GR: asistan yolunda rol → resim girdisi, düz model yolunda dışarıya görünen ad → resim girdisi; ikisi de
    kataloğun `available_models` listesinden. Sunucu kataloğunda (`vllm`) Qwen4 tablosu; görmesiz ya da bilinmeyen
    rolde / adda None. Temizleyici süreç durumundan (agent-service açılışı)."""
    monkeypatch.setenv("MODEL_BACKEND", "vllm")
    get_agent_settings.cache_clear()
    try:
        server = get_agent_settings()
        models = catalog(server.models_file, "vllm")
        state, _ = _state()
        state.image_cleaner = object()
        runner = build_runner(state)
        assert runner._model_vision("strong") == models.model("strong").vision is not None
        assert runner._model_vision("embedding") is None and runner._images._cleaner is state.image_cleaner
        by_name = vision_by_name(models)
        assert by_name(models.name("strong")) == models.model("strong").vision
        assert by_name(models.name("embedding")) is None and by_name("strong") is None
    finally:
        get_agent_settings.cache_clear()


def test_image_reader_is_built_only_with_its_secret_and_reaches_the_runner(monkeypatch):
    """GR adım 11: sohbet resmi okuyucusu agent-images kullanıcısıyla `conversations` kovasında (yalnızca okuma);
    sır yoksa yok (portal resmi adıyla gider). agent-service ve runs-worker aynı `build_runner`'dan."""
    state, _ = _state()
    assert build_image_reader(get_agent_settings(), state) is None and not hasattr(state, "images_bucket")
    monkeypatch.setenv("IMAGES_STORE_SECRET", "deneme-sirri")
    get_agent_settings.cache_clear()
    try:
        s = get_agent_settings()
        state.image_reader = build_image_reader(s, state)
        assert isinstance(state.image_reader, S3ImageReader) and s.images_store_user == "agent-images"
        assert state.images_bucket.bucket == s.conversations_bucket == "conversations"
        assert build_runner(state)._images._reader is state.image_reader
    finally:
        get_agent_settings.cache_clear()
