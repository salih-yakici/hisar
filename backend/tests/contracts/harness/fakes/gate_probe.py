"""harness sözleşme sahtesi: `FakeGateProbe` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations


class FakeGateProbe:
    """`GateProbe`: süreç içi kapının (`ConcurrencyGate`) anlık yükü — süresi dolmamış kira ve sıradaki bekleyen;
    verilen her kurum için bir satır (kapıya hiç girmemiş kurum 0 / 0). `loads` ile yük doğrudan da verilebilir
    (portal testleri: kokpit görünümü)."""

    def __init__(self, gate=None) -> None:
        self._gate = gate
        self.loads: dict = {}

    async def load(self, tenant_ids):
        from modules.harness.contract import GateLoad
        out = {}
        for t in tenant_ids:
            if t in self.loads:
                out[t] = self.loads[t]
            elif self._gate is not None:
                out[t] = GateLoad(len(self._gate._live(t)), len(self._gate._waiting.get(t, ())))
            else:
                out[t] = GateLoad(0, 0)
        return out
