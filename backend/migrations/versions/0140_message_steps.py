"""conversations: cevabın araç adımları (KAY, ADR-032 eki)

`conversation_messages`: kullanıcının kendi eski sohbetinde gördüğü adımlar (`steps`), sayısı ve cevabın süresi.
Yalnızca cevap satırında; önceki iletilerde boş. Konuşmayla silinir (var olan CASCADE ve saklama). Tablo
`hisar_ro`'ya kapalı, UPDATE yetkisi yok (göç 0022).

Revision ID: 0140
Revises: 0139
"""
from alembic import op

revision = "0140"
down_revision = "0139"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE conversation_messages
      ADD COLUMN steps jsonb CHECK (steps IS NULL OR role = 'assistant'),
      ADD COLUMN step_count int,
      ADD COLUMN steps_ms int""")


def downgrade() -> None:
    op.execute("""
    ALTER TABLE conversation_messages
      DROP COLUMN steps, DROP COLUMN step_count, DROP COLUMN steps_ms""")
