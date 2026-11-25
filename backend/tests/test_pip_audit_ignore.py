"""DZ3 C9: pip-audit istisnaları depoda gerekçe ve bitiş tarihiyle; bitiş tarihi geçmiş, gerekçesiz ya da biçimsiz
satır kırmızı. CI işi ve scan.sh aynı betiği (infra/security/pip-audit.sh) üç kilitle çağırır."""
import datetime as dt
import importlib.util
import sys

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("pip_audit_ignore", INFRA_DIR / "security" / "pip_audit_ignore.py")
ignore = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ignore              # dataclass modülünü sys.modules'ta arar
spec.loader.exec_module(ignore)


def test_no_exemption_is_past_its_end_date():
    exemptions = ignore.parse(ignore.IGNORE_FILE.read_text(encoding="utf-8"))
    assert ignore.expired(exemptions, dt.datetime.now(dt.UTC).date()) == [], "istisnayı kapat (bulguyu düzelt) ya da TL uzatsın"


def test_expired_and_malformed_lines_are_caught():
    text = "# yorum\nGHSA-aaaa-bbbb-cccc 2026-01-31 düzeltme yok, kod yolu kullanılmıyor\n"
    parsed = ignore.parse(text)
    assert parsed[0].vuln_id == "GHSA-aaaa-bbbb-cccc" and parsed[0].reason.startswith("düzeltme")
    assert ignore.expired(parsed, dt.date(2026, 2, 1)) == ["GHSA-aaaa-bbbb-cccc (2026-01-31)"]
    assert ignore.expired(parsed, dt.date(2026, 1, 31)) == []
    for bad in ("GHSA-aaaa-bbbb-cccc 2026-01-31", "GHSA-x 31.01.2026 gerekçe", "bilinmeyen-1 2026-01-31 gerekçe"):
        with pytest.raises(ValueError, match="biçiminde değil"):
            ignore.parse(bad)
    with pytest.raises(ValueError, match="iki kez"):
        ignore.parse("CVE-2026-1 2026-01-31 a\nCVE-2026-1 2026-02-28 b\n")


def test_ci_audits_three_locks_and_npm_with_the_shared_script():
    script = (INFRA_DIR / "security" / "pip-audit.sh").read_text(encoding="utf-8")
    assert "for project in backend infra/voice-agent infra/watermark" in script and "pip_audit_ignore.py" in script
    assert "infra/security/pip-audit.sh" in (INFRA_DIR / "security" / "scan.sh").read_text(encoding="utf-8")
    ci = yaml.safe_load((INFRA_DIR.parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    steps = " ".join(str(s.get("run", "")) for s in ci["jobs"]["security"]["steps"])
    assert "infra/security/pip-audit.sh" in steps and "npm audit --omit=dev --audit-level=high" in steps


def test_nightly_trivy_covers_images_locks_and_own_builds():
    """C9: gecelik Trivy zamanlanmış; scan.sh ile aynı özetli imaj; HIGH / CRITICAL'de kırmızı; beş kilit ve gece
    derlenen watermark + sandbox imajları kapsamda."""
    text = (INFRA_DIR.parent / ".github" / "workflows" / "security-nightly.yml").read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    assert flow[True]["schedule"] and "workflow_dispatch" in flow[True]          # YAML 1.1: `on` anahtarı True
    scan = (INFRA_DIR / "security" / "scan.sh").read_text(encoding="utf-8")
    trivy = flow["env"]["TRIVY"]
    assert f"TRIVY={trivy}" in scan and "@sha256:" in trivy
    assert "--severity HIGH,CRITICAL --exit-code 1" in flow["env"]["TRIVY_ARGS"]
    for lock in ("backend/uv.lock", "infra/voice-agent/uv.lock", "infra/watermark/uv.lock",
                 "frontend/package-lock.json", "tools/pyright/package-lock.json"):
        assert lock in text, lock
    for image in ("hisar-watermark:1", "hisar-sandbox:2", "hisar-sandbox-browser:1"):
        assert image in text, image
