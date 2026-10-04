"""Asistanlar ve bilgi tabanı bağı (1.6)

Revision ID: 0011
Revises: 0010

- Katalog şablonları veritabanında değil, catalog/*.yaml'da (sürümlü, kod incelemesiyle değişir).
  Tabloda yalnızca kiracının asistanları: tenant_id NOT NULL, RLS'te istisna yok.
- assistant_collections: bileşik FK ile başka kiracının koleksiyonuna bağ veritabanında imkânsız
  (göç 0008 ile aynı ilke). Koleksiyon silinince bağ da düşer.
"""
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _exec(sql: str) -> None:
    for stmt in sql.split(";"):
        if stmt.strip():
            op.execute(stmt)


def upgrade() -> None:
    _exec("""
    CREATE TABLE assistants (
      id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id         uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      slug              text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$'),
      name              text NOT NULL,
      description       text,
      template_slug     text,
      template_version  int,
      definition        jsonb NOT NULL,
      created_by        uuid,
      created_at        timestamptz NOT NULL DEFAULT now(),
      updated_at        timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT assistants_tenant_slug_key UNIQUE (tenant_id, slug),
      CONSTRAINT assistants_tenant_id_key UNIQUE (tenant_id, id)
    );
    CREATE TABLE assistant_collections (
      tenant_id      uuid NOT NULL,
      assistant_id   uuid NOT NULL,
      collection_id  uuid NOT NULL,
      PRIMARY KEY (tenant_id, assistant_id, collection_id),
      CONSTRAINT assistant_collections_assistant_fkey FOREIGN KEY (tenant_id, assistant_id)
        REFERENCES assistants (tenant_id, id) ON DELETE CASCADE,
      CONSTRAINT assistant_collections_collection_fkey FOREIGN KEY (tenant_id, collection_id)
        REFERENCES collections (tenant_id, id) ON DELETE CASCADE
    );
    CREATE INDEX assistant_collections_collection ON assistant_collections (tenant_id, collection_id)
    """)
    for table in ("assistants", "assistant_collections"):
        _exec(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_tenant ON {table}
          USING      (tenant_id = {_CURRENT_TENANT})
          WITH CHECK (tenant_id = {_CURRENT_TENANT})
        """)


def downgrade() -> None:
    op.execute("DROP TABLE assistant_collections")
    op.execute("DROP TABLE assistants")
