"""ARC, G-T6 (Postgres): uç düzenleme ile araç açma aynı bağlantı kilidini alır — hangi sırayla bitse de anlamı değişmiş uç
açık kalmaz; aynı anda silinen ad yeniden verilmez."""
import asyncio
from contextlib import asynccontextmanager

import pytest

from hisar_core.errors import AppError
from modules.connections.domain.api_tools import manual_operation
from modules.connections.services.api_operations_service import ApiOperationsService
from modules.connections.services.mcp_service import McpService
from tests.contracts.connections.fakes import FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import made

DESC = "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası."
WRITE = {"method": "post", "path": "/talepler", "name": "talep_ac", "description": DESC}


@pytest.fixture
def side(scope):
    if scope.fake:
        pytest.skip("satır kilidi yalnızca Postgres'te")
    return scope


def holding(side, held: asyncio.Event, release: asyncio.Event):
    """Kapsam: işlemi, `release` gelene kadar bitirmeden (kilit açık) bekletir."""
    @asynccontextmanager
    async def scope(tenant):
        async with side.scope(tenant) as uow:
            yield uow
            held.set()
            await release.wait()
    return scope


async def _connection(side, m):
    c = await m.new(kind="api")
    async with side.scope(side.acme) as uow:
        await uow.api_connections.create(c.id, "none", None, None, "manual", None, None, [manual_operation(WRITE)])
    return c


async def _final(side, c):
    async with side.scope(side.acme) as uow:
        now = await uow.mcp.get(c.id)
        return now.write_tools, [(o.name, o.path) for o in await uow.api_connections.operations(c.id)]


async def _blocked(task: asyncio.Task) -> bool:
    done, _ = await asyncio.wait({task}, timeout=0.5)
    return not done


async def test_edit_first_then_opening_is_refused(side):
    owner, held, release = side.actor(), asyncio.Event(), asyncio.Event()
    async with made(side) as m:
        c = await _connection(side, m)
        edit = asyncio.create_task(ApiOperationsService(holding(side, held, release)).update(
            owner, c.id, "talep_ac", {**WRITE, "path": "/sil"}))
        await held.wait()
        opening = asyncio.create_task(McpService(side.scope, FakeMcpGateway(), FakeResolver(), {}).set_tools(
            owner, c.id, [], ["talep_ac"]))
        assert await _blocked(opening)
        release.set()
        await edit
        with pytest.raises(AppError) as e:
            await opening
        assert (e.value.code, e.value.status) == ("change_request_stale", 409)
        assert await _final(side, c) == ((), [("talep_ac_2", "/sil")])


async def test_opening_first_then_edit_closes_it(side):
    owner = side.actor()
    async with made(side) as m:
        c = await _connection(side, m)
        async with side.scope(side.acme) as uow:                         # açma işleminin kilidi ve yazımı
            await uow.mcp.lock(c.id)
            await uow.mcp.set_tools(c.id, (), ("talep_ac",))
            edit = asyncio.create_task(ApiOperationsService(side.scope).update(
                owner, c.id, "talep_ac", {**WRITE, "path": "/sil"}))
            assert await _blocked(edit)
        await edit
        assert await _final(side, c) == ((), [("talep_ac_2", "/sil")])


async def test_name_deleted_meanwhile_is_not_reissued(side):
    owner, held, release = side.actor(), asyncio.Event(), asyncio.Event()
    async with made(side) as m:
        c = await _connection(side, m)
        delete = asyncio.create_task(ApiOperationsService(holding(side, held, release)).delete(owner, c.id, "talep_ac"))
        await held.wait()
        add = asyncio.create_task(ApiOperationsService(side.scope).add(owner, c.id, WRITE))
        assert await _blocked(add)
        release.set()
        await delete
        assert (await add).operation.name == "talep_ac_2"
