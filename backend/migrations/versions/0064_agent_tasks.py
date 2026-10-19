"""Otonom görevler, salt okunur (OT O1, ADR-073)

Revision ID: 0064
Revises: 0063

agent_tasks (harness): kurumun zamanlanmış ya da elle tetiklenen görevi — asistan (kimlik; studio'ya FK yok, tetikte
denetlenir), talimat, cron (DBOS zamanlayıcısı, saat dilimi Europe/Istanbul), sahibi (kullanıcının kalıcı kimliği;
koşu onun erişimi ve kimliğiyle), etkin, son durum ve durdurma nedeni. Zamanlamanın kendisi DBOS'ta (görev başına
`task-<kimlik>`); burada tutulmaz. RLS + FORCE, hisar_ro kapalı.
runs.task_id: koşu hangi görevin (görev geçmişi). Kanal `task` (koşu kanalı ve kurum kuralı kanalları).
"""
from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_OLD = "'portal', 'api', 'embed', 'eval', 'preview'"
_NEW = "'portal', 'api', 'embed', 'eval', 'preview', 'task'"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE agent_tasks (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id             uuid NOT NULL DEFAULT gen_random_uuid(),
      name           text NOT NULL CHECK (length(name) BETWEEN 2 AND 80),
      assistant_id   uuid NOT NULL,
      instructions   text NOT NULL CHECK (length(instructions) BETWEEN 1 AND 4000),
      cron           text NOT NULL CHECK (length(cron) BETWEEN 9 AND 100),
      owner_subject  text NOT NULL CHECK (length(owner_subject) BETWEEN 1 AND 200),
      notify         text NOT NULL DEFAULT 'failure' CHECK (notify IN ('none', 'failure', 'always')),
      enabled        boolean NOT NULL DEFAULT true,
      paused_reason  text CHECK (length(paused_reason) <= 300),
      last_run_id    uuid,
      last_run_at    timestamptz,
      created_at     timestamptz NOT NULL DEFAULT now(),
      updated_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("REVOKE ALL ON agent_tasks FROM hisar_ro")
    op.execute("ALTER TABLE agent_tasks ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE agent_tasks FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY agent_tasks_tenant ON agent_tasks
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("ALTER TABLE runs ADD COLUMN task_id uuid")
    op.execute("CREATE INDEX runs_task ON runs (tenant_id, task_id, created_at DESC) WHERE task_id IS NOT NULL")
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_channel_check")
    op.execute(f"ALTER TABLE runs ADD CONSTRAINT runs_channel_check CHECK (channel IN ({_NEW}))")
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_channels_check")
    op.execute(f"ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_channels_check "
               f"CHECK (channels <@ ARRAY[{_NEW}])")


def downgrade() -> None:
    op.execute("UPDATE tool_rules SET channels = array_remove(channels, 'task')")
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_channels_check")
    op.execute(f"ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_channels_check CHECK (channels <@ ARRAY[{_OLD}])")
    op.execute("DELETE FROM runs WHERE channel = 'task'")
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_channel_check")
    op.execute(f"ALTER TABLE runs ADD CONSTRAINT runs_channel_check CHECK (channel IN ({_OLD}))")
    op.execute("DROP INDEX runs_task")
    op.execute("ALTER TABLE runs DROP COLUMN task_id")
    op.execute("DROP TABLE agent_tasks")
