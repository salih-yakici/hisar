# GS — dış sözleşme onayı eki, şart 4 yeniden onayı (public-api-engineer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: plan sürüm 7 (df5eeb08) §7 ve adım 1c, docs/03 `reason` cümlesi

---

Dış sözleşme onayı eki: GS, şart 4'ün yeniden onayı (public-api-engineer)

KARAR: VAR. Şart 4 aşağıdaki cümleyle değişir. Altta iki not var; ikisi de onaya bağlı şart değildir.

Kaynaklar:
- docs/denetim/2026-11-27-gs-dis-sozlesme-api.md: şart 4 ve karar maddesi 6.
- docs/denetim/2026-11-27-gs-security-veto.md: şart 2.
- docs/planlar/GS.md @ df5eeb08: §7 ve adım 1c.
- Çalışma ağacındaki docs/03 › Görüşme sonucu (satır 1791–1794).
- backend/modules/studio/contract/outcome.py, satır 141–209 (bugünkü `reason` üreticileri).

1. Şart 4'ün bu yönde değişmesi: onay.
- İlk kayıtta "görünebilir" dememin nedeni, belgeyi o günkü koda hizalamaktı. Gerekçem şuydu: sayı ve tarih `ok` durumda da maskesiz dönüyor.
- Security şart 2 bu gerekçeyi geçersiz kılıyor. `invalid` değer, ADR-100 md. 3'e göre kayda geçmemesi gereken değerdir. Üstelik `ok` değerden farklı olarak alanın anlamına uymaz. Örnek: 0–10 aralıklı alana yazılmış kimlik ya da telefon numarası, ya da doğum tarihi. Bu değeri `reason` üzerinden dışarı vermek ADR-100 ile çelişir. Dış sözleşmede daha sıkı güvence doğru yöndür.
- Koddaki öteki nedenler de değer taşımıyor: "tam sayı değil", "tutar değil", "boş", "metin değil", "evet / hayır değil", iki biçim nedeni ve "listede yok".
- Bugünkü kodda değer sızdıran yerler planın adıyla saydığı üç yer: `_in_range` (integer ve money ortak), `_day_offset` (date ve datetime ortak) ve mesai. Liste tam.
- `uzunluk N > M` kalabilir. İçerik değil, yalnızca karakter sayısı taşır. Bunun belgede açıkça yazılması gerekir (cümle aşağıda).

2. docs/03 için tam cümle önerisi. Satır 1791–1794'teki paragrafın yerine geçer:

> Durum `ok` değilse `value` ve `turn` `null`. `reason` her alanda vardır, `invalid` dışında `null`; insan okuması içindir, metni sözleşme değildir — makine kararı `status` ile verilir. `reason` reddedilen değeri taşımaz; yalnızca kuralı söyler (ör. izin verilen aralık, tarih aralığı, mesai saatleri); `text` alanında reddedilen metnin içeriği değil yalnızca uzunluğu ve sınırı görünür. Metin değişebilir; reddedilen değerin `reason`'da görünmemesi değişmez. `turn` görüşme dökümündeki tur numarasıdır (0'dan, görüşme detayındaki döküm ve kontrol listesi `turn`'üyle aynı taban).

- Plandaki kısa cümle ("`reason` reddedilen değeri taşımaz; yalnızca kuralı söyler") bu metnin içinde aynen duruyor.
- Ek cümleler iki boşluğu kapatıyor: uzunluk istisnasının açıkça yazılması ve güvencenin metin serbestliğinden ayrılması.

3. `reason` serbest metin kalırken bu güvence tutarlı mı: evet.
- "Metni sözleşme değil" demek, biçimin ve sözcüklerin değişebileceği anlamına gelir. İstemci `reason`'ı ayrıştırmaz. Hata gövdesindeki `message` ile aynı statüdedir.
- "Reddedilen değeri taşımaz" ise metnin biçimi değil, içeriği üzerine olumsuz bir güvencedir; gizlilik özelliğidir.
- İkisi farklı eksenlerde, çelişmez. Önerdiğim cümledeki "Metin değişebilir; … görünmemesi değişmez" bunu açıkça ayırıyor.
- Testler de buna göre kurulmalı. Kesin metin değil, özellik sabitlenmeli:
  - Studio birim testi (adım 1c, platform-engineer): reddedilen sayı, tarih ve saat `reason` dizgisinde geçmez.
  - Dış API sözleşme testi (adım 3, `backend/tests/db/test_call_outcomes_api.py`, voice-engineer yazar, ben onaylarım): `invalid` alanın `reason`'ı `str` ve boş değil, ve modelin döndürdüğü reddedilen değeri içermiyor. Kesin metne `assert` yazılmasın; yazılırsa "metni sözleşme değil" ilkesi testte delinmiş olur.

4. Dış sözleşme değişiklikleri tablosuna satır: gerekmez.
- Uç yayımlanmadı. ADR-099 duyurusu yayımlanmış dış sözleşmenin değişmesi içindir. Burada docs/03 taslağı ve kod aynı GS hattında, adım 3'te ilk kez yayıma çıkıyor. Hiçbir dış istemci eski davranışı görmedi.
- Değişen şey `reason`'ın metnidir ve metin zaten sözleşme değildir. Kod, durum, alan ve değer kümesi değişmiyor.
- İlk kayıttaki karar ("değişiklik notu satırı gerekmez") aynen geçerli.
- Kapsam notu: adım 2d sunucuya dağıtıldıysa eski `statuses.reason` satırları değeri taşıyor olabilir. Bu bir dış sözleşme sorunu değil; veri ve gizlilik kapsamıdır, security şart 2'ye göre TL'nin kararıdır. Uç yayımlanmadığı için bu satırlar dışarıdan okunmuş değil.

Notlar (şart değil, adım 1c'de bakılsın):
- Tek taraflı kurallar: `min` ya da `max`, `min_days` ya da `max_days` tek başına olabilir (`_in_range` ve `_day_offset` `in` ile bakıyor). Aralık metni yalnızca tanımlı sınırı söylemeli, örneğin "aralık dışı (en az 0)". "en çok None" gibi bir çıktı olmamalı.
- Satır 326'daki kayıt koşulu hatası ("kayıt koşulunun değeri alana uymuyor ({reason})") dış yanıt değil. Portalda asistan tanımı doğrulanırken dönen 422'dir ve değeri yazarın kendisi vermiştir. Yeni metinlerle de anlamlı kalır, bu onayın kapsamında değil.

Özet satırları:
- Dış sözleşme: onay (şart 4, önerilen cümleyle).
- Değişiklik notu satırı: gerekmez. Uç yayımlanmadı; `reason` metni sözleşme değil, kod / durum / alan / değer değişmiyor.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md (satır 1791–1794)
- /Users/salihyakici/Documents/hisar/backend/modules/studio/contract/outcome.py (satır 141–144, 171–175, 196–202)
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md (§7, adım 1c)
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-dis-sozlesme-api.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-security-veto.md
- /Users/salihyakici/Documents/hisar/backend/tests/db/test_call_outcomes_api.py
