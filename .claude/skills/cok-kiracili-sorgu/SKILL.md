---
name: cok-kiracili-sorgu
description: Kiracı izolasyonu gerektiren sorgu, tablo veya endpoint yazarken kullan. Yeni tablo eklerken, SELECT/INSERT yazarken, RLS politikası kurarken zorunlu.
---

# Çok kiracılı sorgu yazımı

Bu projede kiracı sızıntısı en ciddi hata sınıfıdır. İki savunma hattı var ve
ikisi de zorunlu.

## Hat 1 — veritabanı (RLS)

Her kiracı tablosunda:

```sql
ALTER TABLE <tablo> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <tablo> FORCE ROW LEVEL SECURITY;     -- yoksa sahip rol politikayı atlar
CREATE POLICY <tablo>_tenant ON <tablo>
  USING      (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

`true` → ayar yoksa NULL (sıfır satır, hata değil). `NULLIF` → havuzda sıfırlanmış
`''` değeri. Gerekçe: `docs/02-veri-modeli.md`.

Uygulama her işlemin başında (`hisar_core.db.tenant_session` bunu yapar):

```python
await session.execute(text("SELECT set_config('app.tenant_id', :t, true)"),
                      {"t": str(tenant_id)})
```

`SET LOCAL` bind parametresi kabul etmez; `set_config(..., true)` onun parametreli
eşdeğeridir. Değeri f-string ile SQL'e gömmek enjeksiyon açığıdır.

`LOCAL` olmadan değer bağlantıda kalır ve havuzda bir sonraki isteğe sızar.
Bu tek kelime, sessiz bir veri sızıntısı ile doğru davranış arasındaki fark.

## Hat 2 — uygulama

RLS'e güvenme, filtreyi sen de yaz:

```python
stmt = (
    select(Chunk)
    .where(Chunk.tenant_id == ctx.tenant_id)      # RLS olsa da yaz
    .where(Chunk.collection_id.in_(collection_ids))
    .where(Chunk.is_active.is_(True))
)
```

Sebep: RLS bir göçte unutulabilir, bir rol `BYPASSRLS` alabilir, bir sorgu
farklı bağlantıdan gidebilir.

## ACL kontrolü

Koleksiyon ve parça seviyesinde ayrı ayrı:

```python
.where(
    or_(
        Chunk.acl_groups == [],                   # boş = kiracıda herkes
        Chunk.acl_groups.overlap(user_groups),
    )
)
```

`user_groups` çağrıda zorunlu parametre olsun; varsayılanı olmasın.
Varsayılan `[]` yazarsan bir gün biri parametreyi geçmeyi unutur ve
kısıtlı doküman herkese açılır.

## Yeni tablo kontrol listesi

- [ ] `tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE`
- [ ] RLS açık + `FORCE` + politika (`USING` ve `WITH CHECK`)
- [ ] `(tenant_id, ...)` ile başlayan indeks
- [ ] Çapraz kiracı testi

## Test kalıbı

```python
async def test_cross_tenant_denied(client, tenant_a_key, tenant_b_resource):
    r = await client.get(f"/collections/{tenant_b_resource.id}",
                         headers={"Authorization": f"Bearer {tenant_a_key}"})
    assert r.status_code == 404      # 403 değil: varlığı sızdırır
```

Her kiracı kaynağı için bu test yazılır. Testler gerçek Postgres'e karşı koşar;
SQLite'ta RLS yoktur, test yeşil görünür ama hiçbir şey doğrulamaz.

## Sık hatalar

| Hata | Sonuç |
|---|---|
| `SET` yerine `SET LOCAL` kullanmamak | Havuzda sonraki isteğe sızar |
| `FORCE` unutmak | Sahip rol politikayı atlar; testler yeşil, sızıntı açık |
| Politikada `WITH CHECK` yok | Başka kiracı adına satır yazılabilir |
| RLS'e güvenip uygulama filtresi yazmamak | Tek nokta arızası |
| `user_groups` için varsayılan değer vermek | Kısıtlı doküman açılır |
| Yetkisiz erişimde 403 dönmek | Kaynağın varlığını doğrular |
| Vektör aramasında filtreyi unutmak | Benzer içerik kiracılar arası döner |

Son satır özellikle tehlikeli: vektör araması anlamsal benzerliğe bakar, kiracı
sınırını kendiliğinden bilmez. Filtre yoksa başka kiracının sözleşmesi cevapta çıkar.
