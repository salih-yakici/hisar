# ARC — "MCP" sayfası "Araçlar" olur: tek liste, panelden ekleme, elle uç, sağlık, sistem başına yazma izni

**Durum: sürüm 1 (2026-12-25), TL onayı 2026-12-25 "uygundur maketi uçtan uca yap, kodla main ile birleştir. sabaha kadar bana sormadan tamamlayabilirsin. Sonunda aldığın kararları yazarsın bakarız."** Dal `claude/arc` (main 2404247e). Maket: `docs/planlar/ARC-maket.html`. Göç 0132, yeni tablo yok, yeni bağımlılık yok, ANAYASA / ADR değişikliği yok.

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
- **Risk:** orta. En riskli üç nokta: okuma ucunun sonradan yazmaya çevrilmesi, eski yazma izninin taşınması, denetimin gerçek sisteme dokunması. Üçü de testle kilitlenir.

## Teknik ek

### Bugün (ölçüldü, 2404247e)

- **REST uçları donuk.** `connections/services/api_connections_service.py::connect` en az bir işlem ister; sonradan ekleme, düzenleme, silme yok (`ports.py::ApiConnectionRepository`: create / get / operations / set_secret). `try_operation` yalnız READ.
- **Parametre türleri** `domain/api_tools.py::manual_operation`'da dört skaler. Gövde JSON şeması nesnesini zaten kabul eder (en çok 20.000 bayt); `build_request` sorguda listeyi yinelenen anahtar olarak zaten gönderir (en çok 50 değer).
- **Onay boşluğu (bugün erişilemez, düzenleme gelince açılır):** `harness/services/tool_setup.py::mcp_bindings` yazmayı `t.name in server.write_tools` ile belirler. Açık bir okuma ucu aynı adla POST'a çevrilirse `enabled_tools`'da kalır ve onaysız çalışır.
- **Operatör onayı adresi onaylar:** kuyruk ad, adres, kart ve barındırmayı gösterir, işlemleri göstermez.
- **Uçsuz API onaylanabilir:** çalışan LiteLLM v1.103.4 (`faults/list_outcomes.py`) araçsız sağlam sunucu için `status: ok, tool_count: 0` döner.
- **Sağlık hiç ölçülmüyor.** `adapters/litellm_mcp.py::_list` `server_outcomes`'tan 401 / 403'ü `mcp_auth_failed`, kalan her şeyi `mcp_unreachable` yapar; geçidin kendi düşmesi ayırt edilmez, süre döndürülmez, zaman aşımı 40 sn.
- **Gerçek REST çağrısı** tek yerden geçer: `services/bridge.py::BridgeService.call`. api-bridge'in veritabanı kullanıcısı connections rolünü taşır; yeni sütun için ek yetki gerekmez, ama bugün hiç yazmaz.
- **Yazma izni tek anahtar:** `studio/contract/definition.py::Definition.mcp_write`. Varsayılan alanlar `to_dict`'te yazılmaz (parmak izi korunur). Şablon dışa aktarma bağlantıları ve yazma ayarını zaten düşürür.
- **Ön yüz:** `routes/_app/mcp.tsx` (`?tab=connections|catalog|rules`), `features/mcp/**`, `components/shared/side-panel.tsx::SidePanel`. Özellikler birbirini içe aktaramaz. OAuth dönüşü bulunulan yola gelir (`lib/account-link/api.ts::currentPath`); `domain/oauth.py::safe_return` her göreli yolu kabul eder, `/tools` için değişiklik gerekmez.
- **Göç:** baş `0131_ppy_project_shares`. `origin/claude/gti` ve `origin/claude/im` dallarının başı 0120, bekleyen göçleri yok; hiçbir uzak dalda ya da yerel worktree'de 0132 yok. **Çakışma yok.** İki dal `adapters/litellm_mcp.py`'nin beş satırına ve `test_litellm_mcp.py`'ye dokunur (LiteLLM yükseltmesi): sonra birleşen küçük metin çakışması çözer ve `server_outcomes` biçimini yeni sürümde yeniden doğrular.
- **Boyut (sınır 400 satır):** `mcp_service.py` 392, `definition.py` 383, `access_map.py` 301. Yeni servis kodu ayrı dosyaya; `definition.py` sınırı aşarsa önce davranışsız bölme commit'i (§4.2.12).

### Çözüm

1. **Sağlık verisi (göç 0132, var olan tablolara sütun).** `mcp_connections` ve `api_operations`: `health` (`unknown|ok|slow|unreachable|auth_failed`, CHECK, varsayılan `unknown`), `health_reason` (kısa kod), `health_latency_ms`, `health_checked_at`; `api_operations`'ta ayrıca `health_source` (`check|use`). RLS ve kiracı süzgeci tablodan gelir. `updated_at` değişmez. Ham yanıt ya da hata metni ne saklanır ne gösterilir ne loglanır. REST bağlantısının durumu saklanmaz: denenmiş uçların en kötüsü (ulaşılamıyor > kimlik > yavaş > çalışıyor), hiçbiri denenmediyse "henüz denenmedi".
2. **MCP yoklaması.** Yeni zamanlanmış iş `connections.check_health` 5 dakikada bir uyanır, süresi gelen onaylı ve kurum kimlikli bağlantıları (karma kipte kurum hesabıyla okuyan sunucuyu) geçidin araç listesiyle yoklar. Araç çağrılmaz, katalog ve açık araçlar değişmez. Geçidin kendisi cevap vermezse hiçbir kayıt değişmez.
3. **REST denetimi.** Yalnız "Şimdi denetle" ile, köprünün yeni denetim ucundan ve aynı çıkış denetimiyle (`http_caller`, mcp-egress). Koşul hem portalda hem köprüde sınanır: sınıf READ **ve** yöntem GET. Zorunlu parametrenin örneği yoksa çağrı yapılmaz, neden gösterilir. Yanıt gövdesi köprüden portala dönmez; yalnız durum, neden kodu ve süre döner.
4. **Gerçek kullanım.** `BridgeService.call` sonucu okuyan ve yazan uçta durumu günceller; durum aynıysa dakikada en çok bir yazma. Yazım hatası araç çağrısını bozmaz (`exc_info` ile loglanır, içerik yok).

   | Sonuç | Gerçek kullanım | Denetim |
   |---|---|---|
   | 2xx | çalışıyor / yavaş | çalışıyor / yavaş |
   | 401, 403 | kimlik bilgisi geçersiz | aynı |
   | 5xx, zaman aşımı, bağlanamama | ulaşılamıyor | aynı |
   | öteki 3xx / 4xx | kayıt değişmez | henüz denenmedi + "sistem cevap verdi ama örnek değeri kabul etmedi" |
5. **Kişisel hesap (`identity_mode=user`).** Otomatik yoklanmaz; durum yerine nötr "Kişisel hesapla çalışır". "Şimdi denetle" yalnız basan yöneticinin kendi bağlı hesabını kullanır; bağlı değilse `mcp_user_auth_required`. Kişinin kimlik hatası yalnız ona döner, kurum durumu olarak kaydedilmez; çalışıyor / yavaş / ulaşılamıyor kaydedilir.
6. **Uç yönetimi.** `POST /mcp/api/connections/{id}/operations`, `PUT` ve `DELETE …/operations/{name}`; izin `connections.manage`, denetim kaydı (içerik yok).
   - Temel adres ve uç adı düzenlemede değişmez (kural, asistan ve değerlendirme ada bağlı). `api_operations_per_connection` uygulanır. DELETE yöntemi bugünkü gibi araç olarak açılamaz.
   - Yeni uç **kapalı** eklenir; açma var olan `set_tools` yolundan (yazmada `four_eyes_write` aynen).
   - Düzenlemede yöntem, yol ya da sınıf değişirse, yazan uçta ayrıca parametre ya da gövde değişirse, uç **aynı işlemde** `enabled_tools` ve `write_tools`'tan çıkar, takım izni işi kuyruğa girer. Yeniden açmak ayrı karardır. Yalnız açıklama / örnek (okumada parametre / gövde de) değişirse açık kalır, katalog yenilenir.
   - Yöntem, yol, sınıf, parametre ya da gövde değişince ucun sağlığı `unknown` olur. Silmede uç listelerden de çıkar.
   - **Bekleyen açma isteği:** `set_tools`'un dört göz parmak izi bugün yalnız iki listeden hesaplanır; istek beklerken uç düzenlenirse onaylayan başka bir ucu onaylamış olur. REST bağlantısında parmak izi işlemlerin tanımını da kapsar: değişmişse `change_request_stale` 409. Düzenleme ile açma aynı anda gelirse bağlantı satırı kilidiyle sıralanır.
7. **Uç biçimi.** Sorguda metin / sayı listesi (`array` + `items`), yolda 422. Parametrede isteğe bağlı `example` (modele gitmez; araç şemasına girmez). Ayrıntı yanıtı yeni `parameters`, `body_schema`, sağlık alanlarını taşır; `params` ve `has_body` kalır. OpenAPI'den gelen karmaşık parametre şeması düzenlemede bozulmadan korunur.
8. **Sistem başına yazma.** `Definition.mcp_write_connections: tuple[str, ...] | None` (son alan, `None` sözlüğe yazılmaz). Etkin küme tek sözleşme yardımcısından:
   - `None` → bugünkü davranış (`mcp_write` açıksa seçili bütün sistemler); veri göçü yok, parmak izi aynı.
   - Açık liste → liste ∩ `mcp`; `mcp_write` sunucuda bu kümeden türetilir, istekte çelişirse liste geçerlidir.
   - İstekte alan yoksa ve kayıtlı taslakta açık liste varsa liste ∩ yeni `mcp` korunur: eski istemci yetkiyi genişletemez.
   - `widens_write`: eski koşul aynen **veya** etkin kümede yeni sistem.
   - Harness, alt görev, alt asistan, görev kapısı, bağımlılık denetimi, otomatik araç denetimi, şablon güncellemesi ve pazaryeri kurulumu aynı yardımcıyı kullanır. Pazaryeri paketi alanı taşımaz (doğrulamada reddedilir); kurulumda `None` kalır.
9. **Ön yüz.** `/tools` (sekmeler Araçlar, Hazır sistemler, Kurallar); `/mcp` arama parametrelerini (`tab`, `account`, `code`) koruyarak yönlenir. JSON örneği → şema ve cURL ayrıştırma tarayıcıda, saf fonksiyon. Arka uç `/mcp/*` öneki ve `features/mcp` dizini değişmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| MCP sağlığı | LiteLLM `server_outcomes` (kurulu); kendi MCP istemcimiz | Geçidin araç listesi. Kimlik, çıkış ve kiracı ayrımı zaten orada |
| Zamanlama | DBOS zamanlanmış iş (`wiring/jobs.py::build_schedules`) | Var olan `Schedule`; `connections.refresh_tools` ile aynı kalıp |
| REST denetimi | köprünün `try` yolu, `http_caller` | Aynı çağırıcı; `try` gövde döndürdüğü için dar sonuçlu ayrı uç |
| Hız sınırı | `RateBucket` + `RedisRateLimiter` | Var olan; yeni kova |
| Sağdan panel | `components/shared/side-panel.tsx` | Var olan; genişlik için `className` |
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
| `api_operations` artık değişken | `pg_bridge_store.py`, `pg_tool_catalog.py`, `set_tools` ve bekleyen değişiklik istekleri, araç kuralları, asistan tanımları, bekleyen yazma onayı (`run_resume.py`) | 3 |
| `BridgeService.call` yazar | `api/bridge_mcp.py`, `bridge_admin.py`, `apps/api_bridge/config.py` ("yalnızca okur" metni) | 4 |
| Geçit sonucu: geçit düşmesi ayrı, süre döner | `review`, `set_tools`, `refresh_catalog` (kullanıcıya dönen hata kodları aynen), IM / GTI dalı | 4 |
| `Definition` yeni alanı ve etkin küme | `studio/domain/{four_eyes,dependencies,template_update}.py`, `studio/services/{checks,appearance}.py`, `apps/shared/api/templates.py::DefinitionIO`, `marketplace/domain/package.py` | 5 |
| `mcp_write` okuyanlar | `harness/domain/{assistant,subtask}.py`, `harness/services/{tool_setup,run_prepare,run_resume,agent_runner,assistant_resolver,subtask_tool,task_gate,agent_sources}.py` | 6 |
| `evals/{engine_bench,team_bench}.py` | adla kurar, alan sonda: değişmez (koşu değil, içe aktarma denetimi) | 6 |
| `/mcp` adresi ve "MCP" adı | `app/{navigation,settings-index}.ts`, `quick-actions.tsx`, `group-dialogs-parts.tsx`, `dependency-issues-parts.tsx`, `template-readiness-parts.tsx` (+test), `wizard/mcp-picker.tsx`, `lib/account-link/api.ts` testi | 7a |
| Sihirbazda tek anahtar | `wizard-values.ts`, `schemas.ts`, `wizard-steps.ts`, `lifecycle.ts`, `lifecycle/diff-view.tsx`, `fork-dialog.tsx`, `step-try.tsx`, `embed-panel.tsx`, `embed-preview.tsx`, `delegates-card.tsx` | 7d |
| Ekran metinleri | e2e `api-connection, mcp-oauth, mcp, tasks-autonomy, tool-rules`; `docs/demo/sov-bt.md` | 8, 7a |

### Adımlar

Her satır bağımsız commit'tir ve kendi hedefli testleriyle yeşildir. Başka sahipli tek satırları (`access_map.py`, `wiring/jobs.py`, `tests/contracts/world.py`) **dosyanın sahibi yazar**, test gereği kaynağın commit'ine girer (emsal: PPY adım 2b). Üretilen dosyalar ve `infra/limits.toml` satırı "Bağlı dosya"dır.

| # | Sahip | İş ve dosyalar | Bekler |
|---|---|---|---|
| 1 | platform-engineer | Dört kısıt: `hisar_core/limits/catalog.py`, `infra/limits.toml` (devops danışma), docs/11; `world.py` satırı test-engineer | yok |
| 2 | integrations-engineer · **security** | Göç 0132; `connections/contract/values.py` sağlık değerleri, `ports.py`, `adapters/{pg_tables,pg_mcp,pg_api_connections}.py`; docs/02 | 1 |
| 3 | integrations-engineer · **security** | Uç ekle / düzenle / sil (yeni servis dosyası), uçsuz API, liste türleri, `example`; portal uçları ve ayrıntı alanları, `access_map.py` satırları (platform-engineer); docs/03, üretilen tipler | 2 |
| 4 | integrations-engineer · **security** | Denetim servisi, geçit ve köprü denetimi, kullanım kaydı, zamanlanmış iş (`wiring/jobs.py` satırı platform-engineer), `POST /mcp/connections/{id}/check`, liste yanıtında sağlık ve uç sayısı, `apps/api_bridge/config.py` metni; docs/03, docs/08 | 3 |
| 5 | platform-engineer · **security, ai-quality** | `mcp_write_connections`, etkin küme yardımcısı, `DefinitionIO`, dört göz, bağımlılık, şablon ve paket kuralı; üretilen tipler | yok |
| 6 | agent-engineer · **security, ai-quality** | Harness'te yazma izni bağlantı başına; docs/07 | 5 |
| 7a | frontend-engineer | Menü "Araçlar", `/tools`, `/mcp` yönlendirmesi, bağlantılar, kısıt etiketleri (`lib/limits/labels.ts`) | 1 |
| 7b | frontend-engineer | Liste, ekleme ve ayrıntı panelleri, sağlık, "Şimdi denetle"; docs/10 | 4, 7a |
| 7c | frontend-engineer | Uç formu: parametre, gövde (örnek / şema / alan alan), cURL, önizleme | 3, 7b |
| 7d | frontend-engineer · **ai-quality** | Sihirbazda tek "Araçlar" bölümü, sistem başına yazma, "Yeni araç bağla"; rota paneli prop'la verir (`assistants/new.tsx`, `-assistant/assistant-page.tsx`); docs/10 | 6, 7b |
| 8 | test-engineer | e2e metin ve adres güncellemesi (koşulmaz) | 7d |

- **Paralel:** hat A 1 → 2 → 3 → 4; hat B 5 → 6; 7a adım 1'den sonra. 7b'den sonra 7c ile 7d paralel olabilir (ayrı dosyalar; `locales/en` commit'i sıralı). Üretilen tipler iki hatta da değişir: commit'ten hemen önce güncel HEAD'den yeniden üretilir.
- **Göç yazan tek ajan** integrations-engineer. devops'a ayrı adım yok, compose değişmez.
- **Tip kuralı:** yeni yanıt alanları `T | None = None`; daraltılmayacak, çünkü eski istemci ve isteğe bağlı anlam ("yok" = bilinmiyor) kalıcı. Sağlık değeri yeni şemadır: `enumMap` satırları 7b'de, kaynak commit'inde enum testi kırılırsa satırı önce frontend-engineer yazar.

### Testler (K = önce kırmızı, B = koruma)

- **Adım 2 (db):** K göç yukarı / aşağı, varsayılan `unknown`, CHECK; B başka kurum sağlık satırını okuyamaz ve yazamaz; sağlık yazımı `updated_at`'i değiştirmez.
- **Adım 3:** K açık okuma ucu aynı adla POST'a çevrilince iki listeden de düşer; yazan ucun gövdesi değişince düşer; yalnız açıklama değişince açık kalır; silinen uç listelerden düşer; uç değişmişken bekleyen yazma onayı çalışmaz; açma isteği beklerken uç değişirse onay 409 `change_request_stale`; uçsuz API kaydolur ve onaylanır; listeli yol parametresi 422; `example` araç şemasında görünmez; ad ve temel adres değiştirilemez. B adet sınırı, DELETE açılamaz, `four_eyes_write`, izinsiz kullanıcı 403, başka kurumun bağlantısı 404, OpenAPI şeması düzenlemede korunur.
- **Adım 4:** K yazan uç denetimde hiç çağrılmaz (portal ve köprü ayrı ayrı, sahte sunucu çağrı sayacı 0); yazmadan okumaya ya da tersine daraltılmış uç çağrılmaz; yukarıdaki sonuç tablosunun her satırı; geçit düşünce kayıt değişmez; kişisel kip arka planda yoklanmaz, kişinin kimlik hatası kaydedilmez; aralık 0 iken yoklama yok; hız sınırı 429; yanıtta, kayıtta ve logda gövde / anahtar yok; sağlık yazımı patlayınca araç çağrısı başarılı döner. B SSRF reddi denetim yolunda da geçerli; `review` / `set_tools` hata kodları aynı.
- **Adım 5:** K etkin küme doğruluk tablosu (`None` × `mcp_write`, boş liste, `mcp` dışı ad, çelişen `mcp_write`); alanı bilmeyen istemci açık listeyi genişletemez; küme büyüyünce dört göz; pakette alan reddedilir. B eski tanımın sözlüğü ve parmak izi bayt bayt aynı; `test_change_requests_api` boş `mcp` + `mcp_write` durumu.
- **Adım 6:** K iki sistemden yalnız biri yazabilirken öbürünün yazma aracı modele verilmez; aynı kural alt görevde, alt asistanda, devam eden koşuda ve görevin tam kademesinde; pazaryeri kurulumu genişletmez. B `test_mcp_write.py` ailesi değişmeden yeşil.
- **Adım 7 (vitest):** K yönlendirme `tab` / `account` / `code` korur; en kötü durum ve özet sayıları; JSON örneği → şema (iç içe, liste, boş liste, null, bozuk JSON); cURL'de `-H`, `-u`, `--oauth2-bearer`, çerez, adresteki kullanıcı bilgisi ve sorgu değeri sonuçta yok; form dokunulmadan kaydedilince `mcp_write_connections` null kalır, ilk değişiklikte açık liste olur, yeni eklenen sistem kapalı başlar. B i18n ve enum testleri.

### Doğrulama

- Adım başına hedefli test, ruff, pyright; API değişen commit'te ayrıca `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts`. Tek tam koşu teslim kapısından önce. E2E koşulmaz.
- Ekran: tarayıcıda maketle yan yana, tr / en, dar ekran, klavye; `docs/design-dna.md` ve `docs/vendor/vercel-web-interface-guidelines.md`.
- **Dağıtım:** harness ve portal arka ucu ön yüzle aynı `update.sh`'ta çıkar. Yeni kısıt anahtarı bütün uygulama servislerini yeniden kurdurur. Geri alışta eski sürüm yeni alanı tanımaz ve yalnız `mcp_write`'a bakar, bu da daraltılmış izni genişletir: geri alınacaksa önce açık listesi tüm sistemlerini kapsamayan asistanlar sorguyla bulunur ve yazmaları kapatılır (sorgu docs/08'e, adım 5'te platform-engineer).

## Alınan kararlar

| No | Karar | Gerekçe |
|---|---|---|
| 1 | Sağlık var olan iki tabloda sütun; geçmiş tutulmaz | Yeni tablo ANAYASA §2 değişikliği isterdi |
| 2 | REST bağlantısının durumu uçlarından türetilir | İkinci doğruluk kaynağı oluşmaz |
| 3 | MCP otomatik, REST yalnız düğmeyle denetlenir | TL sınırı; REST örneği gerçek sorgudur |
| 4 | Yalnız GET yöntemli okuma ucu denetlenir; "okur" işaretli POST da çağrılmaz | Yazmama güvencesi beyana değil yönteme dayanır |
| 5 | Örnek değer uçta saklanır, modele gitmez; formda "gerçek kişi bilgisi yazma" uyarısı | Zorunlu parametreli uç başka türlü denenemez |
| 6 | Beklenmeyen 4xx yeşil gösterilmez | Sistem ayakta ama ucun çalıştığı kanıtlanmadı |
| 7 | Kişisel hesapta arka plan yoklaması yok | Bir yöneticinin belirteci onun haberi olmadan kullanılmaz |
| 8 | Yeni uç kapalı eklenir; anlamı değişen uç kapanır | Okuma → yazma onay boşluğunu kapatır |
| 9 | Uç adı ve temel adres değişmez | Ad başka kayıtların anahtarı; operatör adresi onayladı |
| 10 | Uç değişikliği operatör onayı istemez | Operatör zaten işlemleri görmüyor; adres sabit |
| 11 | Liste türü yalnız sorguda | Yolda listenin ortak yazımı yok; gövdede JSON zaten var |
| 12 | JSON örneği ve cURL tarayıcıda çözülür, metin sunucuya gitmez | Sır ve kişisel veri sınırı |
| 13 | Eski asistanlar göçsüz taşınır; dokunulana kadar eski kural | Davranış ve parmak izi değişmez |
| 14 | Kişi yazma iznine ilk dokunduğunda açık listeye geçilir, sonradan eklenen sistem kapalı başlar | Yetki kendiliğinden genişlemez |
| 15 | "Yeni araç bağla" yalnız `connections.manage` olana; form kaybolmaz; onay bekleyen sistem pasif görünür | Rota paneli geçirir, özellikler ayrık kalır |
| 16 | Adres `/tools`; API öneki `/mcp` kalır | Dış yüzeyi yeniden adlandırmanın kazancı yok |

## Maketten sapmalar

1. **cURL'deki sorgu değerleri kopyalanmaz.** Maket "Ör. değer" diye açıklamaya yazıyor; sorguda anahtar taşınabilir. Yalnız parametre adı alınır.
2. **Uç formunda "Örnek değer" alanı ve "Asistanlara aç" anahtarı eklenir** (okumada açık, yazmada kapalı başlar; bağlantı onaylı değilse görünmez). Biri sağlık, öteki kapalı ekleme kuralı için gerekli. İki göz kuralı açıksa yazma isteği onaya gider.
3. **Kişisel hesaplı bağlantıda sağlık rozeti yerine "Kişisel hesapla çalışır".**
4. **Mevcut özellikler ayrıntı panelinde kalır:** Hesabımı bağla, herkesin hesabını kaldır, Dene, Bağlam, OpenAPI'yi dosya ya da metinle verme, sınıfı daraltma, Sil. Makette yok, kaldırılması istenmedi.
5. **"REST API'de yazma" seçimi asistanda korunur** (kapalı / sor / otomatik ayarı ayrı bir kuraldır); aynı bölümün içinde durur.
6. **Kişisel hesap bağlama sihirbazdan yapılmaz:** sağlayıcıya yönlendirme kaydedilmemiş formu silerdi.
7. **Yerleşik araçların durumu** maketteki sabit metin değil: Açık, kurumda kapalı ya da kurulumda kapalı.
8. **"Kullanan" sayısı** kişinin görebildiği asistanları sayar.
9. **Ad değişikliği düzenlemede yok** (karar 9); maketteki sistemler, süreler ve sayılar örnek veridir, uygulanmaz.

## Açık bulgular (bu işte düzeltilmez)

- Bağlı MCP sunucusu bir aracını sonradan "okur"dan "yazar"a çevirirse araç açık okuma listesinde kalır. Bugünkü davranış; ayrı iş olarak TL'ye önerilir.
- `McpToolsIn` en çok 50 araç kabul eder, işlem sınırı 200. 50'den çok ucu açmak bugün de olmuyor.

## İzleme

| İstek | Madde |
|---|---|
| Menü "Araçlar", tek liste, sekmeler | Kabul 1; Çözüm 9; 7a, 7b |
| Önce liste, sağdan ekleme ve ayrıntı | Kabul 2; 7b |
| Uçsuz kayıt, uç ekle / düzenle / sil | Kabul 3; Çözüm 6; 3, 7c |
| JSON gövde, liste türleri, cURL, OpenAPI korunur | Kabul 3; Çözüm 7, 9; 3, 7c |
| Sağlık, "Şimdi denetle", yazan uç çağrılmaz | Kabul 4; Çözüm 1–5; 2, 4, 7b |
| Tek "Araçlar" bölümü, sistem başına yazma, yeni araç bağla | Kabul 5; Çözüm 8; 5, 6, 7d |
| Eski asistan yetkisi genişlemez | Kabul 5; Çözüm 8; Testler 5, 6 |
| Eski `/mcp` yönlenir | Kabul 1; Çözüm 9; 7a |
