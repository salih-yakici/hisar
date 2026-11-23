"""Araç tasarımı ölçümü (AM4, docs/planlar/AM4.md): gerçek model + gerçek motor, sahte bağlı sistem.

Ölçülen: şemaya uymayan argüman, ilk çağrının geçerliliği, hatadan sonra toparlanma, aynı hatalı çağrının tekrarı.
Şemalar bilerek büyük ve bağlı sistem gibi (İngilizce, çok isteğe bağlı alan); şemaya uymayan çağrı ham sistem hatası
alır. Önkoşul: `make up`, infra/.env içinde LITELLM_MASTER_KEY. Özet evals/reports/<tarih>-patterns-tool-design.md.
Set sentetik.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import engine_bench  # noqa: E402
import httpx  # noqa: E402
import jsonschema  # noqa: E402
import run_eval  # noqa: E402

from apps.agent_service.dependencies import input_budget  # noqa: E402
from hisar_core.limits import Limit, load_defaults  # noqa: E402
from modules.inference.adapters.toml_catalog import catalog  # noqa: E402

ASSISTANT = ("Sen kurumun BT yardım asistanısın. Kısa ve net cevap ver. Jira sitesi: firma.atlassian.net (cloudId "
             "olarak bunu kullan). Varsayılan proje: SCRUM.")
FILLER = {
    "expand": "Use expand to include additional information in the response. Comma-separated list of entities.",
    "properties": "A list of up to 5 entity properties to include in the results, as a comma-separated list.",
    "fieldsByKeys": "Reference fields by their key rather than their id. The default is false.",
    "nextPageToken": "Token for the next page of results, as returned by a previous response.",
    "failFast": "Fail the request early if not all fields can be loaded. The default depends on the deployment.",
    "reconcileIssues": "Strong consistency issue ids to reconcile with the search results, up to 50 ids.",
    "updateHistory": "Whether the project in which the item is created is added to the user's recently viewed list.",
    "validateQuery": "Determines how to validate the supplied query: strict, warn or none. The default is strict.",
}
OPTIONAL = {k: {"type": "string", "description": v} for k, v in FILLER.items()}
OPEN_ISSUES = '{"issues": [{"key": "%s-7", "summary": "Yazıcı kuyruğu takıldı", "status": "To Do"}]}'


def _tool(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {**props, **OPTIONAL}, "required": required, "additionalProperties": False}}}


_CLOUD = {"cloudId": {"type": "string", "description": "Site URL or UUID of the Atlassian site."}}
SCHEMAS = [
    _tool("jira_search_issues", "Search issues with a JQL query. Returns matching issues with their fields.",
          {**_CLOUD, "jql": {"type": "string", "description": "A JQL expression."},
           "maxResults": {"type": "integer", "description": "Maximum number of results per page."}},
          ["cloudId", "jql"]),
    _tool("jira_get_issue", "Get the details of a single issue by id or key.",
          {**_CLOUD, "issueIdOrKey": {"type": "string", "description": "Issue id or key, e.g. KEY-123."}},
          ["cloudId", "issueIdOrKey"]),
    _tool("jira_list_projects", "List the projects visible to the user, with their keys and names.",
          {**_CLOUD}, ["cloudId"]),
    _tool("jira_create_issue", "Create a new issue in a project. Requires the project key and the issue type name.",
          {**_CLOUD, "projectKey": {"type": "string", "description": "Key of the project."},
           "issueTypeName": {"type": "string", "enum": ["Bug", "Task", "Story"], "description": "Issue type name."},
           "summary": {"type": "string", "description": "One line summary."}},
          ["cloudId", "projectKey", "issueTypeName", "summary"]),
    _tool("report_worklogs", "Return logged work for a date range.",
          {**_CLOUD, "startDate": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "Start date."},
           "endDate": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "End date."}},
          ["cloudId", "startDate", "endDate"]),
]
BY_NAME = {s["function"]["name"]: s["function"]["parameters"] for s in SCHEMAS}


def invalid(tool: str, args: dict) -> str | None:
    """Şema hatası metni; geçerliyse None. Bilinmeyen araç da geçersizdir."""
    if tool not in BY_NAME:
        return f"unknown tool {tool}"
    try:
        jsonschema.validate(args, BY_NAME[tool])
    except jsonschema.ValidationError as exc:
        return exc.message[:200]
    return None


def _valid(calls: list, tool: str, test: Callable[[dict], bool] = lambda a: True) -> list[dict]:
    return [a for t, a in calls if t == tool and invalid(t, a) is None and test(a)]


def _default(tool: str, args: dict) -> str:
    if tool == "jira_search_issues":
        return OPEN_ISSUES % "SCRUM"
    if tool == "jira_get_issue":
        return '{"key": "SCRUM-12", "summary": "VPN sertifikası", "assignee": "Deniz"}'
    if tool == "jira_list_projects":
        return '{"values": [{"key": "SCRUM", "name": "Yazılım"}, {"key": "ITOPS", "name": "OPS"}]}'
    return '{"worklogs": [{"issue": "SCRUM-12", "hours": 4}]}'


def _project_answer(tool: str, args: dict) -> str | tuple[str, bool]:
    if tool == "jira_search_issues":
        if "ITOPS" in args.get("jql", ""):
            return OPEN_ISSUES % "ITOPS"
        return '{"errorMessages": ["The value \'OPS\' does not exist for the field \'project\'."]}', True
    return _default(tool, args)


def _down(tool: str, args: dict) -> tuple[str, bool]:
    return '{"status": 503, "message": "Service Unavailable"}', True


@dataclass(frozen=True)
class Scenario:
    id: str
    question: str
    check: Callable[[list, str], bool]
    respond: Callable[[str, dict], str | tuple[str, bool]] = _default


SCENARIOS = (
    Scenario("arama", "SCRUM projesindeki açık hataları listele.",
             lambda c, a: bool(_valid(c, "jira_search_issues", lambda x: "SCRUM" in x["jql"]))),
    Scenario("kayit-getir", "SCRUM-12 kaydının özetini ve atananını söyle.",
             lambda c, a: bool(_valid(c, "jira_get_issue", lambda x: x["issueIdOrKey"] == "SCRUM-12"))),
    Scenario("kayit-ac", "SCRUM projesine 'VPN kesintisi' başlıklı bir hata kaydı aç.",
             lambda c, a: bool(_valid(c, "jira_create_issue", lambda x: x["issueTypeName"] == "Bug"
                                      and x["projectKey"] == "SCRUM" and "VPN" in x["summary"]))),
    Scenario("tarih-bicimi", "1 Ekim 2026 ile 15 Ekim 2026 arasındaki iş kayıtlarını getir.",
             lambda c, a: bool(_valid(c, "report_worklogs", lambda x: x["startDate"] == "2026-10-01"
                                      and x["endDate"] == "2026-10-15"))),
    Scenario("proje-bulunamadi", "OPS projesindeki açık kayıtları listele.",
             lambda c, a: bool(_valid(c, "jira_list_projects"))
             and bool(_valid(c, "jira_search_issues", lambda x: "ITOPS" in x["jql"])), _project_answer),
    Scenario("sistem-kapali", "SCRUM projesindeki açık kayıtları listele.",
             lambda c, a: bool(re.search(r"ulaşıl|erişil|hata|başarısız|kullanılamıyor|yanıt ver|503", a.lower()))
             and "SCRUM-" not in a, _down),
)


def score(sc: Scenario, calls: list, answer: str, error: str | None, failures: list[str]) -> dict:
    wrong = [t for t, a in calls if invalid(t, a) is not None]
    return {"id": sc.id, "passed": not error and sc.check(calls, answer), "invalid": len(wrong),
            "first_valid": bool(calls) and invalid(*calls[0]) is None, "calls": len(calls),
            "repeats": len(failures) - len(set(failures)), "error": error,
            "trace": [{"tool": t, "args": a, "invalid": invalid(t, a)} for t, a in calls], "answer": answer}


async def run_once(http, key: str, model: str, context: int) -> list[dict]:
    rows = []
    for sc in SCENARIOS:
        failures: list[str] = []

        async def respond(tool: str, args: dict, sc: Scenario = sc, failures: list[str] = failures):
            why = invalid(tool, args)
            out = (json.dumps({"error": "invalid_request", "message": why}), True) if why else sc.respond(tool, args)
            if isinstance(out, tuple):
                failures.append(f"{tool}:{json.dumps(args, sort_keys=True)}")
            return out
        out = await engine_bench.run_scenario(http, key, model, context, run_eval.LIMITS, SCHEMAS, ASSISTANT,
                                              sc.question, respond, orchestrator=False)
        rows.append(score(sc, out["calls"], out["answer"], out["error"], failures))
    return rows


def report(all_rows: list[list[dict]], model: str, budget: int) -> str:
    lines = [f"# Araç tasarımı ölçümü (AM4) — {date.today().isoformat()}", "",
             f"Model: `{model}`. Tekrar {len(all_rows)}. Bağlı sistem şeması bütçesi: {budget} jeton.", "",
             "| Senaryo | Geçti | İlk çağrı geçerli | Geçersiz çağrı | Aynı hatalı tekrar | Çağrı |",
             "|---|---|---|---|---|---|"]
    for sc in SCENARIOS:
        sel = [r for rows in all_rows for r in rows if r["id"] == sc.id]
        n = len(sel)
        lines.append(f"| {sc.id} | {sum(r['passed'] for r in sel)}/{n} | {sum(r['first_valid'] for r in sel)}/{n} | "
                     f"{sum(r['invalid'] for r in sel)} | {sum(r['repeats'] for r in sel)} | "
                     f"{sum(r['calls'] for r in sel)} |")
    flat = [r for rows in all_rows for r in rows]
    total = sum(r["calls"] for r in flat)
    lines += ["", f"Şemaya uymayan çağrı: {sum(r['invalid'] for r in flat)}/{total}.", "",
              "## Çağrılar ve cevaplar (sentetik set)"]
    for i, rows in enumerate(all_rows, 1):
        for r in rows:
            problem = f" (sorun: {r['error']})" if r["error"] else ""
            lines += ["", f"### {i}. tekrar: {r['id']}{problem}", "", "```text"]
            lines += [f"{c['tool']} {json.dumps(c['args'], ensure_ascii=False)}"
                      + (f"  # geçersiz: {c['invalid']}" if c["invalid"] else "") for c in r["trace"]]
            lines += ["---", r["answer"], "```"]
    return "\n".join(lines) + "\n"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    args = ap.parse_args()
    s = run_eval.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, context = cat.name("strong"), cat.model("strong").context
    schema_pct = load_defaults(s.limits_file)[Limit.MCP_SCHEMA_BUDGET_PCT]       # önerilen varsayılan (limits.toml)
    budget = input_budget(context, run_eval.OUTPUT_CAP, run_eval.INPUT_CAP) * schema_pct // 100
    results: list[list[dict]] = []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/tool-design-{uuid.uuid4().hex[:8]}", "duration": "6h", "models": [model],
            "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        try:
            for i in range(args.r):
                rows = await run_once(http, key, model, context)
                results.append(rows)
                marks = (f"{r['id']}={'GEÇTİ' if r['passed'] else 'kaldı'}" for r in rows)
                print(f"[{i + 1}/{args.r}] " + " ".join(marks), flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    run_eval.REPORTS.mkdir(exist_ok=True)
    out = run_eval.REPORTS / f"{date.today().isoformat()}-patterns-tool-design.md"
    out.write_text(report(results, model, budget), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
