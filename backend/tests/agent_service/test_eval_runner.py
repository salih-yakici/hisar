"""Değerlendirme fabrikası (RM adım 4, `build_eval_runner`): ölçümün sabit doküman parçaları (`search=` / `library=`)
motora gerçekten ulaşır; verilmeyince bugünkü "koleksiyon yok" davranışı aynen kalır. Model geçidi HTTP sınırında
sahte (LiteLLM yanıtı)."""
import json
import uuid
from dataclasses import replace

import httpx
from langgraph.checkpoint.memory import InMemorySaver

from apps.agent_service.dependencies import StoredAssistant, build_eval_runner
from modules.harness.domain.assistant import NO_COLLECTIONS_ANSWER
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.contract import Definition, RetrievalMode
from tests.modules.harness.test_agent_runner import CALLER, COL, Limits, Search, Store
from tests.modules.harness.test_agent_runner import Library as OneCollection
from tests.modules.harness.test_mcp_write import Client, Dir, Pending

DEF = Definition("strong", "Sen İK asistanısın.", ("search_documents",), 0.1, stream=False,
                 retrieval_mode=RetrievalMode.ALWAYS)


def _http(seen: list[dict]) -> httpx.AsyncClient:
    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "On dört gün [1]."}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    return httpx.AsyncClient(transport=httpx.MockTransport(reply), base_url="http://litellm")


def _runner(http, **docs):
    return build_eval_runner(http, "m", 16384, Limits(), Dir(), Client(), Pending(),
                             Store(StoredAssistant("ik", "İK", DEF, (COL,))), {}, InMemorySaver(), **docs)


async def test_given_search_and_library_reach_the_engine():
    seen: list[dict] = []
    async with _http(seen) as http:
        out = await _runner(http, search=Search(), library=OneCollection()).handle(
            CALLER, {"model": "assistant:ik", "messages": [{"role": "user", "content": "Yıllık izin?"}]},
            run_id=uuid.uuid4())
    assert out.body["metadata"]["steps"][0]["tool"] == "search_documents"
    assert out.body["metadata"]["sources"][0]["filename"] == "izin.md"         # ön arama kaynak üretti
    assert out.body["choices"][0]["message"]["content"] == "On dört gün [1]."
    assert any(m["role"] == "tool" and "[1] izin.md" in m["content"] for m in seen[0]["messages"])


async def test_without_documents_the_eval_runner_has_no_collection_as_before():
    async with _http([]) as http:
        out = await _runner(http).handle(
            CALLER, {"model": "assistant:ik", "messages": [{"role": "user", "content": "Yıllık izin?"}]},
            run_id=uuid.uuid4())
    assert out.body["choices"][0]["message"]["content"] == NO_COLLECTIONS_ANSWER


async def test_eval_runner_has_the_products_calculator():
    """GNS adım 1: ölçümde hesap aracı ürünle aynı (`build_runner`); tanımında `calculate` olan asistan hesap yapar."""
    seen: list[dict] = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        call = {"id": "c1", "type": "function", "function": {"name": "calculate",
                                                             "arguments": json.dumps({"expression": "3 * 14"})}}
        message = {"role": "assistant", "content": "", "tool_calls": [call]} if len(seen) == 1 else {
            "role": "assistant", "content": "42 gün."}
        return httpx.Response(200, json={"choices": [{"message": message}], "usage": {}})
    definition = Definition("strong", "Sen hesap asistanısın.", ("calculate",), 0.1, stream=False)
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply), base_url="http://litellm") as http:
        out = await build_eval_runner(http, "m", 16384, Limits(), Dir(), Client(), Pending(),
                                      Store(StoredAssistant("hesap", "Hesap", definition, ())), {},
                                      InMemorySaver()).handle(
            CALLER, {"model": "assistant:hesap", "messages": [{"role": "user", "content": "3 çarpı 14?"}]},
            run_id=uuid.uuid4())
    step = out.body["metadata"]["steps"][0]
    assert (step["tool"], step["ok"]) == ("calculate", True)
    assert any(m["role"] == "tool" and "42" in m["content"] for m in seen[1]["messages"])


async def test_eval_runner_sends_the_measured_models_level_only_when_given():
    """RE: ölçüm koşucusu ölçülen modelin yeteneğini alır (her rol aynı model); verilmezse seviye gönderilmez
    (bugünkü davranış). Ölçüm boyutu `--reasoning` evals'te (adım 7)."""
    spec = ReasoningSpec((ReasoningEffort.NONE, ReasoningEffort.HIGH), ReasoningEffort.NONE, ReasoningEffort.HIGH)
    thinking = replace(DEF, reasoning_effort=ReasoningEffort.HIGH)
    for given, expected in ((spec, "high"), (None, None)):
        seen: list[dict] = []
        async with _http(seen) as http:
            await build_eval_runner(http, "m", 16384, Limits(), Dir(), Client(), Pending(),
                                    Store(StoredAssistant("ik", "İK", thinking, ())), {}, InMemorySaver(),
                                    reasoning=given).handle(
                CALLER, {"model": "assistant:ik", "messages": [{"role": "user", "content": "Merhaba"}]},
                run_id=uuid.uuid4())
        main, *checks = seen                  # sonrakiler kaynak ön kontrolü (AKK, ön karar): düşünmesiz
        assert main.get("reasoning_effort") == expected and all("reasoning_effort" not in b for b in checks)
