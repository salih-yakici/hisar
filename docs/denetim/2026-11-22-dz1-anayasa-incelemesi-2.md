# Anayasa incelemesi — DZ1 adım 1, ikinci tur (0da85029, 3a597d91)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `79058e880061450259636ff79dd05f1a8c1533f7` — `docs/planlar/DZ1.md` (sürüm 4, tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz1-v4-tasarim.md`). Önceki karar: `docs/denetim/2026-11-22-dz1-anayasa-incelemesi.md`, ŞARTLI UYGUN. İncelenenler `0da85029` (anayasa, ADR-093 eki, belgeler) ve `3a597d91` (betik ve test). İkisinin iletisinde de `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."` ve `Denetim: docs/denetim/2026-11-22-dz1-v4-tasarim.md @ 79058e88…` satırları var.

KARAR: **ŞARTLI UYGUN**

ÖZET: İlk turun yedi bulgusu karşılandı. TL kararları (a) ve (b) ANAYASA §7.16, §8, §10, §12 ve ADR-093 ekine tutarlı biçimde işlendi. Ancak (b) için yazılan yeni kural iki yeni açık bırakıyor:
- Aynı `main` üzerinde birden çok aşama sürerken bir aşamanın push'u, teslim kapısından geçmemiş başka aşamaların commit'lerini de taşıyor. Bu bir kapı atlatma yolu.
- Uygulayıcının eklediği cümle teslim kapısındaki UYGUN DEĞİL kararını §10'un "iş durur, TL karar verir" kuralından ayırıyor.

Ayrıca §7.16 ve §8 henüz var olmayan bir mekanizmayı şimdiki zamanla anlatıyor.

## İlk tur şartlarının durumu

| Bulgu (1. tur) | Durum | Kanıt |
|---|---|---|
| 1. Yazım muafiyeti kayıt ve ADR'de geçiyordu; kayıt sonradan çevrilebiliyordu | Karşılandı | `NEVER_EXEMPT` artık `docs/adr/` ve `docs/denetim/` içeriyor. `_one_record` kaydın eklendiği commit'ten beri değişmediğini denetliyor: `git log --format=%H <commit> -- <kayıt>` tek commit dönmeli. Yoklama: `problem('…Kapı muafı: yazım', ['docs/denetim/…dz2-tasarim.md'], 'HEAD')` artık reddediliyor; `docs/adr/README.md` için de reddediliyor. §10 metni ve `docs/denetim/README.md` aynı kuralı yazıyor. |
| 2. §15.31 geçiş kodu koşulunu karşılamıyordu | Karşılandı (TL kararı (a)) | §15.31 silindi. §8 ve §7.16'da `LocalCrypto` artık "kalıcı test / CI bağdaştırıcısı". ADR-093 eki gerekçeyi ve geri dönüşü yazıyor, Karar 3'teki ve Geri dönüş'teki §15.31 atıflarını geçersiz sayıyor. Anayasada, `CLAUDE.md`'de, `.claude/`'da ve alan belgelerinde başka §15.31 atfı yok. Kalan sorun için bkz. bulgu 3. |
| 3. §10 sıra 8–9 uygulamayla çelişiyordu | Karşılandı (TL kararı (b)) | §10 sıra 5, 8 ve 9, "Adım commit'leri ve teslim kapısı" kuralı ve §12 › Teslim kapısı yeni uygulamayla aynı. ADR-093 eki gerekçeyi ve geri dönüşü (aşama dalı) yazıyor. Yeni kuralın açıkları için bkz. bulgu 1 ve 2. |
| 4. docs/08 alarm tablosunda 4 alarm eksikti | Karşılandı | `JobsWaitingTooLong`, `JobsFailing`, `OpenBaoDown`, `OpenBaoSealed` satırları eklendi. |
| 5. §2'de `rag-service` yolu yanlıştı | Karşılandı | `rag-service` (`apps/rag_service`); compose'daki komutla aynı. |
| 6. §8'deki node-exporter satırı gerçeği yansıtmıyordu | Karşılandı | `eb5bccd7` (DZ1 B3): `infra/compose.yml:1343` monitoring profilinde `node-exporter`, imaj ve özet GPU'dakiyle aynı (`prom/node-exporter:v1.10.2@sha256:3ac34ce0…`). |
| 7. ADR-093'teki sayı yanlıştı | Karşılandı | "34 plan dosyası (117 plan commit'i) / 2 denetmen kapı kaydı" yazıyor; ilk turdaki ölçümümle aynı. |
| Öneri: `PLAN SÜRÜMÜ` satırında yalnızca ilk SHA | İşlendi | `HEX.search(...)` yalnızca ilk eşleşmeyi alıyor; testi var. |

Ölçümler:
- `python3 .github/scripts/tl_approval.py 5e4adba5~1 HEAD` → "14 commit denetlendi, 0 sorunlu"
- `uv run pytest -q tests/test_tl_approval_check.py` → 12 test geçti
- `docs/denetim/2026-11-22-dz1-v4-tasarim.md` tek commit'le eklenmiş (`beb26070`); yeni denetim onu kabul ediyor.

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §10 › Adım commit'leri ve teslim kapısı, sıra 5/8/9; inceleme maddesi 1: kapı atlatma yolu] `docs/ANAYASA.md` §10 (sıra 5: "main'e girer, push edilmez"; kural: "teslim kapısı aşama sonunda, push'tan önce; push TL isteyince")**
   - **Sorun:** Kural tek aşama varsayıyor. Bugün DZ1–DZ5 aynı `main` üzerinde sürüyor. Push, `origin/main..HEAD` aralığının hepsini götürür. Bir aşamanın teslim kapısından sonra TL push isterse, teslim kapısından geçmemiş başka bir aşamanın adım commit'leri de uzak depoya ve CI'dan sunucuya giden yola girer. Commit'ler ayrı ayrı `Denetim:` satırıyla geçer; CI bunu yakalamaz.
   - **Kanıt:** `git log origin/main..HEAD` 22 commit gösteriyor. DZ1 adım commit'leri (`6c90a479`, `5e4adba5`, `2f2776af`, `2a47f6ab`, `84e4483e`, `78e924c2`, `eb5bccd7`, `0da85029`, `3a597d91`) DZ2–DZ5 plan commit'leriyle iç içe. DZ1'in teslim kapısı henüz yapılmadı.
   - **Düzeltme:** §10'a şu kural eklenir: "Push edilen aralıktaki her adım commit'inin aşaması teslim kapısından UYGUN almış olmalı; değilse push edilmez." Mekanizmayı TL seçer:
     - (i) aynı anda tek aşama kod commit'i (öteki aşamalar plan / kayıt commit'iyle sınırlı);
     - (ii) ADR-093 ekinin geri dönüşündeki aşama dalı (teslim kapısından sonra `main`'e birleştirme);
     - (iii) yalnızca belgeyle yetinilecekse push öncesi `origin/main..HEAD`'teki aşamaların teslim kayıtlarının listelenmesi.

   ADR-093 eki seçilen yolla güncellenir.

2. **[ANAYASA §10 › UYGUN DEĞİL kuralı, §1.1 › Kapısız yazılmış kod; uygulayıcının eklediği cümle] `docs/ANAYASA.md` §10: "Teslim kapısı UYGUN değilse push edilmez; düzeltme yeni adım commit'iyle yapılır, geçmiş yeniden yazılmaz."**
   - **Sorun:** "UYGUN değilse" hem ŞARTLI UYGUN'u hem UYGUN DEĞİL'i kapsıyor ve ikisine aynı çareyi veriyor. Oysa §10'a göre UYGUN DEĞİL'de "iş durur; anlaşmazlıkta TL karar verir". Düzeltme plan dışına çıkıyorsa 2. adıma (plan) dönülür. Plan dışı kod için §1.1 TL'nin "sil" ya da "plana bağla" kararını ister. Cümle uygulayana, TL kararı ve plan değişikliği olmadan, aynı tasarım kaydına atıfla düzeltme commit'i atma yolu açıyor. CI da bu commit'i kabul eder, çünkü plan dosyası değişmemiştir. Cümle ayrıca düzeltmeden sonra teslim kapısının yeniden yapılacağını söylemiyor.
   - **Düzeltme:** Cümle şöyle yazılır:
     - "Teslim kapısı ŞARTLI UYGUN ise şartlar, UYGUN planın kapsamında yeni adım commit'leriyle karşılanır ve teslim kapısı yeniden yapılır (yeni kayıt dosyası)."
     - "UYGUN DEĞİL ise iş durur ve TL karar verir. Plan değişecekse yeni plan sürümü, TL onayı ve tasarım kapısı gerekir. Geri alma revert commit'iyle yapılır; geçmiş yeniden yazılmaz."

     ADR-093 ekindeki aynı cümle de buna göre düzeltilir.

3. **[ANAYASA §7.16, §8 › E-posta, sır kutusu (gerçek dışı şimdiki zaman); §13] `docs/ANAYASA.md` §7.16 ve §8 satırı: "üretimde kasasız açılış DZ3 A5 ile engellenir"**
   - **Sorun:** Mekanizma henüz yok. `make_crypto`, ortam ne olursa olsun kasa yapılandırılmamışsa `LocalCrypto`'ya sessizce düşüyor.
   - **Kanıt:** `backend/hisar_core/crypto.py:89-97`; `git grep -i "RELAXED\|HISAR_ENV" HEAD -- backend/hisar_core/crypto.py backend/hisar_core/config.py` boş. DZ3 A5 henüz uygulanmadı (`docs/planlar/DZ3.md:83-86`).
   - **Düzeltme:** İfade "DZ3 A5 ile engellenecek (o zamana kadar üretimde kasa yapılandırması `make check-env` ve dağıtımla güvencede)" olur ya da DZ3 A5 teslim kapısından önce tamamlanır. DZ3 teslim kapısında §7.16 ifadesinin kodla tuttuğu denetlenir.

## ÖNERİLER (karar etkilemez)

- `_one_record`'daki `git log -- <kayıt>` yeniden adlandırmayı izlemiyor. Kayıt yeniden adlandırılırsa yeni yol tek commit görünür. Kayıtların yeniden adlandırılmaması README'ye bir satırla yazılabilir.
- ADR-093'ün Karar 3 ve Geri dönüş metinleri §15.31'i hâlâ anıyor. Ek bunları geçersiz sayıyor; ADR'lerin değiştirilmemesi geleneğine uygun. Okuru yönlendirmek için o satırların yanına "(ek ile geçersiz)" notu düşülebilir; bu da TL onayı ister.
- Adım commit'leri push'a kadar CI'dan geçmiyor. Push öncesi yerelde `python3 .github/scripts/tl_approval.py origin/main HEAD` çalıştırmak plan §D'de var. §10'daki teslim kapısı adımına da yazılabilir.

## Kaynaklar

- `git show 0da85029 -- docs/ANAYASA.md docs/adr/README.md docs/denetim/README.md docs/20-donusum-plani.md docs/08-dagitim.md`
- `git show 3a597d91 -- .github/scripts/tl_approval.py backend/tests/test_tl_approval_check.py`
- `git show eb5bccd7`; `/Users/salihyakici/Documents/hisar/infra/compose.yml:1343`
- `/Users/salihyakici/Documents/hisar/backend/hisar_core/crypto.py`, `/Users/salihyakici/Documents/hisar/backend/hisar_core/config.py`, `/Users/salihyakici/Documents/hisar/docs/planlar/DZ3.md`
- `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz1-anayasa-incelemesi.md`, `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz1-v4-tasarim.md`, `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz2-tasarim.md`
- Ölçüm komutları:
  - `python3 .github/scripts/tl_approval.py 5e4adba5~1 HEAD`
  - `uv run pytest -q tests/test_tl_approval_check.py`
  - `problem()` ile muafiyet yoklaması
  - `git log --oneline origin/main..HEAD`
  - `git grep "15\.31"`
