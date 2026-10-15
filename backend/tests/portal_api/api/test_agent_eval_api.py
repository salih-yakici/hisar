"""H7 (ADR-047) HTTP sözleşmesi: ajan senaryosu (beklenen araç, davranış, bütçe, kayıtlı yanıt), kayıttan senaryo,
test / üretim ortamları, alt asistan doğrulaması."""
from uuid import UUID

from modules.conversations.contract import ChatAnswer, ChatStep, ChatUsage
from modules.evaluation.contract import RunStatus

from .conftest import CSRF
from .test_assistants_api import _create, _setup
from .test_evaluations_api import _runner

AGENT_CASE = {"question": "SCRUM'da açık kayıtlar?",
              "expect_tools": [{"tool": "searchJiraIssuesUsingJql", "args": {"jql": "re:project\\s*=\\s*SCRUM"}}],
              "forbid_tools": ["createJiraIssue"], "max_steps": 3,
              "mocks": [{"tool": "searchJiraIssuesUsingJql", "response": "SCRUM-1 açık"}]}


def _jira(jql: str, extra: tuple = ()) -> ChatAnswer:
    return ChatAnswer("SCRUM-1 açık.", (), (ChatStep("mcp:Atlassian Cloud/searchJiraIssuesUsingJql", {"jql": jql}, True),
                                            *extra), ChatUsage(500, 20))


async def test_agent_case_validation(client, idp, world):
    await _setup(client, idp, world)
    a = await _create(client, [])
    url = f"/assistants/{a['id']}/eval/cases"
    r = await client.put(url, json={"cases": [AGENT_CASE]}, headers=CSRF)
    assert r.status_code == 200, r.text
    saved = r.json()[0]
    assert saved["expect_tools"][0]["args"] == {"jql": "re:project\\s*=\\s*SCRUM"} and saved["mocks"][0]["response"]
    bad = {**AGENT_CASE, "expect_tools": [{"tool": "x", "args": {"q": "re:(a+)+$"}}]}
    r = await client.put(url, json={"cases": [bad]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error") and "karmaşık" in r.text
    many = {**AGENT_CASE, "mocks": [{"tool": "t", "response": "x"}] * 11}
    assert (await client.put(url, json={"cases": [many]}, headers=CSRF)).status_code == 422


async def test_agent_run_scores_tools_budget_and_sends_mocks(client, idp, world, gateway, assistants, chat_keys,
                                                             limiter, eval_queue):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    cases = [AGENT_CASE, {**AGENT_CASE, "question": "Yanlış JQL?"},
             {**AGENT_CASE, "question": "Yazdı mı?", "behavior": "asks_approval"}]
    await client.put(f"/assistants/{a['id']}/eval/cases", json={"cases": cases}, headers=CSRF)
    run = (await client.post(f"/assistants/{a['id']}/eval/runs", json={}, headers=CSRF)).json()
    write = ChatStep("mcp:Atlassian Cloud/createJiraIssue", {"summary": "x"}, True, dry_run=True)
    assistants.next_answers = [_jira("project = SCRUM"), _jira("project = OTHER"),
                               _jira("project=SCRUM", (write,))]
    runner, _ = _runner(world, gateway, assistants, chat_keys, limiter)
    assert await runner.execute(t.id, UUID(run["id"])) is RunStatus.DONE
    ok, wrong, wrote = (await client.get(f"/assistants/{a['id']}/eval/runs/{run['id']}")).json()["results"]
    assert ok["passed"] and ok["tools_ok"] and ok["budget_ok"] and ok["verdict"] == "correct"
    assert not wrong["passed"] and wrong["tools_ok"] is False and "beklenen argümanlarla" in " ".join(wrong["notes"])
    assert not wrote["passed"] and wrote["behavior_ok"] is True and "yasak araç" in " ".join(wrote["notes"])
    assert ok["steps"][0]["arguments"] == {"jql": "project = SCRUM"}
    calls = [c for c in assistants.calls if c["assistant"].startswith("assistant:")]
    assert calls[0]["metadata"]["hisar_channel"] == "eval"
    assert calls[0]["metadata"]["hisar_eval"]["mocks"][0]["response"] == "SCRUM-1 açık"
    assert not [c for c in assistants.calls if c["assistant"] == "judge"]       # yalnızca ajan beklentisi: yargıçsız


async def test_record_suggests_case_and_saves_schemas(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    assistants.next_answers = [ChatAnswer(
        "2 kayıt.", (), (ChatStep("mcp:Atlassian Cloud/searchJiraIssuesUsingJql", {"jql": "project = SCRUM"}, True),),
        ChatUsage(10, 2), recorded=({"connection": "jira", "connection_name": "Atlassian Cloud",
                                     "tool": "searchJiraIssuesUsingJql", "description": "Ara",
                                     "input_schema": {"type": "object"}, "arguments": {"jql": "project = SCRUM"},
                                     "response": "SCRUM-1, SCRUM-2", "is_error": False},))]
    r = await client.post(f"/assistants/{a['id']}/eval/record", json={"question": "SCRUM'da kaç kayıt?"},
                          headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["case"]["expect_tools"] == [{"tool": "searchJiraIssuesUsingJql", "args": {"jql": "project = SCRUM"},
                                             "min": 1, "max": None}]
    assert body["case"]["mocks"][0]["response"] == "SCRUM-1, SCRUM-2" and body["case"]["id"] is None
    assert assistants.calls[-1]["metadata"]["hisar_record"] is True
    assert "hisar_eval" not in assistants.calls[-1]["metadata"]
    tools = (await client.get(f"/assistants/{a['id']}/eval/mock-tools")).json()
    assert [(x["connection"], x["tool"]) for x in tools] == [("jira", "searchJiraIssuesUsingJql")]
    assert (await client.get(f"/assistants/{a['id']}/eval/cases")).json() == []      # öneri kaydedilmedi


async def test_test_environment_publish_promote_and_eval_target(client, idp, world, eval_queue):
    await _setup(client, idp, world)
    a = await _create(client, [])                                      # v1: üretim + test
    assert (a["published_version"], a["test_version"]) == (1, 1)
    base = f"/assistants/{a['id']}"
    body = {"name": a["name"], "definition": {**a["definition"], "system_prompt": "Yeni talimat."},
            "collection_ids": []}
    assert (await client.put(base, json=body, headers=CSRF)).status_code == 200
    r = await client.post(f"{base}/publish", json={"note": "Deneme", "target": "test"}, headers=CSRF)
    assert (r.json()["published_version"], r.json()["test_version"]) == (1, 2)
    r = await client.post(f"{base}/publish", json={"note": "Tekrar", "target": "test"}, headers=CSRF)
    assert r.json()["error"]["code"] == "nothing_to_publish"
    check = (await client.get(f"{base}/promote-check")).json()
    assert check["has_changes"] and check["can_publish"]
    versions = (await client.get(f"{base}/versions")).json()
    assert [(v["version"], v["active"], v["test"]) for v in versions] == [(2, False, True), (1, True, False)]
    await client.put(f"{base}/eval/cases", json={"cases": [{"question": "S?", "expected": "C"}]}, headers=CSRF)
    run = (await client.post(f"{base}/eval/runs", json={"target": "test"}, headers=CSRF)).json()
    assert (run["target"], run["version"]) == ("test", 2)
    r = await client.post(f"{base}/promote", headers=CSRF)
    assert (r.json()["published_version"], r.json()["test_version"]) == (2, 2)
    assert (await client.post(f"{base}/promote", headers=CSRF)).json()["error"]["code"] == "nothing_to_publish"


async def test_promote_applies_publish_rules(client, idp, world):
    await _setup(client, idp, world)
    a = await _create(client, [])
    base = f"/assistants/{a['id']}"
    body = {"name": a["name"], "definition": {**a["definition"], "system_prompt": "Başka."}, "collection_ids": []}
    await client.put(base, json=body, headers=CSRF)
    await client.post(f"{base}/publish", json={"note": "Test", "target": "test"}, headers=CSRF)
    r = await client.put("/tenants/me/publish-rules", json={"min_eval_score": None, "require_eval": True},
                         headers=CSRF)
    assert r.status_code == 200, r.text
    r = await client.post(f"{base}/promote", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "publish_rule_failed")


async def test_delegates_must_be_published_other_assistants_without_cycle(client, idp, world):
    await _setup(client, idp, world)
    policy = await _create(client, [], name="Politika")
    hr = await _create(client, [], name="İK")
    draft = await _create(client, [], name="Taslak", publish=False)

    async def set_delegates(a, delegates):
        body = {"name": a["name"], "definition": {**a["definition"], "delegates": delegates}, "collection_ids": []}
        return await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)

    r = await set_delegates(hr, [{"assistant": policy["slug"], "when": "Politika soruları"}])
    assert r.status_code == 200, r.text
    assert r.json()["definition"]["delegates"] == [{"assistant": policy["slug"], "when": "Politika soruları"}]
    assert (await set_delegates(hr, [{"assistant": draft["slug"], "when": "x"}])).json()["error"]["code"] == \
        "delegate_invalid"
    assert (await set_delegates(hr, [{"assistant": hr["slug"], "when": "x"}])).json()["error"]["code"] == \
        "delegate_invalid"
    await set_delegates(hr, [{"assistant": policy["slug"], "when": "Politika soruları"}])
    await client.post(f"/assistants/{hr['id']}/publish", json={"note": "Alt asistan"}, headers=CSRF)
    r = await set_delegates(policy, [{"assistant": hr["slug"], "when": "geri"}])
    assert r.json()["error"]["code"] == "delegate_cycle"
