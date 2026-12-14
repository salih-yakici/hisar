PLAN SÜRÜMÜ: `01e922c50f3329732562fb834a2b7d028a083a1d` — `docs/planlar/MH.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: Planın yönü doğru. Hazır bileşenler yeniden kullanılıyor, dört örnek dosyası davranışsız bir taşımayla tek klasörde toplanıyor, iç uç genişlemesi portal içinde kalıyor ve K5 ADR-090 ek 3 ile tutarlı. Bir (C) türü bulgu var: Asistan kartı API'de uygulanmayan bir kısıtı müşteriye sınır olarak gösteriyor. Buna ek olarak router'a iş kararı konuyor ve sınır satırlarının etiketi ile durumunda belirsizlik var. Şartlar plana işlenip TL'ye gösterilmeden kod yazılmaz.

BULGULAR (önem sırasıyla):

1. [YÜKSEK] [ANAYASA §7.10, §10 (ADR-102 madde 2 C: kullanıcıya görünen davranış)] docs/planlar/MH.md:336 (Tasarım › Hizmet kataloğu › Asistan) — Asistan kartı API kullanımının sınırı olarak `agent_calls_per_minute` gösteriyor. Bu kısıt API'de uygulanmıyor.
   Kanıt:
   - docs/11-kisitlar.md:141: "`agent_calls_per_minute` | tenant | 30 | portal-api "Asistana sor" (API tarafında anahtarın `rpm_limit`'i …) | 1.5 — portalda uygulanıyor".
   - Kova yalnızca iki yerde vuruluyor: `backend/modules/platform/adapters/call_keys.py:56` (portalın kısa ömürlü çağrı anahtarı) ve `backend/apps/portal_api/views/embed_service.py:224` (gömme oturumu).
   - `/v1/chat/completions` ile `assistant:<ad>` yolunda bu kova yok.
   - Mevcut etiket de `frontend/src/lib/limits/labels.ts:38` "Dakikada asistan çağrısı (portal)".

   Etki: müşteri API anahtarıyla gerçekte uygulanmayan bir sınırı görür, gerçek sınırı (anahtarın `rpm_limit`'i, takım RPM / TPM) görmez.

   Düzeltme: Asistan kartından `agent_calls_per_minute` çıkar. Sınır gösterilecekse yalnızca API'de gerçekten uygulanan kısıt (`team_rpm` / `team_tpm`, kurum geneli) yazılsın. Bunu kabul ölçütüne ve `services.test.ts` maddesine de işle.

2. [ORTA] [ANAYASA §4 satır 211 "Router … iş kararı vermez"; §6 madde 0] docs/planlar/MH.md:291-305 (Tasarım › Adım 1) — Hangi rolün müşteriye gösterileceği ve tür başına `context` / `dimensions` kuralı router'a yazılıyor.
   Kanıt:
   - Plandaki router işleri: `API_ROLES` listesi, `catalog.has(r) and catalog.model(r).customer` süzgeci, "`context`: ses türlerinde (`AUDIO_KINDS`) `None`", "`dimensions`: yalnızca gömme modelinde".
   - Aynı türden bir karar sözleşmede zaten var: `backend/modules/inference/contract.py:209-213` `ModelCatalog.available_models` (rol süzgeci + `customer` + bağlam), `:215` `customer_names`.

   Düzeltme: seçim ve alan kuralı `ModelCatalog` üzerinde, `available_models` emsaliyle tek bir yöntem olsun (ör. API'de görünen modeller, frozen görünüm). Router yalnızca `ModelOut.of` eşlemesi yapsın. Sözleşme değişikliği etki haritasına girsin. Birim testi `backend/tests/modules/inference/` altına, HTTP testi bugünkü dosyada kalsın.

3. [ORTA] [ANAYASA §4.2.6 sessiz hata; §13 Ekran dört durum] docs/planlar/MH.md:340-343 — Sınırlar `useTenantLimits()` ile `/tenants/me`'den okunuyor. Durum tanımı ise yalnızca iki model sorgusunu sayıyor.
   Kanıt:
   - `frontend/src/lib/tenant-limits/hooks.ts:8-11`: yüklenene kadar ya da hata olursa `TENANT_LIMITS_DEFAULT` döner.
   - Bu varsayılanda `request_input_tokens`, `search_per_minute`, `stt_file_max_bytes` … yok (`defaults.ts`).
   - Plan "Sınır satırı yalnızca yanıtta olan anahtar için çizilir" diyor. Bu durumda `/tenants/me` hatası sınır bölümünü sessizce boşaltır. `effectiveInput(context, limits.request_input_tokens)` de tanımsız girdiyle çalışır.

   Düzeltme: sayfanın durum toplamına üçüncü sorgu (`tenantQueryOptions`) eklensin. Biri bekliyorsa yükleniyor, biri hatalıysa hata gösterilsin; "Tekrar dene" üçünü de yeniden istesin. `models.test.tsx`'e kurum sorgusu hata durumu eklensin.

4. [ORTA] [ANAYASA §10 etki haritası (ADR-102 madde 4); plan iç çelişkisi] docs/planlar/MH.md:249 ile :81, :337 — S5 bilgi tabanında `search_per_minute` için "Dakikada arama (kurum geneli; portal ve API birlikte)" etiketini istiyor. Hazır çözüm notu ise "`limitLabel`, `formatLimit` — Aynen; yeni biçimleyici yok" diyor.
   Kanıt:
   - `limitLabel` etiketi `LIMIT_LABELS`'tan okuyor (`frontend/src/lib/limits/labels.ts:39` "Dakikada arama").
   - Bu adın başka tüketicileri var: `features/ops/components/{limit-dialog,tenant-limits}.tsx`, `features/tenant/components/tenant-summary.tsx`, `locales/en/ops.json:160`.
   - Plan iki yoldan hangisini seçtiğini yazmıyor: (a) `LIMIT_LABELS` değişir ve kurum ayarları ile operatör ekranında da etiket değişir, (b) `services.ts`'te özel durum dalı yazılır (§1.1 şüphesi).

   Düzeltme: yolu planda sabitle. Önerilen yol (a): etiket gerçeği her ekranda doğru söyler. Etkilenen ekranlar ve `labels.test.ts` etki haritasına yazılsın.

5. [DÜŞÜK] [ANAYASA §6 madde 0, §4.2 sihirli değer] docs/planlar/MH.md:312, :497-502 — `FABREON_API_KEY` adı ve `KEY_PLACEHOLDER = "sk-…"` `lib/api-examples/snippet.ts`'te tanımlanıyor. Buna rağmen adım 7'de `embed-snippets.ts` ve `wizard/step-try.tsx` aynı değişmezleri elle yazıyor.
   Düzeltme: iki dosya da ortam değişkeni adını ve yer tutucuyu `snippet.ts`'ten içe aktarsın.

6. [DÜŞÜK] [ANAYASA §6 madde 0] docs/planlar/MH.md:340 — "Sınır satırı yalnızca yanıtta olan anahtar için" kuralı `frontend/src/lib/limits/labels.ts:184` `customerLimits` içinde zaten var (anahtar süzgeci + etiket + biçim).
   Düzeltme: yeni satır kurucu yazılmasın. `customerLimits` anahtar listesi parametresiyle genelleştirilsin ya da aynen kullanılsın; plan bunu yazsın.

7. [DÜŞÜK] [ANAYASA §10 etki haritası, belge tüketicisi] docs/planlar/MH.md:81, :271 — Plan docs/11:140'ı "doğru, değişmez" sayıyor. Oysa satırın uygulayan sütunu "portal-api arama denemesi (1.5'te agent-service araç çağrısı)" diyor ve RAG API'sini anmıyor. Plan RAG API'sinin aynı kovayı kullandığını kendisi ölçtü (`knowledge/services/public_api.py:75`).
   Düzeltme: docs/11:140 uygulayan sütununa RAG API'si eklensin (adım 9 ya da ilgili adım; sahip değişen kodun sahibi kuralına göre).

Doğrulanan iddialar (karar etkilemez):
- `ModelCatalog.has/model/name/dimensions` ve `Model.customer` / `context` mevcut (`backend/modules/inference/contract.py:157-181`).
- vllm `reranker`, `stt`, `tts` `customer = true`; ollama'da bu roller yok (`infra/models.toml:53-60, 144-189, 203-207`).
- `/api/playground/models` yalnızca portal host'unda (`infra/traefik/dynamic.yml:85`).
- Ön yüzde `modelsQueryOptions`'un tek tüketicisi `quickstart.tsx`; `ModelOut` için `enumMap` ya da `<ad>Values` dizisi yok.
- `CodeBlock` `aria-label`'ı `pre`'ye koyuyor; adım 5 seçicisi bugün de tek öğe bulur.
- `playground.spec.ts:50-54` etiketleri korunuyor.
- `BrowseCard`, `SidePanel plain/wide`, `RadioGroup`, `Switch`, `formatDecimal`, `distinctModels`, lucide `Boxes` mevcut.
- `HISAR_API_KEY` geçen yerler planla birebir.
- openai-node README "Undocumented request params" alıntısı doğrulandı.
- Passthrough girdi bütçesi `input_budget` ile (`chat_service.py:64-76`).
- K5, ADR-090 ek 3 ("görünen metinlerde Hisar → Fabreon (… örnekler …)") ile tutarlı; ADR gerekmez.
- Dış sözleşme, göç ve saklanan ad değişmiyor.

TL onayı değerlendirmesi: Commit iletisinde §10 biçiminde `TL onayı:` satırı var; kapı bu yüzden açıldı. Ancak çağrı metnine göre "Onaylı (Önerilen)" sürüm 2 + maket + K1–K4 sonrasında verildi. K5 ve S3–S7 (S4 iç uca `reranker` ekliyor, S5 adım 9'u ekliyor; ikisi de (C) türü) bu onaydan sonra işlenmiş olabilir. K5 TL'nin kendi sözü olduğu için içeriği onaylıdır. S3–S7'nin son metninin TL'ye gösterildiği bu kayıttan doğrulanamıyor. Şartlarla açılacak sürüm 4, K5 ve S3–S7 dahil tam metinle TL'ye gösterilip yeni onay satırıyla commit'lenmeli; bu belirsizliği de kapatır.

Şartların durumu (önceki kayıt varsa): ilk tasarım turu, önceki kayıt yok.

TESLİM NOTLARI: (yalnızca KARAR: UYGUN'da) —

ÖNERİLER (karar etkilemez):
- "İstek başına girdi" satırı min(kurum sınırı, bağlam) gösteriyor. Sunucu `apply_output_cap` ile `max_tokens`'ı kurum çıktı tavanına çektiği için gerçek bütçe yaklaşık bağlam − `request_output_tokens` − güvenlik payı olur. Not satırı bunu söylüyor ama ana sayı müşteriye üst sınır gibi görünür. TL'ye maliyetsiz bir metin sorusu (B) olarak sunulabilir.
- Modeller sayfasında `hisar-…` model adları belirgin hale geliyor. K5'in amacı ("Hisar API key olmasın") ile model öneki konusu TL'ye ayrı soru olarak gidebilir (bu planın kapsamı değil; ADR-090 ek 3 teknik kimlikleri Hisar bırakıyor).
- `ApiExampleTabs` prop'undaki `Snippets | {curl; python}` birleşimi: adım 3'ten sonra iki dilli tüketici kalmıyorsa birleşim gereksiz (erken soyutlama, §4.2).
- Plan sürüm 3'te; sürüm 4 ADR-102 madde 5'teki iki sürüm hedefini aşar. Yönetici bunu TL'ye raporlasın.
- Adım 9 (limits.toml yorumu), TL isteğinin dışında kalan bir belge düzeltmesi (ADR-102 madde 5). Gerekçesi plandaki etiketle aynı gerçek; teslim tablosunda ayrıca gösterilsin.
