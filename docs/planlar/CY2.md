# CY2 — Aynı işlem iki kez yapılmasın, bildirim kaybolmasın

**Durum: sürüm 3 (2026-12-26), TL onayladı: "Uygun , evet pr aç main ile birleştir".** Sürüm 2'nin onayı: "Onaylıyorum kodu yaz bitir en son ne yaptığını özetle". Sürüm 3'ün farkı K7, K8, Y8 ve K6'nın son cümlesidir; K7 ve K8'in kodu teslim kapısı istemeden önce yazılmıştı (kayıt §14–§16). TL'nin sürüm 1'e sözleri: "Hata ne ise onu dön , cevap gelmiyorsa timeout almalı . Plan neden bu kadar büyüdü anlamadım" · "Tamam bunların hepsini ele al iş büyük olursa olsun . Burada saga patern uygulayabiliriz. Farklı düşünüyorsan Öner". Dal `claude/cift-yazma`; CY ile tek tam koşu, tek teslim kapısı.

## Sayfa 1 — TL için

Yeni mimari yok. Mimari kararlarımızda (ANAYASA §5) zaten yazan iki kuralın eksik kaldığı yerleri tamamlıyoruz.

**Kural 1 — Her işlemin sabit bir kimliği olur, aynı kimlik ikinci kez yapılmaz.**
- Otonom görev: sunucu tam o anda kapansa da tek tetik tek koşu.
- Sesli görüşme: tek kayıt. Bitiş bildirimi: kaybolmaz, bir kez gider. E-posta: yinelense de aynı kimlikle.
- Portal formu: bağlantı kopunca ikinci kayıt açılmaz. Yönetici onayı: değişiklik ve "onaylandı" birlikte yazılır.

**Kural 2 — Dış sisteme yazma adım adım izlenir (saga):** onaylandı → başladı → yapıldı / hata / zaman aşımı.
- Hata döndüyse o hata aynen görünür. Cevap gelmediyse: "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir."
- Zaman aşımından sonra asistan kendiliğinden yeniden yazmaz; yeniden denenirse uyarılı onay kartı çıkar.
- İşlem yapılıp sonra hata olduysa müşteri gerçek hatayı ve "işlem yapıldı" bilgisini alır; kütüphanesi isteği kendiliğinden yinelemez.
- Yarıda kalan istek ve internete çıkan kod da aynı akışa girer.
- Portal sohbetinde hatanın altında tek satır çıkar: "İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme." ya da "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir. Yeniden istemeden önce sistemde kontrol et." (sürüm 3, maket onaylı)

**Otonom görev, onaydan sonra (sürüm 3):** ikinci kişi onaylayınca görev kendiliğinden sürer, hata olursa yaklaşık 5 dakika yeniden denenir. Süresi dolmuş cevapsız onay kartı görevin sonraki çalışmasını artık durdurmaz.

**Saga önerine tek farkım:** otomatik geri alma koymuyoruz. Cevap gelmediyse yapıldı mı bilmiyoruz; "geri al" da onaysız yeni bir yazma olur. Kararı insan verir. Ayrı bir saga altyapısı da gerekmiyor, bugünkü kayıtlar yetiyor.

**Ayrıca:** yapılmış zorunlu adıma çıkan yanlış "yapılmadı" notu düzelir.
**Kabul:** her maddenin bugün düşen testi var, iş bitince geçiyor; CY'nin ölçütleri bozulmuyor.
**Riskli alanlar:** yazma onayı, veri (bir sütun), dış API. Kart uyarısının maketi TL'ye gösterildi ve plan ile birlikte onaylandı. Metni: "**Bu işlem daha önce yapılmış olabilir.** Önceki deneme zaman aşımına uğradı, sistemden cevap gelmedi. Onaylamadan önce {{bağlantı}} sisteminde kontrol et." Yeri: kartın başlığı ile alanları arasında, uyarı renginde simge ve metin. Açık soru yok.

## Teknik ek

### Ölçülen

- **Süre sırası** (LiteLLM v1.103.4, sahte sunucu, 24'er çağrı): sınırlar eşitken 24/24 bizimki önce doldu; bizimki uzunken 24/24 geçidinki doldu ve işaretsiz `isError: "Error: timeout"` geldi. Bugün araç 30, geçit kaydı 30, köprü 20 sn: varsayılanda sıra doğru. Kurum araç süresini 30'un üstüne çıkarırsa bozulur.
- Köprünün hatadaki `_meta`'sı geçitten aynen geçiyor. Çağrı sırasında kopma ile sistemin hatası aynı biçimde geliyor.
- İsteğin `_meta`'sı geçitte düşüyor; istek başlığı yalnız sunucu kaydında `extra_headers` varsa geçiyor.
- OpenAI Python SDK 2.33.0: 408 / 409 / 429 / 5xx iki kez yinelenir, `x-should-retry: false` durdurur.
- `voice_calls` anahtarı `(tenant_id, id)`; `insert_delivery` `source_key` ile, `notify_job` kendi kimliğiyle tekil.
- **Sürüm 1 düzeltmesi:** "ikinci onay aynı kuralı iki kez açar" yanlıştı; parmak izi değiştiği için `change_request_stale` döner. Gerçek sorun: uygulanmış istek "geçersiz" görünür.

### Durum akışı (dış yazma)

| Durum | `mcp_pending_actions` | `task_auto_writes` (kademe 3–4) |
|---|---|---|
| Onaylandı | `approved`, `started_at` boş | — |
| Başladı | `started_at` dolu, `outcome` boş | satır var, `ok` boş |
| Yapıldı | `outcome = done` | `ok = true` |
| Hata | `failed`, `outcome = error` | `ok = false` |
| Zaman aşımı / kesinti | `failed`, `outcome = no_reply` | `ok` boş kalır |

**Göç 0134:** `mcp_pending_actions.outcome text NULL`, CHECK bu üç değer. Gerekçe: bugün `failed` + `started_at` hem hata hem zaman aşımıdır, başarılı onaysız satır da sürenden ayrılmaz. Sütunsuz yolda uyarı için iletileri taramak, yarım istekte başarılı yazmaları da şüpheli saymak gerekiyordu. Eski satırlar boş kalır. Görev satırında "sürüyor" ile "zaman aşımı"nın ayrılması gerekmez: tekrar koruması ikisinde de tutmalı.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar |
|---|---|---|
| Süreç durumu | Genel saga tablosu ya da çerçevesi; DBOS + var olan satırlar | İkincisi; §5 deseninin kendisi |
| Köprünün "cevap gelmedi" bilgisi | Metin okumak; `_meta` | `_meta`; protokol alanı, geçtiği ölçüldü |
| İstemcinin yinelemesi | Yanıt saklama servisi; `x-should-retry` | Başlık; SDK'nın kendi yeteneği |
| Tekil kimlik | Yeni sütunlar; DBOS iş kimliği, birincil anahtar, `source_key`, `Idempotency-Key` | Var olanlar |

### Çözüm

**Y1. Zaman aşımı.** MCP çağrısında sınırımız `min(tool_call_timeout_s, 30)`; 30, connections sözleşmesinde tek sabit, geçit kaydı da onu kullanır. Süreyi uzatmış kurum bir şey yitirmez, geçit bugün de 30'da kesiyor. Köprü yalnız gönderdikten sonra cevap alamadığında `_meta["hisar/outcome"] = "no_reply"` koyar. Yazmada bizim süremizin dolması, `no_reply` ve geçitle bağın `call_tool`'dan sonra kopması CY'nin `outcome_unknown` yoluna girer; metin zaman aşımı metni, adım `error: "timeout"`. Bağlanamama, 4xx, 5xx, işaretsiz `isError` ve okumalar bugünkü gibi.
**Y2. Görev freni.** Tekrar koruması boş `ok`'ta zaten tutar; fren ve kademe kapısı `ok IS NOT TRUE` sayar.
**Y3. Uyarılı kart.** Thread'de aynı araç için `no_reply` satırı (sonrasında `done` yoksa) ya da görevde aynı özetle boş `ok` varsa karta isteğe bağlı `outcome_unknown_before` girer. Kurtarılan görev çağrısı kendi satırını bulursa kart yerine zaman aşımı denir.
**Y4. Alt görev süresi.** Yazma kapısı iptalde `unknown_write` işaretini koyup iptali yükseltir; `absorb` köke taşır.
**Y5. Yarım istek.** `PgRunStore` thread koşusunu `interrupted` ya da `cancelled` yaparken aynı işlemde koşunun başlamış ve sonuçsuz satırlarını `no_reply` yapar.
**Y6. Ağlı kod.** Arka planda ağ izinli `run_code`, çağrıdan önce `record_auto` ile işaretlenir; işaret varsa yeniden koşmaz. Ağsız kod değişmez.
**Y7. Hata + yinelememe.** `AppError`'a isteğe bağlı "yineleme" bilgisi; ortak hata yanıtı `x-should-retry: false` yazar. Koşu motoru, yazma yapılmış ya da zaman aşımına uğramış koşunun hatasını işaretler, iletiye kısa sözü ekler. Kod ve durum değişmez; beklenmeyen hata da `internal_error` 500 olarak aynı başlığı taşır.

**K1. Görev.** DBOS iş akışı kimliği `Idempotency-Key` olur; görev çağıranında kapsam görev kimliğidir (anahtar her tetikte değişiyor); 200 tekrar yanıtı kabul edilir, `last_run_id` yazılır. Arka planda anahtar, koşu satırı ve tamamlama `PgRunStore.enqueue`'da tek işlemde; yarım anahtar 24 saat kilitlemez.
**K2. Görüşme.** `call_id`'yi voice-agent başta üretir; `ON CONFLICT DO NOTHING`, satır yazılmadıysa tur ve iş de yazılmaz. Alan yoksa sunucu üretir.
**K3. Bildirim.** Kurtarılan iş koşuyu bitmiş ya da onayda bulursa `settle` yeniden çağrılır; webhook `source_key`'i koşu, durum ve işlemden oluşur.
**K4. E-posta.** `Notifier` iş kimliğini alır, `_send` tek yerde ondan türetilen Message-ID'yi yazar (özet, kiracı bilgisi yok).
**K5. Form.** Ortak kanca: anahtar yalnız 4xx'te yenilenir, ağ hatası ve 5xx'te kalır.
**K6. Yönetici onayı.** Uygulayan servis `uow.approvals.decide`'ı kendi işleminde çağırır; `approve` isteği yeniden okur, karar yazılmışsa yinelemez. `agent_action` da aynı kurala uyar (sürüm 3; sürüm 2'deki istisna kalktı).
**K7. Onaydan sonra sürdürme (sürüm 3).** Karar, kart, karar e-postası ve `harness.resume_task` DBOS işi aynı işlemde yazılır; portalın eşzamanlı sürdürme isteği kalkar. İş kimliği `task-resume:<işlem>`, yükte yalnız kiracı ve işlem kimliği; anahtar her denemede görev sahibine basılır. Yineleme var olan `RETRY_OUTBOX`; beklenmeyen hata da yinelenir, 4xx yinelenmez, tükenince içeriksiz log. **Saklanan ad:** `harness.resume_task` yeni eklenir, var olan ad değişmez (§8, ADR-096). Dağıtım `update.sh --maintenance`: portal-api ve runs-worker birlikte yenilenir. Geri dönüşte eski runs-worker bu adı tanımaz: önce bekleyen `harness.resume_task` işleri bitirilir; kalan iş yazma yapmaz, kart süresi dolana kadar bekler.
**K8. Süresi dolmuş kart (sürüm 3).** `TaskFire` yalnız karar verilebilen kartta bekler; süresi dolmuş kart yeni tetiği durdurmaz. Eski koşu değişmez, eski karttan yazma `mcp_action_expired`. Bütün cevapsız görev kartları için geçerlidir; görev yeniden çalışır, yeni kart açabilir ve bütçe harcar.
**Y8. Portal hata satırı (sürüm 3).** Portal sohbeti `error.details` içindeki `write` satırını (`done` / `no_reply`) hata iletisinin altında onaylı metinle gösterir; satır varken "tekrar dene" yönlendirmesi çıkmaz. TR ve EN.
**N1. Plan notu.** `plan_notice`'tan `r.recovered` koşulu kalkar.

**Karşı sisteme `Idempotency-Key`: önerilmiyor, bilinen kalan.** Kendiliğinden yineleme olmadığı için yalnız insanın yeniden onayında işe yarar; orada da yeni kart yeni kimliktir, eski kimliği taşımak argüman eşlemesi ister. Geçit için her köprü bağlantısının `extra_headers` ile yeniden kaydı, bilinmeyen başlığı reddeden sistemler için bağlantı ayarı gerekir.

### Etki haritası ve adımlar

| Adım | Sahip | İş | Dosyalar ve tüketiciler | Başlar |
|---|---|---|---|---|
| 1 | integrations-engineer | Y1 köprü ve sabit; sonra K6 (kendi servisleri) | `connections/{contract,adapters,services/bridge,api/bridge_mcp}`, `tool_rules_service`, `tool_opening`; `test_bridge*`, `test_api_connections`, `test_tool_rules` | hemen; K6 adım 2'den sonra |
| 2 | platform-engineer | K6 `approve` ve studio, Y7 hata alanı, K4 | `change_requests`, `publishing`, `skills`, `archive`, `hisar_core/errors`, `notification`, `smtp_notifier`, `FakeNotifier` | hemen |
| 3 | voice-engineer | K2 | `infra/voice-agent`, `modules/voice`; `test_call_log`, `test_call_analysis`, `test_agent`, `test_asterisk` | hemen |
| 4 | agent-engineer (A) | Göç 0134 ve portlar, sonra Y1–Y4, Y6, Y7, N1, K6 (`task_autonomy`) | `migrations`, `ports`, `write_gate`, `unknown_outcome`, `tool_middleware`, `toolbox`, `approval_card`, `code_tools`, `run_resume`, `litellm_mcp`, `pg_pending_actions`, `pg_task_autonomy`, `pg_tasks`, `engine`; CY testleri, `test_task_autonomy_db`; docs/02, 03, 07 | hemen; Y1 adım 1'in sabitinden, Y7 ve K6 adım 2'den sonra |
| 5 | agent-engineer (B) | K1, K3, Y5 | `run_service`, `pg_runs`, `pg_run_idempotency`, `webhook_service`, `pg_webhooks`, `task_fire`, `http_task_runs`, `workflows/tasks`, `wiring/infra`; `test_runs`, `test_workflows`, `test_http_task_runs`, `test_tasks_db` | 4'ün göç ve port commit'i |
| 6 | rag-engineer | K6 koleksiyon silme | `collection_archive` ve testi | adım 2'den sonra |
| 7 | frontend-engineer | K5; kart uyarısı (maket onaylı) | `create-key-dialog`, `project-form-dialog`, `profile-editor`, `template-upload`; `action-approval`, `task-approvals`, `task-run-view`, `approvals-panel` | hemen / 4'ün kart alanı |
| 8 | agent-engineer (A) | K7, K8 (yazıldı: `8f8e2627`, `4cff907b`); docs/07 "Onayda duran görev yeni koşu başlatmaz" cümlesi | `contract/jobs`, `workflows/tasks`, `action_approvals`, `task_fire`; `test_second_approval_db`, `test_task_resume_db` | kapıdan sonra |
| 9 | frontend-engineer | Y8 | sohbet hata gösterimi, `lib/errors`, çeviriler | kapıdan sonra |

1, 2, 3, 4 ve 7'nin form kısmı aynı anda başlar; 5, 4'ün ilk commit'inden sonra A ile yan yana yürür. `security`: 2, 4, 5. `public-api-engineer`: Y7, kart alanı, docs/03 duyurusu.

### Düşen testler

- **Y1:** köprüde geç cevap ve süre dolması → tek dış çağrı, ikinci deneme karta; bağlanamama, 4xx, 5xx, işaretsiz `isError` → aynı hata, yeniden denenebilir; kurum sınırı 60 iken etkin 30.
- **Y2–Y4:** zaman aşımında `ok` boş, eşikte kademe iner (Postgres); uyarı yalnız `no_reply`'dan sonra, `error` ve `done`'dan sonra yok; kesilen alt görevde kökte işaret.
- **Y5–Y7:** kesilen koşudan sonra kart, bitmiş yazmada yok; ağlı kod kurtarmada koşmaz, ağsız koşar; yazma + boş cevap → 502 `empty_answer` ve başlık, yazmasız koşuda başlık yok.
- **K1–K3:** aynı iş akışı iki kez → tek koşu; işlem ortasında düşme → anahtar da koşu da yok; üç görüşme POST'u → bir satır, bir iş; durumdan sonra düşme → bildirim bir kez.
- **K4–K6, N1:** iki denemede aynı Message-ID; ağ hatasında aynı, 422'de yeni form anahtarı; karar yazılırken düşme → değişiklik de yok; onaydan sonra yanlış plan notu yok.
- **K7, K8, Y8 (sürüm 3):** sürdürme önce 502 ya da kopan bağlantı → iş yineler, tek yazma; onaydan sonra ret 409; süresi dolmuş kartta yeni tetik koşar, dolmamışta bekler; portalda `done` ve `no_reply` satırı, satırsız hatada bugünkü görünüm.

**Doğrulama:** adım başına hedefli test; göç ileri / geri; hat sonunda CY ile tek tam koşu ve `make proxy-test`. E2E ve sunucu ölçümü yok.

### Bilinen kalanlar

- Geçit ile dış MCP sunucusu arasında çağrı sırasında kopma, sistemin hatasından ayrılamaz: hata sayılır, yeniden denenebilir. Köprümüzden giden REST yazmalarında ayrım vardır.
- İşlemi yapıp 5xx dönen sistemde yeniden deneme ikinci kayıt açabilir.
- Bağlantısı kopan ya da başlığı dinlemeyen istemci yinelerse yeni koşu açılır; docs/03'te yazma örneğine `max_retries=0`.
- Arka planda olmayan koşuda sonuç yazılıp bildirimden önce süreç düşerse webhook gitmez; sonuç okunabilir.
- Aynı Message-ID'li kopyayı elemek posta sunucusunun işidir.
- LiteLLM'in hesap belirtecini aynı anda iki kez yenilemesi: açık olduğu doğrulanmadı, onların kodu. Üç kez çöken koşunun "sürüyor" görünmesi: yineleme yapmaz.

- Asistan servisi onaydan sonra 5 dakikadan uzun kapalı kalırsa kart, süresi dolana kadar "görev sürüyor" der; ayrı arayüz işi.

### İzleme

| İstek | Madde |
|---|---|
| "Hata ne ise onu dön" | Y1, Y7 |
| "cevap gelmiyorsa timeout almalı" | Y1–Y5 |
| "bunların hepsini ele al" | Y1–Y7, K1–K6, N1 |
| "saga patern uygulayabiliriz" | Durum akışı; geri almama gerekçesi Sayfa 1'de |

### ADR-046 eki 2 (taslak; yönetici ayrı commit'ler)

> **Ek (CY2, 2026-12-26).** Dış yazma, §5 süreç yöneticisi deseninin durum akışıdır: onaylandı → başladı → yapıldı / hata / zaman aşımı (`mcp_pending_actions.outcome`; görevde `task_auto_writes.ok`). Dönen hata aynen verilir. Cevap gelmezse işlem kendiliğinden yinelenmez, sonraki deneme uyarılı onaya düşer, görev frenine sayılır. MCP süre sınırımız geçidinkini aşmaz. Telafi adımı yoktur. Yazma yapılmış koşunun hatası kendi koduyla ve `x-should-retry: false` ile döner.
>
> **Reddedilenler.** Otomatik telafi: işlemin yapıldığı bilinmez, silme yeni ve onaysız yazmadır. Genel saga tablosu ya da çerçevesi: DBOS ve var olan satırlar yeter. İşaretsiz her hatayı zaman aşımı saymak ve hata yerine 200 dönmek (TL). Geçidin hata metnini okumak: sözleşme değil. Yanıt saklayan tekrar servisi. Karşı sisteme `Idempotency-Key`: kendiliğinden yineleme olmadan kazancı küçük.
>
> **Geri dönüş koşulu.** Geçit taşıma hatasını yapısal ayırırsa dış MCP'deki kopma da zaman aşımı sayılır. Bağlı sistemler tekil anahtarı yaygın desteklerse güvenli yineleme değerlendirilir.
