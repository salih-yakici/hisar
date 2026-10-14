"""Model uzlaştırıcısı (H18 adım 4, ADR-057): portal-api fiyatı okur; uzlaştırma kaydı

Revision ID: 0053
Revises: 0052

- `model_prices`: `hisar_app`'e yalnızca SELECT (TL kararı "a"). Uzlaştırıcı (portal-api zamanlanmış işi) eksik
  modeli güncel fiyatla kurar. Yazma yalnızca `hisar_ops`'ta kalır. portal-api ana anahtarla aynı fiyatı LiteLLM'den
  zaten okuyabildiği için yeni bilgi açılmaz.
- `model_reconcile_log` (inference): uzlaştırıcının LiteLLM'de yaptığı her değişiklik, yalnızca eklenir. Kiracısız
  (model listesi platformundur); `hisar_app` ekler ve okur, `hisar_ops` ve `hisar_ro` okur.
"""
from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON model_prices TO hisar_app")
    op.execute("""
    CREATE TABLE model_reconcile_log (
      id          bigserial PRIMARY KEY,
      action      text NOT NULL CHECK (action IN ('created', 'updated', 'removed_stale', 'removed_foreign')),
      model       text NOT NULL CHECK (length(model) BETWEEN 1 AND 200),
      model_id    text NOT NULL CHECK (length(model_id) BETWEEN 1 AND 200),
      created_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX model_reconcile_log_created ON model_reconcile_log (created_at DESC)")
    op.execute("REVOKE ALL ON model_reconcile_log FROM hisar_app")
    op.execute("GRANT SELECT, INSERT ON model_reconcile_log TO hisar_app")
    op.execute("GRANT USAGE ON SEQUENCE model_reconcile_log_id_seq TO hisar_app")
    op.execute("GRANT SELECT ON model_reconcile_log TO hisar_ops, hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE model_reconcile_log")
    op.execute("REVOKE SELECT ON model_prices FROM hisar_app")
