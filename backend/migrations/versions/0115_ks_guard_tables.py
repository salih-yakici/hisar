"""KS (ADR-104): guard modülünün tabloları — koruma profilleri, kurum tabanı, etkinlik sayacı, koruma modeli geçmişi

Revision ID: 0115
Revises: 0114

- `guard_profiles`: kurumun koruma profilleri (`policy` jsonb: kip, ret cümlesi, girdi / çıktı kategorileri, KVKK
  varlıkları, özel kurallar, konular). Kurum başına tek varsayılan (`UNIQUE (tenant_id) WHERE is_default`), ad kurumda
  büyük / küçük harf duyarsız tekil. RLS + FORCE, hisar_ro kapalı (kural değeri kurum içeriği).
- `guard_floors`: kurum tabanı (her profilin altında kalamayacağı kurallar), kurum başına tek satır. RLS + FORCE,
  hisar_ro kapalı.
- `guard_activity`: günlük toplam sayaç (`INSERT … ON CONFLICT … DO UPDATE`). `rule` yalnızca etiket (kategori adı,
  varlık kısa adı, özel kural etiketi, konu kimliği); kural değeri ve konu metni yazılmaz (ADR-019 madde 5). Profil
  silinse de sayaç kalır (FK yok). RLS + FORCE, hisar_ro kapalı.
- `guard_model_changes`: koruma (yargıç) modeli seçiminin geçmişi; platform kapsamlı, kiracısız, yalnızca EKLENİR
  (fiyat geçmişi emsali, göç 0019). Geçerli seçim son satır; `judge_model` NULL = kapalı. hisar_ops okur ve ekler
  (ops konsolu), uygulama rolü yalnızca okur; UPDATE / DELETE kimsede yok.

Veri göçü (davranışsız): her `tenant_guardrails` satırı → varsayılan profil "Kurum varsayılanı". `enabled=true` →
`enforce`, `enabled=false` → `monitor`; varlıklar, özel kurallar, `scan_output`, `scan_documents` aynen, eylem küçük
harfe; kategoriler `off`, konu yok, `refusal` NULL. Satırı olmayan kurumun profili ilk okumada kurulur (guard
servisi). `tenant_guardrails` değişmez (okunmuyor; KS sonrası silinir); downgrade yalnızca yeni tabloları kaldırır.
"""
from alembic import op

revision = "0115"
down_revision = "0114"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_TENANT_TABLES = ("guard_profiles", "guard_floors", "guard_activity")
DEFAULT_PROFILE_NAME = "Kurum varsayılanı"
CATEGORIES = ("prompt_attack", "insult", "hate", "threat", "self_harm", "sexual", "special_category")
_OFF = "jsonb_build_object(" + ", ".join(f"'{c}', 'off'" for c in CATEGORIES) + ")"
_SETTING_ENTITIES = "COALESCE(NULLIF(g.settings->'entities', 'null'::jsonb), '{}'::jsonb)"
_SETTING_CUSTOM = "COALESCE(NULLIF(g.settings->'custom', 'null'::jsonb), '[]'::jsonb)"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE guard_profiles (
      id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      name        text NOT NULL CHECK (btrim(name) <> ''),
      is_default  boolean NOT NULL DEFAULT false,
      policy      jsonb NOT NULL,
      created_at  timestamptz NOT NULL DEFAULT now(),
      updated_at  timestamptz NOT NULL DEFAULT now(),
      updated_by  uuid
    )""")
    op.execute("CREATE UNIQUE INDEX guard_profiles_name ON guard_profiles (tenant_id, lower(name))")
    op.execute("CREATE UNIQUE INDEX guard_profiles_default ON guard_profiles (tenant_id) WHERE is_default")
    op.execute("""
    CREATE TABLE guard_floors (
      tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      rules       jsonb NOT NULL,
      updated_at  timestamptz NOT NULL DEFAULT now(),
      updated_by  uuid
    )""")
    op.execute("""
    CREATE TABLE guard_activity (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      day         date NOT NULL,
      profile_id  uuid NOT NULL,
      source      text NOT NULL,
      side        text NOT NULL CHECK (side IN ('input', 'output')),
      rule_kind   text NOT NULL,
      rule        text NOT NULL,
      outcome     text NOT NULL,
      count       bigint NOT NULL CHECK (count > 0),
      PRIMARY KEY (tenant_id, day, profile_id, source, side, rule_kind, rule, outcome)
    )""")
    op.execute("""
    CREATE TABLE guard_model_changes (
      id           bigserial PRIMARY KEY,
      judge_model  text CHECK (judge_model IS NULL OR length(judge_model) BETWEEN 1 AND 200),
      changed_at   timestamptz NOT NULL DEFAULT now(),
      changed_by   text NOT NULL CHECK (length(changed_by) BETWEEN 1 AND 200)
    )""")
    op.execute(f"REVOKE ALL ON {', '.join(_TENANT_TABLES)} FROM hisar_ro")
    op.execute("REVOKE ALL ON guard_model_changes FROM hisar_app")
    op.execute("REVOKE ALL ON SEQUENCE guard_model_changes_id_seq FROM hisar_app")
    op.execute("GRANT SELECT ON guard_model_changes TO hisar_app")
    op.execute("GRANT SELECT, INSERT ON guard_model_changes TO hisar_ops")
    op.execute("GRANT USAGE ON SEQUENCE guard_model_changes_id_seq TO hisar_ops")
    _copy_tenant_guardrails()
    for t in _TENANT_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {t}_tenant ON {t}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def _copy_tenant_guardrails() -> None:
    """Bütün kurumlarda (RLS açılmadan önce yeni tabloya; eski tabloda FORCE geçici kalkar, 0108 emsali)."""
    op.execute("ALTER TABLE tenant_guardrails NO FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    INSERT INTO guard_profiles (tenant_id, name, is_default, policy, created_at, updated_at, updated_by)
    SELECT g.tenant_id, '{DEFAULT_PROFILE_NAME}', true, jsonb_build_object(
             'mode', CASE WHEN (g.settings->>'enabled')::boolean THEN 'enforce' ELSE 'monitor' END,
             'refusal', NULL,
             'rules', jsonb_build_object(
               'input', {_OFF},
               'output', {_OFF},
               'entities', COALESCE((
                 SELECT jsonb_object_agg(e.key, jsonb_build_object(
                          'enabled', COALESCE((e.value->>'enabled')::boolean, false),
                          'action', lower(e.value->>'action')))
                   FROM jsonb_each({_SETTING_ENTITIES}) AS e), '{{}}'::jsonb),
               'custom', COALESCE((
                 SELECT jsonb_agg(jsonb_build_object('kind', r.rule->>'kind', 'label', r.rule->>'label',
                                                     'value', r.rule->>'value', 'action', lower(r.rule->>'action'))
                                  ORDER BY r.n)
                   FROM jsonb_array_elements({_SETTING_CUSTOM}) WITH ORDINALITY AS r(rule, n)), '[]'::jsonb),
               'topics', '[]'::jsonb,
               'scan_output', COALESCE((g.settings->>'scan_output')::boolean, false),
               'scan_documents', COALESCE((g.settings->>'scan_documents')::boolean, true))),
           g.updated_at, g.updated_at, g.updated_by
      FROM tenant_guardrails g""")
    op.execute("ALTER TABLE tenant_guardrails FORCE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.execute("DROP TABLE guard_model_changes")
    op.execute("DROP TABLE guard_activity")
    op.execute("DROP TABLE guard_floors")
    op.execute("DROP TABLE guard_profiles")
