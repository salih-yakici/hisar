"""GS (ADR-100, ADR-048 eki): webhook teslimi olay kaynağıyla tekil, ses olayı

Revision ID: 0113
Revises: 0112

- `webhook_deliveries.source_key`: olay kaynaklı teslimin kaynağı (ör. `voice.call_outcome_recorded:<call_id>`);
  `run.*` teslimlerinde NULL (bugünkü gibi). Tekil dizin `(tenant_id, webhook_id, event, source_key)` (NULL'lar
  çakışmaz): tüketici iş akışı yeniden denese de aynı olay aynı adrese bir kez teslim edilir.
- `tenant_webhooks.events` CHECK: `voice.call.outcome_recorded` eklenir. Downgrade: yeni olay adreslerin olay
  listesinden çıkar; listesi yalnızca bu olaydan ibaret adres silinir (CHECK cardinality ≥ 1); dizin ve sütun kalkar.
"""
from alembic import op

revision = "0113"
down_revision = "0112"
branch_labels = None
depends_on = None

RUN_EVENTS = ("run.requires_action", "run.completed", "run.failed")
VOICE_EVENT = "voice.call.outcome_recorded"


def _events_check(events: tuple[str, ...]) -> None:
    allowed = ", ".join(f"'{e}'" for e in events)
    op.execute("ALTER TABLE tenant_webhooks DROP CONSTRAINT tenant_webhooks_events_check")
    op.execute("ALTER TABLE tenant_webhooks ADD CONSTRAINT tenant_webhooks_events_check "
               f"CHECK (events <@ ARRAY[{allowed}] AND cardinality(events) >= 1)")


def upgrade() -> None:
    op.execute("ALTER TABLE webhook_deliveries ADD COLUMN source_key text")
    op.execute("CREATE UNIQUE INDEX webhook_deliveries_source ON webhook_deliveries "
               "(tenant_id, webhook_id, event, source_key) WHERE source_key IS NOT NULL")
    _events_check((*RUN_EVENTS, VOICE_EVENT))


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_webhooks NO FORCE ROW LEVEL SECURITY")     # bütün kurumların adresleri (0110 gibi)
    op.execute(f"DELETE FROM tenant_webhooks WHERE events = ARRAY['{VOICE_EVENT}']")
    op.execute(f"UPDATE tenant_webhooks SET events = array_remove(events, '{VOICE_EVENT}')")
    op.execute("ALTER TABLE tenant_webhooks FORCE ROW LEVEL SECURITY")
    _events_check(RUN_EVENTS)
    op.execute("DROP INDEX webhook_deliveries_source")
    op.execute("ALTER TABLE webhook_deliveries DROP COLUMN source_key")
