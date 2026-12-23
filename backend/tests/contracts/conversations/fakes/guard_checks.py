"""conversations sözleşme sahtesi: `FakeGuardChecks` — guard sözleşmesinin (`GuardChecks`) kullanıcı tarafı için
kayıt eden sahte (paket: `tests/contracts/conversations/fakes/__init__.py`). Varsayılan: metin geçer; `reply` bir
`CheckResult` ya da yükseltilecek istisna; `masks` geçen metinde değiştirilecek parçalar (maske)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from modules.guard.contract import CheckResult, JudgeScope, Mode, Verdict


@dataclass
class FakeGuardChecks:
    reply: CheckResult | Exception | None = None
    masks: dict[str, str] = field(default_factory=dict[str, str])
    calls: list[tuple] = field(default_factory=list[tuple])
    # denetim sırasında çağrılır (ör. açık işlem sayısını ölçmek, eşzamanlı istekleri burada buluşturmak)
    during: Callable[[], Awaitable[None]] | None = None

    async def check(self, tenant_id, target, side, text, source, judge_scope=JudgeScope.EXCERPT) -> CheckResult:
        self.calls.append((tenant_id, target, side, text, source, judge_scope))
        if self.during is not None:
            await self.during()
        if isinstance(self.reply, Exception):
            raise self.reply
        if self.reply is not None:
            return self.reply
        masked = text
        for found, mask in self.masks.items():
            masked = masked.replace(found, mask)
        verdict = Verdict.MASK if masked != text else Verdict.ALLOW
        return CheckResult(verdict, Mode.ENFORCE, masked, None, ())


def blocked(label: str = "GUARD_PROMPT_ATTACK", *, mode: Mode = Mode.ENFORCE, refusal: str | None = None,
            text: str = "") -> CheckResult:
    """Kural engeli: uygula kipinde `block`, izle kipinde uygulanmayan engel (`would_block`, karar `allow`)."""
    verdict = Verdict.BLOCK if mode == Mode.ENFORCE else Verdict.ALLOW
    return CheckResult(verdict, mode, text, label, (), refusal=refusal if verdict == Verdict.BLOCK else None)


def unchecked(text: str = "") -> CheckResult:
    """Yargıç denetleyemedi (K3): istek geçerdi."""
    return CheckResult(Verdict.ALLOW, Mode.ENFORCE, text, None, (), unchecked=True)
