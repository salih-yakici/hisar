from typing import Any

from hisar_core.errors import AppError

_FIELDS = ("max_tokens", "max_completion_tokens")


def apply_output_cap(body: dict[str, Any], cap: int) -> dict[str, Any]:
    """Çıktı tokeni tavanı (docs/11). Aşımda kesilmiş cevap değil, hata.

    İstek tavanı aşıyorsa reddedilir; hiç sınır vermemişse tavan yazılır ki model
    tavanın ötesine geçemesin.
    """
    asked = [body[f] for f in _FIELDS if body.get(f) is not None]
    if any(not isinstance(v, int) or v > cap for v in asked):
        raise AppError(
            "request_token_limit_exceeded", 400,
            f"İstenen çıktı tokeni kiracı tavanını ({cap}) aşıyor",
        )
    return body if asked else {**body, "max_tokens": cap}
