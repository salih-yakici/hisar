"""Sandbox konteynerinin tanımı ve saf yardımcılar (ADR-042). IO yok: test edilebilir.

Konteyner: kök değil (10001), kök dosya sistemi salt okunur, yazılabilir yalnızca /workspace ve /tmp (tmpfs, boyutlu,
noexec), ağ yok (ADR-053: kurumun izin listesi varsa yalnızca iç sandbox ağı + vekil, DNS yok), bütün yetenekler
düşük, no-new-privileges, bellek / CPU / süreç sınırı, süre dolunca kendiliğinden biter (`sleep <ttl>`) ve silinir
(AutoRemove). Vekil (sandbox-docker-api) aynı kuralları ayrıca zorlar.
"""
from __future__ import annotations

import base64
import posixpath
import struct
from dataclasses import dataclass

LABEL = "hisar-sandbox"
USER = "10001:10001"
WORKSPACE = "/workspace"


@dataclass(frozen=True)
class Limits:
    cpu_millis: int
    memory_mb: int
    pids: int
    disk_mb: int
    exec_timeout_s: int
    ttl_s: int

    def clamped(self, caps: Limits) -> Limits:
        """Kiracı kısıtı platform tavanını aşamaz; alt sınır 1."""
        return Limits(*(max(1, min(v, c)) for v, c in zip(
            (self.cpu_millis, self.memory_mb, self.pids, self.disk_mb, self.exec_timeout_s, self.ttl_s),
            (caps.cpu_millis, caps.memory_mb, caps.pids, caps.disk_mb, caps.exec_timeout_s, caps.ttl_s),
            strict=True)))


@dataclass(frozen=True)
class Network:
    """Ağ çıkışı (ADR-053): iç Docker ağı + vekil adresi (IP:port) + oturum belirteci (vekil parolası)."""
    name: str
    proxy_addr: str
    token: str

    def env(self) -> list[str]:
        url = f"http://hisar:{self.token}@{self.proxy_addr}"
        return [f"HTTPS_PROXY={url}", f"https_proxy={url}", f"HTTP_PROXY={url}", f"http_proxy={url}",
                "NO_PROXY="]


BASE_ENV = ["HOME=/tmp", "MPLCONFIGDIR=/tmp/mpl", "PYTHONDONTWRITEBYTECODE=1"]


def container_spec(image: str, runtime: str, limits: Limits, tenant_hint: str,
                   network: Network | None = None) -> dict:
    """Docker `containers/create` gövdesi. `tenant_hint`: kiracının kısa izi (etikette; kimlik değil)."""
    workspace = max(1, limits.disk_mb - min(64, limits.disk_mb // 4))
    tmp = max(1, limits.disk_mb - workspace)
    memory = limits.memory_mb * 1024 * 1024
    return {
        "Image": image,
        "Cmd": ["sleep", str(limits.ttl_s)],
        "User": USER,
        "WorkingDir": WORKSPACE,
        "Env": BASE_ENV + (network.env() if network else []),
        "Labels": {LABEL: "1", f"{LABEL}.tenant": tenant_hint, **({f"{LABEL}.net": "1"} if network else {})},
        "NetworkDisabled": network is None,
        "HostConfig": {
            "Runtime": runtime,
            "NetworkMode": network.name if network else "none",
            # Ağda DNS yok: ad çözümü yalnızca vekilde (DNS ile veri sızdırma kapalı); vekile IP ile gidilir
            **({"Dns": ["127.0.0.1"]} if network else {}),
            "Privileged": False,
            "CapDrop": ["ALL"],
            "ReadonlyRootfs": True,
            "SecurityOpt": ["no-new-privileges"],
            "Tmpfs": {WORKSPACE: f"rw,nosuid,nodev,noexec,size={workspace}m,uid=10001,gid=10001,mode=0700",
                      "/tmp": f"rw,nosuid,nodev,noexec,size={tmp}m,uid=10001,gid=10001,mode=0700"},
            "Memory": memory,
            "MemorySwap": memory,
            "NanoCpus": limits.cpu_millis * 1_000_000,
            "PidsLimit": limits.pids,
            "AutoRemove": True,
            "Init": True,                 # PID 1 zombi süreçleri toplar: fork bombası sonrası oturum toparlanır
        },
    }


def exec_body(argv: list[str], timeout_s: int, env: dict[str, str] | None = None) -> dict:
    """Komut süre sınırıyla (KILL) ve kök olmayan kullanıcıyla. Ortam konteynerinkine eklenir (vekil ayarı korunur)."""
    extra = [f"{k}={v}" for k, v in (env or {}).items()]
    return {"Cmd": ["timeout", "-s", "KILL", str(timeout_s), *argv], "AttachStdout": True, "AttachStderr": True,
            "User": USER, "WorkingDir": WORKSPACE, "Env": ["HOME=/tmp", "MPLCONFIGDIR=/tmp/mpl", *extra]}


# Dosya aktarımı exec ile (Docker arşiv API'si tmpfs'e yazamaz; vekilde arşiv ucu hiç yok). Parça ortam
# değişkeninde base64: tek değişken ≤ 128 KB (MAX_ARG_STRLEN), exec başına toplam ≤ ~1.5 MB (ARG_MAX içinde).
CHUNK_ENV_BYTES = 90 * 1024                 # ham bayt / değişken: base64 + ad < 128 KB (MAX_ARG_STRLEN)
CHUNKS_PER_EXEC = 12
READ_CHUNK_BYTES = 1024 * 1024
WRITE_SCRIPT = ("import base64,os,sys\n"
                "p,m=sys.argv[1],sys.argv[2]\n"
                "os.makedirs(os.path.dirname(p),mode=0o700,exist_ok=True)\n"
                "ks=sorted(k for k in os.environ if k.startswith('HISAR_CHUNK_'))\n"
                "f=open(p,m)\n"
                "[f.write(base64.b64decode(os.environ[k])) for k in ks]\n"
                "f.close()\n")
READ_SCRIPT = ("import base64,os,sys\n"
               "p,o,n=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])\n"
               "f=open(p,'rb');f.seek(o);sys.stdout.write(base64.b64encode(f.read(n)).decode())\n")
SIZE_SCRIPT = "import os,sys\nprint(os.path.getsize(sys.argv[1]) if os.path.isfile(sys.argv[1]) else -1)\n"


def write_batches(data: bytes) -> list[dict[str, str]]:
    """Dosya → exec başına ortam değişkeni kümeleri (ilk küme 'wb', sonrakiler 'ab' ile yazılır)."""
    pieces = [data[i:i + CHUNK_ENV_BYTES] for i in range(0, len(data), CHUNK_ENV_BYTES)] or [b""]
    batches: list[dict[str, str]] = []
    for start in range(0, len(pieces), CHUNKS_PER_EXEC):
        group = pieces[start:start + CHUNKS_PER_EXEC]
        batches.append({f"HISAR_CHUNK_{i:04d}": base64.b64encode(p).decode() for i, p in enumerate(group)})
    return batches


class PathError(ValueError):
    pass


def workspace_path(path: str) -> str:
    """Kullanıcı / model yolu → /workspace altında mutlak yol. Dışarı çıkış (.., mutlak başka yer) reddedilir."""
    raw = (path or "").strip()
    if not raw or "\x00" in raw or len(raw) > 300:
        raise PathError("Geçersiz yol")
    joined = raw if raw.startswith("/") else posixpath.join(WORKSPACE, raw)
    norm = posixpath.normpath(joined)
    if norm != WORKSPACE and not norm.startswith(WORKSPACE + "/"):
        raise PathError("Yol /workspace dışında olamaz")
    return norm


def demux(raw: bytes) -> tuple[bytes, bytes]:
    """Docker exec akışı (Tty kapalı): 8 baytlık başlık [akış, 0, 0, 0, uzunluk(4)] + veri."""
    out, err, i = bytearray(), bytearray(), 0
    while i + 8 <= len(raw):
        stream, size = raw[i], struct.unpack(">I", raw[i + 4:i + 8])[0]
        chunk = raw[i + 8:i + 8 + size]
        (err if stream == 2 else out).extend(chunk)
        i += 8 + size
    return bytes(out), bytes(err)


def clip(data: bytes, limit: int) -> tuple[str, bool]:
    text = data.decode("utf-8", errors="replace")
    if len(text) <= limit:
        return text, False
    half = limit // 2
    return text[:half] + "\n…(kısaltıldı)…\n" + text[-half:], True
