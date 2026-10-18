"""Asistana grup erişimi (AY): boş = kurumdaki herkes, dolu = yalnızca grubu kesişen üyeler (koleksiyon kuralı)

Revision ID: 0060
Revises: 0059

owner/admin hepsini görür. Gruba kısıtlı asistan API anahtarıyla çağrılamaz (K1 a: anahtarın kullanıcısı yok).
"""
from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assistants ADD COLUMN allowed_groups text[] NOT NULL DEFAULT '{}'")


def downgrade() -> None:
    op.execute("ALTER TABLE assistants DROP COLUMN allowed_groups")
