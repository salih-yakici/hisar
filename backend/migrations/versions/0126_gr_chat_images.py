"""conversations: sohbet resmi (GR adım 6, K6, K8)

- `conversation_attachments.image_key`: temizlenmiş resmin nesne anahtarı (`conversations` kovası,
  `images/<kurum>/<kişi>/<ek>`); anahtar sunucuda üretilir, hiçbir yanıtta dönmez. Resim satırında metin yoktur
  (`content = ''`, `chars = 0`: konuşmanın metin bütçesini yemez) ve sandbox ham anahtarı (`raw_key`) boştur: resim
  kod çalıştırmaya girmez (`raw_key` sandbox kovasınındır, karıştırılmaz).
- Mevcut satırlar metin ekidir (`image_key` boş); davranış değişmez.

Geri alma: resim satırları silinir (nesneleri `images/` öneki süpürücüyle yaşına göre gider), sütun kaldırılır.

Revision ID: 0126
Revises: 0125
"""
from alembic import op

revision = "0126"
down_revision = "0125"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE conversation_attachments ADD COLUMN image_key text")
    op.execute("""ALTER TABLE conversation_attachments ADD CONSTRAINT conversation_attachments_image
                  CHECK (image_key IS NULL
                         OR (content = '' AND chars = 0 AND raw_key IS NULL AND length(image_key) <= 300))""")


def downgrade() -> None:
    op.execute("ALTER TABLE conversation_attachments NO FORCE ROW LEVEL SECURITY")      # bütün kurumlarda
    op.execute("DELETE FROM conversation_attachments WHERE image_key IS NOT NULL")
    op.execute("ALTER TABLE conversation_attachments FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE conversation_attachments DROP CONSTRAINT conversation_attachments_image")
    op.execute("ALTER TABLE conversation_attachments DROP COLUMN image_key")
