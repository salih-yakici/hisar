"""inference sözleşme sahtesi: `FakeChatGateway` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from tests.contracts.inference.fakes.audio_gateway import key_check


class FakeChatGateway:
    """`ChatGateway` (gerçeği `LiteLLMChat`): `reply` döner (sözlük değilse `invalid_model_output` 502, şemaya
    uymayan yanıt gibi), `error` verilirse onu atar; `keys` verilirse yalnızca onlar geçer (`chat_model_not_allowed`
    403). Çağrılar `calls`'ta: (anahtar, model, sistem, kullanıcı, şema, ad, meta veri)."""

    def __init__(self, reply: object = None, error: Exception | None = None, keys: set[str] | None = None) -> None:
        self.reply, self.error, self.keys, self.calls = reply, error, keys, []

    async def complete_json(self, key, model, system, user, schema, name, metadata=None):
        self.calls.append((key, model, system, user, schema, name, metadata))
        key_check(self.keys, key, "chat_model_not_allowed", "Kurumun bu modele erişim izni yok")
        if self.error:
            raise self.error
        if not isinstance(self.reply, dict):
            raise AppError("invalid_model_output", 502, "Model beklenen biçimde yanıt vermedi")
        return self.reply
