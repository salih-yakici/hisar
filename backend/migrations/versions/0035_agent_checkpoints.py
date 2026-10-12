"""Kesintili çalıştırma: LangGraph checkpoint'leri, bekleyen işlemin thread'i, önizleme kanalı (ADR-044)

Revision ID: 0035
Revises: 0034

agent_checkpoints / agent_checkpoint_writes / agent_checkpoint_blobs: onay bekleyen çalıştırmanın durumu (LangGraph
BaseCheckpointSaver,
kendi saver'ımız — kiracı süzgeçli, RLS + FORCE). Konuşma ve araç çıktısı içerir: hisar_ro okuyamaz (ANAYASA §7.7).
Yalnızca onaylı yazma aracı verilen çalıştırmada yazılır; kesintisiz biten çalıştırmanınki hemen, bekleyeninki
karar ya da süre dolunca silinir (ingest-worker süpürücüsü).
mcp_pending_actions.thread_id / tool_call_id: kararın hangi çalıştırmayı sürdüreceği; (thread, çağrı) tekil —
devam ederken araç düğümü baştan çalışır, öneri ikinci kez yazılmaz.
assistant_runs.channel: 'preview' (asistan önizlemesi; sağlık ölçülerine girmez, değerlendirme gibi).
"""
from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE agent_checkpoints (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      thread_id      text NOT NULL,
      checkpoint_ns  text NOT NULL DEFAULT '',
      checkpoint_id  text NOT NULL,
      parent_id      text,
      type           text,
      checkpoint     bytea NOT NULL,
      metadata_type  text,
      metadata       bytea,
      created_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, thread_id, checkpoint_ns, checkpoint_id)
    )""")
    op.execute("""
    CREATE TABLE agent_checkpoint_writes (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      thread_id      text NOT NULL,
      checkpoint_ns  text NOT NULL DEFAULT '',
      checkpoint_id  text NOT NULL,
      task_id        text NOT NULL,
      idx            integer NOT NULL,
      channel        text NOT NULL,
      type           text,
      value          bytea,
      task_path      text NOT NULL DEFAULT '',
      created_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
    )""")
    op.execute("""
    CREATE TABLE agent_checkpoint_blobs (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      thread_id      text NOT NULL,
      checkpoint_ns  text NOT NULL DEFAULT '',
      channel        text NOT NULL,
      version        text NOT NULL,
      type           text NOT NULL,
      blob           bytea,
      created_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, thread_id, checkpoint_ns, channel, version)
    )""")
    for table in ("agent_checkpoints", "agent_checkpoint_writes", "agent_checkpoint_blobs"):
        op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("ALTER TABLE mcp_pending_actions ADD COLUMN thread_id text")
    op.execute("ALTER TABLE mcp_pending_actions ADD COLUMN tool_call_id text")
    op.execute("""CREATE UNIQUE INDEX mcp_pending_actions_call
                  ON mcp_pending_actions (tenant_id, thread_id, tool_call_id)
                  WHERE thread_id IS NOT NULL""")
    op.execute("ALTER TABLE assistant_runs DROP CONSTRAINT IF EXISTS assistant_runs_channel_check")
    op.execute("""ALTER TABLE assistant_runs ADD CONSTRAINT assistant_runs_channel_check
                  CHECK (channel IN ('portal', 'api', 'embed', 'eval', 'preview'))""")


def downgrade() -> None:
    op.execute("ALTER TABLE assistant_runs DROP CONSTRAINT IF EXISTS assistant_runs_channel_check")
    op.execute("DELETE FROM assistant_runs WHERE channel = 'preview'")
    op.execute("""ALTER TABLE assistant_runs ADD CONSTRAINT assistant_runs_channel_check
                  CHECK (channel IN ('portal', 'api', 'embed', 'eval'))""")
    op.execute("DROP INDEX mcp_pending_actions_call")
    op.execute("ALTER TABLE mcp_pending_actions DROP COLUMN tool_call_id")
    op.execute("ALTER TABLE mcp_pending_actions DROP COLUMN thread_id")
    op.execute("DROP TABLE agent_checkpoint_blobs")
    op.execute("DROP TABLE agent_checkpoint_writes")
    op.execute("DROP TABLE agent_checkpoints")
