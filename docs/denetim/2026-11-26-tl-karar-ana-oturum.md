# TL kararı: kod ana oturumda, kapılar alt ajanla (2026-11-26)

**Bağlam.** Alt ajanların izin istekleri TL'nin mobil telefonuna düşmüyor; TL telefondan izlerken iş onay bekleyip
duruyor. ADR-098 kod işini sahip ajana (alt ajan) verir.

**Soru (yönetici, seçeneklerle):** KV planı onaylı, tasarım kapısı sürüyor; §10 kapıları bağımsız ajan istiyor.
(a) kapılar alt ajanla, kod ana oturumda (önerilen); (b) KV işini ana sohbete taşı; (c) KV oturumunda alt ajanlarla
sürsün.

**TL kararı:** "Kapılar alt ajanla, kod ana oturumda (Önerilen)".

**Uygulama.**
- Kod adımlarını ana oturum (yönetici) yazar; plandaki sahip, okunacak rol dosyası ve kayıttaki sahip olarak kalır.
- `auditor` (tasarım ve teslim kapısı) ve `reviewer` alt ajan olarak çağrılır; bağımsızlık korunur.
- Danışma ve veto (devops, security) değişmez; security vetosu gerekirse alt ajan olarak çağrılır.
- İlk uygulama: KV (`docs/planlar/KV.md` sürüm 2). ADR-098'e kalıcı ek gerekirse ayrı TL kararıyla.
