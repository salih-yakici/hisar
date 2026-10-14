"""`evals/` betikleri CI'da çalıştırılmaz (model ve yığın ister); import'ları burada denetlenir (H19, ANAYASA §15.18):
iç kod yeniden yapılırken (H20, M2, M3, M6) bir ölçüm betiği sessizce kırılmasın. Betik import edilir, `main` koşmaz.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[2] / "evals"
SCRIPTS = sorted(p for p in EVALS.rglob("*.py") if "__pycache__" not in p.parts)


@pytest.mark.parametrize("path", SCRIPTS, ids=[str(p.relative_to(EVALS)) for p in SCRIPTS])
def test_eval_script_imports(path, monkeypatch):
    monkeypatch.syspath_prepend(str(path.parent))
    monkeypatch.syspath_prepend(str(EVALS))
    name = "evals_" + "_".join(path.relative_to(EVALS).with_suffix("").parts)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    assert hasattr(module, "main") or path.parent == EVALS, "ölçüm betiğinin giriş noktası main"
