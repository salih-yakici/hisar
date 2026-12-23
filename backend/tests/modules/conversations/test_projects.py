"""Kişisel proje kuralları (KPA): ad ve talimat sınırı kurumun kısıtından, 0 → kapalı; kayıttaki koruma kararı
(security KPA §3 şart 2–3) yalnızca uygulanan engelde reddeder, yargıç denetleyemediyse kalıcı metni geçirmez,
uygulanan maskeyi saklar."""
import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.conversations.domain.project import (
    clean_instructions,
    clean_name,
    clean_prompt_body,
    clean_prompt_name,
    require_open,
)
from modules.conversations.services.projects import screened_text
from modules.guard.contract import CheckResult, Mode, Verdict
from tests.contracts.conversations.fakes.guard_checks import blocked, unchecked

LIMITS = {Limit.PROJECTS_PER_USER: 20, Limit.PROJECT_INSTRUCTIONS_CHARS: 20_000,
          Limit.CHAT_MESSAGE_MAX_CHARS: 60_000}


def _code(call) -> tuple[str, int]:
    with pytest.raises(AppError) as e:
        call()
    return e.value.code, e.value.status


def test_name_and_instructions_limits():
    assert clean_name("  Bütçe \n 2027 ") == "Bütçe 2027"
    assert _code(lambda: clean_name("   ")) == _code(lambda: clean_name("x" * 81)) == ("validation_error", 422)
    assert clean_instructions("  kısa yaz \n", LIMITS) == "kısa yaz"
    tight = {**LIMITS, Limit.PROJECT_INSTRUCTIONS_CHARS: 5}
    assert clean_instructions("x" * 5, tight) == "x" * 5
    assert _code(lambda: clean_instructions("x" * 6, tight)) == ("validation_error", 422)
    loose = {**LIMITS, Limit.PROJECT_INSTRUCTIONS_CHARS: 30_000}                 # saklama tavanı aşılmaz
    assert _code(lambda: clean_instructions("x" * 20_001, loose)) == ("validation_error", 422)


def test_prompt_name_and_body_limits():
    """PPY: metnin sınırı tek iletinin sınırı; saklama tavanı (100.000) aşılmaz."""
    assert clean_prompt_name("  Haftalık \n özet ") == "Haftalık özet"
    assert _code(lambda: clean_prompt_name(" ")) == _code(lambda: clean_prompt_name("x" * 81)) \
        == ("validation_error", 422)
    assert clean_prompt_body("  Özetle\nmadde madde \n", LIMITS) == "Özetle\nmadde madde"
    assert len(clean_prompt_body("x" * 60_000, LIMITS)) == 60_000
    for body in ("  \n", "x" * 60_001):
        assert _code(lambda b=body: clean_prompt_body(b, LIMITS)) == ("validation_error", 422)
    loose = {**LIMITS, Limit.CHAT_MESSAGE_MAX_CHARS: 200_000}
    assert _code(lambda: clean_prompt_body("x" * 100_001, loose)) == ("validation_error", 422)


def test_zero_closes_projects():
    assert require_open(LIMITS) == 20
    assert _code(lambda: require_open({**LIMITS, Limit.PROJECTS_PER_USER: 0})) == ("projects_disabled", 403)


def test_only_enforced_block_rejects_and_mask_is_kept():
    assert screened_text(CheckResult(Verdict.MASK, Mode.ENFORCE, "no [TCKN]", None, ())) == "no [TCKN]"
    assert screened_text(CheckResult(Verdict.FLAG, Mode.ENFORCE, "işaretli", None, ())) == "işaretli"
    assert screened_text(CheckResult(Verdict.REDIRECT, Mode.ENFORCE, "konu", None, (), redirect=("k",))) == "konu"
    assert screened_text(blocked(mode=Mode.MONITOR, text="izle")) == "izle"
    assert _code(lambda: screened_text(blocked())) == ("content_blocked", 400)
    assert _code(lambda: screened_text(unchecked("x"))) == ("guard_service_unavailable", 503)
