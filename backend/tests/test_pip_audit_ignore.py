"""DZ3 C9: pip-audit istisnaları depoda gerekçe ve bitiş tarihiyle; bitiş tarihi geçmiş, gerekçesiz ya da biçimsiz
satır kırmızı. CI işi ve scan.sh aynı betiği (infra/security/pip-audit.sh) üç kilitle çağırır."""
import datetime as dt
import importlib.util
import json
import subprocess
import sys

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("pip_audit_ignore", INFRA_DIR / "security" / "pip_audit_ignore.py")
ignore = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ignore              # dataclass modülünü sys.modules'ta arar
spec.loader.exec_module(ignore)
age_spec = importlib.util.spec_from_file_location("browser_base_age", INFRA_DIR / "security" / "browser_base_age.py")
base_age = importlib.util.module_from_spec(age_spec)
age_spec.loader.exec_module(base_age)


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
    for image in ("hisar-watermark:3", "hisar-sandbox:4", "hisar-sandbox-browser:3"):
        assert image in text, image


# --- Tarayıcı tabanının yaşı (ADR-078 ek 2, TAR) ---
BASE = "mcr.microsoft.com/playwright/mcp:v0.0.88@sha256:" + "0" * 64


def test_nightly_checks_browser_base_age_even_when_trivy_is_red():
    flow = yaml.safe_load((INFRA_DIR.parent / ".github" / "workflows" / "security-nightly.yml").read_text(encoding="utf-8"))
    steps = flow["jobs"]["own-images"]["steps"]
    age = next(s for s in steps if "browser_base_age.py" in s.get("run", ""))
    assert age["if"] == "${{ !cancelled() }}"
    assert not any(s.get("continue-on-error") for s in steps)


def test_browser_base_age_limit_is_forty_five_days():
    created = dt.date(2026, 12, 17)
    for days, passes in ((44, True), (45, True), (46, False)):
        ok, line = base_age.verdict(created, created + dt.timedelta(days=days))
        assert ok is passes, line
        assert f"{days} günlük" in line and ("plan açılmalı" in line) is not passes


def test_browser_base_date_in_the_future_is_unreadable(monkeypatch, capsys):
    created = dt.date(2026, 12, 17)
    assert base_age.verdict(created, created)[0]
    with pytest.raises(base_age.UnreadableError, match="gelecekte"):
        base_age.verdict(created, created - dt.timedelta(days=1))
    monkeypatch.setattr(base_age, "inspect", lambda _image: '{"linux/amd64": {"created": "2999-01-01T00:00:00Z"}}')
    assert base_age.main() == 1
    assert "SAPMA  tarayıcı tabanının yaşı bilinmiyor" in capsys.readouterr().out


def test_browser_base_is_read_from_the_dockerfile():
    assert "playwright/mcp:v" in base_age.base_image(base_age.DOCKERFILE.read_text(encoding="utf-8"))
    for bad in ("FROM playwright/mcp:v0.0.88\n", "", f"FROM {BASE}\nFROM {BASE}\n",
                f"FROM {BASE}\nFROM ubuntu:24.04\n", f"FROM {BASE} AS taban\nfrom taban\n"):
        with pytest.raises(base_age.UnreadableError):
            base_age.base_image(bad)


def test_browser_base_date_is_the_oldest_platform():
    images = {"linux/amd64": {"created": "2026-12-17T23:36:51.896156825Z"}, "linux/arm64": {"created": "2026-12-16T01:00:00Z"}}
    assert base_age.created_on(json.dumps(images)) == dt.date(2026, 12, 16)


@pytest.mark.parametrize("inspected", ["", "{}", "null", '{"linux/amd64": {}}', '{"linux/amd64": {"created": "dün"}}',
                                       '{"created": "2026-12-17T00:00:00Z"}'])
def test_unreadable_browser_base_date_is_red(inspected, monkeypatch, capsys):
    monkeypatch.setattr(base_age, "inspect", lambda _image: inspected)
    assert base_age.main() == 1
    assert "SAPMA  tarayıcı tabanının yaşı bilinmiyor" in capsys.readouterr().out


def test_unreachable_registry_is_red(monkeypatch, capsys):
    def fail(cmd, **_):
        raise subprocess.CalledProcessError(1, cmd, stderr="ERROR: not found")

    monkeypatch.setattr(subprocess, "run", fail)
    assert base_age.main() == 1
    assert "not found" in capsys.readouterr().out


# --- Trivy istisna dosyası (ADR-079 ek 1, GGI 5b) ---
TRIVY_IGNORE = INFRA_DIR / "security" / "trivyignore.yaml"
TRIVY_MAX_DAYS = 45
NO_NARROWING = "Daraltılamaz: "        # tek pakete daraltılamayan satırın `statement` öneki (dosya başlığıyla aynı)


def _end_date_problems(end: object, today: dt.date) -> list[str]:
    """Yalnızca Trivy satırları: Trivy `expired_at`'ı gün başında düşürür, bitiş günü dahil değil (`end <= today`
    geçmiş). pip-audit istisnası ayrı kuraldır (`ignore.expired`, bitiş günü dahil); bu işlev onu kullanmaz."""
    if end is None:
        return []                                   # eksikse "expired_at eksik" ayrıca yazılır
    if isinstance(end, dt.datetime):
        end = end.date()
    if isinstance(end, str):
        try:
            end = dt.date.fromisoformat(end)
        except ValueError:
            return ["expired_at YYYY-AA-GG değil"]
    if not isinstance(end, dt.date):
        return [f"expired_at YYYY-AA-GG değil ({type(end).__name__})"]
    if end <= today:
        return [f"expired_at geçmiş ya da bugün ({end})"]
    if end > today + dt.timedelta(days=TRIVY_MAX_DAYS):
        return [f"expired_at {TRIVY_MAX_DAYS} günden ileri ({end})"]
    return []


def trivy_ignore_problems(text: str, today: dt.date) -> list[str]:
    """ADR-079 ek 1 kural 1–2: yalnızca `vulnerabilities`; her satırda id, statement, expired_at; bitiş bugünden sonra
    (bitiş günü dahil değil) ve bugünden en çok 45 gün sonra; purls / paths ya da `Daraltılamaz: ` önekli gerekçe."""
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or set(data) != {"vulnerabilities"} or not isinstance(data["vulnerabilities"], list):
        return ["dosya yalnızca `vulnerabilities:` listesi olmalı"]
    problems = []
    for entry in data["vulnerabilities"]:
        vid = entry.get("id") if isinstance(entry, dict) else None
        label = vid or "?"
        if not isinstance(entry, dict):
            problems.append(f"{label}: satır sözlük değil")
            continue
        for field in ("id", "statement", "expired_at"):
            if not entry.get(field):
                problems.append(f"{label}: {field} eksik")
        problems += [f"{label}: {p}" for p in _end_date_problems(entry.get("expired_at"), today)]
        narrowed = entry.get("purls") or entry.get("paths")
        statement = str(entry.get("statement") or "")
        if not narrowed and not (statement.startswith(NO_NARROWING) and statement[len(NO_NARROWING):].strip()):
            problems.append(f"{label}: purls / paths yok ve statement `{NO_NARROWING}` önekiyle başlamıyor")
    return problems


def test_trivy_ignore_file_follows_adr079_annex1():
    text = TRIVY_IGNORE.read_text(encoding="utf-8")
    assert NO_NARROWING in text, "dosya başlığı daraltılamaz önekini anlatmalı"
    assert trivy_ignore_problems(text, dt.datetime.now(dt.UTC).date()) == [], "istisnayı kapat ya da TL uzatsın"


def _entry(**fields) -> str:
    base = {"id": "CVE-2026-1", "purls": ["pkg:deb/debian/zlib1g"], "statement": "yukarı akış bekliyor; 1.3.2 ile",
            "expired_at": "2026-12-31"}
    base.update(fields)
    return yaml.safe_dump({"vulnerabilities": [{k: v for k, v in base.items() if v is not None}]})


def test_trivy_ignore_rules_have_red_examples():
    today = dt.date(2026, 12, 4)
    assert trivy_ignore_problems("vulnerabilities: []\n", today) == []
    assert trivy_ignore_problems(_entry(expired_at=str(today + dt.timedelta(days=45))), today) == []
    assert trivy_ignore_problems(_entry(expired_at=str(today + dt.timedelta(days=1))), today) == []
    assert trivy_ignore_problems(_entry(purls=None, paths=["usr/lib/x.so"]), today) == []
    assert trivy_ignore_problems(_entry(purls=None, statement="Daraltılamaz: purl yok; TL 2026-12-04"), today) == []
    for field in ("id", "statement", "expired_at"):                                         # eksik alan
        assert any(f"{field} eksik" in p for p in trivy_ignore_problems(_entry(**{field: None}), today)), field
    assert any("geçmiş" in p for p in trivy_ignore_problems(_entry(expired_at="2026-12-03"), today))
    assert any("geçmiş" in p for p in trivy_ignore_problems(_entry(expired_at=str(today)), today))  # gün başında düşer
    for bad in (20261231, "31.12.2026"):                                                     # tarih değil
        assert any("YYYY-AA-GG değil" in p for p in trivy_ignore_problems(_entry(expired_at=bad), today)), bad
    assert any("45 günden ileri" in p
               for p in trivy_ignore_problems(_entry(expired_at=str(today + dt.timedelta(days=46))), today))
    assert any("önekiyle" in p for p in trivy_ignore_problems(_entry(purls=None), today))   # öneksiz, daraltmasız
    assert any("önekiyle" in p for p in trivy_ignore_problems(_entry(purls=None, statement="Daraltılamaz: "), today))
    assert trivy_ignore_problems("misconfigurations: []\nvulnerabilities: []\n", today)


def test_trivy_ignore_file_only_in_image_scans():
    """Kural 3: iki imaj işi ve scan.sh imaj adımı `--ignorefile` geçirir; locks işi ve diğer adımlar geçirmez."""
    flag = "--ignorefile /cfg/trivyignore.yaml"
    flow = yaml.safe_load((INFRA_DIR.parent / ".github" / "workflows" / "security-nightly.yml").read_text(encoding="utf-8"))
    runs = {job: " ".join(str(s.get("run", "")) for s in spec["steps"]) for job, spec in flow["jobs"].items()}
    assert flag in runs["images"] and '"$PWD/security:/cfg:ro"' in runs["images"]
    assert flag in runs["own-images"] and '"$PWD/infra/security:/cfg:ro"' in runs["own-images"]
    assert "ignorefile" not in runs["locks"]
    scan = (INFRA_DIR / "security" / "scan.sh").read_text(encoding="utf-8")
    steps = {chunk.split('"', 1)[0]: chunk for chunk in scan.split('step "')[1:]}
    image_steps = [name for name, body in steps.items() if "ignorefile" in body]
    assert len(image_steps) == 1 and image_steps[0].startswith("Trivy: imajlar") and flag in steps[image_steps[0]]
    assert '"$ROOT/infra/security:/cfg:ro"' in steps[image_steps[0]]
