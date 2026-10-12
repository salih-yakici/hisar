"""Portal konuşma geçmişi (ADR-032)

Revision ID: 0022
Revises: 0021

conversations / conversation_messages: portal kullanıcısının asistan ve koleksiyon sohbetleri. API ve gömülü
pencere durumsuz kalır (geçmişi istemci yollar).
- RLS + FORCE (kurum ayrımı); KULLANICI ayrımı uygulamada (`user_id = aktör`): kurum yöneticisi dahil başkası
  okuyamaz (KVKK). Kullanıcı / asistan / koleksiyon silinince CASCADE.
- Mesaj içeriği müşteri verisi: hisar_ro (kişisel hata ayıklama) okuyamaz; içerik loglanmaz (ANAYASA §7.7).
- Saklama: ingest-worker süpürücüsü conversation_retention_days'ten eski (son güncelleme) konuşmaları siler.
"""
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE conversations (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id             uuid NOT NULL DEFAULT gen_random_uuid(),
      user_id        uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      target_kind    text NOT NULL CHECK (target_kind IN ('assistant', 'collection')),
      assistant_id   uuid,
      collection_id  uuid,
      title          text NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
      message_count  integer NOT NULL DEFAULT 0 CHECK (message_count >= 0),
      created_at     timestamptz NOT NULL DEFAULT now(),
      updated_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE,
      FOREIGN KEY (tenant_id, collection_id) REFERENCES collections (tenant_id, id) ON DELETE CASCADE,
      CHECK ((target_kind = 'assistant') = (assistant_id IS NOT NULL)),
      CHECK ((target_kind = 'collection') = (collection_id IS NOT NULL))
    )""")
    op.execute("CREATE INDEX conversations_user_recent ON conversations (tenant_id, user_id, updated_at DESC)")
    op.execute("""
    CREATE TABLE conversation_messages (
      tenant_id        uuid NOT NULL,
      conversation_id  uuid NOT NULL,
      seq              integer NOT NULL CHECK (seq >= 0),
      role             text NOT NULL CHECK (role IN ('user', 'assistant')),
      content          text NOT NULL CHECK (length(content) BETWEEN 1 AND 100000),
      sources          jsonb NOT NULL DEFAULT '[]',
      created_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, conversation_id, seq),
      FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id) ON DELETE CASCADE
    )""")
    for table in ("conversations", "conversation_messages"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON conversation_messages FROM hisar_ro")
    op.execute("REVOKE UPDATE ON conversation_messages FROM hisar_app")


def downgrade() -> None:
    op.execute("DROP TABLE conversation_messages")
    op.execute("DROP TABLE conversations")
