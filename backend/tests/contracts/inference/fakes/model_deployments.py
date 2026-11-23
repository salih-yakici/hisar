"""inference sözleşme sahtesi: `FakeModelDeployments` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

from collections.abc import Mapping


class FakeModelDeployments:
    """`ModelDeployments` (gerçeği `LiteLLMModels`): istenen dağıtım listesini (`deployments`, gerçeğin kurduğu
    liste) tutar; eşitleme önceki listeye göre (eklenen, güncellenen, silinen) — gerçeği gibi var olan her dağıtım
    yeniden yazılır (güncellenen sayılır)."""

    def __init__(self) -> None:
        self.desired: list[dict] = []

    async def sync(self, catalog, prices: Mapping[str, tuple[float, float]]):
        from modules.inference.adapters.litellm_deployments import deployments
        before = {d["model_info"]["id"]: d for d in self.desired}
        self.desired = deployments(catalog, prices)
        after = {d["model_info"]["id"]: d for d in self.desired}
        added = len(after.keys() - before.keys())
        updated = len(after.keys() & before.keys())
        return added, updated, len(before.keys() - after.keys())
