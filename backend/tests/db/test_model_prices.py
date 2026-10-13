"""Liste fiyatı geçmişi (göç 0019, ADR-030 eki): yalnızca hisar_ops okur ve ekler; geçmiş değiştirilemez,
uygulama rolü erişemez; güncel fiyat modelin son satırı."""
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.contract import PriceChange


def _change(model, price_in, reason="liste güncellemesi"):
    return PriceChange(model, price_in, price_in * 3, "TRY", "ops:test@hisar.test", reason, datetime.now(UTC))


async def test_ops_appends_history_and_latest_wins(ops_engine):
    log = PgModelPriceLog(ops_engine)
    await log.add(_change("hisar-deneme", 40))
    await log.add(_change("hisar-deneme", 55.5))
    await log.add(_change("hisar-diger", 2))
    latest = await log.latest()
    assert latest["hisar-deneme"].price_in == 55.5 and latest["hisar-deneme"].price_out == 166.5
    assert latest["hisar-diger"].changed_by == "ops:test@hisar.test"
    assert [c.price_in for c in await log.history("hisar-deneme", 10)] == [55.5, 40]
    with pytest.raises(DBAPIError):                                                      # CHECK: negatif
        await log.add(_change("hisar-deneme", -1))


@pytest.mark.parametrize("sql", ["UPDATE model_prices SET price_in = 0", "DELETE FROM model_prices"])
async def test_history_cannot_be_rewritten_by_ops(ops_engine, sql):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ops_engine.begin() as conn:
            await conn.execute(text(sql))


async def test_app_role_has_no_access(app_engine):
    for sql in ("SELECT count(*) FROM model_prices",
                "INSERT INTO model_prices (model, price_in, price_out, currency, changed_by, reason) "
                "VALUES ('hisar-x', 0, 0, 'TRY', 'saldiri', 'bedava')"):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with app_engine.begin() as conn:
                await conn.execute(text(sql))
