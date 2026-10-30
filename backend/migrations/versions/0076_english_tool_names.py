"""Kayıtlı veride araç adları İngilizce (EN adım 1, anayasa §4.2.1)

Revision ID: 0076
Revises: 0075

Araç, argüman ve sandbox klasörü adları değişti (`kod_calistir` → `run_code`, `cikti/` → `output/` ...). Kayıtlar
eski adları anıyor; çevrilenler: asistan taslakları, kurum skill taslakları, değerlendirme senaryoları, görev belleği
notları. Tablolar RLS + FORCE: kurum kurum, `tenant_directory`'den.

Dokunulmayanlar: yayınlı sürümler (`assistant_versions`, `tenant_skill_versions`; değişmezlik tetikleyicisi) ve biten
koşular. Eski adı anan bir talimat yeniden yayınlanınca düzelir; çevrilen taslak "yayınlanmamış değişiklik" görünür.
Geri dönüşte veri çevrilmez (tek yön).
"""
import json
import re

import sqlalchemy as sa
from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None

_TOOLS = {"kod_calistir": "run_code", "dosya_yaz": "write_file", "dosya_oku": "read_file",
          "dosyalari_listele": "list_files", "hatirlananlar": "recall", "hatirla": "remember",
          "arac_ara": "search_tools", "skill_oku": "read_skill", "asistana_sor": "ask_assistant"}
_TOKEN = re.compile(r"\b(" + "|".join(_TOOLS) + r")\b")
_PATH = re.compile(r"(?<![\w/])(girdi|cikti|onceki)/")
_DIRS = {"girdi": "input", "cikti": "output", "onceki": "previous"}
_STEP = re.compile(r"\basistan:(?=[\w<-])")


def _text(value: str) -> str:
    value = _TOKEN.sub(lambda m: _TOOLS[m.group(1)], value)
    value = _PATH.sub(lambda m: _DIRS[m.group(1)] + "/", value)
    return value


def _tool_ref(value: str) -> str:
    return _STEP.sub("assistant:", _text(value))


def _json(value):
    """jsonb → çevrilmiş metin (`CAST(:x AS jsonb)`), değişmediyse None."""
    if value is None:
        return None
    before = json.dumps(value, ensure_ascii=False)
    after = _text(before)
    return after if after != before else None


def _tenant(bind, t) -> None:
    for r in bind.execute(sa.text("SELECT id, definition FROM assistants WHERE tenant_id = :t"), {"t": t}):
        if (new := _json(r.definition)) is not None:
            bind.execute(sa.text("UPDATE assistants SET definition = CAST(:d AS jsonb) "
                                 "WHERE tenant_id = :t AND id = :id"), {"t": t, "id": r.id, "d": new})
    for r in bind.execute(sa.text("SELECT slug, body, files FROM tenant_skills WHERE tenant_id = :t"), {"t": t}):
        bind.execute(sa.text("UPDATE tenant_skills SET body = :b, files = CAST(:f AS jsonb) "
                             "WHERE tenant_id = :t AND slug = :s"),
                     {"t": t, "s": r.slug, "b": _text(r.body), "f": _text(json.dumps(r.files, ensure_ascii=False))})
    for r in bind.execute(sa.text("SELECT id, expect_tools, forbid_tools FROM eval_cases WHERE tenant_id = :t"),
                          {"t": t}):
        expect = [{**e, "tool": _tool_ref(str(e.get("tool", "")))} if isinstance(e, dict) else e
                  for e in r.expect_tools]
        bind.execute(sa.text("""UPDATE eval_cases SET expect_tools = CAST(:e AS jsonb), forbid_tools = :f
                                 WHERE tenant_id = :t AND id = :id"""),
                     {"t": t, "id": r.id, "e": json.dumps(expect, ensure_ascii=False),
                      "f": [_tool_ref(x) for x in r.forbid_tools]})
    bind.execute(sa.text("""UPDATE store SET value = (value - 'not') || jsonb_build_object('note', value -> 'not')
                             WHERE tenant_id = :t AND value ? 'not'"""), {"t": t})


def upgrade() -> None:
    bind = op.get_bind()
    tenants = [r[0] for r in bind.execute(sa.text("SELECT tenant_id FROM tenant_directory"))]
    for t in tenants:
        bind.execute(sa.text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(t)})
        _tenant(bind, t)
    bind.execute(sa.text("SELECT set_config('app.tenant_id', '', true)"))


def downgrade() -> None:
    """Veri tek yön (modül notu)."""
