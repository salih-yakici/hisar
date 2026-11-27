"""voice sözleşmesi: modüller arası olaylar (B4, ADR-100; ANAYASA §9 sözleşme testi — sağlayıcı tarafı).

Kullanıcı tarafı — harness (`voice.call_outcome_recorded` tüketicisi) şuna dayanır: olay adı sabit; argümanlar
yalnızca `(tenant_id, call_id)` metinleri (içerik yok, §2 DBOS kuralı); anahtar görüşme başına tekil (aynı görüşme için
yeniden yayın aynı iş anahtarını üretir)."""
from uuid import uuid4

from hisar_core.jobs import Event
from modules.voice.contract import CallOutcomeRecorded


def test_call_outcome_recorded_carries_only_ids():
    tenant, call = uuid4(), uuid4()
    event: Event = CallOutcomeRecorded(tenant, call)
    assert CallOutcomeRecorded.NAME == "voice.call_outcome_recorded"
    assert event.args() == (str(tenant), str(call))
    assert event.key == CallOutcomeRecorded(tenant, call).key != CallOutcomeRecorded(tenant, uuid4()).key
