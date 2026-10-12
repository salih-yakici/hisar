---
name: yeni-endpoint
description: Bir modüle yeni API uç noktası eklerken kullan (portal-api, rag-service, agent-service, api-bridge).
---

# Yeni endpoint ekleme

Bağlayıcı kurallar `docs/ANAYASA.md`'de (§3 sınırlar, §4 katmanlar, §13 bitti tanımı). Bu skill yalnızca sırayı ve
kalıbı gösterir.

## Sıra

0. Kod yazmadan önce: plan → TL onayı → denetmen UYGUN, kayıt `docs/denetim/` (§10). Kayıt yoksa başlama.
1. Ucun **hangi modüle** ait olduğunu belirle (§2). Başka modülün verisi gerekiyorsa onun `contract`'ı (B1–B3).
2. Sözleşmeyi `docs/03-api-sozlesmesi.md`'ye yaz (önce sözleşme, sonra kod).
3. Pydantic istek/yanıt şemaları (`api/schemas.py`).
4. Servis katmanında senaryo (yetki denetimi dahil); port'lar üzerinden.
5. İnce router.
6. Bağlama (`dependencies.py`).
7. Testler (dört zorunlu).
8. Ön yüz: `npm run gen:api` ve hata kodu eşlemesi (`frontend/src/lib/errors.ts`).

## Router (ince)

```python
@router.post("/tenants/me/webhooks", response_model=WebhookCreatedOut, status_code=201)
async def create(body: WebhookIn, principal: Principal = Depends(current_principal),
                 svc: WebhooksService = Depends(get_webhooks_service)):
    webhook, secret = await svc.create(principal, body.url, list(body.events))
    return WebhookCreatedOut(**_out(webhook).model_dump(), secret=secret)
```

Router girdiyi alır, servise devreder, döner. Oturum, SQL ve iş kararı router'da olmaz.

## Servis

```python
async def create(self, actor: Principal, url: str, events: list[str]) -> tuple[Webhook, str]:
    actor.require_role(Role.OWNER, Role.ADMIN)             # yetki serviste
    async with self._scope(actor.tenant_id) as uow:        # modülün UoW'si, kiracı bağlamı
        ...
        await uow.audit.append("webhook.created", ...)     # denetim kaydı
```

- Başka kiracının kaynağı → **404** (varlığı sızdırma); kendi kiracısında yetki yetersiz → 403.
- Dış sistemde kaynak yaratıyor ya da tekrarı zararlıysa (çift kayıt, harcama, bildirim) `Idempotency-Key` (§5).
- 3 saniyeden uzun sürebilecek iş kuyruğa; uç iş kaydı ve `job_id` döner.
- Başka modülü ilgilendiren durum değişikliği olay olarak (outbox, B4).

## Hata

```python
raise AppError("webhook_limit_reached", 409, "Webhook adresi sınırı doldu")
```

Yeni hata kodu ön yüz eşlemesine eklenir; ham kod kullanıcıya gösterilmez.

## Test (dördü zorunlu)

```python
async def test_create_validates_and_returns_secret_once(client, idp, world): ...   # mutlu yol + geçersiz girdi
async def test_member_and_other_tenant_cannot_see(client, idp, world): ...         # yetkisiz + çapraz kiracı
```

Çapraz kiracı testi olmadan "bitti" denmez.

## Kontrol listesi

- [ ] Doğru modülde; başka modülün tablosuna erişim yok
- [ ] Sözleşme `docs/03`'te
- [ ] Kiracı süzgeci + yetki serviste
- [ ] Hata kodu tanımlı ve ön yüzde eşlenmiş
- [ ] Uzun işse kuyrukta; dış kaynak yaratıyor ya da tekrarı zararlıysa idempotent
- [ ] Dört test
- [ ] Dış çağrıda zaman aşımı
