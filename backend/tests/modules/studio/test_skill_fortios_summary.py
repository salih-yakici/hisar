"""vulnerability-impact-analysis skill'inin betiği (SV): yedek ayrıştırma ve sınıflama; sandbox'taki gibi ayrı süreçte."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[4] / "catalog" / "skills" / "vulnerability-impact-analysis" / "scripts"
          / "fortios_summary.py")


def backup(host: str, version: str, ssl: str, web: str = "disable") -> str:
    return f"""#config-version=FGT60F-{version}-FW-build1517-230606:opmode=0:vdom=0:user=admin
config system global
    set hostname "{host}"
end
config system interface
    edit "wan1"
        set ip 198.51.100.10 255.255.255.248
        set role wan
    next
    edit "internal"
        set ip 10.10.1.1 255.255.255.0
        set role lan
    next
end
{ssl}
config vpn ssl web portal
    edit "full-access"
        set tunnel-mode enable
        set web-mode {web}
    next
end
"""


WAN = 'config vpn ssl settings\n    set status enable\n    set source-interface "wan1"\nend'
LAN = 'config vpn ssl settings\n    set source-interface "internal"\nend'
OFF = 'config vpn ssl settings\n    set status disable\n    set source-interface "wan1"\nend'


def test_classifies_backups_by_version_and_exposure(tmp_path):
    text = "".join([backup("IST-FW01", "7.2.5", WAN), backup("ANK-FW01", "7.0.12", WAN, web="enable"),
                    backup("IZM-FW01", "7.2.5", OFF), backup("BRS-FW01", "6.0.17", LAN),
                    backup("ADA-FW01", "7.2.7", WAN), backup("KOC-FW01", "7.4.1", "")])
    src = tmp_path / "yedekler.txt"
    src.write_text(text, encoding="utf-8")
    out = tmp_path / "cikti" / "etki.json"
    r = subprocess.run([sys.executable, str(SCRIPT), str(src), "--affected", "7.4.0-7.4.2,7.2.0-7.2.6,6.0.*",
                        "--json", str(out)], capture_output=True, text=True, check=True)
    rows = {row["device"]: row for row in json.loads(out.read_text(encoding="utf-8"))}
    assert {k: v["status"] for k, v in rows.items()} == {
        "IST-FW01": "AÇIK RİSK", "ANK-FW01": "ETKİLENMİYOR", "IZM-FW01": "ÖZELLİK KAPALI",
        "BRS-FW01": "İÇ AĞDA AÇIK", "ADA-FW01": "ETKİLENMİYOR", "KOC-FW01": "ÖZELLİK KAPALI"}
    assert rows["IST-FW01"]["internet_exposed"] == "evet" and rows["ANK-FW01"]["web_mode"] == "açık"
    assert "Toplam cihaz: 6" in r.stdout and "AÇIK RİSK: 1" in r.stdout and "Etkilenen sürümde: 4" in r.stdout


def test_without_ranges_only_summarizes(tmp_path):
    src = tmp_path / "a.conf"
    src.write_text(backup("IST-FW01", "7.2.5", WAN), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(src)], capture_output=True, text=True, check=True)
    assert "status" not in r.stdout and "| IST-FW01 | FGT60F | 7.2.5 | açık | wan1 | evet | kapalı |" in r.stdout


def test_no_backup_is_an_error(tmp_path):
    src = tmp_path / "bos.txt"
    src.write_text("merhaba", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(src)], capture_output=True, text=True)
    assert r.returncode == 1 and "Yedek bulunamadı" in r.stderr


def test_demo_pack_gives_documented_result(tmp_path):
    """docs/demo/veri/bt (SV): README'deki beklenen sonuç veriyle tutarlı kalsın (9 etkilenen / 3 açık / 6 kapalı)."""
    pack = SCRIPT.parents[4] / "docs" / "demo" / "veri" / "bt" / "fortigate-yedekleri.txt"
    out = tmp_path / "etki.json"
    subprocess.run([sys.executable, str(SCRIPT), str(pack), "--affected",
                    "7.4.0-7.4.2,7.2.0-7.2.6,7.0.0-7.0.13,6.4.0-6.4.14,6.2.0-6.2.15,6.0.*", "--json", str(out)],
                   capture_output=True, text=True, check=True)
    rows = json.loads(out.read_text(encoding="utf-8"))
    risky = sorted(r["device"] for r in rows if r["status"] == "AÇIK RİSK")
    assert len(rows) == 14 and risky == ["ADA-FW01", "ANK-FW01", "IZM-FW01"]
    assert sum(r["status"] == "ÖZELLİK KAPALI" for r in rows) == 6
    assert next(r for r in rows if r["device"] == "IZM-FW01")["web_mode"] == "kapalı"


def test_prints_summary_block_for_cards_when_ranges_given():
    """Özet kartları (result-summary): sayıları betik basar."""
    script = next(Path(__file__).resolve().parents[4].glob("catalog/skills/vulnerability-impact-analysis/scripts/*.py"))
    data = Path(__file__).resolve().parents[4] / "docs/demo/veri/bt/fortigate-yedekleri.txt"
    ranges = "7.4.0-7.4.2,7.2.0-7.2.6,7.0.0-7.0.13,6.4.0-6.4.14"
    out = subprocess.run([sys.executable, str(script), str(data), "--affected", ranges],
                         capture_output=True, text=True, check=True).stdout
    block = out.split("```hisar-summary\n")[1].split("\n```")[0]
    assert [(c["label"], c["value"], c["tone"]) for c in json.loads(block)["cards"]] == [
        ("AÇIK RİSK", 3, "danger"), ("ÖZELLİK KAPALI", 6, "warning"), ("ETKİLENMİYOR", 5, "success")]
