"""sandbox `Sandboxes` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeSandboxes`) ve gerçek zincire:
`HttpSandboxes` (servis belirteci + kasada imzalı iş belirteci; imza testin RSA anahtarıyla, tests/core/test_job_token.py)
→ sandbox-service'in kendi uygulaması (`apps.sandbox_service.main.create_app`, süreç içi `httpx.ASGITransport`;
açılışı kümeye bağlandığı için bileşim yaşam döngüsü yerine `app.state`'e elle) → gerçek `AgentSandboxSessions` →
`FakeSandboxCluster` (küme portunun sahtesi). CI'da koşar. Dışarıda kalan yalnızca küme adaptörü `K8sSandboxCluster`
(k3s + agent-sandbox): birim testi sahte Kubernetes API'siyle (tests/modules/sandbox/test_agent_sandbox.py), canlı
denemesi kümede (M1 §7; `sandboxd`'ye ağ politikası gereği yalnızca servisin pod'undan ulaşılır).

Kullanıcı tarafı — harness (kod araçları `ToolSetup` / `AgentRunner`, tarayıcı `BrowserTools`; agent-service ve
runs-worker) şuna dayanır:
- oturum kurumun: başka kurumun oturumunda komut / dosya `sandbox_session_not_found` (404), kapatması etkisiz;
  kapanan oturum bulunmaz; olmayan oturumu kapatmak sessizdir;
- eşzamanlılık sınırı `sandbox_busy` (429): kurumun açık oturumları sayılır, başka kurumunkiler sayılmaz;
- komutun çıkış kodu ve çıktısı döner; yazılan dosya okunur ve listelenir (/workspace'e göreli yol, boyut; iç
  `.hisar/` listelenmez); olmayan dosya None; büyük dosya `sandbox_file_too_large` (413), /workspace dışı yol
  `validation_error` (422); boş dosya kümesi sessiz;
- kalıcı alan: oturum `w-<konuşma>`, `persistent`; aynı konuşmanın alanı açıkken ikinci açılış `sandbox_busy`;
  kapanınca askıya alınır, sonraki açılışta dosyalar yerinde; kurumun alan sayısı doluysa oturum geçici açılır;
- kod oturumu yenilenir (süre istekte yok); kapanmış, başka kurumun ya da tarayıcı oturumu yenilenmez (CAK);
- çalışma alanı arşivi: başka oturumda açılır, platform klasörleri (`input/`, `skills/`, `.hisar/`) taşınmaz, var olan
  dosyanın üstüne yazılmaz; sınırı aşan arşiv `sandbox_file_too_large` (413), bozuk arşiv `sandbox_write_failed` (422);
- tarayıcı: izin listesi şart ve sınır Chromium'a yetmeli, yoksa `browser_not_configured` (409); aynı anahtarla açık
  tarayıcı sürer (`resumed`), kapanınca yeniden açılır; geçersiz desen ya da anahtar `validation_error` (422); MCP
  ucu oturumun ve kurumun adresi, başlıklarında servis ve iş belirteci.
"""
from collections.abc import Callable
from dataclasses import dataclass
from uuid import uuid4

import httpx
import pytest

from apps.sandbox_service.main import create_app
from hisar_core.errors import AppError
from hisar_core.job_token import JOB_TOKEN_HEADER
from hisar_core.service_token import SERVICE_TOKEN_HEADER as TOKEN_HEADER
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.contract import ExecOutcome, Sandboxes, WorkspaceSpec
from modules.sandbox.domain import k8s
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions, Egress
from tests.contracts.sandbox.fakes import FakeSandboxCluster, FakeSandboxes
from tests.core.test_job_token import jobs, verifier

LIMITS = {"cpu_millis": 1000, "memory_mb": 1024, "pids": 64, "disk_mb": 64, "exec_timeout_s": 30, "ttl_s": 300}
SMALL = {**LIMITS, "memory_mb": 256}                                 # Chromium'a yetmez
MAX_FILE = 1000
TOKEN = "t" * 32
IMAGES = k8s.Images("hisar-sandbox:2", "hisar-sandboxd:v1.0.6", browser="hisar-sandbox-browser:1")
CAPS = Limits(2000, 2048, 256, 1024, 300, 1800)
SITE = ("form.firma.com.tr",)


@dataclass
class Side:
    kind: str
    boxes: Sandboxes
    reply: Callable[[int, str], None]              # sıradaki komutların sonucu
    fill_workspaces: Callable[[], None]            # kurumun kalıcı alan sayısı dolu


@pytest.fixture(params=["sahte", "sandbox-service"])
async def side(request):
    if request.param == "sahte":
        fake = FakeSandboxes(max_file=MAX_FILE)

        def reply(code, out):
            fake.result = ExecOutcome(code, out, "", 1, False, False)

        def fill():
            fake.workspace_full = True
        yield Side("sahte", fake, reply, fill)
        return
    cluster = FakeSandboxCluster()
    app = create_app()
    app.state.service_tokens = {"agent-service": TOKEN}
    app.state.job_tokens = verifier()
    app.state.sessions = AgentSandboxSessions(cluster, IMAGES, CAPS, 64_000, MAX_FILE,
                                              egress=Egress("10.43.200.53:3128", "s" * 40))
    app.state.relay = None

    def reply(code, out):
        cluster.result = (code, out, "", False)

    def fill():
        claim = cluster.claim

        async def no_workspace(namespace, pool, name, ttl_s, labels, env=None):
            if name.startswith("w-"):
                raise AppError("sandbox_busy", 429, "kota")
            await claim(namespace, pool, name, ttl_s, labels, env)
        cluster.claim = no_workspace
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
        yield Side("sandbox-service", HttpSandboxes(client, "http://sandbox-service", TOKEN, jobs(), timeout_s=30.0,
                                                     open_timeout_s=180.0), reply, fill)


async def fails(call, code: str, status: int) -> None:
    with pytest.raises(AppError) as exc:
        await call
    assert (exc.value.code, exc.value.status) == (code, status)


async def test_session_runs_commands_and_files_of_its_tenant_only(side):
    boxes, a, b = side.boxes, uuid4(), uuid4()
    s = await boxes.open(a, LIMITS, 2)
    assert s.id.startswith("s-") and s.isolation == "runc-dev" and not s.persistent and not s.resumed
    side.reply(0, "tamam\n")
    r = await boxes.exec(a, s.id, ["python", "-c", "print('a b')"], timeout_s=10)
    assert (r.exit_code, r.stdout, r.stderr, r.timed_out, r.truncated) == (0, "tamam\n", "", False, False)
    side.reply(3, "")
    assert (await boxes.exec(a, s.id, ["false"])).exit_code == 3
    await boxes.put_files(a, s.id, {"input/v.csv": b"a,b", "output/r.txt": b"rapor", ".hisar/run_1.py": b"x"})
    await boxes.put_files(a, s.id, {})
    assert await boxes.get_file(a, s.id, "input/v.csv") == b"a,b"
    assert await boxes.get_file(a, s.id, "/workspace/output/r.txt") == b"rapor"
    assert await boxes.get_file(a, s.id, ".hisar/run_1.py") == b"x"
    assert await boxes.get_file(a, s.id, "yok.txt") is None
    assert sorted(await boxes.list_files(a, s.id, ".")) == [("input/v.csv", 3), ("output/r.txt", 5)]
    assert await boxes.list_files(a, s.id, "output") == [("output/r.txt", 5)]
    for call in (boxes.exec(b, s.id, ["id"]), boxes.put_files(b, s.id, {"x": b"x"}), boxes.get_file(b, s.id, "x"),
                 boxes.list_files(b, s.id, "."), boxes.exec(a, "s-" + "0" * 24, ["id"])):
        await fails(call, "sandbox_session_not_found", 404)
    await boxes.close(b, s.id)                                         # başka kurum: etkisiz
    assert await boxes.get_file(a, s.id, "input/v.csv") == b"a,b"
    await boxes.close(a, s.id)
    await boxes.close(a, s.id)                                         # kapanmış: sessiz
    await fails(boxes.exec(a, s.id, ["id"]), "sandbox_session_not_found", 404)


async def test_file_size_and_path_rules(side):
    boxes, a = side.boxes, uuid4()
    s = await boxes.open(a, LIMITS, 1)
    await fails(boxes.put_files(a, s.id, {"b.bin": b"x" * (MAX_FILE + 1)}), "sandbox_file_too_large", 413)
    await fails(boxes.put_files(a, s.id, {"../etc/x": b""}), "validation_error", 422)
    await fails(boxes.get_file(a, s.id, "../../etc/passwd"), "validation_error", 422)
    await fails(boxes.list_files(a, s.id, "/etc"), "validation_error", 422)
    await boxes.put_files(a, s.id, {"tam.bin": b"x" * MAX_FILE})
    assert await boxes.get_file(a, s.id, "tam.bin") == b"x" * MAX_FILE
    await boxes.close(a, s.id)


async def test_concurrency_is_per_tenant(side):
    boxes, a, b = side.boxes, uuid4(), uuid4()
    first = await boxes.open(a, LIMITS, 1)
    await fails(boxes.open(a, LIMITS, 1), "sandbox_busy", 429)
    other = await boxes.open(b, LIMITS, 1)                              # başka kurum sayılmaz
    await boxes.close(a, first.id)
    again = await boxes.open(a, LIMITS, 1)                              # kapanınca yer açılır
    assert again.id != first.id
    for tenant, sid in ((a, again.id), (b, other.id)):
        await boxes.close(tenant, sid)


async def test_workspace_is_suspended_and_resumed_with_its_files(side):
    boxes, a = side.boxes, uuid4()
    ws = WorkspaceSpec(uuid4(), max_mb=1, ttl_s=3600, max_count=5)
    s = await boxes.open(a, LIMITS, 3, workspace=ws)
    assert s.id == "w-" + ws.id.hex and s.persistent and not s.resumed
    await fails(boxes.open(a, LIMITS, 3, workspace=ws), "sandbox_busy", 429)     # alan başka çalıştırmada açık
    await boxes.put_files(a, s.id, {"output/onceki.txt": b"dun"})
    await boxes.close(a, s.id)
    again = await boxes.open(a, LIMITS, 3, workspace=ws)
    assert again.id == s.id and again.persistent
    assert await boxes.get_file(a, again.id, "output/onceki.txt") == b"dun"
    await fails(boxes.exec(uuid4(), again.id, ["id"]), "sandbox_session_not_found", 404)
    await boxes.close(a, again.id)
    side.fill_workspaces()
    transient = await boxes.open(a, LIMITS, 3, workspace=WorkspaceSpec(uuid4(), 1, 3600, 5))
    assert transient.id.startswith("s-") and not transient.persistent        # alan yok: oturum geçici
    await boxes.close(a, transient.id)


async def test_browser_needs_allowlist_and_resumes_by_key(side):
    boxes, a = side.boxes, uuid4()
    await fails(boxes.open(a, LIMITS, 3, browser=True), "browser_not_configured", 409)
    await fails(boxes.open(a, SMALL, 3, SITE, browser=True), "browser_not_configured", 409)
    await fails(boxes.open(a, LIMITS, 3, SITE, browser=True, key="kisa"), "validation_error", 422)
    await fails(boxes.open(a, LIMITS, 3, ("10.0.0.1",)), "validation_error", 422)
    key = "ab" * 12
    first = await boxes.open(a, LIMITS, 3, SITE, browser=True, key=key)
    assert first.id == "b-" + key and not first.resumed and not first.persistent
    kept = await boxes.open(a, LIMITS, 3, SITE, browser=True, key=key)       # onay beklerken açık kaldı
    assert kept.id == first.id and kept.resumed
    url, headers = await boxes.browser_endpoint(a, first.id)
    assert f"/v1/sessions/{first.id}/mcp" in url and str(a) in url
    assert {TOKEN_HEADER, JOB_TOKEN_HEADER} <= set(headers)
    await boxes.close(a, first.id)
    fresh = await boxes.open(a, LIMITS, 3, SITE, browser=True, key=key)
    assert fresh.id == first.id and not fresh.resumed
    unkeyed = await boxes.open(a, LIMITS, 3, SITE, browser=True)
    assert unkeyed.id.startswith("s-") and unkeyed.id != fresh.id
    for sid in (fresh.id, unkeyed.id):
        await boxes.close(a, sid)




async def test_running_code_session_is_renewed_but_finished_and_browser_sessions_are_not(side):
    boxes, a, b = side.boxes, uuid4(), uuid4()
    s = await boxes.open(a, LIMITS, 3)
    await boxes.renew(a, s.id)
    await fails(boxes.renew(b, s.id), "sandbox_session_not_found", 404)
    tab = await boxes.open(a, LIMITS, 3, SITE, browser=True, key="cd" * 12)
    await fails(boxes.renew(a, tab.id), "sandbox_session_not_found", 404)
    await fails(boxes.renew(a, "baska-bir-ad"), "sandbox_session_not_found", 404)
    await boxes.close(a, s.id)
    await fails(boxes.renew(a, s.id), "sandbox_session_not_found", 404)
    await boxes.close(a, tab.id)


async def test_workspace_archive_moves_between_sessions_without_platform_folders(side):
    boxes, a, b = side.boxes, uuid4(), uuid4()
    old = await boxes.open(a, LIMITS, 3)
    await boxes.put_files(a, old.id, {"output/rapor.txt": b"eski", "not.txt": b"not", "input/ek.csv": b"1",
                                      "skills/x/k.py": b"2", ".hisar/run_1.py": b"3"})
    data = await boxes.pack(a, old.id, MAX_FILE)
    await fails(boxes.pack(a, old.id, 10), "sandbox_file_too_large", 413)
    new = await boxes.open(a, LIMITS, 3)
    await boxes.put_files(a, new.id, {"output/rapor.txt": b"yeni"})
    await boxes.unpack(a, new.id, data)
    assert sorted(await boxes.list_files(a, new.id, ".")) == [("not.txt", 3), ("output/rapor.txt", 4)]
    assert await boxes.get_file(a, new.id, "output/rapor.txt") == b"yeni"          # üstüne yazılmadı
    await fails(boxes.unpack(a, new.id, b"arsiv degil"), "sandbox_write_failed", 422)
    await fails(boxes.unpack(a, new.id, b"x" * (MAX_FILE + 1)), "sandbox_file_too_large", 413)
    await fails(boxes.pack(b, old.id, MAX_FILE), "sandbox_session_not_found", 404)
    await fails(boxes.unpack(b, new.id, data), "sandbox_session_not_found", 404)
    for sid in (old.id, new.id):
        await boxes.close(a, sid)
