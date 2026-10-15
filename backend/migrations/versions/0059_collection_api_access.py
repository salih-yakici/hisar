"""Koleksiyonun genel API erişimi (M2 adım 6, K1 a): müşterinin API anahtarı yalnızca açık koleksiyonları görür

Revision ID: 0059
Revises: 0058

Varsayılan kapalı; owner/admin portalda açar. Anahtarın kullanıcısı / grubu olmadığından API'de erişim grubu olan
parçalar hiç dönmez (grup ACL'si delinmez).
"""
from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE collections ADD COLUMN api_access boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE collections DROP COLUMN api_access")
