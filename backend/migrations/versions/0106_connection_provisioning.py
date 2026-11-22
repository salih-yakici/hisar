"""Bağlantı açma saga'sı (DZ3 A3, ANAYASA §5 Saga / Idempotency): `mcp_connections` açılış durumu ve şifreli sır

Revision ID: 0106
Revises: 0105

Bağlantı (MCP ve REST API; API bağlantısı da bir `mcp_connections` satırıdır) önce veritabanına yazılır, LiteLLM
sunucusunu DBOS iş akışı kurar (`connections.provision`). İş akışı girdisi yalnızca kiracı + bağlantı kimliğidir; kurum
kimlikli MCP bağlantısının sırrı bu yüzden satırda şifreli durur (`Crypto` portu, `api-secrets` transit; bağlam
`mcp:<bağlantı>`) ve açılış bitince (hazır ya da başarısız) silinir.
- provision_status: provisioning → ready | failed. Var olan kayıtlar `ready` (sütun varsayılanı; geriye uyumlu).
  Onay durumu (`status`: pending / approved / rejected) ayrı sütun, anlamı aynen.
- auth: kurum kimlikli sunucunun kimlik türü (LiteLLM'e yazılırken gerekir; eski kayıtlarda boş).
- secret_enc: yalnızca açılış süresince dolu.
Yalnızca sütun ekler; RLS politikası aynen (satır süzgeci tenant_id).
"""
from alembic import op

revision = "0106"
down_revision = "0105"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE mcp_connections
          ADD COLUMN provision_status text NOT NULL DEFAULT 'ready'
              CHECK (provision_status IN ('provisioning', 'ready', 'failed')),
          ADD COLUMN auth text CHECK (auth IN ('none', 'bearer', 'api_key', 'basic')),
          ADD COLUMN secret_enc text CHECK (length(secret_enc) <= 8000)""")


def downgrade() -> None:
    op.execute("ALTER TABLE mcp_connections DROP COLUMN secret_enc, DROP COLUMN auth, DROP COLUMN provision_status")
