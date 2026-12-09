"""guard-service iç uçlarının taşınan biçimi (KS, B3 HTTP): etkin kural kümesi (`GET /internal/rules`; kurallar
`rules_to_json` biçiminde, paket yalnızca kural motorunun okuduğu alanlarla), denetim sonucu (`POST /internal/check`) ve
servis durumu (`GET /internal/status`).
İç ağda döner; kural değerleri ve metin log, metrik ve DBOS'a girmez (ADR-019 madde 5)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from hisar_core.json_values import as_array, as_object
from modules.guard.contract import (
    Action,
    CheckResult,
    Checksum,
    Entity,
    Finding,
    FindingKind,
    JudgeError,
    Mode,
    Outcome,
    Pack,
    RuleSnapshot,
    ServiceStatus,
    Side,
    Verdict,
)
from modules.guard.domain.policy import rules_from_json, rules_to_json


def snapshot_to_json(s: RuleSnapshot) -> dict[str, object]:
    return {"mode": s.mode.value, "profile_id": str(s.profile_id),
            "applied": rules_to_json(s.applied), "observed": rules_to_json(s.observed),
            "pack": {"version": s.pack.version, "name": s.pack.name,
                     "entities": [{"slug": e.slug, "label": e.label, "pattern": e.pattern, "checksum": e.checksum,
                                   "action": e.default_action} for e in s.pack.entities]}}


_CHECKSUMS: dict[str, Checksum] = {"tckn": "tckn", "iban": "iban"}


def _checksum(value: object) -> Checksum | None:
    return _CHECKSUMS.get(value) if isinstance(value, str) else None


def _entity(raw: object) -> Entity:
    e = as_object(raw)
    action: Action = "BLOCK" if e.get("action") == "BLOCK" else "MASK"
    return Entity(str(e.get("slug", "")), str(e.get("label", "")), str(e.get("label", "")), "",
                  str(e.get("pattern", "")), False, action, checksum=_checksum(e.get("checksum")))


def snapshot_from_json(raw: object) -> RuleSnapshot:
    d, pack = as_object(raw), as_object(as_object(raw).get("pack"))
    mode = d.get("mode")
    return RuleSnapshot(Mode(mode) if mode in tuple(Mode) else Mode.MONITOR,
                        rules_from_json(d.get("applied")), rules_from_json(d.get("observed")),
                        Pack(int(str(pack.get("version", 1))), str(pack.get("name", "")), "",
                             tuple(_entity(e) for e in as_array(pack.get("entities")))),
                        UUID(str(d.get("profile_id"))))


def result_to_json(r: CheckResult) -> dict[str, object]:
    return {"verdict": r.verdict.value, "mode": r.mode.value, "text": r.text, "blocked_by": r.blocked_by,
            "unchecked": r.unchecked, "refusal": r.refusal,
            "profile_id": str(r.profile_id) if r.profile_id else None,
            "findings": [{"kind": f.kind.value, "label": f.label, "side": f.side.value, "outcome": f.outcome.value,
                          "count": f.count} for f in r.findings]}


def _finding(raw: object) -> Finding:
    f = as_object(raw)
    return Finding(FindingKind(str(f.get("kind"))), str(f.get("label", "")), Side(str(f.get("side"))),
                   Outcome(str(f.get("outcome"))), int(str(f.get("count", 1))))


def result_from_json(raw: object) -> CheckResult:
    """Bilinmeyen değer `ValueError` (çağıran servisi kullanılamaz sayar)."""
    d = as_object(raw)
    blocked, refusal, profile = d.get("blocked_by"), d.get("refusal"), d.get("profile_id")
    return CheckResult(Verdict(str(d.get("verdict"))), Mode(str(d.get("mode"))), str(d.get("text", "")),
                       blocked if isinstance(blocked, str) else None,
                       tuple(_finding(f) for f in as_array(d.get("findings"))), bool(d.get("unchecked")),
                       refusal if isinstance(refusal, str) else None, UUID(str(profile)) if profile else None)


def status_to_json(s: ServiceStatus) -> dict[str, object]:
    error = s.judge_error
    return {"judge_model": s.judge_model, "judge_healthy": s.judge_healthy,
            "judge_error": {"at": error.at.isoformat(), "reason": error.reason} if error else None}


def status_from_json(raw: object) -> ServiceStatus:
    """Bozuk alan `ValueError` (çağıran servisi erişilemez sayar)."""
    d = as_object(raw)
    model, error = d.get("judge_model"), d.get("judge_error")
    judge_error = None
    if error is not None:
        e = as_object(error)
        judge_error = JudgeError(datetime.fromisoformat(str(e.get("at"))), str(e.get("reason", "")))
    return ServiceStatus(True, model if isinstance(model, str) else None, d.get("judge_healthy") is True, judge_error)
