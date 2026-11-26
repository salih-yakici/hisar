# TL yazılı istisnası — KV: kod ana oturumda, kapılar alt ajanla

Tarih: 2026-11-26

İstisna konusu: ANAYASA §10 adım 5 ve Kurallar ("kodu sahip ajan yazar"); ADR-098 Sonuçlar ("Ana oturum … kod
yazmaz"). Sahiplik matrisi ve ek 5 madde 4'ün "başka sahipli dosya" tanımı bu düzene tam oturmuyor (sahip ajan hiç
çağrılmıyor); bu bir anayasa boşluğudur, kalıcı çözümü ADR-098 eki.

TL'nin sözü (aynen): "Kapılar alt ajanla, kod ana oturumda (Önerilen)". Kapsam sorusuna cevap:
"Onayla; istisna yalnızca KV (Önerilen)" (kalıcı düzen için ADR-098 eki sonra ayrı iş).

Gerekçe: alt ajanların izin istekleri TL'nin mobil telefonuna düşmüyor; TL telefondan izlerken iş onay bekleyip
duruyor. Ana oturumun izin istekleri telefona ulaşıyor.

Geçerlilik: yalnızca KV (`docs/planlar/KV.md`) kod adımları 1–5, teslim kapısına kadar. Emsal oluşturmaz; başka
planda gerekirse ADR-098 ekiyle (§10 "ADR gerekenler").

Uygulama:
- Kod adımlarını ana oturum (yönetici) yazar; plandaki sahip, okunacak rol dosyası (`.claude/agents/<sahip>.md`) ve
  kayıttaki sahiptir.
- `auditor` (tasarım ve teslim kapısı) ve `reviewer` alt ajan olarak çağrılır; kayıtları metni değiştirilmeden
  yazılır (§11 bağımsızlık korunur). security vetosu (adım 4) alt ajan olarak çağrılır.
- Her kod adımı commit'i şu satırı taşır:
  `TL istisnası: 2026-11-26 — "Kapılar alt ajanla, kod ana oturumda (Önerilen)" — <yollar> (sahip: <rol>, yönetici yazdı; kayıt docs/denetim/2026-11-26-tl-karar-kv-ana-oturum.md)`

Önceki kayıt `2026-11-26-tl-karar-ana-oturum.md` değiştirilmedi; KV için bu kayıt geçerlidir (tasarım kapısı 2. tur,
bulgu 4).
