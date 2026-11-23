"""ANAYASA §2 altyapı tabloları / §15.15 mandalı: DBOS'ta yalnızca kimlik (H17).

DBOS iş akışının girdisini, adımların ve iş akışının çıktısını saklar. Bu yüzden `@DBOS.workflow` / `@DBOS.step` /
`@datasource.transaction` ile süslenen her işlev:
- yalnızca kimlik türü argüman alır (str, int; zamanlanmış işte datetime ve bağlam);
- yalnızca durum ya da sayı döndürür (str, int, bool, None, list — liste: (durum, bekleme) gibi kısa değerler;
  strict tür denetiminde `list[Any]` yazılır, anlamı aynı).
İçerik taşıyabilecek tür (dict, nesne, bytes) yazılırsa test kırılır. Kuyruğa giren işin argümanını `Job` denetler,
hata metnini adımın kendisi yakalar (tests/db/test_workflows.py içerik denetimi).
"""
import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOTS = [*BACKEND.glob("*/workflows"), *BACKEND.glob("apps/*/workflows"), *BACKEND.glob("modules/*/workflows"), BACKEND / "hisar_core" / "durable.py"]
ARGS = {"str", "int", "datetime", "Any", "UUID | str"}
RETURNS = {"str", "int", "bool", "None", "list", "list[Any]"}


def _durable(node: ast.AsyncFunctionDef | ast.FunctionDef) -> bool:
    for d in node.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        name = ast.unparse(target)
        if name in ("DBOS.workflow", "DBOS.step", "datasource.transaction"):
            return True
    return False


def _functions():
    for root in ROOTS:
        for f in ([root] if root.is_file() else root.rglob("*.py")):
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(node, ast.AsyncFunctionDef | ast.FunctionDef) and _durable(node):
                    yield f.relative_to(BACKEND), node


def test_durable_functions_exist():
    names = {n.name for _, n in _functions()}
    assert {"ingest_document", "run_assistant_eval", "notify", "deliver_webhook"} <= names


def test_durable_functions_take_ids_and_return_status_only():
    bad = []
    for path, node in _functions():
        for a in node.args.args:
            if a.arg == "self":                         # iş akışı sınıfının örneği (ADR-096): DBOS'a yazılmaz
                continue
            if a.annotation is None or ast.unparse(a.annotation) not in ARGS:
                bad.append(f"{path}:{node.lineno} {node.name}({a.arg}) — argüman kimlik türü değil")
        if node.returns is None or ast.unparse(node.returns) not in RETURNS:
            bad.append(f"{path}:{node.lineno} {node.name} → dönüş türü yalnızca durum / sayı olmalı")
    assert bad == []


def test_scheduled_jobs_return_only_a_count():
    """Zamanlanmış işin adımı DBOS'a sonucunu yazar (`hisar_core.jobs.Schedule`): yalnızca sayı. KR'de uzlaştırıcı
    nesne döndürdü, iş her turda serileştirmede düştü (canlıda bulundu, 2026-10-16)."""
    import typing
    from types import SimpleNamespace

    from apps.portal_api.wiring.jobs import build_schedules
    from hisar_core.limits import Limit

    state = SimpleNamespace(sessions=None, engine=None, http=None, jobs_client=None, guardrail_pack=None,
                            mcp_catalog=None, limit_defaults={Limit.DBOS_RETENTION_DAYS: 7})
    for schedule in build_schedules(state):
        assert typing.get_type_hints(schedule.run).get("return") is int, schedule.name
