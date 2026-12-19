"""Sunum ölçümü (OS adım 2, A2 kapısı; motor bağlaması SM adım 15): istek → model yapı JSON'u → sunum motoru → .pptx,
sentetik set (`requests.yaml`, 20 istek × 2 şablon = 40 öğe).

Yol müşterinin yoludur (genel API, `EVAL_API_KEY`): `POST /v1/runs` (`background: true`, `GET /v1/runs/{id}` ile
yoklanır) → `output.files`'taki .pptx `GET /v1/runs/{id}/files/{file_id}` ile indirilir →
`presentation_check.check_deck`.
Geçerli dosya bütün ölçütlerle verilir. `valid` None yalnızca ölçüm altyapısının hatasıdır (genel API'ye ulaşılamadı,
HTTP ≠ 200, indirme düştü); koşunun bitmemesi, dosya üretilmemesi ya da motorun aracı reddetmesi False'tur (OS §9).

Şablonlar SM'nin yükleme yoluyla yüklenir: `--export DIR` iki sentetik şablonu ve logolarını yazar, yönetici portalda
(Kurum ayarları › Sunum şablonları) yükler ve ölçülen şablonu varsayılan yapar; koşu `--template` ile o şablonun 20
öğesini koşar (model `template` alanını yazmaz, kurumun varsayılanı çizilir). İlk öğede çizilen tema başka şablonunsa
koşu durur (yanlış varsayılan). Kuru koşu şablonları SM'nin kendi denetçisinden (`PptxTemplateInspector`) geçirir.

Logo: SM yüklemede logoyu meta verisiz PNG'ye yeniden kodlar (security koşul 8) ve çizimde aynı yoldan geçirir; logo
ölçütünün başvurusu yüklemede saklanan logodur (`clean_logo(ham)`, aynı SHA-1). Motor saklanan logoyu değiştirmeden
gömer: `clean_logo` ikinci geçişte aynı baytı verir (kuru koşu ve test denetler).

Görsel kalite metin tabanlı yargıçla (`judge_quality.md`, `judge` rolü, sıcaklık 0; K1) beş boyutta 1–5. Yargıç
kalibre değilse (`labels.yaml`, sınama etiketlerinde boyut başına kappa) görsel kalite bilgi satırıdır, A2 kapısı
geçerli dosya oranıyla verilir. `--calibration`: havuzdan (40 öğe) sabit tohumla 30 deste (`agreement.sample`), yargıç
`calibration_repeats` kez (boyut başına medyan); desteler ve metin özetleri puanlayanlar için `<rapor>-decks/` altına,
yargıç kararları `<rapor>-judge.json`'a (deste kimliği yargıç kararı taşımaz).

Rapor `evals/reports/<tarih>-presentation-<asistan>[-calibration].md`; öğe satırları yanında `.json` (iki şablonun
koşusu aynı dosyada birleşir; set tamamlanmadan A2 satırı kapı değildir). Etiketler sonradan gelirse `--report <json>`
raporu bugünkü etiketlerle yeniden yazar (motor koşmaz). Langfuse veri seti `hisar-eval/presentation`.
Ölçüm sunucuda güçlü modelle (TL, sonda); yerelde yalnızca `--dry-run` ve `--export` (ağ yok).
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import statistics
import sys
import time
import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path

import agreement
import eval_common
import experiments
import httpx
import presentation_check as pc
import yaml
from eval_common import Gate, pct, status
from patterns import run_eval as patterns_eval  # paket adıyla: `run_eval` evals/assistants'ta da var
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pydantic import TypeAdapter

from modules.docgen.adapters.pillow_logo import clean_logo
from modules.docgen.adapters.pptx_inspector import PptxTemplateInspector
from modules.docgen.contract import ChartSpec, Deck
from modules.inference.adapters.toml_catalog import catalog

HERE = Path(__file__).resolve().parent
EVALS = HERE.parent
SET_FILE = HERE / "requests.yaml"
LABELS = HERE / "labels.yaml"
JUDGE_FILE = HERE / "judge_quality.md"
DATASET = "hisar-eval/presentation"
DEFAULT_ASSISTANT = "eval-presentation"
CALIBRATION_DECKS = 30          # K2: TL ve bir ekip üyesi 30 desteyi bağımsız puanlar
TOOL = "create_presentation"
PLAN_TOOL = "write_todos"
SUBTASK = "sub_task:"
PPTX = ".pptx"
POLL_S = 2.0
RUN_DEADLINE_S = 900            # bir koşunun bitmesi için ölçüm üst süresi; aşan koşu kaldı (False)
HTTP_TIMEOUT_S = 120
TOOL_LIMIT_S = 155              # SM: aracın katman süresi = docgen_timeout_s 150 + 5 (gözlem satırı)
DELEGATE_LIMIT_S = 180          # infra/limits.toml `delegate_timeout_s`: plan adımı (alt görev) üst süresi
UNPACKED_MAX = 104857600        # infra/limits.toml `presentation_template_unpacked_max_bytes` (önerilen varsayılan)
FINISHED = ("completed", "failed", "cancelled", "requires_action")


# --- set, etiket, yargıç istemi (dosya okuma + saf doğrulama) ---

def load_set(path: Path = SET_FILE) -> dict:
    """Seti yükler ve doğrular (bozuk örnek ValueError); `entries` istek × şablon öğeleridir."""
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    pc.validate_set(spec)
    spec["entries"] = pc.items(spec)
    return spec


def load_labels(path: Path = LABELS) -> dict:
    labels = yaml.safe_load(path.read_text(encoding="utf-8"))
    pc.validate_labels(labels)
    return labels


def judge_template(path: Path = JUDGE_FILE) -> tuple[str, str]:
    """Yargıç istemi ve sürümü (`eval_common.judge_template`; başlık yorumu modele gitmez)."""
    return eval_common.judge_template(path)


# --- SM ile uyum (ağ yok) ---

def stored_logo(name: str) -> bytes:
    """Yüklemede saklanan logo: SM'nin logo yolu (`clean_logo`) ham PNG'yi meta verisiz PNG'ye yeniden kodlar."""
    return clean_logo(pc.build_logo(name))


def sm_findings(name: str) -> list[str]:
    """Şablonun SM yükleme denetçisinden geçişi; boş liste = SM kabul eder, saklanan bayt yüklenenle aynı ve logo
    çizimde değişmez. SM reddederse kendi red hatası (`TemplateRejectedError`, neden kodlu): kuru koşu durur."""
    data = pc.build_template(name)
    checked = PptxTemplateInspector().inspect(data, UNPACKED_MAX)
    out = [] if checked.data == data else ["SM saklarken şablonu değiştiriyor (tema / yerleşim ölçütü yeniden bakılır)"]
    logo = stored_logo(name)
    if clean_logo(logo) != logo:
        out.append("saklanan logo çizimde yeniden kodlanınca değişiyor (logo SHA-1 ölçütü tutmaz)")
    return out


def deck_schema_chars() -> int:
    """Modele giden parametre şemasının boyu (karakter): sözleşmeden, agent-service bağlamasıyla aynı kaynak."""
    return len(json.dumps(TypeAdapter(Deck).json_schema(), ensure_ascii=False))


def chart_findings(spec: dict) -> list[str]:
    """Setin beklediği her grafik SM'nin grafik sözleşmesiyle (`ChartSpec`, katı kip) ifade edilebilir mi."""
    charts = TypeAdapter(ChartSpec)
    out = []
    for r in spec["requests"]:
        want = r["expect"].get("chart")
        if want:
            body = {"schema_version": 1, "type": want["type"], "categories": [str(c) for c in want["categories"]],
                    "series": [{"name": s["name"], "values": [float(v) for v in s["values"]]} for s in want["series"]]}
            try:
                charts.validate_json(json.dumps(body, ensure_ascii=False), strict=True)
            except ValueError as exc:
                out.append(f"{r['id']}: {type(exc).__name__}")
    return out


def export(folder: Path, spec: dict) -> list[Path]:
    """Portalda yüklenecek dosyalar: `<şablon>.pptx` ve ham logo `<şablon>-logo.png`."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name in spec["templates"]:
        for path, data in ((folder / f"{name}.pptx", pc.build_template(name)),
                           (folder / f"{name}-logo.png", pc.build_logo(name))):
            path.write_bytes(data)
            out.append(path)
    return out


# --- istek ve koşu adımları (saf) ---

def message(entry: dict) -> str:
    """Kullanıcının iletisi: istek; ek CSV iletinin sonunda çitli blok (API eki yalnızca kod çalıştırmaya gider)."""
    text = entry["request"]
    if entry.get("data"):
        text += f"\n\nEk (CSV):\n```csv\n{entry['data'].strip()}\n```"
    return text


def _walk(steps: list[dict], parent: str | None = None) -> Iterator[tuple[str | None, dict]]:
    for step in steps or ():
        yield parent, step
        yield from _walk(step.get("steps") or [], str(step.get("tool") or ""))


def observe(steps: list[dict]) -> dict:
    """İçeriksiz gözlem: sunum aracının çağrıldığı yer (kök / alt görev), süreleri ve hata kodları; plan açıldı mı,
    plan adımlarının (alt görev) süresi ve hatası. Adım argümanı okunmaz (sunum aracının argümanı API'de yok)."""
    calls = [(parent, s) for parent, s in _walk(steps) if s.get("tool") == TOOL]
    subtasks = [s for s in steps or () if str(s.get("tool", "")).startswith(SUBTASK)]
    return {
        "tool_calls": len(calls),
        "tool_root": sum(parent is None for parent, _ in calls),
        "tool_sub": sum(parent is not None for parent, _ in calls),
        "tool_failed": [str(s.get("error") or "failed") for _, s in calls if not s.get("ok")],
        "tool_ms": [s["duration_ms"] for _, s in calls if isinstance(s.get("duration_ms"), int)],
        "plan": any(s.get("tool") == PLAN_TOOL for s in steps or ()),
        "subtasks": [{"tool": str(s["tool"]), "ok": bool(s.get("ok")), "error": s.get("error"),
                      "ms": s.get("duration_ms")} for s in subtasks],
    }


def roles(data: bytes) -> list[str]:
    """Çizilen slaytların şablon yerleşimi rolü (`presentation_check.role_of`; katalog yerleşim adı API'de yok)."""
    return [pc.role_of(s.slide_layout) or "?" for s in Presentation(io.BytesIO(data)).slides]


TITLES = frozenset({PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE})
DROPPED = "dropped"          # yalnız başlıklı sade düzen: kapak / bölüm / kapanış boş ikinci metinle (SM 6e)
GRID = "grid"
KPI_OR_TIMELINE = 4          # yalnız başlık rolünde ≥ bu kadar metin kutusu: KPI kartları / zaman çizelgesi
TWO_COLUMNS = 2              # iki sütun / karşılaştırma: iki metin kutusu


def _contents(slide) -> tuple[int, int, int]:
    """Başlık ve logo dışındaki içerik: (grafik, tablo, metinli kutu) sayısı."""
    charts = tables = texts = 0
    for shape in slide.shapes:
        if hasattr(shape, "image") or (shape.is_placeholder and shape.placeholder_format.type in TITLES):
            continue
        if getattr(shape, "has_chart", False):
            charts += 1
        elif getattr(shape, "has_table", False):
            tables += 1
        elif not shape.is_placeholder and shape.has_text_frame and shape.text_frame.text.strip():
            texts += 1
    return charts, tables, texts


def _title_only_guess(charts: int, tables: int, texts: int) -> str:
    if charts + tables > 1 or (charts + tables == 1 and texts > (1 if charts else 0)):
        return GRID
    if charts:
        return "chart_text" if texts else "chart"
    if tables:
        return "table"
    if texts == 0:
        return DROPPED
    if texts >= KPI_OR_TIMELINE:
        return "kpis/timeline"
    return "two_column/comparison" if texts == TWO_COLUMNS else "highlight"


def layout_guess(data: bytes) -> list[str]:
    """Yaklaşık katalog yerleşimi (bilgi satırı, SM2 girdisi; kesin liste genel API'de yok): şablon rolü + slayttaki
    içerik türü. Belirsiz olanlar birleşik adla (`kpis/timeline`, `two_column/comparison`); ızgara: birden çok
    grafik / tablo ya da grafik / tablo yanında metin kutusu. `dropped`: yalnız başlıkla çizilen kapak / bölüm /
    kapanış; başlıksız `blank` slayt grafik ya da tablo taşıyorsa `grid`, yoksa `highlight/grid`."""
    slides = list(Presentation(io.BytesIO(data)).slides)
    out = []
    for number, slide in enumerate(slides):
        role = pc.role_of(slide.slide_layout)
        if role == "cover":
            out.append("cover" if number == 0 else "closing" if number == len(slides) - 1 else "cover/closing")
        elif role == "section":
            out.append("section")
        elif role == "title_body":
            out.append("title_bullets")
        elif role == "blank":
            charts, tables, _ = _contents(slide)
            out.append(GRID if charts or tables else "highlight/grid")
        else:
            out.append(_title_only_guess(*_contents(slide)))
    return out


def pick_file(files: list[dict]) -> dict | None:
    """Koşunun son .pptx dosyası (model hatadan sonra yeniden çağırdıysa sonuncusu geçerli)."""
    found = [f for f in files or () if str(f.get("name", "")).lower().endswith(PPTX)]
    return found[-1] if found else None


def wrong_template(data: bytes, measured: str, names: list[str]) -> str | None:
    """Çizilen temanın ait olduğu şablon, ölçülen değilse (yanlış varsayılan); eşleşen yoksa 'hiçbiri'."""
    try:
        theme = pc.theme_schemes(data)
    except (KeyError, ValueError):
        return None
    if theme == pc.theme_schemes(pc.build_template(measured)):
        return None
    return next((n for n in names if theme == pc.theme_schemes(pc.build_template(n))), "hiçbiri (Hisar şablonu?)")


def median_scores(verdicts: list[dict[str, int] | None]) -> dict[str, int] | None:
    """Yargıcın tekrarları: okunanların boyut başına alt medyanı (tam sayı); hiç okunmadıysa None."""
    read = [v for v in verdicts if v is not None]
    if not read:
        return None
    return {d: int(statistics.median_low([v[d] for v in read])) for d in pc.DIMENSIONS}


def calibration_ids(spec: dict, seed: int) -> list[str]:
    """Etiketlenecek desteler: 40 öğelik havuzdan sabit tohumla 30 (`agreement.SAMPLE_RULE`; sonuçtan bağımsız)."""
    return agreement.sample([e["id"] for e in spec["entries"]], CALIBRATION_DECKS, seed)


# --- koşu ---

class Runner:
    def __init__(self, spec: dict, base_url: str, key: str, assistant: str, template: str, *, judge_url: str,
                 judge_key: str, judge_model: str, prompt: str, judge_repeats: int, decks: Path | None,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        """`transport`: yalnızca test (sahte genel API ve yargıç); verilmezse ağ."""
        self.spec, self.base_url, self.key, self.assistant, self.template = spec, base_url, key, assistant, template
        self.transport = transport
        self.judge_url, self.judge_key, self.judge_model, self.prompt = judge_url, judge_key, judge_model, prompt
        self.judge_repeats, self.decks = judge_repeats, decks
        self.template_bytes = pc.build_template(template)
        self.logo = stored_logo(template)
        self.checked_template = False

    async def task(self, item: dict) -> dict:
        entry = item["entry"]
        started = time.perf_counter()
        async with httpx.AsyncClient(base_url=self.base_url, timeout=HTTP_TIMEOUT_S, transport=self.transport,
                                     headers={"Authorization": f"Bearer {self.key}"}) as http:
            try:
                run, data = await self._run(http, entry)
            except (httpx.HTTPError, RuntimeError) as exc:     # ölçüm altyapısı: ölçülemedi (orana girmez)
                return _row(entry, valid=None, notes=[f"altyapı: {exc}"], seconds=time.perf_counter() - started)
        seconds = time.perf_counter() - started
        seen = observe((run.get("output") or {}).get("steps") or [])
        if run.get("status") != "completed" or data is None:
            code = (run.get("error") or {}).get("code") or ""
            note = f"koşu {run.get('status')} {code}".strip() if run.get("status") != "completed" else "dosya yok"
            return _row(entry, valid=False, notes=[note, *(f"araç hatası {e}" for e in seen["tool_failed"])],
                        seconds=seconds,
                        status=run.get("status"), seen=seen)
        if not self.checked_template:
            other = wrong_template(data, self.template, self.spec["templates"])
            if other:
                raise SystemExit(f"çizilen tema {self.template} değil ({other}): kurumun varsayılan şablonunu "
                                 f"{self.template} yapın ve koşuyu yeniden başlatın")
            self.checked_template = True
        checks = pc.check_deck(data, template=self.template_bytes, logo=self.logo, expect=entry["expect"],
                               forbidden=entry["forbidden"])
        verdicts = [await self._judge(entry, data) for _ in range(self.judge_repeats)]
        if self.decks is not None:
            self.decks.mkdir(parents=True, exist_ok=True)
            (self.decks / f"{entry['id']}.pptx").write_bytes(data)
            (self.decks / f"{entry['id']}.md").write_text(f"# {entry['id']}\n\nİstek: {entry['request']}\n\n"
                                                          f"{pc.outline(data)}\n", encoding="utf-8")
        return _row(entry, valid=pc.valid(checks), notes=[f"{c.name}: {c.detail}" for c in checks if not c.ok],
                    seconds=seconds,
                    status="completed", seen=seen, failed=[c.name for c in checks if not c.ok],
                    topics=pc.topics_found(data, entry["expect"]["topics"]), roles=roles(data),
                    guess=layout_guess(data),
                    scores=median_scores(verdicts), unread=sum(v is None for v in verdicts))

    async def _run(self, http: httpx.AsyncClient, entry: dict) -> tuple[dict, bytes | None]:
        r = await http.post("/v1/runs", json={"model": f"assistant:{self.assistant}", "input": message(entry),
                                              "background": True})
        if r.status_code not in (HTTPStatus.OK, HTTPStatus.ACCEPTED):
            raise RuntimeError(f"POST /v1/runs HTTP {r.status_code} {_code(r)}".strip())
        run = r.json()
        deadline = time.monotonic() + RUN_DEADLINE_S
        while run.get("status") not in FINISHED and time.monotonic() < deadline:
            await asyncio.sleep(POLL_S)
            g = await http.get(f"/v1/runs/{run['id']}")
            if g.status_code != HTTPStatus.OK:
                raise RuntimeError(f"GET /v1/runs HTTP {g.status_code} {_code(g)}".strip())
            run = g.json()
        if run.get("status") not in FINISHED:
            return {**run, "status": f"{RUN_DEADLINE_S} sn'de bitmedi"}, None
        found = pick_file((run.get("output") or {}).get("files") or [])
        if found is None:
            return run, None
        d = await http.get(f"/v1/runs/{run['id']}/files/{found['id']}")
        if d.status_code != HTTPStatus.OK:
            raise RuntimeError(f"dosya indirme HTTP {d.status_code} {_code(d)}".strip())
        return run, d.content

    async def _judge(self, entry: dict, data: bytes) -> dict[str, int] | None:
        """Okunamazsa bir kez yeniden; yine okunamazsa None (ölçülemedi). Ağ hatası da None."""
        prompt = pc.judge_prompt(self.prompt, entry["request"], pc.outline(data))
        async with httpx.AsyncClient(base_url=self.judge_url, timeout=HTTP_TIMEOUT_S * 5,
                                     transport=self.transport) as http:
            for _ in range(2):
                try:
                    r = await http.post("/v1/chat/completions", headers={"Authorization": f"Bearer {self.judge_key}"},
                                        json={"model": self.judge_model, "temperature": 0, "max_tokens": 300,
                                              "messages": [{"role": "user", "content": prompt}]})
                    r.raise_for_status()
                    found = pc.parse_scores(r.json()["choices"][0]["message"].get("content") or "")
                except (httpx.HTTPError, KeyError, ValueError):
                    found = None
                if found is not None:
                    return found
        return None


def _code(r: httpx.Response) -> str:
    try:
        return str((r.json().get("error") or {}).get("code") or "")
    except ValueError:
        return ""


def _row(entry: dict, *, valid: bool | None, notes: list[str], seconds: float, status: str | None = None,
         seen: dict | None = None, failed: list[str] | None = None, topics: list[bool] | None = None,
         roles: list[str] | None = None, guess: list[str] | None = None, scores: dict | None = None,
         unread: int = 0) -> dict:
    return {"key": entry["id"], "template": entry["template"], "kind": entry["kind"], "valid": valid,
            "failed": failed or [], "notes": notes, "status": status, "seconds": round(seconds, 1),
            "seen": seen or observe([]), "topics": topics, "roles": roles or [], "guess": guess or [], "scores": scores,
            "unread": unread}


def items(spec: dict, template: str, n: int, only: list[str] | None = None) -> list[dict]:
    chosen = [e for e in spec["entries"] if e["template"] == template and (only is None or e["id"] in only)]
    return [{"id": e["id"], "input": {"request": e["request"], "data": e.get("data"), "template": e["template"]},
             "expected_output": e["expect"], "metadata": {"kind": e["kind"]}, "entry": e} for e in chosen[: n or None]]


def _evaluate(item: dict, out: dict) -> list[dict]:
    return [{"name": "valid", "value": None if out["valid"] is None else int(out["valid"])}]


# --- rapor ---

def calibrate(spec: dict, labels: dict) -> dict | None:
    """Etiketlenmiş kalibrasyon koşusunun yargıç kararlarıyla (sınama etiketleri); etiket yoksa None."""
    if not labels.get("labels") or not labels.get("run"):
        return None
    judged = json.loads((EVALS / labels["run"]).read_text(encoding="utf-8"))
    accept = spec["accept"]
    return {**pc.calibration(labels, judged, accept["kappa_min"], accept["within_one_min"]), "seed": labels["seed"]}


def _ms(values: list[int | float]) -> str:
    if not values:
        return "—"
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
    return (f"medyan {statistics.median(ordered) / 1000:.0f} sn, p90 {p90 / 1000:.0f} sn, "
            f"en çok {ordered[-1] / 1000:.0f} sn")


def gates(spec: dict, rows: list[dict], calibration: dict | None) -> list[Gate]:
    """A2: set tamam mı (iki şablon × 20), geçerli dosya oranı, görsel kalite (`presentation_check.gates`)."""
    have = Counter(r["template"] for r in rows)
    missing = [t for t in spec["templates"] if have[t] < len(spec["requests"])]
    whole = Gate(f"set tamam ({len(spec['templates'])} şablon × {len(spec['requests'])} istek)", not missing,
                 f"{len(rows)} öğe" + (f"; eksik: {', '.join(missing)}" if missing else ""))
    found = pc.gates(spec["accept"], rows, calibration)
    if missing:          # yarım set: oranlar bilgi satırıdır, kapı değildir
        found = [eval_common.info(f"{g.label} (yarım set)", g.value) for g in found]
    return [whole, *found]


def report(spec: dict, rows: list[dict], *, assistant: str, model: str, judge: str, version: str, urls: list[str],
           calibration: dict | None, mode: str) -> str:
    today = datetime.now(UTC).date().isoformat()
    lines = [f"# Sunum ölçümü — {assistant}{' (kalibrasyon)' if mode == 'calibration' else ''} ({today})", "",
             f"Asistan `assistant:{assistant}` (genel API, `/v1/runs`); model `strong` = {model}; yargıç `judge` = "
             f"{judge} (istem sürümü {version}); satır {len(rows)}. Langfuse: {', '.join(urls) if urls else 'yerel'}.",
             f"Kalibrasyon: {_calibration_line(calibration)}. Puan birleştirme: {agreement.RULES}.", "",
             "## Kapı (önerilen varsayılan)", "", "| Ölçüt | Sonuç | Değer |", "|---|---|---|"]
    lines += [f"| {g.label} | {status(g)} | {g.value} |" for g in gates(spec, rows, calibration)]
    measured = [r for r in rows if r["valid"] is not None]
    lines += ["", "## Ölçüt başına kalan (ölçülen öğeler)", "", "| Ölçüt | Kalan |", "|---|---|"]
    lines += [f"| {c} | {sum(c in r['failed'] for r in measured)} |" for c in pc.CRITERIA]
    lines.append(f"| dosya yok / koşu bitmedi | {sum(r['valid'] is False and not r['failed'] for r in measured)} |")
    lines += ["", "## Tür ve şablon başına geçerli dosya", "", "| Grup | Geçerli / ölçülen |", "|---|---|"]
    for field in ("kind", "template"):
        for value in sorted({r[field] for r in rows}):
            own = [r["valid"] for r in measured if r[field] == value]
            lines.append(f"| {value} | {sum(own)}/{len(own)} |")
    lines += ["", "## Bilgi satırları", ""] + [f"- {x}" for x in info_lines(rows)]
    lines += ["", "## Geçmeyen öğeler", ""]
    lines += [f"- {r['key']}: {'ölçülemedi' if r['valid'] is None else 'kaldı'} — {'; '.join(r['notes'])}"
              for r in rows if r["valid"] is not True] or ["- yok"]
    return "\n".join(lines) + "\n"


def info_lines(rows: list[dict]) -> list[str]:
    """Konu kapsamı, yerleşim rolü dağılımı, araç ve plan gözlemi (OS teslim satırı; SM kayıt §9 önerisi)."""
    topics = [t for r in rows for t in r.get("topics") or ()]
    role = Counter(x for r in rows for x in r.get("roles") or ())
    seen = [r["seen"] for r in rows if r["valid"] is not None]
    tool_ms = [ms for s in seen for ms in s["tool_ms"]]
    sub_ms = [t["ms"] for s in seen for t in s["subtasks"] if isinstance(t.get("ms"), int)]
    errors = Counter(e for s in seen for e in s["tool_failed"])
    sub_errors = Counter(str(t.get("error")) for s in seen for t in s["subtasks"] if not t["ok"])
    drawn = [r for r in rows if r.get("roles")]
    guess = Counter(x for r in drawn for x in r.get("guess") or ())
    grid_like = sorted(r["key"] for r in drawn if GRID in (r.get("guess") or ()))
    dropped = sum(x == DROPPED for r in drawn for x in r.get("guess") or ())
    blank = sum(x == "blank" for r in drawn for x in r["roles"])
    runs = Counter(r["notes"][0] for r in rows
                   if r["valid"] is False and r["notes"] and r["notes"][0].startswith("koşu "))
    return [
        f"konu kapsamı (bilgi, geçerlilik ölçütü değil): {pct(sum(topics) / len(topics) if topics else None)} "
        f"({sum(topics)}/{len(topics)} konu grubu)",
        "yerleşim rolü dağılımı (şablon yerleşimi; katalog yerleşim adı genel API'de yok): "
        + (", ".join(f"{k} {v}" for k, v in role.most_common()) or "—"),
        f"sunum aracı: çağrılan koşu {sum(s['tool_calls'] > 0 for s in seen)}/{len(seen)}; kökte "
        f"{sum(s['tool_root'] for s in seen)}, alt görevde {sum(s['tool_sub'] for s in seen)} çağrı; birden çok "
        f"çağrılan koşu {sum(s['tool_calls'] > 1 for s in seen)}; hata {dict(errors) or 'yok'}",
        f"sunum aracı süresi: {_ms(tool_ms)} (araç katmanı sınırı {TOOL_LIMIT_S} sn)",
        f"plan açılan koşu {sum(s['plan'] for s in seen)}/{len(seen)}; plan adımı (alt görev) süresi {_ms(sub_ms)} "
        f"(sınır `delegate_timeout_s` {DELEGATE_LIMIT_S} sn); başarısız adım {dict(sub_errors) or 'yok'}",
        f"koşu süresi (duvar saati, yoklama dahil): {_ms([r['seconds'] * 1000 for r in rows])}; bitmeyen / hatalı "
        f"koşu {dict(runs) or 'yok'} (context_too_long, timeout burada)",
        f"ilk slaytı kapak rolünde çizilmeyen deste: "
        f"{pct(sum(r['roles'][0] != 'cover' for r in drawn) / len(drawn) if drawn else None)} "
        f"({sum(r['roles'][0] != 'cover' for r in drawn)}/{len(drawn)})",
        f"rolü düşen slayt (SM 6e): yalnız başlıkla çizilen kapak / bölüm / kapanış {dropped}, başlıksız boş yerleşim "
        f"{blank}",
        "yaklaşık katalog yerleşim dağılımı (yaklaşık; şablon rolü + içerik türünden, SM2 girdisi): "
        + (", ".join(f"{k} {v}" for k, v in guess.most_common()) or "—"),
        f"ızgaraya benzeyen slaytlı istek (yaklaşık; uygun katalog yerleşimi bulunamamış olabilir): "
        f"{len(grid_like)} — {', '.join(grid_like) or 'yok'}",
        f"logo başvurusu: yüklemede saklanan logo (`clean_logo`, SHA-1 "
        f"{', '.join(sorted({hashlib.sha1(stored_logo(t)).hexdigest()[:12] for t in {r['template'] for r in rows}}))}"
        f"); okunamayan yargı {sum(r.get('unread', 0) for r in rows)}",
    ]


def _calibration_line(c: dict | None) -> str:
    """Kalibrasyon raporu kalemleri (OS kayıt §7 (e), (g), §8): seçim yöntemi, kappa, ±1 uyum, okunamayan yargı."""
    if not c or not c.get("decks"):
        return "etiket yok; görsel kalite bilgi satırı, kapı geçerli dosya oranı"

    def num(value: float | None) -> str:
        return "—" if value is None else f"{value:.2f}"
    dims = ", ".join(f"{d} {num(c['inter'][d])}/{num(c['judge'][d])}" for d in pc.DIMENSIONS)
    return (f"{agreement.SAMPLE_RULE}; tohum {c['seed']}; sınama {c['decks']} deste; boyut başına insanlar arası / "
            f"yargıç–insan κ: {dims}; ±1 uyum {num(c['within_one'])}; okunamayan yargı {c['unread']}; kapıdaki "
            f"boyutlar: {', '.join(c['gated']) or 'yok'}")


# --- kuru koşu ---

def dry_run(spec: dict, labels: dict, n: int) -> None:
    entries = spec["entries"][: n or None]
    kinds = Counter(e["kind"] for e in entries)
    charts = Counter(e["expect"]["chart"]["type"] for e in entries if e["expect"].get("chart"))
    accept = spec["accept"]
    print(f"Set presentation: {len(entries)} öğe ({len(spec['requests'])} istek × {len(spec['templates'])} şablon; "
          f"{', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}); grafikli öğe "
          f"{sum(charts.values())} ({', '.join(f'{k} {v}' for k, v in sorted(charts.items()))}).")
    for name in spec["templates"]:
        own = pc.template_findings(pc.build_template(name))
        sm = sm_findings(name)
        print(f"Şablon {name}: OS kuralları {'uyar' if not own else '; '.join(own)}; SM denetçisi "
              f"{'kabul eder' if not sm else '; '.join(sm)} (logo {len(pc.build_logo(name))} bayt PNG, saklanan "
              f"SHA-1 {hashlib.sha1(stored_logo(name)).hexdigest()[:12]}).")
    bad = chart_findings(spec)
    print(f"Grafik beklentileri SM grafik sözleşmesinde (ChartSpec): {bad or 'ifade edilebilir'}.")
    print(f"Modele giden parametre şeması: {deck_schema_chars()} karakter (Deck sözleşmesi).")
    calls = len(spec["requests"]) * accept["repeats"]
    print(f"Matris: şablon başına bir koşu (`--template`, kurumun varsayılanı o şablon) × {len(spec['requests'])} öğe "
          f"× r={accept['repeats']} = {calls} motor koşusu + {calls} yargıç çağrısı; iki şablonla {2 * calls}. "
          f"Kalibrasyon {CALIBRATION_DECKS} deste × r={accept['calibration_repeats']} = "
          f"{CALIBRATION_DECKS * accept['calibration_repeats']} yargıç çağrısı. Veri seti {DATASET}.")
    print("Kabul (önerilen varsayılan): " + ", ".join(f"{k}={v}" for k, v in accept.items()))
    print(f"Ölçütler: {', '.join(pc.CRITERIA)}; yargıç boyutları {', '.join(pc.DIMENSIONS)}.")
    print(f"Kalibrasyon etiketi: {len(labels.get('labels') or [])} satır (tohum {labels['seed']}, ayar payı "
          f"{labels['tune_share']}); yargıç istemi sürüm {judge_template()[1]}.")


# --- giriş ---

def _parse(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Sunum ölçümü (OS adım 2, SM adım 15)")
    ap.add_argument("--template", choices=sorted(pc.TEMPLATES), help="kurumun şu anki varsayılan şablonu (koşulur)")
    ap.add_argument("--assistant", default=DEFAULT_ASSISTANT, help="sunum aracı açık asistanın kısa adı")
    ap.add_argument("--calibration", action="store_true",
                    help="kalibrasyon koşusu: sabit tohumla 30 deste, yargıç r=calibration_repeats, desteler diske")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n öğe (hızlı deneme)")
    ap.add_argument("--dry-run", action="store_true",
                    help="seti yükle ve doğrula, şablonları OS ve SM denetiminden geçir, matrisi bas; ağ yok")
    ap.add_argument("--export", type=Path, default=None, help="portalda yüklenecek şablon ve logo dosyalarını yaz")
    ap.add_argument("--report", type=Path, default=None,
                    help="kapı koşusunun .json'undan raporu bugünkü etiketlerle yeniden yaz (motor ve yargıç koşmaz)")
    return ap.parse_args(argv)


async def _measure(args: argparse.Namespace, spec: dict, labels: dict, key: str) -> int:
    s = patterns_eval.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env; yargıç anahtarı)", file=sys.stderr)
        return 2
    base = experiments.env("EVAL_API_URL") or (f"http://{experiments.env('API_HOST', 'api.localhost')}:"
                                               f"{experiments.env('PROXY_PORT', '8088')}")
    cat = catalog(s.models_file, s.model_backend)
    model, judge = cat.name("strong"), cat.name("judge")
    prompt, version = judge_template()
    accept, mode = spec["accept"], "calibration" if args.calibration else "gate"
    stem = f"{datetime.now(UTC).date().isoformat()}-presentation-{args.assistant}{'-calibration' * args.calibration}"
    out_file = patterns_eval.REPORTS / f"{stem}.md"
    only = calibration_ids(spec, labels["seed"]) if args.calibration else None
    chosen = items(spec, args.template, args.n, only)
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=HTTP_TIMEOUT_S) as admin:
        r = await admin.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/presentation-{uuid.uuid4().hex[:8]}", "duration": "12h", "models": [judge],
            "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        judge_key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        runner = Runner(spec, base, key, args.assistant, args.template, judge_url=s.litellm_base_url,
                        judge_key=judge_key, judge_model=judge, prompt=prompt,
                        judge_repeats=accept["calibration_repeats"] if args.calibration else accept["repeats"],
                        decks=out_file.with_name(f"{stem}-decks") if args.calibration else None)
        count = iter(range(1, len(chosen) + 1))

        def progress(res: experiments.Result) -> None:
            o = res.output
            verdict = {True: "GEÇERLİ", False: "GEÇERSİZ", None: "ÖLÇÜLEMEDİ"}[o["valid"]]
            print(f"[{next(count):2}/{len(chosen)}] {res.item['id']} {verdict} ({o['seconds']:.0f} sn)"
                  f"{' — ' + '; '.join(o['notes']) if o['notes'] else ''}", flush=True)
        try:
            done, url = await experiments.run(DATASET, "Sunum seti (OS set 3, A2)",
                                              experiments.run_name(f"presentation-{args.template}-{mode}"), chosen,
                                              runner.task, [_evaluate], progress)
        finally:
            await admin.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                             json={"keys": [token]})
    patterns_eval.REPORTS.mkdir(exist_ok=True)
    rows_file = out_file.with_suffix(".json")
    saved = json.loads(rows_file.read_text(encoding="utf-8")) if rows_file.exists() else {"rows": [], "urls": []}
    rows = [r for r in saved["rows"] if r["template"] != args.template] + [res.output for res in done]
    urls = saved["urls"] + ([url] if url else [])
    meta = {"assistant": args.assistant, "model": model, "judge": judge, "version": version, "mode": mode}
    rows_file.write_text(json.dumps({**meta, "rows": rows, "urls": urls}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    if args.calibration:
        judged_file = out_file.with_name(f"{stem}-judge.json")
        judged = json.loads(judged_file.read_text(encoding="utf-8")) if judged_file.exists() else {}
        judged.update({res.output["key"]: res.output["scores"] for res in done})
        judged_file.write_text(json.dumps(judged, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    out_file.write_text(report(spec, rows, assistant=args.assistant, model=model, judge=judge, version=version,
                               urls=urls, calibration=None if args.calibration else calibrate(spec, labels),
                               mode=mode), encoding="utf-8")
    print(out_file)
    return 0


def rewrite(path: Path, spec: dict, labels: dict) -> Path:
    """Etiketlerden sonra: kapı koşusunun satırlarından rapor (görsel kalite kapısı kalibre boyutlarla)."""
    saved = json.loads(path.read_text(encoding="utf-8"))
    gate = saved["mode"] == "gate"
    out = path.with_suffix(".md")
    out.write_text(report(spec, saved["rows"], assistant=saved["assistant"], model=saved["model"],
                          judge=saved["judge"], version=saved["version"], urls=saved["urls"],
                          calibration=calibrate(spec, labels) if gate else None, mode=saved["mode"]),
                   encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    spec = load_set()
    labels = load_labels()
    if args.dry_run:
        dry_run(spec, labels, args.n)
        return 0
    if args.export is not None:
        for path in export(args.export, spec):
            print(path)
        return 0
    if args.report is not None:
        print(rewrite(args.report, spec, labels))
        return 0
    if args.template is None:
        print("--template gerekli: kurumun şu anki varsayılan sunum şablonu (önce --export, portalda yükle)",
              file=sys.stderr)
        return 2
    key = experiments.env("EVAL_API_KEY")
    if not key:
        print("EVAL_API_KEY gerekli (make eval-setup; infra/.env)", file=sys.stderr)
        return 2
    return asyncio.run(_measure(args, spec, labels, key))


if __name__ == "__main__":
    raise SystemExit(main())
