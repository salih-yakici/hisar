"""Deneme teslimi (K9, GS): her olayın deneme gövdesi var; deneme adresin abone olduğu ilk olaydır."""
import inspect

import pytest

from modules.harness.domain.webhook import CALL_OUTCOME_EVENT, EVENTS, TEST_DATA, trial_event
from modules.harness.workflows import webhook as workflow


def test_every_event_has_test_data():
    assert set(TEST_DATA) == set(EVENTS)
    assert all(data.get("test") is True for data in TEST_DATA.values())


def test_first_subscribed_event_is_tested():
    assert trial_event((CALL_OUTCOME_EVENT, "run.completed")) == CALL_OUTCOME_EVENT
    assert trial_event(("run.failed",)) == "run.failed"
    with pytest.raises(ValueError, match="deneme olayı yok"):
        trial_event(("bilinmeyen",))


def test_call_outcome_consumer_locks_its_subscribers():
    """Tüketici abone listesini kilitli okur (2c inceleme: seçimden sonra silinen adres teslimleri düşürmesin)."""
    source = inspect.getsource(workflow._open_call_outcome)
    assert "lock_subscribers(" in source and "subscriber_ids(" not in source

