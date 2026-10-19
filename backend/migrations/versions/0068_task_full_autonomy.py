"""Otonom görevler O4 (ADR-076): kademe 4, kademe değişim geçmişi, kurumun tam otonomi izni, görev belleği (store)

Revision ID: 0068
Revises: 0067

agent_tasks.level: 4 — onaylı yazma listesindeki bütün araçlar onaysız (kapı: O3 + kademe 3 geçmişi + kurum izni).
task_level_changes: görevin kademe geçmişi (çıkış, iniş, neden) — kapının "kademe 3'te kaç gündür, kaç iniş" sorusu.
task_settings: kurumun "tam otonomiye izin ver" ayarı (yalnızca owner; varsayılan kapalı).
store / store_migrations: LangGraph'ın resmî Postgres store'u (`langgraph-checkpoint-postgres` 3.1.2), şema paketin
  MIGRATIONS listesiyle birebir (0–3; vektör yok); paketin `setup()`'ı çağrılmaz. Kiracı ayrımı checkpointer'daki gibi
  (ADR-064): `tenant_id` varsayılanı bağlantının kiracısı, RLS + FORCE. Ad alanı `task.<görev kimliği>` (UUID: kiracılar
  arası çakışma yok).
"""
from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
STORE_MIGRATION_VERSION = 3          # paketin store MIGRATIONS listesinin son sırası (3.1.2)


def _tenant_table(table: str) -> None:
    op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def upgrade() -> None:
    op.execute("ALTER TABLE agent_tasks DROP CONSTRAINT agent_tasks_level_check")
    op.execute("ALTER TABLE agent_tasks ADD CONSTRAINT agent_tasks_level_check CHECK (level BETWEEN 0 AND 4)")
    op.execute("""
    CREATE TABLE task_level_changes (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL DEFAULT gen_random_uuid(),
      task_id     uuid NOT NULL,
      from_level  smallint NOT NULL CHECK (from_level BETWEEN 0 AND 4),
      to_level    smallint NOT NULL CHECK (to_level BETWEEN 0 AND 4),
      reason      text CHECK (length(reason) <= 300),
      created_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, task_id) REFERENCES agent_tasks (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX task_level_changes_task ON task_level_changes (tenant_id, task_id, created_at DESC)")
    _tenant_table("task_level_changes")
    op.execute("""
    CREATE TABLE task_settings (
      tenant_id      uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      full_autonomy  boolean NOT NULL DEFAULT false,
      changed_by     text CHECK (length(changed_by) <= 200),
      changed_at     timestamptz NOT NULL DEFAULT now()
    )""")
    _tenant_table("task_settings")
    op.execute("CREATE TABLE store_migrations (v INTEGER PRIMARY KEY)")
    op.execute("""
    CREATE TABLE store (
      prefix text NOT NULL,
      key text NOT NULL,
      value jsonb NOT NULL,
      created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
      updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
      expires_at TIMESTAMP WITH TIME ZONE,
      ttl_minutes INT,
      PRIMARY KEY (prefix, key)
    )""")
    op.execute("CREATE INDEX store_prefix_idx ON store USING btree (prefix text_pattern_ops)")
    op.execute("CREATE INDEX idx_store_expires_at ON store (expires_at) WHERE expires_at IS NOT NULL")
    op.execute(f"""ALTER TABLE store ADD COLUMN tenant_id uuid NOT NULL DEFAULT {_CURRENT_TENANT}
                   REFERENCES tenants(id) ON DELETE CASCADE""")
    op.execute("CREATE INDEX store_tenant ON store (tenant_id, prefix)")
    _tenant_table("store")
    op.execute(f"INSERT INTO store_migrations (v) SELECT generate_series(0, {STORE_MIGRATION_VERSION})")
    op.execute("REVOKE ALL ON store_migrations FROM hisar_ro")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON store_migrations FROM hisar_app")


def downgrade() -> None:
    op.execute("DROP TABLE store")
    op.execute("DROP TABLE store_migrations")
    op.execute("DROP TABLE task_settings")
    op.execute("DROP TABLE task_level_changes")
    op.execute("UPDATE agent_tasks SET level = 3 WHERE level = 4")
    op.execute("ALTER TABLE agent_tasks DROP CONSTRAINT agent_tasks_level_check")
    op.execute("ALTER TABLE agent_tasks ADD CONSTRAINT agent_tasks_level_check CHECK (level BETWEEN 0 AND 3)")
