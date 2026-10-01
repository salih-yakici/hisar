---
name: yeni-endpoint
description: portal-api, rag-service veya agent-service'e yeni API uç noktası eklerken kullan.
---

# Yeni endpoint ekleme

## Sıra

1. `docs/03-api-sozlesmesi.md` dosyasına sözleşmeyi yaz (önce sözleşme, sonra kod)
2. Pydantic istek/yanıt şemaları
3. Servis katmanında iş mantığı
4. Router'da ince endpoint
5. Testler
6. Gerekiyorsa frontend tipi

## Endpoint iskeleti

```python
@router.post("/collections", response_model=CollectionOut, status_code=201)
async def create_collection(
    body: CollectionCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    session: AsyncSession = Depends(tenant_session),
) -> CollectionOut:
    return await collection_service.create(session, ctx, body)
```

Endpoint fonksiyonu üç satırı geçmemeli: doğrula, servise devret, döndür.
İş mantığı servis katmanında.

## Yetki

```python
ctx = Depends(get_tenant_context)          # kiracı + kullanıcı + gruplar
require_role(ctx, "admin")                 # gerekiyorsa
```

Yetkisiz erişimde kaynağın varlığını sızdırma: başka kiracının kaynağı için 404.
Kendi kiracısında yetki yetersizse 403.

## Hata

```python
raise AppError(code="collection_not_found", status=404)
```

Yeni hata kodu eklerken frontend eşlemesini de güncelle; ham kod kullanıcıya
gösterilmez.

## Uzun işler

3 saniyeden uzun sürebilecek hiçbir şey senkron olmaz:

```python
job_id = await queue.enqueue("ingest_document", document_id=doc.id)
return {"document_id": doc.id, "job_id": job_id, "status": "pending"}
```

## Test

```python
async def test_create_collection(client, tenant_a_key): ...
async def test_create_requires_admin(client, tenant_a_member_key): ...
async def test_invalid_payload(client, tenant_a_key): ...
async def test_cross_tenant_denied(client, tenant_a_key, tenant_b_collection): ...
```

Dördü de zorunlu. Sonuncusu olmadan PR kabul edilmez.

## Kontrol listesi

- [ ] Sözleşme dokümanda
- [ ] Kiracı filtresi var
- [ ] Yetki kontrolü var
- [ ] Hata kodu tanımlı ve eşlenmiş
- [ ] Uzun işse kuyrukta
- [ ] Dört test yazılmış
- [ ] Dış çağrıda zaman aşımı var
