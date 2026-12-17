"""harness: web araması sayacı `web_search_usage` (WA, ADR-107)

Kurum, kurumun saat dilimindeki ay başı (`period_start`), asistan kısa adı ve arama sayısı. İçerik yok: sorgu ve sonuç
saklanmaz. Aylık sınır kurum toplamına bakar; kısa ad değişirse sayı iki satıra bölünür (yalnızca döküm). Ayırma kurum
başına danışma kilidiyle (`pg_web_search_usage.py`). RLS + FORCE (USING ve WITH CHECK); kurum silinince satırlar gider.

Revision ID: 0120
Revises: 0119
"""
from alembic import op

revision = "0120"
down_revision = "0119"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE web_search_usage (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      period_start    date NOT NULL CHECK (extract(day FROM period_start) = 1),
      assistant_slug  text NOT NULL CHECK (length(assistant_slug) BETWEEN 1 AND 120),
      searches        integer NOT NULL DEFAULT 0 CHECK (searches >= 0),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, period_start, assistant_slug)
    )""")
    op.execute("ALTER TABLE web_search_usage ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE web_search_usage FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY web_search_usage_tenant ON web_search_usage
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON web_search_usage FROM hisar_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON web_search_usage TO hisar_app")     # silme: kurumla (CASCADE)


def downgrade() -> None:
    op.execute("DROP TABLE web_search_usage")
