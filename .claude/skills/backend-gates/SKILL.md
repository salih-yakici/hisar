---
name: backend-gates
description: Arka uç kapı komutları (CI ile aynı), çıkış kodu okuma, göç turu, ortak yardımcılar (hisar_core ve modül sözleşmeleri — ne için, nerede) ve arka uç sık hataları. Python yazan, test eden ve inceleyen ajanlara önyüklenir.
---

# Arka uç kapıları ve ortak yardımcılar

Yığın `docs/ANAYASA.md` §8'dedir (tabloda olmayan teknoloji yok); katmanlar §4, temiz kod §4.2, log §4.3, test §9,
bitti tanımı §13. Bu skill komutları, yardımcıları ve dersleri verir.

## Kapı komutları (`.github/workflows/ci.yml` ile aynı)

```bash
set -o pipefail                      # boru hattında hata gizlenmesin

# Backend işi (dizin: backend)
cd backend
uv sync --frozen
npm ci --prefix ../tools/pyright --no-audit --no-fund       # pyright kilitli npm paketi (ADR-094)
uv run --frozen ruff check .
uv run --frozen ruff check --config pyproject.toml ../evals ../infra
uv run --frozen pytest -q            # mimari, kod standardı, pyright (tests/test_type_checking.py), OpenAPI dahil; canlı testler hariç

# Ayrı servisler (kendi kilitleriyle)
cd ../infra/voice-agent && uv sync --frozen && uv run --frozen ruff check . && uv run --frozen pytest -q
cd ../watermark && uv run --frozen --project ../voice-agent ruff check --config ../../backend/pyproject.toml .

# Güvenlik ve kapı kaydı (depo kökünden)
cd ../.. && infra/security/pip-audit.sh
python3 .github/scripts/tl_approval.py origin/main HEAD
```

- **Geliştirirken (§9):** değişen modül için
  `uv run pytest -q tests/modules/<m> tests/contracts/<m> tests/test_architecture.py tests/test_modules.py`;
  sözleşme değiştiyse onu kullanan modüllerin testleri de; bir ad taşındı, yeniden adlandırıldı ya da silindiyse etki
  haritasındaki (§10) her tüketicinin testi de (ör. `tests/test_eval_patterns.py`, `tests/test_evals_import.py`: SA
  adım 4'te hedefli koşuda yoktu, toplama kırığı hat sonunda çıktı); `hisar_core`, göç altyapısı ya da bağlama
  değiştiyse tam takım.
- `make lint` yalnızca `backend` ve `../evals`'i denetler; CI `../infra`'yı da denetler — push öncesi yukarıdaki iki
  ruff komutunu koş.
- Uç ya da şema değişince ön yüz tiplerini üret (`frontend-gates` › `npm run gen:api`); yoksa
  `backend/tests/test_openapi_contract.py` kırılır. Üretilen tip değiştiyse commit'ten önce
  `cd frontend && npx tsc -b --noEmit && npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` da koş: kırılırsa
  başka sahipli tüketici bozulmuş demektir (ADR-098 ek 2, ek 3) — commit'leme, yöneticiye bildir. Adım sırası
  `.claude/agents/planner.md` › İş bölümü'nde. Enum değeri ekleyen ya da kaldıran kaynak adımında tüketici özelliğin
  vitest dizinini de koş
  (`npx vitest run src/features/<özellik>`; özellikler plandaki `enumMap` / `xValues` kullanım yerlerinden): test düzeyindeki
  kırılmayı S18a görmez (EN2 3h, `retrieval.test.ts`).
- Canlı yığın testleri (`make test-live`) ve E2E yalnızca TL isteyince.

## Çıkış kodu okuma

- Kapıyı `| tail`, `| head` ile zincirleyip `&& git commit` yazma: borunun çıkış kodu son komutundur, hata gizlenir.
  Ya `set -o pipefail`, ya çıktıyı dosyaya yazıp sonra oku.
- **pytest:** 0 = hepsi geçti; 1 = başarısız test var; 2 = kesildi / toplama hatası; 4 = kullanım hatası; 5 = hiç test
  toplanmadı (yanlış yol ya da işaret). Özet satırında `failed` / `error` ara.
- **ruff:** 0 temiz; 1 ihlal; 2 yapılandırma ya da çalışma hatası.
- **pyright:** tek kapısı `backend/tests/test_type_checking.py` (pytest içinde); `backend/tests/baselines/pyright_errors.json`
  ile tam eşitlik; pyright'ın kendi çıkış kodu 2–4 ise test kırmızı.
- **tl_approval.py:** 0 = sorun yok; sıfırdan farklıysa satırda commit ve neden yazar.

## Göç turu

- Şema yalnızca Alembic göçüyle, geriye uyumlu (ekle → dağıt → kaldır; §7.9). Değer değişikliği iki adım: önce geniş
  (eski + yeni değer), sonra dar (`backend/migrations/versions/0108_english_values_widen.py`,
  `backend/migrations/versions/0109_english_values_narrow.py`; testi
  `backend/tests/db/test_english_values_migration.py`).
- Her test koşusu göçün geri alınabilirliğini kendisi denetler; `backend/tests/fixtures/db.py`:

```python
    # Her koşuda göçün geri alınabilirliği de doğrulanır: upgrade → downgrade → upgrade
```

- Commit'ten önce `cd backend && uv run alembic heads` tek baş göstermeli (göç başı kuralı `team-workflow`'da).
- Yeni tablo: `multi-tenancy` kontrol listesi; `docs/02-veri-modeli.md` aynı commit'te.
- DBOS kuyruğundaki satırın çözümlenmesini değiştiren değişiklik (sınıf / örnek adı, kuyruk ya da iş akışı adı)
  `DBOS.patch_async` ile yapılamaz; boşaltarak dağıtım gerekir (§8, ADR-096).

## Ortak yardımcılar (önce bunlar; yoksa kendi kodun en son)

§6 madde 0: kod yazmadan önce bu tabloda ve modül sözleşmelerinde karşılık aranır; yığını yeniden yazan kod ya da
taban listesindeki ihlalli öğe örnek alınmaz.

| Yardımcı | Ne için |
|---|---|
| `hisar_core.db.tenant_session` | Kiracı bağlamlı tek işlem (`multi-tenancy`) |
| `hisar_core.errors.AppError`, `hisar_core.errors.Shared` | Hata biçimi; paylaşılan altyapı kodları `AppError.shared(Shared.X)`, modüle özgü kod modülde (ADR-095) |
| `hisar_core.errors.relay` | İç servisin hata gövdesini aktarma (tek kural) |
| `hisar_core.gateway_errors.raise_for_status` | LiteLLM yanıtının hata eşlemesi (tek tablo) |
| `hisar_core.identity.Principal`, `hisar_core.permissions.Perm` | Kimlik ve izin; `actor.require(Perm.X)` (§7.18) |
| `hisar_core.resource_access.use_groups` | Kaynak kademesi (YT3) |
| `hisar_core.limits.Limit` | Kısıt anahtarı; değer `infra/limits.toml` ve kurum ayarından (§7.10) |
| `hisar_core.http.IdempotencyKey` | `Idempotency-Key` başlığı, 8–200 karakter |
| `hisar_core.urls.clean_url` | Dış adres (SSRF) denetimi |
| `hisar_core.ratelimit.RateBucket` | Hız sınırı kovası; adı ve kısıt anahtarı tek yerde |
| `hisar_core.jobs.Jobs`, `hisar_core.durable.DbosJobs` | Kuyruklama portu ve DBOS adaptörü; iş veriyle aynı işlemde |
| `hisar_core.crypto.Crypto`, `hisar_core.vault.Secrets` | Şifreleme ve sır kasası portları (§7.4, §7.16) |
| `hisar_core.text.slugify`, `hisar_core.json_values.as_object`, `hisar_core.digest.canonical_digest` | Kısa ad, tipli JSON daraltma, kanonik özet |
| `hisar_core.headers`, `hisar_core.processes` | `x-hisar-*` başlıkları ve DBOS süreç adları tek yerde |
| `backend/apps/shared/api/schemas.py::OutModel.of` | Çıkış şeması: görünümden `from_attributes`; yalnızca değişen alan açık (portal yönlendiricileri `apps/portal_api/api/schemas.py`'den alır; o modül kalıcı yeniden dışa aktarır, BK İlke › tek istisna) |
| `backend/apps/portal_api/api/schemas.py::Page`, `backend/apps/portal_api/api/schemas.py::page` | Sayfalama bağımlılığı |
| `modules.<m>.contract` | Başka modüle tek yol (B2): Protocol, veri tipi, olay, değer kümesi `StrEnum`'u |

Örnekler:

`backend/modules/harness/services/webhooks.py` — izin, SSRF denetimi, kurum kısıtı, modüle özgü hata, denetim kaydı:

```python
    async def create(self, actor: Principal, url: str, events: list[str]) -> tuple[Webhook, str]:
        actor.require(Perm.WEBHOOKS_MANAGE)
        url, chosen, secret = clean_url(url, self._dev_hosts, URL_POLICY), clean_events(events), new_secret()
        async with self._scope(actor.tenant_id) as uow:
            if len(await uow.webhooks.list()) >= (await uow.effective_limits())[Limit.WEBHOOKS_PER_TENANT]:
                raise AppError("webhook_limit_reached", 409, "Webhook adresi sınırı doldu")
```

`backend/apps/portal_api/api/connections/mcp.py` — ince router, `Idempotency-Key`, `OutModel.of`:

```python
async def connect(body: McpConnectIn, response: Response, principal: Principal = Depends(current_principal),
                  svc: McpConnections = Depends(get_mcp_service),
                  idempotency_key: IdempotencyKey = None):
    """`Idempotency-Key`: aynı anahtar ve istekle gelen tekrar yeni bağlantı açmaz, ilkinin güncel hâlini döner."""
    return _created(response, await svc.connect(principal, **body.model_dump(), user_id=None,
                                                idempotency_key=idempotency_key))
```

```python
    return McpConnectionOut.of(c, linked_users=linked if c.links_users() else None)
```

`backend/modules/connections/contract/values.py` — durum alanı çıplak `str` değil, sözleşmede `StrEnum`:

```python
class ConnectionStatus(StrEnum):
    """Bağlantının onay durumu (operatör / otomatik onay, ADR-021)."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
```

`backend/modules/conversations/services/attachments.py` — hız sınırı kovası:

```python
CHAT_FILE_BUCKET = RateBucket("chat-file", PER_HOUR, "chat_attachments_per_hour")     # kişi başına
```

`backend/modules/connections/adapters/mcp_catalog.py` — logger adı `hisar.<alan>` (§4.3):

```python
log = logging.getLogger("hisar.mcp")
```

Sözleşme testi deseni: aynı test sahte kapsama ve gerçek Postgres kapsamına karşı koşar
(`backend/tests/contracts/conftest.py`, `scope` fikstürü); deseni `test-engineer` tutar.

## Sık hatalar ve dersler

- **Yığın dışı kütüphane yok.** Plana kütüphane yazmadan önce `backend/pyproject.toml` ve §8'e bak; yoksa dur, TL'ye
  sor (yeni bağımlılık TL onayıyla, §6, §7.14). Çakışan bağımlılık backend'e sıkıştırılmaz: ayrı ince servis seçeneğini
  TL'ye sun (voice-agent emsali, ADR-089).
- **Önce kurulu paketin kendi API'si.** "Kendimiz yazarız" demeden paketin API'sini incele (DBOS'un zamanlayıcısı
  vardı: `create_schedule`, `pause`, `resume`). Ajan katmanında önce LangChain / LangGraph hazır ara katmanı (§6.1);
  iç kural engelliyorsa TL'ye istisna sor.
- **Yama yok (§1.1).** Hazır çözüm yoksa yama yazma; seçenekleri TL'ye sun.
- **Sır:** `infra/.env` asla taranmaz ve yazdırılmaz; `infra/` aramasında `git grep` kullan (ajan hook'u,
  `.claude/settings.json`, `.env` okumayı ve `infra`'da özyinelemeli grep'i engeller). Sır kodda, testte, örnekte
  yok; kaynağı kasa (§7.4). Anahtar varlığı değer okumadan `grep -c "^AD=" infra/.env` ile denetlenir (ajan hook'u bu
  sayımı geçirir).
- **Testler `.env`'e yaslanmaz** (CI'da yok); ayar testte açıkça verilir. Testler gerçek Postgres'e karşı
  (testcontainers); SQLite'ta RLS ve pgvector yok. İç fonksiyon mock'lanmaz, sahte portu uygular (§9).
- **Kısıt yapılandırmadan (§7.10):** yeni anahtar `infra/limits.toml` + `hisar_core.limits.Limit`; ölçülen değer
  "önerilen varsayılan" olarak yazılır, panelden değişir. Yeni kısıt anahtarında `make up-app` (bütün uygulama
  servisleri yeniden kurulur).
- **Saat dilimi kurumdan** (varsayılanı kurulum ayarı); kodda saat dilimi değişmezi yok.
- **Model rol adıyla** (`strong`, `embedding` …), ad yalnızca `infra/models.toml` (§7.5); müşteri anahtarı aşağıya
  geçer (§7.6).
- **Senkron veritabanı sürücüsü, zaman aşımısız dış çağrı yok.** Router'a iş kuralı yazılmaz; servis portlara bağlı;
  başka modülün tablosu okunmaz (B1); yeni iş kavramı `hisar_core`'a girmez (B6).
- **Hata yutulmaz (§4.2.6):** geniş `except` ya yeniden yükseltir ya `exc_info` ile loglayıp sonucu bildirir. İçerik
  loglanmaz (§4.3.6).
- **Hata kodu:** tek HTTP durumu, docs/03 hata tablosunda satır ve `frontend/src/lib/errors.ts`'te Türkçe karşılık
  (`backend/tests/test_error_codes.py`); dış API'de değişiklik notu ve `public-api-engineer` onayı (ADR-095).
- **Taban listesine yeni ihlal eklenmez** (§15); giderdiğin ihlali tabandan sil. İzin listesine girdi ADR eki ister.
- **400 satır sınırdır** (300 bölünme sinyali); çöplük modül (`utils.py`) yok; SQL anahtar sözcükleri büyük harf.
- **Türkçe okunuş kendi kodumuz** (`backend/modules/voice/domain`); num2words gibi kütüphane önerilmez (§8).
- **Ölçüm yerelde yapılmaz:** RAG ve asistan kalitesi sunucuda güçlü modelle, TL uygulama sonunda koşar.
