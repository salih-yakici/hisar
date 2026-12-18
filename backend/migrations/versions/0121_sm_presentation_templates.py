"""docgen: kurum sunum şablonları `presentation_templates` (SM, ADR-108)

Kurumun yönetici panelden yüklediği .pptx / .potx şablonu (docgen-service doğrulayıp .pptx olarak saklar) ve isteğe
bağlı logosu. Satırda dosya değil, nesne deposundaki anahtar ve doğrulanan baytların özeti (`sha256`, `size`) durur;
`inventory` yerleşim rolleri, yer tutucu kutuları, tema renk ve yazı tipi adlarıdır (metin içeriği yok).

- Kimlik sunucuda önce ayrılır (varsayılan yok); nesne anahtarı `docgen/<tenant_id>/<id>` CHECK'le bağlı, logo
  `docgen/<tenant_id>/<uuid>` (security koşul 4: anahtar başka kurumun önekine yazılamaz).
- Kurum başına tek varsayılan: `UNIQUE (tenant_id) WHERE is_default`. Varsayılan yoksa Hisar şablonu kullanılır.
- RLS + FORCE (USING ve WITH CHECK); hisar_ro kapalı (kurum içeriği). hisar_app SELECT, INSERT, DELETE ve yalnızca
  değişebilen sütunlarda UPDATE (ad, varsayılan, logo, zaman): doğrulanmış nesnenin anahtarı, özeti ve envanteri
  sonradan değişmez (security koşul 3).
- Kurum silinince satırlar gider (CASCADE); nesnelerin silme sırası docs/02 › Kurum sunum şablonları.

Revision ID: 0121
Revises: 0120
"""
from alembic import op

revision = "0121"
down_revision = "0120"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE presentation_templates (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL,
      name        text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 120),
      is_default  boolean NOT NULL DEFAULT false,
      object_key  text NOT NULL,
      logo_key    text,
      inventory   jsonb NOT NULL CHECK (jsonb_typeof(inventory) = 'object'),
      size        bigint NOT NULL CHECK (size > 0),
      sha256      text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{{64}}$'),
      created_by  uuid,
      created_at  timestamptz NOT NULL DEFAULT now(),
      updated_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      CONSTRAINT presentation_templates_object_key
        CHECK (object_key = 'docgen/' || tenant_id::text || '/' || id::text),
      CONSTRAINT presentation_templates_logo_key
        CHECK (logo_key ~ ('^docgen/' || tenant_id::text || '/{_UUID}$') AND logo_key <> object_key)
    )""")
    op.execute("CREATE UNIQUE INDEX presentation_templates_default ON presentation_templates (tenant_id) "
               "WHERE is_default")
    op.execute("ALTER TABLE presentation_templates ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE presentation_templates FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY presentation_templates_tenant ON presentation_templates
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON presentation_templates FROM hisar_ro")
    op.execute("REVOKE ALL ON presentation_templates FROM hisar_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON presentation_templates TO hisar_app")
    op.execute("GRANT UPDATE (name, is_default, logo_key, updated_at) ON presentation_templates TO hisar_app")


def downgrade() -> None:
    op.execute("DROP TABLE presentation_templates")
