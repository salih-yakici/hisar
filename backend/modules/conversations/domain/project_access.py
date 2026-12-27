"""Projenin tek yetki kuralı (PPY, ADR-110 Ek 1; security §5 şart 2.1): sahip > düzenleyen > görüntüleyen, en geniş
yetki geçerli, hiçbiri yoksa proje yok (404). İzin ve rol bakılmaz: kurum yöneticisinin ayrıcalığı yoktur (ANAYASA
§7.18 › Kişisel kayıt). `groups` kişinin üst yollarıyla açılmış grupları: üst gruba verilen yetki alt gruba iner.

Kurum paylaşımı kapattıysa (`project_shares_max` = 0) bütün satırlar yok sayılır, silinmez. Saf fonksiyonlar."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.conversations.contract import Project, ProjectAccess, ProjectShare, ProjectSharing, ShareLevel
from modules.conversations.domain.project import PROJECT_NOT_FOUND

PROJECT_CONFLICT = ("project_conflict", 409, "Proje bu arada değişti; güncel hâline bakıp yeniden dene")
SHARING_DISABLED = ("project_sharing_disabled", 403, "Proje paylaşımı kurumda kapalı")
SUMMARY_CHARS = 200                     # karttaki ilk satırın en uzun hâli
_RANK = {ProjectAccess.VIEW: 1, ProjectAccess.EDIT: 2, ProjectAccess.OWNER: 3}


def sharing_open(limits: Mapping[Limit, int]) -> bool:
    return limits[Limit.PROJECT_SHARES_MAX] > 0


def require_sharing(limits: Mapping[Limit, int]) -> int:
    """Projede en çok kişi + grup; 0 → paylaşım kapalı (403)."""
    if not sharing_open(limits):
        raise AppError(*SHARING_DISABLED)
    return limits[Limit.PROJECT_SHARES_MAX]


def seen_by(project: Project, shares: Sequence[ProjectShare], user_id: object, groups: Collection[str],
            limits: Mapping[Limit, int]) -> Project | None:
    """Projenin kişiye görünen hâli (yetki, paylaşım özeti, ayrılabilir mi); erişimi yoksa None."""
    active = shares if sharing_open(limits) else ()
    access = _access(project, active, user_id, groups)
    if access is None:
        return None
    summary = ProjectSharing(sum(s.user_id is not None for s in active), sum(s.group_path is not None for s in active),
                             any(s.everyone for s in active),
                             any(s.level is ShareLevel.EDIT for s in active)) if active else None
    can_leave = access is not ProjectAccess.OWNER and any(s.user_id == user_id for s in active)
    return replace(project, access=access, sharing=summary, can_leave=can_leave)


def _access(project: Project, shares: Sequence[ProjectShare], user_id: object,
            groups: Collection[str]) -> ProjectAccess | None:
    if project.owner_id == user_id:
        return ProjectAccess.OWNER
    levels = {s.level for s in shares if s.everyone or s.user_id == user_id or s.group_path in groups}
    if ShareLevel.EDIT in levels:
        return ProjectAccess.EDIT
    return ProjectAccess.VIEW if levels else None


def require_access(project: Project | None, minimum: ProjectAccess) -> Project:
    """Başka kurum, olmayan ve yetkisiz aynı 404; görüyor ama yetkisi yetmiyorsa 403."""
    if project is None:
        raise AppError(*PROJECT_NOT_FOUND)
    if _RANK[project.access] < _RANK[minimum]:
        raise AppError("forbidden", 403, "Bu projede bu işlem için yetkin yok")
    return project


def is_shared_run(project: Project) -> bool:
    """Talimatı çağırandan başkası yazmış olabilir mi (Ek 1 madde 6): çağıran sahibi değil, düzenleme yetkisi verilmiş
    biri var ya da kayıtlı metni son değiştiren sahibi değil. `project`: `seen_by`'ın kişiye görünen hâli."""
    return (project.access is not ProjectAccess.OWNER or project.instructions_by_other
            or (project.sharing is not None and project.sharing.editors))


def require_version(current: int, sent: int | None) -> None:
    if sent is not None and sent != current:
        raise AppError(*PROJECT_CONFLICT)


def first_line(instructions: str) -> str:
    return instructions.strip().split("\n", 1)[0].strip()[:SUMMARY_CHARS]


@dataclass(frozen=True)
class ShareChanges:
    """Saklı listeden yeni listeye fark. Yetkisi değişen satır ikisinde de var (çıkar, ekle)."""
    removed: tuple[ProjectShare, ...]
    added: tuple[ProjectShare, ...]
    new_subjects: tuple[ProjectShare, ...]          # önceden hiç olmayanlar (kurumda aranır)

    @property
    def opens_org(self) -> bool:
        return any(s.everyone for s in self.new_subjects)

    @property
    def closes_org(self) -> bool:
        return any(s.everyone for s in self.removed)

    def audit(self) -> list[dict[str, str | None]]:
        """Kişi ve grup değişiklikleri: özne ile eski ve yeni yetkisi (security şart 2.14)."""
        old = {s.subject: s.level.value for s in self.removed if not s.everyone}
        new = {s.subject: s.level.value for s in self.added if not s.everyone}
        return [{"subject": s, "from": old.get(s), "to": new.get(s)} for s in sorted(old.keys() | new.keys())]


def share_changes(before: Sequence[ProjectShare], after: Sequence[ProjectShare]) -> ShareChanges:
    known = {s.subject for s in before}
    added = tuple(s for s in after if s not in before)
    return ShareChanges(tuple(s for s in before if s not in after), added,
                        tuple(s for s in added if s.subject not in known))


def check_shares(project: Project, shares: Sequence[ProjectShare], changes: ShareChanges, limit: int) -> None:
    """Tekrar eden özne, sahibin kendisi ve sayı sınırı 422. Sınır yalnızca yeni özne eklenince bakılır: düşürülen
    sınırın üstünde kalan liste küçültülebilir. Bütün kurum sayıya girmez."""
    subjects = [s.subject for s in shares]
    if len(set(subjects)) != len(subjects):
        raise AppError("validation_error", 422, "Aynı kişi ya da grup listede iki kez var",
                       [{"field": "shares", "issue": "duplicate"}])
    if any(s.user_id == project.owner_id for s in shares):
        raise AppError("validation_error", 422, "Proje sahibi paylaşım listesine eklenmez",
                       [{"field": "shares", "issue": "owner"}])
    count = sum(not s.everyone for s in shares)
    if count > limit and any(not s.everyone for s in changes.new_subjects):
        raise AppError("validation_error", 422, f"Bir proje en çok {limit} kişi ve grupla paylaşılabilir",
                       [{"field": "shares", "issue": "too_many"}])


def not_found_details(shares: Sequence[ProjectShare], missing: Collection[str]) -> list[dict[str, str]]:
    """Bulunamayan öznelerin istek gövdesindeki yeri (`users.<sıra>`, `groups.<sıra>`). Başka kurumun kimliği ile hiç
    olmayan kimlik aynı ayrıntıyı alır."""
    out: list[dict[str, str]] = []
    for field, subjects in (("users", [s.subject for s in shares if s.user_id is not None]),
                            ("groups", [s.subject for s in shares if s.group_path is not None])):
        out += [{"field": f"{field}.{i}", "issue": "not_found"} for i, s in enumerate(subjects) if s in missing]
    return out
