"""Genel onay sözleşmesi: dört göz bayrakları platforma (HS adım 2, ADR-060)

Revision ID: 0047
Revises: 0046

tenant_approval_rules (platform): kurumun açtığı dört göz bayrakları — publish (asistan yayını / üretime alma), write
  (onaylı yazmayı açma / genişletme), skills (kurum skill'i yayını), rules (kurum araç kuralları). Studio'nun
  `tenant_publish_rules` tablosundaki `four_eyes_*` sütunlarından kopyalanır. Eski sütunlar §7.9 gereği bir sonraki
  aşamanın göçünde silinir (ANAYASA §15 geçiş kaydı); kod bu göçten sonra yalnızca yeni tabloyu okur ve yazar.
RLS + FORCE, hisar_ro kapalı. `change_requests` tablosunun sahibi de platform olur (ANAYASA §2); tablo değişmez.
"""
from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_COPY_UP = """INSERT INTO tenant_approval_rules (tenant_id, publish, write, skills, rules, changed_by, changed_at)
        SELECT tenant_id, four_eyes_publish, four_eyes_write, four_eyes_skills, four_eyes_rules, changed_by, changed_at
          FROM tenant_publish_rules
         WHERE tenant_id = t AND (four_eyes_publish OR four_eyes_write OR four_eyes_skills OR four_eyes_rules);"""
_COPY_DOWN = """UPDATE tenant_publish_rules p SET four_eyes_publish = a.publish, four_eyes_write = a.write,
               four_eyes_skills = a.skills, four_eyes_rules = a.rules
          FROM tenant_approval_rules a WHERE a.tenant_id = p.tenant_id AND p.tenant_id = t;"""


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_approval_rules (
      tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      publish     boolean NOT NULL DEFAULT false,
      write       boolean NOT NULL DEFAULT false,
      skills      boolean NOT NULL DEFAULT false,
      rules       boolean NOT NULL DEFAULT false,
      changed_by  text,
      changed_at  timestamptz
    )""")
    op.execute("REVOKE ALL ON tenant_approval_rules FROM hisar_ro")
    op.execute("ALTER TABLE tenant_approval_rules ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_approval_rules FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_approval_rules_tenant ON tenant_approval_rules
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    # Göç rolü RLS'i aşmaz (FORCE): kopya kiracı kiracı, kendi bağlamında (0017/0018 deseni)
    op.execute(f"""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        {_COPY_UP}
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")


def downgrade() -> None:
    op.execute(f"""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        {_COPY_DOWN}
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")
    op.execute("DROP TABLE tenant_approval_rules")
