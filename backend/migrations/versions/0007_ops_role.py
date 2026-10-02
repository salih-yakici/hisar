"""Operatör aracı rolü yetkisi (security 2. tur Ö3)

Revision ID: 0007
Revises: 0006

hisar_ops yalnızca tenant_directory okur. Rol 02-service-roles.sh ile oluşturulur
(hisar_owner rol oluşturamaz); bu göç yalnızca yetki verir.
"""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA public TO hisar_ops")
    op.execute("GRANT SELECT ON tenant_directory TO hisar_ops")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON tenant_directory FROM hisar_ops")
    op.execute("REVOKE USAGE ON SCHEMA public FROM hisar_ops")
