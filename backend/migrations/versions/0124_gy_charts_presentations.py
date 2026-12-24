"""studio: genel sohbette grafik ve sunum kurum anahtarları (GY göç C, ADR-037 eki)

- `tenant_general_assistant.charts`: genel sohbette grafik (`chart` biçim skill'i); varsayılan açık.
- `tenant_general_assistant.presentations`: genel sohbette sunum (araç ve `presentation` skill'i; kurumun sunum
  kısıtıyla birlikte); varsayılan açık.
Satırı olmayan kurum aynı varsayılanları kodda görür (`GeneralAssistantSettings`; eşitliği test denetler).

Revision ID: 0124
Revises: 0123
"""
from alembic import op

revision = "0124"
down_revision = "0123"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE tenant_general_assistant
                    ADD COLUMN charts boolean NOT NULL DEFAULT true,
                    ADD COLUMN presentations boolean NOT NULL DEFAULT true""")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN presentations, DROP COLUMN charts")
