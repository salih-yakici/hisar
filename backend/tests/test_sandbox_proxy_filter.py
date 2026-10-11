"""Sandbox Docker vekilinin njs süzgeci (ADR-042): yasak oluşturma gövdeleri reddedilir. Süzgeç JavaScript;
node ile koşulur (CI'da node var). Node yoksa atlanır — vekil canlı olarak `make sandbox-check` ile de denetlenir."""
import shutil
import subprocess

import pytest

from hisar_core.config import INFRA_DIR

TEST = INFRA_DIR / "sandbox/docker-api/filter.test.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
def test_proxy_filter_rejects_every_forbidden_create_body():
    r = subprocess.run(["node", str(TEST)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    assert "reddedildi" in r.stdout
