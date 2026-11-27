"""Görüşme sonucu belgesi ve maskesi (ADR-100, GS adım 2d): değerler studio sözleşmesinin kuralıyla denetlenir, yalnızca
geçerli metin değeri maskelenir, durumu `ok` olmayan alanın turu boş; kayıt koşulu tutmazsa belge yok. Maske kurumun
koruma ayarıyla (yoksa paketin varsayılanı) ve KVKK desen paketiyle; paketi yalnızca voice-worker yükler."""
import uuid
from datetime import date
from pathlib import Path

from apps.voice_service.config import get_voice_settings
from apps.voice_service.dependencies import GuardrailTextMasker
from modules.platform.adapters.guardrail_pack import load_pack
from modules.platform.contract import GuardrailSettings
from modules.studio.contract import FieldType, OutcomeField, OutcomeSchema, RecordWhen, ValueContext
from modules.voice.domain.call_outcome import build_outcome
from tests.contracts.platform.fakes import FakeTenantGuardrailSettings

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


async def test_masker_uses_tenant_settings_or_pack_defaults():
    pack = load_pack(get_voice_settings().guardrail_pack_file)
    acme, globex = uuid.uuid4(), uuid.uuid4()
    custom = GuardrailSettings.defaults(pack)
    settings = FakeTenantGuardrailSettings({acme: custom})
    masker = GuardrailTextMasker(pack, settings)
    for tenant in (acme, globex):                                     # kayıtlı ayar ve paket varsayılanı
        mask = await masker.for_tenant(tenant)
        masked = mask("Beni 0532 123 45 67 numarasından arayın", 200)
        assert "0532 123 45 67" not in masked and masked.startswith("Beni ")
        assert len(mask("x" * 500, 50)) <= 50


def test_guardrail_pack_is_loaded_only_by_the_worker():
    """voice-service (API) paketi yüklemez; görüşme analizi bağlaması yalnızca voice-worker'da (ADR-100)."""
    main = (BACKEND / "apps/voice_service/main.py").read_text(encoding="utf-8")
    worker = (BACKEND / "apps/voice_service/worker.py").read_text(encoding="utf-8")
    assert "build_call_analysis" not in main and "guardrail_pack" not in main
    assert "build_call_analysis(settings, sessions)" in worker
