"""Keycloak organizasyon bağı kalkar (YT1 §6, ADR-092; ANAYASA §15.29: eski yolun kaldırılması)

Revision ID: 0102
Revises: 0101

Bütün kurumlar kurum realm'inde (`t-<kısa ad>`); başvuru realm'indeki organizasyon yolu koddan çıktı. Kurumun
Keycloak bağı kısa addan türer (realm), ayrı kimlik tutulmaz:
- `tenants.idp_org_id` ve dizindeki kopyası (`tenant_directory.idp_org_id`) düşer;
- dizin eşitleme tetikleyicisi (0006) ve tenants koruması (0097) sütunsuz yeniden yazılır;
- `hisar_app`'in sütun düzeyi UPDATE yetkisi (0016) sütunla birlikte gider.
Geri alma sütunları (boş) ve işlevlerin önceki hâlini getirir.
"""
from alembic import op

revision = "0102"
down_revision = "0101"
branch_labels = None
depends_on = None

_SYNC = """
CREATE OR REPLACE FUNCTION tenant_directory_sync() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  INSERT INTO tenant_directory (tenant_id, slug, status, {org_col}requested_by, created_at,
                                name, requester_email_domain)
  VALUES (NEW.id, NEW.slug, NEW.status, {org_new}NEW.requested_by, NEW.created_at,
          NEW.name, lower(split_part(NEW.requester_email, '@', 2)))
  ON CONFLICT (tenant_id) DO UPDATE
    SET slug = EXCLUDED.slug, status = EXCLUDED.status, {org_set}
        requested_by = EXCLUDED.requested_by, name = EXCLUDED.name,
        requester_email_domain = EXCLUDED.requester_email_domain;
  RETURN NULL;
END $$
"""

_GUARD = """
CREATE OR REPLACE FUNCTION tenants_app_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF current_user = 'hisar_owner' OR (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.status <> 'pending_approval' OR {org_insert}NEW.litellm_team_id IS NOT NULL THEN
      RAISE EXCEPTION 'tenants: yeni kurum yalnızca pending_approval olarak açılır' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.status IS DISTINCT FROM OLD.status AND (OLD.status, NEW.status) NOT IN (
      ('pending_approval', 'provisioning'), ('pending_approval', 'rejected'), ('provisioning', 'active'),
      ('active', 'suspended'), ('suspended', 'active')) THEN
    RAISE EXCEPTION 'tenants: geçersiz durum geçişi % → %', OLD.status, NEW.status USING ERRCODE = '42501';
  END IF;
  IF ({org_update}NEW.litellm_team_id IS DISTINCT FROM OLD.litellm_team_id)
      AND OLD.status <> 'provisioning' THEN
    RAISE EXCEPTION 'tenants: {bond} yalnızca kurulumda yazılır' USING ERRCODE = '42501';
  END IF;
  IF NEW.slug IS DISTINCT FROM OLD.slug AND NOT (OLD.status = 'rejected' AND NEW.slug LIKE '%~reddedildi~%') THEN
    RAISE EXCEPTION 'tenants: kısa ad yalnızca retten sonra bırakılır' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$
"""


def _sync(with_org: bool) -> str:  # noqa: FBT001 DZ2 taban (ADR-094)
    return _SYNC.format(org_col="idp_org_id, " if with_org else "",
                        org_new="NEW.idp_org_id, " if with_org else "",
                        org_set="idp_org_id = EXCLUDED.idp_org_id," if with_org else "")


def _guard(with_org: bool) -> str:  # noqa: FBT001 DZ2 taban (ADR-094)
    return _GUARD.format(org_insert="NEW.idp_org_id IS NOT NULL OR " if with_org else "",
                         org_update="NEW.idp_org_id IS DISTINCT FROM OLD.idp_org_id OR " if with_org else "",
                         bond="kimlik/takım bağı" if with_org else "takım bağı")


def upgrade() -> None:
    op.execute(_sync(with_org=False))
    op.execute(_guard(with_org=False))
    op.execute("ALTER TABLE tenant_directory DROP COLUMN idp_org_id")
    op.execute("ALTER TABLE tenants DROP COLUMN idp_org_id")      # sütun yetkisi (0016) sütunla gider


def downgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN idp_org_id text UNIQUE")
    op.execute("ALTER TABLE tenant_directory ADD COLUMN idp_org_id text UNIQUE")
    op.execute("GRANT UPDATE (idp_org_id) ON tenants TO hisar_app")
    op.execute(_guard(with_org=True))
    op.execute(_sync(with_org=True))
