"""HTTP sözleşmesi: kurumun model listeleri (docs/03 › Playground modelleri, H18). Düz model sohbeti UX1'de kalktı."""
from apps.portal_api.dependencies import get_model_catalog

from .test_chat_api import _setup


async def test_models_lists_catalog_names_per_role(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/playground/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": "strong", "name": cat.name("strong"), "kind": "chat"},
                        {"role": "medium", "name": cat.name("medium"), "kind": "chat"},
                        {"role": "embedding", "name": cat.name("embedding"), "kind": "embedding"}]
    assert all(m["name"].startswith(f"{cat.prefix}-") for m in r.json())


async def test_available_models_are_catalog_roles_with_real_names(client, idp, world):
    """H18: asistanda ve playground'da seçilebilenler katalogdan; ekranda modelin gerçek adı (hisar-…)."""
    await _setup(client, idp, world)
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": role, "name": cat.name(role), "context": cat.model(role).context}
                        for role in ("strong", "medium")]
    assert all(m["name"].startswith("hisar-") for m in r.json())
