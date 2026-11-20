"""evaluation tablolarına kurum FK'sı (ANAYASA çok kiracılık: kurum silinince satırı kalmaz)

Revision ID: 0103
Revises: 0102

`eval_cases`, `eval_runs`, `assistant_mock_tools` kurumdan yalnızca `assistants` FK'sı üzerinden siliniyordu; 0054
modül sınırı için o FK'yı kaldırınca (asistan silme olayla yayılır) doğrudan `tenants` FK'sı hiç olmadığı ortaya
çıktı: kurum silinince satırlar yetim kalıyordu (2026-11-20 temizliğinde 9 satır). Önce yetimler silinir, sonra
`tenant_id → tenants(id) ON DELETE CASCADE` (evaluation'ın 0054'te açtığı tablolarla aynı). `eval_results`
`eval_runs` üzerinden kaskatlanır.
"""
from alembic import op

revision = "0103"
down_revision = "0102"
branch_labels = None
depends_on = None

_TABLES = ("eval_cases", "eval_runs", "assistant_mock_tools")


def upgrade() -> None:
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")       # yetim temizliği bütün kurumlarda
        op.execute(f"DELETE FROM {table} t WHERE NOT EXISTS (SELECT 1 FROM tenants WHERE id = t.tenant_id)")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {table}_tenant_fkey "
                   "FOREIGN KEY (tenant_id) REFERENCES tenants (id) ON DELETE CASCADE")


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_tenant_fkey")
