"""studio: genel sohbette plan modu kurum anahtarı (GY göç B, ADR-037 eki)

- `tenant_general_assistant.plan_mode_allowed`: kurum genel sohbette plan moduna izin veriyor mu; varsayılan açık
  (açık → PY'nin "Gerektiğinde" kipi). Satırı olmayan kurum aynı varsayılanı kodda görür (`GeneralAssistantSettings`;
  eşitliği test denetler). Ad, PY'nin `PlanMode` tanım alanından ayrışsın diye `plan_mode_allowed`.

Revision ID: 0123
Revises: 0122
"""
from alembic import op

revision = "0123"
down_revision = "0122"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant ADD COLUMN plan_mode_allowed boolean NOT NULL DEFAULT true")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN plan_mode_allowed")
