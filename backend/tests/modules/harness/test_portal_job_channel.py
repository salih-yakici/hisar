"""SG F2 §10.1: kullanıcısız portal işi anahtarı (portal-job, belirteçsiz) yalnızca değerlendirme kanalında."""
import uuid

import pytest

from hisar_core.errors import AppError
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.run_context import run_context

JOB = CallerKey(key="sk-is", tenant_id=uuid.uuid4(), alias=None, purpose="portal-chat", user="u-1", background=True)


@pytest.mark.parametrize("meta", [{}, {"hisar_channel": "voice"}, {"hisar_channel": "preview"}])
def test_background_key_rejected_outside_eval(meta):
    with pytest.raises(AppError) as e:
        run_context(JOB, {"model": "assistant:ik", "metadata": meta}, approvals_possible=True)
    assert e.value.status == 403


def test_background_key_runs_eval_with_dry_writes():
    ctx = run_context(JOB, {"model": "assistant:ik", "metadata": {"hisar_channel": "eval"}}, approvals_possible=True)
    assert ctx.channel == "eval"
