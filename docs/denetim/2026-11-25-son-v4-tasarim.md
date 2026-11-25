PLAN SÜRÜMÜ: `5b70276a54bd941000066924c42b1e74b87d8a26` — `docs/planlar/SON.md` (sürüm 4)
KARAR: UYGUN
ÖZET: Önceki turdan kalan iki tek satırlık şart plana işlendi; başka bir değişiklik yok. TL onay satırı commit iletisinde var: "Onaylıyorum (Önerilen)". Sürüm atıfları güncel.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-son-v3-tasarim.md`, ŞARTLI UYGUN):
- **1. `public-api-engineer.md:3` → karşılandı.**
  - Bugün § 1'deki `.claude` başvuruları listesinde artık `:3` var (`public-api-engineer.md:3,32,111,123`).
  - X1'in dosya listesinde de `:3` var.
- **2. digest işlevi → karşılandı.** Görev otonomisi özetinin işlevi üç yerde `modules.platform.contract.digest` olarak yazılı:
  - Bugün § 1 tablosu: `platform/contract/core.py:280` atfıyla;
  - D1 madde 4: "`task_autonomy.py`'nin kullandığı işlev" notuyla;
  - Hazır çözüm notu satırı.
  - Planda `hisar_core.digest` geçen yer kalmadı (`git show 5b70276a:docs/planlar/SON.md | grep` → 0).
- **Sürüm atıfları → güncel.**
  - A1 satırı ve "Anayasa / ADR etkisi" başlığı taslağın sürüm 3'üne atıf veriyor.
  - Ek'teki TL karar kaydı taslağı "SON.md sürüm 4 / SON-anayasa.md sürüm 3" diyor.
  - Durum satırında taslağın "sürüm 2" diye geçtiği tek yer (`:6`), sürüm 3'ün tarihçesini anlatan cümlenin içinde; doğru.
  - Commit'li A0 kaydı `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` değişmedi. Kayıttaki "sürüm 3 ve onu izleyen TL onaylı sürümler" ifadesi sürüm 4'ü de kapsıyor.
- **Önceki turlarda karşılanan şartlar:** 1. turun yedi şartı ve 2. turdaki doğrulamalar sürüm 4'te değişmeden duruyor. `git diff 4326d45c 5b70276a`'da yalnızca bu iki şartın satırları, sürüm atıfları ve "Sürüm 3 → 4" tablosu var.

BULGULAR: yok.

ÖNERİLER (karar etkilemez): yok.

Koşulan testler / ölçümler:
- `git diff 4326d45c 5b70276a -- docs/planlar/SON.md docs/planlar/SON-anayasa.md` okundu.
- `git show -s 5b70276a` → TL onay satırı var.
- Planda `hisar_core.digest` ve eski sürüm atıfları için grep yapıldı.
- Takım koşulmadı (tasarım kapısı).

Doğrulanamayan risk: yok.
