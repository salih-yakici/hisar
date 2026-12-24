"""Geçit resim kuralı (GR adım 9, ek katman; plan › Test planı kırmızı örnekleri, kayıt §3 security koşul 2 ve §4
teslim notu 7): istek tarafının üç aşamasında da (kural, anlam, yönlendirme) adres `data:image/(png|jpeg|webp);base64,`
değilse, resim `user` dışı satırdaysa, kurum çözülemezse ya da kurumun `image_input_allowed`'ı 0 ise engel. Kural
profilden, "Koruma kapalı"dan ve "Korumayı tamamen kapat"tan bağımsız. "Tüm roller" üç aşamanın birleşimidir:
`hisar-koruma` / `hisar-koruma-anlam` sistem satırını görmez, sistem satırındaki resmi yönlendirme aşaması engeller."""
import logging
from http import HTTPStatus

import pytest

from hisar_core.limits import Limit
from modules.guard.domain.images import ImageProblem, image_problem
from modules.guard.services.floor import FloorService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import fake_scope
from tests.modules.guard.gateway_support import guard_tokens, litellm_body, world
from tests.modules.guard.support import PACK

PATH = "/beta/litellm_basic_guardrail_api"
KEY = {"x-api-key": "g" * 32}
PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/"
       "iZk9HQAAAABJRU5ErkJggg==")
BLOCKED = {"action": "BLOCKED", "blocked_reason": "Content blocked: image_input (input)"}
STAGES = (None, "semantic", "redirect")
BAD_ADDRESSES = ("http://ornek.test/a.png", "https://ornek.test/a.png", "file:///etc/passwd",
                 "data:text/html;base64,PGI+", "data:image/svg+xml;base64,PHN2Zz4=", "data:image/gif;base64,R0lGOA==",
                 "data:image/jpg;base64,/9j/", " data:image/png;base64,iVBO", "DATA:IMAGE/PNG;base64,iVBO")


def _closed():
    return {**DEFAULTS, Limit.IMAGE_INPUT_ALLOWED: 0}


def _rows(address, role: str = "user", shape: str = "object"):
    image = {"url": address, "detail": "auto"} if shape == "object" else address
    return [{"role": role, "content": [{"type": "text", "text": "Bu resimde ne var?"},
                                       {"type": "image_url", "image_url": image}]}]


def _body(address=PNG, role: str = "user", stage: str | None = None, **kwargs):
    rows = _rows(address, role)
    return litellm_body("request", ["Bu resimde ne var?"], rows=rows, images=[address], stage=stage, **kwargs)


async def _post(w, body):
    async with w.client() as c:
        r = await c.post(PATH, json=body, headers=KEY)
    assert r.status_code == HTTPStatus.OK, r.text
    return r.json()


# --- birim: adres ve rol --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("address", BAD_ADDRESSES)
def test_only_data_image_png_jpeg_webp_addresses_pass(address):
    assert image_problem([address], None) == ImageProblem.ADDRESS
    assert image_problem([], _rows(address)) == ImageProblem.ADDRESS
    assert image_problem([], _rows(address, shape="string")) == ImageProblem.ADDRESS


@pytest.mark.parametrize("address", ["data:image/png;base64,iVBO", "data:image/jpeg;base64,/9j/",
                                     "data:image/webp;base64,UklG"])
def test_allowed_addresses_in_both_places_and_both_shapes(address):
    assert image_problem([address], _rows(address)) is None
    assert image_problem([{"url": address}], _rows(address, shape="string")) is None


@pytest.mark.parametrize("value", [None, 42, {"adres": PNG}, ["data:image/png;base64,iVBO"]])
def test_unknown_image_shape_is_blocked(value):
    assert image_problem([value], None) == ImageProblem.ADDRESS
    rows = [{"role": "user", "content": [{"type": "image_url", "image_url": value}]}]
    assert image_problem([], rows) == ImageProblem.ADDRESS


@pytest.mark.parametrize("role", ["system", "assistant", "tool", "developer", None])
def test_image_outside_a_user_row_is_blocked(role):
    rows = [{"content": [{"type": "image_url", "image_url": {"url": PNG}}]} if role is None else _rows(PNG, role)[0]]
    assert image_problem([], rows) == ImageProblem.ROLE


def test_text_only_request_has_no_problem():
    rows = [{"role": "system", "content": "Kısa cevap ver."},
            {"role": "user", "content": [{"type": "text", "text": "a"}]}]
    assert image_problem([], rows) is None


# --- servis: üç aşama, kurum anahtarı ve bağımsızlık ----------------------------------------------------------------

@pytest.mark.parametrize("stage", STAGES)
async def test_closed_tenant_blocks_a_valid_image_on_every_request_stage(stage):
    w = world(limits=_closed())
    assert await _post(w, _body(stage=stage)) == BLOCKED
    assert await _post(w, litellm_body("request", ["merhaba"], stage=stage)) != BLOCKED   # metin bugünkü gibi


@pytest.mark.parametrize("stage", STAGES)
async def test_open_tenant_lets_a_valid_user_image_through(stage):
    w = world()
    assert await _post(w, _body(stage=stage)) == {"action": "NONE"}


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("address", BAD_ADDRESSES)
async def test_bad_address_is_blocked_on_every_stage_even_in_an_open_tenant(stage, address):
    w = world()
    assert await _post(w, _body(address, stage=stage)) == BLOCKED
    only_rows = litellm_body("request", ["a"], rows=_rows(address), stage=stage)        # `images` boş, satırda resim
    assert await _post(w, only_rows) == BLOCKED
    only_images = litellm_body("request", ["a"], images=[address], stage=stage)         # satır yok, `images` dolu
    assert await _post(w, only_images) == BLOCKED


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("role", ["assistant", "tool"])
async def test_image_in_assistant_or_tool_row_is_blocked_on_every_stage(stage, role):
    w = world()
    assert await _post(w, _body(role=role, stage=stage)) == BLOCKED


async def test_system_row_image_is_blocked_by_the_redirect_stage():
    """`hisar-koruma-yonlendir` sistem satırını görür (`skip_system_message_in_guardrail: false`); öteki iki koruyucu
    sistem satırını hiç almaz. Üç aşamanın birleşimi her rolü kapsar (teslim notu 7)."""
    w = world()
    rows = [*_rows(PNG, "system"), {"role": "user", "content": "Ne görüyorsun?"}]
    body = litellm_body("request", ["Bu resimde ne var?", "Ne görüyorsun?"], rows=rows, images=[PNG], stage="redirect")
    assert await _post(w, body) == BLOCKED


async def test_switched_off_protection_still_blocks_images_of_a_closed_tenant():
    """"Korumayı tamamen kapat" bütün aşamaları kapatır, resim kuralını kapatmaz (ADR-104'e göre sıkılaştırma)."""
    w = world(limits=_closed())
    floors = FloorService(fake_scope(w.store, DEFAULTS), PACK)
    await floors.set_protection(w.actor(), off=True, user_id=None)
    for stage in STAGES:
        assert await _post(w, _body(stage=stage)) == BLOCKED
        assert await _post(w, litellm_body("request", ["merhaba"], stage=stage)) == {"action": "NONE"}


async def test_disabled_assistant_token_still_blocks_images_of_a_closed_tenant():
    """Asistanda "Koruma kapalı" (`enabled: false`) da resim kuralını kapatmaz."""
    w = world(limits=_closed())
    token = await guard_tokens().for_tenant(w.acme, {"enabled": False})
    for stage in STAGES:
        assert await _post(w, _body(stage=stage, token=token)) == BLOCKED


@pytest.mark.parametrize("team", [None, "team-bilinmeyen"])
async def test_unresolved_tenant_blocks_images_but_not_text(team):
    w = world()
    assert await _post(w, _body(team=team)) == BLOCKED
    assert await _post(w, litellm_body("request", ["merhaba"], team=team)) == {"action": "NONE"}


async def test_unreadable_limits_block_images(caplog):
    class Broken(dict):
        def __getitem__(self, key):
            raise RuntimeError("kısıt okunamadı")
    w = world(limits=Broken(DEFAULTS))
    with caplog.at_level(logging.ERROR, logger="hisar.guard"):
        assert await _post(w, _body()) == BLOCKED
    assert [r.message for r in caplog.records] == ["guard.image_limit_unreadable"]


async def test_response_side_is_not_checked():
    w = world(limits=_closed())
    body = litellm_body("response", ["Kırmızı bir kare."], images=[PNG], call_id="resp-1")
    assert await _post(w, body) == {"action": "NONE", "stream_holdback_chars": [0]}


async def test_block_answer_and_logs_carry_no_image_data(caplog):
    w = world(limits=_closed())
    with caplog.at_level(logging.DEBUG):
        answers = [await _post(w, _body(stage=s)) for s in STAGES]
        answers.append(await _post(w, _body("http://ornek.test/gizli.png")))
    text = repr(answers) + "".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records)
    assert "data:" not in text and "base64" not in text and "ornek.test" not in text and "iVBOR" not in text
    assert {r.__dict__.get("reason") for r in caplog.records if r.message == "guard.image_block"} == {
        ImageProblem.NOT_ALLOWED.value, ImageProblem.ADDRESS.value}
