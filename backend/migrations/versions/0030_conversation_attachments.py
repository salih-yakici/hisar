"""Sohbete eklenen dosyalar (ADR-038)

Revision ID: 0030
Revises: 0029

conversation_attachments: kullanıcının sohbete eklediği dosyanın ÇIKARILAN METNİ (ham dosya saklanmaz).
- Yüklenince bağlanmamış durur (conversation_id NULL); ileti gönderilip cevap gelince konuşmaya ve kullanıcı
  iletisinin sırasına bağlanır. Bağlanmamış ek ingest-worker süpürücüsüyle 24 saatte silinir.
- Konuşma / kullanıcı silinince CASCADE (konuşma saklama süresi de eki götürür).
- RLS + FORCE (kurum ayrımı); kullanıcı ayrımı uygulamada (yalnızca sahibi). İçerik müşteri verisi: hisar_ro
  okuyamaz, loglanmaz.
"""
from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE conversation_attachments (
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      user_id          uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      conversation_id  uuid,
      message_seq      integer CHECK (message_seq >= 0),
      filename         text NOT NULL CHECK (length(filename) BETWEEN 1 AND 255),
      doc_type         text NOT NULL,
      chars            integer NOT NULL CHECK (chars >= 0),
      truncated        boolean NOT NULL DEFAULT false,
      content          text NOT NULL CHECK (length(content) <= 200000),
      created_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id) ON DELETE CASCADE,
      CHECK ((conversation_id IS NULL) = (message_seq IS NULL))
    )""")
    op.execute("""CREATE INDEX conversation_attachments_conversation
                  ON conversation_attachments (tenant_id, conversation_id, message_seq)""")
    op.execute("""CREATE INDEX conversation_attachments_pending
                  ON conversation_attachments (created_at) WHERE conversation_id IS NULL""")
    op.execute("ALTER TABLE conversation_attachments ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE conversation_attachments FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY conversation_attachments_tenant ON conversation_attachments
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON conversation_attachments FROM hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE conversation_attachments")
