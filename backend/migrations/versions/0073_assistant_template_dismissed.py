"""Şablon güncelleme bildirimi: kurumun kapattığı sürüm (SK adım 5, ADR-080)

Revision ID: 0073
Revises: 0072

`assistants.template_dismissed_version`: "Şimdilik değil" denen şablon sürümü; o sürüm için bildirim görünmez, daha
yeni sürüm yayımlanınca yeniden çıkar. Asistan satırında (kiracının tablosu, RLS + FORCE zaten açık).
"""
from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assistants ADD COLUMN template_dismissed_version integer "
               "CHECK (template_dismissed_version >= 1)")


def downgrade() -> None:
    op.execute("ALTER TABLE assistants DROP COLUMN template_dismissed_version")
