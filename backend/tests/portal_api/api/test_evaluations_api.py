"""HTTP sözleşmesi: asistan değerlendirmesi (ADR-024, docs/03 › Değerlendirme) + işçideki çalıştırıcı."""
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from apps.portal_api.adapters.evaluation import eval_scope
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.identity import Role
from modules.conversations.services.chat_calls import CallSender, ChatCalls
from modules.evaluation.adapters.runs_assistant_probe import RunsAssistantProbe
from modules.evaluation.contract import RunStatus
from modules.evaluation.services.runner import EvalRunner
from modules.knowledge.contract import Passage
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from tests.contracts.conversations.fakes import FakeModelGateway
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup

CASES = {"cases": [
    {"question": "Yıllık izin kaç gün?", "expected": "On dört gün", "must_include": ["dört"], "source": "izin"},
    {"question": "Doğum izni kaç hafta?", "refuse": True},
    {"question": "Fazla mesai ücreti?", "expected": "Yüzde elli zamlı", "tag": "ücret"},
]}


async def _ready(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    r = await client.put(f"/assistants/{a['id']}/eval/cases", json=CASES, headers=CSRF)
    assert r.status_code == 200, r.text
    return t, a

AGENT_EMPTY = {"expect_tools": [], "forbid_tools": [], "behavior": None, "max_steps": None, "max_tokens": None,
               "mocks": []}


def _runner(world, gateway, assistants, chat_keys, limiter):
    sleeps: list[float] = []

    async def sleep(s):
        sleeps.append(s)
    # Değerlendirme portal sohbetinden bağımsız (H20 adım 9): çağrı planı + harness Runs + platform CallKeys
    sender = CallSender(CallKeysAdapter(gateway, chat_keys, limiter), assistants, FakeModelGateway(assistants),
                        streaming=False)
    return EvalRunner(eval_scope(world, AssistantFactsAdapter), RunsAssistantProbe(ChatCalls(world, frozenset()), sender), sleep=sleep), sleeps


async def test_cases_roundtrip_validation_and_admin_only(client, idp, world):
    t, a = await _ready(client, idp, world)
    url = f"/assistants/{a['id']}/eval/cases"
    saved = (await client.get(url)).json()
    assert [c["question"] for c in saved] == [c["question"] for c in CASES["cases"]]
    assert saved[0]["must_include"] == ["dört"] and saved[1]["refuse"] is True and saved[2]["tag"] == "ücret"
    # Kimlik verilen satır korunur, verilmeyen yeni olur; listede olmayan silinir
    r = await client.put(url, json={"cases": [saved[0], {"question": "Yeni soru?", "expected": "x"}]}, headers=CSRF)
    after = r.json()
    assert after[0]["id"] == saved[0]["id"] and after[1]["id"] not in {c["id"] for c in saved} and len(after) == 2
    r = await client.put(url, json={"cases": [{"question": "Cevapsız?"}]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    world.eval_cases_per_assistant = 1
    r = await client.put(url, json=CASES, headers=CSRF)
    assert r.json()["error"]["code"] == "eval_case_limit_reached"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(url)).json()["error"]["code"] == "forbidden"


async def test_import_reads_without_saving(client, idp, world):
    _, a = await _ready(client, idp, world)
    csv = "Soru;Beklenen cevap;Cevabı yok\nKaç gün?;14 gün;\nDoğum izni?;;evet\n".encode("utf-8-sig")
    r = await client.post(f"/assistants/{a['id']}/eval/cases/import", files={"file": ("set.csv", csv)}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert [(c["question"], c["refuse"]) for c in r.json()] == [("Kaç gün?", False), ("Doğum izni?", True)]
    assert len((await client.get(f"/assistants/{a['id']}/eval/cases")).json()) == 3          # kaydedilmedi
    loose = b"Soru;Beklenen cevap\nSadece soru;\n"                # eksik satır: düzenleyicide işaretlenir
    r = await client.post(f"/assistants/{a['id']}/eval/cases/import", files={"file": ("x.csv", loose)}, headers=CSRF)
    assert r.status_code == 200 and r.json()[0]["expected"] == ""
    r = await client.post(f"/assistants/{a['id']}/eval/cases/import", files={"file": ("x.csv", b"Baslik\n1\n")},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"                     # Soru sütunu yok
    r = await client.post(f"/assistants/{a['id']}/eval/cases/import", files={"file": ("x.pdf", b"%PDF")}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (415, "unsupported_eval_file")


async def test_run_executes_scores_and_reports(client, idp, world, gateway, assistants, chat_keys, limiter,
                                               eval_queue):
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval/runs"
    r = await client.post(base, json={}, headers=CSRF)
    assert r.status_code == 202, r.text
    run = r.json()
    assert run["status"] == "queued" and run["total"] == 3 and eval_queue.jobs == [(t.id, UUID(run["id"]))]
    r = await client.post(base, json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "eval_run_active")
    # Kuyruktayken set değişse de koşu başlatıldığı andaki setle yürür
    await client.put(f"/assistants/{a['id']}/eval/cases", json={"cases": CASES["cases"][:1]}, headers=CSRF)

    assistants.judge_replies = ['{"verdict": "correct", "reason": "Doğru."}',
                                '{"verdict": "correct", "reason": "Uydurdu ama..."}',
                                'okunamayan', 'yine okunamayan']
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    detail = (await client.get(f"{base}/{run['id']}")).json()
    assert detail["run"]["status"] == "done" and detail["run"]["done"] == 3
    first, refuse, third = detail["results"]
    assert first["passed"] and first["verdict"] == "correct" and first["must_include_ok"] and first["source_ok"]
    assert first["sources"][0]["filename"] == "izin.md" and first["answer"] == "On dört gün [1]."
    assert not refuse["passed"] and refuse["refuse_ok"] is False and "cevap üretti" in refuse["reason"]
    assert third["verdict"] == "error" and third["reason"].startswith("Yargıç cevabı okunamadı")
    assert (detail["run"]["passed"], detail["run"]["failed"]) == (1, 2)
    judge_calls = [c for c in assistants.calls if c["assistant"] == "judge"]
    assert judge_calls[0]["temperature"] == 0.0 and "Beklenen cevap:\nOn dört gün" in judge_calls[0]["messages"][0].content
    assert all(c["key"] in gateway.chat_secrets for c in assistants.calls)          # harcama kiracının anahtarında
    # Yeniden çalıştırmak bir şey değiştirmez (bitmiş koşu)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    assert len((await client.get(base)).json()) == 1


async def test_draft_run_rate_limit_retry_cancel_and_daily_limit(client, idp, world, gateway, assistants, chat_keys,
                                                                 limiter, monkeypatch):
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval/runs"
    draft = {"definition": {**a["definition"], "temperature": 0.9}, "collection_ids": []}
    run = (await client.post(base, json={"draft": draft}, headers=CSRF)).json()
    assert run["draft"] is True
    runner, sleeps = _runner(world, gateway, assistants, chat_keys, limiter)
    # Saat yalnızca beklemeyle ilerler
    monkeypatch.setattr("modules.evaluation.services.runner.time", SimpleNamespace(monotonic=lambda: sum(sleeps)))
    limiter.counts[f"agent:{t.id}"] = 30                       # dakikalık sınır dolu: bekleyip yeniden dener

    original = limiter.hit

    async def hit(key, limit, window):
        if sleeps and key == f"agent:{t.id}":
            limiter.counts[key] = 0
        return await original(key, limit, window)
    limiter.hit = hit
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    assert sleeps == [15.0]                                      # bir kez bekledi
    durations = [r["duration_ms"] for r in (await client.get(f"{base}/{run['id']}")).json()["results"]]
    assert durations == [0, 0, 0]                                # bekleme cevabın süresi değil
    assert any(c["metadata"].get("draft", {}).get("definition", {}).get("temperature") == 0.9 for c in assistants.calls)

    second = (await client.post(base, json={}, headers=CSRF)).json()
    r = await client.post(f"{base}/{second['id']}/cancel", headers=CSRF)
    assert r.json()["status"] == "cancelled"
    assert await runner.execute(t.id, UUID(second["id"])) is RunStatus.CANCELLED
    world.eval_runs_per_day = 2
    r = await client.post(base, json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "eval_run_limit_reached")


async def test_fatal_error_fails_run_and_empty_set_and_cross_tenant(client, idp, world, gateway, assistants,
                                                                     chat_keys, limiter):
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval/runs"
    run = (await client.post(base, json={}, headers=CSRF)).json()
    assistants.down = True                                       # tek tek soru hatası: koşu sürer
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    assert all(r["verdict"] == "error" for r in (await client.get(f"{base}/{run['id']}")).json()["results"])
    assistants.down = False
    second = (await client.post(base, json={}, headers=CSRF)).json()
    await client.post(f"/assistants/{a['id']}/archive", json={"cancel_runs": True}, headers=CSRF)
    from dataclasses import replace as _replace
    owner = next(iter(world.users[t.id].values()))
    from hisar_core.permissions import permissions_for_role
    world.users[t.id][owner.subject] = _replace(owner, role=Role.OWNER,          # AR K1: kalıcı silme sahibin
                                                permissions=permissions_for_role("owner"))
    await sign_in(client, idp, claims(owner.subject))                           # yeni izinler yeni oturumda
    r = await client.delete(f"/assistants/{a['id']}", headers=CSRF)  # asistan silindi → koşu düşer
    assert r.status_code == 204, r.text
    assert await runner.execute(t.id, UUID(second["id"])) in (RunStatus.FAILED, RunStatus.CANCELLED)

    b = await _create(client, [], name="Boş")
    r = await client.post(f"/assistants/{b['id']}/eval/runs", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "eval_set_empty")

    await _setup(client, idp, world, "rakip")
    for method, url in [("get", f"/assistants/{b['id']}/eval/cases"), ("get", f"/assistants/{b['id']}/eval/runs"),
                        ("post", f"/assistants/{b['id']}/eval/runs"),
                        ("get", f"/assistants/{b['id']}/eval/runs/{run['id']}")]:
        kwargs = {"headers": CSRF, "json": {}} if method == "post" else {}
        r = await getattr(client, method)(url, **kwargs)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found"), url
    r = await client.put(f"/assistants/{b['id']}/eval/cases", json=CASES, headers=CSRF)   # FK yok (göç 0054): yazmada
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")             # sahip denetimi servis


async def test_run_and_job_commit_together(client, idp, world, eval_queue):
    """Koşu kaydı ve işi aynı transaction'da (H17): kuyruğa yazılamazsa koşu da yok; kurtarma DBOS'un."""
    _, a = await _ready(client, idp, world)
    world.jobs_fail = True
    with pytest.raises(RuntimeError):
        await client.post(f"/assistants/{a['id']}/eval/runs", json={}, headers=CSRF)
    world.jobs_fail = False
    assert eval_queue.jobs == [] and (await client.get(f"/assistants/{a['id']}/eval/runs")).json() == []


async def test_suggestions_from_bound_documents_not_saved(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    col = (await client.post("/collections", json={"name": "İK"}, headers=CSRF)).json()
    a = await _create(client, [col["id"]])
    url = f"/assistants/{a['id']}/eval/suggestions"
    r = await client.post(url, json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "eval_no_documents")
    world.eval_passages[t.id] = [Passage(uuid4(), "izin.pdf", ("Madde 2 — Yıllık izin",),
                                         "Bir yıldan beş yıla kadar on dört iş günü yıllık izin verilir. " * 5)]
    r = await client.post(url, json={}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json() == [{"id": None, "question": "Yıllık izin kaç gün?", "expected": "On dört iş günü.",
                         "must_include": ["on dört"], "source": "Madde 2 — Yıllık izin", "refuse": False, "tag": None, **AGENT_EMPTY}]
    call = assistants.calls[-1]
    # Rol değil katalogdaki ad gider (models.toml, ADR-026)
    assert call["assistant"] == get_model_catalog().name("strong") and "[Pasaj 1] izin.pdf" in call["messages"][0].content
    assert (await client.get(f"/assistants/{a['id']}/eval/cases")).json() == []          # kaydedilmedi
    # Düzenleyicide zaten olan soru elenir; hiç öneri kalmazsa bir kez yeniden ister, sonra hata
    r = await client.post(url, json={"existing": ["yıllık izin kaç gün?"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "eval_suggestion_failed")
    assistants.suggest_replies = ["bozuk", '[{"passage": 1, "question": "Kaç gün izin?", "answer": "14 gün."}]']
    assert [c["question"] for c in (await client.post(url, json={}, headers=CSRF)).json()] == ["Kaç gün izin?"]


async def test_versioned_eval_runs_that_version_through_runs(client, idp, world, gateway, assistants, chat_keys,
                                                             limiter, eval_queue):
    """Hedefli değerlendirme (test sürümü) o sürümü çalıştırır (`assistant:<ad>@v2`); çağrı planı ortak, gönderim
    harness Runs + platform CallKeys (H20 adım 9). Önce dondurulmuş çağrı nesnesine yazılıyordu (hata)."""
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}"
    body = {"name": a["name"], "definition": {**a["definition"], "system_prompt": "Yeni."}, "collection_ids": []}
    await client.put(base, json=body, headers=CSRF)
    await client.post(f"{base}/publish", json={"note": "Deneme", "target": "test"}, headers=CSRF)
    run = (await client.post(f"{base}/eval/runs", json={"target": "test"}, headers=CSRF)).json()
    assistants.judge_replies = ['{"verdict": "correct", "reason": "Doğru."}'] * 3
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    asked = [c for c in assistants.calls if c["assistant"] != "judge"]
    assert asked and all(c["assistant"].endswith("@v2") and c["metadata"]["hisar_channel"] == "eval" for c in asked)


async def test_repeated_run_scores_every_attempt_and_limits_repeats(client, idp, world, gateway, assistants,
                                                                    chat_keys, limiter, eval_queue):
    """DG: set N kez koşar; her deneme ayrı sonuç satırı (soru × deneme), toplam N × soru; üst sınır kurumun kısıtı."""
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval/runs"
    too_many = await client.post(base, json={"repeats": 6}, headers=CSRF)                # eval_repeats_max = 5
    assert too_many.status_code == 422
    run = (await client.post(base, json={"repeats": 2}, headers=CSRF)).json()
    assert run["repeats"] == 2 and run["total"] == 6
    assistants.judge_replies = ['{"verdict": "correct", "reason": "Doğru."}'] * 10
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    detail = (await client.get(f"{base}/{run['id']}")).json()
    assert detail["run"]["done"] == 6
    assert [(r["position"], r["attempt"]) for r in detail["results"]] == [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)]
    assert all(r["problems"] == [] for r in detail["results"])


async def test_compare_endpoint_returns_every_row(client, idp, world, gateway, assistants, chat_keys, limiter):
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval"
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    ids = []
    for repeats in (1, 2):
        assistants.judge_replies = ['{"verdict": "correct", "reason": "Doğru."}'] * 6
        run = (await client.post(f"{base}/runs", json={"repeats": repeats}, headers=CSRF)).json()
        assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
        ids.append(run["id"])
    r = await client.get(f"{base}/compare", params={"base": ids[0], "other": ids[1]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["same_settings"], body["side_by_side"], body["repeats"], body["repeats_differ"],
            body["min_questions"]) == (True, False, 1, True, 6)
    assert body["excluded"] == {"changed": 0, "only_base": 0, "only_other": 0, "no_answer": 0}
    assert [(c["criterion"], c["decision"], c["reason"], c["questions"]) for c in body["criteria"]] == [
        ("checks", "not_decided", "same_settings", 2), ("overall", "not_decided", "judge_unverified", 3),
        ("duration", "not_decided", "same_settings", 3), ("tokens", "not_decided", "same_settings", 3)]
    assert body["questions"][0] == {"position": 0, "question": "Yıllık izin kaç gün?",
                                    "checks": {"base": 1, "other": 1, "trials": 1},
                                    "overall": {"base": 1, "other": 1, "trials": 1}}
    assert body["questions"][2]["checks"] is None                       # yalnızca beklenen cevabı olan soru
    assert (await client.get(f"{base}/compare", params={"base": ids[0]})).status_code == 422
    r = await client.get(f"{base}/compare", params={"base": ids[0], "other": ids[0]})
    assert (r.status_code, r.json()["error"]["code"]) == (422, "eval_compare_same_run")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.get(f"{base}/compare", params={"base": ids[0], "other": ids[1]})
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


async def test_side_by_side_start_estimate_and_no_definition_leak(client, idp, world, gateway, assistants, chat_keys,
                                                                  limiter):
    """IAK Aşama 2: `base` ile iki koşu; taban kolu "kaydedilmemiş ayar" değildir ve tanımı hiçbir yanıtta görünmez."""
    t, a = await _ready(client, idp, world)
    base = f"/assistants/{a['id']}/eval/runs"
    r = await client.get(f"/assistants/{a['id']}/eval/estimate?repeats=2")
    assert r.json() == {"questions": 3, "duration_ms": None, "tokens": None, "runs_left": 10}
    draft = {"definition": {**a["definition"], "temperature": 0.9}, "collection_ids": []}
    r = await client.post(base, json={"base": "draft"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    same = {"definition": a["definition"], "collection_ids": []}
    r = await client.post(base, json={"draft": same, "base": "draft"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "eval_same_settings")
    r = await client.post(base, json={"draft": draft, "base": "draft"}, headers=CSRF)
    assert r.status_code == 202, r.text
    run = r.json()
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    form, other = (await client.get(base)).json()
    assert (form["id"], form["draft"], form["base_for_run_id"]) == (run["id"], True, None)
    assert (other["draft"], other["base_for_run_id"], other["target"]) == (False, run["id"], "draft")
    detail = await client.get(f"{base}/{other['id']}")
    c = await client.get(f"/assistants/{a['id']}/eval/compare?base={other['id']}&other={form['id']}")
    assert c.json()["side_by_side"] is True and c.json()["same_settings"] is False
    assert c.json()["changed_settings"] == ["temperature"]
    prompt = a["definition"]["system_prompt"]
    assert prompt and all(prompt not in x.text for x in (r, detail, c))
