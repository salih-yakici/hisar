"""Genel asistan ve Sohbet ekranı (ADR-037)

Revision ID: 0028
Revises: 0027

tenant_general_assistant: kurumun yerleşik genel asistan ayarı (açık / kapalı + kurum talimatı). Satır yoksa
  varsayılan: açık, talimatsız. agent-service okur (hisar_app, RLS); portal-api yazar (owner/admin).
conversations: yeni hedef türü `general` — genel asistan sohbeti; asistan ve koleksiyon kimliği yok.
message_feedback: hedef "tam olarak bir" yerine "en fazla bir" (genel asistan cevabına geri bildirim; paylaşım
  yok — değerlendirme seti yok).
"""
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_general_assistant (
      tenant_id     uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      enabled       boolean NOT NULL DEFAULT true,
      instructions  text NOT NULL DEFAULT '' CHECK (length(instructions) <= 4000),
      changed_by    text,
      changed_at    timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE tenant_general_assistant ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_general_assistant FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_general_assistant_tenant ON tenant_general_assistant
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")

    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_target_kind_check")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_target_kind_check
                  CHECK (target_kind IN ('assistant', 'collection', 'general'))""")

    op.execute("ALTER TABLE message_feedback DROP CONSTRAINT message_feedback_check")
    op.execute("""ALTER TABLE message_feedback ADD CONSTRAINT message_feedback_check
                  CHECK (NOT (assistant_id IS NOT NULL AND collection_id IS NOT NULL))""")


def downgrade() -> None:
    # Sahip rol FORCE RLS'te kiracı bağlamı olmadan satır göremez: silme süresince FORCE kaldırılır
    for table in ("message_feedback", "conversations"):
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute("DELETE FROM message_feedback WHERE assistant_id IS NULL AND collection_id IS NULL")
    op.execute("ALTER TABLE message_feedback DROP CONSTRAINT message_feedback_check")
    op.execute("""ALTER TABLE message_feedback ADD CONSTRAINT message_feedback_check
                  CHECK ((assistant_id IS NULL) <> (collection_id IS NULL))""")
    op.execute("DELETE FROM conversations WHERE target_kind = 'general'")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_target_kind_check")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_target_kind_check
                  CHECK (target_kind IN ('assistant', 'collection'))""")
    for table in ("message_feedback", "conversations"):
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute("DROP TABLE tenant_general_assistant")
