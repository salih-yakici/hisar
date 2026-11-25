"""DZ6 voice değerleri İngilizce (SON V4, ADR-099 madde 5), 2/2: daralt

Revision ID: 0112
Revises: 0111

- `voice_batch_items.sentiment`, `voice_calls.sentiment`: CHECK yalnızca yeni küme (positive | neutral | negative).
- `voice_profiles.gender`: CHECK yalnızca female | male.
- Veri 0110'da çevrildi; 0110 sonrası kod yalnızca yeni değeri yazar. Eski değerli satır kalmışsa (beklenmez) CHECK
  eklenemez ve göç durur — sessiz veri kaybı yok. Downgrade CHECK'i yeniden genişletir (0110'daki hâl); veri yeni
  değerde kalır.
"""
from alembic import op

revision = "0112"
down_revision = "0111"
branch_labels = None
depends_on = None

NEW = {"sentiment": ("positive", "neutral", "negative"), "gender": ("female", "male")}
OLD = {"sentiment": ("olumlu", "notr", "olumsuz"), "gender": ("kadin", "erkek")}
COLUMNS = (("voice_batch_items", "sentiment"), ("voice_calls", "sentiment"), ("voice_profiles", "gender"))


def _check(table: str, column: str, values) -> None:
    allowed = ", ".join(f"'{v}'" for v in values)
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_{column}_check")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {table}_{column}_check CHECK ({column} IN ({allowed}))")


def upgrade() -> None:
    for table, column in COLUMNS:
        _check(table, column, NEW[column])


def downgrade() -> None:
    for table, column in COLUMNS:
        _check(table, column, [*OLD[column], *NEW[column]])
