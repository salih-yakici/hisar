# IM — Gecelik güvenlik taramasında imaj açıkları: dış imajlar ve kendi imajlarımız

**Durum: sürüm 3 (2026-12-17), TL onayı bekliyor.** Sürüm 2 (`130edae6`) tasarım kapısında UYGUN
(`docs/denetim/2026-12-17-im.md` §4–§6); adım 1, 2 commit'li, 3a ve 3c commit'siz yapıldı, 3b Langfuse sapmasıyla durdu
(§7). Sürüm 3'e yalnızca TL'nin §7'deki iki kararı girer (`494eca2a`); geri kalan plan sürüm 2 ile aynıdır. Değişen
yerler `(s3)` ile işaretli. Sürüm 1 (`d1c0e14a`) tasarım kapısında YENİDEN (§2, `c58b63c4`). Dal `claude/im`
(`origin/main` 97becb13). GGI K1'in ("dış imajlar ayrı plan") karşılığı. Tasarım kapısında security (kiracı sınırı,
loglama, tedarik zinciri; s3: Langfuse'un ağ erişimi) ve public-api-engineer (LiteLLM geçidi) aynı turda bakar; s3'te
rol dosyası satırı için denetmenin anayasa değişikliği incelemesi (ADR-098 ek 5) de aynı turdadır.

**Sürüm 3 değişiklikleri (TL kararı §7, 2026-12-17):**
1. **Langfuse dinleme adresi (yeni adım 2b, devops).** Langfuse web sunucusu (Next.js) Docker'ın konteynere verdiği
   `HOSTNAME`'e (konteyner kimliği) bağlanıyor, yani dört ağından yalnızca birinin adresini dinliyor; LiteLLM `obs`
   ağından "Connection refused" alıyor. Düzeltme yığının kendi değişkeniyle: `langfuse` servisine `HOSTNAME: 0.0.0.0`
   (Langfuse'un resmî Helm şemasının varsayılanı), sağlık kontrolü `127.0.0.1`'e. Langfuse işçisi değişmez (gelen
   bağlantısı yok). Ağ üyelikleri değişmez; Langfuse arayüzüne erişebilen ağlar genişler: bu, security'nin bakacağı
   yeni riskli alan (Bugün › Langfuse, Etki haritası › Langfuse).
2. **Redis yeniden kurulunca eski adres (2b içinde, S1).** Öneri: Compose'un `depends_on.restart: true` seçeneği
   (`redis-langfuse` yeniden kurulunca Langfuse web ve işçi yeniden başlar). Alternatif: kod yok, sunucu adımında elle
   yeniden başlatma. Bu, TL'nin "sunucu notu" sözünü aşan bir compose satırı olduğu için S1 sorusudur.
3. **Rol dosyası örnek satırı (yeni adım 2c, yönetici).** `.claude/agents/devops.md:49`'daki Prometheus örnek
   satırı compose'daki yeni pin'e çekilir (TL kaydında `:48`; ölçülen satır 49, aynı satır). Harfiyen metin
   `docs/planlar/IM-ekler.md`'de. Etki haritasında "değişmeyenler"den çıktı.
4. **Kabul ölçütü 5 ve ölçüm düzeltmesi.** Langfuse izi yerelde yeni satır olarak düşer ve 3b'deki Langfuse varlık
   kontrolü geçer. Yazma kipi `events_only` (H16, 2026-10-13) olduğu için iz ClickHouse `traces` tablosuna değil
   `events_full`'a yazılır. `traces`'in son kaydının 2026-10-12 olması bu kipten beklenir; kesintinin başlangıcı
   `events_full`'ın son kaydıyla ölçülür (2b).
5. Adım sırası: 1 → 2 → 3a, 3c (yapıldı) → **2b → 2c** → 3b → 3d → 4 → … (Adımlar). Tetik listesi ve sunucu
   kontrolleri buna göre genişledi.

**Sürüm 1'den farklar (sürüm 2):**
1. Bulgu 1 (TL: yol a): LiteLLM 1.103.11 IM'de kalır. Riskli alanlara kiracı sınırı ve loglama eklendi. Adım 3b'de
   yeni imajla yerel güvenlik doğrulaması yapılır; sonuç security ve public-api-engineer'a gider, sapma tetiktir.
   1.103.4 ile 1.103.11 kaynak karşılaştırması Bugün'de.
2. Bulgu 2: 1.103.4 / 1.103'e bağlı her satır için karar, sahip ve adım (Etki haritası › LiteLLM tablosu). Adım 7,
   altı sahibe göre 7a–7f'ye bölündü. Denetim listesinde olmayan iki tüketici eklendi: Loki alarmı ve alarm denemesi,
   LiteLLM'in fail-open satırının metnine bağlı.
3. Bulgu 3 (TL: IM'de ayrı adım): aşama 2, adım 8. GGI adım 7'den sonra, en erken 2026-12-30'da devops
   `APT_SNAPSHOT`'ı ≥ 20261216 görüntüsüne alır. `shadow` satırı bu adımı adıyla yazar, `expired_at` buna göre seçilir.
   Sürüm adı tüketicileri etki haritasında. GGI planı değişmez.
4. Bulgu 4: izleme araçlarının küçük sürüm atlamaları Sayfa 1'de doğru yazıldı. Adım 2'ye metrik adı kontrolü, adım
   3a'ya yerel seri kontrolü eklendi.
5. Teslim notları: `Güvenlik danışması:` satırı (adım 5, 8a); `make bao-restore-verify` (3a); Go stdlib satırında
   imajlar IM2 dahil adıyla, kabul ölçütü 2 sayımı bastırılanlar dahil (3c, 5); LiteLLM harcama tablosu dizin süresi
   (3d → bakım penceresi); `CHANNEL_EXEMPT` teslimde tek satır (adım 6, doğrulama).
6. Yeni ölçüm: GGI'nin süreli satırları imaja göre değil pakete göre süzer, dış imajlardaki aynı paketi de gizler
   (ör. Ubuntu glibc satırı squid'de). Adım 3c bastırılanları yerel Trivy JSON'undan çıkarır; adım 5 dış imajlara
   kendi satırlarını yazar.

## Sayfa 1 — TL için

**TL'nin sözü:** "imaj planını başlat".

**Neden:** Gece taramasının iki imaj işi 30 Kasım'dan beri her gece kırmızı. Dış imajlarda 25 imajda 1055 yüksek, 36
kritik bulgu var; kendi imajlarımızda tek açık kaldı (`shadow`, düzeltmesi 15 Aralık'ta çıktı).

**Ne değişir:** 19 dış imaj en az iki haftalık yamaya geçer (18'i sunucuda; LiteLLM, Postgres, Redis, nesne deposu,
kasa ve izleme dahil). Ana sürüm atlaması yok. Dört izleme aracı küçük sürüm atlar: postgres-exporter 1, Alloy 2,
node-exporter 3, redis_exporter 6. İki haftalık sürümde bulunmayan düzeltmeler (Go, OpenSSL, glibc, `shadow`) bitiş
tarihli istisnaya yazılır. `shadow` istisnası 30 Aralık'tan sonra ayrı adımda (aşama 2) kalkar. (s3) Yapay zekâ
izleri (Langfuse) yeniden kaydedilir; Langfuse bağlı olduğu bütün iç ağlardan erişilir olur.

**Kabul ölçütü:** (1) Kendi imaj işi yeşil olur. Aşama 1'de süreli istisnayla, aşama 2'de istisnasız. Aşama 2, GGI
adım 7'nin birleşmesine ve 30 Aralık'a bağlıdır. (2) Dış imaj işinde kalan bulgular yalnızca IM2'nin altı imajında
olur; öteki imajlar temiz çıkar ya da bitiş tarihli, gerekçeli istisnayla geçer. (3) Yerelde ve sunucuda bütün
servislerin sağlığı yeşil; alarm, sandbox, yedek ve kasa geri yükleme denemeleri geçer. (4) Yeni LiteLLM'de kurum
ayrımı ve "içerik ile koruma belirteci günlüğe yazılmaz" kuralı yerelde doğrulanır ve security onaylar. (5, s3)
Yerelde model çağrısının izi Langfuse'a yeni kayıt olarak düşer; 3b'deki Langfuse varlık kontrolü geçer.

**Riskli alanlar:** güvenlik ve kiracı sınırı (LiteLLM 1.103.5–11 günlük ve üst veri silme kodunu değiştiriyor;
koruma servisi kurumu bu koda dayanarak buluyor), loglama (içerik, koruma belirteci) ve tedarik zinciri (kasa,
sandbox, çıkış vekili): security bakar. Veri: yerinde yükseltme ve LiteLLM'in harcama tablosuna kendi dizinleri;
yedek alınır. Dış API (LiteLLM geçidi): public-api-engineer bakar. Kalite veto alanı yok. (s3) Güvenlik, ağ
erişimi: Langfuse arayüzüne erişebilen iç servisler artar (giriş ve anahtar yine gerekir); security bakar.

**Kapsam dışı:** IM2'nin beş bileşeni. Gece taranmayan imajlar: portal, arka uç, voice-agent, model imajları, Asterisk.

**TL soruları (s3):**
- **S1 — Langfuse'un kendi Redis'i yeniden kurulunca Langfuse otomatik yeniden başlasın mı?** Öneri: evet, Compose'un
  kendi seçeneğiyle tek satır (bundan sonraki her Redis güncellemesinde de çalışır; yerelde denenir, tutmazsa
  alternatife düşülür). Alternatif: satır yok; bu güncellemede sunucuda Langfuse elle yeniden başlatılır, sonraki
  Redis güncellemelerinde de hatırlanması gerekir.

**Adım → sahip:** 1, 6, 7d test-engineer · 2, 2b, 3, 5, 7f, 8a devops · 2c, 4, 8c yönetici · 7a integrations-engineer ·
7b platform-engineer · 7c public-api-engineer · 7e, 8b agent-engineer · sunucu: TL onayıyla.
**Risk:** orta. 19 bileşen birden yükseliyor. LiteLLM doğrulaması sapma verirse iş durur, TL'ye seçenek gider.

## Teknik ek — denetmen için

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 (s1) | Kapsam | "İki plan: IM + IM2 (Önerilen)". IM aynı ana sürümdeki 19 imajı ve süreli istisnaları yapar; Keycloak 26.8, Langfuse 4.93, ClickHouse 26.8 LTS, Python tabanı, dcgm-exporter IM2'de. Dış imaj işi IM2 bitene kadar kırmızı. Reddedilen: tek plan; önce yalnızca kritik bulgulu imajlar. |
| K2 (s1) | Doğrulama | "Yerel + dalda tarama (Önerilen)": (a) yerelde yeni imajlar, (b) dalı gönderip `security-nightly.yml`'i dalda koşturmak. Reddedilen: yalnızca (b). |
| Bulgu 1 (s2) | LiteLLM 1.103.11 | "IM'de kalsın, güvenlik doğrulamasıyla (Önerilen)", yol (a). Kiracı sınırı ve loglama riskli alan; yerel doğrulama (gövdedeki `user_api_key_team_id` koruma servisine ulaşmaz; engellenen istekte LiteLLM hata günlüğü, harcama kaydı ve Langfuse izi içerik ve `hisar-guard-token` taşımaz; Generic Guardrail API istek biçimi 1.103.4 ile aynı), sonuç security'ye, public-api-engineer de bakar, sapma tetik. Sahip ve yöntem matrise göre, hazır olan kullanılır. Reddedilen: (b) LiteLLM'i IM2'ye taşımak. |
| Bulgu 2 (s2) | 1.103.4'e bağlı satırlar | Her satır için karar, sahip ve adım. |
| Bulgu 3 (s2) | `shadow` kapatıcısı | "IM'de ayrı adım (Önerilen)": GGI adım 7'den sonra devops `APT_SNAPSHOT`'ı ≥ 20261216 görüntüsüne alır (görüntü iki haftalık olduktan sonra); `statement` kapatıcıyı adıyla yazar, `expired_at` ≤ 45 gün. GGI planı değişmez. Reddedilen: GGI planını değiştirmek. |
| Bulgu 4 (s2) | İzleme araçları | Gerçek küçük sürüm atlamaları Sayfa 1'de; alarm kuralı ve Grafana panosu metrik adlarının kontrolü adım olarak. |
| Notlar (s2) | Teslim notları | Güvenlik danışması satırı, `bao-restore-verify`, Go stdlib `statement`'ında IM2 imajları, harcama tablosu dizin süresi, `CHANNEL_EXEMPT` tek satır: hepsi bu sürümde. |
| Langfuse (s3, §7) | Dinleme adresi | "onaylıyorum": IM'e sürüm 3 olarak girer (compose düzeltmesi + sunucu notu). Adım 2b. |
| devops.md (s3, §7) | Örnek satır | "onaylıyorum", yol (a): satır compose'daki `prom/prometheus:v3.15.1@sha256:fa33…` ile güncellenir; rol dosyası değişikliği olarak denetmen incelemesiyle (ADR-098 ek 5). Adım 2c. |
| S1 (s3) | Redis sonrası yeniden başlatma | TL 2026-12-17: "uygundur a ile devam et" — (a) `depends_on.restart: true`. (b)'ye düşme onayda yok: (a) yerelde tutmazsa tetik, TL'ye sorulur. |

### Bugün (ölçüldü)

Ölçüm tabanı 97becb13; dal `c58b63c4`'e kadar yalnızca plan ve kayıt değiştirdi. Koşu 50058682531
(`gh run view 50058682531 --log-failed`).

- `gh run list --workflow security-nightly.yml`: son 20 koşunun 20'si `failure` (2026-11-30 → 2026-12-17). `locks` ve
  `npm-audit` yeşil; `images` ve `own-images` kırmızı.
- Trivy 0.75.0, `--severity HIGH,CRITICAL --ignore-unfixed --ignorefile infra/security/trivyignore.yaml`. Dış
  imajlarda 25 imajda 1055 HIGH ve 36 CRITICAL (paket × açık sayımı); farklı açık sayısı 217.
- **Kendi imajlarımız:** `hisar-watermark:2` ve `hisar-sandbox:3` (debian 13.8) bulguları aynı: CVE-2026-150246,
  `login.defs` / `passwd`, 1:4.17.4-2 → 1:4.17.5-0+deb13u1. Kaynağı Debian paketi. DSA-6714-1 2026-12-15'te yayımlandı
  (debian-security-announce msg00637). snapshot.debian.org'da paketin `first_seen` değeri `20261215T210359Z`
  (`/mr/package/shadow/1:4.17.5-0+deb13u1/srcfiles?fileinfo=1`). Bu yüzden içeren en erken yuvarlak görüntü
  `20261216T000000Z`; bu görüntü 2026-12-30 00:00 UTC'de iki haftalık olur. `APT_SNAPSHOT=20261125T120000Z` düzeltmeyi
  getirmiyor. GGI adım 7 tasarımda `20261209T000000Z` seçti (`docs/planlar/GGI.md:391-395`); bu görüntü de
  getirmez. GGI 7a etiketleri `hisar-watermark:3`, `hisar-sandbox:4` yapar (`GGI.md:614-616`).
- **GGI satırları dış imajları da gizler:** `trivyignore.yaml`'daki süreli satırlar `purls` ile pakete göre süzer,
  imaja göre süzmez. Örneğin Debian glibc / OpenSSL satırları (`pkg:deb/debian/…`) ve Ubuntu glibc / libdbus satırları
  (`pkg:deb/ubuntu/…`), 2026-12-31 bitişli, dış imajlardaki aynı paketi de gizler. squid (Ubuntu 24.04) ve dcgm-exporter
  (Ubuntu 22.04) bunlardandır. Bu yüzden 50058682531 koşusu bu paketleri dış imajlarda göstermiyor. Trivy 0.75.0
  istisnayla bastırılan bulguyu JSON çıktısında her zaman `ExperimentalModifiedFindings` altına yazar
  (`pkg/types/report.go:174`, `pkg/result/filter.go:101-280`, koşulsuz). `infra/security/scan.sh` imajları JSON
  ve aynı istisna dosyasıyla tarar. Trivy (`af6acf9a…`) ve Semgrep (`529ee8a2…`) imajları yerelde var; ek indirme
  gerekmez.
- **LiteLLM 1.103.4 → 1.103.11 kaynak karşılaştırması** (`gh api repos/BerriAI/litellm/contents/<yol>?ref=<etiket>`
  blob SHA'sı; compare API 300 dosyada kesildiği için dosya dosya; imaj çekilmedi):
  - Aynı: `litellm/proxy/guardrails/guardrail_hooks/generic_guardrail_api/generic_guardrail_api.py` (`3d1a1736`;
    fail-open satırı metni "Generic Guardrail API error (fail-open). Proceeding without guardrail." `:306-325`),
    `litellm/types/proxy/guardrails/guardrail_hooks/generic_guardrail_api.py` (istek tipi, `44e2cc24`),
    `litellm/integrations/custom_guardrail.py`, `litellm/types/guardrails.py`,
    `…/unified_guardrail/unified_guardrail.py`, `litellm/integrations/opentelemetry.py`,
    `litellm/integrations/arize/_utils.py`, `enterprise/litellm_enterprise/litellm_core_utils/litellm_logging.py`,
    `litellm/proxy/spend_tracking/spend_tracking_utils.py`.
  - Farklı: `litellm/proxy/litellm_pre_call_utils.py`, `litellm/proxy/utils.py`,
    `litellm/litellm_core_utils/litellm_logging.py`, `litellm/types/utils.py`,
    `litellm/proxy/hooks/proxy_track_cost_callback.py`.
  - `user_api_key_` önekli istemci alanlarını silen blok 1.103.11'de de var (`litellm_pre_call_utils.py:2015`,
    `:2195`). 1.103.10 buna ek olarak `strip_client_guardrail_information`'ı ekliyor (`:622-632`): istemcinin
    yazdığı `standard_logging_guardrail_information` siliniyor, yani silme güvenli yönde genişliyor.
  - 1.103.10, reddedilen isteğin hata kaydında `model`, `messages`, `input`, `prompt`, `user`, `stream`,
    `litellm_call_id` alanlarını ve ön çağrıdan geçmiş istekte `standard_logging_guardrail_information`'ı tutuyor
    (`proxy/utils.py:1197-1225`). Bu yolda `turn_off_message_logging`'in içeriği silip silmediği kaynaktan
    kesinleşmiyor; adım 3b ölçer.
  - Harcama tablosu dizinleri: `20260823000000_add_spend_logs_api_key_starttime_index` ve
    `20260831120001_spend_logs_litellm_call_id_index` göçlerinin gövdesi `SELECT 1`. Dizinleri
    `litellm_proxy_extras/request_log_indexes.py` kurar: düz tabloda `CONCURRENTLY`, sunan vekilde açılıştan sonra
    arka planda. Yazmayı kilitlemez; süresi satır sayısına bağlı.
- **Koruma servisi:** kurumu `user_api_key_team_id`'den buluyor (`backend/apps/guard_service/api/gateway.py:26,62`;
  `docs/05-litellm-gateway.md:150-156`). Takımsızsa metinsiz `guard.no_tenant` yazıyor
  (`backend/modules/guard/services/gateway.py:200`). İstekteki `litellm_version`'ı okumuyor:
  `git grep -n litellm_version -- backend` yalnızca `tests/modules/guard/gateway_support.py:238`'i buluyor. Son canlı
  doğrulama KS adım 7 Y2 (yerel 1.103.4, ana anahtar; `docs/denetim/2026-12-09-yonetici-karar-KS-adim7.md` madde 13).
  `backend/tests/live`'da geçit ya da koruma testi yok.
- **Yükseltme kontrol listesi (docs/05, hazır):** `:102-111` "Geçit yükseltmesinde (koruma belirteci)" uyum denemesi
  (konteynerde `python -I -c`, durum değiştirmez); `:302-303` anahtar uzunluğu ayarının adı; `:312-313`
  `disable_custom_api_keys` denetiminin yeri. Sunucuda harcama kaydı ve Langfuse kontrolünün emsali
  KSD2 adım 10 (`docs/planlar/KSD2.md:496-500`).
- **İzleme metrik adları** (`infra/observability/prometheus/rules/*.yml`, `grafana/dashboards/*.json`,
  `grafana/tools/*.py`):
  - node-exporter: `node_filesystem_size_bytes`, `node_filesystem_avail_bytes`, `node_memory_MemTotal_bytes`,
    `node_memory_MemAvailable_bytes`, `node_cpu_seconds_total`.
  - postgres-exporter: `pg_stat_activity_count`, `pg_settings_max_connections`, `pg_stat_database_xact_commit`.
  - redis_exporter: `redis_memory_used_bytes`, `redis_connected_clients`.
  - Alloy cadvisor (`config.alloy:175-198`): `container_cpu_usage_seconds_total`, `container_memory_working_set_bytes`,
    `container_oom_events_total`, `container_spec_memory_limit_bytes`, `container_start_time_seconds`.
  - nginx (docker-api njs süzgeci, `docker-api/filter.js:58`): `docker_container_info`; ayrıca `up{job="openbao"}`.
  - `make alarm-test` bu adları denetlemez, yalnızca kural sözdizimini ve birim testini denetler.
- **Yayın tarihi kaynağı:** Docker Hub `v2/repositories/<ad>/tags?name=`, GHCR / nvcr kayıt API'si, quay API'si,
  `gh release list`. İki hafta sınırı bugün − 14 = **2026-12-03**. Denetmen tarihleri örnekleyerek doğruladı.
- **Langfuse dinleme adresi (s3; ölçüm tabanı `494eca2a`, kaynak `gh api`, imaj çekilmedi):**
  - Compose: `langfuse` (`infra/compose.yml:474-492`) ağları `[obs, db, objects, pub-langfuse]`, port
    `127.0.0.1:3000:3000`, sağlık kontrolü `wget -qO- http://$$(hostname):3000/api/public/health` (`:485`).
    `langfuse-worker` (`:455-472`) ağları `[obs, db, objects]`, sağlık `http://$$(hostname):3030/api/health` (`:469`).
    İkisinin bağımlılıkları ortak `&langfuse-deps` çapasında (`:459-463`): postgres, clickhouse, redis-langfuse
    (`service_healthy`), objectstore-init. Servislerde `HOSTNAME` ortam değişkeni yok. `$(hostname)` sağlık
    kontrolleri ilk içe aktarımdan beri böyle (`git log -S`: `d919d350`, `d16aba02`).
  - LiteLLM (`:271-310`) ağları `[db, llm, obs, edge, egress]`; Langfuse'a `LANGFUSE_HOST: http://langfuse:3000`
    (`:284`) ile `obs` üzerinden ulaşır. Ağ üyelikleri `backend/tests/test_compose_networks.py:11-27` ve docs/08 ›
    Ağlar tablosunda (`docs/08-dagitim.md:400-416`) sabit.
  - Langfuse 4.46.0 web: Next.js 16.3.6 bağımsız sunucusu (`web/Dockerfile:215-219`, `node ./web/server.js`). Next.js
    16.3.6 `packages/next/src/build/utils.ts:1438`: `const hostname = process.env.HOSTNAME || '0.0.0.0'`. Docker
    `HOSTNAME`'i konteyner kimliğine ayarlar; sunucu yalnızca o adın çözüldüğü tek adresi dinler.
  - Langfuse 4.46.0 işçi: `worker/src/index.ts:19` `app.listen(env.PORT, env.HOSTNAME)`; `worker/src/env.ts:11`
    varsayılan `0.0.0.0`, Docker'ın değeri bunu ezer. İşçiye gelen bağlantı yok (yalnızca kendi sağlık kontrolü).
  - Yığının kendi mekanizması: Langfuse Helm şeması (`langfuse/langfuse-k8s` `charts/langfuse/templates/web/deployment.yaml:85-88`
    ve `worker/deployment.yaml:83-86`, `055518f4`) web ve işçiye `HOSTNAME: "0.0.0.0"` verir, kullanıcı başka değer
    vermediyse. Langfuse'un kendi `docker-compose.yml`'si (v4.46.0) tek ağlı olduğu için değişkeni vermiyor.
  - §7 ölçümü (devops, 3b): LiteLLM'den Langfuse'a "Connection refused"; Langfuse dört ağından birinde dinliyor.
  - Yazma kipi: `LANGFUSE_MIGRATION_V4_WRITE_MODE: events_only` (`compose.yml:34`, H16 `eb15a956`, 2026-10-13).
    Langfuse `worker/src/env.ts:766-770`: bu kipte eski `traces` / `observations` tablolarına yazılmaz, `events_full`'a
    yazılır (ClickHouse göçü `0039_create_events_full`). §7'deki "`traces` son kaydı 2026-10-12" bu kipten beklenir;
    kesintinin başlangıcını göstermez.
  - Redis yeniden kurulumu (§7): `redis-langfuse` yeni imajla yeniden kuruldu, Langfuse web ve işçi kurulmadı ve eski
    adrese bağlanmaya devam etti; `docker restart` ile düzeldi. Sunucuda `infra/host/update.sh:194` `make up-obs`
    (`infra/Makefile:48-49`: `--profile observability up -d clickhouse langfuse langfuse-worker`) koşar;
    `infra/host/affected.py:37` `compose.yml` değişince Langfuse planını açar. Compose yalnızca yapılandırması ya da
    imajı değişen servisi yeniden kurar; bağımlıyı yeniden başlatmaz.
  - Compose'un kendi seçeneği: `depends_on.<servis>.restart: true` — "Compose restarts this service after it updates
    the dependency service" (`compose-spec/compose-spec` `workload_spec.md:66-68`); Compose v2.17.0'da geldi
    (`docker/compose#10284`). Yerelde `v2.40.3`. Depoda kullanımı yok (`git grep "restart: true" -- infra` boş).
    Sunucudaki sürüm ölçülmedi (dağıtım öncesi kontrol).
- **Rol dosyası örnek satırı (s3):** `.claude/agents/devops.md:49`
  `image: prom/prometheus:v3.15.0@sha256:efd719c9…`; compose'da adım 2'den beri yalnızca
  `prom/prometheus:v3.15.1@sha256:fa330227…` (`infra/compose.yml:1357`). `backend/tests/test_agent_docs.py:294`
  `test_example_anchors_resolve` çitin ilk satırının çapa dosyasında tam bir kez geçmesini ister; bugün 0.
  `git grep -n "prom/prometheus:v3.15.0"` (plan ve kayıt hariç) yalnızca bu satırı buluyor.

| İmaj (compose satırı) | Profil / sunucu | H / C | Aday (yayın) | Tür | Not |
|---|---|---|---|---|---|
| `pgvector/pgvector:0.8.6-pg16` (compose.yml:61, 177) | çekirdek | 73 / 13 | `0.8.7-pg16` (11-12) | yama | perl, glibc, Go stdlib; `vector--0.8.6--0.8.7.sql` yalnızca yorum, `ALTER EXTENSION` gerekmez |
| `redis:7.4.9-alpine` (:96, :445) | çekirdek, Langfuse | 10 / 0 | `7.4.12-alpine` (11-12) | yama | test fikstürü aynı satırı okur |
| `rustfs/rustfs:1.0.1` (:144) | çekirdek | 15 / 1 | `1.0.7` (11-26) | yama | brotli kritik; test fikstürü aynı satırı okur |
| `rustfs/rc:v0.1.36` (:162) | çekirdek init, ops | 15 / 0 | `v0.1.38` (11-18) | yama | 1.0 öncesi CLI (ADR-028 notu) |
| `openbao/openbao:2.7.1` (:238; `infra/openbao/verify.compose.yml:7`) | çekirdek (kasa) | 29 / 0 | `2.7.3` (11-19) | yama | docs/08:525 sürüm adı |
| `ghcr.io/berriai/litellm:v1.103.4` (:273) | çekirdek | 50 / 5 | `v1.103.11` (11-10, `d92b1ac7…`) | yama (stable/1.103.x) | kaynak karşılaştırması yukarıda; 1.103.7 `fix(batches)!` (`/v1/batches` dışarı kapalı, `infra/traefik/check-routes.sh:85`); 1.103.8 imza anahtarı değişti (`cosign` kullanımı yok) |
| `ubuntu/squid:6.6-24.04_edge` (:317, :849) | çekirdek, app | 6 / 0 | aynı etiket, yeni özet `d9c34c5a…` (11-18) | özet | `test_images_pinned.py:32` `CHANNEL_EXEMPT` anahtarı tam özet |
| `traefik:v3.7.13` (:496) | app | 30 / 0 | `v3.7.20` (11-24) | yama | |
| `rancher/k3s:v1.35.5-k3s1` (:1265) | app (sandbox) | 159 / 4 | `v1.35.11-k3s1` (12-02) | yama | pion/dtls, grpc kritik |
| `prom/prometheus:v3.15.0` (:1357) | izleme | 30 / 0 | `v3.15.1` (10-21) | yama | |
| `grafana/loki:3.7.8` (:1380) | izleme | 16 / 0 | `3.7.11` (11-27) | yama | |
| `nginxinc/nginx-unprivileged:1.31.6-alpine` (:1400; gpu:50) | izleme, GPU | 32 / 1 | `1.31.7-alpine` (10-19) | yama | |
| `grafana/alloy:v1.20.1` (:1416; gpu:72) | izleme, GPU | 21 / 0 | `v1.22.0` (11-13) | 2 küçük sürüm | 1.20 hattında 1.20.1'den sonra yayın yok |
| `prom/alertmanager:v0.34.1` (:1440) | izleme | 30 / 0 | `v0.34.2` (10-29) | yama | |
| `grafana/grafana:13.2.3` (:1472) | izleme | 227 / 1 | `13.2.7` (11-24) | yama | 13.2.8 (12-08) iki haftalık değil |
| `prometheuscommunity/postgres-exporter:v0.20.1` (:1526) | izleme | 27 / 0 | `v0.21.1` (11-18) | 1 küçük sürüm | 0.20 hattında yeni yayın yok |
| `oliver006/redis_exporter:v1.93.0` (:1542) | izleme | 11 / 0 | `v1.99.0` (11-24) | 6 küçük sürüm | yama hattı yok |
| `prom/node-exporter:v1.10.2` (:1557; gpu:23) | izleme, GPU | 52 / 1 | `v1.13.1` (11-19) | 3 küçük sürüm | 1.10 hattında yeni yayın yok |
| `axllent/mailpit:v1.31.3` (:410) | yalnız `dev` | 28 / 0 | `v1.31.6` (10-15) | yama | sunucuda koşmaz |
| **IM2'ye ayrılanlar (K1)** | | | | | |
| `quay.io/keycloak/keycloak:26.7.5` (:346) | çekirdek | 19 / 2 | `26.8.2-3` (11-19) | hat değişimi | Keycloak açılışta şemasını göçürür |
| `langfuse/langfuse(-worker):4.46.0` (:458, :477) | Langfuse | 96 / 7 | `4.93.0` (12-03) | 47 küçük sürüm | Langfuse göçleri |
| `clickhouse/clickhouse-server:26.4.5.143-alpine` (:423) | Langfuse | 15 / 0 | `26.8.54.12-alpine` LTS (12-03) | hat değişimi | ANAYASA §8 "ClickHouse 26.4" |
| `python:3.12.15-slim` (:334, mcp-demo) | yalnız `dev` | 6 / 0 | `3.12.16-slim` (11-28) | yama, ortak taban | `backend/Dockerfile` matriste satırsız |
| `nvcr.io/nvidia/k8s/dcgm-exporter:4.5.2-4.8.1-ubuntu22.04` (gpu:36) | GPU | 58 / 1 | `-ubuntu22.04` hattında yeni etiket yok | hat değişimi | GPU sürücüsüne bağlı (DZ3 C8) |

- **İki haftalık sürümde olamayacak düzeltmeler (beklenen kalıntı; kesin liste adım 3c + 4):**
  - Go stdlib: CVE-2026-97031, -97044, -97047, -97048, -97049, -97050, -97053. Düzeltme Go 1.26.12 / 1.27.5'te, yayın
    2026-12-08. Go ikilisi taşıyan 15 imajda görünüyor, IM2 imajları dahil.
  - OpenSSL: CVE-2026-107494 ve CVE-2026-124709 (DSA-6682-1, 2026-12-04; Alpine 3.5.10-r0 tarihi taramadan).
  - glibc: CVE-2026-136270 (DSA-6693-1 ve USN-9730-1, 2026-12-08).
  - shadow: CVE-2026-150246 (2026-12-15).
  Hepsi ADR-079 ek 1'in "düzeltilmiş sürüm iki haftalık değil" durumu.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Dış imaj açıklarını kapatmak | üst akışın yeni yama sürümü / yeni özeti; dış imajı kendi Dockerfile'ımızla sarıp `apk` / `apt` yükseltmesi; başka imaj ailesi (distroless, Chainguard) | Üst akışın kendi sürümü, özetle (§7.14). Sarmalama yamadır (§1.1); başka imaj ailesi §8'i değiştirir. |
| Adayın iki haftalık olduğunu doğrulamak | kayıt API'leri, GitHub sürümleri, `docker manifest inspect` | Kayıt API'si ve GitHub sürümleri; imaj çekmeden tarih ve özet verir. |
| Kalan bulguların kesin listesi | yerelde `trivy image`; Trivy `--image-src remote`; dalda `workflow_dispatch` | Dalda `security-nightly.yml` (K2 b); CI ile aynı Trivy ve istisna dosyası, amd64. |
| İstisnayla bastırılan bulgular (GGI satırlarının gizlediği) | (a) iş akışına `--show-suppressed`; (b) `infra/security/scan.sh` JSON'unda `ExperimentalModifiedFindings`; (c) GGI satırlarının bitişini (12-30) beklemek | (b). Betik ve araç imajları depoda ve yerelde hazır, adım 3'ün indirdiği imajları tarar. (a) `.github` değişikliği, kapsamı genişletir. (c) adım 5'i geciktirir. Yerel imajlar arm64 çeşidi olduğu için resmi liste adım 4'tür; 3c yalnızca bastırılan kümeyi verir. |
| İki haftalık olmayan düzeltmeler | `infra/security/trivyignore.yaml` (ADR-079 ek 1); önem eşiğini düşürmek; imajı taramadan çıkarmak | Mevcut istisna dosyası: tek pakete daraltılmış, gerekçeli, en çok 45 gün. Öteki ikisi ADR-079 ve docs/08'i değiştirir. |
| Kendi imajlarda `shadow` | `APT_SNAPSHOT`'ı bugün ileri almak; Python 3.12.16; GGI planını değiştirmek; istisna + IM'de ayrı adım | İstisna + adım 8 (TL, bulgu 3). Bugün ileri almak §7.14'ü çiğner; Python 3.12.16 düzeltmeyi taşımaz; GGI planı değişmez (TL). |
| LiteLLM 1.103.11 güvenlik doğrulaması | (a) `backend/tests/live`; (b) docs/05 yükseltme kontrol listesi ve KS adım 7 Y2 canlı deneme deseni, mevcut `make` hedefleri, Postgres / ClickHouse / Loki sayım sorguları; (c) yeni canlı test ya da betik yazmak; (d) mevcut sahte taşımalı birim testleri | (b). Hazır olan yöntem budur. (a)'da geçit ya da koruma testi yok; MCP kaydının canlı testi var, o 3b'de koşar. (c) yeni kod ve TL isteğini aşar. (d) gerçek LiteLLM'i görmez (denetmen bulgu 1). |
| Metrik adlarının değişmediği | `make alarm-test`; yayın notları; yerel Prometheus'ta seri sorgusu | Yayın notları (adım 2) + yerel seri sorgusu (3a). `alarm-test` yalnızca sözdizimini görür. |
| Harcama tablosu dizin süresi | LiteLLM sürüm notu; yerel ölçüm; sunucuda deneme | Yerel ölçüm (3d) + sunucuda salt okuma satır sayımı (TL üzerinden). Sunucuda deneme bakım penceresi dışında yapılmaz. |
| Otomatik sürüm takibi | Renovate / Dependabot | Yığında yok (§8) ve TL isteğini aşar. Plana girmez. |
| (s3) Langfuse web'in LiteLLM'e (`obs`) ve yerel arayüz yayınına (`pub-langfuse`) açık olması | (a) `HOSTNAME: 0.0.0.0` (Next.js'in ve Langfuse Helm şemasının belgelenmiş değişkeni); (b) `HOSTNAME`'i tek ağın adresine bağlamak (sabit `ipv4_address` ya da ağ önceliği); (c) Langfuse'u `db` / `objects`'ten çıkarmak; (d) önüne vekil koymak | (a). Langfuse'un kendi dağıtım şablonu bunu yapıyor (Bugün). (b) Next.js tek adres dinler, iki ağ (`obs` ve yayın ağı) gerekir; ağ önceliği Docker'ın iç sırasına dayanır, yamadır (§1.1). (c) Langfuse Postgres'e ve nesne deposuna bağlanmak zorunda. (d) yeni bileşen, TL isteğini aşar. |
| (s3) Sağlık kontrolü yeni adresle | `127.0.0.1`; `localhost`; `$(hostname)` | `127.0.0.1`: `0.0.0.0` yalnızca IPv4 dinler, konteynerde `localhost` `::1`'e gider (`.claude/agents/devops.md:45-46` standardı; emsal ClickHouse `compose.yml:435`, Grafana `:1518`). `$(hostname)` artık tek arayüzün adresi; geçer ama standart dışı. |
| (s3) Langfuse işçisi | işçiye de `HOSTNAME: 0.0.0.0`; değiştirmemek | Değiştirmemek: işçiye gelen bağlantı yok, sağlık kontrolü bugün geçiyor; açmak erişimi gereksiz genişletir. |
| (s3) Redis yeniden kurulunca Langfuse'un yeniden bağlanması (S1) | (a) Compose `depends_on.restart: true`; (b) sunucu adımında elle yeniden başlatma; (c) `update.sh`'ye yeniden başlatma satırı; (d) Langfuse'un Redis istemci ayarı | Öneri (a): Compose'un kendi seçeneği, ortak çapada tek satır, her güncellemede çalışır. (b) kod yok ama her Redis güncellemesinde hatırlanmalı (TL'nin "sunucu notu" sözünün en dar karşılığı; S1 alternatifi). (c) betikte servis özel durumu, (a) varken gereksiz. (d) incelenmedi: (a) Compose düzeyinde sorunu kapatıyor, Langfuse'un istemci ayarına dokunmak gerekmiyor. |
| (s3) Rol dosyası örnek çiti | çiti compose'daki yeni satıra çekmek; çiti `WRONG_MARK` ile denetim dışı bırakmak; çapayı başka servise taşımak | TL kararı (§7) yol (a): yeni satır. |

### Modül (§2) / sözleşme

Yok. Modül, tablo, şema, üretilen tip ve dış API sözleşmesi değişmez. LiteLLM aynı sürüm hattında kalır. Koruma
servisinin LiteLLM'den beklediği istek biçimi 3b'de doğrulanır; değişmesi tetiktir.

### Etki haritası (§10, ADR-102 madde 4)

Taşınan ya da adı değişen kod adı yok. Değişenler imaj sürümü ve özeti, kendi imaj etiketleri (adım 8) ve
LiteLLM'in 1.103.4'e bağlı davranışı. Tüketiciler `git grep` ile ölçüldü.

**İmajlar (aşama 1):**
- `infra/compose.yml` ve `infra/compose.gpu.yml` → bunları okuyan testler adım 2'nin hedefli koşusuna girer:
  `backend/tests/test_{images_pinned,compose_hardening,compose_networks,compose_services,docker_firewall,egress_proxy,sandbox_compose_env,openbao_config,litellm_config,update_plan,gpu_targets,pip_audit_ignore}.py`.
- `backend/tests/fixtures/redis.py:14` ve `rustfs.py:17` imajı compose'dan okur. `tests/core/test_objectstore.py`,
  `tests/modules/guard/test_redis_redirect_memory.py` ve Redis fikstürlü testler yeni imajla koşar (3a).
- `infra/openbao/verify.compose.yml:7` → adım 2. `test_images_pinned.py:32` `CHANNEL_EXEMPT` → adım 1 ve 6.
- `docs/08-dagitim.md:525` (OpenBao "2.7.1") → adım 2.
- Alarm kuralları ve panolar, izleme aracı metrik adlarına bağlı (Bugün listesi) → adım 2 (notlar) ve 3a (seri).
  Ad değişirse tetik.
- `infra/security/trivyignore.yaml` → `test_pip_audit_ignore.py` (adım 5). Satırlar purl ile süzer, bütün imaj
  işlerine uygulanır. Satırın kapsadığı imajlar `statement`'ta adıyla yazılır.
- GGI adım 7a "üç Debian satırı"nı siler (`GGI.md:615`). IM'nin satırları onlardan ayrı girdiler olarak yazılır ve
  silinmez. Yönetici, GGI 7a görev özetinde silinecek satırları kimlik ve `statement` ile verir.
- Dağıtım: `infra/host/affected.py:27, 36, 37`. `compose.yml` değişince uygulama, izleme ve Langfuse yeniden kurulur.
- (s3) `.claude/agents/devops.md:49` örnek çiti → adım 2c (sürüm 2'de "değişmeyenler"deydi; TL kararı §7).
  Tüketicisi `backend/tests/test_agent_docs.py::test_example_anchors_resolve` (test-engineer yolu; test değişmez,
  yeşile döner).
- Değişmeyenler:
  - `docs/adr/README.md`, `docs/guvenlik/2026-10-tarama.md` (tarihçe).
  - `frontend/Dockerfile:21` (portal imajı gece taranmıyor).
  - `backend/tests/fixtures/db.py:42` hareketli `pgvector/pgvector:pg16`; TL'ye gözlem olarak raporlanır.
  - `infra/asterisk/Dockerfile:17,56` `APT_SNAPSHOT` (imaj gece taranmıyor; TEL).

**Langfuse (s3, adım 2b).** Değişen: `langfuse` servisinin ortamı ve sağlık kontrolü; S1 (a) seçilirse ortak
`&langfuse-deps` çapasında `redis-langfuse` satırı (web ve işçi ikisi de alır). Ad taşınmıyor; davranış değişikliği
"Langfuse'un dinlediği arayüzler" ve "Redis yeniden kurulunca yeniden başlama". Tüketiciler (`git grep -n -i
"langfuse:30\|localhost:3000\|hostname\|langfuse-deps\|up-obs"`):
- LiteLLM `LANGFUSE_HOST` (`compose.yml:284`) ve onu denetleyen `backend/tests/test_litellm_config.py:26`: değişmez,
  bağlantı yeniden kurulur (kabul 5).
- Yerel arayüz `127.0.0.1:3000` (`compose.yml:483`), `docs/04-yerel-gelistirme.md:67`, ops-api bağlantısı
  `OPS_LINK_LANGFUSE` (`compose.yml:645`, `backend/apps/ops_api/config.py:39`): değişmez, 2b'de arayüzün açıldığı
  denetlenir.
- Ağ tablosu `backend/tests/test_compose_networks.py:11-27` ve `docs/08-dagitim.md:400-416`: üyelik değişmez, test
  değişmez. docs/08 › Ağlar'a Langfuse'un bütün ağlarında dinlediğini yazan bir not → devops 2b (alan belgesi, kodla
  aynı commit).
- `backend/tests/test_compose_hardening.py:188` (her uzun ömürlü serviste sağlık kontrolü) ve `:266` (Langfuse ortamı):
  değişmez, yeşil kalır. Değişikliğin kendi denetimi bu dosyaya eklenir (Adımlar 2b; dosya test-engineer'ın, değişikliği
  yapan sahip yazar, test-engineer danışılır; GGI emsali, `GGI.md:328-330`).
- Dağıtım: `infra/host/affected.py:37` `compose.yml` değişince Langfuse planını açar → `update.sh:194` `make up-obs`;
  `backend/tests/test_update_plan.py` değişmez. Betik değişmez.
- `.claude` çitleri: Langfuse servis satırlarına çapalı çit yok (`git grep -n -i "hostname\|langfuse" -- .claude`;
  `devops.md:147` sorun giderme satırı değişmez).
- Güvenlik, ağ erişimi: bugün web yalnızca `hostname`'in çözüldüğü tek arayüzde dinliyor (§7 ölçümü: `obs` değil;
  hangisi olduğu 2b'de rapora yazılır). Sonra dört arayüzde: `obs` (litellm, clickhouse, redis-langfuse, işçi), `db`
  (postgres ve Langfuse dışında 15 servis), `objects` (nesne deposu ve Langfuse dışında 10 servis), `pub-langfuse` (yalnızca `127.0.0.1:3000` yayını).
  Bu ağların üyeleri Langfuse'un 3000 portuna TCP açabilir hâle gelir. Langfuse'un genel API'si proje anahtarı (Basic),
  arayüzü giriş ister; anahtar yalnızca LiteLLM ortamında. İşçinin dinlediği adres değişmez (3030, gelen bağlantı yok).
  security 2b'de danışılır, teslimde bakar.

**LiteLLM 1.103.4 / 1.103'e bağlı satırlar** (`git grep -n "1\.103"`, denetim, plan, ADR ve güvenlik raporu
hariç). Kararlar şöyle. *Güncelle*: satır sabitlenen sürümü ya da geçerli davranışı anlatır; adım 3b UYGUN çıkınca
güncellenir. *Kalır*: satır bir ölçümün tarihini ya da kaydını taşır. *Adım 2*: kaynak okumasıyla güncellenir.

| Satır | Ne diyor | Karar | Sahip, adım, hedefli test |
|---|---|---|---|
| `backend/apps/guard_service/api/gateway.py:1`, `backend/modules/guard/domain/messages.py:1`, `backend/modules/guard/services/gateway.py:1,103` | uç ve eylem "LiteLLM 1.103.4 Generic Guardrail API" | güncelle (3b biçim; kanca dosyası aynı) | platform-engineer 7b; `tests/modules/guard` |
| `backend/tests/modules/guard/gateway_support.py:2,227,238`, `test_guard_service_gateway.py:1` | istek biçimi; `:238` `litellm_version` değeri | güncelle (koruma servisi alanı okumaz) | platform-engineer 7b; `tests/modules/guard` |
| `backend/modules/inference/adapters/litellm_audio.py:4` | TTS akışsız | güncelle, adım 2'nin kaynak okuması aynıysa | platform-engineer 7b; `tests/modules/inference` |
| `backend/modules/inference/adapters/litellm_models.py:2` | "Ölçüldü (v1.103)" | kalır (ölçüm, hat aynı) | — |
| `backend/modules/guard/contract/rules.py:25` | varsayılan etiketler "ölçüldü, 2026-10-04" | kalır (ölçüm tarihi; sözleşme dosyasına dokunulmaz) | — |
| `backend/modules/connections/adapters/litellm_mcp.py:3` | "ölçüldü, LiteLLM 1.103" | kalır | — |
| `backend/modules/connections/adapters/litellm_mcp.py:51`, `backend/tests/modules/connections/test_litellm_mcp.py:45`, `docs/02-veri-modeli.md:1534` | MCP kaydında var olan kimliğe 400 | güncelle, 3b'deki canlı MCP testi geçerse | integrations-engineer 7a; `tests/modules/connections` |
| `docs/03-api-sozlesmesi.md:1870` | TTS tek parça | güncelle (adım 2 kaynak) | public-api-engineer 7c |
| `backend/tests/live/test_mcp_server_idempotent_live.py:1` | "sabitlenen v1.103.4" | güncelle (3b'de koşar) | test-engineer 7d; toplama (`--collect-only -m live`) |
| `backend/tests/test_litellm_config.py:68` | `api_base`'e uç eklemesi (`GenericGuardrailAPI.__init__`) | güncelle (dosya aynı) | test-engineer 7d; aynı dosya |
| `backend/tests/agent_service/test_guard_gateway_flow.py:5,10,68` | 1.103.4 istek biçimi; `:68` kaynak satır numaraları | güncelle (kanca dosyası aynı, satırlar geçerli) | agent-engineer 7e; aynı dosya |
| `backend/modules/harness/adapters/litellm.py:88`, `backend/tests/agent_service/api/test_chat_api.py:68`, `backend/tests/modules/harness/test_litellm_synthetic_block.py:85` | "ölçüldü (LiteLLM 1.103)" | kalır | — |
| `backend/tests/modules/harness/test_guard_streamed_tool_block.py:1,32` | `MEASURED` ölçüm verisi (1.103.4) | kalır (ölçüm kaydı) | — |
| `docs/05-litellm-gateway.md:42` | TTS bilinen sınırı | adım 2 | devops 2 |
| `docs/05-litellm-gateway.md:94` | belirteç / iz denemesi (1.103.4, 2026-12-10) | güncelle: 3b'de uyum denemesi yeni imajda | devops 7f |
| `docs/05-litellm-gateway.md:155` | `user_api_key_*` silme "canlı doğrulandı" | güncelle: 3b | devops 7f |
| `docs/05-litellm-gateway.md:261,271` | yollar tablosu ve `/v1/completions` ölçümü | kalır (ölçüm kaydı; IM yolları yeniden ölçmez, kanca dosyası aynı) | — |
| `infra/observability/loki/rules/fake/logs.yml:139`, `infra/observability/loki/log_alarm_test.py:49` | `GuardServiceUnreachable` LiteLLM fail-open satırına bağlı | güncelle: metin 1.103.11'de aynı, 3b'de görülür | devops 7f; `make log-alarm-test` |
| `infra/compose.yml:273` | imaj | adım 2 | devops 2 |

**Kendi imaj etiketleri (aşama 2, adım 8):** GGI 7a'dan sonra beklenen etiketler `hisar-watermark:3` → `:4` ve
`hisar-sandbox:4` → `:5`. Etiketler adım 8'de güncel HEAD'de yeniden ölçülür.
- watermark (voice): `infra/compose.yml:1105`, `.github/workflows/security-nightly.yml:90`, `test_images_pinned.py:20`,
  `test_pip_audit_ignore.py:58`. `backend/modules/voice`'ta ve `infra/voice-agent`'ta başvuru yok.
- sandbox: `infra/compose.yml:1234`, `infra/Makefile:118,176`, `infra/sandbox/k8s/sandbox-service.yaml:26`,
  `infra/sandbox/k8s_escape_check.py:25`, `infra/security/scan.sh:36`, `security-nightly.yml:90`,
  `test_images_pinned.py:15`, `test_pip_audit_ignore.py:58`, `docs/08-dagitim.md:155`, `infra/sandbox/Dockerfile`
  `LABEL` → devops 8a. `backend/apps/sandbox_service/config.py:9` → agent-engineer 8b.
- Test dosyaları test-engineer yolunda. Etiketi değiştiren sahip testini aynı commit'te günceller (GGI emsali,
  `GGI.md:328-330`); test-engineer danışılır.
- `hisar-sandbox-browser:2` değişmez (Ubuntu tabanı, S2 planı).

### Adımlar

Aşama 1: adımlar 1–7, sıra zorunlu; 7a–7f aynı aşamada paralel, dosyaları ayrı. Aşama 2: adım 8, aşama 1 birleştikten
sonra. (s3) Uygulama sırası: 1 → 2 → 3a, 3c (yapıldı, commit'siz) → **2b → 2c** → 3b → 3d → 4 → 5 → 6 → 7. 2b ve 2c
dosyaları ayrı (compose / rol dosyası) ama 2c yöneticinin commit'i olduğu için sırayla. 3b, 2b commit'lenip kabul 5
yerelde geçmeden başlamaz.

1. **test-engineer** — `backend/tests/test_images_pinned.py`: `CHANNEL_EXEMPT`'e yeni squid özeti aynı gerekçeyle
   eklenir, eski satır kalır. Test: `uv run pytest -q tests/test_images_pinned.py`.
2. **devops** — `infra/compose.yml`, `infra/compose.gpu.yml`, `infra/openbao/verify.compose.yml`, `docs/08-dagitim.md`,
   `docs/05-litellm-gateway.md:42`.
   - Tablodaki 19 imaj adayına geçilir (etiket ve özet). IM2 satırlarına dokunulmaz.
   - Aday güncel günde yeniden ölçülür. Daha yeni ama yine ≤ bugün − 14 bir yama varsa o seçilir; sapma olarak raporda.
   - Her imajın arada kalan yayın notları okunur; kırıcı değişiklik ve yapılandırma etkisi commit iletisinde (§7.14).
     Yapılandırma değişikliği gerekirse durulur (tetik).
   - **Metrik adları:** postgres-exporter 0.21, Alloy 1.21–1.22 (cadvisor), node-exporter 1.11–1.13, redis_exporter
     1.94–1.99 notlarında Bugün listesindeki adlar aranır. Yeniden adlandırma ya da kaldırma varsa tetik.
   - **LiteLLM:** v1.103.5–11 notlarında MCP kaydı ve TTS akışı aranır. TTS için ses yolu kaynağı 1.103.11'de
     okunur (`gh api`, imaj çekmeden). Değişiklik yoksa docs/05:42 yeni sürümle güncellenir; varsa tetik.
   - Test: etki haritasındaki compose testleri, `docker compose --env-file .env.example ... config --quiet`
     (indirme yok), `cd backend && uv run ruff check --config pyproject.toml ../infra`.
2b. **(s3) devops — Langfuse dinleme adresi** (danış: security; test dosyası için test-engineer). Dosyalar:
   `infra/compose.yml` (`langfuse` servisi; S1 (a) ise `&langfuse-deps`), `docs/08-dagitim.md` › Ağlar notu (ve S1 (b)
   ise › güncelleme notu), `backend/tests/test_compose_hardening.py`.
   - Önce ölçüm (commit'siz, rapora): `langfuse` konteynerinde `hostname`'in çözüldüğü adres ve hangi ağa ait olduğu;
     `events_full`'ın ve Langfuse Postgres'teki son iz kaydının tarihi (yalnızca tarih ve sayı; içerik basılmaz).
   - `langfuse` servisine `HOSTNAME: "0.0.0.0"`; sağlık kontrolü `http://127.0.0.1:3000/api/public/health`. Ağlar,
     port ve işçi değişmez. Commit iletisinde `Güvenlik danışması:` satırı (Langfuse'a erişebilen ağlar genişliyor).
   - S1 (a): `&langfuse-deps` çapasında `redis-langfuse` bağımlılığına `restart: true`. S1 (b): compose satırı yok;
     docs/08'e sunucu güncelleme notu (Doğrulama ve dağıtım › sunucu, S1 (b)).
   - Test (değişikliğin kendi denetimi, `test_compose_hardening.py`): `langfuse` ortamında `HOSTNAME` `0.0.0.0` ve sağlık
     kontrolü `127.0.0.1`; işçide `HOSTNAME` yok; S1 (a) ise `redis-langfuse` bağımlılığında `restart: true`.
     Hedefli koşu: `uv run pytest -q tests/test_compose_hardening.py tests/test_compose_networks.py
     tests/test_compose_services.py tests/test_litellm_config.py tests/test_update_plan.py tests/test_env_secrets.py`;
     `docker compose --env-file .env.example ... config --quiet`; `ruff check --config pyproject.toml ../infra`.
   - Yerel doğrulama (kabul 5; çıkış kodu ve sayılar rapora): `make up-obs`, sonra `langfuse` `healthy`;
     LiteLLM konteynerinden `http://langfuse:3000/api/public/health` başarılı; `127.0.0.1:3000` arayüzü açılıyor;
     LiteLLM üzerinden bir model çağrısı → `events_full`'da `litellm_call_id` / iz kimliğiyle yeni satır ve
     Observations API v2'de (`/api/public/v2/observations`, docs/08:814) aynı gözlem; LiteLLM günlüğünde Langfuse
     bağlantı hatası 0. Ağ erişimi: `db` ve `objects` üyesi bir servisten (ör. portal-api) 3000'e bağlantının artık
     açıldığı ve kimliksiz genel API isteğinin 401 döndüğü görülür (security için kanıt).
   - S1 (a) doğrulaması: `redis-langfuse` Compose ile yeniden kurulur (`up -d --force-recreate redis-langfuse`);
     `langfuse` ve `langfuse-worker` başlangıç zamanı değişir, ardından yeni bir model çağrısının izi `events_full`'a
     düşer. Tutmazsa S1 (b)'ye düşülür (S1 kararı bunu kapsıyorsa tetik değil; kapsamıyorsa tetik).
2c. **(s3) yönetici — rol dosyası örnek satırı** (ajan dışı yol, TL onaylı; ADR-098 ek 5, denetmenin anayasa değişikliği
   incelemesi tasarım kapısında). `.claude/agents/devops.md:49`, harfiyen metin `docs/planlar/IM-ekler.md` › E1.
   Commit yalnızca bu dosya; `Denetim:` istemez, `TL onayı:` satırı §7 sözüyle. Test:
   `uv run pytest -q tests/test_agent_docs.py` yeşil.
3. **devops (K2 a) — yerel doğrulama; commit yok, çıkış kodları ve sayılar rapora.**
   - **3a Sağlık:** değişen imajlar indirilir; `make up`, `make up-app`, `make up-mon`, `make up-obs`, sonra bütün
     servisler `healthy`. Ardından `make alarm-test`, `make log-alarm-test`, `make sandbox-check`, `make backup-verify`
     ve `make bao-restore-verify` (kasa 2.7.3) koşar. Redis / RustFS fikstürlü testler yeni imajla koşar. Yerel
     Prometheus'ta Bugün listesindeki her metrik adı için seri sayısı > 0 olmalı. Yerelde üretilemeyen ad (ör. GPU)
     sunucu kontrolüne yazılır.
   - **3b LiteLLM 1.103.11 güvenlik doğrulaması** (danış: platform-engineer, koruma servisinin sahibi). Yalnızca
     sayı ve durum yazılır; içerik ve belirteç basılmaz.
     1. *Kurum:* sistem anahtarıyla, gövdedeki `metadata` ve `litellm_metadata` alanına demo kurumunun takım kimliği
        yazılarak `/v1/chat/completions` ve `/v1/completions` çağrılır. Koruma servisinde `guard.no_tenant` görülür,
        kurumun kuralı uygulanmaz. Kurum anahtarıyla başka bir takımın kimliği yazılınca da yine kendi kurumunun
        kuralı uygulanır. Bu, KS adım 7 Y2 denemesinin tekrarıdır.
     2. *Engellenen istek:* demo kurumunda yerel bir yasaklı kelime kuralı açılır. Biri asistan sohbetinden
        (harness'ın gerçek koruma belirteciyle), biri kurum anahtarıyla doğrudan iki istek gönderilir; iletide tek
        kullanımlık bir işaret dizgesi bulunur ve istek engellenir. Şu sayımların hepsi 0 olmalı: işaret dizgesi ve
        `hisar-guard-token` adı LiteLLM konteyner günlüğünde, `LiteLLM_SpendLogs` satırlarında ve Langfuse deposunda
        (ClickHouse). İsteğin engellendiği koruma servisi sayacında görülür.
     3. *Belirteç ve iz:* docs/05 › "Geçit yükseltmesinde" uyum denemesi yeni imajda aynen koşar. İki yolda da
        `DENEME` geçmemeli; `x-` önekli adla `requester_custom_headers`'ta görünmeli (kural değişmemiş). docs/05'in
        öteki iki yükseltme denetimi de koşar (`docs/05-litellm-gateway.md:302-303`, `:312-313`): anahtar uzunluğu
        ayarının adı (`LENGTH_OF_LITELLM_GENERATED_KEY`) ve `disable_custom_api_keys` denetiminin yeri; ardından
        `make litellm-settings`.
     4. *İstek biçimi:* kanca ve istek tipi dosyaları aynı (Bugün). Yerelde koruma servisinin sonuç sayacı istek,
        akışsız cevap ve akışlı cevap aşamalarında artar. Koruma servisi durdurulunca LiteLLM fail-open satırını aynı
        metinle yazar.
     5. *Dış yüz:* engellenen isteğin istemciye dönen HTTP durumu ve hata biçimi, ölçüm testlerinde kayıtlı biçimle
        aynı (`test_litellm_synthetic_block.py`); public-api-engineer bakar.
     6. *MCP:* `tests/live/test_mcp_server_idempotent_live.py` tek dosya olarak `make test-live` düzeniyle koşar
        (`dev` profili, mcp-demo).
     (s3) 3b 2b'den sonra koşar. Langfuse deposunda varlık ve sayım `events_full` (ve `events_core`) üzerindendir;
     `traces` / `observations` `events_only` kipinde yazılmaz (Bugün › Langfuse). Varlık doğrulanamazsa sapmadır.
     Sonuç security'ye (karar) ve public-api-engineer'a gider; yönetici kayda aynen yazar. Herhangi bir sapma tetiktir:
     iş durur, TL'ye seçenek gider.
   - **3c Bastırılan bulgular:** 3a'dan sonra `make security-scan` koşar (araç imajları yerelde). İmaj JSON'larının
     `ExperimentalModifiedFindings` alanından imaj, açık, paket ve bastıran satır listesi çıkarılır. Bu liste adım 5'in
     ve kabul ölçütü 2 sayımının girdisidir.
   - **3d Harcama tablosu dizinleri:** yeni LiteLLM açıldıktan sonra iki dizinin kurulma süresi ve yerel
     `LiteLLM_SpendLogs` satır sayısı ölçülür. Sunucudaki satır sayısı TL üzerinden salt okuma sayımıyla alınır. Tahmini
     süre ve "yazmayı kilitlemez" notu bakım penceresi notuna yazılır (Doğrulama ve dağıtım).
4. **yönetici (K2 b)** — dal `origin`'e gönderilir, `gh workflow run security-nightly.yml --ref claude/im` koşar. İki
   imaj işinde kalan bulgular imaj, açık, paket, düzeltilmiş sürüm ve yayın tarihiyle rapora çıkarılır.
5. **devops** — `infra/security/trivyignore.yaml`, adım 4 ve 3c listelerine göre.
   - Satır yalnızca iki durumda girer: düzeltilmiş sürüm iki haftalık değil, ya da yukarı akış imajı henüz yok.
     Her satırda `id`, en dar `purls` / `paths`, `statement` ve `expired_at` (≤ 45 gün) bulunur. `statement` nedeni,
     kapatıcıyı ve kapsadığı imajların hepsini adıyla yazar.
   - Go stdlib (`pkg:golang/stdlib`) satırı imaja göre süzmez. `statement`, IM2 imajları (dcgm-exporter vb.) dahil
     bulguyu taşıyan her imajı adıyla yazar. Kabul ölçütü 2 sayımında bastırılan IM2 bulguları da sayılır.
   - GGI satırlarının gizlediği dış imaj bulguları (3c) için IM kendi satırlarını yazar; GGI 7a bunları silmez.
   - `shadow`: `purls` `pkg:deb/debian/login.defs`, `pkg:deb/debian/passwd`. `statement` şunu yazar:
     "hisar-watermark ve hisar-sandbox; IM adım 8 (`APT_SNAPSHOT` ≥ 20261216T000000Z, en erken 2026-12-30) kapatır".
     `expired_at: 2027-01-15` (adım 8'e iki hafta pay; eklendiği günden 45 günü aşmaz).
   - `hisar-sandbox`, `rancher/k3s` ve `openbao` satırları security danışmasıyla girer; commit iletisinde
     `Güvenlik danışması:` satırı bulunur.
   - Yalnızca IM2 imajlarında görülen bulguya satır yazılmaz (düzeltmeleri kurulabilir). Daraltılamayan satır çıkarsa
     durulur, TL'ye sorulur.
   - Test: `uv run pytest -q tests/test_pip_audit_ignore.py`. Dalda `workflow_dispatch` yeniden koşar: kendi imaj işi
     yeşil, dış imaj işinde bulgu yalnızca IM2 imajlarında.
6. **test-engineer** — `test_images_pinned.py`: eski squid satırı silinir; `CHANNEL_EXEMPT` tek satıra (yeni özet)
   döner. Test: aynı dosya.
7. **LiteLLM satırları** (Etki haritası › LiteLLM tablosu). Yalnızca 3b'nin sonucu security'den sapmasız döndükten
   sonra yapılır; satırların metni değişir, davranış aynı kalır.
   - 7a. integrations-engineer: `litellm_mcp.py:51`, `test_litellm_mcp.py:45`, `docs/02-veri-modeli.md:1534`.
     Test: `tests/modules/connections`.
   - 7b. platform-engineer: guard ve inference satırları. Test: `tests/modules/guard`, `tests/modules/inference`.
   - 7c. public-api-engineer: `docs/03-api-sozlesmesi.md:1870`.
   - 7d. test-engineer: `tests/live/test_mcp_server_idempotent_live.py:1`, `tests/test_litellm_config.py:68`.
   - 7e. agent-engineer: `tests/agent_service/test_guard_gateway_flow.py:5,10,68`.
   - 7f. devops: `docs/05-litellm-gateway.md:94,155` (3b'de doğrulanan sürüm ve tarih),
     `infra/observability/loki/rules/fake/logs.yml:139`, `infra/observability/loki/log_alarm_test.py:49`.
     Test: `make log-alarm-test` ve ruff (`../infra`).
8. **Aşama 2 — kendi imajlarda `shadow` (en erken 2026-12-30).** Önkoşullar: GGI adım 7 main'de ve IM dalı main'e
   yetiştirilmiş (birleştirme commit'iyle; rebase yok).
   - 8a. devops (veto security): `infra/watermark/Dockerfile` ve `infra/sandbox/Dockerfile`'da `APT_SNAPSHOT` →
     `shadow` 1:4.17.5-0+deb13u1'i içeren ve commit günü en az 14 günlük görüntü (öneri `20261216T000000Z`).
     Doğrulama GGI'deki yöntemle: yerel tabanda `apt-get -S <ID> … update && apt-cache policy login passwd`. Etiketler
     ve tüketicileri Etki haritası › Kendi imaj etiketleri'nde. `trivyignore.yaml`'dan IM'nin `shadow` satırı
     silinir. Test: `test_images_pinned.py`, `test_pip_audit_ignore.py`, compose testleri, `make sandbox-check`.
     Commit iletisinde `Güvenlik danışması:` satırı bulunur.
   - 8b. agent-engineer: `backend/apps/sandbox_service/config.py:9` yeni sandbox etiketi. Test: GGI 7b ile aynı
     hedefli takım.
   - 8c. yönetici: dalda tarama; kendi imaj işi istisnasız yeşil olmalı. Ardından aşama 2 teslim kapısı ve TL
     onayıyla sunucuda `update.sh`.

### Doğrulama ve dağıtım

- Her aşamada teslimden önce tek tam koşu: `backend-gates` kapı komutları ve iki ruff, çıkış kodlarıyla. E2E yok.
  Teslim kapısında `CHANNEL_EXEMPT`'in tek satır olduğu denetlenir.
- Teslim kapısı: reviewer ve auditor; kiracı, loglama ve tedarik zinciri için security (s3: Langfuse'un ağ erişimi
  dahil); LiteLLM dış yüzü için public-api-engineer. (s3) `test_agent_docs.py` tam koşuda yeşil (2c).
- Push TL isteyince yapılır; ardından CI yeşil ve birleştirme.
- **Sunucu, aşama 1 (TL onayıyla):** önce `preflight.sh`, sonra `update.sh --maintenance`. Bakım penceresinin
  gerekçesi: çekirdek imajlar (Postgres, Redis, kasa, nesne deposu, LiteLLM) yeniden başlar. Pencere süresine 3d'nin
  dizin tahmini eklenir. Yedek update.sh adımında alınır; elle `git pull` yapılmaz.
- (s3) Dağıtım öncesi (TL üzerinden): sunucuda `docker compose version` ≥ 2.17 (S1 (a), `depends_on.restart`).
  Düşükse S1 (b) uygulanır ve TL'ye bildirilir.
- (s3) Redis ve Langfuse: `compose.yml` değiştiği için update.sh Langfuse adımını (`make up-obs`) koşar;
  `redis-langfuse` yeni imajla, `langfuse` yeni ortamla yeniden kurulur. S1 (a): işçi ve web Compose tarafından yeniden
  başlatılır. S1 (b): update.sh bittikten sonra TL `langfuse-worker` ve `langfuse`'u Compose ile yeniden başlatır
  (komut devops'un docs/08 notunda); `docker restart` değil, Compose'un `restart` komutu.
- Sunucu kontrolleri:
  - `docker compose ps` her serviste `healthy`, `make gpu-check` geçer.
  - (s3) Langfuse: dağıtımdan sonra güncel bir asistan çağrısının izi `events_full`'da yeni satır olarak görünür
    (pozitif kontrol; sunucuda da izler akmıyorsa aşağıdaki belirteç kontrolü bu satır olmadan anlamsızdır).
    Dağıtımdan önce sunucuda `events_full`'ın son kaydının tarihi alınır (kesintinin sunucudaki kapsamı, TL'ye).
  - Prometheus'ta metrik adlarının serisi var (GPU sunucusunda node-exporter, nginx, alloy için `make gpu-up`).
  - KSD2 adım 10 emsaliyle güncel bir asistan çağrısının Langfuse izinde ve `LiteLLM_SpendLogs` satırında koruma
    belirteci bulunmaz. Sonuç TL'ye gider.
- Birleştirmeden sonra main'deki ilk gece koşusu kabul ölçütü 1–2'nin kanıtıdır. Aşama 2 için de aynı.

### Tetik ve risk

- Tetik: yapılandırma değişikliği gereken sürüm; IM2 dışında hat değişimi; metrik adı değişikliği; 3b'de herhangi
  bir sapma; daraltılamayan istisna; sağlık kontrolünde kırmızı. Bu durumlarda iş durur, TL'ye seçenek gider.
- (s3) Tetik: 2b'den sonra iz yine düşmüyorsa (başka kök neden; yeni düzeltme planda yok); Langfuse'un erişilebildiği
  ağlar Etki haritası › Langfuse'da yazılandan farklıysa; S1 (a) yerelde tutmazsa ve S1 kararı (b)'ye düşmeyi
  kapsamıyorsa; `update.sh` ya da başka betik değişikliği gerekirse (planda yok).
- Süre riski: GGI adım 7 2026-12-30'a kadar gecikirse adım 8 de gecikir. `shadow` satırı 2027-01-14 sonunda düşer.
  O tarihe dek adım 8 yapılamazsa yönetici TL'ye sorar (uzatma TL kararı).
- Satır karışması: GGI 7a yalnızca kendi üç Debian satırını siler. IM'nin `shadow` satırı ve dış imaj satırları ayrı
  girdi olarak kalır; görev özetinde satırlar adıyla verilir.
- Gürültü: Go ve OpenSSL'in her yeni açığı en az iki hafta istisna ister. Dosya bir çeyrek boşalmazsa ADR-079 ek 1'in
  geri dönüş koşulu işler (TL'ye sorulur).

### Anayasa / ADR etkisi

Yok. ADR-079 ek 1'in kural 1–3'üne uyulur. §8 tablosunda sürümle geçen tek kalem (ClickHouse 26.4) IM2'de.
(s3) `.claude/agents/devops.md:49` örnek metni değişir (adım 2c): ajan dışı yol, TL onaylı (§7), denetmenin anayasa
değişikliği incelemesi (ADR-098 ek 5; madde 5'in "yalnızca yol" kapsamında değil, metin değişikliği). Harfiyen metin
`docs/planlar/IM-ekler.md`. ANAYASA ve ADR metni değişmez. Langfuse yapılandırması ADR-005 ekinin (H16) kararlarını
değiştirmez.

### İzleme

| İstek | Madde |
|---|---|
| "imaj planını başlat" (GGI K1: dış imajlar ayrı plan) | Bu plan |
| İmaj başına düzeltme yolu, iki hafta kuralı, yayın tarihi | Bugün › imaj tablosu, adım 2 |
| Ana sürüm / hat değişimi ve düzeltmesiz açıklar ayrı | Tablo › IM2 satırları; beklenen kalıntı; adım 5 |
| K1 iki plan, K2 yerel + dalda tarama | TL kararları; adım 3–5 |
| Bulgu 1: LiteLLM IM'de, güvenlik doğrulaması, security ve public-api-engineer | Sayfa 1 riskli alanlar ve kabul 4; adım 3b; hazır çözüm notu; doğrulama |
| Bulgu 2: 1.103.4'e bağlı her satır için karar, sahip, adım | Etki haritası › LiteLLM tablosu; adım 7a–7f |
| Bulgu 3: `shadow` kapatıcısı IM'de ayrı adım, `statement` ve `expired_at`, kabul 1 bağımlılığı, sürüm adı tüketicileri | Sayfa 1 kabul 1; adım 5, 8; Etki haritası › Kendi imaj etiketleri |
| Bulgu 4: küçük sürüm atlamaları doğru, metrik adı kontrolü | Sayfa 1 "Ne değişir"; adım 2, 3a |
| (s3) "Langfuse dinleme adresi: onaylıyorum" (compose düzeltmesi + sunucu notu) | Sürüm 3 değişiklikleri 1–2; Bugün › Langfuse; hazır çözüm (s3); Etki haritası › Langfuse; adım 2b; S1; Doğrulama ve dağıtım (s3); kabul 5 |
| (s3) "devops.md:48 örnek satırı: onaylıyorum", yol (a), denetmen incelemesi | Adım 2c; `IM-ekler.md` › E1; Anayasa / ADR etkisi |
| (s3) Sağlık kontrolü yeni adresle tutarlı, ağ izolasyonu açıkça | Adım 2b; Etki haritası › Langfuse (güvenlik, ağ erişimi) |
| (s3) Kabul: iz ClickHouse'a yeni satır, 3b Langfuse varlık kontrolü | Kabul 5; adım 2b doğrulama; 3b (s3) notu (`events_full`) |
| Teslim notları (Güvenlik danışması, `bao-restore-verify`, Go stdlib + IM2, dizin süresi, `CHANNEL_EXEMPT`) | Adım 5, 8a; 3a; 3c, 5; 3d ve dağıtım; 6 ve doğrulama |
| Sunucu dağıtımı, bakım penceresi | Doğrulama ve dağıtım |
| Sahipler | Adım → sahip; adımlar |
