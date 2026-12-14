"""`always` kipi + boş ön arama + bağlı sistem (SA2 adım 1a; SA adım 4 dumanı, Qwen 14B): ön arama boş dönünce koşu
modelsiz sabit "bulunamadı" ile bitmez; model çağrılır, bağlantı aracı modele gider ve model aracı çağırırsa cevap
sabit metin olmaz. Akışsız ve akışlı yol; sahte model ve sahte bağlı sistemle (iç fonksiyon mock'lanmaz).

Test yalnızca akışı ölçer: senaryolu sahte model aracı yazıldığı için çağırır. Gerçek modelin boş ön aramayı görüp
araç çağırmaması (talimat / ön arama iletisi) bu testin kapsamı dışındadır.

AKK adım 3 (koruma ön kontrolü): ön arama koşmuşken koruma devreye girecekse sabit cevaptan önce yönlendirici sorulur
(BB: model kendisi aramış olsa da); yalnızca açık `HAYIR` modelin metnini bırakır. Yönlendirici çağrısı aynı sahte modelden geçer
(kısa, araçsız gövde: `ROUTER_MAX_TOKENS`)."""
import logging
from dataclasses import replace

import pytest

from modules.harness.domain import assistant as assistants
from modules.harness.domain.run_context import RunContext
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
    _recovered,
    _routed_calls,
    answer,
    runner,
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
    assert content != assistants.NOT_FOUND_ANSWER and content == CONNECTION_ANSWER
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
    assert final["answer"] != assistants.NOT_FOUND_ANSWER and final["answer"].strip() == CONNECTION_ANSWER
    assert "".join(_deltas(events)).strip() == CONNECTION_ANSWER              # metin tutulmadı, aktı
    assert "not_found" not in final


async def _final(out, stream):
    """(cevap metni, metadata): akışta son olaydan, akışsızda gövdeden."""
    if stream:
        meta = _events(b"".join([c async for c in out.chunks]))[-1]["metadata"]
        return meta["answer"], meta
    return out.body["choices"][0]["message"]["content"], out.body["metadata"]


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("router_reply", ["EVET", "Bilmiyorum"])
async def test_without_a_connection_call_the_guard_still_answers_not_found(stream, router_reply):
    """Karşı örnek (bugünkü koruma, değişmez): model boş ön aramadan sonra aracı çağırmadan metin yazarsa ve koruma ön
    kontrolü `EVET` ya da anlaşılmayan cevap verirse sabit "bulunamadı" gider (AKK (b); zaman aşımı ve geçit hatası
    `test_retrieval_router.py`'de). Gerçek modelde görülen sonuç bu yoldur."""
    model, client = ScriptedModel(answer("Genellikle 14 gündür."), answer(router_reply)), McpClient()
    out = await _runner(model, EmptySearch(), client).handle(CALLER, _body(stream=stream))
    text, meta = await _final(out, stream)
    assert model.calls and client.calls == []
    assert len(_routed_calls(model)) == 1                                     # ön kontrol bir kez soruldu
    assert text == assistants.NOT_FOUND_ANSWER and meta["not_found"]["reason"] == "no_match"


# --- AKK adım 3: always kipinde koruma ön kontrolü ----------------------------------------------------------------
REWRITE = "Şu cümleyi daha resmi yaz: yarın toplantıya gelemiyorum."
DRAFT = "Yarınki toplantıya katılamayacağımı bilgilerinize sunarım."


@pytest.mark.parametrize("stream", [False, True])
async def test_router_no_after_an_empty_prefetch_keeps_the_models_text(stream):
    """(a) always + boş ön arama + model metni + ön kontrol `HAYIR`: modelin metni gider, `not_found` yok."""
    model, client = ScriptedModel(answer(DRAFT), answer("HAYIR")), McpClient()
    out = await _runner(model, EmptySearch(), client).handle(
        CALLER, _body(stream=stream, messages=[{"role": "user", "content": REWRITE}]))
    text, meta = await _final(out, stream)
    assert text.strip() == DRAFT and "not_found" not in meta
    assert [s["tool"] for s in meta["steps"]] == ["search_documents"]        # ön arama koştu (always)
    (router_body,) = _routed_calls(model)
    assert "tools" not in router_body and REWRITE in str(router_body["messages"])


@pytest.mark.parametrize("router_reply, kept", [("HAYIR", True), ("EVET", False), ("Bilmiyorum", False)])
async def test_model_search_is_not_a_document_intent_and_the_router_is_asked(router_reply, kept):
    """(c, BB) Model kendisi `search_documents` çağırdı (boş; iki doküman okuması): ön kontrol yine bir kez sorulur.
    `HAYIR` modelin metnini bırakır; `EVET` ve anlaşılmayan cevap sabit "bulunamadı" (güvenli yön)."""
    model = ScriptedModel(tool_call("search_documents", {"query": "izin"}), answer(DRAFT), answer(router_reply))
    out = await _runner(model, EmptySearch(), McpClient()).handle(
        CALLER, _body(messages=[{"role": "user", "content": REWRITE}]))
    text, meta = out.body["choices"][0]["message"]["content"], out.body["metadata"]
    assert len(_routed_calls(model)) == 1 and len(model.calls) == 3
    assert [s["tool"] for s in meta["steps"]] == ["search_documents", "search_documents"]
    if kept:
        assert text == DRAFT and "not_found" not in meta
    else:
        assert text == assistants.NOT_FOUND_ANSWER and meta["not_found"]["reason"] == "no_match"


# chat-bicim-sonra biçimi (`evals/patterns/scenarios_retrieval.yaml`): tur 1 kaynaklı cevap, tur 2 biçim isteği
FORMAT_HISTORY = [{"role": "user", "content": "Mazeret izinleri neler?"},
                  {"role": "assistant", "content": "Mazeret izinleri: evlilikte üç gün, doğumda beş gün [1]."},
                  {"role": "user", "content": "Bunu madde madde ve daha kısa yazar mısın?"}]
BULLETS = "- Evlilik: 3 gün\n- Doğum: 5 gün"


@pytest.mark.parametrize("stream", [False, True])
async def test_format_request_after_a_sourced_answer_keeps_the_models_text_when_the_router_says_no(stream):
    """(BB) Boş ön arama, model kendisi arar (boş), maddeli metni yazar, ön kontrol `HAYIR` → modelin metni; ön kontrol
    gövdesinde önceki asistan cevabı var (cevap orada, dokümanda değil)."""
    model = ScriptedModel(tool_call("search_documents", {"query": "mazeret izinleri"}), answer(BULLETS), answer("HAYIR"))
    out = await _runner(model, EmptySearch(), McpClient()).handle(CALLER, _body(stream=stream, messages=FORMAT_HISTORY))
    text, meta = await _final(out, stream)
    assert text.strip() == BULLETS and "not_found" not in meta
    (router_body,) = _routed_calls(model)
    assert FORMAT_HISTORY[1]["content"] in str(router_body["messages"])
    assert FORMAT_HISTORY[2]["content"] in str(router_body["messages"])


async def test_router_is_asked_once_even_when_the_model_searches_twice():
    """(BB) Koşu başına en çok bir ön kontrol: model iki kez arasa da bitişten önce bir kez sorulur."""
    model = ScriptedModel(tool_call("search_documents", {"query": "izin"}, "c1"),
                          tool_call("search_documents", {"query": "izin süresi"}, "c2"), answer(DRAFT), answer("HAYIR"))
    out = await _runner(model, EmptySearch(), McpClient()).handle(
        CALLER, _body(messages=[{"role": "user", "content": REWRITE}]))
    assert len(_routed_calls(model)) == 1
    assert [s["tool"] for s in out.body["metadata"]["steps"]] == ["search_documents"] * 3
    assert out.body["choices"][0]["message"]["content"] == DRAFT


@pytest.mark.parametrize("mode, script, decisions", [
    (RetrievalMode.ROUTED, [answer("EVET"), answer("Genellikle 14 gündür."), answer("HAYIR")], 1),
    (RetrievalMode.AUTO, [tool_call("search_documents", {"query": "izin"}), answer("Genellikle 14 gündür."),
                          answer("HAYIR")], 0),
])
async def test_routed_and_auto_never_ask_the_guard_check(mode, script, decisions):
    """(d) routed (yönlendirici zaten `EVET` dedi) ve auto (ön arama yok): ön kontrol sorulmaz."""
    stored = replace(ALWAYS, definition=replace(ALWAYS_DEF, retrieval_mode=mode))
    model = ScriptedModel(*script)
    out = await _runner(model, EmptySearch(), McpClient(), stored).handle(CALLER, _body())
    assert len(_routed_calls(model)) == decisions and len(model.calls) == 2      # betiğin son `HAYIR`'ı tüketilmedi
    assert out.body["choices"][0]["message"]["content"] == assistants.NOT_FOUND_ANSWER


async def test_recovered_run_does_not_ask_the_guard_check(monkeypatch):
    """(e) Kurtarılan koşu: ön arama koşmaz, checkpoint'teki arama adımı ajanın ön araması sayılmaz → ön kontrol yok
    (betikteki `HAYIR` tüketilseydi cevap modelin metni olurdu)."""
    events = await _recovered(monkeypatch, assistants.DOCUMENT_ASSISTANT, EmptySearch(),
                              [answer("Genellikle yirmi gündür."), answer("HAYIR")])
    assert events[-1]["metadata"]["answer"] == assistants.NOT_FOUND_ANSWER


async def test_approval_resume_does_not_ask_the_guard_check():
    """(e) Onay devamı: ön arama koşmaz → ön kontrol yok."""
    from tests.modules.harness.test_mcp_write import ARGS, PORTAL, WRITE_DEF, Client, Pending, ask
    from tests.modules.harness.test_mcp_write import runner as write_runner
    always = replace(WRITE_DEF, tools=("search_documents",), retrieval_mode=RetrievalMode.ALWAYS)
    pending, client = Pending(), Client()
    out = await write_runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), always, client, pending).handle(
        PORTAL, ask())
    action_id = out.body["metadata"]["pending_action"]["id"]
    resumed = ScriptedModel(answer("SCRUM-12 açıldı."), answer("HAYIR"))
    done = await write_runner(resumed, always, client, pending).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert _routed_calls(resumed) == [] and done.body["choices"][0]["message"]["content"] == "SCRUM-12 açıldı."


async def test_guard_check_is_traced_with_phase_and_logged_without_content(caplog):
    """(g) Log `agent.grounding_route` içeriksiz (mode, search, reason); (h) koşu izinde `phase: "guard"` olayı."""
    engine = runner(ScriptedModel(answer(DRAFT), answer("HAYIR")), search=EmptySearch())._engine
    with caplog.at_level(logging.INFO, logger="hisar.agent"):
        result = await engine.run(RunContext(caller=CALLER), assistants.DOCUMENT_ASSISTANT,
                                  [{"role": "user", "content": REWRITE}], (COL,), None)
    assert result.answer == DRAFT and not result.not_found
    assert {"k": "route", "search": False, "reason": "model", "phase": "guard"} in result.trace
    (rec,) = [r for r in caplog.records if r.msg == "agent.grounding_route"]
    assert (rec.mode, rec.search, rec.reason) == ("always", False, "model")
    assert not [r for r in caplog.records if r.msg == "agent.retrieval_route"]     # RM ölçümünün logu karışmaz
    assert "toplantı" not in caplog.text and "HAYIR" not in caplog.text
