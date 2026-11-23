"""sandbox sözleşmesinin sahteleri (ANAYASA §9): bellek içi, gerçek uygulamanın (Postgres, nesne deposu, sandbox-service)
anlamıyla aynı."""
from __future__ import annotations

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.sandbox.contract import (
    DomainError,
    ExecOutcome,
    SandboxDomain,
    SandboxSession,
    WorkspaceSpec,
    clean_pattern,
)
from modules.sandbox.domain.k8s import BROWSER_MIN
from modules.sandbox.domain.spec import WORKSPACE, PathError, workspace_path


class FakeSandboxPolicy:
    """`SandboxPolicy`: kurumun izin listesi, kararlı sırayla; kayıt yoksa boş; açık kipte `*` + `!` engeller."""

    def __init__(self) -> None:
        self.domains: dict[UUID, set[str]] = {}
        self.blocked: dict[UUID, set[str]] = {}
        self.open: set[UUID] = set()                            # IE: açık kipteki kurumlar

    async def list(self, tenant_id: UUID) -> tuple[str, ...]:
        if tenant_id in self.open:
            return ("*", *("!" + d for d in sorted(self.blocked.get(tenant_id, ()))))
        return tuple(sorted(self.domains.get(tenant_id, ())))


class FakeDomainStore:
    """`DomainStore` (modules/sandbox/ports.py): bellek içi; tekillik kurum içinde, denetim kaydı `audit`'te."""

    def __init__(self) -> None:
        self.rows: dict[UUID, tuple[UUID, SandboxDomain]] = {}
        self.audit: list[tuple[UUID, str, str]] = []           # (kurum, eylem, alan adı)
        self.modes: dict[UUID, str] = {}

    async def list(self, tenant_id):
        return sorted((d for t, d in self.rows.values() if t == tenant_id), key=lambda d: (d.kind, d.domain))

    async def add(self, tenant_id, domain, note, actor, kind="allow"):
        if any(t == tenant_id and d.domain == domain and d.kind == kind for t, d in self.rows.values()):
            raise AppError("sandbox_domain_exists", 409, "Bu alan adı listede zaten var")
        row = SandboxDomain(uuid4(), domain, note, actor, datetime.now(UTC), kind)
        self.rows[row.id] = (tenant_id, row)
        self.audit.append((tenant_id, "sandbox_domain.added", domain))
        return row

    async def add_many(self, tenant_id, domains, note, actor, kind="allow"):
        added = []
        for domain in domains:
            try:
                added.append(await self.add(tenant_id, domain, note, actor, kind))
            except AppError:
                continue
        return added

    async def delete(self, tenant_id, domain_id, actor):
        entry = self.rows.get(domain_id)
        if entry is None or entry[0] != tenant_id:
            return None
        del self.rows[domain_id]
        self.audit.append((tenant_id, "sandbox_domain.removed", entry[1].domain))
        return entry[1].domain

    async def mode(self, tenant_id):
        return self.modes.get(tenant_id, "allowlist")

    async def set_mode(self, tenant_id, mode, actor):
        before = self.modes.get(tenant_id, "allowlist")
        self.modes[tenant_id] = mode
        if before != mode:
            self.audit.append((tenant_id, "sandbox.internet_mode_changed", f"{before}->{mode}"))
        return before


class FakeSandboxFiles:
    """`SandboxFiles` (gerçeği `S3SandboxFiles`, tek kova): ham ek ve üretilen dosya aynı anahtar uzayında; olmayan
    anahtar okununca None, silinince sessiz. `raw` ve `generated` aynı sözlüğün iki adı (testler okunaklı yazsın).
    `down`: depo erişilemez — yazma / okuma `storage_unavailable` (502), silme yine sessiz."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.raw = self.generated = self.objects
        self.deleted: list[str] = []
        self.down = False

    def _check(self) -> None:
        if self.down:
            raise AppError("storage_unavailable", 502, "Depolama hatası: sahte")

    async def put_raw(self, key, data, content_type):
        self._check()
        self.objects[key] = data

    async def delete_raw(self, key):
        if self.down:
            return
        self.deleted.append(key)
        self.objects.pop(key, None)

    async def read_generated(self, key):
        self._check()
        return self.objects.get(key)


class FakeSandboxCluster:
    """`SandboxCluster` (modules/sandbox/ports.py; gerçeği `K8sSandboxCluster`): claim kurumun alanında (namespace),
    başka alandan bulunmaz ve silinemez; dosyalar oturumun; askıdaki claim de sayılır (kota claim'i sayar). `result`
    sıradan komutun çıktısı; `stat` / `find` / `du` oturumun dosyalarından (`usage_kb` verilirse `du` onu döner).
    Ayrıca sandbox-service'in süreç içi sözleşme testinde (`test_sandboxes.py`) küme yerine geçer."""

    def __init__(self, active: int = 0) -> None:
        self.ensured: list = []
        self.claims: dict[str, tuple[str, str]] = {}                 # ad → (alan, havuz)
        self.states: dict[str, tuple[str, dict[str, str]]] = {}
        self.files: dict[str, dict[str, bytes]] = {}                 # ad → göreli yol → içerik
        self.notes: dict[str, dict[str, str]] = {}
        self.active_n, self.commands = active, []
        self.result = (0, "tamam\n", "", False)
        self.usage_kb: int | None = None
        self.full = False
        self.env: dict[str, str] | None = None
        self.ttl: int | None = None

    def _mine(self, namespace: str, name: str) -> bool:
        return self.claims.get(name, (None,))[0] == namespace

    def _check(self, namespace: str, name: str) -> None:
        if not self._mine(namespace, name):
            raise AppError("sandbox_session_not_found", 404, "yok")

    async def ensure(self, namespace, objects, keep):
        self.ensured.append((namespace, [o["kind"] for o in objects], keep))

    async def active(self, namespace):
        return self.active_n + sum(1 for ns, _ in self.claims.values() if ns == namespace)

    async def claim(self, namespace, pool, name, ttl_s, labels, env=None):
        if self.full:
            raise AppError("sandbox_busy", 429, "kota")
        self.claims[name] = (namespace, pool)
        self.states[name] = ("Running", labels)
        self.files.setdefault(name, {})
        self.env, self.ttl = env, ttl_s

    async def run(self, namespace, name, command, timeout_s):
        self._check(namespace, name)
        self.commands.append(command)
        files = self.files[name]
        if command.startswith("stat "):
            path = command.split()[-1].removeprefix(WORKSPACE + "/")
            return (0, f"{len(files[path])}\n", "", False) if path in files else (1, "", "yok", False)
        if command.startswith("find "):
            base = command.split()[1][len(WORKSPACE):].strip("/")
            found = []
            for path, data in files.items():
                rel = path if not base else path[len(base) + 1:] if path.startswith(base + "/") else None
                if rel and "/.hisar/" not in "/" + path and rel.count("/") < 4:  # find -maxdepth 4
                    found.append(f"{len(data)}\t{rel}\n")
            return 0, "".join(found), "", False
        if command.startswith("du "):
            kb = self.usage_kb if self.usage_kb is not None else -(-sum(map(len, files.values())) // 1024)
            return 0, f"{kb}\t{WORKSPACE}\n", "", False
        return self.result

    async def write(self, namespace, name, path, data):
        self._check(namespace, name)
        self.files[name][path] = data

    async def read(self, namespace, name, path):
        self._check(namespace, name)
        return self.files[name].get(path)

    async def release(self, namespace, name):
        if self._mine(namespace, name):
            for d in (self.claims, self.states, self.files, self.notes):
                d.pop(name, None)

    async def annotations(self, namespace, name):
        return dict(self.notes.get(name, {})) if self._mine(namespace, name) else {}

    async def annotate(self, namespace, name, values):
        if self._mine(namespace, name):
            self.notes.setdefault(name, {}).update(values)

    async def renew(self, namespace, name, ttl_s):
        if self._mine(namespace, name):
            self.ttl = ttl_s

    async def pod_ip(self, namespace, name):
        self._check(namespace, name)
        return "10.42.0.7"

    async def state(self, namespace, name):
        return self.states.get(name) if self._mine(namespace, name) else None

    async def suspend(self, namespace, name, ttl_s):
        if self._mine(namespace, name):
            self.states[name] = ("Suspended", self.states[name][1])
            self.suspended = ttl_s

    async def resume(self, namespace, name, ttl_s, env):
        self._check(namespace, name)
        self.states[name] = ("Running", self.states[name][1])
        self.resumed = (ttl_s, env)


@dataclass
class OpenCall:
    """`FakeSandboxes.open` kaydı (gözlem): açılan oturumun kimliğiyle."""
    tenant_id: UUID
    limits: dict[str, int]
    concurrency: int
    domains: tuple[str, ...]
    workspace: WorkspaceSpec | None
    browser: bool
    key: str | None
    id: str


@dataclass
class _Box:
    files: dict[str, bytes]
    state: str = "Running"
    max_mb: int = 0


_KEY = re.compile(r"^[0-9a-f]{24}$")
_GONE = ("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")


class FakeSandboxes:
    """`Sandboxes` (gerçeği `HttpSandboxes` → sandbox-service → `AgentSandboxSessions`): oturum kurumun, başka kurumdan
    bulunmaz ve kapatılamaz; kimlik gerçeğin biçiminde (`s-` geçici, `w-<konuşma>` kalıcı alan, `b-<anahtar>`
    konuşmaya bağlı tarayıcı); eşzamanlılık kurumun açık (askıdakiler dahil) oturumlarını sayar; kalıcı alan kapanışta
    sınırın altındaysa askıya alınır, sürdürülür; açık tarayıcı aynı anahtarla sürer (`resumed`); dosyalar /workspace
    altında göreli yolla, oturumun. Komutun sonucu `result` ya da `script(oturumun dosyaları, argv)`.

    Gözlem: `opened` (`OpenCall`), `closed`, `execs` (argv, zaman aşımı), `written` (bütün oturumlara yazılanlar;
    oturum kapanınca da kalır). `workspace_full`: kurumun alan sayısı dolu (oturum geçici açılır)."""

    isolation = "runc-dev"

    def __init__(self, *, network: bool = True, browser: bool = True, max_file: int = 25 * 1024 * 1024,
                 script: Callable[[dict[str, bytes], list[str]], ExecOutcome] | None = None) -> None:
        self.network, self.browser, self.max_file, self.script = network, browser, max_file, script
        self.boxes: dict[tuple[UUID, str], _Box] = {}
        self.opened: list[OpenCall] = []
        self.closed: list[str] = []
        self.execs: list[tuple[list[str], int | None]] = []
        self.written: dict[str, bytes] = {}
        self.result = ExecOutcome(0, "", "", 1, False, False)
        self.workspace_full = False

    async def open(self, tenant_id, limits, concurrency, domains=(), workspace=None, browser=False, key=None):
        try:
            patterns = [clean_pattern(d) for d in domains]
        except DomainError as exc:
            raise AppError("validation_error", 422, str(exc)) from None
        if browser and key is not None and not _KEY.match(key):
            raise AppError("validation_error", 422, "Anahtar geçersiz")
        key = key if browser else None
        if sum(1 for t, _ in self.boxes if t == tenant_id) >= max(1, concurrency):
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")
        network = bool(patterns) and self.network
        if browser and not (network and self.browser):
            raise AppError("browser_unavailable", 409, "Tarayıcı açılamadı")
        if browser and (limits.get("cpu_millis", 0) < BROWSER_MIN[0] or limits.get("memory_mb", 0) < BROWSER_MIN[1]):
            raise AppError("browser_unavailable", 409, "Tarayıcı için kurumun sandbox sınırı küçük")
        session = None
        if workspace is not None and not browser:
            session = self._workspace(tenant_id, workspace)
        if browser and key:
            name = "b-" + key
            box = self.boxes.get((tenant_id, name))
            if box is not None and box.state == "Running":
                session = SandboxSession(name, self.isolation, resumed=True)
            else:
                self.boxes[(tenant_id, name)] = _Box({})
                session = SandboxSession(name, self.isolation)
        if session is None:
            name = "s-" + secrets.token_hex(12)
            self.boxes[(tenant_id, name)] = _Box({})
            session = SandboxSession(name, self.isolation)
        self.opened.append(OpenCall(tenant_id, dict(limits), concurrency, tuple(domains), workspace, browser, key,
                                    session.id))
        return session

    def _workspace(self, tenant_id: UUID, ws: WorkspaceSpec) -> SandboxSession | None:
        name = "w-" + ws.id.hex
        box = self.boxes.get((tenant_id, name))
        if box is None:
            if self.workspace_full:
                return None
            self.boxes[(tenant_id, name)] = _Box({}, max_mb=ws.max_mb)
        elif box.state == "Suspended":
            box.state = "Running"
        else:
            raise AppError("sandbox_busy", 429, "Bu konuşmanın çalışma alanı başka bir çalıştırmada açık")
        return SandboxSession(name, self.isolation, persistent=True)

    def _box(self, tenant_id: UUID, session_id: str) -> _Box:
        box = self.boxes.get((tenant_id, session_id))
        if box is None:
            raise AppError(*_GONE)
        return box

    async def browser_endpoint(self, tenant_id, session_id):
        from hisar_core.job_token import JOB_TOKEN_HEADER
        from modules.sandbox.adapters.http_sandboxes import TOKEN_HEADER
        return (f"http://sandbox-service/v1/sessions/{session_id}/mcp?tenant_id={tenant_id}",
                {TOKEN_HEADER: "servis", JOB_TOKEN_HEADER: f"is-{tenant_id}"})

    async def exec(self, tenant_id, session_id, argv, timeout_s=None):
        box = self._box(tenant_id, session_id)
        self.execs.append((list(argv), timeout_s))
        return self.script(box.files, list(argv)) if self.script else self.result

    async def put_files(self, tenant_id, session_id, files):
        if not files:
            return
        box = self._box(tenant_id, session_id)
        for path, data in files.items():
            if len(data) > self.max_file:
                raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
            rel = _relative(path)
            box.files[rel] = self.written[rel] = data

    async def get_file(self, tenant_id, session_id, path):
        box = self._box(tenant_id, session_id)
        data = box.files.get(_relative(path))
        if data is not None and len(data) > self.max_file:
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        return data

    async def list_files(self, tenant_id, session_id, path):
        box = self._box(tenant_id, session_id)
        rel_base = _relative(path or ".")
        base = "" if rel_base == "." else rel_base
        found = []
        for p, data in box.files.items():
            rel = p if not base else p[len(base) + 1:] if p.startswith(base + "/") else None
            if rel and "/.hisar/" not in "/" + p and rel.count("/") < 4:  # gerçeğin find -maxdepth 4
                found.append((p, len(data)))
        return found[:500]

    async def close(self, tenant_id, session_id):
        self.closed.append(session_id)
        box = self.boxes.get((tenant_id, session_id))
        if box is None:
            return
        used_kb = -(-sum(map(len, box.files.values())) // 1024)
        if session_id.startswith("w-") and used_kb <= box.max_mb * 1024:
            box.state = "Suspended"                                   # disk kalır
        else:
            del self.boxes[(tenant_id, session_id)]


def _relative(path: str) -> str:
    try:
        full = workspace_path(path)
    except PathError as exc:
        raise AppError("validation_error", 422, str(exc)) from None
    return full[len(WORKSPACE):].lstrip("/") or "."
