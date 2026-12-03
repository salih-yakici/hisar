# Denetmen kararları

ANAYASA §10 ve §12: her tasarım kapısı ve teslim kapısı kararı burada bir dosyadır. Kod bu kayıt olmadan yazılmaz;
uygulama commit'i kayda atıf verir.

- Dosya adı: `<YYYY-MM-DD>-<aşama>-<tasarim|teslim>[-n].md`
- İçerik: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı, KARAR, ÖZET,
  BULGULAR, UYGUN'da varsa TESLİM NOTLARI, ÖNERİLER). Kaydı yönetici (ana oturum)
  yazar ve commit'ler; denetmen dosya yazmaz (ANAYASA §10 › Kayıt, ADR-098).
- ŞARTLI UYGUN'dan sonraki yeniden denetim yeni dosyadır (`-2`, `-3`); önceki dosya değiştirilmez ve yeniden adlandırılmaz
  (CI kaydın değişmediğini yol geçmişiyle denetler).
- TL onayı plan commit'inin iletisinde durur: `TL onayı: <tarih> — "<TL'nin sözü>"`.
- Uygulama commit'i kayda atıf satırı taşır (§10 › Otomatik denetim, ADR-093):
  `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. `<plan-sha>` kaydın `PLAN SÜRÜMÜ` satırındaki SHA'dır (tam ya da
  en az 7 hex önek); kaydın `KARAR:` satırı UYGUN olmalı, SHA commit'in atası olmalı ve kayıttaki plan dosyası o
  SHA'dan beri değişmemiş olmalı. Kayıt da eklendiği commit'ten sonra değişmemiş olmalı (değiştiyse karar düşer);
  kayıtlarda `Kapı muafı: yazım` geçmez. SHA, `PLAN SÜRÜMÜ` satırındaki ilk SHA'dır. CI (`.github/scripts/tl_approval.py`) bunu kod alanlarını ya da alan belgelerini
  değiştiren her commit'te denetler. `PLAN SÜRÜMÜ` satırı plan SHA'sını ve plan yolunu (`docs/planlar/<ad>.md`)
  taşır, ör. ``PLAN SÜRÜMÜ: `<sha>` — `docs/planlar/<ad>.md` ``.
- TL yama izni (§1.1) ADR + burada kayıt olur: `<tarih>-yama-izni-<konu>.md` (kapsam, gerekçe, kaldırma koşulu ve tarihi).
- TL kararı (tek seferlik istisna, vazgeçme, ADR-102 madde 2 (B) tek soru): `<tarih>-tl-karar-<plan>-<konu>.md` (TL'nin
  sözü aynen, kapsam). `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
- Yönetici uygulama kararı (ADR-102 madde 2 A; başka sahipli tüketici ya da plan metni farkı):
  `<tarih>-yonetici-karar-<plan>-<konu>.md` (konu, seçenekler, karar, gerekçe, madde 2 (C) dışında olduğunun
  gerekçesi); uygulayan commit `Yönetici kararı:` satırıyla atıf verir. Aynı sahibin kendi yolundaki tüketici kayıtsız,
  iletide `Tüketici:` satırıyla.
