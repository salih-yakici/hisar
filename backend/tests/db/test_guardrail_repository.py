"""PgGuardrailRepository: kiracı başına tek satır, yeniden kaydetme üzerine yazar, RLS süzülü."""
from hisar_core.db import tenant_session
from modules.guard.contract import CustomRule, EntityRule
from modules.platform.adapters.pg_guardrails import PgGuardrailRepository
from modules.platform.contract import GuardrailSettings


async def test_save_upserts_and_reads_back_only_own_row(app_sessions, tenants):
    t = tenants["acme"]["tenant"]
    first = GuardrailSettings(enabled=True, entities={"tckn": EntityRule(True, "BLOCK")},
                              custom=(CustomRule("pattern", "Kod", "AB-##", "MASK"),))
    async with tenant_session(app_sessions, t) as s:
        repo = PgGuardrailRepository(s, t)
        applied = await repo.save(first, 1, None)
        assert (await repo.get()) == (first, applied)
        second = GuardrailSettings(enabled=False)
        await repo.save(second, 1, None)
        assert (await repo.get())[0] == second
    other = tenants["globex"]["tenant"]
    async with tenant_session(app_sessions, other) as s:
        got = await PgGuardrailRepository(s, other).get()
        assert got is not None and got[0].custom[0].value == "globex gizli proje"   # kendi tohumu, acme'ninki değil
