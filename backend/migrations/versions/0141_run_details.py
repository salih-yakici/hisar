"""harness: koşu ayrıntısı `run_details` ve `runs.detail_on` (KAY, ADR-112)

Kurum açarsa portal sohbeti ve görev koşusunun aranan metni, komutu, alanları ve sonuçları, maskelenmiş ve kırpılmış.
Koşu başına tek satır, koşuyla silinir (CASCADE); saklama ve kişi çıkarma ayrıca siler. RLS + FORCE (USING ve WITH
CHECK); `hisar_ro` ve `hisar_ops` kapalı, UPDATE yok. `runs.detail_on`: koşu başlarken kayıt açık mıydı.

Revision ID: 0141
Revises: 0140
"""
from alembic import op

revision = "0141"
down_revision = "0140"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN detail_on boolean NOT NULL DEFAULT false")
    op.execute("""
    CREATE TABLE run_details (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      run_id      uuid PRIMARY KEY,
      steps       jsonb NOT NULL CHECK (jsonb_typeof(steps) = 'array'),
      truncated   boolean NOT NULL DEFAULT false,
      created_at  timestamptz NOT NULL DEFAULT now(),
      FOREIGN KEY (tenant_id, run_id) REFERENCES runs (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX run_details_created ON run_details (tenant_id, created_at)")
    op.execute("ALTER TABLE run_details ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE run_details FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY run_details_tenant ON run_details
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON run_details FROM hisar_app, hisar_ro, hisar_ops")
    op.execute("GRANT SELECT, INSERT, DELETE ON run_details TO hisar_app")


def downgrade() -> None:
    op.execute("DROP TABLE run_details")
    op.execute("ALTER TABLE runs DROP COLUMN detail_on")
