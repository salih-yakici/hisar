"""Çekirdek tablolar, RLS (ADR-010) ve Keycloak'a hazır kimlik alanları (ADR-013)

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Havuzdaki bağlantıda sıfırlanan değer NULL değil '' olur; NULLIF bunu karşılar.
_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"

# (tablo, politikanın bağlandığı sütun) — sıra downgrade'de tersine çevrilir
_RLS_TABLES = [
    ("tenants", "id"),
    ("users", "tenant_id"),
    ("collections", "tenant_id"),
    ("documents", "tenant_id"),
    ("chunks", "tenant_id"),
    ("audit_log", "tenant_id"),
]


def _exec(sql: str) -> None:
    """asyncpg tek çağrıda birden çok komut kabul etmez; komutlara bölerek çalıştır."""
    for stmt in sql.split(";"):
        if stmt.strip():
            op.execute(stmt)


def upgrade() -> None:
    _exec("""
    CREATE TABLE tenants (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      name          text NOT NULL,
      slug          text UNIQUE NOT NULL,
      status        text NOT NULL DEFAULT 'active',
      idp_org_id    text UNIQUE,
      created_at    timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE users (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      idp_subject   text NOT NULL,
      email         text NOT NULL,
      role          text NOT NULL DEFAULT 'member'
                    CHECK (role IN ('owner', 'admin', 'member')),
      groups        text[] NOT NULL DEFAULT '{}',
      created_at    timestamptz NOT NULL DEFAULT now(),
      UNIQUE (tenant_id, email),
      UNIQUE (tenant_id, idp_subject)
    );

    CREATE TABLE collections (
      id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      name            text NOT NULL,
      description     text,
      allowed_groups  text[] NOT NULL DEFAULT '{}',
      created_at      timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE documents (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      collection_id uuid NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
      filename      text NOT NULL,
      mime_type     text NOT NULL,
      object_key    text NOT NULL,
      version       int  NOT NULL DEFAULT 1,
      status        text NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'processing', 'ready', 'failed')),
      error         text,
      page_count    int,
      created_at    timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE chunks (
      id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      collection_id    uuid NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
      document_id      uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      document_version int  NOT NULL,
      ordinal          int  NOT NULL,
      content          text NOT NULL,
      heading_path     text[],
      page_from        int,
      page_to          int,
      acl_groups       text[] NOT NULL DEFAULT '{}',
      embedding        vector(1024) NOT NULL,
      embedding_model  text NOT NULL DEFAULT 'bge-m3',
      tsv              tsvector GENERATED ALWAYS AS (to_tsvector('turkish', content)) STORED,
      is_active        boolean NOT NULL DEFAULT true
    );

    CREATE TABLE audit_log (
      id          bigserial PRIMARY KEY,
      tenant_id   uuid NOT NULL,
      user_id     uuid,
      actor_type  text NOT NULL CHECK (actor_type IN ('user', 'assistant', 'system')),
      action      text NOT NULL,
      resource    text,
      detail      jsonb,
      created_at  timestamptz NOT NULL DEFAULT now()
    );

    CREATE INDEX chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops)
      WITH (m = 16, ef_construction = 64);
    CREATE INDEX chunks_tsv_gin ON chunks USING gin (tsv);
    CREATE INDEX chunks_tenant_collection ON chunks (tenant_id, collection_id) WHERE is_active;
    CREATE INDEX documents_tenant_collection_status ON documents (tenant_id, collection_id, status);
    CREATE INDEX users_tenant ON users (tenant_id);
    CREATE INDEX collections_tenant ON collections (tenant_id);
    CREATE INDEX audit_log_tenant_created ON audit_log (tenant_id, created_at);
    """)

    for table, column in _RLS_TABLES:
        _exec(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_tenant ON {table}
          USING      ({column} = {_CURRENT_TENANT})
          WITH CHECK ({column} = {_CURRENT_TENANT});
        """)

    # audit_log yalnızca ekleme. Varsayılan yetkiler (00-roles.sh) UPDATE/DELETE'i
    # otomatik verdiği için açıkça geri alınır.
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM hisar_app")
    # Göç kaydı uygulamanın işi değil.
    op.execute("REVOKE ALL ON alembic_version FROM hisar_app")


def downgrade() -> None:
    for table, _ in reversed(_RLS_TABLES):
        op.execute(f"DROP TABLE {table} CASCADE")
