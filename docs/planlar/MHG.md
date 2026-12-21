# MHG — Mimari haritayı main'deki duruma getirmek (yalnız belge)

**Durum: sürüm 1 (2026-12-21), TL onaylı ("Uygun güncelle"); tasarım kapısı bekliyor.** Dal `claude/mhg` (main `b5a28194`).

## Sayfa 1 — TL için

- **TL isteği (2026-12-21, aynen):** "Tamam daha fazla kod yazmayalım. Mimari haritayı güncelle"
- **Amaç:** `docs/mimari-harita.md` ve etkileşimli harita (aynı adres) main'deki sistemi doğru anlatsın. Bugün Koruma ve Sunum modülleri, iki servisi, web araması, genel sohbet yetenekleri, plan ayarı, düşünme seviyesi ve `/v1/completions` kapanışı haritada yok; "10 iş modülü" yazıyor, gerçekte 12.
- **Kabul 1:** haritanın her bölümü (süreçler, modüller ve tablo sahipliği, modül bağları ve olaylar, portal yüzeyi, dış erişim, değişmezler, güvenlik, Son eklenenler) main HEAD'deki kod, ADR'ler ve alan belgeleriyle tutarlı.
- **Kabul 2:** modül tablosu anayasanın modül tablosuyla birebir (her modül, her tablo, "bağımsız" sütunu); süreç tablosu kurulum dosyasının uygulama servisleriyle, dış erişim giriş kapısının kurallarıyla birebir.
- **Kabul 3:** etkileşimli harita belgeyle eşit (aynı bölümler, aynı satırlar); sürüm numarası kayda yazılır.
- **Riskli alanlar:** yok (kod, şema, dış API, veri değişmez; yalnız açıklayıcı belge).
- **Kapsam dışı:** main'de olmayan işler (GSA, ATA, KPA, KPE: kendi dallarında ya da birleşince) · anayasa, ADR, alan belgeleri · kod.
- **K1 — "Son eklenenler"e hangi işler girsin?** Öneri: yalnız mimariye dokunanlar (yeni süreç, modül, tablo, olay, dış uç, ağ / güvenlik katmanı, ana akış); süreç, CI, test, ölçüm ve küçük ön yüz işleri girmez (aday listesi teknik ekte). Alternatif: GS Faz 2'den beri main'e giren her iş (≈45 satır).
- **K2 — Modül bağları çiziminde kaç ok?** Öneri: koddan ölçülen bütün sözleşme bağları (≈45 ok) hem çizimde hem ilişki listesinde; birebir doğrulanır. Alternatif: çizimde ana bağlar, tam liste yalnız ilişki listesinde.
- **K3 — KPA ile çakışma sırası?** KPA dalı haritanın üç satırını değiştiriyor (sohbet modülü, Sohbet ekranı, Son eklenenler başı). Öneri: KPA önce birleşir, MHG main'e yetiştirilir ve KPA satırlarını aynen korur. Alternatif: MHG önce, KPA yetiştirmede çözer.
- **TL kararları (2026-12-21, "Uygun güncelle" — yönetici önerileriyle):** K1 öneri (yalnız mimariye dokunan işler). K2 **alternatif** (çizimde ana bağlar; ölçülen bütün sözleşme bağları ve olaylar ilişki listesinde — 45 oklu çizim okunmaz, tam liste yine birebir doğrulanır). K3 öneri (KPA önce, MHG yetiştirmede KPA satırlarını aynen korur). Ek kapsam: belge ve etkileşimli haritanın başına ölçeklenme planı artifact'ine bağlantı (https://claude.ai/artifact/94JuNP2LL7mASPdzgy538v), ölçeklenme planı artifact'inin başına mimari haritaya geri bağlantı (yalnız bağlantı satırı; plan içeriği güncellenmez).
- **Adım → sahip:** 1 ölçüm, 2 belge, 3 etkileşimli harita → yönetici · teslim: auditor, reviewer.
- **Risk:** düşük. Tek risk eksik ya da yanlış satır; ölçüm betiği ve teslim kapısı yakalar.

## Teknik ek

### Bugün (ölçüldü, HEAD `b5a28194`)

- `docs/mimari-harita.md` 493 satır. Başlık tarihi 2026-11-16, kaynak satırı "ADR-001…090", §1 "10 iş modülü, 9
  uygulama süreci". Son harita değişiklikleri: `7eb7d5d6` (GR), `28d0dbff` (PY adım 3), `80992a45` (TEL),
  `cc355475` (GS Faz 2).
- ANAYASA §2: 12 modül (`guard` KS ADR-104, `docgen` SM ADR-108 eklenmiş); süreç listesinde `guard-service`,
  `docgen-service`. `backend/modules/` ve `backend/apps/` aynı (13 + `shared`).
- ADR dizini: 104 (guard, ek 7 LHR), 105 (süreç; harita dışı), 106 (TEL, haritada), 107 (WA), 108 (SM, GY eki),
  109 (PY, ek 1 PYV). RE: ADR-026 eki (`reasoning_effort`, model başına düşünme seviyesi).
- Belgeyi okuyan test yok: `git grep mimari-harita -- backend/tests .github tools` boş; tek başvuru yolu
  `.claude/agents/planner.md:138` (yol değişmez). Belge PR'ı ADR-103 belge testlerini koşar
  (`.github/scripts/ci_parts.py` › `DOCS_TESTS`). `tl_approval.py` haritayı alan belgesi sayar → `Denetim:` satırı.
- `docs/mimari-harita.md` sahiplik matrisinde yok; emsal: kodla birlikte değiştiğinde kod sahibi (`80992a45`,
  `7eb7d5d6`), tek başına belge güncellemesinde yönetici (`cc355475`). Bu iş kodsuz: yönetici.
- KPA dalı `45a772df` haritada §4 conversations satırını, §8 "Sohbet, Playground" satırını ve §9 tablo başını
  değiştiriyor (K3).

### Eksikler (bölüm → eksik → kaynak)

| Bölüm | Eksik / yanlış | Kaynak |
|---|---|---|
| Başlık, kaynak satırı, §1 | Tarih; "ADR-001…090" → 109; "10 iş modülü" → 12; süreç sayısı §3 satır sayısından | ANAYASA §2, `infra/compose.yml` |
| §2 katman çizimi | `guard-service`, `docgen-service` yok; LiteLLM → guard-service (koruma geçidi); agent-service → docgen-service, guard-service; `search-egress` → `mcp-egress` → Brave (dış) | ADR-104 md. 2, ADR-107 md. 3, ADR-108 md. 1; `infra/compose.yml` (ağlar `docgen`, `search-egress`), `infra/litellm/config.*.yaml` |
| §3 süreçler | `guard-service` (`apps/guard_service`: geçit ucu, `/v1/guard/check`, `/v1/moderations`, `/internal/mask`; çağıranlar litellm, Traefik, portal-api, ops-api, agent-service, runs-worker, voice süreçleri) ve `docgen-service` (`apps/docgen_service`: yalnız iç uç, çıkış ağı yok) satırı yok; portal-api modül listesinde guard, docgen; ops-api'de guard (koruma modeli); agent-service / runs-worker satırında web araması, sunum aracı, plan, resim, koruma belirteci; altyapı satırında `search-egress` | ANAYASA §2 süreç listesi, ADR-104/107/108/109, `backend/apps/*/api` |
| §4 modüller | `guard`, `docgen` satırı yok; platform'da "koruma kuralları" artık guard'da; eksik tablolar: platform `tenant_directory` `tenant_sso` `tenant_billing` `idempotency_keys` (+ `tenant_guardrails` "okunmuyor" notu), studio 11 tablo ("…" yerine tam), evaluation `assistant_mock_tools`, harness `web_search_usage` `store_migrations` (glob yerine tam ad), connections `mcp_review_queue` `api_operations` `mcp_oauth_clients`, conversations `conversation_summaries` `conversation_attachments` `assistant_questions` `question_topics` `question_insights`, voice `voice_design_candidates`, marketplace `package_versions` `package_audience`; sorumluluklarda GY (genel sohbet anahtarları, bağlı koleksiyonlar), PY / PYV (plan modu), RE (düşünme seviyesi), WA (web araması sayacı), GR | ANAYASA §2 (harfiyen), ADR-037 GY eki, ADR-026 RE eki, ADR-107, ADR-109 |
| §5 modül bağları | guard, docgen düğümleri; ölçülen sözleşme bağları (ör. harness → guard / docgen / voice / evaluation / conversations, studio → guard / voice, guard → inference / platform / studio, docgen → platform); olaylar: `assistant_deleted` → evaluation, `tenant_timezone_changed` → harness | `git grep modules.<m>.contract -- backend/modules/<m>` (K2), `backend/apps/shared/wiring/events.py` › `EVENT_SUBSCRIPTIONS` |
| §6 ana akışlar | Koruma akışı (LiteLLM öncesi / sırası / sonrası, yargıç kurum anahtarıyla, açık-hata, profil belirteci; KYR yönlendir / ret metni / kapatma); web araması (maskeleme, sayaç, vekil); sunum (yapı → docgen-service → `generated_files`); §6.1'de koruma ve resim adımı | ADR-104 md. 2–9 ve ekleri, ADR-107, ADR-108, docs/05, docs/07 |
| §7 değişmezler | İki bilinçli istisna: web araması sorgusu yurt dışına gider, kurum açar (ADR-107 md. 1, §7.6 b); koruma modeli rol değil ad (ADR-104 md. 5, §7.5 tek istisna) | ADR-104, ADR-107 |
| §8 portal yüzeyi | Koruma (`/api/guardrails/*` → guard, bugün platform altında); Sunum şablonları (`/api/presentation-templates`, `/api/tenants/me/presentations` → docgen); web araması, webhook, dosya (`/api/tenants/me/web-search` … → harness); resim anahtarı; genel asistan; Ses (`/api/voice/*`), Değerlendirme, Pazaryeri, Modeller satırları yok; Ops'ta `/ops/guard` | `backend/apps/portal_api/api/*` router önekleri, `backend/apps/ops_api/api/guard.py` |
| §8b güvenlik ve dış erişim | `api.*` kuralları: `litellm-public` yalnız `/v1/embeddings`, `/v1/models`, `/health/liveliness`; `/v1/completions` kapalı (düz 403, LHR); `guard-public`; `portal-embed` (`/v1/embed/sessions`, `/embed/v1/`, `/v1/tasks/`); docgen-service çıkışsız; web araması yalnız Brave'e | `infra/traefik/dynamic.yml` (165–240), ADR-104 ek 7 |
| §9 Son eklenenler | GS Faz 2'den sonra yalnız TEL, PY adım 3, GR var. Eklenecek (K1 önerisiyle): KS, KSD / KSD2 / KYR, WA, SM, GY aşama 1–3, PYV, RE, LHR; ölçümde değerlendirilecek: MY, MAY, Q4 / VS / B1M (model katmanı), BG / BGD (bağlam yönetimi), MH, AKK, KY. Girmez: HG, ET, CIH, GGI, OJ, NA, NA2, EVS, SDT, DTS, OS, SA, SA2, AKD, AKT, BB, YI, AKB, AKS, GD | `git log` teslim kayıtları, planların başlıkları |
| §10 ilişki listesi | traefik → guard-service; litellm → guard-service; guard-service → litellm (yargıç), litellm-admin, postgres, redis; portal-api / ops-api → guard-service; agent-service / runs-worker → guard-service, docgen-service, mcp-egress (search-egress); docgen-service → postgres, objectstore; traefik → litellm satırı daralır; traefik → portal-api (`portal-embed`); yeni modül bağları ve olaylar | aynı kaynaklar |

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Haritayı kodla karşılaştırma | Haritayı okuyan kalıcı test (yok; yazmak kod ve kapsam genişlemesi) · elle okuma · geçici betik | Oturumun geçici dizininde tek seferlik karşılaştırma betiği (Bash / standart Python); depoya girmez, çıktısı teslim kaydına. TL "kod yazmayalım" dedi; kalıcı test ayrı soru olur. |
| Çizim biçimi | Mevcut Mermaid + ilişki listesi | Aynısı; yeni araç yok. |
| Etkileşimli harita | Aynı artifact adresi (`UyS11irbJnetu3fgHGoRBN`) | Aynı adreste yeni sürüm; yeni sayfa açılmaz. |

### Modül ve sözleşme

Yok. Hiçbir modül, tablo, sözleşme, şema ya da dış yüz değişmez.

### Etki haritası

Yok (yalnız belge; ad taşınmıyor, silinmiyor, yeniden adlandırılmıyor). Tek başvuru `.claude/agents/planner.md:138`
dosya yoluna; yol aynı kalır.

### Adımlar

1. **Ölçüm** (yönetici, kod yok): HEAD'de yeniden; ANAYASA §2 tablo adları, `infra/compose.yml` uygulama servisleri,
   `infra/traefik/dynamic.yml` `api.*` kuralları, modül sözleşme bağları ve `EVENT_SUBSCRIPTIONS`, portal / ops router
   önekleri, GS Faz 2'den beri teslim edilen işler. Yukarıdaki tablodan farklı çıkan her şey `Keşif:`.
2. **Belge** (yönetici): `docs/mimari-harita.md` bölüm 1–10, yukarıdaki tablo ve K1–K3 kararlarıyla; tek commit,
   `Denetim:` satırıyla. Test seviyesi: yok (belge); doğrulama aşağıda.
3. **Etkileşimli harita** (yönetici): aynı adreste, belgeyle aynı bölüm ve satırlar; sürüm numarası teslim kaydına.
4. **Teslim kapısı:** auditor (+ reviewer: belge doğruluğu); veto alanı yok.

### Doğrulama

- Karşılaştırma betiği (geçici dizin) sıfır fark verir: (a) §2 ↔ harita §4 modül başına tablo kümesi ve "bağımsız"
  sütunu; (b) compose uygulama servisleri ↔ §3 satırları; (c) Traefik `api.*` yolları ↔ §8b / §10; (d) ölçülen
  sözleşme bağları ve olay abonelikleri ↔ §5 / §10; (e) router önekleri ↔ §8. Çıktı ve çıkış kodu kayda.
- `cd backend && uv run --frozen pytest -q` ile `DOCS_TESTS` listesindeki yedi dosya, çıkış kodu 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış kodu 0.
- Etkileşimli harita: bölüm başlıkları ve §4 / §3 satır sayıları belgeyle eşit (yönetici kayda yazar).

### İzleme

| İstek | Madde |
|---|---|
| "Mimari haritayı güncelle" | Kabul 1–3, Eksikler tablosu, adım 1–3 |
| "daha fazla kod yazmayalım" | Kapsam dışı (kod), hazır çözüm notu (kalıcı test yok, geçici betik), etki haritası yok |
