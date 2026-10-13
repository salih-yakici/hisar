"""Model kataloğunun dosya uygulaması: `infra/models.toml` (salt okunur bağlanır; değişiklik yeniden başlatmayla)."""
from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path

from modules.inference.contract import ModelCatalog
from modules.inference.domain.catalog import parse


def load(path: Path, backend: str) -> ModelCatalog:
    return parse(tomllib.loads(path.read_text(encoding="utf-8")), backend)


@lru_cache
def catalog(path: Path, backend: str) -> ModelCatalog:
    """Süreç başına bir kez."""
    return load(path, backend)
