"""HTTP sözleşmesi: asistan detayı ve soru konuları (ADR-033) — yalnızca kurum sahibi/yöneticisi; soru maskeli,
kişi anahtarlı yakalanır; ayarı yalnızca sahip açar; kapatınca saklanan her şey silinir."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.identity import Role
from modules.evaluation.contract import EvalRun, RunActor, RunStatus
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup
from .test_documents_api import _collection


async def test_insights_combine_usage_health_eval_and_are_admin_only(client, idp, world, usage):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    now = datetime.now(UTC)
    for i, (passed, total, draft, base_for) in enumerate([
            (8, 10, None, None), (6, 10, None, None), (9, 10, {"definition": {}}, None), (1, 10, None, uuid4())]):
        run = EvalRun(uuid4(), UUID(a["id"]), RunStatus.DONE, draft, RunActor("s", "admin", ()), total, total,
                      passed, 0, total - passed, created_at=now.replace(microsecond=i), finished_at=now,
                      base_for_run_id=base_for)
        world.eval_runs[run.id] = (t.id, run, [])
    world.run_stats = {t.id: {"per_assistant": [
        {"assistant_slug": a["slug"], "runs": 12, "answered": 10, "not_found": 1, "errors": 1, "avg_ms": 3000,
         "p95_ms": 9000, "avg_context_tokens": 4000, "windowed": 0}]}}
    r = await client.get(f"/assistants/{a['id']}/insights")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["totals"]["requests"] == 3 and usage.tag_calls[-1] == [f"t:{t.id}:assistant:{a['slug']}"]
    assert body["health"]["runs"] == 12
    assert [e["score"] for e in body["evals"]] == [0.6, 0.8]                   # taslak denemesi ve taban kol sayılmaz
    assert body["topics_enabled"] is False and body["topics"] == []

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/assistants/{a['id']}/insights")).json()["error"]["code"] == "forbidden"


async def test_comparisons_do_not_empty_the_eval_trend(client, idp, world):
    """Eski puanların üstünde 6 karşılaştırma (form kolu + taban), tek form denemesi ve iptal edilmiş koşu."""
    t = await _setup(client, idp, world)
    a = await _create(client, [(await _collection(client, "İK", []))["id"]])
    now, form = datetime.now(UTC), {"definition": {}}

    def add(at: int, passed: int, draft=None, status=RunStatus.DONE, base_for=None) -> UUID:
        run = EvalRun(uuid4(), UUID(a["id"]), status, draft, RunActor("s", "admin", ()), 10, 10, passed, 0, 10 - passed,
                      created_at=now.replace(microsecond=at), finished_at=now, base_for_run_id=base_for)
        world.eval_runs[run.id] = (t.id, run, [])
        return run.id
    add(0, 5)
    add(1, 7)
    for i in range(6):
        add(10 + i, 1, base_for=add(10 + i, 9, form))
    add(20, 9, form)
    add(21, 2, status=RunStatus.CANCELLED)
    body = (await client.get(f"/assistants/{a['id']}/insights")).json()
    assert [e["score"] for e in body["evals"]] == [0.7, 0.5]


async def test_question_capture_is_opt_in_masked_pseudonymous_and_wiped_on_disable(client, idp, world):
    t = await _setup(client, idp, world)                                         # u-acme: admin
    col = await _collection(client, "İK", [])
    path = f"/collections/{col['id']}/chat"
    await client.post(path, json={"message": "TC 10000000146 için izin kaç gün?"}, headers=CSRF)
    assert world.captured_questions == []                                       # varsayılan kapalı

    assert (await client.put("/tenants/me/question-insights", json={"enabled": True}, headers=CSRF)).status_code == 403
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    r = await client.put("/tenants/me/question-insights", json={"enabled": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["enabled"] is True and r.json()["min_people"] == 5
    assert (await client.get("/tenants/me")).json()["question_insights"] is True     # sohbet notu için

    await client.post(path, json={"message": "TC 10000000146 için izin kaç gün?"}, headers=CSRF)
    (tid, slug, person, question, not_found), = world.captured_questions
    assert tid == t.id and slug == "document-assistant" and len(person) == 64
    assert "10000000146" not in question and "[TCKN_REDACTED]" in question
    assert "u-sahip" not in person

    r = await client.put("/tenants/me/question-insights", json={"enabled": False}, headers=CSRF)
    assert r.json()["enabled"] is False and world.captured_questions == []
    audits = [a for tid, a, _, _ in world.audit if tid == t.id and a.startswith("question_insights.")]
    assert audits == ["question_insights.enabled", "question_insights.disabled"]
