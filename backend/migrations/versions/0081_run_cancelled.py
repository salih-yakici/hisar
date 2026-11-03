"""Durdurulan koşu (Durdur düğmesi): koşu özetinde sonuç ve bitiş `cancelled`

Revision ID: 0081
Revises: 0080

Kullanıcı akışı kesince koşu iptal edilir; özet hata sayılmaz (sağlık oranları bozulmaz), ayrı görünür.
"""
from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = None
depends_on = None

_OUTCOME = "('answered', 'not_found', 'error'"
_FINISH = "('answered', 'not_found', 'empty', 'turn_limit', 'approval', 'error'"


def _checks(extra: str) -> None:
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_outcome_check, DROP CONSTRAINT runs_finish_check")
    op.execute(f"ALTER TABLE runs ADD CONSTRAINT runs_outcome_check CHECK (outcome IN {_OUTCOME}{extra})), "
               f"ADD CONSTRAINT runs_finish_check CHECK (finish IN {_FINISH}{extra}))")


def upgrade() -> None:
    _checks(", 'cancelled'")


def downgrade() -> None:
    # Durdurulanlar silinmez, eski kısıta uyan hata satırı olur; biten satır değişmez tetikleyicisi bu süre kapalı
    op.execute("ALTER TABLE runs DISABLE TRIGGER runs_finished_immutable")
    op.execute("UPDATE runs SET outcome = 'error', error_code = 'cancelled', finish = 'error' "
               "WHERE outcome = 'cancelled' OR finish = 'cancelled'")
    op.execute("ALTER TABLE runs ENABLE TRIGGER runs_finished_immutable")
    _checks("")
