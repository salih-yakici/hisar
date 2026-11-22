"""Kurumun saat dilimi (DZ3 A5, ANAYASA §7.15): `tenants.timezone`

Revision ID: 0107
Revises: 0106

IANA adı (ör. Europe/Istanbul); boş = kurulum varsayılanı (`Settings.default_timezone`). Doğrulama uygulamada
(`zoneinfo.available_timezones()`); burada yalnızca uzunluk. Görev zamanlaması, günlük görev kotası, aylık bütçe,
analitik gün / saat ve sesli toplu işin gece penceresi bu dilimle hesaplanır. Var olan kurumlar boş (varsayılanla
bugünkü davranış aynen); RLS politikası aynen. Uygulama yalnızca bu sütunu yazar: `hisar_app`'e sütun düzeyi UPDATE
(0016 düzeni; modül rolleri `make db-module-roles` ile şablondan alır). tenants koruma tetikleyicisi bu sütuna
dokunmaz.
"""
from alembic import op

revision = "0107"
down_revision = "0106"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN timezone text CHECK (length(timezone) BETWEEN 1 AND 64)")
    op.execute("GRANT UPDATE (timezone) ON tenants TO hisar_app")


def downgrade() -> None:
    op.execute("ALTER TABLE tenants DROP COLUMN timezone")      # sütun yetkisi sütunla gider
