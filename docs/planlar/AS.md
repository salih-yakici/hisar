# AS — Mühendislik ekibi: 14 ajan, skill'ler ajanlara katılır, kod örnekleri ve standartlarla

**Durum: sürüm 3 (2026-11-23). TL onayı: 2026-11-23 — "13 artı dış api rolü agentları oluştur, kod örnekleri ve
standartlarla birlikte". Denetmen tasarım kapısı bekliyor; adım 0 anayasa değişikliği incelemesinden geçer.**
Sürüm 1 (yalnızca mevcut rolleri yeniden yazmak) reddedildi: "sadece mevcut rollere dokunuyorsun halbuki platform
büyüdü, bizim gerçek bir engineering team agent yapısı kurmamız lazım, skill dosyaları da yetersiz. Skille gerek yoksa
kaldır, hepsini agentlarla da yapabiliriz. ama api backend, front end, ... seninle paylaştığım repodan fikir de
alacaktır." Sürüm 2 (20 ajan) yerine TL 13 + dış API rolünü seçti; ölçüt: ayrı ajan = kendi dizinleri + ayrı alan
bilgisi ya da araç izni + sık iş; devir maliyeti, yanlış yönlendirme ve eskime ajan sayısıyla artar.
Fikir kaynağı: ECC (github.com/affaan-m/ECC, MIT) — rol ayrımı, rol dosyası düzeni, araç kısıtı, inceleme bulgu
biçimi, dar inceleme listeleri. İçerik bizim anayasamızdan; ECC metni, hook'u, betiği alınmaz.

## Bağlam

- §11'de 9 ajan rolü; platform 11 modül, 11 süreç (`backend/apps/`), ayrı imajlar (voice-agent, watermark, sandbox,
  mcp-egress), k3s sandbox kümesi, GPU sunucusu, Keycloak / OpenBao / LiteLLM, izleme yığını.
- **Sahipsiz alanlar:** `voice` (ADR-088/089) ve `marketplace` (ADR-062) §11'de hiçbir role yazılı değil. Müşterinin
  entegre olduğu dış API (`/v1/*`) ayrı bir sözleşme olarak sahiplenilmemiş: değişiklik duyurusu §17'de boşluk olarak
  kayıtlı (ADR-095), DZ6'nın Türkçe değerleri tam orada.
- **Rol dosyaları ince:** ~40–90 satır; yasakları söyler, doğru yazımı göstermez. Ortak yardımcı listesi, depodan doğru
  örnek, commit öncesi kapı komutları ve ders listesi yok. DZ1–DZ5'in ~200 commit'lik düzeltmesi büyük ölçüde bu
  boşluktan doğdu; dersler yalnızca ana oturumun hafızasındaydı.
- **Skill'ler:** 6 skill her biri bir rolün asıl bilgisi; ayrı dosyada durunca ajan okumayabilir, bazı satırlar
  eskimiş ("Playwright MCP", eski ekran listeleri).

## Hedef: 14 ajan

| Grup | Ajan | Sahip olduğu alan (yollar) | Araçlar | Bugünkü karşılığı |
|---|---|---|---|---|
| Yön | `planner` | Tasarım + plan: modül / sözleşme / veri akışı / dosya listesi, mevcut desenden örnek, ADR taslağı; `docs/planlar/` biçimi (adım, test, belge, izleme tablosu, TL soruları), işin ajanlara bölünmesi | okuma; yazma yalnızca `docs/planlar/`, `docs/adr/` taslağı | yok (ana oturum yapıyordu); ECC planner + code-architect |
| | `auditor` | Bağımsız tasarım / teslim kapısı, anayasa incelemesi, düzenli sapma denetimi | yalnızca okuma | aynı |
| Arka uç | `platform-engineer` | `modules/{platform,inference,studio,conversations,evaluation,marketplace}`, `hisar_core`, `apps/{portal_api,ops_api,litellm_admin}` (dış API rotaları hariç), bu modüllerin göçleri | hepsi | `backend` |
| | `public-api-engineer` | Dış sözleşme: `/v1/chat/completions`, `/v1/runs` (dış kullanım), `/v1` RAG (`modules/knowledge/api/public.py`), `/v1/audio` (`modules/voice/api/public.py`, `batches.py`), `/v1/tasks` tetiği, gömülü sohbet (`/embed/v1`, `/v1/embed/sessions`); OpenAI uyumluluğu, sürümleme ve geriye uyum, değişiklik duyurusu, dış API sözleşme testleri, docs/03 dış bölümleri, örnek istemciler; DZ6 | hepsi | yok (yeni) |
| | `agent-engineer` | `modules/{harness,sandbox}`, `apps/{agent_service,sandbox_service}` (dış rota hariç), `catalog/` şablonları ve talimatları | hepsi | `ai-engineer`'ın harness + sandbox kısmı |
| | `integrations-engineer` | `modules/connections`, `apps/api_bridge`, `infra/mcp-egress`, `infra/webhook-egress`, `infra/mcp-demo` (kodu) | hepsi | `ai-engineer`'ın connections kısmı |
| | `rag-engineer` | `modules/knowledge` (dış rota hariç), `apps/{rag_service,ingest_worker}`, parçalama, gömme, hibrit arama | hepsi | aynı (genişler) |
| | `voice-engineer` | `modules/voice` (dış rota hariç), `apps/voice_service`, `infra/voice-agent`, `infra/watermark`, Türkçe metin düzeltme, ses kataloğu | hepsi | yok (yeni) |
| Ön yüz | `frontend-engineer` | `frontend/` (portal, operatör konsolu), tasarım sistemi, erişilebilirlik, görsel doğrulama, Vercel kontrol listesi | hepsi | `frontend` |
| Altyapı | `devops` | `infra/` (yukarıda başka sahibe yazılanların altyapısı dahil: imaj, compose, ağ), CI, `update.sh`, dağıtım, izleme ve alarm, yedek, GPU, sandbox kümesi | hepsi | aynı (izleme açıkça eklenir) |
| | `security` | Çapraz: RLS, yetki, sır, denetim kaydı, dış erişim; veto | okuma + test yazma | aynı |
| Kalite | `test-engineer` | Test stratejisi (§9), sözleşme test altyapısı, E2E senaryolarının bakımı, kararsız test kök nedeni, kapsam analizi | hepsi | yok (E2E `ai-quality`'den gelir) |
| | `ai-quality` | `evals/`, değerlendirme setleri, LLM-as-judge, yayın kapısı eşikleri, Langfuse deneyleri; veto | hepsi | aynı (E2E çıkar) |
| | `reviewer` | Kod kapısı: doğruluk, çok kiracılık, gizlilik, yetki; dar listeler (sessiz hata, tip tasarımı, FastAPI, React, API sözleşmesi, göç) | yalnızca okuma | aynı |

**Kaldırılan ad:** `backend`, `ai-engineer`, `frontend`, `rag-engineer` adı kalır.
**Birleştirilenler (sürüm 2'den):** `architect` → `planner`; `api-engineer` ve `data-engineer` → modül sahibi kendi uç
ve göçünü yazar, kurallar `docs/ekip.md` ve `reviewer` listesinde; `ui-engineer` → `frontend-engineer`; `sre` →
`devops`; `build-fixer` → kırmızıyı işin sahibi düzeltir; `doc-writer` → belge kodla aynı commit'te sahibinden, tutarlılık
`auditor`'da. Bir alan sık hata ya da yoğun iş çıkarırsa (göç, tasarım sistemi) ayrı ajan sonra açılır.

**Dış API rotası sahipliği:** rota dosyası ve şeması `public-api-engineer`'ın; arkasındaki servis modül sahibinin. Dış
rotayı değiştiren iş ikisini birlikte çağırır; sözleşme değişikliği (alan, kod, durum) `public-api-engineer` onayı
olmadan yapılmaz (`reviewer` listesinde).

## Skill'ler: altısı ajana katılır, `.claude/skills/` silinir

| Skill | Gittiği ajan |
|---|---|
| `new-endpoint` | `platform-engineer` (iç uç) ve `public-api-engineer` (dış uç) — hata kataloğu (ADR-095), `OutModel.of`, `Page`, `Idempotency-Key` 8–200 ile güncellenerek |
| `multi-tenant-query` | `docs/ekip.md` "Çok kiracılık" bölümü (her arka uç ajanı okur) + `security` ve `reviewer` listeleri |
| `portal-screen` | `frontend-engineer` |
| `chunking-strategy` | `rag-engineer` |
| `evaluation-set` | `ai-quality` |
| `setup` | `devops` |

CLAUDE.md'deki skill atıfları ajan adlarına döner.

## Ortak ekip belgesi: `docs/ekip.md`

Ajan dosyaları birbirini içe aktaramaz; ortak bilgi tek belgede, her ajan dosyası onu ilk satırda okutur.

1. **Sahiplik matrisi:** `backend/modules/*`, `backend/apps/*`, `frontend/`, `infra/*`, `evals/`, `catalog/`,
   `docs/` → sahip ajan → danışılan ajan; dış API rotaları ayrı satırlarda.
2. **Akış:** TL isteği → `planner` plan → TL onayı → `auditor` tasarım kapısı → uygulayıcı(lar) → `test-engineer` /
   `reviewer` → `auditor` teslim kapısı → TL onayıyla push. Ana oturum yöneticidir: ajanları seçer, çakışmayı önler,
   TL'ye raporlar.
3. **Görev özeti ve rapor biçimi:** görev özeti = amaç, plan adımı, sahip olunan yollar, kapılar, trailer; rapor =
   SHA'lar, kapı çıktıları çıkış kodlarıyla, taban değişimi, sapmalar tek listede, kullanıcıya görünen değişiklikler
   ayrı başlıkta, açık kalanlar.
4. **Paralel çalışma:** yalnızca kendi yolları (`git commit -F msg -- <yollar>`); üretilen dosyalar (`openapi.json`,
   `api-types.gen.ts`, docs/03) commit'ten hemen önce güncel HEAD'den yeniden üretilir (8074cf8d dersi); başkasının açık
   dosyasına dokunulmaz.
5. **Kapı komutları** (alan başına tam liste; tam metin bu belgede, ajanlar bağlar):
   - backend: `cd backend && set -o pipefail && uv run pytest -q -p no:cacheprovider; echo RC=$?` (tail yok);
     `uv run ruff check .`; `uv run ruff check --config pyproject.toml ../evals ../infra`; pyright tabanı
     `tests/test_type_checking.py`; göç varsa `make migrate` + downgrade / upgrade turu;
   - ön yüz: `npx tsc -b --noEmit`, `npx vitest run`, `npx prettier --check src e2e`, `npx eslint .`; arama
     parametresi değiştiyse önce `npx vite build`; şema değiştiyse `npm run gen:api`;
   - herkes: `python3 .github/scripts/tl_approval.py origin/main HEAD` (0 sorun); trailer biçimi
     (`TL onayı:` tarih + söz, `Denetim: <kayıt> @ <plan SHA>`).
6. **Ortak yardımcılar dizini:** arka uç (`hisar_core.errors`, `.headers`, `.processes`, `.urls.clean_url`, `.digest`,
   `.json_values`, `.text.clean_text`, `.limits`, `.ratelimit.RateBucket`, `.durable`, `.group_refs_sql`, `.jwks`,
   `.http`; modül sözleşmeleri) ve ön yüz (`lib/format`, `lib/dates`, `lib/download`, `lib/storage`,
   `lib/query-timing`, `lib/health-thresholds`, `lib/errors`, `lib/tenant-limits`, `components/shared/*`, `can()`,
   `StatusTone`, `isLive`) — ne için, nerede, örnek kullanım.
7. **Çok kiracılık** (`multi-tenant-query`'nin güncel içeriği): `tenant_session`, RLS + FORCE + politika, uygulama
   süzgeci, ACL, yeni tablo listesi, çapraz kiracı testi, 404.
8. **Sık hatalar** (DZ1–DZ5 ve hafıza dersleri): yığın dışı kütüphane (nuqs), elle API tipi, literal sayı, Türkçe JSON
   değeri, kopya blok, `Literal` yerine enum, el yazması şema eşleme, boş `catch`, `.env`'e yaslanan test, `infra/.env`
   taraması, sır yazdırma, yama, kapı çıkışını `| tail` ile gizlemek.

## Ajan dosyası şablonu ve "kod örnekleri ve standartlar"

```
---
name · description (ne zaman çağrılır; ana oturumun seçimi buna bakar) · tools (inceleyenlerde kısıt)
---
# <Rol>
Önce: docs/ANAYASA.md §… · docs/ekip.md
## Sahiplik ve sınır        sahip olduğu yollar; dokunmadıkları ve kime devreder
## Yazmadan önce            kapı (§10) · ortak yardımcı (ekip.md §6) · yığının kendi API'si (§8, kurulu paket);
                            yoksa dur, TL'ye seçenek (§1.1)
## Standartlar ve örnekler  kural → depodaki doğru örnek (dosya:satır) → kısa alıntı (≤ 15 satır) → denetleyen test
## Alan bilgisi             katılan skill'in güncel içeriği; alan belgeleri
## Commit'ten önce          ekip.md §5 alan listesi + role özgü ek
## Rapor                    ekip.md §3
```

"Standartlar ve örnekler" bölümünün zorunlu kalemleri (rol başına):

| Ajan | Asgari örnek kalemleri (depodaki gerçek dosyadan) |
|---|---|
| `platform-engineer` | uç: router → servis → `OutModel.of` + `Page`; hata kataloğundan `AppError`; durum alanı sözleşme `StrEnum`'u; `Pg*` depo + UoW; göç (RLS'li yeni tablo, iki adımlı değer göçü 0108/0109); kısıt `limits.toml` + `Limit`; DBOS iş akışı sınıfı; sözleşme testi (sahte ↔ gerçek) |
| `public-api-engineer` | OpenAI uyumlu yanıt ve hata gövdesi; sürüm / alan ekleme kuralı (eklemek serbest, kaldırmak / anlam değiştirmek duyuru ister); dış API sözleşme testi; docs/03 değişiklik notu satırı; örnek `curl` |
| `agent-engineer` | `create_agent` + ara katman (`wrap_model_call`, `request.override`); araç tanımı; onay = interrupt (`WriteGate`); `RunContext` → `runtime.context`; `count_tokens_approximately` / `trim_messages`; checkpointer |
| `integrations-engineer` | MCP bağlantı saga'sı (önce satır, sonra LiteLLM, `Idempotency-Key`); `clean_url` SSRF politikası; araç kuralı; api-bridge isteği |
| `rag-engineer` | parçalama parametresi `chunk(..., max_tokens=)`; hibrit arama + ACL süzgeci; vektör aramasında kiracı süzgeci; gömme boyutu `models.toml` tek kaynak |
| `voice-engineer` | ses ucu; Türkçe metin düzeltme domain'de; voice-agent ayrı imaj ve kilit; filigran yan konteyneri |
| `frontend-engineer` | form = react-hook-form + zod + `applyServerError`; tablo = TanStack Table; URL durumu = TanStack Router arama parametresi; sorgu anahtarı `lib/`'de; ince rota + `-<ad>/`; dört durum testi (`src/test/app-router.tsx`); `mutate` + `onSuccess`; tasarım tokeni; `useTenantLimits` |
| `devops` | compose servisi (healthcheck, 127.0.0.1, profil, adlandırılmış birim); `make` hedefi; `update.sh` bakım penceresi; alarm kuralı; sürüm sabitleme (`exclude-newer`, digest) |
| `security` | RLS testi; yetki (`can` / izin kataloğu); sır okuma yolu (kasa); denetim kaydı |
| `test-engineer` | sözleşme testi deseni; testcontainers; E2E senaryo kalıbı; kararsız test kök nedeni (yük, zaman aşımı, `userEvent`) |
| `ai-quality` | değerlendirme seti biçimi; yargıç istemi; eşik; Langfuse deneyi |
| `reviewer` / `auditor` | bulgu biçimi `[ÖNEM] başlık / Dosya: yol:satır / Sorun / Çözüm`, sonda "Koşulan testler" ve "Doğrulanamayan risk"; dar listeler |
| `planner` | plan iskeleti (bu planın ve DZ4 / DZ5'in biçimi); izleme tablosu; TL soruları öneriyle |

Örnekler kopya değil bağdır: alıntı kısa tutulur ve `dosya:satır` taşır; satır kayarsa test kırar (adım 6).

## Anayasa etkisi (adım 0; anayasa değişikliği incelemesi)

- §11 rol tablosu 14 ajanla; `voice`, `marketplace` ve dış API sahipleri; E2E `test-engineer`'a; veto satırları
  korunur (`security`, `ai-quality`; `auditor` UYGUN DEĞİL = durdurur).
- §11 son madde: "Ajan tanımları `.claude/agents/`, ortak ekip belgesi `docs/ekip.md`; skill kullanılmaz (AS)".
- §10: `planner` adımı ve ana oturumun yönetici rolü (kapı sırası değişmez).
- §17'deki "dış API değişiklik duyurusu" boşluğunun sahibi `public-api-engineer` olarak yazılır (boşluğun kendisini
  kapatmak bu planın işi değil; DZ6'da).
- Yeni ADR-098 "Mühendislik ekibi yapısı (AS)": bağlam, karar, reddedilenler (sürüm 1: yalnızca mevcut rolleri yeniden
  yazmak; sürüm 2: 20 ajan; ECC'yi kurmak; dil başına inceleyiciler), geri dönüş koşulu (bir alan sık hata ya da yoğun
  iş çıkarırsa ayrı ajan; bir ajan deneme ve ilk üç işte boş kalırsa birleştirilir).
- CLAUDE.md skill atıfları ve "Arayüz geliştirme" satırı.

## Adımlar (adım başı commit)

0. **Anayasa + ADR-098 + CLAUDE.md** (kod yok; anayasa değişikliği incelemesi UYGUN olmadan adım 1'e geçilmez).
1. **Envanter:** 9 ajan + 6 skill dosyası satır satır anayasaya, bugünkü koda ve hafıza derslerine karşı; her satır
   "taşınır (hangi ajana) / güncellenir / silinir". Çıktı `docs/planlar/AS-envanter.md`. Hiçbir doğru bilgi kaybolmaz.
2. **`docs/ekip.md`** (sekiz bölüm).
3. **Yön ve kalite ajanları:** `planner`, `auditor` (tasarım kapısına "`tests/arch_rules.py`, taban izin listesi ya da
   kural kapsamı değişiyor mu → anayasa değişikliği" — DZ4 v19'da kaçan madde; teslim kapısına §15.32 taşıma satırı
   biçimi), `reviewer`, `test-engineer`, `ai-quality`, `security`.
4. **Arka uç ajanları:** `platform-engineer`, `public-api-engineer`, `agent-engineer`, `integrations-engineer`,
   `rag-engineer`, `voice-engineer`; `backend.md`, `ai-engineer.md` silinir.
5. **Ön yüz ve altyapı:** `frontend-engineer`, `devops`; `frontend.md` silinir.
6. **Eskime koruması:** `backend/tests/test_agent_docs.py`:
   - ajan dosyalarındaki ve `docs/ekip.md`'deki her depo yolu var; `dosya:satır` dosya uzunluğunu aşmaz ve alıntı o
     satırda geçer (örnek kayarsa kırmızı);
   - kod çitlerindeki `import` / `from` üst paketi stdlib, depo içi ya da `pyproject.toml` / `package.json` bağımlılığı;
   - sahiplik matrisi `backend/modules/*`, `backend/apps/*`, `infra/*` dizinlerinin hepsini kapsar, her sahip
     `.claude/agents/`'ta var ve §11 tablosuyla aynı;
   - kapı komutları `Makefile`, `package.json` ve CI iş akışıyla aynı;
   - `.claude/skills/` yok;
   - ihlalli örnekle kırmızı (ADR-094 deseni).
7. **Skill'lerin silinmesi** — envanterde her satırın taşındığı gösterildikten sonra.
8. **Temizlik (silme — ayrı TL onayı):** `.claude/worktrees/silly-goldstine-f7e11f` ve ana oturum scratchpad'indeki
   `wt` / `verify` çalışma kopyaları; içerik `git worktree list` ve `git status` ile gösterilir.
9. **Deneme turu:** kod yazan her ajana, yalnızca yeni dosyasıyla ve ana oturumun ek talimatı olmadan, küçük gerçek bir
   iş (her biri kendi plan → TL → kapı sırasıyla). `auditor` puanlar: ilk denemede kapılar yeşil mi, ortak yardımcı
   kullanıldı mı, yeni taban öğesi var mı, rapor biçimi doğru mu. Düşük puanlı dosya düzeltilir, deneme tekrarlanır.

   | Ajan | Deneme işi (açık takip listesinden) |
   |---|---|
   | `platform-engineer` | `conversations/adapters/agent_client.py` `_object` / `_obj` / `_arr` sarmalayıcıları |
   | `public-api-engineer` | selam cevabına eklenen kaynaklar (`sources: 6`) dış API yanıtında da mı — inceleme ve öneri |
   | `agent-engineer` | arama modu (`auto` / `routed`) planı `planner` ile (kod yok) |
   | `integrations-engineer` | `evals/engine_bench.py` `Pending` sahtesinin porta uydurulması |
   | `rag-engineer` | test veritabanı kalıntısı ya da knowledge'dan küçük bir takip (envanterde seçilir) |
   | `voice-engineer` | voice-agent / watermark metrik ucu |
   | `frontend-engineer` | `app-shell`'de iç içe iki `<main>` |
   | `devops` | `+zpopmin` ACL kaldırma ya da DELETE USER alarm gürültüsü |
   | `test-engineer` | `test_permissions.py:94` ölü `split("] as const")` ve testin sağlamlaştırılması |

## Doğrulama
- `test_agent_docs.py` yeşil, ihlalli örnekle kırmızı.
- Envanterde her satırın gittiği yer işaretli; silinen skill'lerin içeriği ajanlarda.
- Deneme turunda kod yazan ajanların hepsi ilk denemede kapılardan geçer, yeni taban öğesi yok.
- Teslim kapısı: `auditor`.

## İzleme (TL isteği → plan maddesi)
| İstek | Madde |
|---|---|
| "gerçek bir engineering team agent yapısı" | Hedef tablo, `docs/ekip.md`, §11 / §10 |
| "Skille gerek yoksa kaldır" | Skill tablosu, adım 7, test (`.claude/skills/` yok) |
| "api backend, front end … repodan fikir" | `public-api-engineer`, `frontend-engineer`, ECC'den uyarlananlar |
| "13 artı dış api rolü" | 14 ajan |
| "kod örnekleri ve standartlarla birlikte" | Şablon "Standartlar ve örnekler", asgari örnek tablosu, adım 6 kayma testi |
| "bir daha böyle bir refactor gerekmesin" | ekip.md §5 / §6 / §8, deneme turu, eskime testi |
