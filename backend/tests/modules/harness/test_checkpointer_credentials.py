"""SG F1.6 / F2 P3: checkpoint havuzu kasanın geçici veritabanı kullanıcısıyla bağlanır (adres kullanıcısız). Yeniden
başlatma tatbikatı bu eksikliği yakaladı: kurtarılan koşu parolasız bağlanıp düşüyordu."""
import uuid

from modules.harness.adapters.checkpointer import TenantCheckpointers


class Creds:
    recycle_s = 300

    def __init__(self):
        self.user = ("v-1", "p-1")

    def current(self):
        return self.user


async def test_each_new_connection_takes_the_current_vault_user():
    creds = Creds()
    cps = TenantCheckpointers("postgresql://postgres:5432/hisar", 2, creds)
    pool = await cps._pool(uuid.uuid4())
    try:
        assert callable(pool.kwargs) and pool.max_lifetime == 300.0
        assert (await pool._resolve_kwargs())["user"] == "v-1"
        creds.user = ("v-2", "p-2")                                  # kasa kullanıcıyı yeniledi
        kwargs = await pool._resolve_kwargs()
        assert (kwargs["user"], kwargs["password"], kwargs["autocommit"]) == ("v-2", "p-2", True)
    finally:
        await cps.close()


async def test_static_url_keeps_plain_kwargs():
    cps = TenantCheckpointers("postgresql://u:p@postgres:5432/hisar", 2)
    pool = await cps._pool(uuid.uuid4())
    try:
        assert isinstance(pool.kwargs, dict) and "user" not in pool.kwargs
    finally:
        await cps.close()
