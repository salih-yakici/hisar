"""Sesli görüşme analizi (SES S6b): istem numaralı ve konuşmacılı, şema katı, yanıt maddelere eşlenir, puan uyan /
değerlendirilen. Kaydedici analizi yalnızca açıkken, kullanıcı konuşmuşsa ve SecretBox varken kuyruğa koyar (anahtar
şifreli). Çözümleyici: bekleyen yoksa atlar, anahtar başka kurumunsa ya da çözülemezse başarısız, geçici hatada yeniden
denenir, şema dışı yanıtta başarısız; içerik loglanmaz."""
import uuid

import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import CALL_QUEUE, CALL_WORKFLOW, CHECK_RESULTS, SENTIMENTS, CheckResult, Sentiment
from modules.voice.domain.call_analysis import (
    SYSTEM,
    CheckOutcome,
    analysis_prompt,
    analysis_schema,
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
    old_results = sorted(set(CheckResult) - set(CHECK_RESULTS))
    raw = {"summary": "Özet", "sentiment": "neutral", "topics": [], "reason": "",
           "checks": [{"item": c, "result": str(r), "evidence": "", "turn": 0} for c, r in zip(CHECKS, old_results, strict=True)]}
    a = parse_analysis(raw, CHECKS, len(TURNS))
    assert [c.result for c in a.checks] == [CheckResult.NOT_APPLICABLE] * len(CHECKS) and a.score is None
    for value in set(Sentiment) - set(SENTIMENTS):
        with pytest.raises(AppError):
            parse_analysis({**raw, "sentiment": str(value)}, CHECKS, len(TURNS))


class Log:
    def __init__(self, pending=None):
        self.recorded, self.saved, self.failed, self._pending = [], [], [], pending

    async def record(self, tenant_id, actor, call, call_id=None, status="none", key_sealed=None, job=None):
        self.recorded.append((call_id, status, key_sealed, job))
        return call_id or uuid.uuid4()

    async def pending(self, tenant_id, call_id):
        return self._pending

    async def save_analysis(self, tenant_id, call_id, analysis):
        self.saved.append(analysis)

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
    return CallAnalyzer(log, chat, "strong-model", authenticate, CRYPTO, Limits(LIMITS))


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
