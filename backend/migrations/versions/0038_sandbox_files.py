"""Sandbox dosyaları: ham ek (kısa süreli) ve üretilen dosyalar (ADR-042)

Revision ID: 0038
Revises: 0037

conversation_attachments.raw_key / raw_expires_at: kod çalıştırması açık asistanla sohbette ekin HAM dosyası nesne
  deposunda (sandbox/attachments/<tenant>/<id>) kısa süre (chat_attachment_raw_ttl_h) tutulur; süpürücü siler ve
  alanları boşaltır. Diğer eklerde ham dosya yine saklanmaz (ADR-038).
conversation_messages.files: cevapla teslim edilen dosyaların kartı (kimlik, ad, boyut, tür); içerik değil.
generated_files: sandbox'ta üretilip kullanıcıya teslim edilen dosya (sandbox/generated/<tenant>/<id>); indirme
  yalnızca üreten kullanıcıya, süresi (sandbox_output_retention_days) dolunca silinir. İçerik kurumun: RLS + FORCE,
  hisar_ro kapalı.
"""
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE conversation_attachments ADD COLUMN raw_key text")
    op.execute("ALTER TABLE conversation_attachments ADD COLUMN raw_expires_at timestamptz")
    op.execute("""ALTER TABLE conversation_attachments ADD CONSTRAINT conversation_attachments_raw
                  CHECK ((raw_key IS NULL) = (raw_expires_at IS NULL))""")
    op.execute("""CREATE INDEX conversation_attachments_raw_expiry ON conversation_attachments (raw_expires_at)
                  WHERE raw_key IS NOT NULL""")
    op.execute("ALTER TABLE conversation_messages ADD COLUMN files jsonb")
    op.execute("""
    CREATE TABLE generated_files (
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      user_subject     text NOT NULL,
      assistant_slug   text NOT NULL,
      conversation_id  uuid,
      name             text NOT NULL CHECK (length(name) BETWEEN 1 AND 255),
      size             bigint NOT NULL CHECK (size >= 0),
      content_type     text NOT NULL,
      object_key       text NOT NULL,
      created_at       timestamptz NOT NULL DEFAULT now(),
      expires_at       timestamptz NOT NULL,
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX generated_files_expiry ON generated_files (expires_at)")
    op.execute("REVOKE ALL ON generated_files FROM hisar_ro")
    op.execute("ALTER TABLE generated_files ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE generated_files FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY generated_files_tenant ON generated_files
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE generated_files")
    op.execute("ALTER TABLE conversation_messages DROP COLUMN files")
    op.execute("DROP INDEX conversation_attachments_raw_expiry")
    op.execute("ALTER TABLE conversation_attachments DROP CONSTRAINT conversation_attachments_raw")
    op.execute("ALTER TABLE conversation_attachments DROP COLUMN raw_expires_at")
    op.execute("ALTER TABLE conversation_attachments DROP COLUMN raw_key")
