PLAN SÜRÜMÜ: `bbf48f986a…` (bbf48f98) — `docs/planlar/KG.md` (sürüm 10)
KARAR: TL ONAYI YOK — tasarım kapısı açılmadı (denetlenmedi)
ÖZET: Plan sürüm 10'u denetleyemiyorum: commit iletisindeki TL onayı satırı anayasanın istediği biçimde değil. §10 böyle bir durumda kapının açılmamasını istiyor (rol tanımı: "satır yoksa denetleme yapma; 'TL onayı yok' diye dön"). Bu yüzden Ş12 ve Ş13 için karar vermedim.

KANIT:
- Commit `bbf48f98` iletisi: `TL onayı: 2026-11-27 — plan sürüm 10 "Onayla (Önerilen)"; Ş12 "Ana oturum (Önerilen)"`.
  - Anayasa §10 ve team-workflow şu biçimi istiyor: `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"`, söz tireden hemen sonra tırnak içinde.
  - Bu satırda tireden sonra önce tırnaksız "plan sürüm 10" metni geliyor.
- `python3 .github/scripts/tl_approval.py main bbf48f98`:
  - Çıktı: "bbf48f986a KG planı sürüm 10 … → iletide `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"` satırı yok · 21 commit denetlendi, 1 sorunlu".
  - Çıkış kodu 1.
  - CI de bu aralıkta kırılır.

YAPILMASI GEREKEN (yönetici / TL):
1. Plan sürüm 10, doğru biçimli bir satırla yeniden commit'lenmeli. Örnek: `TL onayı: 2026-11-27 — "Onayla (Önerilen)"`. Ek sözler ayrı satırlarda ya da metin içinde, sonra yazılabilir.
2. Sorun yeni commit'le bitmiyor: kusurlu `bbf48f98` commit'i `main..HEAD` aralığında kaldığı sürece `tl_approval.py` ve CI kırmızı kalır.
   - İki yol var: yerel ve henüz itilmemiş commit'in iletisini düzeltmek, ya da başka bir yol bulmak.
   - Bu commit PR #5'in dalında; yalnızca yerelde mi duruyor, bilmiyorum.
   - Anayasa "geçmiş yeniden yazılmaz" diyor (§10).
   - Hangi yolun seçileceği TL kararı. Benim ya da yöneticinin kendiliğinden yapacağı bir iş değil.
3. Düzeltilmiş commit'in SHA'sıyla beni yeniden çağırın. Ş12 ve Ş13'ü o zaman değerlendiririm.

Bilgi (karar değil, denetim de sayılmaz): `git diff 59ca308a..bbf48f98` yalnızca Ş12 ve Ş13'e ait metni ve iki öneriyi değiştiriyor. Bu tespiti bir sonraki turda yeniden doğrulayacağım. Kapı açılmadığı için buradan bir sonuç çıkarılmamalı.

Koşulan testler: `python3 .github/scripts/tl_approval.py main bbf48f98` → çıkış 1 (1 sorunlu commit).
Doğrulanamayan risk: kusurlu commit'in itilip itilmediği; uzak dal durumunu kontrol etmedim.
