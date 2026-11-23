"""İş akışı eşlemesi bağlamada eksiksiz (ADR-096, DZ4 adım 9 c): üretici istemci iş akışı adını sahibin
`WORKFLOW_CLASSES`'ıyla DBOS sınıfına ve örneğine çözer; eşlemede olmayan ad `LookupError` verir (son savunma).

Her süreç için giriş noktasının içe aktarım kapanışı (AST) taranır: `Job(...)` ve `Subscription(...)` çağrılarındaki
iş akışı adları o sürecin `make_client(instances=)` eşlemesinde olmalı. Her eşleme girdisi bir `@DBOS.dbos_class`
sınıfının iş akışına karşılık gelir (DBOS kayıt defteri yalnızca testte okunur).
"""
from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest
from dbos._dbos import _get_or_create_dbos_registry
from dbos._registrations import get_func_info

BACKEND = Path(__file__).resolve().parents[1]
ROOTS = ("apps", "modules", "hisar_core")
# süreç → (giriş noktaları, eşlemenin tanımlandığı modül)
PROCESSES = {
    "portal-api": (("apps/portal_api/main.py",), "apps.portal_api.wiring.jobs"),
    "agent-service": (("apps/agent_service/main.py", "apps/agent_service/runs_worker.py"),
                      "apps.agent_service.dependencies"),
    "ingest-worker": (("apps/ingest_worker/main.py",), "apps.ingest_worker.dependencies"),
    "rag-service": (("apps/rag_service/main.py",), "apps.rag_service.dependencies"),
    "voice-service": (("apps/voice_service/main.py", "apps/voice_service/worker.py"),
                      "apps.voice_service.dependencies"),
    "ops-api": (("apps/ops_api/main.py", "apps/ops_api/cli.py"), "apps.ops_api.dependencies"),
}
WORKFLOW_ARG = {"Job": (2, "workflow"), "Subscription": (3, "workflow")}


def _module_file(name: str) -> Path | None:
    if not name.startswith(ROOTS):
        return None
    base = BACKEND / name.replace(".", "/")
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _module_name(path: Path) -> str:
    rel = path.relative_to(BACKEND).with_suffix("")
    return ".".join(rel.parts[:-1] if rel.name == "__init__" else rel.parts)


def _imports(path: Path) -> set[Path]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        for name in names:
            parts = name.split(".")
            for i in range(len(parts), 0, -1):          # paketin __init__'i de kapanışta
                if (f := _module_file(".".join(parts[:i]))) is not None:
                    found.add(f)
    return found


def closure(entries: tuple[str, ...]) -> set[Path]:
    todo, seen = [BACKEND / e for e in entries], set()
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.add(f)
            todo.extend(_imports(f) - seen)
    return seen


def enqueued(files: set[Path]) -> dict[str, str]:
    """Kapanıştaki `Job` / `Subscription` çağrılarının iş akışı adları → çağrının yeri. Ad sabit referansıdır (S2);
    değeri dosyanın modülünden okunur. Değişkenden gelen ad (ör. `JobEvents`'in `s.workflow`'u) aboneliklerden gelir."""
    out: dict[str, str] = {}
    for f in files:
        module = None
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in WORKFLOW_ARG):
                continue
            pos, kw = WORKFLOW_ARG[node.func.id]
            arg = node.args[pos] if len(node.args) > pos else next(
                (k.value for k in node.keywords if k.arg == kw), None)
            if not isinstance(arg, ast.Name):
                continue
            module = module or importlib.import_module(_module_name(f))
            out[getattr(module, arg.id)] = f"{f.relative_to(BACKEND)}:{node.lineno}"
    return out


@pytest.mark.parametrize("process", sorted(PROCESSES))
def test_every_workflow_a_process_can_enqueue_is_mapped(process):
    entries, mapping_module = PROCESSES[process]
    names = enqueued(closure(entries))
    assert names, f"{process}: kuyruğa koyan çağrı bulunamadı (tarama bozuk)"
    mapping = importlib.import_module(mapping_module).WORKFLOW_CLASSES
    missing = {n: where for n, where in names.items() if n not in mapping}
    assert not missing, f"{process}: eşlemede olmayan iş akışı (LookupError verir): {missing}"


def test_every_mapping_entry_is_a_workflow_of_a_dbos_class():
    for package in ("connections", "conversations", "evaluation", "harness", "knowledge", "platform", "studio",
                    "voice"):
        for f in sorted((BACKEND / "modules" / package / "workflows").glob("*.py")):
            importlib.import_module(_module_name(f))
    registry = _get_or_create_dbos_registry()
    for process, (_, mapping_module) in PROCESSES.items():
        for workflow, class_name in importlib.import_module(mapping_module).WORKFLOW_CLASSES.items():
            fn = registry.workflow_info_map.get(workflow)
            assert fn is not None, f"{process}: {workflow} kayıtlı iş akışı değil"
            info = get_func_info(fn)
            assert info is not None and info.class_info is not None, f"{process}: {workflow} sınıfsız"
            assert info.class_info.registered_name == class_name, (process, workflow)
            assert class_name in registry.class_info_map, (process, class_name)
