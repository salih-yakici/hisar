# TL yazılı istisnası — KG: kod ana oturumda, kapılar alt ajanla

Tarih: 2026-11-26

İstisna konusu: ANAYASA §10 adım 5 ve Kurallar ("kodu sahip ajan yazar"); ADR-098 Sonuçlar ("Ana oturum … kod
yazmaz"). KV ve KT'deki istisnaların aynısı; emsal değil, ayrı TL kararı.

TL'nin sözü (aynen): "Önerilerle onayla (Önerilen)" — plan KG sürüm 1, K1 önerisi: "KT gibi kod ana oturumda, auditor /
reviewer alt ajan (TL istisnası, bu plana sınırlı kayıt)". Sürüm 2 K1'i değiştirmez.

Gerekçe: alt ajanların izin istekleri TL'nin mobil telefonuna düşmüyor; ana oturumun istekleri ulaşıyor.

Geçerlilik: yalnızca KG (`docs/planlar/KG.md`) kod adımları 1–5, teslim kapısına kadar. Kalıcı düzen ADR-098 ekiyle
(ayrı iş).

Uygulama:
- Kod adımlarını ana oturum (yönetici) yazar; sahipler `frontend-engineer` (`frontend/`) ve `devops`
  (`infra/keycloak/`), rol dosyaları okunur, kayıtta sahip olarak kalırlar.
- `auditor` ve `reviewer` alt ajan olarak çağrılır; kayıtları metni değiştirilmeden yazılır.
- Her kod adımı commit'i şu satırı taşır:
  `TL istisnası: 2026-11-26 — "Önerilerle onayla (Önerilen)" — <yollar> (sahip: <rol>, yönetici yazdı; kayıt docs/denetim/2026-11-26-tl-karar-kg-ana-oturum.md)`
