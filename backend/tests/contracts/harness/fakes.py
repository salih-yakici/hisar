"""harness sahteleri (ANAYASA §9, tek kaynak): `Runs` sahtesi ve sözleşme testinin senaryosu (senaryo bir kez
yazılır: sahte onu doğrudan oynatır, HTTP tarafında agent-service'in koşucusu yerine o oynatılır, tel biçimi gerçek
kodlayıcıyla); portalın kiracı işlemindeki harness depoları (koşu özetleri, üretilen dosya, webhook, görev, bellek,
iş yükü, dört göz); görev zamanlayıcısı, webhook kuyruğu ve kapı yükü."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from langgraph_sdk.schema import StreamPart

from hisar_core.errors import AppError
from tests.contracts.core.fakes import now, queued

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


@dataclass(frozen=True)
class Scene:
    answer: str = ""
    deltas: tuple[str, ...] = ()
    steps: tuple[dict, ...] = ()
    hisar: dict = field(default_factory=dict)
    usage: dict | None = None
    fail: AppError | None = None          # koşu başlamadan
    break_after: int | None = None        # bu kadar metin parçasından sonra akış hatası
    break_error: AppError | None = None


def scene(messages: list[dict], context: dict, command: dict | None) -> Scene:
    last = str(messages[-1]["content"]) if messages else ""
    hisar_base = {"context_keys": sorted(context)}
    if command and isinstance(command.get("resume"), dict):
        r = command["resume"]
        status = "approved" if r.get("decision") == "approve" else "rejected"
        return Scene("Tamam.", ("Tamam.",), (), hisar_base | {"action": {"id": r.get("action_id"), "status": status}},
                     {"prompt_tokens": 1, "completion_tokens": 1})
    if last == "meşgul":
        return Scene(fail=AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu"))
    if last == "yarıda":
        return Scene(deltas=("Bir",), break_after=1, break_error=AppError("model_timeout", 504, "Model yanıt vermedi"))
    step = {"type": "step", "tool": "search_documents", "ok": True, "arguments": {"query": last}}
    return Scene("Merhaba!", ("Mer", "haba!"), (step,),
                 hisar_base | {"sources": [], "steps": [{"tool": "search_documents", "arguments": {"query": last},
                                                         "ok": True}]},
                 {"prompt_tokens": 3, "completion_tokens": 2})


class FakeRuns:
    """`Runs`: senaryoyu oynatır; çağrıları `calls`'a yazar."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, list[dict], dict, dict | None]] = []

    def _scene(self, key, assistant_id, messages, context, command) -> Scene:
        self.calls.append((key, assistant_id, messages, dict(context), command))
        if not assistant_id.startswith("assistant:"):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        s = scene(messages, dict(context), command)
        if s.fail is not None:
            raise s.fail
        return s

    async def wait(self, key, assistant_id, messages, context, command=None):
        s = self._scene(key, assistant_id, messages, context, command)
        if s.break_error is not None:
            raise s.break_error
        return {"messages": [{"type": "ai", "content": s.answer}], "hisar": s.hisar, "usage": s.usage}

    async def stream(self, key, assistant_id, messages, context, command=None) -> AsyncIterator[StreamPart]:
        s = self._scene(key, assistant_id, messages, context, command)
        yield StreamPart("metadata", {"run_id": "sahte"})
        for i, d in enumerate(s.deltas):
            if s.break_after is not None and i == s.break_after:
                break
            yield StreamPart("messages", [{"type": "AIMessageChunk", "content": d, "id": "m"}, {}])
        if s.break_error is not None:
            yield StreamPart("error", {"error": s.break_error.code, "message": s.break_error.message})
            yield StreamPart("end", None)
            return
        for step in s.steps:
            yield StreamPart("custom", step)
        yield StreamPart("values", {"messages": [{"type": "ai", "content": s.answer}], "hisar": s.hisar,
                                    "usage": s.usage})
        yield StreamPart("end", None)


class FakeMemory:
    """Kullanıcı ve asistan belleği (AM5): kapsam (önek) → anahtar → not."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._notes = world.__dict__.setdefault("memory_notes", {})
        self._off = world.__dict__.setdefault("memory_off", {})

    async def notes(self, prefix, limit):
        return [(k, v, datetime.now(UTC)) for k, v in self._notes.get(prefix, {}).items()][:limit]

    async def notes_under(self, root, limit):
        return [(p.removeprefix(f"{root}."), k, v, datetime.now(UTC), "Asistan") for p, notes in self._notes.items()
                if p.startswith(f"{root}.") for k, v in notes.items()][:limit]

    async def forget_under(self, root):
        removed = 0
        for p, notes in self._notes.items():
            if p.startswith(f"{root}."):
                removed += len(notes)
                notes.clear()
        return removed

    async def edit(self, prefix, key, note):
        if key not in self._notes.get(prefix, {}):
            return 0
        self._notes[prefix][key] = note
        return 1

    async def forget(self, prefix, key=None):
        notes = self._notes.get(prefix, {})
        if key is None:
            count = len(notes)
            notes.clear()
            return count
        return 1 if notes.pop(key, None) is not None else 0

    async def is_off(self, prefix, key):
        return self._off.get(prefix, False)

    async def set_off(self, prefix, key, off):
        self._off[prefix] = off


class FakeTasks:
    """TaskRepository (OT O1): görevler `agent_tasks`, koşuları `task_runs` (görev, durum, zaman, koşu kimliği)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _all(self):
        return self._w.__dict__.setdefault("agent_tasks", {})

    def _mine(self):
        return {i: t for i, (tid, t) in self._all().items() if tid == self._t}

    async def all(self):
        return sorted(self._mine().values(), key=lambda t: t.created_at)

    async def get(self, task_id):
        return self._mine().get(task_id)

    async def create(self, draft, owner_subject):
        from modules.harness.domain.tasks import AgentTask
        task = AgentTask(uuid4(), draft.name, draft.assistant_id, draft.instructions, draft.cron, owner_subject,
                         draft.notify, True, None, None, None, now(), draft.level,
                         email_result=draft.email_result)
        self._all()[task.id] = (self._t, task)
        return task

    async def update(self, task_id, draft):
        from dataclasses import replace
        if task_id not in self._mine():
            return None
        task = replace(self._mine()[task_id], name=draft.name, assistant_id=draft.assistant_id,
                       instructions=draft.instructions, cron=draft.cron, notify=draft.notify, level=draft.level,
                       email_result=draft.email_result)
        self._all()[task_id] = (self._t, task)
        return task

    async def delete(self, task_id):
        if task_id in self._mine():
            del self._all()[task_id]

    async def autonomy_history(self, task_id, days):
        """(kademe 3'e çıkış, iniş, onaysız yazma, başarısız): testler `world.autonomy_history` ile verir."""
        from datetime import timedelta
        default = (now() - timedelta(days=60), 0, 50, 0)
        return self._w.__dict__.get("autonomy_history", {}).get(task_id, default)

    async def full_autonomy(self):
        return self._w.__dict__.get("full_autonomy", {}).get(self._t, False)

    async def set_full_autonomy(self, on, actor):
        self._w.__dict__.setdefault("full_autonomy", {})[self._t] = on

    async def memory(self, task_id):
        return list(self._w.__dict__.get("task_memory", {}).get(task_id, []))

    async def forget(self, task_id, key=None):
        rows = self._w.__dict__.setdefault("task_memory", {}).get(task_id, [])
        keep = [r for r in rows if key is not None and r[0] != key]
        self._w.task_memory[task_id] = keep
        return len(rows) - len(keep)

    async def weekly(self, owner_subject):
        rows = self._w.__dict__.get("task_weekly", {}).get(self._t, [])
        return [r for r in rows if owner_subject is None or r[0] == owner_subject]

    async def reset_thread(self, task_id, runs=False):
        self._w.__dict__.setdefault("reset_threads", []).append(task_id)

    async def set_level(self, task_id, level, lowered_reason=None):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], level=level, lowered_reason=lowered_reason))

    async def set_enabled(self, task_id, enabled, reason):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], enabled=enabled,
                                                 paused_reason=None if enabled else reason))
        # gerçek SQL gibi: açılış / durdurma güncelleme zamanıdır, hata serisi ondan sonraki koşularla sayılır
        self._w.__dict__.setdefault("task_reset_at", {})[task_id] = len(self._runs(task_id))

    async def record_fire(self, task_id, run_id):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], last_run_id=run_id, last_run_at=now()))

    async def count(self):
        return len(self._mine())

    def _runs(self, task_id=None):
        return [r for r in self._w.__dict__.setdefault("task_runs", [])
                if r["tenant"] == self._t and (task_id is None or r["task"] == task_id)]

    async def recent_statuses(self, task_id, n):
        since = self._w.__dict__.get("task_reset_at", {}).get(task_id, 0)
        return [r["status"] for r in reversed(self._runs(task_id)[since:])][:n]

    async def runs_today(self, timezone):
        return len(self._runs())

    async def set_trigger(self, task_id, secret_enc, url_hash):
        from dataclasses import replace
        trigger = "signed" if secret_enc else "secret_url" if url_hash else "none"
        self._w.__dict__.setdefault("task_triggers", {})[task_id] = (secret_enc, url_hash)
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], trigger=trigger))

    async def trigger_credentials(self, task_id):
        if task_id not in self._mine():
            return None, None
        return self._w.__dict__.get("task_triggers", {}).get(task_id, (None, None))

    async def count_owned(self, owner_subject):
        return sum(1 for t in self._mine().values() if t.owner_subject == owner_subject)

    async def awaiting(self, owner_subject):
        from modules.harness.domain.tasks import TaskApproval
        out = []
        for r in self._runs():
            task = self._mine().get(r["task"])
            if task and r["status"] == "interrupted" and r.get("action") and (
                    owner_subject is None or task.owner_subject == owner_subject):
                out.append(TaskApproval(r["id"], task.id, task.name, r["action"], r["at"]))
        return out

    def _events(self):
        return self._w.__dict__.setdefault("task_events", {})

    async def add_event(self, task_id, body, idempotency_key):
        for eid, (tid, task, _body, key) in self._events().items():
            if tid == self._t and task == task_id and key and key == idempotency_key:
                return eid, False
        eid = uuid4()
        self._events()[eid] = (self._t, task_id, body, idempotency_key)
        return eid, True

    async def event(self, event_id):
        hit = self._events().get(event_id)
        return hit[2] if hit and hit[0] == self._t else None

    async def run_answer(self, task_id, run_id):
        return next((r.get("answer") for r in self._runs(task_id) if r["id"] == run_id and r["status"] == "success"),
                    None)

    async def run_record(self, task_id, run_id):
        return self._w.__dict__.get("task_run_records", {}).get((task_id, run_id))

    async def history(self, task_id, limit):
        from modules.harness.domain.tasks import TaskRun
        return [TaskRun(r["id"], r["status"], r["at"], None, r.get("answer"), None, 0)
                for r in reversed(self._runs(task_id))][:limit]


class FakeActions:
    """ActionApprovalRepository (KK-B): `world.actions` (kiracı) → işlem kimliği → FourEyesAction."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = world.__dict__.setdefault("actions", {}).setdefault(tenant_id, {})
        self._rows_w = world.__dict__.setdefault("write_counts", {}).setdefault(tenant_id, {})

    async def get(self, action_id, *, lock=False):
        return self._rows.get(action_id)

    async def set_request(self, action_id, request_id):
        from dataclasses import replace
        self._rows[action_id] = replace(self._rows[action_id], second_request=request_id)

    async def write_counts(self, start, end):
        return self._rows_w.get("writes", {}), self._rows_w.get("auto", 0)

    async def approve_second(self, action_id, by):
        from dataclasses import replace
        from datetime import UTC, datetime
        self._rows[action_id] = replace(self._rows[action_id], second_by=by, second_at=datetime.now(UTC))


class FakeWorkload:
    """AssistantWorkload (AR): süren koşular `busy_runs` (kiracı, kısa ad) → sayı; görevler sahte görev deposundan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _busy(self):
        return self._w.__dict__.setdefault("busy_runs", {})

    async def busy_runs(self, slug):
        return self._busy().get((self._t, slug), 0)

    async def cancel_runs(self, slug):
        return self._busy().pop((self._t, slug), 0)

    async def tasks_for(self, assistant_id):
        return sum(1 for tid, t in self._w.__dict__.get("agent_tasks", {}).values()
                   if tid == self._t and t.assistant_id == assistant_id)

    async def api_calls(self, slug, days):
        return self._w.__dict__.get("api_calls", {}).get((self._t, slug), 0)


class FakeTaskScheduler:
    """DBOS zamanlayıcısı yerine: görev → (cron, durum); tetiklenenler."""

    def __init__(self) -> None:
        self.schedules: dict = {}
        self.triggered: list = []
        self.broken = False

    async def create(self, tenant_id, task_id, cron, timezone):
        if self.broken:
            raise AppError("task_schedule_invalid", 422, "x")
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE", "timezone": timezone}

    async def replace(self, tenant_id, task_id, cron, enabled, timezone):
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE" if enabled else "PAUSED",
                                   "timezone": timezone}

    async def pause(self, task_id):
        self.schedules[task_id]["status"] = "PAUSED"

    async def resume(self, task_id):
        self.schedules[task_id]["status"] = "ACTIVE"

    async def delete(self, task_id):
        self.schedules.pop(task_id, None)

    async def trigger(self, task_id):
        self.triggered.append(task_id)


class FakeRunStats:
    """`RunStats` (ADR-031): SQL toplamı DB testinde; burada kuruma göre hazır satırlar (`world.run_stats`), yalnızca
    kısa ad, kanal, bitiş, `before`, `limit` ve kişi süzgeci (sözleşme testi: test_run_stats.py)."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = getattr(world, "run_stats", {}).get(tenant_id, {})
        self.ranges: list = []

    async def per_assistant(self, start, end, slug=None):
        self.ranges.append((start, end))
        return [r for r in self._rows.get("per_assistant", []) if slug is None or r["assistant_slug"] == slug]

    async def daily(self, start, end, slug=None):
        return [r for r in self._rows.get("daily", []) if slug is None or r["assistant_slug"] == slug]

    async def activity(self, start, end, timezone, slug=None):
        return self._rows.get("activity", [])

    async def channels_daily(self, start, end, slug=None):
        return self._rows.get("channels", [])

    async def errors_by_category(self, start, end, slug=None):
        return [r for r in self._rows.get("categories", []) if slug is None or r["assistant_slug"] == slug]

    async def guard_blocks(self, start, end, slug=None):
        return self._rows.get("guards", [])

    async def reliability(self, start, end, slug=None):
        return self._rows.get("reliability", [])

    async def connections(self, start, end, slug=None):
        return self._rows.get("connections", [])

    async def recent_errors(self, start, end, limit, slug=None):
        return [r for r in self._rows.get("recent", []) if slug is None or r["assistant_slug"] == slug][:limit]

    async def list_runs(self, start, end, slug, channel, finish, limit, before=None):
        rows = [r for r in self._rows.get("runs", []) if (slug is None or r["assistant_slug"] == slug)
                and (channel is None or r["channel"] == channel) and (finish is None or r["finish"] == finish)
                and (before is None or r["started_at"] < before)]
        return sorted(rows, key=lambda r: r["started_at"], reverse=True)[:limit]

    async def get_run(self, run_id):
        return next((r for r in self._rows.get("runs", []) if r["id"] == run_id), None)

    async def end_users(self, start, end, limit):
        return self._rows.get("end_users", [])[:limit]

    async def users(self, start, end, limit):
        return self._rows.get("users", [])[:limit]

    async def value(self, start, end):
        return self._rows.get("value", [])

    async def tokens_since(self, since, subject=None):
        return {k: v for k, v in self._rows.get("month_tokens", {}).items() if subject is None or k == subject}


class FakeWebhooks:
    """`WebhookSettings`: kiracıya süzülü (RLS gibi); başka kurumun ya da olmayan adrese silme / sır / etkinleştirme
    sessizce etkisiz (Postgres'te `WHERE tenant_id AND id`), teslim kaydı ise reddedilir (`LookupError`; Postgres'te
    bileşik FK hatası, sözleşmede hata türü tanımsız). Liste oluşturma sırasıyla, teslimler en yeni önce; adres
    silinince teslimleri de gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("webhooks", {})
        self._w.__dict__.setdefault("webhook_deliveries", {})

    def _mine(self):
        return {i: w for i, (t, w) in self._w.webhooks.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda w: w.created_at)

    async def get(self, webhook_id):
        return self._mine().get(webhook_id)

    async def create(self, url, events, secret, actor):
        from modules.harness.contract import Webhook
        w = Webhook(uuid4(), url, tuple(events), "active", 0, None, None, None, now())
        self._w.webhooks[w.id] = (self._t, w)
        self._w.__dict__.setdefault("webhook_secrets", {})[w.id] = secret
        return w.id

    async def delete(self, webhook_id):
        if webhook_id in self._mine():
            del self._w.webhooks[webhook_id]
            for d, (_t, w, _d, _p) in list(self._w.webhook_deliveries.items()):
                if w == webhook_id:
                    del self._w.webhook_deliveries[d]

    async def set_secret(self, webhook_id, secret):
        if webhook_id in self._mine():
            self._w.webhook_secrets[webhook_id] = secret

    async def activate(self, webhook_id):
        if webhook_id in self._mine():
            t, w = self._w.webhooks[webhook_id]
            self._w.webhooks[webhook_id] = (t, replace(w, status="active", failures=0))

    async def add_delivery(self, webhook_id, event, payload):
        from modules.harness.contract import Delivery
        if webhook_id not in self._mine():
            raise LookupError(webhook_id)
        d = Delivery(uuid4(), event, "pending", 0, None, now(), None)
        self._w.webhook_deliveries[d.id] = (self._t, webhook_id, d, payload)
        return d.id

    async def deliveries(self, webhook_id, limit):
        mine = [d for t, w, d, _ in reversed(self._w.webhook_deliveries.values()) if t == self._t and w == webhook_id]
        return sorted(mine, key=lambda d: d.created_at, reverse=True)[:limit]


class FakeWebhookQueue:
    """Webhook teslim işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return queued(self._w, "harness.deliver_webhook", UUID, UUID)


class FakeGeneratedFiles:
    """Üretilen dosyalar (ADR-042): kiracıya süzülü."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, file_id):
        entry = self._w.__dict__.setdefault("generated_files", {}).get(file_id)
        return entry[1] if entry and entry[0] == self._t else None


class FakeGateProbe:
    """`GateProbe`: süreç içi kapının (`ConcurrencyGate`) anlık yükü — süresi dolmamış kira ve sıradaki bekleyen;
    verilen her kurum için bir satır (kapıya hiç girmemiş kurum 0 / 0). `loads` ile yük doğrudan da verilebilir
    (portal testleri: kokpit görünümü)."""

    def __init__(self, gate=None) -> None:
        self._gate = gate
        self.loads: dict = {}

    async def load(self, tenant_ids):
        from modules.harness.contract import GateLoad
        out = {}
        for t in tenant_ids:
            if t in self.loads:
                out[t] = self.loads[t]
            elif self._gate is not None:
                out[t] = GateLoad(len(self._gate._live(t)), len(self._gate._waiting.get(t, ())))
            else:
                out[t] = GateLoad(0, 0)
        return out


class FakeContextValidator:
    """`ContextValidator` (pazaryeri birim / portal testleri): zorunlu `select` alanı seçenek dışıysa `config_invalid`
    (ayrıntıda yalnızca alan adı); değerler olduğu gibi. Gerçek doğrulayıcının sözleşmesi
    tests/contracts/harness/test_context_validator.py'de."""

    async def validate(self, tenant_id, schema, values):
        from hisar_core.errors import AppError
        for f in schema.fields:
            if f.required and values.get(f.key) not in f.options:
                raise AppError("config_invalid", 422, "Yapılandırma geçersiz", [{"field": f.key, "issue": "invalid"}])
        return dict(values)

    def json_schema(self, schema):
        return {}
