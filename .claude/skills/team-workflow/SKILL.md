---
name: team-workflow
description: Hisar mühendislik ekibinin ortak çalışma kuralları — sahiplik matrisi, akış (ANAYASA §10), görev özeti ve rapor biçimi, paralel çalışma ve göç başı, kayıt ve trailer, sözleşme testi ayrımı. Bütün ajanlara önyüklenir.
---

# Ekip çalışma kuralları

Bağlayıcı kaynak `docs/ANAYASA.md` (§10 süreç, §11 roller). Bu skill onların ekipteki uygulamasıdır; çelişki
görürsen anayasa geçerlidir, çelişkiyi sessizce kodla çözme, söyle.

## Sahiplik matrisi

**En özgül yol kazanır:** iç içe yolda daha uzun (daha özgül) yolun sahibi geçerlidir; ör. `frontend/e2e/`
`test-engineer`'ın, `frontend/` geri kalanı `frontend-engineer`'ın. Bir yolun tek sahibi vardır. Kendi yolun dışında
değişiklik gerekiyorsa yapma; sahibine ve yöneticiye söyle (§11). İstisna yalnızca aşağıdaki "Kaynağa bağlı dosyalar"
kapalı listesi.

| Yol | Sahip | Danışılan / onay |
|---|---|---|
| `backend/modules/{platform,inference,studio,conversations,evaluation,marketplace,guard,docgen}` | platform-engineer | evaluation: set, eşik ve veto `ai-quality`; inference: LiteLLM ve `models.toml` `devops` ile; docgen: şablon yükleme yolu `security` |
| `backend/hisar_core`, `backend/{modules,apps}/__init__.py` | platform-engineer | — |
| `backend/pyproject.toml` | platform-engineer | bağımlılık değişikliği TL onayıyla (§6, §8); `[tool.pyright] strict` yol satırı: Kaynağa bağlı dosyalar |
| `backend/modules/{harness,sandbox}` | agent-engineer | sandbox altyapısı `devops`, veto `security` |
| `backend/modules/connections` | integrations-engineer | — |
| `backend/modules/knowledge` | rag-engineer | `backend/modules/knowledge/api/public.py` dış şeması: public-api-engineer onayı |
| `backend/modules/voice` | voice-engineer | `backend/modules/voice/api/{public,batches}.py` dış şeması: public-api-engineer onayı |
| `backend/apps/{agent_service,sandbox_service,sandbox_egress}` | agent-engineer | `backend/apps/agent_service/api/{chat,runs}.py` dış yüzü: public-api-engineer onayı |
| `backend/apps/api_bridge` | integrations-engineer | — |
| `backend/apps/{rag_service,ingest_worker}` | rag-engineer | — |
| `backend/apps/voice_service` | voice-engineer | — |
| `backend/apps/litellm_admin` | platform-engineer | — |
| `backend/apps/guard_service` | platform-engineer | `backend/apps/guard_service/api/public.py` dış şeması: public-api-engineer onayı (KS, ADR-104) |
| `backend/apps/docgen_service` | platform-engineer | `security` (güvenilmez dosya, SM, ADR-108) |
| `infra/{mcp-egress,webhook-egress,mcp-demo}` | integrations-engineer | imaj, compose, ağ `devops` |
| `infra/{voice-agent,watermark}` | voice-engineer | imaj, compose, ağ `devops` |
| `infra/{limits.toml,models.toml,litellm}` | devops | anahtarı ekleyen ya da kaldıran modül sahibi (yeni ya da kaldırılan kısıt anahtarının satırı: Kaynağa bağlı dosyalar); `infra/litellm` dış sözleşmesi public-api-engineer |
| `infra/` (geri kalanı, `infra/host/update.sh` dahil), `.github/`, `tools/` | devops | — |
| `catalog/*.yaml`, `catalog/README.md` | platform-engineer | danışılan ve veto `ai-quality` |
| `catalog/{guardrails,marketplace}` | platform-engineer | guardrails: `ai-quality` |
| `catalog/{harness,skills}` | agent-engineer | — |
| `catalog/mcp` | integrations-engineer | — |
| `catalog/voices` | voice-engineer | — |
| `evals/` | ai-quality | — |
| `frontend/` | frontend-engineer | — |
| `frontend/e2e/`, `frontend/src/test/`, `frontend/playwright.config.ts` | test-engineer | frontend-engineer |
| `backend/tests/{conftest,baseline,arch_rules,code_standard_rules,workflow_instances}.py`, kök `__init__.py` ve `test_*.py`, `backend/tests/{baselines,fixtures,db,live,conformance}` | test-engineer | korunan dosyanın sahibi |
| `backend/tests/contracts/{conftest,world,deletion_support}.py` (ortak sözleşme fikstürü ve deseni) | test-engineer | sözleşmesi kullanılan modül sahibi |
| `docs/planlar/` | planner | — |
| docs/03 dış API bölümleri, örnek istemciler | public-api-engineer | yüzeyin sahibi |

**`apps/portal_api`, `apps/ops_api` ve `apps/shared`:**

| Yol | Sahip | Danışılan / onay |
|---|---|---|
| `backend/apps/portal_api/api/{platform,inference,studio,conversations,evaluation,marketplace,guard,docgen}`, `backend/apps/portal_api/wiring/{platform,studio,conversations,evaluation,guard,docgen}.py` | platform-engineer | — |
| `backend/apps/portal_api/api/{harness,sandbox}`, `backend/apps/portal_api/wiring/{harness,tasks}.py` | agent-engineer | `api/harness/tasks.py` içindeki `public` router ve şemaları: public-api-engineer onayı |
| `backend/apps/portal_api/api/connections`, `backend/apps/portal_api/wiring/connections.py` | integrations-engineer | — |
| `backend/apps/portal_api/api/knowledge`, `backend/apps/portal_api/wiring/knowledge.py` | rag-engineer | — |
| `backend/apps/portal_api/api/voice`, `backend/apps/portal_api/wiring/voice.py` | voice-engineer | — |
| `backend/apps/portal_api/api/views/embed.py`, `backend/apps/portal_api/embed_static` | public-api-engineer | platform-engineer |
| Süreç kökü `backend/apps/portal_api/{__init__,main,config,dependencies,cli}.py` | platform-engineer | — |
| Ortak `backend/apps/portal_api/api/{__init__,schemas,uploads}.py`, `backend/apps/portal_api/api/views/{__init__,overview,schemas,usage}.py`, `backend/apps/portal_api/wiring/{__init__,jobs,views}.py` | platform-engineer | ilgili modül sahibi |
| Bileşim görünümleri ve adaptörleri `backend/apps/portal_api/{views,adapters}` | platform-engineer | ilgili modül sahibi; `views/embed.py`, `views/embed_service.py` için public-api-engineer |
| `backend/apps/ops_api/{__init__,main,config,dependencies,cli}.py`, `backend/apps/ops_api/{api,commands,views,wiring}` | platform-engineer | ilgili modül sahibi (ör. `api/voice_lexicon.py` → voice-engineer) |
| Ortak bileşim paketi `backend/apps/shared` (süreç değil, ADR-069 ek 1) | platform-engineer | ilgili modül sahibi |

**Kuralla belirlenen sahip:** `backend/migrations` → göçü yazan modül sahibi (aşağıda göç başı); `backend/scripts` →
betiğin modülünün sahibi; `backend/tests/modules/<m>` ve `backend/tests/contracts/<m>` → modül sahibi;
`backend/tests/{core,agent_service,portal_api}` → test edilen kodun sahibi (`core` → platform-engineer); alan
belgeleri (`docs/02-veri-modeli.md`, `docs/03-api-sozlesmesi.md`, `docs/06-rag-hatti.md` …) → değişen kodun sahibi, kodla aynı commit'te.

**Ajan dışı:** `docs/ANAYASA.md`, `docs/adr/`, `CLAUDE.md`, `.claude/` → TL onayı ve anayasa değişikliği incelemesi
(taslak `planner`); `docs/denetim/` → yönetici, denetmen metnini değiştirmeden.

**Dış API (karışık dosya):** dosya modül sahibinindir; dış router nesnesi, dış şemalar, hata kodu ve HTTP durumu
değişikliği `public-api-engineer` onayı olmadan yapılmaz (§11 Yetki).

## Akış (§10'un ekipteki karşılığı, ADR-105)

1. **Görev** — TL: kapsam ve kabul ölçütü.
2. **Plan** — `planner`, tek sayfa: amaç, kabul ölçütleri, etki haritası, riskli alanlar (güvenlik ve yetki, kiracı,
   veri, dış API, kalite veto alanı), modül (§2) ve sözleşme / şema taslağı (alan düzeyi), adım → sahip ve test
   seviyesi (§9), en çok 3 TL sorusu; altyapı / dış bileşen işinde ön doğrulama çıktısı. Uygulama ayrıntısı yok.
   **Dur:** TL'ye sunulur.
3. **TL onayı** — onaylanan plan `TL onayı:` satırıyla commit edilir.
4. **Tasarım kapısı (tek tur)** — `auditor` o commit'teki planı kendisi okur; değişiklik §11 veto konusuna
   dokunuyorsa `security`, dış API'de `public-api-engineer`, veto alanında `ai-quality` aynı turda bakar. Kaydı yönetici
   aynen yazar. `UYGUN` → kod (`TESLİM NOTLARI` görev özetine girer); `YENİDEN` (bulgu aşağıdaki üç tetikten birine
   giriyorsa (tasarımda da aynı liste) ya da plan riskli alanı işaretlememiş ama içeriği §11 veto konusuna veya dış
   API'ye dokunuyorsa) → yeni plan sürümü, TL onayı, tek tur; `UYGUN DEĞİL` → dur.
5. **Uygulama** — sahip ajan planın ve notların kapsamını yazar. Yazmadan önce etki haritasını güncel HEAD'de yeniden
   ölçer, davranış değişikliğinin çağıran, test, eval ve belge tüketicilerini `git grep` ile arar. Adım başı commit,
   `Denetim:` satırıyla; push yok. Keşif `Keşif:` satırıyla (aşağıda).
6. **Öz-kontrol** — §13 bitti tanımı ve kapı komutları (`backend-gates` / `frontend-gates`), çıkış koduyla.
7. **Teslim kapısı (tek kontrol)** — aşama sonunda, push'tan önce `reviewer`, `auditor`; değişiklik §11 veto
   konusuna dokunuyorsa `security` / `ai-quality`, dış API'de `public-api-engineer` birlikte. Kod ya da test bulgusu aynı kapıda
   kapanır: düzeltme commit'i, bulguyu veren rol açık bulguları ve düzeltme commit'lerinin diff'inin tamamını okur;
   düzeltme diff'i açık bulguların dışına çıkıyorsa kapanış verilmez (o değişiklik keşif ya da tetik olarak
   değerlendirilir); kapı komutları düzeltmeden sonra yeniden koşar ve sonuç aynı bölüme yazılır; karar aynı kayıt
   bölümüne.
8. **Push** — TL isteyince → CI → birleştirme.

**Yönetici (ana oturum):** işi sahiplik matrisine göre böler, görev özeti yazar, çakışmayı önler (aynı dosya aynı anda
iki ajana verilmez), kayıt bölümlerini yazıp commit'ler, raporları TL'ye aktarır. Planı `planner`, kodu sahip ajan
yazar; `test-engineer` gerektiğinde çağrılır. **Dur ve rapor et:** yeni tur tetiği, hazır çözüm bulunamaması (yama
değil, TL'ye seçenek; §1.1), denetmen UYGUN DEĞİL. "Başla", "devam et" kapı atlatmaz. TL isteğini aşan öneri plana
konmaz; önce TL'ye ayrı soru olarak, maliyetiyle gider.

**Keşif ve tetik (ADR-105 madde 5).** Kod sırasında çıkan her şey keşiftir: planı iptal etmez, tur açmaz. Sahip ajan
çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar. Başka sahibin dosyası gerekiyorsa yönetici o sahibe adım verir
(yine keşif). Yeni tur yalnızca üç tetikte:
- kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
- kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı);
- güvenlik ya da yetki, kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış API'ye planda olmayan bir dokunuş.

Tetikte ajan durur, yönetici TL'ye tek soru sorar. Tür belirsizse tetiktir. Test silme
ya da atlatma, beklentiyi zayıflatma, planlanan testi daraltma, kabul ölçütünü gevşetme, kapı atlatma ve denetmen
kararını yorumlama hiçbir durumda yapılmaz. İş sonunda TL'ye tek özet: yapılan, keşif tablosu, açık riskler, ölçüm.

**Bağımsızlık (§11):** kodu yazan `auditor` / `reviewer` / `ai-quality` rolünü üstlenmez; `planner` kendi planını
denetlemez; `security` kendi testinin geçmesine dayanarak veto kararı vermez; `test-engineer` kendi kodunu `reviewer`
olarak incelemez.

## Görev özeti (yönetici → ajan)

```text
Görev:      <tek cümle>
Plan:       docs/planlar/<ad>.md @ <plan-sha>, adım <n>; kayıt docs/denetim/<kayıt>.md (UYGUN)
Yazacağın:  <yollar>            Dokunma: <yollar / başka ajanın açık dosyaları>
Kabul:      <ölçüt>             Kapılar: <backend-gates / frontend-gates bölümü>
Etki: <plandaki etki haritası satırları; HEAD'de yeniden ölç; davranışın çağıran / içe aktaran, test, eval ve belge
tüketicilerini zorunlu ara; listede olmayan → `Keşif:`; tetikse → dur> Notlar: <tasarım kaydının TESLİM NOTLARI; yoksa
"yok"> Danış: <danışılan / onay veren rol>
```

## Rapor (ajan → yönetici)

```text
Yapılan:      <kısa liste>
Commit'ler:   <sha> <başlık>
Dosyalar:     <yol> (+eklenen / -silinen)
Kapılar:      <komut> → çıkış kodu, özet satırı
Sapmalar:     yok | <plan dışı her şey, gerekçesiyle>
Açık kalanlar: <doğrulanamayan risk, TL'ye soru>
```

## Paralel çalışma ve göç başı

- Paralellik yalnızca **aynı aşamanın içinde** (§10 "aynı anda tek aşama kodu"); ayrı aşamalar ancak yazılı TL
  istisnasıyla (iş kaydında `TL kararı` bölümü).
- Yalnızca kendi yolların: `git commit -F <ileti> -- <yollar>`; index'i değiştiren `git add` ayrı komutla (aynı komutta
  hook engeller). Başkasının açık dosyasına dokunma.
- Üretilen dosyalar (`frontend/src/lib/openapi.json`, `frontend/src/lib/api-types.gen.ts`, docs/03 üretilen
  bölümleri) commit'ten hemen önce güncel HEAD'den yeniden üretilir.
- **Kaynak adımı tüketicinin derlemesini kırmaz (ADR-098 ek 2, ek 3):** başka sahipli tüketicisi olan şema
  değişikliğinde kaynak adımın commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` de yeşil olmalı. Adım sırası (yeni alan, enum değeri
  ekleme / kaldırma, alan kaldırma, yeniden adlandırma): `.claude/agents/planner.md` › İş bölümü.
- **Kaynağa bağlı dosyalar (ADR-098 ek 1, ek 3, ek 4, ek 5, ek 6) — kapalı liste:** yalnızca `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}`, docs/03'ün üretilen bölümleri, `infra/limits.toml`'da yeni ya da kaldırılan kısıt anahtarının satırı (kaldırmada anahtarı kullanan kod kalmamış, satır katalogdan silen commit'te silinir; değer değişikliği hariç) ve taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ESLint toplu bastırma dosyası, ruff `noqa` tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma; taban dosyalarında kural düzeltmesiyle kalkan (yanlış pozitif) satırı silme — kural düzeltmesi önceden ADR ekiyle onaylı, satırın kodu değişmeden, kırmızı örnek gerçek ihlali yakalarken, iletide öğe adıyla (ADR-098 ek 4 madde 2 b); `backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a); `infra/openbao/db-roles.toml`'da yalnızca `python -m scripts.db_roles toml` çıktısı olan satırlar (sahip devops; bir sürece modül rolü ekleyen satırda ayrıca `security` danışması ve `Güvenlik danışması:` ileti satırı; ADR-098 ek 5 madde 3). Bunlar testler gereği
  kaynağı değiştiren sahibin commit'ine girer; dosyanın sahibi danışılandır. Commit iletisinde her biri için satır:
  `Bağlı dosya: <yol> (sahip: <rol>, danışıldı)`. Listeye ekleme ADR ekidir; listede olmayan yol için "yalnızca
  kendi yolların" kuralı geçerlidir. Yeni enum değerinin ön yüz satırları listede değildir: frontend-engineer kendi
  adımında, kaynaktan önce yazar (ADR-098 ek 3).
- **Göç başı:** bir aşamada aynı anda tek ajan göç yazar (yönetici atar). Commit'ten önce `down_revision` güncel HEAD'in
  başına bağlanır ve `cd backend && uv run alembic heads` tek baş gösterir; iki baş varsa commit atılmaz.

## Kayıt ve trailer (§10 › Otomatik denetim, `.github/scripts/tl_approval.py`)

- Her commit iletisinde `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"`; söz tireden hemen sonra tırnak içinde.
- `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgesine dokunan commit'te ayrıca
  `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. Betik kararı kayıttaki son `Tasarım kapısı` bölümünden okur; o
  bölümün ilk iki satırı `PLAN SÜRÜMÜ` (ilk SHA = atıftaki SHA) ile `KARAR: UYGUN` olmalı; SHA commit'in atası olmalı;
  plan o SHA'dan beri değişmemiş, kayıt yalnızca sona eklenmiş olmalı (kaydın eklendiği commit'ten atıf yapan commit'e
  kadar her sürüm bir öncekini önek olarak içerir). Denetmenin kararı düşürmesi (§12) aynı `PLAN SÜRÜMÜ` ile yeni bir
  `Tasarım kapısı` bölümüdür. ADR-105 yürürlük commit'inin torunu olan commit'te eklenen kayıt bölümlüdür; bölümsüz
  dosya yalnızca öncekilerde tek tasarım bölümüdür.
- **Tek seferlik TL istisnası (ADR-098 ek 5 madde 4):** kapalı listede olmayan başka sahipli dosyaya TL'nin yazılı
  kararıyla dokunan commit'te `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt
  docs/denetim/<kayıt>.md)`. `Bağlı dosya:` yalnızca kapalı liste içindir.
- **Keşif (ADR-105 madde 5):** `Keşif: <ne> — <çözüm>` (betik denetlemez; teslim kapısı denetler).
- **`.claude` yolları (ADR-098 ek 5 madde 5):** kodu taşıyan / bölen commit `.claude` yol ve çapa başvurusunu aynı
  commit'te günceller (yalnızca yol); ileti satırı `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski> → <yeni>`.
- Muaf: yalnızca anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit `Denetim:` istemez (TL onayı
  ister); `Kapı muafı: yazım` yalnızca `docs/` Markdown yazım düzeltmesinde; `Acil:` yalnızca üretim kesintisinde.
- Commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` **tek başına** koşulur, çıkış kodu okunur
  (`| tail` ile zincirlenmez). Ajan hook'u (`.claude/settings.json`) her `git commit -F` öncesinde
  `tl_approval.py --pending`'i kendisi koşar; hook CI'ın yerini tutmaz.
- Denetmen dosya yazmaz; kaydı yönetici metni değiştirmeden `docs/denetim/` altına yazar (adlandırma
  `docs/denetim/README.md`).

## Testi kim yazar

- Değişikliği yapan sahip kendi değişikliğinin testini, test hangi dizinde olursa olsun yazar; dizin sahibi
  (`test-engineer`) ortak fikstür, sahte taban ve deseni tutar.
- **Modül sözleşme testi** (`backend/tests/contracts/<m>`; sağlayıcı ve kullanıcı tarafı, §9) sözleşmeyi değiştiren
  modül sahibinindir.
- **Dış API sözleşme testi** (dış alan, hata kodu, HTTP durumu): dış yüzeyi değiştiren sahip ajan yazar,
  `public-api-engineer` onaylar ve dış sözleşme test desenini tutar. Örnek: agent-engineer
  `backend/apps/agent_service/api/chat.py`'de dış alanı değiştirirse testi agent-engineer yazar, public-api-engineer
  onaylar.
- E2E senaryoları (`frontend/e2e/`) `test-engineer`'ındır; E2E yalnızca TL isteyince koşulur.
