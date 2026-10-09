"""Kendini iyileştiren döngü (ADR-036): sohbet cevabına geri bildirim, paylaşılırsa değerlendirme adayı

Revision ID: 0026
Revises: 0025

message_feedback: konuşma iletisine (yalnızca asistan cevabı) sahibinin 👍/👎'ü. Varsayılan olarak yöneticiye
yalnızca SAYI gider; soru + cevap yalnızca kullanıcı o geri bildirimde açıkça paylaşırsa ve kişisel veri
desenleriyle MASKELİ olarak saklanır (shared_*). İleti (konuşma) silinince geri bildirim de silinir — paylaşılan
içerik konuşmanın saklama süresinden uzun yaşamaz. Kullanıcı, asistan, koleksiyon silinince CASCADE.
RLS + FORCE; içerik hisar_ro'ya kapalı; içerik loglanmaz.
"""
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE message_feedback (
      tenant_id        uuid NOT NULL,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      conversation_id  uuid NOT NULL,
      seq              integer NOT NULL,
      user_id          uuid NOT NULL,
      assistant_id     uuid,
      collection_id    uuid,
      rating           smallint NOT NULL CHECK (rating IN (-1, 1)),
      reason           text CHECK (reason IN ('wrong', 'incomplete', 'bad_source', 'irrelevant', 'other')),
      note             text CHECK (length(note) <= 500),
      shared           boolean NOT NULL DEFAULT false,
      shared_question  text CHECK (length(shared_question) <= 2000),
      shared_answer    text CHECK (length(shared_answer) <= 4000),
      shared_sources   jsonb NOT NULL DEFAULT '[]',
      candidate_status text NOT NULL DEFAULT 'none'
                       CHECK (candidate_status IN ('none', 'pending', 'accepted', 'dismissed')),
      created_at       timestamptz NOT NULL DEFAULT now(),
      updated_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      UNIQUE (tenant_id, conversation_id, seq, user_id),
      CHECK ((assistant_id IS NULL) <> (collection_id IS NULL)),
      CHECK (rating = -1 OR reason IS NULL),
      CHECK (shared OR (shared_question IS NULL AND shared_answer IS NULL AND candidate_status = 'none')),
      FOREIGN KEY (tenant_id, conversation_id, seq)
        REFERENCES conversation_messages (tenant_id, conversation_id, seq) ON DELETE CASCADE,
      FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
      FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE,
      FOREIGN KEY (tenant_id, collection_id) REFERENCES collections (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX message_feedback_assistant ON message_feedback (tenant_id, assistant_id, created_at)")
    op.execute("""CREATE INDEX message_feedback_candidates ON message_feedback (tenant_id, assistant_id)
                  WHERE candidate_status = 'pending'""")
    op.execute("ALTER TABLE message_feedback ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE message_feedback FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY message_feedback_tenant ON message_feedback
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON message_feedback FROM hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE message_feedback")
