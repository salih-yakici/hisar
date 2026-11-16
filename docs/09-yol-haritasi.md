# Yol haritası

**Mimari tam kapsamlı kurulur** (ADR-012). Fazlar yetenek eklemeyi değil,
**kısıt gevşetmeyi** anlatır. Takvim yerine kilometre taşı.

## Aşama 0 — Temel (kod yazmadan önce)

| # | Kilometre taşı | Biterse |
|---|---|---|
| 0.1 | Compose yığını ayakta (postgres, redis, nesne deposu, litellm, langfuse) | `make up` sorunsuz |
| 0.2 | **Rol ayrımı ve RLS** (ADR-010) | `app` rolüyle tenant_id'siz SELECT sıfır satır |
| 0.3 | **Anahtar devri sözleşmesi** (ADR-009) | agent-service iskeleti anahtarı geçiriyor |
| 0.4 | Limits tablosu ve uygulama noktaları | Kısıt yapılandırmadan okunuyor |

İlk iki madde kod yazmadan çözülür. Sonradan düzeltmesi pahalı.

## Aşama 1 — Çalışan uçtan uca akış

| # | Kilometre taşı | Biterse |
|---|---|---|
| 1.1 | Kiracı, kullanıcı, anahtar yönetimi | İki kiracıyla sızıntı testi geçer — **✅ 2026-10-02** (iki security turu, koşullar kapandı) |
|  | ↳ *Kalıplar (ANAYASA §5):* Principal + doğrulayıcılar, kiracı oluşturma süreci (DB + Keycloak + LiteLLM), `Idempotency-Key` (`POST /api-keys`), repository | |
| 1.2 | Portal: kabuk, giriş/başvuru yönlendirmesi, anahtarlar, kullanıcılar, onboarding 1. adım | Uçtan uca: kayıt → onay → giriş → anahtar → davet, iki ekran boyutunda — **✅ 2026-10-03** (Playwright, gerçek yığın, 11 test; açık arayüz maddeleri aşağıda) |
| 1.2b | Gözlemlenebilirlik: yapılandırılmış log, Prometheus + Loki + Grafana, alarmlar (ADR-016) | Bir `request_id` ile isteğin logları tek sorguda; test alarmı e-postayla gelir; her alarm kuralı `promtool` testinden geçer; müşteri kullanıcısı Grafana'ya giremez — **✅ 2026-10-03** (alarmlar e-postayla geldi, 11 metrik kuralı promtool testli, müşteri Grafana'dan reddedildi; request_id araması panoda doğrulandı, uygulama logunun Loki'ye akışı 1.2c'de) |
| 1.2c | Konteynerleştirme: portal-api + portal imajları, compose `app` profili, ters proxy | `make up` ile portal konteynerde; E2E konteyner yığınına karşı yeşil; logları Loki'de — **✅ 2026-10-03** (E2E konteyner yığınında 11/11; request_id ile Loki'de bulundu; arka kanal çıkışı iç ağdan çalışıyor) |
| 1.3 | Doküman yükleme + alma hattı | Durum `ready` oluyor — **✅ 2026-10-03** (konteyner yığınında E2E 13/13: yükle → ready, taranmış PDF sebepli failed, yeni sürüm, silme; çapraz kiracı API + DB testleri) |
|  | ↳ *Kalıplar (ANAYASA §5):* doküman süreç yöneticisi + süpürücü, idempotent iş kimliği, ayrıştırıcı kayıt defteri | |
| 1.4 | Hibrit arama + yeniden sıralama; portalda "Arama dene" | Recall@8 ölçülebiliyor — **✅ 2026-10-03** (`make eval-search`: 43 soruda Recall@8 1,00, MRR 0,92; F5 köksüz liste turkish FTS'ten iyi, docs/06 › Ölçüm sonuçları. rag-service iç ağda; portal paneli 1440×900 / 390×844, dört durum, E2E 13/13. Yeniden sıralayıcı sunucuda — 1.9) |
|  | ↳ *Kalıplar (ANAYASA §5):* yeniden sıralayıcı stratejisi (yerelde `none`), servisler arası belirteç | |
| 1.5 | Ajan çalışma zamanı + yerleşik araçlar; portalda "Asistana sor" | Salt okunur ajan çalışıyor — **✅ 2026-10-03** (LangGraph döngüsü, 4 araç: search/list/get_document, calculate; harcama kiracının kısa ömürlü portal anahtarına (ADR-009); yerel 14B'de doğru ve kaynaklı cevap; E2E 13/13. compare/extract 1.6+, agent_calls_per_minute agent-service'te 1.9) |
|  | ↳ *Kalıplar (ANAYASA §5):* ajan durum grafiği, araç kutusu (şema + yürütme + kaynak numaralama), ön arama | |
| 1.6 | Katalog, çatallama, KB bağlama | Müşteri kendi asistanını kuruyor; onboarding üç adımı tamamlanabiliyor — **✅ 2026-10-04** (catalog/*.yaml üç önizleme şablonu; üç tıkla asistan, form düzenleme, kaydetmeden canlı test, koleksiyon yeniden bağlama; API'de `assistant:<slug>`, bağlı gruplu koleksiyonda da arar; onboarding 3. adımı; E2E 15/15) |
|  | ↳ *Kalıplar (ANAYASA §5):* şablon kopyalama (çatallama), taslak deneme (yalnızca portal anahtarı), bağlama = yetki | |
| 1.7 | Değerlendirme seti ve ölçüm | 40 senaryo, skor raporu — **✅ 2026-10-04** (İK politika şablonu: 40 senaryo, `make eval-assistant`; yerel 14B'de 37/40 — bilgi 24/24, hesap 6/8, uydurmama 5/6, kişisel durum 2/2; atıf onarımı değerlendirmeyle bulundu. Rozet verilmedi: 1.9'da sunucu modeliyle yeniden) |
|  | ↳ *Açık:* hesap sorularında `calculate` 1/8 kullanıldı (model kafadan hesaplıyor; c04 yanlış); c01'de deneme süresi uydurması; genel-doküman ve sözleşme şablonlarının setleri | |
| ~~1.8~~ | ~~Open WebUI demo instance~~ | **İptal** (karar 2026-10-06): kurulmayacak. Gösterim ve kullanım portal sohbeti, playground ve gömülü pencereyle (ADR-008, ADR-020) |
| 1.9 | Sunucuya dağıtım, izleme açık | Üretimde, 3 pilot kiracı — **başladı** (2026-10-05: tek H200 + ayrı uygulama sunucusu). Modeller ADR-026 (`compose.gpu.yml` hazır, ağırlıklar elle); sıra: kurulum → ölçüm (bellek, İK seti, arama, koruma) → kod tamamlama (yeniden sıralayıcı, koruyucu, takım model listesi, `hisar-` adları) → 1.9 güvenlik maddeleri. OCR bu aşamada yok |
| 1.10 | Portal yeniden tasarım + LiteLLM entegrasyonları (ADR-018) | Tasarım şablonuna göre yeni DNA; karşılama paneli (kullanım, hızlı erişim, servis durumu); Analitik ekranı; asistan düzenleme adım adım (stepper) |
|  | ↳ ✅ 1.10.1 tema/DNA/kabuk (2026-10-04) · ✅ 1.10.2 panel + analitik (2026-10-04) · ✅ 1.10.3 görsel kart ızgaraları (2026-10-04) · ✅ 1.10.4 adım adım asistan formu + skill'ler (2026-10-04) · ✅ 1.10.5 playground (2026-10-04) · ✅ 1.10.6 KVKK koruma kuralları (2026-10-04, ADR-019) · ✅ 1.10.7 gömme: iframe / SDK (2026-10-04, ADR-020) · ✅ 1.10.8 MCP marketplace + bağlantılar (2026-10-04, ADR-021) · ✅ 1.10.9 landing page (2026-10-05) · ✅ 1.10a Kullanım analitiği (1.10.2) · 1.10b Bütçe ve limitler · ✅ 1.10c Güvenlik filtreleri (KVKK, 1.10.6) · ✅ 1.10d MCP bağlantıları (1.10.8) | |

| 1.11 | Asistan değerlendirmesi: müşterinin altın seti (ADR-024) | ✅ 1.11.1 set yönetimi + Excel/CSV · ✅ 1.11.2 arka planda koşu (yargıç + kesin kontroller, kurtarma) · ✅ 1.11.3 rapor ve önceki koşuyla karşılaştırma (2026-10-05) · ✅ 1.11.4 dokümandan soru önerisi (2026-10-05) |
| 1.12 | Anlamsal koruma katmanı (ADR-025 taslağı) | ✅ 1.12.1 Türkçe ölçüm seti + kelime/genel model tabanı (2026-10-05) · ✅ 1.12.2 TCKN/IBAN sağlaması (2026-10-05) · 1.12.3 koruma modeli seçimi (GPU ile, 1.9; Qwen3Guard 0.6B/4B yerelde ölçüldü: 4B anlamsal kategorilerde tam, Türkçe küfürde zayıf; elle sözlük yok, GPU'da 4B/8B ölçülecek) · 1.12.4 LiteLLM koruyucusu + eylem politikası + işaret kaydı |

Bu aşama bittiğinde platform **tam**; sadece vanaları kısık.

### Açık arayüz maddeleri

| Madde | Ne | Hedef |
|---|---|---|
| ~~Keycloak teması~~ | Giriş, kayıt, e-posta sayfaları portal görünümünde (renk, Open Sans, köşe, koyu tema) | **✅ 2026-10-05** (ADR-027) |
| Anahtar "son kullanım" | docs/10 tabloda ister; LiteLLM `/key/list` bunu vermiyor, portal-api'de alan yok. Kaynak: LiteLLM harcama kayıtları (`/spend/logs`) veya Langfuse | 1.7 (kullanım ekranıyla) |
| Kullanıcı "son giriş" | docs/10 tabloda ister; `users` tablosunda alan yok. Kaynak: oturum açılışında `users.last_login_at` (göç) veya Keycloak olayları | 1.9'dan önce |
| Onboarding tamamlama oranı | docs/10 "tamamlama oranı takip edilir" der; ölçüm yok. İlerleme veriden türetildiği için oran da sunucuda hesaplanabilir (anahtarı/koleksiyonu/asistanı olan etkin kiracı oranı) — istemci izleme kodu gerekmez | 1.7 (kullanım raporu) |
| ~~Aylık bütçe~~ | **✅ 2026-10-06** kurum düzeyinde: takvim ayı (`1mo`), konsoldan; anahtar bütçesi toplam kalır (ADR-030) | |
| ~~Kısıt geçersiz kılmayı kaldırma~~ | `make limit-reset t= k= r=` — satırı siler, varsayılanı izler, audit_log | **✅ 1.3.0** |
| ~~Prettier genişliği~~ | `printWidth` 120 (yazılan kodla aynı), tek seferlik biçimleme; üretilen dosyalar `.prettierignore`'da; `npm run format:check` | **✅ 1.2** |

### Açık güvenlik maddeleri — hedef aşamaya bağlı

1.1'in iki security incelemesinden kalan, bilinçli ertelenen maddeler. Aşama
"bitti" sayılmadan önce kendi satırı kapanır.

| Madde | Ne | Hedef |
|---|---|---|
| 2. tur Y7 | ~~Oturum çerezlerine `__Host-` öneki (alt alan adından çerez enjeksiyonu)~~ **✅ 2026-10-24 (TB5.3)** — portal ve ops oturum / giriş çerezleri Secure'da `__Host-` önekli, Path=/, Domain yok; geçişte herkes bir kez yeniden giriş yapar | — |
| ~~2. tur Y5~~ | `invites_per_day`, `users_per_tenant` kısıtları; `user_in_other_tenant` sızıntısının docs/03'te kabulü | **✅ 1.2.5b** — Keycloak'tan önce denetlenir, canlı doğrulandı (hesap/e-posta oluşmadı) |
| 2. tur Y11 | ~~`user.updated` eski rolü, `user.*`/`api_key.*` yapanın `user_id`'si, backchannel iptal kaydı; `idempotency_keys` süpürücü~~ **✅ 2026-10-24 (TB5.7)** — `detail.from_role`, `audit_log.user_id` işlemi yapan, arka kanal iptali kurumun kaydında `auth.logout` (`via: backchannel`); süpürücü 1.3 | — |
| 1. tur Ö2 | ~~`ensure_org` var olan organizasyonu körce benimsiyor~~ **✅ 2026-10-24 (TB5.4)** — organizasyon `hisar_tenant_id` özniteliğiyle açılır, kimliği hemen kayda yazılır; aynı kısa adlı başka organizasyon `identity_conflict`. Kalıcı kurum silme yolu henüz yok; geldiğinde organizasyonu da siler | Kiracı silme |
| 1. tur Ö4 | ~~`hisar_app`'in `tenants` üzerinde tam UPDATE/DELETE yetkisi~~ **✅ 2026-10-06** (göç 0016: sütun yetkisi, DELETE yok, geçiş tetikleyicisi; docs/02) | 1.9 |
| 1. tur Ö6 | ~~Ters proxy arkasında `client_ip`~~ **✅** güvenilen vekil 1.2c'de; **2026-10-06**: IPv6 /64 kovası, giriş ve geri dönüş ayrı kova (portal, konsol, kayıt) | 1.9 |
| 1. tur Ö10 | ~~SMTP STARTTLS + kimlik doğrulama~~ **✅ 2026-10-06** — tek SMTP yapılandırması (`SMTP_STARTTLS`/`SMTP_SSL`/`SMTP_AUTH`/`SMTP_USER`/`SMTP_PASSWORD`): portal/konsol e-postası (sertifika doğrulanır), iki Keycloak realm'i (`make kc-smtp`), Alertmanager; sunucuda TLS yoksa `make up` durur | 1.9 |
| 1. tur Ö11 | ~~Kayıtta `passwordBlacklist`~~ **✅ 2026-10-06** — iki realm'de yaygın parola kara listesi (SecLists Pwdb top 100K'nın 12+ karakterlileri + Türkçe kalıplar, 1.762 satır; `make kc-password-policy`); hız sınırları, e-posta doğrulama ve operatör onayı zaten var. PoW (ALTCHA) karar gereği sonraya | 1.9 |
| 1. tur Ö13, 2. tur Y14 | ~~İmaj sürümlerini sabitle~~ **✅ 2026-10-05** (ad:sürüm@sha256, test korur; MinIO kendi imajımız, ADR-028); "özet Bearer olarak reddedilir" canlı testi | 1.9 |
| 1. tur Ö14 | ~~Erişim loglarında `code=` maskeleme~~ **✅ 2026-10-06** (Alloy: `code/state/t=` + `hes_` belirteci; `tests/test_log_masking.py` kuralları gerçek log satırlarıyla dener) | 1.9 |
| 2. tur Y3 | ~~`hisar-users` FGAP daraltması + alarm~~ **Kabul edilen risk, 2026-10-06** — FGAP v2 denendi: kullanıcı oluşturma realm rolü ister, rol varken FGAP danışılmaz (ADR-015 eki). Telafi: operatörler ayrı realm, parola sıfırlama/impersonation kritik alarm, güncelleme patlaması alarmı | 1.9 |
| 2. tur Y12 | ~~Kiracı bütçesi: LiteLLM takım `max_budget` / `tpm` / `rpm`~~ **✅ 2026-10-06** — aylık bütçe kurum fiyatıyla (ADR-030, konsol); `team_tpm` / `team_rpm` kısıtları takıma yazılır (onay, `make limit-set`, `make limits-sync`) | 1.9 (pilot) |
| 2. tur Y13 | ~~Üretimde `/docs` ve `/openapi.json` kapalı~~ **✅ 2026-10-06** (konteynerde `EXPOSE_API_DOCS=false` → 404, proxy 403; canlı doğrulandı, test korur) | 1.9 |
| ~~Z11 / Y9~~ | Keycloak yönetim olayları alarmı (docs/08) | **✅ 1.2b** — `KeycloakAdminEventOutsideFlow`, canlı doğrulandı (istemci/rol/rol atama/parola sıfırlama) |
| 3. tur Y2 | ~~Operatör hesabı müşteri realm'inde (kayıt açık, MFA yok); `manage-users` ile `platform-operator` atanabilir~~ **✅ 2026-10-06** — `hisar-ops` realm'i (kayıt kapalı, parola + OTP zorunlu, `amr` denetimi), müşteri realm'inde rol yok, operatör konsolu (ADR-029). WebAuthn sonra | 1.9 (Y3 ile) |
| 3. tur Y3 | ~~`KeycloakAdminEventOutsideFlow` boşlukları~~ **✅ 2026-10-06** — GROUP_MEMBERSHIP, CLIENT_INITIAL_ACCESS_MODEL, USER_LOGIN_FAILURE, impersonation eklendi; istisnalar realm'e bağlı (master realm'den her işlem `KeycloakMasterAdminActivity`); USER UPDATE için oran alarmı (`KeycloakUserUpdateBurst`); events/config değişikliği REALM türünde zaten alarm. Gerçek olaylar üzerinde sorgulandı | 1.9 |
| 3. tur Y4 | İzleme API'leri kimliksiz ve uygulama konteynerlerine açık (Alertmanager silence, Loki delete/push/query, Prometheus lifecycle) → ayrı `monitoring` ağı, lifecycle kapalı, Alertmanager küme portu kapalı, Loki önünde kimlik doğrulayan vekil, GPU Alloy için basic auth/mTLS | ✅ Ağ ayrımı + lifecycle kapalı (1.10.8, ADR-021): Loki/Alertmanager/Grafana/Alloy yalnızca `monitoring`; uygulamalar yalnızca `metrics` (Prometheus kazısı); LiteLLM ikisinde de değil. Kalan (Loki vekili, GPU Alloy kimliği) 1.9 |
| 3. tur Y5 | ~~Alloy fiilen root: Docker/containerd soketi, `/var/lib/docker` (konteyner sırları okunabilir)~~ **✅ 2026-10-06** — salt okuma `docker-api` vekili (nginx + njs beyaz liste: Env/Cmd yok), `/var/lib/docker` ve containerd soketi yok, cAdvisor ham cgroup + ad eşlemesi, Alloy 473 + `cap_drop: ALL`; GPU sunucusunda da (ADR-016) | 1.9 |
| 3. tur Ö5 | ~~LiteLLM her kimliksiz isteği `ERROR` yazar → `ErrorLogBurst` yorgunluğu~~ **✅ 2026-10-06** — Alloy kimlik hatalarını `warn`'a indirir; kimliksiz trafik için `LiteLLMAuthFailureSpike` (5 dk'da 100+). Bu sürüm traceback yazmıyor | 1.9 |
| 3. tur Ö6 | ~~Keycloak `LOGIN_ERROR user_not_found` olayı kullanıcının yazdığını (bazen parola) `username` olarak kaydeder~~ **✅ 2026-10-06** — 26.4.7 artık yazmıyor (işaretli denemeyle log, Loki ve `event_entity`'de doğrulandı; HMAC gereksiz); sürüm geri getirirse Alloy maskeler (test); silme talebi tablosu docs/02, `make log-forget`. **Kalan:** aydınlatma metni/VERBİS'e log işleme (hukuk) | 1.9 (KVKK) |
| 3. tur Ö9 | ~~Konteyner sertleştirme: `cap_drop: [ALL]`, `no-new-privileges`, `read_only` + tmpfs (app profili); sunucuda `GF_SECURITY_COOKIE_SECURE=true`~~ **✅ 2026-10-06** (6 servis; 31 E2E + canlı testler sertleştirilmiş konteynerlerde geçti; sunucuda güvensiz çerez `make up`'ı durdurur) | 1.9 |
| 3. tur Ö10 | ~~LiteLLM istemcileri traefik IP'si olarak görüyor; Alertmanager SMTP TLS'siz~~ **✅ 2026-10-06** — LiteLLM `use_x_forwarded_for`, Alertmanager TLS + kimlik doğrulama (parola dosyadan), sunucuda zorunlu. Yerelde alarm e-postası Y4'ten beri gitmiyordu (Mailpit ağı) — düzeltildi. `OLLAMA_DEBUG` yalnızca yerel ana makine (sunucuda Ollama yok); Open WebUI kurulmadı | 1.9 |
| ADR-036 saklama | Paylaşılan geri bildirim içeriği (maskeli soru + cevap) için ayrı süre sınırı yok; konuşma durdukça saklanır (bilinçli karar, 2026-10-09). Gerekirse `FEEDBACK_RETENTION_DAYS` + ingest-worker süpürücüsü | KVKK saklama politikası netleşince |

## Aşama 2 — Kısıt gevşetme

Her gevşetme bir metrik ölçümüne dayanır (`docs/11-kisitlar.md`).

| # | Gevşetme | Ön koşul |
|---|---|---|
| ~~2.1~~ | ~~Kiracı sayısı 3 → 10~~ **Sınır kaldırıldı (karar 2026-10-06)**; GPU koruması kurum başına `team_tpm` / `team_rpm` ve aylık bütçeyle | Kapasite ölçümü 1.9'da yine yapılır; gerekirse `active_tenants` > 0 |
| 2.2 | Parça sınırı 200K → 500K | pgvector p95 arama < 200 ms |
| 2.3 | Eşzamanlı indeksleme 1 → 2 | İkinci GPU, veya gece penceresi |
| 2.4 | Ajan eşzamanlılığı 3 → 10 | KV cache doluluk < %80 |
| 2.5 | `http` araç kaynağı açılır | Araç tanımlama formu + test akışı hazır |

## Aşama 3 — Yetki genişletme

Teknik yetenek zaten var; açılan şey **izin**.

| # | Açılan | Ön koşul |
|---|---|---|
| 3.1 | `mcp` araç kaynağı + saha konnektörü | Konnektör imzalama hattı |
| 3.2 | Yazma yetkili araçlar (taslak modu) | Onay akışı çalışıyor — **MCP için yapıldı (ADR-040, 2026-10-09)**: öner → kullanıcı onayı → çalıştır, yalnızca portal sohbeti |
| 3.3 | Onaylı uygulama | Geri alma mekanizması + denetim kaydı |
| 3.4 | Sınırlı otonomi | Müşteri bazında, kanıt biriktikten sonra |

ADR-007'deki otonomi kademeleri burada uygulanır. Her adım müşteri bazında.

## Bileşen tetikleyicileri

| Bileşen | Ne zaman |
|---|---|
| Keycloak | **1.1** — portal girişiyle birlikte (ADR-013) |
| Prometheus + Loki + Grafana + alarmlar | **1.2b** — öne çekildi (ADR-016); GPU/vLLM toplayıcıları sunucuda 1.9 |
| Reranker | 1.4 (tek GPU'da pay 0,06) |
| OCR (taranmış PDF) | **Pas geçildi** (karar 2026-10-05, GPU kurulumu bu aşamada OCR'sız). Eski not: Aday PaddleOCR-VL (vLLM), CPU yedeği Tesseract `tur`; karar Türkçe taranmış belge setinde ölçülerek (ADR-017 eki). Üretim öncesi `compose.gpu.yml` + model ağırlık yolu + LiteLLM/ingest yapılandırması hazırlanır |
| Ayrı `medium` model | İkinci GPU |
| OPA / politika motoru | 3.2 (ilk yazma yetkili araç) |
| Temporal | Ajan görevleri dakikalardan saatlere çıkınca |
| Vault | Müşteri sayısı 10'u aşınca |
| Kubernetes | İkinci uygulama sunucusu |
| Qdrant | Vektör > 5M VEYA p95 arama > 200 ms |
| Karar modeli (decision model) | Türkçe değerlendirme setinde güçlü modele yakın isabet + kalibrasyon ve GPU payı (ya da ayrı küçük GPU) hazır; ayrıntı aşağıda |

**Langfuse istisna:** ajan katmanı birinci günden olduğu için 0.1'de kurulur.
İz kaydı ve değerlendirme veri setleri olmadan ajan hata ayıklaması yapılamaz.

## Araştırma — karar modelleri (TL, 2026-11-16: "ilerde deneyeceğiz")

Seçenek arasından seçen, metin üretmeyen ve her cevaba olasılık veren küçük modeller (~100 ms, kalibre güven).
Kaynak: Decision Index 0.4.1 (Hugging Face, 301 model; puanın %60'ı gizli testler, %40'ı yeni alanlar).

- **Kullanım alanları:** harness önünde yönlendirici (asistan / skill / araç; güven düşükse büyük model devralır), MCP araç
  ön seçimi, koruma katmanı (talimat saldırısı, konu dışı, kişisel veri), RAG kararları (arama gerekli mi, parça
  ilgili mi, cevap dayanaklı mı), seste hızlı kararlar (aktarma, akış), ucuz kalite kontrolü, müşteriye "Karar API'si"
  (talep / e-posta / belge sınıflandırma; IT triage ilk örnek).
- **Kısa liste:** `vllm-sr/d3` ailesi (Apache-2.0; vLLM Semantic Router; 0,6B–27B aynı API; d3-ultra 27B 70,2,
  d3-flash 9B, d3-mini 4B) · `baselabs/elephant-1` (MIT, 9B, 60,3; kalibrasyon hedefli eğitim, "bilmiyorum"
  seçeneği). Yedek: `apertixai/cerno-4b-v1.2`, `perplexity-ai/pplx-decider-flash-v1.2` (Apache-2.0).
  Elenen: StartLux (CC-BY-NC), GLiDE (Fastino Community lisansı, hukuk incelemesi gerekir), KnowLine (SGLang).
- **Açık sorular:** Türkçe (hiçbiri iddia etmiyor; Qwen 3.5 tabanlı) — kendi Türkçe setimizle ölçülür · sunum standart
  sohbet API'si değil (`/v1/systemone`, `trust_remote_code`): büyük olasılıkla ayrı ince karar servisi (port arkasında,
  model rolü `decision`; teknoloji seçimi TL) · uzak kod: sürüm sabitlenir, kod incelenir · bellek: 4B tepe 15–22 GiB,
  9B 27–29 GiB (kartlar) — tek H200'de strong payından keser ya da ayrı küçük GPU.
- **Deneme sırası:** Türkçe değerlendirme seti (yönlendirme, araç seçimi, talep sınıflandırma + kapsam dışı) → bugünkü
  güçlü modelle ölçüm → d3-mini / elephant-1 aynı setle (isabet, kalibrasyon, gecikme) → fark yeterliyse harness'ta
  önde yönlendirici.

## İlke

Bileşen tetikleyicisi oluşmadan eklenmez. Kısıt metrik ölçülmeden gevşetilmez.
Mimari ise baştan tam olur — sonradan vana açmak kolay, sonradan mimari eklemek
yeniden yazmadır.
