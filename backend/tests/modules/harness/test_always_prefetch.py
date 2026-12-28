"""`always` kipi + boş ön arama + bağlı sistem (SA2 adım 1a; SA adım 4 dumanı, Qwen 14B): ön arama boş dönünce koşu
modelsiz bitmez; model çağrılır, bağlantı aracı modele gider; cevap modelin
metnidir (AHD). Akışsız ve akışlı yol; sahte model ve sahte bağlı sistemle (iç fonksiyon mock'lanmaz).

Test yalnızca akışı ölçer: senaryolu sahte model aracı yazıldığı için çağırır. Gerçek modelin boş ön aramayı görüp
araç çağırmaması (talimat / ön arama iletisi) bu testin kapsamı dışındadır."""
from dataclasses import replace

import pytest

from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition, RetrievalMode
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    EmptySearch,
    Library,
    Limits,
    McpClient,
    McpDir,
    ScriptedModel,
    Store,
    _deltas,
    _events,
    _routed_calls,
    answer,
    tool_call,
)

TOOL = "ik-sistemi__izin_bakiyesi"
QUESTION = "1002 numaralı personelin kalan izni kaç gün?"
ALWAYS_DEF = Definition("medium", "Sen İK asistanısın.", ("search_documents",), 0.1, mcp=("ik-sistemi",),
                        retrieval_mode=RetrievalMode.ALWAYS)
ALWAYS = StoredAssistant("ik", "İK", ALWAYS_DEF, (COL,))
CONNECTION_ANSWER = "1002 numaralı personelin kalan izni 20 gündür."


def _runner(model, search, client, stored=ALWAYS):
    return AgentRunner(model, Limits(), search, Library(), ConcurrencyGate(), Store(stored), {}, McpDir(), client,
                       model_context=lambda role: 16384)


def _body(**kw):
    return {"model": "assistant:ik", "messages": [{"role": "user", "content": QUESTION}]} | kw


def _script():
    return ScriptedModel(tool_call(TOOL, {"personel_no": "1002"}), answer(CONNECTION_ANSWER))


def _assert_model_saw_empty_prefetch_and_the_connection_tool(model, search):
    assert search.calls and search.calls[0][2] == QUESTION                     # ön arama koştu (always)
    assert model.calls, "boş ön aramadan sonra model çağrılmadı"
    first = model.calls[0][1]
    assert TOOL in [t["function"]["name"] for t in first.get("tools") or []]   # bağlantı aracı modele gitti
    messages = first["messages"]
    # ön arama, sorudan sonra bir araç turu gibi durur; sıra soruya göre (yeniden deneme ipucu gibi eklenen iletiler araya girse de)
    question = next(i for i, m in enumerate(messages) if m["role"] == "user" and m["content"] == QUESTION)
    injected = [m for m in messages[question + 1:] if m["role"] == "assistant" and m.get("tool_calls")]
    assert injected and injected[0]["tool_calls"][0]["function"]["name"] == "search_documents"
    assert any(m["role"] == "tool" for m in messages[question + 1:])


async def test_empty_prefetch_still_calls_model_and_connection_answer_is_kept():
    model, search, client = _script(), EmptySearch(), McpClient()
    out = await _runner(model, search, client).handle(CALLER, _body())
    _assert_model_saw_empty_prefetch_and_the_connection_tool(model, search)
    assert client.calls and client.calls[0][1] == "hx_ik_sistemi-izin_bakiyesi"
    content = out.body["choices"][0]["message"]["content"]
    assert content == CONNECTION_ANSWER
    steps = [s["tool"] for s in out.body["metadata"]["steps"]]
    assert steps == ["search_documents", "mcp:İK sistemi/izin_bakiyesi"]
    assert "not_found" not in out.body["metadata"]


async def test_empty_prefetch_stream_calls_model_and_streams_the_connection_answer():
    model, search, client = _script(), EmptySearch(), McpClient()
    out = await _runner(model, search, client).handle(CALLER, _body(stream=True))
    events = _events(b"".join([c async for c in out.chunks]))
    _assert_model_saw_empty_prefetch_and_the_connection_tool(model, search)
    assert getattr(model, "streamed", 0) >= 1                                  # akışlı yol
    final = events[-1]["metadata"]
    assert final["answer"].strip() == CONNECTION_ANSWER
    assert "".join(_deltas(events)).strip() == CONNECTION_ANSWER              # metin aktı
    assert "not_found" not in final


async def _final(out, stream):
    """(cevap metni, metadata): akışta son olaydan, akışsızda gövdeden."""
    if stream:
        meta = _events(b"".join([c async for c in out.chunks]))[-1]["metadata"]
        return meta["answer"], meta
    return out.body["choices"][0]["message"]["content"], out.body["metadata"]


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("mode, script, routed", [
    (RetrievalMode.ALWAYS, [], 0),
    (RetrievalMode.ROUTED, [answer("EVET")], 1),
    (RetrievalMode.AUTO, [tool_call("search_documents", {"query": "izin"})], 0),
])
async def test_empty_search_never_changes_the_answer_or_asks_the_model_again(stream, mode, script, routed):
    """AHD: arama boş döndü, model metin yazdı. Metin aynen gider, cevabın sonunda ek çağrı yapılmaz; aramanın kaynak
    bulamadığı `not_found`'da. Akışlı ve akışsız aynı."""
    stored = replace(ALWAYS, definition=replace(ALWAYS_DEF, retrieval_mode=mode))
    model = ScriptedModel(*script, answer("Genellikle 14 gündür."), answer("HAYIR"))
    out = await _runner(model, EmptySearch(), McpClient(), stored).handle(CALLER, _body(stream=stream))
    text, meta = await _final(out, stream)
    assert text.strip() == "Genellikle 14 gündür." and meta["not_found"]["reason"] == "no_match"
    assert len(_routed_calls(model)) == routed and len(model.calls) == len(script) + 1
