# SM — Sunum motoru ve grafik (A2): model yapıyı verir, `docgen` kurum şablonuyla düzenlenebilir .pptx çizer

**Durum: sürüm 3 (2026-12-19), TL onaylı ("1 . seçenek uygundur"), tasarım kapısı bekliyor. Sürüm 1 TL onaylı ve tasarım UYGUN (kayıt §1–§4); sürüm 2 adım 10b (TL "B uygundur devam et"); sürüm 3 adım 6e ve 11b'yi ekler (boş yer tutucu: rol seçimi doldurulan alanlara göre, TL kararı 2026-12-19 seçenek 1). Kabul ölçütleri metni değişmez; kullanıcıya görünen davranış notu sürüm notunda. Girdi: ürün planı A2, K2, K3, K11 (TL onaylı 2026-12-18).**

## Sayfa 1 — TL için

- **TL isteği (A2):** "Model yapı (JSON) üretir, motor çizer … 25–30 yerleşim kataloğu + değişkenler; 12 sütunlu serbest ızgara; kurum şablonu (.pptx/.potx, makrolu red, boyut sınırı, ayrı iş sürecinde); sohbette grafik bloğu (Recharts) ve PowerPoint'in kendi grafikleri aynı veri biçimiyle; motor HTML önizleme de üretir."
- **Amaç:** kullanıcı sohbette yazarak sunum ister; asistan slaytların yapısını verir, ayrı bir süreçte çalışan sunum motoru bunu kurumun şablonuyla, düzenlenebilir grafiklerle .pptx'e çizer ve dosya bugünkü indirme kartıyla gelir. Sohbette de aynı biçimde grafik çizilir.
- **Kabul:** (1) "Sunum aracı" açık asistanla yazarak istenen sunum kurumun varsayılan şablonuyla açılır; şablon yoksa Hisar şablonuyla. (2) Grafikler PowerPoint'te "Verileri düzenle" ile düzenlenir (resim değil). (3) Yönetici panelden .pptx / .potx şablon ve PNG / JPEG logo yükler, varsayılanı seçer. Makrolu, dış bağlantılı, sınırı aşan dosya Türkçe nedenle reddedilir. (4) Sohbette grafik bloğu grafik olarak görünür. (5) OS sunum setinde geçerli dosya oranı ve görsel kalite puanı OS planındaki eşiği geçer (sunucuda, güçlü modelle, uygulama sonunda).
- **Riskli alanlar:** güvenlik (güvenilmez dosya yükleme yolu, yeni süreç ve servis belirteci → `security`); kiracı (şablon tablosu, çapraz kurum erişimi); veri (yeni tablo, göç); kalite (OS seti, eşik → `ai-quality`); yetki (sürüm 2: alt görevde araç kapsamı, adım 10b → `security`, koşullu onay 2026-12-19). Dış API: yok (yalnızca portal ucu).
- **Kapsam dışı:** hesaptan gelen sayı bağı ve Excel hesabı (A3), görsel öz denetim (A3), sandbox görselini slayda koyma (A3), kişisel ön ayar ve kişisel şablon (A4), genel sohbette araç anahtarı (GY / A1), portalda slayt önizlemesi.
- **K1 — Motorun sahibi.** Öneri: platform-engineer (guard / guard-service emsali; yeni rol, ajan dosyası ve ADR-098 eki gerekmez). Alternatif: yeni rol `docgen-engineer`; hat 2'yi A1'den (platform) tam ayırır, ama rol dosyası, skill önyüklemesi ve anayasa §11 değişikliği ister.
- **K2 — Kurum şablonunun biçimi.** Python-pptx .potx'u açmıyor, şablondaki örnek slaytı silecek açık yöntemi de yok (ölçüldü, teknik ek). Öneri: .potx yüklemede paketin ana bölüm türü standart biçimde .pptx'e çevrilir (kütüphane iç yöntemi değil); içinde slayt olan .pptx "yalnızca yerleşimleri olan şablon olarak kaydedin" diye reddedilir. Alternatif: örnek slaytlar kütüphanenin iç yöntemiyle silinir; bu yama sayılır ve yazılı yama izni ister.
- **K3 — İlk teslimde yerleşim sayısı.** Öneri: 12 çekirdek yerleşim + serbest ızgara; kalan 13–18 yerleşim OS ölçümünün gösterdiği eksiğe göre ayrı küçük planla (SM2). Alternatif: 25 yerleşimin tamamı A2'de; ölçülmeden tasarlanır, süre yaklaşık iki katına çıkar.
- **Adım → sahip:** 0 maket (yönetici) · 1 anayasa / ADR (yönetici) · 2 kural kapsamı (test-engineer) · 3 görsel yardımcısı taşıma (platform-engineer) · 4–7 docgen modülü, göç, docgen-service, portal uçları (K1 sahibi) · 8 altyapı (devops, security danışması) · 9 araç adı (platform-engineer) · 10 harness aracı (agent-engineer) · 10b alt görevde sunum aracı (agent-engineer) · 6e boş alanlı slaytta rol seçimi (platform-engineer, sürüm 3) · 11 skill'ler (agent-engineer) · 11b kapak alt başlık talimatı (agent-engineer, sürüm 3) · 4b, 12–14 ön yüz (frontend-engineer) · 15 ölçüm (ai-quality, TL sunucuda).
- **Risk:** orta. Yeni modül, süreç ve dosya yükleme yolu. Kurum yazı tipi sunucuda yoksa yazı boyutu yaklaşık ölçülür. PY ve GY ile aynı harness / genel asistan dosyaları (sıra teknik ekte).

## Teknik ek

### Bugün (ölçüldü, HEAD 0f321a45)

- **Dosya teslimi (yeniden kullanılacak):** `modules/harness/services/tool_setup.py:162` `ToolSetup.saver` → `FileStore.save_generated` (`modules/harness/adapters/s3_file_store.py:32`): nesne `generated/<kurum>/<id>`, `generated_files` satırı (göç 0038; RLS + FORCE, `hisar_ro` kapalı, `run_id` sonradan), denetim `file.generated`. Kanal: portal, önizleme, API, gömme; değerlendirmede teslim yok. `run_graph.py:201` sandbox çıktısını `r.result.files`'a koyar (yalnızca kök koşu, `r.sub.shared is None`). İndirme `GET /files/{id}` (`apps/portal_api/api/harness/files.py`, `FilesService.download`: üreten kullanıcı ya da `Perm.FILES_VIEW_ALL`, başkasınınki 404). Kart `frontend/src/components/shared/chat/answer-parts.tsx:247` `GeneratedFiles`. `.pptx` türü `code_tools.py` `_TYPES`'ta var. Kısıtlar `infra/limits.toml:65-67` (5 dosya, 25 MB, 7 gün).
- **Sandbox:** `infra/sandbox/requirements.in` python-pptx içermiyor (K3: eklenmez). Rapor skill deseni `catalog/skills/excel-report` (betik sandbox'ta).
- **python-pptx:** `backend/pyproject.toml:24` `python-pptx>=1.0.2`, kilitte 1.0.2 (MIT); bağımlılıkları Pillow, XlsxWriter 3.2.9, lxml 6.1.3 kurulu. Tek kullanıcı `modules/knowledge/adapters/parsers/office.py:81` `parse_pptx` (ayrıştırma). §8 satırı (`ANAYASA.md:581`) "Belge ayrıştırma"; üretim satırı yok.
- **Deneme (oturum geçici dizini, `python -I`, backend ortamı):** (a) `add_chart` grafiği `ppt/charts/chart1.xml` + `ppt/embeddings/Microsoft_Excel_Sheet1.xlsx` olarak yazar: yerel, düzenlenebilir grafik. (b) .potx (`presentationml.template.main+xml`) → `ValueError … is not a PowerPoint file` (`pptx/api.py:46-49` yalnızca sunum ve **makrolu sunum** türünü kabul eder). (c) .pptm içerik türü + `vbaProject.bin` → **açılıyor**: makro reddi bizim denetimimiz olmalı. (d) `Slides` sınıfında silme yöntemi yok (`pptx/slide.py:238-290`: `add_slide`, `get`, `index`). (e) `TextFrame.fit_text` (`pptx/text/text.py:78`) yazı tipi dosyasıyla ölçer, yoksa sistemde arar. (f) Ayrıştırıcı `resolve_entities=False` (`pptx/oxml/__init__.py:21`): XXE kapalı.
- **Sohbet:** `frontend/src/lib/answer-format.ts` çitli blokları okur; `hisar-summary` / `hisar-next` arayüz bloğu deseni var (skill `result-summary`), grafik bloğu yok. Recharts 3.10 (`frontend/package.json:42`) yalnızca analitikte; tema `features/analytics/chart-theme.ts` ve `chart-tooltip.tsx` (7 tüketici, hepsi analitik) — `components/shared` özelliği içe aktaramaz.
- **Araç açma:** `modules/studio/contract/definition.py:24` `BUILTIN_TOOLS` (son ekleme `web_search`, WA); `studio/domain/dependencies.py:19` skill bağımlılığı bu kümeye bakar. Araç adları OpenAPI'de değer kümesi değil (üretilen tipte `enumMap` yok). Sihirbaz kartı emsali `features/assistants/components/wizard/web-search-card`, adım etiketi `components/shared/chat/steps.tsx:313`.
- **Emsal:** yeni modül + süreç `guard` / `guard-service` (KS, ADR-104): §2, `tests/test_modules.py` `PROCESS_MODULES`, `scripts/db_roles` + `infra/openbao/db-roles.toml`, servis çifti belirteci `hisar_core/service_token.py`, kiracı imzalı belirteç `hisar_core/job_token.py`. Görsel doğrulama `modules/studio/adapters/avatar_image.py` (Pillow, bomba sınırı, meta veri atılır). Son göç 0120, son ADR-107.
- **Sahipsiz yol:** `backend/Dockerfile` matriste yok; bu plan ona dokunmaz (yazı tipleri modül varlığı).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| .pptx üretimi, yerel grafik | python-pptx (kurulu, MIT); sandbox'ta model kodu; LibreOffice / docx4j | python-pptx, docgen-service'te (K3). `add_chart` + `CategoryChartData` / `XyChartData` düzenlenebilir grafik yazar (deneme a); tema renklerini şablondan alır. Sandbox'ta model kodu K2 ile reddedildi; LibreOffice yığında yok |
| Şablon yerleşimini okumak | python-pptx `slide_layouts`, `placeholders` (`placeholder_format.type`, kutu ölçüleri) | Açık API yeter. Yerleşim rolleri (kapak, bölüm, başlık + gövde, yalnız başlık, boş) yer tutucu türlerinden çıkarılır; eksik rol → Hisar şablonunun karşılığı değil, Türkçe red |
| .potx açma | python-pptx (açmıyor, deneme b); OPC ana bölüm türünü yüklemede bir kez çevirme (stdlib `zipfile`) | K2. Yama değildir, çünkü kütüphanenin iç yöntemine dokunmaz; ECMA-376'da şablonla sunum yalnızca ana bölüm türüyle ayrılır, PowerPoint "şablondan yeni" ile aynı işi yapar. Çevrilen dosya saklanır, üretim yolunda çevirme yok |
| Örnek slaytları silmek | iç `_sldIdLst` + `drop_rel` (GitHub #67 yöntemi); yüklemede red | Red (K2). İç yöntem §1.1 yama |
| Makro / dış bağlantı denetimi | python-pptx (makrolu türü kabul ediyor, deneme c); kendi denetimimiz | Paket içerik türü ve bölüm adı denetimi (`vbaProject`, `activeX`, `oleObject`, gömülü nesne, `TargetMode="External"` ilişkisi) docgen-service'te; tek kullanıcı, kütüphane yok |
| Sıkıştırma bombası | `zipfile` bildirilen boyutlar + akışla sayılan açılmış bayt | Kısıttan tavan (aşağıda); kendi kodumuz, tek kullanıcı |
| Yazı boyutunu sığdırma | `TextFrame.fit_text` (python-pptx); `MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE` | `fit_text` + modüldeki yazı tipi dosyaları (Carlito, Liberation Sans, DejaVu Sans; OFL / serbest, SHA-256 kayıtlı; Calibri / Arial ölçü uyumlu). `TEXT_TO_FIT_SHAPE` yalnızca bayrak yazar, boyutu PowerPoint düzenlemede hesaplar; açılışta taşar |
| 12 sütunlu ızgara, yerleşim kataloğu | python-pptx'te yok; `pptx-template` vb. (yığında yok) | Kendi kodumuz (docgen domain): saf geometri, şablonun gövde kutusundan sütun ve satır hesaplar. Çizim python-pptx ile |
| Logo | `avatar_image.py` (studio, kare kırpma ona özgü) | Güvenli açma kısmı (`MAX_IMAGE_PIXELS`, bomba uyarısı, meta verisiz yeniden kodlama) `hisar_core`'a taşınır (ikinci kullanıcı: docgen); kare kırpma studio'da kalır. Adım 3, davranışsız |
| HTML önizleme | LibreOffice / Aspose (yığında yok); aynı geometriden HTML | Kendi kodumuz: aynı yerleşim sonucundan HTML + satır içi CSS, metin kaçışlı, dış kaynak yok. A2'de portala çıkmaz, kaydedilmez; motor testinde geometri eşitliği için çalışır; tüketici A3 (karar, ürün planı A2) |
| Sohbet grafiği | Recharts (yığında, 3.10); `hisar-summary` çit deseni | `hisar-chart` çitli JSON bloğu, Recharts ile çizilir. Tema analitikten `lib`'e taşınır (adım 12, davranışsız) |
| Grafik şemasının tek kaynağı | elle iki kopya; OpenAPI bileşeni (portalda emsal yok); ortak örnek kümesi | Sözleşme docgen'de (Pydantic, sürümlü). Ön yüz zod şeması; ortak örnek kümesi (geçerli + geçersiz) ön yüzde, arka uç sözleşme testi aynı dosyayı okur (`tests/test_openapi_contract.py`'nin `openapi.json` okuması emsali) |
| Yüklemeyi işleme | DBOS kuyruğu + yoklama ekranı; eşzamanlı iç çağrı | Eşzamanlı iç çağrı: dosya ≤ kısıt, işlem saniyeler; kuyruk ve durum ekranı gereksiz kod. Çağrı zaman aşımlı |
| Süreçler arası kimlik | servis belirteci (`service_token`), kiracı imzalı iş belirteci (`job_token`) | İkisi birden (guard-service emsali): sızan servis belirteci başka kurumun şablonunu açtıramaz |
| Dosya teslimi | yeni tablo; harness `saver` | `saver` aynen: docgen bayt döner, harness kendi tablosuna yazar (B1) |

**Yama şüphesi:** .potx çevirme (gerekçe yukarıda, K2'de TL'ye açık); başka yok.

### Modül, süreç ve sözleşme (§2)

- **Yeni modül `docgen`** (sahip K1): sunum yapısı şeması, yerleşim kataloğu, ızgara, şablon envanteri, çizim, HTML önizleme. Tablo: `presentation_templates`. python-pptx yalnızca `adapters`'da (`SERVICES_EXTRA` değişmez).
- **Yeni süreç `docgen-service`** (`apps/docgen_service`): yalnızca iç uçlar (Traefik'te yok), DB kullanıcısı `hisar_svc_docgen-service` (`hisar_m_docgen` + `hisar_m_platform` kısıt okuması), nesne deposu kullanıcısı `docgen` (yalnızca `docgen/<kurum>/` öneki). Ağ: veritabanı, nesne deposu ve iç uygulama ağı; çıkış ağı yok. Çağıranlar ve belirteç çiftleri: portal-api (şablon işleme), agent-service ve runs-worker (çizim).
- **portal-api** `docgen` modülünü barındırır (şablon kaydı, yetki, kısıt; nesne deposuna erişmez). Dosyayı işlemek ve nesneyi silmek için docgen-service'i çağırır.
- **Sözleşme taslağı (`modules/docgen/contract`, alan düzeyi):**
  - `Deck` (sürüm `schema_version: 1`): `title`, `template` (`default` | şablon kimliği), `slides[]`. Slayt: `layout` (katalog adı) + `vars`, ya da `layout: grid` + `blocks[]` (`col` 1–12, `span` 1–12, `row`, `kind`: `text` | `bullets` | `chart` | `table` | `kpi` | `quote`). Konuşmacı notu isteğe bağlı. Sınırlar kısıttan.
  - `ChartSpec` (sürüm 1, sohbetle ortak): `type` (`column`, `bar`, `stacked_column`, `line`, `area`, `pie`, `doughnut`, `scatter`), `title`, `categories[]`, `series[]{name, values[]}`, `unit`, `number_format`. Recharts ve `XL_CHART_TYPE` karşılığı olmayan tür yok.
  - `PresentationRenderer.render(belirteç, Deck) → (ad, bayt, slayt sayısı)` ve `preview_html(Deck)`; `PresentationTemplates` (portal tarafı: liste, yükle, ad / varsayılan, logo, sil). B3: HTTP istemcisi docgen `adapters`'ında (`guard/adapters/http_checks.py` emsali).
  - Hata kodları (docs/03 hata tablosu, `frontend/src/lib/errors.ts`): `template_invalid` 422, `template_macro` 422, `template_external_link` 422, `template_has_slides` 422 (K2), `template_too_large` 413, `template_limit_reached` 409, `template_not_found` 404, `logo_invalid` 422. Geçersiz `Deck` HTTP kodu değil, modele Türkçe araç hatasıdır (yol + neden).
- **Tablo `presentation_templates`** (göç 0121, RLS + FORCE, `hisar_ro` kapalı, açık `tenant_id` süzgeci): `tenant_id` FK `tenants` CASCADE, `id`, `name`, `is_default` (kurum başına tek, kısmi tekil dizin), `object_key`, `logo_key`, `inventory jsonb` (yerleşim rolleri, yer tutucu kutuları, tema renk ve yazı tipi adları; metin içeriği yok), `size`, `sha256`, `created_by`, `created_at`, `updated_at`. İşlenemeyen dosya satır açmaz.
- **İzin:** `docgen.templates.manage` (izin kataloğu, varsayılan yönetici rolleri; rol adıyla karar yok). Uçlar: `GET/POST /presentation-templates`, `GET/PATCH/DELETE /presentation-templates/{id}`, `PUT /presentation-templates/{id}/logo`; yükleme `Idempotency-Key`, `uploads.py` Content-Length tavanı.
- **Kısıtlar (`infra/limits.toml` + panel, önerilen varsayılan):** `presentation_template_max_bytes` 20 MB, `presentation_template_unpacked_max_bytes` 100 MB, `presentation_templates_per_tenant` 10, `presentation_logo_max_bytes` 2 MB, `presentation_slides_max` 40, `presentation_render_timeout_s` 60. Çıktı boyutu ve saklama mevcut `sandbox_output_max_bytes` / `sandbox_output_retention_days`.
- **Harness aracı `create_presentation`:** `BUILTIN_TOOLS`'a girer (asistan başına, varsayılan kapalı). Model `Deck` verir; parametre şeması docgen sözleşmesinden (katalog adları ve değişkenleri dahil). Geçersiz yapı → araç hatası, koşu sürer. Kurulumda docgen bağlı değilse ve teslim kanalı yoksa (değerlendirme) araç modele verilmez; kurulum bayrağı `/auth/me` `features.presentations`. Dosya `saver` ile; alt görev / alt asistanda üretilen dosya köke taşınır.
- **Loglama:** yapı, metin, şablon içeriği loglanmaz; yalnızca slayt sayısı, süre, red nedeni kodu.

**Çekirdek 12 yerleşim (K3 önerisi):** kapak, bölüm, başlık + maddeler, iki sütun, karşılaştırma, tam grafik, grafik + yorum, KPI kartları (2–4), tablo, zaman çizelgesi, öne çıkan sayı / alıntı, kapanış. Her biri ızgara üstünde tanımlı; katalog genişletmesi yalnızca katalog verisi ve testi.

### Etki haritası (§10, ADR-102 madde 4)

| Tüketici / değişen ad | Etki | Adım |
|---|---|---|
| `modules/studio/adapters/avatar_image.py` (güvenli açma kısmı taşınır) | Davranışsız; `tests/modules/studio` avatar testleri hedefli koşuya | 3 |
| `BUILTIN_TOOLS` (`studio/contract/definition.py:24`) → `dependencies.py` `AGENT_TOOLS`, tanım doğrulaması, `tests/contracts/studio/test_definitions.py`, docs/03 asistan şeması | Yeni değer; eski tanımlar değişmez | 9 |
| harness `ToolSetup`, `run_graph.close_sessions` (`r.result.files`), alt görev dosya aktarımı | Araç dosyası mevcut dosya listesine eklenir; sandbox çıktısıyla birlikte `sandbox_output_files_max` içinde | 10 |
| `answer-format.ts` `parseAnswer`, `withoutSummary` | `hisar-chart` metin değil grafik olur; akışta yarım blok gizlenir. `answer-format.test.ts` | 13 |
| `features/analytics/chart-theme.ts`, `components/chart-tooltip.tsx` → `lib` (7 tüketici, hepsi analitik) | Taşıma, davranışsız; analitik vitest dizini | 12 |
| `steps.tsx` adım etiketi | Yeni araç adı Türkçe etiket alır | 14 |
| `tests/test_modules.py` `PROCESS_MODULES`, `scripts/db_roles`, `db-roles.toml` | Yeni modül / süreç | 2, 5, 8 |
| `infra/compose.yml`, `infra/openbao/services.toml`, nesne deposu politikası, `infra/host/update.sh`, `make check-env`, alarmlar | Yeni süreç ve belirteç çiftleri | 8 |
| docs/01, 02, 03, 07, 08, 10, 11; `docs/mimari-harita.md` | Belge; kodla aynı commit (harita yönetici) | ilgili adım |
| `harness/domain/subtask.py::narrowed` (`code` kapsamı `create_presentation`'ı da kapsar) → çağıranlar `services/subtask_tool.py` (`SubTaskRunner`), `services/plan_graph.py` (plan adımı); testler `tests/modules/harness/test_subtask.py`, `test_plan.py`, `test_retrieval_router.py`; docs/07 › Alt görev kapsamı ve sunum aracı satırı (bugün "alt görevde araç yok") | Yalnızca asistanda `create_presentation` açıkken; `READ_SCOPE`, `browser_write` / `connections_write` değişmez | 10b |
| `tool-scope: code` taşıyan skill'ler `catalog/skills/pdf-report`, `catalog/skills/vulnerability-impact-analysis` | Asistanda sunum aracı açıksa alt görevde onu da alır (TL kabul etti) | 10b |
| `catalog/skills/presentation` (bugün `tool-scope` yok → `READ_SCOPE`) | `tool-scope: documents code`; tarayıcı ve bağlantı okuması alt görevde düşer, asistanda kod açıksa `run_code` gelir (TL kabul etti) | 10b |
| `domain/catalog.py::expand` rol seçimi (`ROLES[slide.layout]` → yerleşim + doldurulan alan) → `SlidePlan.role` tüketicileri `domain/drawing.py` (`_placeholders`, `slide_parts`), `domain/preview.py::preview_html`, `adapters/pptx_draw.py` (`_slide`, `TEXT_KIND`); testler `tests/modules/docgen/test_deck.py`, `test_drawing.py`; eval `evals/presentation_check.py` (`empty_placeholder`), `tests/test_eval_presentation.py` | Boş isteğe bağlı alanlı slayt başka rolle çizilir; dolu slayt değişmez. `ROLES` eşlemesi (envanter `REQUIRED_ROLES`, `layout.py::missing_layouts`) değişmez; sözleşme, şema, API değişmez. Eval ölçütü değişmez | 6e |
| `catalog/skills/presentation/SKILL.md` (`cover` satırı "isteğe bağlı alt başlık") | Yazım talimatı; skill içerik özeti değişir → yayınlı asistanda yeniden yayın uyarısı (bilinen davranış) | 11b |
| PY (A0.1), GY (A1) | Aynı harness araç kurulumu ve genel asistan; aşağıda Sıra | — |

### Adımlar

Sıra: ekleme olduğu için sözleşme ve göç önce, tüketici sonra. Kaynak adımlarında ön yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil; yeni şema alanları varsayılan değersiz.

0. **Maket — yönetici.** Sunum şablonları ekranı, sihirbazda "Sunum hazırla" kartı, sohbet grafik bloğu. TL görür.
1. **Anayasa / ADR — yönetici** (taslak `SM-ekler.md`): §2 modül satırı ve süreç listesi, §8 satırı, ADR-108, `team-workflow` sahiplik satırları (K1'e göre).
2. **Kural kapsamı — test-engineer.** `tests/test_modules.py`: modül kümesine `docgen`; `PROCESS_MODULES` `apps/docgen_service: {docgen, platform}`, `apps/portal_api += docgen`, `apps/agent_service += docgen` (yalnızca sözleşme ve HTTP istemcisi). Test: `tests/test_modules.py`, `tests/test_architecture.py`.
3. **Görsel yardımcısı taşıma — platform-engineer.** Avatar güvenli açma kısmı `hisar_core`'a; davranışsız (§4.2.12). Test: studio avatar testleri, `tests/core`.
4. **docgen sözleşmesi ve domain — K1 sahibi.** `modules/docgen/{contract,domain}`: `Deck`, `ChartSpec`, katalog (12), ızgara, şablon envanteri kuralı. Test (birim): şema sürümü, geçersiz yapı hata yolu, ızgara hizalama (taşan blok, çakışan sütun), her yerleşimin değişken denetimi, ortak grafik örnek kümesi.
4b. **Hata metinleri önce — frontend-engineer.** Yeni hata kodlarının Türkçe karşılıkları `frontend/src/lib/` hata haritasına (`errors.test.ts` docs/03'teki her kodu arar; kod docs/03'e adım 5–7'de girer). Test: `src/lib/errors.test.ts`.
5. **Göç 0121 + depo + şablon servisi — K1 sahibi (göç başı).** `presentation_templates`, `scripts/db_roles` modül eşlemesi; şablon servisi (yetki, kısıt, varsayılan). docs/02. Test (DB, sözleşme `tests/contracts/docgen`): RLS, **çapraz kurum: B kurumu A'nın şablon kimliğiyle 404**, varsayılan tekliği, sayı sınırı, göç geri alınabilirliği.
6. **docgen-service — K1 sahibi.** `apps/docgen_service`: iç uçlar (şablon işleme, çizim, nesne silme), belirteç denetimi, python-pptx adaptörü, yazı tipi varlıkları, Hisar varsayılan şablonu (`modules/docgen/assets`, aynı denetimden geçer), HTML önizleme. Test (birim + süreç): **makrolu** (.pptm türü, `vbaProject.bin`, .potm), **dış bağlantı / OLE / ActiveX**, **büyük dosya** (sınır üstü 413, açılmış boyut bombası), bozuk zip, parolalı (OLE) dosya, .potx çevirme, slaytlı şablon reddi, logo (SVG / GIF red, meta veri atılır), çizilen dosya python-pptx ile yeniden açılır ve grafik bölümü `embeddings/*.xlsx` taşır, HTML önizleme ile .pptx kutu geometrisi eşit, belirteçsiz / başka kurum belirteçli çağrı reddi, zaman aşımı.
6e. **Boş alanlı slaytta rol seçimi — platform-engineer** (sürüm 3; TL kararı seçenek 1). Bugün (ölçüldü, HEAD 89d8ad18): `expand` rolü yalnızca yerleşimden alır (`catalog.py:226`, `ROLES`); `pptx_draw.py::_slide` `add_slide` ile yerleşimin bütün yer tutucularını klonlar, isteğe bağlı alan boşsa yer tutucu boş kalır ("… eklemek için tıklayın"), eval `empty_placeholder` desteyi geçersiz sayar (kabul 5). python-pptx 1.0.2'de yer tutucu seçme / silme için açık API yok (silme yalnız özel `_replace_placeholder_with`; lxml silme §1.1 yama, reddedildi). Envanter beş rolü zorunlu tuttuğundan (`inventory.py` `REQUIRED_ROLES`) `TITLE_ONLY` ve `BLANK` her kabul edilmiş şablonda var. Kural: `cover` alt başlıksız, `section` ve `closing` ikinci metinsiz → `TITLE_ONLY`; `highlight` ve `grid` başlıksız → `BLANK`; dolu slayt bugünkü rolde. Uygulamada HEAD'de her yerleşimin isteğe bağlı alanı yeniden ölçülür; başka boş yer tutucu durumu çıkarsa aynı kuralla (`Keşif:`), kural dışı çözüm gerekirse dur. Önizleme `plan.role`'ü kullandığından HTML ve .pptx aynı kalır. Reddedilenler (TL): lxml silme, boşluk / görünmez içerik, `Deck` doğrulamasında örtülü red, motorun metin uydurması, alt başlığı sözleşmede zorunlu yapmak. Test (birim + çizim): `test_deck` her yerleşim × boş isteğe bağlı alan → beklenen rol, dolu → bugünkü rol; `test_drawing` çizilen .pptx yeniden açılır, her slaytta metinsiz yer tutucu yok (Hisar şablonu ve test kurum şablonu); HTML önizleme ile .pptx geometri eşitliği bu durumlarda da. Hedefli koşu: `tests/modules/docgen`, `tests/test_eval_presentation.py`.
7. **Portal uçları — K1 sahibi.** `apps/portal_api/api/docgen`, `wiring/docgen.py`; docs/03 (uçlar, hata kodları), `npm run gen:api` üretilen dosyalar (bağlı dosya). Test (API): izin 403, başka kurum 404, Content-Length 413, `Idempotency-Key`.
8. **Altyapı — devops (security danışması).** Compose servisi (aynı backend imajı, ayrı giriş), iç ağlar (çıkışsız), kasa yolları ve belirteç çiftleri, nesne deposu kullanıcısı ve öneki, `db-roles.toml` (bağlı dosya + `Güvenlik danışması:`), `limits.toml` satırları (modül sahibi, bağlı dosya), `update.sh`, `check-env`, alarm. docs/08. Test: `tests/test_update_plan.py`, kasa politikası testleri.
9. **Araç adı — platform-engineer.** `BUILTIN_TOOLS += create_presentation`; docs/03. Test: `tests/contracts/studio/test_definitions.py`, `tests/modules/studio`.
10. **Harness aracı — agent-engineer.** Araç kurulumu, docgen istemcisinin bağlanması (`apps/agent_service`, runs-worker), dosya teslimi ve alt görevden köke aktarım; docs/07. Test (birim + sözleşme): geçersiz JSON / şema → araç hatası ve koşu sürer; değerlendirme kanalında araç yok; docgen bağlı değilken araç yok; dosya `generated_files`'a kullanıcıyla yazılır; sahte `PresentationRenderer`.
10b. **Alt görevde sunum aracı — agent-engineer** (sürüm 2; TL kararı B, security koşullu onayı). PY plan adımları alt görevle koşar; `narrowed` aracı skill `tool-scope` ∩ asistan araçlarıyla süzdüğünden planlı asistanda sunum adımı aracı görmüyordu. `subtask.py` eşlemesinde `code` kapsamı `create_presentation`'ı da kapsar (gerekçe yorumu: `code` hesap ve dosya üretimi grubu); `catalog/skills/presentation/SKILL.md` frontmatter'ına `tool-scope: documents code`. Studio `TOOL_SCOPES`, `READ_SCOPE`, OpenAPI ve ön yüz değişmez. docs/07 alt görev kapsamı: "`code` kapsamı dosya üreten yerleşik aracı (`create_presentation`) da kapsar"; sunum aracı paragrafındaki "alt görevde araç yok" cümlesi buna göre. Test (birim + servis, security koşulları): skill `code` + tanımda araç yok → alt görevde araç yok; skill yalnız `documents` → yok; görev / değerlendirme kanalında planlı asistanın sunum adımı → yok; portalda plan adımının dosyası kullanıcıyla kaydedilir ve kökün dosyalarına çıkar; `READ_SCOPE` ile `browser_write` / `connections_write` davranışı değişmez. Hedefli koşu: `tests/modules/harness` (alt görev, plan, sunum), skill katalog yükleme testi.
11. **Skill'ler — agent-engineer.** `catalog/skills/presentation` (ne zaman, katalog seçimi, yazım kuralları, varsayımları yazma) ve `catalog/skills/chart` (`hisar-chart` bloğu, `result-summary` emsali). Test: katalog yükleme ve skill bağımlılık testleri.
11b. **Kapak alt başlık talimatı — agent-engineer** (sürüm 3). `catalog/skills/presentation/SKILL.md`: kapakta alt başlık mutlaka yazılır; bölüm ve kapanışta ikinci metin önerilir (boşsa motor sade yerleşime düşer, adım 6e). Skill içerik özeti değişir → yayınlı asistanda yeniden yayın uyarısı çıkar (bilinen davranış). Test: katalog yükleme ve skill bağımlılık testleri.
12. **Grafik teması taşıma — frontend-engineer.** `chart-theme`, `chart-tooltip` → `lib`; davranışsız. Test: analitik vitest dizini, `tsc -b`.
13. **Sohbet grafik bloğu — frontend-engineer.** `answer-format.ts` + `answer-parts` Recharts bileşeni; bozuk blok kartsız düşer (özet bloğu gibi); ortak örnek kümesi. Test: `answer-format.test.ts`, bileşen testi.
14. **Şablon ekranı, sihirbaz kartı, adım etiketi — frontend-engineer.** Kurum ayarları › Sunum şablonları (`can()`; dört durum; kısıt `useTenantLimits`). Test: rota sayfası dört durum, kart, `i18n-keys`.
15. **Ölçüm — ai-quality** (set ve yöntem OS planında). TL uygulama sonunda sunucuda güçlü modelle koşar. Kabul 1–3'ü TL PowerPoint'te açarak doğrular. E2E yok (TL isterse).

**Sıra ve paralellik:** 1 → 2 → 3 → 4 → 4b → 5 → 6 → 7 ∥ 8 → 9 → 10 ∥ 11 → 10b → 6e ∥ 11b (adım 15 sunucu ölçümünden önce); 12 → 13 → 14 adım 7'den sonra. Göç başı bu aşamada K1 sahibi; PY / GY göçüyle aynı dalgada tek baş (yönetici sıralar). Adım 10, PY'nin harness araç kurulumu adımlarıyla aynı anda verilmez.

### Doğrulama

Adım başı hedefli test + ruff + `tsc -b`; adım 6'da her güvenlik testi önce kırmızı örnekle (denetim kapatılınca kırmızı) rapora yazılır. Tek tam koşu teslim kapısından önce. Tasarım ve teslim kapısında `security` (yükleme yolu, süreç, belirteç), `ai-quality` (adım 15).

### İzleme

| İstek | Madde |
|---|---|
| "Model yapı (JSON) üretir, motor çizer" (K2) | Sözleşme `Deck`, adım 4, 10 |
| python-pptx §8'e, sunum motorunda, sandbox'ta değil (K3) | Ekler §8 satırı; hazır çözüm satır 1; `requirements.in` değişmez |
| `docgen` ayrı modül + ayrı süreç, sahip (K11) | Modül ve süreç, K1, adım 1, 2, 6, 8 |
| 25–30 yerleşim + değişkenler, genişlemeye açık | K3, çekirdek 12, SM2 |
| 12 sütunlu serbest ızgara, hizalama, yazı boyutu | `grid` slaytı, `fit_text` + yazı tipi varlıkları, adım 4, 6 |
| Hisar şablonu + kurum şablonu (yönetici, panel) | Adım 6 varlık, 5, 7, 14 |
| .pptx / .potx, makrolu red, boyut kısıttan, ayrı süreç, logo PNG / JPEG | K2, kısıtlar, adım 6 testleri |
| PowerPoint'in kendi grafikleri; sohbette Recharts; aynı veri biçimi | `ChartSpec`, deneme a, adım 6, 13, ortak örnek kümesi |
| HTML önizleme (A3 için) | Hazır çözüm satırı, adım 6 geometri testi |
| `create_presentation` harness'te, motor docgen'de, sözleşmeyle | Harness aracı, adım 9, 10 |
| Mevcut generated_files / indirme kartı, §2'ye uygun | `saver` aynen; harness kendi tablosuna yazar |
| Skill (`catalog/skills`) | Adım 11 |
| Test: geçersiz JSON, makrolu, büyük dosya, çapraz kiracı | Adım 5, 6, 7, 10 |
| Kapı: geçerli dosya oranı + görsel kalite (OS) | Kabul 5, adım 15 |
| ADR taslağı | `SM-ekler.md` ek 4 |
| "B uygundur devam et" (2026-12-19: alt görevde `code` kapsamı sunum aracını da kapsar) | Adım 10b, etki haritası 10b satırları |
| "1 . seçenek uygundur" (2026-12-19: boş yer tutucu, rol seçimi doldurulan alanlara göre + skill talimatı) | Adım 6e, 11b, etki haritası 6e / 11b satırları |

### Sürüm notu (sürüm 2, 2026-12-19)

- **Tetik:** adım 11 keşfi (kayıt §7) — alt görev araç yetkisi (kapsam genişlemesi, ADR-105). TL B'yi seçti; security danışması veto yok, koşullu onay (dosya sınırı koşu toplamına: e4326448'de yapıldı; testler ve docs/07 satırı: adım 10b).
- **Adım 10'da plan dışı çıkıp yönetici kararıyla yapılanlar (keşif, kayıtta):** `create_presentation` araç süresi `max(tool_call_timeout_s, docgen istemci süresi + 5)` (`Toolbox.timeout_for`, yeni kısıt anahtarı yok; e4326448); alt asistan dosyalarının köke aktarımı (`sub_run.absorb`, 56f48ab8; security: yeni sızıntı yolu değil); agent-service ve runs-worker ortamında bayrak (b2dbea12).

### Sürüm notu (sürüm 3, 2026-12-19)

- **Tetik:** adım 15 hazırlığında ai-quality bulgusu (YÜKSEK): boş isteğe bağlı alanlı slaytta yerleşimin yer tutucusu boş kalıyor, `empty_placeholder` ölçütü desteyi geçersiz sayıyor (kabul 5). Düzeltme kullanıcıya görünen davranışı değiştirdiği için yeni tur (ADR-105). TL seçenek 1'i seçti (2026-12-19).
- **Kullanıcıya görünen davranış:** alt başlıksız kapak, ikinci metinsiz bölüm / kapanış slaytı şablonun "yalnız başlık" yerleşimiyle çizilir (kapak / bölüm tasarımını kaybeder; TL'ye söylendi); başlıksız öne çıkan ve ızgara slaytı boş yerleşimle. Boş "eklemek için tıklayın" kutusu kalmaz. Dolu slaytlar değişmez.
- **Değişmeyen:** kabul ölçütleri metni, `Deck` sözleşmesi, OpenAPI, ön yüz, envanter kuralı, yeni bağımlılık yok. ai-quality: `empty_placeholder` ölçütü gevşetilmez; adım 15 sunucu ölçümü düzeltmeyi denetler.
