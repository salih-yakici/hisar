"""sandbox sözleşme sahtesi: `FakeSandboxes` (paket: `tests/contracts/sandbox/fakes/__init__.py`)."""
from __future__ import annotations

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from modules.sandbox.contract import (
    DomainError,
    ExecOutcome,
    SandboxSession,
    WorkspaceSpec,
    clean_pattern,
)
from modules.sandbox.domain.k8s import BROWSER_MIN
from modules.sandbox.domain.spec import WORKSPACE, PathError, workspace_path
from tests.contracts.sandbox.fakes.archive import pack_files, unpack_into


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
    oturum kapanınca da kalır), `renewed`. `workspace_full`: kurumun alan sayısı dolu (oturum geçici açılır)."""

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
        self.renewed: list[str] = []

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
        if browser and not (self.network and self.browser):
            raise AppError("browser_disabled", 503, "Tarayıcı bu kurulumda kapalı")
        if browser and not network:
            raise AppError("browser_not_configured", 409, "Tarayıcı açılamadı")
        if browser and (limits.get("cpu_millis", 0) < BROWSER_MIN[0] or limits.get("memory_mb", 0) < BROWSER_MIN[1]):
            raise AppError("browser_not_configured", 409, "Tarayıcı için kurumun sandbox sınırı küçük")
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
        from hisar_core.service_token import SERVICE_TOKEN_HEADER as TOKEN_HEADER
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

    async def renew(self, tenant_id, session_id):
        if not session_id.startswith("s-"):
            raise AppError(*_GONE)
        self._box(tenant_id, session_id)
        self.renewed.append(session_id)

    async def pack(self, tenant_id, session_id, max_bytes):
        data = pack_files(self._box(tenant_id, session_id).files)
        if len(data) > min(max_bytes, self.max_file):
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        return data

    async def unpack(self, tenant_id, session_id, data):
        box = self._box(tenant_id, session_id)
        if len(data) > self.max_file:
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        if not unpack_into(box.files, data):
            raise AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)")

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
