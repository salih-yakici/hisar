"""Koşuyu başlatan portal üyesi (KK): kişi başına kullanım raporu ve aylık token bütçesi

Revision ID: 0082
Revises: 0081

- `user_subject`: portal sohbeti, önizleme ve görev koşusunda kişinin kimliği (Keycloak subject; içerik değil).
  API koşusunun son kullanıcısı ayrı (`end_user`, 0057).
- `runs_user_month`: kişinin dönem toplamı (rapor ve koşu başındaki bütçe denetimi).
- Üye silinince (KVKK) kimliği boşaltılır: biten satır değişmez kuralı yalnızca bu sütunu boşaltmaya izin verir.
"""
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None


def _trigger(allow_forget: bool) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
    forget = """
      IF NEW.user_subject IS NULL AND OLD.user_subject IS NOT NULL
         AND to_jsonb(NEW) - 'user_subject' - 'updated_at' = to_jsonb(OLD) - 'user_subject' - 'updated_at' THEN
        NEW.updated_at := now();
        RETURN NEW;
      END IF;""" if allow_forget else ""
    op.execute(f"""
    CREATE OR REPLACE FUNCTION runs_finished_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN{forget}
      IF OLD.status IN ('success', 'error') THEN
        RAISE EXCEPTION 'biten koşu değiştirilemez' USING ERRCODE = 'check_violation';
      END IF;
      NEW.updated_at := now();
      RETURN NEW;
    END $$""")


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN user_subject text CHECK (length(user_subject) BETWEEN 1 AND 200)")
    op.execute("CREATE INDEX runs_user_month ON runs (tenant_id, user_subject, started_at) "
               "WHERE user_subject IS NOT NULL")
    _trigger(allow_forget=True)


def downgrade() -> None:
    _trigger(allow_forget=False)
    op.execute("DROP INDEX runs_user_month")
    op.execute("ALTER TABLE runs DROP COLUMN user_subject")
