# TL kararı — KG: özet yazılmış denetim kayıtları aynen metinle yeni dosyalarda; ileti düzeltmesi; teslim notu

Tarih: 2026-11-27

Bağlam: ek teslim kapısı (`docs/denetim/2026-11-27-kg-teslim-2.md`, ŞARTLI UYGUN, Ş16) yöneticinin 7–10. tur kayıtlarını
(`2026-11-27-kg-tasarim-7.md` … `-10.md`) denetmen çıktısını aynen değil özetle yazdığını, 8. tur kaydına yönetici metni
(ileti düzeltmesi) eklendiğini buldu; `docs/denetim/README.md` kaydın denetmen çıktısıyla aynı olmasını ister. Kayıtlar
değiştirilemez; özet kaydın sonradan düzeltilme yolu anayasada yazılı değil (anayasa boşluğu).

TL'ye soru 1: "… 7–10. tur denetim kayıtlarını denetmenin raporunu aynen kopyalamak yerine özetleyerek yazdım. … Kayıtlar
sonradan değiştirilemiyor ve anayasada bunun nasıl düzeltileceği yazılı değil. Ne yapalım?"
TL'nin sözü (aynen): "Aynen yeni kayıtlar (Önerilen)"

TL'ye soru 2: "Önceki teslim kaydının (2026-11-27-kg-teslim.md) sonuna da kendi teslim notumu eklemiştim; aynı türden bir
ek. Ne yapalım?"
TL'nin sözü (aynen): "Kayıt olarak bırak, not et (Önerilen)"

Karar:
1. Denetmen raporlarının aynen metni (oturumdaki alt ajan dökümünden, SubagentHandback iletileri, değiştirilmeden) yeni
   dosyalarda; eski özet dosyalar yerinde kalır, bağlayıcı metin `-aynen` dosyasıdır:
   - 7. tur → `2026-11-27-kg-tasarim-7-aynen.md` (plan `59ca308a`, ŞARTLI UYGUN)
   - 8. tur ilk çağrı → `2026-11-27-kg-tasarim-8-onay-yok-aynen.md` (plan `bbf48f98`, "TL ONAYI YOK", denetlenmedi)
   - 8. tur → `2026-11-27-kg-tasarim-8-aynen.md` (plan `a46047ff`, UYGUN)
   - 9. tur → `2026-11-27-kg-tasarim-9-aynen.md` (plan `e8e48892`, ŞARTLI UYGUN)
   - 10. tur → `2026-11-27-kg-tasarim-10-aynen.md` (plan `9483f8ee`, UYGUN)
   - ek teslim kapısı → `2026-11-27-kg-teslim-2.md` (ŞARTLI UYGUN, Ş16) — baştan aynen.
   Adım 8 (`760fb6c3`) ve adım 9 (`4ffd6a17`) commit'lerinin `Denetim:` satırları eski dosyalara işaret eder (geçmiş
   yeniden yazılmaz); karar ve plan SHA'ları aynen dosyalarla aynıdır.
2. İleti düzeltmesi: plan sürüm 10'un ilk commit'i (`bbf48f98`, yerel, push edilmemiş) onay satırını `tl_approval.py`
   biçiminde taşımıyordu. TL'nin sözü (aynen): "İletiyi düzelt (Önerilen)". Yalnızca ileti `git commit --amend` ile
   düzeltildi → `a46047ff`; dosya içeriği aynı, uzak geçmiş değişmedi. `2026-11-27-kg-tasarim-8.md` sonundaki "İleti
   düzeltmesi kaydı" alt bölümü yöneticinindir, denetmen çıktısı değildir.
3. `2026-11-27-kg-teslim.md` sonundaki "teslim notu" yöneticinindir, denetmen çıktısı değildir; dosya yerinde kalır.
   Önceki kayıtlar (1–6. tur, ilk teslim) denetmen çıktısını aynen içerir (dökümle karşılaştırıldı).
4. Bundan sonra kayıt denetmen çıktısıyla aynen yazılır; yönetici notu ayrı dosyada (denetmen önerisi). Anayasa boşluğu
   (özet kaydın düzeltilme yolu) TL'ye ileride.
