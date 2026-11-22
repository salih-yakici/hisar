"""voice `Batches` + işçi (ANAYASA §9 sözleşme testi; SES S5). Aynı testler sahte depoya ve Postgres'e.

Portalın Ses › Toplu ekranı ve `/v1/audio/batches` şuna dayanır: taslak → kayıt ekle (boyut ve sayı sınırı) → başlat
(anahtar şifreli satırda, iş kuyruğa; gece işaretliyse pencere başına ertelenir) → işçi kayıt kayıt yazıya döker ve
analiz eder (özet, duygu, konular, soruların cevabı) → bitti. Analiz başarısızsa transkript kalır; bütçe dolarsa iş
durur; iptal edilen iş işlenmez; silmede ses ve transkript gider; liste ve ayrıntı yalnızca o kurumun.
"""
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.pg_batches import PgBatchStore
from modules.voice.contract import BATCH_APP, BATCH_QUEUE, BATCH_WORKFLOW, BatchDraft, Transcript
from modules.voice.domain.batches import job_id
from modules.voice.services.batch_retention import BatchRetention
from modules.voice.services.batch_service import BatchRunner, BatchService, TransientBatchError
from tests.contracts.platform.fakes import FakeTenantTimezones
from tests.contracts.voice.fakes import FakeBatchStore, FakeJobs, FakeObjects

BOX = SecretBox("b" * 32)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)
ZONES = FakeTenantTimezones()      # kurumun saat dilimi: kurulum varsayılanı (DZ3 A5)
NOON = datetime(2026, 11, 9, 9, 0, tzinfo=UTC)          # İstanbul 12:00 (pencere dışında)
NIGHT = datetime(2026, 11, 9, 20, 30, tzinfo=UTC)       # İstanbul 23:30 (pencere içinde)
LIMITS = {Limit.VOICE_BATCHES_PER_TENANT: 2, Limit.VOICE_BATCH_FILES_MAX: 3, Limit.STT_FILE_MAX_BYTES: 1000,
          Limit.VOICE_BATCH_WINDOW_START: 22, Limit.VOICE_BATCH_WINDOW_END: 6,
          Limit.VOICE_BATCH_ANALYSIS_CHARS: 30, Limit.VOICE_BATCH_RETENTION_DAYS: 90}


class Limits:
    def __init__(self, seeded=0):
        self.seeded = seeded

    async def get(self, tenant_id, limit):
        return LIMITS[limit] + (self.seeded if limit is Limit.VOICE_BATCHES_PER_TENANT else 0)


class Speech:
    def __init__(self):
        self.calls = []

    async def transcribe(self, caller, request):
        self.calls.append((caller.key, request.filename, request.response_format, request.language))
        text = "" if request.audio == b"SESSIZ" else f"Merhaba, faturam yanlış geldi. {request.filename}"
        return Transcript(json.dumps({"text": text, "duration": 12.5, "segments": []}).encode(), "application/json")


class Chat:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, []

    async def complete_json(self, key, model, system, user, schema, name, metadata=None):
        self.calls.append((key, model, user, schema, metadata))
        if self.error:
            raise self.error
        return self.reply or {"summary": "Müşteri fatura itiraz etti.", "sentiment": "olumsuz",
                              "topics": ["fatura itirazı", "fatura itirazı", "iade"],
                              "answers": [{"question": "İptal istedi mi?", "answer": "Hayır"}]}


@pytest.fixture(params=["sahte", "postgres"])
async def env(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    jobs, objects = FakeJobs(), FakeObjects()
    sessions = None
    if request.param == "sahte":
        store, limits = FakeBatchStore(jobs), Limits()
    else:
        sessions = async_sessionmaker(app_engine, expire_on_commit=False)
        store, limits = PgBatchStore(sessions, PgAuditLog, lambda s: jobs), Limits()
    clock = {"now": NOON}
    service = BatchService(store, objects, limits, CRYPTO, ZONES, clock=lambda: clock["now"])
    yield {"svc": service, "store": store, "jobs": jobs, "objects": objects, "a": a, "b": b, "clock": clock,
           "limits": limits, "sessions": sessions}
    if sessions is not None:
        for t in (a, b):
            async with tenant_session(sessions, t) as s:
                await s.execute(text("DELETE FROM voice_batches WHERE tenant_id = :t AND created_by <> 'tohum'"),
                                {"t": t})


def caller(tenant, key="sk-kurum"):
    return ApiKeyIdentity(key, tenant, "team", "acme/ivr", {})


def runner(env, chat=None, speech=None, tenant=None):
    async def authenticate(key):
        if key == "sk-iptal":
            raise AppError("invalid_api_key", 401, "geçersiz")
        return caller(tenant or env["a"], key)
    return BatchRunner(env["store"], env["objects"], speech or Speech(), chat or Chat(), "strong", authenticate,
                       CRYPTO, env["limits"])


async def _ready(env, night=False, questions=("İptal istedi mi?",), files=2, key="sk-kurum"):
    svc, a = env["svc"], env["a"]
    batch = await svc.create(a, BatchDraft("Ekim çağrıları", "tr", questions, night), "api", "ivr")
    for n in range(files):
        await svc.add_file(a, batch.id, f"../kayit-{n}.wav", "audio/wav", b"RIFF" + bytes([n]))
    return await svc.start(a, batch.id, key)


async def _run(env, batch, r=None):
    r = r or runner(env)
    a = env["a"]
    for item_id in await r.claim(a, batch.id):
        outcome = await r.process(a, batch.id, __import__("uuid").UUID(item_id))
        if outcome.startswith("abort:"):
            return await r.finish(a, batch.id, outcome[6:])
    return await r.finish(a, batch.id)


async def test_draft_files_start_and_queue(env):
    svc, a, b = env["svc"], env["a"], env["b"]
    batch = await _ready(env)
    assert (batch.status, batch.files, batch.channel, batch.created_by) == ("queued", 2, "api", "ivr")
    [job] = env["jobs"].jobs
    assert (job.app, job.queue, job.workflow, job.job_id) == (BATCH_APP, BATCH_QUEUE, BATCH_WORKFLOW, job_id(batch.id))
    assert job.args == (str(a), str(batch.id)) and job.partition == str(a) and not job.delay_s
    assert BOX.open(await env["store"].sealed_key(a, batch.id), str(batch.id)) == "sk-kurum"
    _, items = await svc.get(a, batch.id)
    assert [i.filename for i in items] == ["kayit-0.wav", "kayit-1.wav"]      # yol parçası atılır
    assert [x.id for x in await svc.list(a, "ivr")] == [batch.id] and await svc.list(a, "baska") == []
    with pytest.raises(AppError) as err:
        await svc.get(b, batch.id)
    assert err.value.status == 404


async def test_limits_and_states(env):
    svc, a = env["svc"], env["a"]
    batch = await svc.create(a, BatchDraft("Sınır"), "portal", "u1")
    with pytest.raises(AppError, match="validation_error"):
        await svc.add_file(a, batch.id, "a.wav", "audio/wav", b"")
    with pytest.raises(AppError) as err:
        await svc.add_file(a, batch.id, "a.wav", "audio/wav", b"x" * 1001)
    assert err.value.code == "audio_too_large"
    with pytest.raises(AppError, match="invalid_batch_state"):
        await svc.start(a, batch.id, "sk")                                  # kayıtsız
    for n in range(3):
        await svc.add_file(a, batch.id, f"{n}.wav", "audio/wav", b"RIFF")
    with pytest.raises(AppError) as err:
        await svc.add_file(a, batch.id, "4.wav", "audio/wav", b"RIFF")
    assert err.value.code == "batch_file_limit" and len(env["objects"].data) == 3   # fazla kayıt depoda kalmaz
    await svc.start(a, batch.id, "sk")
    with pytest.raises(AppError, match="invalid_batch_state"):
        await svc.add_file(a, batch.id, "5.wav", "audio/wav", b"RIFF")
    await svc.create(a, BatchDraft("İkinci"), "portal", "u1")
    with pytest.raises(AppError) as err:
        await svc.create(a, BatchDraft("Üçüncü"), "portal", "u1")
    assert err.value.code == "batch_limit"
    with pytest.raises(AppError, match="validation_error"):
        await svc.create(env["b"], BatchDraft("x", questions=tuple(f"s{i}" for i in range(6))), "api", "k")


async def test_night_window_delays_the_job(env):
    batch = await _ready(env, night=True)
    assert batch.status == "waiting_window" and batch.not_before is not None
    assert batch.not_before.astimezone(UTC) == datetime(2026, 11, 9, 19, 0, tzinfo=UTC)    # İstanbul 22:00
    assert env["jobs"].jobs[0].delay_s == pytest.approx(10 * 3600)
    env["clock"]["now"] = NIGHT
    second = await _ready(env, night=True)
    assert second.status == "queued" and second.not_before is None


async def test_worker_transcribes_analyzes_and_finishes(env):
    a = env["a"]
    batch = await _ready(env)
    speech, chat = Speech(), Chat()
    assert await _run(env, batch, runner(env, chat, speech)) == "done"
    done, items = await env["svc"].get(a, batch.id)
    assert (done.status, done.done, done.failed, done.finished_at is not None) == ("done", 2, 0, True)
    item = items[0]
    assert (item.summary, item.sentiment, item.topics) == ("Müşteri fatura itiraz etti.", "olumsuz",
                                                           ("fatura itirazı", "iade"))
    assert item.answers == (("İptal istedi mi?", "Hayır"),) and item.duration_s == 12.5 and item.truncated
    assert speech.calls[0] == ("sk-kurum", "kayit-0.wav", "verbose_json", "tr")
    key, model, prompt, schema, meta = chat.calls[0]
    assert (key, model, meta["purpose"]) == ("sk-kurum", "strong", "voice_batch") and "İptal istedi mi?" in prompt
    assert schema["properties"]["answers"]["maxItems"] == 1
    assert (await env["svc"].transcript(a, batch.id, item.id))["text"].startswith("Merhaba")
    assert await env["store"].sealed_key(a, batch.id) is None                 # anahtar bitişte silinir


async def test_analysis_failure_keeps_transcript_and_budget_stops_batch(env):
    a = env["a"]
    batch = await _ready(env)
    assert await _run(env, batch, runner(env, Chat(error=AppError("invalid_model_output", 502, "x")))) == "done"
    _, items = await env["svc"].get(a, batch.id)
    assert [(i.status, i.error_code) for i in items] == [("failed", "invalid_model_output")] * 2
    assert (await env["svc"].transcript(a, batch.id, items[0].id))["duration"] == 12.5

    stopped = await _ready(env)
    assert await _run(env, stopped, runner(env, Chat(error=AppError("budget_exceeded", 429, "x")))) == "failed"
    batch2, items2 = await env["svc"].get(a, stopped.id)
    assert batch2.error_code == "budget_exceeded" and {i.status for i in items2} == {"canceled"}


async def test_transient_errors_retry_and_revoked_key_aborts(env):
    a = env["a"]
    batch = await _ready(env, files=1)
    r = runner(env, Chat(error=AppError("gateway_unavailable", 502, "x")))
    [item_id] = await r.claim(a, batch.id)
    with pytest.raises(TransientBatchError):
        await r.process(a, batch.id, __import__("uuid").UUID(item_id))
    revoked = await _ready(env, files=1, key="sk-iptal")
    assert await _run(env, revoked) == "failed"
    assert (await env["svc"].get(a, revoked.id))[0].error_code == "invalid_api_key"


async def test_cancel_stops_processing_and_delete_removes_media(env):
    svc, a = env["svc"], env["a"]
    batch = await _ready(env)
    r = runner(env)
    ids = await r.claim(a, batch.id)
    await svc.cancel(a, batch.id)
    assert await r.process(a, batch.id, __import__("uuid").UUID(ids[0])) == "canceled"
    with pytest.raises(AppError, match="invalid_batch_state"):
        await svc.cancel(a, batch.id)
    assert env["objects"].data
    await svc.delete(a, batch.id)
    assert not env["objects"].data and await env["store"].get(a, batch.id) is None
    running = await _ready(env)
    with pytest.raises(AppError, match="invalid_batch_state"):
        await svc.delete(a, running.id)


async def test_retention_purges_old_batches_and_stale_drafts(env):
    a = env["a"]
    batch = await _ready(env, files=1)
    await _run(env, batch)
    draft = await env["svc"].create(a, BatchDraft("Unutulan"), "portal", "u1")
    await env["svc"].add_file(a, draft.id, "x.wav", "audio/wav", b"RIFF")
    if env["sessions"] is not None:
        async with tenant_session(env["sessions"], a) as s:
            await s.execute(text("UPDATE voice_batches SET finished_at = now() - interval '91 days' WHERE id = :b"),
                            {"b": batch.id})
            await s.execute(text("UPDATE voice_batches SET created_at = now() - interval '25 hours' WHERE id = :b"),
                            {"b": draft.id})
    else:
        env["store"].batches[(a, batch.id)]["finished_at"] = datetime.now(UTC) - timedelta(days=91)
        env["store"].batches[(a, draft.id)]["created_at"] = datetime.now(UTC) - timedelta(hours=25)

    class Directory:
        async def tenant_ids(self):
            return [a]
    assert await BatchRetention(Directory(), env["store"], env["objects"], env["limits"]).run() == 2
    assert not env["objects"].data
    assert await env["store"].get(a, batch.id) is None and await env["store"].get(a, draft.id) is None


async def test_silent_recording_needs_no_analysis(env):
    a = env["a"]
    batch = await env["svc"].create(a, BatchDraft("Sessiz"), "api", "ivr")
    await env["svc"].add_file(a, batch.id, "s.wav", "audio/wav", b"SESSIZ")
    batch = await env["svc"].start(a, batch.id, "sk-kurum")
    chat = Chat()
    assert await _run(env, batch, runner(env, chat)) == "done" and chat.calls == []
