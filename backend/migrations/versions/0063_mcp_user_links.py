"""Kullanıcıların bağlı hesapları (ADR-072, KK3): hangi kullanıcı hangi bağlantıya kendi hesabını ne zaman bağladı

Revision ID: 0063
Revises: 0062

mcp_user_links: yalnızca kayıt (kullanıcının kalıcı kimliği, bağlanma zamanı) — belirteç YOK (LiteLLM'de). Yönetici
görünümünde bağlantı başına bağlı kişi sayısı, "kurum genelinde kapat" (bütün kullanıcı belirteçlerini silme; geçidin
bütün kullanıcıları listeleyen ucu yok) ve kullanıcının "Bağlı hesaplarım" ekranı buradan. Bağlantı silinince gider.
RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE mcp_user_links (
      tenant_id      uuid NOT NULL,
      connection_id  uuid NOT NULL REFERENCES mcp_connections (id) ON DELETE CASCADE,
      subject        text NOT NULL CHECK (length(subject) BETWEEN 1 AND 200),
      linked_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, connection_id, subject)
    )""")
    op.execute("CREATE INDEX mcp_user_links_subject ON mcp_user_links (tenant_id, subject)")
    op.execute("REVOKE ALL ON mcp_user_links FROM hisar_ro")
    op.execute("ALTER TABLE mcp_user_links ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mcp_user_links FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY mcp_user_links_tenant ON mcp_user_links
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE mcp_user_links")
