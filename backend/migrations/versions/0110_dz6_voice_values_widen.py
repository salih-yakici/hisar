"""DZ6 voice değerleri İngilizce (SON V3, ADR-099 madde 5), 1/2: genişlet + dönüştür

Revision ID: 0110
Revises: 0109

- `voice_batch_items.sentiment`, `voice_calls.sentiment`: CHECK eski ve yeni kümeyi birlikte kabul eder; satırlar yeni
  değere çevrilir (olumlu → positive, notr → neutral, olumsuz → negative).
- `voice_profiles.gender`: aynı biçimde (kadin → female, erkek → male).
- `voice_calls.checklist`: her maddenin `result`'u (uydu → met, uymadi → not_met, gecersiz → not_applicable); öteki
  alanlar ve sıra aynen.
- `voice_syntheses.voice`: ses kimliği varsayilan → default (sütunda CHECK yok).
- Tablolar RLS + FORCE: çeviri bütün kurumlarda olduğu için güncelleme süresince FORCE kalkar, sonunda geri gelir
  (0108 emsali). 0112 CHECK'leri yalnızca yeni kümeye daraltır; ikisi aynı bakım penceresinde uygulanır
  (infra/host/maintenance-required, ADR-096). Downgrade veriyi ters eşler, CHECK'leri eski kümeye daraltır.
"""
from collections.abc import Callable

from alembic import op

revision = "0110"
down_revision = "0109"
branch_labels = None
depends_on = None

SENTIMENTS = {"olumlu": "positive", "notr": "neutral", "olumsuz": "negative"}
GENDERS = {"kadin": "female", "erkek": "male"}
RESULTS = {"uydu": "met", "uymadi": "not_met", "gecersiz": "not_applicable"}
VOICES = {"varsayilan": "default"}
# (tablo, sütun, eşleme): CHECK kısıtlı değer sütunları
COLUMNS = (("voice_batch_items", "sentiment", SENTIMENTS), ("voice_calls", "sentiment", SENTIMENTS),
           ("voice_profiles", "gender", GENDERS))
TABLES = ("voice_batch_items", "voice_calls", "voice_profiles", "voice_syntheses")


def _in(values) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _cases(mapping: dict[str, str], expr: str) -> str:
    return f"CASE {expr} " + " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in mapping.items()) + f" ELSE {expr} END"


def _check(table: str, column: str, values) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_{column}_check")
    op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {table}_{column}_check CHECK ({column} IN ({_in(values)}))")


def _map_column(table: str, column: str, mapping: dict[str, str]) -> None:
    op.execute(f"UPDATE {table} SET {column} = {_cases(mapping, column)} WHERE {column} IN ({_in(mapping)})")


def _map_checklist(mapping: dict[str, str]) -> None:
    # Sıra korunur (WITH ORDINALITY); yalnızca eşlemedeki `result` değişir, maddenin öteki alanları aynen kalır.
    op.execute(f"""
    UPDATE voice_calls v SET checklist = (
      SELECT jsonb_agg(CASE WHEN c.item->>'result' IN ({_in(mapping)})
                            THEN jsonb_set(c.item, '{{result}}', to_jsonb({_cases(mapping, "c.item->>'result'")}))
                            ELSE c.item END ORDER BY c.n)
        FROM jsonb_array_elements(v.checklist) WITH ORDINALITY AS c(item, n))
     WHERE jsonb_typeof(v.checklist) = 'array'
       AND EXISTS (SELECT 1 FROM jsonb_array_elements(v.checklist) x WHERE x->>'result' IN ({_in(mapping)}))""")


def _rls(mode: str) -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} {mode} ROW LEVEL SECURITY")


def _reverse(mapping: dict[str, str]) -> dict[str, str]:
    return {b: a for a, b in mapping.items()}


def _translate(pick: Callable[[dict[str, str]], dict[str, str]]) -> None:
    _rls("NO FORCE")                                      # çeviri bütün kurumlarda
    for table, column, mapping in COLUMNS:
        _map_column(table, column, pick(mapping))
    _map_checklist(pick(RESULTS))
    _map_column("voice_syntheses", "voice", pick(VOICES))
    _rls("FORCE")


def upgrade() -> None:
    for table, column, mapping in COLUMNS:
        _check(table, column, [*mapping, *mapping.values()])
    _translate(dict)


def downgrade() -> None:
    _translate(_reverse)
    for table, column, mapping in COLUMNS:
        _check(table, column, list(mapping))
