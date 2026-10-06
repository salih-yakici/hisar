"""hisar_app'in tenants yetkisi daraltılır (1. tur Ö4)

Revision ID: 0016
Revises: 0015

Varsayılan yetkiyle hisar_app kendi kurum satırını tamamen değiştirebiliyor ve silebiliyordu: bir SQL enjeksiyonu
ya da hatalı kod `status = 'active'` yazarak onaysız kurumu açabilir, `litellm_team_id`'yi başka takıma
çevirebilir, satırı silerek kurumun bütün verisini (ON DELETE CASCADE) düşürebilirdi. Uygulamanın gerçek yazmaları:
- kayıt: INSERT (id, name, slug, requested_by, requester_email) — durum hep pending_approval;
- operatör akışı: durum geçişi, kurulumda idp_org_id + litellm_team_id, retten sonra kısa adın bırakılması.

Yetki sütun düzeyine iner, DELETE kalkar; tetikleyici geçişleri provisioning_service ile aynı tabloya bağlar.
Tetikleyici yalnızca hisar_app için çalışır (göçler, bakım ve testler sahip rolüyle yazar).
"""
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

_GUARD = """
CREATE FUNCTION tenants_app_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF current_user <> 'hisar_app' THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.status <> 'pending_approval' OR NEW.idp_org_id IS NOT NULL OR NEW.litellm_team_id IS NOT NULL THEN
      RAISE EXCEPTION 'tenants: yeni kurum yalnızca pending_approval olarak açılır' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.status IS DISTINCT FROM OLD.status AND (OLD.status, NEW.status) NOT IN (
      ('pending_approval', 'provisioning'), ('pending_approval', 'rejected'), ('provisioning', 'active'),
      ('active', 'suspended'), ('suspended', 'active')) THEN
    RAISE EXCEPTION 'tenants: geçersiz durum geçişi % → %', OLD.status, NEW.status USING ERRCODE = '42501';
  END IF;
  IF (NEW.idp_org_id IS DISTINCT FROM OLD.idp_org_id OR NEW.litellm_team_id IS DISTINCT FROM OLD.litellm_team_id)
      AND OLD.status <> 'provisioning' THEN
    RAISE EXCEPTION 'tenants: kimlik/takım bağı yalnızca kurulumda yazılır' USING ERRCODE = '42501';
  END IF;
  IF NEW.slug IS DISTINCT FROM OLD.slug AND NOT (OLD.status = 'rejected' AND NEW.slug LIKE '%~reddedildi~%') THEN
    RAISE EXCEPTION 'tenants: kısa ad yalnızca retten sonra bırakılır' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$
"""


def upgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE, DELETE ON tenants FROM hisar_app")
    op.execute("GRANT INSERT (id, name, slug, requested_by, requester_email) ON tenants TO hisar_app")
    op.execute("GRANT UPDATE (status, idp_org_id, litellm_team_id, slug) ON tenants TO hisar_app")
    op.execute(_GUARD)
    op.execute("""CREATE TRIGGER tenants_app_guard BEFORE INSERT OR UPDATE ON tenants
                  FOR EACH ROW EXECUTE FUNCTION tenants_app_guard()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER tenants_app_guard ON tenants")
    op.execute("DROP FUNCTION tenants_app_guard()")
    op.execute("REVOKE INSERT, UPDATE ON tenants FROM hisar_app")
    op.execute("GRANT INSERT, UPDATE, DELETE ON tenants TO hisar_app")
