"""LiteLLM koruyucu parametreleri (docs/03 › Koruma kuralları, ADR-019): `guardrails.py`'nin ürettiği ve
`GuardrailGateway`'in model geçidine yazdığı biçim."""
from __future__ import annotations

from typing import Literal, TypedDict

Action = Literal["MASK", "BLOCK"]


class PatternParam(TypedDict):
    """İçerik filtresinin bir regex deseni."""
    pattern_type: str
    name: str
    pattern: str
    action: Action


class WordParam(TypedDict):
    keyword: str
    action: Action


class _GuardrailBase(TypedDict):
    guardrail: str
    mode: list[str]
    default_on: bool
    skip_system_message_in_guardrail: bool
    skip_tool_message_in_guardrail: bool


class ContentFilterParams(_GuardrailBase):
    """`litellm_content_filter` koruyucusu."""
    patterns: list[PatternParam] | None
    blocked_words: list[WordParam] | None


class ChecksumParams(_GuardrailBase):
    """Sağlamalı desenlerin (TCKN, IBAN) `custom_code` koruyucusu."""
    custom_code: str


GuardrailParams = ContentFilterParams | ChecksumParams
