# Anayasa incelemesi — DZ1 adım 1, üçüncü tur (ecfb1d16)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `79058e880061450259636ff79dd05f1a8c1533f7` — `docs/planlar/DZ1.md` (sürüm 4, tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz1-v4-tasarim.md`). Önceki karar: `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-2.md`, ŞARTLI UYGUN. İncelenen commit: `ecfb1d16` (yalnızca belge: `docs/ANAYASA.md`, `docs/adr/README.md`, `docs/denetim/README.md`). İletide `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."` ve `Denetim: … @ 79058e88…` satırları var.

KARAR: **ŞARTLI UYGUN**

ÖZET: İkinci turun üç şartı ve iki önerisi metne işlenmiş. Kalan üç sorun küçük:
- ADR-093'ün ilk ekinden bir cümle silinmiş, yalnızca not düşülmemiş. ADR dosyasının kendi kuralına aykırı ve ikinci tur eki artık var olmayan bir cümleye atıf yapıyor.
- Yeni push kuralı acil durum yolunu tıkıyor.
- §7.16 ve §8, `make check-env`'in yapmadığı bir güvenceyi ona yüklüyor.

## İkinci tur şartlarının durumu

| Bulgu (2. tur) | Durum | Kanıt |
|---|---|---|
| 1. Paylaşılan `main`'de push, teslim kapısından geçmemiş başka aşamanın kodunu taşıyordu | Karşılandı (TL kararı (i)) | §10 › "Aynı anda tek aşama kodu" kuralı ve "push edilen aralıktaki her adım commit'inin aşaması teslim kapısından UYGUN almış olmalı" cümlesi var. ADR-093 2. tur ekinde gerekçe, reddedilenler ve geri dönüş yazılı. Bugünkü durum kurala uyuyor: `3a597d91..HEAD` aralığında kod alanına dokunan commit'lerin hepsi DZ1'e ait (`e1665a0a` B4, `28da69b9` B5, `ed2584e3` B6). DZ2–DZ5 yalnızca plan / kayıt commit'i. |
| 2. "UYGUN değilse … yeni adım commit'iyle" cümlesi UYGUN DEĞİL kuralını aşıyordu | Karşılandı (§10) | ŞARTLI UYGUN'da plan kapsamında yeni adım commit'leri, ardından yeni kayıtla yeniden teslim kapısı. UYGUN DEĞİL'de iş durur ve TL karar verir; plan değişecekse yeni sürüm, TL onayı ve tasarım kapısı; geri alma revert commit'iyle. Bu, §10'daki UYGUN DEĞİL kuralı ve §1.1 ile tutarlı. ADR tarafındaki sorun için bkz. bulgu 1. |
| 3. §7.16 ve §8 şimdiki zamanla yazılmıştı | Karşılandı | Artık "DZ3 A5 ile engellenecek". Parantez içindeki gerekçe için bkz. bulgu 3. |
| Öneri: push öncesi yerel denetim | İşlendi | §10 sıra 8'e eklendi. Ölçüm: `python3 .github/scripts/tl_approval.py origin/main HEAD` → "30 commit denetlendi, 0 sorunlu". |
| Öneri: kayıtlar yeniden adlandırılmaz | İşlendi | `docs/denetim/README.md`'ye eklendi. |

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §10 › ADR gerekenler (karar kaydı); `docs/adr/README.md` başlık kuralı: "Mevcut kararı değiştiriyorsan eskisini silme, 'geçersiz kılındı' diye işaretle."] `docs/adr/README.md` ADR-093 ilk ek, "Adım commit'leri ve teslim kapısı" maddesi**
   - **Sorun:** Uygulayıcı "yönlendirme notu düştüm, kaldırmadım" diyor; diff bunu doğrulamıyor. `ecfb1d16`, ilk ekteki "Teslim kapısı UYGUN değilse push edilmez, düzeltme yeni adım commit'iyle." cümlesini **silmiş** ve yerine "(Teslim kapısı sonucunun ele alınışı 2. tur ekiyle yeniden yazıldı.)" notunu koymuş. Öte yandan 2. tur eki "Önceki ekteki 'UYGUN değilse … düzeltme yeni adım commit'iyle' cümlesi bununla geçersizdir" diyor; yani artık metinde olmayan bir cümleye atıf yapıyor. Aynı ekteki §7.16 alıntısı ise doğru işlenmiş: alıntı yerinde duruyor, yanına "(2. tur ekiyle 'engellenecek' olarak düzeltildi)" notu eklenmiş.
   - **Kanıt:** `git show ecfb1d16 -- docs/adr/README.md`; `-` satırında `commit'iyle. Gerekçe: …` öncesindeki "Teslim kapısı UYGUN değilse push edilmez, düzeltme yeni adım" metni.
   - **Düzeltme:** Cümle aynen geri konur ve sonuna "(2. tur ekiyle geçersiz kılındı)" yazılır.

2. **[ANAYASA §10 › Acil durum ↔ Adım commit'leri ve teslim kapısı (iç tutarlılık); inceleme maddesi 2] `docs/ANAYASA.md` §10**
   - **Sorun:** Acil durumda TL'nin yazılı onayıyla en küçük düzeltme hemen yapılır ve yayına çıkması gerekir. Ama yeni kurala göre "push edilen aralıktaki her adım commit'inin aşaması teslim kapısından UYGUN almış olmalıdır; değilse push edilmez." Bir aşama sürerken yerel `main`'de teslim kapısından geçmemiş adım commit'leri varsa acil düzeltme ya push edilemez ya da o commit'lerle birlikte gider. İkisi de anayasaya aykırı. Bugün de durum böyle: `origin/main..HEAD` aralığında teslim kapısından geçmemiş DZ1 adımları var. "Aynı anda tek aşama kodu" kuralı da acil düzeltmenin hangi aşamaya sayılacağını söylemiyor.
   - **Düzeltme:** §10'a bir cümle eklenir, örneğin: "Acil düzeltme `origin/main` üzerinden ayrı bir dalda yapılır ve yalnızca o commit push edilir. Yerel `main` ardından onun üzerine taşınmaz, birleştirilir (geçmiş yeniden yazılmaz). Acil düzeltme 'tek aşama kodu' sayımına girmez." Yol TL kararıdır. ADR-093 2. tur ekine eklenir.

3. **[ANAYASA §7.16, §8 › E-posta, sır kutusu (gerekçenin doğruluğu)] `docs/ANAYASA.md:418-419` ve §8 satırı: "o zamana kadar üretimde kasa yapılandırması `make check-env` ve dağıtımla güvencede"**
   - **Sorun:** `make check-env` kasa yapılandırmasını denetlemiyor. Güvence yalnızca dağıtımdan geliyor.
   - **Kanıt:**
     - `infra/env_secrets.py:53-92` (`production_problems`) içinde `BAO_*` ya da kasa denetimi yok. DZ3 A5 planı bu denetimi ileride eklemeyi öngörüyor (`docs/planlar/DZ3.md:83-86`).
     - Gerçek güvence: `infra/compose.yml`'de şifreleme kullanan 11 uygulama servisinde `BAO_ADDR` ve `BAO_SERVICE` sabit yazılı (`:523`, `:600`, `:657`, `:708`, `:753`, `:791`, `:837`, `:879`, `:909`, `:950`, `:1099`).
     - `VaultConfig.from_env` (`backend/hisar_core/vault.py:46-56`) yarım yapılandırmada hata veriyor, hiç yapılandırma yoksa `None` dönüyor.
   - **Düzeltme:** Parantez "o zamana kadar güvence, compose'da servis başına sabit `BAO_ADDR` / `BAO_SERVICE` ayarıdır" olur ve `make check-env` çıkarılır. Aynı düzeltme ADR-093 2. tur ekindeki alıntıya da işlenir.

## ÖNERİLER (karar etkilemez)

- "Aynı anda tek aşama kodu" kuralı CI'da denetlenmiyor; uyum disipline kalıyor. İleride betik, push aralığında farklı plan yollarına atıf yapan `Denetim:` satırlarını sayıp birden fazlasında uyarabilir. Bu bir plan konusudur.

## Kaynaklar

- `git show ecfb1d16` (`docs/ANAYASA.md`, `docs/adr/README.md`, `docs/denetim/README.md`)
- `/Users/salihyakici/Documents/hisar/docs/adr/README.md` (başlık kuralı, satır 3-5; ADR-093 ekleri)
- `/Users/salihyakici/Documents/hisar/infra/env_secrets.py:48-92`, `/Users/salihyakici/Documents/hisar/infra/compose.yml` (`BAO_SERVICE:` satırları), `/Users/salihyakici/Documents/hisar/backend/hisar_core/vault.py:46-56`, `/Users/salihyakici/Documents/hisar/docs/planlar/DZ3.md:83-86`
- `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz1-anayasa-incelemesi-2.md`
- Ölçüm komutları:
  - `python3 .github/scripts/tl_approval.py origin/main HEAD`
  - `git log origin/main..HEAD`
  - `git rev-list 3a597d91..HEAD` ile kod alanına dokunan commit'lerin listesi
