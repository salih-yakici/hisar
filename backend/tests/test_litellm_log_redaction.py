"""Koruma belirteci loglanan kopyada yok (GTI, §7.4; infra/litellm/log_redaction.py). LiteLLM backend'in bağımlılığı
değil: temel sınıf taklit edilir; gerçek LiteLLM'le deneme docs/05 › uyum denemesinde."""
import copy
import importlib.util
import logging
import sys
import types

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.headers import GUARD_TOKEN_HEADER, LEGACY_GUARD_TOKEN_HEADER

NAMES = [GUARD_TOKEN_HEADER, LEGACY_GUARD_TOKEN_HEADER]
TOKEN = "DENEME-belirtec"
CONTROL = "gizlenmeyen-baslik"
REDACT_FAILED, DROP_FAILED = "guard_token.redact_failed", "guard_token.drop_failed"


@pytest.fixture(scope="module")
def hook():
    base = types.ModuleType("litellm.integrations.custom_logger")
    base.CustomLogger = type("CustomLogger", (), {})
    fakes = {"litellm": types.ModuleType("litellm"), "litellm.integrations": types.ModuleType("litellm.integrations"),
             "litellm.integrations.custom_logger": base}
    with pytest.MonkeyPatch.context() as patch:
        for name, module in fakes.items():
            patch.setitem(sys.modules, name, module)
        spec = importlib.util.spec_from_file_location("log_redaction", INFRA_DIR / "litellm" / "log_redaction.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module


class Unwalkable(dict):
    """Kancanın öngörmediği türde hata veren kap."""
    def items(self):
        raise Exception("beklenmeyen kap")


def _record(name: str) -> dict:
    """LiteLLM 1.103.11 günlük kaydı: başlıklar iki üst veri adında, istek kopyasında ve hazır yükte.
    `requester_metadata` yükte istekteki sözlüğün kendisidir (kopya değil)."""
    headers = {name: TOKEN, "x-deneme": CONTROL}
    requester = {"headers": dict(headers), "session_id": "s-1"}
    metadata = {"headers": headers, "requester_metadata": requester, "tags": ["a"], "_otel_internal": {},
                "user_api_key_team_id": "t",
                "user_api_key_budget_reservation": {"reserved_cost": 1.0, "entries": [{"counter_key": "k"}]}}
    return {
        "model": "m", "response_cost": 0.1,
        "litellm_params": {
            "metadata": metadata, "litellm_metadata": copy.deepcopy(metadata), "api_base": "http://model",
            "proxy_server_request": {"url": "/v1/chat/completions", "headers": dict(headers),
                                     "body": {"user": "u", "metadata": metadata,
                                              "messages": [{"role": "user", "content": [{"type": "image_url"}]}]}}},
        "standard_logging_object": {
            "id": "1", "response_cost": 0.1, "model_map_information": {"model_map_key": "m"}, "model_parameters": {"extra_headers": dict(headers)},
            "metadata": {"requester_metadata": requester, "requester_custom_headers": dict(headers),
                         "user_api_key_team_id": "t"}},
    }


def _leaves(node: object, seen: set[int] | None = None):
    """(anahtar, değer) çiftleri, her derinlikte; döngüsel yapıda da biter."""
    seen = set() if seen is None else seen
    if id(node) in seen:
        return
    if isinstance(node, dict):
        seen.add(id(node))
        for key in node:
            yield key, node[key]
            yield from _leaves(node[key], seen)
    elif isinstance(node, list | tuple):
        seen.add(id(node))
        for item in node:
            yield None, item
            yield from _leaves(item, seen)


def _leaked(logged: dict) -> list:
    return [key for key, value in _leaves(logged) if value == TOKEN]


def _token_names(logged: dict) -> list:
    return [key for key, _ in _leaves(logged) if isinstance(key, str) and key.lower() in NAMES]


async def _both(hook, record: dict) -> list[dict]:
    """Eşzamanlı ve eşzamansız kancanın döndürdüğü kayıtlar; `result` aynen döner."""
    result = object()
    logger = hook.guard_token_redactor
    out = [logger.logging_hook(record, result, "completion"),
           await logger.async_logging_hook(record, result, "acompletion")]
    assert all(r is result for _, r in out)
    return [kwargs for kwargs, _ in out]


def test_header_names_match_hisar_core(hook):
    assert frozenset(NAMES) == hook.GUARD_TOKEN_HEADERS


def test_logger_is_in_the_litellm_tree(hook):
    """Security şart 8: LiteLLM'in sır maskesi yalnızca kendi ağacının handler'ında."""
    assert hook.log.name.startswith("LiteLLM.")


@pytest.mark.parametrize("name", [*NAMES, "Hisar-Guard-Token", "X-HISAR-GUARD-TOKEN"])
async def test_token_is_hidden_everywhere_in_the_logged_copy(hook, name):
    for logged in await _both(hook, _record(name)):
        assert _leaked(logged) == []
        params, payload = logged["litellm_params"], logged["standard_logging_object"]
        for key in ("metadata", "litellm_metadata"):
            assert params[key]["headers"] == {name: "***", "x-deneme": CONTROL}
            assert params[key]["requester_metadata"]["headers"][name] == "***"
        assert params["proxy_server_request"]["headers"][name] == "***"
        assert params["proxy_server_request"]["body"]["metadata"]["headers"][name] == "***"
        assert payload["model_parameters"]["extra_headers"][name] == "***"
        # litellm_enterprise `x-` başlıklarını buraya ayrıca kopyalar (security şart 2)
        assert payload["metadata"]["requester_custom_headers"] == {name: "***", "x-deneme": CONTROL}
        assert payload["metadata"]["requester_metadata"]["headers"][name] == "***"


@pytest.mark.parametrize("name", NAMES)
async def test_live_request_is_not_changed_and_untouched_branches_are_shared(hook, name):
    """Geçit belirteci cevap denetiminde istekteki sözlükten okur; iz tekrarını önleyen durum paylaşılır kalır;
    resimli gövde kopyalanmaz."""
    record = _record(name)
    before = copy.deepcopy(record)
    live = record["litellm_params"]
    for logged in await _both(hook, record):
        assert record == before
        params = logged["litellm_params"]
        assert params["metadata"]["_otel_internal"] is live["metadata"]["_otel_internal"]
        body, live_body = (p["proxy_server_request"]["body"] for p in (params, live))
        assert body["messages"] is live_body["messages"]
        assert (logged["model"], logged["response_cost"], params["api_base"]) == ("m", 0.1, "http://model")


async def test_record_without_the_token_is_kept_as_is(hook):
    record = _record("baska-baslik")
    for logged in await _both(hook, record):
        assert logged == record
        assert logged["standard_logging_object"] is record["standard_logging_object"]
        assert logged["litellm_params"]["metadata"] is record["litellm_params"]["metadata"]


async def test_token_in_a_list_is_hidden(hook):
    record = {"litellm_params": {}, "standard_logging_object": {"calls": [{NAMES[0]: TOKEN}, ({NAMES[1]: TOKEN},)]}}
    for logged in await _both(hook, record):
        assert _leaked(logged) == []
    assert _leaked(record) == NAMES


@pytest.mark.parametrize("headers", [None, "metin", 3, [], ["a", ("b",)], {}, {1: TOKEN, None: "x"}])
async def test_unexpected_header_shapes_take_the_normal_path(hook, caplog, headers):
    record = {"litellm_params": {"metadata": {"headers": headers}, "litellm_metadata": None,
                                 "proxy_server_request": {"headers": headers}},
              "standard_logging_object": {"metadata": {"requester_metadata": headers}}}
    for logged in await _both(hook, record):
        assert logged == record
    assert caplog.records == []


MISSING = [{}, {"litellm_params": None, "standard_logging_object": None},
           {"litellm_params": {"metadata": None}, "standard_logging_object": {"metadata": None}}]


@pytest.mark.parametrize("record", MISSING)
async def test_missing_parts_take_the_normal_path(hook, caplog, record):
    for logged in await _both(hook, record):
        assert _leaked(logged) == []
    assert caplog.records == []


# --- kancanın kendi hatası (security şart 7 ve 9) ---

def _loop(record: dict) -> None:
    record["litellm_params"]["metadata"]["self"] = record["litellm_params"]["metadata"]
    record["standard_logging_object"]["self"] = record["standard_logging_object"]


def _unknown_error(record: dict) -> None:
    record["litellm_params"]["metadata"]["kap"] = Unwalkable()


def _top_level_name(record: dict) -> None:
    for branch in (*record["litellm_params"].values(), record["standard_logging_object"]):
        if isinstance(branch, dict):
            branch["Hisar-Guard-Token"] = TOKEN
    _loop(record)


@pytest.mark.parametrize("name", [*NAMES, "X-Hisar-Guard-Token"])
@pytest.mark.parametrize("breaks", [_loop, _unknown_error, _top_level_name])
async def test_failure_drops_every_field_holding_the_token(hook, caplog, name, breaks):
    record = _record(name)
    breaks(record)
    live = record["litellm_params"]["metadata"]
    for logged in await _both(hook, record):
        assert _token_names(logged) == [] and _leaked(logged) == []
        # iz ve harcama kaydı sürer; LiteLLM rezervasyonu kapatırken aynı nesneyi işaretler (kopya olamaz)
        params, payload = logged["litellm_params"], logged["standard_logging_object"]
        assert (logged["model"], logged["response_cost"], params["api_base"]) == ("m", 0.1, "http://model")
        kept = {"tags", "_otel_internal", "user_api_key_team_id", "user_api_key_budget_reservation"}
        assert set(params["metadata"]) == kept
        assert all(params["metadata"][key] is live[key] for key in kept)
        assert params["proxy_server_request"] == {"url": "/v1/chat/completions"}
        assert payload == {"id": "1", "response_cost": 0.1, "model_map_information": {"model_map_key": "m"},
                           "metadata": {"user_api_key_team_id": "t"}}
    assert live["headers"][name] == TOKEN                                  # canlı sözlük değişmez
    assert [r.getMessage() for r in caplog.records] == [REDACT_FAILED] * 2
    assert all(r.exc_info for r in caplog.records) and TOKEN not in caplog.text


async def test_failure_drops_values_it_cannot_read(hook, monkeypatch):
    """İçi okunamayan nesne belirteç taşıyabilir: tek başına ya da kap içinde atılır."""
    monkeypatch.setattr(hook, "redact_record", _fail)
    record = {"litellm_params": {"metadata": {"nesne": object(), "kap": [{"nesne": object()}], "duz": [1, ("a", None)]}}}
    for logged in await _both(hook, record):
        assert logged["litellm_params"]["metadata"] == {"duz": [1, ("a", None)]}


def _fail(_kwargs: dict) -> dict:
    raise Exception("zorla")


@pytest.mark.parametrize("name", NAMES)
async def test_failure_of_the_fallback_empties_the_metadata(hook, monkeypatch, caplog, name):
    monkeypatch.setattr(hook, "redact_record", _fail)
    monkeypatch.setattr(hook, "drop_unclean_fields", _fail)
    record = _record(name)
    before = copy.deepcopy(record)
    for logged in await _both(hook, record):
        assert logged == {"model": "m", "response_cost": 0.1,
                          "litellm_params": {"metadata": {}, "litellm_metadata": {}, "proxy_server_request": {}}}
    assert record == before
    assert [r.getMessage() for r in caplog.records] == [REDACT_FAILED, DROP_FAILED] * 2


@pytest.mark.parametrize("failing", [["redact_record"], ["redact_record", "drop_unclean_fields"]])
@pytest.mark.parametrize("record", MISSING)
async def test_failure_paths_accept_missing_parts(hook, monkeypatch, caplog, failing, record):
    for function in failing:
        monkeypatch.setattr(hook, function, _fail)
    with caplog.at_level(logging.ERROR):
        for logged in await _both(hook, {**record, "model": "m"}):
            assert logged["model"] == "m"
            assert logged.get("standard_logging_object") in (None, {"metadata": {}})
            if not record.get("standard_logging_object"):          # yük yoksa boş yük uydurulmaz
                assert logged.get("standard_logging_object") is None
    assert len(caplog.records) == 2 * len(failing)
