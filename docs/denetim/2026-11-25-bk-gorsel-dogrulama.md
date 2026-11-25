# BK görsel doğrulama (yönetici kaydı, uygulayıcı raporlarından, 2026-11-25)

Ortam: yerel yığın, http://portal.localhost:8088, yerel test kurumu `en2-gorsel`; konteynerler değişiklikten sonra
`docker compose … up -d --build` ile yeniden kuruldu. Ölçüm: `document.documentElement.scrollWidth` ile clientWidth.

## Adım 17 (fa2fdd90, frontend-engineer)

| Ekran | 1440×900 | 390×844 |
|---|---|---|
| REST API bağla diyaloğu, OpenAPI metni (3 işlemli örnek) | belge 1440/1440, diyalog 671/671, açık ve koyu | belge 390/390, diyalog 389/389 (önceden 405/389), açık ve koyu; dört kaynak kipi 389/389 |
| Analitik çağrı listesi, dolu (sayfa içi geçici yanıt; kurumda kayıt yok) | 1440/1440, bölüm 446/446 | belge 390/390 (önceden 589/390), bölüm 358/358; uzun metin kesiliyor |
| MCP bağlantı listesi (geçici yanıt) | 1440/1440 | 390/390, açık ve koyu |

Klavye: diyalogda Tab sırası radyo → textarea → "İşlemleri göster", odak halkası görünür; çağrı listesinde `:focus-visible`.
Sapma (yönetici kararı): plan "tablo kabı overflow-x-auto" diyordu; liste tablo değil, kök neden ızgara öğesi
`min-width: auto` — `min-w-0` (adım 18 iletisinde "Sapma (adım 17)").

## Adım 19 (6c6f30d0, frontend-engineer) — spot kontrol 1440×900

Sohbet avatarı (hazır ton), Ayarlar › Roller › Atamalar, analitik kalite / memnuniyet karşılaştırması ("puan fark",
"uyumlu" dalları geçici yanıtla); yatay taşma yok. Görülemeyen: yüklenmiş avatar ve rol engel iletisi (kurumda veri yok).

## Adım 14 (a5a8cbef, platform-engineer) — spot kontrol 1440×900

Kurumda Sohbet'ten bir test sorusu gönderildi (veri için). Kanal grafiği bugünkü koşuyu 25 Kas'ta, ısı haritası
Çarşamba kurum saatiyle 14:00–16:00 hücresinde gösteriyor; analitik uçları 200. Ekran görüntüleri oturum geçici dizininde
(`scratchpad/bk3/bk14-kanal-grafigi-1440x900.jpg`, `bk14-isi-haritasi-1440x900.jpg`).

## Görülmeyen

Operatör konsolu ekranları: BK adım 21 yerel test operatörünü kurdu (`make kc-operator-test`); tarayıcı paneline
panodan yapıştırma çalışmadığı için giriş TL ya da ilgili ajan tarafından yapılacak (karar (a)). BK operatör ekranlarının
görünümünü değiştirmedi (adım 6 yalnızca CLI).
