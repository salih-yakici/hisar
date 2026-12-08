PLAN SÜRÜMÜ: `ad34e5556e97228fcec4ba2ab4e8191c720df6de` — `docs/planlar/AKB.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Yön ("her şey kendi yerinde"), modül, hazır çözüm notu, etki haritası ve test planı doğru ve ölçülmüş; yama, yeni bağımlılık ya da kural kapsamı değişikliği yok. İki kullanıcıya görünen davranış hatası var. Birincisi, "Koleksiyonlar" yönlendirmesi kullanıcıyı göremeyeceği bir sekmeye gönderiyor. İkincisi, planın "bilgi kaybolmaz" iddiası yerleşik doküman asistanı için doğru değil. İkisi de kabul ölçütünü ya da kullanıcıya görünen davranışı değiştirdiği için (C) türünde. Yeni plan sürümü gerekir.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 madde 2 (kabul ölçütü), §13 Ekran; ADR-102 madde 2 (C)] docs/planlar/AKB.md @ad34e555 — Sayfa 1 › Kabul ölçütü tablosu ("Koleksiyonlar | `/collections` | `knowledge.collections.view`") ve adım 3 testi ("tek izinle (ör. `knowledge.collections.view`) yalnızca Koleksiyonlar") — yönlendirme yalnızca görme iznine bağlanmış, oysa metnin gösterdiği "koleksiyonu aç › API sekmesi" görüntüleyen kullanıcıda yok.
   Kanıt:
   - `frontend/src/features/collections/components/collection-detail.tsx:155`: `{level.changeAccess && <TabsTrigger value="api">API</TabsTrigger>}`;
   - `frontend/src/features/collections/access.ts:13`: `changeAccess: c.view_groups != null`;
   - `backend/apps/portal_api/api/knowledge/collections.py:38-39`: `view_groups`, `can_change_access` yanlışsa `None` döner;
   - `backend/modules/knowledge/contract/records.py:144-146`: `return principal.can(Perm.COLLECTIONS_MANAGE)`.

   Sonuç: API sekmesini yalnızca `knowledge.collections.manage` sahibi görür. `knowledge.collections.view` izni olan ama yönetme izni olmayan kullanıcı (`default_roles.py:21-22` görüntüleme kümesi) kılavuzda var olmayan bir sekmeye yönlendirilir. Planın "Bugün (ölçüldü)" bölümü bu koşulu ölçmemiş.

   Düzeltme: yeni sürümde Koleksiyonlar yönlendirmesini `knowledge.collections.manage` iznine bağla. Kabul tablosunu, Tasarım › adım 3 `links` hesabını ve adım 3 testini buna göre güncelle; testte görme izni olup yönetme izni olmayan kullanıcıda yönlendirme görünmemeli. Öteki seçenek, metni API sekmesini görmeyene uygun yazmak; bu bir TL metin kararıdır. Gömme `detail` cümlesi ("dokümanlarında aramak için Koleksiyonlar › koleksiyon › API sekmesine bak", Tasarım › adım 2) Modeller sayfasında (`platform.catalog.view`) herkese görünüyor; aynı kopukluk orada da var, metin aynı kararla yazılsın.

2. [ANAYASA §10 (planlanan iş ile ölçülen durum aynı olmalı, amaç sapması); ADR-102 madde 2 (C) kullanıcıya görünen davranış] docs/planlar/AKB.md @ad34e555 — Sayfa 1 › Risk ("Asistan ve koleksiyon API anlatımı yerinde olduğu için bilgi kaybolmaz") ve Ne değişir 2 — yerleşik doküman asistanının (`assistant:document-assistant`) API kullanımını portalda anlatan tek yer, silinecek Asistan kartı.
   Kanıt:
   - `frontend/src/lib/models/services.ts:259-279`: kart `ASSISTANT_MODEL` ile kaynaklı cevap örneği ve "Yerleşik doküman asistanı … Kendi asistanın için model alanına assistant:<kısa ad> yaz. API anahtarıyla gelen istekler yalnızca erişim grubu olmayan koleksiyonlarda arar." metnini taşıyor;
   - `git grep "document-assistant\|ASSISTANT_MODEL" -- frontend/src` (testler, yerel ayarlar ve üretilen tipler dışında) yalnızca `services.ts`, `chat.ts:11` ve `builtin-assistants.ts` (analitik / sohbet süzgeci) çıkarıyor;
   - yerleşik asistanlar `/assistants` listesinde değil (`lib/builtin-assistants.ts`: "Analitik süzgeci, sohbet ve listeler"), bu yüzden "asistanı aç › Dene ve yayınla › API ile kullan" yolu onlara ulaşmaz;
   - koleksiyon API paneli (`features/collections/components/api-panel.tsx:55-72`) yalnızca arama, yükleme ve durum örneklerini veriyor, kaynaklı cevap üreten çağrıyı değil (docs/03:360 bu çağrıyı tanımlıyor).

   Sonuç: AKB sonrası portalda yerleşik doküman asistanını API'den çağırma bilgisi kalmaz. Planın "bilgi kaybolmaz" iddiası bu kalem için yanlış ve TL'ye gösterilmedi.

   Düzeltme: yeni sürümde bu kaybı açıkça yaz ve TL'den karar al. Seçenekler: (a) kabul (bilgi yalnızca docs/03'te kalır); (b) yönlendirmelerden birinin açıklamasında bir satır (ör. Koleksiyonlar: "kaynaklı cevap için model `assistant:document-assistant`"); (c) koleksiyon API panelinde örnek. (c) "koleksiyon sayfası değişmez" kapsam dışını değiştirir ve etki haritasına `api-panel.tsx` girer (aynı sahip). Seçime göre `ASSISTANT_MODEL` silinmeyebilir; etki haritası satırı da buna göre yazılır.

3. [ANAYASA §10 (plan tek anlamlı)] docs/planlar/AKB.md @ad34e555 — Durum satırı ile gövde çelişiyor. Durum satırındaki yönetici kararı K1 metnini "Arama sonuçları şu modelle sıralanır: <ad>" olarak belirliyor (maketle aynı: `scratchpad/akb-maket.html`, "Sıralama › Arama sonuçları şu modelle sıralanır"). Sayfa 1 › K1 ile Tasarım › adım 2 ise başka metin taşıyor ("Doküman aramasında sonuçları <name>{{name}}</name> yeniden sıralar; doğrudan çağrılmaz."). Uygulayan ajan iki metinden birini seçmek zorunda kalır.
   Düzeltme: yeni sürümde Tasarım › adım 2 ve K1 metnini maketteki metinle değiştir; durum satırındaki "eski metnin yerine geçer" notu kalkar.

Doğrulanan iddialar (karar etkilemez, kayıt için):
- Tasarım › adım 2 "eski değer `catch` ile düşer": kurulu `@tanstack/react-router` (router-core 1.171.34) `Transitioner.js:28-41` açılışta `buildLocation({ search: true, _includeValidateSearch: true })` ile adresi kanonikleştiriyor. `router-core/dist/esm/router.js:911-923` doğrulanmış değeri (`model: undefined`) birleştiriyor. Depo dışı betikle ölçtüm: `/models?model=knowledge` kanonik adresi `/models`. İddia doğru; planlanan test geçebilir. Bugünkü `?model=xyz` testi (`models-page.test.tsx:122`) adresten düşmeyi denetlemiyor; yeni test denetleyecek.
- Etki haritası `git grep` ile yeniden ölçüldü (`KeyUsage`, `canSeeModels`, `SERVICE_IDS` / `ServiceId`, `apiServices` / `useApiServices`, `reranker`, `ASSISTANT_MODEL`, `searchExample`, `Quickstart`, çeviri metinleri). Eksik tüketici yok; başka sahipli tüketici yok. E2E seçicileri (`api-keys.spec.ts:14,35,44`, `i18n.spec.ts:21`) etkilenmiyor.
- Bilgi tabanı kartındaki kısıt değerleri kaybolmuyor: `tenant-summary.tsx:52` aynı anahtarları `customerLimits` ile gösteriyor.
- Asistan "API ile kullan" sekmesi yönetme izni olmayana da görünüyor (`step-try.tsx:66-70`). Asistanlar yönlendirmesi kurum asistanları için doğru.
- §8 / §6: yeni bağımlılık yok. TanStack `Link`, `can()` ve mevcut örnek kaynağı kullanılıyor; ikinci kopya yok. Kural kapsamı ve anayasa etkisi yok. Üretilen şema ve dış yüzey değişmiyor (`SERVICE_IDS` ön yüz sabiti; ADR-098 ek 3 uygulanmaz, plandaki gerekçe doğru).

Şartların durumu (önceki kayıt varsa): ilk tasarım kapısı; önceki kayıt yok.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (karar ŞARTLI UYGUN).
ÖNERİLER (karar etkilemez):
- `Quickstart({ links })` için üç boolean yerine rotada izinle süzülmüş bir yönlendirme listesi (hedef, başlık, açıklama) geçirmek daha düz olabilir. İkisi de §4.2.2'ye uyar; ayrıntıyı planner seçer.
- Bulgu 1'deki izin uyumsuzluğu gelecekte de tekrar edebilir: hedef sekmenin görünürlük koşulu (`changeAccess`) değişirse yönlendirme izni sessizce kopar. Testte yönlendirme izninin sekme koşuluyla aynı izin olduğu yorumla belirtilsin.
