"""MCP bağlantı bağlamı (ADR-040 eki)

Revision ID: 0033
Revises: 0032

mcp_connections.context: kurumun bağlantı için yazdığı kısa bilgi (ör. Atlassian site adresi, varsayılan proje).
  Bu bağlantıyı kullanan her asistanın talimatına eklenir; site / proje gibi değerler asistan talimatına yazılmaz.
"""
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_connections ADD COLUMN context text CHECK (length(context) <= 1000)")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_connections DROP COLUMN context")
