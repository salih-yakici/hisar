# SON — Son kapanış: kalan refactor borcunun tamamı tek planda (DZ6 dahil)

**Durum: sürüm 4 (2026-11-25). Sürüm 3 2. turda ŞARTLI UYGUN (`docs/denetim/2026-11-25-son-v3-tasarim.md`, anayasa incelemesi `docs/denetim/2026-11-25-son-anayasa-incelemesi-2.md`); iki tek satırlık şart işlendi (§ "Sürüm 3 → 4"), taslak `docs/planlar/SON-anayasa.md` sürüm 3; plan değiştiği için sürüm 3'ün kararı düştü, TL'ye gösterilir, yeni TL onaylı commit ve denetmen 3. tur bekliyor. Sürüm 2 @ 46ac1301 (TL onayı: 2026-11-25 — "Onaylıyorum (Önerilen)") ŞARTLI UYGUN:
tasarım kaydı `docs/denetim/2026-11-25-son-tasarim.md` (7 bulgu), anayasa incelemesi
`docs/denetim/2026-11-25-son-anayasa-incelemesi.md` (8 bulgu); şartlar ve öneriler işlendi (§ "Sürüm 2 → 3"). Anayasa
taslağı `docs/planlar/SON-anayasa.md` sürüm 2. Plan değiştiği için sürüm 2'nin kararı düştü (§10); TL'ye gösterilir,
yeni TL onaylı commit, denetmen tasarım kapısı ve anayasa incelemesi (2. tur) bekliyor. TL kararları (2026-11-25, aynen):
K1 "Tek paket geçiş (Önerilen)"; K2 "Sıfırla (Önerilen)"; K3–K5 "Hepsi kabul (Önerilen)"; K6 "sunumda güncelleme
yapmadım."; K7 "Özetleri de yenile (Önerilen)"; K8 "T1'i plandan çıkar (Önerilen)"; K9 "ADR'de dış sınır istisnası
(Önerilen)" (§ "TL kararları"). Önceki sürüm: sürüm 1 TL'ye sunuldu, commit'lenmedi.** TL onayı (sürüm 3): — (plan
commit'inde yazılır).

- **TL isteği (aynen, 2026-11-25):** "Hepsini tek planda topla ve tamamen kapatalım."
- **Süreç kuralları (yöneticinin aktardığı):** tek plan, tek tasarım kapısı, adım başı commit; hatlar paralel.
- **Yönetici kapanış yetkisinin kaynağı:** TL'nin sözüyle `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` kaydı
  (yönetici yazar ve A1'den önce commit'ler; taslak § "Ek: TL karar kaydı taslağı"). Yetki ADR-098 ek 5 madde 1'in
  sınırlarıyla ve **yalnızca A1 commit'inden sonra** kullanılır. Plan metnindeki aktarım tek başına yetki kaynağı
  değildir.
- **Plan adı:** görev `docs/planlar/SK.md` dedi. `SK.md` kapanmış bir plandır (şablon kataloğu, 2026-10-28; son commit
  ec21b8d7). Kapanmış plan tarihçedir, üzerine yazılmaz; bu plan `SON` (son kapanış) adını taşır.
- **Boyut:** XL. 2 anayasa adımı, 33 kod / belge adımı (K3: bölme yok; K6: F5 düştü; K8: T1 düştü; sürüm 3: T4
  eklendi), 1 commit'siz temizlik adımı.
  10 sahip: platform, agent, voice, integrations, rag, test, frontend, ai-quality, devops, public-api.
  İki sahibin göçü (voice, platform; sırayla). Yeni bağımlılık yok (K4: saplama paketi eklenmez). Dış API değişir (DZ6).
- **Sıra ve çakışma:** BK kapandı ve push edildi (HEAD feb5c6a3, `docs/denetim/2026-11-25-bk-teslim-2.md`). Bu plan
  şunları devralır: `docs/planlar/BK.md` › İleride (tamamı); BK teslim kaydı bulgu 2, 3 ve öneriler; DZ5 K4 (DZ6,
  envanter DZ5 12b); EN2 › İleride (`ROLES`); `claude/silly-goldstine-f7e11f` dalı (a0aa388b). Açık başka plan yok.
  RM ölçümü kapsam dışıdır, TL sunucuda koşar.

## Bugün (ölçüldü, HEAD feb5c6a3)

Ölçüm yöntemi: tüketici taramaları `ast.walk` ile (fonksiyon içi `ImportFrom`, `import x`, modül nesnesi içe aktarması,
dize sabitindeki yol dahil; `backend`, `evals`, `infra` altındaki bütün `*.py`); `setattr` / `monkeypatch` hedefleri
`grep`; `.claude` başvuruları `git grep`; türetilen dosyalar `scripts.db_roles` işlevleriyle bellekte.

### 1. DZ6: dış `/v1` API'ye ve model çıktısına değen Türkçe değerler (envanter DZ5 12b + ölçümde çıkan iki küme)

| Küme | Bugünkü değer → önerilen | Dış yüzey | Saklama | Kod yerleri (ürün) |
|---|---|---|---|---|
| Ses kimliği | `varsayilan` → `default` | `POST /v1/audio/speech` `voice` varsayılanı; `GET /v1/audio/voices` `id`; docs/03:1669, :1692 örnek istemci | `assistants.definition` / `assistant_versions.definition` (`voice.voice`; sürüm satırı `assistant_versions_immutable` tetikleyicisiyle değişmez, göç 0036); `voice_syntheses.voice` (kayıt); `eval_runs.fingerprint` dolaylı (aşağıda) | `voice/contract/core.py:28` `DEFAULT_VOICE`; `catalog/voices/varsayilan.yaml`; `studio/contract/definition.py:80,129`; `apps/shared/api/templates.py:45`; `infra/voice-agent/agent/session.py:73`; `inference/adapters/litellm_deployments.py:15` (yorum); ön yüz `lib/voice.ts:4` |
| Duygu | `olumlu / notr / olumsuz` → `positive / neutral / negative` | `/v1/audio/batches` `BatchItemOut.sentiment` (`str`), `results.csv`; portal `?sentiment=` (`Literal`), `CallStatsOut.sentiments` anahtarları, `WeekOut` **alan adları** `olumlu`, `notr`, `olumsuz` | `voice_batch_items.sentiment` CHECK (0088), `voice_calls.sentiment` CHECK (0092) | `voice/contract/batches.py:44`, `contract/calls.py:92–94` (`CallWeek` alanları), `adapters/pg_call_insights.py:132,165–167,198`, `services/batch_service.py:227`; **model çıktısı:** `domain/batches.py:81`, `domain/call_analysis.py:24–25` |
| Kontrol sonucu | `uydu / uymadi / gecersiz` → `met / not_met / not_applicable` | portal `CheckOut.result`, `?check_result=` (`Literal`, iki uç) | `voice_calls.checklist` JSONB `result` | `voice/contract/calls.py:18`, `adapters/pg_call_insights.py:192`, `domain/call_analysis.py:4–5,26–27,79–80,86,97`; `apps/portal_api/api/voice/calls.py:67,176,195,218` |
| **Tını (yeni bulgu)** | `kadin / erkek` → `female / male` | `GET /v1/audio/voices` `gender` (`voice/api/public.py:84`); portal `POST /voice/design` `gender` (`pattern="^(kadin\|erkek)$"`, `api/voice/design.py:35`), portal ses listeleri | `voice_profiles.gender` CHECK (0089) | `voice/contract/core.py:29` `VOICE_GENDERS`, `:42,233`; `services/design_service.py:80`; `catalog/voices/*.yaml`; `infra/scripts/preset-voices.py:35–44` |
| **Ses etiketi (yeni bulgu)** | `cagri_merkezi / duyuru / anlatim` → `call_center / announcement / narration` | `GET /v1/audio/voices` `tags` | yalnızca `catalog/voices/*.yaml` | `voice/contract/core.py:27` `VOICE_TAGS`, `domain/voices.py:40–42`; `infra/scripts/preset-voices.py` |

- **Tip durumu:** `BatchItemOut.sentiment`, `CallOut.sentiment`, `VoicePublic.gender`, `VoicePublic.tags` çıplak `str`
  (§4.2 "değer kümesi alanı çıplak `str` değil" kuralının kapsamına girmiyor: alan tipi `str | None`, yorumla
  belgelenmiş). Yalnızca portal `CheckOut.result` ve iki sorgu parametresi `Literal`.
- **Ön yüz tüketicileri (`git grep`):** `features/analytics/{calls.ts:18–22,117–119, components/call-detail.tsx:29–33,
  components/calls-list.tsx:22, components/voice-chart-parts.tsx:188}`, `features/voice/{api.ts:194,
  components/batch-status-parts.tsx:21–26, components/batch-detail-panel.tsx:104–105, components/tts-panel.tsx:21–26,
  components/voice-design-panel.tsx:28,132,141, components/voice-library-panel.tsx:175}`,
  `routes/_app/-analytics/{calls-page.tsx:59–63,252,297, calls-list-page.tsx:93,166–168}`, `lib/voice.ts:4`; testler
  `features/analytics/{calls.test.ts:49–50, components/calls.test.tsx:22,34–35,81}`, `features/assistants/schemas.test.ts:53,106`,
  `features/voice/examples.test.ts:9–13`, `lib/enum-map.test.ts:40–67` (yerel örnek değerler).
- **Kaldırma denemesi (`npm run enum-trial`):** `CheckOut.result=uydu` → 2 yer (`calls.test.tsx:34`,
  `calls-page.tsx:63`); `=uymadi` → 3 (`calls.test.tsx:35`, `calls-list-page.tsx:93`, `calls-page.tsx:63`);
  `=gecersiz` → 1 (`calls-page.tsx:63`). Duygu kümesi adlı şema değil (yalnızca sorgu parametresi kopyası), deneme
  uygulanamaz; iş listesi yukarıdaki `git grep`. Test dosyalarında bu kümelere `enumMap` satırı yok
  (`git grep -n "enumMap(checkOutResultAnyOf0Values\|enumMap(pathsVoiceCalls" -- 'frontend/src/**/*.test.*'` → 0).
- **Parmak izi kapsamı (sürüm 3'te plan zamanında ölçüldü; tasarım kaydı bulgu 1).** `studio/contract/definition.py:304`
  `fingerprint` = `canonical_digest({"definition": to_dict(), "collections": …})`; `VoiceChannel.to_dict` `voice`
  anahtarını her zaman yazar. Tanımdaki ses kimliği değişince aşağıdaki her kopya ve özet etkilenir:

  | Kopya / özet | Yer | Okuyan | Göç (P5) |
  |---|---|---|---|
  | Taslak tanımı | `assistants.definition` (0011) | taslak parmak izi okumada hesaplanır (`contract/records.py:63`) | `voice.voice` yeniden yazılır |
  | Sürüm tanımı | `assistant_versions.definition` (0036; `assistant_versions_immutable`) | çalışma, vitrin, `widens_write` | tetikleyici kapalıyken yeniden yazılır |
  | **Sürüm parmak izi sütunu** | `assistant_versions.fingerprint text NOT NULL` (0036:48); `pv.fingerprint AS published_fingerprint` (`studio/adapters/pg_assistants.py:20`) | `records.py:68` `has_unpublished_changes` (`published_fingerprint != draft_fingerprint`); `publishing.py:133,137,152` (`tested.fingerprint`); `evaluation_service.py:151` (`version_fingerprint`); `harness/services/task_gate.py:56` (`latest_done_matching(published_fingerprint)`), `:66` (`frozen["version"]`) | saklı değer eski tanımdan hesaplanana **tam eşitse** yeni tanımdan yeniden hesaplanır |
  | Değerlendirme özeti | `eval_runs.fingerprint` (0036:67; `pg_evals.py:142,234`) | yayın kuralı (`studio/domain/publish.py:46`), `task_gate.py:56` | eski taslak / sürüm özetine tam eşitse yenisine |
  | Değerlendirme taslak kopyası | `eval_runs.draft` jsonb `{"definition", "collection_ids"}` (`evaluation_service.py:145–146`) | koşu ayrıntısı | `definition.voice.voice` yeniden yazılır; satırın `fingerprint`'i bu kopyadan hesaplanana eşitse yenisine |
  | Bekleyen dört göz: yayın | `change_requests` (`assistant_publish`, `fingerprint` = taslak özeti, `publishing.py:107`; `require_fresh` `domain/publish.py:77–80`) | onay anı | **K7:** `status = 'pending'` satırında saklı özet eski taslak özetine tam eşitse yenisine |
  | Bekleyen dört göz: görev otonomisi | `change_requests` (`task_autonomy`, `fingerprint = digest(frozen)` — işlev `modules.platform.contract.digest` (`platform/contract/core.py:280`), `frozen["version"]` = yayın özeti; `harness/services/task_autonomy.py:71–72,85`) | onay anı (`change_request_stale` 409) | **K7:** `payload.version` eski yayın özetine eşitse yenisine; `fingerprint` yeniden kurulan `frozen`'ın `digest`'ine (yalnızca saklı değer eski `frozen`'dan hesaplanana tam eşitse) |
  | Etkilenmeyenler | `assistant_promote` (`fingerprint` = `"<test>:<prod>"` işaretçisi, `publishing.py:157–160`); arşiv isteği (`archive.py:111–113`, tanım içermez); `mcp_write_tools`, `skill_publish`, `tool_rules`, `publish_rules` (tanım içermez); `catalog_template_versions.document` (şablon belgesi `voice` yazmaz: `studio/domain/template_export.py:48–66`; yine de göç `document->'voice'->>'voice'` varsa aynı kuralla çevirir) | — | — |

  Tablolar RLS + FORCE: göç kurum kurum `tenant_directory`'den yürür (emsal `0076_english_tool_names.py:7–8`).
  0076 yayınlı sürümlere dokunmamış ve "yayınlanmamış değişiklik" görünmesini kabul etmişti; SON K1 / K7 bunu istemiyor.
- **Değişmez sürüm emsali:** `migrations/versions/0081_run_cancelled.py:31–34` göç içinde
  `DISABLE TRIGGER runs_finished_immutable` → `UPDATE` → `ENABLE`. Göçte uygulama kodu içe aktarma emsali:
  `0036_assistant_versions.py:20` (`from modules.studio.contract import Definition, fingerprint`).
- **Dış sözleşme kuralı bugün:** §17 satır 12 açık; ADR-095 geçici uygulaması: docs/03 `### Hata kodu değişiklikleri`
  (docs/03:2210) sürüm notu sayılır, eski kod için eşanlamlı dönüş tutulmaz. Değer değişikliği için kural yok.
- **`.claude` başvuruları (sürüm 3 taraması):** `public-api-engineer.md:163` `catalog/voices/varsayilan.yaml` yolu
  (`test_paths_exist` denetler; V3 yeniden adlandırınca yol aynı commit'te güncellenir); `public-api-engineer.md:161–168`
  ve `voice-engineer.md:126–128` DZ6'yı "geçmedi / DZ6 planı olmadan değiştirme" diye anlatır (A2);
  "Hata kodu değişiklikleri" adı: `planner.md:106`, `public-api-engineer.md:3,32,111,123`, `review-format/SKILL.md:87`
  (X1'de, metin A1'de onaylı).
- **Backend test tüketicileri, sahibiyle (tasarım kaydı bulgu 5; `git grep` değerler):**

  | Sahip | Dosyalar | Adım |
  |---|---|---|
  | voice-engineer | `tests/contracts/voice/{fakes/call_insights,test_batches,test_call_insights,test_calls,test_design,test_syntheses}.py`, `tests/modules/voice/{test_batch_rules,test_call_analysis,test_engines,test_library_use,test_preset_voices,test_speech_api,test_voice_domain,test_watermark_use}.py`, `tests/portal_api/api/test_voice_{calls,design,detect,studio}_api.py` | V3, V4 |
  | platform-engineer | `tests/modules/studio/test_dependencies.py:105`, `tests/portal_api/api/test_assistant_levels_api.py:210` | P5 (V3 bunları kırmaz: studio yalnızca kurum seslerinin kitlesini denetler, `domain/dependencies.py:82–85`; bilinmeyen kimlik uyarı üretmez) |
  | test-engineer | `tests/fixtures/db.py:233` (`voice_syntheses` tohum satırı `'varsayilan'`; sütunda CHECK yok) | T4 |
  | (DZ6 dışı) | `tests/portal_api/api/test_auth_api.py:216`, `test_users_api.py:84` (`"gecersiz"` geçersiz girdi örneği, değer kümesi değil) | — |

### 2. `features/users/roles.ts` `ROLES`

- `ROLES: { value: Role; … }[]` elle dizi (`roles.ts:9`); yeni rolde derleme kırılmaz (EN2 › İleride). Üretilen dizi
  `roleValues` (`api-types.gen.ts:19869`). Tüketiciler: `features/users/components/{role-groups-fields,user-detail-sheet,
  users-panel,users-table}.tsx`, `schemas.test.ts`.
- **Yeni bulgu:** `features/analytics/components/users-panel.tsx:29` aynı etiketlerin ikinci elle kopyası
  (`Record<string, string>`, `owner` / `admin` / `member` anahtarlı). Özellikler birbirini içe aktaramaz (§4.1);
  `architecture.test.ts:168` `ROLE_ALLOWLIST` yalnızca eşitlik karşılaştırmasını sayar (`test/rules/layers.ts:212–218`),
  anahtar kopyasını görmez. §4.2 tablo satırı ve `frontend-gates`:148 / `review-format`:77 ifadesi ("rol adı
  değişmezi yalnızca `roles.ts`'te") ile §7.18 metni ("yalnızca `roles.ts`'te **karşılaştırılır**") arasında kapsam
  farkı var (K5 c).

### 3. İzsiz eski `noqa` girdileri

`git grep -n noqa -- '*.py'` içinden `DZ2 taban (ADR-094)` ve `izin (ADR-094)` etiketliler hariç 265 satır; satır sonunda
gerekçe metni olmayan ("çıplak") 242.

| Kapsam | Kod → sayı | Yerler | Sahip |
|---|---|---|---|
| BK K14 listesi (CI ruff kapsamı, test dışı) | E402 76 | `evals/` 15 betikte `sys.path.insert` sonrası içe aktarma (`patterns` 43, `harness.py` 8, `search` 9, `harness` 7, `guardrails` 5, `tools` 4) | ai-quality |
| | F403 4 | `modules/voice/contract/__init__.py:4,5,7,9` (yıldızlı içe aktarma; `core.py` ve `batches.py`'de `__all__` yok, yani `datetime`, `dataclass`, `ApiKeyIdentity`, `AudioStream`, `VOICE_APP` … de dışa açık) | voice-engineer |
| | E731 3 | `evals/voice` 1, `infra/env_secrets.py:71`, `infra/gpu/smoke.py:118` | ai-quality, devops |
| | E501 2 | `harness/services/run_service.py:374` (satır), `studio/adapters/avatar_icons.py:1` (dosya düzeyi, SVG yol verisi) | agent, platform |
| | ASYNC240 1 | `evals/harness.py:108` | ai-quality |
| | BLE001 1 | `infra/voice-agent/agent/services.py:332` (gerekçeli; ama voice-agent ruff yapılandırması `BLE` ve `RUF100` seçmiyor: `infra/voice-agent/pyproject.toml:35`, yani bastırma ölü metin, kural etkin değil) | voice-engineer |
| **Ölçümde çıkan (K5 a)** | F401 108 | `tests/contracts/<m>/fakes/__init__.py` yeniden dışa aktarımı (platform 27, studio 12, harness 12, voice 11, connections 9, conversations 8, inference 8, knowledge 8, sandbox 5, core 3, evaluation 2, marketplace 2) + `tests/contracts/world.py:46` | modül sahipleri, test-engineer |
| | F811 27 | `tests/portal_api/api/test_task_{autonomy 8, full_autonomy 7, triggers 6, result_email 4}_api.py`, `test_action_approvals_api.py` 1, `tests/live/test_assistant_health_live.py` 1. Kaynak: başka test modülünden içe aktarılan fikstür (`scheduler`, `tenant_key`; o satırlar gerekçeli F401) | agent, test-engineer |
| | E402 4 | `tests/modules/harness/test_agent_runner.py:859,1448`, `test_runs.py:521–522` | agent |
| | E731 10 | testlerde lambda ataması (sandbox 1, voice fakes 1, db 1, conversations 2, harness 1, knowledge 2, portal_api ops 1, tasks 1) | ilgili sahipler |
| | E402 9 | `catalog/skills/pdf-report/scripts/report.py:23–31` (`matplotlib.use("Agg")` sonrası; `catalog/` CI ruff kapsamında değil) | agent |

### 4. 390–394 satır arası beş dosya (K3)

| Dosya | Satır | İç yapı (ölçüldü) | Tüketici |
|---|---|---|---|
| `modules/voice/contract/core.py` | 394 | Ses, döküm, seslendirme, sözlük, kurum sesi / rıza / tasarım (203–356), `Speech` | yalnızca `contract/__init__.py` (yıldız) |
| `modules/harness/services/tool_middleware.py` | 393 | `ToolTrace`, `ToolRules`, `ToolSteps` (308–377), `RecordedAnswers` (378–393) ve yardımcılar | 10 harness dosyası + 3 test, hepsi agent-engineer |
| `modules/connections/services/mcp_service.py` | 392 | Tek sınıf `McpService` (51–382, 332 satır) | ops `wiring/tenants.py`, portal `wiring/connections.py`, iki iş akışı, platform `ops_console.py`, 6 test dosyası |
| `hisar_core/durable.py` | 392 | istemci, kiracı veri kaynağı, `launch` / `run_worker`, `DbosRetention` (329–348), `JobsCollector` (352–387) | 23 modül nesnesi içe aktarması (`durable.make_client` 19, `launch` / `shutdown` 10, `run_worker` 6 …); `monkeypatch.setattr(durable, "launch" / "shutdown")` (`tests/core/test_run_worker.py:32–33`); `CORE_INFRA` (`tests/test_modules.py:52`), `SERVICES_DENIED_CORE` önek eşlemesi (`tests/arch_rules.py:32,115`) |
| `modules/harness/services/harness.py` | 390 | araç fabrikaları, `HisarMiddleware`, cevap denetimleri (148–219) | 5 harness dosyası, `apps/agent_service/dependencies.py`, 6 test dosyası |

300 satır üstü: backend 20, ön yüz 24 dosya. 395 ve üstü dosya yok.

### 5. `as` bastırma tabanı (`frontend/eslint-suppressions.json`)

- 107 girdi, 75 dosya, tek kural `@typescript-eslint/no-unsafe-type-assertion`. Dağılım: `lib` 23, `features/mcp` 19,
  `components` 14 (3'ü `components/ui/`: `sidebar.tsx:173,568`, `sonner.tsx:20`; shadcn kodu, elle düzenlenmez),
  `routes` 13, `features/analytics` 11, kalan 15 özellik 27.
- Sınıflandırma (bastırma dosyası boş verilerek `eslint src -f json`, 11,7 sn):

  | Sınıf | Yer | Düzeltme (kurulu yığınla) |
  |---|---|---|
  | `useWatch({ control }) as FormValues` | 11 | react-hook-form 7.89 `useWatch({ control, compute })` aşırı yüklemesi `TFieldValues` verir (`node_modules/react-hook-form/dist/useWatch.d.ts:21–27`) |
  | Seçim / giriş değeri → birleşim (`v as X`, `e.target.value as X`) | 26 | değer kümesinde tip yüklemli denetim (`lib/sso.ts` / `lib/lookup.ts` deseni); 26 kullanıcılı tek yardımcı |
  | `Object.keys(x) as K[]`, `Object.fromEntries(...) as Record` | 11 | değer dizisinden yürümek ya da tipli anahtar yardımcısı |
  | `z.enum` için demet (`ids as [string, ...string[]]`) | 4 | kaynak dizide `as const` (güvenli) |
  | Boş olabilir sayı / dize (`x as number`) | 11 | daraltma, erken dönüş |
  | `call.sentiment as keyof typeof MOOD_TONE` | 3 | DZ6'da `enumMap` + `lookup` (F3) |
  | Bilinmeyen JSON / yük (`JSON.parse(...) as T`, `payload as Partial<ApiErrorBody>`, `as PlanItem[]` …) | 27 | zod şeması ya da tip yüklemi |
  | Genel sınır (`api-client.ts` `payload as T` ×2, `undefined as T`, `event as unknown as T`; `enum-map.ts:12`; `i18n.ts:14`; `format.ts:19,26`; `voice-call/transport.ts` 4) | 11 | bir kısmı düzeltilir (`format.ts` ayrı önbellek, `transport.ts:132,281`); kalan ≤ 8 gerekçeli izin |
  | `components/ui/` | 3 | yapılandırmayla kural dışı (shadcn) |

- Maliyet ölçüsü: ~96 yer kodla düzeltilir, ~4 dosya grubu. Lint süresi değişmez.

### 6. `pyright_standard` (4 dosya; TL 2026-11-23 "Standart kipte kalsın", BK K6)

Strict ölçümü (pyright 1.1.414, `tools/pyright`, oturum geçici dizininde yapılandırma; depo değişmedi):

| Dosya | Strict hatası | Kaynak | Kapanabilir mi |
|---|---|---|---|
| `modules/studio/adapters/avatar_image.py` | 1 | `:38` `Image.resize` tipi kısmen bilinmiyor (numpy kurulu değil) | **Evet.** Pillow'un kendi `ImageOps.fit(frame, size, Resampling.LANCZOS)` işlevi (ortadan kare kırp + boyutla, bugünkü elle hesap) strict'te 0 hata (geçici dizinde ölçüldü) |
| `harness/adapters/simple_eval_calculator.py` | 4 | `reportMissingTypeStubs` (`simpleeval` 1.0.8, `py.typed` yok, tek dosya modül) | Saplama yayımlanmıyor; hayır |
| `hisar_core/objectstore.py` | 9 | aiobotocore 3.9.2 / botocore (`py.typed` yok) | Yalnızca yeni tip saplama bağımlılığıyla (`types-aiobotocore-s3`, `botocore-stubs`; TL) |
| `sandbox/adapters/k8s_cluster.py` | 155 | kubernetes_asyncio 33.3.0 (`py.typed` yok) | Hayır |

### 7. Küçük işler

| Kalem | Ölçüm |
|---|---|
| `DEFAULT_TIMEZONE` | `hisar_core/config.py:125` `default_timezone: str = "Europe/Istanbul"`, doğrulama yok; yanlış ad ilk saat dilimi kullanımında `ZoneInfoNotFoundError` verir. Kurumun dilimi `modules/platform/domain/timezones.py` `clean_timezone` ile doğrulanıyor (B6 gereği `hisar_core` onu kullanamaz) |
| Süreç saatinden gün | ürün kodunda `date.today()` 3: `apps/ops_api/api/ops.py:186,192` (LiteLLM takım günleri, `ops_console.py:68–98`; K2 BK: UTC), `apps/portal_api/api/voice/calls.py:156` (`_range` varsayılan bitiş; aynı uçta kurum dilimi `tenant_timezone` zaten okunuyor). Ruff `DTZ` (flake8-datetimez, kurulu ruff 0.16.10) seçilse: ürün 3, test 11, evals 22, infra 1 (K5 b) |
| `PortalSettings` belge dizesi | `hisar_core/config.py:7–10`: "PortalSettings … LiteLLM master key" yanlış (anahtar `litellm-admin`'de, SG F1); liste 11 ayar sınıfının 4'ünü sayıyor |
| harness contract `__all__` kayması | Bugün kayma yok (yedi sözleşme paketinde `__all__` = içe aktarılan adlar, `ast` ölçümü). İki yön de kurulu araçlarla yakalanıyor (geçici dizinde denendi): içe aktarılıp `__all__`'da olmayan ad → ruff F401 ("consider adding to `__all__`"); `__all__`'da olup modülde olmayan ad → pyright strict `reportUnsupportedDunderAll` (hata; bütün `modules/*/contract` strict). Ruff F822 `__init__.py`'de bu yönü raporlamıyor (`ruff rule F822`: önizleme). **Kod gerekmez** |
| `build_webhook_deliverer` | `apps/agent_service/wiring/infra.py:111`; `webhook_worker.py:14` bu dosyayı içe aktardığı için webhook-worker'ın import grafiği sandbox, pazaryeri, studio bağdaştırıcılarını da yürüyor. Türetme bugün `webhook-worker = ["harness", "marketplace", "platform", "studio"]`; teslimci ayrı dosyaya inince `["harness", "platform"]` (bellekte `scripts.db_roles.reachable` + `modules_of` ile ölçüldü). `AppState` de `infra.py`'de: yeni dosya onu içe aktarırsa grafik geri gelir |
| `scripts/db_roles` ops-api | `ENTRIES["ops-api"] = "apps.ops_api.main"`; CLI (`apps.ops_api.cli`) aynı kullanıcıyla koşar. `main ∪ cli` türetmesi bugün `main`'le aynı küme (ölçüldü): `db-roles.toml` değişmez, kural ileriye dönük |
| `tables_in` tek algılayıcı (**K8: plandan çıktı**) | B2 için iki algılayıcı: `tests/test_modules.py:122` `tables_in` (tablo adı + `DYNAMIC_SQL`) ve `tests/arch_rules.py:62` `SHARED_SQL = ("text(", "SELECT ")` dize araması (`shared_sql`, `test_architecture.py:363`). Üçüncü kopya `scripts/db_roles.py:98` (`SQL.findall` + `DYNAMIC_SQL`, `tables_in`'in `DYNAMIC` iddiası olmadan). Denetmen önerisi: `docs/denetim/2026-11-25-bk-v5-tasarim.md:26` |
| Birlikte koşunca kırılan iki test | `uv run pytest -q tests/db tests/contracts/conversations` → 2 başarısız (yeniden üretildi): `test_question_insights.py::test_settings_enabled_per_tenant[postgres]` (`enabled()` False bekliyor), `test_tables.py::test_feedback_counts[postgres]` (`general-assistant` (1, 2) ≠ (1, 1)). Kök neden: sözleşme testinin Postgres tarafı `tests/db` ile aynı oturum kurumlarını (`tenants` fikstürü, acme / globex) kullanıyor; `tests/db` acme'de geri bildirim ve soru içgörüsü ayarı bırakıyor (`tests/db/test_general_assistant.py:63–130` …) |
| Eski hata kodu adları | `frontend/src/lib/errors-connections.ts:53–54`, `errors.test.ts:22–23` (`OTHER_CODES`), `features/mcp/components/mcp-panel/connect-form.tsx:70–71`, `connect-form.test.tsx:84`. Silme koşulu: sunucu DZ4'lü sürümle güncellendi (K6) |

### 8. Anayasa boşlukları (BK teslim kaydı bulgu 2; TL 2026-11-25)

- `infra/openbao/db-roles.toml` koddan türetilir (`python -m scripts.db_roles toml`;
  `tests/test_openbao_config.py::test_db_roles_file_matches_code` eşitlik ister) ama ADR-098 kapalı listesinde değil.
  BK'de iki commit (86d1a5f2, 76891fa7) yanlış etiketle girdi.
- Tek seferlik TL istisnaları (`agent.py`, pyproject yorumu) "Bağlı dosya" etiketiyle yazıldı; ayrı satır yok.
- "Her commit reviewer" yerine "hat sonu toplu reviewer" ve "yönetici kapanış kararı" (TL 2026-11-25) team-workflow'da
  yok. **Çelişki:** ANAYASA §10 "TL'ye ulaşılamıyorsa iş durur; **yetki devri yoktur**". Yönetici kararı bu cümleye
  yazılı istisna olmadan uygulanamaz; A1 §10'a TL'nin yazılı yetkisiyle sınırlı istisnayı ekler.
- K19 (`.claude` yol güncellemesi) `docs/planlar/BK-anayasa-A1-ek1.md` § 0'da "BK'de" diye sınırlı; kalıcı kural değil.

### 9. Arq belge kalıntıları (a0aa388b'ye göre, bugünkü main'de yeniden doğrulandı)

| Belge | Satır (bugün) | Durum | Bugünkü gerçek (kaynak) |
|---|---|---|---|
| docs/01 | :22 "Asenkron doküman işleme (Arq)" | eski | DBOS işçisi, `ingest` kuyruğu (`apps/ingest_worker/main.py:35`) |
| docs/03 | :763 "portal-api içindeki Arq işçisi, `arq:eval`" | eski | DBOS, `evaluation.eval` kuyruğu / iş akışı (`evaluation/contract/core.py:19`; a0aa388b'deki `eval` / `studio.eval` adları da artık yanlış) |
| docs/03 | :760–761 "Kurtarma: … 5 dakikada bir … (Redis yeniden başlarsa …)" | **eski (yeni bulgu)** | kurtarma DBOS'un (§15.15) |
| docs/04 | :39 `uv run arq ingest_worker.WorkerSettings` | eski | `python -m apps.ingest_worker.main` (`infra/compose.yml:1177`) |
| docs/04 | :37 `uvicorn rag_service.main:app` | **eski (yeni bulgu)** | `apps.rag_service.main` |
| docs/11 | :255 "Arq `max_jobs=1`" | eski | DBOS kuyruğu `global_concurrency` = `concurrent_ingest_jobs` (`infra/limits.toml:7`) |
| docs/18 | :289 Redis `ingest` kullanıcısı | eski | Redis'te `ingest` kullanıcısı yok (`infra/compose.yml:110–129`) |
| docs/18 | Redis tablosu | **eksik (yeni bulgu)** | `voiceagent` kullanıcısı tabloda yok (`compose.yml:123–124`; docs/18:384 parolasını anıyor) |

docs/19:186 ve docs/20 tarihçe satırlarıdır, dokunulmaz. Çalışma kopyası `.claude/worktrees/silly-goldstine-f7e11f` @
a0aa388b temiz (`git status --short` boş); dalın `main`'e girmemiş tek commit'i a0aa388b. BK adım 22 öteki iki çalışma
kopyasını silmiş; bu kalmış.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| `__all__` / içe aktarma kayması | (a) yeni eşitlik testi; (b) `X as X` biçimine geçiş; (c) kurulu araçlar | (c). Ruff F401 bir yönü, pyright strict `reportUnsupportedDunderAll` öteki yönü zaten hata veriyor (geçici dizinde ölçüldü). Yeni kural ya da biçim değişikliği gereksiz (§4.2.7) |
| `evals/` E402 (76) | (a) her satıra gerekçe; (b) `per-file-ignores` `"../evals/**" = ["E402"]` (denendi: 76 `noqa` RUF100'le "kullanılmıyor" olur); (c) Python'un kendi `PYTHONPATH`'i: Makefile `PYTHONPATH=.:../evals`, betiklerden `sys.path.insert` kalkar | (c). Kök neden `sys.path` değiştirme; (a) ve (b) belirtiyi gizler. `tests/test_evals_import.py` yolları zaten kendisi ekler. Betik doğrudan koşturulursa `PYTHONPATH` gerekir: README'lere yazılır |
| `report.py` E402 | `matplotlib.use("Agg")` sonrası içe aktarma; `MPLBACKEND` ortam değişkeni; `pyplot.switch_backend("Agg")` | `plt.switch_backend("Agg")` (matplotlib'in kendi API'si): içe aktarmalar dosya başına, arka uç ilk çizimden önce seçilir; ortam değişkeni sandbox imajına bağımlılık getirirdi |
| `voice/contract` F403 | yıldız + `noqa`; açık liste + `__all__` (platform / harness emsali); `X as X` (connections emsali) | Açık liste + `__all__`: modül içinde aynı biçim (harness, platform, studio); kayma kurulu araçlarla yakalanır (yukarıda) |
| Test sahtelerinin yeniden dışa aktarımı (F401 108) | `noqa`; `__all__`; `X as X` | `X as X`: testler pyright kapsamında değil (§15.33), `__all__` kaymasını yalnızca F401 yakalar; tek liste kaymayı imkânsız kılar (ruff'ın önerdiği "redundant alias") |
| Başka test modülünden fikstür (F811 27) | `noqa`; fikstürü `conftest.py`'ye almak (pytest'in kendi paylaşım mekanizması) | `conftest.py` |
| Süreç saatinden gün | elle `git grep`; ruff `DTZ` (flake8-datetimez; `DTZ011 date.today`, `DTZ005 datetime.now()` dilimsiz, `DTZ001`) | ruff `DTZ` (kurulu): yeni `date.today()` CI'da kırılır (K5 b). Ürün düzeltmesi `apps/shared/views/days.py` `tenant_today` (kurum günü) ve `datetime.now(UTC).date()` (LiteLLM UTC günleri) |
| `DEFAULT_TIMEZONE` doğrulaması | pydantic-extra-types `TimeZoneName` (yığında yok, `backend/pyproject.toml`); stdlib `zoneinfo.available_timezones()` + pydantic `field_validator` | stdlib + `field_validator`: yeni bağımlılık yok; aynı stdlib kaynağı kurumun dilimini de doğruluyor |
| `avatar_image.py` strict | numpy kurmak (yığın dışı); `cast`; Pillow `ImageOps.fit` | `ImageOps.fit`: elle kırpma hesabının yerine kütüphanenin kendi işlevi (§6 madde 1), strict 0 hata |
| Kalan üç standart dosya | tip saplama paketleri (`types-aiobotocore-s3`, `botocore-stubs`: MIT, bakımlı; `simpleeval` ve `kubernetes_asyncio` için saplama yok); satır bastırma (TL 2026-11-23: yok) | Değişmez (K4); saplama yalnızca TL onayıyla ve yalnızca `objectstore.py`'yi kapatır |
| `as` sıfırlama | elle; react-hook-form `compute`; zod (yığında); tip yüklemli denetim | Kurulu yığın: RHF `compute`, zod, `lib/lookup.ts` deseni. Yeni yardımcı yalnızca ≥ 2 kullanıcıyla (değer kümesi yüklemi 26, anahtar yürüyücüsü 11) |
| ESLint `components/ui` | dosyaları elle düzeltmek (yasak, shadcn); toplu bastırmada bırakmak; kural bloğunda `ignores` | `ignores: ['src/components/ui/**']` (ESLint'in kendi yapılandırması; ön yüz kural testleri de `components/ui`'yi dışarıda tutar, ör. 400 satır kuralı) — ADR-094 eki (K2) |
| Webhook işçisinin rol daralması | elle `db-roles.toml`; import grafiğini daraltmak | Grafiği daraltmak (teslimci ayrı dosya, açık parametreler); dosya türetilir |
| Kurum sözleşme testlerinin yalıtımı | test sırasını sabitlemek (`pytest-order`, yığında yok); `tests/db`'ye temizlik; sözleşme Postgres tarafına kendi kurumları | Kendi kurumları (`tests/contracts/conftest.py`): iki takımın verisi ayrışır, sıraya bağlı değil |
| DZ6 değer göçü | okumada eşleme (eski → yeni, kalıcı geçiş kodu); veriyi göçle yeniden yazmak (DZ5 12a emsali, bakım penceresi ADR-096) | Göçle yeniden yazmak; okumada kalıcı eşleme yok. Dış istekteki eski ses kimliği bir sürüm eşanlamlı (§15 kaydıyla; K1) |
| Göçte parmak izi ve bağlı özetler | değerlendirmeyi / bekleyen istekleri bayat bırakmak (0076 emsali); göçte yeniden hesaplamak (`modules.studio.contract.fingerprint`, `modules.platform.contract.digest`, emsal 0036) | Yeniden hesaplamak; sürüm sütunu, değerlendirme özeti, değerlendirme taslağı ve bekleyen dört göz özetleri, yalnızca saklı değer eski tanımdan hesaplanana tam eşitse (K1, K7) |

## Tasarım

### İlke

- **Davranış aynı, dış yüzey aynı** — tek istisna DZ6 hattı (dış değer değişikliği, duyurulu) ve iki görünür düzeltme:
  ses çağrı listesinin varsayılan bitiş günü kurum gününe, ops kurum günleri UTC gününe oturur.
- **Taşınan her tanımın kapanışı plan zamanında ölçüldü** (Bugün § 4, § 7; K3 tablosu). Uygulayıcı adımın ilk işi
  olarak aynı taramayı HEAD'de yeniden koşar; sapma varsa durur (§10).
- **Kaynak adımı tüketicinin derlemesini kırmaz** (ADR-098 ek 2, ek 3). DZ6'da değer kümesi değişikliği ek 3 sırasıyla:
  ön yüz yeni satır → kaynak genişlet → ön yüz değişmez başvurular → kaynak daralt → ön yüz eski satırları sil.
- **`.claude` yolları:** kodu taşıyan / bölen commit, `test_agent_docs`'un denetlediği yol ve çapa başvurusunu aynı
  commit'te günceller (K19; A1 bunu kalıcı kural yapar). Bu planda dokunulan yollar için tarama sonucu her adımda.
- **Testler davranış ölçer;** beklenen değerler kaynaktan türetilir (enum üyeleri, `zoneinfo` ile hesaplanan gün,
  `scripts.db_roles.derive()`), sabit tam dizi yazılmaz. Yeni kural kırmızı örnekle sınanır.
- **A1 önce gelir (§10).** Yönetici kapanış kararı ve hat sonu toplu reviewer kuralı yalnızca A1'in TL onaylı
  commit'iyle yürürlüğe girer. **A1 commit'lenmeden yönetici kapanış kararı kullanılamaz;** o zamana kadar her karar
  TL'ye sorulur ve reviewer her commit'i inceler (bugünkü team-workflow). `TL istisnası:` satırı ve db-roles kapalı liste
  kalemi de A1'den önce kullanılamaz; bu yüzden G1 A1'e bağlıdır. Yetkinin kaynağı TL karar kaydıdır
  (`docs/denetim/2026-11-25-tl-karar-son-kapanis.md`); her kararı uygulayan commit `Yönetici kararı:` satırı taşır.
- **Sahipler arası zincirde reviewer (tasarım kaydı bulgu 4; ADR-098 ek 5 madde 2).** Başka sahibin adımının girdisi
  olan commit'te hat o noktada kapanır; reviewer o commit'i bağımlı adım başlamadan inceler, bulgu varsa aynı sahip
  düzeltme commit'i atar, bağımlı adım sonra başlar. SON'daki noktalar: **V3 → (reviewer) → P5, F2, O2**;
  **P5 → (reviewer) → F2**; **V4 → (reviewer) → F3, X1**; **F1 → (reviewer) → V3**; **O1 → (reviewer) → Q1**;
  **T3 → (reviewer) → G3**; **A1** (anayasa incelemesi) → A1'e bağlı adımlar.
- **Yama değildir:** planda geçiş kodu yalnızca DZ6'daki dış ses kimliği eşanlamlısıdır; §15'e kaldırma koşuluyla A1'de
  yazılır, kod ondan sonra gelir (§1.1).

### D1 — DZ6 (K1 önerisiyle)

1. **Sözleşme:** voice sözleşmesine dört `StrEnum` (`values.py`): `Sentiment`, `CheckResult`, `VoiceGender`,
   `VoiceTag`; `DEFAULT_VOICE = "default"`. Dış ve portal şemalarında çıplak `str` yerine bu tipler
   (`BatchItemOut.sentiment`, `CallOut.sentiment`, `VoicePublic.gender` / `tags`, portal `design.py` `gender`,
   `studio.py`, `library.py`), `Literal` tekrarları kalkar. Model çıktısı ayrıştırması (`call_analysis.py`,
   `batches.py`) enum değerleriyle; tanınmayan sonuç `not_applicable` / `None` (bugünkü davranış).
2. **Model talimatı:** talimat metni Türkçe kalır (§4.2.1), JSON değerleri İngilizce (`positive | neutral | negative`,
   `met | not_met | not_applicable`). ai-quality danışılır ve veto alanıdır; kalite ölçümü uygulama sonunda sunucuda
   güçlü modelle TL'nin koşusunda (yerelde ölçüm yok).
3. **Göçler (voice-engineer, göç başı):** N (genişlet + dönüştür): CHECK'ler eski ∪ yeni (`voice_batch_items`,
   `voice_calls` `sentiment`; `voice_profiles.gender`), veri `UPDATE … CASE`, `voice_calls.checklist` JSONB `result`
   eşlemesi, `voice_syntheses.voice` `varsayilan` → `default`. N+1 (daralt): CHECK yalnızca yeni küme. İkisi aynı bakım
   penceresinde (DZ5 12a ve göç 0108 / 0109 emsali); downgrade ters eşler.
4. **Göç (platform-engineer, voice'tan sonra; kapsam Bugün § 1 "Parmak izi kapsamı" tablosu):** kurum kurum
   (`tenant_directory`, RLS + FORCE):
   - `assistants.definition` ve `assistant_versions.definition` içinde `voice.voice = 'varsayilan'` → `'default'`; sürüm
     tablosunda tetikleyici göç süresince kapatılır, sonunda açılır (0081 emsali);
   - eşleme `{eski özet → yeni özet}`: her etkilenen taslak ve sürüm için eski ve yeni parmak izi
     (`modules.studio.contract.fingerprint`, aynı koleksiyon kümesiyle; emsal 0036) hesaplanır;
   - `assistant_versions.fingerprint` saklı değer eski özete **tam eşitse** yeni özete; eşit değilse dokunulmaz ve
     göç sayısını loglar (içeriksiz);
   - `eval_runs.fingerprint` eşlemeye göre; `eval_runs.draft.definition.voice.voice` yeniden yazılır;
   - **K7:** bekleyen (`status = 'pending'`) `assistant_publish` isteklerinin `fingerprint`'i eşlemeye göre;
     `task_autonomy` isteklerinde `payload.version` eşlemeye göre ve `fingerprint` yeniden kurulan `frozen`'ın
     `modules.platform.contract.digest` özetine (`task_autonomy.py`'nin kullandığı işlev) — yalnızca saklı değer eski `frozen`'dan hesaplanana tam eşitse;
   - `catalog_template_versions.document->'voice'->>'voice'` varsa aynı çeviri (bugün yazan kod yok);
   - `audit_log` (iş kanıtı) **dokunulmaz** (ADR-099 madde 5);
   - downgrade ters eşler (aynı kurallarla).
5. **Dış geriye uyum (K1):** istek tarafında `voice="varsayilan"` bir sürüm boyunca `default` olarak kabul edilir
   (`voice/domain` tek eşleme, §15 madde 35, kaldırma koşulu: sunucu SON'lu sürümle güncellendikten sonraki ilk plan).
   Yanıtlar yalnızca yeni değeri döner (ADR-095 ilkesi). `/v1/audio/batches` `results.csv` sütun değerleri yeni.
6. **Duyuru:** docs/03'te `### Hata kodu değişiklikleri` bölümü `### Dış sözleşme değişiklikleri` olur (hata kodu ve değer
   satırları aynı tabloda); DZ6 satırları; `/v1/audio/*` bölümleri ve örnek istemci (`voice="default"`). Yazan
   public-api-engineer (X1).
7. **Alan adları:** `WeekOut` / `CallWeek` `olumlu / notr / olumsuz` → `positive / neutral / negative` (ek 3 yeniden
   adlandırma: yeni alan `int | None = None` eklenir → ön yüz geçer → eski alan kalkar, yeni alan `int`'e daralır).
8. **Diğer tüketiciler:** `infra/voice-agent/agent/session.py:73` (voice), `infra/scripts/preset-voices.py` (devops),
   `catalog/voices/varsayilan.yaml` → `default.yaml` ve öteki ses dosyalarının `gender` / `tags` alanı (voice),
   `inference/adapters/litellm_deployments.py:15` yorumu (platform), ön yüz.
9. **Bakım penceresi:** `infra/host/maintenance-required` gerekçe satırı (devops, O3; DZ4 adım 9 mekanizması).

Yama değildir, çünkü: eski değeri okuyan kalıcı dal yok; tek geçiş kodu dış istemci içindir, §15'te kaldırma koşuluyla
yazılır (§1.1 madde 3); değişmez sürüm satırının göçle yeniden yazılması değerin anlamını değil adını değiştirir, emsal
0081, K1'de TL'ye açıkça sorulur.

### D2 — Rol etiketleri (K5 c önerisiyle)

`frontend/src/lib/roles.ts` (yeni): `ROLE_INFO = enumMap(roleValues)<{ label; description }>({…})` ve `roleLabel`.
`features/users/roles.ts` sıra, atanabilirlik ve karşılaştırmaları (`assignableRoles`, `canEditUser`, izin listesi)
tutar, etiketleri `lib/roles.ts`'ten alır; `features/analytics/components/users-panel.tsx` kendi kopyasını siler,
`roleLabel`'ı kullanır. Karşılaştırma izin listesi (`ROLE_ALLOWLIST`) değişmez. Anayasa ifadesi "karşılaştırma" diye
netleşir (A1). Döngü yok: `lib/roles.ts` → `lib/{i18n,enum-map}`, `api-types.gen`; `features/users/roles.ts` →
`lib/roles.ts`, `lib/permissions`.

### D3 — Webhook teslimcisi

`apps/agent_service/wiring/webhooks.py` (yeni): `build_webhook_deliverer(sessions, limit_defaults, settings)`;
`AppState` gerektirmez, `infra.py`'yi içe aktarmaz. `webhook_worker.py` yalnızca bunu içe aktarır; `infra.py`'den eski
işlev silinir (tek tüketici, ölçüldü). Türetilen `db-roles.toml` satırı: `webhook-worker = ["harness", "platform"]`.
Sunucu: `make db-module-roles` (`hisar_svc_webhook_worker`'dan `hisar_m_marketplace`, `hisar_m_studio` düşer) ve
sonraki 15 dakikada `permission denied` taraması (BK teslim önerisi).

### D4 — (K8: düştü)

TL kararı K8 "T1'i plandan çıkar (Önerilen)": tek tablo algılayıcısı önerisi (`tables_in`) düşer; `arch_rules.SHARED_SQL`,
`test_architecture.py::test_shared_package_carries_no_sql` ve `scripts/db_roles.py:98` bugünkü hâliyle kalır. Kural
kapsamı değişmez (tasarım kaydı bulgu 2, anayasa kaydı bulgu 3).

### D5 — `as` sıfırlama (K2 önerisiyle)

Dört kod adımı (dosya grubuna göre) + yapılandırma adımı. Her adım kendi girdilerini kodla düzeltir ve
`npx eslint src --prune-suppressions` ile dosyadan siler; `eslint-suppressions.json` commit anında güncel HEAD'den
yeniden budanır, adımlar sırayla commit'lenir. Kalan genel sınır yerleri satır içi
`// eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): <gerekçe>`; tavan ve
dosya listesi ADR-094 ek 10'da, `src/code-standard.test.ts` sayar (gerekçesiz ya da tavanı aşan bastırma kırmızı;
`reportUnusedDisableDirectives: 'error'` zaten açık). Sonunda `eslint-suppressions.json` **silinir** (F4e; tek yol), `frontend/eslint.config.js:32–33` yorumu aynı commit'te güncellenir;
§15.32 ve ADR-094 ek 9'un "boşaltma planı yok" cümlesi güncellenir (A1).

### D6 — Sözleşme testlerinin yalıtımı

`tests/contracts/conftest.py` Postgres tarafı kendi iki kurumunu kurar (`acme-c`, `globex-c` ya da eşdeğer kısa ad;
sahte tarafla aynı `Side` alanları), `tests/db`'nin `tenants` fikstürüne bağlı kalmaz. Kabul: iki dizin birlikte ve
ayrı koşuda yeşil; iki test değişmez.

### Dosya listesi (yeni)

`frontend/src/lib/roles.ts`, `backend/apps/agent_service/wiring/webhooks.py`, `catalog/voices/default.yaml`
(`varsayilan.yaml` yeniden adlandırılır), iki voice göçü, bir platform göçü, göç testleri, `docs/planlar/SON-anayasa.md`.
K3 kararıyla bölme yok (390–394 satırlık beş dosya yerinde kalır).

## Adımlar (adım başı commit)

**Ortak kapılar.**
- **BG (arka uç):** `backend-gates` › Kapı komutları: `uv run --frozen ruff check .`,
  `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`, tam `uv run --frozen pytest -q`.
- **FG (ön yüz):** `frontend-gates` › Kapı komutları (`gen:types` + `git diff --exit-code`, `tsc -b --noEmit`, `lint`,
  `prettier --check src e2e`, `vitest run`).
- **SG (şema dokunan arka uç):** BG + `npm run gen:api` + `npx tsc -b --noEmit && npx vitest run src/i18n-keys.test.ts
  src/enum-maps.test.ts` + değer kümesi değişiyorsa `npx vitest run src/features/analytics src/features/voice`.
- **VG (voice-agent):** `cd infra/voice-agent && uv run --frozen ruff check . && uv run --frozen pytest -q`.
- Her commit: `TL onayı:` ve `Denetim:` satırı; commit öncesi `python3 .github/scripts/tl_approval.py origin/main HEAD`
  tek başına. Bağlı dosya satırı dosyanın gerçek sahibiyle: `backend/tests/baselines/*` → test-engineer;
  `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` → frontend-engineer;
  `infra/openbao/db-roles.toml` → devops (ADR-098 ek 5, A1'den sonra; rol genişleten satırda ayrıca `security`
  danışması iletide).
- **Yönetici kararı uygulanan commit (A1'den sonra):** `Yönetici kararı: docs/denetim/<kayıt>.md` satırı.
- **Reviewer:** sahipler arası zincir noktalarında bağımlı adım başlamadan (İlke); öteki commit'ler hat sonunda.
- **`backend/pyproject.toml`'a dokunan adımlar:** P3, P6. Aynı sahip (platform), sırayla.

### Hat A — anayasa

| # | Sahip | İş | Dosyalar | Kabul |
|---|---|---|---|---|
| A0 | yönetici | TL karar kaydı (yönetici kapanış yetkisi, TL'nin sözüyle) | `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` (taslak § "Ek: TL karar kaydı taslağı"; metni yönetici yazar) | A1'den önce commit'li; A1 bu kayda atıf verir |
| A1 | planner taslağı → TL commit'i | § "Anayasa / ADR etkisi" (`SON-anayasa.md` sürüm 3, § 1–12; § 10e / 10f'nin `lib/roles.ts` cümleleri F0'da, § 10g X1'de) | `docs/ANAYASA.md`, `docs/adr/README.md` (ADR-099, ADR-095 notu, ADR-094 ek 10–11, ADR-098 ek 5), `.claude/skills/team-workflow/SKILL.md`, `.claude/skills/frontend-gates/SKILL.md`, `.claude/agents/auditor.md`, `docs/denetim/README.md` (adlandırma; yönetici uygular) | TL onaylı commit; denetmen anayasa incelemesi UYGUN (tasarım kapısıyla aynı tur). **A1'den önce yönetici kapanış kararı, hat sonu reviewer, `TL istisnası:` ve db-roles kalemi kullanılmaz** |
| A2 | planner taslağı → TL commit'i | Kapanış metinleri (`SON-anayasa.md` § A2): §15 giriş paragrafı ve §15.32 sayıları, `public-api-engineer.md:161–168`, `voice-engineer.md:126–128`, ADR-094 ek 10 kapanış notu | aynı taslağın § "A2" bölümü (A1'le birlikte onaylı metin) | Hatlar bittikten sonra, teslim kapısından önce; metin A1'de onaylananla harfiyen aynı (yalnızca ölçülen sayılar doldurulur) |

### Hat P — platform-engineer

| # | İş | Dosyalar | Kabul ve test (§9) | Belge |
|---|---|---|---|---|
| P1 | `default_timezone` doğrulaması; ayar sınıfları belge dizesi | `hisar_core/config.py`, `tests/core/test_config.py` (yoksa yeni) | `field_validator`: IANA adı değilse `ValidationError`; geçerli ad kabul. Test: geçersiz ad (`"Mars/Olympus"`) reddedilir, `zoneinfo.available_timezones()`'tan seçilen ad kabul edilir (sabit liste yok). Belge dizesi `litellm-admin` belirtecini ve süreç başına `apps/<süreç>/config.py` ilkesini söyler (sınıf listesi kalkar ya da 11 sınıfla) | — |
| P2 | ops günleri UTC; `db_roles` ops-api `main ∪ cli` | `apps/ops_api/api/ops.py`, `scripts/db_roles.py`, `tests/test_openbao_config.py` ya da `tests/db/test_module_roles.py` (yeni test) | `ops.py`'de `date.today()` 0, yerine `datetime.now(UTC).date()`. `ENTRIES` değeri giriş noktası demeti; ops-api `("apps.ops_api.main", "apps.ops_api.cli")`; test: türetilen ops-api kümesi iki girişin `reachable` birleşiminin `modules_of`'u (kodla hesaplanır). `db-roles.toml` değişmez (`test_db_roles_file_matches_code`); değişseydi ve bir sürece rol eklense `security` danışılırdı (ek 5 madde 3) | docs/08 (varsa db rolleri paragrafı) |
| P3 | `avatar_image.py` strict: `ImageOps.fit` | `modules/studio/adapters/avatar_image.py`, `backend/pyproject.toml` (strict satırı + yorumdaki dosya listesi 4 → 3), `backend/tests/baselines/pyright_standard.json` (bağlı, test-engineer), avatar testi (`tests/modules/studio/`) | strict'te 0 hata (`test_type_checking`, `test_every_file_is_standard_baseline_or_strict`). Davranış testi: en / boy oranı farklı, iki renkli görsel → çıktı `OUTPUT_SIDE`², WebP, ortadan kırpılmış (kenar piksel renkleri), meta veri yok | — |
| P4 | Platform testlerinin `noqa`'ları | `tests/contracts/{platform,studio,conversations,evaluation,inference,marketplace,core}/fakes/__init__.py` (`X as X`, 62 satır), `tests/modules/conversations/test_agent_client.py:135,144`, `tests/portal_api/api/test_ops_api.py:411,466` (E731, DTZ011), `modules/studio/adapters/avatar_icons.py:1` (dosya düzeyi E501'e gerekçe: SVG yol verisi) | ilgili `tests/contracts/<m>`; `git grep -n "noqa: F401$" -- backend/tests/contracts/{platform,studio,conversations,evaluation,inference,marketplace,core}` 0 | — |
| P5 | DZ6 studio göçü ve varsayılanlar (V3 ve V3'ün reviewer incelemesinden sonra; K1, K7; D1 madde 4) | `migrations/versions/<n>_dz6_voice_id.py`, `modules/studio/contract/definition.py:80,129`, `apps/shared/api/templates.py:45`, `modules/inference/adapters/litellm_deployments.py:15`, `tests/db/test_dz6_voice_id_migration.py`, `tests/modules/studio/test_dependencies.py:105`, `tests/portal_api/api/test_assistant_levels_api.py:210`, `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` (bağlı) | Göç testleri (her biri yükseltme öncesi ve sonrası, beklenen özetler testte `fingerprint` / `digest` ile hesaplanır): **(i)** yayındaki ses kanallı asistanda göçten sonra `has_unpublished_changes` False kalır (sürüm sütunu yeniden hesaplandı); **(ii)** görev otonomi kapısı (`task_gate`) göçten önce ve sonra aynı değerlendirmeyi bulur (`latest_done_matching(published_fingerprint)`); **(iii)** bekleyen `assistant_publish` ve `task_autonomy` istekleri göçten sonra onaylanabilir (`change_request_stale` yok; K7); **(iv)** saklı değeri eski tanımdan hesaplanana eşit olmayan özet değişmez; **(v)** `eval_runs.draft` kopyası yeni değerde; **(vi)** saklı JSON'unda `voice` anahtarı olmayan tanım örneği dokunulmadan kalır (denetmen önerisi); **(vii)** sürüm satırının değişmez tetikleyicisi göçten sonra açık (`UPDATE` reddedilir); **(viii)** `audit_log` satır sayısı ve içeriği değişmez; downgrade geri; upgrade → downgrade → upgrade (fikstür). Göç başı: `alembic heads` tek baş. SG | docs/02 (tanım JSON ve göç notu) |
| P6 | Ruff `DTZ` (K5 b; bütün DTZ düzeltmelerinden sonra: P2, P4, V2, G2, Q1, O1, T3) | `backend/pyproject.toml` (`select`'e `DTZ`) | BG; `ruff check --select DTZ` üç kapsamda 0 | — |

### Hat G — agent-engineer

| # | İş | Dosyalar | Kabul ve test | Belge |
|---|---|---|---|---|
| G1 | Webhook teslimcisi ayrı dosya (A1'den sonra) | `apps/agent_service/{webhook_worker.py,wiring/infra.py,wiring/webhooks.py}`, `infra/openbao/db-roles.toml` (bağlı, devops; ADR-098 ek 5) | İlk iş: tüketici taraması HEAD'de (`build_webhook_deliverer` tek tüketici). `python -m scripts.db_roles toml` farkı yalnızca `webhook-worker` satırı ve değeri `derive()`'ın çıktısı (`test_db_roles_file_matches_code`); `tests/modules/harness` webhook testleri, `tests/agent_service`. `webhooks.py` `infra.py`'yi içe aktarmaz (testte `reachable("apps.agent_service.webhook_worker")` `wiring/infra.py`'yi içermez) | docs/08 › webhook-worker satırına sunucu notu yok (dağıtım notu teslimde) |
| G2 | Agent `noqa` / DTZ | `modules/harness/services/run_service.py:374` (E501), `catalog/skills/pdf-report/scripts/report.py` (`plt.switch_backend("Agg")`, içe aktarmalar başta; `:108` DTZ011 → `datetime.now(UTC).date()`, denetmen önerisi), `tests/modules/harness/{test_agent_runner.py,test_runs.py}` (E402: içe aktarma başa), `tests/contracts/sandbox/test_sandbox_domains.py:119`, `tests/modules/harness/test_long_memory.py:173`, `tests/portal_api/api/test_tasks_api.py:168` (E731), `tests/contracts/{harness,sandbox}/fakes/__init__.py` (`X as X`), `tests/modules/harness/{test_harness.py:205,test_prompt_layers.py:43}` (DTZ001: dilimli `datetime`) | `tests/modules/{harness,sandbox}`, `tests/contracts/{harness,sandbox}`; `report.py`: adımın ilk işi depo dışında (oturumun geçici dizininde) matplotlib ile ekransız ortamda `switch_backend("Agg")` sonrası PNG üretimini denemek, sonuç rapora; `uv run --frozen ruff check --config pyproject.toml ../catalog/skills/pdf-report` 0 | — |
| G3 | Görev testlerinde fikstür içe aktarmaları (T3'ten sonra) | `tests/portal_api/api/test_task_{autonomy,full_autonomy,triggers,result_email}_api.py`, `test_action_approvals_api.py`, `test_tasks_api.py` (`scheduler` tanımı kalkar) | F811 0, gerekçeli F401 fikstür satırları 0 (bu dosyalarda); testler yeşil | — |

### Hat V — voice-engineer

| # | İş | Dosyalar | Kabul ve test | Belge |
|---|---|---|---|---|
| V1 | `voice/contract` açık liste + `__all__` (F403) | `modules/voice/contract/__init__.py` | İlk iş: dışarıdan içe aktarılan 70 adın HEAD ölçümü (Bugün yöntemiyle). Açık liste: alt dosyaların kendi tanımları + `values` enum'ları; düşen yalnızca başka modülden / stdlib'den gelen adlar (rapora liste). 70 ad içe aktarılabilir (tam takım); ruff F401 / pyright strict temiz | — |
| V2 | Ses çağrı listesi kurum günü; voice-agent bastırması; voice testleri | `apps/portal_api/api/voice/calls.py`, `apps/portal_api/wiring/voice.py` (saat sağlayıcısı), `tests/portal_api/api/test_voice_calls_api.py`, `tests/contracts/voice/{test_calls.py,fakes/__init__.py,fakes/call_insights.py}`, `infra/voice-agent/{pyproject.toml,agent/services.py}` | `_range` varsayılan bitişi `tenant_today(tz, now())`. Test: saat UTC 21:30 sabit, kurum dilimi `Europe/Istanbul` → varsayılan bitiş `zoneinfo` ile hesaplanan ertesi gün (beklenen testte hesaplanır). voice-agent `select`'e `BLE`, `RUF100`; `services.py:332` bastırması gerekçesiyle kalır ya da §4.2.6'ya göre ele alınır (`noqa` ölü değil: kaldırınca VG kırmızı olmalı). Voice sahteleri `X as X`, E731, DTZ011 ×6 | — |
| V3 | DZ6 genişlet (F1 ve F1'in reviewer incelemesinden, O3 ve A1'den sonra; ai-quality danışılır; public-api-engineer onayı; commit'ten sonra bağımlı adımlardan önce reviewer) | `.claude/agents/public-api-engineer.md:163` (yalnızca yol `catalog/voices/varsayilan.yaml` → `catalog/voices/default.yaml`; ADR-098 ek 5 madde 5, iletide `Anayasa metni:` satırı), `modules/voice/{contract/values.py,contract/core.py,contract/batches.py,contract/calls.py,domain/batches.py,domain/call_analysis.py,domain/voices.py,adapters/pg_call_insights.py,services/batch_service.py,services/design_service.py,api/public.py,api/batch_schemas.py}`, `apps/portal_api/api/voice/{calls,design,studio,library}.py`, `catalog/voices/*.yaml` (`varsayilan.yaml` → `default.yaml`), `infra/voice-agent/agent/session.py`, göç N, göç testi, voice testleri, `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı) | Enum'lar eski ∪ yeni değer (`Literal` / şema genişler), kod yalnızca yeniyi yazar ve döner; `WeekOut` yeni alanlar `int | None = None`, eski alanlar kalır; dış istekte `voice="varsayilan"` → `default` (§15 madde 35). Göç N testi: eski değerli satırlar yeni değere, CHECK ikisini de kabul eder, downgrade geri. Model ayrıştırma testi: yeni değerler kabul, tanınmayan → `not_applicable`. Beklenen değer kümeleri enum üyelerinden. SG + VG | docs/02 (CHECK) |
| V4 | DZ6 daralt (F2'den sonra; commit'ten sonra F3 ve X1'den önce reviewer) | aynı sözleşme / şema dosyaları, göç N+1, göç testi, bağlı üretilen dosyalar | Enum'lar yalnızca yeni; `WeekOut` eski alanlar kalkar, yeni alanlar `int`; göç N+1: eski değer eklenemez, downgrade genişletir. SG | docs/02 |

### Hat I, R — integrations-engineer, rag-engineer

| # | Sahip | İş | Dosyalar | Kabul |
|---|---|---|---|---|
| I1 | integrations | Sahte yeniden dışa aktarımı | `tests/contracts/connections/fakes/__init__.py` | `X as X`; `tests/contracts/connections` yeşil |
| R1 | rag | Sahte yeniden dışa aktarımı, E731 | `tests/contracts/knowledge/fakes/__init__.py`, `tests/modules/knowledge/{test_collections_service.py:38,test_document_sweep.py:45}` | `tests/{contracts,modules}/knowledge` yeşil |

### Hat T — test-engineer

| # | İş | Dosyalar | Kabul |
|---|---|---|---|
| T2 | Sözleşme testlerinin yalıtımı (D6) | `backend/tests/contracts/conftest.py` (gerekirse `world.py`) | `uv run pytest -q tests/db tests/contracts/conversations` 0 başarısız; iki dizin ayrı ayrı da yeşil; tam takım yeşil |
| T3 | Paylaşılan fikstürler `conftest.py`'ye; kalan test `noqa`'ları (commit'ten sonra G3'ten önce reviewer) | `tests/portal_api/api/conftest.py` (`scheduler`; platform-engineer danışılır), `tests/live/{conftest.py,test_assistant_health_live.py,test_agent_spend_live.py}` (`tenant_key`), `tests/db/test_ingest_jobs.py:83` (E731), `tests/contracts/world.py:46`, `tests/test_pip_audit_ignore.py` (DTZ) | Fikstür conftest'te; aynı adlı modül fikstürü varken testler yeşil (G3 sonra siler); `uv run pytest --collect-only -q tests/live` 0 |
| T4 | DZ6 ortak fikstür satırı (V3'ten sonra) | `backend/tests/fixtures/db.py:233` (`voice_syntheses` tohumu `'varsayilan'` → `'default'`) | Tohum satırını okuyan testler (`tests/portal_api/api/test_voice_detect_api.py` vb.) yeşil; `git grep -n varsayilan -- backend/tests/fixtures` 0 |

### Hat F — frontend-engineer

| # | İş | Dosyalar | Kabul | Görsel |
|---|---|---|---|---|
| F0 | Rol etiketleri (D2; K5 c; **A1'e bağlı**: A1 commit'inden sonra başlar) | `src/lib/roles.ts` (yeni), `src/features/users/roles.ts`, `src/features/analytics/components/users-panel.tsx`, ilgili testler, `.claude/skills/{frontend-gates,review-format}/SKILL.md` (yalnızca `lib/roles.ts` geçen cümleler; metin `SON-anayasa.md` § 10e, § 10f'te onaylı, iletide `Anayasa metni:` satırı; `test_paths_exist` yolun doğduğu commit'i ister) | `ROLE_INFO` `enumMap(roleValues)`; `users-panel.tsx`'te rol anahtarı 0; davranış testi: kullanıcı tablosu ve analitik kullanıcı paneli aynı etiketi gösterir (etiket `ROLE_INFO`'dan okunur). FG | analitik kullanıcı paneli ve kullanıcılar sayfası 1440×900 |
| F1 | DZ6 yeni değer satırları (ek 3 adım 1) | `features/analytics/{calls.ts,components/call-detail.tsx,components/calls-list.tsx}`, `features/voice/components/{batch-status-parts,tts-panel,voice-design-panel,voice-library-panel}.tsx`, `src/locales/en/*` | `enumMap` satırları ve elle haritalara yeni anahtarlar (bekleyen satır; S18b raporu beklenen); çeviri karşılıkları. FG | — |
| F2 | DZ6 değişmez başvurular yeniye (V3'ten sonra; ek 3 kaldırma adım 1) | `routes/_app/-analytics/{calls-page,calls-list-page}.tsx`, `features/analytics/calls.ts` (`weekly` yeni alanlar), `components/voice-chart-parts.tsx`, `features/voice/{api.ts,components/voice-design-panel.tsx}`, `lib/voice.ts`, testler (`calls.test.ts`, `calls.test.tsx`, `schemas.test.ts`, `examples.test.ts`) | enum-trial listesi (Bugün § 1) ve duygu `git grep` listesi kapanır; elle `"kadin" \| "erkek"` tipi üretilen tipe bağlanır. FG | çağrı analitiği sayfası, görüşme listesi, ses tasarımı 1440×900 ve 390×844 |
| F3 | DZ6 eski satırları sil (V4'ten sonra; ek 3 adım 3) | F1 dosyaları, `src/locales/en/*`, `lib/enum-map.test.ts` (örnek değerler İngilizce) | `git grep` Türkçe değer listesi (Bugün § 1) `frontend/src`'de 0 (çeviri anahtarları hariç); `MOOD_TONE` `enumMap` + `lookup`, 3 `as` kalkar. FG | — |
| F4a | ESLint: `components/ui` kural dışı; izin bastırması sayımı (K2, A1'den sonra) | `frontend/eslint.config.js`, `src/code-standard.test.ts`, `eslint-suppressions.json` | `calculateConfigForFile`: `components/ui` dosyasında kural kapalı, ürün dosyasında `error`; izin satırı sayımı tavanla; kırmızı örnek: gerekçesiz bastırma ve tavan aşımı. 3 girdi `--prune-suppressions` ile düşer. FG | — |
| F4b | `as`: `lib/`, `components/` (ui hariç), `app/` | 23 + 11 + 1 yer | ilgili vitest; kalan izinler gerekçeli. FG | sohbet, avatar, tema / dil seçici 1440×900 |
| F4c | `as`: `features/mcp` | 19 yer | `vitest run src/features/mcp`; FG | MCP bağlantı formu, araç kuralı düzenleyici 1440×900 ve 390×844 |
| F4d | `as`: `features/analytics`, `routes/` (F3'ten sonra) | 11 + 13 yer | FG | analitik, ayarlar, operatör kurum sayfası 1440×900 |
| F4e | `as`: kalan özellikler (F3'ten sonra); bastırma dosyasının kaldırılması | 27 yer, `frontend/eslint-suppressions.json` (silinir), `frontend/eslint.config.js:32–33` (yorum: taban yok, ADR-094 ek 10) | FG; dosya yok (`test -e frontend/eslint-suppressions.json` 1); `npm run lint` dosyasız 0 | görev formu, değerlendirme, koruma kuralları 1440×900 |

### Hat Q, O, X — ai-quality, devops, public-api-engineer

| # | Sahip | İş | Dosyalar | Kabul |
|---|---|---|---|---|
| O1 | devops | Eval hedeflerine `PYTHONPATH`; infra `noqa` / DTZ | `infra/Makefile` (13 eval hedefi), `infra/env_secrets.py:71`, `infra/gpu/smoke.py:118` (E731), `infra/security/pip_audit_ignore.py` (DTZ) | `make -n eval-patterns` çıktısında `PYTHONPATH=.:../evals`; `ruff check --config pyproject.toml ../infra` 0; `tests/test_gpu_targets.py` ve ilgili infra testleri yeşil |
| Q1 | ai-quality | `evals/` `sys.path` kalkar (O1'den sonra) | 15 betik, `evals/*/README.md` (çalıştırma satırı), `evals/harness.py:108` (ASYNC240: `asyncio.to_thread`), `evals/voice` E731, 22 DTZ011 (`datetime.now(UTC).date()`) | `git grep -n "sys.path.insert\|noqa: E402\|noqa: ASYNC240" -- evals` 0; `tests/test_evals_import.py` yeşil; `make -n` hedefleri değişmeden çözülür; yerelde ölçüm koşulmaz |
| O2 | devops | `preset-voices.py` DZ6 değerleri (V3'ten sonra) | `infra/scripts/preset-voices.py` | Üretilen YAML alanları voice sözleşmesinin enum değerleri (betik testi varsa; yoksa `--dry-run` / `python -c` içe aktarma) |
| O3 | devops | Bakım penceresi işareti (V3'ten önce) | `infra/host/maintenance-required` | Tek satır gerekçe ("SON/DZ6 değer göçleri"); `tests/test_update_plan.py` yeşil |
| O4 | devops | Arq belge düzeltmesi (Bugün § 9) | `docs/01-mimari.md`, `docs/04-yerel-gelistirme.md`, `docs/11-kisitlar.md`, `docs/18-hesaplar-ve-parolalar.md`, `docs/03-api-sozlesmesi.md:760–763` (platform-engineer danışılır: değerlendirme paragrafı) | Her düzeltilen cümlenin kaynağı (dosya:satır) commit iletisinde; `git grep -n -i "\barq\b" -- docs/0*.md docs/1[18]*.md` yalnızca tarihçe satırları |
| O5 | devops | Çalışma kopyası ve dal (commit'siz, O4'ten sonra; TL "dalı sonra") | `git worktree remove .claude/worktrees/silly-goldstine-f7e11f`, `git branch -D claude/silly-goldstine-f7e11f` | Rapor (girmemiş commit a0aa388b'nin içeriği O4'e alındı) → silme; `git worktree list` yalnızca ana kopya. İzlenmeyen `evals/reports/2026-10-16-harness.md`, `hazir-sesler/` dokunulmaz |
| X1 | public-api-engineer | DZ6 duyurusu (V4 ve V4'ün reviewer incelemesinden sonra) | docs/03 › `### Dış sözleşme değişiklikleri` (bölüm adı ve DZ6 satırları), `/v1/audio/*` bölümleri, örnek istemci (`voice="default"`); bölüm adını anan `.claude` satırları: `planner.md:106`, `public-api-engineer.md:3,32,111,123`, `review-format/SKILL.md:87` (metin `SON-anayasa.md` § 10g'de onaylı; iletide `Anayasa metni:` satırı) | Her değişen dış değer tabloda (eski → yeni, uç, geçiş: "istekte bir sürüm eşanlamlı" / "yanıtta hemen"); örnek istemci yeni değerle |

### K3 kararı (bölme yok)

TL kararı K3 "Hepsi kabul (Önerilen)": 390–394 satırlık beş dosya bölünmez; sınır 400, 300 bölünme sinyali. Sürüm 1'deki
koşullu bölme tasarımı (V5, G4, G5, I2, T4 → P7 → T5) plandan çıktı; ölçümleri Bugün § 4'te kayıt olarak kalır.

## Sıra ve paralellik (tek aşama)

```text
Tasarım kapısı UYGUN ─┬─► A0 ─► A1 ─┬─► G1, F0, F4a, P6, V3 (A1'e bağlı olanlar)
                      │             └─► yönetici kapanış kararı ve hat sonu reviewer YALNIZCA A1 commit'inden sonra
                      ├─► P1 ─► P2 ─► P3 ─► P4 ────────────────────┐
                      ├─► G2 ─► G3 (T3'ten sonra); G1 (A1'den sonra) │
                      ├─► V1 ─► V2 ─┐                              │
                      ├─► F1 ─[r]──┼─► O3 ─► V3 ─[r]─► P5 ─[r]─► F2 ─► V4 ─[r]─► F3 ─► F4d, F4e ─► X1
                      │             │          └─[r]─► O2, T4       │
                      ├─► T2, T3                                   ├─► P6 (bütün DTZ düzeltmelerinden sonra)
                      ├─► I1, R1                                   │
                      ├─► O1 ─► Q1 ────────────────────────────────┘
                      ├─► F4b, F4c (F4a'dan sonra)
                      └─► O4 ─► O5 (commit'siz)
Hatlar bitince ─► A2 ─► reviewer toplu (hat başına) ─► teslim kapısı (tek)
```

- **Paralel:** farklı sahip, ortak dosya yok: P / G / V / T / I / R / O / Q hatları birbirine göre; F hattı içinde
  F4b ve F4c, DZ6 F adımlarıyla ortak dosya taşımaz (yönetici iki frontend-engineer oturumu açabilir; ortak dosya
  `eslint-suppressions.json` commit anında güncel HEAD'den budanır, commit'ler sırayla).
- **Çakışma noktaları:**

  | Dosya | Adımlar | Çözüm |
  |---|---|---|
  | `backend/pyproject.toml` | P3, P6 | aynı sahip, sırayla |
  | `voice/contract/__init__.py`, `core.py` | V1, V3, V4 | aynı sahip, sırayla |
  | `tests/contracts/voice/fakes/*` | V2 | tek adım |
  | `apps/portal_api/api/voice/calls.py` | V2, V3, V4 | aynı sahip, sırayla |
  | `features/analytics/components/{call-detail,calls-list}.tsx`, `features/voice/components/batch-detail-panel.tsx` | F1, F2, F3, F4d / F4e | aynı sahip; `as` adımları F3'ten sonra |
  | `frontend/src/lib/{openapi.json,api-types.gen.ts}` | V3, P5, V4 | bağlı dosya; commit anında güncel HEAD'den, sırayla |
  | `frontend/eslint-suppressions.json` | F4a–F4e | aynı sahip; her commit'te güncel HEAD'den `--prune-suppressions` |
  | `tests/portal_api/api/test_tasks_api.py` | G2 (E731), G3 | aynı sahip, sırayla |
  | `tests/portal_api/api/conftest.py` | T3 | tek adım; G3 ondan sonra |
  | `docs/03-api-sozlesmesi.md` | O4 (:760–763), X1 (ses ve değişiklik bölümleri) | farklı bölümler; O4 önce |
  | `docs/02-veri-modeli.md` | V3, V4, P5 | sırayla (göç sırası) |
  | `infra/voice-agent/*` | V2, V3 | aynı sahip, sırayla |
  | `.claude/agents/public-api-engineer.md` | V3 (:163 yol), X1 (:32,111,123 bölüm adı), A2 (:161–168 paragraf) | sırayla; her biri yalnızca kendi satırları |
  | `.claude/skills/review-format/SKILL.md` | F0 (:77), X1 (:87) | farklı satırlar; sırayla |

- **Göç başı:** önce voice-engineer (V3: N, V4: N+1), sonra platform-engineer (P5) — P5 V3'ten sonra yazılır ama V4'ten
  önce commit'lenirse `down_revision` V3'ün göçüne bağlanır, V4'ün göçü P5'inkine. Her göç commit'inde
  `uv run alembic heads` tek baş.
- **Türetilen dosyalar (önceden sayıldı):** `db-roles.toml` yalnızca G1'de değişir (bir satır); P2 değiştirmez.
  OpenAPI / üretilen tipler: V3, P5, V4 (portal; P5'te ops da). Öteki adımlar `gen:api` sonrası farkın 0 olduğunu
  gösterir, commit'e koymaz. `pyright_standard.json` yalnızca P3. `eslint-suppressions.json` F3, F4a–F4e.
- **Reviewer:** hat sonunda toplu (A1 kuralı); sahipler arası zincir noktalarında (`[r]`) bağımlı adımdan önce. DZ6 hattında ayrıca public-api-engineer onayı (V3, V4, X1), ai-quality
  danışması (V3 talimat), security danışması G1 (rol daralması; BK'de security `cli ⊆ ops-api`'yi ölçmüştü).
- **Teslim kapısı:** A1–A2 ve bütün kod adımları bitince tek kapı. O5 kapıdan bağımsız.
- **A1 öncesi:** A1 commit'lenene kadar yönetici kapanış kararı verilemez, reviewer commit başına inceler; A1'e bağlı
  adımlar (G1, F0, F4a, P6, V3) başlamaz. `[r]` = sahipler arası zincir noktası: reviewer bağımlı adım başlamadan
  inceler (İlke).

## Anayasa / ADR etkisi (metin `docs/planlar/SON-anayasa.md`, sürüm 3)

A1 (TL onaylı tek commit; A0 kaydından sonra):
1. **ADR-098 ek 5** — (1) yönetici kapanış kararı: TL'nin sözüyle yazılı yetki, tanım, sınırlar (§6 hazır çözüm seçimi,
   kabul ölçütü ve test planı, sahiplik ve istisnaları, anayasa / `.claude` metninde geçen ad ve yol dahil dışarıda),
   kayıt ve commit iletisinde `Yönetici kararı:` satırı; (2) hat sonu toplu reviewer, sahipler arası zincirde bağımlı
   adımdan önce; (3) `db-roles.toml` kapalı listede, rol genişleten satırda `security` danışması; (4) `TL istisnası:`
   satırı; (5) K19 kalıcı.
2. **ANAYASA §10:** "yetki devri yoktur" cümlesine sınırlı istisna; §10 › Kapsam'a `.claude` yol güncellemesi atfı.
3. **ANAYASA §11 madde 1** ve **`.claude/agents/auditor.md`** teslim kapısı madde 10: `TL istisnası:` ve ek 4–5 atfı.
4. **ADR-099** (dış HTTP API değişiklik kuralı; gömülü sohbet dahil "dış" tanımı; değişmez kayıt yeniden yazımı her
   planda TL kararıyla, `audit_log` hariç, bağlı özetlerin tamamı); **ADR-095** madde 5 ve sonuçlarına "[ADR-099 ile
   değişti]" notu; kural gövdeye **§13 › Uç nokta**'ya; **§17 satır 12** A1'de "Kapandı (SON A1): §13, ADR-099";
   **§15 madde 35** (DZ6 eşanlamlısı).
5. **ADR-094 ek 10** (K2, K9): taban sıfırlanır ve dosya silinir; `components/ui` kural dışı; tavan 8 dış sınır izin
   listesi; "Yama değildir, çünkü …" maddesi; **§4.2 › Kod standardı** "taban girdisini izin listesine taşımak"
   cümlesine dış sınır istisnası ayrımı.
6. **ADR-094 ek 11** (K5 b): ruff `DTZ`.
7. **§4.2 tablo satırları** (backend DTZ, ön yüz `as`, rol karşılaştırması) ve **§15.32**.
8. **`.claude`**: team-workflow (Akış 7, yönetici paragrafı, kapalı liste, Kayıt ve trailer), frontend-gates (`as`
   paragrafı), auditor.md; `lib/roles.ts` cümleleri F0'da (§ 10e / 10f), docs/03 bölüm adı cümleleri X1'de (§ 10g).
9. **`docs/denetim/README.md`**: `-tl-karar-`, `-yonetici-karar-` adlandırmaları ve `TL istisnası:` kaydı (yönetici
   uygular, metin taslakta).

A2 (kapanış): §15 giriş paragrafı ve §15.32 sayıları; `public-api-engineer.md:161–168`; `voice-engineer.md:126–128`;
ADR-094 ek 10 kapanış notu. `docs/mimari-harita.md`: değişiklik yok.

## Doğrulama

- **Aşama sonu (yönetici, teslim kapısından önce):** BG, FG, VG, `cd infra/watermark && uv run --frozen --project
  ../voice-agent ruff check --config ../../backend/pyproject.toml .`, `infra/security/pip-audit.sh`, `npm audit --omit=dev
  --audit-level=high`, `python3 .github/scripts/tl_approval.py origin/main HEAD`; hepsi çıkış koduyla.
- **Kapanış ölçümleri:**

  | Ölçüm | Önce | Sonra |
  |---|---|---|
  | Çıplak / izsiz `noqa` (Bugün § 3, kapsam K5 a'ya göre) | 87 (+ 158 test / katalog) | 0; kalanlar yalnızca gerekçeli (`avatar_icons.py` E501, voice-agent BLE001, test `B017`, `test_mcp_provision_api.py` fikstürü) |
  | `eslint-suppressions.json` | 107 | dosya silindi (K2); dış sınır izin satırı ≤ 8 (K9) |
  | `pyright_standard.json` | 4 | 3 (K4 önerisi) |
  | `date.today()` ürün kodu | 3 | 0; `ruff --select DTZ` 0 (K5 b) |
  | `webhook-worker` modül rolleri | 4 | 2 |
  | Türkçe dış değer (Bugün § 1 `git grep` listesi, çeviri anahtarı ve talimat metni hariç) | 5 küme | 0 |
  | `tests/db` + `tests/contracts/conversations` birlikte | 2 başarısız | 0 |
  | 395+ satır dosya | 0 | 0 (K3: bölme yok) |

- **Görsel doğrulama (tarayıcı, ekran görüntülü kayıt `docs/denetim/<tarih>-son-gorsel-dogrulama.md`, yönetici):**
  F0, F2, F4b–F4e (yukarıdaki sütun); açık / koyu; konsol temiz. Operatör konsolu ekranı (F4d `routes/ops/tenants/$slug.tsx`)
  yerel test operatörüyle (`make kc-operator-test`, BK adım 21).
- **E2E:** yok (TL istemedikçe). **Ölçüm (RAG / asistan / ses analizi):** yerelde yok; DZ6 talimat değişikliğinin ses
  analizi kalitesine etkisi uygulama sonunda sunucuda TL'nin koşusunda (ai-quality).
- **Sunucu notu (teslim girdisine):** bakım penceresi (DZ6 göçleri, O3 işareti); `make db-module-roles` + 15 dakika
  `permission denied` taraması; voice-agent imajı yeniden kurulur; dış istemcilere docs/03 duyurusu.

## TL kararları / soruları

**Verilen kararlar (TL, 2026-11-25; TL'nin sözüyle):**

| No | Konu | TL'nin sözü | Karar | Reddedilen |
|---|---|---|---|---|
| K1 | DZ6 paketi | "Tek paket geçiş (Önerilen)" | Beş küme İngilizce; veri göçle, değişmez sürümler dahil; parmak izi tam eşleşmede yeniden hesaplanır; dış istekte `voice="varsayilan"` bir sürüm eşanlamlı (§15 madde 35); ADR-099 (§17 satır 12 kapanır); talimat Türkçe, değerler İngilizce (D1, V3, V4, P5, F1–F3, O2, O3, X1) | okumada süresiz eşleme; eşanlamsız kırıcı değişiklik |
| K2 | `as` tabanı | "Sıfırla (Önerilen)" | Sıfırlanır; `components/ui` kural dışı; ≤ 8 gerekçeli izin (ADR-094 ek 10; D5, F4a–F4e) | bugünkü "yalnızca küçülür" kuralı |
| K3 | 390–394 satırlık beş dosya | "Hepsi kabul (Önerilen)" | Bölünmez; sınır 400 | sürüm 1'deki koşullu bölme (7 adım) |
| K4 | `pyright_standard` | "Hepsi kabul (Önerilen)" | `avatar_image.py` `ImageOps.fit` ile strict (4 → 3, P3); kalan üçü standart | tip saplama bağımlılığı; hiçbirini değiştirmemek |
| K5 | Ölçümde çıkan ekler | "Hepsi kabul (Önerilen)" | (a) test / katalog `noqa`, (b) ruff `DTZ` (ADR-094 ek 11, P6), (c) `lib/roles.ts` (F0), (d) ek Arq satırları (O4) | yalnızca görevdeki liste |
| K6 | Eski hata kodu adları | "sunumda güncelleme yapmadım." | Sunucu DZ4'lü sürümle güncellenmedi: F5 düştü, § "İleride"de koşullu iş | bu planda silmek |
| K7 | Bekleyen dört göz özetleri (tasarım kaydı bulgu 1) | "Özetleri de yenile (Önerilen)" | Göç bekleyen isteklerin saklı özetini de aynı kuralla yeniden hesaplar; yalnızca eski tanımdan hesaplanan değere tam eşitse (D1 madde 4, P5 testi iii) | istekleri bayat bırakmak (`change_request_stale`, yeniden istenir) |
| K8 | T1 (tek tablo algılayıcısı; tasarım kaydı bulgu 2) | "T1'i plandan çıkar (Önerilen)" | T1 ve `tables_in` önerisi düşer; kural ve algılayıcılar bugünkü gibi (D4) | ADR ekiyle kuralı "tablo yok"a çevirmek |
| K9 | Dış sınır izinleri (en çok 8; anayasa kaydı bulgu 2) | "ADR'de dış sınır istisnası (Önerilen)" | ADR-094 ek 10'a "Yama değildir, çünkü …" maddesi; §4.2 "taban girdisini izin listesine taşımak" cümlesine dış sınır istisnası ayrımı açıkça (`SON-anayasa.md` § 6, § 8d) | yama izni kaydıyla (kaldırma koşullu) almak |

Aşağıdaki sorular gerekçe kaydı olarak kalır.

- **K1 — DZ6 paketi.** Öneri (a), tek paket:
  - dış değerler İngilizceye (Bugün § 1'deki beş küme; ölçümde çıkan tını ve ses etiketi dahil);
  - veri göçle yeniden yazılır, değişmez asistan sürümleri dahil (tetikleyici göç süresince kapalı, emsal 0081);
    değerlendirme parmak izleri tam eşleşenler yeniden hesaplanarak korunur (yayın kuralı yeni değerlendirme istemez);
  - dış istekte `voice="varsayilan"` bir sürüm eşanlamlı (§15 madde 35), yanıtlar hemen yeni değer;
  - kalıcı kural ADR-099: değişiklik tablosu, istekte bir sürüm eşanlamlı, yanıtta hemen, biçim değişikliği `/v2`
    (§17 satır 12 kapanır);
  - model çıktısı değerleri İngilizce, talimat Türkçe; kalite sunucuda sonra.
  Alternatif (b): sürüm satırları ve parmak izleri değişmez; okumada `varsayilan → default` kalıcı eşleme (geçiş kodu
  süresiz, §1.1 açısından TL izni gerekir). Alternatif (c): eşanlamlı yok, duyurulu kırıcı değişiklik (ADR-095 hata kodu
  emsali); dış istemci aynı gün güncellemeli.
- **K2 — `as` tabanı.** Öneri (a): sıfırla. ~96 yer kodla düzeltilir (react-hook-form `compute`, zod, tip yüklemi);
  `components/ui` (3) yapılandırmayla kural dışı; genel sınırda ≤ 8 gerekçeli izin (ADR-094 ek 10); maliyet 5 ön yüz
  adımı (F4a–F4e), görsel spot kontrol. Alternatif (b): bugünkü kural kalır (yalnızca küçülür, dokunulan dosyada
  düzeltilir); bu plan yalnızca DZ6'nın kaldırdığı 3 yeri düşer.
- **K3 — 390–394 satırlık beş dosya.** Öneri (a): bölünmez; sınır 400, 300 bölünme sinyali; 395+ dosya yok ve bunlar
  borç değil. Dokunan plan böler. Alternatif (b): bölünür; tasarım sürüm 1'de ölçüldü (7 adım, 5 sahip;
  `durable.py` paketleşir, `CORE_INFRA` adı değişir; `mcp_service.py` iç birleşenle, dış API aynı).
- **K4 — `pyright_standard`.** Öneri: `avatar_image.py` Pillow `ImageOps.fit` ile strict'e (4 → 3); kalan üç dosya
  standart kalır (kütüphaneler tip yayımlamıyor, ölçüldü). Alternatif: `objectstore.py` için tip saplama paketleri
  (`types-aiobotocore-s3`, `botocore-stubs`; yeni geliştirme bağımlılığı, §8) → 2. Alternatif: hiçbiri değişmez.
- **K5 — Ölçümde çıkan ekler (hepsi davranış değiştirmez).** Öneri: hepsi kabul.
  - (a) testlerdeki ve katalogdaki izsiz `noqa` (F401 108, F811 27, E402 4 + 9, E731 10) de kapanır: sahteler `X as X`,
    fikstürler `conftest.py`;
  - (b) ruff `DTZ` kuralı açılır (37 yer: ürün 3, test 11, evals 22, infra 1; ADR-094 ek 11);
  - (c) analitik kullanıcı panelindeki rol etiketi kopyası `lib/roles.ts`'te tek yere; anayasa ifadesi "karşılaştırma"
    diye netleşir;
  - (d) Arq düzeltmesine ek eski satırlar (docs/03 kurtarma paragrafı, docs/04 `rag_service` yolu, docs/18 `voiceagent`
    satırı).
  Alternatif: yalnızca görevdeki liste (BK K14'ün 87 `noqa`'sı, `date.today()` 3 yer elle; analitik kopya kalır).
- **K6 — Eski hata kodu adları.** Soru: sunucu DZ4'lü sürümle güncellendi mi? Öneri: güncellendiyse F5 bu planda;
  güncellenmediyse F5 düşer ve kalem K12 (BK) kaydıyla İleride'de kalır.

**Yönetici kapanış kararına bırakılanlar (yalnızca A1 commit'inden ve A0 kaydından sonra; öncesinde TL'ye sorulur;
davranış değiştirmez; her biri kayıt ve `Yönetici kararı:` satırıyla):** plan metninde adı verilmemiş yeni yardımcı
adları (ör. değer kümesi yüklemi, anahtar yürüyücüsü), hat içi sıra (zincir noktaları hariç), sözleşme testi
kurumlarının kısa adları, `format.ts` önbellek biçimi. `lib/roles.ts` ve `wiring/webhooks.py` plan ve anayasa metninde
sabit adlardır; listeye girmez.

## İleride (koşullu; plan kapsamı genişlemez)

- **Eski hata kodu adları (K6; BK K12):** `frontend/src/lib/errors-connections.ts:53–54`, `lib/errors.test.ts:22–23`
  (`OTHER_CODES`), `features/mcp/components/mcp-panel/{connect-form.tsx:70–71,connect-form.test.tsx:84}`. **Koşul:**
  sunucu DZ4'lü sürümle güncellendikten sonra frontend-engineer'ın küçük planıyla silinir (DZ4 adım 3: "bir sürüm
  eşanlamlı"). Kabul: `git grep -n "mcp_url_not_public\|mcp_url_unresolvable" -- frontend/src` 0.
- **DZ6 ses kimliği eşanlamlısı (§15 madde 35):** sunucu SON'lu sürümle güncellendikten sonraki ilk planda kaldırılır
  (ADR-099 c).

## İzleme

| TL isteği / devralınan kalem | Plan maddesi |
|---|---|
| "Hepsini tek planda topla ve tamamen kapatalım." | Tek plan, tek tasarım kapısı; hatlar paralel; İleride yalnızca dış koşula bağlı iki iş |
| DZ6 (DZ5 K4; sürüm, geriye uyum, duyuru, §17, B8 sırası) | Bugün § 1, D1, V3, V4, P5, F1–F3, O2, O3, X1, ADR-099, K1 |
| `ROLES` → `enumMap(roleValues)` | Bugün § 2, D2, F0, K5 c |
| İzsiz `noqa` (BK K14) | Bugün § 3, P4, G2, G3, V1, V2, I1, R1, T3, O1, Q1, K5 a |
| 390–394 beş dosya (TL sorusu) | Bugün § 4, K3 (bölme yok), § "K3 kararı" |
| `as` tabanı (TL sorusu, maliyet) | Bugün § 5, D5, F4a–F4e, K2 |
| `pyright_standard` 4 dosya (TL sorusu) | Bugün § 6, P3, K4 |
| `DEFAULT_TIMEZONE` doğrulaması | P1 |
| `date.today()` (voice, ops) | V2, P2, P6, K5 b |
| `PortalSettings` belge dizesi | P1 |
| harness `__all__` kayması | Bugün § 7 (kodsuz kapanış, kanıtlı) |
| `build_webhook_deliverer` + db-roles türetimi | D3, G1, ADR-098 ek 5 madde 1 |
| `db_roles` ops-api `main ∪ cli` (security önerisi) | P2 |
| `tables_in` tek algılayıcı | K8: plandan çıktı (D4) |
| Birlikte kırılan iki test | Bugün § 7, D6, T2 |
| Eski iki hata kodu adı (koşullu) | K6, § "İleride" |
| db-roles kapalı listeye; `TL istisnası:`; hat sonu reviewer ve yönetici kararı | A1 madde 1–4 |
| Arq belge düzeltmesi + dal silme | Bugün § 9, O4, O5 |
| BK dersleri: kapanış ölçümü, döngü, `.claude` taraması, türetilen dosyalar, plan genişlemesin | Bugün yöntemi, İlke, D2–D4 döngü notları, adım kabullerinde "ilk iş HEAD ölçümü", Sıra › türetilen dosyalar |
| TL kararı 2026-11-25 (yönetici kapanış kararı, hat sonu reviewer) | A1 (ADR-098 ek 5, §10 istisnası); İlke › "A1 önce gelir"; Sıra › "A1 öncesi" |
| TL kararları K1–K6 (sürüm 2), K7–K9 (sürüm 3) | § "TL kararları" tablosu; Durum satırı |
| BK teslim önerisi: `permission denied` taraması | D3, Doğrulama › Sunucu notu |

## Sürüm 2 → 3

### Şart → madde: tasarım kaydı (`docs/denetim/2026-11-25-son-tasarim.md`, sürüm 2 @ 46ac1301, ŞARTLI UYGUN)

| Bulgu / öneri | Plandaki karşılığı |
|---|---|
| 1. DZ6 parmak izi kapsamı (sürüm sütunu, `records.py:68`, `task_gate`, `evaluation_service:151`, `change_requests`, `eval_runs.draft`, `catalog_template_versions`) | Bugün § 1 "Parmak izi kapsamı" tablosu (plan zamanında ölçüldü); D1 madde 4; P5 kabul testleri (i)–(viii); K7 (bekleyen istekler); ADR-099 madde 5 |
| 2. T1 kural kapsamını ADR'siz değiştiriyor | K8: T1 çıktı (D4, Hat T, P2, İzleme) |
| 3. V3 `.claude` yolunu kırıyor; `voice-engineer.md:126` | V3 dosya listesi (`public-api-engineer.md:163` yalnızca yol, ek 5 madde 5); A2 (`voice-engineer.md:126–128`; `SON-anayasa.md` § A2) |
| 4. Hat sonu reviewer DZ6 zincirinde geç kalıyor | İlke › "Sahipler arası zincirde reviewer"; adım satırları (V3, V4, F1, T3, O1 → bağımlıdan önce); sıra şeması `[r]`; ek 5 madde 2 |
| 5. Backend test tüketicileri sahibiyle | Bugün § 1 "Backend test tüketicileri, sahibiyle" tablosu; P5 (iki platform testi), T4 (ortak fikstür), V3 / V4 (voice testleri) |
| 6. Yönetici yetkisinin kaynağı ve kapsamı | Üst bilgi "Yönetici kapanış yetkisinin kaynağı"; A0 (TL karar kaydı, § "Ek: TL karar kaydı taslağı"); bırakılanlar listesinden `lib/roles.ts` ve `webhooks.py` çıktı |
| 7. F0 A1'e bağlı değil | F0 satırı "A1'e bağlı"; sıra şeması (A1 → F0); "A1 öncesi" listesi |
| 8. "boş ya da silinir"; §15 girişi, `eslint.config.js` yorumu | D5 ve F4e "silinir" (tek yol), F4e'de `eslint.config.js:32–33`; A2'de §15 giriş paragrafı (`SON-anayasa.md` § 12) |
| Öneri: `report.py:108` DTZ011 | G2 |
| Öneri: anahtarsız tanım örneği | P5 testi (vi) |
| Öneri: BK kapanış kararları ve §10 | Bilgi; A1 bundan sonrasını bağlar |

### Şart → madde: anayasa incelemesi (`docs/denetim/2026-11-25-son-anayasa-incelemesi.md`, taslak sürüm 1, ŞARTLI UYGUN)

| Bulgu / öneri | Taslak sürüm 2'deki karşılığı |
|---|---|
| 1. `TL istisnası:` §11 ve `auditor.md` ile çelişiyor | `SON-anayasa.md` § 2b (§11 madde 1), § 10h (`auditor.md` madde 10) |
| 2. Ek 10 ve §4.2 "taban → izin" cümlesi | K9: ek 10 madde 4 "Yama değildir, çünkü …"; § 8d (§4.2 cümlesine ayrım) |
| 3. T1 için ADR | K8: T1 çıktı; taslakta madde yok |
| 4. ADR-099 çevresi (`.claude` başvuruları, ADR-095 notu, gövdedeki yer, `audit_log`, bağlı özetler, TL kararı) | § 3 madde 5 (değişmez kayıt: her planda TL kararı, `audit_log` hariç, bağlı özetler tamamı); § 3a (ADR-095 notu); § 4 (§13 › Uç nokta gövde kuralı; §17 satır 12 A1'de "Kapandı"); § 10g (`.claude` bölüm adı, X1'de); § A2 (`voice-engineer.md`) |
| 5. Yönetici istisnasının dört açıklığı | § 1 madde 1 (c) genişletildi (§6, kabul / test planı, sahiplik, anayasa / `.claude` adları), (d) `Yönetici kararı:` ileti satırı; § 10i (`docs/denetim/README.md` adlandırma) |
| 6. "Hat" tanımı sahipler arası bağımlılığı görmüyor | § 1 madde 2 (zincir noktasında hat kapanır; geri dönüş koşulu "bulgunun başka sahibin commit'ine taşınması") |
| 7. db-roles kalemi rolü sessizce genişletebilir | § 1 madde 3 (genişleten satırda `security` danışması, yalnızca komut çıktısı) |
| 8. §10 › Kapsam koşulsuz | § 2c (§10 › Kapsam'a ek 5 madde 5 atfı) |
| Öneri: gömülü sohbet "dış" tanımında | § 3 ADR-099 bağlam / madde 1 |
| Öneri: README `tl-karar-*` | § 10i |

## Ek: TL karar kaydı taslağı (yönetici yazar ve commit'ler; planner `docs/denetim/` yazmaz)

Dosya: `docs/denetim/2026-11-25-tl-karar-son-kapanis.md`. Önerilen iskelet (TL'nin sözü yönetici tarafından aynen
doldurulur):

```markdown
# TL kararı — SON: yönetici kapanış yetkisi ve hat sonu reviewer (2026-11-25)

- Plan: `docs/planlar/SON.md` (sürüm 4 ve onu izleyen TL onaylı sürümler); kural: ADR-098 ek 5 madde 1–2
  (`docs/planlar/SON-anayasa.md` sürüm 3, A1).
- TL'nin sözü (aynen): "<TL'nin 2026-11-25 sözü: davranışı değiştirmeyen kapanış kararlarını yönetici verir; reviewer
  hat sonunda toplu inceler>"
- Kapsam: yalnızca SON planı. Yürürlük: A1 commit'inden sonra; öncesinde kullanılmaz.
- Sınırlar: ADR-098 ek 5 madde 1 (a)–(e) aynen; plan dışı, kapı, denetmen kararı, dış yüzey, veri, bağımlılık, güvenlik,
  §6 hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve istisnaları, anayasa ya da `.claude` metninde geçen
  ad ve yol yetkiye girmez.
- Kayıt: her karar `docs/denetim/<YYYY-AA-GG>-yonetici-karar-son-<konu>.md`; uygulayan commit iletisinde
  `Yönetici kararı: docs/denetim/<kayıt>.md`.
- Reviewer: hat sonunda toplu; sahipler arası zincir noktalarında (SON › İlke) bağımlı adımdan önce.
```

## Sürüm 3 → 4

2. tur kayıtları (`docs/denetim/2026-11-25-son-v3-tasarim.md`, `docs/denetim/2026-11-25-son-anayasa-incelemesi-2.md`,
ikisi de ŞARTLI UYGUN) iki tek satırlık şart bıraktı:

| Şart | Karşılığı |
|---|---|
| `.claude/agents/public-api-engineer.md:3` ("docs/03 › Hata kodu değişiklikleri") X1'e ve § 10g'ye girsin | Bugün § 1 `.claude` başvuruları ve X1 dosya listesi `public-api-engineer.md:3,32,111,123`; `SON-anayasa.md` § 10g yeni madde, "değişmez" cümlesi silindi |
| Görev otonomisi özetinin işlevi `modules.platform.contract.digest` | Bugün § 1 "Parmak izi kapsamı" tablosu (görev otonomisi satırı), D1 madde 4, Hazır çözüm notu satırı |

