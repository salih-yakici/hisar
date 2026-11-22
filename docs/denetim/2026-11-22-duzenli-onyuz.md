PLAN SÜRÜMÜ: main HEAD e194e39a98b4688ab3541f1d045c90d6cbe01030 (`git rev-parse HEAD` ile doğrulandı). Düzenli denetim, kapsam: yalnızca `frontend/` (portal, operatör konsolu, vitest, e2e).
KARAR: ŞARTLI UYGUN
ÖZET: Otomatik kapıların hepsi yeşil: tsc, eslint, prettier ve vitest (104 dosya, 376 test). `any`, `@ts-ignore` ve gerekçesiz eslint-disable yok. §4.1 mimari testinin denetlediği kurallar tutuyor: özellikler arası import, veri katmanı, 400 satır sınırı, `transition-all`. Ama testin denetlemediği kurallarda sapma birikmiş:
- Rotalar ince değil.
- Sohbetin API tipleri elle yazılmış.
- 14 form react-hook-form + zod dışında.
- Tek tuşlu kısayol var.
- İzin denetimi tipsiz dizelerle yapılıyor.
- Özellikler sorgu anahtarlarını kopyalıyor.
- Güvenliğe duyarlı ekranların (MCP araç kuralları, onaylar, webhook) birim testi yok.
Bunların hiçbiri geri dönüşü pahalı bir temel hatası değil. Ancak yüksek bulgular (1–4) düzeltilmeden bu ekranların üzerine yeni iş kurulmamalı. Şartlar aşağıda.

ÖLÇÜMLER:
| Ölçüt | Değer |
|---|---|
| `npx tsc -b --noEmit` | çıkış 0, hata yok |
| `npx eslint src --quiet` / `eslint src` | çıkış 0; hata ve uyarı yok |
| `npx prettier --check src e2e` | bütün dosyalar uyumlu |
| `npx vitest run` | 104 dosya, 376 test, hepsi geçti (26 s); kaynakta 343 `it/test` çağrısı |
| Kapsam (v8; `*.gen.ts`, `components/ui`, testler hariç) | satır %37,65 · deyim %36,36 · dal %26,47 |
| Kaynak (test, gen ve ui hariç) | 546 dosya, 56.711 satır |
| Rotalar | 61 dosya, 4.323 satır; 150 satırı aşan 6 rota; rota kapsamı %0 |
| 300 satırı aşan dosya (bölünme sinyali) | 26 |
| 380 satırı aşan dosya | 5: `lib/errors.ts` 396, `components/shared/assistant-health.tsx` 394, `features/analytics/components/tenant-view.tsx` 391, `routes/_app/settings.tsx` 384, `features/assistants/components/assistant-wizard.tsx` 382 |
| `any` | 0 |
| `@ts-ignore` / `@ts-expect-error` / `@ts-nocheck` | 0 |
| `eslint-disable` | 6; hepsi `react-hooks/exhaustive-deps`, hepsinde gerekçe yorumu var (2'sinde gerekçe bir önceki satırda: `playground.tsx:150-152`, `use-chat-run.ts:137-138`) |
| `as` dönüştürmesi (üretim kodu, `as const` hariç) | 134; bunların 3'ü `as unknown as` (`task-run-view.tsx`); testlerde 67 |
| Non-null `!.` | 1 |
| `dangerouslySetInnerHTML` / `innerHTML` / `eval` | 0 |
| Token saklama | yok: localStorage'da yalnızca tema, dil, son e-posta ve onboarding bayrağı; sessionStorage'da taslaklar |
| Dış CDN | yok; CSP `default-src 'self'`, `connect-src 'self'` (`nginx-headers.conf:5`) |
| E2E | 33 spec dosyası, 38 test, 3.419 satır; CI e2e koşmuyor (§9 ile uyumlu) |
| §8: package.json'da olup tabloda olmayan | yok; `cn` 0.4.0 shadcn'ın kendi paketi (shadcn/ui satırı) |
| §8: tabloda olup kullanılmayan | **TanStack Table** (`package-lock.json`'da `react-table` yok) |

Özellik başına (test hariç satır / dosya / test dosyası / satır kapsamı):
| Özellik | Satır | Dosya | Test dosyası | Kapsam |
|---|---|---|---|---|
| assistants | 6.632 | 44 | 11 | %26 |
| analytics | 5.073 | 47 | 8 | %42 |
| ops (operatör konsolu) | 4.050 | 28 | 3 | %25 |
| mcp | 3.609 | 26 | **0** | **%0** |
| voice | 3.490 | 32 | 4 | %13 |
| access | 2.552 | 17 | 4 | %64 |
| collections | 2.110 | 21 | 6 | %30 |
| tasks | 2.099 | 15 | 3 | %25 |
| evaluations | 1.925 | 13 | 3 | %15 |
| landing | 1.853 | 12 | **0** | **%0** |
| tenant | 1.571 | 17 | 2 | %21 |
| skills | 1.403 | 10 | 1 | %8 |
| users | 964 | 14 | 3 | %87 |
| guardrails | 783 | 10 | 3 | %69 |
| conversations | 763 | 7 | 1 | %46 |
| api-keys | 759 | 12 | 3 | %78 |
| sandbox | 651 | 6 | 1 | %4 |
| auth | 560 | 14 | 2 | %39 |
| overview | 444 | 9 | 1 | %18 |
| webhooks | 357 | 3 | **0** | **%0** |
| approvals | 295 | 3 | **0** | **%0** |
| memory | 274 | 5 | 1 | %65 |
| onboarding | 168 | 3 | 2 | %96 |
| components/shared | 5.959 | 57 | 19 | — |
| lib | 3.163 | 49 | 20 | — |

BULGULAR (önem sırasıyla):

**Yüksek**

1. [ANAYASA §4.1 madde 4; docs/10 › Yığın "API tipleri … elle yazılmaz"] `frontend/src/lib/chat/types.ts:5-114` — Sohbet yanıtının tipleri elle yazılmış ("portal-api ChatOut ile aynı"). Oysa üretilmiş tiplerde `ChatOut`, `ChatStepOut`, `ChatSourceOut`, `ChatPendingActionOut` ve `ChatFileOut` var (`lib/api-types.gen.ts:5885`).
   - Kanıt (kayma): üretilmiş `ChatStepOut`'ta `pending: boolean`, `dry_run: boolean` ve `empty: boolean` zorunlu; elle yazılan `ChatStepRef`'te üçü de isteğe bağlı.
   - Kanıt (sonuç): kayma çift dönüştürmeyle örtülüyor: `features/tasks/components/task-run-view.tsx:34,41,43` `as unknown as ChatStepRef[]` / `ChatSourceRef[]` / `ChatFileRef[]`.
   - Aynı ihlal: `features/mcp/api.ts:111` `RuleApprover`.
   - Düzeltme: `lib/chat/types.ts`'yi `components["schemas"][…]` takma adlarına çevir. `TaskTranscriptOut.steps` gevşek tipliyse sorunu backend şemasında düzelt; çift dönüştürmeleri kaldır.

2. [ANAYASA §4.1 "routes/ — İNCE, yalnızca özellik bileşenlerini birleştirir"; §4.2.2] Altı rota sayfanın kendisi olmuş: veri hook'ları, hesap, eşikler ve durum dalları rotada.
   - `routes/_app/analytics_.calls.index.tsx` (351 satır, 8 hook): satır 106-116'da hesap, 141-156'da dört durum, 181 ve 223'te eşik.
   - `routes/_app/analytics_.outcome.$kind.tsx` (358 satır).
   - `routes/_app/settings.tsx` (384 satır, 13 hook): satır 81-90'da klavye dinleyicisi, 92-103'te kaydırma efekti.
   - `routes/_app/index.tsx` (175 satır, 11 hook, satır 39-130).
   - `routes/_app/analytics_.calls.list.tsx` (210 satır).
   - `routes/_app/analytics_.records.tsx` (142 satır).
   - Kanıt: rota kapsamı %0; `architecture.test.ts`'de "rota ince" kuralı yok.
   - Düzeltme: sayfa gövdelerini `features/analytics/components/calls-page.tsx` gibi özellik bileşenlerine taşı. Birden çok özelliği birleştiren bölümleri `-<ad>/` klasörüne al. Rotada yalnızca `validateSearch` ve bileşim kalsın. Mimari teste rota başına satır ya da hook sayısı sınırı ekle.

3. [ANAYASA §8 "react-hook-form + zod"; docs/10 › Yığın "Form"; §6 madde 1 / §1.1 madde 1] 14 form `useState` ve elle gönderimle yazılmış. İstemci tarafında şema doğrulaması yok, `lib/form-errors.ts` `applyServerError` ile alan hatası eşlemesi yok.
   - `features/mcp/components/mcp-panel/connect-form.tsx:20-60` (10 `useState`).
   - `features/mcp/components/api-connection.tsx` (12).
   - `features/mcp/components/tool-rules/rule-editor.tsx` (11).
   - `features/tasks/components/task-form.tsx` (9).
   - `features/webhooks/components/webhooks-panel.tsx`, `features/ops/components/limit-dialog.tsx`, `features/sandbox/components/sandbox-domains-panel.tsx`.
   - `features/mcp/components/mcp-panel/credentials-form.tsx`, `features/mcp/components/api-connection/credentials.tsx`.
   - `features/evaluations/components/candidate-list.tsx`, `features/evaluations/components/record-panel.tsx`.
   - `features/collections/components/search-panel.tsx`, `components/shared/chat/answer-feedback.tsx`.
   - Karşılaştırma: `useForm` kullanan 19 dosya var.
   - Düzeltme: veri girişi formlarını (en az MCP bağlantısı, API bağlantısı, araç kuralı, görev, webhook, kısıt) `useForm` + `zodResolver` + `schemas.ts`'ye taşı. Arama kutusu gibi tek alanlı denetimler kapsam dışı bırakılabilir; bu ayrım planda yazılmalı.

4. [ANAYASA §9, §4.2.11; ADR-040 / dört göz ekranları] Güvenliğe duyarlı arayüzlerin birim testi yok.
   - `features/mcp`: 26 dosya, 3.609 satır, %0. Yazma aracı açma, araç kuralları, onaylayıcı seçimi ve kullanıcı hesabı bağlama burada.
   - `features/approvals`: dört göz değişiklik isteği onayı, %0.
   - `features/webhooks`: %0.
   - `features/sandbox`: %4. `features/skills`: %8.
   - Toplam dal kapsamı %26,5.
   - Bu ekranlar yalnızca E2E'de koşuyor ve E2E yalnızca TL isteyince çalışıyor. Sonuç olarak CI bu ekranları hiç denetlemiyor.
   - Düzeltme: kural düzenleyici (koşul, etki, kanal), onay paneli kararları, webhook olay seçimi ve sandbox alan listesi için Testing Library davranış testleri. Saf kural fonksiyonlarını (`features/mcp/components/tool-rules/*`) ayrıca test et.

**Orta**

5. [ANAYASA §4.1 madde 6 "Tek tuş kısayolu yok (WCAG 2.1.4)"] `routes/_app/settings.tsx:81-90`: `window` üzerinde genel `keydown` dinleyicisi; `e.key !== "/"` değilse arama kutusuna odaklanıyor. Değiştirici tuş yok, kapatılamıyor.
   - Kanıt: `if (e.key !== "/" || typing) return … searchRef.current?.focus()`. Yer tutucu metin de "— / ile odaklan" diyor.
   - Düzeltme: kısayolu `Ctrl/⌘+K` gibi değiştiricili bir tuşa al ya da kaldır. Mimari teste `e.key === "<tek karakter>"` + `window.addEventListener("keydown"` taraması ekle.

6. [ANAYASA §4.1 madde 1 "ortak olan … lib'e"; §4.2.7] Özellikler birbirini import etmiyor ama aynı sunucu verisinin sorgu anahtarını kopyalıyor; önbellek bağı gizli ve kırılgan.
   - `["assistants"]` anahtarı üç yerde: `features/assistants/api.ts:21`, `features/mcp/api.ts:29`, `features/tenant/hooks/use-tenant.ts:41` (sabit dizeyle invalidate).
   - `["assistants","usage"]`: `features/evaluations/hooks/use-evaluations.ts:62,73`.
   - `["mcp","connections"]` iki yerde sabit dize: `features/assistants/api.ts:181` ve `features/mcp/api.ts:25` (yorum: "asistan formu da aynı anahtarı kullanır").
   - `features/tasks/api.ts:24,43` aynı `/assistants` ucunu ayrı anahtarla (`["tasks","assistants"]`) çekiyor. Yayın sonrası `["assistants"]` geçersiz kılınınca görev formunun listesi tazelenmiyor.
   - Aynı uç birden çok özellikte: `/users` (access, mcp, users), `/collections`, `/voice/voices`, `/mcp/catalog`.
   - Düzeltme: `lib/models`, `lib/chat` örneğindeki gibi `lib/assistants/`, `lib/mcp-connections/` vb. aç (api.ts + hooks.ts). Özellikler başka özelliğin anahtarını sabit dizeyle yazmasın.

7. [ANAYASA §7.18 "her uç koddaki izin kataloğundan bir izne bağlıdır"; §4.2.10] Ön yüzde izin denetimi tek yerden ve tipli değil. `lib/permissions.ts:68` `can(me, perm: Perm)` var (36 kullanım). Buna karşın şu dosyalar `readonly string[]` üzerinde ham `includes("platform.…")` yapıyor ve `Perm` tipini atlıyor:
   - `features/access/rules.ts:10-20`
   - `features/users/roles.ts:20,24,28`
   - `features/users/components/users-table.tsx:26`
   - `features/mcp/api.ts:116`
   - Sonuç: yazım hatası ya da katalogdan silinen izin derlemede yakalanmaz.
   - Düzeltme: bütün denetimleri `can()` ile ya da `Perm` tipli bir `hasPerm(perms, p: Perm)` ile yap; `Perms` tip takma adını `readonly Perm[] | readonly string[]` girişli tek yardımcıya bağla.

8. [ANAYASA §8 yığın tablosu ("TanStack (Router, Query, Table) … yürürlükte"); §6 madde 1] TanStack Table kurulu değil (`package-lock.json`'da yok). Sütun tanımı, sıralama durumu ve karşılaştırıcı ile tıklanınca sıralanan tablo elle yazılmış: `components/shared/assistant-health.tsx:200-230` (`COLUMNS`, `useState<{key,desc}>`, `[...rows].sort(...)`).
   - Sonuç: tablo gerçeği yansıtmıyor ve bileşenin işi elle yapılıyor.
   - Düzeltme (TL kararı): ya `@tanstack/react-table` eklenip bu tablo ona taşınır, ya da ADR ile §8 ve docs/10'dan çıkarılır.

9. [ANAYASA §4.2.3 "sihirli değer yok"; §4.2.7; olası §7.10] Sağlık eşikleri dağınık ve birbiriyle çelişiyor.
   - Hata oranı: `features/analytics/overview.ts:154,209` (≥ 0,05 uyarı), `routes/_app/analytics_.calls.index.tsx:181` (≥ 0,05), `routes/_app/index.tsx:76` (> 0,15 kötü, > 0,05 uyarı).
   - Memnuniyet: `overview.ts:198` (< 0,8), `routes/_app/index.tsx:128` ve `features/analytics/components/quality-ring.tsx:13` (0,8 / 0,6).
   - Bütçe: `routes/_app/index.tsx:100,111` (0,8), `overview.ts:150` (0,9).
   - Gecikme: `analytics_.calls.index.tsx:223` (1500 ms).
   - `CHECK_TARGET = 0.9` sabiti varken metin "%90"ı ayrıca sabit yazıyor (`analytics_.calls.index.tsx:281,285`).
   - Düzeltme: eşikleri tek modülde adlandır (`features/analytics/thresholds.ts`, panel ve operatör konsolu da oradan alsın). Kurumdan kuruma değişebilir sayılıyorsa (§7.10 ölçütü) TL kısıt kataloğuna alınmasına karar versin.

10. [ANAYASA §4.2.7 üçlü kuralı; §4.1 madde 5] CSV yazımı dört kez yazılmış:
   - `features/analytics/csv.ts:4`
   - `features/analytics/components/users-panel.tsx:218`
   - `features/analytics/components/value-export.ts:10`
   - `features/evaluations/report.ts:31`
   - Yalnızca sonuncusu hücreyi tırnaklıyor. Diğerleri e-posta, model adı ve asistan adını kaçışsız yazıyor; `value-export.ts:12` geçici olarak `replaceAll(";", ",")` yapıyor. Formül enjeksiyonu (`=`, `+`, `-`, `@` ile başlayan hücre) korunmuyor.
   - Başlıklar (`"tarih"`, `"hatali"`, `"eposta"` …) çeviriden geçmiyor.
   - Düzeltme: tek `lib/csv.ts` (`toCsv(headers, rows)`: BOM, `;`, tırnaklama, formül önekinin etkisizleştirilmesi). Başlıklar `t()` ile.

11. [docs/10 › Tasarım kuralları 7 "Tarih/sayı seçili dile göre, elle Intl yazılmaz"] Yerel sabit yazılmış (`"tr-TR"`), İngilizce arayüzde Türkçe biçim çıkıyor:
   - `features/tasks/components/task-limits.tsx:125,189`
   - `features/voice/components/detect-panel.tsx:131`
   - `features/voice/components/synthesis-list.tsx:13`
   - `features/analytics/components/user-budget.tsx:96,115`
   - Görünen ondalıkta `toFixed`: `features/evaluations/components/run-results.tsx:163`, `features/voice/components/tts-panel.tsx:92`, `features/assistants/components/wizard/step-behavior.tsx:73`, `features/assistants/components/playground.tsx:246`.
   - Düzeltme: `lib/format.ts`'deki `numberFormat` / `formatNumber`.

12. [ANAYASA §4.1 madde 3 "Dört durum"] Hata durumu boş durum gibi görünüyor:
   - `features/assistants/components/wizard/connections.tsx:47-50`: sorgu hatasında "Onaylı bir MCP bağlantın yok" yazıyor.
   - `features/assistants/components/wizard/step-capabilities.tsx:102`: aynı sorun.
   - `features/mcp/components/tool-rules/approver-picker.tsx:21-25`: hata dalı yok, liste boş görünüyor. Kullanıcı onaylayıcı seçmeden kaydederse "herhangi bir yönetici onaylar" davranışına düşer; güvenliğe duyarlı ve yanıltıcı.
   - `routes/_app/index.tsx`: 7 sorgu, hiçbirinde hata dalı yok; hepsi "—" gösteriyor.
   - Düzeltme: `isError` → `ErrorState` (ya da satır içinde `errorMessage` + yeniden dene). Onaylayıcı seçicide hata varken kaydetme engellensin.

**Düşük**

13. [ANAYASA §4.2.1 "Kodda Türkçe terim yok … JSON anahtarı; URL yolu"]
   - Depolama anahtarları: `features/assistants/components/template-picker.tsx:151-154` (`"katalog:ara"`, `"katalog:kategori"`, `"katalog:goster"`, `"katalog:sira"`), `features/assistants/components/assistants-list.tsx:61`, `features/mcp/components/mcp-panel/catalog.tsx:37-40` (`"mcp:barindirma"`, `"mcp:durum"`), `features/conversations/components/chat-home.tsx:134`, `features/collections/components/collections-panel.tsx:44`.
   - Koşu anahtarları: `chat-home.tsx:332` (`sohbet:…genel…yeni`), `features/assistants/components/playground.tsx:315` (`deneme`, `yeni`), `features/collections/components/chat-panel.tsx:74` (`koleksiyon`).
   - URL sekme değerleri: `routes/ops/tenants/$slug.tsx:21` (`"ozet","saglik","ayarlar","faturalama"`).
   - DOM özniteliği: `routes/_app/settings.tsx:97` ve `index.css:273` (`data-vurgu`).
   - Arama parametrelerindeki `uydu/uymadi/gecersiz` ve `olumlu/notr/olumsuz` değerleri backend'den geliyor (`backend/apps/portal_api/api/voice/calls.py:67,174`); kök neden backend denetimine bırakıldı.
   - Düzeltme: İngilizce anahtar ve değerler. Eski URL değerleri için `validateSearch`'te geçiş eşlemesi.

14. [docs/10 › Yığın "URL durumu validateSearch + zod"; §4.2.7]
   - Beş rota `validateSearch`'i zod'suz, elle `includes` + `as` ile yazıyor: `routes/ops_.login.tsx:15`, `routes/ops/assistant-health.tsx:11`, `routes/ops/tenants/$slug.tsx:26`, `routes/ops/tenants/index.tsx:11`, `routes/_app/tasks_.$taskId.tsx:13`.
   - `range` şeması altı rotada kopya: `routes/_app/analytics.tsx:25`, `analytics_.calls.index.tsx:33`, `analytics_.calls.list.tsx:25`, `analytics_.records.tsx:28`, `analytics_.outcome.$kind.tsx:29`, `analytics_.runs.index.tsx:18`.
   - Düzeltme: `features/analytics/range.ts`'de tek `rangeSearch` zod parçası; ops rotaları zod'a.

15. [ANAYASA §5 "O — yeni tür = yeni kayıt, if/elif zinciri değil"] `lib/errors.ts:346-391`: `errorMessage` ayrıntılı mesajı dört `if (error.code === …)` dalıyla kuruyor (`key_create_limit`, `content_blocked`, `sandbox_domain_limit_reached`, `template_invalid`). Dosya 396/400 satırda.
   - Düzeltme: `code → (details) => mesaj` kayıt defteri, mesaj tabloları gibi alan dosyalarına bölünmüş.

16. [docs/design-dna.md › Yapılmayacaklar "Emoji"] Arayüz metninde emoji: `features/assistants/components/satisfaction.tsx:39` ve `features/analytics/components/quality-vs-feedback-chart.tsx:104` ("👍 / 👎").
   - Düzeltme: lucide `ThumbsUp` / `ThumbsDown` simgesi ya da metin.

17. [ANAYASA §4.1 son cümle "architecture.test.ts … bunları denetler" — denetim boşluğu]
   - `frontend/src/architecture.test.ts` şunları denetlemiyor: rotanın inceliği, madde 4 (`fetch(` yalnızca `lib/api-client`), madde 6 (tek tuş), `components/shared` → `features` yönü.
   - `backend/tests/test_permissions.py:101` rol adı regex'i (`role\s*[!=]==\s*"owner"`), `features/users/roles.ts:24,28`'deki `r.value !== "owner"` / `target !== "owner"` karşılaştırmalarını yakalamıyor.
   - Hedef kaydın rolüne bakan bu kural backend'deki `Role.OWNER` kuralının (`modules/platform/domain/users.py:9-18`) aynası. §7.18 bunun serbest olup olmadığını söylemiyor: **anayasa boşluğu**, TL kararı gerekir.
   - Düzeltme: mimari teste eksik kuralları ekle; regex'i TL kararına göre genişlet.

18. [ANAYASA §4.2.3 "gizli durum, global değişken yok"] `components/shared/chat/use-chat-run.ts:100-116`: modül düzeyinde değişen `stores` haritası ve yalnızca test için dışa açılmış `clearChatRuns()`. Davranış docs/10 › Ekran durumu'nda belgeli; ama durum modül globalinde ve test yalıtımı üretim koduna kanca gerektiriyor.
   - Düzeltme: koşu deposunu `QueryClient` ya da uygulama kurulumunda verilen bir bağlam (sağlayıcı) üzerinden sahiplendir.

19. [ANAYASA §4.2.10] `features/voice/components/consent-page.tsx:48` `(view.error as { code?: string }).code`. Başka her yerde `instanceof ApiError` kullanılıyor.
   - Düzeltme: `view.error instanceof ApiError && view.error.code === …`.

ÖNERİLER (karar etkilemez):
- **Güvenlik riski, anayasada karşılığı yok.** `lib/session-state.ts` taslakları (gönderilmemiş sohbet mesajı `draft:<runKey>`, sihirbaz formu) sessionStorage'da kullanıcıdan bağımsız anahtarlarla duruyor. Çıkışta temizlenmiyor (`features/auth/hooks/use-logout.ts:9` yalnızca `location.assign`). Paylaşılan bilgisayarda aynı sekmede giriş yapan sonraki kullanıcı öncekinin taslağını görebilir. Çıkışta `hisar.` önekli anahtarlar silinmeli ya da anahtarlar kullanıcı kimliğiyle önek almalı. TL'nin §7'ye madde ekleyip eklemeyeceğine karar vermesi önerilir.
- `mutateAsync` + boş `catch {}` deseni yaklaşık 70 yerde. Hata mutasyon durumunda gösterildiği için yutulmuyor; yine de TanStack Query'nin `mutate(vars, { onSuccess })` biçimi aynı işi `try/catch`'siz yapar.
- `cn` iki yoldan içe aktarılıyor: 78 dosya `from "cn"`, 4 dosya `@/lib/utils`. Tek yol seçilmeli (shadcn'ın göç aracı doğrudan içe aktarmayı yazar).
- `use-chat-run.ts:136-139` ve `playground.tsx:148-152`'deki eslint bastırmaları geri çağırma niteliğindeki değerler için. React'in `useEffectEvent` kancası bu durum için tasarlandı. Bağımlılık gizlemek için kullanılmamalı (react.dev uyarısı); uygunluğu durum durum değerlendirilmeli.
- `chat-conversation.tsx:152-158` `useEffect` bağımlılık dizisi olmadan, her çizimde dinleyiciyi yeniden kuruyor.
- E2E'de sabit beklemeler: `e2e/embed.spec.ts:92` ve `e2e/support.ts:186` `waitForTimeout`. Koşula dayalı beklemeye çevrilmeli.
- `index.css:272` yorumu var olmayan `ayarlar.tsx`'e atıf veriyor (dosya `settings.tsx`).
- Vitest: jsdom 104 kez kuruluyor; sürenin %52'si bu. `pool: 'vmThreads'` ile süre kısalabilir.

Doğrulanan yetenek iddiası: `cn` paketi shadcn/ui'nin clsx + tailwind-merge yerine önerdiği kendi paketi. Lisans MIT; depo `shadcn-ui/cn`.

Kaynaklar:
- [shadcn changelog — cn (2026-09)](https://ui.shadcn.com/docs/changelog/2026-09-cn)
- [cn@0.3.0 README (jsDelivr)](https://cdn.jsdelivr.net/npm/cn@0.3.0/README.md)
- [shadcn registry utils.json](https://ui.shadcn.com/r/styles/new-york/utils.json)
- [react.dev — useEffectEvent](https://react.dev/reference/react/useEffectEvent)

İlgili dosyalar (mutlak yol):
- /Users/salihyakici/Documents/hisar/frontend/src/lib/chat/types.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/tasks/components/task-run-view.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/routes/_app/analytics_.calls.index.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/routes/_app/settings.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/routes/_app/index.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/mcp/components/mcp-panel/connect-form.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/mcp/components/tool-rules/approver-picker.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/access/rules.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/users/roles.ts
- /Users/salihyakici/Documents/hisar/frontend/src/components/shared/assistant-health.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/overview.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/csv.ts
- /Users/salihyakici/Documents/hisar/frontend/src/lib/errors.ts
- /Users/salihyakici/Documents/hisar/frontend/src/lib/session-state.ts
- /Users/salihyakici/Documents/hisar/frontend/src/architecture.test.ts
- /Users/salihyakici/Documents/hisar/backend/tests/test_permissions.py
