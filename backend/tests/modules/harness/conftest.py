import pytest

from modules.harness.services import engine
from modules.harness.services.harness import HisarMiddleware


@pytest.fixture(autouse=True)
def _no_time_note(monkeypatch):
    """Bu testler gövdedeki ileti sırasına bakar; saat notunun kendi testleri `test_harness` ve `test_eval_patterns`."""
    monkeypatch.setattr(engine, "HisarMiddleware", lambda **kw: HisarMiddleware(**{**kw, "now": None}))
