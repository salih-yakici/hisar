"""voice: telefon numarası → kurum ve asistan eşlemesi (TEL adım 3, ADR-106 ve eki)

`voice_phone_numbers` ve `voice_phone_number_events` `tenant_directory` deseniyle (0003): RLS yok, `hisar_app` ve
`hisar_ro` okuyamaz (`NO_RLS_BY_DESIGN`), `hisar_ops` yalnızca SELECT (liste). Numara kurumdan önce çözülür.
- Okuma (`hisar_app` EXECUTE; modül rolüne `db_roles` kopyalar): `voice_phone_route(p_number)` tam eşleşme, açık
  numara, tek satır ve dar alan; `voice_phone_assistant_refs()` parametresiz, kurumu oturum bağlamından okur
  (bağlamsız boş; gösterge).
- Yazma (yalnızca `hisar_ops` EXECUTE): `voice_phone_assign` / `voice_phone_disable` tek işlemde asistan denetimi
  (studio `studio_assistant_exists`, kilitli), numara satırı, olay satırı ve kurumun denetim kaydı (platform
  `audit_append_ops`). Kurum bağlamını kurmaz; `audit_log` ve `assistants`'a doğrudan dokunmaz (B1).
- Hata kodları sabit: asistan ya da numara yok `P0002` (ops-api `not_found`), numara başka kurumda `VP409`
  (`phone_number_taken`).
- Dört fonksiyonun sahibi `hisar_owner` (W1), `search_path` sabit, dinamik SQL yok (U3).
`voice_calls.channel`: browser | phone; mevcut satırlar browser.

Revision ID: 0119
Revises: 0118
"""
from alembic import op

revision = "0119"
down_revision = "0118"
branch_labels = None
depends_on = None

_NUMBER = "'^[1-9][0-9]{2,14}$'"        # 3–15 hane, ilk hane 1–9 (Asterisk dialplan deseni, V1)
_ROUTE = "voice_phone_route(text)"
_REFS = "voice_phone_assistant_refs()"
_ASSIGN = "voice_phone_assign(text, uuid, uuid, text)"
_DISABLE = "voice_phone_disable(text, text)"


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE voice_phone_numbers (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      number        text NOT NULL UNIQUE CHECK (number ~ {_NUMBER}),
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      assistant_id  uuid NOT NULL,
      enabled       boolean NOT NULL DEFAULT true,
      created_by    text NOT NULL CHECK (length(created_by) BETWEEN 1 AND 200),
      created_at    timestamptz NOT NULL DEFAULT now(),
      updated_at    timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX voice_phone_numbers_tenant ON voice_phone_numbers (tenant_id, assistant_id)")
    op.execute("""
    CREATE TABLE voice_phone_number_events (
      id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      number_id  uuid NOT NULL REFERENCES voice_phone_numbers(id) ON DELETE CASCADE,
      tenant_id  uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      action     text NOT NULL CHECK (action IN ('assigned', 'reassigned', 'disabled')),
      actor      text NOT NULL CHECK (length(actor) BETWEEN 1 AND 200),
      at         timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX voice_phone_number_events_tenant ON voice_phone_number_events (tenant_id, at DESC)")
    op.execute("REVOKE ALL ON voice_phone_numbers, voice_phone_number_events FROM hisar_app, hisar_ro")
    op.execute("GRANT SELECT ON voice_phone_numbers, voice_phone_number_events TO hisar_ops")   # yazma fonksiyonla

    op.execute("""
    CREATE FUNCTION voice_phone_route(p_number text)
    RETURNS TABLE (number_id uuid, tenant_id uuid, assistant_id uuid)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT n.id, n.tenant_id, n.assistant_id FROM voice_phone_numbers n WHERE n.number = p_number AND n.enabled
    $$
    """)
    op.execute("""
    CREATE FUNCTION voice_phone_assistant_refs() RETURNS SETOF uuid
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT DISTINCT n.assistant_id FROM voice_phone_numbers n
       WHERE n.tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid AND n.enabled
    $$
    """)
    op.execute("""
    CREATE FUNCTION voice_phone_assign(p_number text, p_tenant uuid, p_assistant uuid, p_actor text) RETURNS uuid
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      v_id uuid;
      v_inserted boolean;
    BEGIN
      IF NOT studio_assistant_exists(p_tenant, p_assistant) THEN
        RAISE EXCEPTION 'asistan yok' USING ERRCODE = 'P0002';
      END IF;
      -- Başka kurumdaki numara (kapalı da olsa) güncellenmez: WHERE tutmazsa satır dönmez. xmax = 0 yalnızca yeni
      -- eklenen satırda (ekleme mi, aynı kurumda yeniden atama mı).
      INSERT INTO voice_phone_numbers AS n (number, tenant_id, assistant_id, created_by)
      VALUES (p_number, p_tenant, p_assistant, p_actor)
      ON CONFLICT (number) DO UPDATE
         SET assistant_id = EXCLUDED.assistant_id, enabled = true, updated_at = now()
       WHERE n.tenant_id = p_tenant
      RETURNING n.id, n.xmax = 0 INTO v_id, v_inserted;
      IF v_id IS NULL THEN
        RAISE EXCEPTION 'numara başka kurumda' USING ERRCODE = 'VP409';
      END IF;
      INSERT INTO voice_phone_number_events (number_id, tenant_id, action, actor)
      VALUES (v_id, p_tenant, CASE WHEN v_inserted THEN 'assigned' ELSE 'reassigned' END, p_actor);
      PERFORM audit_append_ops(p_tenant,
                               CASE WHEN v_inserted THEN 'voice.phone_assigned' ELSE 'voice.phone_reassigned' END,
                               v_id::text, p_assistant, p_actor);
      RETURN v_id;
    END $$
    """)
    op.execute("""
    CREATE FUNCTION voice_phone_disable(p_number text, p_actor text) RETURNS uuid
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      v_id uuid;
      v_tenant uuid;
      v_assistant uuid;
    BEGIN
      SELECT n.id, n.tenant_id, n.assistant_id INTO v_id, v_tenant, v_assistant
        FROM voice_phone_numbers n WHERE n.number = p_number FOR UPDATE;
      IF v_id IS NULL THEN
        RAISE EXCEPTION 'numara yok' USING ERRCODE = 'P0002';
      END IF;
      UPDATE voice_phone_numbers SET enabled = false, updated_at = now() WHERE id = v_id;
      INSERT INTO voice_phone_number_events (number_id, tenant_id, action, actor)
      VALUES (v_id, v_tenant, 'disabled', p_actor);
      PERFORM audit_append_ops(v_tenant, 'voice.phone_disabled', v_id::text, v_assistant, p_actor);
      RETURN v_id;
    END $$
    """)
    for fn in (_ROUTE, _REFS, _ASSIGN, _DISABLE):
        op.execute(f"ALTER FUNCTION {fn} OWNER TO hisar_owner")
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
    for fn in (_ROUTE, _REFS):
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO hisar_app")
    for fn in (_ASSIGN, _DISABLE):
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO hisar_ops")

    op.execute("ALTER TABLE voice_calls ADD COLUMN channel text NOT NULL DEFAULT 'browser' "
               "CHECK (channel IN ('browser', 'phone'))")


def downgrade() -> None:
    op.execute("ALTER TABLE voice_calls DROP COLUMN channel")
    for fn in (_DISABLE, _ASSIGN, _REFS, _ROUTE):
        op.execute(f"DROP FUNCTION {fn}")
    op.execute("DROP TABLE voice_phone_number_events")
    op.execute("DROP TABLE voice_phone_numbers")
