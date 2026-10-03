"""Doküman yaşam döngüsü (1.3) ve çapraz kiracı bağına karşı bileşik FK'ler

Revision ID: 0008
Revises: 0007

- collections: updated_at, kiracıda benzersiz ad
- documents: boyut, özet (değişmemiş içerik), yükleyen, deneme sayısı ve işleme başlangıcı
  (süpürücü takılı işi bulur), updated_at; koleksiyonda aynı ad = aynı doküman (sürüm)
- FK denetimi RLS'i atlar: tek sütunlu FK başka kiracının koleksiyonuna bağlanmayı kabul
  ederdi. (tenant_id, …) bileşik FK ile bu veritabanında imkânsız (docs/02 › Göç 0008).
"""
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _exec(sql: str) -> None:
    for stmt in sql.split(";"):
        if stmt.strip():
            op.execute(stmt)


def upgrade() -> None:
    _exec("""
    ALTER TABLE collections ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
    ALTER TABLE collections ADD CONSTRAINT collections_tenant_name_key UNIQUE (tenant_id, name);
    ALTER TABLE collections ADD CONSTRAINT collections_tenant_id_key UNIQUE (tenant_id, id);

    ALTER TABLE documents ADD COLUMN size_bytes bigint NOT NULL DEFAULT 0;
    ALTER TABLE documents ADD COLUMN sha256 text NOT NULL DEFAULT '';
    ALTER TABLE documents ADD COLUMN uploaded_by uuid;
    ALTER TABLE documents ADD COLUMN attempts int NOT NULL DEFAULT 0;
    ALTER TABLE documents ADD COLUMN processing_started_at timestamptz;
    ALTER TABLE documents ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
    ALTER TABLE documents ADD CONSTRAINT documents_collection_filename_key
      UNIQUE (tenant_id, collection_id, filename);
    ALTER TABLE documents ADD CONSTRAINT documents_tenant_id_key UNIQUE (tenant_id, id);
    ALTER TABLE documents DROP CONSTRAINT documents_collection_id_fkey;
    ALTER TABLE documents ADD CONSTRAINT documents_collection_fkey
      FOREIGN KEY (tenant_id, collection_id) REFERENCES collections (tenant_id, id) ON DELETE CASCADE;

    ALTER TABLE chunks DROP CONSTRAINT chunks_collection_id_fkey;
    ALTER TABLE chunks DROP CONSTRAINT chunks_document_id_fkey;
    ALTER TABLE chunks ADD CONSTRAINT chunks_collection_fkey
      FOREIGN KEY (tenant_id, collection_id) REFERENCES collections (tenant_id, id) ON DELETE CASCADE;
    ALTER TABLE chunks ADD CONSTRAINT chunks_document_fkey
      FOREIGN KEY (tenant_id, document_id) REFERENCES documents (tenant_id, id) ON DELETE CASCADE;
    CREATE INDEX chunks_document ON chunks (tenant_id, document_id, document_version);
    CREATE INDEX documents_stuck ON documents (status, processing_started_at) WHERE status = 'processing'
    """)


def downgrade() -> None:
    _exec("""
    DROP INDEX documents_stuck;
    DROP INDEX chunks_document;
    ALTER TABLE chunks DROP CONSTRAINT chunks_document_fkey;
    ALTER TABLE chunks DROP CONSTRAINT chunks_collection_fkey;
    ALTER TABLE chunks ADD CONSTRAINT chunks_document_id_fkey
      FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE;
    ALTER TABLE chunks ADD CONSTRAINT chunks_collection_id_fkey
      FOREIGN KEY (collection_id) REFERENCES collections (id) ON DELETE CASCADE;

    ALTER TABLE documents DROP CONSTRAINT documents_collection_fkey;
    ALTER TABLE documents ADD CONSTRAINT documents_collection_id_fkey
      FOREIGN KEY (collection_id) REFERENCES collections (id) ON DELETE CASCADE;
    ALTER TABLE documents DROP CONSTRAINT documents_tenant_id_key;
    ALTER TABLE documents DROP CONSTRAINT documents_collection_filename_key;
    ALTER TABLE documents DROP COLUMN updated_at;
    ALTER TABLE documents DROP COLUMN processing_started_at;
    ALTER TABLE documents DROP COLUMN attempts;
    ALTER TABLE documents DROP COLUMN uploaded_by;
    ALTER TABLE documents DROP COLUMN sha256;
    ALTER TABLE documents DROP COLUMN size_bytes;

    ALTER TABLE collections DROP CONSTRAINT collections_tenant_id_key;
    ALTER TABLE collections DROP CONSTRAINT collections_tenant_name_key;
    ALTER TABLE collections DROP COLUMN updated_at
    """)
