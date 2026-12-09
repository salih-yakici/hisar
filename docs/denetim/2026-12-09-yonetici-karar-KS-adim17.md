# Yönetici kararı — KS adım 17: test önkoşulları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

1. **test-engineer önkoşulu (ayrı commit, adım 17'den önce):** `tests/contracts/conftest.py` `pg_scope`'a
   `guard=PgGuardTables`; `tests/contracts/world.py` `_FakeUoW`'a guard tabloları (`guard_profiles`, `guard_floor`;
   dünyada tutulan `GuardStore` ile `FakeProfiles` / `FakeFloor`). Portal bağlaması saklama maskesini artık guard
   tablolarından okuduğu için.
2. **Sahte saklama maskesi** (`FakeStorageMasker`) adım 17'de guard tablolarını okuyacak biçime geçer (önkoşul 2
   kapanınca); `test_storage_masker` kural yazımı iki tarafta da guard profiline yazar. Adım 21'e bırakılmaz (iki taraf
   aynı kaynağı sınasın).
3. **Kabul:** `GuardStorageMasker.for_tenant(uow)` çağıranın işleminde okur; `StorageMasker.masker(tenant_id)` aynı
   kuralı paylaşır (`masker_for`); `modules/platform/ports/core.py` yalnızca belge dizesi.
