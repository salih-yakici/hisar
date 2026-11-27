# GS Faz 2 — teslim kapısı şartı 1: tarayıcı doğrulaması (yönetici kaydı)

Tarih: 2026-11-27 · HEAD d94abbdf · yerel `portal` ve `portal-api` imajları bu HEAD'den yeniden derlendi
(`docker compose --profile app up -d --build portal portal-api`), http://portal.localhost:8088, demo kurumu
(deneme-1884ab, TL girişi).

## Sihirbaz › Yetenekler (memnuniyet şablonundan, `?template=satisfaction-survey`)

1440×900:
- Şablondan açılınca ses kanalı açık; devir cümlesi ve kontrol listesinin üç maddesi şablondan geldi (hat sonu YÜKSEK 1
  kapandı). "Görüşme sonucunu kaydet" kartı açık: şema adı `memnuniyet-anketi`, beş alan, kayıt koşulu `anket_onayi` =
  `evet`.
- Anahtar kapatılınca "Kapalı: alanlar saklanır ama görüşmelerde sonuç kaydedilmez." notu ve alan satırları görünür
  kaldı (YÜKSEK 2 (a)).
- Kayıt koşulu `genel_puan`, değer `11` → İleri: alanın altında "Koşulun değerini alanın değerlerinden seç."; adım
  ilerlemedi (ORTA).
- Hata varken ses kanalı kapatıldı: kartın yerinde `role="alert"` "Görüşme sonucu şemasında hata var: düzeltmek için ses
  kanalını aç." (YÜKSEK 2).

390×844:
- Kart tek sütun; `scrollWidth` 390 = `innerWidth` (yatay kaydırma yok); koşul hatası alanın altında okunur.
- Yardım metni "Satır başına bir seçenek (2–20)." (yer tutucudan).

Klavye (390×844): odak "Görüşme sonucunu kaydet" anahtarından Tab ile sırayla şema adı → alan adı → tür; odaktaki
öğede `:focus-visible` ve 3 px halka (`box-shadow … 0px 0px 0px 3px`), ekran görüntüsünde görünür.

## Analitik › Sesli görüşmeler

Yerelde sesli görüşme yok: sayfa boş durumu ("Bu dönemde sesli görüşme yok …" + Playground'a git) 1440'ta görüldü;
görüşme listesi, CSV düğmesi ve detaydaki sonuç bölümü ekrana gelmiyor. Yerel görüşme üretme denemesi geçit hatasıyla
durdu; TL kararıyla bu kısımlar bileşen testleriyle kapalı sayıldı (kayıt `2026-11-27-tl-karar-gs-teslim-tarayici.md`).

Kod değişmedi (doğrulama sırasında düzeltme yapılmadı).
