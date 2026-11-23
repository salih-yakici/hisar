"""studio `GroupReferences` (hisar_core.resource_access; YT3 K6): asistan kayıtlarındaki grup yolları (ANAYASA §9
sözleşme testi; DZ3 A1). Aynı test sahte kapsama (`FakeAssistantGroupRefs`) ve Postgres kapsamına
(`PgAssistantGroupRefs`) karşı koşar. Knowledge adımında bulunan farkın (ortak sahte yalnızca kullanır listesine
bakıyordu) studio karşılığı: gerçek uygulama dört kademeye bakar.

Kullanıcı tarafı — platform grup silme ve grup ekranı şuna dayanır: `count` yol ve alt yollarını dört kademede
(kullanır / görür / düzenler / siler) sayar, kardeş yolu (`ik2`) saymaz; `sole_use` yalnızca kullanır listesi bütünüyle
o ağaçta olanları sayar; `remove` dört kademeden temizler ve değişen kayıt sayısını verir; `granted` gruplardan birini
taşıyan kayıtları ada göre sıralı verir; başka kurumun kaydı görünmez.
"""
from uuid import uuid4

from hisar_core.resource_access import Grants, GroupReferences
from tests.contracts.studio.support import made


def _refs(uow) -> GroupReferences:
    return next(r for r in uow.group_references if r.kind == "assistant")


async def test_counts_removes_and_grants_across_all_tiers(scope):
    root = f"grup-{uuid4().hex[:8]}"
    async with made(scope) as m:
        use = await m.new(name=f"B {root}")
        view = await m.new(name=f"A {root}")
        sibling = await m.new(name=f"C {root}")
        other = await m.new(scope.globex, name=f"D {root}")
        async with scope.scope(scope.acme) as uow:
            await uow.assistants.set_access(use.id, Grants((f"{root}/alt",), (), (), ()))
            await uow.assistants.set_access(view.id, Grants((), (root,), (f"{root}/x",), ()))
            await uow.assistants.set_access(sibling.id, Grants((f"{root}2",), (), (), ()))
        async with scope.scope(scope.globex) as uow:
            await uow.assistants.set_access(other.id, Grants((root,), (), (), ()))
        async with scope.scope(scope.acme) as uow:
            refs = _refs(uow)
            assert await refs.count(root) == 2                                   # kardeş yol ve öteki kurum yok
            assert await refs.sole_use(root) == 1                                # yalnızca kullanır listesi
            granted = await refs.granted((root, f"{root}/alt"))
            assert [g.name for g in granted] == [f"A {root}", f"B {root}"]      # ada göre
            assert {g.kind for g in granted} == {"assistant"}
            assert await refs.remove(root) == 2
            assert await refs.count(root) == 0
            cleaned = await uow.assistants.get(view.id)
            assert (cleaned.allowed_groups, cleaned.view_groups, cleaned.edit_groups) == ((), (), ())
            assert (await uow.assistants.get(sibling.id)).allowed_groups == (f"{root}2",)
        async with scope.scope(scope.globex) as uow:
            assert await _refs(uow).count(root) == 1
