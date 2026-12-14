# Denetmen kararları

ANAYASA §10 ve §12, ADR-105: her işin burada tek kayıt dosyası vardır. Kod bu kayıt olmadan yazılmaz; uygulama
commit'i kayda atıf verir.

- Dosya adı: `<YYYY-MM-DD>-<iş>.md` (işin ilk kaydının tarihi).
- Her karar sona numaralı bölüm olarak eklenir: `## <n>. Tasarım kapısı — <tarih>`, `## <n>. Teslim kapısı — <tarih>`,
  `## <n>. TL kararı — <tarih>`, `## <n>. Anayasa incelemesi — <tarih>`; kararı düşürme `## <n>. Tasarım kapısı —
  <tarih>` başlığıyla yazılır. Önceki bölüm değiştirilmez (CI kayda yalnızca sona eklendiğini denetler).
- Bölüm içeriği: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı ve plan yolu,
  KARAR, ÖZET, BULGULAR, TESLİM NOTLARI, ÖNERİLER); teslimde reviewer ve veto rollerinin karar satırı aynen ve kapanış
  (açık bulguyu kapatan commit'ler, doğrulayan rol). Kaydı yönetici yazar ve commit'ler; denetmen dosya yazmaz.
- Uygulama commit'i: `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. Karar kayıttaki son `Tasarım kapısı`
  bölümünden okunur; o bölümün ilk iki satırı `PLAN SÜRÜMÜ` (ilk SHA = `<plan-sha>`, tam ya da en az 7 hex) ile
  `KARAR: UYGUN`'dur. SHA commit'in atası, plan o SHA'dan beri değişmemiş, kayıt yalnızca sona eklenmiş olmalı (kaydın
  eklendiği commit'ten atıf yapan commit'e kadar her sürüm bir öncekini önek olarak içerir). Denetmenin kararı
  düşürmesi (§12) aynı `PLAN SÜRÜMÜ` ile yeni bir `Tasarım kapısı` bölümüdür. ADR-105 yürürlük commit'inin torunu olan
  commit'te eklenen kayıt bölümlüdür; bölümsüz dosya yalnızca öncekilerde tek tasarım bölümüdür
  (`.github/scripts/tl_approval.py`). Kayıtlarda `Kapı muafı: yazım` geçmez.
- TL onayı plan commit'inin iletisinde durur: `TL onayı: <tarih> — "<TL'nin sözü>"`.
- TL kararı (tek seferlik istisna, vazgeçme, tetik sorusu): işin kaydında `TL kararı` bölümü (söz aynen, kapsam).
  `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
- TL yama izni (§1.1) ADR + ayrı kayıt: `<tarih>-yama-izni-<konu>.md` (kapsam, gerekçe, kaldırma koşulu ve tarihi);
  işler arası geçerli olduğu için iş kaydına girmez.
- ADR-105'ten önceki dosyalar (`<tarih>-<aşama>-<tasarim|teslim>[-n].md`, `-tl-karar-`, `-yonetici-karar-`) arşivdir:
  geçmiş commit'lerin atıfları için durur, yeni kural doğurmaz.
