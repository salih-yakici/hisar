# Plan: GB — Güvenlik taraması düzeltme grubu 2: bağımlılık yükseltmeleri

**Durum: onaylandı (TL, 2026-10-28: "sonra yükseltelim pillow'a dokunma. Diğer şeyleri onaylıyorum.").** Pillow bu
planın dışında: sonra, ayrı kararla. Kaynak: `docs/guvenlik/2026-10-tarama.md` › Önerilen düzeltme grupları › 2 (Y1, Y2, O2, D1,
D2). TL (2026-10-28): "evet başla planı yaz".

## Kural
Yükseltmeler en az iki haftalık sürümle (ADR-078 / ADR-079'daki uygulama; bugün 2026-10-28 → 2026-10-14 ve öncesi),
imajlar özetle sabit. Düzeltmesi daha yeni olanlar takvimle ikinci aşamaya kalır. Yeni bağımlılık yok; yalnızca var
olanların sürümü. İndirmeler (paketler, LiteLLM imajı, sandbox imajının yeniden kurulumu) plan onayından sonra.

## Tarama sonrası durum (2026-10-28, PyPI / npm / GitHub sürüm bilgisi)
| Bulgu | Bugün | Düzeltme | Yayım | İki hafta |
|---|---|---|---|---|
| O2 checkpoint store ad alanı çakışması | langgraph-checkpoint-postgres 3.1.2 | 3.1.3 (+ langgraph-checkpoint 4.2.0 → 4.3.0, paket şartı) | 10-12 | ✓ |
| Y2 LiteLLM: PyJWT kimlik doğrulama atlatma | imaj v1.103.2 (PyJWT 2.13.0) | v1.103.4 (aynı çizgi, PyJWT 2.15.0) | 10-07 | ✓ |
| Y2 LiteLLM: aiohttp | 3.14.3 | hiçbir LiteLLM sürümünde yok (son sürümler de 3.14.3) | — | açık kalır |
| D1 opentelemetry-api tracestate ReDoS | 1.45.0 (dolaylı) | 1.45.1 (api, sdk, exporter aynı takım) | 10-06 | ✓ |
| D2 zod (tarayıcıda) | 4.6.5 | 4.6.7 | 10-12 | ✓ |
| D2 vite (yalnızca geliştirme) | 8.3.2 | 8.3.4 | 10-08 | ✓ |
| yeni: ip-address (shadcn CLI altında, geliştirme) | 10.7.3 | 10.7.4 | 10-11 | ✓ |
| yeni (adım 1 sonrası pip-audit): dnspython, DNS ad açma ile işlemci tüketimi (CVE-2026-114605) | 2.8.0 (doğrudan; SSO alan adı kanıtı TXT sorgusu) | 2.9.0 | 10-09 | ✓ |
| **Y1 Pillow: 37 açık, 5 kritik** | 12.3.0 (backend + sandbox imajı) | 13.0.0 | 10-16 | **10-30** |
| D1 certifi: iptal edilen kök | 2026.7.22 | 2026.10.19 | 10-20 | 11-03 |
| D2 fast-uri (tarayıcıda, ajv altında) | 3.1.8 | 3.1.9 | 10-19 | 11-02 |
| yeni: undici (jsdom altında, yalnızca test) | 7.30.0 | 7.30.1 | 10-15 | 10-29 |
| yeni: body-parser, qs (shadcn CLI altında, geliştirme) | 2.3.0, 6.16.0 | 2.4.0, 6.16.2 | 10-22, 10-27 | 11-05, 11-10 |
| yeni: deepmerge (shadcn CLI altında, geliştirme) | 4.3.1 | düzeltme yok | — | açık kalır |

## Adımlar (adım başı commit)
1. **Python (A):** `langgraph-checkpoint-postgres==3.1.3` (pyproject sabiti), langgraph-checkpoint 4.3.0,
   opentelemetry 1.45.1 takımı (`uv lock --upgrade-package`, öteki paketler yerinde). Şema denetimi: 3.1.3'te göç listesi
   değişmiyor, sorgunun okuduğu `checkpoint_writes.task_path` bizde var (göç 0051); `tests/db/test_task_store.py`
   (paketin MIGRATIONS sayısı = göçümüz) ve checkpointer DB testleri kanıt. Tam pytest.
2. **LiteLLM (A):** `ghcr.io/berriai/litellm:v1.103.4@sha256:<özet>` (compose; özet indirmede okunur). `make up` + `make
   models-sync`; model listesi, sohbet, koruma modeli, MCP geçidi ve harcama canlı testleri (`tests/live`: billing,
   agent spend, API anahtarı; yalnızca bunlar). aiohttp açığı "açık kalan" olarak rapora.
3. **npm (A):** zod 4.6.7, vite 8.3.4 (package.json sabit), ip-address 10.7.4 (`overrides`). vitest, tsc -b, eslint,
   prettier, vite build; portalda bir ekran görüntüsü (giriş + katalog). E2E yok.
3a. **dnspython (A, TL 2026-10-28: "evet ekle"):** 2.9.0, pyproject alt sınırı `>=2.9,<3`, yalnızca bu paket
   (`uv lock --upgrade-package`). Kullanım `modules/platform/adapters/dns_txt.py` (TXT çözümü); tam pytest, pip-audit.
4. **İkinci aşama (B, 2026-10-29 ile 11-10 arası, olgunlaştıkça tek commit ya da ikiye bölünmüş):**
   - certifi 2026.10.19, fast-uri 3.1.9 (override), undici 7.30.1 (override), body-parser 2.4.0 / qs 6.16.2
     (override).
5. **Yeniden tarama + rapor:** pip-audit, npm audit (tümü ve `--omit=dev`), Trivy (backend imajı, LiteLLM imajı).
   `docs/guvenlik/2026-10-tarama.md`'de her bulgunun durumu (giderildi / açık kalan + neden),
   docs/09 güvenlik satırları. ADR gerekmez (yığın değişmiyor, yalnızca sürüm).

## Sunucu (TL çalıştırır)
A sonrası `guncelle.sh` (backend imajı + LiteLLM imajı çekilir; LiteLLM kendi veritabanı göçünü açılışta yapar).
Göç yok; sandbox imajı bu planda değişmez.

## TL kararı (2026-10-28)
Pillow'a dokunulmaz; yükseltme sonra, ayrı kararla (adım 4'ten çıktı). Rapor Y1'i "açık, ertelendi (TL)" yazar.

## Açık kalanlar (rapora yazılır)
LiteLLM içindeki aiohttp (LiteLLM yeni sürüm çıkarınca); deepmerge (yalnızca geliştirmedeki shadcn CLI'ında, düzeltme
yok, üretim paketine girmez).

## Doğrulama
Adım başı: ruff (backend + evals), tam pytest (`API_SECRETS_KEY=`), ön yüz kontrolleri; LiteLLM için canlı testler;
sonunda yeniden tarama kapattığını kanıtlar. E2E yalnızca TL isterse.
