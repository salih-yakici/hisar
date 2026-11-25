# Yönetici kararı eki — SON: iki kaydın seçenekleri ve türü (2026-11-25)

Bağlam: hat sonu reviewer (altyapı / belge turu, ORTA) — `docs/denetim/README.md` (A1, § 10i) kayıtta seçenekler ve
ADR-098 ek 5 madde 1 türünü istiyor; iki kayıtta eksikti. Kayıtlar commit'li olduğu için bu ek yazıldı.

## 1. `2026-11-25-yonetici-karar-son-f4b-session-state.md` (fd919593)

- Seçenekler: (a) `lib/session-state.ts:22` girdisini F4b'de, üç çağıranının dosyalarına (F4e alanı) dokunarak kapatmak;
  (b) girdiyi üç çağıranıyla birlikte F4e'ye taşımak; (c) TL'ye sormak.
- Seçilen: (b). Tür: hat içi sıra (aynı sahip frontend-engineer, aynı plan kalemi "`as` tabanı 0", toplam yer sayısı
  değişmez; F4b 23→22, F4e 27→28). Davranış, sözleşme ve dosya sahipliği değişmez.
- Sınır notu: dosyanın F4b alanından F4e'ye geçmesi kapsamın adımlar arasında taşınmasıdır; denetmen teslim kapısında
  ek 5 madde 1 içinde olup olmadığına karar verir.

## 2. `2026-11-25-yonetici-karar-son-v4-docs03.md` (f8e07d21)

- Seçenekler: (a) üç portal satırını V4 commit'inde voice-engineer günceller; (b) X1'e eklemek (public-api-engineer;
  portal bölümü onun sahipliğinde değil); (c) ayrı adım / TL'ye sormak.
- Seçilen: (a). Tür: madde 1'in sayılı türlerinden çok §13'ün zaten istediği kuralın uygulanması (alan belgesi kodla
  aynı commit'te, değişen kodun sahibince); davranış ve sözleşme değişmez. Denetmen türü teslim kapısında değerlendirir.
- Kayıttaki "duru.yaml" maddesi karar değil, V4'ün sapma notudur (reviewer V3 ORTA bulgusunun kapanışı).

## 3. Not: ac990fc3 (X1 artığı)

`backend/tests/core/test_urls.py:37` yorumu, dosyanın sahibi platform-engineer tarafından commit'lendi (yönetici
görevlendirmesi); yalnızca yorum, `Bağlı dosya:` / `TL istisnası:` gerekmez.
