"""inference `ChatGateway` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeChatGateway`) ve gerçek
uygulamaya (`LiteLLMChat` → canlı LiteLLM, `medium` rolü; `make test-live`). Gerçek taraf dış bileşene (model geçidi
ve model) gittiği için canlı. Hata eşlemesinin ayrıntısı sahte geçitle tests/modules/inference/test_litellm_chat.py'de.

Kullanıcı tarafı — voice (toplu kayıt analizi `BatchRunner`, görüşme analizi `CallAnalyzer`) şuna dayanır:
- yanıt JSON şemasına uyan sözlüktür (katı `json_schema`, sıcaklık 0); uymayan yanıt `invalid_model_output` (502);
- kurumun anahtarının modele izni yoksa `chat_model_not_allowed` (403); geçit erişilemezse `gateway_unavailable`
  (502; çağıran geçici sayar).
"""
from dataclasses import dataclass
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_chat import LiteLLMChat
from modules.inference.contract import ChatGateway
from tests.contracts.inference.fakes import FakeChatGateway
from tests.contracts.inference.live import DEAD, litellm, live_catalog

KEY = "sk-kurum"
SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"],
          "additionalProperties": False}
SYSTEM = "Yalnızca istenen JSON'u ver."
USER = "Türkiye'nin başkenti neresi? Cevabı answer alanına yaz."


@dataclass
class Side:
    gateway: ChatGateway
    key: str
    model: str
    dead: ChatGateway


@pytest.fixture(params=["sahte", pytest.param("litellm", marks=pytest.mark.live)])
async def side(request):
    if request.param == "sahte":
        yield Side(FakeChatGateway({"answer": "Ankara"}, keys={KEY}), KEY, "hisar-medium",
                   FakeChatGateway(error=AppError("gateway_unavailable", 502, "Model geçidi yanıt vermiyor")))
        return
    cat = live_catalog("medium")
    async with litellm() as (http, master):
        yield Side(LiteLLMChat(http, 180), master, cat.name("medium"), LiteLLMChat(http, 5, base_url=DEAD))


async def test_answer_follows_the_schema(side):
    out = await side.gateway.complete_json(side.key, side.model, SYSTEM, USER, SCHEMA, "sozlesme_testi",
                                           metadata={"purpose": "sozlesme"})
    assert isinstance(out, dict) and set(out) == {"answer"} and isinstance(out["answer"], str)


async def test_not_allowed_and_unreachable(side):
    for call, code, status in (
            (side.gateway.complete_json(f"sk-yok-{uuid4().hex}", side.model, SYSTEM, USER, SCHEMA, "s"),
             "chat_model_not_allowed", 403),
            (side.dead.complete_json(side.key, side.model, SYSTEM, USER, SCHEMA, "s"), "gateway_unavailable", 502)):
        with pytest.raises(AppError) as exc:
            await call
        assert (exc.value.code, exc.value.status) == (code, status)


async def test_fake_rejects_output_that_is_not_an_object():
    """Sahtenin `invalid_model_output`'u gerçeğin JSON olmayan / nesne olmayan yanıt eşlemesiyle aynı
    (test_litellm_chat.py)."""
    with pytest.raises(AppError) as exc:
        await FakeChatGateway(["liste"]).complete_json(KEY, "m", SYSTEM, USER, SCHEMA, "s")
    assert (exc.value.code, exc.value.status) == ("invalid_model_output", 502)
