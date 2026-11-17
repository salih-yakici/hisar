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
from modules.voice.contract import CALL_QUEUE, CALL_WORKFLOW
from modules.voice.domain.call_analysis import (
    CheckResult,
    analysis_prompt,
    analysis_schema,
    parse_analysis,
    score_of,
)
from modules.voice.domain.calls import Turn
from modules.voice.ports import PendingAnalysis
from modules.voice.services.call_service import CallAnalyzer, CallRecorder, TransientCallError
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


def test_answer_is_mapped_to_items_and_scored():
    raw = {"summary": " Ali izin sordu. ", "sentiment": "olumlu", "topics": ["izin", "izin", "", "bordro", "x", "y"],
           "reason": "İzin hakkını öğrenmek",
           "checks": [{"item": "farklı yazılmış", "result": "uydu", "evidence": "adınızı alabilir miyim?", "turn": 0},
                      {"item": "?", "result": "uymadi", "evidence": "", "turn": 99}, {"result": "bilinmez"}]}
    a = parse_analysis(raw, CHECKS, len(TURNS))
    assert (a.summary, a.sentiment, a.topics, a.reason) == ("Ali izin sordu.", "olumlu", ("izin", "bordro", "x"),
                                                             "İzin hakkını öğrenmek")
    assert a.checks == (CheckResult(CHECKS[0], "uydu", "adınızı alabilir miyim?", 0),
                        CheckResult(CHECKS[1], "uymadi", "", None), CheckResult(CHECKS[2], "gecersiz", "", None))
    assert a.score == 0.5
    assert score_of((CheckResult("a", "gecersiz", "", None),)) is None
    with pytest.raises(AppError):
        parse_analysis({**raw, "sentiment": "kızgın"}, CHECKS, 3)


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


class Chat:
    def __init__(self, answer=None, error=None):
        self.answer, self.error, self.calls = answer, error, []

    async def complete_json(self, key, model, system, user, schema, name, metadata=None):
        self.calls.append((key, model, name, metadata))
        if self.error:
            raise self.error
        return self.answer


ANSWER = {"summary": "Özet", "sentiment": "notr", "topics": ["izin"], "reason": "İzin",
          "checks": [{"item": c, "result": "uydu", "evidence": "", "turn": 1} for c in CHECKS]}


def _analyzer(log, chat, tenant):
    async def authenticate(key):
        if key != "sk-call":
            raise AppError("invalid_api_key", 401, "geçersiz")
        return ApiKeyIdentity(key=key, tenant_id=tenant, team_id="team", alias=None, metadata={})
    return CallAnalyzer(log, chat, "strong-model", authenticate, CRYPTO, Limits(LIMITS))


async def test_analyzer_outcomes():
    t, c = uuid.uuid4(), uuid.uuid4()
    pending = PendingAnalysis(BOX.seal("sk-call", str(c)), CHECKS, TURNS)
    assert await _analyzer(Log(), Chat(ANSWER), t).analyze(t, c) == "skip"
    log, chat = Log(pending), Chat(ANSWER)
    assert await _analyzer(log, chat, t).analyze(t, c) == "done"
    assert log.saved[0].score == 1.0 and chat.calls[0][0:3] == ("sk-call", "strong-model", "sesli_gorusme_analizi")
    assert chat.calls[0][3] == {"purpose": "voice_call", "call_id": str(c)}
    log = Log(pending)
    assert await _analyzer(log, Chat(ANSWER), uuid.uuid4()).analyze(t, c) == "failed:call_key_invalid"
    log = Log(PendingAnalysis(BOX.seal("sk-call", "başka"), CHECKS, TURNS))
    assert await _analyzer(log, Chat(ANSWER), t).analyze(t, c) == "failed:call_key_invalid"
    log = Log(PendingAnalysis(BOX.seal("sk-eski", str(c)), CHECKS, TURNS))
    assert await _analyzer(log, Chat(ANSWER), t).analyze(t, c) == "failed:invalid_api_key"
    with pytest.raises(TransientCallError):
        await _analyzer(Log(pending), Chat(error=AppError("model_timeout", 504, "x")), t).analyze(t, c)
    log = Log(pending)
    assert await _analyzer(log, Chat({"summary": 1}), t).analyze(t, c) == "failed:invalid_model_output"
    assert log.failed == ["invalid_model_output"]
