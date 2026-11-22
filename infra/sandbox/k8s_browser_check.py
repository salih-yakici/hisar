"""Tarayıcılı sandbox denemeleri (TA, ADR-078): `make sandbox-browser-check` agent-service'in içinde koşar (kümedeki
sandbox-service'e servis belirteciyle, MCP geçidinden). İzinli alan adı açılır; izinsiz alan adı, düz HTTP ve özel
adres vekilde reddedilir; sunucunun araç şemaları sabitlenen sürümle aynıdır; konuşmaya bağlı oturum sürer. Sapma
varsa çıkış kodu 1. İnternet gerektirir (example.com). Oturumlar sonda kapanır; namespace'i Makefile siler.
"""
import asyncio
import json
import os
import sys
import uuid

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from apps.agent_service.config import get_agent_settings
from hisar_core.crypto import make_signer
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens
from modules.harness.domain.browser import SCHEMAS

# agent-service'in ayarları (SG F1.4: belirteç ve imza anahtarı kasadan, ortamda yok)
_S = get_agent_settings().model_dump()


def _job(tenant: str) -> str:
    """SG F2 K3: agent-service'in kasa anahtarıyla (sandbox-agent) imzalı iş belirteci, denemenin süresi kadar."""
    signer = make_signer("sandbox-agent")
    if signer is None:
        raise SystemExit("kasa yok: iş belirteci imzalanamaz (make bao-bootstrap)")
    return asyncio.run(JobTokens(signer.sign_jwt, "sandbox-agent", "sandbox-service", ttl_s=1800)
                       .for_tenant(uuid.UUID(tenant)))


URL = os.environ.get("SANDBOX_SERVICE_URL", "http://sandbox-k8s:30840")
T = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())
H = {"x-hisar-service-token": _S["sandbox_service_token"],   # SG F2 K3: kurum kasada imzalı iş belirtecinden
     JOB_TOKEN_HEADER: _job(T)}
LIM = {"cpu_millis": 1000, "memory_mb": 1024, "pids": 256, "disk_mb": 256, "exec_timeout_s": 60, "ttl_s": 600}
KEY = "0" * 23 + "1"
results = []


def expect(label, ok, detail=""):
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<34} {str(detail)[:100]}")


async def call(url, tool, args, init=False):  # noqa: FBT002 DZ2 taban (ADR-094)
    async with (streamablehttp_client(url, headers=H, terminate_on_close=False) as (r, w, _),
                ClientSession(r, w) as s):
        if init:
            await s.initialize()
            return {t.name: t for t in (await s.list_tools()).tools}
        res = await s.call_tool(tool, args)
        return res.isError, "".join(getattr(x, "text", "") for x in res.content)


async def main():
    async with httpx.AsyncClient(base_url=URL, headers=H, timeout=240) as c:
        r = await c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 2, "browser": True,
                                               "domains": ["example.com"], "key": KEY})
        expect("tarayıcılı oturum açılır", r.status_code == 201, r.json().get("isolation") if r.is_success else r.text)  # noqa: PLR2004 DZ2 taban (ADR-094)
        if r.status_code != 201:  # noqa: PLR2004 DZ2 taban (ADR-094)
            return
        sid = r.json()["id"]
        url = f"{URL}/v1/sessions/{sid}/mcp?tenant_id={T}"
        try:
            tools = await call(url, None, None, init=True)
            drift = [n for n, s in SCHEMAS.items() if n not in tools or json.dumps(tools[n].inputSchema,
                                                                                   sort_keys=True)
                     != json.dumps(s["parameters"], sort_keys=True)]
            expect("şemalar sabit sürümle aynı", not drift, drift or f"{len(SCHEMAS)} araç")
            err, text = await call(url, "browser_navigate", {"url": "https://example.com"})
            expect("izinli alan adı açılır", not err and "Example Domain" in text)
            for label, target in (("izinsiz alan adı reddedilir", "https://www.wikipedia.org"),
                                  ("özel adres reddedilir", "https://10.0.0.1")):
                err, text = await call(url, "browser_navigate", {"url": target})
                expect(label, err, text.splitlines()[1] if err and "\n" in text else text)
            # Düz HTTP: vekil CONNECT dışını reddeder; tarayıcı vekilin hata yanıtını gösterir, site içeriği gelmez
            err, text = await call(url, "browser_navigate", {"url": "http://example.com"})
            expect("düz HTTP siteye ulaşmaz", "Example Domain" not in text, "hata" if err else "vekil yanıtı")
            again = await c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 2,
                                                       "browser": True, "domains": ["example.com"], "key": KEY})
            expect("aynı anahtarla oturum sürer", again.is_success and again.json().get("resumed"), again.text[:80])
        finally:
            await c.delete(f"/v1/sessions/{sid}", params={"tenant_id": T})
        other = await c.post("/v1/sessions", json={"tenant_id": T, "limits": LIM, "concurrency": 2, "browser": True})
        expect("izin listesiz tarayıcı açılmaz", other.status_code == 409, other.text[:80])  # noqa: PLR2004 DZ2 taban (ADR-094)


asyncio.run(main())
sys.exit(0 if results and all(results) else 1)
