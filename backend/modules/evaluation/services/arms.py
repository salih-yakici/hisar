"""Koşunun kolları (ADR-047, IAK Aşama 2): hangi ayarla koşacağı ve koşarken kullanılacak kimlik."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from modules.evaluation.contract import EvalAssistant, EvalRun, EvalTarget, RunActor
from modules.evaluation.ports import EvalUnit
from modules.studio.contract import Definition, changed_fields, fingerprint, require_guard_off_allowed

type Draft = tuple[Definition, list[UUID]]


@dataclass(frozen=True)
class ArmSpec:
    target: EvalTarget
    fingerprint: str | None                   # hangi ayarla koştu (yayın kuralları, ADR-043)
    draft: Draft | None = None                # koşuya kopyalanan tanım; yoksa kayıtlı taslak ya da `version`
    version: int | None = None

    def snapshot(self) -> dict[str, object] | None:
        if self.draft is None:
            return None
        return {"definition": self.draft[0].to_dict(), "collection_ids": [str(c) for c in self.draft[1]]}


def draft_arm(draft: Draft) -> ArmSpec:
    return ArmSpec(EvalTarget.DRAFT, fingerprint(draft[0], draft[1]), draft)


async def target_arm(unit: EvalUnit, assistant: EvalAssistant, target: EvalTarget) -> ArmSpec:
    """Kayıtlı taslak ya da o ortamın sürümü."""
    if target == EvalTarget.DRAFT:
        return ArmSpec(EvalTarget.DRAFT, assistant.draft_fingerprint)
    version = assistant.test_version if target == EvalTarget.TEST else assistant.published_version
    if version is None:
        where = "teste yayınla" if target == EvalTarget.TEST else "yayınla"
        raise AppError("environment_empty", 409, f"Bu ortamda sürüm yok; önce {where}")
    print_ = await unit.assistants.version_fingerprint(assistant.id, version) or assistant.draft_fingerprint
    return ArmSpec(target, print_, version=version)


async def base_arm(unit: EvalUnit, assistant: EvalAssistant, base: EvalTarget) -> ArmSpec:
    """Yan yana koşunun taban kolu. Yalnızca kayıtlı taslak kopyalanır (koşu sürerken değişebilir); test ve yayın
    kendi sürümüyle ve o sürümün skill kopyasıyla koşar."""
    saved = await unit.assistants.draft(assistant.id) if base == EvalTarget.DRAFT else None
    return draft_arm(saved) if saved else await target_arm(unit, assistant, base)


def run_draft(run: EvalRun) -> Draft | None:
    """Koşuya kopyalanan taslak."""
    if not run.draft:
        return None
    return Definition.from_dict(run.draft["definition"]), [UUID(c) for c in run.draft["collection_ids"]]


async def changed_settings(unit: EvalUnit, base: EvalRun, other: EvalRun) -> list[str] | None:
    """İki kol arasında değişen ayarların adı. Kollardan birinin tanımı okunamazsa None: boş liste "fark yok" demek
    olurdu."""
    old, new = await _arm_definition(unit, base), await _arm_definition(unit, other)
    return changed_fields(old[0], new[0], old[1], new[1]) if old and new else None


async def _arm_definition(unit: EvalUnit, run: EvalRun) -> Draft | None:
    if run.version is not None:
        return await unit.assistants.version_definition(run.assistant_id, run.version)
    return run_draft(run)


def run_principal(tenant_id: UUID, actor: RunActor) -> Principal:
    """İşçinin kullandığı kimlik: izinler yalnızca kayıtlı rolden gelir, ayrıca verilen izin taşınmaz."""
    return Principal(tenant_id, Actor.USER, actor.subject, Role(actor.role) if actor.role else None, actor.groups)


def require_runnable(actor: Principal, run_actor: RunActor, arms: list[ArmSpec]) -> None:
    """Yan yana koşu yetki yüzünden ortada düşmesin: başlatan ve işçinin kullanacağı kimlik iki kol için de yetmeli.
    Asistana erişim ayrıca aranmaz: taslak deneyebilen her rol asistanları yönetir (test_side_by_side.py)."""
    _require_drafts(actor, arms)
    try:
        _require_drafts(run_principal(actor.tenant_id, run_actor), arms)
    except AppError as exc:
        raise AppError("eval_role_insufficient", 403, "Karşılaştırma arka planda rolünün yetkisiyle koşar; rolün bu "
                                                      "asistanı denemeye yetmiyor") from exc


def _require_drafts(principal: Principal, arms: list[ArmSpec]) -> None:
    for arm in arms:
        if arm.draft is not None:
            principal.require(Perm.CHAT_DRAFT)
            require_guard_off_allowed(principal, arm.draft[0])
