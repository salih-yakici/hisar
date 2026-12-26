"""harness: yazma çağrısının sonucu (CY2)

`mcp_pending_actions.outcome`: başlamış çağrı nasıl bitti — `done` (yapıldı), `error` (sistem hata döndü), `no_reply`
(cevap gelmedi, işlem yapılmış olabilir). `failed` ve `started_at` tek başına hata ile zaman aşımını ayırmıyordu.

Var olan satırlar NULL kalır (değer yazılmaz: sonucu bilinmez); RLS, FORCE ve yetkiler tablodan gelir. Yalnızca sütun
ekler (geriye uyumlu). Geri alma sütunu düşürür.

Revision ID: 0134
Revises: 0133
"""
from alembic import op

revision = "0134"
down_revision = "0133"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_pending_actions ADD COLUMN outcome text "
               "CHECK (outcome IN ('done', 'error', 'no_reply'))")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_pending_actions DROP COLUMN outcome")
