"""Model adı öneki bp → hisar (H18 adım 0, ADR-057)

Revision ID: 0052
Revises: 0051

`model_prices` yalnızca eklenir: her `bp-` modelinin güncel (en son) fiyatı `hisar-` adıyla yeni satır olarak
eklenir; geçmiş satırlar kalır. Fiyatı hiç değiştirilmemiş model zaten `models.toml`'daki başlangıç fiyatıyla çalışır.
Geri dönüşte eklenen `hisar-` satırları silinir.
"""
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

_REASON = "Önek değişikliği (bp → hisar, H18); fiyat aynen taşındı"


def upgrade() -> None:
    op.execute(f"""
    INSERT INTO model_prices (model, price_in, price_out, currency, changed_by, reason)
    SELECT 'hisar-' || substr(p.model, 4), p.price_in, p.price_out, p.currency, 'göç 0052', '{_REASON}'
      FROM (SELECT DISTINCT ON (model) * FROM model_prices WHERE model LIKE 'bp-%'
             ORDER BY model, created_at DESC, id DESC) p""")


def downgrade() -> None:
    op.execute(f"DELETE FROM model_prices WHERE model LIKE 'hisar-%' AND reason = '{_REASON}'")
