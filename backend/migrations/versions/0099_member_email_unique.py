"""Kişi tek kurumda: e-posta kurumlar arası tekil (YT1, ADR-015 madde 4, ADR-092)

Revision ID: 0099
Revises: 0098

Kurum başına realm'de aynı kişinin her kurumda ayrı Keycloak hesabı (`sub`) olur; `tenant_members` birincil anahtarı
(`idp_subject`) artık kişiyi tek kuruma bağlamaz. Girişte kurum e-postadan bulunduğu için (0098) e-posta tek kurumu
göstermeli: `email_lower` tekil. İhlal `user_in_other_tenant` olarak döner (pg_users).
"""
from alembic import op

revision = "0099"
down_revision = "0098"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP INDEX tenant_members_email")
    op.execute("CREATE UNIQUE INDEX tenant_members_email_key ON tenant_members (email_lower)")


def downgrade() -> None:
    op.execute("DROP INDEX tenant_members_email_key")
    op.execute("CREATE INDEX tenant_members_email ON tenant_members (email_lower)")
