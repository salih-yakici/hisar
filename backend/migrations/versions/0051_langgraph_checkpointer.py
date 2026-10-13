"""LangGraph'ın resmî Postgres checkpointer'ı (`langgraph-checkpoint-postgres` 3.1.2), kiracı ayrımı üstünde
(H20 ön adımı, ADR-064)

Revision ID: 0051
Revises: 0050

Şema paketin `MIGRATIONS` listesiyle birebir aynı (0–9); paketin `setup()`'ı çağrılmaz, `checkpoint_migrations`
son sürümü gösterir. `tests/db/test_checkpointer.py` göçün paketle aynı kaldığını denetler.
Paketin sorgularına dokunmadan kiracı ayrımı:
- `tenant_id` varsayılanı bağlantının kiracısı (`app.tenant_id`); paket sütunu bilmez, eklediği satır kiracıyı alır.
- RLS + FORCE (bütün kiracı tablolarımızla aynı); aynı `thread_id`'yi kullanan iki kiracı birbirini görmez.
- `created_at` (bizim): saklama işi karar verilmemiş checkpoint'leri yaşa göre siler.
Eski `agent_checkpoint*` tabloları bu adımda kullanılmaz, sonraki göçte silinir (§7.9).
"""
from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")
PACKAGE_MIGRATION_VERSION = 9          # paketin MIGRATIONS listesinin son sırası (3.1.2)


def upgrade() -> None:
    op.execute("CREATE TABLE checkpoint_migrations (v INTEGER PRIMARY KEY)")
    op.execute("""
    CREATE TABLE checkpoints (
      thread_id TEXT NOT NULL,
      checkpoint_ns TEXT NOT NULL DEFAULT '',
      checkpoint_id TEXT NOT NULL,
      parent_checkpoint_id TEXT,
      type TEXT,
      checkpoint JSONB NOT NULL,
      metadata JSONB NOT NULL DEFAULT '{}',
      PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
    )""")
    op.execute("""
    CREATE TABLE checkpoint_blobs (
      thread_id TEXT NOT NULL,
      checkpoint_ns TEXT NOT NULL DEFAULT '',
      channel TEXT NOT NULL,
      version TEXT NOT NULL,
      type TEXT NOT NULL,
      blob BYTEA,
      PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
    )""")
    op.execute("""
    CREATE TABLE checkpoint_writes (
      thread_id TEXT NOT NULL,
      checkpoint_ns TEXT NOT NULL DEFAULT '',
      checkpoint_id TEXT NOT NULL,
      task_id TEXT NOT NULL,
      idx INTEGER NOT NULL,
      channel TEXT NOT NULL,
      type TEXT,
      blob BYTEA NOT NULL,
      task_path TEXT NOT NULL DEFAULT '',
      PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
    )""")
    for table in _TABLES:
        op.execute(f"CREATE INDEX {table}_thread_id_idx ON {table}(thread_id)")
        op.execute(f"""ALTER TABLE {table} ADD COLUMN tenant_id uuid NOT NULL DEFAULT {_CURRENT_TENANT}
                       REFERENCES tenants(id) ON DELETE CASCADE""")
        op.execute(f"ALTER TABLE {table} ADD COLUMN created_at timestamptz NOT NULL DEFAULT now()")
        op.execute(f"CREATE INDEX {table}_tenant_created ON {table} (tenant_id, created_at)")
        op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    # Paketin göç tablosu: kiracısız, içeriksiz; uygulama yalnızca okuyabilir
    op.execute(f"INSERT INTO checkpoint_migrations (v) SELECT generate_series(0, {PACKAGE_MIGRATION_VERSION})")
    op.execute("REVOKE ALL ON checkpoint_migrations FROM hisar_ro")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON checkpoint_migrations FROM hisar_app")


def downgrade() -> None:
    for table in (*_TABLES, "checkpoint_migrations"):
        op.execute(f"DROP TABLE {table}")
