"""Agent Protocol thread'leri: konuşmanın API anahtarı sahipliği, asistansız thread, metadata (AP adım 2, ADR-063)

Revision ID: 0050
Revises: 0049

Thread = konuşma (conversations modülü; sahiplik B1). API anahtarının açtığı thread'in kullanıcısı yok: `user_id`
boş olabilir, sahibi `owner_key_ref` (anahtarın izi, `api_runs` ile aynı biçim). Tam olarak biri dolu. SDK thread'i
asistansız açar (`target_kind = 'none'`); ilk koşu asistanı bağlar (adım 3). `metadata`: Agent Protocol araması
için düz nesne, ≤ 4 KB. Portal konuşmaları değişmez (kullanıcılı, `metadata = {}`).
"""
from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE conversations ALTER COLUMN user_id DROP NOT NULL")
    op.execute("ALTER TABLE conversations ADD COLUMN owner_key_ref text CHECK (owner_key_ref ~ '^[0-9a-f]{24}$')")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_owner_check
                  CHECK ((user_id IS NULL) <> (owner_key_ref IS NULL))""")
    op.execute("""ALTER TABLE conversations ADD COLUMN metadata jsonb NOT NULL DEFAULT '{}'
                  CHECK (jsonb_typeof(metadata) = 'object' AND length(metadata::text) <= 4096)""")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_target_kind_check")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_target_kind_check
                  CHECK (target_kind IN ('assistant', 'collection', 'general', 'none'))""")
    op.execute("""CREATE INDEX conversations_key_recent ON conversations (tenant_id, owner_key_ref, updated_at DESC)
                  WHERE owner_key_ref IS NOT NULL""")


def downgrade() -> None:
    # API thread'leri geri dönüşte gider (kullanıcısız konuşma eski şemada yok); FORCE RLS: silme süresince kalkar
    op.execute("ALTER TABLE conversations NO FORCE ROW LEVEL SECURITY")
    op.execute("DELETE FROM conversations WHERE owner_key_ref IS NOT NULL OR target_kind = 'none'")
    op.execute("ALTER TABLE conversations FORCE ROW LEVEL SECURITY")
    op.execute("DROP INDEX conversations_key_recent")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_target_kind_check")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_target_kind_check
                  CHECK (target_kind IN ('assistant', 'collection', 'general'))""")
    op.execute("ALTER TABLE conversations DROP COLUMN metadata")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_owner_check")
    op.execute("ALTER TABLE conversations DROP COLUMN owner_key_ref")
    op.execute("ALTER TABLE conversations ALTER COLUMN user_id SET NOT NULL")
