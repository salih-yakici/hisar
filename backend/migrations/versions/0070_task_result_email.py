"""Görev sonucunu e-postayla göndermek (TB3, ADR-073 eki)

Revision ID: 0070
Revises: 0069

`agent_tasks.email_result`: tamamlanan koşunun cevabı (kurumun koruma kurallarıyla maskeli) sahibine e-postayla.
Varsayılan kapalı; kurum `task_result_email` kısıtıyla açar (K-E). Var olan görevler kapalı kalır.
"""
from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE agent_tasks ADD COLUMN email_result boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE agent_tasks DROP COLUMN email_result")
