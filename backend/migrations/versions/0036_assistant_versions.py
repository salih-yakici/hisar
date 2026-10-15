"""Asistan yaşam döngüsü: taslak, sürüm, yayın, yönetişim kuralları (ADR-043)

Revision ID: 0036
Revises: 0035

assistants: taslak olarak kalır (definition + assistant_collections); published_version = etkin yayın,
  draft_changed_at = taslağın son değişikliği.
assistant_versions: yayınlanmış sürümler, DEĞİŞMEZ (UPDATE yasak; DELETE yalnızca asistan / kurum silinince
  zincirleme). skills_snapshot: yayın anındaki skill metinleri (katalog sonra değişse de yayın değişmez); NULL =
  canlı katalog (göçle gelen v1). fingerprint: tanım + koleksiyon sha256'sı.
eval_runs.fingerprint: değerlendirmenin hangi taslakla koştuğu (yayın kuralları).
tenant_publish_rules: kurumun isteğe bağlı yayın kuralları; satır yok = kural yok.
Göç: mevcut her asistan v1 olarak yayınlanmış sayılır — davranış değişmez.
"""
import json

from alembic import op
from sqlalchemy import text

from modules.studio.contract import Definition, fingerprint

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def upgrade() -> None:
    op.execute("ALTER TABLE assistants ADD COLUMN published_version int")
    op.execute("ALTER TABLE assistants ADD COLUMN draft_changed_at timestamptz")
    op.execute("""
    CREATE TABLE assistant_versions (
      tenant_id        uuid NOT NULL,
      assistant_id     uuid NOT NULL,
      version          int  NOT NULL CHECK (version >= 1),
      definition       jsonb NOT NULL,
      collection_ids   uuid[] NOT NULL DEFAULT '{}',
      skills_snapshot  jsonb,
      fingerprint      text NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
      note             text NOT NULL CHECK (length(note) BETWEEN 1 AND 500),
      published_by     text,
      published_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, assistant_id, version),
      FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    _rls("assistant_versions")
    # Değişmezlik: güncelleme hiç; silme yalnızca zincirleme (asistan / kurum silinince, tetikleyici derinliği > 0)
    op.execute("""
    CREATE FUNCTION assistant_versions_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'UPDATE' OR pg_trigger_depth() = 1 THEN
        RAISE EXCEPTION 'assistant_versions değiştirilemez';
      END IF;
      RETURN OLD;
    END $$""")
    op.execute("""CREATE TRIGGER assistant_versions_immutable BEFORE UPDATE OR DELETE ON assistant_versions
                  FOR EACH ROW EXECUTE FUNCTION assistant_versions_immutable()""")
    op.execute("ALTER TABLE eval_runs ADD COLUMN fingerprint text")
    op.execute("""
    CREATE TABLE tenant_publish_rules (
      tenant_id       uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      min_eval_score  int CHECK (min_eval_score BETWEEN 0 AND 100),
      require_eval    boolean NOT NULL DEFAULT false,
      changed_by      text,
      changed_at      timestamptz NOT NULL DEFAULT now()
    )""")
    _rls("tenant_publish_rules")

    # Mevcut asistanlar: v1 yayın. Tablolar FORCE RLS: kiracılar RLS'siz izdüşümden (tenant_directory, göç 0003),
    # her kiracıda bağlam ayarlanarak okunur ve yazılır.
    bind = op.get_bind()
    for (tenant_id,) in bind.execute(text("SELECT tenant_id FROM tenant_directory")).all():
        bind.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
        rows = bind.execute(text("""
            SELECT a.id, a.definition,
                   coalesce(array_agg(ac.collection_id) FILTER (WHERE ac.collection_id IS NOT NULL), '{}') AS cols
              FROM assistants a
              LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
             WHERE a.tenant_id = :t GROUP BY a.id"""), {"t": tenant_id}).all()
        for r in rows:
            definition = r.definition if isinstance(r.definition, dict) else json.loads(r.definition)
            bind.execute(text("""
                INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, collection_ids,
                                                fingerprint, note, published_by)
                VALUES (:t, :a, 1, CAST(:d AS jsonb), CAST(:c AS uuid[]), :f, 'İlk sürüm (göç)', 'sistem')"""),
                {"t": tenant_id, "a": r.id, "d": json.dumps(definition, ensure_ascii=False), "c": list(r.cols),
                 "f": fingerprint(Definition.from_dict(definition), r.cols)})
            bind.execute(text("UPDATE assistants SET published_version = 1 WHERE tenant_id = :t AND id = :a"),
                         {"t": tenant_id, "a": r.id})
    bind.execute(text("SELECT set_config('app.tenant_id', '', true)"))


def downgrade() -> None:
    op.execute("DROP TABLE tenant_publish_rules")
    op.execute("ALTER TABLE eval_runs DROP COLUMN fingerprint")
    op.execute("DROP TABLE assistant_versions")
    op.execute("DROP FUNCTION assistant_versions_immutable()")
    op.execute("ALTER TABLE assistants DROP COLUMN draft_changed_at")
    op.execute("ALTER TABLE assistants DROP COLUMN published_version")
