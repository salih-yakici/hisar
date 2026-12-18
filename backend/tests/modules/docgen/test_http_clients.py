"""docgen-service HTTP istemcileri (SM adım 6, B3): `TemplateFiles` (portal-api) ve `PresentationRenderer`
(agent-service, runs-worker) gerçek süreç uygulamasına karşı; hata aktarımı izin tablosuyla, geçersiz yapı
`DeckError`, ulaşılamayan servis `docgen_unavailable`, kurum öneki dışındaki anahtar reddi."""
import io
from uuid import uuid4

import httpx
import pytest
from PIL import Image
from pptx import Presentation

from hisar_core.errors import AppError
from modules.docgen.adapters.http_renderer import HttpPresentationRenderer
from modules.docgen.adapters.http_transport import HttpDocgenTransport
from modules.docgen.contract import DeckError
from modules.docgen.ports import object_key
from tests.modules.docgen.packages import build, default_template, potx, with_types
from tests.modules.docgen.service_support import BASE, TOKENS, files, job_tokens, renderer, world
from tests.modules.docgen.support import COLUMN, deck, payload, slide

MACRO_MAIN = "application/vnd.ms-powerpoint.presentation.macroEnabled.main+xml"


async def test_template_files_round_trip():
    w, tenant = world(), uuid4()
    client, template_id = files(w), uuid4()
    stored = await client.store_template(tenant, template_id, potx())
    assert stored.object_key == object_key(tenant, template_id)
    assert stored.inventory["version"] == 1
    logo_id = uuid4()
    image = io.BytesIO()
    Image.new("RGB", (12, 12)).save(image, "PNG")
    assert await client.store_logo(tenant, logo_id, image.getvalue()) == object_key(tenant, logo_id)
    await client.delete(tenant, stored.object_key)
    assert stored.object_key not in w.objects.objects


async def test_rejections_are_relayed_with_their_codes():
    client = files(world())
    macro = build(with_types(default_template(), main=MACRO_MAIN))
    with pytest.raises(AppError) as caught:
        await client.store_template(uuid4(), uuid4(), macro)
    assert (caught.value.code, caught.value.status) == ("template_macro", 422)
    assert caught.value.details == [{"field": "reason", "issue": "macro"}]


async def test_foreign_key_is_refused_before_the_call():
    w, tenant = world(), uuid4()
    with pytest.raises(ValueError, match="kurum öneki"):
        await files(w).delete(tenant, f"docgen/{uuid4()}/{uuid4()}")


async def test_renderer_returns_the_file_and_raises_deck_error():
    w, tenant = world(), uuid4()
    rendered = await renderer(w, "runs-worker").render(tenant, deck(payload(slide("cover"), slide("chart"))))
    assert rendered.slide_count == len(Presentation(io.BytesIO(rendered.content)).slides) == 2
    bad = deck(payload(slide("chart", chart={**COLUMN, "categories": ["=1+1", "Ç2"]})))
    with pytest.raises(DeckError) as caught:
        await renderer(w).render(tenant, bad)
    assert caught.value.path == "slides[0].vars.chart.categories[0]"
    html = await renderer(w).preview_html(tenant, deck(payload(slide("cover"))))
    assert html.startswith("<!DOCTYPE html>")


async def test_not_found_is_relayed_and_unreachable_is_unavailable():
    w, tenant = world(), uuid4()
    with pytest.raises(AppError) as caught:
        await renderer(w).render(tenant, deck(payload(slide("cover"), template=str(uuid4()))))
    assert (caught.value.code, caught.value.status) == ("presentation_template_not_found", 404)

    def refuse(_request):
        raise httpx.ConnectError("bağlantı yok")
    down = HttpDocgenTransport(httpx.AsyncClient(transport=httpx.MockTransport(refuse)), BASE, TOKENS["agent-service"],
                           job_tokens("docgen-agent"), timeout_s=1)
    with pytest.raises(AppError) as unreachable:
        await HttpPresentationRenderer(down).render(tenant, deck(payload(slide("cover"))))
    assert (unreachable.value.code, unreachable.value.status) == ("docgen_unavailable", 502)
    broken = HttpDocgenTransport(httpx.AsyncClient(transport=httpx.MockTransport(
        lambda _r: httpx.Response(500, text="iç hata ayrıntısı"))), BASE, TOKENS["agent-service"],
        job_tokens("docgen-agent"), timeout_s=1)
    with pytest.raises(AppError) as failed:
        await HttpPresentationRenderer(broken).render(tenant, deck(payload(slide("cover"))))
    assert failed.value.code == "docgen_unavailable" and "ayrıntı" not in failed.value.message


def test_http_clients_do_not_reach_the_database_layer():
    """Security koşul 6: agent-service / runs-worker'ın içe aktardığı istemciler veri katmanına ulaşmaz; süreç rolü
    içe aktarma grafiğinden türetildiği için docgen tablo yetkisi almazlar. docgen-service ise docgen + platform."""
    from scripts.db_roles import derive
    clients = derive({"istemci": ("modules.docgen.adapters.http_renderer", "modules.docgen.adapters.http_files")})
    assert clients == {"istemci": []}
    assert derive({"docgen-service": ("apps.docgen_service.main",)}) == {"docgen-service": ["docgen", "platform"]}
