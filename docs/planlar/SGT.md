# SGT — Asistan şablonları ekranı: resimsiz kart + sağdan ayrıntı paneli, katalogda yalnızca zafiyet analizi

**Durum: sürüm 1 (2026-12-22), TL onayı 2026-12-22 "SGT planını uygundur."; maket TL onaylı (artifact 3bRBB1hFxkjVFoPMDYCX7F sürüm
1797946364-b80d, "Tek düğme olsun" işlendi).** Dal `claude/sgt` (main fa961428). Göç yok; kaydedilen asistan tanımı,
şablondan oluşturma ve "şablonda vN" akışı değişmez.

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** "…asistan kısmında ki şablonların tasarımı da kötü, ayrıca oraya böyle koyduğumuz şablonlar da çok bir işe yaramıyor, gerçek iyi asistanlar koymak lazım. Şimdilik orada sadece zaafiyet analizi olsun. Sonra yaptıkça ekleriz. Ama tasarımını düzeltelim oranın önce" · maket: "…kartları tasarla ve tıkalyınca yandan panelde bu verdiğin detaylı bilgiler olsun" · "Tek düğme olsun".
- **Amaç:** Katalog ve Yeni asistan ekranlarında yalnızca gerçekten işe yarayan şablon (zafiyet etki analizi) görünür; kart sade ve resimsiz, ayrıntı sağdan açılan panelde.
- **Kabul 1 — tek şablon:** Katalogda ve Yeni asistan'da yalnızca "Zafiyet etki analizi" kartı ve yanında kesik kenarlı "Yakında" kartı görünür. Öteki 8 şablon silinmez, yalnızca listeden gizlenir: onlardan kurulmuş asistanlar, görevlerdeki önerilen metin, sohbetteki örnek sorular, "şablonda vN" bildirimi ve değerlendirme kurulumu bugünkü gibi çalışır.
- **Kabul 2 — kart:** Resim yok; kategori simgesi, ad, kategori, Önizleme / Doğrulanmış rozeti, 3 satır açıklama, en çok 4 yetenek (fazlası "+N"), altta hazırlık ipucu ("Önerilen bağlantı: Jira" / "Bağlantı gerekmez"). Şablon 6'dan çoksa arama ve kategori çipleri görünür, azken gizli.
- **Kabul 3 — panel:** Karta tıklayınca sağdan panel: tam açıklama, Nasıl çalışır (isteğe bağlı adımlar ayrı işaretli), Hangi verilerle çalışır, bütün yetenekler ve araçlar, bütün örnek sorular, (yöneticiye) Kurumunda hazırlık; eylemler altta sabit. X, Esc ve dışına tıklama kapatır; odak panelde kalır, kapanınca karta döner.
- **Kabul 4 — eylemler:** Katalogda yöneticiye "Bu şablonla başla" (bugünkü Kullan: ad + koleksiyonla hızlı oluştur) ve "Adım adım özelleştir"; üye yalnızca "Asistanı kurum yöneticisi oluşturur." görür. Yeni asistan'da tek düğme "Bu şablonla devam et".
- **Kabul 5 — Yeni asistan tek ekran:** "Sıfırdan başla" ve hazır asistan kartları aynı ekranda; ara "Şablon seç" adımı kalkar. Eski "şablondan başla" bağlantısı aynı ekrana düşer; şablon derin bağlantısı (`?template=`) sihirbazı açmaya devam eder. 1440 / 390 px, açık / koyu ekran görüntüsü.
- **Riskli alanlar:** güvenlik ve yetki yok (gizleme yetki değil; gizli şablon adresle açılabilir, kasıtlı) · kiracı yok · veri: göç yok, yeni saklanan ad yok · dış API yok (iç portal ve operatör uçlarına isteğe bağlı alan eklenir) · kalite veto alanı: katalog dosyaları (`ai-quality` danışılır; talimat ve tanım değişmez).
- **Kapsam dışı:** yeni asistan şablonları (TL: "sonra yaptıkça ekleriz") · 8 şablonun silinmesi · sihirbaz adımları · operatör konsolu ekranı (yalnızca önizleme kendiliğinden yeni içeriği gösterir) · E2E koşusu (TL isterse).
- **TL sorusu:** yok. Teknik kararlar Teknik ek › Yönetici kararlarında; sonda rapor edilir.
- **Adım → sahip:** 1 platform (şablon alanları) · 2 platform (katalog dosyaları; ai-quality danışma) · 3 frontend (davranışsız bölme) · 4 frontend (kart, panel, katalog) · 5 frontend (Yeni asistan tek ekran, belge, ekran görüntüsü) · 6 test-engineer (E2E seçicileri, koşu yok) · 7 TL (ekrana bakış, `update.sh`).
- **Risk:** düşük. En büyük risk gizli şablona bağlı ekranların bozulması; süzgeç bu yüzden yalnızca seçim ekranında (Teknik ek, karar Y1).

## Teknik ek

### Bugün (ölçüldü, HEAD fa961428)

- **Şablon kaynağı:** 9 kök YAML (`catalog/*.yaml`), yükleyici `modules/studio/adapters/catalog_files.py` →
  `domain/template_rules.py::parse_template` (:49) → `contract/templates.py::Template` (:21; kart alanları
  `document_types`, `example_questions`, `category`, `task_prompt`, `published_at`; gizleme alanı yok).
  `services/definitions.py::catalog()` (:62) yalnızca `templates()`'in değerleri; `_templates` dosya şablonlarına
  operatörün yayımladıklarını (SK) ekler. Konsol yüklemesi `services/template_catalog.py::_parse`, dosyaya özgü
  alanları `FILE_ONLY = ("verified", "evaluation")` (:26) ile reddeder.
- **Yanıt şeması:** `apps/shared/api/templates.py::TemplateOut` (:132) hem `GET /catalog/assistants`
  (`portal_api/api/studio/assistants.py:115`) hem operatör konsolu taslak kartı (`ops_api/api/schemas.py:279`,
  `ops_api/api/templates.py:99`). docs/03 :675 elle yazılmış alan listesi.
- **`GET /catalog/assistants` tüketicileri (ön yüz, `useCatalog` ve ayrı sorgu):** `template-picker.tsx` (seçim),
  `template-readiness-parts.tsx::TemplateReadinessPanel` (:187) ve `SetupStrip` (:198, şablondan kurulmuş asistanın
  hazırlık şeridi), `assistant-wizard.tsx` (:94, şablonla önden doldurma ve `?template=`), `assistant-mode.tsx` (:148),
  `features/tasks/api.ts` (:65, görevde şablonun `task_prompt`'u). Vitrinde örnek sorular şablondan (docs/03 :768).
  **Sonuç:** yanıtı süzmek gizli şablondan kurulmuş asistanlarda hazırlık şeridini, görev önerisini ve önden
  doldurmayı bozar → süzgeç yanıtta değil, seçim ekranında (Y1).
- **Ekran:** `features/assistants/components/template-picker.tsx` (355 satır): `StartChooser` (iki büyük kart,
  `AssistantArt`), `TemplatePicker` (ara adım), `TemplateBrowser` (`components/shared/browse/browse.tsx::Browse`:
  arama zorunlu, kategori + "göster" süzgeci, sıralama; `STORAGE_KEYS.catalog{Search,Category,Show,Sort}`), kart
  (`AssistantArt` görseli, 2 satır açıklama), `TemplatePreview` (görsel, araçlar, belgeler, ilk 4 örnek soru) sağdan
  `components/shared/side-panel.tsx::SidePanel` (shadcn Sheet = Radix Dialog) içinde. Katalog
  `template-catalog.tsx` ("Kullan" → `fork-dialog.tsx`, "Özelleştir" → `/assistants/new?template=`). Operatör konsolu
  önizlemesi `routes/ops/templates/$slug.tsx` `TemplatePreview`'u kullanır.
- **Rota:** `routes/_app/assistants/new.tsx` arama şeması `from: "blank" | "template"`, `template`, `step`;
  `onChangeStart` `from=template`'e döner. docs/10 :364 "solda kompakt liste" ve `?baslangic=` / `?sablon=` adları
  kodla uyuşmuyor (eski).
- **Testler:** `template-picker.test.ts` (yalnızca `isNewTemplate`), `template-readiness.test.ts`,
  `assistant-wizard.test.tsx`; arka uç `tests/modules/studio/test_assistants_catalog.py` (gerçek `catalog/` dizinini
  yükler), `test_template_catalog.py`, `tests/portal_api/api/{test_assistants_api,test_eval_setup,test_ops_api}.py`.
  E2E: `e2e/assistants.spec.ts` :20, :147–168 (8 kart, `from=template`, `hr-policy` seçimi), `e2e/evaluations.spec.ts`
  :11 (katalogdan "Doküman asistanı" kullanır); API'yle `template_slug: general-document` kuran E2E'ler etkilenmez.
- **Değerlendirme:** `evals/assistants/hr-policy.yaml`, `make eval-setup t=hr-policy` (`ops_api/wiring/eval_setup.py`
  `_templates` yolundan) — gizlemeden etkilenmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Sağdan panel | shadcn Sheet (`components/ui/sheet.tsx` var); `SidePanel` (S5: Sheet'in tek girişi) | `SidePanel` + `SidePanelFooter` (yapışkan eylem çubuğu hazır); Esc, odak tuzağı, odağın tetikleyiciye dönüşü Radix Dialog'dan — kod yok |
| Kart ızgarası, arama, çip | `Browse` (4 kullanıcı); yeni ızgara | `Browse`; araç çubuğu isteğe bağlı olur (≤ 6 şablonda gizli), öteki üç kullanıcı değişmez |
| Şablonu gizleme | dosyayı silme (asistan bağları kırılır); yanıtı süzme (yukarıdaki 5 tüketici bozulur); yanıtta `listed` alanı + seçim ekranında süzgeç | Sonuncusu (Y1); konsol şablonu için mevcut `FILE_ONLY` reddi yeniden kullanılır |
| "Nasıl çalışır" metni | `definition.workflow` satırları (modele yazılmış, skill kısa adı içerir: kullanıcı metni değil); yeni kart alanı | Yeni isteğe bağlı kart alanı (Y2); `workflow` değişmez |
| Yetenek adı | skill kısa adı; `useSkills()` (`/catalog/skills`, `platform.catalog.view` — üye de görür) | `useSkills()` başlığı, yoksa kısa ad |
| Kategori simgesi | üretilmiş görsel (`AssistantArt`, TL: resim yok); lucide sabit eşleme | Kategori → lucide simge sabit eşlemesi, bilinmeyen kategoride genel simge |
| Hazırlık | yeni kural; `useTemplateReadiness`, kart çipleri (`templateNeeds`) | İkisi aynen; kart ipucu `templateNeeds`'ten |

Yığın dışı kütüphane yok (`frontend/package.json`, `backend/pyproject.toml` bakıldı).

### Yönetici kararları (teknik; sonda TL'ye raporlanır)

| No | Konu | Karar (reddedilen) |
|---|---|---|
| Y1 | Gizleme yeri | YAML `listed: false` (varsayılan `true`); yanıt bütün şablonları `listed` alanıyla döner, Katalog ve Yeni asistan ızgarası `listed: false`'ı göstermez. (Reddedilen: `catalog()`'da süzme — ölçümde 5 tüketiciyi bozuyor.) Gizli şablon `?template=` ve API'yle kurulabilir (gizlilik değil, vitrin düzeni) |
| Y2 | Kart içeriği | İsteğe bağlı YAML alanları: `how_it_works` (en çok 8 satır; `text` ≤ 120, isteğe bağlı `note` ≤ 200, `optional` bool) ve `data_note` (≤ 300). Biçim dışı → `template_invalid` (sessiz düşme yok, `_check_plan` deseni). Konsol şablonunda da serbest (kart bilgisi) |
| Y3 | Operatör şablonu | `listed` yalnızca dosya kataloğunda: konsol yüklemesi `FILE_ONLY`'ye eklenen `listed`'i reddeder; operatörün gizleme aracı bugünkü **Geri çek** (withdrawn) |
| Y4 | Sürüm | 9 YAML'da `version` artmaz: tanım değişmiyor, "şablonda vN" bildirimi tetiklenmez |
| Y5 | Süzgeç / sıralama | Arama + kategori çipleri yalnızca > 6 şablonda (adlı sabit); "Göster" süzgeci ve "Yeniye göre" sıralama kalkar (ad sırası); operatör şablonunun "Yeni" rozeti kalır |
| Y6 | Arama parametresi | `from` yalnızca `blank`; eski `from=template` `.catch` ile tek ekrana düşer; `template`, `step` aynen |

### Modül ve sözleşme (§2)

- **studio (sözleşme, ekleme):** `Template` + `listed: bool = True`, `how_it_works: tuple[…] = ()`, `data_note: str = ""`;
  `parse_template` doğrular; `catalog()` / `templates()` / `_templates`, oluşturma, güncelleme, eval-setup değişmez.
- **Şema (ekleme, ADR-098 ek 2):** `TemplateOut` + `listed: bool | None = None`, `how_it_works: list[{text, note,
  optional}] | None = None`, `data_note: str | None = None` → üretilen tiplerde `?:`. **Daraltılmayacak, çünkü** ön yüz
  `listed !== false` ve boş alanı "yok" diye okur; daraltma yalnızca test fikstürü değişikliği getirir. Portal ve
  operatör şeması aynı sınıf (iki `openapi.json`, iki `*.gen.ts`). Dış (`/v1`) yüzey yok.
- **Ön yüz:** yalnızca `features/assistants`, `components/shared/browse`, `lib/storage.ts`, rota `assistants/new.tsx`,
  `locales/en`; enum yok (`enum-maps` etkilenmez).

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici | Adım |
|---|---|---|
| `Template` yeni alanları (ekleme) | studio içi; `apps/portal_api/api/studio/{assistants,lifecycle}.py` (`TemplateOut.model_validate`), `apps/ops_api/api/templates.py` | 1 |
| `TemplateOut` yeni alanları (ekleme) | `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` (bağlı dosya), docs/03 :675, `test_openapi_contract.py`; ön yüz fikstürleri isteğe bağlı alanla kırılmaz | 1 |
| `FILE_ONLY` + `listed` | konsol taslak / yayım (`test_template_catalog.py`, `test_ops_api.py`), `catalog/README.md` › Konsoldan yayım | 1 |
| 8 YAML `listed: false`, zafiyet kart metni | `test_assistants_catalog.py` (gerçek dizin), eval-setup (`test_eval_setup.py`), `evals/assistants` (danışma: tanım değişmez) | 2 |
| `template-picker.tsx` bölünmesi (davranışsız) | `routes/_app/assistants/new.tsx`, `template-catalog.tsx`, `routes/ops/templates/$slug.tsx` (`TemplatePreview`), `template-picker.test.ts` | 3 |
| `Browse` araç çubuğu isteğe bağlı | `features/{skills,mcp,models}` kullanımı değişmez (`browse.test.tsx`) | 4 |
| `STORAGE_KEYS.catalogShow` / `catalogSort` silinir | yalnızca `template-picker.tsx` (`git grep -n "catalogShow\|catalogSort" -- frontend/src`) | 4 |
| Panel içeriği (`TemplatePreview`) | operatör konsolu önizlemesi aynı içeriği eylemsiz gösterir | 4 |
| `from` parametresi daralır, `StartChooser` / ara adım kalkar | `new.tsx` `onChangeStart`, `routeTree.gen.ts` (`vite build`), `e2e/assistants.spec.ts` :147–168 | 5, 6 |
| Katalog ızgarası 1 kart | `e2e/assistants.spec.ts` :20 (8 kart), `e2e/evaluations.spec.ts` :11 (katalogdan Doküman asistanı) | 6 |
| Ekran metni | docs/10 › Katalog (:283–300) ve Yeni asistan (:360–370), `locales/en` | 5 |

### Adımlar (adım başına commit)

| # | Sahip | İş | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 1 | platform-engineer | `Template` alanları, `parse_template` doğrulaması, `FILE_ONLY` + `listed`, `TemplateOut` isteğe bağlı alanları, `npm run gen:api`, docs/03 alan listesi, docs/07 › Şablon ve çatallama notu, `catalog/README.md` alan notu | `modules/studio/{contract,domain,services}`, `apps/shared/api/templates.py`, bağlı dosyalar | `tests/modules/studio`: `listed` varsayılanı ve biçim hatası, `how_it_works` / `data_note` sınır ve biçim; `test_template_catalog.py`: konsolda `listed` reddi; `test_assistants_api.py`: yanıt gizli şablonu `listed: false` ile döner, gizli şablondan oluşturma 201; `test_ops_api.py` kart alanları; `test_openapi_contract.py`; commit'te ön yüz `tsc -b`, `i18n-keys` + `enum-maps` yeşil |
| 2 | platform-engineer (danış: ai-quality) | 8 YAML'a `listed: false`; zafiyet YAML'ına maketteki "Nasıl çalışır" ve veri notu; `version` aynı | `catalog/*.yaml` | `test_assistants_catalog.py`: gerçek katalogda listelenen yalnızca `vulnerability-impact-analysis`, 9 şablon yüklenir; `test_eval_setup.py` gizli `hr-policy` ile kurulur |
| 3 | frontend-engineer | Davranışsız bölme: başlangıç seçimi, ara adım, tarayıcı, önizleme kendi dosyalarına | `features/assistants/components/` | mevcut testler aynen; `tsc -b` |
| 4 | frontend-engineer | Resimsiz kart, "Yakında" kartı, > 6 eşiği, `listed` süzgeci, sağdan panel ve eylemleri (katalog iki eylem / üye metni), `Browse` araç çubuğu isteğe bağlı, kullanılmayan depolama anahtarları, katalog sayfa açıklaması | `features/assistants`, `components/shared/browse`, `lib/storage.ts`, `routes/_app/assistants/catalog.tsx` | `renderRoute` / vitest: kart (rozet, ≤ 4 çip + "+N", ipucu), gizli şablon görünmez, tek şablonda "Yakında", ≤ 6'da arama yok / 7'de var ve kategori süzer, panel açılır, bütün örnek sorular, Esc kapatır ve odak karta döner, yöneticide iki eylem, üyede metin; `browse.test.tsx` |
| 5 | frontend-engineer | Yeni asistan tek ekran ("Sıfırdan başla" + ızgara, panelde tek "Bu şablonla devam et"), `from` daraltma, `vite build`; docs/10 iki paragraf (eski parametre adları dahil); `locales/en`; 1440 / 390, açık / koyu ekran görüntüsü | `routes/_app/assistants/new.tsx`, `features/assistants`, `docs/10`, `locales/en` | vitest: tek ekran, panelde tek eylem ve `?template=` yönlendirmesi, eski `from=template` aynı ekran, `?template=<gizli>` sihirbazı açar; `assistant-wizard.test.tsx` |
| 6 | test-engineer | E2E: katalog 1 kart + "Yakında", tek ekran akışı (zafiyet şablonu), değerlendirme testi API'yle ya da `?template=general-document` derin bağlantısıyla kurulum; koşu yalnızca TL isterse | `frontend/e2e/{assistants,evaluations}.spec.ts` | `tsc -b`, prettier |
| 7 | TL | Yerelde ve sunucuda ekrana bakış; dağıtım `update.sh` (göç yok; portal-api ve ops-api katalogu açılışta okur) | — | — |

Her ön yüz adımında `npx vitest run src/features/assistants src/components/shared/browse`, kural testleri
(`architecture`, `code-standard`, `i18n-keys`), `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`;
arka uç adımında `uv run pytest -q tests/modules/studio tests/contracts/studio tests/portal_api/api/test_assistants_api.py
tests/portal_api/api/test_eval_setup.py tests/portal_api/api/test_ops_api.py tests/test_openapi_contract.py
tests/test_architecture.py`, iki ruff; tam koşu teslimden önce bir kez.

### Doğrulama

Kabul 1: arka uç testleri (gizli şablonla oluşturma, eval-setup) + vitest (ızgarada yalnızca listelenen); `SetupStrip`
ve görev önerisi gizli şablonda veri bulur (yanıt süzülmez). Kabul 2–5: vitest ve ekran görüntüsü. Klavye: kart
düğme, Enter / Space açar; panel Radix Dialog (Esc, odak tuzağı, dönüş); `prefers-reduced-motion` ve design-dna
tokenleri; 390 px'te yatay kaydırma yok. `git diff` göç dizini boş.

### İzleme

| İstek | Madde |
|---|---|
| "şablonların tasarımı da kötü" + "tasarımını düzeltelim oranın önce" | Kabul 2–5; adım 3–5 |
| "Şimdilik orada sadece zaafiyet analizi olsun. Sonra yaptıkça ekleriz" | Kabul 1; Y1, Y3, Y4; adım 1–2 (silinmez, `listed`) |
| "gerçek iyi asistanlar koymak lazım" | Kapsam dışı (yeni şablonlar ayrı iş); "Yakında" kartı |
| "resme gerek yok … kartları tasarla ve tıkalyınca yandan panelde … detaylı bilgiler olsun" | Kabul 2, 3; Y2; adım 4 |
| "Tek düğme olsun" | Kabul 4 (Yeni asistan'da tek eylem); adım 5 |
