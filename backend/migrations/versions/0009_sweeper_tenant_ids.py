"""Süpürücü için kiracı kimlikleri (1.3, docs/02 › Silme davranışı)

Revision ID: 0009
Revises: 0008

ingest-worker süpürücüsü takılı işleri ve yetim nesneleri kiracı kiracı tarar: her kiracının
dokümanları O kiracının RLS bağlamında okunur (RLS atlanmaz). Bunun için yalnızca kimlik
listesi gerekir; başka hiçbir alan dönmez. Onaylanmış kiracılar (verisi olabilecekler).
"""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION tenant_ids() RETURNS SETOF uuid
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT d.tenant_id FROM tenant_directory d WHERE d.status IN ('active', 'provisioning', 'suspended')
    $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tenant_ids() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_ids() TO hisar_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_ids()")
