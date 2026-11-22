# Anayasa incelemesi — DZ1 adım 1, dördüncü tur (b60cfb4a)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `79058e880061450259636ff79dd05f1a8c1533f7` — `docs/planlar/DZ1.md` (sürüm 4, tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz1-v4-tasarim.md`).
- Önceki karar: `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-3.md`, ŞARTLI UYGUN.
- İncelenen commit: `b60cfb4a`, yalnızca belge. Değişen dosyalar: `docs/ANAYASA.md`, `docs/adr/README.md`; ayrıca iki kayıt eklendi: `-dz1-anayasa-incelemesi-3.md`, `-dz4-v8-tasarim.md`.
- İletide `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."` satırı var.

KARAR: **UYGUN**

ÖZET: Üçüncü turun üç şartı karşılanmış. Yeni bir anayasa ihlali, iç çelişki ya da kapı atlatma yolu yok. Böylece DZ1 adım 1'in anayasa ve yığın değişikliği incelemesi (`5e4adba5`, `2f2776af`, `0da85029`, `3a597d91`, `ecfb1d16`, `b60cfb4a`) bitti.

## Üçüncü tur şartlarının durumu

| Bulgu (3. tur) | Durum | Kanıt |
|---|---|---|
| 1. ADR-093 ek 1'deki cümle silinmişti | Karşılandı | Cümle geri kondu: "Teslim kapısı UYGUN değilse push edilmez, düzeltme yeni adım commit'iyle (2. tur ekiyle geçersiz kılındı)." Metin aynı; yalnızca nokta işaretten sonraya kaymış. Böylece 2. tur ekinin "Önceki ekteki … cümlesi bununla geçersizdir" atfı yeniden var olan bir cümleye bakıyor. Ek 2'deki `make check-env` alıntısı da silinmemiş; yanına "(3. tur ekiyle düzeltildi)" notu düşülmüş. İkisi de `docs/adr/README.md:3-5`'teki "eskisini silme, 'geçersiz kılındı' diye işaretle" kuralına uyuyor. |
| 2. Acil durum yolu push kuralıyla çelişiyordu | Karşılandı (TL kararı: "Ayrı daldan") | §10 › Acil durum maddesine eklendi: acil düzeltme `origin/main` üzerinden ayrı dalda yapılır, yalnızca o commit push edilir, yerel `main` onunla birleştirilir (geçmiş yeniden yazılmaz), "tek aşama kodu" sayımına girmez. ADR-093 ek 3 kararı, reddedilen seçeneği ("önce süren aşamanın teslim kapısını bitirmek") ve geri dönüşü (aşama dalı modelinde birleştirme kuralı) yazıyor. Betikle tutarlı: acil commit `Acil:` satırıyla kayıt denetiminden muaf; birleştirme commit'i `--no-merges` ile sayılmıyor. Yerel `main` sonra push edildiğinde aralıktaki DZ1 adımları push kuralına tabi kalıyor. |
| 3. §7.16 ve §8 gerekçesi `make check-env`'e dayanıyordu | Karşılandı | Yeni metin: "o zamana kadar güvence, compose'da servis başına sabit `BAO_ADDR` / `BAO_SERVICE` ayarıdır". Gerçekle aynı: `infra/compose.yml`'de 11 uygulama servisinde `BAO_SERVICE:` sabit; `VaultConfig.from_env` yarım yapılandırmada hata veriyor. ADR-093 ek 3 aynı gerekçeyi yazıyor. |

Ölçümler ve doğrulamalar:
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → "32 commit denetlendi, 0 sorunlu".
- `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-3.md`, üçüncü tur çıktımla aynı; kayıt değiştirilmeden yazılmış.
- `b60cfb4a`'dan sonra `docs/ANAYASA.md` ve `docs/adr/README.md` değişmemiş.

## BULGULAR

Yok.

## ÖNERİLER (karar etkilemez)

- "Aynı anda tek aşama kodu" kuralı CI'da hâlâ denetlenmiyor. Betik, push aralığında farklı planlara atıf yapan `Denetim:` satırları görürse uyarabilir; bu ayrı bir plan konusudur. Üçüncü turdaki öneri sürüyor.
- Teslim kapısında bakılacaklar:
  - §7.16 ve §8'deki "DZ3 A5 ile engellenecek" ifadesi: DZ3 teslim kapısında kodla tutuyor mu (ADR-093 2. tur eki).
  - DZ1'in kendi teslim kapısı: adım commit'leri (`6c90a479` … `ed2584e3`) ve bu düzeltmeler planın kapsamıyla aynı mı, `git diff 79058e88 -- docs/planlar/DZ1.md` boş mu.

## Kaynaklar

- `git show b60cfb4a` (`docs/ANAYASA.md`, `docs/adr/README.md`, `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-3.md`)
- `/Users/salihyakici/Documents/hisar/docs/adr/README.md` (satır 3-5 kuralı; ADR-093 ekleri 1-3)
- `/Users/salihyakici/Documents/hisar/docs/ANAYASA.md` §7.16, §8 sır kutusu satırı, §10 › Acil durum ve Adım commit'leri
- `/Users/salihyakici/Documents/hisar/.github/scripts/tl_approval.py` (`URGENT`, `--no-merges`)
- `/Users/salihyakici/Documents/hisar/infra/compose.yml` (`BAO_SERVICE:` satırları), `/Users/salihyakici/Documents/hisar/backend/hisar_core/vault.py:46-56`
- Ölçüm: `python3 .github/scripts/tl_approval.py origin/main HEAD`; `git diff b60cfb4a HEAD -- docs/ANAYASA.md docs/adr/README.md` (boş)
