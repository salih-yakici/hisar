"""harness sözleşmesi — kullanıcı tarafı (ANAYASA §9, B4; ADR-100): harness'in tükettiği voice olayı.

`voice.call_outcome_recorded` (`CallOutcomeRecorded`) tüketicisi `harness.on_call_outcome` iş akışıdır; DBOS olayı
`args()` sırasıyla çağırır. Bu test harness'in dayandığı şeyi sabitler: argümanlar `(tenant_id, call_id)` metinleri ve
iş akışının parametreleri aynı sırada; iş akışı adı sözleşmenin `WORKFLOW_CLASSES`'ında webhook sınıfına çözülür."""
import inspect
from uuid import uuid4

from modules.harness.contract import ON_CALL_OUTCOME, WEBHOOK_CLASS, WORKFLOW_CLASSES
from modules.harness.workflows.webhook import WebhookWorkflows
from modules.voice.contract import CallOutcomeRecorded


def test_consumer_matches_the_event_arguments():
    tenant, call = uuid4(), uuid4()
    args = CallOutcomeRecorded(tenant, call).args()
    assert args == (str(tenant), str(call)) and all(isinstance(a, str) for a in args)
    params = list(inspect.signature(WebhookWorkflows.on_call_outcome).parameters)
    assert params == ["self", "tenant_id", "call_id"]
    assert WORKFLOW_CLASSES[ON_CALL_OUTCOME] == WEBHOOK_CLASS
