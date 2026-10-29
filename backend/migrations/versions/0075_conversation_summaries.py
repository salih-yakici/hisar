"""Portal konuşmasının saklı özeti (AM2 adım 3b, ADR-082)

Revision ID: 0075
Revises: 0074

conversation_summaries: konuşma başına tek satır — modele giden geçmişin pencereden düşen kısmının özeti (`summary`)
  ve özete giren son iletinin sırası (`upto_seq`). Sonraki turda özet geçmişin başına gider, yalnızca `upto_seq`'ten
  sonraki iletiler tam gider. İçerik sayılır: konuşma iletileri gibi `hisar_ro` kapalı, konuşma silinince (saklama,
  KVKK silme) özet de gider. Ayrı tablo: `conversations` satırını `hisar_ro` okur (başlık, sayı).
"""
from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE conversation_summaries (
      tenant_id        uuid NOT NULL,
      conversation_id  uuid NOT NULL,
      summary          text NOT NULL CHECK (length(summary) BETWEEN 1 AND 20000),
      upto_seq         integer NOT NULL CHECK (upto_seq >= 0),
      updated_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, conversation_id),
      FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("REVOKE ALL ON conversation_summaries FROM hisar_ro")
    op.execute("ALTER TABLE conversation_summaries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE conversation_summaries FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY conversation_summaries_tenant ON conversation_summaries
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE conversation_summaries")
