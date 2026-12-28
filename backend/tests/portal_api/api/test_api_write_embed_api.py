"""HTTP sözleşmesi (ADR-046): asistanın API'de yazma kipleri, gömülü pencerede onaylı yazma (ziyaretçi kimliği),
pencerede onay iletimi ve üretilen dosyayı indirme."""
import asyncio
import json
import shutil
from uuid import uuid4

import pytest
from langgraph_sdk.schema import StreamPart

from hisar_core.errors import AppError
from modules.conversations.adapters.agent_client import AgentServiceClient
from modules.conversations.contract import ChatAnswer, ChatFile, ChatProgress, ChatStep, ChatUsage, PendingActionInfo
from modules.harness.adapters.http_runs import agent_error
from tests.contracts.core.fakes import now
from tests.modules.conversations.test_agent_client import StubRuns

from .conftest import CSRF
from .test_assistants_api import _setup
from .test_embed_api import ORIGIN, _ready, _session
from .test_mcp_api import _approve, _connect

DEF = {"model": "strong", "system_prompt": "İK asistanı.", "tools": [], "mcp": ["ik-sistemi"], "mcp_write": True}


async def _write_assistant(client, idp, world, mcp_gw, resolver, **over):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    await client.put(f"/mcp/connections/{c['id']}/tools",
                     json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]}, headers=CSRF)
    r = await client.post("/assistants", json={"name": "İK yazma", "definition": DEF | over}, headers=CSRF)
    return t, r


async def test_api_write_modes_validate_auto_list(client, idp, world, mcp_gw, resolver):
    _, r = await _write_assistant(client, idp, world, mcp_gw, resolver, api_write="auto",
                                  api_auto_tools=["baska_arac"])
    assert r.json()["error"]["code"] == "validation_error"                    # listede tanınmayan araç
    r = await client.post("/assistants", json={"name": "İK yazma 2", "definition": DEF | {
        "api_write": "auto", "api_auto_tools": ["izin_talebi_olustur"]}}, headers=CSRF)
    assert r.status_code == 201, r.text
    d = r.json()["definition"]
    assert (d["api_write"], d["api_auto_tools"]) == ("auto", ["izin_talebi_olustur"])
    r = await client.post("/assistants", json={"name": "İK yazma 3", "definition": DEF | {
        "mcp_write": False, "api_write": "approve"}}, headers=CSRF)
    assert r.json()["definition"]["api_write"] == "off"                       # onaylı yazma kapalıysa API'de de yok


async def test_embed_write_needs_assistant_write_and_visitor(client, idp, world, mcp_gw, resolver, gateway,
                                                             assistants, sandbox_files):
    t, r = await _write_assistant(client, idp, world, mcp_gw, resolver)
    a = r.json()
    await client.post(f"/assistants/{a['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    url = f"/assistants/{a['id']}/embed"
    r = await client.put(url, json={"enabled": True, "allowed_origins": [ORIGIN], "write_enabled": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["write_enabled"] is True
    key = (await client.post("/api-keys", json={"name": "ik-uygulamasi"}, headers=CSRF)).json()["key"]
    bad = await _session(client, key, a["slug"], user={"id": "boşluk var"})
    assert bad.json()["error"]["code"] == "validation_error"
    anon = (await _session(client, key, a["slug"])).json()["token"]
    named = (await _session(client, key, a["slug"], user={"id": "P-1002", "name": "Ayşe"})).json()["token"]

    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}]},
                      headers={"Authorization": f"Bearer {anon}"})
    meta = assistants.calls[-1]["metadata"]
    assert "hisar_embed_write" not in meta and "hisar_embed_user" not in meta and meta["hisar_embed_session"]

    aid = uuid4()
    assistants.next_answers = [ChatAnswer("Onayın gerekiyor.", (), (), ChatUsage(1, 1), pending_action=PendingActionInfo(
        aid, "İK sistemi", "izin_talebi_olustur", {"gun": 3}, now()))]
    r = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}]},
                          headers={"Authorization": f"Bearer {named}"})
    meta = assistants.calls[-1]["metadata"]
    assert meta["hisar_embed_write"] is True and meta["hisar_embed_user"] == "P-1002"
    assert r.json()["pending_action"]["tool"] == "izin_talebi_olustur"
    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "izin aç"}],
                                              "action": {"id": str(aid), "decision": "approve"}},
                      headers={"Authorization": f"Bearer {named}"})
    assert assistants.calls[-1]["metadata"]["hisar_action"] == {"id": str(aid), "decision": "approve"}

    # Asistanda onaylı yazma kapatılınca pencerede yazma açılamaz
    r = await client.post("/assistants", json={"name": "Okuma", "definition": DEF | {"mcp_write": False}},
                          headers=CSRF)
    b = r.json()
    await client.post(f"/assistants/{b['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    r = await client.put(f"/assistants/{b['id']}/embed",
                         json={"enabled": True, "allowed_origins": [ORIGIN], "write_enabled": True}, headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"


async def test_embed_file_download_only_for_its_session_or_visitor(client, idp, world, mcp_gw, resolver, gateway,
                                                                    assistants, sandbox_files):
    from apps.portal_api.views.embed import token_digest
    from modules.harness.contract import GeneratedFile
    t, r = await _write_assistant(client, idp, world, mcp_gw, resolver)
    a = r.json()
    await client.post(f"/assistants/{a['id']}/publish", json={"note": "İlk"}, headers=CSRF)
    await client.put(f"/assistants/{a['id']}/embed", json={"enabled": True, "allowed_origins": [ORIGIN]}, headers=CSRF)
    key = (await client.post("/api-keys", json={"name": "app"}, headers=CSRF)).json()["key"]
    token = (await _session(client, key, a["slug"])).json()["token"]
    other = (await _session(client, key, a["slug"])).json()["token"]
    sid = (token_digest(token) or "")[:16]
    from datetime import timedelta
    fid = uuid4()
    f = GeneratedFile(fid, f"embedsess:{sid}", a["slug"], "rapor.xlsx", 4,
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"generated/{t.id}/{fid}",
                      now(), now() + timedelta(days=7))
    world.__dict__.setdefault("generated_files", {})[fid] = (t.id, f)
    sandbox_files.generated[f.object_key] = b"XLSX"
    r = await client.get(f"/embed/v1/files/{fid}", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.content == b"XLSX" and r.headers["content-disposition"].startswith("attachment")
    r = await client.get(f"/embed/v1/files/{fid}", headers={"Authorization": f"Bearer {other}"})
    assert r.json()["error"]["code"] == "file_not_found"                     # başka oturum
    # Pencere yanıtında dosya kartı
    assistants.next_answers = [ChatAnswer("Hazır.", (), (), ChatUsage(1, 1),
                                          files=(ChatFile(fid, "rapor.xlsx", 4, "application/x"),))]
    r = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "rapor"}]},
                          headers={"Authorization": f"Bearer {token}"})
    assert r.json()["files"] == [{"id": str(fid), "name": "rapor.xlsx", "size": 4}]


@pytest.mark.parametrize("warned", [True, False])
async def test_unknown_outcome_warning_reaches_the_embed_window(client, idp, world, gateway, assistants, warned):
    """CY2 D1 / A7: uyarı pencerenin akışsız ve akışlı yanıtında aynı biçimde; uyarı yoksa alan hiç yoktur."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    card = PendingActionInfo(uuid4(), "İK sistemi", "izin_talebi_olustur", {"gun": 3}, now(),
                             outcome_unknown_before=warned)
    answer = ChatAnswer("Onayın gerekiyor.", (), (), ChatUsage(1, 1), pending_action=card)
    assistants.next_answers = [answer, answer]
    msg = {"messages": [{"role": "user", "content": "izin aç"}]}
    plain = (await client.post("/embed/v1/chat", json=msg, headers=auth)).json()["pending_action"]
    r = await client.post("/embed/v1/chat/stream", json=msg, headers=auth)
    done = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")][-1]["pending_action"]
    expected = True if warned else "yok"
    assert [c.get("outcome_unknown_before", "yok") for c in (plain, done)] == [expected, expected]


_DOM = """
function el(tag) {
  return { tag: tag, kids: [], textContent: "", setAttribute: function () {},
           addEventListener: function (_, run) { this.click = run },
           querySelectorAll: function () { return this.kids },
           appendChild: function (k) { k.parent = this; this.kids.push(k) },
           remove: function () { this.parent.kids.splice(this.parent.kids.indexOf(this), 1) } }
}
var log = el("div")
var asked = [], send = { disabled: false }
function ask(action) { asked.push(action.decision) }
function seen() {
  return log.kids.map(function (c) { return c.kids.map(function (k) { return [k.className || k.tag, flat(k)] }) })
}
function flat(n) { return n.textContent + n.kids.map(flat).join("") }
"""


@pytest.mark.parametrize(("lang", "text"), [
    ("tr", "Bu işlem daha önce yapılmış olabilir. Önceki deneme zaman aşımına uğradı, sistemden cevap gelmedi."),
    ("en", "This action may have already been done. The previous attempt timed out and the system did not respond."),
])
async def test_frame_card_shows_unknown_outcome_warning_until_the_decision(client, lang, text):
    """CY2 D1 / A7: `frame.js` kartı gerçekten çizer; uyarı başlık ile alanlar arasında, yalnız alan `true` iken."""
    js = (await client.get("/embed/v1/frame.js")).text
    script = (_DOM + 'var document = { documentElement: { lang: process.argv[1] }, createElement: el }\n'
              + js[js.index("  var EN = "):js.index("  var log = ")]
              + js[js.index("  function line("):js.index("  /* Üretilen dosyalar")]
              + "JSON.parse(process.argv[2]).forEach(approvalCard)\n"
              + "var before = seen()\n"
              + "log.kids.forEach(function (c, i) { c.kids[c.kids.length - 1].kids[i % 2].click() })\n"
              + "process.stdout.write(JSON.stringify([before, seen(), asked]))")
    base = {"id": "1", "connection": "İK", "tool": "izin", "arguments": {"gun": 3}}
    risky = base | {"outcome_unknown_before": True}
    actions = [risky, risky, base, base | {"outcome_unknown_before": "true"}]
    node = shutil.which("node")
    assert node, "node gerekli (pyright kapısıyla aynı araç)"
    proc = await asyncio.create_subprocess_exec(node, "-e", script, lang, json.dumps(actions),
                                                stdout=asyncio.subprocess.PIPE)
    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    assert proc.returncode == 0
    (warned, _, *others), decided, asked = json.loads(stdout)
    assert [name for name, _ in warned] == ["approval-title", "approval-warning", "dl", "approval-actions"]
    assert warned[1][1] == text
    # Karar verilince (onay ya da vazgeçme) uyarı kalkar, portal kartıyla aynı
    assert asked == ["approve", "reject"] * 2
    assert all([name for name, _ in c] == ["approval-title", "dl", "approval-actions", "approval-done"] for c in decided)
    assert all([name for name, _ in c] == ["approval-title", "dl", "approval-actions"] for c in others)


@pytest.mark.parametrize("issue", ["done", "no_reply"])
async def test_stream_error_frame_carries_the_write_row_only(client, idp, world, gateway, assistants, monkeypatch,
                                                             issue):
    """CY2 Y7: yazmadan sonra hata alan pencere akışı `write` satırını taşır; öteki ayrıntı ve iç ileti süzülür."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    write = {"field": "write", "issue": issue}

    async def fails(*_args, **_kwargs):
        yield ChatProgress(ChatStep("izin_talebi_olustur", {}, True))
        raise AppError("model_timeout", 504, "iç ileti", [{"field": "rule", "issue": "X"}, write])

    monkeypatch.setattr(assistants, "stream", fails)
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "izin aç"}]},
                          headers=auth)
    assert json.loads(r.text.split("\n\n")[-2][6:]) == {"type": "error", "code": "model_timeout", "details": [write]}


async def test_write_row_reaches_the_window_when_the_code_changes(client, idp, world, gateway, assistants, monkeypatch):
    """agent-service hatası gerçek aktarımdan geçer: kod `assistant_unavailable` olur, `write` satırı pencereye ulaşır."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    write = {"field": "write", "issue": "no_reply"}
    details = [{"field": "rule", "issue": "X"}, write]
    agent = AgentServiceClient(StubRuns(parts=[
        StreamPart("messages", [{"content": "Açıyorum"}, {}]),
        StreamPart("error", {"error": "internal_error", "message": "iç ileti", "details": details})]))
    monkeypatch.setattr(assistants, "stream", agent.stream)
    body = {"messages": [{"role": "user", "content": "izin aç"}]}
    r = await client.post("/embed/v1/chat/stream", json=body, headers=auth)
    assert json.loads(r.text.split("\n\n")[-2][6:]) == {"type": "error", "code": "assistant_unavailable",
                                                        "details": [write]}
    failed = agent_error(502, {"error": {"code": "empty_answer", "message": "x", "details": details}})
    monkeypatch.setattr(assistants, "ask", AgentServiceClient(StubRuns(error=failed)).ask)
    r = await client.post("/embed/v1/chat", json=body, headers=auth)
    assert (r.status_code, r.headers["x-should-retry"]) == (502, "false")
    assert (r.json()["error"]["code"], r.json()["error"]["details"]) == ("assistant_unavailable", [write])


_WINDOW = """
var ids = {}, sent = false
var document = { documentElement: { lang: process.argv[1] }, createElement: page, getElementById: function (id) {
  return ids[id] || (ids[id] = page(id)) } }
function page(tag) {
  var n = { tag: tag, kids: [], on: {}, textContent: "", value: "Aç", setAttribute: function () {}, focus: function () {},
            removeAttribute: function () {}, addEventListener: function (name, run) { n.on[name] = run },
            appendChild: function (k) { n.kids.push(k); k.parent = n },
            remove: function () { if (n.parent) n.parent.kids.splice(n.parent.kids.indexOf(n), 1) } }
  return n
}
var location = { search: "?t=hes_x", pathname: "/" }, history = { replaceState: function () {} }
var window = { addEventListener: function () {} }
var fetch = async function (path) {
  if (path === "/embed/v1/session") return { ok: true, json: async function () { return {} } }
  return { ok: true, body: { getReader: function () { return { read: async function () {
    if (sent) return { done: true }
    sent = true
    return { value: new TextEncoder().encode("data: " + process.argv[2] + "\\n\\n") } } } } } }
}
"""


async def _shown(client, lang, **error):
    """`frame.js` bütünüyle koşar; hata olayından sonra pencerede görünen hata kutuları."""
    js = (await client.get("/embed/v1/frame.js")).text
    script = (_WINDOW + ";" + js + "\ndocument.getElementById('form').on.submit({ preventDefault: function () {} })\n"
              + "setTimeout(function () { process.stdout.write(JSON.stringify(document.getElementById('log').kids"
              + ".filter(function (k) { return k.className === 'msg err' })"
              + ".map(function (k) { return k.textContent }))) }, 50)")
    node = shutil.which("node")
    assert node, "node gerekli (pyright kapısıyla aynı araç)"
    proc = await asyncio.create_subprocess_exec(node, "-e", script, lang, json.dumps({"type": "error"} | error),
                                                stdout=asyncio.subprocess.PIPE)
    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    assert proc.returncode == 0
    return json.loads(stdout)


@pytest.mark.parametrize(("lang", "issue", "text"), [
    ("tr", "done", "İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme."),
    ("tr", "no_reply", "Sistemden cevap gelmedi, işlem yapılmış olabilir. Aynı işlemi hemen yeniden isteme."),
    ("en", "done", "The action was done, but something went wrong afterwards. Don't request the same action again."),
    ("en", "no_reply", "The system did not respond; the action may have been done. Don't request it again right away."),
])
async def test_frame_says_what_happened_to_the_write_when_the_answer_fails(client, lang, issue, text):
    """CY2 Y7: `frame.js` bütünüyle koşar. Genel "tekrar dene" metni yerine yazmanın sonucu gösterilir; kurumun ret
    metni aynen kalır, sonuç ayrı kutudadır; yazmasız hata bugünkü gibi."""
    write, tenant = {"field": "write", "issue": issue}, {"field": "message", "issue": "tenant"}
    assert await _shown(client, lang, code="model_timeout", details=[write]) == [text]
    assert await _shown(client, lang, code="content_blocked", message="Kurum metni.",
                        details=[tenant, {"field": "side", "issue": "output"}, write]) == ["Kurum metni.", text]
    (plain,) = await _shown(client, lang, code="model_timeout")
    assert plain in ("Bir sorun oluştu; tekrar dene.", "Something went wrong; try again.")


_RULES = {"tr": " Bu kuralları asistanı sunan kurum belirler.",
          "en": " The organization providing this assistant sets these rules."}


@pytest.mark.parametrize(("lang", "code", "side", "after", "plain"), [
    ("tr", "content_blocked", "output", "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi.",
     "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin."),
    ("tr", "content_blocked", "input", "Mesajın güvenlik kurallarına takıldı.",
     "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin."),
    ("tr", "content_blocked", None, "İleti güvenlik kurallarına takıldı.",
     "İleti güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin."),
    ("tr", "rate_limited", None, "Çok hızlı soruyorsun.", "Çok hızlı soruyorsun; biraz bekleyip tekrar dene."),
    ("en", "content_blocked", "output", "The assistant's answer was blocked by security rules and wasn't shown.",
     "The assistant's answer was blocked by security rules and wasn't shown. Try rephrasing your question."),
    ("en", "content_blocked", "input", "Your message was blocked by security rules.",
     "Your message was blocked by security rules and wasn't sent to the assistant. Edit your message and send it again."),
    ("en", "content_blocked", None, "The message was blocked by security rules.",
     "The message was blocked by security rules. Change the content and try again."),
    ("en", "rate_limited", None, "You're asking too fast.", "You're asking too fast; wait a moment and try again."),
])
async def test_frame_does_not_suggest_retrying_after_a_write(client, lang, code, side, after, plain):
    """KDT madde 6: yazmadan sonra ileti yalnız ne olduğunu söyler ("Aynı işlemi yeniden isteme" ile çelişmez);
    yazmasız metin aynen kalır."""
    rules = _RULES[lang] if code == "content_blocked" else ""
    sides = [{"field": "side", "issue": side}] if side else []
    for issue in ("done", "no_reply"):
        first, second = await _shown(client, lang, code=code, details=[*sides, {"field": "write", "issue": issue}])
        assert first == after + rules
        assert second.startswith(("İşlem yapıldı", "Sistemden cevap gelmedi", "The action was done", "The system did"))
    assert await _shown(client, lang, code=code, details=sides) == [plain + rules]
