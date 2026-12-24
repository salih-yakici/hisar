"""HTTP sözleşmesi: asistan vitrini, tam görünüm ve genel asistanda `image_input` (GR adım 7). Alan, kanalların
çalıştırdığı yayın sürümünün model rolünün (genel asistanda `strong`) görme yeteneğinden türetilir (inference
`available_models` `vision`); taslaktaki model değişikliği yayına kadar alanı değiştirmez, yayınsız asistanda null.
Kurum anahtarı (`image_input_allowed`) bu alana girmez, kısıtlardan ayrı okunur (plan GR › studio)."""
import copy
import tomllib

from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.config import INFRA_DIR
from modules.inference.contract import ModelCatalog
from modules.inference.domain.catalog import parse
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistant_levels_api import _as, _definition, _leveled
from .test_assistants_api import _create, _setup

GENERAL = "/tenants/me/general-assistant"
VISION = {"max_images": 4, "max_side": 2048, "image_tokens": 4098}


def _catalog(*, vision: bool) -> ModelCatalog:
    """Ollama kataloğu: `strong` rolünün modeli `vision` ile ya da onsuz; `medium` ayrı, görmesiz model (tablosuz)."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    ollama = raw["ollama"]
    strong = ollama["roles"]["strong"]
    ollama["models"]["metin-14b"] = copy.deepcopy(ollama["models"][strong])
    ollama["models"]["metin-14b"].pop("vision", None)
    ollama["roles"]["medium"] = "metin-14b"
    if vision:
        ollama["models"][strong]["vision"] = dict(VISION)
    else:
        ollama["models"][strong].pop("vision", None)
    return parse(raw, "ollama")


def _use(client, cat: ModelCatalog) -> None:
    client._transport.app.dependency_overrides[get_model_catalog] = lambda: cat  # type: ignore[attr-defined]


async def test_showcase_and_full_view_follow_published_model_vision(client, idp, world):
    """Görme modeli → true (vitrin ve tam görünüm); taslakta görmesiz modele geçmek yayına kadar değiştirmez,
    yayından sonra false."""
    t = await _setup(client, idp, world)
    _use(client, _catalog(vision=True))
    a = await _leveled(client)
    assert (a["definition"]["model"], a["image_input"]) == ("strong", True)          # tam görünüm (düzenler)
    await _as(client, idp, world, t, "u-finans", ("finans",))
    card = (await client.get(f"/assistants/{a['id']}")).json()
    assert (card["access"], card["image_input"]) == ("use", True)                      # vitrin
    assert [x["image_input"] for x in (await client.get("/assistants")).json() if x["id"] == a["id"]] == [True]

    await sign_in(client, idp, claims("u-acme"))
    body = _definition(a)
    body["definition"] = body["definition"] | {"model": "medium"}
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["definition"]["model"], r.json()["image_input"]) == ("medium", True)   # yayın sürümü strong
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "Metin modeli"}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["image_input"] is False
    await sign_in(client, idp, claims("u-finans"))
    assert (await client.get(f"/assistants/{a['id']}")).json()["image_input"] is False


async def test_model_without_vision_is_false_and_unpublished_is_null(client, idp, world):
    await _setup(client, idp, world)
    _use(client, _catalog(vision=False))
    published = await _create(client, [])
    assert published["image_input"] is False                                           # görmesiz model
    draft = await _create(client, [], name="Taslak", publish=False)
    assert (draft["published_version"], draft["image_input"]) == (None, None)          # yayınsız: kanalda yok


async def test_general_assistant_follows_general_role_model(client, idp, world):
    """Genel asistan: `strong` rolünün modeli görüyorsa true, görmüyorsa false; okuma ve kayıt yanıtında aynı."""
    await _setup(client, idp, world)
    _use(client, _catalog(vision=True))
    assert (await client.get(GENERAL)).json()["image_input"] is True
    r = await client.put(GENERAL, json={"enabled": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["image_input"] is True, r.text
    _use(client, _catalog(vision=False))
    assert (await client.get(GENERAL)).json()["image_input"] is False
