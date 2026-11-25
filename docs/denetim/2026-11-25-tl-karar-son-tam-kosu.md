# TL kararı — SON: tam test koşusu yalnızca sonda (2026-11-25)

- Bağlam: SON uygulaması sırasında TL "Döngüler çok uzun kısa dediğimiz iş bile saatler sürüyor ." dedi. Planın
  "Ortak kapılar" adım başı tam koşusunu öngörüyordu (tek kilitli tam koşu 10–15 dk, sırayla).
- Soru (aynen): "Haklısınız, işin çoğu beklemeye gidiyor. Her adım tek kilitle tam test koşusu yapıyor (10–15 dk, sırayla),
  zincir noktalarında reviewer bekleniyor, danışma ve onay mesajları gidip geliyor. SON'da kalan: ön yüz F4d ve F4e, A2
  (anayasa kapanışı), teslim kapısı. Kalanı nasıl hızlandıralım?"
  Seçenekler: "Tam koşu yalnızca sonda (Önerilen)" (kalan adımlar hedefli test + tsc/lint; düşük yükte tek tam koşu teslim
  kapısından önce; sonraki planlarda da bu düzen) / "Yalnızca bu plan için" / "Olduğu gibi devam".
- TL cevabı (aynen): "Tam koşu yalnızca sonda (Önerilen)"
- Uygulandığı commit'ler: 8688a43b F4d, 5aa27ac7 F4e, fc05def1, 040d5725, ac990fc3, db07676d. Tek tam koşu db07676d'de
  (pytest 3818 passed, vitest 653 passed; `scratchpad/final`), denetmen ara commit'leri ayrıca ölçtü.
- Kapsam: SON'un kalanı ve sonraki planlar (TL seçeneği). Kalıcı kural olarak anayasa / team-workflow metnine girmesi
  ayrı bir anayasa turu ister (teslim kaydı › anayasa boşluğu).
