# Kod mimarisi

Bağlayıcı standart. Backend, frontend ve test kodu bu yapıya uyar; reviewer
buna göre inceler. Amaç: her dosyanın nerede duracağı tartışma konusu olmasın,
değişiklik tek yere dokunsun, test etmek kolay olsun.

İki yönde de hata yapılabilir: yapısız kod büyüdükçe çürür, aşırı soyut kod
ise baştan yavaşlatır. Bu doküman ikisinin arasını çizer — her kalıbın **ilk
gerçek ihtiyaç noktası** yazılıdır, kod o noktada gelir.

## Backend — her servis aynı şekil

```
backend/
  hisar_core/              Paylaşılan çekirdek: yalnızca ≥2 serviste gereken şey
                           (config, db, errors, kimlik, http istemci fabrikası)
  <servis>/                agent_service, portal_api, rag_service, ingest_worker
    main.py                Yalnızca uygulama fabrikası: lifespan + router kaydı
    config.py              Servisin ayar sınıfı: YALNIZCA ihtiyaç duyduğu alanlar (sır ayrımı)
    dependencies.py        Bağlama: hangi port'a hangi adaptör. Somut sınıfları bilen TEK yer
    api/                   Router'lar (ince) + schemas.py (Pydantic istek/yanıt)
    services/              Kullanım senaryoları
    domain/                Saf modeller ve kurallar
    ports.py               Protocol arayüzleri (dış sistemler + repository'ler)
    adapters/              Port uygulamaları (LiteLLM, MinIO, rag-service HTTP, Keycloak...)
    repositories/          DB erişimi; her sorgu kiracı filtreli
```

Henüz ihtiyaç olmayan klasör açılmaz (ör. DB'ye dokunmayan serviste `repositories/` yok).

### Bağımlılık yönü

```
api ──→ services ──→ ports ←── adapters / repositories
             └──→ domain ←──────────┘
```

| Katman | Import edebilir | Import EDEMEZ |
|---|---|---|
| `domain/` | stdlib, `hisar_core.errors` | fastapi, httpx, sqlalchemy, adaptörler |
| `services/` | domain, ports, `hisar_core` | fastapi, httpx, sqlalchemy engine, adaptörler |
| `api/` | services, domain, schemas | adaptörler, repository'ler (doğrudan) |
| `adapters/`, `repositories/` | ports, domain, dış kütüphaneler | api, services |
| `dependencies.py`, `main.py` | hepsi | — |

Servisler birbirinin paketini import etmez; konuşmaları HTTP sözleşmesiyle olur
(`docs/03-api-sozlesmesi.md`). Ortak kod yalnızca `hisar_core` üzerinden.

Kural `tests/test_architecture.py` ile otomatik denetlenir.

### Katmanların işi

- **Router** üç satırı geçmez: girdiyi al, servise devret, döndür. İş kararı vermez.
- **Servis** senaryoyu yürütür, port'ları çağırır. HTTP'yi, SQL'i, dosya sistemini bilmez.
- **Adaptör** tek bir dış sistemi konuşur ve onun hatalarını `AppError`'a çevirir —
  eşleme adaptör başına **tek fonksiyonda**.
- **Domain** saf veri ve kural; testi için hiçbir şey kurmak gerekmez.

## SOLID — bu projedeki karşılıkları

| İlke | Kural | Örnek |
|---|---|---|
| S | Her modülün değişmek için tek sebebi olur | Router HTTP'yi, servis senaryoyu, adaptör dış IO'yu taşır |
| O | Yeni tür = yeni kayıt, `if/elif` zinciri değil | Model yönlendirme tablosu, araç kayıt defteri |
| L | Test sahteleri gerçek port'la aynı sözleşmeyi uygular | `FakeModelGateway` ↔ `LiteLLMGateway` |
| I | Küçük port'lar; kullanmadığı metoda bağımlı olan yok | `KeyVerifier` ile `ModelGateway` ayrı |
| D | Servis Protocol'e bağlı, somut sınıfa değil | Bağlama yalnızca `dependencies.py` |

## Yeniden kullanım ve aşırı mühendislik sınırı

1. **`hisar_core`'a taşıma ikinci kullanıcıyla.** Tek servisin kullandığı kod
   o serviste kalır; ikinci servis ihtiyaç duyunca taşınır.
2. **Protocol yalnızca sınırda.** Ağ, DB, dosya veya gerçekten ikinci bir uygulama
   varsa. Saf iç sınıflara arayüz yazılmaz.
3. **Çöplük modül yok.** `utils.py`, `helpers.py`, `common.py` yasak; yardımcı ait
   olduğu katmanda, anlamlı adla durur.
4. **300 satır bölünme sinyalidir.** Fonksiyon tek iş yapar.
5. **Tekrar eden eşleme tek yerde.** Hata eşlemesi, başlık üretimi, kimlik ayrıştırma.

## Kalıp kataloğu

| Kalıp | Kural | İlk kullanım |
|---|---|---|
| **Repository** | İnce: tablo başına yalnızca gereken sorgular. Genel `BaseRepository<T>` yok. Her sorgu `tenant_id` filtreli (RLS'e ek ikinci hat) | 1.1 — portal_api |
| **Strategy (kayıt defteri)** | Sınıf hiyerarşisi değil, `anahtar → uygulama` eşlemesi. Yeni tür = yeni kayıt | Model yönlendirme (0.3), araçlar (1.5), ayrıştırıcılar (1.3) |
| **Principal + doğrulayıcılar** | `hisar_core.identity.Principal` (tenant_id, actor, subject, role, groups; `require_role`). Giriş kaynağı başına bir doğrulayıcı (oturum / API anahtarı / servis) — Strategy. Alt katmanlar yalnızca Principal görür. Kimlik bilgisi Principal'a girmez: agent-service'in `CallerKey`'i müşteri anahtarını ayrıca taşır çünkü aşağıya geçirmek zorunda (ADR-009). `request_id` kimlik değil istek meta verisidir, Principal'da yok | 1.1 — portal_api (Keycloak oturumu) |
| **Idempotency** | Dış sistemde kaynak yaratan POST'larda `Idempotency-Key` + RLS'li `idempotency_keys` tablosu (tenant_id, key, istek özeti, yanıt, süre). Kuyruk işlerinde deterministik iş kimliği (`document_id:version`). Dış kaynakta "ara, yoksa oluştur" | 1.1 `POST /api-keys`; 1.3 yükleme, indeksleme |
| **Saga-lite (süreç yöneticisi)** | Durum alanı + idempotent adımlar + Arq yeniden denemesi + takılı kayıtları toplayan süpürücü iş. Telafi adımı yalnızca gerçekten gereken yerde. Çatı yok | 1.1 kiracı oluşturma (DB + Keycloak org + LiteLLM team); 1.3 doküman yaşam döngüsü, silme |
| **Unit of Work** | `hisar_core.db.tenant_session` tek işlem + kiracı bağlamıdır. Servis birden fazla repository'yi aynı işlemde kullanıyorsa port olarak `TenantScope(tenant_id) → TenantUnitOfWork` (örnek: `portal_api/repositories/uow.py`) | 1.1 — portal_api |

**Kullanılmayanlar:**

| Kalıp | Neden |
|---|---|
| Outbox | "DB'ye yazıldı, kuyruğa atılamadı" → kayıt `pending` kalır, süpürücü yeniden atar |
| CQRS, event sourcing | Bu ölçekte karmaşıklık getirir, sorun çözmez |
| Mediator / komut veri yolu | Servis çağrısı zaten açık ve izlenebilir |
| Circuit breaker | LiteLLM'in kendi yeniden denemesi + bizim zaman aşımlarımız yeterli |
| Genel saga / workflow çatısı | Temporal'ın tetikleyicisi yol haritasında (ajan görevleri saatlere çıkınca) |

Bu listeye ekleme veya çıkarma ADR ister.

## Frontend — özellik tabanlı

Yığın: TanStack Router, TanStack Query, shadcn/ui, react-hook-form + zod
(`.claude/agents/frontend.md`).

```
frontend/src/
  app/                     Sağlayıcılar, router kurulumu
  routes/                  TanStack dosya route'ları — İNCE, yalnızca özellik bileşenlerini birleştirir
  features/<özellik>/
    api.ts                 Query key fabrikası + fetch fonksiyonları
    hooks/                 useCollections, useCreateCollection...
    components/            Yalnızca bu özelliğe ait bileşenler
    schemas.ts             zod — backend Pydantic şemasıyla hizalı
  components/ui/           shadcn üretimi; elle düzenlenmez
  components/shared/       Özellikler arası: EmptyState, ErrorState, LoadingSkeleton, DataTable, PageHeader
  lib/                     api-client.ts, errors.ts (kod → mesaj), format.ts (dile göre), i18n.ts
  locales/en/              İngilizce karşılıklar (anahtar = Türkçe metin, ADR-023)
```

1. **Özellikler birbirini import etmez.** Ortak olan `components/shared` veya `lib`'e taşınır.
2. **Bileşen veri çekmez, hook çağırır.** Sunum bileşeni ile veri bağlayan bileşen ayrıdır.
3. **Dört durum paylaşılan bileşenlerle.** Yükleniyor / boş / hata / dolu her ekranda
   yeniden yazılmaz.
4. **API çağrısı yalnızca `lib/api-client.ts` üzerinden.** Hata biçimi ve `request_id`
   tek yerde işlenir.
5. **API tipleri üretilir:** `npm run gen:api` (portal-api `openapi.json` →
   `lib/api-types.gen.ts`); elle yazılmaz. Sunucu gerekmez (`backend/scripts/openapi.py`).
   `backend/tests/test_openapi_contract.py` şema eskiyse kırılır.
6. **Tek tuş kısayolu yok** (WCAG 2.1.4); kısayollar değiştirici tuşla (`Ctrl/⌘+B`).
7. **Görünen her metin çeviriden geçer** (ADR-023): bileşende `t("…")`, sabit listede `k("…")` + gösterirken
   `t(x)`. Anahtar düz dize; değişken `{{ad}}`. `src/i18n-keys.test.ts` eksik ve kullanılmayan çeviriyi yakalar.

Kural 1–2 ve DNA'nın "yapılmayacaklar"ı (`transition-all`, 600/700 ağırlık, büyük
harf) `frontend/src/architecture.test.ts` ile denetlenir.

## Testler — kaynak yapısını yansıtır

```
tests/
  <servis>/unit/     Servisler, sahte port'larla — ağ yok, milisaniyeler
  <servis>/api/      HTTP sözleşmesi — hata kodları, biçim, kimlik
  db/                RLS ve göç (testcontainers, gerçek Postgres)
  live/              Canlı yığın (make test-live)
  test_architecture.py   Katman kuralı
```

Sahteler port'u uygular (Protocol'e uyar); iç fonksiyonlar mock'lanmaz.
