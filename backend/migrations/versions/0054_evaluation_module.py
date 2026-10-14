"""evaluation modülü sınırı (H19 adım 2, ADR-058); eski checkpoint tabloları silinir (ANAYASA §15.22)

Revision ID: 0054
Revises: 0053

- evaluation → studio FK'ları kalkar (ANAYASA §2 K2; hepsi ON DELETE CASCADE idi): `eval_cases`, `eval_runs`,
  `assistant_mock_tools` → `assistants`. Silme olayla yayılır: studio.assistant_deleted → evaluation
  (portal_api/workflows/evaluation/events.py). Modül içi FK (`eval_results` → `eval_runs`) ve tenants FK'sı kalır.
- `agent_checkpoints`, `agent_checkpoint_writes`, `agent_checkpoint_blobs` (göç 0035): ADR-064'ten beri okunmaz,
  yazılmaz (§7.9 ekle → dağıt → kaldır). Veri taşınmaz.
"""
from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None

_FKS = [
    ("eval_cases", "eval_cases_assistant_fkey"),
    ("eval_runs", "eval_runs_assistant_fkey"),
    ("assistant_mock_tools", "assistant_mock_tools_tenant_id_assistant_id_fkey"),
]
_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    for table, name in _FKS:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")
    op.execute("DROP TABLE agent_checkpoint_blobs")
    op.execute("DROP TABLE agent_checkpoint_writes")
    op.execute("DROP TABLE agent_checkpoints")


def downgrade() -> None:
    # Eski checkpoint tabloları boş olarak geri gelir (göç 0035'teki şema)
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
    # FK eklenmeden önce yetim değerlendirme verisi kalmamalı (kiracı kiracı, kendi RLS bağlamında)
    op.execute("""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        DELETE FROM eval_runs r WHERE tenant_id = t
          AND NOT EXISTS (SELECT 1 FROM assistants a WHERE a.tenant_id = t AND a.id = r.assistant_id);
        DELETE FROM eval_cases c WHERE tenant_id = t
          AND NOT EXISTS (SELECT 1 FROM assistants a WHERE a.tenant_id = t AND a.id = c.assistant_id);
        DELETE FROM assistant_mock_tools m WHERE tenant_id = t
          AND NOT EXISTS (SELECT 1 FROM assistants a WHERE a.tenant_id = t AND a.id = m.assistant_id);
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")
    for table, name in _FKS:
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} FOREIGN KEY (tenant_id, assistant_id) "
                   "REFERENCES assistants (tenant_id, id) ON DELETE CASCADE")
