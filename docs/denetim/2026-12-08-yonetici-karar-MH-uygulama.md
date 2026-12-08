# Yönetici kararı — MH: adım 2–4 uygulama sapmaları

Tarih: 2026-12-08 · Plan: docs/planlar/MH.md @ 68aafbbb39eb188da9482898817aaa83ed7b1af0 (sürüm 4)

Tür: (A) uygulama kararı — davranışsız ya da planın kabul ölçütüne hizmet eden, planın kapsamında, sahibin (frontend-engineer) yolunda. TL'ye teslim raporunda tek tabloda bildirilir.

1. **Hat içi sıra.** `embedding.ts`, `searchExample`, `defaultSpeech` adım 3 yerine adım 4'te (21144b52) geldi; `KEY_PLACEHOLDER` adım 7'de `snippet.ts`'e eklenecek. Gerekçe: ürün kodunda kullanılmayan dışa aktarım S16 kuralını kırar, taban satırı eklemek yasak.
2. **Test yolu.** Plan `routes/_app/models.test.tsx` diyor; test `routes/_app/-models/models-page.test.tsx`'te (TanStack router üreticisi `routes/` altındaki `.test.tsx`'i rota sanar; `-analytics/` emsali).
3. **Seslendirme TS örneğinde değişken adı.** OpenAI dışı `normalize` için `const extra = {…}` ve `...extra` (TL kararındaki yayma deseni aynen; `vllm` adı seslendirme servisi parametresi için yanıltıcı olurdu). Sohbette `const vllm` aynen.
4. **Hız sınırı notu.** Model kullanan beş kartın hepsinde "Kurumun bütün anahtarları birlikte; anahtarın kendi hız sınırı varsa o da uygulanır." notu. TL'nin B1 "not satırı yok" sözü sohbet kartının girdi/bağlam notu için verildi; hız notu tasarım kapısı şart 1'in ve plan Tasarım › Ortak hız sınırının parçası. Test sohbet notunda "bağlam"/"girdi" geçmediğini doğruluyor. TL'ye raporlanır.
5. **Küçük uygulama kararları** (commit iletilerinde `Tüketici:` satırıyla): `SpeechSettings` → `audio.ts` (lib özelliğe bağımlı olamaz; `voice/types.ts` yeniden dışa aktarır); `ASSISTANT_MODEL` → `chat.ts` (`quickstart.ts` yeniden dışa aktarır); Playground `Trans` değişkeni `{{env}}` = `KEY_ENV` (görünen metin aynı); bilgi tabanı Python örneğinde `import os` ilk satır (plan testi); bilgi tabanı kartında gerçek ad yerine `POST /v1/search` (maketteki gibi); vektör gömmede de "Gelişmiş" (toplu metin; maket bulgusu).
6. **Bilinen sınır (düzeltilmez, ayrı iş).** Panel Escape ile kapanınca odak açan karta dönmüyor (`SidePanel` tetikleyicisiz; aynı desen Skill'ler ve MCP katalog panelinde, asistan Erişim panelinde). `components/shared/side-panel.tsx` planda değil; ortak düzeltme ayrı iş olarak önerildi.

## Adım 6–10 eki (2026-12-08)

7. **`git grep HISAR_API_KEY -- frontend` boş değil.** Kalan satırların hepsi testlerdeki `not.toContain("HISAR_API_KEY")` beklentileri (planın istediği). Ürün kodunda, docs/03 ve docs/10'da yok. Kabul ölçütü ürün kodu ve belgeler için okunur.
8. **Adım 6 test dosyası.** Testler `api-keys-panel.test.tsx` yerine `components/key-usage.test.tsx` ve `components/quickstart.test.tsx`'te (router `Link` için gerçek rota ağacı, `renderRoute`); `api-keys-panel.test.tsx`'teki dört test değişmedi.
9. **390 taşması düzeltildi.** `CreatedView` köküne `min-w-0` (görsel doğrulamada bulundu, ea869c7d).
10. **Satır numarası kaymaları** (adım 7 docs/10 :374 → :396; adım 8 docs/03 satırları 4 aşağı) — içerik planla aynı.
