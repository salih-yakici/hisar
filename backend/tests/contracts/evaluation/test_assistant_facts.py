"""evaluation `AssistantFacts`: değerlendirmenin asistandan bildiği (ANAYASA §9 sözleşme testi; DZ3 A1). Uygulama
studio'da (`AssistantFactsAdapter`, çağıranın işleminde studio deposuyla); aynı test sahte depoya (`FakeAssistants`,
portal testlerinin dünyası) ve Postgres deposuna (`PgTenantScope` → `PgAssistantRepository`, RLS) karşı koşar.

Kullanıcı tarafı — `EvaluationService` ve `EvalRunner` şuna dayanır:
- `get` bağlı koleksiyonları, kayıtlı taslağın parmak izini (koşunun hangi taslakla koştuğu, yayın kuralları), test
  ve üretim ortamının sürümünü ve kademe gruplarını verir; olmayan ya da başka kurumun asistanı `None` (servis
  `not_found` 404 der);
- `version_fingerprint` o yayın sürümünün parmak izini verir (ortam sürümüyle koşu o sürümle karşılaştırılır);
  olmayan sürüm ya da başka kurumun asistanı `None`;
- `draft` kayıtlı taslağın tanımını ve koleksiyonlarını verir (yan yana koşunun taban kopyası, IAK);
- `version_definition` o sürümün tanımını ve koleksiyonlarını verir; olmayan sürüm, başka asistan ya da başka kurum `None`.
"""
from __future__ import annotations

from uuid import uuid4

from hisar_core.resource_access import Grants
from modules.evaluation.contract import AssistantFacts, EvalAssistant
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from modules.studio.contract import Definition, fingerprint
from tests.contracts.studio.support import DEF, made


async def test_get_and_version_fingerprint(scope):
    side = scope
    v2 = Definition("strong", "İkinci sürüm", ())
    async with made(side) as m:
        a, plain = await m.new(publish=True), await m.new()
        async with side.scope(side.acme) as uow:
            await uow.assistants.set_collections(a.id, (side.collection,))
            await uow.assistants.set_access(a.id, Grants(allowed=("ik",), edit=("ik/yonetim",)))
            await uow.assistants.add_version(a.id, v2, (side.collection,), {}, fingerprint(v2, (side.collection,)),
                                             "v2", "kc-acme", target="test")
        async with side.scope(side.acme) as uow:
            facts: AssistantFacts = AssistantFactsAdapter(uow.assistants)
            assert await facts.get(a.id) == EvalAssistant(a.id, (side.collection,), fingerprint(DEF, (side.collection,)),
                                                          2, 1, Grants(allowed=("ik",), edit=("ik/yonetim",)))
            assert await facts.get(plain.id) == EvalAssistant(plain.id, (), fingerprint(DEF, ()), None, None)
            assert await facts.version_fingerprint(a.id, 1) == fingerprint(DEF, ())
            assert await facts.version_fingerprint(a.id, 2) == fingerprint(v2, (side.collection,))
            assert await facts.version_fingerprint(a.id, 9) is None
            assert await facts.version_fingerprint(plain.id, 1) is None
            assert await facts.get(uuid4()) is None
            assert await facts.draft(a.id) == (DEF, [side.collection])                   # sürüm değil, taslak
            assert await facts.draft(uuid4()) is None
            assert await facts.version_definition(a.id, 1) == (DEF, [])
            assert await facts.version_definition(a.id, 2) == (v2, [side.collection])
            assert await facts.version_definition(a.id, 9) is None
            assert await facts.version_definition(plain.id, 1) is None                 # aynı kurumun başka asistanı
        async with side.scope(side.globex) as uow:                         # başka kurum
            facts = AssistantFactsAdapter(uow.assistants)
            assert await facts.get(a.id) is None
            assert await facts.draft(a.id) is None
            assert await facts.version_definition(a.id, 1) is None
            assert await facts.version_fingerprint(a.id, 1) is None
