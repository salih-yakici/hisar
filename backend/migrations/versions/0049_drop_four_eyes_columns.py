"""HS kalıntısı: tenant_publish_rules.four_eyes_* sütunları silinir (AP adım 0, ANAYASA §15.21, §7.9)

Revision ID: 0049
Revises: 0048

Bayraklar 0047'de platformun `tenant_approval_rules` tablosuna kopyalandı; kod o göçten beri yalnızca yeni tabloyu
okur ve yazar (ekle → dağıt → kaldır). Geri dönüşte sütunlar geri gelir ve değerler yeni tablodan kopyalanır.
"""
from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

_FLAGS = ("four_eyes_publish", "four_eyes_write", "four_eyes_skills", "four_eyes_rules")


def upgrade() -> None:
    for flag in _FLAGS:
        op.execute(f"ALTER TABLE tenant_publish_rules DROP COLUMN {flag}")


def downgrade() -> None:
    for flag in _FLAGS:
        op.execute(f"ALTER TABLE tenant_publish_rules ADD COLUMN {flag} boolean NOT NULL DEFAULT false")
    # Göç rolü RLS'i aşmaz (FORCE): kopya kiracı kiracı, kendi bağlamında (0047 deseni)
    op.execute("""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        UPDATE tenant_publish_rules p SET four_eyes_publish = a.publish, four_eyes_write = a.write,
               four_eyes_skills = a.skills, four_eyes_rules = a.rules
          FROM tenant_approval_rules a WHERE a.tenant_id = p.tenant_id AND p.tenant_id = t;
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")
