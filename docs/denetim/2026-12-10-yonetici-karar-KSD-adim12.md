# KSD adım 11–12 — yönetici kararı (uygulama farkı, ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD.md` sürüm 2 @ d92679e9. Commit'ler: adım 11 5f79c6ee, adım 12 cddd4f40.

1. B1 (bileşim testi bulgusu): harness akış hata çerçevesi ve sentetik işaret ifadesi (`_SYNTHETIC`) yalnızca büyük
   harfli etiket kabul ediyor; guard kelime listesi engelini `Content blocked: word (output)` yaydığı için akışta
   `content_blocked` ayrıntısız kalıyor (ne `rule` ne `side`). Akışsız yol (`hisar_core`) doğru. Karar: harness ifadesi
   `hisar_core` etiket kuralıyla hizalanır (`[A-Za-z0-9_]{1,24}`), `word` etiketi akışsız yolla aynı ayrıntıyı üretir.
   adım 2 kararının (`2026-12-10-yonetici-karar-KSD-adim2.md`) devamı; agent-engineer ayrı commit'le, testli; bileşim
   testinin (d) durumuna akışta kelime engeli eklenir.
2. Adım 12 planın istediği platform-engineer danışması commit'ten sonra alınır (`gateway_support` okunur,
   değiştirilmez); sonuç bu dosyanın ekine yazılır.
3. B2 (özet soruyu katlarsa yargılanan metin özet olur): plan dışı, TL'ye teslimde risk ve ayrı iş önerisi olarak
   gider; bu işte düzeltilmez.
