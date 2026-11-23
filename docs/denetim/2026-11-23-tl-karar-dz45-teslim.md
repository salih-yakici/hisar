# TL kararları — DZ4 + DZ5 teslim kapısı bulguları (2026-11-23)

Kaynak: `docs/denetim/2026-11-23-dz4-dz5-teslim.md` (UYGUN DEĞİL). TL, ana oturumun soru kartında seçti:

| Bulgu | Soru | TL kararı (seçilen seçenek, aynen) |
|---|---|---|
| 1 | §4 katman listesi anayasa değişikliği olmadan genişlemiş (`hisar_core.digest` domain'de, `RateBucket` / `PER_*` services'te) | "Anayasaya yaz (Önerilen)" |
| 2 | `hisar_core.json_values` domain'de izinli değil, daraltıcı ~17 dosyaya kopyalanmış | "Domain'e izin ver (Önerilen)" |
| 6 | Hazır tip tanımı olmayan 5 dosya pyright strict dışında | "Standart kipte kalsın (Önerilen)" |

Bulgu 6 kapsamı: `hisar_core/objectstore.py`, `modules/studio/adapters/avatar_image.py`,
`modules/harness/adapters/simple_eval_calculator.py`, `modules/sandbox/adapters/k8s_cluster.py`,
`apps/sandbox_service/dependencies.py` pyright standart kipte kalır (hata tabanı 0); yeni tip saplama bağımlılığı
eklenmez (§8 değişmez). Dosya strict'e ancak kütüphane tip tanımı yayımlarsa ya da dış sınır ayrı adaptöre
alınırsa girer.

Bulgu 1–2 anayasa metni: ANAYASA §4 katman tablosu ve ADR-094 ek 7; teslim kapısından önce anayasa değişikliği
incelemesi. Bulgu 3–5 plan adımlarının tamamlanmasıdır (DZ5 adım 7, 11; DZ4 adım 6); yeni karar gerektirmez.

## Görsel onay (teslim kaydı "Görsel" maddesi)

DZ5 tasarım tokenleri (yazı ölçeği `text-2xs` / `text-code`, `on-media` / `scrim` / `logo-plate` / `on-light`, diyalog
yüksekliği) sonrası ekran görüntüleri TL'ye gönderildi (yerel, sahip hesabı, koyu tema): analitik, panel, asistanlar
1440×900; MCP bağlantı satırları ve silme onay diyaloğu 390×844 (yatay kaydırma yok, düğmeler alt satıra geçiyor).
Dosyalar: ana oturum scratchpad'i `shots/dz45/`. TL kararı (2026-11-23): "uygun."
