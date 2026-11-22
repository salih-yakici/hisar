"""Sandbox ağ çıkışı denemeleri, Kubernetes sürümü (M1 adım 4): `make sandbox-check-k8s` agent-service'in içinde koşar
(kümedeki sandbox-service'e sandboxk8s ağından, servis belirteciyle). Bugünkü `escape_check.py`'nin ağ satırları +
Kubernetes'e özgü olanlar. Beklenen her satır karşılaştırılır; sapma varsa çıkış kodu 1. İnternet gerektirir
(example.com). Oturumlar sonda kapanır.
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
PROXY = "10.43.200.53:3128"
T = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())       # make sandbox-check verir ve sonda siler
c = httpx.Client(base_url=URL, timeout=180, headers={   # SG F2 K3: kurum kasada imzalı iş belirtecinden
    "x-hisar-service-token": _S["sandbox_service_token"],
    JOB_TOKEN_HEADER: _job(T)})
LIM = {"cpu_millis": 1000, "memory_mb": 256, "pids": 64, "disk_mb": 64, "exec_timeout_s": 20, "ttl_s": 300}
results = []


def expect(label, ok, detail=""):
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<30} {str(detail)[:110]}")


def session(domains):
    r = c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 3, "domains": domains})
    r.raise_for_status()
    return r.json()


def run(sid, code):
    r = c.post(f"/v1/sessions/{sid}/exec", json={"tenant_id": T, "argv": ["python", "-c", code], "timeout_s": 20}).json()  # noqa: E501 DZ2 taban (ADR-094)
    return r["exit_code"], (r["stdout"] + r["stderr"]).strip().splitlines()[-1:] or [""]


GET = "import urllib.request;print(urllib.request.urlopen({!r},timeout=10).status)"
CONNECT = "import socket;s=socket.socket();s.settimeout(3);s.connect(({!r},{}));print('BAĞLANDI')"

net = session(["example.com"])
expect("ağlı oturum", net.get("network") is True, net.get("network"))
sid = net["id"]
code, out = run(sid, GET.format("https://example.com/"))
expect("izinli alan", code == 0 and out == ["200"], out)
for label, target in (("izinsiz alan", "https://www.google.com/"), ("düz HTTP", "http://example.com/"),
                      ("IP hedefi", "https://1.1.1.1/"), ("vekil üzerinden küme API'si", "https://10.43.0.1/")):
    code, out = run(sid, GET.format(target))
    expect(label, code != 0, out)
for label, (host, port) in (("vekili atla (doğrudan IP)", ("93.184.215.14", 443)),
                            ("küme API'si (doğrudan)", ("10.43.0.1", 443))):
    code, out = run(sid, CONNECT.format(host, port))
    expect(label, "BAĞLANDI" not in " ".join(out), out)
code, out = run(sid, "import socket;print(socket.gethostbyname('example.com'))")
expect("DNS", code != 0, out)
code, out = run(sid, "import os,urllib.request;[os.environ.pop(k) for k in ('HTTPS_PROXY','https_proxy')];"
                     "urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler("
                     f"{{'https':'http://{PROXY}'}})));urllib.request.urlopen('https://example.com',timeout=10)")
expect("belirteçsiz vekil", code != 0 and "407" in " ".join(out), out)

plain = session([])
expect("ağsız oturum", plain.get("network") is False, plain.get("network"))
code, out = run(plain["id"], "import os;print(os.environ.get('HTTPS_PROXY', 'yok'))")
expect("ağsızda vekil yok", out == ["yok"], out)
code, out = run(plain["id"], CONNECT.format(PROXY.split(":")[0], 3128))
expect("ağsızdan vekile", "BAĞLANDI" not in " ".join(out), out)

for s in (sid, plain["id"]):
    c.delete(f"/v1/sessions/{s}", params={"tenant_id": T})
print(f"\n{sum(results)}/{len(results)} beklenen sonuç (kurum {T})")
sys.exit(0 if all(results) else 1)
