"""Gömülü pencere (`frame.js`) belirteci dolunca (docs/03 › Gömme, AHD adım 7): betik Node'da bütünüyle koşar; saat, ağ
ve üst sayfa sahtedir."""
import asyncio
import json
import shutil

import pytest

_HARNESS = """
var sent = [], posted = [], timers = [], ids = {}, onMessage = null, ORIGIN = "https://ik.firma.com"
var replies = JSON.parse(process.argv[1])
function node(tag) {
  var n = { tag: tag, kids: [], on: {}, textContent: "", value: "", className: "",
            setAttribute: function () {}, removeAttribute: function () {}, focus: function () {},
            addEventListener: function (name, run) { n.on[name] = run },
            querySelectorAll: function (name) { return all(n).filter(function (k) { return k.tag === name }) },
            appendChild: function (k) { n.kids.push(k); k.parent = n },
            insertBefore: function (k, ref) { n.kids.splice(n.kids.indexOf(ref), 0, k); k.parent = n },
            remove: function () { if (n.parent) n.parent.kids.splice(n.parent.kids.indexOf(n), 1); n.parent = null } }
  return n
}
function all(n) { return n.kids.reduce(function (out, k) { return out.concat([k], all(k)) }, []) }
function flat(n) { return n.textContent + n.kids.map(flat).join("") }
var document = { documentElement: { lang: "tr" }, createElement: node,
                 getElementById: function (id) { return ids[id] || (ids[id] = node(id)) } }
var location = { search: "?t=hes_eski", pathname: "/" }, history = { replaceState: function () {} }
var window = { addEventListener: function (_, run) { onMessage = run },
               parent: { postMessage: function (m) { posted.push(m.type) } } }
setTimeout = function (run, ms) { timers.push({ run: run, ms: ms }); return timers.length }
clearTimeout = function (id) { timers[id - 1].run = null }
var fetch = async function (path, options) {
  if (path === "/embed/v1/session") return { ok: true, json: async function () { return { allowed_origins: [ORIGIN] } } }
  var reply = replies.shift(), read = false
  sent.push({ token: options.headers.Authorization.slice(7), body: JSON.parse(options.body) })
  if (reply === "network") throw new TypeError("network")
  if (reply === "expired") {
    return { ok: false, json: async function () { return { error: { code: "embed_session_invalid" } } } }
  }
  return { ok: true, body: { getReader: function () { return { read: async function () {
    if (Array.isArray(reply)) {                                   // ham parçalar; bitince akış açık kalır
      if (!reply.length) return new Promise(function () {})
      return { value: new TextEncoder().encode(reply.shift()) }
    }
    if (read) return { done: true }
    read = true
    return { value: new TextEncoder().encode("data: " + JSON.stringify(reply) + "\\n\\n") } } } } } }
}
function settle() { return new Promise(function (ok) { setImmediate(function () { setImmediate(ok) }) }) }
var act = {
  say: function (text) { ids.q.value = text; ids.form.on.submit({ preventDefault: function () {} }) },
  token: function (value) { onMessage({ source: window.parent, origin: ORIGIN,
                                        data: { type: "hisar:token", token: value } }) },
  wait: function (ms) { timers.forEach(function (t) { if (t.run && t.ms <= ms) { var r = t.run; t.run = null; r() } }) },
  press: function (i) { var b = ids.log.querySelectorAll("button")[i]; if (!b.disabled) b.on.click() },
}
function view() {
  return { sent: sent, posted: posted, open: !ids.send.disabled && !ids.q.disabled,
           log: ids.log.kids.map(function (k) { return [k.className, flat(k)] }),
           cards: ids.log.kids.filter(function (k) { return k.className === "approval" }).map(function (c) {
             return { parts: c.kids.map(function (k) { return k.className || k.tag }),
                      pressable: c.querySelectorAll("button").every(function (b) { return !b.disabled }) } }) }
}
async function play(steps) {
  await settle()
  for (var step of steps) { act[step[0]](step[1]); await settle() }
  process.stdout.write(JSON.stringify(view()))
}
"""

_DONE = {"type": "done", "answer": "Tamam."}
_CARD = {"type": "done", "answer": "Onayını bekliyorum.",
         "pending_action": {"id": "a1", "tool": "izin_ac", "arguments": {"gun": 3}, "outcome_unknown_before": True}}
_EXPIRED = ["msg err", "Oturumun süresi doldu. Sayfayı yenile."]
_PARTS = ["approval-title", "approval-warning", "dl", "approval-actions"]
_ASKED = [{"role": "user", "content": "izin aç"}]


async def _play(client, replies, *steps):
    js = (await client.get("/embed/v1/frame.js")).text
    script = f"{_HARNESS};{js}\nplay(JSON.parse(process.argv[2]))"
    node = shutil.which("node")
    assert node, "node gerekli (pyright kapısıyla aynı araç)"
    proc = await asyncio.create_subprocess_exec(node, "-e", script, json.dumps(replies), json.dumps(steps),
                                                stdout=asyncio.subprocess.PIPE)
    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    assert proc.returncode == 0
    return json.loads(stdout)


@pytest.mark.parametrize(("button", "decision"), [(0, "approve"), (1, "reject")])
async def test_decision_is_resent_once_with_the_new_token(client, button, decision):
    seen = await _play(client, [_CARD, "expired", _DONE], ("say", "izin aç"), ("press", button),
                       ("token", "hes_yeni"), ("token", "hes_yeni2"), ("wait", 6000))
    _, refused, again = seen["sent"]
    assert (refused["token"], again["token"]) == ("hes_eski", "hes_yeni")
    assert again["body"] == refused["body"] == {"messages": _ASKED, "action": {"id": "a1", "decision": decision}}
    assert seen["posted"] == ["hisar:token-expired"] and seen["open"]
    assert seen["cards"] == [{"parts": ["approval-title", "dl", "approval-actions", "approval-done"],
                              "pressable": False}]
    assert _EXPIRED not in seen["log"]


async def test_question_is_resent_once_with_the_new_token(client):
    seen = await _play(client, ["expired", _DONE, _DONE], ("say", "izin aç"), ("token", "hes_yeni"),
                       ("token", "hes_yeni2"), ("say", "sonra"))
    refused, again, later = seen["sent"]
    assert again == {"token": "hes_yeni", "body": refused["body"]}
    assert later == {"token": "hes_yeni2", "body": {"messages": [
        *_ASKED, {"role": "assistant", "content": "Tamam."}, {"role": "user", "content": "sonra"}]}}


async def test_question_is_dropped_when_no_token_arrives_in_time(client):
    """Süre dolunca kutu açılır, soru geçmişten çıkar; geç gelen belirteç hiçbir şey göndermez."""
    waiting = await _play(client, ["expired"], ("say", "izin aç"), ("wait", 5999))
    assert not waiting["open"] and _EXPIRED not in waiting["log"]
    seen = await _play(client, ["expired", _DONE], ("say", "izin aç"), ("wait", 6000), ("token", "hes_gec"))
    assert len(seen["sent"]) == 1 and seen["open"] and seen["log"][-1] == _EXPIRED
    seen = await _play(client, ["expired", _DONE], ("say", "eski"), ("wait", 6000), ("token", "hes_gec"),
                       ("say", "izin aç"))
    assert seen["sent"][1:] == [{"token": "hes_gec", "body": {"messages": _ASKED}}]


async def test_decision_is_dropped_when_no_token_arrives_in_time(client):
    """Kart uyarısıyla geri gelir (CY2); geç belirteç kararı göndermez, ziyaretçi yeniden karar verir."""
    steps = [("say", "izin aç"), ("press", 0), ("wait", 6000), ("token", "hes_gec")]
    seen = await _play(client, [_CARD, "expired", _DONE], *steps)
    assert len(seen["sent"]) == 2 and seen["open"] and seen["log"][-1] == _EXPIRED
    assert seen["cards"] == [{"parts": _PARTS, "pressable": True}]
    seen = await _play(client, [_CARD, "expired", _DONE], *steps, ("press", 1))
    assert seen["sent"][2] == {"token": "hes_gec", "body": {
        "messages": _ASKED, "action": {"id": "a1", "decision": "reject"}}}


async def test_second_invalid_token_is_not_retried(client):
    """Eski belirteci döndüren sayfa döngü açmaz; soru düşer, kart uyarısıyla geri gelir."""
    seen = await _play(client, ["expired", "expired", _DONE], ("say", "eski"), ("token", "hes_eski"),
                       ("token", "hes_yeni"), ("wait", 6000), ("say", "izin aç"))
    assert [s["body"]["messages"][0]["content"] for s in seen["sent"]] == ["eski", "eski", "izin aç"]
    assert len(seen["sent"][2]["body"]["messages"]) == 1 and seen["posted"] == ["hisar:token-expired"]
    seen = await _play(client, [_CARD, "expired", "expired"], ("say", "izin aç"), ("press", 0),
                       ("token", "hes_eski"), ("token", "hes_yeni"), ("wait", 6000))
    assert len(seen["sent"]) == 3 and seen["open"] and seen["log"][-1] == _EXPIRED
    assert seen["cards"] == [{"parts": _PARTS, "pressable": True}]


async def test_token_without_a_waiting_request_sends_nothing(client):
    seen = await _play(client, [_CARD], ("token", "hes_a"), ("say", "izin aç"), ("token", "hes_b"))
    assert [s["token"] for s in seen["sent"]] == ["hes_a"]
    assert seen["cards"] == [{"parts": _PARTS, "pressable": True}]


async def test_other_card_cannot_be_pressed_while_a_request_waits(client):
    seen = await _play(client, [_CARD, "expired", _DONE], ("say", "izin aç"), ("say", "başka soru"), ("press", 0),
                       ("token", "hes_yeni"))
    assert [s["body"].get("action") for s in seen["sent"]] == [None] * 3
    assert seen["cards"] == [{"parts": _PARTS, "pressable": True}]


@pytest.mark.parametrize("failure", ["network", {"type": "delta", "text": "Yarım"}])
async def test_network_error_and_cut_stream_are_not_resent(client, failure):
    seen = await _play(client, [_CARD, failure], ("say", "izin aç"), ("press", 0), ("token", "hes_yeni"),
                       ("wait", 6000))
    assert len(seen["sent"]) == 2 and seen["posted"] == [] and not seen["cards"][0]["pressable"]


async def test_empty_answer_with_a_file_leaves_no_bubble_and_no_history(client):
    """Boş ileti geçmişe girseydi sonraki soru 422 alırdı (`ChatMessageIn.content` en az 1 karakter)."""
    empty = {"type": "done", "answer": "", "files": [{"id": "f1", "name": "rapor.docx"}]}
    seen = await _play(client, [empty, _DONE], ("say", "rapor yaz"), ("say", "sonra"))
    assert seen["log"] == [["msg user", "rapor yaz"], ["files", "İndir: rapor.docx"], ["msg user", "sonra"],
                           ["msg bot", "Tamam."]]
    assert seen["sent"][1]["body"]["messages"] == [{"role": "user", "content": "rapor yaz"},
                                                   {"role": "user", "content": "sonra"}]


@pytest.mark.parametrize(("frames", "shown"), [
    (['data: {"type": "queued", "position": 3}\n\n'],
     "Şu an yoğun; sıradasın (3. sıra). Sıran gelince kendiliğinden başlar."),
    (['data: {"type": "queued", "position": 1}\n\n', ": bekliyor\n\n", 'data: {"type": "queued", "position": 0}\n\n'],
     "Araç kullanıyor…"),
])
async def test_queue_text_ends_when_the_turn_comes(client, frames, shown):
    """CAK: `position: 0` = sıra geldi; yazı komut boyunca "sıradasın"da kalmaz. SSE yorum satırı atlanır."""
    seen = await _play(client, [frames], ("say", "topla"))
    assert seen["log"] == [["msg user", "topla"], ["typing", shown]]


async def test_queue_after_answer_text_leaves_the_answer_alone(client):
    frames = ['data: {"type": "delta", "text": "Topluyorum."}\n\n', 'data: {"type": "queued", "position": 2}\n\n',
              'data: {"type": "queued", "position": 0}\n\n', 'data: {"type": "delta", "text": " Bitti."}\n\n']
    seen = await _play(client, [frames], ("say", "topla"))
    assert seen["log"] == [["msg user", "topla"], ["msg bot", "Topluyorum. Bitti."]]
