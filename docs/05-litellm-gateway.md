# LiteLLM gateway

Tüm model trafiği buradan geçer. Uygulama kodu asla doğrudan Ollama veya vLLM'e
bağlanmaz — model değişimi bir yapılandırma satırı olmalı.

## Yerel yapılandırma

`infra/litellm/config.local.yaml`

```yaml
model_list:
  - model_name: strong
    litellm_params:
      model: ollama_chat/qwen2.5:14b
      api_base: http://host.docker.internal:11434
  - model_name: medium
    litellm_params:
      model: ollama_chat/qwen2.5:7b
      api_base: http://host.docker.internal:11434
  - model_name: embedding
    litellm_params:
      model: ollama/bge-m3
      api_base: http://host.docker.internal:11434

general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  database_url: os.environ/DATABASE_URL

litellm_settings:
  drop_params: true
  success_callback: ["langfuse"]
  failure_callback: ["langfuse"]
  turn_off_message_logging: true
```

`turn_off_message_logging: true` kritik: istek ve cevap içeriği Langfuse'a gitmez,
yalnızca meta veri gider (içerik `redacted-by-litellm` olarak görünür — doğrulandı).
Kiracı izde `metadata.user_api_key_auth_metadata.tenant_id` alanındadır; anahtar
kiracının takımına bağlıysa `team_alias` da görünür.

Langfuse projesi ve API anahtarları başsız kurulumla oluşur (`LANGFUSE_INIT_*`,
`infra/compose.yml`); LiteLLM aynı `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` ile
`http://langfuse:3000`'e gönderir. Langfuse kapalıysa model çağrısı etkilenmez,
yalnızca iz düşmez. Müşteri verisi geliştirici aracında birikmesin.
Kiracı bazında açılabilir olmalı, varsayılan kapalı.

## Sunucu yapılandırması — tek GPU

```yaml
model_list:
  - model_name: strong
    litellm_params:
      model: openai/strong
      api_base: http://10.0.10.21:8001/v1
      api_key: dummy
  - model_name: medium          # TEK GPU: strong ile aynı arka uç
    litellm_params:
      model: openai/strong
      api_base: http://10.0.10.21:8001/v1
      api_key: dummy
  - model_name: embedding
    litellm_params:
      model: openai/embedding
      api_base: http://10.0.10.21:8003/v1
      api_key: dummy

router_settings:
  num_retries: 2
```

`medium` ayrı modele işaret etmiyor; tek kart iki büyük modeli taşımaz.
Uygulama kodu yine `medium` çağırır — ikinci GPU geldiğinde yalnızca bu dosyada
`api_base` değişir.

**İkinci GPU geldiğinde** `medium` gerçek bir 30B sınıfı modele yönlendirilir ve
`fallbacks` eklenir:

```yaml
router_settings:
  routing_strategy: least-busy
  fallbacks:
    - strong: ["medium"]
```

Tek GPU'da `fallbacks` anlamsız: iki takma ad da aynı sürece gider, o süreç
düşerse ikisi de düşer.

vLLM'in kimlik doğrulaması yoktur; `api_key: dummy` yazılır. Koruma ağ katmanındadır.

## Sanal anahtar yönetimi

Portal bu uçları çağırır:

```
POST   /key/generate   {key_alias, max_budget, metadata:{tenant_id}}
GET    /key/info
POST   /key/delete
GET    /spend/logs?start_date=&end_date=
```

`metadata.tenant_id` zorunlu — kullanım raporunu kiracı bazında çıkarmanın tek yolu.

## Kota modeli

| Seviye | Nerede |
|---|---|
| Kiracı bütçesi | LiteLLM team bütçesi |
| Anahtar bütçesi | Anahtar başına `max_budget` |
| Hız sınırı | Anahtar başına `rpm_limit`, `tpm_limit` |

Bütçe aşımında LiteLLM 429 döner. Portal bunu anlamlı mesaja çevirmeli.

## Değişmez kurallar

1. Kod `strong`/`medium`/`embedding` takma adlarını kullanır. Gerçek model adı asla
   kodda geçmez.
2. Yeni model eklemek yapılandırma değişikliğidir, kod değişikliği değil.
3. `master_key` yalnızca portal-api'de bulunur. Diğer servisler sanal anahtar kullanır.
4. İçerik loglaması varsayılan kapalı.

## İzleme

LiteLLM `/metrics` uç noktasından Prometheus formatında metrik yayınlar.
Takip edilecekler: istek sayısı, hata oranı, p95 gecikme, anahtar başına harcama.

## Sistem indeksleme anahtarı (ADR-009 istisnası, 1.3)

ingest-worker gömme çağrılarını müşteri anahtarıyla değil `SYSTEM_INGEST_KEY` ile yapar:
indeksleme platform maliyetidir, müşteri bütçesinden düşmez. Anahtar:

- yalnızca `embedding` modeline izinli, takıma bağlı değil, `key_alias = system/ingest`
- her çağrıda `metadata.tenant_id` (maliyet atfı), `metadata.document_id`
- operatör aracıyla bir kez üretilir: `make ingest-key` → değer yalnızca bir kez yazdırılır,
  `.env`'e `SYSTEM_INGEST_KEY` olarak girer; yalnızca ingest-worker'a verilir (Z4)
- müşteri anahtar listesinde görünmez (takım filtresi)
