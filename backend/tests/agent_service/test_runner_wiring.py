"""Ajan çalıştırıcısının tek kurulumu: sohbet / API isteği ve runs-worker (görev, arka plan koşusu) aynı bağımlılıklarla
kurulur. İki ayrı kurulum ayrışmıştı: arka planda bağlam boyu verilmiyordu (16384 varsayılanı, görevde
`context_too_long`), sohbette bellek deposu ve üye denetimi eksikti."""
from types import SimpleNamespace

import pytest

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import build_runner, get_agent_runner
from modules.harness.services.agent_runner import AgentRunner
from modules.inference.adapters.toml_catalog import catalog


def _state():
    store = object()
    return SimpleNamespace(sessions=object(), http=object(), agent_gate=object(), skills={}, harness=None,
                           mcp_hints={}, limit_defaults={}, checkpointers=SimpleNamespace(store=store)), store


def _wiring(runner: AgentRunner) -> dict:
    engine = runner._engine
    return {"context": runner._model_context("strong"), "stores": engine._stores,
            "members": type(engine._members).__name__, "autonomy": type(engine._prepare._autonomy).__name__}


def test_chat_and_worker_share_one_wiring_with_model_context():
    state, store = _state()
    s = get_agent_settings()
    worker = _wiring(build_runner(state))
    chat = _wiring(get_agent_runner(SimpleNamespace(app=SimpleNamespace(state=state)), object(), object(), object(),
                                    object(), object()))
    assert worker == chat
    assert worker["context"] == catalog(s.models_file, s.model_backend).model("strong").context
    assert worker["stores"] is store                       # bellek (AM5) sohbette de bağlı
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
