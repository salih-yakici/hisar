"""marketplace sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının (`PgMarketplaceStore`, göç
0058) anlamıyla aynı — katalog operatörün (testte `publish`), kurulumlar kurum başına (RLS gibi), kitle yalnızca
kurumun kendisi için görünür."""
from tests.contracts.marketplace.fakes.marketplace_limits import FakeMarketplaceLimits as FakeMarketplaceLimits
from tests.contracts.marketplace.fakes.marketplace_store import FakeMarketplaceStore as FakeMarketplaceStore
