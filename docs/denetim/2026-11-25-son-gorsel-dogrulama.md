# SON görsel doğrulama (yönetici kaydı, frontend-engineer raporlarından, 2026-11-25)

Ortam: yerel yığın (portal.localhost), imajlar ilgili commit'ten kuruldu; F2 / V4 sonrası ekranlar yığın a0380288'e
yeniden kurulup göç 0112 koşulduktan sonra. Ekran görüntüleri oturum geçici dizininde (`scratchpad/fe/vis/`).

| Adım | Ekranlar | Genişlik | Sonuç |
|---|---|---|---|
| F0 | kullanıcılar, davet rol seçimi, analitik kullanıcılar | 1440 | iki panel aynı rol etiketi |
| F2 | görüşme listesi ton süzgeci (`?sentiment=positive` 200, boş durum), ses tasarla paneli | 1440, 390 | taşma yok; konsol temiz (yığın öncesi eski 422/500 kayıtları hariç) |
| F4b | dil EN, sohbet geri bildirim, açık tema | 1440 | — |
| F4c | kural düzenleyici, kural kanal, MCP bağlantı formu (kimlik), REST elle / POST | 1440, 390 | MCP "Hazır sistemler" 390'da 453 px taşma (önceden var; İleride) |
| F4d | analitik (7 gün → `?range=7d`), ayarlar | 1440 | — |
| F4e | görev formu (yazma kipi yardım metni), koruma kuralı eylem önizlemesi (200, kaydedilmedi), sihirbaz taslağı geri gelir | 1440 | — |

Dosyalar: f0-analitik-kullanicilar-1440.jpg f0-davet-rol-1440.jpg f0-kullanicilar-1440.jpg f2-gorusme-listesi-1440.jpg f2-gorusme-listesi-390.jpg f2-ses-tasarla-1440.jpg f2-ton-positive-422-eski-backend-1440.jpg f2-v4-aday-uret-speech-disabled-1440.jpg f2-v4-ses-tasarla-390.jpg f2-v4-ton-positive-200-1440.jpg f2-v4-ton-positive-200-390.jpg f4b-dil-en-1440.jpg f4b-sohbet-geri-bildirim-1440.jpg f4b-tema-acik-1440.jpg f4c-kural-duzenleyici-1440.jpg f4c-kural-duzenleyici-390.jpg f4c-kural-kanal-390.jpg f4c-mcp-form-390.jpg f4c-mcp-form-kimlik-1440.jpg f4c-rest-elle-390.jpg f4c-rest-yontem-post-390.png f4d-analitik-1440.jpg f4d-ayarlar-1440.jpg f4e-gorev-formu-yazma-1440.jpg f4e-koruma-eylem-onizleme-1440.jpg f4e-sihirbaz-taslak-geri-1440.jpg 

## Görülmeyen (TL kararı `2026-11-25-tl-karar-son-gorsel.md`, sunucu provasına)
F2 tını seçimi ve kaydetme; F4e değerlendirme paneli; F4d operatör kurum sayfası.
