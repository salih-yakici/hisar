# TL yazılı istisnası — KT: kod ana oturumda, kapılar alt ajanla

Tarih: 2026-11-26

İstisna konusu: ANAYASA §10 adım 5 ve Kurallar ("kodu sahip ajan yazar"); ADR-098 Sonuçlar ("Ana oturum … kod
yazmaz"). KV'deki istisnanın (`2026-11-26-tl-karar-kv-ana-oturum.md`) aynısı; emsal değil, ayrı TL kararı.

TL'nin sözü (aynen): "Önerilerle onayla (Önerilen)" — plan KT sürüm 1, K1 önerisi: "kodu ana oturum yazar, kapılar
(auditor, reviewer) alt ajan; KV'deki gibi yalnızca bu plana TL istisnası kaydı".

Gerekçe: alt ajanların izin istekleri TL'nin mobil telefonuna düşmüyor; ana oturumun istekleri ulaşıyor.

Geçerlilik: yalnızca KT (`docs/planlar/KT.md`) kod adımları 1–5, teslim kapısına kadar. Kalıcı düzen ADR-098 ekiyle
(ayrı iş).

Uygulama:
- Kod adımlarını ana oturum (yönetici) yazar; sahip `frontend-engineer` (rol dosyası okunur), kayıtta sahip olarak kalır.
- `auditor` ve `reviewer` alt ajan olarak çağrılır; kayıtları metni değiştirilmeden yazılır.
- Her kod adımı commit'i şu satırı taşır:
  `TL istisnası: 2026-11-26 — "Önerilerle onayla (Önerilen)" — <yollar> (sahip: frontend-engineer, yönetici yazdı; kayıt docs/denetim/2026-11-26-tl-karar-kt-ana-oturum.md)`
