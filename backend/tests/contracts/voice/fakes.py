"""voice sözleşme testlerinin bellek içi depoları (Postgres'teki davranışın aynısı: kurum ayrımı, tekil yazılış)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from hisar_core.errors import AppError
from modules.voice.contract import LexiconEntry

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


class FakeLexiconStore:
    def __init__(self):
        self.rows: dict = {}                     # (tenant, id) → LexiconEntry
        self.audit: list = []

    def _taken(self, tenant_id, kind, term, skip=None):
        return any(t == tenant_id and e.kind == kind and e.term.lower() == term.lower() and e.id != skip
                   for (t, _), e in self.rows.items())

    async def list(self, tenant_id, kind=None):
        return sorted((e for (t, _), e in self.rows.items() if t == tenant_id and kind in (None, e.kind)),
                      key=lambda e: (e.kind, e.term.lower()))

    async def count(self, tenant_id):
        return sum(1 for t, _ in self.rows if t == tenant_id)

    async def add(self, tenant_id, entry, actor):
        if self._taken(tenant_id, entry.kind, entry.term):
            raise AppError("lexicon_entry_exists", 409, "var")
        row = LexiconEntry(uuid4(), entry.kind, entry.term, entry.reading, entry.case_sensitive, entry.note, actor,
                           datetime.now(UTC))
        self.rows[(tenant_id, row.id)] = row
        self.audit.append(("voice.lexicon_added", row.id))
        return row

    async def update(self, tenant_id, entry_id, entry, actor):
        row = self.rows.get((tenant_id, entry_id))
        if row is None or row.kind != entry.kind:
            raise AppError("not_found", 404, "yok")
        if self._taken(tenant_id, entry.kind, entry.term, skip=entry_id):
            raise AppError("lexicon_entry_exists", 409, "var")
        row = replace(row, term=entry.term, reading=entry.reading, case_sensitive=entry.case_sensitive,
                      note=entry.note)
        self.rows[(tenant_id, entry_id)] = row
        return row

    async def delete(self, tenant_id, entry_id, actor):
        if self.rows.pop((tenant_id, entry_id), None) is None:
            raise AppError("not_found", 404, "yok")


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


class FakeObjects:
    def __init__(self):
        self.data: dict = {}

    async def put(self, key, data, content_type):
        self.data[key] = data

    async def get(self, key):
        return self.data.get(key)

    async def delete(self, keys):
        for k in keys:
            self.data.pop(k, None)


class FakeRegistry:
    def __init__(self):
        self.voices: dict = {}

    async def names(self):
        return set(self.voices)

    async def upload(self, name, audio, filename, content_type, consent):
        self.voices[name] = audio

    async def delete(self, name):
        self.voices.pop(name, None)


MEDIA = {"wav": "audio/wav", "flac": "audio/flac", "mp3": "audio/mpeg", "opus": "audio/ogg", "pcm": "audio/pcm"}


class FakeWatermarker:
    """Filigran servisinin sahtesi: sesi değiştirmez, çağrıyı kaydeder; okuma sonucu testten verilir."""

    def __init__(self, reading=None, fail=None):
        self.embedded: list = []                 # (ses, kod, biçim)
        self.reading, self.fail = reading, fail

    async def embed(self, audio, code, response_format):
        from modules.voice.ports import Marked
        if self.fail:
            raise self.fail
        self.embedded.append((audio, code, response_format))
        return Marked(audio, MEDIA[response_format], 1500)

    async def embed_pcm(self, pcm, code, rate):
        if self.fail:
            raise self.fail
        self.embedded.append((pcm, code, f"pcm@{rate}"))
        return pcm

    async def read(self, audio):
        if self.fail:
            raise self.fail
        return self.reading


class FakeSynthesisLog:
    def __init__(self):
        self.rows: list = []                     # (tenant, Synthesis, voice_id)

    async def record(self, tenant_id, entry):
        from modules.voice.contract import Synthesis
        self.rows.append((tenant_id, Synthesis(uuid4(), entry.voice, entry.voice_name, entry.channel, entry.actor,
                                               entry.chars, entry.duration_ms, datetime.now(UTC)), entry.voice_id))

    def _mine(self, tenant_id):
        return [(s, v) for t, s, v in reversed(self.rows) if t == tenant_id]

    async def for_voice(self, tenant_id, voice_id, limit):
        return [s for s, v in self._mine(tenant_id) if v == voice_id][:limit]

    async def near_duration(self, tenant_id, duration_ms, tolerance_ms, limit):
        return [s for s, _ in self._mine(tenant_id) if abs(s.duration_ms - duration_ms) <= tolerance_ms][:limit]

    async def purge(self, tenant_id, older_than_days):
        before = len(self.rows)
        self.rows = [r for r in self.rows if r[0] != tenant_id
                     or (datetime.now(UTC) - r[1].created_at).days < older_than_days]
        return before - len(self.rows)


class FakeJobs:
    def __init__(self):
        self.jobs: list = []

    async def enqueue(self, job):
        self.jobs.append(job)


class FakeBatchStore:
    """PgBatchStore'un bellek içi karşılığı (durum geçişleri ve sınırlar aynı)."""

    def __init__(self, jobs=None):
        self.batches: dict = {}                  # (tenant, id) → dict
        self.items: dict = {}                    # (tenant, id) → dict
        self.jobs = jobs or FakeJobs()
        self.audit: list = []

    def _view(self, t, b):
        from modules.voice.contract import Batch
        items = [i for (tt, _), i in self.items.items() if tt == t and i["batch_id"] == b["id"]]
        return Batch(b["id"], b["name"], b["channel"], b["status"], b["language"], b["questions"], b["night"],
                     b["created_by"], len(items), sum(i["status"] == "done" for i in items),
                     sum(i["status"] == "failed" for i in items), b["error_code"], b["created_at"],
                     b["started_at"], b["finished_at"], b["not_before"])

    def _file(self, i):
        from modules.voice.contract import BatchItem
        from modules.voice.ports import BatchFile
        item = BatchItem(i["id"], i["filename"], i["size"], i["status"], i["error_code"], i["duration_s"],
                         i["summary"], i["sentiment"], tuple(i["topics"]), tuple(i["answers"]), i["truncated"],
                         i["processed_at"])
        return BatchFile(item, i["content_type"], i["audio_key"], i["transcript_key"])

    def _row(self, t, batch_id):
        b = self.batches.get((t, batch_id))
        if b is None:
            raise AppError("not_found", 404, "yok")
        return b

    async def create(self, tenant_id, draft, channel, actor, open_limit):
        from modules.voice.contract import BATCH_OPEN
        if sum(1 for (t, _), b in self.batches.items() if t == tenant_id and b["status"] in BATCH_OPEN) >= open_limit:
            return None
        b = {"id": uuid4(), "name": draft.name, "channel": channel, "status": "draft", "language": draft.language,
             "questions": draft.questions, "night": draft.night, "created_by": actor, "error_code": None,
             "created_at": datetime.now(UTC), "started_at": None, "finished_at": None, "not_before": None,
             "key_sealed": None}
        self.batches[(tenant_id, b["id"])] = b
        self.audit.append(("voice.batch_created", b["id"]))
        return self._view(tenant_id, b)

    async def add_item(self, tenant_id, batch_id, item_id, filename, content_type, size, audio_key, files_max):
        b = self._row(tenant_id, batch_id)
        if b["status"] != "draft":
            raise AppError("invalid_batch_state", 409, "durum")
        count = sum(1 for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id)
        if count >= files_max:
            return None
        i = {"id": item_id, "batch_id": batch_id, "position": count + 1, "filename": filename,
             "content_type": content_type, "size": size, "audio_key": audio_key, "transcript_key": None,
             "status": "pending", "error_code": None, "duration_s": None, "summary": None, "sentiment": None,
             "topics": (), "answers": (), "truncated": False, "processed_at": None}
        self.items[(tenant_id, item_id)] = i
        return self._file(i).item

    async def start(self, tenant_id, batch_id, key_sealed, status, not_before, job, actor):
        b = self._row(tenant_id, batch_id)
        has = any(t == tenant_id and i["batch_id"] == batch_id for (t, _), i in self.items.items())
        if b["status"] != "draft" or not has:
            raise AppError("invalid_batch_state", 409, "durum")
        b.update(status=status, key_sealed=key_sealed, not_before=not_before)
        await self.jobs.enqueue(job)
        self.audit.append(("voice.batch_started", batch_id))
        return self._view(tenant_id, b)

    async def get(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        return self._view(tenant_id, b) if b else None

    async def files(self, tenant_id, batch_id):
        rows = sorted((i for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id),
                      key=lambda i: i["position"])
        return [self._file(i) for i in rows]

    async def list(self, tenant_id, actor):
        rows = [b for (t, _), b in self.batches.items() if t == tenant_id and actor in (None, b["created_by"])]
        return [self._view(tenant_id, b) for b in sorted(rows, key=lambda b: b["created_at"], reverse=True)]

    async def sealed_key(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        return b["key_sealed"] if b else None

    async def claim(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        if b is None or b["status"] not in ("queued", "waiting_window", "running"):
            return False
        b.update(status="running", started_at=b["started_at"] or datetime.now(UTC))
        return True

    async def finish_item(self, tenant_id, item_id, result):
        i = self.items.get((tenant_id, item_id))
        if i is None or i["status"] != "pending":
            return
        i.update(status=result.status, error_code=result.error_code, duration_s=result.duration_s,
                 transcript_key=result.transcript_key or i["transcript_key"], summary=result.summary,
                 sentiment=result.sentiment, topics=result.topics, answers=result.answers,
                 truncated=result.truncated, processed_at=datetime.now(UTC))

    def _cancel_pending(self, tenant_id, batch_id):
        for (t, _), i in self.items.items():
            if t == tenant_id and i["batch_id"] == batch_id and i["status"] == "pending":
                i["status"] = "canceled"

    async def finish(self, tenant_id, batch_id, error_code):
        b = self.batches.get((tenant_id, batch_id))
        if b is None or b["status"] != "running":
            self._cancel_pending(tenant_id, batch_id)
            return "skipped"
        b.update(status="failed" if error_code else "done", error_code=error_code, key_sealed=None,
                 finished_at=datetime.now(UTC))
        self._cancel_pending(tenant_id, batch_id)
        return b["status"]

    async def cancel(self, tenant_id, batch_id, actor):
        from modules.voice.contract import BATCH_OPEN
        b = self._row(tenant_id, batch_id)
        if b["status"] not in BATCH_OPEN:
            raise AppError("invalid_batch_state", 409, "durum")
        b.update(status="canceled", key_sealed=None, finished_at=datetime.now(UTC))
        self._cancel_pending(tenant_id, batch_id)
        self.audit.append(("voice.batch_canceled", batch_id))
        return self._view(tenant_id, b)

    def _keys(self, tenant_id, batch_id):
        return [k for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id
                for k in (i["audio_key"], i["transcript_key"]) if k]

    async def delete(self, tenant_id, batch_id, actor):
        b = self._row(tenant_id, batch_id)
        if b["status"] in ("waiting_window", "queued", "running"):
            raise AppError("invalid_batch_state", 409, "durum")
        keys = self._keys(tenant_id, batch_id)
        await self.purge(tenant_id, batch_id)
        self.audit.append(("voice.batch_deleted", batch_id))
        return keys

    async def expired(self, tenant_id, days):
        from datetime import timedelta
        now = datetime.now(UTC)
        out = []
        for (t, bid), b in self.batches.items():
            if t != tenant_id:
                continue
            old = b["finished_at"] and b["status"] in ("done", "failed", "canceled") \
                and b["finished_at"] < now - timedelta(days=days)
            stale = b["status"] == "draft" and b["created_at"] < now - timedelta(hours=24)
            if old or stale:
                out.append((bid, self._keys(tenant_id, bid)))
        return out

    async def purge(self, tenant_id, batch_id):
        self.batches.pop((tenant_id, batch_id), None)
        for key in [k for k, i in self.items.items() if k[0] == tenant_id and i["batch_id"] == batch_id]:
            self.items.pop(key)


class FakeDesignCandidates:
    def __init__(self):
        self.rows: dict = {}                     # (tenant, id) → (anahtar, saniye, zaman)

    async def add(self, tenant_id, candidate_id, sample_key, seconds, actor):
        self.rows[(tenant_id, candidate_id)] = (sample_key, seconds, datetime.now(UTC))

    async def get(self, tenant_id, candidate_id, newer_than):
        row = self.rows.get((tenant_id, candidate_id))
        return (row[0], row[1]) if row and row[2] > newer_than else None

    async def count_since(self, tenant_id, since):
        return sum(1 for (t, _), r in self.rows.items() if t == tenant_id and r[2] > since)

    async def drop(self, tenant_id, candidate_id):
        self.rows.pop((tenant_id, candidate_id), None)

    async def expired(self, tenant_id, older_than):
        return [(i, r[0]) for (t, i), r in self.rows.items() if t == tenant_id and r[2] <= older_than]


class FakeVoiceAccess:
    """`VoiceAccess` (YT3 K9): kurumun ses kütüphanesindeki (`world.voice_store`, `FakeVoiceStore`) gruba kısıtlı ve
    geri çekilmemiş sesler: kimlik (metin) → gruplar. Kütüphane yoksa boş."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def groups(self):
        store = self._w.__dict__.get("voice_store")
        voices = store.voices.items() if store else ()
        return {str(v["id"]): tuple(v["allowed_groups"]) for (t, _), v in voices
                if t == self._t and v.get("allowed_groups") and v["status"] != "revoked"}


# --- Sesli görüşme analitiği (CallInsights) ve merkezi sözlük (CentralLexiconStore) -----------------------------
def _pg_lower(s: str) -> str:
    """Postgres `lower` (UTF-8): `İ` → `i` (Python'da `i̇` olur)."""
    return s.replace("İ", "i").lower()


def _pct(values: list, p: float):
    """`percentile_cont`: doğrusal ara değer; değer yoksa None."""
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    pos = p * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def _avg(values: list):
    v = [x for x in values if x is not None]
    return sum(v) / len(v) if v else None


def _round(v, digits: int = 1):
    return None if v is None else round(float(v), digits)


def _int(v):
    return None if v is None else round(float(v))


def _stages(rows) -> dict[str, int]:
    """Aşama → hatalı görüşme sayısı (önek başına ayrı sayılır, bilinmeyen önekler `other`'da toplanır)."""
    out: dict[str, int] = {}
    for stage in {e.split(":", 1)[0] for c in rows for e in c["errors"]}:
        n = sum(any(e.split(":", 1)[0] == stage for e in c["errors"]) for c in rows)
        key = stage if stage in ("stt", "llm", "tts") else "other"
        out[key] = out.get(key, 0) + n
    return out


def _topics(rows) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in rows:
        for t in c["topics"]:
            out[_pg_lower(t)] = out.get(_pg_lower(t), 0) + 1
    return out


def _rates(rows) -> dict[str, dict[str, int]]:
    """Analizi biten görüşmelerde sonucu olan kontrol maddeleri: madde → sonuç → sayı."""
    out: dict[str, dict[str, int]] = {}
    for c in rows:
        if c["analysis_status"] != "done":
            continue
        for x in c["checklist"] or []:
            if "result" in x:
                out.setdefault(x["item"], {}).setdefault(x["result"], 0)
                out[x["item"]][x["result"]] += 1
    return out


def _daily(rows, start, end, zone) -> list:
    from modules.voice.contract import CallDay
    out, d = [], start
    while d <= end:
        day = [c for c in rows if c["created_at"].astimezone(zone).date() == d]
        out.append(CallDay(d, len(day), sum(bool(c["errors"]) for c in day),
                           sum(not c["errors"] and c["end_reason"] == "client_left" for c in day)))
        d += timedelta(days=1)
    return out


def _weekly(rows, zone) -> dict:
    """Haftanın pazartesisi (kurumun saat diliminde) → tonu olan görüşmelerin sayısı."""
    out: dict = {}
    for c in rows:
        if c["sentiment"] is not None:
            local = c["created_at"].astimezone(zone).date()
            w = out.setdefault(local - timedelta(days=local.weekday()), {"olumlu": 0, "notr": 0, "olumsuz": 0})
            if c["sentiment"] in w:
                w[c["sentiment"]] += 1
    return out


class FakeCallInsights:
    """`CallInsights` + görüşme kaydının yazma yüzü (`PgCallLog.record` / `save_analysis`, testin tohumu): kurum
    ayrımı (RLS gibi), günler kurumun saat diliminde, liste en yeni önce; ayrıntıyı okuma `voice.call_viewed`
    denetimine yazılır (`audit`: kurum, eylem, kayıt, ayrıntı). `filters` / `timezones` portal testleri için."""

    def __init__(self) -> None:
        self.calls: dict[UUID, dict] = {}
        self.audit: list[tuple[UUID, str, str, dict]] = []
        self.filters: list = []
        self.timezones: list[str] = []

    # yazma yüzü (tohum)
    async def record(self, tenant_id, actor, call, call_id=None, status="none", key_sealed=None, job=None):
        call_id = call_id or uuid4()
        self.calls[call_id] = {
            "tenant": tenant_id, "id": call_id, "assistant": call.assistant, "actor": actor,
            "created_at": datetime.now(UTC), "duration_s": call.duration_s, "turns": call.turns,
            "stt": call.stt, "llm": call.llm, "tts": call.tts, "end_reason": call.end_reason,
            "errors": tuple(call.errors), "user_talk_s": call.user_talk_s, "bot_talk_s": call.bot_talk_s,
            "interruptions": call.interruptions, "latency": call.latency,
            "checklist": [{"item": c} for c in call.checklist] or None, "analysis_status": status,
            "summary": None, "sentiment": None, "topics": (), "reason": None, "quality_score": None,
            "analysis_error": None, "purged": False, "totals": tuple(call.totals),
            "latency_parts": dict(call.latency_parts) if call.latency_parts else None,
            "transcript": tuple(call.transcript)}
        return call_id

    async def save_analysis(self, tenant_id, call_id, analysis):
        c = self.calls.get(call_id)
        if c is None or c["tenant"] != tenant_id or c["analysis_status"] != "pending":
            return
        c.update(analysis_status="done", analysis_error=None, summary=analysis.summary,
                 sentiment=analysis.sentiment, topics=tuple(analysis.topics), reason=analysis.reason,
                 checklist=[x.to_dict() for x in analysis.checks] or None, quality_score=analysis.score)

    # okuma yüzü
    @staticmethod
    def _row(c):
        from modules.voice.contract import CallRow
        return CallRow(c["id"], c["assistant"], c["actor"], c["created_at"], c["duration_s"], c["turns"],
                       c["end_reason"], c["errors"], c["interruptions"], c["latency"][0], c["analysis_status"],
                       c["sentiment"], c["quality_score"])

    def _base(self, tenant_id, start, end, tz, assistant=None, check_item=None, check_result=None):
        zone = ZoneInfo(tz)

        def checked(c):
            if not check_item:
                return True
            want = {"item": check_item, **({"result": check_result} if check_result else {})}
            return any(isinstance(x, dict) and want.items() <= x.items() for x in c["checklist"] or [])
        return [c for c in self.calls.values()
                if c["tenant"] == tenant_id and start <= c["created_at"].astimezone(zone).date() <= end
                and (not assistant or c["assistant"] == assistant) and checked(c)]

    async def list(self, tenant_id, f, timezone):
        self.filters.append(f)
        self.timezones.append(timezone)
        rows = [c for c in self._base(tenant_id, f.start, f.end, timezone, f.assistant, f.check_item, f.check_result)
                if (not f.end_reason or c["end_reason"] == f.end_reason)
                and (not f.sentiment or c["sentiment"] == f.sentiment) and (not f.errors_only or c["errors"])]
        rows.sort(key=lambda c: c["created_at"], reverse=True)
        return [self._row(c) for c in rows[f.offset:f.offset + f.limit]], len(rows)

    async def get(self, tenant_id, call_id, viewer):
        from modules.voice.contract import CallDetail, CallTurnView
        c = self.calls.get(call_id)
        if c is None or c["tenant"] != tenant_id:
            return None
        self.audit.append((tenant_id, "voice.call_viewed", str(call_id), {"by": viewer}))
        turns = () if c["purged"] else tuple(CallTurnView(i, t.role, t.text, t.at_ms, t.interrupted)
                                             for i, t in enumerate(c["transcript"]))
        return CallDetail(self._row(c), c["stt"], c["llm"], c["tts"], c["user_talk_s"], c["bot_talk_s"],
                          c["latency"][1], c["summary"], c["topics"], c["reason"],
                          tuple(x for x in (c["checklist"] or []) if isinstance(x, dict)), c["analysis_error"],
                          c["purged"], turns, c["totals"], c["latency_parts"])

    async def stats(self, tenant_id, start, end, timezone, assistant=None, check_item=None, check_result=None):
        from modules.voice.contract import CallCheckRate, CallFunnel, CallStatsView, CallWeek
        self.filters.append(("stats", check_item, check_result))
        self.timezones.append(timezone)
        rows, zone = self._base(tenant_id, start, end, timezone, assistant, check_item, check_result), \
            ZoneInfo(timezone)
        talked = [c for c in rows if c["user_talk_s"] is not None and c["duration_s"] > 0]
        duration = sum(c["duration_s"] for c in talked)

        def share(key):
            parts = [c[key] for c in talked if c[key] is not None]
            return _round(sum(parts) / duration, 3) if parts and duration else None
        user_pct, bot_pct = share("user_talk_s"), share("bot_talk_s")
        by_stage, topics, rates = _stages(rows), _topics(rows), _rates(rows)
        daily, weeks = _daily(rows, start, end, zone), _weekly(rows, zone)

        def counts(key):
            out: dict = {}
            for c in rows:
                if c[key] is not None:
                    out[c[key]] = out.get(c[key], 0) + 1
            return out
        spoke = [c for c in rows if c["turns"] > 0 or (c["user_talk_s"] or 0) > 0
                 or any(t.role == "user" for t in c["transcript"])]
        answered = [c for c in rows if c["turns"] > 0]
        clean = [c for c in answered if not c["errors"]]
        avg = (lambda key, i: _avg([c[key][i] for c in rows]))   # noqa: E731
        return CallStatsView(
            calls=len(rows), avg_duration_s=_round(_avg([c["duration_s"] for c in rows])),
            avg_turns=_round(_avg([c["turns"] for c in rows])),
            error_rate=_round(_avg([int(bool(c["errors"])) for c in rows]), 3), errors_by_stage=by_stage,
            avg_stt_ms=_int(avg("stt", 0)), avg_llm_ms=_int(avg("llm", 0)), avg_tts_ms=_int(avg("tts", 0)),
            avg_latency_ms=_int(avg("latency", 0)),
            avg_interruptions=_round(_avg([c["interruptions"] for c in rows])), talk_user_pct=user_pct,
            talk_bot_pct=bot_pct,
            silence_pct=None if user_pct is None or bot_pct is None else round(max(0.0, 1 - user_pct - bot_pct), 3),
            avg_quality=_round(_avg([c["quality_score"] for c in rows]), 3),
            analyzed=sum(c["analysis_status"] == "done" for c in rows),
            end_reasons=counts("end_reason"), sentiments=counts("sentiment"),
            topics=tuple(sorted(topics.items(), key=lambda kv: (-kv[1], kv[0]))[:10]),
            checks=tuple(CallCheckRate(item, v.get("uydu", 0), v.get("uymadi", 0), v.get("gecersiz", 0))
                         for item, v in sorted(rates.items())),
            daily=tuple(daily),
            funnel=CallFunnel(len(rows), len(spoke), len(answered), len(clean),
                              sum(c["sentiment"] == "olumlu" for c in clean)),
            latency_pct={k: (_int(_pct([c[k][0] for c in rows], 0.5)), _int(_pct([c[k][1] for c in rows], 0.95)))
                         for k in ("stt", "llm", "tts")}
            | {"total": (_int(_pct([c["latency"][0] for c in rows], 0.5)),
                         _int(_pct([c["latency"][1] for c in rows], 0.95)))},
            weekly=tuple(CallWeek(w, v["olumlu"], v["notr"], v["olumsuz"]) for w, v in sorted(weeks.items())),
            avg_totals={k: _int(_avg([c["totals"][i] for c in rows])) for i, k in enumerate(("stt", "llm", "tts"))})


class FakeCentralLexiconStore:
    """`CentralLexiconStore` (merkezi sözlük, göç 0094): tam yazılış tekil (`central_term_exists` 409), olmayan kayıt
    `not_found` 404, liste alan + küçük harf yazılışa göre; her yazma işlem kaydıyla (`events`: eylem, yazılış, kişi)."""

    def __init__(self, entries=()):
        self.rows: dict[UUID, object] = {}
        self.events: list[tuple[str, str, str]] = []
        for e in entries:
            self._put(uuid4(), e, "seed")

    def _put(self, i, e, actor):
        from modules.voice.contract import CentralEntry
        self.rows[i] = CentralEntry(i, e.term, e.reading, e.case_sensitive, e.stem, e.domain, actor,
                                    datetime.now(UTC))
        return self.rows[i]

    def _taken(self, term, skip=None):
        if any(r.term == term and r.id != skip for r in self.rows.values()):
            raise AppError("central_term_exists", 409, "Bu yazılış merkezi sözlükte zaten var")

    async def list(self):
        return sorted(self.rows.values(), key=lambda e: (e.domain, _pg_lower(e.term)))

    async def add(self, e, actor):
        self._taken(e.term)
        row = self._put(uuid4(), e, actor)
        self.events.append(("added", e.term, actor))
        return row

    async def update(self, i, e, actor):
        if i not in self.rows:
            raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
        self._taken(e.term, skip=i)
        self.events.append(("updated", e.term, actor))
        return self._put(i, e, actor)

    async def delete(self, i, actor):
        row = self.rows.pop(i, None)
        if row is None:
            raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
        self.events.append(("removed", row.term, actor))
