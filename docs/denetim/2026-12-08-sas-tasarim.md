# Denetim — SAS sürüm 2, sade sihirbaz / Değerlendir adımı / sade kart (tasarım kapısı)

Tarih: 2026-12-08 · Denetmen: auditor · Plan: docs/planlar/SAS.md @ 2e7a49a97ba913b58d0468234a076d959d77eac2

PLAN SÜRÜMÜ: `2e7a49a97ba913b58d0468234a076d959d77eac2` — `docs/planlar/SAS.md` (sürüm 2; 0dcf40c3'te iletide TL onayı satırı olmadığından denetim yapılmamıştı)
KARAR: UYGUN
ÖZET: Yalnızca ön yüz sunumu; API, şema, kayıt gövdesi ve saklanan veri değişmez. Her ihtiyaçta depoda olan kullanılır (`CapabilitySection`, `PublishChecks`, `usePublishCheck`, `AssistantBadge`, `StatusBadge`, `formatDecimal`, `evaluation` yuvası); ikinci kopya yok. Taşıma adımları (3, 8) ayrı ve davranışsız.

Doğrulananlar:
- Etki haritası `git grep` ile yeniden ölçüldü: `WizardStepId` (dependency-issues-parts.tsx:11, :27, :58, :118), `step: "try"` / `tab: "candidates"` (assistant-view.tsx:176, :254; assistant-wizard.tsx:222), `"guard"` adım başvurusu yok, birim testlerinde ilgili seçici yok, e2e satırları plandaki gibi.
- Ölçümler: assistant-wizard.tsx 396 satır, `Shell = last ? "div" : "form"` :238; `manage = canManage && !!evaluation` (step-try.tsx:64), `evaluation`'ı yalnızca assistant-page.tsx:104 verir → `manage = canManage` eşdeğer.
- Hazır çözümler var: `PublishChecks` (promote-dialog.tsx:22 aynı biçimde), `CapabilitySection` (wizard-parts.tsx:61, hata varsa açık, kapalıyken `hidden` fieldset), `formatDecimal` (lib/format.ts:41), `AssistantBadge` görünür metinli (docs/10:866 ürün kuralı 5).
- `onRunsSettled` geçişi depo desenine uyar (lib/chat/hooks.ts:27, live-answer.tsx:117).
- Altı boolean alanın `behavior` listesine taşınması doğrulama ve gönderim hatası adım seçimini çizildikleri adıma bağlar; kayıt gövdesi aynı.
- Sahiplik doğru (e2e test-engineer, gerisi frontend-engineer); yeni bağımlılık, §8 dışı teknoloji, üretilen şema değişikliği yok. S1 TL'nin onayladığı plan metninde.

BULGULAR (önem sırasıyla):
1. [ANAYASA §4.1; frontend/src/architecture.test.ts:72–91 (F1)] SAS.md:175, :266–267 — rota bileşeninde `queryClient.invalidateQueries` (useQueryClient) F1 kuralına takılır. ADR-102 madde 2 (A); karşılığı teslim notu 1.
2. [§10 etki haritası, ADR-101 / ADR-102 madde 4] docs/07-ajan-katmani.md:555 "son adımında "Değerlendir" ile koşar" etki haritasında yok. Karşılığı teslim notu 2.

TESLİM NOTLARI (teslimde doğrulanır):
1. Adım 5: geçersiz kılma `features/assistants/hooks/use-assistants.ts` içinde hook (ör. `useRefreshPublishCheck(id)`); `assistant-page.tsx` erken dönüşlerden önce çağırır, dönen işlevi `EvalPanel` `onRunsSettled`'a verir. Rotada `useQueryClient` ya da rota bağlamındaki `queryClient` yok. İletide `Tüketici:` satırı.
2. Adım 5: docs/07-ajan-katmani.md:555 "Değerlendir adımında koşar" anlamına getirilir; kodla aynı commit, frontend-engineer; iletide `Tüketici:` satırı.

ÖNERİLER (karar etkilemez):
- assistant-wizard.tsx adım 5'ten sonra 400 satırı aşabilir (architecture.test.ts:141); aşarsa davranışsız bölme, ADR-102 (A) yönetici kararı + kayıt.
- "Önceki değerde etkin, şimdi değil" deseni üçüncü kez yazılıyor; ortak hook ayrı iş olarak TL'ye sorulabilir.
- Adımdan çıkıldıktan sonra biten koşu kutuyu tazelemez; yayın penceresi açılışta yeniden okuduğu için zararsız, teslim raporunda bilinen sınır.
