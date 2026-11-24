# AS — Mühendislik ekibi: 14 ajan, ortak bilgi önyüklemeli skill'lerde, kod örnekleri ve standartlarla

**Tamamlandı (2026-11-24):** teslim kapısı 2. tur UYGUN (`docs/denetim/2026-11-24-as-teslim-2.md`); 1. tur UYGUN DEĞİL
(`docs/denetim/2026-11-24-as-teslim.md`), TL "Plan kapsamında düzelt".

**Durum: sürüm 5 (2026-11-23). Sürüm 4 @ 778860d9 ŞARTLI UYGUN (`docs/denetim/2026-11-23-as-v4-tasarim.md`); dört şart
(§ "Şart → madde (sürüm 4 kaydı)") işlendi; denetmen tasarım kapısı (3. tur) bekliyor. Sürüm 3 @ 7a78fc3f ŞARTLI UYGUN
(`docs/denetim/2026-11-23-as-v3-tasarim.md`); 12 şart ve TL kararları sürüm 4'te işlendi.** TL onayı: 2026-11-23 — "13 artı dış api rolü
agentları oluştur, kod örnekleri ve standartlarla birlikte". TL kararları (2026-11-23, sürüm 3 şartları üzerine):
"Ortak bilgi skill olsun", "AS'den sonra ayrı plan", "Talimat düzeyinde kalsın", "Evet, onay yetkisi".
Geçmiş: sürüm 1 (yalnızca mevcut rolleri yeniden yazmak) reddedildi — "sadece mevcut rollere dokunuyorsun halbuki
platform büyüdü, bizim gerçek bir engineering team agent yapısı kurmamız lazım, skill dosyaları da yetersiz. Skille
gerek yoksa kaldır, hepsini agentlarla da yapabiliriz. ama api backend, front end, ... seninle paylaştığım repodan fikir
de alacaktır."; sürüm 2 (20 ajan) yerine TL 13 + dış API rolünü seçti. Amaç (TL): "bir daha böyle bir refactor
gerekmesin". Fikir kaynağı ECC (github.com/affaan-m/ECC): rol ayrımı, rol dosyası düzeni, araç kısıtı, inceleme bulgu
biçimi, dar inceleme listeleri; ECC metni, hook'u, betiği alınmaz.

## Bağlam

- §11'de 9 ajan rolü; platform 11 modül, 11 süreç (`backend/apps/`), ayrı imajlar, k3s sandbox kümesi, GPU sunucusu,
  Keycloak / OpenBao / LiteLLM, izleme yığını.
- **Sahipsiz alanlar:** `voice` (ADR-088/089), `marketplace` (ADR-062), dış API (`/v1/*`, gömülü sohbet, LiteLLM'in
  OpenAI uyumlu model API'si); dış API değişiklik duyurusu §17'de boşluk (ADR-095).
- **Rol dosyaları ince** (~40–90 satır): yasakları söyler, doğru yazımı, ortak yardımcıyı, kapı komutlarını ve dersleri
  söylemez. DZ1–DZ5'in ~200 commit'lik düzeltmesi büyük ölçüde bu boşluktan doğdu.
- **Skill mekanizması:** ajan dosyasının `skills:` alanı listelenen skill'in tam içeriğini ajan açılırken bağlamına
  yükler (Claude Code alt ajan belgesi, code.claude.com/docs/en/sub-agents). Ortak bilginin birçok ajana "oku"
  talimatından güçlü yolu budur. Bugünkü 6 skill bu alanla bağlanmamış, ana oturumda tetiklenmeyi bekliyor.

## Hedef: 14 ajan

| Grup | Ajan | Sahip olduğu alan | Araçlar | Bugünkü karşılığı |
|---|---|---|---|---|
| Yön | `planner` | Tasarım + plan (modül, sözleşme, veri akışı, dosya listesi, desen örneği, ADR taslağı); `docs/planlar/` biçimi; işin ajanlara bölünmesi | Read, Grep, Glob, Bash, Write, Edit (yazma talimatla `docs/planlar/` ve ADR taslağıyla sınırlı) | yok; ECC planner + code-architect |
| | `auditor` | Tasarım / teslim kapısı, anayasa incelemesi, düzenli sapma denetimi | Read, Grep, Glob, Bash, WebFetch, WebSearch (yazma aracı yok) | aynı |
| Arka uç | `platform-engineer` | `modules/{platform,inference,studio,conversations,evaluation,marketplace}`, `hisar_core`, `apps/{portal_api,ops_api,litellm_admin}` içinde bu modüllerin bileşimi (`api/<m>/`, `wiring/<m>.py`), süreç kökü ve **modüle ait olmayan ortak dosyalar** (`wiring/` kök dosyaları — `events`, `jobs`, `transaction`, `views`; `api/` kök dosyaları — `health`, `schemas`, `uploads`; `api/views/*` (`embed.py` hariç); `ops_api/{api,commands,views}`; danışılan: ilgili modül sahibi), kök asistan şablonları `catalog/*.yaml` + `catalog/README.md` (studio okur; danışılan ve veto `ai-quality`), `catalog/guardrails` (platform koruma kuralı verisi; danışılan `ai-quality`), `catalog/marketplace`, bu modüllerin göçleri | hepsi | `backend` |
| | `public-api-engineer` | Dış sözleşme: aşağıdaki "Dış API" tablosu; sürümleme ve geriye uyum, değişiklik duyurusu, dış API sözleşme testleri, docs/03 dış bölümleri, örnek istemciler; DZ6 | hepsi | yok (yeni) |
| | `agent-engineer` | `modules/{harness,sandbox}`, `apps/{agent_service,sandbox_service,sandbox_egress}`, `apps/portal_api/api/{harness,sandbox}/` ve `wiring/{harness,tasks}.py`, `catalog/{harness,skills}` | hepsi | `ai-engineer` (harness + sandbox) |
| | `integrations-engineer` | `modules/connections`, `apps/api_bridge`, `apps/portal_api/api/connections/`, `wiring/connections.py`, `catalog/mcp`, `infra/{mcp-egress,webhook-egress,mcp-demo}` kodu | hepsi | `ai-engineer` (connections) |
| | `rag-engineer` | `modules/knowledge`, `apps/{rag_service,ingest_worker}`, `apps/portal_api/api/knowledge/`, `wiring/knowledge.py` | hepsi | aynı (genişler) |
| | `voice-engineer` | `modules/voice`, `apps/voice_service`, `apps/portal_api/api/voice/`, `wiring/voice.py`, `infra/{voice-agent,watermark}` kodu, `catalog/voices` | hepsi | yok (yeni) |
| Ön yüz | `frontend-engineer` | `frontend/` (portal, operatör konsolu; `frontend/e2e/` hariç — `test-engineer`, danışılan `frontend-engineer`), tasarım sistemi, erişilebilirlik, görsel doğrulama | hepsi | `frontend` |
| Altyapı | `devops` | `infra/` (yukarıdaki kod dizinleri hariç; imaj, compose, ağ onların da altyapısı), `.github/`, `tools/`, `update.sh`, izleme ve alarm, yedek, GPU, sandbox kümesi; `infra/limits.toml`, `models.toml`, `infra/litellm` (danışılan: anahtarı ekleyen modül sahibi) | hepsi | aynı |
| | `security` | Çapraz: RLS, yetki, sır, denetim kaydı, dış erişim; veto | Read, Grep, Glob, Bash, Write, Edit (yazma talimatla güvenlik testleriyle sınırlı) | aynı |
| Kalite | `test-engineer` | Test altyapısı ve desen (fikstür, sahte taban, testcontainers, `frontend/src/test/`), `frontend/e2e/` (E2E senaryolarının tek sahibi; danışılan `frontend-engineer`), kararsız test kök nedeni, kapsam analizi; `backend/tests/` ortak dosyaları (`conftest`, `baseline.py`, mimari testler) | hepsi | yok (E2E `ai-quality`'den) |
| | `ai-quality` | `evals/` (değerlendirme ve koruma kuralı ölçüm setleri dahil), değerlendirme setleri, LLM-as-judge, yayın kapısı eşikleri, Langfuse deneyleri; veto | hepsi | aynı (E2E çıkar) |
| | `reviewer` | Kod kapısı: doğruluk, çok kiracılık, gizlilik, yetki; dar listeler (sessiz hata, tip tasarımı, FastAPI, React, dış API sözleşmesi, göç) | Read, Grep, Glob, Bash (yazma aracı yok) | aynı |

`backend/migrations` → göçü yazan modül sahibi (aşağıda göç başı kuralı).
`backend/scripts` → betiğin modülünün sahibi. Modül testleri (`backend/tests/modules/<m>`, `tests/contracts/<m>`) →
modül sahibi.

**Araç kısıtı (TL "Talimat düzeyinde kalsın"):** makinece zorlanan tek kısıt araç adıdır (`tools`); `auditor` ve
`reviewer` yazma aracı olmadan kurulur. Yol düzeyindeki sınırlar (planner, security) talimattadır; Bash'i olan ajan
dosya yazabilir, ihlal teslim kapısında yakalanır. Rol dosyası bunu açıkça yazar.

**Kaldırılan ad:** `backend`, `ai-engineer`, `frontend`. Sürüm 2'den birleştirilenler: `architect` → `planner`;
`api-engineer` / `data-engineer` → modül sahibi kendi uç ve göçünü yazar, kurallar ortak skill'de ve `reviewer`
listesinde; `ui-engineer` → `frontend-engineer`; `sre` → `devops`; `build-fixer` → işin sahibi; `doc-writer` → belge
kodla aynı commit'te sahibinden.

### Dış API (sahiplik router nesnesi ve şema düzeyinde)

| Yüzey | Dosya (sahibi) | `public-api-engineer`'ın payı |
|---|---|---|
| Asistan sohbeti `/v1/chat/completions` | `apps/agent_service/api/chat.py` (agent-engineer) | uç ve gövde biçimi, OpenAI uyumluluğu |
| Koşular `/v1/runs` | `apps/agent_service/api/runs.py` (agent-engineer; içeride `harness/adapters/http_task_runs.py` de kullanır) | dış istemciye görünen alanlar ve durumlar |
| Görev tetiği `/v1/tasks` | `apps/portal_api/api/harness/tasks.py` (agent-engineer) | yalnızca `public` router ve şemaları |
| RAG `/v1` | `modules/knowledge/api/public.py` (rag-engineer) | uçlar ve şemalar |
| Ses `/v1/audio` | `modules/voice/api/public.py`, `batches.py` (voice-engineer) | uçlar ve şemalar |
| Gömülü sohbet `/embed/v1`, `/v1/embed/sessions` | `apps/portal_api/api/views/embed.py`, `apps/portal_api/embed_static/` (**public-api-engineer**; danışılan platform-engineer) | tamamı |
| Model API (LiteLLM, OpenAI uyumlu) | `infra/litellm` yapılandırması (devops) | dış sözleşme, uyumluluk notu, örnek istemci |

**Kural (karışık dosya):** dosya modül sahibinindir; dış router nesnesi, dış şemalar, hata kodu ve HTTP durumu
değişikliği `public-api-engineer` onayı olmadan yapılmaz (§11 Yetki — TL "Evet, onay yetkisi").

## Skill'ler (TL "Ortak bilgi skill olsun")

**Role özgü altı skill ajana katılır ve silinir;** ortak bilgi beş yeni skill olur ve ilgili ajanlara `skills:` ile
önyüklenir. Kısa adlar İngilizce (§4.2.1).

| Bugünkü skill | Gittiği yer |
|---|---|
| `new-endpoint` | `platform-engineer` (iç uç) ve `public-api-engineer` (dış uç) dosyaları — hata kataloğu (ADR-095), `OutModel.of`, `Page`, `Idempotency-Key` 8–200 ile güncellenerek |
| `multi-tenant-query` | yeni ortak skill `multi-tenancy` |
| `portal-screen` | `frontend-engineer` dosyası |
| `chunking-strategy` | `rag-engineer` dosyası |
| `evaluation-set` | `ai-quality` dosyası |
| `setup` | `devops` dosyası |

| Yeni ortak skill | İçerik | Önyükleyen ajanlar |
|---|---|---|
| `team-workflow` | Sahiplik matrisi (yukarıdaki tablolar), akış (§10'un ekipteki karşılığı), görev özeti ve rapor biçimi, paralel çalışma kuralları, kayıt ve trailer kuralı (`TL onayı:` tarih + söz; `Denetim: <kayıt> @ <plan SHA>`; `tl_approval.py`) | hepsi |
| `multi-tenancy` | `tenant_session`, RLS + FORCE + politika, uygulama süzgeci, ACL, yeni tablo listesi, çapraz kiracı testi, 404, vektör aramasında süzgeç | platform, public-api, agent, integrations, rag, voice, security, reviewer |
| `backend-gates` | Arka uç kapı komutları ve çıkış kodu okuma; göç turu; ortak yardımcılar (`hisar_core.*`, sözleşmeler) — ne için, nerede; arka uç sık hataları | arka uç ajanları, security, test-engineer, reviewer |
| `frontend-gates` | Ön yüz kapı komutları (`tsc -b`, vitest, prettier `src e2e`, eslint, `vite build` koşulu, `gen:api`); ortak yardımcılar (`lib/*`, `components/shared/*`, `can()`, `StatusTone`, `isLive`); ön yüz sık hataları | frontend-engineer, public-api-engineer, test-engineer, reviewer |
| `review-format` | Bulgu biçimi `[ÖNEM] başlık / Dosya: yol:satır / Sorun / Çözüm`, sonda "Koşulan testler" ve "Doğrulanamayan risk"; dar listeler (sessiz hata, tip tasarımı, FastAPI, React, dış API sözleşmesi, göç) | reviewer, auditor, security, ai-quality |

`docs/ekip.md` açılmaz (sürüm 3'teki belge); ortak bilgi `.claude/skills/` altında, anayasa düzeyinde korunur
(§10 Kapsam). Bu, sürüm 3 şart 7b'deki statü boşluğunu da kapatır.

## Ajan dosyası şablonu ve "kod örnekleri ve standartlar"

```
---
name · description (ne zaman çağrılır) · tools (inceleyenlerde yazma aracı yok) · skills: [team-workflow, …]
---
# <Rol>
Önce: docs/ANAYASA.md §…
## Sahiplik ve sınır        sahip olduğu yollar (team-workflow matrisi); dokunmadıkları ve kime devreder
## Yazmadan önce            kapı (§10) · ortak yardımcı (gates skill'i) · yığının kendi API'si (§8, kurulu paket);
                            yoksa dur, TL'ye seçenek (§1.1)
## Standartlar ve örnekler  kural → depodaki doğru örnek (çapa: dosya + tekil alıntı ya da dosya::sembol) →
                            kısa alıntı (≤ 15 satır) → denetleyen test
## Alan bilgisi             katılan skill'in güncel içeriği; alan belgeleri
## Rapor                    team-workflow biçimi
```

**Örnek çapası (sürüm 3 şart 2):** satır numarası kullanılmaz. İki biçim:
- `` `yol` ``+ alıntı çiti: alıntının ilk boş olmayan satırı, baştaki ve sondaki boşluklar kırpılarak, dosyada **tam
  bir kez** geçer;
- `` `yol::Sembol` `` ya da `` `yol::Sınıf.metot` ``: Python'da AST, TypeScript'te dışa aktarılan ad aramasıyla çözülür.

Örnek dosyanın yukarısına satır eklemek testi kırmaz; örnek kod silinir ya da değişirse kırar ve rol dosyası
güncellenir.

**Asgari örnek kalemleri (rol başına, depodaki gerçek dosyadan):**

| Ajan | Kalemler |
|---|---|
| `platform-engineer` | uç: router → servis → `OutModel.of` + `Page`; hata kataloğundan `AppError`; durum alanı sözleşme `StrEnum`'u; `Pg*` depo + UoW; göç (RLS'li yeni tablo; iki adımlı değer göçü 0108 / 0109); kısıt `limits.toml` + `Limit`; DBOS iş akışı sınıfı; sözleşme testi (sahte ↔ gerçek) |
| `public-api-engineer` | OpenAI uyumlu yanıt ve hata gövdesi; alan ekleme serbest / kaldırma ve anlam değişikliği duyuru ister; dış API sözleşme testi; docs/03 değişiklik notu satırı; örnek `curl` |
| `agent-engineer` | `create_agent` + ara katman (`wrap_model_call`, `request.override`); araç tanımı; onay = interrupt (`WriteGate`); `RunContext` → `runtime.context`; `count_tokens_approximately` / `trim_messages`; checkpointer |
| `integrations-engineer` | MCP bağlantı saga'sı (önce satır, sonra LiteLLM, `Idempotency-Key`); `clean_url` SSRF politikası; araç kuralı; api-bridge isteği |
| `rag-engineer` | `chunk(..., max_tokens=)`; hibrit arama + ACL süzgeci; vektör aramasında kiracı süzgeci; gömme boyutu `models.toml` |
| `voice-engineer` | ses ucu; Türkçe metin düzeltme domain'de; voice-agent ayrı imaj ve kilit; filigran yan konteyneri |
| `frontend-engineer` | form = react-hook-form + zod + `applyServerError`; TanStack Table; TanStack Router arama parametresi; sorgu anahtarı `lib/`'de; ince rota + `-<ad>/`; dört durum testi (`src/test/app-router.tsx`); `mutate` + `onSuccess`; tasarım tokeni; `useTenantLimits` |
| `devops` | compose servisi (healthcheck, 127.0.0.1, profil, adlandırılmış birim); `make` hedefi; `update.sh` bakım penceresi; alarm kuralı; sürüm sabitleme (`exclude-newer`, digest) |
| `security` | RLS testi; izin kataloğu ve `can`; kasa okuma yolu; denetim kaydı |
| `test-engineer` | sözleşme testi deseni; testcontainers; E2E senaryo kalıbı; kararsız test kök nedeni |
| `ai-quality` | değerlendirme seti biçimi; yargıç istemi; eşik; Langfuse deneyi |
| `planner` | plan iskeleti (bu planın biçimi); izleme tablosu; TL soruları öneriyle |

## Paralel çalışma ve göç başı (`team-workflow`; sürüm 3 şart 12)

- Paralellik yalnızca **aynı aşamanın içinde** (§10 "aynı anda tek aşama kodu"); ayrı aşamalar ancak yazılı TL
  istisnasıyla (emsal `docs/denetim/2026-11-23-izin-dz4-dz5-paralel.md`).
- Yalnızca kendi yolları (`git commit -F msg -- <yollar>`); üretilen dosyalar (`openapi.json`, `api-types.gen.ts`,
  docs/03) commit'ten hemen önce güncel HEAD'den yeniden üretilir (8074cf8d dersi); başkasının açık dosyasına dokunulmaz.
- **Göç başı:** bir aşamada aynı anda tek ajan göç yazar (yönetici atar). Commit'ten önce `down_revision` güncel HEAD'in
  başına bağlanır ve `uv run alembic heads` tek baş gösterir; iki baş varsa commit atılmaz.

## Anayasa etkisi (adım 0; anayasa değişikliği incelemesi)

1. §11 rol tablosu 14 ajanla (sahiplik sütunu yukarıdaki tablolarla); `voice`, `marketplace`, dış API sahipleri.
2. §11 Yetki sütunu: `public-api-engineer` — **dış sözleşme onayı** (alan, hata kodu, HTTP durumu; dış router ve
   şemalar). Mevcut vetolar korunur (`security`, `ai-quality`; `auditor` UYGUN DEĞİL = durdurur).
3. §11 bağımsızlık maddesi adıyla genişler: kodu yazan ajan `auditor`, `reviewer`, `ai-quality` rolünü üstlenmez;
   `planner` kendi planını denetlemez; `security` kendi yazdığı testin geçmesine dayanarak veto kararı vermez (veto
   kararı bağımsız inceleme, testi başka rol de koşar); `test-engineer` kendi yazdığı kodu `reviewer` olarak incelemez.
4. §11 sözleşme testi maddesi: sözleşme testi değişikliği yapanın işi; `test-engineer` altyapı ve desen (fikstür, sahte
   taban) ve E2E senaryolarının (`frontend/e2e/`) tek sahibi; E2E bakımı `ai-quality`'den `test-engineer`'a geçer.
   §11 `rag-engineer` satırındaki eskimiş "`hisar_core/documents` dahil, taşınana kadar" ifadesi silinir.
5. §11 son madde: "Ajan tanımları `.claude/agents/`; ortak bilgi `.claude/skills/` altında ve ajanlara `skills:` ile
   önyüklenir; role özgü bilgi ajan dosyasında (AS)."
6. §10 adım 2 "Plan (uygulayan)" → "Plan (`planner`; yönetici ana oturum işi dağıtır)". `test-engineer` akışta zorunlu
   adım değil, gerektiğinde çağrılır (§10 adım 7 değişmez).
7. §10 › Kayıt: "Denetmen dosya yazmaz; kaydı **yönetici (ana oturum)** denetmenin metniyle aynen yazar ve commit'ler."
8. §10 Kapsam (`.claude/` altındaki her şey: `agents/`, `skills/`, `README.md`) — değişmez; `skills/` kalıyor.
9. §17'deki dış API değişiklik duyurusu boşluğunun sahibi `public-api-engineer` (boşluğun kapatılması DZ6).
10. Yeni ADR-098 "Mühendislik ekibi yapısı (AS)": bağlam; karar; reddedilenler — sürüm 1 (yalnızca mevcut rolleri
    yeniden yazmak), sürüm 2 (20 ajan), skill'leri tamamen silmek (ortak bilgi `skills:` önyüklemesiyle daha güçlü),
    `docs/ekip.md` (statü boşluğu; `.claude/skills/` anayasa düzeyinde), yol kısıtı için kendi hook'umuz (TL "Talimat
    düzeyinde kalsın"), ECC'yi kurmak, dil başına inceleyiciler; geri dönüş koşulu — bir alan sık hata ya da yoğun iş
    çıkarırsa ayrı ajan açılır; bir ajan izleme planının deneme turunda ve ilk üç işte boş kalırsa birleştirilir.
11. CLAUDE.md: dizin düzeni satırı (`.claude/  Ajan rolleri (agents/) ve ortak bilgi skill'leri (skills/)`), "Arayüz
    geliştirme" (`portal-screen` → `frontend-engineer`), `setup` atfı → `devops`.

## Adımlar (adım başı commit)

0. **Anayasa + ADR-098 + CLAUDE.md** (kod yok; anayasa değişikliği incelemesi UYGUN olmadan adım 1'e geçilmez).
1. **Envanter** (`docs/planlar/AS-envanter.md`, planın eki; TL onay satırıyla commit'lenir): 9 ajan + 6 skill +
   `.claude/README.md` satır satır anayasaya, bugünkü koda ve hafıza derslerine karşı; her satır "taşınır (nereye) /
   güncellenir / silinir". Hiçbir doğru bilgi kaybolmaz.
2. **Ortak skill'ler:** `team-workflow`, `multi-tenancy`, `backend-gates`, `frontend-gates`, `review-format`.
3. **Yön ve kalite ajanları:** `planner`, `auditor` (tasarım kapısına "`tests/arch_rules.py`, taban izin listesi ya da
   kural kapsamı değişiyor mu → anayasa değişikliği"; teslim kapısına §15.32 taşıma satırı biçimi), `reviewer`,
   `test-engineer`, `ai-quality`, `security`.
4. **Arka uç ajanları:** `platform-engineer`, `public-api-engineer`, `agent-engineer`, `integrations-engineer`,
   `rag-engineer`, `voice-engineer`; `backend.md`, `ai-engineer.md` silinir.
5. **Ön yüz ve altyapı:** `frontend-engineer`, `devops`; `frontend.md` silinir.
6. **Role özgü skill'lerin silinmesi ve atıflar** (envanterde her satırın taşındığı gösterildikten sonra):
   `.claude/skills/{new-endpoint,multi-tenant-query,portal-screen,chunking-strategy,evaluation-set,setup}` silinir;
   atıflar güncellenir: `.claude/README.md` (rol ve skill tablosu), `frontend/README.md`, `frontend/src/lib/errors.ts`
   (`.claude/skills/portal-screen` yorumu), `infra/README.md`, CLAUDE.md (adım 0'da).
7. **Eskime koruması** `backend/tests/test_agent_docs.py` (pytest + stdlib; her madde için ayrı ihlalli örnek testi):
   - **Yol:** `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içinde ters tırnaklı ve kök öneki
     (`backend/`, `frontend/`, `infra/`, `docs/`, `evals/`, `catalog/`, `tools/`, `.github/`, `.claude/`) ile başlayan
     her dize yol sayılır; `{a,b}` küme açılır; `<…>` yer tutucu ve `*` içeren dize atlanır; URL (`/v1/...`, `http`)
     ve noktalı adlar yol sayılmaz. Her yol var olmalı.
   - **Örnek çapası:** yukarıdaki iki biçim; alıntının ilk boş olmayan satırı dosyada tam bir kez geçer; `::Sembol`
     AST / dışa aktarım aramasıyla bulunur.
   - **Noktalı yardımcı adı:** `hisar_core.x.Y` biçimi `importlib` + `hasattr` ile çözülür.
   - **İçe aktarma:** kod çitlerindeki `import` / `from` üst adı stdlib (`sys.stdlib_module_names`), depo içi paket ya
     da bağımlılık; dağıtım adı → içe aktarma adı `importlib.metadata.packages_distributions()` ile (PyYAML→yaml,
     pyjwt→jwt, Pillow→PIL …); kaynaklar `backend/pyproject.toml`, `infra/voice-agent/pyproject.toml`,
     `infra/watermark/pyproject.toml`, `frontend/package.json`; TypeScript'te `@/` ve göreli içe aktarma depo içi
     sayılır. Yanlış örnek çiti `` ```text yanlış `` (ya da `<!-- yanlış -->` işaretli) denetim dışı.
     **Kurulu olmayan kilitler** (voice-agent, watermark; backend CI ortamında kurulu değil): içe aktarma adı o kilidin
     `pyproject.toml` bağımlılık adlarıyla karşılaştırılır — PEP 503 normalleştirmesiyle (`-` / `.` → `_`, küçük harf)
     tam eşleşme ya da ilk `-`'ye kadar önek (`pipecat-ai` → `pipecat`); farklı adlar testteki küçük açık eşleme
     tablosunda (gerekçeli).
   - **Kapı komutları:** skill'lerdeki her `npm run X` `frontend/package.json`'da, her `make X` `infra/Makefile`'da var.
     **Kapı adımı** = `ci.yml`'de `run:` satırı şu araçlardan birini çağıran adım: `pytest`, `ruff`, `pyright`, `tsc`,
     `vitest`, `eslint`, `prettier`, `tl_approval.py`, `pip-audit`, `npm audit`. Her kapı adımının aracı ve hedefi
     (`backend`, `../evals`, `infra/voice-agent` …) `backend-gates` / `frontend-gates`'te geçer. Kurulum adımları
     (`uv sync`, `npm ci`, `actions/setup-*`, önbellek) kapsam dışı.
   - **Sahiplik matrisi:** `team-workflow` matrisi `backend/modules/*`, `backend/apps/*`, `infra/*`, `catalog/*`,
     `evals/`, `frontend/`, `frontend/e2e/`, `backend/{migrations,tests,scripts}`, `tools/`, `.github/` girdilerinin ve
     `apps/portal_api` / `apps/ops_api` içindeki her dosyanın (modül bileşimi ya da ortak dosya satırıyla) hepsini kapsar;
     bir yolun iki sahibi olamaz; her
     sahip `.claude/agents/`'ta var; adlar §11 tablosuyla aynı.
   - **Önyükleme:** her ajanın `skills:` listesindeki skill var; `team-workflow` herkeste.
   - **Kırık atıf:** depo genelinde (`git ls-files`) `.claude/skills/<ad>` atfı var olan bir skill'i göstermeli; tarihçe
     dizinleri tarama dışı (değişmez kayıtlar): `docs/denetim/`, `docs/planlar/`, `docs/adr/`, `evals/reports/`.
     İhlalli örnek bu dizinler dışındaki bir dosyada kırık atıfla kırmızıyı gösterir.
8. **Teslim kapısı** (`auditor`). Deneme turu bu planın dışında (aşağıda).

## AS sonrası: deneme turu (ayrı izleme planı, TL "AS'den sonra ayrı plan")

AS teslim kapısından sonra ayrı plan (ad önerisi `AS-D`) açılır; her iş kendi plan → TL → kapı sırasıyla, §10'un tek
aşama kuralıyla sırayla. Kod yazan her ajana yeni dosyasıyla, yöneticinin ek talimatı olmadan küçük gerçek bir **kod**
işi; kalite rollerine bilinen bir commit'in incelemesi. `auditor` puanlar: ilk denemede kapılar yeşil mi, ortak yardımcı
kullanıldı mı, yeni taban öğesi var mı, rapor biçimi doğru mu. Aday işler (sürüm 3 şart 10–11 gözetilerek, sahibine
göre): `platform-engineer` — `conversations/adapters/agent_client.py` sarmalayıcıları; `agent-engineer` —
`evals/engine_bench.py` `Pending` sahtesi (harness `PendingAction`; dosya `ai-quality`'nin dizininde — AS-D planında bu iş için yazma izni ya da sahtenin harness test desteğine taşınması açıkça yazılır); `frontend-engineer` —
`app-shell` iç içe `<main>`; `devops` — `+zpopmin` ACL; `test-engineer` — `test_permissions.py:94` ölü bölme;
`public-api-engineer`, `integrations-engineer`, `rag-engineer`, `voice-engineer` — kendi alanlarından küçük kod işi
(AS-D planında seçilir); `reviewer` / `security` / `ai-quality` — DZ4 + DZ5'ten bilinen bir commit'in incelemesi.

Eski çalışma kopyalarının temizliği (`.claude/worktrees/silly-goldstine-f7e11f`, scratchpad `wt` / `verify`) bu
planın dışında, ayrı TL onayıyla.

## Doğrulama
- `test_agent_docs.py` yeşil; her madde ihlalli örnekle kırmızı.
- Envanterde her satırın gittiği yer işaretli; silinen skill'lerin içeriği ajanlarda ya da ortak skill'lerde.
- Ajan dosyalarında asgari örnek kalemlerinin hepsi çapalı.
- Teslim kapısı: `auditor`.

## İzleme (TL isteği → plan maddesi)
| İstek | Madde |
|---|---|
| "gerçek bir engineering team agent yapısı" | Hedef tablo, `team-workflow`, §11 / §10 |
| "Skille gerek yoksa kaldır" + "Ortak bilgi skill olsun" | Skill tabloları, adım 6, önyükleme testi |
| "api backend, front end … repodan fikir" | `public-api-engineer`, `frontend-engineer`, ECC'den uyarlananlar |
| "13 artı dış api rolü" | 14 ajan, Dış API tablosu, §11 Yetki |
| "kod örnekleri ve standartlarla birlikte" | Şablon, örnek çapası, asgari örnek tablosu, adım 7 |
| "bir daha böyle bir refactor gerekmesin" | gates skill'leri, sık hatalar, eskime testi, AS-D deneme turu |
| "AS'den sonra ayrı plan" | Deneme turu bölümü |
| "Talimat düzeyinde kalsın" | Araç kısıtı paragrafı |
| "Evet, onay yetkisi" | Anayasa etkisi madde 2 |

## Şart → madde (sürüm 3 kaydı)
| Şart | Karşılık |
|---|---|
| 1 kilitlenme | Deneme turu ayrı plan; teslim kapısı adım 8 |
| 2 satır bağı | Örnek çapası (satır numarasız) |
| 3 sahiplik | Hedef tablo (`api/<m>/`, `wiring/<m>.py`, `sandbox_egress`), Dış API tablosu ve karışık dosya kuralı |
| 4 skill gerekçesi | Bağlam (skill mekanizması), Skill bölümü, ADR-098 reddedilenler |
| 5 yol kısıtı | Araç kısıtı paragrafı |
| 6 yetki ve bağımsızlık | Anayasa etkisi 2, 3, 4 |
| 7 anayasa kapsamı | Anayasa etkisi 5–8 (`docs/ekip.md` açılmıyor) |
| 8 atıflar | Adım 6 dosya listesi, adım 7 kırık atıf maddesi |
| 9 test ölçütleri | Adım 7 |
| 10 deneme işi sahibi | AS-D aday işler (`Pending` → agent-engineer) |
| 11 kod olmayan deneme | AS-D: kod yazanlara kod işi, kalite rollerine inceleme |
| 12 paralel ve göç başı | Paralel çalışma ve göç başı bölümü |

## Şart → madde (sürüm 4 kaydı)
| Şart | Karşılık |
|---|---|
| 1 kırık atıf ilk koşuda kırmızı | Adım 7 kırık atıf maddesi: tarihçe dizinleri tarama dışı, ihlalli örnek dışarıda |
| 2a E2E çift sahip | `frontend/e2e/` yalnızca `test-engineer` (danışılan `frontend-engineer`); anayasa etkisi 4 |
| 2b kök şablonlar | `catalog/*.yaml` + `catalog/README.md` → `platform-engineer` (danışılan ve veto `ai-quality`) |
| 2c `catalog/guardrails` | → `platform-engineer` (danışılan `ai-quality`) |
| 3 portal / ops ortak dosyaları | `platform-engineer` satırı: `wiring/` ve `api/` kök dosyaları, `api/views/*` (`embed.py` hariç), `ops_api/*`; matris testi dosya düzeyinde |
| 4a kurulu olmayan kilit | Adım 7 içe aktarma: pyproject adıyla PEP 503 / önek eşleşmesi + açık tablo |
| 4b kapı adımı tanımı | Adım 7 kapı komutları: araç listesiyle tanım, kurulum adımları dışarıda |
| Öneriler | Envanter `docs/planlar/AS-envanter.md`; §11 `hisar_core/documents` ifadesi silinir; trailer `Denetim:` satırı yalnızca tam biçimde |
