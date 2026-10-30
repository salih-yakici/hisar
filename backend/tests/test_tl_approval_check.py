"""Kapı kaydı denetimi (.github/scripts/tl_approval.py, ANAYASA §10, TB5.5): onay satırı biçimi ve yazım muafiyeti."""
import importlib.util

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("tl_approval", INFRA_DIR.parent / ".github" / "scripts" / "tl_approval.py")
tl_approval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tl_approval)

CODE = ["backend/modules/platform/services/provisioning.py"]
OK = 'TB5.4: düzeltme\n\nTL onayı: 2026-10-24 — "bunları yapalım"\n\nCo-Authored-By: x'


def test_approval_line_required_for_code():
    assert tl_approval.problem(OK, CODE) is None
    assert tl_approval.problem(OK.replace('"bunları yapalım"', '"söz" (plan TB5.1)'), CODE) is None   # kısa not
    assert tl_approval.problem("TB5.4: düzeltme", CODE)
    assert tl_approval.problem('TL onayı: dün — "tamam"', CODE)                    # tarih biçimi
    assert tl_approval.problem('Metin TL onayı: 2026-10-24 — "tamam"', CODE)     # satır başında olmalı


def test_typo_exemption_only_for_domain_docs():
    typo = "docs: yazım\n\nKapı muafı: yazım"
    assert tl_approval.problem(typo, ["docs/03-api-sozlesmesi.md"]) is None
    assert tl_approval.problem(typo, ["docs/03-api-sozlesmesi.md", *CODE])
    assert tl_approval.problem(typo, ["docs/ANAYASA.md"])
    assert tl_approval.problem(typo, ["docs/planlar/TB.md"])
    assert tl_approval.problem(typo, [])
