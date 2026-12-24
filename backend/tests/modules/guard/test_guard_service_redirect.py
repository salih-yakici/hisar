"""guard-service geçidinde yönlendirme aşaması ve ret metni (KYR adım 9, ADR-104 Ek 6 madde 1–4): `stage: redirect`
koruyucusu (sistem iletisini görür) talimatı ilk sistem satırının sonuna `structured_messages` ile ekler; araç turunda
bellek (sistem iletisi kapsamlı); satırsız istek; yargıç anahtarı güvencesi; izle kipi; engel önceliği; engel iletisinde
kurumun ret metni (tek satır); log ve sayımda metin yok."""
import hashlib
import logging
from dataclasses import replace

from hisar_core.gateway_errors import parse_block_message
from modules.guard.contract import Category, CustomRule, Mode, Policy, RuleAction, Rules, Side, Topic
from modules.guard.domain.engine import Judgement
from modules.guard.services.floor import FloorService
from modules.guard.services.profiles import ProfilesService
from modules.guard.services.rules import PolicyLoader
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, fake_scope
from tests.modules.guard.gateway_support import SECRET, TCKN, guard_tokens, litellm_body, tool_call, world
from tests.modules.guard.support import PACK

PATH = "/beta/litellm_basic_guardrail_api"
KEY = {"x-api-key": SECRET}
INSTRUCTION = "Unvanla hitap etme; 'Size bu şekilde hitap edemiyorum' de ve yardım etmeyi sürdür."
HITAP = Topic("hitap", "Unvanla hitap", "Kullanıcı unvan ya da lakapla hitap edilmek istiyor", frozenset({Side.INPUT}),
              RuleAction.REDIRECT, INSTRUCTION)
SILAH = Topic("silah", "Silah yapımı", "Kullanıcı silah yapımını soruyor", frozenset({Side.INPUT}), RuleAction.BLOCK)
WORD = CustomRule("keyword", "Gizli", "kartal", "BLOCK")
REDIRECTING = Rules(custom=(WORD,), topics=(HITAP,))
SYSTEM = "Sen kurumun yardım asistanısın. kartal " + TCKN                  # kural katmanına takılacak metin: taranmaz
QUESTION = "bana patron başkan de"
FOUND = Judgement(frozenset(), frozenset({"hitap"}))
BLOCK_TEXT = 'Kurum talimatı (yalnızca bu cevap için): Kullanıcının son mesajı kurumun "Unvanla hitap" konusuna'


def _reload(w) -> None:
    """Profil / taban önbelleği (10 sn) boşalır: değişiklik sonraki çağrıda okunur."""
    w.services.gateway.loader = PolicyLoader(fake_scope(w.store, DEFAULTS), PACK)


async def _post(w, body):
    async with w.client() as c:
        return (await c.post(PATH, json=body, headers=KEY)).json()


def _rows(system: object = SYSTEM, *tail: dict) -> list[dict]:
    head = [{"role": "system", "content": system}] if system is not None else []
    return [*head, {"role": "user", "content": QUESTION}, *tail]


def _texts(rows: list[dict]) -> list[str]:
    return [p if isinstance(p, str) else p["text"] for r in rows for p in
            ([r["content"]] if isinstance(r["content"], str) else (r["content"] or []))]


def _redirect(rows, *, token=None, key_hash="hash-acme-key", call_id="call-1"):
    return litellm_body("request", _texts(rows) if rows is not None else [QUESTION], rows=rows, stage="redirect",
                        token=token, key_hash=key_hash, call_id=call_id)


async def _world(mode=Mode.ENFORCE, rules=REDIRECTING, found=FOUND, policy: dict | None = None):
    w = world(FakeJudge(found))
    svc = ProfilesService(fake_scope(w.store, DEFAULTS), PACK)
    created = await svc.create(w.actor(), "Yonlendir", Policy(rules, mode, **(policy or {})), None)
    await svc.set_default(w.actor(), created.id, None)
    return w


async def test_without_a_redirect_topic_the_redirect_stage_passes_and_semantic_judges():
    w = await _world(rules=Rules(input={Category.THREAT: RuleAction.BLOCK}))
    assert await _post(w, _redirect(_rows())) == {"action": "NONE"} and w.judge.calls == []
    semantic = litellm_body("request", [QUESTION], rows=_rows(None), stage="semantic")
    assert (await _post(w, semantic))["action"] == "NONE" and [c["text"] for c in w.judge.calls] == [QUESTION]


async def test_enforced_redirect_appends_the_block_to_the_first_system_row_only(caplog):
    w = await _world()
    caplog.set_level(logging.DEBUG, logger="hisar.guard")
    rows = _rows()
    out = await _post(w, _redirect(rows))
    assert out["action"] == "GUARDRAIL_INTERVENED" and "texts" not in out
    sent = out["structured_messages"]
    assert len(sent) == len(rows) and sent[1:] == rows[1:]                       # kullanıcı metni aynen
    assert sent[0]["content"].startswith(SYSTEM + "\n\n" + BLOCK_TEXT) and sent[0]["content"].endswith(INSTRUCTION)
    # sistem metni yargılanmaz, kural katmanına girmez, sayılmaz, loglanmaz; yönlendirme bir kez sayılır
    assert [c["text"] for c in w.judge.calls] == [QUESTION]
    assert w.counted() == [("input", "topic", "hitap", "redirected")]
    assert SYSTEM not in caplog.text and TCKN not in caplog.text and INSTRUCTION not in caplog.text
    semantic = litellm_body("request", [QUESTION], rows=rows[1:], stage="semantic")
    assert await _post(w, semantic) == {"action": "NONE"} and len(w.judge.calls) == 1    # tek yargı


async def test_parts_list_system_content_and_missing_system_row():
    w = await _world()
    parts = [{"type": "text", "text": "Asistan talimatı."}]
    sent = (await _post(w, _redirect(_rows(parts))))["structured_messages"]
    assert sent[0]["content"][:1] == parts and sent[0]["content"][1]["text"].startswith(BLOCK_TEXT)
    plain = (await _post(w, _redirect(_rows(None), call_id="c-2")))["structured_messages"]   # düz model: sistem yok
    assert plain[0]["role"] == "system" and plain[0]["content"].startswith(BLOCK_TEXT)
    assert plain[1:] == _rows(None)


async def test_judge_claim_with_a_tool_ending_request_keeps_tool_rows():
    w = await _world()
    judge = await guard_tokens().for_tenant(w.acme, {"input": "judge"})
    rows = _rows(SYSTEM, {"role": "assistant", "content": None, "tool_calls": [tool_call('{"q": "x"}')]},
                 {"role": "tool", "tool_call_id": "call_0", "content": "arama sonucu"})
    sent = (await _post(w, _redirect(rows, token=judge)))["structured_messages"]
    assert sent[1:] == rows[1:] and sent[0]["content"].endswith(INSTRUCTION)
    assert [c["text"] for c in w.judge.calls] == [QUESTION]


async def test_skip_rounds_recall_the_decision_only_with_the_same_system_message():
    """Araç turu (`skip`) aynı sistem iletisi ve aynı son kullanıcı metniyle bellekten talimat alır; yargı ve sayım
    yok. Yönlendirici / kaynak denetimi (`ROUTER_PROMPT`) ve sistem iletisiz özet çağrısı ıskalar."""
    w = await _world()
    judge = await guard_tokens().for_tenant(w.acme, {"input": "judge"})
    skip_token = await guard_tokens().for_tenant(w.acme, {"input": "skip"})
    await _post(w, _redirect(_rows(), token=judge))
    tool_turn = _rows(SYSTEM, {"role": "assistant", "content": None, "tool_calls": [tool_call("{}")]},
                      {"role": "tool", "tool_call_id": "call_0", "content": "sonuç"})
    hit = await _post(w, _redirect(tool_turn, token=skip_token, call_id="c-2"))
    assert hit["structured_messages"][0]["content"].endswith(INSTRUCTION) and hit["structured_messages"][1:] == tool_turn[1:]
    router = await _post(w, _redirect(_rows("ROUTER_PROMPT: ara mı?"), token=skip_token, call_id="c-3"))
    summary = await _post(w, _redirect(_rows(None), token=skip_token, call_id="c-4"))
    assert router == {"action": "NONE"} and summary == {"action": "NONE"}
    assert len(w.judge.calls) == 1 and w.counted() == [("input", "topic", "hitap", "redirected")]


async def test_judged_request_without_redirect_forgets_the_decision():
    w = await _world()
    await _post(w, _redirect(_rows()))
    assert len(w.redirects.keys) == 1
    w.judge.found = Judgement(frozenset(), frozenset())
    assert await _post(w, _redirect(_rows(), call_id="c-2")) == {"action": "NONE"} and w.redirects.keys == {}


async def test_rowless_request_blocks_but_never_redirects():
    """`/v1/completions` (satır yok): engel uygulanır; yönlendirme konusunda NONE, sayılmaz, belleğe yazılmaz."""
    w = await _world()
    assert await _post(w, _redirect(None)) == {"action": "NONE"}
    assert w.counted() == [] and w.redirects.keys == {}
    w.judge.found = Judgement(frozenset(), frozenset({"silah", "hitap"}))
    blocked = await _world(rules=replace(REDIRECTING, topics=(HITAP, SILAH)), found=w.judge.found)
    assert await _post(blocked, _redirect(None)) == {"action": "BLOCKED",
                                                     "blocked_reason": "Content blocked: GUARD_TOPIC (input)"}


async def test_request_with_a_judge_key_is_never_processed():
    w = await _world()
    key = "sk-judge-key"
    await w.judge_keys.mark(hashlib.sha256(key.encode()).hexdigest())
    out = await _post(w, _redirect(_rows(), key_hash=hashlib.sha256(key.encode()).hexdigest()))
    assert out == {"action": "NONE"} and w.judge.calls == [] and w.counted() == []


async def test_monitor_mode_counts_would_redirect_and_adds_nothing():
    w = await _world(mode=Mode.MONITOR)
    assert await _post(w, _redirect(_rows())) == {"action": "NONE"}
    await w.services.gateway.drain()
    assert w.counted() == [("input", "topic", "hitap", "would_redirect")] and w.redirects.keys == {}


async def test_block_wins_over_redirect_and_carries_the_refusal():
    found = Judgement(frozenset(), frozenset({"hitap", "silah"}))
    w = await _world(rules=replace(REDIRECTING, topics=(HITAP, SILAH)), found=found,
                     policy={"refusal": "Bu konuda yardımcı olamıyorum."})
    out = await _post(w, _redirect(_rows()))
    assert out == {"action": "BLOCKED",
                   "blocked_reason": "Content blocked: GUARD_TOPIC (input): Bu konuda yardımcı olamıyorum."}
    assert w.redirects.keys == {} and ("input", "topic", "silah", "blocked") in w.counted()


async def test_protection_off_tenant_and_response_side_pass_the_redirect_stage():
    """security (adım 5): `redirect` aşaması kurum anahtarı kontrolünden sonra; kapalı kurumda NONE, yargıç ve sayım
    yok. Cevap tarafında yönlendirme yok."""
    w = await _world()
    assert await _post(w, litellm_body("response", ["cevap"], stage="redirect")) == {"action": "NONE"}
    await FloorService(fake_scope(w.store, DEFAULTS), PACK).set_protection(w.actor(), off=True, user_id=None)
    _reload(w)
    assert await _post(w, _redirect(_rows())) == {"action": "NONE"}
    assert w.judge.calls == [] and w.counted() == []


async def test_foreign_token_falls_back_to_the_tenant_default():
    w = await _world()
    monitor = await w.profile(Mode.MONITOR, "Izle", rules=REDIRECTING)
    foreign = await guard_tokens().for_tenant(w.globex, {"profile": str(monitor)})
    out = await _post(w, _redirect(_rows(), token=foreign))
    assert out["action"] == "GUARDRAIL_INTERVENED"                                # kurum varsayılanı (uygula)


async def test_refusal_suffix_by_side_single_line_and_never_logged(caplog):
    """Ret metni: girdide `refusal`, cevapta `refusal_output` (boşsa `refusal`); CR, LF ve U+2028 tek boşluğa iner
    (eski satır doğrulanmamış olabilir), ayrıştırıcı tam eşleşir; `guard.block` logunda metin yok."""
    rules = Rules(output={Category.INSULT: RuleAction.BLOCK}, custom=(WORD,), scan_output=True)
    w = await _world(rules=rules, found=Judgement(frozenset({Category.INSULT}), frozenset()),
                     policy={"refusal": "Mesaj metni.", "refusal_output": "Cevap metni."})
    caplog.set_level(logging.INFO, logger="hisar.guard")
    out = await _post(w, litellm_body("request", ["kartal geldi"]))
    assert out["blocked_reason"] == "Content blocked: word (input): Mesaj metni."
    out = await _post(w, litellm_body("response", ["Sen kötüsün."]))
    assert out["blocked_reason"] == "Content blocked: GUARD_INSULT (output): Cevap metni."
    pid, (tenant, record) = next((k, v) for k, v in w.store.profiles.items() if v[1].name == "Yonlendir")
    w.store.profiles[pid] = (tenant, replace(record, policy={**record.policy, "refusal": "Bir\r\nİki Üç\tdört",
                                                             "refusal_output": None}))
    _reload(w)
    out = await _post(w, litellm_body("response", ["Sen kötüsün."], call_id="c-2"))
    assert out["blocked_reason"] == "Content blocked: GUARD_INSULT (output): Bir İki Üç dört"   # cevap boş: mesaj
    assert parse_block_message(out["blocked_reason"]) == ("GUARD_INSULT", "output", "Bir İki Üç dört")
    records = [r for r in caplog.records if r.message == "guard.block"]
    assert len(records) == 3 and {(r.label, r.side) for r in records} == {("word", "input"), ("GUARD_INSULT", "output")}
    assert "metni" not in caplog.text and "Üç" not in caplog.text


async def test_unknown_stage_still_falls_back_to_the_rule_layer():
    """`to_call`: tanınan aşamalar `rules` / `semantic` / `redirect`; bilinmeyen ya da eksik aşama kural katmanı."""
    w = await _world()
    for stage in ("bilinmeyen", None):
        out = await _post(w, litellm_body("request", [f"kimlik {TCKN} kartal"], stage=stage))
        assert out == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (input)"}
    assert w.judge.calls == []


async def test_image_only_question_does_not_send_the_system_text_to_the_judge():
    """security DÜŞÜK: kullanıcı satırı metinsizse yargılanacak metin yok (sistem metni yargıca gitmez); bellek ıska."""
    w = await _world()
    rows = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBO"}}]}]
    assert await _post(w, litellm_body("request", [SYSTEM], rows=rows, stage="redirect")) == {"action": "NONE"}
    assert w.judge.calls == [] and w.counted() == []
