# DZ4 — Düzenli denetim düzeltmeleri, 4. dalga: backend kod düzeni (sabitler, tekrar, soyutlama)

**Durum: TL onaylı (2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."), denetmen tasarım kapısı bekliyor.** Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-backend.md` (1–13) ve
`-duzenli-backend.md` (2, 5, 7, 8, 15). TL (2026-11-22): "Tüm hepsini düzelt". DZ2 kuralları yerinde; her adım
ilgili taban listesini kısaltır ve kısalmış listeyi commit eder.

Yeni teknoloji yok: Pydantic `from_attributes`, LangChain `count_tokens_approximately` / `trim_messages`, DBOS
`DBOSConfiguredInstance` — hepsi kurulu paketlerin kendi mekanizması (§6).

## Adımlar (adım başı commit)

1. **Süreçler arası adlar (1).** DBOS uygulama / kuyruk / iş akışı adları sahibinin `contract`'ında tek sabit;
   `x-hisar-*` başlıkları ve `"hisar-portal"` istemcisi `hisar_core`'da tek tanım. S2 / S3 tabanı boşalır.
2. **Hata kataloğu (2).** `hisar_core.errors`'ta paylaşılan kodlar (`gateway_unavailable` vb.) tek tanım, tek
   HTTP durumu; LiteLLM hata eşlemesi tek fonksiyonda (adaptör, §4 "tek fonksiyonda çevirir"). Koddaki durum ile
   docs/03 çeliştiğinde sözleşme esas; değişen durum kodu docs/03 değişiklik notuna ve ön yüz eşlemesine
   yansır. S4 tabanı boşalır.
3. **Tek SSRF denetimi (3).** `hisar_core/urls.py` `clean_url` tek kaynak; farklılıklar adlı politika
   parametresi (sorgu, izinli portlar, uzunluk), iç son ek listesi tek yerde, hata kodu modülden bağımsız.
   `harness/domain/webhook.py` kopyası kalkar; iki çağıranın bugünkü kabul / ret örnekleri tek testte.
4. **Şema eşlemesi (4).** `apps/portal_api/api/schemas.py` `ConfigDict(from_attributes=True)` tabanı; çıkış
   `Model.model_validate(view)`; yalnızca adı / biçimi değişen alan açık. OpenAPI çıktısı adım öncesi / sonrası
   birebir karşılaştırılır (sözleşme değişmez). Liste uçlarının `limit` / `offset` sınırları ortak `Page`
   parçasında toplanır (bugün 100 / 200 farklı). S10 tabanı küçülür.
5. **Değer kümeleri (5).** Sözleşme / domain'deki durum alanları `StrEnum` / `Literal`; Pydantic şeması aynı enum'u
   kullanır; 153 çıplak dize karşılaştırması enum üyesine. S6 tabanı boşalır.
6. **İşletim değerleri (6, 10).** Gömme boyutu, zaman aşımları, `MAX_COLLECTIONS`, yeniden deneme politikaları tek
   kaynak (kurum bazında değişebilen → `limits.toml`, kurulum değeri → ayar, sabit → adlı sabit; §7.10). Hız
   sınırı `RateBucket` + adlı pencere, paylaşılan kova sahibinin sözleşmesinden. S5 / S8 / S12 / PLR2004 tabanı
   küçülür. Yeni kısıt anahtarı çıkarsa `make up-app`.
7. **Token tahmini (7).** Harness `count_tokens_approximately` + `trim_messages(strategy="last")`; harness
   dışındaki oran tek adlı sabit. Kırpma davranışı mevcut testlerle aynı kalır.
8. **Kopyalar (8).** group-refs SQL ×5, rag istemcisi ×2, kanonik sha256 ×6, metin temizleme ×19, worker ana
   döngüsü ×4, JWKS ×2 → tek yardımcı (sahibi `hisar_core` ya da ilgili modülün contract'ı). S7 tabanı boşalır.
9. **Global servis kalıbı (9).** 8 iş akışı modülü `DBOSConfiguredInstance`'a (DBOS'un kendi mekanizması; plan onayıyla). PLW0603
   tabanı boşalır.
10. **Soyutlama ve adlandırma (11, 12, backend 7, 2, 5, 15).** `harness/services/engine.py:122-400` adlı adımlara
    bölünür, alt asistan parametreleri tipli değer nesnesi; harness `Db*` → `Pg*`; knowledge ayrıştırıcıları
    `adapters/parsers/` (domain açık liste tabanı boşalır); `api_connections_service` okuyucusu porta;
    `ops_api/commands/realms.py` kurulumu `ops_dependencies`'e; `portal_api/main.py create_app` bölünür. FBT /
    C901 tabanı küçülür.
11. **Tür denetimi (backend 8).** pyright (TL kararı) modül modül strict; düzeltildikçe `type: ignore`
    kalkar. LangSmith kapatma tek yerde (13).

## Doğrulama

Her adım: ruff (backend + evals + infra), `API_SECRETS_KEY= uv run pytest -q` (pipefail), taban listesinin
küçüldüğü diff'te görünür; 2 ve 4'te OpenAPI farkı (2'de yalnızca bilinçli durum düzeltmeleri, 4'te sıfır);
ön yüz tipleri yeniden üretilir, `tsc -b`. Teslimde denetmen teslim kapısı. E2E yalnızca TL isterse.
