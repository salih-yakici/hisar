"""Asistan arşivi (AR, ADR-074): silme yerine pasife alma

Revision ID: 0065
Revises: 0064

assistants.archived_at / archived_by: arşivdeki asistan hiçbir kanalda çalışmaz (portal, API, gömme, alt asistan,
görev); konuşmaları okunur kalır, analitik adıyla durur; arşivden çıkarılabilir. Kalıcı silme yalnızca arşivden.
"""
from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assistants ADD COLUMN archived_at timestamptz, "
               "ADD COLUMN archived_by text CHECK (length(archived_by) <= 200)")


def downgrade() -> None:
    op.execute("ALTER TABLE assistants DROP COLUMN archived_by, DROP COLUMN archived_at")
