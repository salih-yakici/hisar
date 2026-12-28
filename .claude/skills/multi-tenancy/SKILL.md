---
name: multi-tenancy
description: Kiracı izolasyonu — tenant_session, RLS + FORCE + politika, uygulama süzgeci, ACL ve kaynak kademesi, yeni tablo listesi, çapraz kiracı testi, 404 / 403, vektör aramasında süzgeç. Kiracı verisine dokunan sorgu, tablo, göç ya da uç yazan ve inceleyen ajanlara önyüklenir.
---

# Çok kiracılık

Kiracı sızıntısı bu projenin en ağır hata sınıfıdır. Kural `docs/ANAYASA.md` §7.1–§7.3 ve §7.18'de; gerekçe
`docs/02-veri-modeli.md`. İki savunma hattı vardır ve ikisi de zorunludur: veritabanı (RLS) ve uygulama süzgeci.

## Hat 1 — veritabanı: RLS + FORCE + politika

Her kiracı tablosunda RLS açık, `FORCE` (yoksa tablo sahibi politikayı atlar) ve hem `USING` hem `WITH CHECK` taşıyan
politika. Ayar yoksa `current_setting(..., true)` NULL döner (sıfır satır, hata değil); `NULLIF` havuzda sıfırlanmış
`''` değerini karşılar.

`backend/migrations/versions/0096_wait_phrases.py` (en son RLS'li yeni tablo):

```python
_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
```

```python
    op.execute("ALTER TABLE tenant_wait_phrases ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_wait_phrases FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_wait_phrases_tenant ON tenant_wait_phrases
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
```

Süreçler `hisar_svc_<süreç>` kullanıcısıyla, yalnızca kullandıkları modüllerin `hisar_m_<modül>` rolleriyle bağlanır;
modül rolleri göçün `hisar_app`'e verdiği yetkiyi kopyalar (`backend/scripts/db_roles.py`, §7.2). Göç yetkiyi
`hisar_app`'e yazar.

## Kiracı bağlamı: `hisar_core.db.tenant_session`

Bağlam işlem başında `set_config('app.tenant_id', :t, true)` ile kurulur. `SET LOCAL` bind parametresi almaz;
`set_config(..., true)` onun parametreli eşdeğeridir. `LOCAL` / `true` olmadan değer bağlantıda kalır ve havuzda
sonraki isteğe sızar. Değeri SQL metnine gömmek enjeksiyondur.

`backend/hisar_core/db.py`:

```python
_SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")
```

Oturumu kendin açma: bileşim (portal-api, ops-api) `backend/apps/shared/wiring/transaction.py::PgTenantScope` tek
`tenant_session` içinde modül birimlerini kurar; servis `async with self._scope(actor.tenant_id) as uow:` ile girer.

## Hat 2 — uygulama süzgeci

RLS olsa da her sorgu `tenant_id`'yi açıkça süzer (§7.1): RLS bir göçte unutulabilir, bir rol yanlış yetki alabilir.
Depolar kiracıyı kurucuda alır ve her SQL'e yazar.

`backend/modules/knowledge/adapters/pg_documents.py`:

```python
            text("SELECT count(*) FROM documents WHERE tenant_id = :t AND collection_id = :c AND deleted_at IS NULL"),
```

## Vektör ve tam metin aramasında süzgeç

Vektör araması anlamsal benzerliğe bakar, kiracı sınırını bilmez; süzgeç yoksa başka kiracının belgesi cevaba girer.
Süzgeç `VectorIndex` portunun sözleşmesidir (§8): kiracı, koleksiyon, etkin sürüm, koleksiyon ACL'i ve parça ACL'i,
vektör ve tam metin listelerinin hepsinde aynı.

`backend/modules/knowledge/adapters/pg_vector_index.py`:

```python
_WHERE = """
   WHERE c.tenant_id = :t AND col.tenant_id = :t
     AND c.collection_id = ANY(:cids) AND c.is_active AND col.archived_at IS NULL
     AND (cardinality(col.allowed_groups) = 0
          OR (col.allowed_groups || col.view_groups || col.edit_groups || col.delete_groups) && CAST(:groups AS text[]))
     AND (cardinality(c.acl_groups) = 0 OR c.acl_groups && CAST(:groups AS text[]))
"""
```

Kullanıcı grupları çağrıda **zorunlu**dur, varsayılanı yoktur: `backend/modules/knowledge/domain/search.py::SearchQuery`
(`user_groups: tuple[str, ...]`). Varsayılan `()` verilseydi parametreyi unutan çağrı kısıtlı belgeyi açardı.

## Yetki: izin, kaynak kademesi, 404 / 403

- **Modül izni:** her kurum işlemi koddaki izin kataloğundan bir izne bağlıdır; servis `actor.require(Perm.X)` çağırır
  (`backend/hisar_core/identity.py::Principal.require`). Rol adıyla karar yasak (§7.18).
- **Kaynak bağı (YT3):** grup dizileri, kademe kullanır < görür < düzenler < siler; kaynak bağı ek yetki verir, hiç
  eksiltmez. Kademe kuralı `hisar_core.resource_access.use_groups` (ör. koleksiyon ACL'inin parçalara kopyası
  `backend/modules/knowledge/adapters/pg_collections.py`, aynı işlemde).
- **404 / 403 (§7.3):** başka kiracının ya da görme yetkisi olmayan kaynak **404** (403 varlığı sızdırır); kendi
  kiracısında izni yetersiz işlem **403**. Bulunamayan kayıt `AppError.shared(Shared.NOT_FOUND, …)`:
  `backend/modules/conversations/services/conversations.py::ConversationService.get`.

## Yeni kiracı tablosu kontrol listesi

- [ ] Tablo §2'de bir modüle atandı (`backend/tests/test_modules.py` sahipliği oradan okur); modüller arası FK yok,
      yalnızca `tenants` / `users`'a (§2).
- [ ] `tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE`.
- [ ] `ENABLE` + `FORCE ROW LEVEL SECURITY` + politika (`USING` ve `WITH CHECK`, `NULLIF(current_setting(...))`).
- [ ] Yetki `hisar_app`'e gereken kadar. Yeni tablo `hisar_ro`'ya kapalı doğar; açmak açık `GRANT` ve gerekçe ister.
- [ ] `(tenant_id, …)` ile başlayan indeks.
- [ ] Tablo `backend/tests/fixtures/db.py` `TENANT_TABLES` listesinde (bağlamsız sıfır satır ve kendi-kiracı testleri
      parametreli koşar); RLS'i unutan göçü `backend/tests/db/test_rls.py::test_every_tenant_table_has_forced_rls`
      yakalar.
- [ ] Çapraz kiracı testi; `docs/02-veri-modeli.md` güncel; göç geriye uyumlu, downgrade yazılı (§13 Göç).

## Çapraz kiracı testi

Her kiracı kaynağı için: başka kurumun kullanıcısı listede görmez, kayda dokununca 404 alır; aynı kurumda izni olmayan
üye 403 (`forbidden`) alır. Testler gerçek Postgres'e karşı koşar (testcontainers); SQLite'ta RLS yoktur.

- API düzeyi: `backend/tests/portal_api/api/test_webhooks_api.py::test_member_and_other_tenant_cannot_see`
- DB düzeyi: `backend/tests/db/test_rls.py::test_app_without_context_sees_zero_rows`,
  `backend/tests/db/test_rls.py::test_insert_for_other_tenant_rejected`

## Sık hatalar

| Hata | Sonuç |
|---|---|
| Bağlamı `SET` ile ya da işlem dışında kurmak | Değer havuzda sonraki isteğe sızar |
| `FORCE` unutmak | Sahip rol politikayı atlar; testler yeşil, sızıntı açık |
| Politikada `WITH CHECK` yok | Başka kiracı adına satır yazılabilir |
| RLS'e güvenip `tenant_id` süzgecini yazmamak | Tek nokta arızası (§7.1) |
| `user_groups` için varsayılan değer | Kısıtlı belge herkese açılır |
| Yetkisiz erişimde 403 | Kaynağın varlığını doğrular |
| Vektör ya da tam metin sorgusunda süzgeci unutmak | Benzer içerik kiracılar arası döner |
| İstek gövdesindeki kurum / grup / rol alanına güvenmek | Kurum ve kullanıcı yalnızca kanıttan okunur (§7.17) |
| Aktörün rol adıyla karar | §7.18 ihlali; `backend/tests/test_permissions.py` kırar |
