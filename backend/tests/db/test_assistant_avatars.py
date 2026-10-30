"""Asistan avatarı (göç 0031, ADR-039): hazır ya da yüklenen; görsel RLS'li, asistan silinince gider."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.studio.adapters.pg_assistants import PgAssistantRepository


async def test_avatar_storage(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        await repo.set_avatar(acme["assistant"], "preset:brain-purple")
        assert (await repo.get(acme["assistant"])).avatar == "preset:brain-purple"
        await repo.save_avatar_image(acme["assistant"], b"RIFFxxxxWEBP", "a" * 64)
        await repo.set_avatar(acme["assistant"], "upload")
        assert (await repo.get(acme["assistant"])).avatar == "upload:" + "a" * 12
        assert await repo.avatar_image(acme["assistant"]) == (b"RIFFxxxxWEBP", "a" * 64)
    async with tenant_session(sessions, globex["tenant"]) as s:                    # RLS
        assert await PgAssistantRepository(s, globex["tenant"]).avatar_image(acme["assistant"]) is None
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        await repo.set_avatar(acme["assistant"], None)                              # varsayılana dön: görsel silinir
        assert await repo.avatar_image(acme["assistant"]) is None
        assert (await repo.get(acme["assistant"])).avatar is None
    async with tenant_session(sessions, acme["tenant"]) as s:
        with pytest.raises(IntegrityError):
            await s.execute(text("UPDATE assistants SET avatar = 'javascript:x' WHERE tenant_id = :t"),
                            {"t": acme["tenant"]})
