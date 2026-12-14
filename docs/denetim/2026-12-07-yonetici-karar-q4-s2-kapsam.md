# Yönetici kararı — Q4 S2/S5 kapsamı: anahtarlı iki ölçüm bu turda yok

Tarih: 2026-12-07 · Plan: docs/planlar/Q4.md @ 5c533198 · Kayıt: docs/denetim/2026-12-06-q4-ai-quality-2.md

Tür: (A) uygulama kararı, TL'nin sözüyle (2026-12-07: "kuruma özel ölçüme gerek var mı? … " → yönetici "atlayalım").

- `make eval-assistant t=hr-policy` ve `make eval-voice-outcome` EVAL_API_KEY ister; sunucuda `make eval-setup
  s=acme-corp-salih t=hr-policy` iki kez `gateway_unavailable` verdi (portal-api, litellm-admin, litellm, ingest-worker
  loglarında iz yok → istek servise ulaşmadan düşüyor; kök neden takipte).
- İki satır kabul tablosunda **bilgi** satırı (karar ölçütü değil; ai-quality-2). Bu turda S2 ve S5'ten çıkarılır;
  karar yedi ölçümle (patterns engine r=2, skills r=3, compaction r=6, harness r=3, tool-design r=3, retrieval r=3,
  fabrication r=3) ve hız / kararlılık satırlarıyla verilir. Eşikler değişmez.
- Takip: eval-setup kök nedeni (CLI süreci portal-api içinde, ops ayarları / kasadan gelen sırlar); düzeltilince iki
  ölçüm Qwen4 üzerinde bilgi olarak koşulabilir.
