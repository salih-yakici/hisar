"""Çalışma alanı arşivi (CAK): gerçek GNU `tar` / `find` ile, sandbox'taki gibi kök olmayan kullanıcı, salt okunur kök ve
boyutu sınırlı /workspace. İmaj Postgres testlerininki (Debian; sandbox imajı gibi GNU araçları taşır)."""
import io
import tarfile

import pytest
from testcontainers.core.container import DockerContainer

from hisar_core.errors import AppError
from modules.sandbox.services.workspace_archive import WorkspaceArchives

LIMIT = 2 * 1024 * 1024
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


def archives(cluster) -> WorkspaceArchives:
    return WorkspaceArchives(cluster, LIMIT)


async def test_round_trip_keeps_user_files_and_drops_platform_folders_and_devices(cluster):
    cluster.sh("mkdir -p 'output/a b' sub/input skills/x input .hisar bos; echo 1 > 'output/a b/ş.txt'; "
               "echo 2 > sub/input/kalir; echo 3 > -v; ln -s 'output/a b' bag; mkfifo boru; "
               "touch skills/x/k input/i .hisar/run_1.py")
    data = await archives(cluster).pack("ns", "s-1", LIMIT)
    assert cluster.sh("ls .hisar").split() == ["run_1.py"]                        # geçici adlar silindi
    cluster.sh("find . -mindepth 1 -delete; mkdir output; echo yeni > output/yeni.txt; echo yeni > ./-v")
    await archives(cluster).unpack("ns", "s-1", data)
    assert cluster.tree() == ["d bos", "d output", "d output/a b", "d sub", "d sub/input", "f -v",
                              "f output/a b/ş.txt", "f output/yeni.txt", "f sub/input/kalir", "l bag"]
    assert cluster.sh("cat ./-v") == "yeni\n"                                     # var olanın üstüne yazılmaz


async def test_planted_platform_folders_fifos_and_absolute_paths_do_not_survive(cluster):
    await archives(cluster).unpack("ns", "s-1", archive(
        (".//skills/x/kotu.py", REG, b"x"), ("./input/kotu", REG, b"x"), (".hisar/run_1.py", REG, b"x"),
        ("boru", FIFO, None), ("/tmp/mutlak", REG, b"x"), ("iyi", REG, b"x")))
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
        await archives(cluster).unpack("ns", "s-1", bad)
    assert exc.value.code == "sandbox_write_failed" and "bomba" not in exc.value.message
    assert cluster.sh("ls /tmp") == ""


async def test_archive_over_the_limit_is_refused(cluster):
    cluster.sh("head -c 100000 /dev/urandom > veri.bin")
    with pytest.raises(AppError) as exc:
        await archives(cluster).pack("ns", "s-1", 50_000)
    assert exc.value.code == "sandbox_file_too_large" and cluster.sh("ls .hisar") == ""


async def test_transfers_are_limited_and_the_wait_is_bounded(monkeypatch):
    from modules.sandbox.services import workspace_archive
    monkeypatch.setattr(workspace_archive, "TRANSFER_WAIT_S", 0.01)
    transfers = WorkspaceArchives(None, LIMIT)
    held = [transfers.transfer() for _ in range(workspace_archive.TRANSFERS)]
    for h in held:
        await h.__aenter__()
    with pytest.raises(AppError) as exc:
        async with transfers.transfer():
            pass
    assert exc.value.code == "sandbox_unavailable"
    await held[0].__aexit__(None, None, None)
    async with transfers.transfer():
        pass
