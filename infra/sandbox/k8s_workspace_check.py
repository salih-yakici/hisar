"""Kalıcı çalışma alanı denemeleri, Kubernetes sürümü (M1 adım 5): `make sandbox-check-k8s` agent-service'in içinde
koşar (k8s_network_check.py gibi). Konuşmanın alanı askıya alınıp sürdürülünce dosya yerinde; sınırı aşan alan
saklanmaz; kurumun alan sayısı dolunca oturum geçici açılır. Beklenen her satır karşılaştırılır; sapma varsa çıkış 1.
Diskin silindiğini (PVC) kubectl ile Makefile denetler.
"""
import asyncio
import os
import sys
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


URL = os.environ.get("SANDBOX_K8S_URL", "http://sandbox-k8s:30840")
T = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())
c = httpx.Client(base_url=URL, timeout=180, headers={   # SG F2 K3: kurum kasada imzalı iş belirtecinden
    "x-hisar-service-token": _S["sandbox_service_token"],
    JOB_TOKEN_HEADER: _job(T)})
LIM = {"cpu_millis": 1000, "memory_mb": 256, "pids": 64, "disk_mb": 64, "exec_timeout_s": 20, "ttl_s": 300}
results = []


def expect(label, ok, detail=""):
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<34} {str(detail)[:100]}")


def session(conv, max_mb=1, max_count=1):
    ws = {"id": str(conv), "max_mb": max_mb, "ttl_s": 600, "max_count": max_count}
    r = c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 2, "workspace": ws})
    r.raise_for_status()
    return r.json()


def sh(sid, script):
    r = c.post(f"/v1/sessions/{sid}/exec", json={"tenant_id": T, "argv": ["sh", "-c", script], "timeout_s": 20}).json()
    return r["exit_code"], (r["stdout"] + r["stderr"]).strip()


def close(sid):
    c.delete(f"/v1/sessions/{sid}", params={"tenant_id": T}).raise_for_status()


conv = uuid.uuid4()
first = session(conv)
expect("kalıcı alan açıldı", first.get("persistent") is True and first["id"] == "w-" + conv.hex, first.get("id"))
code, out = sh(first["id"], "echo merhaba > /workspace/not.txt && echo yazildi")
expect("dosya yazıldı", code == 0 and out == "yazildi", out)
close(first["id"])                                        # askıya alınır: pod gider, disk kalır

second = session(conv)
expect("aynı alan sürdürüldü", second["id"] == first["id"] and second.get("persistent") is True, second.get("id"))
code, out = sh(second["id"], "cat /workspace/not.txt")
expect("dosya yerinde", code == 0 and out == "merhaba", out)

other = session(uuid.uuid4())                             # kurumun alan sayısı (1) dolu: geçici oturum
expect("alan sayısı doluysa geçici", other.get("persistent") is False and other["id"].startswith("s-"), other.get("id"))
close(other["id"])

code, out = sh(second["id"], "head -c 2097152 /dev/zero > /workspace/buyuk.bin && echo tamam")
expect("sınırı aşan dosya yazıldı", code == 0, out)
close(second["id"])                                       # 2 MB > 1 MB: alan saklanmaz

third = session(conv)
code, out = sh(third["id"], "test -e /workspace/not.txt && echo var || echo yok")
expect("sınırı aşan alan saklanmadı", out == "yok", out)
code, out = sh(third["id"], "id -u; touch /workspace/yazilabilir && echo yazilabilir")
expect("yeni disk kullanıcıya yazılabilir", out.endswith("yazilabilir") and out.startswith("10001"), out)
close(third["id"])

print(f"\n{sum(results)}/{len(results)} beklenen sonuç (kurum {T})")
sys.exit(0 if all(results) else 1)
