# TL kararı — GS 2d: ortak DB fikstürüne yeni kiracı tablosu

Tarih: 2026-11-27

Bağlam: hedefli inceleme (`docs/denetim/2026-11-27-gs-inceleme-2d.md`, ORTA 4) yeni `voice_call_outcomes` tablosunun
`tests/fixtures/db.py` `TENANT_TABLES` listesinde olmasını istedi (bağlamsız sıfır satır ve kendi kurum RLS testleri).
Dosyanın sahibi test-engineer; dosya GS planının dosya tablosunda yok.

TL'ye soru: "Yeni tablo voice_call_outcomes'u RLS testlerine almak için test-engineer'a ait tests/fixtures/db.py'ye bir
satır ve bir tohum kaydı ekledim. Bu dosya plandaki dosya listesinde yok. Bu değişiklik commit'e girsin mi?"
(seçenekler: "TL istisnasıyla gir (Önerilen)", "Çıkar, İleride")

TL'nin sözü (aynen): "TL istisnasıyla gir (Önerilen)"

Karar: `TENANT_TABLES`'a `voice_call_outcomes` ve kurum başına bir tohum satırı 2d commit'ine `TL istisnası:` satırıyla
girer (sahip test-engineer, yönetici yazdı). Göç 0114 tur testi tohumu geri koyar.
