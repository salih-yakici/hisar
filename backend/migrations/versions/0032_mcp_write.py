"""Onaylı yazma araçları (ADR-040)

Revision ID: 0032
Revises: 0031

mcp_connections.write_tools: kurumun "onaylı yazma" için açtığı araçlar (salt okunur olmayan, yıkıcı olmayan).
  Asistan bunları yalnızca portal sohbetinde, kullanıcı onayından sonra çalıştırır.
mcp_pending_actions: onay bekleyen yazma işlemi. Argümanlar yalnızca karar verilene kadar tutulur (sonra NULL);
  durum ve zaman denetim için kalır; hisar_ro okuyamaz. Bağlantı silinirse satır kalır ama çalıştırılamaz
  (bağlantı yeniden aranır).
conversation_messages.action: cevabın onay kartı (öneri) ya da uyguladığı karar.
"""
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""ALTER TABLE mcp_connections ADD COLUMN write_tools text[] NOT NULL DEFAULT '{}'
                  CHECK (cardinality(write_tools) <= 20)""")
    op.execute("""
    CREATE TABLE mcp_pending_actions (
      id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      user_subject     text NOT NULL CHECK (length(user_subject) BETWEEN 1 AND 200),
      assistant_slug   text NOT NULL,
      connection_slug  text NOT NULL,
      tool             text NOT NULL,
      arguments        jsonb,
      status           text NOT NULL DEFAULT 'pending'
                       CHECK (status IN ('pending', 'approved', 'rejected', 'failed')),
      created_at       timestamptz NOT NULL DEFAULT now(),
      expires_at       timestamptz NOT NULL,
      decided_at       timestamptz
    )""")
    # Konuşma geçmişinde onay kartı: {"pending": {...}} ya da {"decision": {"id", "status"}} (yeniden açınca görünür)
    op.execute("ALTER TABLE conversation_messages ADD COLUMN action jsonb")
    op.execute("CREATE INDEX mcp_pending_actions_user ON mcp_pending_actions (tenant_id, user_subject, status)")
    op.execute("REVOKE ALL ON mcp_pending_actions FROM hisar_ro")     # argümanlar müşteri verisi (ANAYASA §7.7)
    op.execute("ALTER TABLE mcp_pending_actions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mcp_pending_actions FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY mcp_pending_actions_tenant ON mcp_pending_actions
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE mcp_pending_actions")
    op.execute("ALTER TABLE conversation_messages DROP COLUMN action")
    op.execute("ALTER TABLE mcp_connections DROP COLUMN write_tools")
