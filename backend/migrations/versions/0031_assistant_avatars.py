"""Asistan avatarı (ADR-039)

Revision ID: 0031
Revises: 0030

assistants.avatar: `preset:<ikon>-<ton>` (40 hazır YZ avatarı) | `upload` (kurumun görseli) | NULL (addan
  türetilen hazır avatar).
assistant_avatars: yüklenen görsel, sunucuda 256×256 WebP'ye yeniden kodlanmış (≤ 64 KB, meta veri yok).
  Asistan silinince CASCADE; RLS + FORCE.
"""
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""ALTER TABLE assistants ADD COLUMN avatar text
                  CHECK (avatar IS NULL OR avatar = 'upload' OR avatar ~ '^preset:[a-z0-9-]{1,40}$')""")
    op.execute("""
    CREATE TABLE assistant_avatars (
      tenant_id     uuid NOT NULL,
      assistant_id  uuid NOT NULL,
      image         bytea NOT NULL CHECK (length(image) BETWEEN 1 AND 65536),
      sha256        text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
      updated_at    timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, assistant_id),
      FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("ALTER TABLE assistant_avatars ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE assistant_avatars FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY assistant_avatars_tenant ON assistant_avatars
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE assistant_avatars")
    op.execute("ALTER TABLE assistants DROP COLUMN avatar")
