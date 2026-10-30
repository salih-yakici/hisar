"""Skill'in araç kapsamı (AM3 adım 2, ADR-083)

Revision ID: 0079
Revises: 0078

`tool_scope`: skill'le açılan alt görevin görebileceği araç grupları; yalnızca daraltır (skill araç vermez). Boş:
asistanın okuma araçları. Sütun eklemek değişmez sürüm satırlarına dokunmaz (tetikleyici yalnızca UPDATE ve DELETE'te).
"""
from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_skills ADD COLUMN tool_scope text[] NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE tenant_skill_versions ADD COLUMN tool_scope text[] NOT NULL DEFAULT '{}'")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_skills DROP COLUMN tool_scope")
    op.execute("ALTER TABLE tenant_skill_versions DROP COLUMN tool_scope")
