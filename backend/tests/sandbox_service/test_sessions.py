"""sandbox-service (ADR-042): konteyner tanımı, sınırlar, yol denetimi, akış ayrıştırma, oturum ve kiracı ayrımı."""
import base64
import struct
import uuid

import pytest

from hisar_core.errors import AppError
from modules.sandbox.domain.spec import (
    CHUNK_ENV_BYTES,
    CHUNKS_PER_EXEC,
    Limits,
    PathError,
    clip,
    container_spec,
    demux,
    exec_body,
    workspace_path,
    write_batches,
)
from modules.sandbox.services.sessions import SessionService

CAPS = Limits(2000, 2048, 256, 1024, 300, 1800)
T1, T2 = uuid.uuid4(), uuid.uuid4()


def frame(stream: int, data: bytes) -> bytes:
    return bytes([stream, 0, 0, 0]) + struct.pack(">I", len(data)) + data


def test_container_spec_is_locked_down():
    spec = container_spec("hisar-sandbox:1", "runsc", Limits(1000, 512, 64, 200, 30, 600), "abcd1234")
    h = spec["HostConfig"]
    assert spec["User"] == "10001:10001" and spec["NetworkDisabled"] is True and spec["Labels"]["hisar-sandbox"] == "1"
    assert (h["Runtime"], h["NetworkMode"], h["Privileged"], h["CapDrop"], h["ReadonlyRootfs"]) == (
        "runsc", "none", False, ["ALL"], True)
    assert h["Memory"] == h["MemorySwap"] == 512 * 1024 * 1024 and h["NanoCpus"] == 10**9 and h["PidsLimit"] == 64
    assert set(h["Tmpfs"]) == {"/workspace", "/tmp"} and all("noexec" in v for v in h["Tmpfs"].values())
    assert spec["Cmd"] == ["sleep", "600"] and h["AutoRemove"] and h["Init"]
    assert not {"Binds", "Mounts", "CapAdd", "Devices", "PortBindings"} & set(h)


def test_limits_are_clamped_to_platform_caps():
    assert Limits(99999, 99999, 99999, 99999, 99999, 99999).clamped(CAPS) == CAPS
    assert Limits(0, 0, 0, 0, 0, 0).clamped(CAPS) == Limits(1, 1, 1, 1, 1, 1)


@pytest.mark.parametrize("path, expected", [("a.txt", "/workspace/a.txt"), ("cikti/r.xlsx", "/workspace/cikti/r.xlsx"),
                                            ("/workspace/x/../y", "/workspace/y"), (".", "/workspace")])
def test_workspace_path_accepts_inside(path, expected):
    assert workspace_path(path) == expected


@pytest.mark.parametrize("path", ["../etc/passwd", "/etc/passwd", "/workspace/../etc", "", "a\x00b", "x" * 400])
def test_workspace_path_rejects_escape(path):
    with pytest.raises(PathError):
        workspace_path(path)


def test_demux_clip_and_exec_timeout():
    out, err = demux(frame(1, b"merhaba ") + frame(2, b"hata") + frame(1, b"dunya"))
    assert (out, err) == (b"merhaba dunya", b"hata")
    text, cut = clip(b"x" * 100, 20)
    assert cut and "kısaltıldı" in text and len(text) < 60
    assert exec_body(["python", "a.py"], 7)["Cmd"][:4] == ["timeout", "-s", "KILL", "7"]


def test_write_batches_stay_under_kernel_arg_limits():
    data = bytes(range(256)) * (CHUNK_ENV_BYTES * 30 // 256)
    batches = write_batches(data)
    assert all(len(b) <= CHUNKS_PER_EXEC for b in batches)
    assert all(len(k) + 1 + len(v) < 131072 for b in batches for k, v in b.items())      # MAX_ARG_STRLEN
    assert all(sum(len(v) for v in b.values()) < 1_700_000 for b in batches)             # ARG_MAX payı
    joined = b"".join(base64.b64decode(v) for b in batches for _, v in sorted(b.items()))
    assert joined == data and write_batches(b"") == [{"HISAR_CHUNK_0000": ""}]


class FakeDocker:
    def __init__(self):
        self.created, self.removed, self.files, self.execs = [], [], {}, []

    async def create(self, spec):
        self.created.append(spec)
        return f"c{len(self.created)}"

    async def start(self, cid):
        return None

    async def exec(self, cid, body, max_bytes, timeout_s):
        cmd = body["Cmd"][4:]
        self.execs.append(cmd)
        env = dict(e.split("=", 1) for e in body["Env"])
        if cmd[:2] == ["python", "-c"] and "HISAR_CHUNK_" in cmd[2]:
            path, mode = cmd[3], cmd[4]
            chunk = b"".join(base64.b64decode(env[k]) for k in sorted(env) if k.startswith("HISAR_CHUNK_"))
            self.files[(cid, path)] = (self.files.get((cid, path), b"") if mode == "ab" else b"") + chunk
            return b"", 0
        if cmd[:2] == ["python", "-c"] and "getsize" in cmd[2]:
            data = self.files.get((cid, cmd[3]))
            return frame(1, str(len(data) if data is not None else -1).encode()), 0
        if cmd[:2] == ["python", "-c"] and "seek" in cmd[2]:
            data, off, n = self.files[(cid, cmd[3])], int(cmd[4]), int(cmd[5])
            return frame(1, base64.b64encode(data[off:off + n])), 0
        if cmd[0] == "find":
            return frame(1, "".join(f"{len(d)}\t{p.split('/workspace/')[1]}\n" for (c, p), d in self.files.items()
                                    if c == cid).encode()), 0
        return frame(1, b"ok\n") + frame(2, b"uyari"), 0

    async def state(self, cid):
        return {"Running": True}

    async def remove(self, cid):
        self.removed.append(cid)

    async def list(self):
        return [{"Id": "eski"}]


def _svc(docker):
    return SessionService(docker, "hisar-sandbox:1", "runsc", CAPS, 1000, 10 * 1024 * 1024)


async def test_session_lifecycle_files_and_tenant_isolation():
    docker = FakeDocker()
    svc = _svc(docker)
    s = await svc.open(T1, Limits(500, 256, 32, 64, 10, 300), concurrency=1)
    with pytest.raises(AppError) as busy:
        await svc.open(T1, Limits(500, 256, 32, 64, 10, 300), concurrency=1)
    assert busy.value.code == "sandbox_busy"
    r = await svc.exec(T1, s.id, ["echo", "ok"], timeout_s=999)
    assert (r.exit_code, r.stdout, r.stderr) == (0, "ok\n", "uyari")
    assert docker.execs[-1] == ["echo", "ok"]
    big = bytes(range(256)) * 4000
    await svc.put_files(T1, s.id, {"girdi/a.bin": big})
    assert await svc.get_file(T1, s.id, "girdi/a.bin") == big
    assert await svc.list_files(T1, s.id, ".") == [("girdi/a.bin", len(big))]
    assert await svc.get_file(T1, s.id, "yok.txt") is None
    with pytest.raises(AppError) as other:
        await svc.exec(T2, s.id, ["id"], None)                           # başka kiracı oturumu göremez
    assert other.value.code == "sandbox_session_not_found"
    with pytest.raises(AppError):
        await svc.put_files(T1, s.id, {"../x": b""})
    await svc.close(T2, s.id)                                            # başkası kapatamaz
    assert docker.removed == []
    await svc.close(T1, s.id)
    assert docker.removed == ["c1"]
    await svc.open(T1, Limits(500, 256, 32, 64, 10, 300), concurrency=1)  # kapı boşaldı
    assert await svc.sweep() == 1 and docker.removed[-1] == "eski"


async def test_network_only_with_domains_and_egress_config():
    """ADR-053: izin listesi + çıkış yapılandırması → iç ağ, DNS kapalı, vekil adresi ortamda, imzalı belirteç."""
    from modules.sandbox.domain.egress import verify
    from modules.sandbox.services.sessions import EgressConfig
    docker = FakeDocker()
    egress = EgressConfig("hisar_sandboxnet", "172.30.244.250:3128", "s" * 32)
    svc = SessionService(docker, "hisar-sandbox:1", "runsc", CAPS, 1000, 1024, egress, clock=lambda: 1000)
    s = await svc.open(T1, Limits(500, 256, 32, 64, 10, 300), 3, ["pypi.org"])
    spec = docker.created[-1]
    h = spec["HostConfig"]
    assert s.network and spec["NetworkDisabled"] is False and h["NetworkMode"] == "hisar_sandboxnet"
    assert h["Dns"] == ["127.0.0.1"] and spec["Labels"]["hisar-sandbox.net"] == "1"
    proxy = next(e for e in spec["Env"] if e.startswith("HTTPS_PROXY="))
    token = proxy.split("hisar:", 1)[1].split("@", 1)[0]
    assert proxy.endswith("@172.30.244.250:3128")
    grant = verify("s" * 32, token, 1000)
    assert grant is not None and grant.domains == ("pypi.org",) and grant.expires == 1000 + 300 + 60
    # Liste boş ya da çıkış yapılandırılmamış: ağsız
    s2 = await svc.open(T1, Limits(500, 256, 32, 64, 10, 300), 3, [])
    assert not s2.network and docker.created[-1]["HostConfig"]["NetworkMode"] == "none"
    plain = SessionService(docker, "hisar-sandbox:1", "runsc", CAPS, 1000, 1024)
    s3 = await plain.open(T2, Limits(500, 256, 32, 64, 10, 300), 3, ["pypi.org"])
    assert not s3.network and docker.created[-1]["NetworkDisabled"] is True
    assert not any(e.startswith("HTTPS_PROXY") for e in docker.created[-1]["Env"])
