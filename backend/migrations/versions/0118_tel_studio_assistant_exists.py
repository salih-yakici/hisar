"""studio: kurumda asistan var mı, kilitli denetim `studio_assistant_exists` (TEL adım 2b, ADR-106 eki)

`assistants` studio'nundur (§2, B1); voice'un numara atama fonksiyonu (göç 0119) asistanın o kurumda var olduğunu
yazmayla aynı işlemde bu fonksiyonla denetler.
- Açık kurum süzgeci (`WHERE tenant_id = p_tenant AND id = p_assistant`, §7.1) ve FORCE RLS; başka kurumun asistanı
  için `false`. Yalnızca boolean döner (ad, tanım ya da başka alan yok).
- Satır `FOR KEY SHARE` ile kilitlenir; kilit işlem sonuna kadar sürer, asistanın silinmesi (DELETE) bekler.
- "Var mı"ya bakar: arşivli asistan için de `true` (arşivliyi telefonda karşılamamak bilet okuma yolunun işidir).
- Bağlamı işlem yerel kurar, önceki değeri geri yükler. EXECUTE hiçbir role verilmez: yalnızca sahip (`hisar_owner`).

Revision ID: 0118
Revises: 0117
"""
from alembic import op

revision = "0118"
down_revision = "0117"
branch_labels = None
depends_on = None

_SIGNATURE = "studio_assistant_exists(uuid, uuid)"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION studio_assistant_exists(p_tenant uuid, p_assistant uuid) RETURNS boolean
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      previous text := current_setting('app.tenant_id', true);
      v_exists boolean;
    BEGIN
      PERFORM set_config('app.tenant_id', coalesce(p_tenant::text, ''), true);
      PERFORM 1 FROM assistants a WHERE a.tenant_id = p_tenant AND a.id = p_assistant FOR KEY SHARE;
      v_exists := FOUND;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
      RETURN v_exists;
    END $$
    """)
    op.execute(f"ALTER FUNCTION {_SIGNATURE} OWNER TO hisar_owner")
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION {_SIGNATURE}")
