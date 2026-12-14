"""KYR (ADR-104 Ek 6 madde 5): kurumun "Korumayı tamamen kapat" anahtarı

Revision ID: 0116
Revises: 0115

- `guard_floors.protection_off`: kurum düzeyinde korumanın kapalı olduğu (geçitte taban, kişisel veri maskesi, kural ve
  yargıç dahil hiçbir koruma çalışmaz, sayım yapılmaz). Varsayılan `false`: var olan satırlar ve satırı olmayan kurum
  bugünkü gibi korumalı. Taban satırıyla aynı izinle (`platform.guardrails.floor`) yazılır; RLS, FORCE ve yetkiler
  tablo düzeyinde, değişmez. Downgrade sütunu düşürür (kapalı kurum yeniden korumalı olur).
"""
from alembic import op

revision = "0116"
down_revision = "0115"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE guard_floors ADD COLUMN protection_off boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE guard_floors DROP COLUMN protection_off")
