# TL kararı: GH adım 5'te kod ana oturumda, kapılar alt ajanla (2026-11-26)

**Bağlam.** Alt ajanların izin istekleri TL'nin mobil telefonuna düşmüyor. TL'nin isteği (KV oturumu aracılığıyla, GH
oturumuna iletildi): "yeni alt ajan açma … kalan işi bu oturumda kendin yürüt". Ardından aynı gün TL kararı KV dalında
kayda geçti: `docs/denetim/2026-11-26-tl-karar-ana-oturum.md` (`claude/hopeful-morse-0cf99b`, commit `15463d54`).

**TL kararı (aynen, KV kaydından):** "Kapılar alt ajanla, kod ana oturumda (Önerilen)".

**Kapsam (GH).**
- GH adım 5'in kodu (`a7020103` ve teslim kapısı 3. kaydın şartlarını karşılayan düzeltme commit'i) ana oturumda
  (yönetici) yazıldı. Plandaki sahipler kayıtta sahip olarak kalır: `infra/host/window.sh`,
  `infra/host/compose_services.py`, `infra/Makefile`, `docs/08-dagitim.md` → `devops`;
  `backend/tests/test_compose_services.py`, `backend/tests/test_update_plan.py` → `test-engineer`.
- `auditor` (teslim kapısı) alt ajan olarak çağrılır; bağımsızlık korunur.
- Uygulayan commit'ler `TL istisnası:` satırıyla bu kayda atıf verir (ADR-098 ek 5 madde 4 biçimi).
- Süre: GH'nin bu PR'ı (salih-yakici/hisar#2). ADR-098'e kalıcı ek gerekirse ayrı TL kararıyla (teslim kapısı 3. kayıt,
  bulgu 2'deki anayasa boşluğu notu).
