# GGI tasarım kapısı — 6. tur (2026-12-14)

PLAN SÜRÜMÜ: `138d25bb0b5f231e72161e38afce50418bb8f8bb` — `docs/planlar/GGI.md` (sürüm 6)
KARAR: ŞARTLI UYGUN
ÖZET: Sürüm 6, teslim kaydının (2026-12-14-ggi-teslim.md) bulgu 1–2'sini doğru yere koyuyor. 6b teslimden önce yerelde `:2` ile koşuluyor ve security kararı da teslimden önce. 6c sunucu adımı birleştirmeden sonra, SAPMA çıkarsa iş duruyor. Risk tarihi 12-30, 7a ise yalnızca `pkg:deb/debian/` satırlarını siliyor. Kalan sorun kayıt mekanizmasında: 6b ve 6c'nin sonuçlarını, güvenlik kararını ve sunucu sonucunu denetmenin teslim kaydına yönetici ekliyor. Sunucu sonucu buna birleştirmeden sonra "ek satır" olarak giriyor. Bu ifade kabul ölçütünde de geçiyor. §10 › Kayıt ve docs/denetim/README.md buna izin vermiyor. Bu ifadeyi ben önermiştim (2026-12-14-ggi-teslim.md bulgu 1 düzeltmesi: "teslim kaydına ek satırını tanımlar"; bulgu 2: "Tam çıktı teslim kaydına girer"). Önerim yanlıştı, burada düzeltiyorum (§12 › Denetmenin kendi hatası). Eski kayıt değişmez.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Kayıt; §12 "Eski kayıt değiştirilmez"; docs/denetim/README.md "önceki dosya değiştirilmez", "Kayıt da eklendiği commit'ten sonra değişmemiş olmalı (değiştiyse karar düşer)"] docs/planlar/GGI.md:19, :59-61 (kabul ölçütü), :76 (6c satırı), :350-351 — 6c'nin sunucu sonucu birleştirmeden sonra teslim kaydına "ek satır" olarak giriyor.
   - Kanıt: `:60-61` "sonucu teslim kaydında ek satır (6c)"; `:350` "Sonuç teslim kaydına ek satır olarak girer (yönetici yazar)". Aşama 1'in teslim kaydı (2. tur, UYGUN) birleştirmeden önce commit'lenir. 6c ise birleştirmeden sonra gelir. Yani satır, commit'lenmiş bir denetmen kaydına sonradan eklenmiş olur. §10 › Kayıt'a göre kayıt, denetmen çıktısının "değiştirilmeden" yazılmış hâlidir. README'ye göre kayıt değişirse karar düşer.
   - Ölçüt değişiyor: kabul ölçütündeki metin değişmeden düzeltilemez, bu yüzden teslim notu olamaz (ADR-102 madde 2 ölçütü).
   - Düzeltme: 6c sonucu yeni bir kayda girer, ör. `docs/denetim/<tarih>-ggi-sunucu-dogrulama.md`. Yönetici yazar. İçerik: TL'nin koşu çıktısı, `.env` denetiminin sonucu (sayı, değer değil), `<-loopback>` gVisor doğrulaması, sürüm 4 teslim notu 3'ün sunucu kısmı. Kabul ölçütü, 6c satırı ve `:350` bu kayda atıf verir. Sayfa 1'deki `:19` cümlesi de aynı biçimde düzeltilir.
2. [ANAYASA §10 › Kayıt; §11 Veto; docs/denetim/README.md "İçerik: denetmen çıktısı değiştirilmeden"] docs/planlar/GGI.md:17-18, :330-337 — 6b'de yerel denetimin tam çıktısını teslim kaydına yönetici yazıyor. Security kararı da `Güvenlik onayı:` satırıyla teslim kaydına giriyor.
   - Kanıt: `:330` "Tam çıktı teslim kaydına girer (yönetici yazar)"; `:337` "Karar `Güvenlik onayı:` ile teslim kaydına girer".
   - Teslim kaydı yalnızca auditor çıktısıdır. Yönetici oraya ölçüm çıktısı ya da başka rolün kararını ekleyemez.
   - Security veto kararlarının bu plandaki emsali ayrı kayıtlardır: `2026-12-04-ggi-security-adim4.md`, `2026-12-04-ggi-security-4c.md`.
   - Düzeltme:
     - Yerel denetim çıktısı ayrı bir kayda girer, ör. `<tarih>-ggi-tarayici-denetimi.md`. Yönetici yazar; tam çıktı ve `:331-335`'teki beş kalem.
     - Security kararı kendi kaydına girer, ör. `<tarih>-ggi-security-6b.md`. İçerik: şart 1–2 kararı, gVisor doğrulamasının 6c'ye kalmasının kabulü ya da reddi.
     - Teslim kapısı 2. tur bu iki kaydı okur ve atıf verir.
     - Kabul ölçütündeki `:59-60` "sonucu teslim kaydında" ifadesi bu kayıtlara göre düzeltilir.
     - Satır tablosundaki `:412` ve `:419` "teslim kaydına" ifadeleri de aynı biçimde düzeltilir.

Şartların durumu (önceki kayıt 2026-12-14-ggi-teslim.md, ŞARTLI UYGUN):
- Bulgu 1 (6b sırası ve kabul ölçütü plan sürümü ister) → karşılandı. Sürüm 6, TL onayı `138d25bb` iletisinde ("Önce birleştir, sonra sunucu (Önerilen)"). 6b `:326-341` teslimden önce, 6c `:342-352` birleştirmeden sonra; SAPMA'da durma ve düzeltme main'de yeni kapıyla. Kayıt biçimi kaldı (bulgu 1).
- Bulgu 2 (security şart 1–2, `:2` ile tarayıcı denetimi) → plan açısından karşılandı. `:328` yerel k3d (runc), `hisar-sandbox-browser:2` ile koşulacak. `:331-335` beş kalem, `:338` SAPMA'da iş duruyor. `infra/Makefile:147` `docker image inspect` ortam denetimini içeriyor (şart 2). Kayıt yeri bulgu 2'de. Koşunun sonucu bu turun kapsamı dışında, teslim kapısı 2. tura kaldı.
- Öneriler:
  - Risk 12-30 → karşılandı (`:80-82`). `backend/tests/test_pip_audit_ignore.py:82` `end <= today` ile tutarlı.
  - 7a yalnızca Debian satırları → karşılandı (`:359-361`). Ubuntu satırı `infra/security/trivyignore.yaml:33-34` `pkg:deb/ubuntu/libc-bin, libc6` aynı id'yi taşıyor; satır korunuyor.
  - `Güvenlik danışması:` biçimi → plan dışı tutuldu (`:421`); uygun.
- Doğrulanan atıflar: `infra/compose.yml:1160` `${SANDBOX_IMAGE:-hisar-sandbox:3}`; `infra/Makefile:114,167` aynı varsayılan; `infra/host/update.sh:187` `make up-app`, `:245`/`:247` denetimler. Kapsam: `git diff 138d25bb HEAD -- docs/planlar/GGI.md` boş; HEAD'e gelen tek değişiklik TL kayıt dosyası.

TESLİM NOTLARI: yok (ŞARTLI UYGUN)

ÖNERİLER (karar etkilemez):
- `:176-178` ".env'de SANDBOX_IMAGE yazılıysa varsayılanı ezer; … 6c yeni imajı denemez" ifadesi mekanizmayı tam yansıtmıyor.
  - `.env`'i yalnızca compose (`--env-file .env`, `infra/Makefile:4`) okur. Makefile'daki `$${SANDBOX_IMAGE:-…}` (`:114,147,167`) ise kabuk ortamından okunur.
  - `update.sh` `.env`'i dışa aktarmıyor. `sandbox-service.yaml:26,28` etiketleri sabit yazıyor.
  - Eski etiket `.env`'de kalmışsa olası sonuç eski imajın denenmesi değil, `docker save` adımında `make up-app`'in açık hatasıdır.
  - Denetim adımı zararsız. Gerekçe cümlesi düzeltilebilir.
  - Aynı aşamada tarayıcı etiketi de değişti (`:1` → `:2`); aynı `grep -c` denetimine `SANDBOX_BROWSER_IMAGE` de eklenebilir.
- Bu 6. tur. Şartlar yalnızca kayıt yerini değiştiriyor; yeni ölçüm ya da kod getirmiyor. ADR-102 madde 5 açısından "devam" yeterli görünüyor; karar TL'nin.
