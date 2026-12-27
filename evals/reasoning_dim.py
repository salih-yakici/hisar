"""Düşünme seviyesi ölçüm boyutu (RE adım 7, docs/planlar/RE.md; kayıt docs/denetim/2026-12-19-re.md §7).

`--reasoning none,low,high[,xhigh]`: her seviye ayrı geçiştir (aynı süreçte sırayla); geçişin raporu ve gerileme
dosyası seviye ekiyle (`-reasoning-<seviye>`) yazılır, set, eşik ve taban aynıdır (seviye başına aynı kapı). `unset`
alanı göndermez (bugünkü davranış, sunucu varsayılanı); bayrak verilmezse boyut yoktur, dosya adları bugünküyle aynı.
Sonda karşılaştırma tablosu (`-reasoning.md`) her geçişten sonra yeniden yazılır (kopan koşuda önceki seviyeler kalır).

Seviye ölçülen modelin katalog listesinde (`models.toml` `reasoning`) olmalı; değilse koşu başlamaz (çıkış 2): çağrıda
temizleme seviyeyi düşürür ve ölçüm sessizce Kapalı'yı ölçerdi. Seviye verilmeyen geçişte koşucuya ne seviye ne yetenek
geçer (`build_eval_runner`'ın eski imzası: taban eski çekirdekte de koşar).

Kanıt (`Observer`, httpx olay kancaları, bellekte): motorun model çağrıları (gövdesinde `metadata` olan; yargıç çağrısı
hariç) okunur. Cevap çağrısı gövdesinde `max_tokens` olmayandır (ana koşu, planlayıcı; ön karar ve özet kendi sınırını
yazar, yan çağrı sayılır). Bu ayrım gövdedeki `max_tokens`'a bağlıdır: ölçüm istekleri `max_tokens` vermez, motor ana
çağrıya yazmaz; ikisinden biri değişirse cevap çağrıları yan çağrı sayılır (kanıt sütunu boş kalır, test sabitler).
Gönderilen `reasoning_effort`, `finish_reason`, `completion_tokens` ve düşünme jetonu
(`completion_tokens_details.reasoning_tokens`) sayılır; içerik okunmaz, saklanmaz.

Ürün sınırı: ölçüm `runner.handle`'ı doğrudan çağırır, ürünün cevap sınırı (`request_output_tokens`, `max_tokens` olarak
yazılan) devreye girmez; `length` yalnız bağlamın sonunda kesilmeyi gösterir. "Üründe kesilirdi" ayrı sütundur: cevap
çağrısının `completion_tokens` değeri sınıra (`infra/limits.toml`, `LIMITS`; sayı gömülmez) ulaştıysa. Ölçüme
`max_tokens` eklenmez (ölçülen davranış değişmesin).
"""
from __future__ import annotations

import json
import sys
import tomllib
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from retrieval_scoring import percentile

from modules.inference.contract import ReasoningEffort, ReasoningSpec

UNSET = "unset"          # CLI: alan gönderilmez
NOT_SENT = "yok"         # gövdede alan yok
LIMITS = Path(__file__).resolve().parents[1] / "infra" / "limits.toml"     # = `patterns.run_eval.LIMITS` (testli)
CAP_KEY = "request_output_tokens"
HELP = ("düşünme seviyeleri, virgülle (none | low | high | xhigh …, modelin katalog listesinden; unset: alan "
        "gönderilmez). Her seviye ayrı geçiş ve rapor; boş: boyut yok (bugünkü davranış)")


@dataclass(frozen=True)
class Thinking:
    """Bir geçişin seviyesi ve ölçülen modelin yeteneği. Seviye yoksa koşucuya hiçbir şey geçmez."""
    level: ReasoningEffort | None = None
    spec: ReasoningSpec | None = None

    @property
    def label(self) -> str:
        return UNSET if self.level is None else str(self.level)

    @property
    def sent(self) -> str:
        """Cevap çağrısının gövdesinde beklenen değer."""
        return NOT_SENT if self.level is None else str(self.level)

    def apply(self, definition: Any) -> Any:
        return definition if self.level is None else replace(definition, reasoning_effort=self.level)

    def settings(self, switches: dict[str, bool]) -> dict[str, Any]:
        """Genel sohbet ayarı (portal profili): kurumun seviyesi."""
        return dict(switches) if self.level is None else {**switches, "reasoning_effort": self.level}

    def kwargs(self) -> dict[str, Any]:
        """`build_eval_runner`'a: ölçülen modelin yeteneği (her rol aynı model); seviyesiz geçişte boş."""
        return {} if self.level is None else {"reasoning": self.spec}


PLAIN = Thinking()


def levels(text: str) -> list[ReasoningEffort | None]:
    """`none,low,high` → seviyeler sırayla; boş → [None] (boyut yok). Bilinmeyen ya da tekrar eden ad ValueError."""
    names = [n.strip() for n in text.split(",") if n.strip()]
    unknown = [n for n in names if n != UNSET and n not in tuple(ReasoningEffort)]
    if unknown or len(set(names)) != len(names):
        raise ValueError(f"düşünme seviyesi bilinmiyor ya da tekrar ediyor: {text}")
    return [None if n == UNSET else ReasoningEffort(n) for n in names] or [None]


def resolve(level: ReasoningEffort | None, spec: ReasoningSpec | None, model: str) -> Thinking:
    """Seviye modelin listesinde değilse ValueError (sessizce Kapalı ölçülmez)."""
    if level is not None and (spec is None or level not in spec.levels):
        offered = ", ".join(map(str, spec.levels)) if spec else "düşünme yeteneği yok"
        raise ValueError(f"`{model}` `{level}` seviyesini desteklemiyor ({offered}); gönderilmezdi")
    return Thinking(level, spec)


def checked(level: ReasoningEffort | None, spec: ReasoningSpec | None, model: str) -> Thinking | str:
    """`resolve`; desteklenmeyen seviyede hata metni (koşucu basar, koşu başlamaz; print yalnız CLI'da, §4.3 m9)."""
    try:
        return resolve(level, spec, model)
    except ValueError as exc:
        return str(exc)


def dry(level: ReasoningEffort | None) -> Thinking:
    """Kuru koşunun yeteneği: istenen seviye (modelsiz; katalog listesi koşuda denetlenir)."""
    return PLAIN if level is None else Thinking(level, ReasoningSpec((level,), level, level))


def plan_line(found: list[ReasoningEffort | None]) -> str:
    """Kuru koşu satırı (katalog listesi koşuda, ölçülen modelle denetlenir)."""
    return f"Düşünme seviyesi geçişleri: {', '.join(Thinking(v).label for v in found)} (katalog listesi koşuda)."


def suffix(flag: str) -> str:
    """Rapor dosyası eki: bayrak yoksa boş (bugünkü ad), tek seviyeli geçişte `-reasoning-<seviye>`."""
    return f"-reasoning-{flag.strip()}" if flag.strip() else ""


async def sweep(main: Callable[..., Awaitable[int]], argv: Sequence[str] | None, found: list[ReasoningEffort | None],
                reports: Path, name: str, title: str) -> tuple[int, Path]:
    """Birden çok seviye: her seviye ayrı `main(argv, stats)` geçişi (son `--reasoning` geçerli; geçiş satırlarını
    `stats`'a ekler); sıfır olmayan çıkışta sonrakiler yine koşar, istisna koşuyu durdurur (kalan seviyeler
    `--reasoning` ile yeniden). Karşılaştırma tablosu her geçişten sonra `<reports>/<tarih>-<name>-reasoning.md`'ye.
    Dönüş: geçişlerin en büyük çıkış kodu ve tablonun yolu (koşucu basar)."""
    out = reports / f"{datetime.now(UTC).date().isoformat()}-{name}-reasoning.md"
    stats: list[dict] = []
    codes = []
    for level in found:
        codes.append(await main([*(sys.argv[1:] if argv is None else argv), "--reasoning", Thinking(level).label],
                                stats))
        write(out, title, stats)
    return max(codes), out


def write(out: Path, title: str, found: list[dict]) -> None:
    out.write_text(table(title, found), encoding="utf-8")


class Observer:
    """Bir öğe koşusunun motor çağrıları (içeriksiz sayılar)."""

    def __init__(self) -> None:
        self.sent, self.aux, self.finish = Counter[str](), Counter[str](), Counter[str]()
        self.reasoning_tokens, self.completion = 0, list[int]()

    def hooks(self) -> dict[str, list]:
        return {"request": [self.request], "response": [self.response]}

    async def request(self, request: httpx.Request) -> None:
        body = engine_body(request)
        if body is not None:
            (self.aux if "max_tokens" in body else self.sent)[str(body.get("reasoning_effort") or NOT_SENT)] += 1

    async def response(self, response: httpx.Response) -> None:
        body = engine_body(response.request)
        if body is None or "max_tokens" in body:
            return
        if body.get("stream") or response.status_code != httpx.codes.OK:
            self.finish["okunmadı"] += 1           # akış ham okunur (kancada okunamaz); hata yanıtı
            return
        await response.aread()
        data = response.json()
        self.finish[str(((data.get("choices") or [{}])[0]).get("finish_reason"))] += 1
        usage = data.get("usage") or {}
        self.completion.append(int(usage.get("completion_tokens") or 0))
        self.reasoning_tokens += int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)

    def row(self) -> dict:
        """Satıra eklenen alanlar (`FIELDS`)."""
        return {"sent": dict(self.sent), "aux_sent": dict(self.aux), "finish": dict(self.finish),
                "reasoning_tokens": self.reasoning_tokens, "completion": list(self.completion)}


FIELDS = ("sent", "aux_sent", "finish", "reasoning_tokens", "completion")


def output_cap(limits: Path = LIMITS) -> int:
    """Ürünün tek cevap sınırı (`request_output_tokens`; kurum panelindeki önerilen varsayılan)."""
    sections = tomllib.loads(limits.read_text(encoding="utf-8")).values()
    return next(int(v[CAP_KEY]) for v in sections if isinstance(v, dict) and CAP_KEY in v)


def engine_body(request: httpx.Request) -> dict | None:
    """Motorun model isteği (`metadata` taşır); yargıç ve öbür istekler None."""
    if not request.url.path.endswith("/chat/completions"):
        return None
    body = json.loads(request.content)
    return body if "metadata" in body else None


def stats(rows: Sequence[dict], thinking: Thinking, ok_key: str, group: Sequence[str], report: Path,
          limits: Path = LIMITS) -> list[dict]:
    """Seviye × grup (`group` alanları: plan modu; talimat / profil × kip) satırları. Başarı ölçülen koşularda
    (`ok_key` None değil); süre hatasız koşularda; `length` oranı ve "üründe kesilirdi" (`completion_tokens` ≥ ürün
    sınırı) cevap çağrılarında; kanıt: cevap çağrılarına giden seviye ve yan çağrıdaki seviye."""
    def key(r: dict) -> str:
        return "/".join(str(r.get(k)) for k in group)
    cap, out = output_cap(limits), []
    for name in dict.fromkeys(map(key, rows)):
        own = [r for r in rows if key(r) == name]
        sent, aux, finish = (sum((Counter(r.get(k) or {}) for r in own), Counter[str]())
                             for k in ("sent", "aux_sent", "finish"))
        measured = [r[ok_key] for r in own if r.get(ok_key) is not None]
        seconds = [float(r["seconds"]) for r in own if not r.get("error")]
        produced = [t for r in own for t in r.get("completion") or ()]
        out.append({"level": thinking.label, "expected": thinking.sent, "group": name, "runs": len(own),
                    "passed": sum(bool(v) for v in measured), "measured": len(measured),
                    "p50": percentile(seconds, 0.5), "p90": percentile(seconds, 0.9),
                    "p95": percentile(seconds, 0.95), "tokens": percentile([r["tokens"] for r in own], 0.5),
                    "reasoning": percentile([r.get("reasoning_tokens", 0) for r in own], 0.5),
                    "sent": dict(sent), "aux_sent": dict(aux), "calls": sum(finish.values()),
                    "length": finish.get("length", 0), "unread": finish.get("okunmadı", 0),
                    "length_runs": sum(1 for r in own if (r.get("finish") or {}).get("length")),
                    "cap": cap, "cut": sum(t >= cap for t in produced), "max_completion": max(produced, default=None),
                    "cut_runs": sum(1 for r in own if any(t >= cap for t in r.get("completion") or ())),
                    "report": report.name})
    return out


def evidence(s: dict) -> str:
    """Gönderilen seviye istenenle aynı mı (cevap çağrıları); yan çağrıya seviye gittiyse ayrıca."""
    if not s["sent"]:
        return "cevap çağrısı yok"
    verdict = "aynı" if set(s["sent"]) == {s["expected"]} else "FARKLI"
    side = [k for k in s["aux_sent"] if k != NOT_SENT]
    return verdict + (f"; yan çağrıda {', '.join(side)}" if side else "")


def _num(value: float | None, unit: str = "") -> str:
    return "—" if value is None else f"{value:.1f}{unit}" if isinstance(value, float) else f"{value}{unit}"


def lines(rows: list[dict]) -> list[str]:
    """Tablo satırları (tek geçişin raporuna da, karşılaştırmaya da)."""
    out = ["| İstenen | Grup | Gönderilen (cevap çağrısı) | Kanıt | Başarı | p50 | p90 | p95 | Jeton (medyan) "
           "| Düşünme jetonu (medyan) | En büyük cevap jetonu | Üründe kesilirdi (çağrı / koşu) "
           "| `length` ile biten çağrı | `length`'li koşu |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in rows:
        sent = ", ".join(f"{k} ×{v}" for k, v in sorted(s["sent"].items())) or "—"
        rate = f"{s['length']}/{s['calls']} ({s['length'] / s['calls']:.0%})" if s["calls"] else "—"
        rate += f"; okunmadı {s['unread']}" if s["unread"] else ""
        out.append(f"| {s['level']} | {s['group']} | {sent} | {evidence(s)} | {s['passed']}/{s['measured']} | "
                   f"{_num(s['p50'], ' sn')} | {_num(s['p90'], ' sn')} | {_num(s['p95'], ' sn')} | "
                   f"{_num(s['tokens'])} | {_num(s['reasoning'])} | {_num(s['max_completion'])} | "
                   f"{s['cut']}/{s['calls']} / {s['cut_runs']}/{s['runs']} (sınır {s['cap']}) | {rate} | "
                   f"{s['length_runs']}/{s['runs']} |")
    return out


NOTE = ("Gönderilen: motorun cevap çağrılarının gövdesindeki `reasoning_effort` (`yok`: alan gönderilmedi, sunucu "
        "varsayılanı Kapalı). Kanıt `FARKLI` ise o satır istenen seviyeyi ölçmemiştir; değerlendirme kanalının "
        "tabanı (`general_base`, API genel asistanı) seviye taşımaz (tasarım), `FARKLI` beklenir. Süre hatasız "
        "koşularda, en yakın sıra; PY set 2'de (triage) süre ilk turun süresidir. Üründe kesilirdi: cevap "
        "çağrısının `completion_tokens` değeri ürünün cevap sınırına (`request_output_tokens`) ulaştı (ölçümde "
        "sınır yok, üründe bu cevap kesilirdi). `length`: yalnız bağlamın sonunda kesilen çağrı (ürün sınırı değil).")


def section(rows: Sequence[dict], thinking: Thinking, ok_key: str, group: Sequence[str], report: Path) -> str:
    """Tek geçişin raporuna eklenen bölüm."""
    return "\n".join(["", "## Düşünme seviyesi (RE)", "", NOTE, "",
                      *lines(stats(rows, thinking, ok_key, group, report))]) + "\n"


def table(title: str, found: list[dict]) -> str:
    """Seviyeler arası karşılaştırma (her geçişin satırları, raporu ayrı dosyada)."""
    reports = ", ".join(dict.fromkeys(s["report"] for s in found)) or "—"
    return "\n".join([f"# {title} — düşünme seviyesi karşılaştırması (RE)", "", NOTE, "",
                      f"Geçiş raporları (kapı ve gerileme seviye başına orada): {reports}.", "",
                      *lines(found)]) + "\n"
