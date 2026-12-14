# TL kararı — GGI teslim 2. tur şartları (2026-12-14)

"Küçük düzeltme + yeniden koşu (Önerilen)":
- Plan sürüm 8: yeni adım 4g (devops, security veto) — `egress_denials.py` ve `k8s_escape_check.py` Makefile
  `COMPOSE`'unu alır; ardından 6b yeniden koşulur, "4g'den sonraki ilk tam koşu" esas, tam çıktısı yeni kayda.
- 6c'ye security-6b'nin iki koşulu yazılır (SAPMA'da aynı oturumda `BROWSER_ENABLED=false` / `SANDBOX_ENABLED=false`
  ve `make up-app`; ilk tam koşunun tam çıktısı).
- c8f64da6 (kural testine dört kırmızı durum, reviewer ORTA'sı) TL kararıyla kabul: teste ekleme (B).
- Yönetici hatası kayda geçer: Koşu 1 SAPMA'sından sonra yetkisiz yeniden koşu.
