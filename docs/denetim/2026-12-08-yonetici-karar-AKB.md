# Yönetici kararı — AKB: uygulama sapmaları

Tarih: 2026-12-08 · Plan: docs/planlar/AKB.md @ a4a8e889d5eb413937d73ddabc8c8e94c54fca2e (sürüm 2)

Tür: (A) uygulama kararı — davranışsız, planın kapsamında, sahibin (frontend-engineer) yolunda. Kayıt, ilgili commit'lerden ÖNCE yazıldı. TL'ye teslim raporunda tek tabloda bildirilir.

1. **Hat içi sıra 1 → 3 → 2.** Plan etki haritası `ASSISTANT_MODEL` için "adım 2 ile 3 arasında yalnızca test kullanır" diyordu; ama `code-standard.test.ts` › S16 ("lib dışa aktarımı ürün kodunda kullanılır") yalnızca testte kullanılan `lib` dışa aktarımını ihlal sayar ve taban listesine yeni satır eklenemez. Adım 3 (`start-links.ts` / `Quickstart`) `ASSISTANT_MODEL`'in ürün kodundaki tüketicisini önce ekler, ardından adım 2 `services.ts`'teki kullanımı kaldırır; her commit yeşil kalır. Adım 2 ile 3 arasında kod bağımlılığı ve ortak dosya yok. İçerik ve kabul ölçütü aynı. İlgili commit'ler: adım 3 ve adım 2 (iletilerinde `Yönetici kararı:` satırı).
