"""Değer raporu (KK-C): asistanın bir işinin kazandırdığı tahmini süre

Revision ID: 0084
Revises: 0083

`assistants.value_minutes`: kurumun bu asistan için girdiği "bir iş kaç dakika kazandırır" (0–600). NULL = platformun
önerilen varsayılanı (`value_minutes_per_run`, limits.toml). Tanımın (sürüm, parmak izi) parçası değil: rapor ayarı.
"""
from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assistants ADD COLUMN value_minutes integer CHECK (value_minutes BETWEEN 0 AND 600)")


def downgrade() -> None:
    op.execute("ALTER TABLE assistants DROP COLUMN value_minutes")
