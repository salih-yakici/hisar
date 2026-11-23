"""voice sözleşme sahtesi: `FakeVoiceStore` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from hisar_core.errors import AppError


class FakeVoiceStore:
    """Kurum sesleri ve rızaları (göç 0086'nın davranışı: kurum ayrımı, tekil ad, koşullu durum geçişi)."""

    def __init__(self):
        self.voices: dict = {}                   # (tenant, id) → dict
        self.consents: dict = {}                 # (tenant, id) → dict
        self.audit: list = []

    def _profile(self, tenant_id, v):
        from modules.voice.contract import ConsentState, VoiceProfile
        last = max((c for (t, _), c in self.consents.items() if t == tenant_id and c["voice_id"] == v["id"]),
                   key=lambda c: c["n"], default=None)
        consent = ConsentState(last["status"], last["expires_at"], last["score"], last["decided_at"]) if last else None
        return VoiceProfile(v["id"], v["name"], v["description"], v["owner_name"], v["status"],
                            tuple(v["allowed_keys"]), v["requested_by"], v["approved_by"], v["sample_seconds"],
                            v["created_at"], v["updated_at"], v["approved_at"], v["revoked_at"], consent,
                            v.get("kind", "clone"), v.get("gender"), tuple(v.get("allowed_groups", ())))

    def _record(self, tenant_id, v):
        from modules.voice.ports import VoiceRecord
        return VoiceRecord(self._profile(tenant_id, v), v["engine_voice"], v["sample_key"])

    def _get(self, tenant_id, voice_id):
        v = self.voices.get((tenant_id, voice_id))
        if v is None:
            raise AppError("not_found", 404, "yok")
        return v

    def _name_taken(self, tenant_id, name, skip=None):
        return any(t == tenant_id and v["name"].lower() == name.lower() and v["id"] != skip
                   for (t, _), v in self.voices.items())

    async def list(self, tenant_id):
        rows = [v for (t, _), v in self.voices.items() if t == tenant_id]
        return [self._profile(tenant_id, v) for v in sorted(rows, key=lambda v: (v["status"] == "revoked",
                                                                                   v["name"].lower()))]

    async def record(self, tenant_id, voice_id):
        v = self.voices.get((tenant_id, voice_id))
        return self._record(tenant_id, v) if v else None

    async def approved(self, tenant_id):
        return [self._record(tenant_id, v) for (t, _), v in sorted(self.voices.items(), key=lambda x: x[1]["name"])
                if t == tenant_id and v["status"] == "approved"]

    async def count_active(self, tenant_id):
        return sum(1 for (t, _), v in self.voices.items() if t == tenant_id and v["status"] != "revoked")

    async def create(self, tenant_id, draft, actor):
        if self._name_taken(tenant_id, draft.name):
            raise AppError("voice_exists", 409, "var")
        now = datetime.now(UTC)
        v = {"id": uuid4(), "name": draft.name, "description": draft.description, "owner_name": draft.owner_name,
             "status": "draft", "allowed_keys": list(draft.allowed_keys), "requested_by": actor, "approved_by": None,
             "sample_seconds": None, "created_at": now, "updated_at": now, "approved_at": None, "revoked_at": None,
             "engine_voice": None, "sample_key": None}
        self.voices[(tenant_id, v["id"])] = v
        self.audit.append(("voice.created", v["id"]))
        return self._profile(tenant_id, v)

    async def create_designed(self, tenant_id, voice_id, draft, gender, engine_voice, sample_key, seconds, actor):
        if self._name_taken(tenant_id, draft.name):
            raise AppError("voice_exists", 409, "var")
        now = datetime.now(UTC)
        v = {"id": voice_id, "name": draft.name, "description": draft.description, "owner_name": draft.owner_name,
             "status": "approval_pending", "allowed_keys": list(draft.allowed_keys), "requested_by": actor,
             "approved_by": None, "sample_seconds": seconds, "created_at": now, "updated_at": now,
             "approved_at": None, "revoked_at": None, "engine_voice": engine_voice, "sample_key": sample_key,
             "kind": "designed", "gender": gender}
        self.voices[(tenant_id, voice_id)] = v
        self.audit.append(("voice.designed", voice_id))
        return self._profile(tenant_id, v)

    async def update(self, tenant_id, voice_id, draft, actor):
        v = self._get(tenant_id, voice_id)
        if v["status"] == "revoked":
            raise AppError("not_found", 404, "yok")
        if self._name_taken(tenant_id, draft.name, skip=voice_id):
            raise AppError("voice_exists", 409, "var")
        v.update(name=draft.name, description=draft.description, owner_name=draft.owner_name,
                 allowed_keys=list(draft.allowed_keys))
        return self._profile(tenant_id, v)

    async def transition(self, tenant_id, voice_id, expected, status, actor, action):
        v = self._get(tenant_id, voice_id)
        if v["status"] not in expected:
            raise AppError("invalid_voice_state", 409, "değişmiş")
        v["status"] = status
        if status == "approved" and v["approved_by"] is None:
            v.update(approved_by=actor, approved_at=datetime.now(UTC))
        if status == "revoked":
            v.update(revoked_at=datetime.now(UTC), sample_key=None)
            for (t, _), c in self.consents.items():
                if t == tenant_id and c["voice_id"] == voice_id:
                    c["evidence_key"] = None
                    if c["status"] in ("pending", "verified"):
                        c["status"] = "expired"
        self.audit.append((action, voice_id))
        return self._profile(tenant_id, v)

    async def delete(self, tenant_id, voice_id, expected, actor):
        v = self._get(tenant_id, voice_id)
        if v["status"] not in expected:
            raise AppError("invalid_voice_state", 409, "silinmez")
        del self.voices[(tenant_id, voice_id)]
        self.consents = {k: c for k, c in self.consents.items() if not (k[0] == tenant_id
                                                                         and c["voice_id"] == voice_id)}

    async def set_access(self, tenant_id, voice_id, groups, actor):
        v = self._get(tenant_id, voice_id)
        if tuple(v.get("allowed_groups", ())) != tuple(groups):
            self.audit.append(("voice.access", voice_id, actor))
        v["allowed_groups"] = tuple(groups)
        return self._profile(tenant_id, v)

    async def open_consent(self, tenant_id, voice_id, consent_id, secret_hash, phrase, version, expires_at, actor):
        v = self._get(tenant_id, voice_id)
        if v["status"] not in ("draft", "consent_pending"):
            raise AppError("invalid_voice_state", 409, "değişmiş")
        v["status"] = "consent_pending"
        for (t, _), c in self.consents.items():
            if t == tenant_id and c["voice_id"] == voice_id and c["status"] in ("pending", "verified"):
                c["status"] = "expired"
        self.consents[(tenant_id, consent_id)] = {
            "id": consent_id, "voice_id": voice_id, "secret_hash": secret_hash, "status": "pending", "phrase": phrase,
            "version": version, "attempts": 0, "expires_at": expires_at, "score": None, "decided_at": None,
            "evidence_key": None, "n": len(self.consents)}

    async def consent(self, tenant_id, consent_id):
        from modules.voice.ports import ConsentRecord
        c = self.consents.get((tenant_id, consent_id))
        if c is None:
            return None
        v = self.voices[(tenant_id, c["voice_id"])]
        return ConsentRecord(c["id"], c["voice_id"], c["secret_hash"], c["status"], c["phrase"], c["version"],
                             c["attempts"], c["expires_at"], v["name"], v["owner_name"], v["status"],
                             c["evidence_key"])

    async def record_attempt(self, tenant_id, consent_id, score, passed, evidence_key):
        from modules.voice.domain.library import MAX_ATTEMPTS
        c = self.consents[(tenant_id, consent_id)]
        c["attempts"] += 1
        c["score"] = score
        if passed:
            c["status"] = "verified"
        c["evidence_key"] = evidence_key or c["evidence_key"]
        return max(0, MAX_ATTEMPTS - c["attempts"])

    async def accept(self, tenant_id, consent_id, engine_voice, sample_key, seconds):
        c = self.consents.get((tenant_id, consent_id))
        v = self.voices.get((tenant_id, c["voice_id"])) if c else None
        if not c or c["status"] != "verified" or c["expires_at"] <= datetime.now(UTC) or v["status"] != "consent_pending":
            raise AppError("phrase_not_verified", 409, "doğrulanmadı")
        c.update(status="accepted", decided_at=datetime.now(UTC))
        v.update(status="approval_pending", engine_voice=engine_voice, sample_key=sample_key, sample_seconds=seconds)

    async def decline(self, tenant_id, consent_id):
        c = self.consents.get((tenant_id, consent_id))
        if not c or c["status"] not in ("pending", "verified") or c["expires_at"] <= datetime.now(UTC):
            raise AppError("consent_link_invalid", 404, "geçersiz")
        c.update(status="declined", decided_at=datetime.now(UTC))
        v = self.voices[(tenant_id, c["voice_id"])]
        if v["status"] == "consent_pending":
            v["status"] = "draft"

    async def media_keys(self, tenant_id, voice_id):
        v = self.voices.get((tenant_id, voice_id))
        keys = [v["sample_key"]] if v and v["sample_key"] else []
        return keys + [c["evidence_key"] for (t, _), c in self.consents.items()
                       if t == tenant_id and c["voice_id"] == voice_id and c["evidence_key"]]
