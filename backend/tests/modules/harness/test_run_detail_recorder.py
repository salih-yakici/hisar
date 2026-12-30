"""Koşu ayrıntısının yazılması (KAY K5, K7): cevap maskeyi beklemez, maske yapılamazsa içerik yok, bekleyen iş sınırlı,
koşu sınırı, karakter temizliği; logda ve sayaçta içerik yok. Toplu maske istemcisi (guard-service)."""
import asyncio
import json
import logging
import secrets
import uuid
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.messages import ToolMessage

from hisar_core import metrics
from hisar_core.log import is_secret_name
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.contract import CUT_PADDING, ExcerptState
from modules.harness.adapters import http_text_masker
from modules.harness.adapters.http_text_masker import HttpTextMasker
from modules.harness.domain import run_trail
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.run_detail import MaskedText, RunDetailLog, RunDetailStoreError, mask_texts, stored_steps
from modules.harness.domain.web_search import MaskingError
from modules.harness.services import run_detail
from modules.harness.services.call_trail import RunTrail, carry, current_call, note_files, open_call
from modules.harness.services.code_session import drain
from modules.harness.services.detail_capture import detail_share
from modules.harness.services.run_detail import RunDetailRecorder
from modules.harness.services.task_transcript import live_steps
from modules.harness.services.thread_service import message_out
from tests.modules.harness import test_mcp_write as mcp
from tests.modules.harness.run_detail_kit import TCKN, Details, Masker, recording
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call

TENANT, RUN = uuid.uuid4(), uuid.uuid4()
SECRET = "zümrüt projesi"


def details(text=SECRET, text_chars=200, run_chars=60000):
    log = RunDetailLog(text_chars, run_chars, is_secret_name)
    log.set_inputs("c1", {"alan": text})
    return log


def counted(outcome):
    return metrics.RUN_DETAIL.labels(outcome)._value.get()


async def test_answer_does_not_wait_for_the_mask():
    release = asyncio.Event()

    class Slow(Masker):
        async def mask(self, *args):
            await release.wait()
            return await super().mask(*args)
    runner = mcp.runner(ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, "c1"), answer("Bitti.")))
    store, _ = recording(runner, Slow())
    out = await asyncio.wait_for(runner.handle(mcp.PORTAL, mcp.ask()), 5)
    assert out.body["choices"][0]["message"]["content"] and store.rows == []
    release.set()
    await drain()
    assert len(store.rows) == 1


class Broken(Details):
    async def save(self, *args, **kw):
        raise RunDetailStoreError("DBAPIError")


class Gone(Details):
    async def save(self, *args, **kw):
        return False


@pytest.mark.parametrize(("masker", "store", "outcome"), [
    (Masker(), Details(), "written"), (Masker(fail=True), Details(), "mask_failed"),
    (Masker(), Broken(), "store_failed"), (Masker(), Gone(), "gone")])
async def test_each_outcome_is_counted_and_nothing_leaks_to_the_log(masker, store, outcome, caplog):
    caplog.set_level(logging.DEBUG)
    before = counted(outcome)
    RunDetailRecorder(masker, store).submit(TENANT, RUN, details())
    await drain()
    assert counted(outcome) == before + 1 and len(store.rows) == (outcome == "written")
    assert SECRET not in caplog.text and SECRET not in str([r.__dict__ for r in caplog.records])


async def test_slow_mask_writes_nothing(monkeypatch):
    monkeypatch.setattr(run_detail, "MASK_S", 0.01)

    class Hanging(Masker):
        async def mask(self, *args):
            await asyncio.sleep(60)
    store, before = Details(), counted("mask_failed")
    RunDetailRecorder(Hanging(), store).submit(TENANT, RUN, details())
    await drain()
    assert store.rows == [] and counted("mask_failed") == before + 1


@pytest.mark.parametrize("limit", ["JOBS_MAX", "CHARS_MAX"])
async def test_pending_work_is_bounded_and_frees_up(monkeypatch, limit):
    monkeypatch.setattr(run_detail, limit, 2 if limit == "JOBS_MAX" else 2 * details().size)
    recorder, store, before = RunDetailRecorder(Masker(), store := Details()), store, counted("overloaded")
    for _ in range(3):
        recorder.submit(TENANT, RUN, details())
    await drain()
    assert len(store.rows) == 2 and counted("overloaded") == before + 1
    recorder.submit(TENANT, RUN, details())
    await drain()
    assert len(store.rows) == 3


async def test_one_run_is_masked_at_a_time():
    class Watching(Masker):
        active = most = 0

        async def mask(self, *args):
            self.active += 1
            self.most = max(self.most, self.active)
            await asyncio.sleep(0.01)
            self.active -= 1
            return await super().mask(*args)
    masker = Watching()
    recorder = RunDetailRecorder(masker, Details())
    for _ in range(4):
        recorder.submit(TENANT, RUN, details())
    await drain()
    assert masker.most == 1


async def test_background_work_carries_no_request_context():
    from hisar_core.log import request_id_var
    seen = []

    class Looking(Masker):
        async def mask(self, *args):
            seen.append((current_call(), request_id_var.get()))
            return await super().mask(*args)
    token = request_id_var.set("istek-1")
    with open_call(RunTrail(), "c1"):
        RunDetailRecorder(Looking(), Details()).submit(TENANT, RUN, details())
    await drain()
    request_id_var.reset(token)
    assert seen == [(None, "istek-1")]


def full(texts):
    return {t: MaskedText(t, ExcerptState.FULL) for t in texts}


def test_run_budget_keeps_inputs_first_and_marks_the_rest():
    log = RunDetailLog(200, 300, is_secret_name)
    for i in range(3):
        log.set_inputs(f"c{i}", {"a": str(i) * 60})
        log.set_result(f"c{i}", "s" * 80 + str(i), ok=True)
    entries, truncated = log.fitted()
    assert truncated and all(entries[f"c{i}"]["inputs"] for i in range(3))
    assert [k for k, e in entries.items() if "output" in e] == ["c0"]


def test_only_limit_plus_padding_is_carried():
    log = details("x" * 10_000)
    assert mask_texts(log.fitted()[0]) == ["alan", "x" * (200 + CUT_PADDING)]


def test_odd_values_are_clean_json():
    log = RunDetailLog(200, 60000, is_secret_name)
    log.set_inputs("c1", {"nul": "a\x00b", "vekil": "a\ud800b", "nan": float("nan"), "boş": None, "evet": True,
                          "yok": {}, "dizi": [1, 2.5]})
    entries, truncated = log.fitted()
    (step,) = stored_steps(entries, full(mask_texts(entries)))
    assert not truncated and {i["name"]: i["text"] for i in step["inputs"]} == {
        "nul": "ab", "vekil": "ab", "nan": "NaN", "boş": "null", "evet": "true", "yok": "{}", "dizi.0": "1",
        "dizi.1": "2.5"}
    json.dumps(step, allow_nan=False).encode()


@pytest.mark.parametrize("name", ["a b", "a" * 61, "a/b", "", "ad@x"])
def test_odd_field_names_are_hidden(name):
    log = RunDetailLog(200, 60000, is_secret_name)
    log.set_inputs("c1", {name: "v"})
    entries, _ = log.fitted()
    (step,) = stored_steps(entries, full(mask_texts(entries)))
    assert step["inputs"][0]["name"] == "[alan]"


async def written(log):
    """Yazılacak adımlar, gerçek kesim ve maskeyle: çağrı kimliği → adım."""
    entries, _ = log.fitted()
    texts = mask_texts(entries)
    masked = await Masker().mask(TENANT, texts, log.text_chars)
    return {s["id"]: s for s in stored_steps(entries, dict(zip(texts, masked, strict=True)))}


async def test_value_of_a_named_secret_is_never_carried():
    """`{"name": "password", "value": …}`: iç içe, listede, sıra ve harf büyüklüğü ne olursa olsun. Girdide ham değer
    taşınmaz; sonuç metninde guard gizler, yazılan kayıtta yoktur."""
    data = {"headers": [{"name": "Authorization", "value": "sır-1"}, {"name": "Accept", "value": "json"}],
            "ayar": {"iç": {"value": {"a": ["sır-2"]}, "key": "password"}}, "x": [{"Name": "api_key", "Value": "sır-3"}]}
    log = RunDetailLog(2000, 60000, is_secret_name)
    log.set_inputs("c1", data)
    assert "sır-" not in str(log.fitted()[0])
    whole = json.dumps(data, ensure_ascii=False)
    for call, text in (("c2", whole), ("c3", '{"a":  1}'), ("c4", '[{"name": "x"'), ("c5", f"HTTP 400\n{whole}")):
        log.set_result(call, text, ok=True)
    log.set_result("c6", whole[:-20], ok=False)
    steps = await written(log)
    assert "sır-" not in str(steps)
    for shown in (steps["c2"]["output"], steps["c5"]["output"], steps["c6"]["message"]):
        assert '{"name": "Accept", "value": "json"}' in shown["text"]              # komşu çift açık
    assert [steps[c]["output"]["text"] for c in ("c3", "c4")] == ['{"a":  1}', '[{"name": "x"']      # olduğu gibi
    found = {i["name"]: i["text"] for i in steps["c1"]["inputs"]}
    assert (found["headers.0.value"], found["headers.1.value"], found["ayar.iç.value"], found["x.0.Value"]) == (
        "[gizlendi]", "json", "[gizlendi]", "[gizlendi]")


async def test_big_result_is_cleaned_before_it_is_cut():
    """600 NUL: önce kesilseydi metin sınırın altına iner, guard onu bütün sayar, sondaki yarım kimlik no açık kalırdı.
    Parola sınırın iki yanında."""
    pair = '{"name": "password", "value": "'
    head = "a " * 947 + TCKN + " "                                  # 1.894–1.905: ters sırada yarısı kalır
    text = "\x00" * 600 + head + "b" * (1990 - len(head) - len(pair)) + pair + "gizliparola" * 5 + '"}' + " c" * 50_000
    log = RunDetailLog(2000, 60000, is_secret_name)
    log.set_result("c1", text, ok=True)
    assert len(log.fitted()[0]["c1"]["output"]) == 2000 + CUT_PADDING
    out = (await written(log))["c1"]["output"]
    assert out["state"] == "cut" and TCKN[:4] not in out["text"] and "gizli" not in out["text"]


@pytest.mark.parametrize("text", ['[{"a": 1}, ' + "9, " * 500_000 + "1]", "[" * 500_000 + "]" * 500_000, '{"a": 1}'],
                         ids=["büyük", "iç içe", "küçük"])
def test_result_is_never_parsed(monkeypatch, text):
    def parsed(*args, **kw):
        raise AssertionError("sonuç çözüldü")
    monkeypatch.setattr(json, "loads", parsed)
    monkeypatch.setattr(json.JSONDecoder, "decode", parsed)
    log = RunDetailLog(2000, 60000, is_secret_name)
    log.set_result("c1", text, ok=True)
    assert log.fitted()[0]["c1"]["output"] == text[:2000 + CUT_PADDING]


def test_deep_and_wide_inputs_are_bounded():
    deep: dict = {"x": "son"}
    for _ in range(20):
        deep = {"d": deep}
    log = RunDetailLog(200, 60000, is_secret_name)
    log.set_inputs("c1", {"derin": deep, **{f"f{i}": "v" for i in range(100)}})
    entries, truncated = log.fitted()
    assert truncated and len(entries["c1"]["inputs"]) == 40 and "son" not in str(entries)


# --- toplu maske istemcisi ------------------------------------------------------------------------------------------
def client(handler):
    token = secrets.token_urlsafe(24)
    return HttpTextMasker(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://guard-service:8500/",
                          token), token


async def test_client_sends_batches_of_twenty_with_its_token():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"items": [{"text": t.upper(), "state": "full"}
                                                   for t in json.loads(request.read())["texts"]]})
    adapter, token = client(handler)
    out = await adapter.mask(TENANT, [f"m{i}" for i in range(45)], 300)
    assert [m.text for m in out] == [f"M{i}" for i in range(45)] and out[0].state is ExcerptState.FULL
    assert [len(json.loads(r.content)["texts"]) for r in seen] == [20, 20, 5]
    assert str(seen[0].url) == "http://guard-service:8500/internal/mask-batch"
    assert seen[0].headers[SERVICE_TOKEN_HEADER] == token
    assert {k: v for k, v in json.loads(seen[0].content).items() if k != "texts"} == {"tenant_id": str(TENANT),
                                                                                     "limit": 300}


BAD = {"kısa": {"items": []}, "durum": {"items": [{"text": "x", "state": "başka"}]}, "biçim": ["x"],
       "metin": {"items": [{"text": 5, "state": "full"}]}, "alan": {"items": [{"state": "full"}]}}


@pytest.mark.parametrize("kind", [*BAD, "404", "503", "json", "timeout", "connect"])
async def test_client_fails_closed_with_a_fixed_code(kind):
    def handler(request):
        if kind == "timeout":
            raise httpx.ReadTimeout(SECRET)
        if kind == "connect":
            raise httpx.ConnectError(SECRET)
        if kind.isdigit():
            return httpx.Response(int(kind), text=SECRET)
        return httpx.Response(200, text="{") if kind == "json" else httpx.Response(200, json=BAD[kind])
    adapter, _ = client(handler)
    with pytest.raises(MaskingError) as info:
        await adapter.mask(TENANT, [SECRET], 300)
    assert SECRET not in repr(info.value) and info.value.__cause__ is None and info.value.__context__ is None
    assert info.value.reason == {"timeout": "timeout", "connect": "network", "404": "http_404",
                                 "503": "http_503"}.get(kind, "bad_response")


async def test_slow_guard_times_out(monkeypatch):
    monkeypatch.setattr(http_text_masker, "REQUEST_S", 0.01)

    async def handler(request):
        await asyncio.sleep(60)
    with pytest.raises(MaskingError, match="timeout"):
        await client(handler)[0].mask(TENANT, ["x"], 300)


async def test_thread_dump_step_events_and_task_transcript_leave_the_checkpoint_share_out():
    """Checkpoint'teki iletide ayrıntı payı var; ondan üretilen hiçbir çıktıda yok."""
    trail = RunTrail(details=details())
    step = Step("run_code", {}, True, call_id="c1")
    message = ToolMessage("sonuç", tool_call_id="c1", artifact={
        **run_trail.pack([step], [], [], "koşu"), **detail_share(trail, "c1", ["https://a.b"], "koşu")})
    assert SECRET in str(message.artifact)
    assert SECRET not in str(message_out(message)) and "hisar_detail" not in str(message_out(message))
    assert SECRET not in str(run_trail.unpack(message.artifact, "koşu"))

    class Saver:
        async def alist(self, config, limit):
            yield SimpleNamespace(config={"configurable": {}}, checkpoint={"channel_values": {"messages": [message]}})
    live = await live_steps(Saver(), "t")
    assert live[0]["tool"] == "run_code" and SECRET not in str(live) and "a.b" not in str(live)


def test_files_of_a_sealed_sub_assistant_do_not_reach_the_parent_step():
    parent = RunTrail(details=RunDetailLog(200, 2000, is_secret_name))
    file = SimpleNamespace(name="gizli-rapor.pptx", content_type="x", size_bytes=1)
    with open_call(parent, "d1") as call:
        with open_call(parent.child("d1", sealed=True), "w1"):
            note_files([file])
        carry(AgentResult(""), AgentResult("", files=[file]))
    assert call.files == [file] and parent.details.fitted()[0] == {}
    with open_call(parent, "c1"):                           # kendi dosyası yazılır
        note_files([file])
    assert parent.details.fitted()[0]["c1"]["files"] == ["gizli-rapor.pptx"]
