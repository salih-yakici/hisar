# H20 ön adımı — Checkpointer: resmî `langgraph-checkpoint-postgres`, kiracı ayrımı üstünde (plan)

**Durum: tamamlandı (2026-10-13, ADR-064; commit fb8cde9). Plan onayı (TL, 2026-10-13: "ölçümü h20 ile yap devam et").** Karar (TL): "resmî paketi alıp kiracı ayrımını onun üstüne kurmak".
H20'nin ön koşulu; H18'den önce ayrı adım. ADR-044'ün checkpointer kısmını geçersiz kılar (yeni ADR-064).

## 1. Bugün
- Kendi saver'ımız `agent_service/adapters/checkpoint_db.py` (`PgCheckpointSaver`, göç 0035, ADR-044):
  `BaseCheckpointSaver`'ı kiracı + RLS ile uygular; tablolar `agent_checkpoints`, `agent_checkpoint_blobs`,
  `agent_checkpoint_writes`. Bugün yalnızca onayda duran koşu için kullanılıyor.
- Neden kendi yazılmıştı (ADR-044): resmî paket psycopg istiyordu (o zaman asyncpg'deydik) ve RLS'siz tablolar
  açıyordu. Birinci sebep H17'de kalktı (psycopg 3); ikincisini aşağıdaki gibi çözüyoruz.
- Saklama: runs-worker, karar verilmemiş checkpoint'leri 24 saat sonra siliyor (`workflows/harness/retention.py`).

## 2. Paket
| Paket | Sürüm | Lisans | Boyut | Not |
|---|---|---|---|---|
| `langgraph-checkpoint-postgres` | 3.1.2 (2026-08-07) | MIT | 52 KB | `langgraph-checkpoint` 4.2.0 ile uyumlu (çekirdek yükselmez). 3.1.3 dün çıktı; oturmuş sürüm seçildi |
| `psycopg-pool` (bağımlılığı) | 3.3.3 (2026-09-22) | LGPL-3.0 (psycopg ile aynı) | 40 KB | bağlantı havuzu |

`orjson` zaten kurulu. §8 tablosuna eklenir; `deepagents` gibi sürüm sabit.

## 3. Tasarım
- **Şema bizim göçümüzle (kural: göçsüz şema yok).** Paketin `setup()`'ı çağrılmaz. Göç 0051 paketin 3.1.2'deki
  tablolarını aynen kurar (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`; indeksler,
  `task_path`) ve `checkpoint_migrations`'a paketin son sürüm numarasını yazar: paket tabloları hazır görür.
  Paket yükseltmesinde yeni şema adımı yine bizim göçümüzle gelir; bir test göçün paketin `MIGRATIONS` listesiyle
  aynı olduğunu denetler (paket değişirse kırılır).
- **Kiracı ayrımı (paketin sorgularına dokunmadan):**
  - Üç tabloya `tenant_id uuid NOT NULL DEFAULT current_setting('app.tenant_id')::uuid`; paket sütunu bilmez,
    eklediği her satır bağlantının kiracısını alır.
  - RLS + FORCE, politika `tenant_id = current_setting('app.tenant_id')` (bütün tablolarımızla aynı); `hisar_ro`
    kapalı. Paketin SELECT / DELETE'i yalnızca kendi kiracısının satırlarını görür. Başka kiracı aynı
    `thread_id`'yi kullanırsa kendi satırlarını açar (checkpoint kimliği farklı): ötekini görmez, üzerine yazmaz,
    silemez (testle doğrulandı; ilk taslakta "RLS hatası" yazıyordu, yanlıştı).
  - Bağlantı: harness'e küçük bir `psycopg_pool.AsyncConnectionPool` (`hisar_app` rolü, `autocommit`, `dict_row`;
    paketin istediği). Koşu başına havuzdan bağlantı → `set_config('app.tenant_id', kiracı, false)` → saver; havuza
    dönerken sıfırlanır (`reset` geri çağrısı). Kiracı bağlamı olmayan bağlantı hiçbir satır göremez.
- **Uygulama:** `PgCheckpointSaver` silinir; bağlama dosyası kiracı başına `AsyncPostgresSaver` verir
  (`checkpoints=lambda tenant: …`). Koşucu ve onay akışı değişmez (aynı `BaseCheckpointSaver` arayüzü).
- **Eski tablolar (§7.9 ekle → dağıt → kaldır):** `agent_checkpoint*` bu adımda okunmaz / yazılmaz; sonraki göçte
  silinir. Geçişte açıkta kalan onaylar: onay süresi 15 dk (`mcp_action_ttl_s`); dağıtım sırasında bekleyen onay
  "süresi doldu" olur, kullanıcı yeniden ister. Veri taşınmaz.
- **Saklama:** runs-worker işi yeni tablolarda aynı kuralla (karar verilmemiş checkpoint 24 saat); silme paketin
  `adelete_thread`'iyle (thread bazında).

## 4. Test
- Paketin kendi davranışı: koşucunun onay akışı (dur → onayla → devam; reddet) gerçek Postgres'te, yeni saver'la.
- Kiracı ayrımı (DB): A kiracısının checkpoint'i B'nin bağlantısından okunamaz, silinemez; aynı `thread_id`'ye B
  yazamaz; kiracı bağlamsız bağlantı hiçbir satır görmez; `hisar_ro` erişemez.
- Göç ↔ paket şeması denetimi (yukarıda). Saklama işi yeni tablolarda.
- Mevcut takım (onay, alt asistan onayı, `/v1/runs` onayı) değişmeden geçer. E2E: `mcp`, `delegate-write`,
  `embed-write`, `runs`.

## 5. Belgeler
ADR-064 (ADR-044'ün checkpointer kısmı geçersiz), ANAYASA §8 tablosu, docs/02 (göç 0051), docs/08 (havuz),
§15'e geçiş kaydı (eski tablolar → sonraki göç).
