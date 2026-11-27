"""GS (ADR-100): görüşme sonucu — şemanın anlık görüntüsü ve sonuç belgesi

Revision ID: 0114
Revises: 0113

voice_calls'a: `outcome_schema` (görüşme açıldığında asistanın yayın sürümündeki sonuç şeması; yalnızca açıksa) ve
`assistant_version` (o yayın sürümü). Analiz bu anlık görüntüyle çıkarır.

voice_call_outcomes: görüşme başına bir sonuç belgesi — değerler, alan durumları (ok · unanswered · invalid, nedeniyle),
dayanak turlar (JSONB). Yalnızca şeması açık asistanda ve kayıt koşulu tutunca yazılır. Döküm saklama süresinde silinir,
sonuç kendi süresinde (`voice_call_outcome_retention_days`); görüşme silinirse sonuç da gider (CASCADE).
RLS + FORCE, hisar_ro kapalı (metin alanları maskeli de olsa kurum içeriği).

`assistant_version` CHECK'i ADD COLUMN'la birlikte: yeni sütun NULL olduğundan kısıt tabloyu yeniden yazmaz; doğrulama
taraması voice_calls'ın bugünkü boyutunda kısa (büyük tabloda NOT VALID + VALIDATE düşünülür).
"""
from alembic import op

revision = "0114"
down_revision = "0113"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE voice_calls
      ADD COLUMN outcome_schema     jsonb,
      ADD COLUMN assistant_version  integer CHECK (assistant_version >= 1)
    """)
    op.execute("""
    CREATE TABLE voice_call_outcomes (
      tenant_id          uuid NOT NULL,
      call_id            uuid NOT NULL,
      assistant          text NOT NULL,
      assistant_version  integer CHECK (assistant_version >= 1),
      schema_name        text NOT NULL,
      "values"           jsonb NOT NULL,
      statuses           jsonb NOT NULL,
      turns              jsonb NOT NULL,
      created_at         timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, call_id),
      FOREIGN KEY (tenant_id, call_id) REFERENCES voice_calls (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("REVOKE ALL ON voice_call_outcomes FROM hisar_ro")
    op.execute("ALTER TABLE voice_call_outcomes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_call_outcomes FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_call_outcomes_tenant ON voice_call_outcomes
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("CREATE INDEX voice_call_outcomes_assistant ON voice_call_outcomes (tenant_id, assistant, created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE voice_call_outcomes")
    op.execute("ALTER TABLE voice_calls DROP COLUMN outcome_schema, DROP COLUMN assistant_version")
