"""Portal / ops API değerleri İngilizce (DZ5 adım 12a-2, §4.2.1), 1/2: genişlet + dönüştür

Revision ID: 0108
Revises: 0107

- `voice_central_lexicon.domain`: CHECK eski ve yeni kümeyi birlikte kabul eder; satırlar yeni değere çevrilir
  (kisaltma → abbreviation, kurum → organization, finans → finance, hukuk → law, birim → unit,
  teknoloji → technology, kelime → word).
- `tenant_guardrails.settings`: `custom[].kind` kelime → keyword, kalip → pattern (diğer alanlar ve sıra aynen).
- 0109 CHECK'i yalnızca yeni kümeye daraltır. İkisi aynı bakım penceresinde uygulanır (infra/host/maintenance-required,
  ADR-096): eski kod göçten önce durur, yeni kod göçten sonra başlar; JSONB'ye eski değeri yazan kod kalmaz.
  Downgrade veriyi ters eşler ve CHECK'i eski kümeye daraltır (0107'deki hâl).
"""
from alembic import op

revision = "0108"
down_revision = "0107"
branch_labels = None
depends_on = None

DOMAINS = {"kisaltma": "abbreviation", "kurum": "organization", "finans": "finance", "hukuk": "law",
           "birim": "unit", "teknoloji": "technology", "kelime": "word"}
KINDS = {"kelime": "keyword", "kalip": "pattern"}


def _in(values) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _domain_check(values) -> None:
    op.execute("ALTER TABLE voice_central_lexicon DROP CONSTRAINT voice_central_lexicon_domain_check")
    op.execute(f"ALTER TABLE voice_central_lexicon ADD CONSTRAINT voice_central_lexicon_domain_check "
               f"CHECK (domain IN ({_in(values)}))")


def _map_domain(mapping: dict[str, str]) -> None:
    cases = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in mapping.items())
    op.execute(f"UPDATE voice_central_lexicon SET domain = CASE domain {cases} ELSE domain END "
               f"WHERE domain IN ({_in(mapping)})")


def _map_kind(mapping: dict[str, str]) -> None:
    cases = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in mapping.items())
    # Sıra korunur (WITH ORDINALITY); yalnızca eşlemedeki `kind` değişir, kuralın öteki alanları aynen kalır.
    op.execute("ALTER TABLE tenant_guardrails NO FORCE ROW LEVEL SECURITY")      # çeviri bütün kurumlarda
    op.execute(f"""
    UPDATE tenant_guardrails g SET settings = jsonb_set(g.settings, '{{custom}}', (
      SELECT coalesce(jsonb_agg(CASE WHEN r.rule->>'kind' IN ({_in(mapping)})
                                     THEN jsonb_set(r.rule, '{{kind}}', to_jsonb(CASE r.rule->>'kind' {cases} END))
                                     ELSE r.rule END ORDER BY r.n), '[]'::jsonb)
        FROM jsonb_array_elements(g.settings->'custom') WITH ORDINALITY AS r(rule, n)))
     WHERE jsonb_typeof(g.settings->'custom') = 'array'
       AND EXISTS (SELECT 1 FROM jsonb_array_elements(g.settings->'custom') x WHERE x->>'kind' IN ({_in(mapping)}))""")
    op.execute("ALTER TABLE tenant_guardrails FORCE ROW LEVEL SECURITY")


def upgrade() -> None:
    _domain_check([*DOMAINS, *DOMAINS.values()])
    _map_domain(DOMAINS)
    _map_kind(KINDS)


def downgrade() -> None:
    _map_kind({b: a for a, b in KINDS.items()})
    _map_domain({b: a for a, b in DOMAINS.items()})
    _domain_check(list(DOMAINS))
