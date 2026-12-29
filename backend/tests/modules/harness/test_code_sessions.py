"""Kod çalıştırma oturumunun yaşamı (CAK): kilide yol açan yedi yolun her birinde sonraki mesaj çalışır ve açık alan
kalmaz; bozuk açılış doğru iletiyle döner ve sırayı tıkamaz; kapanış iptalden bağımsız tamamlanır."""
import asyncio
import gc
import logging
import uuid
import weakref

import anyio
import pytest

from hisar_core.errors import AppError
from hisar_core.log import request_id_var
from hisar_core.org_token import outgoing_org_token, provide_org_token
from modules.harness.services import code_queue, code_session, code_tools, gate_queue
from modules.harness.services.agent_runner import ConcurrencyGate
from modules.harness.services.code_queue import CodeGates
from modules.sandbox.contract import ExecOutcome
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import (
    PORTAL_USER,
    TENANT,
    FakeFiles,
    ScriptedModel,
    answer,
    body,
    code_runner,
    code_sandbox,
    tool_call,
)

BUSY = "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene"
DOWN = "Kod çalıştırma ortamına ulaşılamadı"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    """Süreler kısaltılır; oranları gerçeğininki (tutma < açılış)."""
    monkeypatch.setattr(gate_queue, "POLL_S", 0.01)
    monkeypatch.setattr(code_queue, "RETRY_S", 0.01)


def gates() -> CodeGates:
    return CodeGates(ConcurrencyGate(), ConcurrencyGate(), ConcurrencyGate())


def run_code(code="print(1)", cid="c1"):
    return tool_call("run_code", {"code": code}, cid)


def ask(conversation=None):
    return body(model="assistant:veri", metadata={"hisar_workspace": str(conversation)} if conversation else {})


def tool_texts(model):
    return [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]


async def next_message_works(sandbox, code_gates, conversation, files=None):
    """Aynı sohbetin sonraki mesajı kod çalıştırır; bitince açık alan ve tutulan yer kalmaz."""
    sandbox.script = None
    model = ScriptedModel(run_code(), answer("Tamam."))
    out = await code_runner(model, sandbox, files or FakeFiles(), code_gates=code_gates).handle(
        PORTAL_USER, ask(conversation))
    assert out.body["metadata"]["steps"][0]["ok"] is True
    await settled(sandbox, code_gates)


async def settled(sandbox, code_gates):
    await code_session.drain(1)
    assert sandbox.boxes == {}
    for gate in (code_gates.tenant, code_gates.platform, code_gates.workspace):
        assert not any(gate._leases.values()) and not any(gate._waiting.values())


class Slow(FakeSandboxes):
    """Açılışı (ya da kapanışı) `gate` olayına kadar bekleten sahte."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.opening, self.release = asyncio.Event(), asyncio.Event()

    async def open(self, *args, **kw):
        self.opening.set()
        await self.release.wait()
        return await super().open(*args, **kw)


# --- yedi yol ------------------------------------------------------------------------------------------------------

async def test_two_parallel_first_calls_share_one_space():
    two = {"role": "assistant", "content": None, "tool_calls": run_code("print(1)", "a")["tool_calls"]
           + run_code("print(2)", "b")["tool_calls"]}
    sandbox, code_gates, conv = code_sandbox(), gates(), uuid.uuid4()
    out = await code_runner(ScriptedModel(two, answer("Tamam.")), sandbox, FakeFiles(), code_gates=code_gates).handle(
        PORTAL_USER, ask(conv))
    assert [s["ok"] for s in out.body["metadata"]["steps"]] == [True, True] and len(sandbox.opened) == 1
    await next_message_works(sandbox, code_gates, conv)


async def test_error_after_the_space_opened_leaves_nothing_behind():
    sandbox, code_gates, conv = code_sandbox(), gates(), uuid.uuid4()
    real = sandbox.put_files

    async def broken(tenant_id, session_id, files):
        raise AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)")
    sandbox.put_files = broken
    model = ScriptedModel(run_code(), answer("Olmadı."))
    out = await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    assert out.body["metadata"]["steps"][0]["error"] == "failed"
    sandbox.put_files = real
    await next_message_works(sandbox, code_gates, conv)


async def test_space_is_single_use_and_closes_when_the_run_ends():
    """Askı ve yarım sürdürme yolu kalktı: ad koşular arasında paylaşılmaz, alan kapanır; sonraki mesaj yenisini açar."""
    sandbox, code_gates, conv = code_sandbox(), gates(), uuid.uuid4()
    await next_message_works(sandbox, code_gates, conv)
    await next_message_works(sandbox, code_gates, conv)
    names = [o.id for o in sandbox.opened]
    assert len(set(names)) == 2 and all(n.startswith("s-") for n in names) and sandbox.closed == names


async def test_failed_restore_opens_a_clean_space():
    sandbox, code_gates, conv, files = code_sandbox(), gates(), uuid.uuid4(), FakeFiles()
    files.workspaces[(TENANT, conv)] = b"arsiv degil"
    await next_message_works(sandbox, code_gates, conv, files)
    assert len(sandbox.opened) == 2 and files.workspaces[(TENANT, conv)] == b"arsiv degil"


async def test_stop_while_opening_waits_for_the_space_and_closes_it():
    sandbox, code_gates, conv = Slow(), gates(), uuid.uuid4()
    run = asyncio.create_task(code_runner(ScriptedModel(run_code(), answer("x")), sandbox, FakeFiles(),
                                          code_gates=code_gates).handle(PORTAL_USER, ask(conv)))
    await sandbox.opening.wait()
    run.cancel()
    asyncio.get_running_loop().call_later(0.05, sandbox.release.set)        # alan durdurmadan sonra açıldı
    with pytest.raises(asyncio.CancelledError):
        await run
    await code_session.drain(1)
    assert len(sandbox.opened) == 1 and sandbox.closed == [sandbox.opened[0].id]
    await next_message_works(sandbox, code_gates, conv)


async def test_command_longer_than_its_share_returns_and_frees_everything(monkeypatch):
    monkeypatch.setattr(code_tools, "COMMAND_MAX_S", 0.05)
    sandbox, code_gates, conv = code_sandbox(), gates(), uuid.uuid4()
    real = sandbox.exec

    async def hangs(tenant_id, session_id, argv, timeout_s=None):
        if argv[0] == "python":
            await asyncio.sleep(5)
        return await real(tenant_id, session_id, argv, timeout_s)
    sandbox.exec = hangs
    model = ScriptedModel(run_code(), answer("Uzun sürdü."))
    out = await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    assert "çıkış kodu: 124 (süre doldu)" in tool_texts(model)[0]
    assert out.body["metadata"]["steps"][0]["error"] == "failed"            # `timeout` değil: araç katmanı kesmedi
    sandbox.exec = real
    await next_message_works(sandbox, code_gates, conv)


async def test_close_finishes_even_if_the_request_scope_is_cancelled():
    """İstemci koptu (Starlette anyio kapsamını iptal eder, her bekleyiş yeniden iptal olur): kapanış yine biter."""
    sandbox, code_gates, conv, files = code_sandbox(), gates(), uuid.uuid4(), FakeFiles()
    delivering = asyncio.Event()
    save = files.save_generated

    async def slow(*args, **kw):
        delivering.set()
        await asyncio.sleep(5)
        return await save(*args, **kw)
    files.save_generated = slow
    async with anyio.create_task_group() as group:
        group.start_soon(code_runner(ScriptedModel(run_code(), answer("x")), sandbox, files,
                                     code_gates=code_gates).handle, PORTAL_USER, ask(conv))
        await delivering.wait()
        group.cancel_scope.cancel()
    await code_session.drain(1)
    assert sandbox.boxes == {} and (TENANT, conv) in files.workspaces       # kaydedildi ve kapandı
    files.save_generated = save
    await next_message_works(sandbox, code_gates, conv, files)


# --- açılış --------------------------------------------------------------------------------------------------------

async def test_space_that_never_opens_reports_unreachable_and_is_tried_twice():
    class Broken(FakeSandboxes):
        tries = 0

        async def open(self, *args, **kw):
            self.tries += 1
            raise AppError("sandbox_unavailable", 502, DOWN)
    sandbox, code_gates = Broken(), gates()
    model = ScriptedModel(run_code(cid="a"), run_code(cid="b"), run_code(cid="c"), answer("Olmadı."))
    out = await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates).handle(PORTAL_USER, ask())
    assert all(DOWN in text for text in tool_texts(model)) and len(tool_texts(model)) == 3
    assert sandbox.tries == 2 and [s["ok"] for s in out.body["metadata"]["steps"]] == [False] * 3
    await settled(sandbox, code_gates)


async def test_opening_is_cut_at_its_own_share_and_the_late_space_is_closed(monkeypatch):
    monkeypatch.setattr(code_session, "HOLD_S", 0.02)
    monkeypatch.setattr(code_session, "OPEN_S", 0.05)
    sandbox, code_gates = Slow(), gates()
    model = ScriptedModel(run_code(), answer("Olmadı."))
    asyncio.get_running_loop().call_later(0.2, sandbox.release.set)
    await code_runner(model, sandbox, FakeFiles(), code_gates=code_gates).handle(PORTAL_USER, ask())
    assert DOWN in tool_texts(model)[0]
    await settled(sandbox, code_gates)


async def test_broken_openings_do_not_hold_another_runs_command(monkeypatch):
    """10 bozuk açılış platformun bütün yerlerini tutsa da başka koşunun komutu `HOLD_S`'den uzun beklemez."""
    monkeypatch.setattr(code_session, "HOLD_S", 0.05)
    monkeypatch.setattr(code_session, "OPEN_S", 1.0)
    code_gates, stuck, healthy = gates(), Slow(), code_sandbox()
    runs = [asyncio.create_task(code_runner(ScriptedModel(run_code(), answer("x")), stuck, FakeFiles(),
                                            code_gates=code_gates).handle(PORTAL_USER, ask())) for _ in range(10)]
    await stuck.opening.wait()
    started = asyncio.get_running_loop().time()
    out = await code_runner(ScriptedModel(run_code(), answer("Tamam.")), healthy, FakeFiles(),
                            code_gates=code_gates).handle(PORTAL_USER, ask())
    # Önünde beş ikili bozuk açılış var (kurumun payı 2): her biri en çok `HOLD_S` tutar
    assert out.body["metadata"]["steps"][0]["ok"] is True
    assert asyncio.get_running_loop().time() - started < 0.7
    for run in runs:
        run.cancel()
    stuck.release.set()
    await asyncio.gather(*runs, return_exceptions=True)
    await code_session.drain(1)
    assert stuck.boxes == {}


# --- ömür ----------------------------------------------------------------------------------------------------------

async def test_space_is_renewed_while_the_run_lives_and_not_after(monkeypatch):
    monkeypatch.setattr(code_session, "HEARTBEAT_S", 0.01)
    sandbox, code_gates = code_sandbox(), gates()

    class Thinking(ScriptedModel):
        async def complete(self, caller, body):
            if self.calls:
                await asyncio.sleep(0.05)                    # model düşünürken de yaşam sinyali
            return await super().complete(caller, body)
    await code_runner(Thinking(run_code(), answer("Tamam.")), sandbox, FakeFiles(), code_gates=code_gates).handle(
        PORTAL_USER, ask())
    count = len(sandbox.renewed)
    assert count >= 2 and set(sandbox.renewed) == {sandbox.opened[0].id}
    await asyncio.sleep(0.05)
    assert len(sandbox.renewed) == count
    await settled(sandbox, code_gates)


async def test_space_lost_during_the_run_says_unreachable_and_saves_nothing():
    """sandbox-service 90 sn'den uzun durdu: alan düştü. Boş alanla sürülmez, eski kayıt ezilmez."""
    sandbox, code_gates, conv, files = code_sandbox(), gates(), uuid.uuid4(), FakeFiles()
    await next_message_works(sandbox, code_gates, conv, files)
    kept = files.workspaces[(TENANT, conv)]

    class Losing(ScriptedModel):
        async def complete(self, caller, body):
            if len(self.calls) == 1:
                sandbox.boxes.clear()
            return await super().complete(caller, body)
    model = Losing(run_code(cid="a"), run_code(cid="b"), run_code(cid="c"), answer("Olmadı."))
    opened = len(sandbox.opened)
    await code_runner(model, sandbox, files, code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    assert [DOWN in text for text in tool_texts(model)] == [False, True, True]
    assert len(sandbox.opened) == opened + 1 and files.workspaces[(TENANT, conv)] == kept
    await next_message_works(sandbox, code_gates, conv, files)


# --- kapanış -------------------------------------------------------------------------------------------------------

async def test_answer_does_not_wait_longer_than_its_cap_for_the_close(monkeypatch):
    monkeypatch.setattr(code_session, "ANSWER_WAIT_S", 0.05)
    sandbox, code_gates, conv, files = code_sandbox(), gates(), uuid.uuid4(), FakeFiles()
    go, write = asyncio.Event(), files.save_workspace

    async def slow(*args):
        await go.wait()
        await write(*args)
    files.save_workspace = slow
    out = await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, files,
                            code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    assert out.body["choices"][0]["message"]["content"] == "Tamam." and sandbox.closed == []
    go.set()
    await settled(sandbox, code_gates)
    assert (TENANT, conv) in files.workspaces


async def test_saving_has_an_absolute_cap_then_the_space_closes(monkeypatch, caplog):
    monkeypatch.setattr(code_session, "SAVE_S", 0.05)
    monkeypatch.setattr(code_session, "HEARTBEAT_S", 0.01)
    sandbox, code_gates, conv, files = code_sandbox(), gates(), uuid.uuid4(), FakeFiles()

    async def never(*args):
        await asyncio.sleep(5)
    files.save_workspace = never
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, files,
                          code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    assert [r.code for r in caplog.records if r.message == "agent.workspace_save_failed"] == ["timeout"]
    count = len(sandbox.renewed)
    await asyncio.sleep(0.03)
    assert len(sandbox.renewed) == count                                    # yenileme de durdu
    await settled(sandbox, code_gates)


async def test_the_close_job_carries_no_user_token_only_log_ids():
    """`security` Y3: arkada süren iş kullanıcı belirtecini ve istek nesnesini tutmaz."""
    sandbox, code_gates, conv, files, seen = code_sandbox(), gates(), uuid.uuid4(), FakeFiles(), []
    provide_org_token(lambda: asyncio.sleep(0, "belirteç"))
    marked, write = request_id_var.set("req-1"), files.save_workspace

    async def save(*args):
        seen.append((await outgoing_org_token(), request_id_var.get()))
        await write(*args)
    files.save_workspace = save
    await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, files,
                      code_gates=code_gates).handle(PORTAL_USER, ask(conv))
    request_id_var.reset(marked)
    assert seen == [(None, "req-1")]


async def test_the_close_job_releases_the_request_while_it_is_still_saving(monkeypatch):
    """`security` Y3: cevap döndükten sonra süren kaydetme, isteğin araçlarını (ekler, girdiler) bellekte tutmaz."""
    monkeypatch.setattr(code_session, "ANSWER_WAIT_S", 0.05)
    made, build = [], code_tools.CodeTools.__init__

    def tracked(self, *args, **kw):
        made.append(weakref.ref(self))
        build(self, *args, **kw)
    monkeypatch.setattr(code_tools.CodeTools, "__init__", tracked)
    sandbox, code_gates, files = code_sandbox(), gates(), FakeFiles()
    saving, go = asyncio.Event(), asyncio.Event()

    async def slow(*args):
        saving.set()
        await go.wait()
    files.save_workspace = slow
    await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, files,
                      code_gates=code_gates).handle(PORTAL_USER, ask(uuid.uuid4()))
    await saving.wait()
    for _ in range(300):                    # asyncio iptal edilen zamanlayıcıyı bağlamıyla tutar; çoğalınca hepsini atar
        asyncio.get_running_loop().call_later(60, int).cancel()
    await asyncio.sleep(0)
    gc.collect()
    assert made and [ref() for ref in made] == [None] * len(made) and sandbox.closed == []
    go.set()
    await settled(sandbox, code_gates)


async def test_failed_close_is_logged_and_does_not_change_the_answer(caplog):
    sandbox, code_gates = code_sandbox(), gates()

    async def fails(tenant_id, session_id):
        raise AppError("sandbox_unavailable", 502, DOWN)
    sandbox.close = fails
    with caplog.at_level(logging.INFO, "hisar.agent"):
        out = await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, FakeFiles(),
                                code_gates=code_gates).handle(PORTAL_USER, ask())
    assert out.body["choices"][0]["message"]["content"] == "Tamam."
    assert [r.error_code for r in caplog.records if r.message == "agent.sandbox_close_failed"] == [
        "sandbox_unavailable"]


async def test_closed_space_reports_how_long_it_was_held_and_busy(caplog):
    sandbox, code_gates = code_sandbox(), gates()
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await code_runner(ScriptedModel(run_code(), answer("Tamam.")), sandbox, FakeFiles(),
                          code_gates=code_gates).handle(PORTAL_USER, ask())
    (closed,) = [r for r in caplog.records if r.message == "agent.sandbox_closed"]
    assert 0 <= closed.busy_ms <= closed.held_ms


def test_result_type_is_the_sandbox_contracts():
    assert ExecOutcome(124, "", "", 0, True, False) == code_tools.TIMED_OUT
