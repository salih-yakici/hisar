# Denetmen kararları

ANAYASA §10 ve §12: her tasarım kapısı ve teslim kapısı kararı burada bir dosyadır. Kod bu kayıt olmadan yazılmaz;
uygulama commit'i kayda atıf verir.

- Dosya adı: `<YYYY-MM-DD>-<aşama>-<tasarim|teslim>[-n].md`
- İçerik: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı, KARAR, ÖZET,
  BULGULAR, ÖNERİLER). Kaydı uygulayan ajan
  yazar; denetmen dosya yazmaz.
- ŞARTLI UYGUN'dan sonraki yeniden denetim yeni dosyadır (`-2`, `-3`); önceki dosya değiştirilmez.
- TL onayı plan commit'inin iletisinde durur: `TL onayı: <tarih> — "<TL'nin sözü>"`.
- TL yama izni (§1.1) ADR + burada kayıt olur: `<tarih>-yama-izni-<konu>.md` (kapsam, gerekçe, kaldırma koşulu ve tarihi).
