"""Kurum sesleri ve rızalarının Postgres uygulaması (göç 0086; SES S4a): RLS + açık tenant_id (ANAYASA §7.1);
değişiklik denetim kaydıyla aynı transaction'da (platform `AuditLogFor`). Denetimde ses sahibinin adı ve ses içeriği
yok; yalnızca kimlik, eylem ve kim."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError, Shared
from modules.platform.contract import AuditLogFor
from modules.voice.contract import ConsentState, ConsentStatus, VoiceDraft, VoiceProfile, VoiceProfileKind, VoiceStatus
from modules.voice.domain.library import ACTIVE, MAX_ATTEMPTS
from modules.voice.ports import ConsentRecord, VoiceRecord

_COLS = """p.id, p.name, p.description, p.owner_name, p.status, p.allowed_keys, p.requested_by, p.approved_by,
           p.sample_seconds, p.created_at, p.updated_at, p.approved_at, p.revoked_at, p.engine_voice, p.sample_key,
           p.kind, p.gender, p.allowed_groups, c.status AS c_status, c.expires_at AS c_expires, c.score AS c_score,
           c.decided_at AS c_decided"""
# Son rıza bağlantısıyla birlikte (portal durumu)
_SELECT = f"""SELECT {_COLS} FROM voice_profiles p LEFT JOIN LATERAL (
             SELECT status, expires_at, score, decided_at FROM voice_consents
             WHERE tenant_id = p.tenant_id AND voice_id = p.id ORDER BY created_at DESC LIMIT 1) c ON true"""
_EXISTS = ("voice_exists", 409, "Bu adla bir ses zaten var")
_NOT_FOUND = "Ses bulunamadı"


def _record(r: Row[Any]) -> VoiceRecord:
    consent = ConsentState(ConsentStatus(r.c_status), r.c_expires, r.c_score, r.c_decided) if r.c_status else None
    profile = VoiceProfile(r.id, r.name, r.description, r.owner_name, VoiceStatus(r.status), tuple(r.allowed_keys),
                           r.requested_by, r.approved_by, r.sample_seconds, r.created_at, r.updated_at,
                           r.approved_at, r.revoked_at, consent, VoiceProfileKind(r.kind), r.gender,
                           tuple(r.allowed_groups))
    return VoiceRecord(profile, r.engine_voice, r.sample_key)


class PgVoiceStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def _one(self, s: AsyncSession, tenant_id: UUID, voice_id: UUID) -> VoiceRecord:
        row = (await s.execute(text(_SELECT + " WHERE p.tenant_id = :t AND p.id = :i"),
                               {"t": tenant_id, "i": voice_id})).one_or_none()
        if row is None:
            raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
        return _record(row)

    async def _log(self, s: AsyncSession, tenant_id: UUID, action: str, voice_id: UUID, actor: str,
                   **detail: object) -> None:
        await self._audit(s, tenant_id).append(action, resource=str(voice_id), actor_type="user",
                                               detail={"by": actor, **detail})

    async def list(self, tenant_id: UUID) -> list[VoiceProfile]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(_SELECT + " WHERE p.tenant_id = :t "
                                                  "ORDER BY p.status = 'revoked', lower(p.name)"), {"t": tenant_id})
            return [_record(r).profile for r in rows]

    async def record(self, tenant_id: UUID, voice_id: UUID) -> VoiceRecord | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            try:
                return await self._one(s, tenant_id, voice_id)
            except AppError:
                return None

    async def approved(self, tenant_id: UUID) -> list[VoiceRecord]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(_SELECT + " WHERE p.tenant_id = :t AND p.status = 'approved' "
                                                  "ORDER BY lower(p.name)"), {"t": tenant_id})
            return [_record(r) for r in rows]

    async def count_active(self, tenant_id: UUID) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return (await s.execute(text("SELECT count(*) FROM voice_profiles WHERE tenant_id = :t "
                                         "AND status = ANY(:a)"), {"t": tenant_id, "a": list(ACTIVE)})).scalar_one()

    async def create(self, tenant_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                voice_id = (await s.execute(text("""
                    INSERT INTO voice_profiles (tenant_id, name, description, owner_name, allowed_keys, requested_by)
                    VALUES (:t, :n, :d, :o, :k, :by) RETURNING id"""),
                    {"t": tenant_id, "n": draft.name, "d": draft.description, "o": draft.owner_name,
                     "k": list(draft.allowed_keys), "by": actor})).scalar_one()
                await self._log(s, tenant_id, "voice.created", voice_id, actor)
                return (await self._one(s, tenant_id, voice_id)).profile
        except IntegrityError:
            raise AppError(*_EXISTS) from None

    async def create_designed(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, gender: str,
                              engine_voice: str, sample_key: str, seconds: float, actor: str) -> VoiceProfile:
        """Tasarlanmış ses: rıza yok, doğrudan onay bekler (dört göz)."""
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                await s.execute(text("""
                    INSERT INTO voice_profiles (tenant_id, id, name, description, owner_name, allowed_keys,
                                                requested_by, status, kind, gender, engine_voice, sample_key,
                                                sample_seconds)
                    VALUES (:t, :i, :n, :d, :o, :k, :by, 'approval_pending', 'designed', :g, :ev, :sk, :sec)"""),
                    {"t": tenant_id, "i": voice_id, "n": draft.name, "d": draft.description, "o": draft.owner_name,
                     "k": list(draft.allowed_keys), "by": actor, "g": gender, "ev": engine_voice, "sk": sample_key,
                     "sec": seconds})
                await self._log(s, tenant_id, "voice.designed", voice_id, actor)
                return (await self._one(s, tenant_id, voice_id)).profile
        except IntegrityError:
            raise AppError(*_EXISTS) from None

    async def update(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                found = (await s.execute(text("""
                    UPDATE voice_profiles SET name = :n, description = :d, owner_name = :o, allowed_keys = :k,
                           updated_at = now()
                    WHERE tenant_id = :t AND id = :i AND status <> 'revoked' RETURNING id"""),
                    {"t": tenant_id, "i": voice_id, "n": draft.name, "d": draft.description,
                     "o": draft.owner_name, "k": list(draft.allowed_keys)})).scalar_one_or_none()
                if found is None:
                    raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
                await self._log(s, tenant_id, "voice.updated", voice_id, actor)
                return (await self._one(s, tenant_id, voice_id)).profile
        except IntegrityError:
            raise AppError(*_EXISTS) from None

    async def transition(self, tenant_id: UUID, voice_id: UUID, expected: tuple[str, ...], status: str,
                         actor: str, action: str) -> VoiceProfile:
        extra = {"approved": ", approved_by = :by, approved_at = now()",
                 "revoked": ", revoked_by = :by, revoked_at = now(), sample_key = NULL"}.get(status, "")
        async with tenant_session(self._sessions, tenant_id) as s:
            found = (await s.execute(text(f"""
                UPDATE voice_profiles SET status = :s, updated_at = now(){extra}
                WHERE tenant_id = :t AND id = :i AND status = ANY(:e) RETURNING id"""),
                {"t": tenant_id, "i": voice_id, "s": status, "e": list(expected), "by": actor})).scalar_one_or_none()
            if found is None:
                await self._one(s, tenant_id, voice_id)          # yoksa not_found
                raise AppError("invalid_voice_state", 409, "Sesin durumu değişmiş; sayfayı yenile")
            if status == "revoked":
                await s.execute(text("UPDATE voice_consents SET evidence_key = NULL, status = CASE WHEN status IN "
                                     "('pending', 'verified') THEN 'expired' ELSE status END "
                                     "WHERE tenant_id = :t AND voice_id = :i"), {"t": tenant_id, "i": voice_id})
            await self._log(s, tenant_id, action, voice_id, actor)
            return (await self._one(s, tenant_id, voice_id)).profile

    async def delete(self, tenant_id: UUID, voice_id: UUID, expected: tuple[str, ...], actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            found = (await s.execute(text("DELETE FROM voice_profiles WHERE tenant_id = :t AND id = :i "
                                          "AND status = ANY(:e) RETURNING id"),
                                     {"t": tenant_id, "i": voice_id, "e": list(expected)})).scalar_one_or_none()
            if found is None:
                await self._one(s, tenant_id, voice_id)
                raise AppError("invalid_voice_state", 409, "Onaylı ya da askıdaki ses silinmez; önce geri çek")
            await self._log(s, tenant_id, "voice.deleted", voice_id, actor)

    async def set_access(self, tenant_id: UUID, voice_id: UUID, groups: tuple[str, ...], actor: str) -> VoiceProfile:
        async with tenant_session(self._sessions, tenant_id) as s:
            before = (await self._one(s, tenant_id, voice_id)).profile.allowed_groups
            await s.execute(text("UPDATE voice_profiles SET allowed_groups = :g, updated_at = now() "
                                 "WHERE tenant_id = :t AND id = :i"),
                            {"t": tenant_id, "i": voice_id, "g": list(groups)})
            if before != groups:
                await self._log(s, tenant_id, "voice.access", voice_id, actor, old_groups=list(before),
                                groups=list(groups))
            return (await self._one(s, tenant_id, voice_id)).profile

    async def open_consent(self, tenant_id: UUID, voice_id: UUID, consent_id: UUID, secret_hash: bytes,
                           phrase: str, version: str, expires_at: datetime, actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            found = (await s.execute(text("""
                UPDATE voice_profiles SET status = 'consent_pending', updated_at = now()
                WHERE tenant_id = :t AND id = :i AND status IN ('draft', 'consent_pending') RETURNING id"""),
                {"t": tenant_id, "i": voice_id})).scalar_one_or_none()
            if found is None:
                await self._one(s, tenant_id, voice_id)
                raise AppError("invalid_voice_state", 409, "Sesin durumu değişmiş; sayfayı yenile")
            await s.execute(text("UPDATE voice_consents SET status = 'expired' WHERE tenant_id = :t "
                                 "AND voice_id = :i AND status IN ('pending', 'verified')"),
                            {"t": tenant_id, "i": voice_id})
            await s.execute(text("""
                INSERT INTO voice_consents (tenant_id, id, voice_id, secret_hash, consent_version, phrase, created_by,
                                            expires_at)
                VALUES (:t, :c, :i, :h, :v, :p, :by, :x)"""),
                {"t": tenant_id, "c": consent_id, "i": voice_id, "h": secret_hash, "v": version, "p": phrase,
                 "by": actor, "x": expires_at})
            await self._log(s, tenant_id, "voice.consent_requested", voice_id, actor)

    async def consent(self, tenant_id: UUID, consent_id: UUID) -> ConsentRecord | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            r = (await s.execute(text("""
                SELECT c.id, c.voice_id, c.secret_hash, c.status, c.phrase, c.consent_version, c.attempts,
                       c.expires_at, c.evidence_key, p.name, p.owner_name, p.status AS voice_status
                FROM voice_consents c JOIN voice_profiles p ON p.tenant_id = c.tenant_id AND p.id = c.voice_id
                WHERE c.tenant_id = :t AND c.id = :c"""), {"t": tenant_id, "c": consent_id})).one_or_none()
            if r is None:
                return None
            return ConsentRecord(r.id, r.voice_id, bytes(r.secret_hash), ConsentStatus(r.status), r.phrase,
                                 r.consent_version, r.attempts, r.expires_at, r.name, r.owner_name,
                                 VoiceStatus(r.voice_status), r.evidence_key)

    async def record_attempt(self, tenant_id: UUID, consent_id: UUID, score: float, *, passed: bool,
                             evidence_key: str | None) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            r = (await s.execute(text("""
                UPDATE voice_consents SET attempts = attempts + 1, score = :sc,
                       status = CASE WHEN :ok THEN 'verified' ELSE status END,
                       verified_at = CASE WHEN :ok THEN now() ELSE verified_at END,
                       evidence_key = COALESCE(:ek, evidence_key)
                WHERE tenant_id = :t AND id = :c AND status IN ('pending', 'verified')
                RETURNING attempts, voice_id"""),
                {"t": tenant_id, "c": consent_id, "sc": score, "ok": passed, "ek": evidence_key})).one()
            if passed:
                await self._audit(s, tenant_id).append("voice.consent_verified", resource=str(r.voice_id),
                                                       actor_type="system", detail={"score": score})
            return max(0, MAX_ATTEMPTS - r.attempts)

    async def accept(self, tenant_id: UUID, consent_id: UUID, engine_voice: str, sample_key: str,
                     seconds: float) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            voice_id = (await s.execute(text("""
                UPDATE voice_consents SET status = 'accepted', decided_at = now()
                WHERE tenant_id = :t AND id = :c AND status = 'verified' AND expires_at > now()
                RETURNING voice_id"""), {"t": tenant_id, "c": consent_id})).scalar_one_or_none()
            found = voice_id and (await s.execute(text("""
                UPDATE voice_profiles SET status = 'approval_pending', engine_voice = :e, sample_key = :k,
                       sample_seconds = :sec, updated_at = now()
                WHERE tenant_id = :t AND id = :i AND status = 'consent_pending' RETURNING id"""),
                {"t": tenant_id, "i": voice_id, "e": engine_voice, "k": sample_key,
                 "sec": seconds})).scalar_one_or_none()
            if not found:
                raise AppError("phrase_not_verified", 409, "Önce doğrulama cümlesini sesli oku")
            await self._audit(s, tenant_id).append("voice.consent_given", resource=str(voice_id),
                                                   actor_type="system", detail={"seconds": round(seconds, 1)})

    async def decline(self, tenant_id: UUID, consent_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            voice_id = (await s.execute(text("""
                UPDATE voice_consents SET status = 'declined', decided_at = now()
                WHERE tenant_id = :t AND id = :c AND status IN ('pending', 'verified') AND expires_at > now()
                RETURNING voice_id"""), {"t": tenant_id, "c": consent_id})).scalar_one_or_none()
            if voice_id is None:
                raise AppError("consent_link_invalid", 404, "Bağlantı geçersiz ya da süresi dolmuş")
            await s.execute(text("UPDATE voice_profiles SET status = 'draft', updated_at = now() "
                                 "WHERE tenant_id = :t AND id = :i AND status = 'consent_pending'"),
                            {"t": tenant_id, "i": voice_id})
            await self._audit(s, tenant_id).append("voice.consent_declined", resource=str(voice_id),
                                                   actor_type="system", detail={})

    async def media_keys(self, tenant_id: UUID, voice_id: UUID) -> list[str]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text("""
                SELECT sample_key AS k FROM voice_profiles WHERE tenant_id = :t AND id = :i AND sample_key IS NOT NULL
                UNION ALL
                SELECT evidence_key FROM voice_consents WHERE tenant_id = :t AND voice_id = :i
                  AND evidence_key IS NOT NULL"""), {"t": tenant_id, "i": voice_id})
            return [r.k for r in rows]


class PgDesignCandidates:
    """Ses tasarlama adayları (göç 0089): RLS + açık tenant_id; örnek nesne deposunda."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def add(self, tenant_id: UUID, candidate_id: UUID, sample_key: str, seconds: float, actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO voice_design_candidates (tenant_id, id, sample_key, seconds, created_by)
                VALUES (:t, :i, :k, :sec, :by)"""),
                {"t": tenant_id, "i": candidate_id, "k": sample_key, "sec": seconds, "by": actor})

    async def get(self, tenant_id: UUID, candidate_id: UUID, newer_than: datetime) -> tuple[str, float] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT sample_key, seconds FROM voice_design_candidates
                 WHERE tenant_id = :t AND id = :i AND created_at > :since"""),
                {"t": tenant_id, "i": candidate_id, "since": newer_than})).one_or_none()
        return (row.sample_key, row.seconds) if row else None

    async def count_since(self, tenant_id: UUID, since: datetime) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return (await s.execute(text("""
                SELECT count(*) FROM voice_design_candidates WHERE tenant_id = :t AND created_at > :since"""),
                {"t": tenant_id, "since": since})).scalar_one()

    async def drop(self, tenant_id: UUID, candidate_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("DELETE FROM voice_design_candidates WHERE tenant_id = :t AND id = :i"),
                            {"t": tenant_id, "i": candidate_id})

    async def expired(self, tenant_id: UUID, older_than: datetime) -> list[tuple[UUID, str]]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text("""
                SELECT id, sample_key FROM voice_design_candidates WHERE tenant_id = :t AND created_at <= :before"""),
                {"t": tenant_id, "before": older_than})).all()
        return [(r.id, r.sample_key) for r in rows]
