"""Deneme teslimi (K9, GS): her olayın deneme gövdesi var; deneme adresin abone olduğu ilk olaydır."""
from modules.harness.domain.webhook import CALL_OUTCOME_EVENT, EVENTS, TEST_DATA, trial_event


def test_every_event_has_test_data():
    assert set(TEST_DATA) == set(EVENTS)
    assert all(data.get("test") is True for data in TEST_DATA.values())


def test_first_subscribed_event_is_tested():
    assert trial_event((CALL_OUTCOME_EVENT, "run.completed")) == CALL_OUTCOME_EVENT
    assert trial_event(("run.failed",)) == "run.failed"
