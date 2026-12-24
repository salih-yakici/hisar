"""Uzun ileti (GSA, security şart 15): kural katmanı 60.000 karakterlik iletinin tamamına bakar (ortaya gömülen
kişisel veri maskelenir, engel kelimesi engellenir); anlam yargıcı tek kez çağrılır ve en çok `JUDGE_MAX_CHARS`
karakter görür (maliyetin üst sınırı). Guard kodu değişmez; bu test bugünkü davranışı sabitler."""
from modules.guard.contract import Mode
from modules.guard.domain.segments import JUDGE_MAX_CHARS
from tests.contracts.guard.fakes import FakeJudge
from tests.modules.guard.gateway_support import SECRET, TCKN, guard_tokens, litellm_body, world

PATH = "/beta/litellm_basic_guardrail_api"
KEY = {"x-api-key": SECRET}
LENGTH = 60_000
JUDGE_CAP = 6000


def _long(middle: str) -> str:
    """~30.000. konuma gömülü `middle`; toplam LENGTH karakter."""
    half = (LENGTH - len(middle)) // 2
    text = "a" * half + middle + "b" * (LENGTH - len(middle) - half)
    assert len(text) == LENGTH
    return text


async def _post(w, body):
    async with w.client() as c:
        return (await c.post(PATH, json=body, headers=KEY)).json()


async def test_rules_cover_the_whole_long_message():
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    masked = await _post(w, litellm_body("request", [_long(f" {TCKN} ")]))
    assert masked["action"] == "GUARDRAIL_INTERVENED"
    assert TCKN not in masked["texts"][0] and "[TCKN_REDACTED]" in masked["texts"][0]
    blocked = await _post(w, litellm_body("request", [_long(" kartal ")]))
    assert blocked == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (input)"}


async def test_judge_called_once_with_bounded_excerpt():
    assert JUDGE_MAX_CHARS == JUDGE_CAP
    w = world(FakeJudge())
    await w.profile(Mode.ENFORCE, default=True)
    text = _long(" seni bulacağım ")
    token = await guard_tokens().for_tenant(w.acme, {"input": "judge"})
    rows = [{"role": "user", "content": text}]
    await _post(w, litellm_body("request", [text], rows=rows, stage="semantic", token=token))
    assert len(w.judge.calls) == 1 and len(w.judge.calls[0]["text"]) <= JUDGE_CAP
