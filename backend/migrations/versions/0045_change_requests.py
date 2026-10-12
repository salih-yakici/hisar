"""Dört göz: değişiklik istekleri (ADR-052)

Revision ID: 0045
Revises: 0044

tenant_publish_rules: kurumun açtığı dört göz bayrakları — four_eyes_publish (asistan yayını / üretime alma),
  four_eyes_write (onaylı yazmayı açma: bağlantıya yazma aracı eklemek, yazma iznini genişleten yayın),
  four_eyes_skills (kurum skill'i yayını), four_eyes_rules (kurum araç kuralları).
change_requests: bayrak açıkken işlem uygulanmaz, istek olur. Önerilen değişikliğin dondurulmuş hâli (payload),
  hedefin o anki parmak izi (onayda hedef değiştiyse istek geçersiz), değişiklik özeti (alan: önce → sonra), isteyen,
  not, durum (pending | approved | rejected | stale | withdrawn | expired), karar veren ve gerekçe. Onaylayan
  isteyenden farklı olmalı (uygulama + CHECK). RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    for flag in ("four_eyes_publish", "four_eyes_write", "four_eyes_skills", "four_eyes_rules"):
        op.execute(f"ALTER TABLE tenant_publish_rules ADD COLUMN {flag} boolean NOT NULL DEFAULT false")
    op.execute("""
    CREATE TABLE change_requests (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      kind            text NOT NULL CHECK (kind IN ('assistant_publish', 'assistant_promote', 'mcp_write_tools',
                                                    'skill_publish', 'tool_rules', 'publish_rules')),
      target          text NOT NULL CHECK (length(target) BETWEEN 1 AND 120),
      target_label    text NOT NULL CHECK (length(target_label) BETWEEN 1 AND 200),
      payload         jsonb NOT NULL,
      fingerprint     text NOT NULL,
      summary         jsonb NOT NULL DEFAULT '[]',
      note            text CHECK (length(note) <= 500),
      requested_by    text NOT NULL,
      requester_email text,
      status          text NOT NULL DEFAULT 'pending'
                      CHECK (status IN ('pending', 'approved', 'rejected', 'stale', 'withdrawn', 'expired')),
      decided_by      text,
      decision_note   text CHECK (length(decision_note) <= 500),
      created_at      timestamptz NOT NULL DEFAULT now(),
      decided_at      timestamptz,
      expires_at      timestamptz NOT NULL,
      PRIMARY KEY (tenant_id, id),
      CHECK (decided_by IS NULL OR status <> 'approved' OR decided_by <> requested_by)
    )""")
    op.execute("CREATE INDEX change_requests_open ON change_requests (tenant_id, status, created_at DESC)")
    op.execute("""CREATE UNIQUE INDEX change_requests_one_pending ON change_requests (tenant_id, kind, target)
                  WHERE status = 'pending'""")
    op.execute("REVOKE ALL ON change_requests FROM hisar_ro")
    op.execute("ALTER TABLE change_requests ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE change_requests FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY change_requests_tenant ON change_requests
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE change_requests")
    for flag in ("four_eyes_publish", "four_eyes_write", "four_eyes_skills", "four_eyes_rules"):
        op.execute(f"ALTER TABLE tenant_publish_rules DROP COLUMN {flag}")
