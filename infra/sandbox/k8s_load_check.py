"""Kod çalıştırma yük ve çökme denemesi, konteyner tarafı (CAK adım 6): `sandbox/load_check.py` bunu agent-service'in
içinde koşar (k8s_network_check.py gibi). Canlı uygulamanın sınıfları (`CodeTools`, `CodeQueue`, `HttpSandboxes`,
`RedisGate`) gerçek sandbox-service'e karşı, modelsiz; "model düşünmesi" kısa bir bekleyiştir.

Yalnızca deneme kurumunun (`kurum-<uuid>`) alanları açılır. Sıra anahtarları koşuya özgü ad alanındadır (canlı
kurumların yerini tutmaz, kira süresinde kendiliğinden düşer); sohbet arşivi bellektedir, nesne deposuna yazılmaz.
Çöken süreç, agent-service'in kendisi değil, aynı kodla alan açan ayrı bir süreçtir: SIGKILL ile öldürülür.

Satırlar: `tamam` / `SAPMA` (beklenti), `ölçüm` (yalnızca kayıt). Sapma varsa çıkış 1. Sır ve içerik basılmaz.
Kullanım: python - <kurum UUID> <iş sayısı> < k8s_load_check.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import signal
import socket
import statistics
import sys
import time
import uuid
from collections import Counter
from collections.abc import AsyncGenerator, Coroutine
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from apps.agent_service.config import get_agent_settings
from apps.agent_service.wiring.infra import sandbox_http
from hisar_core.crypto import make_signer
from hisar_core.errors import AppError
from hisar_core.job_token import JobTokens
from hisar_core.limits import Limit
from hisar_core.limits.defaults import load_defaults
from hisar_core.redis_client import redis_from_url
from modules.harness.adapters.redis_gate import RedisGate
from modules.harness.domain.gate import code_call_s
from modules.harness.services.code_queue import CodeGates, CodeQueue, QueueNotice, shares, unavailable
from modules.harness.services.code_tools import CodeToolError, CodeTools
from modules.harness.services.workspace_files import WorkspaceFiles
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes

FULL_JOBS = 30                       # önerilen agent_concurrency: kısıtlar limits.toml'daki değerleriyle
ROUNDS = 3
THINK_S = 3.0                        # iki kod çağrısı arasındaki "model düşünmesi"
WAITERS_WAIT_S = 30.0                # alanlar doluyken bekleyenlerin süresi (yoklama yükü ölçülür)
RECOVER_S = 120.0                    # kabul: çökmeden sonra yeni mesaj en geç bu kadar sonra çalışır
FILL_TIMEOUT_S = 400.0
SAVE_BYTES = 64 * 1024               # birlikte biten işlerin kaydettiği dosya
BURST_ROUNDS, BURST, BURST_FREE = 5, 8, 3      # sınıra bu kadar yer kalmışken birden gelen iş
BURST_REFUSE_S = 5.0                 # yer bulamayan açma isteği en geç bu sürede "sınır dolu" alır, sıraya döner
BROKEN_OPEN_MAX_S = 70.0             # açılışın üst süresi 60 sn + istek payı
FAST_S = 1.0
BROKEN_CPU = 1                       # sınır, şablonun CPU isteğinden (50m) küçük: denetleyici pod'u hiç kuramaz
MARK = "4321"                        # arka plan sürecinin tanınan süresi
COMPUTE = ("import os, pathlib, pandas as pd\n"
           "p = pathlib.Path('not.txt'); eski = p.read_text() if p.exists() else 'yok'\n"
           "pd.DataFrame({'a': range(200_000)}).describe().to_csv('output/ozet.csv')\n"
           "p.write_text('TUR'); print('onceki=' + eski)")
PROCESSES = ("import glob\nn = 0\nfor p in glob.glob('/proc/[0-9]*/cmdline'):\n"
             "    try:\n        n += open(p, 'rb').read().split(b'\\0')[:2] == [b'sleep', b'" + MARK + "']\n"
             "    except OSError:\n        pass\n")
LOOK = PROCESSES + ("import os\nprint('surec=%d is=%s tmp=%s' % (n, os.path.exists('/workspace/gizli.txt'), "
                    "os.path.exists('/tmp/gizli.txt')))")
CLEAN = "surec=0 is=False tmp=False"

results: list[bool] = []


def expect(label: str, *, ok: bool, detail: object = "") -> None:
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<44} {str(detail)[:160]}", flush=True)


def measured(label: str, detail: object) -> None:
    print(f"ölçüm  {label:<44} {str(detail)[:200]}", flush=True)


def spread(values: list[float]) -> str:
    if not values:
        return "yok"
    top = sorted(values)[max(0, round(len(values) * 0.95) - 1)]
    return f"orta {statistics.median(values):.1f}, p95 {top:.1f}, en çok {max(values):.1f} sn"


class Events(logging.Handler):
    """Harness'ın kendi günlük olayları: sayı ve sıra beklemesi."""

    def __init__(self) -> None:
        super().__init__()
        self.count: Counter[str] = Counter()
        self.waited: list[float] = []
        self.saved: list[float] = []

    def emit(self, record: logging.LogRecord) -> None:
        fields = vars(record)
        if record.msg == "agent.code_queue":
            self.count[f"{fields['outcome']}/{fields['scope']}"] += 1
            self.waited.append(fields["waited_ms"] / 1000)
        elif record.msg == "agent.workspace_saved":
            self.saved.append(fields["ms"] / 1000)
        elif record.levelno >= logging.WARNING:
            self.count[f"{record.msg} {fields.get('code') or fields.get('error_code') or ''}".strip()] += 1

    def take(self) -> tuple[Counter[str], list[float]]:
        out = self.count, self.waited
        self.count, self.waited, self.saved = Counter(), [], []
        return out


class Measured(HttpSandboxes):
    """Açma isteklerinin süresi ve sonucu."""

    def __init__(self, *args: Any, **kw: Any) -> None:
        super().__init__(*args, **kw)
        self.opens: dict[str, list[float]] = {}
        self.broken: Counter[str] = Counter()

    async def _call(self, *args: Any, **kw: Any):
        try:
            return await super()._call(*args, **kw)
        except AppError as exc:                  # `ReadError` vb.: istemcinin asıl hatası yalnızca bağlamda kalır
            if exc.__context__ is not None:
                self.broken[type(exc.__context__).__name__] += 1
            raise

    async def open(self, *args: Any, **kw: Any):
        started, code = time.monotonic(), "iptal"
        try:
            opened = await super().open(*args, **kw)
            code = "açıldı"
            return opened
        except AppError as exc:
            code = exc.code
            raise
        finally:
            self.opens.setdefault(code, []).append(time.monotonic() - started)

    def take(self) -> dict[str, list[float]]:
        out, self.opens = self.opens, {}
        return out


class MemoryFiles:
    """Sohbet arşivi bellekte: gerçek paketleme ve açma, depoya yazım yok."""

    def __init__(self) -> None:
        self.saved: dict[uuid.UUID, bytes] = {}

    async def read_workspace(self, tenant_id: uuid.UUID, conversation_id: uuid.UUID) -> bytes | None:
        return self.saved.get(conversation_id)

    async def save_workspace(self, tenant_id: uuid.UUID, conversation_id: uuid.UUID, data: bytes) -> None:
        self.saved[conversation_id] = data


@dataclass
class Lab:
    sandbox: Measured
    gates: CodeGates
    tenant: uuid.UUID
    values: Any                                  # limits.toml
    jobs: int
    files: MemoryFiles = field(default_factory=MemoryFiles)

    @property
    def open_max(self) -> int:
        """Tam ölçekte kısıtın kendisi; küçük denemede iş sayısı + 1."""
        return self.values[Limit.SANDBOX_CONCURRENCY] if self.jobs >= FULL_JOBS else self.jobs + 1

    @property
    def active(self) -> int:
        full = self.values[Limit.SANDBOX_ACTIVE_PER_TENANT]
        return full if self.jobs >= FULL_JOBS else min(full, 2)

    def tools(self, conversation: uuid.UUID | None = None, *, cpu: int | None = None,
              wait_s: float | None = None) -> CodeTools:
        v = self.values
        limits = {"cpu_millis": cpu or v[Limit.SANDBOX_CPU_MILLIS], "memory_mb": v[Limit.SANDBOX_MEMORY_MB],
                  "pids": v[Limit.SANDBOX_PIDS], "disk_mb": v[Limit.SANDBOX_DISK_MB],
                  "exec_timeout_s": v[Limit.SANDBOX_EXEC_TIMEOUT_S], "ttl_s": v[Limit.SANDBOX_SESSION_TTL_S]}
        exec_s = limits["exec_timeout_s"]
        queue = CodeQueue(self.gates, self.tenant,
                          shares(self.active, v[Limit.SANDBOX_ACTIVE_TOTAL], wait_s or v[Limit.SANDBOX_QUEUE_WAIT_S],
                                 code_call_s(0, exec_s)), QueueNotice(emit=lambda _: None))
        workspace = WorkspaceFiles(self.files, self.gates.workspace, self.tenant, conversation,
                                   v[Limit.SANDBOX_WORKSPACE_MB] * 1024 * 1024) if conversation else None
        return CodeTools(self.sandbox, self.tenant, limits, self.open_max, _no_inputs, exec_s, (), workspace,
                         queue=queue, output_chars=v[Limit.CODE_OUTPUT_CHARS], keeps_files=conversation is not None)


async def _no_inputs() -> dict[str, bytes]:
    return {}


@asynccontextmanager
async def lab(tenant: uuid.UUID, jobs: int, run: str) -> AsyncGenerator[Lab]:
    settings, signer = get_agent_settings(), make_signer("sandbox-agent")
    if signer is None:
        raise SystemExit("kasa yok: iş belirteci imzalanamaz (make bao-bootstrap)")
    if not (settings.agent_redis_url and settings.sandbox_service_url and settings.sandbox_service_token):
        raise SystemExit("agent-service'te sandbox ya da Redis ayarı yok")
    redis = redis_from_url(settings.agent_redis_url)
    try:
        async with sandbox_http(settings) as client:             # canlı süreçteki istemciyle aynı ayar
            sandbox = Measured(client, settings.sandbox_service_url, settings.sandbox_service_token,
                               JobTokens(signer.sign_jwt, "sandbox-agent", "sandbox-service"),
                               timeout_s=settings.internal_http_timeout_s,
                               open_timeout_s=settings.sandbox_open_timeout_s)
            # Koşuya özgü ad alanı: canlı kurumların platform payını tutmaz
            gates = CodeGates(*(RedisGate(redis, space=f"gate:deneme-{run}-{name}")
                                for name in ("code", "total", "files")))
            yield Lab(sandbox, gates, tenant, load_defaults(settings.limits_file), jobs)
    finally:
        await redis.aclose()


async def once(tools: CodeTools, code: str, language: str = "python") -> str:
    """Tek kod çağrısı; hata metni `[hata] …` olarak döner."""
    try:
        return (await tools.run("run_code", {"code": code, "language": language}))[0]
    except CodeToolError as exc:
        return f"[hata] {exc}"


# --- 1. yük ----------------------------------------------------------------------------------------------------------

async def job(env: Lab, conversation: uuid.UUID, turn: int) -> tuple[float, list[str]]:
    started, tools, bad = time.monotonic(), env.tools(conversation), []
    try:
        first = await once(tools, COMPUTE.replace("TUR", f"tur{turn}"))
        wanted = f"onceki={'yok' if turn == 0 else f'tur{turn - 1}'}"
        if wanted not in first:
            bad.append(first[:120])
        for code in ("print(sum(i * i for i in range(2_000_000)))",
                     "import os; print(os.path.getsize('output/ozet.csv'))"):
            await asyncio.sleep(THINK_S)
            out = await once(tools, code)
            if out.startswith("[hata]"):
                bad.append(out[:120])
    finally:
        await tools.close()
    return time.monotonic() - started, bad


async def load(env: Lab, events: Events) -> None:
    print(f"\n# Yük: {env.jobs} iş × {ROUNDS} koşu (açık alan {env.open_max}, aynı anda çalışan {env.active})",
          flush=True)
    conversations = [uuid.uuid4() for _ in range(env.jobs)]
    for turn in range(ROUNDS):
        done = await asyncio.gather(*(job(env, c, turn) for c in conversations))
        bad = [b for _, problems in done for b in problems]
        expect(f"{turn + 1}. koşu: hatasız, dosyalar geri geldi", ok=not bad,
               detail=f"{len(bad)} hata" + (f": {bad[0]}" if bad else ""))
        opens, (counts, waited) = env.sandbox.take(), events.take()
        measured("  işin süresi", spread([s for s, _ in done]))
        measured("  sırada bekleme (çağrı başına)", spread(waited))
        for code, times in opens.items():
            measured(f"  açma isteği: {code}", f"{len(times)} kez; {spread(times)}")
        measured("  olaylar", dict(counts))
        failed = sum(len(t) for code, t in opens.items() if code not in ("açıldı", "sandbox_busy"))
        expect(f"{turn + 1}. koşu: kopan bağlantı yok (ReadError)", ok=not env.sandbox.broken,
               detail=dict(env.sandbox.broken))
        env.sandbox.broken.clear()
        # Not 6: silinen claim sayılmaz ama pod'u gidene kadar kotayı doldurur; sağlam açılış düşerse kotaya pay gerekir
        expect(f"{turn + 1}. koşu: sağlam açılış düşmedi", ok=failed == 0, detail=f"{failed} başarısız açılış")


async def save_together(env: Lab, events: Events, size: int = SAVE_BYTES) -> None:
    """Aynı kurumun işleri birlikte biter: aktarım yeri kurum başına sınırlı, yine de kayıt düşmemeli."""
    print(f"\n# Birlikte kaydetme: {env.jobs} iş aynı anda biter, sıkışmayan {size / 1024:.0f} KB dosya", flush=True)
    ids = [uuid.uuid4() for _ in range(env.jobs)]
    write = f"import os; open('veri.bin', 'wb').write(os.urandom({size})); print('yazildi')"
    first = [env.tools(c) for c in ids]
    try:
        outs = await asyncio.gather(*(once(t, write) for t in first))
        events.take()
    finally:
        await asyncio.gather(*(t.close() for t in first))
    saved = sorted(events.saved)
    problems = dict(events.take()[0])
    expect("hepsi yazdı ve kaydetti", ok=all("yazildi" in o for o in outs) and len(saved) == len(ids),
           detail=f"{len(saved)}/{len(ids)} kayıt {problems or ''}")
    measured("  kaydetme süresi", spread(saved))
    again = [env.tools(c) for c in ids]
    try:
        outs = await asyncio.gather(*(once(t, "import os; print('boy=%d' % os.path.getsize('veri.bin'))")
                                      for t in again))
    finally:
        await asyncio.gather(*(t.close() for t in again))
    back, saved = sum(f"boy={size}" in o for o in outs), sorted(events.saved)
    expect("sonraki mesajda dosyalar geri geldi", ok=back == len(ids), detail=f"{back}/{len(ids)}")
    expect("ikinci kez de hepsi kaydetti", ok=len(saved) == len(ids),
           detail=f"{len(saved)}/{len(ids)} kayıt; {spread(saved)}")
    env.sandbox.take()
    events.take()


# --- 2. yalıtım -------------------------------------------------------------------------------------------------------

async def isolation(env: Lab, events: Events) -> None:
    print("\n# Yalıtım ve komuttan sonra kalan süreç", flush=True)
    conversation = uuid.uuid4()
    first, other = env.tools(conversation), env.tools(uuid.uuid4())
    try:
        started = time.monotonic()
        out = await once(first, "echo gizli > /workspace/gizli.txt; echo gizli > /tmp/gizli.txt\n"
                                f"nohup sleep {MARK} >/dev/null 2>&1 &\necho basladi", "bash")
        expect("arka plan süreci başlatan komut döndü", ok="basladi" in out,
               detail=f"{time.monotonic() - started:.1f} sn" if "basladi" in out else out)
        out = await once(first, PROCESSES + "print('surec=%d' % n)")
        measured("komut bittikten sonra arka plan süreci", "sürüyor" if "surec=1" in out else out.replace("\n", " "))
        out = await once(other, LOOK)
        expect("eşzamanlı ikinci oturum hiçbirini görmüyor", ok=CLEAN in out, detail=out.replace("\n", " "))
    finally:
        await first.close()
        await other.close()
    again, fresh = env.tools(conversation), env.tools(uuid.uuid4())
    try:
        out = await once(again, LOOK)
        expect("aynı sohbet: dosya geldi, süreç ve /tmp yok", ok="surec=0 is=True tmp=False" in out,
               detail=out.replace("\n", " "))
        out = await once(fresh, LOOK)
        expect("sonraki oturum hiçbirini görmüyor", ok=CLEAN in out, detail=out.replace("\n", " "))
    finally:
        await again.close()
        await fresh.close()
    env.sandbox.take()
    events.take()


# --- 3. sınıra yakınken toplu istek -----------------------------------------------------------------------------------

async def burst(env: Lab, events: Events) -> None:
    """Sayıp açmak arasında başkası da açabilir: fazlası pod kotasına takılıp ~54 sn sonra düşmez, sıraya döner."""
    free = min(BURST_FREE, env.open_max - 1)
    print(f"\n# Sınıra yakınken: {env.open_max - free}/{env.open_max} alan açıkken birden {BURST} iş", flush=True)
    held = [env.tools() for _ in range(env.open_max - free)]

    async def short() -> str:
        tools = env.tools()
        try:
            out = await once(tools, "print('acik')")
            await asyncio.sleep(THINK_S)
            return out
        finally:
            await tools.close()

    try:
        outs = await asyncio.gather(*(once(t, "print('acik')") for t in held))
        expect("boşta duran alanlar açıldı", ok=all("acik" in o for o in outs), detail=len(outs))
        env.sandbox.take()
        events.take()
        for turn in range(BURST_ROUNDS):
            started = time.monotonic()
            outs = await asyncio.gather(*(short() for _ in range(BURST)))
            took, opens = time.monotonic() - started, env.sandbox.take()
            bad = [o for o in outs if "acik" not in o]
            refused = opens.pop("sandbox_busy", [])
            failed = sum(len(times) for code, times in opens.items() if code != "açıldı")
            expect(f"{turn + 1}. tur: hepsi bitti, düşen açılış yok", ok=not bad and not failed,
                   detail=f"{took:.0f} sn; {failed} düşen açılış" + (f"; {bad[0][:80]}" if bad else ""))
            expect(f"{turn + 1}. tur: fazlası hızla sıraya döndü", ok=max(refused, default=0.0) <= BURST_REFUSE_S,
                   detail=f"{len(refused)} 'sınır dolu'; {spread(refused)}")
            measured("  açma isteği: açıldı", spread(opens.get("açıldı", [])))
    finally:
        await asyncio.gather(*(t.close() for t in held))
    events.take()


# --- 4. çökme ---------------------------------------------------------------------------------------------------------

async def _hold(tenant: uuid.UUID, jobs: int, run: str, line: socket.socket) -> None:
    """Çocuk süreç: bütün alanları açar, işaretle birlikte çalışma yerlerini de doldurur, öldürülmeyi bekler."""
    async with lab(tenant, jobs, run) as env:
        held = [env.tools() for _ in range(env.open_max)]
        outs = await asyncio.gather(*(once(t, "print('acik')") for t in held))
        opened = sum("acik" in o for o in outs)
        line.sendall(f"{opened} {len(env.sandbox.opens.get('sandbox_busy', []))}\n".encode())
        await asyncio.to_thread(line.recv, 16)
        running = [asyncio.create_task(once(t, "import time; time.sleep(55)")) for t in held[:env.active]]
        await asyncio.sleep(3)
        line.sendall(b"calisiyor\n")
        await asyncio.gather(*running)
        await asyncio.sleep(600)


def fork_holder(tenant: uuid.UUID, jobs: int, run: str) -> tuple[int, socket.socket]:
    mine, theirs = socket.socketpair()
    sys.stdout.flush()
    pid = os.fork()
    if pid == 0:
        try:
            mine.close()
            asyncio.run(_hold(tenant, jobs, run, theirs))
        finally:
            os._exit(1)
    theirs.close()
    mine.settimeout(FILL_TIMEOUT_S)
    return pid, mine


async def waiters(env: Lab, events: Events) -> None:
    """Not 8: alanlar doluyken bekleyen her çağrı kümeden listeyi yoklar."""
    started = time.monotonic()
    blocked = [env.tools(wait_s=WAITERS_WAIT_S) for _ in range(env.jobs)]
    outs = await asyncio.gather(*(once(t, "print(1)") for t in blocked))
    took = time.monotonic() - started
    await asyncio.gather(*(t.close() for t in blocked))
    expect("alanlar doluyken bekleyen 'sınır dolu' alır", ok=all("Eşzamanlı sandbox sınırı dolu" in o for o in outs),
           detail=Counter(o[:70] for o in outs).most_common(1)[0])
    polls = env.sandbox.take().get("sandbox_busy", [])
    measured(f"{env.jobs} bekleyenin yoklaması", f"{len(polls)} istek / {took:.0f} sn; {spread(polls)}")
    measured("  olaylar", dict(events.take()[0]))


async def recovery(env: Lab, killed_at: float) -> None:
    tools = env.tools()
    try:
        out = await once(tools, "print('calisti')")
        took = time.monotonic() - killed_at
        expect(f"çökmeden sonra yeni mesaj ≤ {RECOVER_S:.0f} sn", ok="calisti" in out and took <= RECOVER_S,
               detail=f"{took:.0f} sn; {out.splitlines()[-1]}")
    finally:
        await tools.close()
    measured("  açma istekleri", {code: len(times) for code, times in env.sandbox.take().items()})


def crash(tenant: uuid.UUID, jobs: int, run: str, events: Events) -> None:
    print("\n# Çökme: bütün alanlar ve çalışma yerleri doluyken süreç SIGKILL ile ölür", flush=True)
    pid, line = fork_holder(tenant, jobs, run)
    alive = True
    try:
        with line, line.makefile("r") as answers:
            opened, busy = (answers.readline().split() + ["0", "0"])[:2]
            wanted = jobs + 1 if jobs < FULL_JOBS else load_defaults(get_agent_settings().limits_file)[
                Limit.SANDBOX_CONCURRENCY]
            # Önceki bölümün alanı kalsaydı biri sınıra takılırdı: burada 0 yoklama = yükten açık alan kalmadı
            expect("bütün alanlar açıldı, önceki yükten kalan yok", ok=int(opened) == wanted and busy == "0",
                   detail=f"{opened}/{wanted} açık, {busy} kez sınıra takıldı")
            in_lab(tenant, jobs, run, lambda env: waiters(env, events))
            line.sendall(b"komut\n")
            if "calisiyor" not in answers.readline():
                expect("çalışma yerleri doldu", ok=False)
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        alive = False
        killed_at = time.monotonic()
        in_lab(tenant, jobs, run, lambda env: recovery(env, killed_at))
    finally:
        if alive:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
    events.take()


# --- 5. bozuk açılış --------------------------------------------------------------------------------------------------

async def broken(env: Lab, events: Events) -> None:
    print("\n# Bozuk açılış: pod hiç kurulamıyor", flush=True)
    tools, wanted = env.tools(cpu=BROKEN_CPU), f"[hata] {unavailable().message}"
    try:
        for attempt in (1, 2):
            started = time.monotonic()
            out = await once(tools, "print(1)")
            took = time.monotonic() - started
            expect(f"{attempt}. açılış: 'ulaşılamadı', süresinde", ok=out == wanted and took <= BROKEN_OPEN_MAX_S,
                   detail=f"{took:.0f} sn; {out}")
        started = time.monotonic()
        out = await once(tools, "print(1)")
        took = time.monotonic() - started
        expect("3. çağrı: yeniden denenmeden aynı ileti", ok=out == wanted and took <= FAST_S,
               detail=f"{took:.1f} sn; {out}")
    finally:
        await tools.close()
    measured("  olaylar", dict(events.take()[0]))


def in_lab(tenant: uuid.UUID, jobs: int, run: str, work) -> None:
    async def go() -> None:
        async with lab(tenant, jobs, run) as env:
            pending: Coroutine[Any, Any, None] = work(env)
            await pending
    asyncio.run(go())


def main(argv: list[str]) -> int:
    tenant, jobs, run = uuid.UUID(argv[1]), int(argv[2]), uuid.uuid4().hex[:8]
    events, log = Events(), logging.getLogger("hisar.agent")
    log.setLevel(logging.INFO)
    log.addHandler(events)
    log.propagate = False
    in_lab(tenant, jobs, run, lambda env: load(env, events))
    in_lab(tenant, jobs, run, lambda env: save_together(env, events))
    in_lab(tenant, jobs, run, lambda env: isolation(env, events))
    in_lab(tenant, jobs, run, lambda env: burst(env, events))
    crash(tenant, jobs, run, events)
    in_lab(tenant, jobs, run, lambda env: broken(env, events))
    print(f"\n{sum(results)}/{len(results)} beklenen sonuç (kurum {tenant})", flush=True)
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
