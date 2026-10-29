"""zafiyet-etki-analizi skill'inin betiği (SV): yedek ayrıştırma ve sınıflama; sandbox'taki gibi ayrı süreçte."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[4] / "catalog" / "skills" / "zafiyet-etki-analizi" / "scripts"
          / "fortios_ozet.py")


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
    r = subprocess.run([sys.executable, str(SCRIPT), str(src), "--etkilenen", "7.4.0-7.4.2,7.2.0-7.2.6,6.0.*",
                        "--json", str(out)], capture_output=True, text=True, check=True)
    rows = {row["cihaz"]: row for row in json.loads(out.read_text(encoding="utf-8"))}
    assert {k: v["durum"] for k, v in rows.items()} == {
        "IST-FW01": "AÇIK RİSK", "ANK-FW01": "ETKİLENMİYOR", "IZM-FW01": "ÖZELLİK KAPALI",
        "BRS-FW01": "İÇ AĞDA AÇIK", "ADA-FW01": "ETKİLENMİYOR", "KOC-FW01": "ÖZELLİK KAPALI"}
    assert rows["IST-FW01"]["internete_acik"] == "evet" and rows["ANK-FW01"]["web_modu"] == "açık"
    assert "Toplam cihaz: 6" in r.stdout and "AÇIK RİSK: 1" in r.stdout and "Etkilenen sürümde: 4" in r.stdout


def test_without_ranges_only_summarizes(tmp_path):
    src = tmp_path / "a.conf"
    src.write_text(backup("IST-FW01", "7.2.5", WAN), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(src)], capture_output=True, text=True, check=True)
    assert "durum" not in r.stdout and "| IST-FW01 | FGT60F | 7.2.5 | açık | wan1 | evet | kapalı |" in r.stdout


def test_no_backup_is_an_error(tmp_path):
    src = tmp_path / "bos.txt"
    src.write_text("merhaba", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(src)], capture_output=True, text=True)
    assert r.returncode == 1 and "Yedek bulunamadı" in r.stderr
