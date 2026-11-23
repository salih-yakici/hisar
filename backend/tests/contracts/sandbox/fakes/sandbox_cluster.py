"""sandbox sözleşme sahtesi: `FakeSandboxCluster` (paket: `tests/contracts/sandbox/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.sandbox.domain.spec import WORKSPACE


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
