"""connections: bağlantı ve REST ucu sağlığı, bırakılan uç adları (ARC)

- `mcp_connections`, `api_operations`: son denetimin ya da kullanımın sonucu — durum, kısa neden kodu, süre, zaman.
  `api_operations.health_source`: sonuç denetimden mi (`check`), gerçek kullanımdan mı (`use`). Ham yanıt ve hata metni
  saklanmaz; neden yalnızca kod (CHECK). REST bağlantısının kendi durumu saklanmaz, uçlarından türetilir.
- `api_connections.retired_names`: bırakılan ve silinen uç adları; o bağlantıda bir daha verilmez (bir ad, bir anlam;
  ADR-051 eki).

Var olan satırlar `unknown` ve boş listeyle kalır; RLS ve yetkiler tablolardan gelir. Yalnızca sütun ekler (geriye
uyumlu). Geri alma sütunları düşürür: bırakılmış ad bilgisi kaybolur.

Revision ID: 0132
Revises: 0131
"""
from alembic import op

revision = "0132"
down_revision = "0131"
branch_labels = None
depends_on = None

_HEALTH = """
      ADD COLUMN health text NOT NULL DEFAULT 'unknown'
          CHECK (health IN ('unknown', 'ok', 'slow', 'unreachable', 'auth_failed')),
      ADD COLUMN health_reason text CHECK (health_reason ~ '^[a-z0-9_]{1,60}$'),
      ADD COLUMN health_latency_ms integer CHECK (health_latency_ms >= 0),
      ADD COLUMN health_checked_at timestamptz"""


def upgrade() -> None:
    op.execute(f"ALTER TABLE mcp_connections {_HEALTH}")
    op.execute(f"""ALTER TABLE api_operations {_HEALTH},
      ADD COLUMN health_source text CHECK (health_source IN ('check', 'use'))""")
    op.execute("ALTER TABLE api_connections ADD COLUMN retired_names text[] NOT NULL DEFAULT '{}'")


def downgrade() -> None:
    op.execute("ALTER TABLE api_connections DROP COLUMN retired_names")
    op.execute("ALTER TABLE api_operations DROP COLUMN health_source")
    for table in ("api_operations", "mcp_connections"):
        op.execute(f"""ALTER TABLE {table} DROP COLUMN health_checked_at, DROP COLUMN health_latency_ms,
                       DROP COLUMN health_reason, DROP COLUMN health""")
