"""Köksüz tam metin sütunu (1.4 hibrit arama)

Revision ID: 0010
Revises: 0009

Postgres `turkish` (Snowball) kökleyicisi tutarsız: "izin" → `iz`, "izinler" → `izin`
(docs/06 › Arama). `simple` yapılandırmalı ikinci tsvector ayrı bir RRF listesi olur.
Üretilmiş sütun: var olan parçalar için de dolar, ingest-worker değişmez.
"""
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE chunks ADD COLUMN tsv_simple tsvector "
               "GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED")
    op.execute("CREATE INDEX chunks_tsv_simple_gin ON chunks USING gin (tsv_simple)")


def downgrade() -> None:
    op.execute("DROP INDEX chunks_tsv_simple_gin")
    op.execute("ALTER TABLE chunks DROP COLUMN tsv_simple")
