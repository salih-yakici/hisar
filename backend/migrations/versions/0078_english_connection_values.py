"""MCP bağlantı değerleri İngilizce (EN adım 3, anayasa §4.2.1)

Revision ID: 0078
Revises: 0077

`hosting`: `kurum-ici` → `on-prem`, `bulut` → `cloud`; katalog kartları `kurum-api` → `org-api`, `veritabani` →
`database`, `kurum-ik-demo` → `org-hr-demo`. Kurum kurum (RLS + FORCE); operatör kuyruğu `mcp_review_queue` tetikleyiciyle yalnızca
ad ve durumu güncellediği için ayrıca çevrilir. Geri dönüşte veri çevrilmez.
"""
import sqlalchemy as sa
from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None

_HOSTING = "CASE hosting WHEN 'kurum-ici' THEN 'on-prem' WHEN 'bulut' THEN 'cloud' ELSE hosting END"
_SLUG = ("CASE catalog_slug WHEN 'kurum-api' THEN 'org-api' WHEN 'veritabani' THEN 'database' "
         "WHEN 'kurum-ik-demo' THEN 'org-hr-demo' ELSE catalog_slug END")


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_connections DROP CONSTRAINT IF EXISTS mcp_connections_hosting_check")
    bind = op.get_bind()
    for (t,) in bind.execute(sa.text("SELECT tenant_id FROM tenant_directory")).all():
        bind.execute(sa.text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(t)})
        bind.execute(sa.text(f"UPDATE mcp_connections SET hosting = {_HOSTING}, catalog_slug = {_SLUG}"))
    bind.execute(sa.text("SELECT set_config('app.tenant_id', '', true)"))
    op.execute(f"UPDATE mcp_review_queue SET hosting = {_HOSTING}, catalog_slug = {_SLUG}")
    op.execute("ALTER TABLE mcp_connections ADD CONSTRAINT mcp_connections_hosting_check "
               "CHECK (hosting IN ('on-prem', 'cloud'))")


def downgrade() -> None:
    """Veri tek yön; kısıt kalkar."""
    op.execute("ALTER TABLE mcp_connections DROP CONSTRAINT IF EXISTS mcp_connections_hosting_check")
