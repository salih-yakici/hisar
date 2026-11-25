"""platform sözleşmesi: kurum işlemindeki kayıtlar — `Members`, `TenantAccount`, `Idempotency` (ANAYASA §9 sözleşme
testi; DZ3 A1). Aynı testler sahte kapsama (`FakeUsers`, `FakeTenants`, `FakeIdempotency`; portal testlerinin
dünyası) ve Postgres kapsamına (`PgUserRepository`, `PgTenantRepository`, `PgIdempotency`) karşı koşar.

Kullanıcı tarafı — modüllerin dayandığı davranış:
- Members (conversations, harness, studio): kişi yalnızca kendi kurumunda bulunur (başka kurumun kişisi None);
  liste kurumun üyeleri (yönetici bildirimi, işlemi yapan kişi).
- TenantAccount (connections, conversations, harness): kurum kaydı kendi kimliği ve kısa adıyla, LiteLLM takımı ve
  saat dilimi aynı işlemde okunur; yazımlar işlemle birlikte geri alınır.
- Idempotency (connections, knowledge; `Idempotency-Key`, §5): yeni anahtar ayrılır (None), aynı gövdeyle süren
  istek `idempotency_in_progress` (409), tamamlanmışsa saklı yanıt, farklı gövde `idempotency_key_reused` (422);
  bırakma yalnızca tamamlanmamışı siler; anahtar kurum başına; süresi dolan anahtar yokmuş gibi ayrılır ve
  `purge_expired` siler.
"""
from uuid import uuid4

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.platform.contract import Idempotency, Members, TenantAccount, TenantStatus


class _RollbackError(Exception):
    pass


async def test_members_are_tenant_scoped(scope):
    async with scope.scope(scope.acme) as uow:
        members: Members = uow.users
        owner = await members.get_by_subject(scope.subject())
        assert owner is not None and owner.tenant_id == scope.acme and owner.email == scope.email()
        assert await members.get_by_subject(scope.subject(scope.globex)) is None   # başka kurumun kişisi
        assert await members.get_by_subject(f"yok-{uuid4()}") is None
        assert scope.subject() in {u.subject for u in await members.list()}
        assert all(u.tenant_id == scope.acme for u in await members.list())


async def test_tenant_account_reads_own_record_and_writes_roll_back(scope):
    async with scope.scope(scope.acme) as uow:
        account: TenantAccount = uow.tenants
        tenant = await account.get()
        assert tenant is not None and (tenant.id, tenant.slug) == (scope.acme, scope.slug())
        assert isinstance(tenant.status, TenantStatus)
        team, zone = await account.litellm_team(), await account.timezone()
        assert team is None or isinstance(team, str)
    with pytest.raises(_RollbackError):
        async with scope.scope(scope.acme) as uow:
            await uow.tenants.set_timezone("Asia/Tokyo")                      # platform içi yazım
            assert await uow.tenants.timezone() == "Asia/Tokyo"              # aynı işlemde görünür
            raise _RollbackError
    async with scope.scope(scope.acme) as uow:
        assert await uow.tenants.timezone() == zone                          # işlemle geri alındı
    async with scope.scope(scope.globex) as uow:
        assert (await uow.tenants.get()).slug == scope.slug(scope.globex)


async def test_idempotency_reserve_complete_release(scope):
    key, scope_name = f"k-{uuid4()}", "contract.test"
    async with scope.scope(scope.acme) as uow:
        idem: Idempotency = uow.idempotency
        assert await idem.reserve(scope_name, key, "h1") is None
        with pytest.raises(AppError) as e:
            await idem.reserve(scope_name, key, "h1")
        assert (e.value.code, e.value.status) == ("idempotency_in_progress", 409)
        with pytest.raises(AppError) as e:
            await idem.reserve(scope_name, key, "h2")
        assert (e.value.code, e.value.status) == ("idempotency_key_reused", 422)
        await idem.complete(scope_name, key, {"id": "x1", "n": 2})
        assert await idem.reserve(scope_name, key, "h1") == {"id": "x1", "n": 2}
        await idem.release(scope_name, key)                                  # tamamlanmışı silmez
        assert await idem.reserve(scope_name, key, "h1") == {"id": "x1", "n": 2}
        other = f"k-{uuid4()}"
        assert await idem.reserve(scope_name, other, "h1") is None
        await idem.release(scope_name, other)                                # yarım kalan silinir
        assert await idem.reserve(scope_name, other, "h9") is None
    async with scope.scope(scope.globex) as uow:
        assert await uow.idempotency.reserve(scope_name, key, "h2") is None  # anahtar kurum başına


async def _expire(scope, key: str) -> None:
    if scope.fake:
        scope.world.idempotency_expired.add((scope.acme, "contract.test", key))
        return
    async with tenant_session(scope.sessions, scope.acme) as s:
        await s.execute(text("""UPDATE idempotency_keys SET created_at = now() - interval '25 hours'
                                WHERE tenant_id = :t AND key = :k"""), {"t": scope.acme, "k": key})


async def test_idempotency_expiry(scope):
    done, purged = f"k-{uuid4()}", f"k-{uuid4()}"
    async with scope.scope(scope.acme) as uow:
        for key in (done, purged):
            await uow.idempotency.reserve("contract.test", key, "h1")
            await uow.idempotency.complete("contract.test", key, {"ok": True})
    for key in (done, purged):
        await _expire(scope, key)
    async with scope.scope(scope.acme) as uow:
        assert await uow.idempotency.reserve("contract.test", done, "h2") is None     # süresi dolan: yeni
        assert await uow.idempotency.purge_expired() >= 1
        assert await uow.idempotency.reserve("contract.test", purged, "h2") is None
