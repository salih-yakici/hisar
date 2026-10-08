"""Koşu özetine bağlam ölçüsü (ADR-032)

Revision ID: 0021
Revises: 0020

context_tokens: modele giden en büyük tahmini bağlam (token) — KV cache baskısının göstergesi.
history_dropped: bağlam bütçesi penceresinden düşen geçmiş ileti sayısı.
"""
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assistant_runs ADD COLUMN context_tokens integer NOT NULL DEFAULT 0 "
               "CHECK (context_tokens >= 0)")
    op.execute("ALTER TABLE assistant_runs ADD COLUMN history_dropped integer NOT NULL DEFAULT 0 "
               "CHECK (history_dropped >= 0)")


def downgrade() -> None:
    op.execute("ALTER TABLE assistant_runs DROP COLUMN history_dropped")
    op.execute("ALTER TABLE assistant_runs DROP COLUMN context_tokens")
