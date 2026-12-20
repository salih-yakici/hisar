"""Görsel girdi (GR, ADR-026 eki): models.toml `vision` ayrıştırması, vLLM argümanlarıyla açılış denetimi (her kural
için kırmızı örnek) ve yükleme kenarı kuralı (`ModelCatalog.image_side`, teslim notu 9)."""
import json
import tomllib
from copy import deepcopy
from datetime import date

import pytest

import modules.inference.contract as contract
from hisar_core.config import INFRA_DIR
from modules.inference.adapters.gpu_compose import render_gpu_compose
from modules.inference.adapters.litellm_deployments import deployments
from modules.inference.contract import ModelCatalogError, VisionSpec
from modules.inference.domain.catalog import parse

REAL = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
STRONG = REAL["vllm"]["roles"]["strong"]         # gerçek katalogdaki anahtar (model değişince test değişmez)
TABLE = {"max_images": 4, "max_side": 2048, "image_tokens": 4098}
SPEC = VisionSpec(4, 2048, 4098)
TEXT_ONLY = "--language-model-only"
_VISION_ARGS = ("--limit-mm-per-prompt", "--allowed-media-domains", "--mm-processor-kwargs")   # değerli argümanlar


def _text_only(raw: dict) -> dict:
    """Gerçek katalog, ana modeli metin-tek: görme tablosu ve argümanları çıkar, `--language-model-only` girer
    (testler tabloyu ve argümanları kendisi ekler; gerçek katalogdaki görme değerinden bağımsız)."""
    raw = deepcopy(raw)
    spec = raw["vllm"]["models"][STRONG]
    spec.pop("vision", None)
    args, rest = [], list(spec["args"])
    while rest:
        arg = rest.pop(0)
        if arg in _VISION_ARGS:
            rest.pop(0)
        elif arg != TEXT_ONLY:
            args.append(arg)
    spec["args"] = [args[0], TEXT_ONLY, *args[1:]]
    return raw


RAW = _text_only(REAL)


def _limits(count=4, side=2048, **others) -> str:
    return json.dumps({"image": {"count": count, "width": side, "height": side}, "video": 0, "audio": 0} | others)


def _vision_args(limits: str | None = None) -> list[str]:
    """Görme açık geçerli argümanlar: metin-tek bayrağı çıkar, kip sınırı ve izinli alan adı eklenir."""
    base = [a for a in RAW["vllm"]["models"][STRONG]["args"] if a != TEXT_ONLY]
    return [*base, "--limit-mm-per-prompt", limits or _limits(), "--allowed-media-domains", "hisar.invalid"]


def _with(table=TABLE, args=None, key=STRONG, backend="vllm"):
    raw = deepcopy(RAW)
    spec = raw[backend]["models"][key]
    if table is not None:
        spec["vision"] = table
    if args is not None:
        spec["args"] = args
    return raw


def test_root_exports_vision_spec():
    assert "VisionSpec" in contract.__all__


def test_real_catalog_parses_in_both_backends():
    for backend in ("ollama", "vllm"):
        parse(deepcopy(REAL), backend)
        parse(deepcopy(RAW), backend)


def test_real_catalog_vision_is_the_step0_measurement():
    """Gerçek katalog (GR adım 3): ana model resim görür, değerler sunucu adım 0'dan (kayıt 2026-12-19-gr.md §6);
    yerel model metin-tek kalır."""
    assert parse(deepcopy(REAL), "vllm").models[STRONG].vision == SPEC
    assert all(m.vision is None for m in parse(deepcopy(REAL), "ollama").available_models(None))


def test_vision_table_with_consistent_args_reaches_available_models():
    cat = parse(_with(args=_vision_args()), "vllm")
    assert cat.models[STRONG].vision == SPEC
    assert {m.role: m.vision for m in cat.available_models(None)}["strong"] == SPEC
    assert all(m.vision is None for k, m in cat.models.items() if k != STRONG)      # tablo yoksa None


@pytest.mark.parametrize("args", [
    ["--limit-mm-per-prompt=" + _limits(), "--allowed-media-domains=hisar.invalid"],         # `--ad=değer`
    ["--limit_mm_per_prompt", _limits(), "--allowed_media_domains", "a.hisar.invalid", "b.invalid"],
    ["--limit-mm-per-prompt", _limits(image_embeds=0), "--allowed-media-domains", "hisar.invalid"],  # öteki kip 0
])
def test_equivalent_spellings_are_accepted(args):
    assert parse(_with(args=args), "vllm").models[STRONG].vision == SPEC


def test_catalog_without_table_has_no_vision_and_no_upload_side():
    for backend in ("ollama", "vllm"):
        cat = parse(deepcopy(RAW), backend)
        assert all(m.vision is None for m in cat.available_models(None))
        assert cat.image_side() is None


def test_upload_side_is_the_largest_side_of_active_vision_models():
    """Tek kural (teslim notu 9): yükleme hedef modeli bilmez → açık görme modellerinin en büyük kenarı; beklemedeki
    model sayılmaz. Sayı kodda değil, katalogdan."""
    raw = _with(args=_vision_args())
    other = deepcopy(raw["vllm"]["models"][STRONG]) | {"port": 8099, "gpu_share": 0.0, "customer": True,
                                                       "vision": TABLE | {"max_side": 1024}}
    other["args"] = _vision_args(_limits(side=1024))
    raw["vllm"]["models"]["ikinci"] = other
    assert parse(raw, "vllm").image_side() == 2048
    raw["vllm"]["models"]["ikinci"] |= {"vision": TABLE | {"max_side": 3000}, "args": _vision_args(_limits(side=3000))}
    assert parse(raw, "vllm").image_side() == 3000
    raw["vllm"]["models"]["ikinci"]["state"] = "standby"
    assert parse(raw, "vllm").image_side() == 2048


def test_table_does_not_change_generated_outputs_beyond_args():
    """Tablonun kendisi GPU dosyasına ve geçit kaydına girmez; vLLM'i yalnızca argümanlar değiştirir."""
    raw = _with(args=_vision_args())
    compose = render_gpu_compose(raw)
    assert "- --allowed-media-domains\n" in compose
    assert not any(field in compose for field in TABLE)
    assert deployments(parse(raw, "vllm"), None) == deployments(parse(RAW, "vllm"), None)


def test_retired_model_table_is_ignored():
    raw = deepcopy(RAW)
    raw["vllm"]["models"]["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True,
                                         "replacement": STRONG, "retired_on": date(2027, 1, 15),
                                         "vision": {"yok": 1}}
    assert parse(raw, "vllm").inactive["eski-14b"].vision is None


@pytest.mark.parametrize("table,message", [
    ({**TABLE, "max_images": 0}, r"vision\.max_images: pozitif tam sayı"),
    ({**TABLE, "max_side": -1}, r"vision\.max_side: pozitif tam sayı"),
    ({**TABLE, "image_tokens": 4098.5}, r"vision\.image_tokens: pozitif tam sayı"),
    ({**TABLE, "max_images": True}, r"vision\.max_images: pozitif tam sayı"),
    ({**TABLE, "max_side": "2048"}, r"vision\.max_side: pozitif tam sayı"),
    ({"max_images": 4, "max_side": 2048}, r"vision: \{ max_images, max_side, image_tokens \}"),
    ({**TABLE, "video": 0}, r"vision: \{ max_images, max_side, image_tokens \}"),
    ("yes", r"vision: bir tablo olmalı"),
])
def test_invalid_table_is_rejected(table, message):
    with pytest.raises(ModelCatalogError, match=f"{STRONG}.{message}"):
        parse(_with(table, args=_vision_args()), "vllm")


def test_table_on_non_chat_model_is_rejected():
    with pytest.raises(ModelCatalogError, match="bge-m3.vision: yalnızca sohbet"):
        parse(_with(key="bge-m3"), "vllm")


# Açılış denetimi: her kural için tutarsız argüman → açılış hatası (kırmızı örnek)
LIMITS_ERROR = r"--limit-mm-per-prompt tek JSON olmalı"
DOMAINS_ERROR = r"--allowed-media-domains yalnızca \.invalid"


@pytest.mark.parametrize("args,message", [
    pytest.param([TEXT_ONLY, *_vision_args()], f"vision tablosu varken {TEXT_ONLY} olmamalı", id="metin-tek-kaldi"),
    pytest.param([*_vision_args(), "--language_model_only"], f"vision tablosu varken {TEXT_ONLY}",
                 id="metin-tek-alt-cizgi"),
    pytest.param([a for a in _vision_args() if "mm-per-prompt" not in a and a != _limits()], LIMITS_ERROR,
                 id="kip-siniri-yok"),
    pytest.param(_vision_args(_limits(count=5)), LIMITS_ERROR, id="sayi-max-images-degil"),
    pytest.param(_vision_args(_limits(side=4096)), LIMITS_ERROR, id="kenar-max-side-degil"),
    pytest.param(_vision_args(json.dumps({"image": {"count": 4, "width": 2048, "height": 1024}, "video": 0,
                                          "audio": 0})), LIMITS_ERROR, id="yukseklik-farkli"),
    pytest.param(_vision_args(json.dumps({"image": 4, "video": 0, "audio": 0})), LIMITS_ERROR, id="kenar-yazilmamis"),
    pytest.param(_vision_args(json.dumps({"image": {"count": 4, "width": 2048, "height": 2048}, "audio": 0})),
                 LIMITS_ERROR, id="video-yazilmamis"),
    pytest.param(_vision_args(json.dumps({"image": {"count": 4, "width": 2048, "height": 2048}, "video": 0})),
                 LIMITS_ERROR, id="ses-yazilmamis"),
    pytest.param(_vision_args(json.dumps({"image": {"count": 4, "width": 2048, "height": 2048}, "video": 1,
                                          "audio": 0})), LIMITS_ERROR, id="video-acik"),
    pytest.param(_vision_args(_limits(image_embeds=2)), LIMITS_ERROR, id="oteki-kip-acik"),
    pytest.param(_vision_args(_limits(audio=False)), LIMITS_ERROR, id="ses-false"),
    pytest.param(_vision_args("{image: 4}"), LIMITS_ERROR, id="json-degil"),
    pytest.param([*_vision_args(), "--limit-mm-per-prompt", _limits()], "--limit-mm-per-prompt bir kez",
                 id="kip-siniri-iki-kez"),
    pytest.param([*_vision_args(), "--limit-mm-per-prompt.video", "1"], "kip kip değil", id="kip-siniri-noktali"),
    pytest.param([a for a in _vision_args() if a not in ("--allowed-media-domains", "hisar.invalid")], DOMAINS_ERROR,
                 id="alan-listesi-yok"),
    pytest.param([*_vision_args()[:-1]], DOMAINS_ERROR, id="alan-listesi-bos"),
    pytest.param([*_vision_args()[:-1], "example.com"], DOMAINS_ERROR, id="cozulen-alan"),
    pytest.param([*_vision_args(), "github.com"], DOMAINS_ERROR, id="invalid-yaninda-cozulen-alan"),
    pytest.param([*_vision_args()[:-1], "hisar.invalid.com"], DOMAINS_ERROR, id="invalid-sonda-degil"),
    pytest.param([*_vision_args()[:-1], ".invalid"], DOMAINS_ERROR, id="etiketsiz-invalid"),
    pytest.param([*_vision_args(), "--allowed-local-media-path", "/data"], "--allowed-local-media-path olmamalı",
                 id="yerel-dosya"),
    pytest.param([*_vision_args(), "--enable-mm-embeds"], "--enable-mm-embeds olmamalı", id="gomme-girdisi"),
    pytest.param([*_vision_args(), "--enable_mm_embeds"], "--enable-mm-embeds olmamalı", id="gomme-alt-cizgi"),
])
def test_inconsistent_args_with_table_fail_startup(args, message):
    with pytest.raises(ModelCatalogError, match=f"{STRONG}.args: .*{message}"):
        parse(_with(args=args), "vllm")


@pytest.mark.parametrize("state", ["active", "standby"])
def test_chat_model_without_table_must_be_text_only(state):
    """Tablo yoksa `--language-model-only` zorunlu (beklemedeki model de açılışa hazır olmalı)."""
    raw = _with(table=None, args=[a for a in RAW["vllm"]["models"][STRONG]["args"] if a != TEXT_ONLY])
    if state == "standby":
        raw["vllm"]["models"]["yedek"] = raw["vllm"]["models"][STRONG] | {"state": "standby", "port": 8099}
        raw["vllm"]["models"][STRONG] = deepcopy(RAW["vllm"]["models"][STRONG])
        key = "yedek"
    else:
        key = STRONG
    with pytest.raises(ModelCatalogError, match=f"{key}.args: vision tablosu yoksa {TEXT_ONLY} olmalı"):
        parse(raw, "vllm")


def test_non_chat_models_need_no_text_only_flag():
    """Gömme, sıralama ve ses modelleri sohbet istemi almaz; kural yalnızca sohbet modelinde."""
    cat = parse(deepcopy(RAW), "vllm")
    assert any(m.kind != "chat" and TEXT_ONLY not in m.spec.get("args", []) for m in cat.models.values())
