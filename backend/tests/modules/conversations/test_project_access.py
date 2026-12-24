"""Projenin tek yetki kuralı (PPY, ADR-110 Ek 1; security §5 şart 2.1, 2.10–2.12): en geniş yetki, üst grup, kurumda
paylaşım kapalı; paylaşım listesinin farkı, sınırı ve bulunamayan öznenin ayrıntısı."""
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.resource_access import effective_groups
from modules.conversations.contract import Project, ProjectAccess, ProjectShare, ProjectSharing, ShareLevel
from modules.conversations.domain.project_access import (
    SUMMARY_CHARS,
    check_shares,
    first_line,
    is_shared_run,
    not_found_details,
    require_access,
    require_sharing,
    require_version,
    seen_by,
    share_changes,
)

VIEW, EDIT = ShareLevel.VIEW, ShareLevel.EDIT
OPEN, CLOSED = {Limit.PROJECT_SHARES_MAX: 50}, {Limit.PROJECT_SHARES_MAX: 0}
OWNER, ME, OTHER = uuid4(), uuid4(), uuid4()
NOW = datetime.now(UTC)
PROJECT = Project(uuid4(), "Bütçe", "Talimat", 0, NOW, NOW, OWNER)
EVERYONE = ProjectShare(VIEW)
MY_GROUPS = effective_groups(["departman/finans/muhasebe"])


def _error(call) -> AppError:
    with pytest.raises(AppError) as e:
        call()
    return e.value


@pytest.mark.parametrize(("shares", "expected"), [
    ([], None),
    ([ProjectShare(EDIT, OTHER)], None),
    ([ProjectShare(EDIT, group_path="departman/satis")], None),
    ([ProjectShare(EDIT, group_path="departman/finans/muhasebe/alt")], None),        # alt gruba verilen üste çıkmaz
    ([ProjectShare(VIEW, ME)], ProjectAccess.VIEW),
    ([ProjectShare(EDIT, ME)], ProjectAccess.EDIT),
    ([ProjectShare(EDIT, group_path="departman")], ProjectAccess.EDIT),              # üst gruba verilen alta iner
    ([EVERYONE], ProjectAccess.VIEW),
    ([ProjectShare(VIEW, ME), ProjectShare(EDIT, group_path="departman/finans")], ProjectAccess.EDIT),
    ([ProjectShare(EDIT, ME), ProjectShare(VIEW, group_path="departman/finans"), EVERYONE], ProjectAccess.EDIT),
])
def test_widest_grant_wins(shares, expected):
    seen = seen_by(PROJECT, shares, ME, MY_GROUPS, OPEN)
    assert (seen.access if seen else None) == expected
    assert seen_by(PROJECT, shares, OWNER, (), OPEN).access is ProjectAccess.OWNER
    assert seen_by(PROJECT, shares, ME, MY_GROUPS, CLOSED) is None                    # paylaşım kapalı: satır etkisiz
    assert seen_by(PROJECT, shares, OWNER, (), CLOSED).sharing is None


def test_summary_and_leave_flag():
    shares = [ProjectShare(EDIT, ME), ProjectShare(VIEW, OTHER), ProjectShare(VIEW, group_path="departman"), EVERYONE]
    seen = seen_by(PROJECT, shares, ME, (), OPEN)
    assert (seen.sharing, seen.can_leave) == (ProjectSharing(2, 1, True, editors=True), True)
    assert not seen_by(PROJECT, shares, OWNER, (), OPEN).can_leave
    assert not seen_by(PROJECT, shares, uuid4(), MY_GROUPS, OPEN).can_leave           # grubuyla gelen ayrılamaz
    assert seen_by(PROJECT, [], OWNER, (), OPEN).sharing is None


@pytest.mark.parametrize(("viewer", "shares", "by_other", "limits", "expected"), [
    (OWNER, [], False, OPEN, False),
    (OWNER, [EVERYONE, ProjectShare(VIEW, ME)], False, OPEN, False),          # yalnızca görüntüleyen: metin sahibinin
    (OWNER, [ProjectShare(EDIT, ME)], False, OPEN, True),
    (OWNER, [ProjectShare(EDIT, group_path="departman")], False, OPEN, True),
    (OWNER, [], True, OPEN, True),
    (OWNER, [ProjectShare(EDIT, ME)], False, CLOSED, False),                  # paylaşım kapalı: satır etkisiz
    (OWNER, [ProjectShare(EDIT, ME)], True, CLOSED, True),                    # başkasının metni duruyor
    (ME, [ProjectShare(EDIT, ME)], False, OPEN, True),
    (ME, [EVERYONE], False, OPEN, True),
])
def test_shared_run(viewer, shares, by_other, limits, expected):
    seen = seen_by(replace(PROJECT, instructions_by_other=by_other), shares, viewer, (), limits)
    assert is_shared_run(seen) is expected


def test_missing_is_404_and_insufficient_is_403():
    missing = _error(lambda: require_access(None, ProjectAccess.VIEW))
    assert (missing.code, missing.status) == ("project_not_found", 404)
    viewer = seen_by(PROJECT, [EVERYONE], ME, (), OPEN)
    assert require_access(viewer, ProjectAccess.VIEW) is viewer
    for minimum in (ProjectAccess.EDIT, ProjectAccess.OWNER):
        low = _error(lambda m=minimum: require_access(viewer, m))
        assert (low.code, low.status) == ("forbidden", 403)


def test_closed_sharing_and_version():
    assert require_sharing(OPEN) == 50
    closed = _error(lambda: require_sharing(CLOSED))
    assert (closed.code, closed.status) == ("project_sharing_disabled", 403)
    require_version(3, None)
    require_version(3, 3)
    stale = _error(lambda: require_version(3, 2))
    assert (stale.code, stale.status) == ("project_conflict", 409)


def test_changes_between_lists():
    a, b = ProjectShare(VIEW, ME), ProjectShare(VIEW, group_path="departman")
    changes = share_changes([a, b], [ProjectShare(EDIT, ME), EVERYONE])
    assert changes.opens_org and not changes.closes_org
    assert changes.new_subjects == (EVERYONE,)                                        # yetki değişikliği yeni özne değil
    assert changes.audit() == [{"subject": "group:departman", "from": "view", "to": None},
                               {"subject": f"user:{ME}", "from": "view", "to": "edit"}]
    closing = share_changes([a, EVERYONE], [a])
    assert closing.closes_org and not closing.opens_org and closing.audit() == []
    same = share_changes([a, EVERYONE], [EVERYONE, a])
    assert (same.removed, same.added) == ((), ())


def test_list_limit_duplicates_and_owner():
    def check(before, after, limit=2):
        check_shares(PROJECT, after, share_changes(before, after), limit)

    many = [ProjectShare(VIEW, uuid4()) for _ in range(4)]
    check([], [*many[:2], EVERYONE])                                                  # tüm kurum sayılmaz
    check(many, many[:3])                                                             # düşen sınırda küçültülebilir
    check(many, [*many[:3], EVERYONE])
    for before, after, issue in (([], many[:3], "too_many"), (many[:3], many[1:], "too_many"),
                                 ([], [many[0], ProjectShare(EDIT, many[0].user_id)], "duplicate"),
                                 ([], [EVERYONE, EVERYONE], "duplicate"), ([], [ProjectShare(VIEW, OWNER)], "owner")):
        e = _error(lambda b=before, a=after: check(b, a))
        assert (e.code, e.status, e.details) == ("validation_error", 422, [{"field": "shares", "issue": issue}])


def test_not_found_points_at_the_request_field():
    shares = [ProjectShare(VIEW, ME), ProjectShare(VIEW, group_path="yok"), ProjectShare(VIEW, OTHER)]
    assert not_found_details(shares, {f"user:{OTHER}", "group:yok"}) == [
        {"field": "users.1", "issue": "not_found"}, {"field": "groups.0", "issue": "not_found"}]


def test_card_shows_only_the_first_line():
    assert first_line("  Madde madde yaz.  \nGizli ikinci satır") == "Madde madde yaz."
    assert len(first_line("x" * 5000)) == SUMMARY_CHARS and first_line("") == ""
