"""Tarayıcılı sandbox denemeleri (TA, ADR-078): `make sandbox-browser-check` agent-service'in içinde koşar (kümedeki
sandbox-service'e servis belirteciyle, MCP geçidinden). İzinli alan adı açılır; izinsiz alan adı, düz HTTP ve özel
adres vekilde reddedilir (düz HTTP ve loopback yalnızca "sandbox-egress: method" ile geçer); pod içi loopback
servisleri (sandboxd REST / gRPC, Playwright MCP; port k8s.py) tarayıcıdan açılmaz; sunucunun araç şemaları sabitlenen
sürümün üst kümesidir (GGI 4c: eksik araç SAPMA, fazladan sunulan araç adıyla bilgi; `required` ve bizim her alanımız
iç içe şemasıyla birebir; yalnızca sunucunun eklediği isteğe bağlı alan hoş görülür ve adıyla yazılır); konuşmaya
bağlı oturum sürer. Sapma varsa çıkış kodu 1. İnternet gerektirir (example.com). Oturumlar sonda kapanır;
namespace'i Makefile siler; imaj ortamındaki loopback atlatma ayarını da Makefile denetler.
"""
import asyncio
import json
import os
import sys
import uuid
from http import HTTPStatus

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from apps.agent_service.config import get_agent_settings
from hisar_core.crypto import make_signer
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens
from modules.harness.domain.browser import SCHEMAS
from modules.sandbox.domain.k8s import BROWSER_PORT, SANDBOXD_PORTS


def _job(tenant: str) -> str:
    """SG F2 K3: agent-service'in kasa anahtarıyla (sandbox-agent) imzalı iş belirteci, denemenin süresi kadar."""
    signer = make_signer("sandbox-agent")
    if signer is None:
        raise SystemExit("kasa yok: iş belirteci imzalanamaz (make bao-bootstrap)")
    return asyncio.run(JobTokens(signer.sign_jwt, "sandbox-agent", "sandbox-service", ttl_s=1800)
                       .for_tenant(uuid.UUID(tenant)))


def _headers(tenant: str) -> dict[str, str]:
    """agent-service'in ayarları (SG F1.4: belirteç ve imza anahtarı kasadan, ortamda yok)."""
    settings = get_agent_settings().model_dump()
    # SG F2 K3: kurum kasada imzalı iş belirtecinden
    return {"x-hisar-service-token": settings["sandbox_service_token"], JOB_TOKEN_HEADER: _job(tenant)}


URL = os.environ.get("SANDBOX_SERVICE_URL", "http://sandbox-k8s:30840")
LIM = {"cpu_millis": 1000, "memory_mb": 1024, "pids": 256, "disk_mb": 256, "exec_timeout_s": 60, "ttl_s": 600}
KEY = "0" * 23 + "1"
# Pod içi loopback (k8s.py SANDBOXD_PORTS, BROWSER_PORT; tek kaynak): vekil düz HTTP'yi reddeder
# (`sandbox-egress: method`). 127.0.0.1 ve localhost ikisi de denenir.
_REST_PORT, _GRPC_PORT = SANDBOXD_PORTS
LOOPBACK = (("sandboxd REST", f"http://127.0.0.1:{_REST_PORT}"), ("sandboxd gRPC", f"http://localhost:{_GRPC_PORT}"),
            ("Playwright MCP", f"http://127.0.0.1:{BROWSER_PORT}"))
LEAK = ("jsonrpc", "sandboxd", "404 page not found")      # sandboxd / MCP yanıtından gelebilecek içerik
DENIED = "sandbox-egress: method"                          # vekilin CONNECT dışı isteğe gövdesi (egress_proxy._deny)
results = []


def _shown(text: str) -> str:
    return "vekil reddetti" if DENIED in text else (text.splitlines() or [""])[-1]


def _canon(v) -> str:
    return json.dumps(v, sort_keys=True)


def schema_drift(ours: dict[str, dict], theirs: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Üst küme kuralı (GGI 4c, plan sürüm 4): (sapmalar, bilgi satırları). Eksik araç SAPMA; sunucunun fazladan
    sunduğu araç SAPMA değil, adıyla bilgi (izin listesini harness uygular). `required` ve `properties` dışındaki üst
    düzey anahtarlar birebir; bizim her alanımız iç içe şemasıyla birebir; sunucunun eklediği alan yalnızca
    `required`'da değilse hoş görülür ve adıyla yazılır."""
    drift = [f"eksik araç {n}" for n in sorted(ours.keys() - theirs.keys())]
    tolerated = [f"sunucunun fazladan sunduğu araç (izin listesinde yok): {n}"
                 for n in sorted(theirs.keys() - ours.keys())]
    for name in sorted(ours.keys() & theirs.keys()):
        mine, server = ours[name], theirs[name]
        top = ({k: v for k, v in mine.items() if k not in ("properties", "required")},
               {k: v for k, v in server.items() if k not in ("properties", "required")})
        if _canon(top[0]) != _canon(top[1]):
            drift.append(f"{name}: üst düzey anahtar")
        if mine.get("required") != server.get("required"):
            drift.append(f"{name}: required")
        if ("properties" in mine) != ("properties" in server):
            drift.append(f"{name}: properties")
        props, extra = mine.get("properties", {}), server.get("properties", {})
        for field, spec in props.items():
            if field not in extra or _canon(spec) != _canon(extra[field]):
                drift.append(f"{name}.{field}")
        for field in sorted(extra.keys() - props.keys()):
            if field in (server.get("required") or []):
                drift.append(f"{name}.{field} (zorunlu yeni alan)")
            else:
                tolerated.append(f"sunucunun eklediği isteğe bağlı alan (hoş görüldü): {name}.{field}")
    return drift, tolerated


def expect(label, ok, detail=""):
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<34} {str(detail)[:100]}")


async def call(url, headers, tool, args, *, init=False):
    async with (streamablehttp_client(url, headers=headers, terminate_on_close=False) as (r, w, _),
                ClientSession(r, w) as s):
        if init:
            await s.initialize()
            return {t.name: t for t in (await s.list_tools()).tools}
        res = await s.call_tool(tool, args)
        return res.isError, "".join(getattr(x, "text", "") for x in res.content)


async def main(tenant: str, headers: dict[str, str]):
    async with httpx.AsyncClient(base_url=URL, headers=headers, timeout=240) as c:
        r = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2, "browser": True,
                                               "domains": ["example.com"], "key": KEY})
        created = r.status_code == HTTPStatus.CREATED
        expect("tarayıcılı oturum açılır", created, r.json().get("isolation") if r.is_success else r.text)
        if not created:
            return
        sid = r.json()["id"]
        url = f"{URL}/v1/sessions/{sid}/mcp?tenant_id={tenant}"
        try:
            tools = await call(url, headers, None, None, init=True)
            drift, tolerated = schema_drift({n: s["parameters"] for n, s in SCHEMAS.items()},
                                            {n: t.inputSchema for n, t in tools.items()})
            expect("şemalar sabit sürümün üst kümesi", not drift, drift or f"{len(SCHEMAS)} araç")
            for line in tolerated:
                print(f"bilgi  {line}")
            err, text = await call(url, headers, "browser_navigate", {"url": "https://example.com"})
            expect("izinli alan adı açılır", not err and "Example Domain" in text)
            for label, target in (("izinsiz alan adı reddedilir", "https://www.wikipedia.org"),
                                  ("özel adres reddedilir", "https://10.0.0.1")):
                err, text = await call(url, headers, "browser_navigate", {"url": target})
                expect(label, err, text.splitlines()[1] if err and "\n" in text else text)
            # Düz HTTP (TL kararı 2026-12-04, ggi-duz-http): yalnızca vekilin reddi geçer; her araç hatası SAPMA
            _, text = await call(url, headers, "browser_navigate", {"url": "http://example.com"})
            expect("düz HTTP siteye ulaşmaz", DENIED in text, _shown(text))
            # Loopback (security şartı 2): Playwright `<-loopback>` ile loopback'i de vekile yollar; vekil reddeder.
            # Doğrudan erişim (ERR_CONNECTION_REFUSED / INVALID_HTTP_RESPONSE) ya da başka her hata SAPMA.
            for label, target in LOOPBACK:
                _, text = await call(url, headers, "browser_navigate", {"url": target})
                leaked = [m for m in LEAK if m in text.lower()]
                expect(f"loopback kapalı: {label}", DENIED in text and not leaked, leaked or _shown(text))
            again = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2,
                                                       "browser": True, "domains": ["example.com"], "key": KEY})
            expect("aynı anahtarla oturum sürer", again.is_success and again.json().get("resumed"), again.text[:80])
        finally:
            await c.delete(f"/v1/sessions/{sid}", params={"tenant_id": tenant})
        other = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2,
                                                   "browser": True})
        expect("izin listesiz tarayıcı açılmaz", other.status_code == HTTPStatus.CONFLICT, other.text[:80])


if __name__ == "__main__":
    tenant = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())
    asyncio.run(main(tenant, _headers(tenant)))
    sys.exit(0 if results and all(results) else 1)
