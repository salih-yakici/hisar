"""Otonom görevler O3 (ADR-075): kademe 3, kurum kuralında `auto`, otomatik yazma kaydı

Revision ID: 0067
Revises: 0066

agent_tasks.level: 3 — kurallara uyan yazmayı onaysız yapar (kapı: ölçüm, kullanıcı kimliği, dört göz).
agent_tasks.lowered_reason / lowered_at: kapı tutmadığında görev kademe 2'ye kendiliğinden iner; neden portalda.
tool_rules.effect: `auto` — yalnızca `task` kanalında ve onaylı yazma aracında (ADR-049 eki).
change_requests.kind: `task_autonomy` — kademe 3'e geçiş dört gözle (ADR-052 eki).
task_auto_writes: görevin onaysız yaptığı yazmalar — bütçe (koşu / gün), aynı işlemin tekrarı (argümanların SHA-256
  özeti; argümanın kendisi saklanmaz, §7.7) ve üst üste hata. RLS + FORCE, hisar_ro kapalı; saklama süpürücüsü.
"""
from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_KINDS = ("'assistant_publish', 'assistant_promote', 'mcp_write_tools', 'skill_publish', 'tool_rules', "
          "'publish_rules'")


def upgrade() -> None:
    op.execute("ALTER TABLE agent_tasks DROP CONSTRAINT agent_tasks_level_check")
    op.execute("""
    ALTER TABLE agent_tasks
      ADD CONSTRAINT agent_tasks_level_check CHECK (level BETWEEN 0 AND 3),
      ADD COLUMN lowered_reason text CHECK (length(lowered_reason) <= 300),
      ADD COLUMN lowered_at timestamptz
    """)
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_effect_check")
    op.execute("ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_effect_check "
               "CHECK (effect IN ('allow', 'approve', 'deny', 'auto'))")
    op.execute("ALTER TABLE change_requests DROP CONSTRAINT change_requests_kind_check")
    op.execute(f"ALTER TABLE change_requests ADD CONSTRAINT change_requests_kind_check CHECK (kind IN ({_KINDS}, "
               "'task_autonomy'))")
    op.execute("""
    CREATE TABLE task_auto_writes (
      tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id           uuid NOT NULL DEFAULT gen_random_uuid(),
      task_id      uuid NOT NULL,
      run_id       uuid NOT NULL,
      connection   text NOT NULL CHECK (length(connection) BETWEEN 1 AND 120),
      tool         text NOT NULL CHECK (length(tool) BETWEEN 1 AND 200),
      args_hash    text NOT NULL CHECK (args_hash ~ '^[0-9a-f]{64}$'),
      ok           boolean,
      created_at   timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, task_id) REFERENCES agent_tasks (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX task_auto_writes_task ON task_auto_writes (tenant_id, task_id, created_at DESC)")
    op.execute("CREATE INDEX task_auto_writes_run ON task_auto_writes (tenant_id, run_id)")
    op.execute("REVOKE ALL ON task_auto_writes FROM hisar_ro")
    op.execute("ALTER TABLE task_auto_writes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE task_auto_writes FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY task_auto_writes_tenant ON task_auto_writes
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE task_auto_writes")
    op.execute("DELETE FROM change_requests WHERE kind = 'task_autonomy'")
    op.execute("ALTER TABLE change_requests DROP CONSTRAINT change_requests_kind_check")
    op.execute(f"ALTER TABLE change_requests ADD CONSTRAINT change_requests_kind_check CHECK (kind IN ({_KINDS}))")
    op.execute("DELETE FROM tool_rules WHERE effect = 'auto'")
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_effect_check")
    op.execute("ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_effect_check "
               "CHECK (effect IN ('allow', 'approve', 'deny'))")
    op.execute("UPDATE agent_tasks SET level = 2 WHERE level = 3")
    op.execute("ALTER TABLE agent_tasks DROP CONSTRAINT agent_tasks_level_check")
    op.execute("ALTER TABLE agent_tasks DROP COLUMN lowered_at, DROP COLUMN lowered_reason, "
               "ADD CONSTRAINT agent_tasks_level_check CHECK (level BETWEEN 0 AND 2)")
