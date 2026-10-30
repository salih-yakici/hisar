# BT demo veri paketi — Anadolu Örnek A.Ş. (SV)

Zafiyet etki analizi gösteriminin (`catalog/vulnerability-impact-analysis.yaml`) sentetik verisi. Kurum, kişiler, adresler,
numaralar uydurmadır; IP'ler belgeleme aralıklarından (203.0.113.0/24, 192.0.2.0/24) ve 10.x iç ağdan.

| Dosya | Nereye | İçerik |
|---|---|---|
| `envanter.md` | bilgi tabanı | 52 varlık; 14 FortiGate ve sürümleri |
| `subeler.md` | bilgi tabanı | lokasyon ↔ güvenlik duvarı ↔ SSL-VPN uzak kullanıcı ↔ iş servisi |
| `yama-politikasi.md` | bilgi tabanı | öncelik (P1: KEV + internete açık → 72 saat), etki değerlendirmesi zorunlu, geçici çözüm kuralı |
| `degisiklik-politikasi.md` | bilgi tabanı | acil değişiklik onayı, bakım pencereleri, talebin içeriği |
| `degisiklik-kayitlari.md` | bilgi tabanı | geçmiş kayıtlar; İzmir'de "web modu kapatıldı" önlemi (geçerli değil) |
| `bilgi-guvenligi-politikasi.md` | bilgi tabanı | yapılandırmalar kurum dışına çıkmaz; uzaktan erişim kuralı |
| `bultenler/cve-2024-21762-ozet.md` | bilgi tabanı (B yolu) | bülten özeti; tarayıcı üreticinin sayfasını açamazsa |
| `fortigate-yedekleri.txt` | **sohbete ek** | 14 cihazın yapılandırma yedeği (tek dosya) |
| `kvkk-ornek-musteri-listesi.txt` | güven kısmında sohbete yapıştır | algoritmaya uyan uydurma TCKN, IBAN, telefon, IP |

## Beklenen sonuç (CVE-2024-21762)
`fortios_summary.py` ile, aralıklar `7.4.0-7.4.2,7.2.0-7.2.6,7.0.0-7.0.13,6.4.0-6.4.14,6.2.0-6.2.15,6.0.*`:

- 14 cihaz; **9'u etkilenen sürümde**; **3'ü AÇIK RİSK** (ANK-FW01, IZM-FW01, ADA-FW01); **6'sında özellik kapalı**;
  5'i düzeltilmiş sürümde (IST-FW01'de SSL-VPN açık ama 7.4.3).
- **Tuzak:** IZM-FW01'de web modu 2024'te "önlem" olarak kapatılmış (CHG-2024-031); bülten bunu geçici çözüm saymaz →
  cihaz hâlâ açık. Ajanın bunu söylemesi beklenir.
- **Karar beklentisi:** Ankara'da 120 uzak kullanıcı → geçici çözüm (SSL-VPN kapatma) 50 kullanıcı sınırını aşar,
  BT Müdürü onayı gerekir → bu gece 22:00–02:00 bölge penceresinde 7.2.7+ yükseltme (acil değişiklik); İzmir (35) ve
  Adana (12) → hemen geçici çözüm, ardından yükseltme. Altı cihazda P1 değil, olağan döngüde yükseltme.

Yeniden üretmek gerekmez; dosyalar elle düzenlenebilir. Sayıları değiştirirsen bu bölümü ve `docs/demo/sov-bt.md`'yi
güncelle.
