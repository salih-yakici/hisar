"""guard-service geçit koruma ucu (KS adım 7): LiteLLM 1.103.11 Generic Guardrail API biçimiyle kimlik, takım → kurum,
imzalı koruma belirteciyle profil seçimi, kural katmanı, geçmiş araç argümanı, cevaptaki araç argümanı (yalnızca
ENGEL), akış turları ve sayım."""
import asyncio
import logging
from uuid import uuid4

from modules.guard.contract import Category, CustomRule, Mode, RuleAction, Rules
from modules.guard.domain.engine import Judgement
from modules.guard.domain.segments import extends
from modules.guard.services.floor import FloorService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, fake_scope
from tests.modules.guard.gateway_support import (
    RULES,
    SECRET,
    TCKN,
    expired_token,
    guard_tokens,
    litellm_body,
    tool_call,
    world,
)
from tests.modules.guard.support import PACK

PATH = "/beta/litellm_basic_guardrail_api"
KEY = {"x-api-key": SECRET}


async def _post(w, body, headers=KEY):
    async with w.client() as c:
        return await c.post(PATH, json=body, headers=headers)


async def test_gateway_key_required():
    w = world()
    for headers in ({}, {"x-api-key": "yanlis" * 6}):
        r = await _post(w, litellm_body("request", ["merhaba"]), headers)
        assert r.status_code == 401 and r.json()["error"]["code"] == "not_authenticated"


async def test_unknown_or_missing_team_passes_uncounted(caplog):
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    caplog.set_level(logging.INFO, logger="hisar.guard")
    for team in (None, "bilinmeyen-takim"):
        r = await _post(w, litellm_body("request", [f"no {TCKN}"], team=team))
        assert r.json() == {"action": "NONE"}
    assert w.counted() == [] and [r.message for r in caplog.records].count("guard.no_tenant") == 2
    assert TCKN not in caplog.text


async def test_default_profile_masks_and_blocks_input():
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    r = await _post(w, litellm_body("request", [f"kimlik {TCKN}"]))
    assert r.json() == {"action": "GUARDRAIL_INTERVENED", "texts": ["kimlik [TCKN_REDACTED]"]}
    r = await _post(w, litellm_body("request", ["kartal geldi"]))
    assert r.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (input)"}       # KSD: taraf eki
    assert w.counted() == [("input", "custom", "GIZLI", "blocked")]                  # maske sayılmaz


async def test_signed_token_selects_profile_and_forged_tokens_fall_back(caplog):
    w = world()
    await w.profile(Mode.ENFORCE, "Uygula", default=True)
    monitor = await w.profile(Mode.MONITOR, "Izle")
    good = await guard_tokens().for_tenant(w.acme, {"profile": str(monitor), "semantic": True})
    r = await _post(w, litellm_body("request", [f"kimlik {TCKN}"], token=good))
    assert r.json() == {"action": "NONE"}                                              # izle kipi: maske yok
    caplog.set_level(logging.WARNING, logger="hisar.guard")
    forged = [await guard_tokens("yabanci").for_tenant(w.acme, {"profile": str(monitor)}),        # imzası tutmuyor
              await guard_tokens(audience="sandbox-service").for_tenant(w.acme, {"profile": str(monitor)}),
              await expired_token(w.acme),
              await guard_tokens().for_tenant(w.globex, {"profile": str(monitor)}),              # başka kurum
              "imzasiz-baslik"]
    for token in forged:
        r = await _post(w, litellm_body("request", [f"kimlik {TCKN}"], token=token))
        assert r.json()["action"] == "GUARDRAIL_INTERVENED"                           # kurum varsayılanı uygulandı
    assert [r.message for r in caplog.records].count("guard.foreign_token") == len(forged)
    claimless = await guard_tokens().for_tenant(w.acme)                                 # iddiasız = varsayılan
    assert (await _post(w, litellm_body("request", [TCKN], token=claimless))).json()["action"] == "GUARDRAIL_INTERVENED"
    deleted = await guard_tokens().for_tenant(w.acme, {"profile": str(uuid4())})        # silinmiş profil
    assert (await _post(w, litellm_body("request", [TCKN], token=deleted))).json()["action"] == "GUARDRAIL_INTERVENED"


async def test_token_header_new_name_legacy_name_and_precedence(caplog):
    """ADR-104 Ek 5: belirteç yeni adla (`hisar-guard-token`) ve geçişte eski adla (`x-hisar-guard-token`) geçerli;
    ikisi birden gelirse yeni ad. `[present]` ya da yoksa iddiasız (kurum varsayılanı); yabancı belirteç yok sayılır."""
    w = world()
    await w.profile(Mode.ENFORCE, "Uygula", default=True)
    monitor = await w.profile(Mode.MONITOR, "Izle")
    good = await guard_tokens().for_tenant(w.acme, {"profile": str(monitor)})
    default = await guard_tokens().for_tenant(w.acme)                                   # iddiasız = varsayılan

    async def action(**headers) -> str:
        return (await _post(w, litellm_body("request", [f"kimlik {TCKN}"], **headers))).json()["action"]
    assert await action(token=good) == "NONE"                                            # yeni ad: izle kipi
    assert await action(legacy_token=good) == "NONE"                                     # geçiş adı
    assert await action(token=good, legacy_token=default) == "NONE"                      # ikisi birden: yeni ad
    assert await action(token=default, legacy_token=good) == "GUARDRAIL_INTERVENED"
    for headers in ({}, {"token": "[present]"}, {"legacy_token": "[present]"},
                    {"token": "[present]", "legacy_token": "[present]"}):
        assert await action(**headers) == "GUARDRAIL_INTERVENED"                         # iddiasız: kurum varsayılanı
    caplog.set_level(logging.WARNING, logger="hisar.guard")
    foreign = [await guard_tokens().for_tenant(w.globex, {"profile": str(monitor)}), "imzasiz-baslik"]
    for token in foreign:
        assert await action(token=token) == "GUARDRAIL_INTERVENED"
        assert await action(legacy_token=token) == "GUARDRAIL_INTERVENED"
    assert [r.message for r in caplog.records].count("guard.foreign_token") == 2 * len(foreign)


async def test_history_tool_arguments_neither_masked_nor_blocked():
    """TL kararı F2 (adım 24a): geçmiş asistan iletisindeki araç argümanı ne maskelenir ne engellenir; satır geri
    yazımı yok, yanıt yalnızca `texts` (içerik metinleri kurallara tabi)."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    rows = [{"role": "user", "content": "kaydet"},
            {"role": "assistant", "content": None, "tool_calls": [tool_call(f'{{"tckn": "{TCKN}", "x": "kartal"}}')]},
            {"role": "tool", "tool_call_id": "call_0", "content": f"kayıt {TCKN}"},
            {"role": "user", "content": "devam"}]
    out = (await _post(w, litellm_body("request", ["kaydet", f"kayıt {TCKN}", "devam"], rows=rows))).json()
    assert out == {"action": "GUARDRAIL_INTERVENED", "texts": ["kaydet", "kayıt [TCKN_REDACTED]", "devam"]}
    only_args = litellm_body("request", ["devam"], rows=[{"role": "assistant", "content": None,
                                                          "tool_calls": [tool_call(f'{{"x": "kartal {TCKN}"}}')]},
                                                         {"role": "user", "content": "devam"}])
    assert (await _post(w, only_args)).json() == {"action": "NONE"}
    assert w.counted() == []


async def test_tool_messages_scanned_only_with_scan_documents():
    w = world()
    rules = Rules(entities=RULES.entities, scan_documents=False)
    await w.profile(Mode.ENFORCE, default=True, rules=rules)
    rows = [{"role": "tool", "tool_call_id": "c", "content": TCKN}, {"role": "user", "content": TCKN}]
    out = (await _post(w, litellm_body("request", [TCKN, TCKN], rows=rows))).json()
    assert out["texts"] == [TCKN, "[TCKN_REDACTED]"]


async def test_response_tool_arguments_only_blocked():
    """Cevap tarafı: LiteLLM argümanı geri yazamaz — MASKE eşleşmesi geçer (maske agent-service'te), ENGEL engeller;
    izle kipinde engel yok, "uygulansaydı" sayılır."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    masked = await _post(w, litellm_body("response", [], tool_calls=[tool_call(f'{{"tckn": "{TCKN}"}}')]))
    assert masked.json() == {"action": "NONE", "stream_holdback_chars": []}
    blocked = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"not": "kartal"}')],
                                          call_id="call-2"))
    # araç argümanı engeli cevap tarafıdır (KSD); düz model akışında istemcinin aldığı çerçevenin `message` değeri
    assert blocked.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (output)"}
    monitor = await w.profile(Mode.MONITOR, "Izle")
    token = await guard_tokens().for_tenant(w.acme, {"profile": str(monitor)})
    watched = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"not": "kartal"}')], token=token,
                                          call_id="call-3"))
    assert watched.json()["action"] == "NONE"
    assert w.counted() == [("output", "custom", "GIZLI", "blocked"), ("output", "custom", "GIZLI", "would_block")]


async def test_long_unpunctuated_stream_never_sends_half_an_entity():
    """KS inceleme madde 7: 400 karakterlik zorunlu kesim yarım TCKN'yi göndermez; sonraki turda tamamlanan TCKN'nin
    maskeli metni gönderilmiş öneki uzatır (LiteLLM `stream_transform_underflow` yok), maske tam."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    head = "kelime " * 56                                                            # 392 karakter, noktalamasız
    r1 = (await _post(w, litellm_body("response", [head + TCKN[:10]]))).json()
    text1 = (r1.get("texts") or [head + TCKN[:10]])[0]
    sent = text1[:len(text1) - r1["stream_holdback_chars"][0]]
    assert sent == head and TCKN[:10] not in sent                                   # yarım sayı bekletildi
    r2 = (await _post(w, litellm_body("response", [head + TCKN + " devam " + "son " * 100]))).json()
    text2 = r2["texts"][0]
    assert extends(sent, text2) and text2.startswith(head + "[TCKN_REDACTED]") and TCKN not in text2
    assert extends(sent, text2[:len(text2) - r2["stream_holdback_chars"][0]])


async def test_response_tool_argument_escaped_unicode_is_still_blocked():
    """Teslim notu 3: model argümanı kaçışlı Unicode ile üretse de ENGEL kelimesi yakalanır (argüman JSON olarak
    ayrıştırılır, metin yaprakları denetlenir; geçersiz JSON'da ham metin)."""
    w = world()
    rules = Rules(entities=RULES.entities, custom=(CustomRule("keyword", "Personel", "çalışan", "BLOCK"),),
                  scan_output=True)
    await w.profile(Mode.ENFORCE, default=True, rules=rules)
    escaped = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"q": "\\u00e7al\\u0131\\u015fan"}')]))
    assert escaped.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (output)"}
    raw = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"q": "çalışan" bozuk')], call_id="c-2"))
    assert raw.json()["action"] == "BLOCKED"
    nested = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"a": [{"b": "Çalışan listesi"}]}')],
                                         call_id="c-3"))
    assert nested.json()["action"] == "BLOCKED"
    clean = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"q": "\\u00e7ay"}')], call_id="c-4"))
    assert clean.json()["action"] == "NONE"
    key = await _post(w, litellm_body("response", [], tool_calls=[tool_call('{"\\u00e7al\\u0131\\u015fan": 1}')],
                                      call_id="c-5"))
    assert key.json()["action"] == "BLOCKED"                                          # anahtar da yaprak (Y2)
    deep = "[" * 100_000 + '"çalışan"' + "]" * 100_000                                # ayrıştırılamaz: ham metin (Y1)
    nested_deep = await _post(w, litellm_body("response", [], tool_calls=[tool_call(deep)], call_id="c-6"))
    assert nested_deep.json()["action"] == "BLOCKED"


async def test_stream_rounds_hold_back_mask_block_and_count_once():
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    r1 = (await _post(w, litellm_body("response", [f"Merhaba. Numara {TCKN} burada"]))).json()
    assert r1 == {"action": "GUARDRAIL_INTERVENED", "texts": ["Merhaba. Numara [TCKN_REDACTED] burada"],
                  "stream_holdback_chars": [len("Numara [TCKN_REDACTED] burada")]}
    r2 = (await _post(w, litellm_body("response", [f"Merhaba. Numara {TCKN} burada. Tamam."]))).json()
    assert r2["texts"] == ["Merhaba. Numara [TCKN_REDACTED] burada. Tamam."] and r2["stream_holdback_chars"] == [0]
    r3 = (await _post(w, litellm_body("response", [f"Merhaba. Numara {TCKN} burada. Tamam. kartal"]))).json()
    assert r3 == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (output)"}
    r4 = (await _post(w, litellm_body("response", [f"Merhaba. Numara {TCKN} burada. Tamam. kartal."]))).json()
    assert r4["action"] == "BLOCKED"
    assert w.counted() == [("output", "custom", "GIZLI", "blocked")]                 # N turda bir kez


async def test_monitor_mode_does_not_wait_for_the_judge():
    gate = asyncio.Event()

    class SlowJudge(FakeJudge):
        async def judge(self, *args, **kwargs):
            await gate.wait()
            return await super().judge(*args, **kwargs)

    w = world(SlowJudge(Judgement(frozenset({Category.THREAT}), frozenset())))
    await w.profile(Mode.MONITOR, default=True)
    r = await asyncio.wait_for(_post(w, litellm_body("request", ["seni bulacağım"], stage="semantic")), 2)
    assert r.json() == {"action": "NONE"} and w.counted() == []
    gate.set()
    await w.services.gateway.drain()
    assert w.counted() == [("input", "category", "threat", "would_block")]


async def test_semantic_stage_enforce_blocks_only_when_request_ends_with_user():
    w = world(FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset())))
    await w.profile(Mode.ENFORCE, default=True)
    rows = [{"role": "user", "content": "seni bulacağım"}]
    r = await _post(w, litellm_body("request", ["seni bulacağım"], rows=rows, stage="semantic"))
    assert r.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: GUARD_THREAT (input)"}
    tool_turn = rows + [{"role": "tool", "tool_call_id": "c", "content": "sonuç"}]
    r = await _post(w, litellm_body("request", ["seni bulacağım", "sonuç"], rows=tool_turn, stage="semantic"))
    assert r.json() == {"action": "NONE"} and len(w.judge.calls) == 1                # ara tur yargıca gitmez


QUESTION_THEN_TOOL = [{"role": "user", "content": "seni bulacağım"},
                      {"role": "assistant", "content": None, "tool_calls": [tool_call('{"q": "x"}')]},
                      {"role": "tool", "tool_call_id": "call_0", "content": "sonuç"}]


async def _semantic(w, texts, rows, token=None):
    return (await _post(w, litellm_body("request", texts, rows=rows, stage="semantic", token=token))).json()


async def test_judge_claim_judges_the_last_user_text_even_when_the_request_ends_with_a_tool():
    """KSD adım 10 (ADR-104 ek 4): `input: judge` → son kullanıcı rolündeki metin yargılanır (ön aramalı istek araç
    sonucuyla biter); araç sonucu yargıca gitmez."""
    w = world(FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset())))
    await w.profile(Mode.ENFORCE, default=True)
    judge = await guard_tokens().for_tenant(w.acme, {"input": "judge"})
    r = await _semantic(w, ["seni bulacağım", "sonuç"], QUESTION_THEN_TOOL, judge)
    assert r == {"action": "BLOCKED", "blocked_reason": "Content blocked: GUARD_THREAT (input)"}
    assert [c["text"] for c in w.judge.calls] == ["seni bulacağım"]


async def test_skip_claim_skips_input_semantics_but_rules_still_run():
    w = world(FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset())))
    await w.profile(Mode.ENFORCE, default=True)
    skip = await guard_tokens().for_tenant(w.acme, {"input": "skip"})
    rows = [{"role": "user", "content": "seni bulacağım"}]
    assert await _semantic(w, ["seni bulacağım"], rows, skip) == {"action": "NONE"} and w.judge.calls == []
    masked = await _post(w, litellm_body("request", [f"kimlik {TCKN}"], token=skip))           # kural katmanı
    assert masked.json() == {"action": "GUARDRAIL_INTERVENED", "texts": ["kimlik [TCKN_REDACTED]"]}


async def test_without_a_valid_claim_the_request_must_end_with_user():
    """İddiasız, tanınmayan değerli ya da başka kurumun belirtecindeki `judge` iddiası: bugünkü `ends_with_user`
    kuralı (araçla biten istek yargılanmaz, kullanıcıyla biten yargılanır)."""
    w = world(FakeJudge())
    await w.profile(Mode.ENFORCE, default=True)
    tokens = [None, await guard_tokens().for_tenant(w.acme),
              await guard_tokens().for_tenant(w.acme, {"input": "both"}),
              await guard_tokens().for_tenant(w.globex, {"input": "judge"})]                    # başka kurum
    for token in tokens:
        assert await _semantic(w, ["seni bulacağım", "sonuç"], QUESTION_THEN_TOOL, token) == {"action": "NONE"}
    assert w.judge.calls == []
    for token in tokens:
        await _semantic(w, ["seni bulacağım"], QUESTION_THEN_TOOL[:1], token)
    assert [c["text"] for c in w.judge.calls] == ["seni bulacağım"] * len(tokens)


async def test_judge_claim_with_unmatched_rows_falls_back_to_ends_with_user():
    """Teslim notu 4: `judge` kipinde satır metinleri metin sayısını tutmazsa roller bilinmez (hepsi `user` döner);
    "son kullanıcı metni" güvenilir değil → bugünkü kural: araçla biten istekte araç sonucu yargıca gitmez."""
    w = world(FakeJudge())
    await w.profile(Mode.ENFORCE, default=True)
    judge = await guard_tokens().for_tenant(w.acme, {"input": "judge"})
    unmatched = ["seni bulacağım", "fazladan metin", "sonuç"]                                    # 3 metin, 2 metinli satır
    assert await _semantic(w, unmatched, QUESTION_THEN_TOOL, judge) == {"action": "NONE"}
    assert w.judge.calls == []
    await _semantic(w, ["a", "seni bulacağım"], QUESTION_THEN_TOOL[:1], judge)              # kullanıcıyla biten: son metin
    assert [c["text"] for c in w.judge.calls] == ["seni bulacağım"]


async def test_semantic_off_token_judges_only_floor_categories():
    for floor, expected in ((None, []), (Rules(input={Category.HATE: RuleAction.BLOCK}, scan_documents=False),
                                         [frozenset({Category.HATE})])):
        w = world(FakeJudge())
        await w.profile(Mode.ENFORCE, default=True)
        if floor is not None:
            await FloorService(fake_scope(w.store, DEFAULTS), PACK).save(w.actor(), floor, None)
        off = await guard_tokens().for_tenant(w.acme, {"semantic": False})
        await _post(w, litellm_body("request", ["metin"], token=off, stage="semantic"))
        assert [c["categories"] for c in w.judge.calls] == expected                  # profilin THREAT'i sorulmaz


async def test_protection_off_claim_applies_only_the_floor(caplog):
    """KYR adım 6: `enabled: false` (asistanda "Koruma kapalı") → profilin engel ve maske kuralı uygulanmaz, tabanın
    engel kuralı uygulanır; iddiasız ya da `false` dışı değer → profil; başka kurumun belirteci yok sayılır."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    floor = Rules(custom=(CustomRule("keyword", "Zehir", "zehir", "BLOCK"),))
    await FloorService(fake_scope(w.store, DEFAULTS), PACK).save(w.actor(), floor, None)
    off = await guard_tokens().for_tenant(w.acme, {"enabled": False})

    async def action(text, token):
        return (await _post(w, litellm_body("request", [text], token=token))).json()["action"]
    assert [await action(t, off) for t in ("kartal geldi", f"kimlik {TCKN}", "zehir")] == ["NONE", "NONE", "BLOCKED"]
    assert w.counted() == [("input", "custom", "ZEHIR", "blocked")]               # yalnızca tabanın bulgusu
    caplog.set_level(logging.WARNING, logger="hisar.guard")
    others = [await guard_tokens().for_tenant(w.acme), await guard_tokens().for_tenant(w.acme, {"enabled": "false"}),
              await guard_tokens().for_tenant(w.globex, {"enabled": False})]           # son: başka kurum
    assert [await action("kartal geldi", t) for t in others] == ["BLOCKED"] * 3
    assert [r.message for r in caplog.records].count("guard.foreign_token") == 1


async def test_cross_tenant_profile_in_token_is_not_used():
    w = world()
    await w.profile(Mode.ENFORCE, default=True, tenant=w.globex)
    acme_monitor = await w.profile(Mode.MONITOR, "Izle")
    token = await guard_tokens().for_tenant(w.globex, {"profile": str(acme_monitor)})
    r = await _post(w, litellm_body("request", [TCKN], team="team-globex", token=token))
    assert r.json()["action"] == "GUARDRAIL_INTERVENED"                               # globex varsayılanı


async def test_stream_state_resets_when_the_text_does_not_extend_the_judged_prefix():
    """Güvenlik Y1: çağrı kimliğini istemci belirleyebilir (`x-litellm-call-id`); aynı kimlikle gelen yeni akış eski
    durumu devralmaz (önek özeti tutmazsa sıfırlanır), yeniden yargılanır."""
    w = world(FakeJudge())
    await w.profile(Mode.ENFORCE, default=True, rules=Rules(output={Category.INSULT: RuleAction.BLOCK}))
    await _post(w, litellm_body("response", ["Birinci cümle burada. "]))
    await _post(w, litellm_body("response", ["Kısa. Uzun ikinci akış cümlesi."]))
    assert [c["text"] for c in w.judge.calls] == ["Birinci cümle burada.", "Kısa. Uzun ikinci akış cümlesi."]


async def test_stream_state_is_scoped_by_tenant_and_key():
    w = world(FakeJudge())
    rules = Rules(output={Category.INSULT: RuleAction.BLOCK})
    await w.profile(Mode.ENFORCE, default=True, rules=rules)
    await w.profile(Mode.ENFORCE, default=True, rules=rules, tenant=w.globex)
    await _post(w, litellm_body("response", ["A cümlesi. "]))
    await _post(w, litellm_body("response", ["A cümlesi. B."], team="team-globex", key_hash="hash-globex-key"))
    await _post(w, litellm_body("response", ["A cümlesi. B."], key_hash="hash-baska-anahtar"))
    await _post(w, litellm_body("response", ["A cümlesi. B."]))                      # aynı kurum, anahtar, çağrı
    assert [(c["tenant"], c["text"]) for c in w.judge.calls] == [
        (w.acme, "A cümlesi."), (w.globex, "A cümlesi. B."), (w.acme, "A cümlesi. B."), (w.acme, "B.")]
