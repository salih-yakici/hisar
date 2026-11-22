PLAN SÜRÜMÜ: düzenli denetim (§12), main HEAD `e194e39a98b4688ab3541f1d045c90d6cbe01030` (`git rev-parse HEAD` ile doğrulandı). Kapsam: §8 yığın ↔ gerçek, infra/, CI, süreç ve belge sapması. Backend modül içi kod ve frontend kapsam dışı. Mimari test kör noktası sınırda olduğu için yazıldı.

KARAR: ŞARTLI UYGUN

ÖZET: Kritik ihlal yok. Testler, ruff ve promtool yeşil; imaj sabitleme, kasa politikaları ve port arkasında durma büyük ölçüde doğru. Ama yüksek önemde dört konu var:
- Üretimdeki izlemenin bir kısmı kör: runs-worker kazınmıyor, 4 görev alarmı hiç tetiklenemez, uygulama sunucusunun diski izlenmiyor.
- YT2'den sonra Keycloak alarmı olağan portal işleminde kritik alarm üretiyor.
- Mimari testin süreç kuralları 10 süreçten yalnızca 4'ünü denetliyor.
- §10 dönüşüm muafiyeti, dönüşüm aşamaları bittikten sonra da 5 haftadır yeni özellik geliştirmeyi kapsıyor.

Bunlara ek olarak küçük §7.14 ve §7.4 ihlalleri ve anayasanın kendi içinde bir çelişki (§7.2) var.

ÖLÇÜMLER

| Ölçüm | Sonuç |
|---|---|
| Backend tam takım (`uv run pytest -q`, kendim koştum) | 3005 geçti, 4 atlandı, 32 seçilmedi (canlı testler); 156 sn |
| Mimari ve altyapı testleri (architecture, modules, images_pinned, compose_hardening, openbao_config) | 240 geçti, 4 atlandı |
| `ruff check . ../evals` | temiz |
| `make alarm-test` (promtool) | 26 kural geçerli (services 16, infrastructure 6, gpu 4); birim testleri SUCCESS |
| promtool testi olan alarmlar | 24/26 (testsiz olanlar: OpenBaoDown, OpenBaoSealed) |
| Loki alarm kuralları | 8; CI'da denetim ya da test yok (yalnızca ErrorLogBurst için elle `make alarm-fire`) |
| CI'da koşan denetimler | TL onay satırı; backend ruff (backend + evals); pytest (mimari, OpenAPI, imaj sabitleme, compose sertleştirme, kasa politikası, göç upgrade→downgrade→upgrade); voice-agent ruff + pytest; watermark ruff; ön yüzde OpenAPI tip farkı, `tsc -b`, eslint, prettier (src + e2e), vitest; compose config; `bash -n` + shellcheck (yalnızca host/*.sh); promtool |
| CI'da koşmayan denetimler | pip-audit, npm audit, Trivy, Semgrep (yalnızca elle `make security-scan`; son rapor `evals/reports/guvenlik/2026-10-25`, aradan yaklaşık 200 commit geçti); infra/ altındaki ~25 Python dosyasında ruff (20 hata); Loki kural doğrulaması; imaj derleme; watermark testi (yok); E2E ve canlı testler (bilinçli) |
| Compose dış imaj başvurusu | Hepsi sürüm + özetle sabit, **1 istisna**: `dcgm-exporter:${DCGM_EXPORTER_TAG}` (özetsiz). Kendi derlememiz olan 9 imaj gerekçeli muaf |
| Dockerfile FROM satırı | 13/13 sürüm + özetle sabit. Ancak `infra/gpu/voxcpm/Dockerfile` kilitsiz pip kuruyor (5 paket; 3'ü aralıkla) ve imaj testinin listesinde yok |
| §8'de olmayan doğrudan bağımlılık | 0 (backend 29 doğrudan bağımlılığın hepsi §8'de ya da kütüphane düzeyinde) |
| §8 sürüm sapması | 2: checkpoint-postgres §8'de 3.1.2, kilitte 3.1.3; dnspython §8'de 2.8, kilitte 2.9.0 |
| Doğrudan import edilip bildirilmeyen geçişli paket | 5: `mcp`, `langchain_core`, `psycopg_pool`, `botocore`, `kubernetes_asyncio` |
| Port arkasında mı | aiobotocore yalnızca `hisar_core/objectstore.py`'de; DBOS yalnızca adaptör, bileşim, workflows ve durable'da; redis yalnızca adaptör ve bileşimde. Servis ya da domain katmanında httpx yok. Uygun |
| Son 30 gün commit | 386 commit; 379'u geçerli `TL onayı:` satırlı. **7'si biçim dışı** (2026-10-25, TA; söz tırnakla başlamıyor) |
| Son 30 gün anayasa değişikliği | 45 commit; 26'sı aynı commit'te ADR'ye dokunmuyor (bir kısmı yalnızca tablo listesi) |
| Son 30 gün denetim kaydı | 2 kayıt (RS teslim); plan sayısı 64 (dönüşüm notu gereği denetmen pasif) |
| Alarm tetiklenebilirliği | aşağıdaki tabloda |

Alarm başına tetiklenebilirlik:
- **Tetiklenebilir, metrik kaynağı kazınıyor:** ServiceDown (yalnızca kazınan hedefler), HighErrorRate, HighLatency, JobsWaitingTooLong, JobsFailing, ModelCatalogDrift, GuardrailsNotLoaded, DanglingReferences, TaskFullAutonomyEnabled, PostgresConnectionsHigh, ContainerRestarting, ContainerMemoryHigh, OpenBaoDown, Vllm* ve Gpu* (gpu.local.yml doluysa), LoginFailureSpike, OperatorLoginFailure, LiteLLMAuthFailureSpike, GuardModelUnavailable, KeycloakMasterAdminActivity.
- **Tetiklenemez:** TaskFailureRateHigh, TaskAutoWriteFailureRateHigh, TaskAutoBudgetExceeded, TaskFullAutonomyFailures. Metrik runs-worker'da üretiliyor, runs-worker kazınmıyor (bulgu 1).
- **Kısmen:** AssistantErrorRateHigh, AssistantEmptyAnswerRateHigh, AssistantLatencyHigh. Arka plan koşuları runs-worker'da kalıyor (bulgu 1).
- **Yalnızca GPU sunucusunda:** DiskAlmostFull. Uygulama sunucusunda node_filesystem kaynağı yok (bulgu 2).
- **Yanlış hedefli:** KeycloakAdminEventOutsideFlow her olağan rol / grup atamasında kritik üretir; KeycloakUserUpdateBurst kurum realm'lerini görmez (bulgu 3).
- **Kör alanlı:** ErrorLogBurst. JSON olmayan servislerin hatası `level=unknown` olarak etiketleniyor (bulgu 10).
- **Belirsiz:** OpenBaoSealed. Kilitli kasada metrik ucu 503 döner, `vault_core_unsealed==0` büyük olasılıkla hiç kazınmaz (bulgu 15).

BULGULAR (önem sırasıyla)

**Yüksek**

1. [ANAYASA §13 Altyapı, §4.3 madde 3] `infra/observability/prometheus/targets/app.yml:3-21` — runs-worker, voice-worker, litellm-admin, voice-agent ve watermark kazıma hedefi değil.
   - Kanıt: Görev koşuları agent-service'in `/v1/runs` arka plan yoluyla runs-worker'da yürür (`backend/modules/harness/adapters/http_task_runs.py:1,20`). Metrik `DbTaskNotices.finished` içinde artar (`task_notices_db.py:31`; bağlama `apps/agent_service/dependencies.py:216`). runs-worker 9464'te metrik açıyor (`infra/compose.yml:722`), ama app.yml'de yok.
   - Sonuç: `services.yml:88,104,119,134`'teki dört görev alarmı hiç tetiklenemez. Asistan alarmları arka plan koşularını görmez. runs-worker ve voice-worker için ServiceDown çalışmaz (pano yalnızca konteyner sayıyor, `overview.json:754`).
   - Düzeltme: runs-worker:9464 ve voice-worker:9464'ü (çoğaltmada kopya başına) app.yml'e ekle. `test_compose_hardening`'e "METRICS_PORT taşıyan her servis app.yml'de" testini koy. Görev alarmının promtool testi metriğin kazındığını varsaymamalı.

2. [ANAYASA §13 Altyapı] `infra/observability/prometheus/rules/infrastructure.yml:49-57` — DiskAlmostFull'ın açıklaması "Postgres ve Loki yazamaz" diyor, ama uygulama sunucusunda `node_filesystem_*` kaynağı yok.
   - Kanıt: node-exporter yalnızca `compose.gpu.yml:23`'te. `alloy/config.alloy` yalnızca cAdvisor ve docker_names topluyor (`prometheus.exporter.unix` yok). promtool testi yalnızca `instance="gpu-1"` serisiyle (`rules_test.yml:140`).
   - Sonuç: Postgres, Loki, RustFS ve yedeklerin durduğu disk izlenmiyor.
   - Düzeltme: Alloy'a `prometheus.exporter.unix` (Alloy'un hazır bileşeni; yığında, yeni teknoloji değil) ya da compose.yml'e node-exporter ekle (§8 satırına uygulama sunucusu yazılır). Uygulama sunucusu için promtool testi ekle.

3. [ANAYASA §4.3 madde 3 ("error insan müdahalesi ister, alarm buna bağlı"), §7.18] `infra/observability/loki/rules/fake/logs.yml:47-65` ve `:86-100` — YT2'den sonra Keycloak yönetim alarmları yanlış hedefe bakıyor.
   - Kanıt (kural 1): realm süzgeci yok ve CLIENT_ROLE_MAPPING, GROUP_MEMBERSHIP, CLIENT_ROLE olaylarında kritik alarm veriyor. Portal ise kurum realm'lerinde bu işlemleri olağan akışta yapıyor (`backend/modules/platform/adapters/keycloak_realm_users.py:70`, `keycloak_realm_groups.py:122`, `keycloak_realm_roles.py:118`). Belirteç kurum realm'inden alınıyor (`keycloak_realm_admin.py:44`). Kurum şablonunda `adminEventsEnabled: true`. Yani her rol / grup ataması bir kritik alarm üretir; alarm yorgunluğu kaçınılmaz.
   - Kanıt (kural 3): `realm="hisar"` (`:93`) ile sınırlı. §15.29'dan beri kullanıcılar kurum realm'lerinde, dolayısıyla asıl saldırı yüzeyi kapsam dışında.
   - Düzeltme: Kural 1'de portal istemcisinin (`hisar-portal`) kurum realm'lerindeki izinli işlem kümesini ayır (rol eşleme, grup üyeliği, kullanıcı oluşturma). Kural 3'ü `realm=~"t-.*|hisar"` ve kurum başına gruplamaya çevir. LogQL örnek satırlarıyla bir doğrulama ekle (`make alarm-fire` benzeri).

4. [ANAYASA §1.1 madde 5, §4 Süreç kökü, §9 Mimari testleri] `backend/tests/test_architecture.py:21-22` — `SERVICES` yalnızca `backend/<x>/main.py`'yi arıyor. M7'den beri süreçler `apps/` altında olduğu için glob boş dönüyor; liste elle yazılmış 4 süreçten ibaret.
   - Kanıt: Ölçülen değer `['apps/agent_service', 'apps/ingest_worker', 'apps/ops_api', 'apps/portal_api']`. rag_service, api_bridge, voice_service, litellm_admin, sandbox_service ve sandbox_egress süreç kökü, `ports.py`, katman ve süreçler arası import kurallarının dışında (satır 62-87, 169-190, 247).
   - Kaçan gerçek ihlal: `backend/apps/voice_service/worker.py`. `worker` ne §4'teki giriş noktası listesinde ne de `ROOT_FILES`'ta. Ayrıca `apps/portal_api/adapters/` ve `apps/ingest_worker/adapters/` §4'teki bileşim düzeninde (api/, wiring/, views/) yok ve testçe denetlenmiyor.
   - Kasıtlı değil, ama etkisi "kuralı daraltıp ihlali gizlemek"le aynı.
   - Düzeltme: `SERVICES`'i `apps/*/` taraması yap. Sonra ya `worker`'ı §4 listesine ekle (anayasa değişikliği, TL), ya da adı `runs_worker` / `webhook_worker` emsaline göre değiştir.

5. [ANAYASA §10 dönüşüm notu, §12; anayasa boşluğu] `docs/ANAYASA.md:572-576` — Denetmen muafiyeti "`docs/20-donusum-plani.md` bitene kadar" sürüyor.
   - Kanıt: docs/20'nin kendisi "Durum: taslak — TL onayı bekliyor" (`docs/20-donusum-plani.md:3`). Aşamaları 2026-10-16'da kapandı (`3aee8691`: "docs/20 M1–M6 kapandı", F1 yapıldı). O tarihten beri muafiyet docs/20'de olmayan yeni yapı taşlarını kapsıyor: SES, OT, YT1-3, SG F1/F2, SR, TA, AM… Son 30 günde 386 commit ve 64 plana karşılık 2 denetim kaydı var.
   - Bitiş koşulu ölçülebilir değil. docs/20'nin "Plan bittiğinde" ölçütü (§15 boş, §8'de "geçişte" kalmaz, §17 kapalı) karşılanmıyor: §15.9 kalan taban, §15.30 açık, §8'de iki "geçişte" satırı, §17.10 açık.
   - Düzeltme (TL kararı): Dönüşüm notuna ölçülebilir bir bitiş tarihi ya da koşulu yaz. Ya da notu kaldırıp §10 kapılarını yeniden aç. Anayasa değişikliği ve ADR gerekir.

**Orta**

6. [ANAYASA §7.14] `infra/gpu/voxcpm/Dockerfile:8-10` — Python bağımlılıkları kilit dosyası ve özet olmadan kuruluyor.
   - Kanıt: `"einops>=0.8,<0.9" "librosa>=0.10,<1" "regex>=2024.1" inflect==7.5.0 wetext==0.1.8`; `--require-hashes` yok (karşılaştırma için `infra/sandbox/Dockerfile:11` hash'li). Dosya `tests/test_images_pinned.py:59-61` listesinde de yok.
   - Düzeltme: Hash'li bir requirements dosyası (`uv pip compile --generate-hashes`) ve `--require-hashes` kullan. Dockerfile'ı teste ekle.

7. [ANAYASA §7.14] `infra/compose.gpu.yml:35` — `nvcr.io/nvidia/k8s/dcgm-exporter:${DCGM_EXPORTER_TAG}` özetsiz ve hareketli.
   - Kanıt: Muafiyet yalnızca testte duruyor (`tests/test_images_pinned.py:24`). §7.14 ve §15.11 yalnızca `ubuntu/squid` istisnasını tanıyor.
   - Düzeltme: Sunucudaki sürücüye uygun sürümü özetle sabitle (`.env.gpu`'da etiket@özet). Ya da istisnayı §15'e gerekçeyle yaz (TL).

8. [ANAYASA §7.4] `infra/compose.yml:989` (`PORTAL_TOKEN_VOICE_AGENT`) ve `:1015-1016` (`WATERMARK_TOKEN_PORTAL/VOICE`) — kendi kodumuz olan iki servis (voice-agent, watermark) sırrını kasa yerine `.env`'den ortam değişkeniyle alıyor.
   - Kanıt: §7.4 ortam değişkenine yalnızca yerel test / CI'da ve üçüncü taraf bileşenlerde izin veriyor. `infra/openbao/services.toml`'da bu iki servisin kaydı yok.
   - Düzeltme: İki servise AppRole ver (`services.toml`), sırları kasadan okut. Ya da bunları §15'e kaldırma koşullu geçiş kaydı olarak yaz (TL).

9. [ANAYASA §1 (çelişkide anayasa düzeltilir), §7.2] `docs/ANAYASA.md:374-375` — "Her süreç kasanın verdiği **geçici** kullanıcıyla" yazıyor.
   - Kanıt: HEAD (`e194e39a`) §8 ve §15.28'i "sabit rol, parola döndürülür" diye güncelledi, §7.2'yi güncellemedi. Anayasa kendi içinde çelişiyor.
   - Kodda ve belgede de eski ifade sürüyor: `hisar_core/db.py:22` `dynamic_credentials` (ad artık yanlış, §4.2.1), `hisar_core/config.py:73`, `hisar_core/durable.py:182`, `modules/harness/adapters/checkpointer.py:7`, `apps/ops_api/commands/__init__.py:1`, `commands/limits.py:7`, `docs/08-dagitim.md:443`.
   - Düzeltme: §7.2'yi düzelt (TL onayı + ADR-091 ekine atıf). Adı ve yorumları dokunulduğu planda güncelle.

10. [ANAYASA §4.3 ve "Gözlem: ErrorLogBurst"] `infra/observability/alloy/config.alloy` (stage.json `level`) — Seviye etiketi yalnızca JSON log yazan servislerde çıkıyor.
    - Kanıt: OpenBao (`infra/openbao/bao.hcl:7`, `log_format` yok), Postgres, Redis, RustFS, ClickHouse ve voice-agent (`infra/voice-agent/agent/main.py:12`, loguru düz metin, f-string ileti) `level=unknown` alır. ErrorLogBurst bunların hatasını görmez.
    - Düzeltme: OpenBao'da `log_format = "json"`. Diğerleri için Alloy'da servis başına `stage.regex` ile seviye çıkar. voice-agent'ta loguru `serialize=True` (ya da stdlib JSON biçimleyici) kullan.

11. [ANAYASA §13 Altyapı ("Prometheus up + ServiceDown ile izlenir")] `infra/compose.gpu.yml:69` — GPU sunucusundaki Alloy'un healthcheck'i yok ve kazınmıyor.
    - Kanıt: `infra/observability/prometheus/gpu_targets.py:35-36` yalnızca 9400 ve 9100'ü yazıyor. `tests/test_compose_hardening.py:142` adı yalnızca "alloy" olduğu için muaf tutuyor; `:156` yalnızca uygulama sunucusundaki `alloy:12345`'i doğruluyor.
    - Sonuç: GPU loglarının gönderimi sessizce durabilir.
    - Düzeltme: GPU Alloy için 12345 hedefini `gpu_targets.py`'ye ekle. Testte GPU servislerini ayrı ad alanında denetle.

12. [ANAYASA §10 ("anayasa değişikliği ayrıca ADR ister")] `fe4aa8e8` (2026-11-21) — B6'ya yeni bir çekirdek katalog istisnası eklenmiş (`hisar_core/resource_access.py`, `docs/ANAYASA.md:143-144`).
    - Kanıt: Commit ADR'ye dokunmuyor. ADR-092 (`docs/adr/README.md:3895-3932`) ne bu istisnayı ne §15.30'u (`41d548a4`) anıyor. Son 30 günde anayasaya dokunan 45 commit'in 26'sı ADR'siz (bir kısmı yalnızca §2 tablo listesi).
    - Düzeltme: ADR-092 ekine B6 kaynak kademe sözlüğü kararını ve §15.30 geçişini gerekçe ve geri dönüş koşuluyla yaz.

13. [ANAYASA §7.14 ("yeni bağımlılık… güvenlik geçmişi"), §8 Güvenlik taraması] `.github/workflows/ci.yml` — pip-audit, npm audit, Trivy ve Semgrep CI'da yok.
    - Kanıt: Bunlar yalnızca `infra/Makefile:131` ve `infra/security/scan.sh` ile elle koşuyor. Son tarama 2026-10-25; o tarihten beri yeni bağımlılıklar (hvac, k8s-agent-sandbox güncellemeleri…) taranmadı. `scan.sh:17-20` pip-audit'i yalnızca `backend/uv.lock` üzerinde çalıştırıyor; voice-agent ve watermark kilitleri pip-audit'te yok (Trivy fs genel taramayla kısmen kapsıyor).
    - Düzeltme: CI'ya özetle sabit imajlarla `pip-audit` (üç kilit) ve `npm audit --omit=dev --audit-level=high` işi ekle. Trivy ve Semgrep'i haftalık zamanlanmış iş yap.

**Düşük**

14. [ANAYASA §10 TL onayı kanıtı] 2026-10-25 tarihli 7 TA commit'i (`13d0927d`, `a66bc597`, `5af62ad2`, `37091ab3`, `14b2190f`, `2c606759`, `77426fae`): onay satırı biçim dışı (`— plan TA onaylandı ("…")`).
    - Kanıt: `python3 .github/scripts/tl_approval.py d88cd20b^ HEAD` çıktısı "386 commit denetlendi, 7 sorunlu".
    - Düzeltme: Geçmiş değiştirilmez; TL'ye bilgi olarak sunulur. Commit öncesi yerel kanca önerilir.

15. [ANAYASA §13] `infra/observability/prometheus/rules/infrastructure.yml:12-18` — OpenBaoSealed büyük olasılıkla tetiklenmez.
    - Kanıt: Kilitli Vault / OpenBao metrik ucu 503 döner; `vault_core_unsealed==0` kazınmaz. Bu durumda yalnızca OpenBaoDown ve ServiceDown düşer. Bu alarmın promtool testi de yok.
    - Düzeltme: Kuralı `absent(vault_core_unsealed{job="openbao"}) or vault_core_unsealed == 0` biçimine getir ya da kaldır. Kilitleme tatbikatıyla doğrula (`infra/drill`).

16. [ANAYASA §13 (belge güncel)] `docs/08-dagitim.md:620-643` — alarm tablosunda 8 alarm eksik: TaskFailureRateHigh, TaskAutoWriteFailureRateHigh, TaskAutoBudgetExceeded, TaskFullAutonomyFailures, TaskFullAutonomyEnabled, ModelCatalogDrift, DanglingReferences, OperatorLoginFailure. Düzeltme: tabloyu tamamla.

17. [ANAYASA §8 (tablo gerçeği yazar)] `docs/ANAYASA.md` içinde eski satırlar:
    - `:474` Keycloak satırı "kurum başına realm ve belirteç geçişte" diyor; §15.29'a göre tamam ve eski yol kalktı.
    - `:476` `SecretBox` "geçişte" diyor; §15.28 kod kapandı, `LocalCrypto` yalnızca kasasız test ve CI'da (`hisar_core/crypto.py:93-97`), §15'te kaldırma koşulu yok.
    - `:482` dnspython 2.8, kilitte 2.9.0.
    - `:488` checkpoint-postgres 3.1.2, kilitte 3.1.3 (`backend/pyproject.toml:28`).
    - `:110-114` §2 süreç listesinde `litellm-admin` ve `watermark` yok.
    - `:832` §15.20 "on modül" diyor, modül sayısı 11.
    - Düzeltme: TL onaylı bir belge düzeltmesiyle güncelle.

18. [ANAYASA §4.2.1 (betik ve dosya adı İngilizce)] Türkçe adlar:
    - `infra/host/etkilenen.py` ve onu kullanan `update.sh`'in `--tam`, `--temiz` bayrakları.
    - `infra/scripts/hazir-sesler.py` (alt komutlar `uret`, `sec`).
    - `infra/scripts/jira-mcp-dene.py`. Bu bir deneme betiği; §10 "Kanıt için deneme" depo dışında olmalı der.
    - Düzeltme: Yeniden adlandır. Deneme betiğini kaldır ya da araca dönüştür.

19. [ANAYASA §13 (`make lint` yeşil); anayasa boşluğu] infra/ altındaki kendi Python kodumuz (bao_admin.py 769 satır, env_secrets.py, hisar_guard.py, drill, gpu, sandbox denetimleri, mcp-demo) CI ruff'ında yok.
    - Kanıt: `ruff check --config backend/pyproject.toml ../infra --exclude voice-agent` 20 hata veriyor (F401, B006, B904, E741, E501). §4 dosya boyutu (400) ve §4.3 log standardı da `backend/` ve `evals/` ile sınırlı; voice-agent, watermark ve infra betikleri kapsamsız.
    - Düzeltme: CI ve `make lint`'e `ruff check ../infra` ekle. Kapsamın genişletilmesi TL'ye anayasa boşluğu olarak sunulsun.

20. [CLAUDE.md ↔ ANAYASA §2] `CLAUDE.md` "Özet" bölümündeki modül listesinde evaluation, voice ve marketplace eksik. Düzeltme: TL onayıyla güncelle; `.claude` ve CLAUDE.md anayasa değişikliği gibi işlem görür.

ÖNERİLER (karar etkilemez)
- `backend/pyproject.toml`: doğrudan import edilen geçişli paketleri (`mcp`, `langchain-core`, `psycopg-pool`, `botocore`, `kubernetes-asyncio`) açık bağımlılık olarak yaz. Üst paket bağımlılığını değiştirirse sessiz kırılma olmaz; §8'deki "mcp 1.30" satırının dayanağı da açık olur. Satır 28'deki yorum yanlış yere düşmüş ("Agent Protocol tipleri…" checkpoint satırında). `description` alanı eski süreç listesini taşıyor.
- `infra/compose.yml:321` (mcp-demo) `python:3.12.15-slim@sha256:dddfd7…`; Dockerfile'lar aynı etikette `a6e34c…` kullanıyor. Tek özete indir.
- `hisar_core/crypto.py:93-97`: kasa yapılandırılmamışsa `LocalCrypto`'ya sessizce düşülüyor. Üretimde (`HISAR_ENV=prod`) kasa yoksa açılışta durmak §7.16'yı mekanizmaya bağlar (`make check-env` dışında; backend kapsamındaki denetmene bırakıldı).
- `infra/scripts/`, `evals/reports/2026-10-16-harness.md` izlenmeyen dosya: ya commit edilmeli ya da `.gitignore`'a alınmalı.
- Loki kuralları için CI'da en azından sözdizimi denetimi (`lokitool rules lint` ya da Loki imajıyla `-verify-config`).

Kaynaklar (OpenBaoSealed değerlendirmesi):
- [Monitoring Vault seal status (HashiCorp Discuss)](https://discuss.hashicorp.com/t/monitoring-vault-seal-status/46413)
- [Metric "vault_core_unsealed" shows 1 all the time (HashiCorp Discuss)](https://discuss.hashicorp.com/t/metric-vault-core-unsealed-shows-1-all-the-time/62442)
- [Vault /sys/metrics API](https://developer.hashicorp.com/vault/api-docs/v1.20.x/system/metrics)
- [Vault Validated Design: Monitoring and observability](https://developer.hashicorp.com/validated-designs/vault/administration-guide/monitoring-and-observability)

İlgili dosyalar: /Users/salihyakici/Documents/hisar/docs/ANAYASA.md, /Users/salihyakici/Documents/hisar/.github/workflows/ci.yml, /Users/salihyakici/Documents/hisar/infra/observability/prometheus/targets/app.yml, /Users/salihyakici/Documents/hisar/infra/observability/prometheus/rules/infrastructure.yml, /Users/salihyakici/Documents/hisar/infra/observability/loki/rules/fake/logs.yml, /Users/salihyakici/Documents/hisar/infra/observability/alloy/config.alloy, /Users/salihyakici/Documents/hisar/backend/tests/test_architecture.py, /Users/salihyakici/Documents/hisar/infra/gpu/voxcpm/Dockerfile, /Users/salihyakici/Documents/hisar/infra/compose.gpu.yml, /Users/salihyakici/Documents/hisar/infra/compose.yml, /Users/salihyakici/Documents/hisar/infra/openbao/services.toml, /Users/salihyakici/Documents/hisar/docs/08-dagitim.md, /Users/salihyakici/Documents/hisar/docs/adr/README.md, /Users/salihyakici/Documents/hisar/docs/20-donusum-plani.md
