# RR — Aramada yeniden sıralama (reranker) devrede

**Durum: tamamlandı (sunucuda devreye alma TL'de). Plan onaylandı (TL, 2026-10-16: "onaylıyorum başla"; anahtar: kurum anahtarı; ölçüm: GPU'ya SSH tüneliyle).**
Boyut: S. Çalışma biçimi (TL, 2026-10-15): adımlar durmadan, adım başı commit, sonunda tek rapor; sapmada sorulur.

## 1. Bulgu

- docs/06 › Arama 5. adım "yeniden sıralama" tasarımda var, kodda yalnızca `NoReranker` (RRF sırası olduğu gibi).
  `RERANKER=litellm` ADR-026 › "Kurulumdan sonra" 3. maddede yazılı, yapılmadı. Üretimde `RERANKER=none`.
- GPU'da `hisar-qwen3-reranker-0.6b` çalışıyor ve LiteLLM'de sağlıklı; arama hiç çağırmıyor. Asistanın bilgi tabanı
  araması, genel RAG API'si ve "Arama dene" aynı `SearchService`'ten geçtiği için hiçbirinde yeniden sıralama yok.
- Arama çağıranın anahtarıyla yapılır (ADR-009, ANAYASA §7.6); yeniden sıralama modeli `customer = false` olduğundan
  kurum takımlarının izni yok.

## 2. Karar

- **K1 — anahtar (TL, 2026-10-16): kurum anahtarı.** `models.toml`'da reranker `customer = true` (liste fiyatıyla);
  `reranker` rolü kurum rolleri arasına girer. Harcama kuruma yazılır, ANAYASA §7.6 değişmez. Yan etkisi: kurum
  anahtarıyla `/v1/rerank` doğrudan çağrılabilir; portalda asistan modeli olarak görünmez (`available_models` yalnızca
  sohbet rolleri), operatör konsolu Fiyatlar'da görünür.
- **K2 — dayanıklılık:** yeniden sıralayıcı hata verir ya da süre aşılırsa arama durmaz, RRF sırasıyla döner; uyarı
  logu (içeriksiz) + `hisar_search_rerank_failures_total`. Hazır çözüm: LiteLLM `/v1/rerank` (Cohere biçimi), yeni
  bağımlılık yok.
- **K3 — ölçüm yerelden, sır kopyalanmaz:** `make gpu-tunnel` ile GPU'daki vLLM'e doğrudan; değerlendirme betikleri
  isteğe bağlı `RERANK_URL` ile aynı adaptörü kullanır. Prod anahtarı yerele girmez.

## 3. Adımlar

1. **Katalog:** reranker `customer = true` + fiyat; `TENANT_ROLES`'a `reranker`; katalog testleri.
2. **Kod:** inference sözleşmesine `RerankGateway` / `RerankUnavailable`, LiteLLM adaptörü (`/v1/rerank`, rol adı
   katalogdan); knowledge `GatewayReranker`; `SearchService` düşüş yolu + metrik; rag-service `RERANKER=litellm`
   istek başına çağıranın anahtarıyla; testler (sıralama, düşüş, anahtar geçişi, ayar doğrulama).
3. **Kurulum:** `uretim_ayarlari` → `RERANKER=litellm`; `.env.example` / compose açıklaması; models-sync kurum
   takımlarına izni verir (guncelle.sh zaten çalıştırır).
4. **Ölçüm:** `eval-search` ve `eval-long`'a "+ yeniden sıralama" satırı (`RERANK_URL`); tünelle gerçek modelle önce /
   sonra Recall@8 / Recall@3 / MRR ve gecikme; rapor `evals/reports/`. Qwen3-Reranker'ın talimat biçimi ölçümle
   seçilir (gerekirse `models.toml`'da modelin alanı, kodda model adı yok).
5. **Belge:** docs/06 (ölçüm tablosu, adım 5), docs/05 (kurum takımları), docs/08, ADR-026 eki.
6. **Sunucu:** `guncelle.sh` (veri korunur) → `make gpu-check` → arama dene; TL çalıştırır.

## 7. Adım kanıtları

- **K3 sapması:** Mac'ten GPU'ya SSH (22) VPN'de kapalı; ölçüm uygulama sunucusunda, doğrudan GPU vLLM'ine
  (`RERANK_URL=http://172.16.225.20:8004`), TL çalıştırdı. Sır kopyalanmadı.
- **Talimat biçimi (adım 4'ün öngördüğü seçim):** ham biçim sıralamayı bozdu (uzun set MRR 0,26), model kartı
  biçimiyle 0,86 → `models.toml` `rerank_query` / `rerank_document` (katalog doğrular: yalnızca rerank modelinde,
  yer tutucuyla). GPU tarafı değişmez (vLLM argümanı değil).
- **Ölçüm:** `evals/reports/2026-10-16-rerank.md` — uzun set Recall@3 0,80 → 0,95, MRR 0,66 → 0,86; kısa set tavanda
  (MRR 0,91 → 0,89, tek soru); gecikme +170–320 ms.
- **Testler:** adaptör (biçim, anahtar, hata türleri), GatewayReranker (sıra, eşit puan), arama düşüş yolu (metrik,
  içeriksiz log), bağlama (none / litellm / tanımsız / rol yok), katalog (customer, biçim doğrulaması), check-env.
