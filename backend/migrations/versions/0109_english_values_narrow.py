"""Portal / ops API değerleri İngilizce (DZ5 adım 12a-2), 2/2: daralt

Revision ID: 0109
Revises: 0108

`voice_central_lexicon.domain` CHECK yalnızca yeni kümeyi kabul eder. 0108 ile aynı bakım penceresinde uygulanır.
Downgrade CHECK'i yeniden eski + yeni kümeye genişletir (veri 0108'in downgrade'inde geri çevrilir); iki adım ayrı
geri alınabilir. Göçler birbirini içe aktarmaz; kümeler burada da yazılı.
"""
from alembic import op

revision = "0109"
down_revision = "0108"
branch_labels = None
depends_on = None

NEW = ("abbreviation", "organization", "finance", "law", "unit", "technology", "word")
OLD = ("kisaltma", "kurum", "finans", "hukuk", "birim", "teknoloji", "kelime")


def _domain_check(values) -> None:
    listed = ", ".join(f"'{v}'" for v in values)
    op.execute("ALTER TABLE voice_central_lexicon DROP CONSTRAINT voice_central_lexicon_domain_check")
    op.execute(f"ALTER TABLE voice_central_lexicon ADD CONSTRAINT voice_central_lexicon_domain_check "
               f"CHECK (domain IN ({listed}))")


def upgrade() -> None:
    _domain_check(NEW)


def downgrade() -> None:
    _domain_check((*OLD, *NEW))
