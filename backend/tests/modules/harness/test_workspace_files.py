"""Sohbetin saklanan dosyaları (CAK, ADR-053): yükle, kaydet, birleştir; okunamayan ya da bozuk kayıt ezilmez, silinen
sohbete geri yazılmaz, kurumlar ayrı, günlükte içerik yok."""
import asyncio
import io
import logging
import tarfile
import uuid

import pytest

from hisar_core.errors import AppError
from hisar_core.objectstore import StorageError
from modules.harness.adapters.s3_file_store import S3FileStore
from modules.harness.services import gate_queue, workspace_files
from modules.sandbox.contract import ExecOutcome
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.contracts.sandbox.fakes.archive import pack_files
from tests.modules.harness.test_agent_runner import (
    CALLER,
    PORTAL_USER,
    TENANT,
    FakeFiles,
    ScriptedModel,
    answer,
    code_limits,
    code_runner,
)
from tests.modules.harness.test_code_sessions import ask, gates, run_code, settled

SECRET_NAME = "zam-listesi-2026.csv"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(gate_queue, "POLL_S", 0.01)


def writer(**files):
    """Komutu verilen dosyaları yazan sandbox; `seen`: komut anındaki dosyalar."""
    seen: list[dict[str, bytes]] = []

    def script(box, argv):
        if argv[0] == "python":
            seen.append(dict(box))
            box.update({name.replace("__", "/"): data for name, data in files.items()})
        elif argv[:2] == ["bash", "-c"]:                         # önceki turun çıktısı previous/ altına
            for path in [p for p in box if p.startswith("output/")]:
                box["previous/" + path[7:]] = box.pop(path)
        return ExecOutcome(0, "", "", 1, False, False)
    sandbox = FakeSandboxes(script=script)
    sandbox.seen = seen
    return sandbox


async def turn(sandbox, files, conversation, code_gates=None, caller=PORTAL_USER, limits=None):
    model = ScriptedModel(run_code(), answer("Tamam."))
    out = await code_runner(model, sandbox, files, code_gates=code_gates or gates(), limits=limits).handle(
        caller, ask(conversation))
    assert out.body["metadata"]["steps"][0]["ok"] is True


def stored(files, conversation, tenant=TENANT):
    with tarfile.open(fileobj=io.BytesIO(files.workspaces[(tenant, conversation)]), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers()}


async def test_files_are_there_in_the_next_message_and_outputs_move_to_previous():
    files, conv = FakeFiles(), uuid.uuid4()
    first = writer(veri=b"1", output__rapor=b"A")
    await turn(first, files, conv)
    assert stored(files, conv) == {"veri": b"1", "output/rapor": b"A"}           # skills/, .hisar/ girmez
    second = writer(ek=b"2")
    await turn(second, files, conv)
    assert second.seen[0]["veri"] == b"1" and second.seen[0]["previous/rapor"] == b"A"
    assert "skills/excel-report/scripts/report.py" in second.seen[0]             # platform dosyası sonra yazılır
    assert stored(files, conv) == {"veri": b"1", "ek": b"2", "previous/rapor": b"A"}


async def test_only_portal_chat_and_only_when_kept():
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(veri=b"1"), files, conv, caller=CALLER)
    await turn(writer(veri=b"1"), files, conv, limits=code_limits(sandbox_workspace_mb=0))     # 0: hiç saklama
    assert files.workspaces == {}


async def test_concurrent_runs_merge_and_the_last_one_wins_a_name():
    files, conv, code_gates = FakeFiles(), uuid.uuid4(), gates()
    await turn(writer(ortak=b"ilk"), files, conv, code_gates)
    slow, quick = writer(ortak=b"yavas", a=b"1"), writer(ortak=b"hizli", b=b"2")
    waiting, go = asyncio.Event(), asyncio.Event()
    real = slow.exec

    async def held(tenant_id, session_id, argv, timeout_s=None):
        if argv[0] == "python":
            waiting.set()
            await go.wait()
        return await real(tenant_id, session_id, argv, timeout_s)
    slow.exec = held
    late = asyncio.create_task(turn(slow, files, conv, code_gates))
    await waiting.wait()
    await turn(quick, files, conv, code_gates)
    go.set()
    await late
    assert stored(files, conv) == {"ortak": b"yavas", "a": b"1", "b": b"2"}


async def test_two_saves_at_the_same_moment_lose_nothing():
    """Teslim notu 1: iki koşu aynı anda okuyup yazarsa biri ötekini ezmez (konuşma başına kısa kilit)."""
    files, conv, code_gates = FakeFiles(), uuid.uuid4(), gates()
    read = files.read_workspace

    async def slow_read(*args):
        data = await read(*args)
        await asyncio.sleep(0.02)
        return data
    files.read_workspace = slow_read
    await asyncio.gather(turn(writer(a=b"1"), files, conv, code_gates), turn(writer(b=b"2"), files, conv, code_gates))
    assert stored(files, conv) == {"a": b"1", "b": b"2"}


async def test_without_the_lock_nothing_is_written(monkeypatch, caplog):
    monkeypatch.setattr(workspace_files, "LOCK_WAIT_S", 0.03)
    files, conv, code_gates = FakeFiles(), uuid.uuid4(), gates()
    await turn(writer(a=b"1"), files, conv, code_gates)
    kept = files.workspaces[(TENANT, conv)]
    await code_gates.workspace.enter(workspace_files.lock_key(TENANT, conv), 1)
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await turn(writer(a=b"2"), files, conv, code_gates)
    assert files.workspaces[(TENANT, conv)] == kept
    assert [r.code for r in caplog.records if r.message == "agent.workspace_save_failed"] == ["locked"]


async def test_reading_failure_starts_empty_and_keeps_the_old_record(caplog):
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(a=b"1"), files, conv)
    kept, read, down = files.workspaces[(TENANT, conv)], files.read_workspace, [True]

    async def broken(*args):
        if down.pop() if down else False:
            raise AppError("storage_unavailable", 502, "Depolama hatası: AccessDenied")
        return await read(*args)
    files.read_workspace = broken
    sandbox = writer(b=b"2")
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await turn(sandbox, files, conv)
    assert "a" not in sandbox.seen[0] and files.workspaces[(TENANT, conv)] == kept
    assert [r.code for r in caplog.records if r.message == "agent.workspace_restore_failed"] == ["storage_unavailable"]


async def test_store_down_while_saving_keeps_the_old_record():
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(a=b"1"), files, conv)
    kept, read, calls = files.workspaces[(TENANT, conv)], files.read_workspace, []

    async def later_broken(*args):
        calls.append(1)
        if len(calls) > 1:
            raise AppError("storage_unavailable", 502, "Depolama hatası: AccessDenied")
        return await read(*args)
    files.read_workspace = later_broken
    await turn(writer(b=b"2"), files, conv)
    assert files.workspaces[(TENANT, conv)] == kept


@pytest.mark.parametrize("kind", ["corrupt", "too_big"])
async def test_unusable_archive_opens_a_clean_space_and_is_not_overwritten(kind, caplog):
    files, conv, sandbox = FakeFiles(), uuid.uuid4(), writer(b=b"2")
    old = b"bozuk" if kind == "corrupt" else pack_files({"buyuk": bytes(range(256)) * 64})
    if kind == "too_big":
        sandbox.max_file = 100
    files.workspaces[(TENANT, conv)] = old
    code_gates = gates()
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await turn(sandbox, files, conv, code_gates)
    assert files.workspaces[(TENANT, conv)] == old and len(sandbox.opened) == 2
    assert not {"b", "buyuk"} & set(sandbox.seen[0])                              # yarım içerikle sürülmez
    assert [r.code for r in caplog.records if r.message == "agent.workspace_restore_failed"] == [
        "sandbox_write_failed" if kind == "corrupt" else "sandbox_file_too_large"]
    await settled(sandbox, code_gates)


async def test_too_large_workspace_is_not_written_and_the_old_one_stays(caplog):
    import os
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(a=b"1"), files, conv)
    kept = files.workspaces[(TENANT, conv)]
    with caplog.at_level(logging.INFO, "hisar.agent"):
        await turn(writer(buyuk=os.urandom(1_200_000)), files, conv)              # sınır 1 MB
    assert files.workspaces[(TENANT, conv)] == kept
    assert [r.code for r in caplog.records if r.message == "agent.workspace_save_failed"] == ["sandbox_file_too_large"]


@pytest.mark.parametrize("merging", [False, True])
async def test_deleted_chat_is_not_written_back(merging):
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(a=b"1"), files, conv)
    sandbox, read, calls = writer(b=b"2"), files.read_workspace, []

    async def deleted_meanwhile(*args):
        calls.append(1)
        if len(calls) == 2 and merging:                          # önce başka koşu yazmış, sonra sohbet silinmiş
            return pack_files({"baska": b"3"})
        if len(calls) >= 2:
            files.workspaces.clear()
        return await read(*args)
    files.read_workspace = deleted_meanwhile
    await turn(sandbox, files, conv)
    assert files.workspaces == {}


async def test_opening_renews_the_record_so_it_does_not_expire_during_the_run():
    """Teslim notu 2: süpürücü son yazıma bakar; açılışta aynı içerik yeniden yazılır, süre baştan başlar."""
    files, conv = FakeFiles(), uuid.uuid4()
    await turn(writer(a=b"1"), files, conv)
    before, sandbox = files.workspaces[(TENANT, conv)], writer(b=b"2")
    files.workspace_writes.clear()
    await turn(sandbox, files, conv)
    assert files.workspace_writes[0] == before and len(files.workspace_writes) == 2


async def test_tenants_are_apart():
    from dataclasses import replace
    files, conv, other = FakeFiles(), uuid.uuid4(), uuid.uuid4()
    await turn(writer(gizli=b"1"), files, conv)
    sandbox = writer(b=b"2")
    await turn(sandbox, files, conv, caller=replace(PORTAL_USER, tenant_id=other))
    assert "gizli" not in sandbox.seen[0]
    assert set(stored(files, conv)) == {"gizli"} and set(stored(files, conv, other)) == {"b"}


async def test_logs_carry_no_name_key_or_conversation(caplog):
    files, conv = FakeFiles(), uuid.uuid4()
    with caplog.at_level(logging.DEBUG):
        await turn(writer(**{SECRET_NAME: b"1"}), files, conv)
        await turn(writer(**{SECRET_NAME: b"2"}), files, conv)
        files.workspaces[(TENANT, conv)] = SECRET_NAME.encode()
        await turn(writer(a=b"3"), files, conv)
    text = "\n".join(str(r.__dict__) for r in caplog.records)
    assert SECRET_NAME not in text and str(conv) not in text and conv.hex not in text and "workspaces/" not in text
    (first, _) = [r for r in caplog.records if r.message == "agent.workspace_saved"]
    assert first.bytes > 0 and first.ms >= 0 and first.merged is False


# --- depo adaptörü ---------------------------------------------------------------------------------------------------

class Bucket:
    def __init__(self, error=None):
        self.objects, self.error, self.types = {}, error, []

    async def get(self, key):
        if self.error:
            raise StorageError(self.error)
        return self.objects.get(key)

    async def put(self, key, data, content_type):
        if self.error:
            raise StorageError(self.error)
        self.objects[key] = data
        self.types.append(content_type)


async def test_store_takes_ids_and_keeps_missing_apart_from_unreadable():
    conv, bucket = uuid.uuid4(), Bucket()
    store = S3FileStore(bucket, None, None)
    assert await store.read_workspace(TENANT, conv) is None
    await store.save_workspace(TENANT, conv, b"x")
    assert bucket.objects == {f"workspaces/{TENANT}/{conv}.tgz": b"x"} and bucket.types == ["application/gzip"]
    assert await store.read_workspace(uuid.uuid4(), conv) is None                 # başka kurum
    down = S3FileStore(Bucket("AccessDenied"), None, None)
    for call in (down.read_workspace(TENANT, conv), down.save_workspace(TENANT, conv, b"x")):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "storage_unavailable"


async def test_reading_cut_short_does_not_let_the_run_save():
    """Açılış süresi okuma sırasında doldu: kayıt var mı bilinmiyor, o koşu yazmaz."""
    files = FakeFiles()

    async def slow(*args):
        await asyncio.sleep(5)
    files.read_workspace = slow
    kept = workspace_files.WorkspaceFiles(files, gates().workspace, TENANT, uuid.uuid4(), 1000)
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.02):
            await kept.load()
    assert kept.keeps is False and await kept.load() is None
