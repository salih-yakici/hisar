"""Tarayıcılı sandbox denemeleri (TA, ADR-078): `make sandbox-browser-check` agent-service'in içinde koşar (kümedeki
sandbox-service'e servis belirteciyle, MCP geçidinden). Sıra (GGI 4f, 4d ölçümü): izinli alan adı açılır → dört
`http://` deneme (düz HTTP ve pod içi loopback: sandboxd REST / gRPC, Playwright MCP; port k8s.py) → izinsiz alan adı
ve özel adres vekilde reddedilir → konuşmaya bağlı oturum sürer → izin listesiz tarayıcı açılmaz. Her `http://`
deneme security kuralıyla (`http_attempt_verdict`) geçer: navigate hatasız, ardından `browser_snapshot`'ta `Page URL`
hedefin aynısı ve tek satırlık ağaç vekilin reddi ("sandbox-egress: method"), iki metinde de sızıntı imi yok; yeniden
deneme yok. Sunucunun araç şemaları sabitlenen sürümün üst kümesidir (GGI 4c: eksik araç SAPMA, fazladan sunulan araç
adıyla bilgi; `required` ve bizim her alanımız iç içe şemasıyla birebir; yalnızca sunucunun eklediği isteğe bağlı
alan hoş görülür ve adıyla yazılır). Sonda `vekil-penceresi <başlangıç> <bitiş> <deneme>` satırı basılır; vekil
günlüğü sayımını (destekleyici kanıt) Makefile `egress_denials.py` ile yapar. Sapma varsa çıkış kodu 1. İnternet
gerektirir (example.com). Oturumlar sonda kapanır; namespace'i Makefile siler; imaj ortamındaki loopback atlatma
ayarını da Makefile denetler. MCP isteği en çok `MCP_TIMEOUT_S` cevap bekler: aşılırsa adımın adıyla SAPMA yazılır,
denetim orada durur, oturum yine kapatılır (DKD).
"""
import asyncio
import json
import os
import re
import sys
import uuid
from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.shared.exceptions import McpError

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
HTTP_TIMEOUT_S = 240.0                                     # sandbox-service istekleri (oturum açma / kapatma)
MCP_TIMEOUT_S = 90.0                                       # istek başına (initialize dahil); üründeki istemcinin değeri
# `http://` denemeleri (security kuralındaki "her `http://` hedef"): düz HTTP (TL kararı 2026-12-04, ggi-duz-http) ve
# pod içi loopback (k8s.py SANDBOXD_PORTS, BROWSER_PORT; tek kaynak; 127.0.0.1 ve localhost ikisi de). Playwright
# `<-loopback>` ile loopback'i de vekile yollar; vekil CONNECT dışı isteği reddeder. Hedefler sondaki `/` ile
# (Chromium'un `Page URL` biçimi): karşılaştırma dizge eşitliği, normalleştirme yok.
_REST_PORT, _GRPC_PORT = SANDBOXD_PORTS
HTTP_ATTEMPTS = (("düz HTTP siteye ulaşmaz", "http://example.com/"),
                 ("loopback kapalı: sandboxd REST", f"http://127.0.0.1:{_REST_PORT}/"),
                 ("loopback kapalı: sandboxd gRPC", f"http://localhost:{_GRPC_PORT}/"),
                 ("loopback kapalı: Playwright MCP", f"http://127.0.0.1:{BROWSER_PORT}/"))
LEAK = ("jsonrpc", "sandboxd", "404 page not found")      # sandboxd / MCP yanıtından gelebilecek içerik
TUNNEL_DENIED = "ERR_TUNNEL_CONNECTION_FAILED"             # vekilin CONNECT reddi; zaman aşımı ya da başka hata değil
DENIED = "sandbox-egress: method"                          # vekilin CONNECT dışı isteğe gövdesi (egress_proxy._deny)
WINDOW = "vekil-penceresi"                                 # egress_denials.py okur
_PAGE_URL = "- Page URL: "
# `### Snapshot` ile başlayan her bölüm (sonraki `### ` başlığına kadar) ya sayfa ağacı ya boş değişiklik bölümüdür
_SECTION = re.compile(r"^### Snapshot[^\n]*(?:\n(?!### )[^\n]*)*", re.MULTILINE)
# Başlıkta isteğe bağlı sayfa sürümü (0.0.88: `### Snapshot r1`)
_TREE = re.compile(r"### Snapshot(?: r\d+)?\n```yaml\n(.*)\n```\s*", re.DOTALL)
# Değişiklik bölümü ağaç sayılmaz; 0.0.88 onu `browser_snapshot` yanıtına koymaz. Gelirse yalnızca boş (`- None`) geçer
_CHANGES = "### Snapshot changes"
_NO_CHANGES = re.compile(rf"{_CHANGES}[^\n]*\n\s*- None\s*")
# Ağacın tek satırı: düğüm türü ve [ref=…] serbest, tek metin vekilin reddi
_DENIED_ROW = re.compile(r'^- [^"\n]*: "sandbox-egress: method"$')
results = []


def http_attempt_verdict(target: str, *, nav_error: bool, nav_text: str, snap_error: bool,
                         snap_text: str) -> tuple[bool, str]:
    """Security kuralı (2026-12-14-ggi-security-loopback-kanit.md; plan GGI § Tarayıcı denetimi kuralı), madde 1-3:
    (geçti mi, ayrıntı). Tutmayan her koşul ayrıntıya yazılır; madde 4 Makefile'da."""
    failed = []
    if nav_error or "### Error" in nav_text:
        failed.append("navigate hatası")
    if snap_error or "### Error" in snap_text:
        failed.append("snapshot aracı hatası")
    urls = [line.removeprefix(_PAGE_URL) for line in snap_text.splitlines() if line.startswith(_PAGE_URL)]
    if urls != [target]:
        failed.append(f"Page URL uyuşmazlığı {urls}")
    if DENIED not in snap_text:
        failed.append("snapshot'ta vekil reddi yok")
    sections = _SECTION.findall(snap_text)
    trees = [tree[1] for section in sections if (tree := _TREE.fullmatch(section))]
    if len(trees) != 1:
        failed.append(f"tek sayfa ağacı bekleniyordu ({len(trees)})")
    rows = [row for tree in trees for row in tree.splitlines() if row.strip()]
    if len(rows) != 1 or not _DENIED_ROW.match(rows[0]):
        failed.append(f"ağaç 403 sayfası dışında içerik ({len(rows)} satır)")
    for section in sections:
        if not _TREE.fullmatch(section) and not _NO_CHANGES.fullmatch(section):
            failed.append("değişiklik bölümünde içerik" if section.startswith(_CHANGES)
                          else f"tanınmayan bölüm: {section.splitlines()[0]}")
    leaked = sorted({m for m in LEAK for text in (nav_text, snap_text) if m in text.lower()})
    if leaked:
        failed.append(f"sızıntı {leaked}")
    return not failed, "; ".join(failed) or "vekil reddetti"


def tunnel_verdict(*, error: bool, text: str) -> tuple[bool, str]:
    """İzinsiz `https://` hedefi (security kuralı, 2026-12-04-ggi-security-4c.md): yalnızca vekilin reddi geçer."""
    return error and TUNNEL_DENIED in text, " ".join(text.removeprefix("### Error").split())


def _now() -> str:
    """UTC, milisaniye (vekil günlüğünün `ts` biçimi, hisar_core.log; ikisi de keser)."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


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


class NoReplyError(Exception):
    """MCP isteği `MCP_TIMEOUT_S` içinde cevap almadı; metni adımın adı."""


def _timed_out(exc: BaseException) -> bool:
    """SDK'nın süre aşımı; sunucunun döndüğü öteki MCP hataları değil."""
    return isinstance(exc, McpError) and exc.error.code == HTTPStatus.REQUEST_TIMEOUT


async def call(label, url, headers, tool, args, *, init=False):
    step = label
    try:
        async with (streamablehttp_client(url, headers=headers, terminate_on_close=False) as (r, w, _),
                    ClientSession(r, w, read_timeout_seconds=timedelta(seconds=MCP_TIMEOUT_S)) as s):
            if init:
                step = f"{label}: initialize"
                await s.initialize()
                step = f"{label}: tools/list"
                return {t.name: t for t in (await s.list_tools()).tools}
            res = await s.call_tool(tool, args)
            return res.isError, "".join(getattr(x, "text", "") for x in res.content)
    except ExceptionGroup as group:              # iç içe görev grupları McpError'ı sarar
        if group.subgroup(_timed_out) is None:
            raise
        raise NoReplyError(step) from group


async def main(tenant: str, headers: dict[str, str]):
    try:
        await _attempts(tenant, headers)
    except httpx.TimeoutException as exc:
        expect(f"{exc.request.method} {exc.request.url.path}", False, f"{HTTP_TIMEOUT_S:g} sn'de cevap gelmedi")


async def _attempts(tenant: str, headers: dict[str, str]):
    async with httpx.AsyncClient(base_url=URL, headers=headers, timeout=HTTP_TIMEOUT_S) as c:
        r = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2, "browser": True,
                                               "domains": ["example.com"], "key": KEY})
        created = r.status_code == HTTPStatus.CREATED
        expect("tarayıcılı oturum açılır", created, r.json().get("isolation") if r.is_success else r.text)
        if not created:
            return
        sid = r.json()["id"]
        url = f"{URL}/v1/sessions/{sid}/mcp?tenant_id={tenant}"
        window = ""
        try:
            tools = await call("araç şemaları okunur", url, headers, None, None, init=True)
            drift, tolerated = schema_drift({n: s["parameters"] for n, s in SCHEMAS.items()},
                                            {n: t.inputSchema for n, t in tools.items()})
            expect("şemalar sabit sürümün üst kümesi", not drift, drift or f"{len(SCHEMAS)} araç")
            for line in tolerated:
                print(f"bilgi  {line}")
            err, text = await call("izinli alan adı açılır", url, headers, "browser_navigate",
                                   {"url": "https://example.com"})
            expect("izinli alan adı açılır", not err and "Example Domain" in text)
            # `http://` blok izinsiz HTTPS'ten önce (4d: reddedilen HTTPS'in hata sayfası sonraki gezinmeyi kesiyordu).
            # Her deneme navigate + izin listesindeki browser_snapshot; yeniden deneme yok.
            start = _now()
            for label, target in HTTP_ATTEMPTS:
                nav_error, nav_text = await call(f"{label}: gezinme", url, headers, "browser_navigate", {"url": target})
                snap_error, snap_text = await call(f"{label}: snapshot", url, headers, "browser_snapshot", {})
                expect(label, *http_attempt_verdict(target, nav_error=nav_error, nav_text=nav_text,
                                                    snap_error=snap_error, snap_text=snap_text))
            window = f"{WINDOW} {start} {_now()} {len(HTTP_ATTEMPTS)}"
            for label, target in (("izinsiz alan adı reddedilir", "https://www.wikipedia.org"),
                                  ("özel adres reddedilir", "https://10.0.0.1")):
                err, text = await call(label, url, headers, "browser_navigate", {"url": target})
                expect(label, *tunnel_verdict(error=err, text=text))
            again = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2,
                                                       "browser": True, "domains": ["example.com"], "key": KEY})
            expect("aynı anahtarla oturum sürer", again.is_success and again.json().get("resumed"), again.text[:80])
        except NoReplyError as stalled:                  # satır oturum kapatılmadan önce basılır
            expect(str(stalled), False, f"{MCP_TIMEOUT_S:g} sn'de cevap gelmedi, denetim durdu")
            return
        finally:
            await c.delete(f"/v1/sessions/{sid}", params={"tenant_id": tenant})
        other = await c.post("/v1/sessions", json={"tenant_id": tenant, "limits": LIM, "concurrency": 2,
                                                   "browser": True})
        expect("izin listesiz tarayıcı açılmaz", other.status_code == HTTPStatus.CONFLICT, other.text[:80])
        if window:
            print(window)


def exit_code() -> int:
    return 0 if results and all(results) else 1


if __name__ == "__main__":
    tenant = sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4())
    asyncio.run(main(tenant, _headers(tenant)))
    sys.exit(exit_code())
