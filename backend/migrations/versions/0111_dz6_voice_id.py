"""DZ6 asistan ses kimliği İngilizce (SON P5, K1, K7; ADR-099 madde 5): varsayilan → default

Revision ID: 0111
Revises: 0110

Asistan tanımının ses kanalındaki `voice` kimliği `varsayilan` → `default` (voice 0110 `voice_syntheses`'i çevirdi; kod
varsayılanı `modules.voice.contract.DEFAULT_VOICE`). Parmak izi (`modules.studio.contract.fingerprint`) tanımı içerdiği
için ona bağlı saklı özetler de aynı geçişte yenilenir; davranış değişmez (yayındaki asistan "yayınlanmamış değişiklik"
göstermez, değerlendirme kapısı ve bekleyen dört göz istekleri geçerli kalır):

- `assistants.definition`, `assistant_versions.definition`: `voice.voice = 'varsayilan'` → `'default'`. Sürüm satırı
  değişmezdir (`assistant_versions_immutable`); tetikleyici yalnızca bu göç süresince kapalı (0081 emsali).
- Etkilenen her taslak ve sürüm için `{eski özet → yeni özet}` eşlemesi; ses kanalı olup `voice` anahtarı boş / yok
  tanımlar da etkilenir (kod varsayılanı değişti), saklı JSON'ları dokunulmadan kalır.
- `assistant_versions.fingerprint`: saklı değer eski tanımdan hesaplanana tam eşitse yenisine; değilse dokunulmaz,
  sayısı loglanır (içeriksiz).
- `eval_runs`: `draft.definition.voice.voice` çevrilir; `fingerprint` taslak kopyasından hesaplanan eski özete eşitse
  yenisine, değilse eşlemedeyse eşlemeye göre.
- Bekleyen (`pending`) `change_requests`: `assistant_publish` özeti eşlemeye göre; `task_autonomy` isteğinde
  `payload.version` eşlemeye göre, `fingerprint` yeniden kurulan dondurulmuş hâlin `modules.platform.contract.digest`
  özetine — yalnızca saklı değer eski hâlden hesaplanana tam eşitse.
- `catalog_template_versions.document->'voice'->>'voice'` (bugün yazan kod yok) aynı çeviri.
- `audit_log` (iş kanıtı) dokunulmaz.

Tablolar RLS + FORCE: kurum kurum `tenant_directory`'den, bağlam ayarlanarak (0036 emsali). Downgrade aynı kurallarla
ters eşler.
"""
import json
import logging
from typing import Any

from alembic import op
from sqlalchemy import text
from sqlalchemy.engine import Connection

from modules.platform.contract import digest
from modules.studio.contract import Definition, fingerprint

revision = "0111"
down_revision = "0110"
branch_labels = None
depends_on = None

OLD, NEW = "varsayilan", "default"
log = logging.getLogger("hisar.migrations")


def _as_dict(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _with_voice(definition: dict[str, Any], voice: str) -> dict[str, Any]:
    return {**definition, "voice": {**definition["voice"], "voice": voice}}


def _affected(definition: Any, source: str) -> bool:
    """Ses kanalı var ve ses kimliği kaynak değer ya da boş (kod varsayılanı kaynak değerdi)."""
    voice = definition.get("voice") if isinstance(definition, dict) else None
    return isinstance(voice, dict) and (voice.get("voice") or source) == source


def _prints(definition: dict[str, Any], collections: list[Any], source: str, target: str) -> tuple[str, str]:
    """(eski özet, yeni özet): ses kimliği açıkça kaynak / hedef değerle yazılmış tanımdan."""
    old, new = (fingerprint(Definition.from_dict(_with_voice(definition, v)), collections) for v in (source, target))
    return old, new


def _rewritten(definition: dict[str, Any], source: str, target: str) -> dict[str, Any] | None:
    return _with_voice(definition, target) if definition["voice"].get("voice") == source else None


def _dump(value: Any) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False)


def _drafts(bind: Connection, tenant: Any, source: str, target: str, mapping: dict[str, str]) -> None:
    rows = bind.execute(text("""
        SELECT a.id, a.definition,
               coalesce(array_agg(ac.collection_id) FILTER (WHERE ac.collection_id IS NOT NULL), '{}') AS cols
          FROM assistants a
          LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
         WHERE a.tenant_id = :t GROUP BY a.id"""), {"t": tenant}).all()
    for r in rows:
        definition = _as_dict(r.definition)
        if not _affected(definition, source):
            continue
        old, new = _prints(definition, list(r.cols), source, target)
        mapping[old] = new
        if (changed := _rewritten(definition, source, target)) is not None:
            bind.execute(text("UPDATE assistants SET definition = CAST(:d AS jsonb) WHERE tenant_id = :t AND id = :a"),
                         {"d": _dump(changed), "t": tenant, "a": r.id})


def _versions(bind: Connection, tenant: Any, source: str, target: str, mapping: dict[str, str]) -> int:
    """Sürümler; saklı özeti eski tanımdan hesaplanana eşit olmayan satır sayısını döner."""
    kept = 0
    rows = bind.execute(text("""SELECT assistant_id, version, definition, collection_ids, fingerprint
                                  FROM assistant_versions WHERE tenant_id = :t"""), {"t": tenant}).all()
    for r in rows:
        definition = _as_dict(r.definition)
        if not _affected(definition, source):
            continue
        old, new = _prints(definition, list(r.collection_ids), source, target)
        mapping[old] = new
        changed = _rewritten(definition, source, target)
        stored = new if r.fingerprint == old else r.fingerprint
        kept += r.fingerprint != old
        if changed is None and stored == r.fingerprint:
            continue
        bind.execute(text("""UPDATE assistant_versions SET definition = CAST(:d AS jsonb), fingerprint = :f
                              WHERE tenant_id = :t AND assistant_id = :a AND version = :v"""),
                     {"d": _dump(changed if changed is not None else definition), "f": stored, "t": tenant,
                      "a": r.assistant_id, "v": r.version})
    return kept


def _eval_runs(bind: Connection, tenant: Any, source: str, target: str, mapping: dict[str, str]) -> None:
    rows = bind.execute(text("SELECT id, draft, fingerprint FROM eval_runs WHERE tenant_id = :t"),
                        {"t": tenant}).all()
    for r in rows:
        draft, stored = _as_dict(r.draft), r.fingerprint
        new_draft = None
        if isinstance(draft, dict) and _affected(draft.get("definition"), source):
            old, new = _prints(draft["definition"], list(draft.get("collection_ids") or ()), source, target)
            if (changed := _rewritten(draft["definition"], source, target)) is not None:
                new_draft = {**draft, "definition": changed}
            if stored == old:
                stored = new
        # sürüm hedefli koşu ya da kayıtlı taslakla koşu: özet eşlemeden
        if stored == r.fingerprint and stored in mapping:
            stored = mapping[stored]
        if new_draft is None and stored == r.fingerprint:
            continue
        bind.execute(text("""UPDATE eval_runs SET draft = CAST(:d AS jsonb), fingerprint = :f
                              WHERE tenant_id = :t AND id = :i"""),
                     {"d": _dump(new_draft if new_draft is not None else draft), "f": stored, "t": tenant,
                      "i": r.id})


def _frozen(payload: dict[str, Any], stored: str) -> dict[str, Any] | None:
    """İsteğin dondurulmuş hâli (`payload` = {task_id, level, **frozen}; kademe 4'te `level` dondurulmuş hâlde de
    bulunur, harness task_gate); saklı özetle eşleşen aday."""
    base = {k: v for k, v in payload.items() if k != "task_id"}
    candidates = [base, {k: v for k, v in base.items() if k != "level"}]
    return next((c for c in candidates if digest(c) == stored), None)


def _change_requests(bind: Connection, tenant: Any, mapping: dict[str, str]) -> None:
    rows = bind.execute(text("""SELECT id, kind, payload, fingerprint FROM change_requests
                                 WHERE tenant_id = :t AND status = 'pending'
                                   AND kind IN ('assistant_publish', 'task_autonomy')"""), {"t": tenant}).all()
    for r in rows:
        payload, stored = _as_dict(r.payload), r.fingerprint
        if r.kind == "assistant_publish":
            if stored in mapping:
                bind.execute(text("UPDATE change_requests SET fingerprint = :f WHERE tenant_id = :t AND id = :i"),
                             {"f": mapping[stored], "t": tenant, "i": r.id})
            continue
        if not isinstance(payload, dict) or payload.get("version") not in mapping:
            continue
        new_payload = {**payload, "version": mapping[payload["version"]]}
        frozen = _frozen(payload, stored)
        if frozen is not None:
            stored = digest({**frozen, "version": new_payload["version"]})
        bind.execute(text("""UPDATE change_requests SET payload = CAST(:p AS jsonb), fingerprint = :f
                              WHERE tenant_id = :t AND id = :i"""),
                     {"p": _dump(new_payload), "f": stored, "t": tenant, "i": r.id})


def _translate(source: str, target: str) -> None:
    bind = op.get_bind()
    op.execute("ALTER TABLE assistant_versions DISABLE TRIGGER assistant_versions_immutable")
    kept = 0
    for (tenant,) in bind.execute(text("SELECT tenant_id FROM tenant_directory")).all():
        bind.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant)})
        mapping: dict[str, str] = {}
        _drafts(bind, tenant, source, target, mapping)
        kept += _versions(bind, tenant, source, target, mapping)
        _eval_runs(bind, tenant, source, target, mapping)
        _change_requests(bind, tenant, mapping)
    bind.execute(text("SELECT set_config('app.tenant_id', '', true)"))
    op.execute("ALTER TABLE assistant_versions ENABLE TRIGGER assistant_versions_immutable")
    op.execute(f"""UPDATE catalog_template_versions
                      SET document = jsonb_set(document, '{{voice,voice}}', to_jsonb('{target}'::text))
                    WHERE document->'voice'->>'voice' = '{source}'""")
    if kept:
        log.info("studio.dz6_voice_prints_kept", extra={"count": kept})   # eski tanımdan hesaplanmamış sürüm özeti


def upgrade() -> None:
    _translate(OLD, NEW)


def downgrade() -> None:
    _translate(NEW, OLD)
