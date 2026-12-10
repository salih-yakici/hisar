"""Geçitte yönlendirme aşaması (KYR, ADR-104 Ek 6 madde 1–3; `hisar-koruma-yonlendir`, `pre_call`, `stage: redirect`,
sistem iletisini gören koruyucu).

1. Yargıç anahtarıyla gelen istek (özeti `JudgeKeyMarks`'ta) hiç işlenmez: döngüye ikinci güvence (asıl güvence
   yargıç anahtarının korumadan çıkış listesi).
2. Profilin gözlenen kurallarında girdi yönlendirmesi yoksa hemen geçer (yargıç yok); girdi anlamı `semantic`
   aşamasında koşar. Varsa girdi anlamı (kategoriler + bütün konular, tek yargı) burada koşar, `semantic` geçer.
3. Yargılanan metin `input_text` kuralıyla (ADR-104 Ek 4) seçilir: sistem metni yargılanmaz, sayılmaz, loglanmaz; kural
   katmanı bu aşamada koşmaz (o `hisar-koruma`'nın işi).
4. Uygulanan engel → engel; uygulanan yönlendirme → ilk sistem satırının sonuna talimat bloğu (`domain/redirect.py`),
   karar bellekte (kurum, profil, sistem iletisi özeti, son kullanıcı metni özeti). Yönlendirme yoksa bellek silinir.
   İzle kipinde yargıç beklenmez (arka planda koşar ve sayılır), talimat eklenmez.
5. Yargılanacak metin yoksa (`skip`, araçla biten istek) bellekte aynı kapsamlı karar aranır: isabette talimat şimdiki
   profilden yeniden kurulur; yargı ve sayım yok. Farklı sistem iletisi (yönlendirici, kaynak denetimi, alt asistan)
   ya da sistem iletisiz özet çağrısı ıskalar.
6. Satırsız istek (`/v1/completions`): engel uygulanır; talimat eklenemez, yönlendirme bulgusu sayılmaz, belleğe
   yazılmaz.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from modules.guard.contract import CheckResult, Finding, Outcome, Side, Verdict
from modules.guard.domain.engine import Targets, enforced_targets, targets
from modules.guard.domain.floor import Effective
from modules.guard.domain.messages import Row
from modules.guard.domain.redirect import (
    applied_redirects,
    digest,
    has_redirect,
    instruction_block,
    last_user_text,
    system_digest,
    with_instruction,
)
from modules.guard.ports import JudgeKeyMarks, RedirectMemory

Judged = Callable[[str, Targets], Awaitable[CheckResult]]
Record = Callable[[Sequence[Finding]], Awaitable[None]]
Later = Callable[[str, Targets], None]


@dataclass(frozen=True)
class RedirectCall:
    tenant_id: UUID
    profile_id: UUID
    eff: Effective
    texts: tuple[str, ...]
    rows: tuple[Row, ...] | None
    judged_text: str | None              # `input_text(call, mode)`: yargılanacak son kullanıcı metni ya da yok
    key_hash: str | None


@dataclass(frozen=True)
class Redirected:
    """Aşamanın sonucu: `rows` varsa talimatlı satırlar (`GUARDRAIL_INTERVENED`), `blocked` varsa engel."""
    verdict: Verdict
    rows: tuple[dict[str, object], ...] | None = None
    blocked: CheckResult | None = None


_PASS = Redirected(Verdict.ALLOW)


@dataclass(frozen=True)
class JudgeHooks:
    """Geçit servisinin yargı ve sayım yolları (tek kopya: `GatewayService`)."""
    judged: Judged
    record: Record
    later: Later


class RedirectStage:
    def __init__(self, memory: RedirectMemory, judge_keys: JudgeKeyMarks) -> None:
        self._memory, self._judge_keys = memory, judge_keys

    async def run(self, call: RedirectCall, hooks: JudgeHooks) -> Redirected:
        if call.key_hash and await self._judge_keys.marked(call.key_hash):
            return _PASS
        if not has_redirect(call.eff):
            return _PASS
        if call.judged_text is None:
            return await self._recall(call)
        return await self._judge(call, call.judged_text, hooks)

    async def _judge(self, call: RedirectCall, text: str, hooks: JudgeHooks) -> Redirected:
        asked, key = targets(call.eff, Side.INPUT), self._key(call, text)
        if not enforced_targets(call.eff, Side.INPUT):
            hooks.later(text, asked)
            await self._forget(key)
            return _PASS
        result = await hooks.judged(text, asked)
        if call.rows is None:            # talimat eklenemez: yönlendirme sayılmaz, belleğe yazılmaz
            findings = [f for f in result.findings if f.outcome != Outcome.REDIRECTED]
            await hooks.record(findings)
            if result.blocked_by:
                return Redirected(Verdict.BLOCK, blocked=result)
            return Redirected(Verdict.FLAG if any(f.outcome == Outcome.FLAGGED for f in findings) else Verdict.ALLOW)
        await hooks.record(result.findings)
        topics = () if result.blocked_by else applied_redirects(call.eff, result.redirect)
        if not topics:
            await self._forget(key)
            return Redirected(result.verdict, blocked=result if result.blocked_by else None)
        if key is not None:
            await self._memory.remember(key, [t.id for t in topics])
        return Redirected(Verdict.REDIRECT, rows=tuple(with_instruction(call.rows, instruction_block(topics))))

    async def _recall(self, call: RedirectCall) -> Redirected:
        if call.rows is None:
            return _PASS
        text = last_user_text(call.texts, call.rows)
        key = self._key(call, text) if text is not None else None
        topics = applied_redirects(call.eff, await self._memory.recall(key)) if key is not None else ()
        if not topics:
            return _PASS
        return Redirected(Verdict.REDIRECT, rows=tuple(with_instruction(call.rows, instruction_block(topics))))

    async def _forget(self, key: str | None) -> None:
        if key is not None:
            await self._memory.forget(key)

    @staticmethod
    def _key(call: RedirectCall, text: str) -> str | None:
        """Kapsam: kurum, profil, değiştirilmemiş ilk sistem iletisi, son kullanıcı metni (kullanıcı yok: karar metnin
        ve profilin işlevi). Satırsız istekte bellek yok."""
        if call.rows is None:
            return None
        return f"{call.tenant_id}:{call.profile_id}:{system_digest(call.rows)}:{digest(text)}"
