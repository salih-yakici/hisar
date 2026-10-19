"""Otonom görevler O2 (ADR-073 eki): kademe, olay tetikleyicisi

Revision ID: 0066
Revises: 0065

agent_tasks.level: 0 salt okunur · 1 taslak (yazma kuru) · 2 onaylı (yazma sahibinin onayına kadar durur).
agent_tasks.trigger_secret_enc: imzalı olay tetikleyicisinin sırrı (AES-GCM, API_SECRETS_KEY; bağlam görev kimliği).
agent_tasks.trigger_url_hash: gizli adresli tetik (imza gönderemeyen sistemler, yöneticinin seçimi) belirtecinin
  SHA-256 özeti — belirtecin kendisi saklanmaz.
task_events: gelen olayın gövdesi (≤ 16 KB) — DBOS'a içerik girmez (§2), iş yalnızca olay kimliğini taşır; tekrar
  gelen olay `idempotency_key` ile tek koşu. Kısa ömürlü (saklama süpürücüsü). RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE agent_tasks
      ADD COLUMN level smallint NOT NULL DEFAULT 0 CHECK (level BETWEEN 0 AND 2),
      ADD COLUMN trigger_secret_enc text,
      ADD COLUMN trigger_url_hash text CHECK (trigger_url_hash ~ '^[0-9a-f]{64}$')
    """)
    op.execute("CREATE UNIQUE INDEX agent_tasks_trigger_url ON agent_tasks (trigger_url_hash) "
               "WHERE trigger_url_hash IS NOT NULL")
    op.execute("""
    CREATE TABLE task_events (
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      task_id          uuid NOT NULL,
      body             jsonb NOT NULL CHECK (octet_length(body::text) <= 16384),
      idempotency_key  text CHECK (length(idempotency_key) BETWEEN 1 AND 200),
      created_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, task_id) REFERENCES agent_tasks (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE UNIQUE INDEX task_events_idem ON task_events (tenant_id, task_id, idempotency_key) "
               "WHERE idempotency_key IS NOT NULL")
    op.execute("REVOKE ALL ON task_events FROM hisar_ro")
    op.execute("ALTER TABLE task_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE task_events FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY task_events_tenant ON task_events
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE task_events")
    op.execute("DROP INDEX agent_tasks_trigger_url")
    op.execute("ALTER TABLE agent_tasks DROP COLUMN trigger_url_hash, DROP COLUMN trigger_secret_enc, "
               "DROP COLUMN level")
