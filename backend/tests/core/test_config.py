"""Kurulum ayarı: varsayılan saat dilimi IANA adı olmalı (SON P1); yanlış ad süreci açılışta durdurur."""
from zoneinfo import available_timezones

import pytest
from pydantic import ValidationError

from hisar_core.config import CoreSettings


def test_unknown_default_timezone_is_rejected_at_startup():
    with pytest.raises(ValidationError, match="default_timezone"):
        CoreSettings(default_timezone="Mars/Olympus")


def test_iana_default_timezone_is_accepted():
    name = min(available_timezones())
    assert CoreSettings(default_timezone=name).default_timezone == name
