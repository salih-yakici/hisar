"""Liste fiyatı geçmişi (ADR-030 eki): operatör konsolundan fiyat

Revision ID: 0019
Revises: 0018

model_prices: model başına (dışarıya görünen ad, ör. bp-qwen2.5-14b) 1M token liste fiyatı, yalnızca EKLENİR.
Güncel fiyat = modelin en son satırı; satır yoksa models.toml'daki başlangıç değeri. Kiracı verisi değil
(platform fiyatı, tenant_id yok). Satırlar kimin, ne zaman, neden değiştirdiğinin kaydıdır:
- hisar_ops okur ve ekler (konsol / CLI); UPDATE ve DELETE kimsede yok → geçmiş değiştirilemez.
- hisar_app erişemez (portal kurum fiyatını LiteLLM harcamasından gösterir, tabloya ihtiyacı yok).
Geçmiş harcama değişmez: LiteLLM harcamayı çağrı anındaki fiyatla yazar.
"""
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE model_prices (
      id          bigserial PRIMARY KEY,
      model       text NOT NULL CHECK (length(model) BETWEEN 1 AND 80),
      price_in    numeric(14,4) NOT NULL CHECK (price_in >= 0),
      price_out   numeric(14,4) NOT NULL CHECK (price_out >= 0),
      currency    text NOT NULL CHECK (currency IN ('TRY', 'USD', 'EUR')),
      changed_by  text NOT NULL,
      reason      text NOT NULL CHECK (length(reason) BETWEEN 3 AND 300),
      created_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX model_prices_latest ON model_prices (model, created_at DESC, id DESC)")
    op.execute("REVOKE ALL ON model_prices FROM hisar_app")
    op.execute("REVOKE ALL ON SEQUENCE model_prices_id_seq FROM hisar_app")
    op.execute("GRANT SELECT, INSERT ON model_prices TO hisar_ops")
    op.execute("GRANT USAGE ON SEQUENCE model_prices_id_seq TO hisar_ops")
    op.execute("GRANT SELECT ON model_prices TO hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE model_prices")
