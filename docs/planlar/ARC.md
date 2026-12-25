# ARC — "MCP" sayfası "Araçlar" olur: tek liste, panelden ekleme, elle uç, sağlık, sistem başına yazma izni

**Durum: sürüm 2 (2026-12-25; yetkide sürüm 1'i yalnız daraltır, Kabul 1–5 aynı; tek genişleyen sayı karar 17; kayıt `docs/denetim/2026-12-25-arc.md` §2–§5), TL onayı 2026-12-25 "uygundur maketi uçtan uca yap, kodla main ile birleştir. sabaha kadar bana sormadan tamamlayabilirsin. Sonunda aldığın kararları yazarsın bakarız."** Dal `claude/arc` (main 2404247e). Maket: `docs/planlar/ARC-maket.html`. Göç 0132, yeni tablo yok, yeni bağımlılık yok, ANAYASA değişikliği yok. ADR-040 ve ADR-051'e ek ayrı belge commit'iyle, teslim kapısından önce girer.

## Sayfa 1 — TL için

- **TL isteği:** "İlk sayfada hazırda bağalanılmış sistmler gelmeli, daha sonra bağlantı ekle denildiğinde sağdan açılır pencere ile eklenmeli. yine rest api de öyle olmalı. … Genel tasarım kalıbı böyle olmalı. Ek olarak, mümkünse bunların sağlık durumu da koyulabilir." ve "kendi json body'sini de girebilsin".
- **Kabul 1 (liste):** Sol menüde "Araçlar". Sayfa hep listeyle açılır: bağladıkların ve Hisar ile gelenler; arama, tür süzgeci, durum, kaç asistanın kullandığı. Eski adres yeni sayfaya gider.
- **Kabul 2 (panel):** Ekleme (hazır sistem, MCP sunucusu, REST API) ve ayrıntı sağdan açılan panelde.
- **Kabul 3 (REST uçları):** API uçsuz kaydedilir; uç sonradan eklenir, düzenlenir, silinir. Gövde JSON örneğinden, JSON şemasından ya da alan alan girilir; cURL'den doldurulur, cURL'deki anahtar hiç okunmaz. OpenAPI yolu aynen durur.
- **Kabul 4 (sağlık):** Çalışıyor, yavaş, ulaşılamıyor, kimlik bilgisi geçersiz, henüz denenmedi; "Şimdi denetle". Veri değiştiren uç denetim için asla çağrılmaz.
- **Kabul 5 (asistan):** Yetenekler'de tek "Araçlar" bölümü; yazma izni sistem başına; asistandan çıkmadan yeni araç bağlanır. Eski asistanların yetkisi değişmez.
- **Riskli alanlar:** güvenlik ve yetki (`security` veto), kalite veto alanı (yazma araçlarının asistana verilmesi, `ai-quality`), veri (göç), dış sisteme istek.
- **Kapsam dışı:** operatör konsolunun kendi Araçlar'ı, belge araçlarının koleksiyon seçimi (Bilgi tabanı adımında kalır), bildirim / uyarı, sağlık geçmişi, E2E koşusu.
- **TL sorusu:** yok. Ara kararlar "Alınan kararlar"da, maketle farklar "Maketten sapmalar"da.
- **Adım → sahip:** 1 platform (eşikler) · 2–4 integrations (sağlık verisi, uç yönetimi, denetim) · 5 platform, 6 agent (sistem başına yazma) · 7 frontend (dört parça) · 8 test (e2e metinleri).
- **Risk:** orta. En riskli üç nokta: okuma ucunun sonradan yazmaya çevrilmesi, eski yazma izninin taşınması, denetimin gerçek sisteme dokunması. Üçü de testle kilitlenir. **Bilmen gereken:** anlamı değişen uç kapanır ve yeni ad alır (ör. `talep_ac_2`); yeniden açman gerekir.

## Teknik ek

### Bugün (ölçüldü, 2404247e)

- **REST uçları donuk.** `connections/services/api_connections_service.py::connect` en az bir işlem ister; sonradan ekleme, düzenleme, silme yok (`ports.py::ApiConnectionRepository`: create / get / operations / set_secret). `try_operation` yalnız READ.
- **Parametre türleri** `domain/api_tools.py::manual_operation`'da dört skaler. Gövde JSON şeması nesnesini zaten kabul eder (en çok 20.000 bayt); `build_request` sorguda listeyi yinelenen anahtar olarak zaten gönderir (en çok 50 değer).
- **Onay boşluğu (bugün erişilemez, düzenleme gelince açılır):** `harness/services/tool_setup.py::mcp_bindings` yazmayı `t.name in server.write_tools` ile belirler. Açık bir okuma ucu aynı adla POST'a çevrilirse `enabled_tools`'da kalır ve onaysız çalışır.
- **Onay ada bağlı:** `mcp_pending_actions`, `api_auto_tools`, `auto` kuralı, süren koşunun bağı ve değerlendirme beklentisi yalnız bağlantı + araç adı tutar. Köprü (`BridgeService.call`) bağlantı onayına ve açık listelere bakmaz.
- **Yayın zamanı seçim zamanı değildir:** `studio/services/publishing.py::restore` eski sürümün `api_auto_tools`'unu yeni sürüm olarak yeniden yayınlar; ilgisiz bir düzenlemenin yayını da öyle. "Uç, yayından yeni mi" karşılaştırması bu iki yolda eski seçimi geçerli sayar. Taslak API kanalına, önizleme ve değerlendirme gerçek yazmaya ulaşmaz; sorun yalnız yeniden yayındadır.
- **Yol kaçışı (bugün var, security ölçtü):** `build_request`'te `..` parçası httpx'te sadeleşir; istek temel adresin dışına çıkabilir.
- **Operatör onayı adresi onaylar:** kuyruk ad, adres, kart ve barındırmayı gösterir, işlemleri göstermez.
- **Uçsuz API onaylanabilir:** çalışan LiteLLM v1.103.4 (`faults/list_outcomes.py`) araçsız sağlam sunucu için `status: ok, tool_count: 0` döner.
- **Sağlık hiç ölçülmüyor.** `adapters/litellm_mcp.py::_list` `server_outcomes`'tan 401 / 403'ü `mcp_auth_failed`, kalan her şeyi `mcp_unreachable` yapar; geçidin kendi düşmesi ayırt edilmez, süre döndürülmez, zaman aşımı 40 sn.
- **Gerçek REST çağrısı** tek yerden geçer: `services/bridge.py::BridgeService.call`. api-bridge'in veritabanı kullanıcısı connections rolünü taşır; yeni sütun için ek yetki gerekmez, ama bugün hiç yazmaz.
- **Yazma izni tek anahtar:** `studio/contract/definition.py::Definition.mcp_write`. Varsayılan alanlar `to_dict`'te yazılmaz (parmak izi korunur). Şablon dışa aktarma bağlantıları ve yazma ayarını zaten düşürür.
- **Ön yüz:** `routes/_app/mcp.tsx` (`?tab=connections|catalog|rules`), `features/mcp/**`, `components/shared/side-panel.tsx::SidePanel`. Özellikler birbirini içe aktaramaz. OAuth dönüşü bulunulan yola gelir (`lib/account-link/api.ts::currentPath`); `domain/oauth.py::safe_return` her göreli yolu kabul eder, `/tools` için değişiklik gerekmez.
- **Göç:** baş `0131_ppy_project_shares`. `origin/claude/gti` ve `origin/claude/im` dallarının başı 0120, bekleyen göçleri yok; hiçbir uzak dalda ya da yerel worktree'de 0132 yok. **Çakışma yok.** İki dal `adapters/litellm_mcp.py`'nin beş satırına ve `test_litellm_mcp.py`'ye dokunur (LiteLLM yükseltmesi): sonra birleşen küçük metin çakışması çözer ve `server_outcomes` biçimini yeni sürümde yeniden doğrular.
- **Boyut (sınır 400 satır):** `mcp_service.py` 392, `definition.py` 383, `access_map.py` 301. `agent_runner.py` 400, `wizard-values.ts` 379, `features/assistants/schemas.ts` 371, `assistant-wizard.tsx` 381. Taşıma commit'leri Adımlar'da.

### Çözüm

1. **Sağlık verisi (göç 0132, var olan tablolara sütun).** `mcp_connections` ve `api_operations`: `health` (`unknown|ok|slow|unreachable|auth_failed`, CHECK, varsayılan `unknown`), `health_reason` (kısa kod), `health_latency_ms`, `health_checked_at`; `api_operations`'ta ayrıca `health_source` (`check|use`). Aynı göçte `api_connections.retired_names text[] NOT NULL DEFAULT '{}'` (Çözüm 6). RLS ve kiracı süzgeci tablodan gelir. `updated_at` değişmez. Ham yanıt ya da hata metni ne saklanır ne gösterilir ne loglanır. REST bağlantısının durumu saklanmaz: denenmiş uçların en kötüsü (ulaşılamıyor > kimlik > yavaş > çalışıyor), hiçbiri denenmediyse "henüz denenmedi".
2. **MCP yoklaması.** Yeni zamanlanmış iş `connections.check_health` 5 dakikada bir uyanır, süresi gelen onaylı ve kurum kimlikli bağlantıları (karma kipte kurum hesabıyla okuyan sunucuyu) geçidin araç listesiyle yoklar. Araç çağrılmaz, katalog ve açık araçlar değişmez. Sınırlı eşzamanlılık; bir bağlantının hatası ötekini durdurmaz, üst üste binen tur zararsızdır. `timeout`, `unreachable`, `upstream_error` → ulaşılamıyor. Geçidin kendi hatası (`internal`), sonuçta sunucu kaydının bulunmaması ve bizim süremizin dolması (geçit mi sunucu mu ayırt edilemez) → kayıt değişmez.
3. **REST denetimi.** Yalnız "Şimdi denetle" ile, köprünün yeni denetim ucundan ve aynı çıkış denetimiyle (`http_caller`, mcp-egress). Koşullar hem portalda hem köprüde sınanır: bağlantı onaylı ve kurulu, sınıf READ **ve** yöntem GET. Denetim ucu yalnız bağlantı kimliği alır, argüman almaz; değerleri ve sınıfı veritabanından okur. Bağlantı başına aynı anda tek denetim; portal–köprü istemci süresinin altında toplam süre bütçesi, yetişmeyen uç eski durumunda kalır ve yanıtta sayısı döner. Hız sınırı dış çağrıdan önce sayılır, Redis hatasında denetim yapılmaz. Var olan `try` yolunda köprü de READ arar. Zorunlu parametrenin örneği yoksa çağrı yapılmaz, neden gösterilir. Yanıt gövdesi köprüden portala dönmez; yalnız durum, neden kodu ve süre döner.
4. **Gerçek kullanım.** `BridgeService.call` sonucu okuyan ve yazan uçta durumu günceller; tek koşullu `UPDATE`: durum değiştiyse ya da son yazım bir dakikadan eskiyse ve uç hâlâ görülen ad, yöntem, yol, parametre ve gövdedeyse. Yalnız sağlık sütunları. Yazım hatası araç çağrısını bozmaz (`exc_info` ile loglanır, içerik yok).

   | Sonuç | Gerçek kullanım | Denetim |
   |---|---|---|
   | 2xx | çalışıyor / yavaş | çalışıyor / yavaş |
   | 401, 403 | kimlik bilgisi geçersiz | aynı |
   | 5xx, zaman aşımı, bağlanamama | ulaşılamıyor | aynı |
   | öteki 3xx / 4xx | kayıt değişmez | henüz denenmedi + "sistem cevap verdi ama örnek değeri kabul etmedi" |
5. **Kişisel hesap (`identity_mode=user`).** Otomatik yoklanmaz; durum yerine nötr "Kişisel hesapla çalışır". "Şimdi denetle" yalnız basan yöneticinin kendi bağlı hesabını kullanır; bağlı değilse `mcp_user_auth_required`. REST bağlantısı hep kurum kimliklidir. Kişinin kimlik hatası yalnız ona döner, kurum durumu olarak kaydedilmez; çalışıyor / yavaş / ulaşılamıyor kaydedilir.
6. **Uç yönetimi.** `POST /mcp/api/connections/{id}/operations`, `PUT` ve `DELETE …/operations/{name}`; izin `connections.manage`, denetim kaydı (içerik yok).
   - **Tek ilke: bir ad, bir anlam.** Ucun *anlamı* yöntem, yol, sınıf; yazan uçta ayrıca parametre ve gövdedir. Anlam değişince sunucu uca aynı işlemde **yeni ad** verir (`talep_ac` → `talep_ac_2`). Bırakılan ve silinen ad `api_connections.retired_names`'e girer, o bağlantıda bir daha verilmez. Ad elle değiştirilemez, temel adres değişmez.
   - Aynı işlemde: eski ad `enabled_tools` ve `write_tools`'tan ve katalogdan çıkar (yeni ad **kapalı** başlar), takım izni işi kuyruğa girer, eski ada bağlı `auto` kuralı devre dışı kalır, `deny` / `approve` / `second` kuralları yeni ada taşınır, denetim kaydı yazılır. Silmede `auto` kuralı aynı biçimde kapanır.
   - **Sonuç (P1 ve kalite K1 tek mekanizmada):** bekleyen onay, API otomatik listesi (geri yüklenen eski sürümdeki dahil), `auto` kuralı, süren koşu ve bekleyen açma isteği eski adı taşır; eski ad artık hiçbir şeyi çalıştırmaz. Yeniden açmak bunların hiçbirini canlandırmaz.
   - **Köprü son sözü söyler:** MCP `tools/call` yolu yalnız onaylı bağlantıda ve açık listedeki ucu çalıştırır (okuma `enabled_tools`'ta, yazan `write_tools`'ta). Bağlantı, liste ve uç tek sorguda okunur. `tools/list` onaydan önce de cevap verir (operatör onayı ona dayanır).
   - **Bekleyen onay görünür biçimde düşer:** harness, onay kararıyla sürerken aracın hâlâ açık yazma listesinde olduğunu ve bağlantının öneriden önce kurulduğunu kataloğdan yeniden okur (`McpServer.created_at`, isteğe bağlı yeni sözleşme alanı). Değilse işlem `failed` olur, var olan `mcp_action_expired` 410 döner; ileti "Araç değişti ya da onayın süresi doldu; asistandan yeniden iste". Yeni hata kodu yok. Kural MCP bağlantılarında da geçerlidir, yalnız daraltır.
   - **Yalnız açıklama, örnek ya da okuma ucunda parametre / gövde** değişirse ad ve açıklık korunur, katalog yenilenir; parametre / gövde değiştiyse sağlık `unknown` olur.
   - Yeni uç kapalı eklenir; açma `set_tools` yolundan (yazmada `four_eyes_write`). REST'te araçlar ve sınıf geçidin listesinden değil `api_operations`'tan okunur; yazan işlem bağlantı satırını kilitler ve seçilen adları yeniden denetler, artık olmayan ad 409 (`change_request_stale`). Düzenleme ve silme aynı kilidi alır. Ağ çağrısı kilit altında yapılmaz.
   - `api_operations_per_connection` uygulanır; DELETE yöntemi bugünkü gibi açılamaz. `McpToolsIn` listeleri alan sınırına (200) çıkar.
   - Yolda ve yol parametresinde `.` / `..` parçası (kodlanmış biçimi dahil) 422; kurulan adresin temel adresin altında kaldığı ayrıca denetlenir.
7. **Uç biçimi.** Sorguda metin / sayı listesi (`array` + `items`), yolda 422. Liste şeması `maxItems: 50`; fazlası kesilmez, `api_call_invalid` döner. Parametrede isteğe bağlı, skaler ve kısa `example` (yalnız `connections.manage` görür; modele ve araç şemasına gitmez). Elle gövde şemasında `example` / `examples` / `default` her derinlikte atılır (`properties` altındaki aynı adlı gerçek alan kalır). 20.000 bayt sınırı toplam girdi şemasına uygulanır. Ayrıntı yanıtı yeni `parameters`, `body_schema`, sağlık alanlarını taşır; `params` ve `has_body` kalır. OpenAPI'den gelen karmaşık parametre şeması düzenlemede bozulmadan korunur.
8. **Sistem başına yazma.** `Definition.mcp_write_connections: tuple[str, ...] | None` (son alan, `None` sözlüğe yazılmaz). Etkin küme tek sözleşme yardımcısından; **`mcp_write` kapalıysa küme her zaman boştur**:
   - `None` → bugünkü davranış (`mcp_write` açıksa seçili bütün sistemler); veri göçü yok, parmak izi aynı.
   - Açık liste → liste ∩ `mcp`; boş liste `None`'dan ayrı saklanır. Yalnız istek doğrulanırken: istekte liste varsa `mcp_write` ondan türetilir.
   - İstekte alan yok ya da `null` ise ("yok" sayılır, "hepsi" sayılmaz): kayıtta açık liste varsa liste ∩ yeni `mcp`; istek `mcp_write: false` ise boş liste. Kayıt `None` ve yazma açıkken `mcp` seçimi değişirse sunucu açık listeye geçer: eskiler açık, yeni sistem kapalı.
   - `widens_write`: eski koşul aynen **veya** etkin kümede yeni sistem. Değişiklik özeti eski ve yeni anahtarların birleşimini gezer; yazma satırı etkin kümeyi gösterir.
   - Harness'te küme bir kez, `AssistantDefinition.from_definition`'da hesaplanır; `mcp_write` = küme dolu. Yazma aracı ancak kanal izin veriyor **ve** bağlantısı kümedeyse bağlanır. `narrowed()` kapsamda `connections_write` yoksa kümeyi de boşaltır; tarayıcı yazması için açılan geçici izin bağlantı yazmasını açmaz.
   - Görev kapısı, bağımlılık denetimi, otomatik araç denetimi, şablon güncellemesi ve pazaryeri kurulumu aynı yardımcıyı kullanır. Bir sistemin yazması kapanınca araçları `api_auto_tools`'tan düşer. Pazaryeri paketi alanı taşımaz (doğrulamada reddedilir); kurulumda `None` kalır.
9. **Ön yüz.** `/tools` (sekmeler Araçlar, Hazır sistemler, Kurallar); `/mcp` arama parametrelerini (`tab`, `account`, `code`) koruyarak yönlenir. JSON örneği → şema ve cURL ayrıştırma tarayıcıda, saf fonksiyon. Arka uç `/mcp/*` öneki ve `features/mcp` dizini değişmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| MCP sağlığı | LiteLLM `server_outcomes` (kurulu); kendi MCP istemcimiz | Geçidin araç listesi. Kimlik, çıkış ve kiracı ayrımı zaten orada |
| Zamanlama | DBOS zamanlanmış iş (`wiring/jobs.py::build_schedules`) | Var olan `Schedule`; `connections.refresh_tools` ile aynı kalıp |
| REST denetimi | köprünün `try` yolu, `http_caller` | Aynı çağırıcı; `try` gövde döndürdüğü için dar sonuçlu ayrı uç |
| Hız sınırı | `RateBucket` + `RedisRateLimiter` | Var olan; yeni kova |
| Sağdan panel | `components/shared/side-panel.tsx` | Var olan; genişlik için `className` |
| Onayı uca bağlamak | `defined_at` + yayın zamanı (security önerisi); uç başına içerik özeti; ad değişimi | Ad değişimi: ada bağlı beş tüketici kendiliğinden geçersizleşir, koşu yolunda ek karşılaştırma yok. Zaman karşılaştırması sürüm geri yüklemede delinir |
| Tek denetim kilidi | var olan kira portu | Yeni bileşen yok |
| Uç formu | react-hook-form + zod (`useFieldArray`) | Yığında |
| JSON örneği → şema | zod (örnekten şema çıkarmaz); yığında çıkarıcı yok | Küçük saf fonksiyon; tek kullanım için bağımlılık eklenmez |
| cURL ayrıştırma | yığında yok | Küçük saf fonksiyon; yalnız yöntem, yol, sorgu adı ve JSON gövde |
| Kullanan asistan sayısı | `/assistants` listesi, `/assistants/dependency-impact` | Liste zaten tanımı taşır; yeni uç yok |

### Kısıtlar (`infra/limits.toml`, panel, docs/11)

| Anahtar (tenant) | Önerilen varsayılan | Aralık | Anlam |
|---|---|---|---|
| `connection_health_interval_min` | 10 | 0–1440 | MCP yoklama aralığı; 0 = otomatik yoklama kapalı |
| `connection_slow_ms` | 3000 | 100–60000 | bundan uzun süren yanıt "yavaş" |
| `connection_check_timeout_s` | 10 | 1–30 | denetim zaman aşımı |
| `connection_checks_per_hour` | 60 | 1–1000 | kurum başına "Şimdi denetle" |

Değerler ölçülmedi, öneridir. REST denetiminde bir istek o bağlantının uygun uçlarını en çok 4 eşzamanlı çağrıyla dener.

### Etki haritası (§10)

| Değişen | Tüketiciler | Adım |
|---|---|---|
| `connect`'in boş işlem listesini kabulü | portal `POST /mcp/api/connections`, `api-connect-form.tsx`, `review` | 3, 7b |
| `api_operations` artık değişken | `pg_bridge_store.py`, `pg_tool_catalog.py`, `set_tools`, bekleyen değişiklik istekleri, `pg_tool_rules.py`, değerlendirme beklentileri (eski ad: var olan "aracı bekliyor" uyarısı) | 3 |
| Bırakılan ad; `McpServer.created_at` | `harness/services/{run_resume,engine}.py`, `ports/core.py::PendingAction`, `pg_pending_actions.py`; sahte `tests/contracts/connections/fakes/tool_catalog.py`; `lib/errors-connections.ts` (`mcp_action_expired` metni) | 3, 6, 7a |
| Yol denetimi, liste sınırı | `openapi_spec.py`'den gelen uçlar (kayıtlı `..` içeren yol çağrıda reddedilir), `try_operation` | 3 |
| `BridgeService.call` yazar | `api/bridge_mcp.py`, `bridge_admin.py`, `apps/api_bridge/config.py` ("yalnızca okur" metni) | 4 |
| Geçit sonucu: geçit düşmesi ayrı, süre döner | `review`, `set_tools`, `refresh_catalog` (kullanıcıya dönen hata kodları aynen), IM / GTI dalı | 4 |
| `Definition` yeni alanı ve etkin küme | `studio/domain/{four_eyes,dependencies,template_update}.py`, `studio/services/{checks,appearance}.py`, `apps/shared/api/templates.py::DefinitionIO`, `marketplace/domain/package.py`, `template_export.py` (alan zaten düşer; testle kilitlenir) | 5 |
| `mcp_write` okuyanlar | `harness/domain/{assistant,subtask}.py`, `harness/services/{tool_setup,run_prepare,run_resume,agent_runner,assistant_resolver,subtask_tool,task_gate,agent_sources}.py` (küme `from_definition`'da hesaplandığı için `agent_runner.py`'ye satır eklenmez) | 6 |
| `evals/{engine_bench,team_bench}.py` | adla kurar, alan sonda: değişmez (koşu değil, içe aktarma denetimi) | 6 |
| `/mcp` adresi ve "MCP" adı | `app/{navigation,settings-index}.ts`, `quick-actions.tsx`, `group-dialogs-parts.tsx`, `dependency-issues-parts.tsx`, `template-readiness-parts.tsx` (+test), `wizard/mcp-picker.tsx`, `lib/account-link/api.ts` testi | 7a |
| Sihirbazda tek anahtar | `wizard-values.ts`, `schemas.ts`, `wizard-steps.ts`, `lifecycle.ts`, `lifecycle/diff-view.tsx`, `fork-dialog.tsx`, `step-try.tsx`, `embed-panel.tsx`, `embed-preview.tsx`, `delegates-card.tsx` | 7d |
| Ekran metinleri | e2e `api-connection, mcp-oauth, mcp, tasks-autonomy, tool-rules`; `docs/demo/sov-bt.md`, `docs/04-yerel-gelistirme.md:247`, `docs/10-portal-tasarim.md:967` | 8, 7a |

### Adımlar

Her satır bağımsız commit'tir ve kendi hedefli testleriyle yeşildir. Başka sahipli tek satırlar: `wiring/jobs.py` (platform-engineer) ve `tests/contracts/world.py` (test-engineer) sahibinin **ayrı commit'iyle** girer. `access_map.py` satırları uçla aynı commit'te olmak zorundadır (`test_access_map.py` iki yönü de ister): satırı platform-engineer yazar, iletide "satırı platform-engineer yazdı" denir; bu sahiplik boşluğu TL özetine girer. Üretilen dosyalar ve `infra/limits.toml` satırı "Bağlı dosya"dır.

| # | Sahip | İş ve dosyalar | Bekler |
|---|---|---|---|
| 0 | planner taslağı, yönetici commit'i | ADR-040 ve ADR-051 ekleri (`docs/adr/README.md`); teslim kapısından önce | yok |
| 1 | platform-engineer | Dört kısıt: `hisar_core/limits/catalog.py`, `infra/limits.toml` (devops danışma), docs/11; `world.py` satırları 1b: test-engineer, ayrı commit | yok |
| 2 | integrations-engineer · **security** | Göç 0132; `connections/contract/values.py` sağlık değerleri, `ports.py`, `adapters/{pg_tables,pg_mcp,pg_api_connections}.py`; docs/02 | 1 |
| 3a | integrations-engineer | Davranışsız taşıma: `mcp_service.py`'den araç açma (`set_tools`) ayrı servis dosyasına | 2 |
| 3 | integrations-engineer · **security, ai-quality** | Yol denetimi; uç ekle / düzenle / sil (yeni servis dosyası), ad değişimi, kural taşıma, kilit, uçsuz API, liste türleri, `example`, `McpServer.created_at`; portal uçları ve ayrıntı alanları, `access_map.py` satırları (platform-engineer); docs/03, üretilen tipler | 3a |
| 4 | integrations-engineer · **security** | Köprünün açık liste şartı, denetim servisi, geçit ve köprü denetimi, kullanım kaydı, zamanlanmış iş (`wiring/jobs.py` satırı 4b: platform-engineer, ayrı commit), `POST /mcp/connections/{id}/check`, liste yanıtında sağlık ve uç sayısı, `apps/api_bridge/config.py` metni; docs/03, docs/08 | 3 |
| 5a | platform-engineer | Davranışsız taşıma: `definition.py`'den doğrulama yardımcıları ayrı dosyaya (dosya 400'ü aşacaksa) | yok |
| 5 | platform-engineer · **security, ai-quality** | `mcp_write_connections`, etkin küme yardımcısı, `DefinitionIO`, dört göz, bağımlılık, şablon ve paket kuralı, geri alma sorgusu (docs/08); docs/03, üretilen tipler | 5a |
| 6 | agent-engineer · **security, ai-quality** | Harness'te yazma izni bağlantı başına; bekleyen onayın düşmesi; docs/07 | 3, 5 |
| 7a | frontend-engineer | Menü "Araçlar", `/tools`, `/mcp` yönlendirmesi, bağlantılar, kısıt etiketleri (`lib/limits/labels.ts`) | 1 |
| 7b | frontend-engineer | Liste, ekleme ve ayrıntı panelleri, sağlık, "Şimdi denetle"; docs/10 | 4, 7a |
| 7c | frontend-engineer | Uç formu: parametre, gövde (örnek / şema / alan alan), cURL, önizleme | 3, 7b |
| 7d-0 | frontend-engineer | Davranışsız taşıma: `wizard-values.ts`, `schemas.ts`, `assistant-wizard.tsx` içinden 400'ü aşacak olan | 7b |
| 7d | frontend-engineer · **ai-quality** | Sihirbazda tek "Araçlar" bölümü, sistem başına yazma, "Yeni araç bağla"; rota paneli prop'la verir (`assistants/new.tsx`, `-assistant/assistant-page.tsx`); docs/10 | 6, 7d-0 |
| 8 | test-engineer | e2e metin ve adres güncellemesi (koşulmaz) | 7d |

- **Paralel:** hat A 1 → 2 → 3a → 3 → 4; hat B 5a → 5 → 6 (6, adım 3'ün sözleşme alanını da bekler); 7a adım 1'den sonra. 7b'den sonra 7c ile 7d paralel olabilir (ayrı dosyalar; `locales/en` commit'i sıralı). Üretilen tipler iki hatta da değişir: commit'ten hemen önce güncel HEAD'den yeniden üretilir.
- **Göç yazan tek ajan** integrations-engineer. devops'a ayrı adım yok, compose değişmez.
- **Tip kuralı:** yeni yanıt alanları `T | None = None`; daraltılmayacak, çünkü eski istemci ve isteğe bağlı anlam ("yok" = bilinmiyor) kalıcı. Sağlık değeri yeni şemadır: `enumMap` satırları 7b'de, kaynak commit'inde enum testi kırılırsa satırı önce frontend-engineer yazar.

### Zorunlu koşullar (görüşlerden; görev özetine kaynak numarasıyla girer, teslimde tek tek doğrulanır)

Kaynak: **D** denetmen notu (kayıt §2), **G** security (§3), **A** ai-quality (§4). Ayrıntı kayıttadır; burada yalnız bağ ve seçilen yön.

| Adım | Koşullar |
|---|---|
| 0 | D1 iki ADR eki, yalnız bu planın kararları |
| 1 | D13 ön yüzde aralık 0 = "kapalı" (7a'da `count_off`); D2 `world.py` ayrı commit |
| 2 | G-K7 kiracı süzgeci + RLS, yalnız sağlık sütunları |
| 3 | G-P1 → Çözüm 6; A-K1 `auto` kuralı kapanır; G-K2 = D5 kilit ve yeniden denetim; G-K3 yol kaçışı; G-K5 = A-K4 örnek sızmaz; A-K5 liste kesilmez; G-K10 kaldırılan alana bakan kural yanıtta uyarı (`schema_warnings`), dört göz özetinde yöntem + yol; D6 Çözüm 6 ile kapanır (yeniden açılan uç başka addadır); D2 `access_map.py` |
| 4 | G-P1 köprü şartı; G-K4 = D8 onaylı bağlantı; D9 geçit sonucu ayrımı; G-K6 = D10 süre bütçesi, tek denetim; G-K7 = D11 koşullu yazım; D12 yoklama eşzamanlılığı; G-K11 logda yalnız durum, neden kodu, süre |
| 5 | G-K1 `mcp_write` kapalı = boş küme; D14 = A-K3 `null` = "alan yok"; D15 = A-K6 özet; G-K8 şablon güncellemesi alanı taşır; A-K7 otomatik araç ve bağımlılık denetimi; D3 dışa aktarma testi; G-K9 geri alma sorgusu |
| 6 | G-P1 bekleyen onay `failed`; G-K1 = A-K2 = D16 tek küme, alt görev ve tarayıcı yolu; D17 `frozen` özeti eski asistanda aynı |
| 7a | D3 iki belge; D13 |
| 7c | A-K4 `null` / boş liste zorunlu başlamaz, nesne listesi bütün öğelerden; G-K11 cURL değerleri şemaya geçmez, ham metin formda ve tarayıcı deposunda kalmaz, yolda anahtar uyarısı |
| 7d | A-K3 `mcp` seçimindeki her değişiklik açık listeye geçirir; kapanan sistemin araçları otomatik listeden düşer |
| hepsi | D4 400 satır; A-Genel harness talimatına (`catalog/harness`, `prompt.py`) cümle eklenmez |
| Dağıtım | G-K9 agent-service ve runs-worker portal-api'den önce ya da ikisi birlikte durdurulur; D18 dört göz notu |

**Çelişkide seçilen dar yön:**
- `defined_at` + yayın zamanı (G-P1) yerine ad değişimi: sürüm geri yüklemesini de kapatır.
- Yeniden açma ekranında "şu asistanlar bunu otomatik çalıştırıyor" uyarısı (A-K1) gereksizleşti: yeni adı otomatik çalıştıran asistan olamaz. Eski ad için var olan "artık açık yazma aracı değil" uyarısı çıkar.
- Dört göz parmak izine işlem tanımı eklenmez (sürüm 1): ad = anlam olduğu için eski istek kendiliğinden geçersizdir. D7'deki dağıtım anı 409'u da oluşmaz.
- D18: eski asistana sistem eklemek yazma açmadığı için (A-K3) onay istemez; onay, o sistemin yazması açılınca istenir.

### Testler (K = önce kırmızı, B = koruma)

- **Adım 2 (db):** K göç yukarı / aşağı, varsayılan `unknown`, CHECK; B başka kurum sağlık satırını okuyamaz ve yazamaz; sağlık yazımı `updated_at`'i değiştirmez.
- **Adım 3:** K yöntem / yol / sınıf (yazan uçta parametre ya da gövde) değişince uç yeni ad alır, eski ad iki listeden düşer, kapalı başlar; bırakılan ve silinen ad yeniden verilmez; eski ada bağlı `auto` kuralı kapanır ve yeniden açınca dönmez, `deny` / `approve` / `second` yeni ada taşınır; bekleyen açma isteği eski adı açamaz; gerçek Postgres'te eşzamanlı düzenleme ve açma, iki sırada da değişmiş uç açık kalmaz (G-T6); `.` / `..` / `%2e%2e` yolda ve parametrede red, son adres temel adresin altında (G-T7); uçsuz API kaydolur ve onaylanır; listeli yol parametresi 422; 51 değerli liste hata döner, istek gitmez (A-T7); `example` `connections.view`'a, araç şemasına, kataloğa, loga, denetim kaydına ve 422'ye girmez (G-T12), yalnız örnek değişince şema özeti ve gömme aynı (A-T5); 51 ve 200 araç açılabilir, 201 red. B yalnız açıklama değişince ad ve açıklık korunur, adet sınırı, DELETE açılamaz, `four_eyes_write`, izinsiz 403, başka kurum 404, OpenAPI şeması korunur, `mcp_auth_failed` / `mcp_unreachable` kodları aynı.
- **Adım 4:** K köprünün MCP yolu kapalı, onaysız ve listede olmayan ucu çalıştırmaz, `try` ve denetim yazan ucu reddeder (G-T5); yazan uç denetimde hiç çağrılmaz (portal ve köprü ayrı, sayaç 0); daraltılmış uç çağrılmaz; sonuç tablosunun ve geçit ayrımının her satırı; onaysız bağlantıda, izinsizde (403), başka kurumda (404), Redis hatasında çağrı 0, süre dolunca kalan kayıt değişmez (G-T10); iki kurumlu yoklamada biri hata verince öbürü sürer (G-T11); gerçek svc rolüyle yazım çalışır, başka kurumda 0 satır (G-T13); eski denetim sonucu düzenlenen ucun `unknown` değerini ezmez (G-T14); kişisel kip arka planda yoklanmaz; aralık 0 iken yoklama yok; hız sınırı 429; sağlık yazımı patlayınca araç çağrısı başarılı döner. B SSRF reddi denetim yolunda da geçerli; onay öncesi `tools/list` çalışır.
- **Adım 5:** K etkin küme doğruluk tablosu (`None` / boş / dolu liste × `mcp_write` × `mcp` dışı ad); alan yok ya da `null` iken liste korunur, `mcp_write: false` boş liste yapar; `None` + yazma açıkken sistem ekleyince yenisi kapalı; küme büyüyünce dört göz; `["a"]` → `None` özetinde satır görünür (A-T9); şablon güncelleme, kopyalama, eski sürümü geri yükleme, teste yayınla / üretime al kümeyi kendiliğinden genişletmez ya da dört göze düşer, geri yükleme bugünkü muafiyetiyle saklı değeri aynen getirir (G-T9); pakette alan reddedilir; dışa aktarmada alan yok. B eski tanımın sözlüğü ve parmak izi sabit değerle aynı (A-T1); `test_change_requests_api` boş `mcp` + `mcp_write` durumu.
- **Adım 6:** K uç değişir, yeniden açılır, eski onay verilir: dış çağrı 0, işlem `failed`; aynısı sil / aynı adla ekle, ikinci onay, bağlantıyı silip aynı adla kurma için (G-T1); API `auto` değişen ucu onaysız çalıştırmaz, eski sürüm geri yüklendikten sonra da (G-T2); okuma bağıyla süren koşuda uç POST olunca çağrı 0, takım izni kalkmamışken de, yeniden açılmışken de (G-T3); iki sistemden biri yazabilirken öbürünün yazma aracı seçilende, yedekte ve `search_tools`'ta yok; aynısı alt görev, alt asistan, süren koşu, kademe 3 ve 4 için (A-T2); okuma kapsamlı ve yalnız tarayıcı yazmalı alt görevde açık listeye rağmen bağlantı yazma aracı 0 (G-T8, A-T3); pazaryeri kurulumu genişletmez. B göçten önceki bekleyen onay çalışır (G-T4); `test_mcp_write.py` ailesi değişmeden yeşil, `None` için araç adları ve şemaları aynı; `frozen` özeti aynı.
- **Adım 7 (vitest):** K yönlendirme `tab` / `account` / `code` korur; en kötü durum ve özet sayıları; JSON örneği → şema (iç içe, farklı alanlı nesne listesi, boş liste, null, kök liste, adı `example` olan alan, bozuk JSON), formdaki şema sunucunun girdi şemasıyla aynı (A-T6); cURL'de `-H`, `-u`, `--oauth2-bearer`, çerez, adresteki kullanıcı bilgisi ve sorgu değeri sonuçta yok; form dokunulmadan kaydedilince `mcp_write_connections` null kalır; yazma anahtarına dokunmadan yalnız sistem eklenince bile açık listeye döner ve yeni sistem kapalıdır (A-T8). B i18n ve enum testleri.

### Doğrulama

- Adım başına hedefli test, ruff, pyright; API değişen commit'te ayrıca `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts`. Tek tam koşu teslim kapısından önce. E2E koşulmaz.
- Ekran: tarayıcıda maketle yan yana, tr / en, dar ekran, klavye; `docs/design-dna.md` ve `docs/vendor/vercel-web-interface-guidelines.md`.
- **Sunucuda sonradan (birleştirmeyi engellemez):** `eval-tool-design` setine 8 sentetik senaryo, ai-quality'nin küçük ayrı planıyla; öncesinde "kalite korundu" denmez.
- **Dağıtım:** aynı `update.sh`; agent-service ve runs-worker portal-api'den önce güncellenir ya da birlikte durdurulur (docs/08). Yeni kısıt anahtarı bütün uygulama servislerini yeniden kurdurur. Geri alışta eski sürüm yeni alanı tanımaz ve yalnız `mcp_write`'a bakar, bu da daraltılmış izni genişletir: geri alınacaksa önce açık listesi tüm sistemlerini kapsamayan asistanlar sorguyla bulunur ve yazmaları kapatılır (sorgu docs/08'e, adım 5'te platform-engineer).

## Alınan kararlar

| No | Karar | Gerekçe |
|---|---|---|
| 1 | Sağlık var olan iki tabloda sütun; geçmiş tutulmaz | Yeni tablo ANAYASA §2 değişikliği isterdi |
| 2 | REST bağlantısının durumu uçlarından türetilir | İkinci doğruluk kaynağı oluşmaz |
| 3 | MCP otomatik, REST yalnız düğmeyle denetlenir | TL sınırı; REST örneği gerçek sorgudur |
| 4 | Yalnız GET yöntemli okuma ucu denetlenir; "okur" işaretli POST da çağrılmaz | Yazmama güvencesi beyana değil yönteme dayanır |
| 5 | Örnek değer uçta saklanır, modele gitmez; formda "gerçek kişi bilgisi yazma" uyarısı | Zorunlu parametreli uç başka türlü denenemez |
| 6 | Beklenmeyen 4xx yeşil gösterilmez | Sistem ayakta ama ucun çalıştığı kanıtlanmadı |
| 7 | Kişisel hesapta sağlık yoklaması yok | Bir kişinin hesabının durumu kurumun durumu değildir. Araç kataloğunun günlük yenilemesi bağlayan yöneticinin belirtecini bugün zaten arka planda kullanıyor; yoklama bunu 10 dakikada bire çıkarmaz |
| 8 | Yeni uç kapalı eklenir; anlamı değişen uç kapanır ve sunucu yeni ad verir; eski ad bir daha kullanılmaz | Verilmiş onay, otomatik izin ve kural ada bağlı; ad değişince eskisi hiçbir yolla dirilmez |
| 9 | Uç adı elle değiştirilemez, temel adres değişmez | Ad başka kayıtların anahtarı; operatör adresi onayladı |
| 10 | Uç değişikliği operatör onayı istemez | Operatör adresi onaylar, işlemleri görmez. Adresin gerçekten sabit kalması bugün `..` ile delinebiliyordu; gerekçe ancak yol denetimi (adım 3) girince geçerlidir |
| 11 | Liste türü yalnız sorguda | Yolda listenin ortak yazımı yok; gövdede JSON zaten var |
| 12 | JSON örneği ve cURL tarayıcıda çözülür, metin sunucuya gitmez | Sır ve kişisel veri sınırı |
| 13 | Eski asistanlar göçsüz taşınır; dokunulana kadar eski kural | Davranış ve parmak izi değişmez |
| 14 | Yazma iznine ya da sistem seçimine ilk dokunuşta açık listeye geçilir, eklenen sistem kapalı başlar | Yetki kendiliğinden genişlemez |
| 15 | "Yeni araç bağla" yalnız `connections.manage` olana; form kaybolmaz; onay bekleyen sistem pasif görünür | Rota paneli geçirir, özellikler ayrık kalır |
| 16 | Adres `/tools`; API öneki `/mcp` kalır | Dış yüzeyi yeniden adlandırmanın kazancı yok |
| 17 | Bir bağlantıda 200 araca kadar açılabilir (bugün 50) | 51. uçta "Asistanlara aç" hata verirdi; alan ve veritabanı sınırı zaten 200, tek sayı değişir |

## Maketten sapmalar

1. **cURL'deki sorgu değerleri kopyalanmaz.** Maket "Ör. değer" diye açıklamaya yazıyor; sorguda anahtar taşınabilir. Yalnız parametre adı alınır.
2. **Uç formunda "Örnek değer" alanı ve "Asistanlara aç" anahtarı eklenir** (okumada açık, yazmada kapalı başlar; bağlantı onaylı değilse görünmez). Biri sağlık, öteki kapalı ekleme kuralı için gerekli. İki göz kuralı açıksa yazma isteği onaya gider.
3. **Kişisel hesaplı bağlantıda sağlık rozeti yerine "Kişisel hesapla çalışır".**
4. **Mevcut özellikler ayrıntı panelinde kalır:** Hesabımı bağla, herkesin hesabını kaldır, Dene, Bağlam, OpenAPI'yi dosya ya da metinle verme, sınıfı daraltma, Sil. Makette yok, kaldırılması istenmedi.
5. **"REST API'de yazma" seçimi asistanda korunur** (kapalı / sor / otomatik ayarı ayrı bir kuraldır); aynı bölümün içinde durur.
6. **Kişisel hesap bağlama sihirbazdan yapılmaz:** sağlayıcıya yönlendirme kaydedilmemiş formu silerdi.
7. **Yerleşik araçların durumu** maketteki sabit metin değil: Açık, kurumda kapalı ya da kurulumda kapalı.
8. **"Kullanan" sayısı** kişinin görebildiği asistanları sayar.
9. **JSON örneğinde `null` ve boş liste alanı zorunlu başlamaz** (makette zorunlu): türü bilinmeyen zorunlu alan modeli değer uydurmaya iter.
10. **Uç adı düzenlenmez; anlamı değişen uç kapanır ve yeni ad alır** (karar 8, 9). Kaydetmeden önce panel bunu söyler. Maketteki sistemler, süreler ve sayılar örnek veridir, uygulanmaz.

## Açık bulgular (bu işte düzeltilmez)

- Bağlı MCP sunucusu bir aracını sonradan "okur"dan "yazar"a çevirirse araç açık okuma listesinde kalır. Bugünkü davranış; ayrı iş olarak TL'ye önerilir.
- **Değerlendirme tazeliği:** görev kapısı ölçümü yalnız asistan parmak iziyle eşler, araç şemasını kapsamaz; kapanmış aracın kayıtlı yanıtı da ölçümü yeşil tutabilir. Yazan REST ucunda ad değişimi bunu kapatır; MCP araçlarında ve okuma uçlarında kalır. Kapıya eklemek ölçüm tabanı değişikliğidir, ayrı iş.
- **`api_auto_tools` yalnız araç adı tutar:** iki sistemde aynı adlı yazma aracı varsa birine verilen otomatik izin, yazması açıksa ötekine de uyar. Bugün de böyle; sistem başına yazma daraltır, kapatmaz.
- **Silinip aynı adla yeniden kurulan bağlantı:** eski asistanların otomatik listesi, araç yeniden açılınca yeni bağlantıya da uyar (operatör onayı ve açma gerekir). Bekleyen onaylar bu işte kapanır, otomatik liste kapanmaz.
- **Sahiplik boşluğu:** `access_map.py` satırı ile uç aynı commit'te olmak zorunda, iki sahipli commit için kural yok.

## İzleme

| İstek | Madde |
|---|---|
| Menü "Araçlar", tek liste, sekmeler | Kabul 1; Çözüm 9; 7a, 7b |
| Önce liste, sağdan ekleme ve ayrıntı | Kabul 2; 7b |
| Uçsuz kayıt, uç ekle / düzenle / sil | Kabul 3; Çözüm 6; 3, 7c |
| JSON gövde, liste türleri, cURL, OpenAPI korunur | Kabul 3; Çözüm 7, 9; 3, 7c |
| Sağlık, "Şimdi denetle", yazan uç çağrılmaz | Kabul 4; Çözüm 1–5; 2, 4, 7b |
| Tek "Araçlar" bölümü, sistem başına yazma, yeni araç bağla | Kabul 5; Çözüm 8; 5, 6, 7d |
| Uç değişince eski onay ve otomatik izin geçersiz (security, ai-quality) | Çözüm 6; 3, 4, 6; G-T1–T6 |
| Eski asistan yetkisi genişlemez | Kabul 5; Çözüm 8; Testler 5, 6 |
| Eski `/mcp` yönlenir | Kabul 1; Çözüm 9; 7a |
