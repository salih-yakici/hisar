"""Ses kütüphanesi (SES S4a, ADR-088 eki): kurum sesleri (klon) ve ses sahibinin rızası

Revision ID: 0086
Revises: 0085

voice_profiles: kurumun klon sesi. Durum: draft → consent_pending → approval_pending → approved ⇄ suspended →
  revoked. Onaylayan isteyenden farklı (dört göz; uygulamada). `engine_voice` modelin ses kayıt defterindeki anlamsız
  ad (vLLM-Omni), `sample_key` kurumun nesne deposundaki örnek kayıt (geri çekmede silinir). `allowed_keys` boşsa
  kurumun bütün API anahtarları; doluysa yalnızca bu anahtar adları (portal üyeleri her zaman).
voice_consents: ses sahibine giden tek kullanımlık bağlantı ve rıza kanıtı (üst veri): bağlantı sırrının özeti, rıza
  metni sürümü, doğrulama cümlesi ve STT puanı, deneme sayısı, kabul / ret zamanı. Ses içeriği tabloda değil.
RLS + FORCE, hisar_ro kapalı (ses sahibinin adı kişisel veri).
"""
from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE voice_profiles (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      name            text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
      description     text NOT NULL DEFAULT '' CHECK (length(description) <= 200),
      owner_name      text NOT NULL CHECK (length(owner_name) BETWEEN 1 AND 80),
      status          text NOT NULL DEFAULT 'draft' CHECK (status IN
                        ('draft', 'consent_pending', 'approval_pending', 'approved', 'suspended', 'revoked')),
      allowed_keys    text[] NOT NULL DEFAULT '{}',
      engine_voice    text UNIQUE,
      sample_key      text,
      sample_seconds  real,
      requested_by    text NOT NULL,
      approved_by     text,
      revoked_by      text,
      created_at      timestamptz NOT NULL DEFAULT now(),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      approved_at     timestamptz,
      revoked_at      timestamptz,
      PRIMARY KEY (tenant_id, id),
      CHECK (status NOT IN ('approval_pending', 'approved', 'suspended') OR engine_voice IS NOT NULL)
    )""")
    op.execute("CREATE UNIQUE INDEX voice_profiles_name ON voice_profiles (tenant_id, lower(name))")
    op.execute("""
    CREATE TABLE voice_consents (
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      voice_id         uuid NOT NULL,
      secret_hash      bytea NOT NULL,
      status           text NOT NULL DEFAULT 'pending' CHECK (status IN
                         ('pending', 'verified', 'accepted', 'declined', 'expired')),
      consent_version  text NOT NULL,
      phrase           text NOT NULL,
      score            real,
      attempts         integer NOT NULL DEFAULT 0,
      evidence_key     text,
      created_by       text NOT NULL,
      created_at       timestamptz NOT NULL DEFAULT now(),
      expires_at       timestamptz NOT NULL,
      verified_at      timestamptz,
      decided_at       timestamptz,
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, voice_id) REFERENCES voice_profiles (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX voice_consents_voice ON voice_consents (tenant_id, voice_id, created_at DESC)")
    for table in ("voice_profiles", "voice_consents"):
        op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_consents")
    op.execute("DROP TABLE voice_profiles")
