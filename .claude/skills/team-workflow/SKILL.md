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
| `backend/modules/{platform,inference,studio,conversations,evaluation,marketplace,guard}` | platform-engineer | evaluation: set, eşik ve veto `ai-quality`; inference: LiteLLM ve `models.toml` `devops` ile |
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
| `infra/{mcp-egress,webhook-egress,mcp-demo}` | integrations-engineer | imaj, compose, ağ `devops` |
| `infra/{voice-agent,watermark}` | voice-engineer | imaj, compose, ağ `devops` |
| `infra/{limits.toml,models.toml,litellm}` | devops | anahtarı ekleyen modül sahibi (yeni kısıt anahtarı satırı: Kaynağa bağlı dosyalar); `infra/litellm` dış sözleşmesi public-api-engineer |
| `infra/` (geri kalanı, `infra/host/update.sh` dahil), `.github/`, `tools/` | devops | — |
| `catalog/*.yaml`, `catalog/README.md` | platform-engineer | danışılan ve veto `ai-quality` |
| `catalog/{guardrails,marketplace}` | platform-engineer | guardrails: `ai-quality` |
| `catalog/{harness,skills}` | agent-engineer | — |
| `catalog/mcp` | integrations-engineer | — |
| `catalog/voices` | voice-engineer | — |
| `evals/` | ai-quality | — |
| `frontend/` | frontend-engineer | — |
| `frontend/e2e/`, `frontend/src/test/` | test-engineer | frontend-engineer |
| `backend/tests/{conftest,baseline,arch_rules,code_standard_rules,workflow_instances}.py`, kök `__init__.py` ve `test_*.py`, `backend/tests/{baselines,fixtures,db,live,conformance}` | test-engineer | korunan dosyanın sahibi |
| `backend/tests/contracts/{conftest,world,deletion_support}.py` (ortak sözleşme fikstürü ve deseni) | test-engineer | sözleşmesi kullanılan modül sahibi |
| `docs/planlar/` | planner | — |
| docs/03 dış API bölümleri, örnek istemciler | public-api-engineer | yüzeyin sahibi |

**`apps/portal_api`, `apps/ops_api` ve `apps/shared`:**

| Yol | Sahip | Danışılan / onay |
|---|---|---|
| `backend/apps/portal_api/api/{platform,inference,studio,conversations,evaluation,marketplace,guard}`, `backend/apps/portal_api/wiring/{platform,studio,conversations,evaluation,guard}.py` | platform-engineer | — |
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

## Akış (§10'un ekipteki karşılığı)

1. **Görev** — TL: kapsam ve kabul ölçütü.
2. **Plan** — `planner` `docs/planlar/` altında yazar: sayfa 1 TL için (en çok 3 karar sorusu), teknik ek (modül,
   sözleşme, hazır çözüm notu §6, yama şüphesi §1.1, test planı §9, iş bölümü). **Dur:** TL'ye sunulur.
3. **TL onayı** — onaylanan plan `TL onayı:` satırıyla commit edilir.
4. **Tasarım kapısı** — `auditor` o commit'teki planı kendisi okur. Kaydı yönetici aynen yazar. **Dur:** UYGUN değilse
   kod yok; ŞARTLI UYGUN kod izni değildir. UYGUN kayıttaki `TESLİM NOTLARI` görev özetine girer, uygulamada
   karşılanır. Üçüncü tur gerekirse önce TL'ye "böl / daralt / devam" (ADR-102 madde 5).
5. **Uygulama** — sahip ajan yalnızca UYGUN planın kapsamını yazar. Yazmadan önce planın etki haritasını güncel HEAD'de
   yeniden ölçer ve davranış değişikliğinin çağıran / içe aktaran, test, eval ve belge tüketicilerini `git grep` ile
   zorunlu olarak arar (§10). Adım başı commit, `Denetim:` satırıyla; push yok.
6. **Öz-kontrol** — §13 bitti tanımı ve kapı komutları (`backend-gates` / `frontend-gates`), çıkış koduyla.
7. **İnceleme** — `reviewer`, hat sonunda toplu; sahipler arası zincirde (başka sahibin adımının girdisi olan commit)
   bağımlı adım başlamadan (ADR-098 ek 5 madde 2); veto alanındaysa `security` / `ai-quality` ve dış yüzeyse
   `public-api-engineer` onayı commit başına.
8. **Teslim kapısı** — `auditor`, aşama sonunda, push'tan önce.
9. **Push** — TL isteyince.

**Yönetici (ana oturum):** işi sahiplik matrisine göre böler, görev özeti yazar, çakışmayı önler (aynı dosya aynı anda
iki ajana verilmez), denetmen kaydını yazıp commit'ler, raporları TL'ye aktarır. Planı `planner`, kodu sahip ajan yazar;
`test-engineer` gerektiğinde çağrılır. **Dur ve rapor et:** plan dışı değişiklik (planda yazılması zorunlu türden olup
etki haritasında olmayan tüketici dahil, §10), yeni bağımlılık ya da teknoloji (§6, §8), hazır çözüm bulunamaması (yama
değil, TL'ye seçenek; §1.1), denetmen UYGUN DEĞİL. "Başla", "devam et" kapı atlatmaz. TL isteğini aşan öneri (genelleme,
yeni kural, komşu iş) plana konmaz; önce TL'ye ayrı soru olarak, maliyetiyle gider (ADR-102 madde 5).

**Uygulamada çıkan değişiklik (ADR-102 madde 2):** ajan durur, yönetici türü belirler.
- **(A) Uygulama kararı** (yönetici, kalıcı). Kapsamı:
  - planın adını vermediği iç ad, hat içi sıra, planın listelediği eşdeğer seçenek;
  - planlanan değişikliğin uygulamada bulunan içe aktarma, çağıran, test beklentisi (planlanan davranıştan türeyen),
    belge cümlesi ya da eval betiği tüketicisi;
  - plan metniyle gerçekleşen arasındaki davranışsız fark.

  Kayıt kuralı:
  - Aynı sahibin kendi yolundaysa commit iletisinde `Tüketici: <yol> — <neden>` yazılır.
  - Başka sahipliyse ya da plan metni farkıysa karar `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye
    yazılır, iletide `Yönetici kararı: docs/denetim/<kayıt>.md` bulunur ve iş o sahibin adımıdır.
  - Veto ve dış yüzey onayı commit başına kalır.
  - Kararlar iş sonunda TL'ye tek tabloyla raporlanır; (B) kayıtları aynı tabloda ayrı sütunda.
- **(B) TL'ye tek soru, plan sürümü yok.** Örnek konular: kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki
  eşiği / seti değiştirmeyen ölçüm ayrıntısı; teste ekleme. Kayıt `<tarih>-tl-karar-<plan>-<konu>.md`.
- **(C) Yeni plan sürümü + tasarım kapısı.** Bu türe girenler:
  - amaç ya da iş listesi, kabul ölçütü;
  - kullanıcıya görünen davranış (yalnızca metni (B));
  - dış yüzey, veri ve saklanan ad;
  - güvenlik, kiracı ve yetki;
  - veto alanında (`security`, `ai-quality`) eşik, set ya da ölçüm tabanı;
  - bağımlılık, §6 seçimi, yama;
  - sahiplik ve istisnaları, kural kapsamı;
  - anayasa / `.claude` metnindeki ad ve yol; planın sabitlediği ad ve yol.

Test silme ya da atlatma, test beklentisini zayıflatmak (assert kaldırma ya da gevşetme, skip / xfail, toleransı
genişletme) ya da planlanan testi daraltmak (seviye, kapsam), kabul ölçütünü gevşetme, kapı atlatma ve denetmen
kararını yorumlama hiçbir türe girmez. Tür belirsizse (C) geçerlidir. İş sonunda TL'ye tek özet verilir: yapılan,
uygulama kararları ve (B) kayıtları tablosu, açık riskler, ölçüm.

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
tüketicilerini zorunlu ara → (A); zorunlu türde listede olmayan → dur> Notlar: <tasarım kaydının TESLİM NOTLARI; yoksa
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
  istisnasıyla (emsal `docs/denetim/2026-11-23-izin-dz4-dz5-paralel.md`).
- Yalnızca kendi yolların: `git add <yollar> && git commit -F <ileti> -- <yollar>`. Başkasının açık dosyasına dokunma.
- Üretilen dosyalar (`frontend/src/lib/openapi.json`, `frontend/src/lib/api-types.gen.ts`, docs/03 üretilen
  bölümleri) commit'ten hemen önce güncel HEAD'den yeniden üretilir.
- **Kaynak adımı tüketicinin derlemesini kırmaz (ADR-098 ek 2, ek 3):** başka sahipli tüketicisi olan şema
  değişikliğinde kaynak adımın commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` de yeşil olmalı. Yeni alan varsayılan değersiz
  `T | None = None` (üretilen tipte `?:`); yeni enum değerinde önce frontend-engineer `enumMap` satırını ve
  `locales/en` karşılığını yazar, sonra kaynak değeri ekler; enum değeri kaldırmada üç adım: tüketici değişmez
  başvuruları kaldırır → kaynak değeri kaldırır → tüketici satırı ve çevirisini siler (iş listesi
  `npm run enum-trial -- --remove <Şema>=<değer>`); alan kaldırma / daraltmada önce tüketici; yeniden adlandırma ekle →
  geç → kaldır. Ayrıntı: `.claude/agents/planner.md` › İş bölümü.
- **Kaynağa bağlı dosyalar (ADR-098 ek 1, ek 3, ek 4, ek 5) — kapalı liste:** yalnızca `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}`, docs/03'ün üretilen bölümleri, `infra/limits.toml`'da yeni kısıt anahtarı satırı ve taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ESLint toplu bastırma dosyası, ruff `noqa` tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma; taban dosyalarında kural düzeltmesiyle kalkan (yanlış pozitif) satırı silme — kural düzeltmesi önceden ADR ekiyle onaylı, satırın kodu değişmeden, kırmızı örnek gerçek ihlali yakalarken, iletide öğe adıyla (ADR-098 ek 4 madde 2 b); `backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a); `infra/openbao/db-roles.toml`'da yalnızca `python -m scripts.db_roles toml` çıktısı olan satırlar (sahip devops; bir sürece modül rolü ekleyen satırda ayrıca `security` danışması ve `Güvenlik danışması:` ileti satırı; ADR-098 ek 5 madde 3). Bunlar testler gereği
  kaynağı değiştiren sahibin commit'ine girer; dosyanın sahibi danışılandır. Commit iletisinde her biri için satır:
  `Bağlı dosya: <yol> (sahip: <rol>, danışıldı)`. Listeye ekleme ADR ekidir; listede olmayan yol için "yalnızca
  kendi yolların" kuralı geçerlidir. Yeni enum değerinin ön yüz satırları listede değildir: frontend-engineer kendi
  adımında, kaynaktan önce yazar (ADR-098 ek 3).
- **Göç başı:** bir aşamada aynı anda tek ajan göç yazar (yönetici atar). Commit'ten önce `down_revision` güncel HEAD'in
  başına bağlanır ve `cd backend && uv run alembic heads` tek baş gösterir; iki baş varsa commit atılmaz.

## Kayıt ve trailer (§10 › Otomatik denetim, `.github/scripts/tl_approval.py`)

- Her commit iletisinde `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"`; söz tireden hemen sonra tırnak içinde.
- `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgesine dokunan commit'te ayrıca
  `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. Betik kaydın `KARAR:` satırında yalnızca UYGUN'u kabul eder; SHA
  kaydın `PLAN SÜRÜMÜ` satırındaki ilk SHA olmalı, commit'in atası olmalı; plan o SHA'dan beri, kayıt da eklendiği
  commit'ten beri değişmemiş olmalı.
- **Tek seferlik TL istisnası (ADR-098 ek 5 madde 4):** kapalı listede olmayan başka sahipli dosyaya TL'nin yazılı
  kararıyla dokunan commit'te `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt
  docs/denetim/<kayıt>.md)`. `Bağlı dosya:` yalnızca kapalı liste içindir.
- **Yönetici kararı (ADR-102 madde 2 A):** başka sahipli tüketiciyi ya da plan metni farkını uygulayan commit'te
  `Yönetici kararı: docs/denetim/<kayıt>.md`; aynı sahibin kendi yolundaki uygulama tüketicisinde
  `Tüketici: <yol> — <neden>` (betik denetlemez; reviewer ve teslim kapısı denetler).
- **`.claude` yolları (ADR-098 ek 5 madde 5):** kodu taşıyan / bölen commit `.claude` yol ve çapa başvurusunu aynı
  commit'te günceller (yalnızca yol); ileti satırı `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski> → <yeni>`.
- Muaf: yalnızca anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit `Denetim:` istemez (TL onayı
  ister); `Kapı muafı: yazım` yalnızca `docs/` Markdown yazım düzeltmesinde; `Acil:` yalnızca üretim kesintisinde.
- Commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` **tek başına** koşulur, çıkış kodu okunur
  (`| tail` ile zincirlenmez).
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
