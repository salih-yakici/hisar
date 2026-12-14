# Mimari

> Bileşenlerin ve istek akışlarının tanımıdır. **Modüller, sınırlar ve kurallar `docs/ANAYASA.md`'dedir**; bu belge
> onunla çelişirse anayasa geçerlidir. Aşağıdaki "servis"ler süreçlerdir (dağıtım birimi), modül değildir (anayasa §2).

## Bileşenler

### İstemci katmanı
| Bileşen | Teknoloji | Not |
|---|---|---|
| Portal | React + TS | Onboarding, anahtar, koleksiyon, katalog |
| Sohbet arayüzü | Portal | "Asistana sor", playground, gömülü pencere (ADR-020). Open WebUI kurulmaz (ADR-008) |
| Müşteri uygulaması | — | OpenAI SDK ile doğrudan gateway'e |

### Servis katmanı
| Servis | Port | Sorumluluk |
|---|---|---|
| `portal-api` | 8100 | Kiracı, kullanıcı, anahtar, koleksiyon, katalog |
| `rag-service` | 8200 | Alma hattı, arama, bağlam derleme |
| `agent-service` | 8300 | Asistan çalıştırma, araç çağrısı |
| `litellm` | 4000 | Gateway: anahtar, kota, yönlendirme, kayıt |
| `guard-service` | 8500 | Koruma Servisi (guard modülü, KS, ADR-104): geçit koruma ucu (LiteLLM Generic Guardrail API), Dene ve araç argümanı kuralları için iç uçlar, dış koruma API'si |
| `ingest-worker` | — | Asenkron doküman işleme (DBOS işçisi, `knowledge.ingest` kuyruğu) |

### Veri katmanı
| Bileşen | Kullanım |
|---|---|
| PostgreSQL + pgvector | Kiracı, kullanıcı, doküman, parça, vektör, denetim |
| RustFS (S3, servis adı `objectstore`) | Ham dosyalar, sürümler (ADR-028) |
| Redis | İş kuyruğu, kısa süreli önbellek |

### Model katmanı
**Donanım: TEK H200 (141 GB).** İki büyük modeli aynı anda taşımaz.

| Takma ad | Yerel | Sunucu (tek GPU) |
|---|---|---|
| `strong` | Ollama / qwen2.5:14b | vLLM, kartın çoğu (pay 0,80) |
| `medium` | Ollama / qwen2.5:14b | **`strong` ile aynı model** |
| `embedding` | Ollama / bge-m3 | vLLM, pay 0,06 |
| `reranker` | (yerel yok) | vLLM, pay 0,06 |

`medium` takma adı ayrı bir modele işaret etmiyor. Takma ad soyutlamasının
varlık sebebi bu: ikinci GPU geldiğinde LiteLLM yapılandırmasında bir satır
değişir, uygulama kodu değişmez.

**Bellek payı.** vLLM `--gpu-memory-utilization` ile TOPLAM bellekten pay alır,
kalandan değil. Payların toplamı 0,92'yi aşmasın; kalan parçalanma payıdır.

**TP=1.** Tek kartta tensor parallelism yok; NVLink topolojisi bu aşamada
önemsiz.

Kod daima takma adı kullanır. Eşleme `infra/litellm/config.yaml` dosyasındadır.

## İstek akışları

### Giriş kapıları

İki uç nokta var ve ikisi de aynı anahtarı kullanır:

| İstek | Uç | Akış |
|---|---|---|
| `model: strong` | LiteLLM (4000) | Doğrudan |
| `model: assistant:<slug>` | agent-service (8300) | Ajan döngüsü |

agent-service müşterinin anahtarını **aşağıya aynen geçirir** (ADR-009).
Kendi servis anahtarını kullanmaz; yoksa harcama yanlış yere yazılır.

### Doğrudan LLM çağrısı
```
Müşteri uygulaması → LiteLLM (anahtar doğrula, kota) → vLLM → yanıt
```

### RAG sorgusu
```
İstemci → agent-service
  → rag-service.search(tenant, collection, query)
      → embedding modeli (vektör)
      → pgvector + FTS (hibrit)
      → reranker
      → bağlam
  → LiteLLM → strong model
  → yanıt + kaynak referansları
```

### Doküman yükleme
```
Portal → portal-api → nesne deposu (ham dosya) + iş kaydı
      → Redis kuyruk → ingest-worker
          → ayrıştır → parçala → gömme → pgvector
      → durum: hazır
```

## Çok kiracılık

Üç seviye, hepsi zorunlu:

1. **Kiracı sınırı** — her tabloda `tenant_id`, RLS açık ve `FORCE` edilmiş,
   uygulama `NOBYPASSRLS` rolüyle ve tablo sahibi olmadan bağlanır (ADR-010).
   Rol ayrımı olmadan RLS politikaları sessizce atlanır.
2. **Koleksiyon sınırı** — koleksiyonun `allowed_groups` listesi. İK dokümanı
   herkese açık olmamalı.
3. **Doküman sınırı** — parça tablosunda `acl_groups`. Nadiren gerekir ama
   altyapısı baştan olmalı; sonradan eklemek indeksi yeniden kurmak demektir.

Uygulama katmanı RLS'e güvenmez, kendi filtresini de uygular. İki savunma hattı.

## Güvenlik sınırları

| Sınır | Koruma |
|---|---|
| İnternet → platform | Ters proxy, TLS, yalnızca 443 |
| Platform → model sunucusu | Dahili ağ; vLLM'in kimlik doğrulaması YOK |
| Kiracı → kiracı | RLS + uygulama filtresi |
| Asistan → araç | Kiracı araç havuzu; havuz dışına çıkamaz |
| Araç → yazma işlemi | Varsayılan kapalı, onay gerektirir |

## Kararlar

Niçin pgvector, niçin LangGraph, niçin Keycloak (ADR-013): `docs/adr/README.md`
