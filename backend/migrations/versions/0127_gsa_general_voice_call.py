"""studio: genel sohbette sesli görüşme kurum anahtarı (GSA adım 2, ADR-037 GY eki)

- `tenant_general_assistant.voice_call`: genel sohbette sesli görüşme (ses bileti genel hedefle); varsayılan kapalı
  (GSA K2). Mevcut tabloya sütun; RLS ve FORCE göç 0028'den, yeni tablo ya da yetki yok.
Satırı olmayan kurum aynı varsayılanı kodda görür (`GeneralAssistantSettings`; eşitliği test denetler).

Geri alma: sütun düşer.

Revision ID: 0127
Revises: 0126
"""
from alembic import op

revision = "0127"
down_revision = "0126"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant ADD COLUMN voice_call boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN voice_call")
