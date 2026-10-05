"""Örnek ortam dosyaları `make init` ile .env'e kopyalanır: Docker Compose boş değerin yanındaki yorumu DEĞER
olarak okur (`VAR=   # açıklama` → "# açıklama"), sıfırdan kurulum `make up`'ta düşer. Yorum üst satırda olmalı."""
import re

import pytest

from hisar_core.config import INFRA_DIR


@pytest.mark.parametrize("name", [".env.example", ".env.gpu.example"])
def test_no_inline_comment_after_empty_value(name):
    bad = [line for line in (INFRA_DIR / name).read_text(encoding="utf-8").splitlines()
           if re.match(r"^[A-Z_][A-Z0-9_]*=\s+#", line)]
    assert bad == [], f"{name}: yorumu üst satıra taşı → {bad}"
