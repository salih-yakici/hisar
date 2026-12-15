"""platform: operatör işlemi için denetim kaydı fonksiyonu `audit_append_ops` (TEL adım 2a, ADR-106 eki)

`audit_log` platformundur (§2, B1); kiracılar arası operatör yazması (voice'un numara fonksiyonları, göç 0119) kurumun
denetim kaydını bu fonksiyonla yazar. Biçim `PgAuditLog.append` ve 0018 `set_tenant_billing` ile aynı: `actor_type
'system'`, kişi `detail.by`'da.
- Eylem kümesi gövdede sabit; yalnızca platform göçü (`CREATE OR REPLACE`) genişletir.
- Kurum `tenant_directory`'de yoksa `P0002`; bağlamı işlem yerel kurar, önceki değeri geri yükler; hata yutulmaz.
- EXECUTE hiçbir role verilmez: yalnızca sahip (`hisar_owner`, süper kullanıcı değil, BYPASSRLS yok) çalıştırır, yani
  yalnızca göçle kurulmuş SECURITY DEFINER fonksiyonların içinden. FORCE RLS `WITH CHECK` yalnızca o kuruma yazdırır.

Revision ID: 0117
Revises: 0116
"""
from alembic import op

revision = "0117"
down_revision = "0116"
branch_labels = None
depends_on = None

_SIGNATURE = "audit_append_ops(uuid, text, text, uuid, text)"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION audit_append_ops(p_tenant uuid, p_action text, p_resource text, p_ref uuid, p_by text)
    RETURNS void
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      IF p_action IS NULL
         OR NOT p_action = ANY(ARRAY['voice.phone_assigned', 'voice.phone_reassigned', 'voice.phone_disabled']) THEN
        RAISE EXCEPTION 'izin verilmeyen denetim eylemi' USING ERRCODE = '22023';
      END IF;
      IF p_resource IS NULL OR length(p_resource) NOT BETWEEN 1 AND 64 THEN
        RAISE EXCEPTION 'kaynak boş ya da 64 karakterden uzun' USING ERRCODE = '22023';
      END IF;
      IF p_by IS NULL OR length(btrim(p_by)) = 0 OR length(p_by) > 200 THEN
        RAISE EXCEPTION 'işlemi yapan boş ya da 200 karakterden uzun' USING ERRCODE = '22023';
      END IF;
      IF NOT EXISTS (SELECT 1 FROM tenant_directory d WHERE d.tenant_id = p_tenant) THEN
        RAISE EXCEPTION 'kurum yok' USING ERRCODE = 'P0002';
      END IF;
      PERFORM set_config('app.tenant_id', p_tenant::text, true);
      INSERT INTO audit_log (tenant_id, actor_type, action, resource, detail)
      VALUES (p_tenant, 'system', p_action, p_resource, jsonb_build_object('by', p_by, 'ref', p_ref));
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute(f"ALTER FUNCTION {_SIGNATURE} OWNER TO hisar_owner")
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION {_SIGNATURE}")
