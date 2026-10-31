"""Kullanıcı ve asistan belleği (AM5, ADR-084): Store'un anlamsal dizini

Revision ID: 0080
Revises: 0079

store_vectors: paketin VECTOR_MIGRATIONS şeması (`langgraph-checkpoint-postgres` 3.1.3), boyut gömme rolünün 1024'ü,
kosinüs HNSW; paketin `setup()`'ı çağrılmaz. Kiracı ayrımı store gibi: `tenant_id` varsayılanı bağlantının kiracısı,
RLS + FORCE, hisar_ro kapalı. store'un anahtarı (prefix, key) kiracı içermez: bellek ad alanı kiracıyı içerir.
"""
from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE store_vectors (
      prefix text NOT NULL,
      key text NOT NULL,
      field_name text NOT NULL,
      embedding vector(1024),
      created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
      updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
      tenant_id uuid NOT NULL DEFAULT {_CURRENT_TENANT} REFERENCES tenants(id) ON DELETE CASCADE,
      PRIMARY KEY (prefix, key, field_name),
      FOREIGN KEY (prefix, key) REFERENCES store(prefix, key) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX store_vectors_embedding_idx ON store_vectors USING hnsw (embedding vector_cosine_ops)")
    op.execute("CREATE INDEX store_vectors_tenant ON store_vectors (tenant_id, prefix)")
    op.execute("REVOKE ALL ON store_vectors FROM hisar_ro")
    op.execute("ALTER TABLE store_vectors ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE store_vectors FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY store_vectors_tenant ON store_vectors
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE store_vectors")
