"""platform: salt okuma hesabı içeriği okumaz, yeni tablo ona kapalı doğar (DKD adım 4; ADR-010, §7.2)

`hisar_ro` yalnızca elle hata ayıklamada kullanılır, hiçbir servis onunla bağlanmaz. Roller betiği
(`infra/postgres/init/00-roles.sh`) sahibin açtığı her tabloyu ona okutuyordu; içerik taşıyanı kapatmak her göçün
elindeydi ve bir kısmı açık kalmıştı.

- On içerik tablosu bütünüyle kapanır.
- `conversations`: içeriksiz sütunlar açık kalır, `title` (kullanıcının ilk sorusu) ve `metadata` kapanır. Sütunlar tek
  tek yazılır: sonradan eklenen sütun kapalı doğar.
- `hisar_owner`'ın varsayılan yetkisinden `hisar_ro` çıkar: bundan sonra açılan tablo kapalı doğar, açmak ayrı bir
  GRANT ister. Betik değişmez: temiz kurulumda eski göçler onun varsayılanıyla koşar, burası kapatır.

Yalnızca `hisar_ro`'nun yetkisi değişir; veri, RLS ve uygulama rolleri aynı. Geri alma yalnızca önceden açık olanı
verir. `conversations`'ta önce REVOKE: tek başına GRANT, sütun yetkilerini kalıntı olarak bırakırdı.

Revision ID: 0136
Revises: 0135
"""
from alembic import op

revision = "0136"
down_revision = "0135"
branch_labels = None
depends_on = None

_CLOSED = ("eval_cases, eval_runs, eval_results, chunks, assistants, assistant_versions, tenant_agent_settings, "
           "tenant_general_assistant, idempotency_keys, question_topics")
_CONVERSATION_COLUMNS = ("tenant_id, id, user_id, target_kind, assistant_id, collection_id, message_count, created_at, "
                         "updated_at, owner_key_ref, project_id")
_DEFAULTS = "ALTER DEFAULT PRIVILEGES FOR ROLE hisar_owner IN SCHEMA public"


def upgrade() -> None:
    op.execute(f"REVOKE ALL ON {_CLOSED}, conversations FROM hisar_ro")
    op.execute(f"GRANT SELECT ({_CONVERSATION_COLUMNS}) ON conversations TO hisar_ro")
    op.execute(f"{_DEFAULTS} REVOKE SELECT ON TABLES FROM hisar_ro")


def downgrade() -> None:
    op.execute(f"{_DEFAULTS} GRANT SELECT ON TABLES TO hisar_ro")
    op.execute("REVOKE ALL ON conversations FROM hisar_ro")
    op.execute(f"GRANT SELECT ON {_CLOSED}, conversations TO hisar_ro")
