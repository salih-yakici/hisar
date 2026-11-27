"""Sesli görüşme analizi (SES S6b): istem numaralı ve konuşmacılı, şema katı, yanıt maddelere eşlenir, puan uyan /
değerlendirilen. Kaydedici analizi yalnızca açıkken, kullanıcı konuşmuşsa ve SecretBox varken kuyruğa koyar (anahtar
şifreli). Çözümleyici: bekleyen yoksa atlar, anahtar başka kurumunsa ya da çözülemezse başarısız, geçici hatada yeniden
denenir, şema dışı yanıtta başarısız; içerik loglanmaz."""
import hashlib
import json
import uuid
from datetime import UTC, date, datetime

import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from modules.platform.contract import ApiKeyIdentity
from modules.studio.contract import FieldType, OutcomeField, OutcomeSchema, RecordWhen
from modules.voice.contract import CALL_QUEUE, CALL_WORKFLOW, CHECK_RESULTS, SENTIMENTS, CheckResult
from modules.voice.domain.call_analysis import (
    OUTCOME_SYSTEM,
    SYSTEM,
    CheckOutcome,
    analysis_prompt,
    analysis_schema,
    analysis_system,
    parse_analysis,
    score_of,
)
from modules.voice.domain.calls import Turn
from modules.voice.ports import PendingAnalysis
from modules.voice.services.call_service import CallAnalyzer, CallRecorder, TransientCallError
from tests.contracts.inference.fakes import FakeChatGateway
from tests.modules.voice.test_call_log import SUMMARY, Limits

TURNS = (Turn("assistant", "Merhaba, adınızı alabilir miyim?", 0), Turn("user", "Ali. İzin kaç gün?", 2000),
         Turn("assistant", "On dört gün.", 4000, True))
CHECKS = ("Kullanıcının adı soruldu mu?", "Yasak ifade kullanıldı mı?", "Kimlik doğrulandı mı?")
BOX = SecretBox("x" * 44)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)


def test_prompt_numbers_turns_with_speakers_and_truncates():
    prompt, cut = analysis_prompt(TURNS, CHECKS, 10_000)
    assert "[0] Sanal temsilci: Merhaba" in prompt and "[1] Kullanıcı: Ali." in prompt and not cut
    assert "1. Kullanıcının adı soruldu mu?" in prompt
    assert analysis_prompt(TURNS, (), 20)[1] is True
    assert "(madde yok" in analysis_prompt(TURNS, (), 10_000)[0]
    schema = analysis_schema(CHECKS)
    assert schema["properties"]["checks"]["maxItems"] == 3 and schema["additionalProperties"] is False


def test_schema_and_instruction_use_english_values_only():
    """DZ6: şema yalnızca yeni değerleri ister; talimat Türkçe, her değeri anlamıyla anar."""
    schema = analysis_schema(CHECKS)
    assert schema["properties"]["sentiment"]["enum"] == list(SENTIMENTS)
    assert schema["properties"]["checks"]["items"]["properties"]["result"]["enum"] == list(CHECK_RESULTS)
    assert all(f"{v}:" in SYSTEM for v in SENTIMENTS) and all(f"{v} (" in SYSTEM for v in CHECK_RESULTS)


def test_answer_is_mapped_to_items_and_scored():
    raw = {"summary": " Ali izin sordu. ", "sentiment": "positive", "topics": ["izin", "izin", "", "bordro", "x", "y"],
           "reason": "İzin hakkını öğrenmek",
           "checks": [{"item": "farklı yazılmış", "result": "met", "evidence": "adınızı alabilir miyim?", "turn": 0},
                      {"item": "?", "result": "not_met", "evidence": "", "turn": 99}, {"result": "bilinmez"}]}
    a = parse_analysis(raw, CHECKS, len(TURNS))
    assert (a.summary, a.sentiment, a.topics, a.reason) == ("Ali izin sordu.", "positive", ("izin", "bordro", "x"),
                                                             "İzin hakkını öğrenmek")
    assert a.checks == (CheckOutcome(CHECKS[0], "met", "adınızı alabilir miyim?", 0),
                        CheckOutcome(CHECKS[1], "not_met", "", None), CheckOutcome(CHECKS[2], "not_applicable", "", None))
    assert a.score == 0.5
    assert score_of((CheckOutcome("a", "not_applicable", "", None),)) is None
    with pytest.raises(AppError):
        parse_analysis({**raw, "sentiment": "kızgın"}, CHECKS, 3)


def test_old_turkish_results_from_the_model_are_not_applicable():
    """Model eski değeri döndürürse sonuç tanınmaz (not_applicable, puana girmez); eski duygu şema dışıdır."""
    old_results = ("uydu", "uymadi", "gecersiz")
    raw = {"summary": "Özet", "sentiment": "neutral", "topics": [], "reason": "",
           "checks": [{"item": c, "result": r, "evidence": "", "turn": 0} for c, r in zip(CHECKS, old_results, strict=True)]}
    a = parse_analysis(raw, CHECKS, len(TURNS))
    assert [c.result for c in a.checks] == [CheckResult.NOT_APPLICABLE] * len(CHECKS) and a.score is None
    for value in ("olumlu", "notr", "olumsuz"):
        with pytest.raises(AppError):
            parse_analysis({**raw, "sentiment": value}, CHECKS, len(TURNS))


class Log:
    def __init__(self, pending=None):
        self.recorded, self.saved, self.failed, self._pending = [], [], [], pending
        self.outcomes = []

    async def record(self, tenant_id, actor, call, call_id=None, status="none", key_sealed=None, job=None):
        self.recorded.append((call_id, status, key_sealed, job))
        return call_id or uuid.uuid4()

    async def pending(self, tenant_id, call_id):
        return self._pending

    async def save_analysis(self, tenant_id, call_id, analysis, outcome=None):
        self.saved.append(analysis)
        self.outcomes.append(outcome)

    async def fail_analysis(self, tenant_id, call_id, code):
        self.failed.append(code)


LIMITS = {Limit.VOICE_CALL_TURNS_MAX: 400, Limit.VOICE_CALL_TRANSCRIPT_CHARS: 100_000, Limit.VOICE_CALL_ANALYSIS: 1,
          Limit.VOICE_BATCH_ANALYSIS_CHARS: 24_000}
BODY = {**SUMMARY, "transcript": [{"role": "user", "text": "İzin?", "at_ms": 10}], "checklist": list(CHECKS)}


async def test_recorder_queues_analysis_only_when_possible():
    t = uuid.uuid4()
    log = Log()
    await CallRecorder(log, Limits(LIMITS), CRYPTO).record(t, "u-1", BODY, "sk-call")
    call_id, status, sealed, job = log.recorded[-1]
    assert status == "pending" and BOX.open(sealed, str(call_id)) == "sk-call"
    assert (job.queue, job.workflow, job.args, job.partition) == (CALL_QUEUE, CALL_WORKFLOW, (str(t), str(call_id)),
                                                                   str(t))
    await CallRecorder(log, Limits(LIMITS), CRYPTO).record(t, "u-1", {**BODY, "transcript": []}, "sk-call")
    assert log.recorded[-1][1:] == ("skipped", None, None)              # kullanıcı konuşmadı
    await CallRecorder(log, Limits({**LIMITS, Limit.VOICE_CALL_ANALYSIS: 0}), CRYPTO).record(t, "u-1", BODY, "sk")
    await CallRecorder(log, Limits(LIMITS), None).record(t, "u-1", BODY, "sk")
    assert [r[1:] for r in log.recorded[-2:]] == [("none", None, None)] * 2


ANSWER = {"summary": "Özet", "sentiment": "neutral", "topics": ["izin"], "reason": "İzin",
          "checks": [{"item": c, "result": "met", "evidence": "", "turn": 1} for c in CHECKS]}


def _analyzer(log, chat, tenant):
    async def authenticate(key):
        if key != "sk-call":
            raise AppError("invalid_api_key", 401, "geçersiz")
        return ApiKeyIdentity(key=key, tenant_id=tenant, team_id="team", alias=None, metadata={})
    return CallAnalyzer(log, chat, "strong-model", authenticate, CRYPTO, Limits(LIMITS), Zones(), Masker())


async def test_analyzer_outcomes():
    t, c = uuid.uuid4(), uuid.uuid4()
    pending = PendingAnalysis(BOX.seal("sk-call", str(c)), CHECKS, TURNS)
    assert await _analyzer(Log(), FakeChatGateway(ANSWER), t).analyze(t, c) == "skip"
    log, chat = Log(pending), FakeChatGateway(ANSWER)
    assert await _analyzer(log, chat, t).analyze(t, c) == "done"
    assert log.saved[0].score == 1.0 and (chat.calls[0][0], chat.calls[0][1], chat.calls[0][5]) == (
        "sk-call", "strong-model", "sesli_gorusme_analizi")
    assert chat.calls[0][6] == {"purpose": "voice_call", "call_id": str(c)}
    log = Log(pending)
    assert await _analyzer(log, FakeChatGateway(ANSWER), uuid.uuid4()).analyze(t, c) == "failed:call_key_invalid"
    log = Log(PendingAnalysis(BOX.seal("sk-call", "başka"), CHECKS, TURNS))
    assert await _analyzer(log, FakeChatGateway(ANSWER), t).analyze(t, c) == "failed:call_key_invalid"
    log = Log(PendingAnalysis(BOX.seal("sk-eski", str(c)), CHECKS, TURNS))
    assert await _analyzer(log, FakeChatGateway(ANSWER), t).analyze(t, c) == "failed:invalid_api_key"
    with pytest.raises(TransientCallError):
        await _analyzer(Log(pending), FakeChatGateway(error=AppError("model_timeout", 504, "x")), t).analyze(t, c)
    log = Log(pending)
    assert await _analyzer(log, FakeChatGateway({"summary": 1}), t).analyze(t, c) == "failed:invalid_model_output"
    assert log.failed == ["invalid_model_output"]



# --- görüşme sonucu (ADR-100, GS 2d) ---
SURVEY = OutcomeSchema(True, "memnuniyet", (
    OutcomeField("onay", FieldType.CHOICE, "Katılmayı kabul etti mi", {"values": ["evet", "hayir"]}),
    OutcomeField("puan", FieldType.INTEGER, "Genel memnuniyet", {"min": 1, "max": 10}),
    OutcomeField("neden", FieldType.TEXT, "Puanın nedeni", {"max_length": 200}),
), RecordWhen("onay", "evet")).validated()
# HEAD'deki (GS öncesi) şema + sistem istemi + ileti; şemasız görüşmede bayt bayt aynı kalmalı
BEFORE_GS = "f30ff4f9658f0aba341e38d2bf9b1de7a4c1d4199574db068a1d1fca5f053f88"


@pytest.mark.parametrize("outcome", [None, OutcomeSchema(False, "kapali", ())])
def test_without_outcome_prompt_and_schema_are_byte_identical(outcome):
    parts = (json.dumps(analysis_schema(CHECKS, outcome)), analysis_system(outcome),
             analysis_prompt(TURNS, CHECKS, 10_000, outcome, date(2026, 11, 27))[0])
    assert hashlib.sha256("\n".join(parts).encode()).hexdigest() == BEFORE_GS


def test_outcome_extends_schema_instruction_and_prompt():
    schema = analysis_schema(CHECKS, SURVEY)
    assert schema["required"][-1] == "outcome" and schema["properties"]["outcome"]["required"] == ["onay", "puan", "neden"]
    puan = schema["properties"]["outcome"]["properties"]["puan"]
    assert puan["required"] == ["value", "turn"] and puan["additionalProperties"] is False
    assert analysis_system(SURVEY) == SYSTEM + OUTCOME_SYSTEM
    prompt, _ = analysis_prompt(TURNS, CHECKS, 10_000, SURVEY, date(2026, 11, 27))
    assert prompt.startswith("Görüşme günü: 2026-11-27\nSonuç alanları:\n- onay (choice): Katılmayı kabul etti mi")
    assert prompt.index("Sonuç alanları") < prompt.index("Kontrol maddeleri") < prompt.index("Transkript")


def test_outcome_values_are_taken_raw_with_valid_turns_only():
    raw = {**ANSWER, "outcome": {"onay": {"value": "evet", "turn": 1}, "puan": {"value": "dokuz", "turn": 99}}}
    a = parse_analysis(raw, CHECKS, len(TURNS), SURVEY)
    assert a.outcome == {"onay": ("evet", 1), "puan": ("dokuz", None), "neden": (None, None)}
    assert parse_analysis(raw, CHECKS, len(TURNS)).outcome is None                  # şemasız görüşme


class Zones:
    async def timezone(self, tenant_id):
        return "Europe/Istanbul"


class Masker:
    def __init__(self):
        self.tenants = []

    async def for_tenant(self, tenant_id):
        self.tenants.append(tenant_id)
        return lambda text, limit: text.replace("05321234567", "[TELEFON]")[:limit]


def _outcome_analyzer(log, chat, tenant, masker):
    async def authenticate(key):
        return ApiKeyIdentity(key=key, tenant_id=tenant, team_id="team", alias=None, metadata={})
    return CallAnalyzer(log, chat, "strong-model", authenticate, CRYPTO, Limits(LIMITS), Zones(), masker)


async def test_analyzer_validates_masks_and_saves_outcome_with_analysis():
    t, c = uuid.uuid4(), uuid.uuid4()
    at = datetime(2026, 11, 27, 22, 30, tzinfo=UTC)                     # İstanbul'da 28 Kasım
    pending = PendingAnalysis(BOX.seal("sk-call", str(c)), CHECKS, TURNS, SURVEY, at)
    answer = {**ANSWER, "outcome": {"onay": {"value": "evet", "turn": 1}, "puan": {"value": 42, "turn": 1},
                                    "neden": {"value": "Beni 05321234567'den arayın", "turn": 1}}}
    log, chat, masker = Log(pending), FakeChatGateway(answer), Masker()
    assert await _outcome_analyzer(log, chat, t, masker).analyze(t, c) == "done"
    system, prompt, schema = chat.calls[0][2], chat.calls[0][3], chat.calls[0][4]
    assert system == SYSTEM + OUTCOME_SYSTEM and "Görüşme günü: 2026-11-28" in prompt and "outcome" in schema["required"]
    saved = log.outcomes[0]
    assert saved.schema_name == "memnuniyet" and masker.tenants == [t]
    assert saved.values == {"onay": "evet", "puan": None, "neden": "Beni [TELEFON]'den arayın"}
    assert saved.statuses["puan"]["status"] == "invalid" and saved.turns == {"onay": 1, "puan": None, "neden": 1}
    log.outcomes.clear()
    declined = {**answer, "outcome": {**answer["outcome"], "onay": {"value": "hayir", "turn": 1}}}
    log = Log(pending)
    assert await _outcome_analyzer(log, FakeChatGateway(declined), t, Masker()).analyze(t, c) == "done"
    assert log.saved and log.outcomes == [None]                         # kayıt koşulu tutmadı: analiz var, sonuç yok


async def test_analyzer_without_schema_keeps_todays_call():
    t, c = uuid.uuid4(), uuid.uuid4()
    log, chat = Log(PendingAnalysis(BOX.seal("sk-call", str(c)), CHECKS, TURNS)), FakeChatGateway(ANSWER)
    assert await _outcome_analyzer(log, chat, t, Masker()).analyze(t, c) == "done"
    assert chat.calls[0][2] == SYSTEM and log.outcomes == [None]
