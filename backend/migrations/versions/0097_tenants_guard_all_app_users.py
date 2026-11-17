"""tenants koruması bütün uygulama kullanıcılarına (SG F1.6 gerilemesi)

Revision ID: 0097
Revises: 0096

Göç 0016'nın tetikleyicisi yalnızca `current_user = 'hisar_app'` iken çalışıyordu. SG F1.6'dan beri servisler
kasanın geçici kullanıcılarıyla (`v-approle-…`, modül rolleri) bağlanıyor; koruma onlarda devre dışı kalmıştı.
Koşul tersine döner: yalnızca tablo sahibi (`hisar_owner`: göçler, bakım, SECURITY DEFINER işlevleri) ve süper
kullanıcı muaf; diğer HERKES korumaya tabi. Yeni bir bağlanma biçimi korumayı sessizce atlayamaz.
"""
from alembic import op

revision = "0097"
down_revision = "0096"
branch_labels = None
depends_on = None

_BODY = """
CREATE OR REPLACE FUNCTION tenants_app_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF {exempt} THEN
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
    op.execute(_BODY.replace("{exempt}", "current_user = 'hisar_owner' OR "
                                         "(SELECT rolsuper FROM pg_roles WHERE rolname = current_user)"))


def downgrade() -> None:
    op.execute(_BODY.replace("{exempt}", "current_user <> 'hisar_app'"))
