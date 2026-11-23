"""Sistem logları standardı (ANAYASA §4.3) — AST ile denetim. Kapsam: backend/ ve evals/.

1. Olay adı sabit bir dizedir: `alan.olay` (küçük harf, nokta ayrımlı). Değişken değerler `extra=` alanında.
2. Logger adı sabit `hisar.<alan>` dizesidir; `getLogger(__name__)` yazılmaz (ADR-097). Yapılandırma dosyası
   (`hisar_core/log.py`) bağımlılık logger'larını adıyla ayarlar; argümansız çağrı kök logger'dır.
5. Hata ele alınır: `except Exception` / `BaseException` bloğu ya yeniden yükseltir ya da `exc_info` ile loglar;
   `contextlib.suppress(Exception | BaseException)` sessiz yutmadır, yazılmaz (dar tür: ör. `OSError`; DZ3 A5).
6. İçerik loglanmaz: `extra=` anahtarları içerik taşıyan adlardan olamaz (§7.7).
9. `print` yalnızca CLI dosyalarında.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
EVALS = BACKEND.parent / "evals"
EVENT = re.compile(r"^[a-z_]+(\.[a-z_]+)+$")
LOGGER_NAME = re.compile(r"^hisar(\.[a-z_]+)+$")
LOGGER_CONFIG = "hisar_core/log.py"
LEVELS = {"debug", "info", "warning", "error", "exception", "critical"}
CONTENT_KEYS = {"content", "prompt", "text", "body", "answer", "messages", "message_text", "query", "question",
                "arguments", "args", "output", "result", "response", "document", "chunk", "snippet", "instructions"}
CLI_FILES = {"modules/inference/adapters/gpu_compose.py", "apps/ops_api/cli.py", "apps/ops_api/commands/limits.py", "apps/ops_api/commands/realms.py", "apps/ops_api/commands/jobs.py", "scripts/db_roles.py", "apps/portal_api/cli.py", "scripts/load_jobs.py", "scripts/marketplace_keys.py",
             "scripts/load_documents.py"}
CLI_PATTERN = re.compile(r"^evals/.+/run_\w+\.py$")       # ölçüm betikleri: raporu stdout'a yazan CLI


def _sources() -> list[tuple[str, ast.Module]]:
    out = []
    for root, prefix in ((BACKEND, ""), (EVALS, "evals/")):
        for f in sorted(root.rglob("*.py")):
            if ".venv" in f.parts or "migrations" in f.parts or "tests" in f.relative_to(root).parts[:1]:
                continue
            out.append((prefix + str(f.relative_to(root)), ast.parse(f.read_text(encoding="utf-8"))))
    return out


SOURCES = _sources()


def _loggers(tree: ast.Module) -> set[str]:
    """`x = logging.getLogger(...)` ile bağlanmış adlar (modül ya da sınıf düzeyinde)."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            func = node.value.func
            if isinstance(func, ast.Attribute) and func.attr == "getLogger":
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return names


def _log_calls(tree: ast.Module) -> list[ast.Call]:
    loggers = _loggers(tree)
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in LEVELS and isinstance(n.func.value, ast.Name) and n.func.value.id in loggers]


def _logs_with_exc_info(call: ast.Call) -> bool:
    if call.func.attr == "exception":
        return True
    return any(k.arg == "exc_info" and not (isinstance(k.value, ast.Constant) and not k.value.value)
               for k in call.keywords)


def _broad(handler: ast.ExceptHandler) -> bool:
    names = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return handler.type is None or any(isinstance(n, ast.Name) and n.id in {"Exception", "BaseException"}
                                        for n in names)


def test_broad_except_reraises_or_logs_with_exc_info():
    bad = []
    for path, tree in SOURCES:
        calls = {id(c) for c in _log_calls(tree) if _logs_with_exc_info(c)}
        for h in (n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and _broad(n)):
            inner = list(ast.walk(ast.Module(body=h.body, type_ignores=[])))
            if not any(isinstance(n, ast.Raise) or id(n) in calls for n in inner):
                bad.append(f"{path}:{h.lineno}")
    assert bad == [], "hata ya yeniden yükseltilir ya da exc_info ile loglanır (ANAYASA §4.3 m5)"


def _broad_suppressions(tree: ast.Module) -> list[int]:
    """`suppress(Exception)` / `contextlib.suppress(BaseException, …)`: satır numaraları."""
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
        if name == "suppress" and any(isinstance(a, ast.Name) and a.id in {"Exception", "BaseException"}
                                      for a in node.args):
            lines.append(node.lineno)
    return lines


def test_no_broad_suppress():
    bad = [f"{path}:{line}" for path, tree in SOURCES for line in _broad_suppressions(tree)]
    assert bad == [], "suppress(Exception) hatayı sessizce yutar; dar tür yakala (ANAYASA §4.2.6, §4.3 m5)"


def test_broad_suppress_is_caught():
    tree = ast.parse("import contextlib\nfrom contextlib import suppress\n"
                     "with contextlib.suppress(Exception):\n    x()\n"
                     "with suppress(OSError, BaseException):\n    y()\n"
                     "with suppress(OSError):\n    z()\n")
    assert _broad_suppressions(tree) == [3, 5]


def test_event_names_are_constant_dotted():
    bad = []
    for path, tree in SOURCES:
        for c in _log_calls(tree):
            first = c.args[0] if c.args else None
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str) and EVENT.match(first.value)):
                bad.append(f"{path}:{c.lineno}")
    assert bad == [], "olay adı sabit `alan.olay` dizesi; değerler extra= alanında (ANAYASA §4.3 m1)"


def _bad_logger_names(tree: ast.Module) -> list[int]:
    """`getLogger(x)`: x sabit `hisar.<alan>` değilse satır numarası (argümansız çağrı kök logger, serbest)."""
    return [n.lineno for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "getLogger"
            and (n.args or n.keywords)
            and not (n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
                     and LOGGER_NAME.match(n.args[0].value))]


def test_logger_names_are_hisar_area():
    bad = [f"{path}:{line}" for path, tree in SOURCES if path != LOGGER_CONFIG for line in _bad_logger_names(tree)]
    assert bad == [], "logger adı sabit `hisar.<alan>`; getLogger(__name__) yazılmaz (ANAYASA §4.3 m2, ADR-097)"


def test_bad_logger_name_is_caught():
    tree = ast.parse('import logging\na = logging.getLogger(__name__)\nb = logging.getLogger("hisar.jobs")\n'
                     'c = logging.getLogger()\nd = logging.getLogger("uvicorn")\n')
    assert _bad_logger_names(tree) == [2, 5]


def test_extra_has_no_content_keys():
    bad = []
    for path, tree in SOURCES:
        for c in _log_calls(tree):
            for k in c.keywords:
                if k.arg == "extra" and isinstance(k.value, ast.Dict):
                    keys = {key.value for key in k.value.keys if isinstance(key, ast.Constant)}
                    bad += [f"{path}:{c.lineno} {key}" for key in keys & CONTENT_KEYS]
    assert bad == [], "içerik loglanmaz (ANAYASA §7.7, §4.3 m6)"


def test_no_print_outside_cli():
    bad = [f"{path}:{n.lineno}" for path, tree in SOURCES
           if path not in CLI_FILES and not CLI_PATTERN.match(path)
           for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"]
    assert bad == [], "print yalnızca CLI dosyalarında (ANAYASA §4.3 m9)"
