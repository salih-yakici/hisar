"""Kısa adlar ve değerler İngilizce (EN adım 2, anayasa §4.2.1)

Revision ID: 0077
Revises: 0076

Katalog şablon ve skill kısa adları, skill türü (`bicim` → `format`, `gorev` → `task`), avatar hazır adları. Kurum kurum
(`tenant_directory`): asistanın `template_slug`, taslak tanımındaki skill başvuruları, avatar; kurum skill taslağının
türü; değerlendirme senaryolarındaki `skill:` başvuruları değişmez (görünen ad). Yayınlı sürümler ve biten koşular
değişmez (tetikleyici): `tenant_skill_versions.kind` kısıtı `NOT VALID` eklenir, eski satır kalır, yeni yayın yeni
değeri yazar. Yerleşik asistan adını anan veritabanı işlevleri yenilenir. Eski koşular analitikte eski kısa adla
kalır. Asistanlar güncellemeden sonra yeniden yayınlanır (TL, 2026-10-30). Geri dönüşte veri çevrilmez.
"""
import json

import sqlalchemy as sa
from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None

_TEMPLATES = {"e-posta-asistani": "email-assistant", "finans-analisti": "finance-analyst",
              "genel-dokuman": "general-document", "ik-politika": "hr-policy",
              "is-takip-ozeti": "work-tracking-summary", "it-yardim-masasi": "it-help-desk",
              "sozlesme-inceleme": "contract-review", "zafiyet-etki-analizi": "vulnerability-impact-analysis"}
_SKILLS = {"adim-adim": "step-by-step", "belge-ozeti": "document-summary", "degisiklik-talebi": "change-request",
           "e-posta-ozeti": "email-summary", "excel-raporu": "excel-report", "finans-raporu": "finance-report",
           "is-ozeti": "work-summary", "it-talep-triyaj": "it-ticket-triage",
           "jira-kayit-yonetimi": "jira-issue-management", "jql-yazimi": "jql-writing", "kisa-cevap": "short-answer",
           "madde-madde": "bullet-points", "pdf-rapor": "pdf-report", "resmi-yazisma": "formal-correspondence",
           "sozlesme-inceleme": "contract-review", "tablo-ciktisi": "table-output", "yonlendirme": "routing",
           "zafiyet-etki-analizi": "vulnerability-impact-analysis"}
_ICONS = {"bot-mesaj": "bot-message", "kivilcim": "spark", "beyin": "brain", "islemci": "cpu", "yorunge": "orbit",
          "mesaj": "message", "ag": "network", "tarama": "scan"}
_TONES = {"lacivert": "navy", "turkuaz": "teal", "mor": "purple", "grafit": "graphite"}


def _avatar(value: str) -> str:
    icon, _, tone = value.removeprefix("preset:").rpartition("-")
    return f"preset:{_ICONS.get(icon, icon)}-{_TONES.get(tone, tone)}"


def _tenant(bind, t) -> None:
    rows = bind.execute(sa.text("SELECT id, template_slug, definition, avatar FROM assistants WHERE tenant_id = :t"),
                        {"t": t}).all()
    for r in rows:
        definition = dict(r.definition)
        definition["skills"] = [_SKILLS.get(s, s) for s in definition.get("skills") or []]
        avatar = _avatar(r.avatar) if r.avatar and r.avatar.startswith("preset:") else r.avatar
        bind.execute(sa.text("""UPDATE assistants SET template_slug = :s, definition = CAST(:d AS jsonb), avatar = :a
                                 WHERE tenant_id = :t AND id = :id"""),
                     {"t": t, "id": r.id, "s": _TEMPLATES.get(r.template_slug, r.template_slug), "a": avatar,
                      "d": json.dumps(definition, ensure_ascii=False)})
    bind.execute(sa.text("""UPDATE tenant_skills
                               SET kind = CASE WHEN kind IN ('bicim', 'format') THEN 'format' ELSE 'task' END
                             WHERE tenant_id = :t"""), {"t": t})


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_skills DROP CONSTRAINT IF EXISTS tenant_skills_kind_check")
    op.execute("ALTER TABLE tenant_skill_versions DROP CONSTRAINT IF EXISTS tenant_skill_versions_kind_check")
    bind = op.get_bind()
    # Yerleşik asistan kısa adını gövdesinde anan veritabanı işlevleri (geri bildirim sayımı, ADR-038)
    for (source,) in bind.execute(sa.text("""
            SELECT pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
             WHERE n.nspname = 'public'
               AND (p.prosrc LIKE '%genel-asistan%' OR p.prosrc LIKE '%dokuman-asistani%')
             """)).all():
        bind.exec_driver_sql(source.replace("genel-asistan", "general-assistant")
                             .replace("dokuman-asistani", "document-assistant").replace("%", "%%"))
    for (t,) in bind.execute(sa.text("SELECT tenant_id FROM tenant_directory")).all():
        bind.execute(sa.text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(t)})
        _tenant(bind, t)
    bind.execute(sa.text("SELECT set_config('app.tenant_id', '', true)"))
    op.execute("ALTER TABLE tenant_skills ADD CONSTRAINT tenant_skills_kind_check CHECK (kind IN ('format', 'task'))")
    op.execute("""ALTER TABLE tenant_skill_versions ADD CONSTRAINT tenant_skill_versions_kind_check
                  CHECK (kind IN ('format', 'task')) NOT VALID""")


def downgrade() -> None:
    """Veri tek yön; kısıtlar eski değerleri de kabul edecek biçimde gevşer."""
    op.execute("ALTER TABLE tenant_skills DROP CONSTRAINT tenant_skills_kind_check")
    op.execute("ALTER TABLE tenant_skill_versions DROP CONSTRAINT tenant_skill_versions_kind_check")
