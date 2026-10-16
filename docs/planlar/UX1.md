# UX1 — Küçük talepler: RAG API'si portalda görünür, playground'dan düz model kalkar

**Durum: adımlar tamamlandı (2026-10-16; §7). Açık: koruma bulgusu (§7, TL kararı bekliyor). Plan onayı (TL, 2026-10-16: "Onaylıyorum"; K1 a; A2A §16 satırı).** Kaynak: TL, 2026-10-16. Boyut: S. Çalışma biçimi (TL, 2026-10-15): plan
onayından sonra adımlar durmadan, adım başı commit, sonunda tek rapor; sapmada sorulur.

## 1. Bugünkü durum

| Parça | Bugün | Sorun |
|---|---|---|
| Genel RAG API'si (`/v1/collections`, `/v1/documents`, `/v1/search`; docs/03, ADR-061) | Portalda yalnızca koleksiyon formunda "API erişimi" anahtarı; API anahtarları › Başlangıç kılavuzunda yalnızca sohbet (curl, Python, asistan) | Müşteri koleksiyonu API'den nasıl kullanacağını, koleksiyon kimliğini, uçları ekrandan öğrenemiyor |
| Playground › "Düz model" kipi (`features/models`, `/playground/chat[/stream]`) | Asistan / düz model seçici | TL: gereksiz — sohbet alanı zaten var |
| `gateway_model.py` belge satırı | "Deep Agents / LangChain" | deepagents H20'de kalktı; eski ifade |

## 2. Karar

**K1 — düz modelin arka ucu.**
- **a (seçildi, TL 2026-10-16):** ön yüzle birlikte `/playground/chat` ve `/playground/chat/stream` uçları, şemaları, testleri ve
  vekil izin listesi satırı da kalkar (kullanan kalmaz; §4.2.8 ölü kod). `gen:api` yenilenir; docs/03'ten çıkar.
- **b:** yalnızca ön yüz kalkar, uç kalır (kullanılmayan uç).

Kararı belli olanlar: yeni bağımlılık yok; RAG API'sinin arka ucu değişmez; asistan playground'u ve "Kodu al" aynı;
eski `?mod=model` bağlantısı asistan kipine düşer (şema `catch`).

## 3. Adımlar

1. **RAG API'si portalda:**
   - Koleksiyon ayrıntısına **"API"** sekmesi (yöneticiye): koleksiyon kimliği (kopyala), API erişimi kapalıysa
     nedeni ve "API erişimini aç" düğmesi (mevcut form); açıksa curl örnekleri — ara (`/v1/search`), doküman yükle
     (`/v1/documents`, `Idempotency-Key`), durum izle (`/v1/documents/{id}`); "API anahtarı oluştur" bağlantısı;
     anahtarın grupsuz parçaları gördüğü notu.
   - API anahtarları › Başlangıç kılavuzuna **"Bilgi tabanı"** sekmesi (`/v1/collections` + `/v1/search`).
   - Adres ve anahtar yer tutucusu mevcut kılavuzla aynı kaynaktan; i18n (tr, en).
2. **Playground'dan düz model:** kip seçici, `features/models`, `mod` parametresi; K1 a ise arka uç uçları; docs/03,
   docs/10 (1.10.5), ADR-037 eki; `playground.spec.ts` asistan kipine (ölçü satırı, "Kodu al").
3. **Kalıntı ve A2A:** `gateway_model.py` belge satırı; ANAYASA §16 tablosuna A2A satırı (TL: tetikleyicili, kod yok).
4. **Kapanış:** docs/10, UX1.md §7.

## 4. Test

- Backend: tam takım, ruff (backend + `../evals`). Ön yüz: tsc, eslint, prettier, vitest, mimari test, `gen:api`.
- Tarayıcıda (portal-ekrani akışı): koleksiyon "API" sekmesi (erişim kapalı / açık, 1440 × 900 ve 390 × 844),
  Başlangıç kılavuzu, playground; konsol hatası yok.
- Canlı: sekmedeki curl örneği `deneme-1884ab` kiracısının anahtarıyla gerçekten çalışır (ara, yükle, durum);
  anahtar silinir.
- E2E yalnızca dokunulan kısım, masaüstü: `collections`, `playground`, `api-keys`.

## 7. Adım kanıtları

- **Adım 1:** koleksiyon ayrıntısında "API" sekmesi (kimlik, kapalı / gruplu / açık durumu, ara · yükle · durum
  örnekleri), başlangıç kılavuzunda "Bilgi tabanı" sekmesi; örnekler `lib/rag-examples.ts` (test). Tarayıcıda
  1440 × 900 ve 390 × 844, konsol hatası yok. Canlı (e2e kiracısı, anahtarla): liste 200, yükleme 202, durum
  `ready`, arama doğru parçayı döndü.
- **Adım 2 (K1 a):** ön yüz kipi, `features/models`, `/playground/chat[/stream]`, `ModelSettings`, vekil satırları ve
  testleri kalktı; `GET /playground/models` kalır. docs/03, docs/10, ADR-037 eki.
- **Adım 3:** ANAYASA §16'ya A2A satırı; `gateway_model.py` belge satırı; §15.17.
- **Testler:** backend 1815 geçti, ruff (backend + evals); ön yüz tsc, eslint, prettier, vitest 172/172.
- **E2E (masaüstü):** `playground`, `collections`, `api-keys` geçti. `guardrails` kırıldı — aşağıdaki bulgu.
- **Bulgu (güvenlik, TL kararı bekliyor):** koruma senaryosunun canlı kontrolü düz model ekranı kalktığı için
  Sohbet'teki genel asistana taşındı. Koruma açıkken (TCKN maskele) genel asistanın cevabında kimlik numarası
  maskelenmeden göründü. Eski düz model yolu (`/playground/chat` → LiteLLM) maskeliyordu; ajan yolu (harness →
  LiteLLM) canlıda hiç sınanmamıştı. UX1'in yarattığı bir hata değil, ortaya çıkardığı bir açık.
