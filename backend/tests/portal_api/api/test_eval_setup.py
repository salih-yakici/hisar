"""Şablon değerlendirmesi kurulumu (H19 adım 3): portalın kendi servisleriyle koleksiyon + derlem + yayınlanmış asistan
+ anahtar; tekrar çalıştırılırsa var olanı kullanır, anahtar bir kez gösterilir; `remove` hepsini siler."""
from dataclasses import replace

from apps.portal_api.adapters.studio_collection_usage import StudioCollectionUsage
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import assistant_roles, get_model_catalog
from apps.portal_api.views import eval_setup_service
from apps.portal_api.views.eval_setup_service import EvalSetupService
from hisar_core.identity import Actor, Principal, Role
from modules.knowledge.contract import DocumentStatus
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.platform.services.api_keys import ApiKeysService
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.services.archive import AssistantArchive
from modules.studio.services.definitions import AssistantDefinitionsService
from modules.studio.services.publishing import AssistantPublishingService

from .test_assistants_api import _setup

CORPUS = [("izin.md", "# İzin\n\n## Madde 1\n\nYıllık izin on dört gündür.\n".encode()),
          ("mesai.md", "# Mesai\n\n## Madde 2\n\nFazla mesai yüzde elli zamlıdır.\n".encode())]


class _Indexed(DocumentsService):
    """İndeksleme işçisi yerine: liste sorulunca dokümanlar hazır olur."""

    def __init__(self, world, *args) -> None:
        super().__init__(world, *args)
        self._w = world

    async def list(self, actor, collection_id):
        for i, d in list(self._w.documents.items()):
            self._w.documents[i] = replace(d, status=DocumentStatus.READY)
        return await super().list(actor, collection_id)


def _service(world, store, queue, limiter, gateway) -> EvalSetupService:
    s = get_portal_settings()
    skills = load_skills(s.catalog_dir / "skills")
    return EvalSetupService(CollectionsService(world), _Indexed(world, store, queue, limiter),
                            AssistantDefinitionsService(world, load_catalog(s.catalog_dir, 25), skills,
                                                        assistant_models=assistant_roles(get_model_catalog())),
                            AssistantPublishingService(world, skills), ApiKeysService(world, gateway, limiter),
                            AssistantArchive(world), CollectionArchive(world, store, StudioCollectionUsage(world)))


async def test_setup_is_idempotent_shows_key_once_and_removes(client, idp, world, store, queue, limiter, gateway,
                                                             monkeypatch):
    monkeypatch.setattr(eval_setup_service, "POLL_S", 0)
    t = await _setup(client, idp, world)
    actor = Principal(t.id, Actor.USER, "operator:test", Role.OWNER, ())
    svc = _service(world, store, queue, limiter, gateway)

    first = await svc.setup(actor, "hr-policy", CORPUS)
    assert (first.assistant, first.documents, first.failed) == ("eval-hr-policy", 2, 0) and first.key
    again = await svc.setup(actor, "hr-policy", CORPUS)
    assert again.assistant == first.assistant and again.key is None                # anahtar yeniden gösterilmez
    assert len([d for d in world.documents.values() if d.tenant_id == t.id]) == 2  # aynı içerik yeni sürüm açmaz
    renewed = await svc.setup(actor, "hr-policy", CORPUS, new_key=True)
    assert renewed.key and renewed.key != first.key

    assert await svc.remove(actor, "hr-policy") == 3                              # anahtar, asistan, koleksiyon
    assert await svc.remove(actor, "hr-policy") == 0
