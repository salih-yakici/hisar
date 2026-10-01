# API sözleşmesi

Tüm servisler FastAPI. OpenAPI şeması `/docs` altında otomatik üretilir.

## Kimlik doğrulama

| İstemci | Yöntem |
|---|---|
| Portal kullanıcısı | Keycloak OIDC (ADR-013) → portal-api oturum çerezi (HttpOnly, SameSite=Lax) |
| Müşteri uygulaması | `Authorization: Bearer sk-...` (LiteLLM sanal anahtarı) |
| Servisler arası | Dahili ağ + paylaşımlı sır başlığı |

Portal kendi anahtarını üretmez; LiteLLM yönetim API'sini çağırır ve dönen anahtarı
gösterir. **Portal anahtar tablosu tutmaz** — tek doğruluk kaynağı LiteLLM.

## portal-api (8100)

```
GET    /auth/login                      → Keycloak'a yönlendirme (PKCE)
GET    /auth/callback                   → token doğrula, org → kiracı, oturum çerezi
POST   /auth/logout

GET    /tenants/me                      → kiracı bilgisi, kota durumu
GET    /users                           → kiracının kullanıcıları
POST   /users                           → kullanıcı ekle (admin)

GET    /api-keys                        → LiteLLM'den listeler
POST   /api-keys                        → {name, budget} → {key}  (bir kez gösterilir)
DELETE /api-keys/{id}

GET    /collections
POST   /collections                     → {name, description, allowed_groups}
DELETE /collections/{id}

POST   /collections/{id}/documents      → multipart upload → {document_id, status}
GET    /collections/{id}/documents      → liste + durum
DELETE /documents/{id}

GET    /usage?from=&to=&group_by=       → LiteLLM spend verisinden
GET    /catalog/assistants              → katalog şablonları
POST   /assistants                      → {from_template?, definition}
GET    /assistants
PUT    /assistants/{id}
```

## rag-service (8200)

```
POST /search
{
  "tenant_id": "uuid",
  "collection_ids": ["uuid"],
  "query": "fesih ihbar süresi",
  "user_groups": ["hukuk"],
  "top_k": 8
}
→
{
  "chunks": [
    {
      "content": "...",
      "document_id": "uuid",
      "filename": "cerceve-sozlesme-2024.pdf",
      "heading_path": ["Bölüm 4", "Madde 12"],
      "page_from": 14,
      "score": 0.87
    }
  ]
}
```

```
POST /ingest     → kuyruğa iş atar, {job_id}
GET  /jobs/{id}  → {status, progress, error}
```

`user_groups` zorunlu. Servis hem koleksiyon ACL'ini hem parça ACL'ini uygular.

## agent-service (8300)

OpenAI uyumlu uç nokta sunar; böylece Open WebUI ve müşteri kodu aynı şekilde bağlanır.

```
POST /v1/chat/completions
{
  "model": "assistant:sozlesme-inceleme",
  "messages": [...],
  "stream": true
}
```

`model` alanı `assistant:<slug>` biçimindeyse ajan çalıştırılır; düz model adıysa
doğrudan LiteLLM'e geçirilir.

**Anahtar devri (ADR-009).** agent-service istekteki `Bearer sk-...` anahtarını:
1. LiteLLM `/key/info` ile doğrular (kendi doğrulama mantığını yazmaz)
2. İçerideki TÜM model çağrılarında aynı anahtarı kullanır

Kendi servis anahtarını kullanırsa harcama platforma yazılır, müşteriye değil.

Uygulama kuralları:
- agent-service'in yapılandırmasında **hiçbir LiteLLM anahtarı yoktur**; master key
  de yoktur (`05-litellm-gateway.md` kural 3). Model istemcisi her istekte
  doğrulanmış müşteri anahtarından kurulur — başka anahtarla çağrı yapmanın yolu yok.
- `/key/info` müşteri anahtarının kendisiyle çağrılır (anahtar yalnızca kendi
  bilgisini görebilir). `metadata.tenant_id` geçerli bir UUID değilse istek reddedilir.
- Doğrulama sonucu önbelleğe alınmaz: iptal edilen anahtar bir sonraki istekte düşer.
- Düz model adı (`strong`, `medium`, ...) LiteLLM'e aynen geçirilir; `stream: true`
  ise SSE akışı aynen aktarılır. İstek/yanıt içeriği loglanmaz.
- `assistant:<slug>` asistan tablosu gelene kadar (1.5) `assistant_not_found` döner.

```
GET  /health                → {"status": "ok"}
POST /v1/chat/completions   → OpenAI uyumlu
```

| Hata kodu | HTTP | Ne zaman |
|---|---|---|
| `missing_api_key` | 401 | `Authorization: Bearer sk-...` yok |
| `invalid_api_key` | 401 | LiteLLM anahtarı tanımıyor veya engellenmiş |
| `key_not_bound_to_tenant` | 403 | Anahtarın `metadata.tenant_id` alanı yok/geçersiz |
| `assistant_not_found` | 404 | `assistant:<slug>` bu kiracıda yok |
| `request_token_limit_exceeded` | 400 | `max_tokens` kiracının çıktı tavanını aşıyor (`docs/11`) |
| `quota_exceeded` | 429 | LiteLLM bütçe veya hız sınırı (429) |
| `gateway_rejected` | LiteLLM'in 4xx'i | Diğer LiteLLM ret durumları (ör. bilinmeyen model) |
| `gateway_unavailable` | 502 | LiteLLM'e ulaşılamıyor, zaman aşımı veya 5xx |

**Kısıtlar** (`docs/11-kisitlar.md`): istek başına 100.000 girdi / 8.000 çıktı
tokeni, 8 tur, kiracı başına 3 eşzamanlı ajan. Aşımda
`request_token_limit_exceeded` döner — kesilmiş cevap değil.

Yanıt, araç çağrıldıysa kaynak referanslarını `metadata.sources` içinde döndürür.

## Asistan tanımı şeması

```yaml
slug: sozlesme-inceleme
name: Sözleşme inceleme asistanı
description: Yüklenen sözleşmelerde riskli maddeleri ve süreleri çıkarır
model: strong
temperature: 0.2
system_prompt: |
  Sen bir sözleşme analiz asistanısın. Yalnızca verilen dokümanlardaki bilgiye
  dayan. Emin olmadığın konuda "dokümanda bulunamadı" de. Her iddian için
  madde numarası ve sayfa referansı ver.
knowledge_bases:
  - collection_id: <uuid>
tools:
  - search_documents
  - get_document
  - calculate
output_format: markdown
max_tool_calls: 8
```

Katalog şablonlarında `knowledge_bases` boştur; müşteri çatallarken doldurur.

## Hata biçimi

```json
{"error": {"code": "collection_not_found", "message": "...", "request_id": "..."}}
```

`request_id` Langfuse iz kimliğiyle aynıdır; destek talebinde bu referans istenir.
