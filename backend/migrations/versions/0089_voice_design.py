"""Ses tasarlama (SES, TL 2026-11-09): tasarlanmış kurum sesi ve kısa ömürlü adaylar

Revision ID: 0089
Revises: 0088

voice_profiles.kind: clone (rızalı kişi sesi, S4a) · designed (modelin ürettiği yapay ses; rıza adımı yok, dört göz
  onayı aynen). voice_profiles.gender: kadin · erkek (tasarlanmış seste kullanıcının seçtiği tını).
voice_design_candidates: "Aday üret" ile üretilen sesler; örnek kurumun `voice` kovasında (`<kurum>/design/<aday>.wav`),
  1 saat sonra silinir (seçilen aday sesin örneği olur). Saatlik sınır `voice_design_candidates_per_hour` bu tablodan.
RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE voice_profiles ADD COLUMN kind text NOT NULL DEFAULT 'clone' "
               "CHECK (kind IN ('clone', 'designed'))")
    op.execute("ALTER TABLE voice_profiles ADD COLUMN gender text CHECK (gender IN ('kadin', 'erkek'))")
    op.execute("""
    CREATE TABLE voice_design_candidates (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL,
      sample_key  text NOT NULL,
      seconds     real NOT NULL,
      created_by  text NOT NULL,
      created_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX voice_design_candidates_recent ON voice_design_candidates (tenant_id, created_at)")
    op.execute("REVOKE ALL ON voice_design_candidates FROM hisar_ro")
    op.execute("ALTER TABLE voice_design_candidates ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_design_candidates FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_design_candidates_tenant ON voice_design_candidates
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_design_candidates")
    op.execute("ALTER TABLE voice_profiles DROP COLUMN gender")
    op.execute("ALTER TABLE voice_profiles DROP COLUMN kind")
