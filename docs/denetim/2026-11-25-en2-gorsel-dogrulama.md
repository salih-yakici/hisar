# EN2 3h / 3i görsel doğrulama (yönetici, 2026-11-25)

Bağlam: EN2 teslim kapısı bulgu 1. Ortam: yerel yığın, portal konteyneri HEAD 34ae74bc derlemesiyle yeniden kuruldu
(`docker compose … up -d --build portal`), http://portal.localhost:8088. Yerelde gerçek akışla açılan test kurumu
`en2-gorsel` (kayıt → Mailpit doğrulama → `make tenant-approve`; TL izniyle, yalnızca yerel). Uygulama içi tarayıcı,
1440×900 ve 390×844.

| Ekran | 1440×900 | 390×844 | Klavye / not |
|---|---|---|---|
| 3h — sihirbaz › Yetenekler › Arama kipi (Dokümanlarda ara seçili) | Sıra Gerektiğinde ara (Önerilen rozeti) · Model karar versin · Her soruda ara; varsayılan Her soruda ara seçili; metinler aynı | Taşma yok, aynı sıra | Fare seçimi değiştiriyor; ArrowDown (DOM keydown) auto → always seçimi taşıyor. Otomasyonun `key` eylemi odağı taşıdı, seçimi değil (Radix ok tuşu algısı); seçim mantığı DOM olayıyla doğrulandı |
| 3i — Koruma › Kurumunun kuralları | Kelime / ifade ve Kalıp düğmeleri; etiket, yer tutucular, yardım ("MÜŞ-#### → MÜŞ-7777") aynı | Taşma yok (scrollWidth 390) | Tab + Enter ile Kalıp seçildi: `aria-pressed`, değer alanı `maxLength` 40, JetBrains Mono |
| 3i — Skill › Yeni › Alt görevde görebileceği araçlar | Altı kapsam (Belgeler, Kod çalıştırma, Web tarayıcısı okuma / onaylı yazma, Bağlı sistemler okuma / onaylı yazma) | Taşma yok | — |
| 3i — API anahtarları › Webhook bildirimleri | Olaylar Onay bekliyor · Tamamlandı · Başarısız, üçü seçili (K12) | Taşma yok | — |
| 3i — MCP › Bağlantı ekle › REST API › OpenAPI metni (3 işlemli örnek) | okuma satırı: Okuma / Yazma · onaylı / Yıkıcı · açılamaz; yazma satırı: Yazma · onaylı / Yıkıcı · açılamaz; DELETE satırında seçim yok | İşlem kartları sığıyor | Diyalogda 16 px yatay taşma: OpenAPI kaynak alanı (fieldset + textarea, `api-connect-form.tsx`, son değişiklik DZ5 ece7743d) — EN2 dışı, mevcut sorun |
| 3i — Operatör konsolu › Kurumlar süzgeci | Görülmedi | Görülmedi | Operatör girişi parola + TOTP (TL hesabı, docs/18); kanıt `tenants-panel.test.ts` (küme, rank sırası) ve `ops/status.ts` STATUS satırları |

Konsol / ağ hatası gözlenmedi. Test kurumu ve hesabı yereldedir; kimlik bilgisi depoda değil, oturum geçici dizininde.
