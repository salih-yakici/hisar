"""Çalışma alanı arşivi (CAK): gerçek GNU `tar` / `find` ile, sandbox'taki gibi kök olmayan kullanıcı, salt okunur kök ve
boyutu sınırlı /workspace. İmaj Postgres testlerininki (Debian; sandbox imajı gibi GNU araçları taşır)."""
import asyncio
import io
import tarfile
import time
from collections import Counter
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from testcontainers.core.container import DockerContainer

from apps.sandbox_service.main import create_app
from hisar_core.errors import AppError
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.domain import k8s
from modules.sandbox.services import workspace_archive
from modules.sandbox.services.agent_sessions import AgentSandboxSessions
from modules.sandbox.services.workspace_archive import WorkspaceArchives
from tests.contracts.sandbox.fakes import FakeSandboxCluster
from tests.core.test_job_token import jobs, verifier
from tests.modules.sandbox.test_agent_sandbox import CAPS, IMAGES

LIMIT = 2 * 1024 * 1024
LIMITS = {"cpu_millis": 1000, "memory_mb": 1024, "pids": 64, "disk_mb": 64, "exec_timeout_s": 30, "ttl_s": 300}
REG, DIR, LINK, FIFO = tarfile.REGTYPE, tarfile.DIRTYPE, tarfile.SYMTYPE, tarfile.FIFOTYPE


@pytest.fixture(scope="module")
def box():
    """Boşta duran konteyner; her test kendi boş /workspace'iyle başlar."""
    container = DockerContainer("pgvector/pgvector:pg16").with_kwargs(
        user="10001:10001", read_only=True, entrypoint=["sleep", "infinity"], network_mode="none",
    ).with_tmpfs_mount("/workspace", "size=8m,mode=2777").with_tmpfs_mount("/tmp", "size=8m")
    with container:
        yield container.get_wrapped_container()


class ContainerCluster:
    """`SandboxCluster`'ın arşivin kullandığı yüzü, konteynerde."""

    def __init__(self, box) -> None:
        self.box = box

    def sh(self, script: str) -> str:
        code, out = self.box.exec_run(["bash", "-c", script], workdir="/workspace")
        assert code == 0, out
        return out.decode()

    async def run(self, namespace, name, command, timeout_s):
        code, out = self.box.exec_run(["bash", "-c", command], workdir="/workspace",
                                      environment={"TAR_OPTIONS": "--no-boyle-secenek"})
        return code, "", out.decode(), False

    async def write(self, namespace, name, path, data):
        """Parça parça base64: salt okunur kökte `put_archive` çalışmaz."""
        import base64
        text = base64.b64encode(data).decode()
        self.sh(f"mkdir -p $(dirname {path}); : > {path}")
        for i in range(0, len(text), 60_000):
            self.sh(f"echo {text[i:i + 60_000]} | base64 -d >> {path}")

    async def read(self, namespace, name, path, max_bytes):
        code, out = self.box.exec_run(["cat", path], workdir="/workspace")
        if len(out) > max_bytes:
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        return out if code == 0 else None

    def tree(self) -> list[str]:
        return sorted(self.sh("find . -mindepth 1 -printf '%y %P\\n'").splitlines())


@pytest.fixture
def cluster(box):
    c = ContainerCluster(box)
    c.sh("find . -mindepth 1 -delete")
    return c


def archive(*members) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, kind, value in members:
            info = tarfile.TarInfo(name)
            info.type, info.mode = kind, 0o4777
            data = value if kind == REG else b""
            info.size = len(data)
            info.linkname = value if kind == LINK else ""
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def given(data: bytes):
    """İstek gövdesi: aktarım yeri alınınca okunur."""
    async def receive() -> bytes:
        return data
    return receive


def archives(cluster) -> WorkspaceArchives:
    return WorkspaceArchives(cluster, LIMIT)


async def test_round_trip_keeps_user_files_and_drops_platform_folders_and_devices(cluster):
    cluster.sh("mkdir -p 'output/a b' sub/input skills/x input .hisar bos; echo 1 > 'output/a b/ş.txt'; "
               "echo 2 > sub/input/kalir; echo 3 > -v; ln -s 'output/a b' bag; mkfifo boru; "
               "touch skills/x/k input/i .hisar/run_1.py")
    data = await archives(cluster).pack("ns", "s-1", LIMIT)
    assert cluster.sh("ls .hisar").split() == ["run_1.py"]                        # geçici adlar silindi
    cluster.sh("find . -mindepth 1 -delete; mkdir output; echo yeni > output/yeni.txt; echo yeni > ./-v")
    await archives(cluster).unpack("ns", "s-1", given(data))
    assert cluster.tree() == ["d bos", "d output", "d output/a b", "d sub", "d sub/input", "f -v",
                              "f output/a b/ş.txt", "f output/yeni.txt", "f sub/input/kalir", "l bag"]
    assert cluster.sh("cat ./-v") == "yeni\n"                                     # var olanın üstüne yazılmaz


async def test_planted_platform_folders_fifos_and_absolute_paths_do_not_survive(cluster):
    await archives(cluster).unpack("ns", "s-1", given(archive(
        (".//skills/x/kotu.py", REG, b"x"), ("./input/kotu", REG, b"x"), (".hisar/run_1.py", REG, b"x"),
        ("boru", FIFO, None), ("/tmp/mutlak", REG, b"x"), ("iyi", REG, b"x"))))
    assert cluster.tree() == ["d tmp", "f iyi", "f tmp/mutlak"]
    assert cluster.sh("ls /tmp; stat -c %a iyi").split() == ["755"]                # /tmp boş, setuid düştü


@pytest.mark.parametrize("bad", [
    archive(("../tmp/disari", REG, b"x")),
    archive(("cik", LINK, "/tmp"), ("cik/disari", REG, b"x")),
    archive(("bomba", REG, bytes(20 * 1024 * 1024))),
    archive(("iyi", REG, b"x" * 1000))[:-40],
    b"arsiv degil",
], ids=["ust-klasor", "bag", "bomba", "kesik", "bozuk"])
async def test_bad_archives_are_refused_without_touching_the_outside(cluster, bad):
    with pytest.raises(AppError) as exc:
        await archives(cluster).unpack("ns", "s-1", given(bad))
    assert exc.value.code == "sandbox_write_failed" and "bomba" not in exc.value.message
    assert cluster.sh("ls /tmp") == ""


async def test_archive_over_the_limit_is_refused(cluster):
    cluster.sh("head -c 100000 /dev/urandom > veri.bin")
    with pytest.raises(AppError) as exc:
        await archives(cluster).pack("ns", "s-1", 50_000)
    assert exc.value.code == "sandbox_file_too_large" and cluster.sh("ls .hisar") == ""


async def test_archive_swapped_for_a_fifo_does_not_hang_the_read(cluster, monkeypatch):
    """Kullanıcının arkada süren süreci arşivi FIFO ile değiştirir: okuma aktarımın üst süresinde kesilir, yer açılır."""
    monkeypatch.setattr(workspace_archive, "TRANSFER_S", 2)
    run = cluster.run

    async def swapped(namespace, name, command, timeout_s):
        done = await run(namespace, name, command, timeout_s)
        if "-czf" in command:
            cluster.sh("cd .hisar; f=$(ls *.tgz); rm $f; mkfifo $f")
        return done

    async def read(namespace, name, path, max_bytes):                      # yazan yok: `cat` açılışta takılır
        code, out = await asyncio.to_thread(cluster.box.exec_run, ["timeout", "6", "cat", path], workdir="/workspace")
        return out if code == 0 else None
    cluster.run, cluster.read = swapped, read
    transfers, started = archives(cluster), time.monotonic()
    with pytest.raises(AppError) as exc:
        await transfers.pack("ns", "s-1", LIMIT)
    assert exc.value.code == "sandbox_unavailable" and time.monotonic() - started < 5
    async with asyncio.timeout(1), transfers.transfer("ns"), transfers.transfer("ns"):
        pass


# --- aktarım yeri: bir kurum ötekini bekletmez --------------------------------------------------------------------------

class SlowTenant(FakeSandboxCluster):
    """Bir kurumun alanlarında `stage` (tar | read | write) bitmez; bellekteki eşzamanlı aktarım sayılır."""

    def __init__(self, stage: str) -> None:
        super().__init__()
        self.stage, self.slow, self.stuck, self.now, self.peak = stage, None, asyncio.Event(), Counter(), Counter()

    async def _maybe(self, stage, namespace):
        if stage == self.stage and namespace == self.slow:
            self.stuck.set()
            await asyncio.Event().wait()

    async def run(self, namespace, name, command, timeout_s):
        if "-czf" in command:
            await self._maybe("tar", namespace)
        return await super().run(namespace, name, command, timeout_s)

    @asynccontextmanager
    async def _held(self, namespace):
        for key in (namespace, "hepsi"):
            self.now[key] += 1
            self.peak[key] = max(self.peak[key], self.now[key])
        try:
            await asyncio.sleep(0.005)
            yield
        finally:
            self.now.subtract((namespace, "hepsi"))

    async def read(self, namespace, name, path, max_bytes):
        async with self._held(namespace):
            await self._maybe("read", namespace)
            return await super().read(namespace, name, path, max_bytes)

    async def write(self, namespace, name, path, data):
        async with self._held(namespace):
            await self._maybe("write", namespace)
            await super().write(namespace, name, path, data)


@asynccontextmanager
async def service(cluster):
    """sandbox-service'in kendi uygulaması, süreç içi HTTP ile."""
    app = create_app()
    app.state.service_tokens, app.state.job_tokens = {"agent-service": "t" * 32}, verifier()
    app.state.sessions, app.state.relay = AgentSandboxSessions(cluster, IMAGES, CAPS, 1000, LIMIT), None
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
        yield HttpSandboxes(client, "http://s", "t" * 32, jobs(), timeout_s=5.0, open_timeout_s=5.0)


@pytest.mark.parametrize("stage", ["tar", "read", "write"])
async def test_a_tenant_that_slows_its_transfers_does_not_block_another(stage):
    cluster, slow, other = SlowTenant(stage), uuid4(), uuid4()
    async with service(cluster) as boxes:
        spaces = [(await boxes.open(slow, LIMITS, 8)).id for _ in range(8)]
        mine = (await boxes.open(other, LIMITS, 8)).id
        cluster.slow = k8s.namespace_of(str(slow))
        stuck = [asyncio.create_task(boxes.unpack(slow, s, archive(("a", REG, b"x"))) if stage == "write"
                                     else boxes.pack(slow, s, LIMIT)) for s in spaces]
        await cluster.stuck.wait()
        await asyncio.sleep(0.05)                                               # kalanlar da yerini alsın ya da sıraya girsin
        try:
            async with asyncio.timeout(2):
                await boxes.unpack(other, mine, await boxes.pack(other, mine, LIMIT))
        finally:
            for task in stuck:
                task.cancel()
            await asyncio.gather(*stuck, return_exceptions=True)


async def test_memory_ceiling_holds_for_all_tenants_and_each_ones_share():
    cluster, tenants = SlowTenant("yok"), [uuid4() for _ in range(5)]
    async with service(cluster) as boxes:
        spaces = [(t, (await boxes.open(t, LIMITS, 4)).id) for t in tenants for _ in range(4)]
        cluster.peak.clear()
        await asyncio.gather(*(boxes.pack(t, s, LIMIT) for t, s in spaces))
    assert cluster.peak.pop("hepsi") == workspace_archive.TRANSFERS == 4
    assert max(cluster.peak.values()) <= workspace_archive.TENANT_TRANSFERS == 2


async def test_slow_body_is_cut_at_the_transfer_limit_and_frees_the_place(monkeypatch):
    monkeypatch.setattr(workspace_archive, "TRANSFER_S", 0.05)
    transfers = WorkspaceArchives(FakeSandboxCluster(), LIMIT)
    with pytest.raises(AppError) as exc:
        await transfers.unpack("ns", "s-1", asyncio.Event().wait)
    assert exc.value.code == "sandbox_unavailable"
    async with asyncio.timeout(1), transfers.transfer("ns"), transfers.transfer("ns"):
        pass


async def test_transfers_are_limited_and_the_wait_is_bounded(monkeypatch):
    monkeypatch.setattr(workspace_archive, "TRANSFER_WAIT_S", 0.01)
    transfers = WorkspaceArchives(None, LIMIT)
    held = [transfers.transfer(f"ns-{i}") for i in range(workspace_archive.TRANSFERS)]
    for h in held:
        await h.__aenter__()
    with pytest.raises(AppError) as exc:
        async with transfers.transfer("ns-yeni"):
            pass
    assert exc.value.code == "sandbox_unavailable"
    await held[0].__aexit__(None, None, None)
    async with transfers.transfer("ns-yeni"):
        pass
