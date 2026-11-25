"""voice değer kümeleri (DZ6, SON V3): portalın satır içi tipleri (`SentimentIn`, `CheckResultIn`; üretilen ön yüz
adları sabit kalsın diye satır içi) enum'la aynı üyeleri taşır — tek tanım kaymaz."""
from typing import get_args

from modules.voice.contract import CheckResult, CheckResultIn, Sentiment, SentimentIn


def test_inline_portal_types_match_the_enums():
    assert set(get_args(SentimentIn)) == set(Sentiment)
    assert set(get_args(CheckResultIn)) == set(CheckResult)
