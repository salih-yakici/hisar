"""Görüşme sonucu belgesi ve maskesi (ADR-100, GS adım 2d): değerler studio sözleşmesinin kuralıyla denetlenir, yalnızca
geçerli metin değeri maskelenir, durumu `ok` olmayan alanın turu boş; kayıt koşulu tutmazsa belge yok. Maske guard
`TenantMasking`'ten (KS adım 18: varsayılan profil ∪ taban, KVKK desen paketi); paketi ve guard'ın Postgres uygulamasını
yalnızca voice-worker yükler."""
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from apps.voice_service.config import get_voice_settings
from apps.voice_service.dependencies import GuardrailTextMasker
from modules.guard.adapters.pack import load_pack
from modules.guard.ports import ProfileRecord
from modules.studio.contract import FieldType, OutcomeField, OutcomeSchema, RecordWhen, ValueContext
from modules.voice.domain.call_outcome import build_outcome
from tests.contracts.guard.fakes import FakeTenantMasking, GuardStore
from tests.modules.guard.support import migrated_policy

SCHEMA = OutcomeSchema(True, "memnuniyet", (
    OutcomeField("onay", FieldType.CHOICE, "Katıldı mı", {"values": ["evet", "hayir"]}),
    OutcomeField("puan", FieldType.INTEGER, "Puan", {"min": 1, "max": 10}),
    OutcomeField("neden", FieldType.TEXT, "Neden", {"max_length": 20}),
), RecordWhen("onay", "evet")).validated()
CTX = ValueContext(date(2026, 11, 27), "Europe/Istanbul")
BACKEND = Path(__file__).resolve().parents[3]


def _mask(text: str, limit: int) -> str:
    return text.upper()[:limit]


def test_values_are_validated_masked_and_turns_kept_only_for_ok():
    raw = {"onay": ("evet", 0), "puan": (11, 2), "neden": ("hizli cozum", 3)}
    outcome = build_outcome(SCHEMA, raw, CTX, _mask)
    assert outcome is not None and outcome.schema_name == "memnuniyet"
    assert outcome.values == {"onay": "evet", "puan": None, "neden": "HIZLI COZUM"}       # yalnızca metin maskelenir
    assert outcome.statuses["onay"] == {"status": "ok"} and outcome.statuses["puan"]["status"] == "invalid"
    assert "reason" in outcome.statuses["puan"]
    assert outcome.turns == {"onay": 0, "puan": None, "neden": 3}
    long = build_outcome(SCHEMA, {**raw, "neden": ("x" * 21, 3)}, CTX, _mask)
    assert long is not None and long.values["neden"] is None and long.statuses["neden"]["status"] == "invalid"


def test_missing_values_are_unanswered_and_unmet_condition_writes_nothing():
    outcome = build_outcome(SCHEMA, {"onay": ("evet", 1)}, CTX, _mask)
    assert outcome is not None and outcome.statuses["puan"]["status"] == "unanswered"
    assert outcome.values["neden"] is None and outcome.turns["neden"] is None
    assert build_outcome(SCHEMA, {"onay": ("hayir", 1), "puan": (9, 1)}, CTX, _mask) is None
    assert build_outcome(SCHEMA, {}, CTX, _mask) is None


def _store(tenant: uuid.UUID, settings: dict) -> GuardStore:
    """Göç 0115'in taşıdığı varsayılan profil (eski `tenant_guardrails` satırından)."""
    profile = ProfileRecord(uuid.uuid4(), "Varsayılan", True, migrated_policy(settings), datetime.now(UTC),
                            datetime.now(UTC), None)
    return GuardStore(profiles={profile.id: (tenant, profile)})


async def test_masker_comes_from_guard_tenant_masking_and_is_cut_to_limit():
    pack = load_pack(get_voice_settings().guardrail_pack_file)
    acme, globex = uuid.uuid4(), uuid.uuid4()
    defaults = {"enabled": False, "custom": [],                       # eski satırın paket varsayılanı
                "entities": {e.slug: {"enabled": e.default_enabled, "action": e.default_action} for e in pack.entities}}
    masker = GuardrailTextMasker(FakeTenantMasking(_store(acme, defaults), pack))
    for tenant in (acme, globex):                                     # varsayılan profil ve kuralsız kurum
        mask = await masker.for_tenant(tenant)
        masked = mask("Beni 0532 123 45 67 numarasından arayın", 200)
        assert "0532 123 45 67" not in masked and masked.startswith("Beni ")
        assert len(mask("x" * 500, 50)) <= 50


def test_guardrail_pack_is_loaded_only_by_the_worker():
    """voice-service (API) paketi yüklemez; görüşme analizi bağlaması yalnızca voice-worker'da (ADR-100)."""
    main = (BACKEND / "apps/voice_service/main.py").read_text(encoding="utf-8")
    worker = (BACKEND / "apps/voice_service/worker.py").read_text(encoding="utf-8")
    assert "build_call_analysis" not in main and "guardrail_pack" not in main
    assert "build_call_analysis(settings, sessions, StorageMasker)" in worker


# --- CSV (GS adım 5a): ürünün tek CSV biçimi (`frontend/src/lib/csv.ts`) ---
def test_csv_columns_merge_versions_newest_first():
    from modules.voice.domain.call_outcome import csv_columns, csv_header
    new = OutcomeSchema(True, "anket", (OutcomeField("onay", FieldType.BOOLEAN, "Onay"),
                                         OutcomeField("puan", FieldType.INTEGER, "Puan", {"min": 1, "max": 5})))
    old = OutcomeSchema(True, "anket", (OutcomeField("puan", FieldType.INTEGER, "Puan", {"min": 1, "max": 5}),
                                         OutcomeField("eski", FieldType.TEXT, "Eski", {"max_length": 9})))
    assert csv_columns([new, old]) == ["onay", "puan", "eski"] and csv_columns([]) == []
    assert csv_header(["onay"]) == ["call_id", "tarih", "asistan_surumu", "onay", "onay_durum"]


def test_csv_row_and_cell_rules():
    from datetime import UTC, datetime
    from zoneinfo import ZoneInfo

    from modules.voice.contract import ExportedOutcome, StoredOutcome
    from modules.voice.domain.call_outcome import csv_cell, csv_line, csv_row
    at = datetime(2026, 11, 27, 22, 30, tzinfo=UTC)                         # İstanbul'da 28 Kasım 01:30
    stored = StoredOutcome(uuid.uuid4(), "anket", 2, "anket", at, {"onay": False, "puan": -5},
                           {"onay": {"status": "ok"}, "puan": {"status": "ok"}}, {"onay": 1, "puan": 2})
    row = csv_row(ExportedOutcome(at, stored), ["onay", "puan", "yok"], ZoneInfo("Europe/Istanbul"))
    assert row[1] == "2026-11-28 01:30"                                       # K18: kurumun diliminde, gün dönümü
    assert row[3:] == [False, "ok", -5, "ok", None, None]                     # alan bu sürümde yok: iki boş hücre
    assert csv_cell(100.0) == "100" and csv_cell(-0.5) == "-0,5"           # tam sayı değerli ondalık: csv.ts ile aynı
    assert [csv_cell(v) for v in (None, True, False, -5, 2.5, "=1+1", "@x", "\tx", "a;b", 'x"y', "düz")] == [
        "", "evet", "hayir", "-5", "2,5", "\"'=1+1\"", "\"'@x\"", "\"'\tx\"", '"a;b"', '"x""y"', "düz"]
    assert csv_line(["a", 1, None]) == "a;1;\r\n"
