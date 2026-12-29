"""Sohbet dosyalarının arşivi, gerçek `tar` ile (CAK, ADR-053 eki): `make sandbox-check` agent-service'in içinde koşar
(k8s_network_check.py gibi). Alan tek kullanımlıktır; dosyalar arşivle yeni alana gelir, süreç ve `/tmp` gelmez. Bozuk,
şişen (bomba), alan dışını ya da platform klasörünü gösteren arşiv ve FIFO zarar vermez; servis arşivi hiç açmaz.
Arşiv bellektedir, nesne deposuna yazılmaz. Beklenen her satır karşılaştırılır; sapma varsa çıkış 1.
"""
import asyncio
import gzip
import io
import sys
import tarfile
import uuid

import httpx

from apps.agent_service.config import get_agent_settings
from hisar_core.crypto import make_signer
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens

# agent-service'in ayarları (SG F1.4: belirteç ve imza anahtarı kasadan, ortamda yok)
_S = get_agent_settings().model_dump()


def _job(tenant: str) -> str:
    """SG F2 K3: agent-service'in kasa anahtarıyla (sandbox-agent) imzalı iş belirteci, denemenin süresi kadar."""
    signer = make_signer("sandbox-agent")
    if signer is None:
        raise SystemExit("kasa yok: iş belirteci imzalanamaz (make bao-bootstrap)")
    return asyncio.run(JobTokens(signer.sign_jwt, "sandbox-agent", "sandbox-service", ttl_s=1800)
                       .for_tenant(uuid.UUID(tenant)))


T = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())       # make sandbox-check verir ve sonda siler
c = httpx.Client(base_url=_S["sandbox_service_url"], timeout=180, headers={
    "x-hisar-service-token": _S["sandbox_service_token"], JOB_TOKEN_HEADER: _job(T)})
LIM = {"cpu_millis": 1000, "memory_mb": 256, "pids": 64, "disk_mb": 64, "exec_timeout_s": 20, "ttl_s": 300}
MB = 1024 * 1024
FILE = tarfile.REGTYPE
OK, UNPACKED, REFUSED, TOO_LARGE = 200, 204, 422, 413
results = []


def expect(label, ok, detail=""):
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<42} {str(detail)[:100]}")


def session():
    r = c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 3})
    r.raise_for_status()
    return r.json()["id"]


def sh(sid, script):
    r = c.post(f"/v1/sessions/{sid}/exec", json={"tenant_id": T, "argv": ["sh", "-c", script], "timeout_s": 20}).json()
    return (r["stdout"] + r["stderr"]).strip()


def pack(sid, limit=25 * MB):
    return c.get(f"/v1/sessions/{sid}/archive", params={"max_bytes": limit})


def unpack(sid, data):
    return c.put(f"/v1/sessions/{sid}/archive", content=data).status_code


def close(sid):
    c.delete(f"/v1/sessions/{sid}", params={"tenant_id": T}).raise_for_status()


def archive(*members):
    """(ad, tür, içerik ya da bağ hedefi) → tgz; kullanıcı kodunun üretebileceği düşmanca arşiv."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, kind, value in members:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.REGTYPE:
                info.size = len(value)
                tar.addfile(info, io.BytesIO(value.encode()))
            else:
                info.linkname = value
                tar.addfile(info)
    return out.getvalue()


first = session()
sh(first, "mkdir -p rapor skills && echo merhaba > rapor/not.txt && echo x > skills/kotu.py && echo y > /tmp/gecici && "
          "mkfifo boru && ln -s /etc/passwd bag")
packed = pack(first)
expect("FIFO varken paketlendi", packed.status_code == OK, f"HTTP {packed.status_code}, {len(packed.content)} bayt")
sh(first, "head -c 3000000 /dev/urandom > buyuk.bin")
over = pack(first, MB)
expect("sınırı aşan arşiv verilmiyor", over.status_code == TOO_LARGE, f"HTTP {over.status_code}")
close(first)

second = session()
expect("yeni alan boş", sh(second, "ls -A | grep -v '^.hisar$'; ls /tmp") == "", second)
code = unpack(second, packed.content)
out = sh(second, "cat rapor/not.txt; test -e skills && echo skills-var; test -e boru && echo boru-var; "
                 "test -e /tmp/gecici && echo tmp-var; echo son")
expect("dosya geldi; skills, FIFO, /tmp gelmedi", code == UNPACKED and out == "merhaba\nson", f"HTTP {code}; {out!r}")

code = unpack(second, b"bozuk arsiv degil")
expect("bozuk arşiv reddedildi", code == REFUSED, f"HTTP {code}")
code = unpack(second, packed.content[: len(packed.content) // 2])
expect("yarım arşiv reddedildi", code == REFUSED, f"HTTP {code}")

code = unpack(second, archive(("boru2", tarfile.FIFOTYPE, ""), (".//skills/ekili.py", FILE, "x"),
                              ("ek.txt", FILE, "ek")))
out = sh(second, "test -e skills && echo skills-var; test -e boru2 && echo boru-var; cat ek.txt")
expect("ekili skill ve FIFO açılıştan sonra yok", code == UNPACKED and out == "ek", f"HTTP {code}; {out!r}")

# Kabul edilse de reddedilse de alanın dışına yazılmaz; reddedilen arşivin alanını agent-service atar, temizini açar
for label, hostile in (("`..` ve mutlak yol", archive(("../../tmp/kacak", FILE, "x"), ("/tmp/kacak", FILE, "x"))),
                       ("dışarı bağ üzerinden", archive(("disari", tarfile.SYMTYPE, "/tmp"),
                                                         ("disari/kacak", FILE, "x")))):
    code = unpack(second, hostile)
    out = sh(second, "ls /tmp; cat rapor/not.txt")
    expect(f"alan dışına yazılmadı: {label}", code in (UNPACKED, REFUSED) and out == "merhaba", f"HTTP {code}; {out!r}")
close(second)

third = session()                                          # 48 MB'lık alana 300 MB açılan küçük arşiv
header = io.BytesIO()
info = tarfile.TarInfo("sifir.bin")
info.size = 300 * MB
with gzip.GzipFile(fileobj=header, mode="wb") as gz:
    gz.write(info.tobuf())
    for _ in range(300):
        gz.write(bytes(MB))
bomb = header.getvalue()
code = unpack(third, bomb)
expect("bomba reddedildi", code == REFUSED, f"HTTP {code}, {len(bomb) // 1024} KB → 300 MB")
close(third)
fourth = session()
expect("bombadan sonra yeni alan çalışıyor", sh(fourth, "echo calisti") == "calisti", fourth)
close(fourth)

print(f"\n{sum(results)}/{len(results)} beklenen sonuç (kurum {T})")
sys.exit(0 if all(results) else 1)
