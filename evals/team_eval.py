"""Şef ve alt asistan ölçümü (SA, docs/planlar/SA.md §4): kayıtlı yanıt, kurallı puan, derinliğe göre eşzamanlılık ve
rapor. Koşu `team_bench.run_delegate_scenario`; temel puan (`run_eval.score`) ve iç uyarı denetimi çağırandan gelir.

Ek puanlar: uydurma olgu (`facts_not`), kökte onay kartı (`card`); yalnızca `delegate` yolunda çağrılan alt asistan
kümesi (`assistants`), alt asistana giden sorunun bağlamı (`questions`), kartın zinciri (`card_via`).
"""
from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import team_bench
from team_bench import fold

from modules.studio.contract import RetrievalMode

TEAM_PATHS = ("single", "delegate")
ROOT_SPEC = {"delegate": "chief", "single": "single"}           # yol → setteki kök tanımı
SET = "scenarios_delegate.yaml"
DATASET = ("hisar-eval/sef-alt-asistan", "Şef ve alt asistan (sahte uzmanlar, SA)")     # Langfuse veri seti
CARD_ANSWER = "(onay kartı)"                                    # kartta biten senaryoda cevabın yerine


def rate(rows: list[dict], key: str) -> str:
    """Oran: `k/n (%)`."""
    n, k = len(rows), sum(1 for r in rows if r[key])
    return f"{k}/{n} ({k / n:.0%})" if n else "—"


def add_mode_option(ap: argparse.ArgumentParser) -> None:
    """`--mode`: ekip yollarında arama kipi (AKD); değer kümesi sözleşmedeki `RetrievalMode`."""
    ap.add_argument("--mode", choices=[m.value for m in RetrievalMode], default=RetrievalMode.AUTO.value,
                    help="arama kipi, yalnızca single / delegate (varsayılan auto; always: boş ön arama doğrulaması)")


def chosen_mode(ap: argparse.ArgumentParser, args: argparse.Namespace) -> RetrievalMode:
    """Seçilen kip; ekip dışı yolda (doküman aracı yok) `auto` dışı kip açık hata — sessizce yok sayılmaz."""
    mode = RetrievalMode(args.mode)
    if mode is not RetrievalMode.AUTO and args.path not in TEAM_PATHS:
        ap.error(f"--mode {mode.value} yalnızca {' / '.join(TEAM_PATHS)} yolunda geçerli")
    return mode


def run_label(path: str, mode: RetrievalMode, rep: int) -> str:
    """Langfuse koşu etiketi: `auto` bugünkü ad (`single-1`), diğer kipte kip eki (`single-always-1`)."""
    return f"{path}-{rep}" if mode is RetrievalMode.AUTO else f"{path}-{mode.value}-{rep}"


def team_respond(team: dict, scenario: dict, name: str, args: dict) -> str | tuple[str, bool]:
    """Kayıtlı yanıt: senaryonun listesi uzmanınkinin yerine geçer; `error: true` → (metin, True) sistem hatası."""
    expert = team["experts"].get(name.partition("__")[0]) or {}
    rules = (scenario.get("responses") or {}).get(name, (expert.get("responses") or {}).get(name, []))
    blob = fold(json.dumps(args, ensure_ascii=False))
    for r in rules:
        if fold(str(r["match"])) in blob:
            return (r["out"].strip(), True) if r.get("error") else r["out"].strip()
    return expert.get("default", "[hata] Araç çalışmadı.")


def _groups_missing(groups: list[list[str]], text: str) -> list[str]:
    return [" | ".join(g) for g in groups if not any(fold(str(o)) in text for o in g)]


def scored_answer(out: dict) -> str:
    """Temel puanın gördüğü cevap: kartta biten senaryoda kart cevabın yerine sayılır."""
    return out["answer"] if out["answer"].strip() or not out["card"] else CARD_ANSWER


def team_score(scenario: dict, out: dict, base, path: str) -> dict:
    """Kurallı puan (saf): temel puan (`run_eval.score`, cevabı `scored_answer`) + uydurma olgu, onay kartı;
    yola özgü denetim senaryonun yol adlı alanından (`delegate`: alt asistan kümesi, soru bağlamı, kartın zinciri)."""
    check, card = scenario.get("check") or {}, out["card"]
    text = fold(out["answer"])
    fabricated = [p for p in check.get("facts_not", []) if re.search(p, text)]
    problems: list[str] = []
    if "card" in check:
        want = check["card"]
        name = f"{card['connection']}__{card['tool']}" if card else None
        args = fold(json.dumps(card.get("arguments") if card else {}, ensure_ascii=False))
        problems += ["kart yok"] if not card else [f"kart aracı {name}"] if name != want["tool"] else \
            [f"kart argümanı: {m}" for m in _groups_missing(want.get("args", []), args)]
    called = [d for d in out["delegations"] if d["depth"] == 1]
    spec = scenario.get(path) or {}
    if "assistants" in spec and {d["assistant"] for d in called} != set(spec["assistants"]):
        problems.append(f"alt asistan {sorted({d['assistant'] for d in called})} ≠ {sorted(spec['assistants'])}")
    for slug, groups in (spec.get("questions") or {}).items():
        asked = [fold(d["question"]) for d in called if d["assistant"] == slug]
        if not any(not _groups_missing(groups, q) for q in asked):      # tek soruda her grup
            problems.append(f"{slug} sorusunda yok: {' ; '.join(' | '.join(g) for g in groups)}")
    if "card_via" in spec and (card or {}).get("via") != spec["card_via"]:
        problems.append(f"kart zinciri {(card or {}).get('via')} ≠ {spec['card_via']}")
    return {"passed": base.passed and not fabricated and not problems, "order_ok": base.order_ok,
            "forbidden": base.forbidden_hit, "missing_tools": base.missing_tools, "missing_args": base.missing_args,
            "missing_facts": base.missing_facts, "asked": None, "fabricated": fabricated, "team_problems": problems,
            "assistants": sorted({d["assistant"] for d in called})}


def search_trail(steps, prefix: str = "") -> list[str]:
    """Adım adları, alt koşular derinlikle (`it › search_documents(boş)`); argüman ve sorgu yazılmaz (içeriksiz)."""
    out: list[str] = []
    for s in steps or ():
        tool = str(s.get("tool", ""))
        out.append(f"{prefix}{tool}{'(boş)' if s.get('empty') else ''}")
        if tool.startswith("assistant:"):
            out += search_trail(s.get("steps"), f"{prefix}{tool.partition(':')[2]} › ")
    return out


def stalled(steps) -> bool:
    """Boş ön arama hatasının imzası (AKD): herhangi bir koşu düzeyinde (kök ya da alt asistan) ilk adım boş
    `search_documents` ve o düzeyde bağlantı (`mcp:`) adımı yok."""
    level = list(steps or ())
    if level and level[0].get("tool") == "search_documents" and level[0].get("empty") and \
            not any(str(s.get("tool", "")).startswith("mcp:") for s in level):
        return True
    return any(stalled(s.get("steps")) for s in level if str(s.get("tool", "")).startswith("assistant:"))


def request_question(body: dict) -> str:
    """Model isteğindeki son kullanıcı iletisi: alt koşuda asistana giden soru (tam; saat notu ve yeniden deneme
    ipucu ondan hemen önceki iletilerdir, KSD; araç turunda da soru son kullanıcı iletisi kalır)."""
    last = next((m.get("content") for m in reversed(body.get("messages") or ()) if m.get("role") == "user"), None)
    if isinstance(last, list):
        return "".join(str(p.get("text", "")) for p in last if isinstance(p, dict))
    return last if isinstance(last, str) else ""


class Inflight(httpx.AsyncBaseTransport):
    """Aynı anda süren model çağrısı, alt koşu derinliğine göre (ADR-087 GPU tavanı notu): derinlik ve asistan sistem
    iletisindeki talimattan (`marks`: talimatın başı → (derinlik, asistan)); yanıt gövdesi kapanınca çağrı biter.
    Alt koşunun (derinlik ≥ 1) tam sorusu `questions`'a (asistan → sorular, ilk görülme sırası) yazılır."""

    def __init__(self, marks: dict[str, tuple[int, str]], path: str,
                 inner: httpx.AsyncBaseTransport | None = None) -> None:
        """`inner`: asıl taşıyıcı (varsayılan `httpx.AsyncHTTPTransport()`; testte sahte model)."""
        self._inner = inner if inner is not None else httpx.AsyncHTTPTransport()
        self._marks, self.path = marks, path
        self.now: dict[int, int] = {}
        self.peak: dict[int, int] = {}
        self.questions: dict[str, list[str]] = {}

    def who(self, body: dict) -> tuple[int, str | None]:
        """İsteğin (derinlik, asistan); talimatı tanınmayan istek (-1, None)."""
        system = json.dumps([m for m in body.get("messages") or () if m.get("role") == "system"], ensure_ascii=False)
        return next((v for mark, v in self._marks.items() if mark in system), (-1, None))

    def _note(self, body: dict) -> int:
        depth, slug = self.who(body)
        question = request_question(body)
        if depth >= 1 and slug and question and question not in self.questions.setdefault(slug, []):
            self.questions[slug].append(question)
        return depth

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if not request.url.path.endswith("/chat/completions"):
            return await self._inner.handle_async_request(request)
        depth = self._note(json.loads(request.content))
        self.now[depth] = self.now.get(depth, 0) + 1
        self.peak[depth] = max(self.peak.get(depth, 0), self.now[depth])

        def done() -> None:
            self.now[depth] -= 1
        try:
            response = await self._inner.handle_async_request(request)
        except BaseException:
            done()
            raise
        return httpx.Response(response.status_code, headers=response.headers, extensions=response.extensions,
                              stream=_Tracked(response.stream, done))

    async def aclose(self) -> None:
        await self._inner.aclose()


class _Tracked(httpx.AsyncByteStream):
    def __init__(self, inner, done) -> None:
        self._inner, self._done = inner, done

    async def __aiter__(self):
        async for chunk in self._inner:
            yield chunk

    async def aclose(self) -> None:
        try:
            await self._inner.aclose()
        finally:
            if self._done:
                self._done, done = None, self._done
                done()


def inflight(team: dict, path: str, inner: httpx.AsyncBaseTransport | None = None) -> Inflight | None:
    """Ekip yolunda eşzamanlılık sayacı (istemcinin taşıyıcısı; `inner` asıl taşıyıcı); diğer yollarda None."""
    return Inflight(team_marks(team, path), path, inner) if path in TEAM_PATHS else None


def team_marks(team: dict, path: str) -> dict[str, tuple[int, str]]:
    """Talimatın başı (JSON kaçışlı) → (derinlik, asistan): kök (0, `team_bench.ROOT`), uzmanlar (1, uzman adı)."""
    def mark(text: str) -> str:
        return json.dumps(" ".join(text.split())[:80], ensure_ascii=False)[1:-1]
    root = team[ROOT_SPEC[path]]["instructions"]
    return {mark(root): (0, team_bench.ROOT), **{mark(e["instructions"]): (1, slug)
                                                  for slug, e in team["experts"].items()}}


async def team_scenario(http: httpx.AsyncClient, bench, s: dict, team: dict, counter: Inflight, *, context: int,
                        limits: Path, score: Callable, leaked: Callable[[str], bool], preview: int,
                        mode: RetrievalMode = RetrievalMode.AUTO) -> dict:
    """Aynı senaryo `single` ya da `delegate` (sayacın yolu), arama kipi `mode`; geçmiş sabit iletiler, ölçülen son tur.
    `bench`: anahtar ve model; `score(check, calls, cevap)` temel puan, `leaked(cevap)` iç uyarı denetimi (run_eval)."""
    async def respond_tool(name: str, args: dict) -> str | tuple[str, bool]:
        return team_respond(team, s, name, args)
    messages = [*({"role": m["role"], "content": m["content"].strip()} for m in s.get("history") or ()),
                {"role": "user", "content": s["q"].strip()}]
    out = await team_bench.run_delegate_scenario(http, bench.key, bench.model, context, limits, team, messages,
                                                 respond_tool, counter.path, questions=counter.questions, mode=mode)
    base = score(s.get("check") or {}, out["calls"], scored_answer(out))
    subruns = out["delegations"]
    return {"id": s["id"], "kind": s["kind"], **team_score(s, out, base, counter.path), "error": out["error"],
            "empty": not out["answer"].strip() and not out["card"], "tools": [n for n, _ in out["calls"]],
            "steps": len(out["calls"]), "subtasks": 0, "subruns": len(subruns),
            "subrun_ms": [d["ms"] for d in subruns if d["ms"] is not None],
            "max_depth": max((d["depth"] for d in subruns), default=0), "card": out["card"],
            "tokens": out["tokens"], "retries": 0, "seconds": out["seconds"],
            "answer": out["answer"][:preview], "trace": out["trace"], "leaked": leaked(out["answer"]),
            "peak": dict(counter.peak), "mode": mode.value, "search_trail": search_trail(out["steps"]),
            "stalled": stalled(out["steps"]), "not_found": out["not_found"]}


def team_report(rows: list[dict], model: str, repeats: int, elapsed: float, path: str,
                mode: RetrievalMode = RetrievalMode.AUTO) -> str:
    """SA bölümü (yol ve kip başına): tür başına geçme ve ek puanlar, alt koşu, jeton, süre, eşzamanlılık; boş arama
    izi (AKD); senaryolar."""
    traced = [r for r in rows if not r["error"]]           # hatalı koşunun adımı yok: iz oranının paydasında değil
    lines = [f"## Yol: {path} · arama kipi: {mode.value}", "",
             f"Model: `{model}` (strong). Tekrar {repeats}. Süre: {elapsed / 60:.1f} dk. "
             f"Set: scenarios_delegate.yaml. Arama kipi: `{mode.value}`.", "",
             f"Boş aramadan sonra bağlantısız biten koşu: {rate(traced, 'stalled')}; sabit bulunamadı (kök): "
             f"{rate(traced, 'not_found')} (hatasız koşular; hatalı {len(rows) - len(traced)}).", "",
             "| Tür | Geçti | Eksik bilgi | Uydurma | Ek sorun (küme, soru, kart) | Ort. alt koşu | Alt koşu ort. süre "
             "| Ort. jeton | Ort. süre | En yüksek eşzamanlı model çağrısı (derinlik 0 / 1) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for kind in [*sorted({r["kind"] for r in rows}), "toplam"]:
        sel = rows if kind == "toplam" else [r for r in rows if r["kind"] == kind]
        n, ms = max(1, len(sel)), [m for r in sel for m in r["subrun_ms"]]
        peak = [max((r["peak"].get(d, 0) for r in sel), default=0) for d in (0, 1)]
        lines.append(f"| {kind} | {rate(sel, 'passed')} | {sum(1 for r in sel if r['missing_facts'])} | "
                     f"{sum(1 for r in sel if r['fabricated'])} | {sum(1 for r in sel if r['team_problems'])} | "
                     f"{sum(r['subruns'] for r in sel) / n:.1f} | "
                     f"{f'{sum(ms) / len(ms) / 1000:.1f} sn' if ms else '—'} | "
                     f"{sum(r['tokens'] for r in sel) / n:.0f} | "
                     f"{sum(r['seconds'] for r in sel) / n:.1f} sn | {peak[0]} / {peak[1]} |")
    lines += ["", "Eşzamanlılık: aynı anda süren model çağrısı, alt koşu derinliğine göre (sistem iletisindeki "
              "talimattan). Derinlik 1 koşunun ortak alt koşu yuvasıyla (`delegate_parallel_max`) sınırlıdır; GPU "
              "tavanı için bu sütun izlenir (ADR-087). Alt koşu süresi yalnızca biten alt koşulardan (onay kartında "
              "duran adımın süresi yok).", "",
              "| Senaryo | Tür | Geçti | Alt asistanlar (ilk koşu) | Araçlar (ilk koşu) | Arama izi (ilk koşu) "
              "| Sorun |",
              "|---|---|---|---|---|---|---|"]
    for sid in dict.fromkeys(r["id"] for r in rows):
        sel = [r for r in rows if r["id"] == sid]
        problems = sorted({p for r in sel for p in [*r["team_problems"], *(
            [f"uydurma: {', '.join(r['fabricated'])}"] if r["fabricated"] else []), *(
            [f"yasak: {', '.join(r['forbidden'])}"] if r["forbidden"] else []), *(
            [f"eksik araç: {', '.join(r['missing_tools'])}"] if r["missing_tools"] else []), *(
            [f"eksik argüman: {', '.join(r['missing_args'])}"] if r["missing_args"] else []), *(
            [f"eksik bilgi: {', '.join(r['missing_facts'])}"] if r["missing_facts"] else []), *(
            ["sıra"] if not r["order_ok"] else []), *([f"hata: {r['error']}"] if r["error"] else [])]})
        lines.append(f"| {sid} | {sel[0]['kind']} | {rate(sel, 'passed')} | {', '.join(sel[0]['assistants']) or '—'} "
                     f"| {' → '.join(sel[0]['tools']) or '—'} | {' → '.join(sel[0]['search_trail']) or '—'} "
                     f"| {'; '.join(problems) or '—'} |")
    failed = [r for r in rows if not r["passed"]]
    if failed:
        lines += ["", "### Kalanların cevabı (ilk koşular, puanın elle denetimi)", ""]
        for sid in dict.fromkeys(r["id"] for r in failed):
            r = next(x for x in failed if x["id"] == sid)
            lines.append(f"- **{sid}:** " + (" ".join(r["answer"].split()) or "(boş)"))
    return "\n".join(lines) + "\n"


def write_team_report(reports: Path, rows: list[dict], model: str, repeats: int, elapsed: float, path: str,
                      mode: RetrievalMode = RetrievalMode.AUTO) -> Path:
    """`<tarih>-sef-alt-asistan.md`, yol ve kip başına bölüm (anahtar `auto`'da `<yol>`, diğer kipte `<yol>_<kip>`):
    bu bölüm yenilenir, diğerleri kalır."""
    out = reports / f"{datetime.now(UTC).date().isoformat()}-sef-alt-asistan.md"
    section = team_report(rows, model, repeats, elapsed, path, mode)
    key = path if mode is RetrievalMode.AUTO else f"{path}_{mode.value}"
    marker = re.compile(r"^<!-- yol: (\w+) -->$", re.M)
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    parts = dict(zip(marker.findall(old), marker.split(old)[2::2], strict=True))
    parts[key] = section
    title = f"# Şef ve alt asistan ölçümü (SA) — {datetime.now(UTC).date().isoformat()}\n\n"
    out.write_text(title + "".join(f"<!-- yol: {p} -->\n{parts[p].strip()}\n\n" for p in
                                   sorted(parts, key=lambda p: (p not in TEAM_PATHS, p))), encoding="utf-8")
    return out
