"""Seslendirme kaydı (SES S4b, ADR-088 eki): her izli seslendirmenin üst verisi

Revision ID: 0087
Revises: 0086

voice_syntheses: kim (API anahtarının adı ya da portal kullanıcısı), hangi ses (hazır sesin kimliği ya da kurum
  sesinin UUID'si; ad o anki hâliyle — ses silinse de geçmiş okunur), kanal (api · studio · preview), karakter
  sayısı, sesin süresi ve zamanı. Metin ve ses tutulmaz. "Bu ses bizde mi üretildi?" sorusunda süresi yakın kayıtlar
  ve kütüphanede sesin kullanım geçmişi buradan; saklama `voice_synthesis_retention_days` (ingest-worker siler).
RLS + FORCE, hisar_ro kapalı (çağıran kişi kimliği).
"""
from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE voice_syntheses (
      tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id           uuid NOT NULL DEFAULT gen_random_uuid(),
      voice        text NOT NULL,
      voice_id     uuid,
      voice_name   text NOT NULL,
      channel      text NOT NULL CHECK (channel IN ('api', 'studio', 'preview')),
      actor        text NOT NULL,
      chars        integer NOT NULL CHECK (chars >= 0),
      duration_ms  integer NOT NULL CHECK (duration_ms >= 0),
      created_at   timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX voice_syntheses_recent ON voice_syntheses (tenant_id, created_at DESC)")
    op.execute("CREATE INDEX voice_syntheses_voice ON voice_syntheses (tenant_id, voice_id, created_at DESC) "
               "WHERE voice_id IS NOT NULL")
    op.execute("REVOKE ALL ON voice_syntheses FROM hisar_ro")
    op.execute("ALTER TABLE voice_syntheses ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_syntheses FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_syntheses_tenant ON voice_syntheses
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_syntheses")
