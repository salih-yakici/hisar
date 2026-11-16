"""Bekleme ifadeleri (studio): asistan araç kullanırken yazı modunda durum satırı, seste ara cümle; seste bekleme,
sessizlik ve veda cümleleri

Revision ID: 0096
Revises: 0095

`wait_phrases` (merkezi, kiracısız): tür başına durum satırı (yalnızca yazı modunda görünen türlerde) ve sesli ara
cümleler. Satırlar sabit (tür listesi), operatör yalnızca günceller: yazan `hisar_ops` (ops-api), uygulama rolü
okur, `hisar_ro` görmez. `tenant_wait_phrases`: kurumun kendi ifadesi; boş alan merkezi varsayılanı kullanır
(RLS + FORCE, hisar_ro kapalı).
"""
from alembic import op
from sqlalchemy import column, table
from sqlalchemy import types as sa
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0096"
down_revision = "0095"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_KINDS = ("('documents', 'system', 'calculation', 'code', 'web', 'delegate', 'memory', 'general', 'waiting', "
          "'silence', 'farewell')")
_SEED_ACTOR = "göç 0096 (ilk içerik)"
SEED = (   # (tür, durum satırı — yalnızca yazı modu türlerinde, sesli cümleler)
    ("documents", "Belgelerde arıyor", ("Belgelere bakıyorum.", "Hemen kontrol ediyorum.")),
    ("system", "Bağlı sisteme bakıyor", ("Sisteme bakıyorum.", "Bir saniye, kontrol ediyorum.")),
    ("calculation", "Hesaplıyor", ("Hesaplıyorum.",)),
    ("code", "Kod çalıştırıyor", ("Bir saniye, hesaplıyorum.",)),
    ("web", "Web sayfasına bakıyor", ("Sayfaya bakıyorum.",)),
    ("delegate", "İlgili asistana soruyor", ("Bir saniye, kontrol ediyorum.",)),
    ("memory", "Notlarına bakıyor", ("Bir saniye.",)),
    ("general", "Çalışıyor", ("Bir saniye.",)),
    ("waiting", None, ("Bir saniye, bakıyorum.", "Hemen bakıyorum.")),
    ("silence", None, ("Orada mısınız?", "Başka bir konuda yardımcı olabilir miyim?")),
    ("farewell", None, ("Görüşmek üzere, iyi günler.",)),
)


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE wait_phrases (
      kind        text PRIMARY KEY CHECK (kind IN {_KINDS}),
      status      text CHECK (length(status) BETWEEN 1 AND 80),
      phrases     text[] NOT NULL CHECK (cardinality(phrases) BETWEEN 1 AND 10
                                         AND array_position(phrases, NULL) IS NULL),
      updated_by  text NOT NULL CHECK (length(updated_by) BETWEEN 1 AND 200),
      updated_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute(f"""
    CREATE TABLE tenant_wait_phrases (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      kind        text NOT NULL CHECK (kind IN {_KINDS}),
      status      text CHECK (length(status) BETWEEN 1 AND 80),
      phrases     text[] CHECK (phrases IS NULL OR (cardinality(phrases) BETWEEN 1 AND 10
                                                    AND array_position(phrases, NULL) IS NULL)),
      updated_by  text NOT NULL CHECK (length(updated_by) BETWEEN 1 AND 200),
      updated_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, kind),
      CHECK (status IS NOT NULL OR phrases IS NOT NULL)
    )""")
    op.execute("REVOKE ALL ON wait_phrases, tenant_wait_phrases FROM hisar_ro")
    op.execute("REVOKE ALL ON wait_phrases FROM hisar_app")
    op.execute("GRANT SELECT ON wait_phrases TO hisar_app")
    op.execute("GRANT SELECT, UPDATE ON wait_phrases TO hisar_ops")       # satırlar sabit: ekleme / silme yok
    op.execute("ALTER TABLE tenant_wait_phrases ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_wait_phrases FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_wait_phrases_tenant ON tenant_wait_phrases
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    rows = table("wait_phrases", column("kind", sa.Text), column("status", sa.Text),
                 column("phrases", ARRAY(sa.Text)), column("updated_by", sa.Text))
    op.bulk_insert(rows, [{"kind": k, "status": st, "phrases": list(p), "updated_by": _SEED_ACTOR}
                          for k, st, p in SEED])

def downgrade() -> None:
    op.execute("DROP TABLE tenant_wait_phrases")
    op.execute("DROP TABLE wait_phrases")
