# AS envanteri — eski rol ve skill dosyalarının satır satır dökümü

**Durum:** `docs/planlar/AS.md` (sürüm 5 @ `3a69dc09`) adım 1'in çıktısı, planın eki. Kaynak: 2026-11-23'teki
`.claude/agents/*.md` (9), `.claude/skills/*/SKILL.md` (6), `.claude/README.md`. Satır numaraları o günkü dosyalara
aittir (bu belge değişmez kayıttır; eski dosyalar adım 4–6'da silinir).

Her satır üç kaynağa karşı okundu: `docs/ANAYASA.md`, bugünkü kod (`backend/`, `frontend/`, `infra/`, `evals/`,
`.github/workflows/ci.yml`) ve hafıza dersleri (AS uygulama özeti). Karar sözlüğü:

- **taşınır → X**: içerik doğru, X'e (ajan dosyası ya da ortak skill) gider.
- **güncellenir → X**: içerik X'e gider ama bugünkü koda ya da anayasaya göre düzeltilerek; neden yazılı.
- **§ bağı → X**: kural anayasada; X'te kopyalanmaz, `§` atfıyla bağlanır.
- **silinir**: yanlış ya da eskimiş, neden yazılı; doğru bilgi başka satırda korunuyorsa orası gösterilir.

Hedef adlar: ajanlar `planner`, `auditor`, `platform-engineer`, `public-api-engineer`, `agent-engineer`,
`integrations-engineer`, `rag-engineer`, `voice-engineer`, `frontend-engineer`, `devops`, `security`,
`test-engineer`, `ai-quality`, `reviewer`; ortak skill'ler `team-workflow`, `multi-tenancy`, `backend-gates`,
`frontend-gates`, `review-format`.

## Bulunan eskimiş kalemler (özet)

| # | Dosya:satır | Eskimiş ifade | Bugünkü doğru |
|---|---|---|---|
| E1 | `frontend.md:76`, `portal-screen:3,45,51` | "Playwright MCP ile tarayıcıda aç" | Görsel doğrulama oturumun tarayıcı aracıyla ekran görüntüsü (CLAUDE.md › Arayüz geliştirme); Playwright yalnızca `frontend/e2e/` (TL isteyince) |
| E2 | `frontend.md:23–35` | Ekran tablosu (9 ekran; "Kullanıcılar … (admin)") | Ekranların tek kaynağı `docs/10-portal-tasarim.md` › Ekranlar (Panel, Sohbet, Ses, Operatör konsolu …); rol adıyla yetki yazımı §7.18'e aykırı |
| E3 | `frontend.md:57–62` | `queryKey: ['collections']`, `api.collections.list()` | Satır içi `queryKey` yasak (§4.2 kod standardı, `architecture.test.ts`); anahtar ve sorgu `api.ts`'te (`frontend/src/lib/tenant-limits/api.ts`) |
| E4 | `frontend.md:20–21` | assistant-ui `llms-full.txt` | `docs/vendor/`'da yok; var olanlar `README.md`, `shadcn-SKILL.md`, `shadcn-llms.txt`, `vercel-web-interface-guidelines.md` |
| E5 | `frontend.md:15` | "Radix/Base UI" | Bağımlılık `radix-ui` (Base UI yok, `frontend/package.json`) |
| E6 | nuqs dersi (hafıza) | eski planda URL durumu için `nuqs` önerisi | URL durumu TanStack Router arama parametresi (`portal-screen:31` doğru); yığın dışı kütüphane yok → `frontend-gates` sık hata |
| E7 | `.claude/README.md:13`, `rag-engineer.md:12` | "`hisar_core/documents` dahil, taşınana kadar" | Dizin yok; ayrıştırıcılar `backend/modules/knowledge/adapters/parsers/`; §11'den de silindi (AS adım 0) |
| E8 | `.claude/README.md:34` | skill adı `kurulum` | Skill adı `setup` (ve o da adım 6'da `devops`'a katılır) |
| E9 | `new-endpoint:39` | `actor.require_role(Role.OWNER, Role.ADMIN)` | Rol adıyla karar yasak (§7.18); `actor.require(Perm.WEBHOOKS_MANAGE)` (`backend/modules/harness/services/webhooks.py`) |
| E10 | `new-endpoint:19` | bağlama `dependencies.py` | Portal bileşimi `backend/apps/portal_api/wiring/<modül>.py` (§2 M6) |
| E11 | `new-endpoint:52–56` | `AppError("…", 409, …)` tek başına | Hata kataloğu (ADR-095): paylaşılan kod `AppError.shared(Shared.X)`, modüle özgü kod modülde; docs/03 hata tablosu + `frontend/src/lib/errors.ts` + `tests/test_error_codes.py` |
| E12 | `reviewer.md:17` | "`SET LOCAL app.tenant_id`" | `set_config('app.tenant_id', :t, true)` (`hisar_core.db.tenant_session`) |
| E13 | `reviewer.md:31` | `write_access`, `requires_approval` alanları | Kodda yok; araç kuralı `Verdict` (`backend/modules/connections/contract/rules.py`), izin `require(Perm)` |
| E14 | `reviewer.md:46` | `max_tool_calls` | Kısıt adı `agent_tool_calls_per_run` (`infra/limits.toml`) |
| E15 | `security.md:23–24`, `setup:135` | "Uygulama `hisar_app` rolüyle bağlanır" | §7.2: süreç kullanıcısı `hisar_svc_<süreç>`, modül rolleri `hisar_m_<modül>`; `hisar_app` girişsiz şablon (`backend/scripts/db_roles.py`) |
| E16 | `security.md:39` | `tests/db/conftest.py` TENANT_TABLES | `backend/tests/fixtures/db.py` `TENANT_TABLES` (`tests/db/conftest.py` yok) |
| E17 | `security.md:30` | "vLLM … kimlik doğrulaması yoktur" | `VLLM_API_KEY` zorunlu (`infra/compose.gpu.models.yml`); port kuralı aynı (§13 Altyapı) |
| E18 | `devops.md:55` | CI: "imaj derle → kayıt defteri" | `ci.yml`'de imaj derleme yok; işler: Kapı kaydı, Backend, Ayrı servisler, Güvenlik taraması, Ön yüz, Altyapı |
| E19 | `devops.md:69` | p95 gecikme > 10 s | `HighLatency`: sohbet dışı p95 > 1 s (`infra/observability/prometheus/rules/services.yml`) |
| E20 | `devops.md:73` | `mc mirror` (MinIO istemcisi) | MinIO §8 "kullanılmayacaklar"; `infra/backup/backup.sh` `rc mirror` |
| E21 | `devops.md:35`, `devops.md:46` | GPU'da "SADECE vLLM + node-exporter"; `start_period: 300s` | dcgm-exporter ve vLLM-Omni de çalışır (§8, `infra/compose.gpu.yml`); `start_period: 600s` (`infra/compose.gpu.models.yml`) |
| E22 | `setup:82` | paylar 0,70 + 0,04 + 0,04 + 0,13 = 0,91 | `infra/models.toml` payları 0,56 / 0,04 / 0,03 / 0,15 / 0,03 / 0,11 = 0,92; üst sınır `GPU_SHARE_MAX` (`backend/modules/inference/domain/providers.py`). Not: `docs/08-dagitim.md` "Toplam pay 0,91" de eskimiş (AS kapsamı dışı, açık kalan) |
| E23 | `setup:36–40` | profil tablosu | Varsayılanda `openbao`, `openbao-seal-init`, `mcp-egress` da var; `app`'te `runs-worker`, `webhook-worker`, `api-bridge`, `webhook-egress`, `litellm-admin`, `voice-*`, `watermark`, `secrets-*`, `sandbox-k8s`; ayrıca `ops` ve `build` profilleri (`infra/compose.yml`) |
| E24 | `setup:104` | "Sır dosyada değil ortamda" | §7.4: sırrın kaynağı kasa (OpenBao); ortam değişkeni yalnızca yerel test / CI ve üçüncü taraf bileşen |
| E25 | `setup:166–172`, `setup:153–157` | Redis ve nesne deposu kullanıcı tabloları | Redis'te `ops`, `rag`, `voiceagent` da var; nesne deposunda `sandbox-*`, `voice-*` politikaları (`infra/objectstore/`) |
| E26 | `chunking-strategy:21–26` | Docling / Unstructured / Tesseract | §8 belge ayrıştırma: pdfplumber, python-docx, openpyxl, python-pptx, Pillow; OCR yığında yok |
| E27 | `chunking-strategy:30–38` | `normalize_tr` örnek kodu | Gerçek kod `backend/modules/knowledge/domain/normalize.py::normalize` (mojibake düzeltmesi dahil) |
| E28 | `chunking-strategy:72–78` | Otomatik doğrulama listesi (1500 / 50 token, %80, %95) | Kodda böyle bir denetim yok; ölçüm ölçütü olarak kalır, "otomatik" denmez |
| E29 | `evaluation-set:15–22`, `:52` | `expected_chunks` biçimi, `scripts.evaluate` | Biçim `evals/assistants/hr-policy.yaml` (`expect`, `cite`, `refuse`, `kind`, `pass_threshold`); koşturma `make eval-*` ve `evals/search/run_eval.py` |
| E30 | `evaluation-set:60–61`, `ai-quality.md:30` | "PR'da set koşulur / PR'ı engeller" | CI değerlendirme koşmaz; ölçüm sunucuda güçlü modelle, TL uygulama sonunda koşar (hafıza dersi); eşik §13 RAG bitti tanımında |
| E31 | `evaluation-set:71` | "LLM-as-judge Faz 3'te eklenir" | evaluation modülü yargıcı `judge` rolüyle var (§2, H19) |
| E32 | `rag-engineer.md:25` | "vektör (top 50) + tam metin (top 50) → RRF → top 8" | Vektör + iki tam metin listesi (`turkish`, `simple`), liste boyu `per_list` ayarı, `top_k` `Limit.CONTEXT_CHUNKS` ile sınırlı (`backend/modules/knowledge/services/search_service.py`) |
| E33 | `multi-tenant-query:43–65` | SQLAlchemy ORM örnekleri (`select(Chunk)`, `Chunk.acl_groups == []`) | Kod `text()` SQL'i kullanır; süzgeç `backend/modules/knowledge/adapters/pg_vector_index.py` `_WHERE` |
| E34 | `ai-engineer.md:24` | "aşımda kesik cevap değil, hata" | `agent_tool_calls_per_run` aşımında çağrı reddedilir, model elindekiyle cevap verir (`infra/limits.toml` yorumu) |
| E35 | `auditor.md:56` | `uv run ruff check .` | CI ruff ayrıca `../evals ../infra` ve voice-agent / watermark'ı denetler; komutların tam metni yalnızca `backend-gates` |
| E36 | `devops.md:15`, `ai-quality.md:44`, `frontend.md:87`, `security.md:52` | `.claude/skills/<ad>/SKILL.md` "oku" atıfları | Ortak bilgi `skills:` önyüklemesiyle; role özgü skill ajana katılır (AS Skill bölümü) |

## `.claude/README.md` (34 satır)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Başlık; bağlayıcı kaynak anayasa; rol dosyası anayasayı tekrar etmez | güncellenir → `.claude/README.md` (adım 6) ve `team-workflow` | İlke doğru (§10 Kapsam); README kısa dizin açıklaması olarak kalır |
| 6–18 | 9 rollük tablo | güncellenir → `.claude/README.md` (14 ajan) ve `team-workflow` sahiplik matrisi | `backend`, `ai-engineer`, `frontend` adları kalkar (AS); satır 13 E7; satır 17 E2E bakımı `test-engineer`'a geçti (§11) |
| 20 | Kodu yazan kendi işini denetlemez | § bağı → `team-workflow` (§11 bağımsızlık) | §11 maddesi adıyla genişledi (planner, security, test-engineer) |
| 22–23 | Sıra (§10) | § bağı → `team-workflow` akış bölümü | Akış §10'da; ekip karşılığı `team-workflow`'da |
| 25–34 | 6 skill tablosu | güncellenir → `.claude/README.md` (5 ortak skill) | Role özgü altı skill ajanlara katılıp silinir (AS adım 6); satır 34 E8 |

## `.claude/agents/ai-engineer.md` (39 satır) — silinir (adım 4)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi, açıklama | güncellenir → `agent-engineer` ve `integrations-engineer` açıklamaları | Rol ikiye bölündü (AS hedef tablosu) |
| 6–8 | Başlık, önce §6 / §6.1 | taşınır → `agent-engineer` "Önce" satırı | §6.1 harness'ın bağlayıcı çerçevesi |
| 10–12 | harness sahipliği (`agent-service`, `runs-worker`) | taşınır → `team-workflow` matrisi, `agent-engineer` | §11 |
| 13 | connections sahipliği (`api-bridge`, portal uçları) | taşınır → `team-workflow`, `integrations-engineer` | §11; portal uçları `apps/portal_api/api/connections/` |
| 14 | sandbox kodu; altyapı devops, veto security | taşınır → `team-workflow`, `agent-engineer` | §11 |
| 15 | `catalog/` şablonları ve harness talimatları | güncellenir → `team-workflow` | Bölündü: kök şablonlar `platform-engineer`, `catalog/{harness,skills}` `agent-engineer`, `catalog/mcp` `integrations-engineer` (AS hedef tablosu) |
| 18–20 | Çerçeve önce (araç, ara katman, interrupt, alt asistan, `response_format`, checkpointer) | § bağı → `agent-engineer` (§6.1 Ç1–Ç2) + örnek kalemleri | Kural anayasada; ajan dosyası örnekle gösterir |
| 21 | Açık bağlam `RunContext` → `runtime.context` | § bağı → `agent-engineer` (Ç3) + örnek | AS asgari örnek kalemi |
| 22 | Tek giriş yolu | § bağı → `agent-engineer` (Ç4) | — |
| 23 | Müşteri anahtarı aşağıya; model rol adıyla | § bağı → `agent-engineer`, `integrations-engineer`; `backend-gates` sık hata | §7.5, §7.6 |
| 24 | Token / tur / araç tavanı `limits.toml`'dan; aşımda hata | güncellenir → `agent-engineer` | E34; genel kural §7.10 |
| 25 | Araç açıklaması ≥ 40 karakter; tarih / sayı `calculate`'e | taşınır → `integrations-engineer` (`DESCRIPTION_MIN = 40`, `backend/modules/connections/domain/api_tools.py`), `agent-engineer` (`calculate`) | Kodla aynı |
| 26 | Yazma araçları kapalı ve onaylı; yeni yazma yeteneği security + TL + ADR | § bağı → `agent-engineer` (onay = interrupt), `integrations-engineer` (araç kuralı); `security` veto | §7.8, §10 ADR listesi, §11 |
| 27 | Yan etkili araç idempotent, yeniden oynatma güvenli | taşınır → `agent-engineer`, `integrations-engineer` | §5 Idempotency |
| 29–32 | Sınır (arama, studio tabloları, set olmadan şablon, yetki modeli) | güncellenir → `agent-engineer` / `integrations-engineer` "Sahiplik ve sınır" | `backend` adı → `platform-engineer` |
| 34–36 | Devir | güncellenir → aynı yer | `frontend` → `frontend-engineer` |
| 38–39 | Oku (docs/07, 19, 03, 11) | taşınır → `agent-engineer`, `integrations-engineer` "Alan bilgisi" | Belgeler var |

## `.claude/agents/ai-quality.md` (44 satır) — yeniden yazılır (adım 3)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `ai-quality` | Açıklamadan E2E çıkar; `skills:` eklenir |
| 6 | "AI kalite, değerlendirme ve test mühendisi" | güncellenir → `ai-quality` | Test altyapısı `test-engineer`'da (§11) |
| 8 | Önce §9 | taşınır → `ai-quality` | — |
| 10–11 | `evals/`, yayın kapısı; E2E bakımı | güncellenir → `ai-quality` (evals), `test-engineer` (E2E) | §11 (AS adım 0) |
| 12 | Sözleşme testleri değişikliği yapanın | § bağı → `team-workflow` sözleşme testi ayrımı | §11 |
| 14–19 | Sorumluluklar (set, metrik, gerileme, judge, yayın kapısı) | taşınır → `ai-quality` | §11 veto |
| 21–23 | Kendi işini değerlendirmeme | § bağı → `team-workflow` (§11 bağımsızlık) | `ai-engineer` adı → `agent-engineer` |
| 26–27 | Doğru cevabı SME belirler | taşınır → `ai-quality` | §11 SME |
| 28–29 | Judge kalibrasyonu (50 örnek, < %85 ise istem düzeltilir) | taşınır → `ai-quality` | Doğru, kodda değiştirilmedi |
| 30 | Recall@8 %3 düşüş PR'ı engeller | güncellenir → `ai-quality` | E30; eşik §13 RAG bitti tanımında kalır |
| 31–32 | `must_not_contain` her sette | güncellenir → `ai-quality` | Bugünkü set biçimi `expect_not` / `refuse` (E29) |
| 34–36 | Sınır | taşınır → `ai-quality` | — |
| 38–41 | Devir | güncellenir → `ai-quality` | Ad güncellemesi |
| 43–44 | Oku (`evaluation-set` skill'i dahil) | güncellenir → `ai-quality` | E36; skill içeriği ajana katılır |

## `.claude/agents/auditor.md` (106 satır) — yeniden yazılır (adım 3)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–5 | Ön bilgi, araçlar (yazma aracı yok) | taşınır → `auditor`; `skills: [team-workflow, review-format]` | AS araç kısıtı |
| 7–10 | Görev | taşınır → `auditor` | §12 |
| 12–27 | Temel tutum (bağımsızlık, birincil kaynak, yama avcılığı, anayasa tek ölçüt, amaç sapması, gereksiz karmaşıklık, kısa ol) | § bağı → `auditor` (§1.1, §6, §12) | Kural anayasada; rol dosyası nasıl uygulanacağını söyler |
| 29–49 | Tasarım kapısı girdisi ve maddeler 0–9 | taşınır → `auditor` | Doğru (§10, §12); AS adım 3 ek maddesi: `tests/arch_rules.py`, taban izin listesi ya da kural kapsamı değişiyorsa anayasa değişikliği |
| 50–53 | Teslim kapısı girdisi, kayıt / plan diff şartı | taşınır → `auditor` | §10 |
| 54–59 | Teslim kapısı komutları | güncellenir → `auditor` atıf, tam metin `backend-gates` / `frontend-gates` | E35 |
| 60–69 | Teslim kapısı maddeleri | taşınır → `auditor` | AS adım 3: §15.32 taşıma satırı biçimi eklenir |
| 71–73 | Düzenli denetim | taşınır → `auditor` | §12 |
| 75–82 | Anayasa ve yığın değişikliği incelemesi | taşınır → `auditor` | §12 |
| 84–89 | Karar türleri | § bağı → `auditor` (§10) | — |
| 91–98 | Çıktı biçimi (`PLAN SÜRÜMÜ`, `KARAR`, bulgular) | taşınır → `auditor`; `team-workflow` kayıt kuralı | `tl_approval.py` bu satırları okur; `review-format` bulgu biçimiyle uyumlu |
| 101–106 | Yapmazsın | taşınır → `auditor` | §10 Kayıt: kaydı yönetici yazar (AS adım 0) |

## `.claude/agents/backend.md` (43 satır) — silinir (adım 4)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `platform-engineer` açıklaması | Ad kalkar |
| 6–8 | Önce anayasa | taşınır → `platform-engineer` | — |
| 10–16 | platform, inference, studio, conversations | güncellenir → `team-workflow`, `platform-engineer` | evaluation ve marketplace de eklenir (§11) |
| 17 | Alembic göçleri bütün modüller adına; `hisar_core` | güncellenir → `team-workflow` | Göçü yazan modül sahibi + göç başı kuralı (AS); `hisar_core` `platform-engineer` |
| 19–20 | Başka modül verisi sözleşmeyle | § bağı → `team-workflow` (§3 B1, B2) | — |
| 22–23 | Yığın listesi | § bağı → `backend-gates` (§8) | Kopya yerine atıf; DBOS ve pyright §8'de |
| 26–27 | `set_config` işlem başında, `SET` sızar | taşınır → `multi-tenancy` | Kodla aynı (`hisar_core/db.py`) |
| 28 | Modül başına UoW | taşınır → `platform-engineer` örneği, `backend-gates` (`PgTenantScope`) | §5, ADR-097 |
| 29–30 | `Idempotency-Key`; uzun iş kuyruğa, `job_id` | güncellenir → `backend-gates` (`hisar_core.http.IdempotencyKey`, 8–200), `platform-engineer` | AS `new-endpoint` güncelleme listesi |
| 31 | `AppError(code, status, message)`; ön yüz eşlemesi | güncellenir → `backend-gates` | E11 |
| 32 | Testler gerçek Postgres (testcontainers) | taşınır → `backend-gates`, `test-engineer` | §9 |
| 34–37 | Yapma (senkron sürücü, zaman aşımısız çağrı, router'da iş, B1, B6) | taşınır → `backend-gates` sık hatalar | §3, §4 |
| 39–40 | Skill'ler `new-endpoint`, `multi-tenant-query` | güncellenir → `platform-engineer` `skills:` | Önyükleme: `team-workflow`, `multi-tenancy`, `backend-gates` |
| 42–43 | Oku | taşınır → `platform-engineer` | — |

## `.claude/agents/devops.md` (84 satır) — yeniden yazılır (adım 5)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `devops` | Kapsam `.github/`, `tools/`, `infra/host/update.sh` ile genişler (§11) |
| 8 | Önce §7, §8 | taşınır → `devops` | — |
| 10–13 | Kapsam; sandbox kodu ai-engineer'ın | güncellenir → `team-workflow`, `devops` | `ai-engineer` → `agent-engineer`; `infra/{mcp-egress,webhook-egress,mcp-demo,voice-agent,watermark}` kodu modül sahiplerinde (AS) |
| 15 | `setup` skill atfı | güncellenir → `devops` | E36; `setup` içeriği ajana katılır |
| 17–18 | Elle `docker run` yok | § bağı → `devops` (§7.12) | — |
| 20–22 | Tek H200; `models.toml`; `make models` / `models-sync`; pay ≤ 0,92 | taşınır → `devops` | Kodla aynı (`GPU_SHARE_MAX`) |
| 24–31 | Ortamlar (Ollama / vLLM), fark yalnızca LiteLLM'de | taşınır → `devops` | — |
| 33–41 | GPU sunucusu kuralları | güncellenir → `devops` | Satır 35 E21; 36–41 `docs/08` ile aynı |
| 43–50 | vLLM konteyner listesi | güncellenir → `devops` | Satır 46 E21; ötekiler `infra/compose.gpu.models.yml` ile aynı |
| 52–56 | CI akışı | güncellenir → `devops`; komutlar `backend-gates` / `frontend-gates` | E18 |
| 58 | Göç dağıtımdan önce, geriye uyumlu | § bağı → `devops` (§7.9), `review-format` göç listesi | `update.sh` boşaltma adımı (ADR-096) |
| 60–69 | İzleme eşikleri | güncellenir → `devops` | E19; kaynak `infra/observability/prometheus/rules/` |
| 71–75 | Yedekleme | güncellenir → `devops` | E20; ağırlıklar yedeklenmez doğru |
| 77–81 | Yapma | taşınır → `devops` | Kubernetes: sandbox kümesi k3s istisnası notuyla (§8); tetikleyici `docs/09` |
| 83–84 | Oku | taşınır → `devops` | — |

## `.claude/agents/frontend.md` (90 satır) — silinir (adım 5)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `frontend-engineer` açıklaması | Ad kalkar |
| 8 | Önce §9, §13 | güncellenir → `frontend-engineer` | §4.1 de eklenir |
| 10–11 | Kapsam; Open WebUI yok | güncellenir → `team-workflow`, `frontend-engineer` | `frontend/e2e/` ve `frontend/src/test/` `test-engineer`'da (AS) |
| 13–15 | Yığın | güncellenir → `frontend-engineer` (§8 atfı) | E5 |
| 17–18 | Kabuk referansı `satnaing/shadcn-admin` | taşınır → `frontend-engineer` alan bilgisi | Tarihçe notu |
| 20–21 | AI dokümanları | güncellenir → `frontend-engineer` | E4 |
| 23–35 | Ekran tablosu | silinir | E2; ekranlar `docs/10` |
| 37–40 | API anahtarı bir kez gösterilir | taşınır → `frontend-engineer` (örnek `create-key-dialog.tsx`) | Kodla aynı |
| 41–42 | Yükleme asenkron, durum yoklanır | taşınır → `frontend-engineer` | `features/collections/status.ts` |
| 43–44 | Hata kodu → Türkçe mesaj tek yerde | taşınır → `frontend-gates` (`lib/errors.ts`) | — |
| 45–46 | Asistan formu, sürükle-bırak yok | taşınır → `frontend-engineer` | ADR-006 |
| 47 | Doğrulanmış / özel ayrımı rozetle | taşınır → `frontend-engineer` | — |
| 48–49 | Bilgi tabanı yeniden bağlama | taşınır → `frontend-engineer` | — |
| 50–51 | Boş durum yönlendirir | taşınır → `frontend-gates` (`EmptyState`), `frontend-engineer` | — |
| 55 | Sunucu durumu TanStack Query, yerel `useState`, Redux yok | taşınır → `frontend-gates` | §8 |
| 57–62 | Sorgu kod örneği | silinir | E3; doğru örnek `frontend-gates`'te |
| 64 | zod şeması Pydantic'le hizalı | taşınır → `frontend-engineer` | §4.1 |
| 66–67 | Türkçe arayüz, `tr-TR`, `label` | güncellenir → `frontend-gates` | Biçim yalnızca `lib/format.ts` (kod standardı); metin `t()` (§4.1.5) |
| 69–72 | Yapma | taşınır → `frontend-gates` sık hatalar | — |
| 74–78 | Görsel doğrulama | güncellenir → `frontend-engineer` | E1; dört durum §13 Ekran |
| 80 | Vercel kontrol listesi | taşınır → `frontend-engineer` | CLAUDE.md |
| 82–83 | Dosya düzeni §4.1; iki test | güncellenir → `frontend-gates` | `code-standard.test.ts` de denetler (§4.1) |
| 85–90 | Oku | güncellenir → `frontend-engineer` | `portal-screen` atfı E36 |

## `.claude/agents/rag-engineer.md` (47 satır) — yeniden yazılır (adım 4)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `rag-engineer` | `skills:` eklenir |
| 8 | Önce anayasa | taşınır → `rag-engineer` | — |
| 10–12 | knowledge, `rag-service`, `ingest-worker`; `hisar_core/documents/` | güncellenir → `team-workflow`, `rag-engineer` | E7 |
| 12–14 | Tek başına çalışma (B7) | § bağı → `rag-engineer` | §3 B7 |
| 16–19 | Alma hattı sırası | taşınır → `rag-engineer` | docs/06 |
| 20–21 | `heading_path` zorunlu; 400–800 token, 80–120 örtüşme; tablolar bölünmez; gömme girdisi | güncellenir → `rag-engineer` | `MAX_TOKENS = 800`, örtüşme üst sınırın 1/8'i en az 40 (`backend/modules/knowledge/domain/chunking.py`) |
| 23–26 | Arama hattı | güncellenir → `rag-engineer` | E32 |
| 27–28 | Zorunlu süzgeç; süzgeç portun sözleşmesi | taşınır → `multi-tenancy` (vektör aramasında süzgeç), `rag-engineer` | §8 VectorIndex |
| 31–32 | `VectorIndex` portu; Qdrant / Milvus ADR ile | taşınır → `rag-engineer` | §8 |
| 33–34 | Sürüm `is_active`; silme parça + nesne + indeks | taşınır → `rag-engineer` | — |
| 35 | Alma işi idempotent, tek işçide | güncellenir → `rag-engineer` | Kuyruk DBOS (§5 Kira satırı: kuyruktaki işlerde DBOS) |
| 36 | Haber olayla (`document.ready`, `document.deleted`) | güncellenir → `rag-engineer` | Kodda olay `CollectionDeleted` (`collection_archive.py`); `document.deleted` denetim kaydı adı |
| 37 | Değerlendirme seti olmadan "iyileştirdim" yok; Recall@8 | § bağı → `rag-engineer`, `ai-quality` (§13 RAG) | — |
| 39–41 | Türkçe notlar | taşınır → `rag-engineer` | `normalize.py` mojibake düzeltmesi |
| 43–44 | Yapma | taşınır → `rag-engineer` | — |
| 46–47 | Oku | taşınır → `rag-engineer` | — |

## `.claude/agents/reviewer.md` (74 satır) — yeniden yazılır (adım 3)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi (araçlar: hepsi) | güncellenir → `reviewer` | Yazma aracı olmadan (Read, Grep, Glob, Bash; AS araç kısıtı); `skills:` |
| 8–9 | Mimari denetmende, reviewer koda bakar | § bağı → `reviewer` (§11) | — |
| 11–12 | Öncelik; ilk üçte sorun varsa ret | taşınır → `review-format` (önem sırası, KRİTİK) | — |
| 14–20 | Çok kiracılık listesi | güncellenir → `multi-tenancy` kontrol listesi | E12 |
| 22–27 | Gizlilik listesi | taşınır → `review-format` (sessiz hata / gizlilik maddeleri) | §7.4, §7.7, §4.3.6 |
| 29–33 | Yetki listesi | güncellenir → `review-format`, `multi-tenancy` (ACL) | E13 |
| 35–40 | Veri modeli | taşınır → `review-format` göç listesi | §7.9, §13 Göç |
| 42–46 | Model kullanımı | güncellenir → `review-format` | E14; "takma ad" → rol (§7.5) |
| 48–52 | Test | taşınır → `review-format`, `backend-gates` | §9, §13 |
| 54–59 | Kod düzeyi doğruluk | taşınır → `review-format` (sessiz hata, tip tasarımı, eşzamanlılık) | §4.2 |
| 60 | Mimari şüphe → denetmene | taşınır → `reviewer`, `review-format` | §11 |
| 62–66 | Genel (iş mantığı serviste, kuyruk, hata biçimi) | taşınır → `review-format` FastAPI listesi | §4 |
| 68–70 | ADR gerektirenler | § bağı → `review-format` (§10 ADR listesi) | — |
| 72–74 | Ton | taşınır → `review-format` bulgu biçimi | — |

## `.claude/agents/security.md` (52 satır) — yeniden yazılır (adım 3)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `security` | Araçlar Read, Grep, Glob, Bash, Write, Edit (yazma talimatla güvenlik testleriyle sınırlı, AS); `skills:` |
| 8 | Önce §7, §11 | taşınır → `security` | — |
| 10–20 | Kapsam ve sorumluluk | taşınır → `security` | §11 |
| 23–24 | `hisar_app` rolü; `tenant_id`'siz SELECT sıfır satır | güncellenir → `security`, `multi-tenancy` | E15; test `backend/tests/db/test_rls.py` |
| 25 | Her kiracı tablosunda FORCE | taşınır → `multi-tenancy` | §7.2 |
| 26 | Yetkisiz erişim 404 | taşınır → `multi-tenancy` | §7.3 (kendi kiracısında izin yetersiz 403) |
| 27 | İçerik loglaması kapalı | § bağı → `security`, `review-format` | §7.7 |
| 28 | Langfuse / LiteLLM self-hosted | § bağı → `security` | §7.11 |
| 29 | Sır kodda / testte / örnekte yok | güncellenir → `security`, `backend-gates` | E24 (kasa) |
| 30 | vLLM portu dahili | güncellenir → `security`, `devops` | E17 |
| 32–37 | Veto alanı | § bağı → `security` (§11) | — |
| 39–40 | Yeni tablo otomatik korumayla; aşama başı tur yok | güncellenir → `security` | E16; tur kuralı hafıza dersiyle aynı |
| 42–44 | Sınır | taşınır → `security` | — |
| 46–49 | Modüler monolitte ek sorumluluk | taşınır → `security` | — |
| 51–52 | Oku (`multi-tenant-query` dahil) | güncellenir → `security` | E36; `skills: [multi-tenancy, …]` |

## `.claude/skills/chunking-strategy/SKILL.md` (93 satır) → `rag-engineer` (adım 6'da silinir)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | silinir | Skill kalkar; tetik metni `rag-engineer` açıklamasına |
| 8–11 | Parçalamanın önemi | taşınır → `rag-engineer` | — |
| 13–17 | Sıra | taşınır → `rag-engineer` | docs/06 |
| 19–26 | Ayrıştırma araç tablosu | güncellenir → `rag-engineer` | E26 |
| 28–41 | Türkçe normalizasyon kodu ve gerekçe | güncellenir → `rag-engineer` (çapalı örnek) | E27 |
| 43–54 | Yapı çıkarma, `heading_path` | taşınır → `rag-engineer` | — |
| 56–63 | Parçalama kuralları | güncellenir → `rag-engineer` | Boyut ve örtüşme kodla (`chunking.py`); gömme girdisi `" > ".join(heading_path) + "\n" + content` |
| 65–66 | Tablo bölünürse rakam karışır | taşınır → `rag-engineer` | `_table_pieces` başlık satırını tekrarlar |
| 68–78 | Doğrulama listesi | güncellenir → `rag-engineer` | E28; `failed` işaretleme doğru (`ingest.failed`) |
| 80–86 | Yeni doküman tipi | taşınır → `rag-engineer` | Değerlendirme seti `ai-quality` ile |
| 88–93 | Yapma | taşınır → `rag-engineer` | — |

## `.claude/skills/evaluation-set/SKILL.md` (75 satır) → `ai-quality` (adım 6'da silinir)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | silinir | Skill kalkar |
| 8–11 | Değişiklikte set koşulur | taşınır → `ai-quality`, `rag-engineer` | §13 RAG |
| 13–25 | Set yapısı | güncellenir → `ai-quality` | E29 |
| 27–36 | Boyut, SME | taşınır → `ai-quality` | Katalog şablonu en az 40 (docs/07) |
| 38–47 | Metrikler ve hedefler | taşınır → `ai-quality` | "Önerilen varsayılan" dili (hafıza: eşikler parametrik) |
| 49–56 | Koşturma komutu | güncellenir → `ai-quality` | E29 |
| 58–61 | CI entegrasyonu | güncellenir → `ai-quality` | E30 |
| 63–67 | Şablon yayın şartı | taşınır → `ai-quality` | §11 veto |
| 69–75 | LLM-as-judge ve kalibrasyon | güncellenir → `ai-quality` | E31; kalibrasyon kuralı doğru |

## `.claude/skills/multi-tenant-query/SKILL.md` (104 satır) → `multi-tenancy` (adım 2)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `multi-tenancy` ön bilgisi | Yeni ad (AS) |
| 8–9 | İki savunma hattı | taşınır → `multi-tenancy` | §7.1, §7.2 |
| 11–24 | RLS SQL'i, `true` ve `NULLIF` gerekçesi | taşınır → `multi-tenancy` (çapa: `backend/migrations/versions/0096_wait_phrases.py`) | Kodla aynı |
| 26–37 | `set_config(..., true)`, `SET LOCAL` parametre almaz, `LOCAL` olmadan sızar | taşınır → `multi-tenancy` (çapa: `hisar_core/db.py::tenant_session`) | Kodla aynı |
| 39–53 | Uygulama süzgeci | güncellenir → `multi-tenancy` | E33 |
| 55–70 | ACL; `user_groups` varsayılansız | güncellenir → `multi-tenancy` | E33; `SearchQuery.user_groups` varsayılansız (`backend/modules/knowledge/domain/search.py`) |
| 72–77 | Yeni tablo listesi | güncellenir → `multi-tenancy` | Eklenen: `GRANT … hisar_app`, `REVOKE … hisar_ro`, `TENANT_TABLES`, sahip modül §2, `docs/02` |
| 79–89 | Test kalıbı | güncellenir → `multi-tenancy` | Gerçek test `backend/tests/portal_api/api/test_webhooks_api.py::test_member_and_other_tenant_cannot_see` |
| 91–104 | Sık hatalar | taşınır → `multi-tenancy` | Satır 95 "`SET` yerine `SET LOCAL`" → `set_config(..., true)` |

## `.claude/skills/new-endpoint/SKILL.md` (75 satır) → `platform-engineer` (iç uç), `public-api-engineer` (dış uç); adım 6'da silinir

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | silinir | Skill kalkar; tetik metni ajan açıklamalarına |
| 8–9 | Bağlayıcı kurallar §3, §4, §13 | § bağı → `platform-engineer`, `public-api-engineer` | — |
| 13 | Önce kapı | § bağı → `team-workflow` | §10 |
| 14 | Modül belirleme, başka modül `contract` | taşınır → `platform-engineer` | §2, B1–B3 |
| 15 | Önce sözleşme docs/03 | taşınır → `platform-engineer`, `public-api-engineer` | §13 Uç nokta |
| 16 | Şemalar `api/schemas.py` | güncellenir → `platform-engineer` | Portal: `backend/apps/portal_api/api/<modül>/schemas.py`; çıkış tabanı `OutModel` |
| 17–18 | Servis + ince router | taşınır → `platform-engineer` | §4 |
| 19 | Bağlama `dependencies.py` | güncellenir → `platform-engineer` | E10 |
| 20 | Dört test | taşınır → `platform-engineer`, `review-format` FastAPI listesi | §13 |
| 21 | `npm run gen:api` + `errors.ts` | taşınır → `frontend-gates` (gen:api), `backend-gates` (hata kataloğu) | — |
| 23–33 | Router örneği | güncellenir → `platform-engineer` (çapa `backend/apps/portal_api/api/harness/webhooks.py`) | Doğru ama çıkış için `OutModel.of` (`backend/apps/portal_api/api/schemas.py`) ve `Page` gösterilir (AS) |
| 37–43 | Servis örneği | güncellenir → `platform-engineer` (çapa `backend/modules/harness/services/webhooks.py`) | E9 |
| 45 | 404 / 403 | taşınır → `multi-tenancy` | §7.3 |
| 46 | `Idempotency-Key` | güncellenir → `backend-gates` | `IdempotencyKey` 8–200 (`hisar_core/http.py`) |
| 47 | 3 saniyeden uzun iş kuyruğa, `job_id` | taşınır → `platform-engineer` | §13 Uç nokta |
| 48 | Durum değişikliği olayla | § bağı → `platform-engineer` (§3 B4) | — |
| 50–56 | Hata örneği | güncellenir → `backend-gates` | E11 |
| 58–65 | Test adları | taşınır → `platform-engineer` | Adlar `test_webhooks_api.py`'de aynen var |
| 67–75 | Kontrol listesi | taşınır → `review-format` FastAPI listesi, `platform-engineer` | — |

## `.claude/skills/portal-screen/SKILL.md` (101 satır) → `frontend-engineer` (adım 6'da silinir)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | güncellenir → `frontend-engineer` açıklaması | E1 ("Playwright doğrulaması") |
| 8–9 | Önce kapı | § bağı → `team-workflow` | §10 |
| 11–20 | Bağlam kaynakları tablosu | taşınır → `frontend-engineer` | Dosyalar var |
| 22–23 | `npx shadcn@latest docs`; web'e çıkma | güncellenir → `frontend-engineer` | Sürümsüz `npx` kilit dışı (§7.14); `docs/vendor/shadcn-llms.txt` ve `shadcn-SKILL.md` yeter |
| 27–28 | Önce shadcn; yeni bağımlılık son çare | güncellenir → `frontend-gates` sık hatalar | Yeni bağımlılık TL onayıyla (§6, §7.14); `npm pack` dersi |
| 30–32 | Sunucu durumu Query; URL durumu `validateSearch` + zod; yığın dışı kütüphane yok | taşınır → `frontend-engineer`, `frontend-gates` | E6 |
| 34 | Form react-hook-form + zod | güncellenir → `frontend-engineer` | `applyServerError` ve `useTenantLimits` ile (AS örnek kalemi) |
| 36–43 | Dört durum; boş durum | taşınır → `frontend-gates` (paylaşılan bileşenler), `frontend-engineer` | §4.1.3 |
| 45–61 | Tarayıcıda doğrulama | güncellenir → `frontend-engineer` | E1; ölçüler ve klavye §13 Ekran |
| 63–79 | Vercel kontrol listesi | taşınır → `frontend-engineer` | — |
| 81–93 | Projeye özel kurallar | taşınır → `frontend-engineer` (`frontend.md:37–51` ile birleşir) | — |
| 95–101 | Yapma | taşınır → `frontend-gates` sık hatalar | — |

## `.claude/skills/setup/SKILL.md` (245 satır) → `devops` (adım 6'da silinir)

| Satır | Konu | Karar | Gerekçe |
|---|---|---|---|
| 1–4 | Ön bilgi | silinir | Skill kalkar; tetik metni `devops` açıklamasına |
| 8–9 | Elle `docker run` yok | § bağı → `devops` (§7.12) | — |
| 11–27 | `infra/` dosya düzeni | güncellenir → `devops` | `openbao/`, `host/`, `security/`, `sandbox/`, `voice-agent/`, `watermark/` eklenir |
| 29–30 | İki compose dosyası aynı makinede çalışmaz | taşınır → `devops` | — |
| 32–48 | Profiller | güncellenir → `devops` | E23 |
| 50–66 | Yerel kurulum | taşınır → `devops` | Make hedefleri var (`init`, `up`, `migrate`, `tenant-approve`, `eval-setup`) |
| 68–76 | Sunucuya geçiş | taşınır → `devops` | — |
| 78–86 | Tek H200, paylar | güncellenir → `devops` | E22 |
| 88–90 | `hisar-` önekli adlar, `make models` | taşınır → `devops` | `infra/models.toml` |
| 92–94 | İkinci GPU | taşınır → `devops` | — |
| 96–117 | Ortam taşıma kuralları | güncellenir → `devops` | Satır 104 E24 |
| 119–128 | Kaldırma ve yedek | taşınır → `devops` | Make hedefleri var |
| 130–146 | Postgres rolleri | güncellenir → `devops`, `security` | E15; `hisar_vault`, `hisar_m_*`, `hisar_svc_*` (`make db-module-roles`) |
| 148–159 | Nesne deposu kullanıcıları | güncellenir → `devops` | E25 |
| 161–176 | Redis kullanıcıları | güncellenir → `devops` | E25 |
| 178–188 | DBOS kuyruğu | taşınır → `devops` | ADR-096 boşaltma (`make jobs-drain`) eklenir |
| 190–203 | Sandbox | taşınır → `devops` | Make hedefleri var |
| 205–218 | Yeni servis ekleme, tetikleyici | § bağı → `devops` (§13 Altyapı) + örnek | AS `devops` örnek kalemi |
| 220–245 | Sık sorunlar tablosu | taşınır → `devops` | — |

## Doğrulama

- 16 dosyanın her satır aralığı yukarıda bir karara bağlı; "silinir" kararlarının doğru içeriği başka satırda korunuyor
  (E2 → `docs/10`; E3 → `frontend-gates` örneği; skill ön bilgileri → ajan açıklamaları).
- Bu envanterdeki eskimiş kalemlerden AS kapsamı dışında kalan tek düzeltme `docs/08-dagitim.md`'deki pay toplamıdır
  (E22 notu); alan belgesi olduğu için ayrı plan ister.
