"""Koşu ayrıntısı testlerinin ortak kurulumu (KAY): kaydı açık çalıştırıcı, gerçek kesme ve maske, bellek içi kayıt."""
import uuid

from hisar_core.limits import Limit
from modules.guard.contract import Rules, masked_excerpt
from modules.guard.domain.floor import storage_rules
from modules.harness.domain.run_detail import MaskedText
from modules.harness.domain.web_search import MaskingError
from modules.harness.services.code_session import drain
from modules.harness.services.run_detail import RunDetailRecorder
from tests.modules.guard.support import PACK
from tests.modules.harness.test_agent_runner import RunLog

RULES = storage_rules(None, Rules(entities={}, custom=()), PACK)
DETAIL = {Limit.RUN_DETAIL_ALLOWED: 1, Limit.RUN_DETAIL_TEXT_CHARS: 2000, Limit.RUN_DETAIL_RUN_CHARS: 60000}
TCKN = "10000000146"


class Masker:
    """guard-service'in toplu ucu: gerçek kural motoruyla."""

    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    async def mask(self, tenant_id, texts, limit):
        self.sent += texts
        if self.fail:
            raise MaskingError("network")
        found = [masked_excerpt(RULES, PACK, t, limit) for t in texts]
        return [MaskedText(f.text, f.state) for f in found]


class Details:
    def __init__(self):
        self.rows = []

    async def save(self, tenant_id, run_id, steps, *, truncated):
        self.rows.append((run_id, steps, truncated))
        return True


class Runs(RunLog):
    def __init__(self):
        super().__init__()
        self.ids = []

    async def record(self, tenant_id, record):
        await super().record(tenant_id, record)
        self.ids.append(uuid.uuid4())
        return self.ids[-1]


def recording(runner, masker=None, store=None, **over):
    """Çalıştırıcının kaydı açılır; dönen: (kayıt, koşu günlüğü)."""
    runner._limits.values |= DETAIL | {Limit(k): v for k, v in over.items()}
    store, log = store or Details(), Runs()
    runner._run_details, runner._run_log = RunDetailRecorder(masker or Masker(), store), log
    return store, log


async def steps(store, at=-1):
    """Son koşunun yazılan adımları: çağrı kimliği → adım."""
    await drain()
    return {s["id"]: s for s in store.rows[at][1]}


def inputs(step):
    return {i["name"]: i["text"] for i in step.get("inputs", ())}
