"""harness: yazma çağrısının tek seferlik "başladı" işareti (CY)

`mcp_pending_actions.started_at`: dış sisteme giden çağrıdan hemen önce bir kez doldurulur. Kurtarılan arka plan koşusu
işareti dolu işlemi yinelemez, sonucunun bilinmediğini söyler.

Var olan satırlar NULL kalır (değer yazılmaz); RLS, FORCE ve yetkiler tablodan gelir. Yalnızca sütun ekler (geriye
uyumlu). Geri alma sütunu düşürür.

Revision ID: 0133
Revises: 0132
"""
from alembic import op

revision = "0133"
down_revision = "0132"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_pending_actions ADD COLUMN started_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_pending_actions DROP COLUMN started_at")
